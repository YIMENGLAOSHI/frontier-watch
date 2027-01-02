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

VERSION = "v0.2.0"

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


# ---------------------------------------------------------------------------
# Cross-field rules: pairs of fields whose joint state is what the gate judges.
# Each entry is (code, title, applies(claim) -> bool, [(label, mutate(claim) -> None)]).
# The `applies` guard keeps a rule from being counted where the claim cannot exercise
# it; a rule that never applies to real data is a paper rule and must be reported as such.
# ---------------------------------------------------------------------------

def _swap(d, a, b):
    d[a], d[b] = d[b], d[a]


def _cross_rules():
    def r1(c):
        return isinstance(c.get("reconciled"), bool) and isinstance(c.get("can_be_quoted"), bool)

    def r2(c):
        return c.get("reconciled") is True

    def r3(c):
        return str(c.get("form") or "").strip().lower() in ("range", "pair")

    def r4(c):
        return bool(c.get("delta_metric"))

    def r5(c):
        return "source_date" in c

    def r6(c):
        return str(c.get("kind")) == "stat_test"

    def r8(c):
        return (str(c.get("form") or "").strip().lower() == "range"
                and "lower" in c and "upper" in c)

    return [
        ("R1", "reconciled / can_be_quoted", r1, [
            ("reconciled:=False", lambda d: d.__setitem__("reconciled", False)),
            ("can_be_quoted:=True", lambda d: d.__setitem__("can_be_quoted", True)),
            ("both:rec=false+quotable=true", lambda d: (d.__setitem__("reconciled", False),
                                                        d.__setitem__("can_be_quoted", True))),
        ]),
        ("R2", "reconciled=true needs dev+tol or derivation", r2, [
            ("del deviation_pct", lambda d: d.pop("deviation_pct", None)),
            ("del tolerance_pct", lambda d: d.pop("tolerance_pct", None)),
            ("del both pct", lambda d: (d.pop("deviation_pct", None), d.pop("tolerance_pct", None))),
            ("del derivation", lambda d: d.pop("derivation", None)),
            ("dev>tol", lambda d: d.__setitem__("deviation_pct", abs(d.get("tolerance_pct") or 0) * 3 + 1)),
        ]),
        ("R3", "form endpoints / delta recompute", r3, [
            ("del delta_pct", lambda d: d.pop("delta_pct", None)),
            ("del delta_formula", lambda d: d.pop("delta_formula", None)),
            ("delta_formula:=bogus", lambda d: d.__setitem__("delta_formula", "bogus_formula")),
            ("delta_pct x1.5", lambda d: d.__setitem__("delta_pct",
                                                       (d.get("delta_pct") or 0) * 1.5 if isinstance(d.get("delta_pct"), (int, float)) else 999)),
        ]),
        ("R4", "delta_metric / unit", r4, [
            ("unit:=''", lambda d: d.__setitem__("unit", "")),
            ("delta_metric:=xyz", lambda d: d.__setitem__("delta_metric", "xyz")),
            ("del delta_metric", lambda d: d.pop("delta_metric", None)),
        ]),
        ("R5", "source_date / absent_reason", r5, [
            ("absent_reason:='x'", lambda d: d.__setitem__("source_date_absent_reason", "x")),
            ("del source_date (keep precision)", lambda d: d.pop("source_date", None)),
        ]),
        ("R6", "stat_test pass@k / pass^k / n", r6, [
            ("del pass_at_k", lambda d: d.pop("pass_at_k", None)),
            ("del pass_pow_k", lambda d: d.pop("pass_pow_k", None)),
            ("del n", lambda d: d.pop("n", None)),
            ("pass_pow_k:=pass_at_k+0.1",
             lambda d: d.__setitem__("pass_pow_k", (d.get("pass_at_k") or 0) + 0.1)),
        ]),
        ("R8", "form=range lower / upper", r8, [
            ("swap endpoints", lambda d: _swap(d, "lower", "upper")),
        ]),
    ]


# A value-setting mutant only exercises its rule when the other side of the pair is present;
# otherwise it changes the claim without reaching the judgement and would be miscounted silent.
MUTANT_GUARDS = {
    ("R2", "dev>tol"): lambda c: "deviation_pct" in c and "tolerance_pct" in c,
    ("R6", "pass_pow_k:=pass_at_k+0.1"): lambda c: isinstance(c.get("pass_at_k"), (int, float))
                                                 and isinstance(c.get("pass_pow_k"), (int, float)),
    ("R3", "delta_pct x1.5"): lambda c: isinstance(c.get("delta_pct"), (int, float)),
    ("R4", "delta_metric:=xyz"): lambda c: "unit" in c,
}


