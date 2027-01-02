#!/usr/bin/env python3
"""Field-level mutation probe for the protocol gate (v0.1.0).

The gate's own self-test proves each check runs on a fixture. It does not prove that every
field a claim carries is actually read. This tool answers that second question: take a real
claims file, corrupt one field at a time, rerun the gate, and record whether anything was
said.

Classification, per mutant:
  blocked  - the claim becomes unsupported (a blocker appeared)
  warned   - new warnings appeared but the status did not change
  noted    - only new notes appeared: the field is read, and the gate had nothing stronger
  silent   - status and every message are identical: nothing reads this field here

`silent` is not automatically a defect. A free-text `note` has no reader by design; a field
whose declaring branch was not taken is unseen on purpose. The point is to make the list
short and explicit instead of discovering it one bug at a time.

Usage
  python tools/mutation_probe.py --claims protocols/claims.json --repo . [--docs DIR] [--json]
  python tools/mutation_probe.py --matrix <dir-of-repos> [--json] [--out m.json]
  python tools/mutation_probe.py --self-test

Design notes
- The gate is imported from the same directory, so this tool always probes the gate that
  ships next to it. No network, no git.
- Mutants run in-process against a temporary claims file; the repo is never written.
- `id` and `kind` are never deleted (they choose which protocol applies), but every other
  top-level field is.
"""
import argparse
import contextlib
import copy
import importlib.util
import io
import json
import os
import sys
import tempfile

VERSION = "v0.1.0"

SKIP_DELETE = {"id", "kind"}

# Wrong-value operators: each maps a field value to a plausible-but-invalid one.
CORRUPT = {
    "value": lambda v: (v * 1.5 if isinstance(v, (int, float)) and not isinstance(v, bool) else v),
    "unit": lambda v: "",
    "can_be_quoted": lambda v: "mostly",
    "reconciled": lambda v: "mostly",
    "source_date": lambda v: "not-a-date",
    "source_date_precision": lambda v: "decade",
    "source_date_absent_reason": lambda v: "x",
    "evidence": lambda v: "results/__does_not_exist__.md",
    "derivation": lambda v: "TODO",
    "tolerance_pct": lambda v: 0,
    "deviation_pct": lambda v: 0,
    "delta_pct": lambda v: 0,
}