def cross_field_probe(mod, claims_path, repo, docs, tmpdir):
    """Run the cross-field rule table against one claims file. Returns (rows, n_claims)."""
    with open(claims_path, encoding="utf-8") as f:
        doc = json.load(f)
    claims = doc.get("claims", doc if isinstance(doc, list) else [])
    base = _run_gate(mod, doc, repo, docs, tmpdir, "xf_base")
    bmap = {x.get("id"): x for x in (base or {}).get("results", [])}
    rows = []
    for idx, c in enumerate(claims):
        cid = c.get("id")
        before = bmap.get(cid, {})
        for code, title, applies, mutants in _cross_rules():
            try:
                if not applies(c):
                    continue
            except Exception:
                continue
            for label, fn in mutants:
                g = MUTANT_GUARDS.get((code, label))
                if g is not None:
                    try:
                        if not g(c):
                            continue
                    except Exception:
                        continue
                mutant = copy.deepcopy(doc)
                try:
                    fn(mutant["claims"][idx])
                except Exception:
                    continue
                if mutant == doc:
                    continue      # no-op mutant (field absent / value unchanged): nothing to judge
                safe = "".join(ch if ch.isalnum() or ch in "._-" else "_" for ch in label)[:40]
                out = _run_gate(mod, mutant, repo, docs, tmpdir, "xf_%d_%s_%s" % (idx, code, safe))
                after = next((y for y in (out or {}).get("results", []) if y.get("id") == cid), None) if out else None
                verdict, new = _classify(before, after)
                rows.append({"claim": cid, "rule": code, "rule_title": title, "mutant": label,
                             "verdict": verdict, "after": (after or {}).get("status"),
                             "new_msgs": new})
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
        with tempfile.TemporaryDirectory() as td2:
            xrows, xn = cross_field_probe(mod, cp, repo, docs, td2)
        expect("S15 cross-field mode produces mutants for the fixture",
               xn == 2 and any(r["rule"] == "R2" for r in xrows))
        expect("S16 a contradicted deviation is blocked",
               any(r["rule"] == "R2" and r["mutant"] == "dev>tol" and r["verdict"] == "blocked"
                   for r in xrows))
        expect("S17 an inapplicable rule produces no rows",
               not any(r["rule"] in ("R3", "R8") for r in xrows))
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


def _tally(rows):
    by = {}
    for r in rows:
        slot = by.setdefault(r["rule"], {"n": 0})
        slot["n"] += 1
        slot[r["verdict"]] = slot.get(r["verdict"], 0) + 1
    return by


def cross_field_main(mod, a):
    if a.matrix:
        repos = {}
        for name in sorted(os.listdir(a.matrix)):
            repo = os.path.join(a.matrix, name)
            cp = os.path.join(repo, "protocols", "claims.json")
            if not os.path.exists(cp):
                continue
            with tempfile.TemporaryDirectory() as td:
                rows, n = cross_field_probe(mod, cp, repo, repo, td)
            repos[name] = {"claims": n, "rows": len(rows), "by_rule": _tally(rows), "result": rows}
            t = repos[name]["by_rule"]
            print("%-26s claims=%-3d mutants=%-4d %s"
                  % (name, n, len(rows),
                     " ".join("%s:%d" % (k, t[k]["n"]) for k in sorted(t))), flush=True)
        return {"version": VERSION, "mode": "matrix-cross-field", "repos": repos}

    if not os.path.exists(a.claims):
        raise SystemExit("READ_FAILED: %s not found" % a.claims)
    docs = a.docs or os.path.dirname(os.path.abspath(a.claims)) or "."
    with tempfile.TemporaryDirectory() as td:
        rows, n = cross_field_probe(mod, a.claims, a.repo, docs, td)
    t = _tally(rows)
    print("%d claims, %d cross-field mutants" % (n, len(rows)))
    for k in sorted(t):
        print("  %-4s %-40s %s" % (k, "", dict((x, y) for x, y in t[k].items() if x != "n")))
    return {"version": VERSION, "mode": "single-cross-field", "claims": n,
            "mutants": len(rows), "by_rule": t, "rows": rows}


def main(argv=None):
    ap = argparse.ArgumentParser(description="Field-level mutation probe for the protocol gate")
    ap.add_argument("--claims")
    ap.add_argument("--repo", default=".")
    ap.add_argument("--docs", default=None)
    ap.add_argument("--matrix", help="directory whose children are repos with protocols/claims.json")
    ap.add_argument("--cross-field", action="store_true",
                    help="probe cross-field rule pairs instead of single fields")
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
    if a.cross_field:
        data = cross_field_main(mod, a)
        if a.out:
            with open(a.out, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=1)
        if a.json or not a.out:
            print(json.dumps(data, ensure_ascii=False, indent=1))
        return 0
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