def load_gate():
    here = os.path.dirname(os.path.abspath(__file__))
    path = os.path.join(here, "protocol_check.py")
    if not os.path.exists(path):
        raise SystemExit("READ_FAILED: protocol_check.py not found next to this tool")
    spec = importlib.util.spec_from_file_location("protocol_check_under_probe", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _run_gate(mod, claims_obj, repo, docs, tmpdir, tag):
    path = os.path.join(tmpdir, "m_" + tag.replace(os.sep, "_").replace(".", "_") + ".json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(claims_obj, f, ensure_ascii=False)
    buf = io.StringIO()
    argv = sys.argv[:]
    sys.argv = ["protocol_check.py", "--claims", path, "--docs", docs, "--repo", repo, "--json"]
    try:
        with contextlib.redirect_stdout(buf):
            mod.main()
    finally:
        sys.argv = argv
    try:
        return json.loads(buf.getvalue())
    except Exception:
        return None


def _msgs(res):
    return set((res.get("blockers") or []) + (res.get("warnings") or []) + (res.get("notes") or []))


def _classify(before, after):
    if after is None:
        return "vanished", []
    if after.get("status") == "unsupported" and before.get("status") != "unsupported":
        return "blocked", sorted(_msgs(after) - _msgs(before))[:4]
    new = _msgs(after) - _msgs(before)
    if new:
        if set(after.get("warnings") or []) - set(before.get("warnings") or []):
            return "warned", sorted(new)[:4]
        return "noted", sorted(new)[:4]
    return "silent", []


def probe_claims(mod, claims_path, repo, docs, tmpdir, max_claims=None):
    """Return (rows, n_claims) for one claims file."""
    with open(claims_path, encoding="utf-8") as f:
        doc = json.load(f)
    claims = doc.get("claims", doc if isinstance(doc, list) else [])
    if max_claims:
        claims = claims[:max_claims]
        doc = {"claims": claims} if isinstance(doc, dict) else claims
    base = _run_gate(mod, doc, repo, docs, tmpdir, "base")
    bmap = {x.get("id"): x for x in (base or {}).get("results", [])}
    rows = []
    for idx, c in enumerate(claims):
        cid = c.get("id")
        before = bmap.get(cid, {})
        for field in sorted(c.keys()):
            if field in SKIP_DELETE:
                continue
            mutant = copy.deepcopy(doc)
            mutant["claims"][idx].pop(field, None)
            out = _run_gate(mod, mutant, repo, docs, tmpdir, "%d_del_%s" % (idx, field))
            after = next((y for y in (out or {}).get("results", []) if y.get("id") == cid), None) if out else None
            verdict, new = _classify(before, after)
            rows.append({"claim": cid, "field": field, "op": "delete", "verdict": verdict,
                         "after": (after or {}).get("status"), "new_msgs": new})
        for field, fn in CORRUPT.items():
            if field not in c:
                continue
            try:
                bad = fn(c[field])
            except Exception:
                continue
            if bad == c[field]:
                continue
            mutant = copy.deepcopy(doc)
            mutant["claims"][idx][field] = bad
            out = _run_gate(mod, mutant, repo, docs, tmpdir, "%d_bad_%s" % (idx, field))
            after = next((y for y in (out or {}).get("results", []) if y.get("id") == cid), None) if out else None
            verdict, new = _classify(before, after)
            rows.append({"claim": cid, "field": field, "op": "corrupt", "verdict": verdict,
                         "after": (after or {}).get("status"), "new_msgs": new})
    return rows, len(claims)


def summarize(rows):
    counts = {"blocked": 0, "warned": 0, "noted": 0, "silent": 0, "vanished": 0}
    by_field = {}
    for r in rows:
        counts[r["verdict"]] = counts.get(r["verdict"], 0) + 1
        key = r["field"] + "/" + r["op"]
        slot = by_field.setdefault(key, {"n": 0, "blocked": 0, "warned": 0, "noted": 0, "silent": 0,
                                         "vanished": 0})
        slot["n"] += 1
        slot[r["verdict"]] += 1
    return {"mutants": len(rows), "counts": counts, "by_field": by_field}


def self_test():
    ok, fail = 0, []

    def expect(name, cond):
        nonlocal ok
        if cond:
            ok += 1
        else:
            fail.append(name)

    mod = load_gate()
    with tempfile.TemporaryDirectory() as td:
        repo = os.path.join(td, "repo")
        os.makedirs(os.path.join(repo, "docs"))
        with open(os.path.join(repo, "docs", "x.md"), "w", encoding="utf-8") as f:
            f.write("# evidence\n")
        docs = os.path.join(repo, "docs")
        claims = {"claims": [
            {"id": "q-1", "kind": "quant_claim", "evidence": "docs/x.md", "value": 12.5,
             "unit": "%", "reconciled": True, "deviation_pct": 1.0, "tolerance_pct": 5.0,
             "can_be_quoted": False, "quote_scope": "internal only", "source_date": "2026-12-01"},
            {"id": "g-1", "kind": "general", "evidence": "docs/x.md", "note": "descriptive"},
        ]}
        cp = os.path.join(td, "claims.json")
        with open(cp, "w", encoding="utf-8") as f:
            json.dump(claims, f, ensure_ascii=False)
        rows, n = probe_claims(mod, cp, repo, docs, td)
        s = summarize(rows)
        expect("S1 every claim is probed", n == 2)
        expect("S2 mutants are generated", s["mutants"] > 10)
        expect("S3 counts partition the mutants",
               sum(s["counts"].values()) == s["mutants"])
        expect("S4 deleting a field is recorded", any(r["op"] == "delete" for r in rows))
        expect("S5 corrupting a field is recorded", any(r["op"] == "corrupt" for r in rows))
        expect("S6 id and kind are never deleted",
               not any(r["field"] in SKIP_DELETE and r["op"] == "delete" for r in rows))
        expect("S7 a required field removed blocks",
               any(r["field"] == "value" and r["op"] == "delete" and r["verdict"] == "blocked" for r in rows))
        expect("S8 a free-text field removal is silent or warned, never blocked",
               all(r["verdict"] != "blocked" for r in rows if r["field"] == "note"))
        expect("S9 by_field covers every field seen in rows",
               {r["field"] + "/" + r["op"] for r in rows} == set(s["by_field"]))
        expect("S10 every blocked mutant names a new message",
               all(r["new_msgs"] for r in rows if r["verdict"] == "blocked"))
        expect("S11 silent mutants carry no new message",
               all(not r["new_msgs"] for r in rows if r["verdict"] == "silent"))
        expect("S13 every classified mutant is one of the four kinds plus vanished",
               all(r["verdict"] in ("blocked", "warned", "noted", "silent", "vanished") for r in rows))
        expect("S14 noted mutants carry a message and silent ones do not",
               all(bool(r["new_msgs"]) == (r["verdict"] in ("blocked", "warned", "noted")) for r in rows))
        expect("S12 a missing claims file is a read error, not a crash",
               (lambda: (lambda code: code == 3)(main(["--claims", os.path.join(td, "nope.json")])))())

    print("mutation_probe.py %s self-test: %d assertions, %d ok, %d failed"
          % (VERSION, ok + len(fail), ok, len(fail)))
    if fail:
        for f in fail:
            print("  FAIL", f)
        return 1
    print("selftest: PASS")
    return 0


def run_matrix(mod, root, docs_default=None):
    out = {}
    for name in sorted(os.listdir(root)):
        repo = os.path.join(root, name)
        cp = os.path.join(repo, "protocols", "claims.json")
        if not os.path.exists(cp):
            continue
        docs = docs_default or repo
        with tempfile.TemporaryDirectory() as td:
            rows, n = probe_claims(mod, cp, repo, docs, td)
        s = summarize(rows)
        out[name] = {"claims": n, "mutants": s["mutants"], "counts": s["counts"], "by_field": s["by_field"]}
        silent = sorted({r["field"] + "/" + r["op"] for r in rows if r["verdict"] == "silent"})
        out[name]["silent_fields"] = silent
        print("%-26s claims=%-3d mutants=%-4d blocked=%-4d warned=%-3d noted=%-3d silent=%-3d %s"
              % (name, n, s["mutants"], s["counts"]["blocked"], s["counts"]["warned"],
                 s["counts"]["noted"], s["counts"]["silent"], ",".join(silent[:4])))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description="Field-level mutation probe for the protocol gate")
    ap.add_argument("--claims")
    ap.add_argument("--repo", default=".")
    ap.add_argument("--docs", default=None)
    ap.add_argument("--matrix", help="directory whose children are repos with protocols/claims.json")
    ap.add_argument("--max-claims", type=int, default=None)
    ap.add_argument("--out")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--version", action="store_true")
    a = ap.parse_args(argv)

    if a.version:
        print(VERSION)
        return 0
    if a.self_test:
        return self_test()
    if not a.claims and not a.matrix:
        ap.print_help()
        return 3

    mod = load_gate()
    if a.matrix:
        data = {"version": VERSION, "mode": "matrix", "repos": run_matrix(mod, a.matrix)}
    else:
        if not os.path.exists(a.claims):
            print("READ_FAILED: %s not found" % a.claims, file=sys.stderr)
            return 3
        docs = a.docs or os.path.dirname(os.path.abspath(a.claims)) or "."
        with tempfile.TemporaryDirectory() as td:
            rows, n = probe_claims(mod, a.claims, a.repo, docs, td, a.max_claims)
        s = summarize(rows)
        data = {"version": VERSION, "mode": "single", "claims": n, "mutants": s["mutants"],
                "counts": s["counts"], "by_field": s["by_field"], "rows": rows}
        print("%d claims, %d mutants: blocked %d, warned %d, noted %d, silent %d"
              % (n, s["mutants"], s["counts"]["blocked"], s["counts"]["warned"],
                 s["counts"]["noted"], s["counts"]["silent"]))
        silent = sorted({r["field"] + "/" + r["op"] for r in rows if r["verdict"] == "silent"})
        if silent:
            print("silent fields: " + ", ".join(silent))

    if a.out:
        with open(a.out, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=1)
    if a.json:
        print(json.dumps(data, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    sys.exit(main())
