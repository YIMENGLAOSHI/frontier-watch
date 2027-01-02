# -*- coding: utf-8 -*-
"""Compare the current CI verdict of every adopting repo against a committed baseline.

Why this exists: the 13 audit repos are judged by whatever `frontier-watch@main` is at
run time, so the same repo can change verdict without a single byte changing in it. Between
v0.4.16 and v0.4.19 the gate went through four versions; `doc_lint` across the 13 repos went
8 -> 1 while no repo was edited. Every one of those transitions was verified by a human
reading 13 artifacts one at a time, and nothing recorded what the previous reading was. A
verdict that only exists in a chat transcript cannot be compared, so "did this change move
any repo" was answerable only by re-reading all 13 by hand.

This tool turns that into one command: read the latest `protocol-gate-result` artifact per
repo, reduce it to the fields that matter, and diff against `protocols/verdict-baseline.json`.
Drift is a verdict change, a claim-count change, or a change in which docs get lint hits.
Tool and scanner version changes are reported as notices, because they explain drift rather
than being drift.

It reads artifacts, so it needs a token with read access to the repos. It is not wired into
CI for that reason: the CI job only runs --self-test, which is offline.

Usage:
  python tools/verdict_baseline.py                     # diff against the committed baseline
  python tools/verdict_baseline.py --update            # rewrite the baseline from live runs
  python tools/verdict_baseline.py --self-test         # offline assertions
  python tools/verdict_baseline.py --json              # machine readable diff

Exit codes: 0 no drift, 1 drift, 2 a repo could not be read, 3 usage error.
"""
import argparse
import io
import json
import os
import sys
import time
import urllib.error
import urllib.request
import zipfile

VERSION = "v0.1.0"

OWNER = "YIMENGLAOSHI"
TOOLKIT = "frontier-watch"
WORKFLOW_FILE = "protocols.yml"
ARTIFACT = "protocol-gate-result"

DEFAULT_REPOS = [
    "surgical-robot-audit", "solid-state-audit", "semi-equip-audit", "seam-audit",
    "minilidar-supply-audit", "medimaging-audit", "materials-ria-audit",
    "leo-constellation-audit", "hopto-audit", "evtol-cost-audit",
    "eda-coverage-audit", "cavegs-audit", "ai-compute-audit",
]

# Fields that constitute drift: the repo's standing changed, or what it registers changed.
DRIFT = ("verdict", "n_claims", "doc_lint")
# Fields that explain drift. A gate upgrade changes these on every repo; that is not news.
NOTICE = ("tool_version", "claims_todo", "version_lag")


def _token():
    for name in ("GITHUB_TOKEN", "GH_TOKEN"):
        v = os.environ.get(name)
        if v:
            return v
    return None


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


_OPENER = urllib.request.build_opener(_NoRedirect)


def _get(url, token, timeout=60):
    req = urllib.request.Request(url, headers={"Accept": "application/vnd.github+json",
                                               "User-Agent": "verdict-baseline/%s" % VERSION})
    if token:
        req.add_header("Authorization", "Bearer " + token)
    return urllib.request.urlopen(req, timeout=timeout)


def _api(url, token, retries=3):
    last = None
    for i in range(retries):
        try:
            return json.loads(_get(url, token).read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            last = e
            if e.code in (403, 404):
                raise
        except Exception as e:
            last = e
        time.sleep(3 + 3 * i)
    raise last


def _download(url, token, retries=3):
    """Artifact URLs 302 to a signed URL. Following that redirect with an Authorization
    header returns 401, so the redirect is followed by hand without it."""
    last = None
    for i in range(retries):
        loc = None
        try:
            try:
                return _OPENER.open(_request(url, token), timeout=120).read()
            except urllib.error.HTTPError as e:
                if e.code not in (301, 302, 303, 307, 308):
                    raise
                loc = e.headers.get("Location")
            if not loc:
                raise RuntimeError("redirect without Location")
            req = urllib.request.Request(loc, headers={"User-Agent": "verdict-baseline"})
            return urllib.request.urlopen(req, timeout=120).read()
        except Exception as e:
            last = e
            time.sleep(4 + 3 * i)
    raise last


def _request(url, token):
    req = urllib.request.Request(url, headers={"Accept": "application/vnd.github+json",
                                               "User-Agent": "verdict-baseline/%s" % VERSION})
    if token:
        req.add_header("Authorization", "Bearer " + token)
    return req


def latest_run(repo, token):
    d = _api("https://api.github.com/repos/%s/%s/actions/workflows/%s/runs?per_page=10"
             % (OWNER, repo, WORKFLOW_FILE), token)
    runs = [r for r in (d.get("workflow_runs") or []) if r.get("status") == "completed"]
    if not runs:
        raise RuntimeError("no completed run")
    r = sorted(runs, key=lambda x: x["created_at"], reverse=True)[0]
    if r.get("conclusion") not in ("success", "failure"):
        raise RuntimeError("latest run conclusion %s" % r.get("conclusion"))
    return r


def read_gate(repo, token):
    r = latest_run(repo, token)
    al = _api("https://api.github.com/repos/%s/%s/actions/runs/%s/artifacts" % (OWNER, repo, r["id"]), token)
    arts = [a for a in (al.get("artifacts") or []) if a.get("name") == ARTIFACT and not a.get("expired")]
    if not arts:
        raise RuntimeError("artifact absent in run %s" % r["id"])
    raw = _download(arts[0]["archive_download_url"], token)
    z = zipfile.ZipFile(io.BytesIO(raw))
    gate, sha, exitc = None, None, None
    for n in z.namelist():
        b = z.read(n)
        if n.endswith("protocol-gate.json"):
            gate = json.loads(b.decode("utf-8"))
        elif n.endswith("toolkit-sha.txt"):
            sha = b.decode("utf-8").strip()
        elif n.endswith("exit-code.txt"):
            exitc = b.decode("utf-8").strip()
    if gate is None:
        raise RuntimeError("protocol-gate.json absent in artifact")
    rec = normalise(gate)
    rec["exit_code"] = exitc
    rec["toolkit_sha"] = (sha or "")[:10]
    rec["run"] = r["id"]
    return rec


LINT_RE = None


def _lint_id(hit):
    """A lint hit is identified by file and line, not by the offending word: fixing the
    sentence and keeping the word should not read as drift."""
    if isinstance(hit, dict):
        return "%s:%s" % (hit.get("file"), hit.get("line"))
    return str(hit)


def normalise(gate):
    """Reduce a gate JSON to the fields this tool compares."""
    todo = gate.get("claims_todo") or {}
    ledger = gate.get("ledger") or {}
    lint = sorted(_lint_id(h) for h in (gate.get("doc_lint") or []))
    return {
        "verdict": gate.get("verdict"),
        "n_claims": gate.get("n_claims"),
        "doc_lint": lint,
        "tool_version": gate.get("version"),
        "claims_todo": todo.get("declared_version"),
        "version_lag": ledger.get("version_lag"),
    }


def diff(baseline, current):
    """Return [(repo, field, old, new, severity)]. Severity is drift / notice / missing."""
    out = []
    for repo in sorted(set(list(baseline) + list(current))):
        b = baseline.get(repo)
        c = current.get(repo)
        if b is None:
            out.append((repo, "repo", None, "new", "notice"))
            continue
        if c is None:
            out.append((repo, "repo", "present", "missing", "missing"))
            continue
        if c.get("error"):
            out.append((repo, "artifact", None, c["error"], "missing"))
            continue
        for f in DRIFT:
            if b.get(f) != c.get(f):
                out.append((repo, f, b.get(f), c.get(f), "drift"))
        for f in NOTICE:
            if b.get(f) != c.get(f):
                out.append((repo, f, b.get(f), c.get(f), "notice"))
        if (b.get("toolkit_sha") or "") != (c.get("toolkit_sha") or ""):
            out.append((repo, "toolkit_sha", b.get("toolkit_sha"), c.get("toolkit_sha"), "notice"))
    return out


def render(changes, repos_seen):
    if not changes:
        return "no drift: %d repos match the baseline" % repos_seen
    order = {"drift": 0, "missing": 1, "notice": 2}
    lines = []
    for repo, field, old, new, sev in sorted(changes, key=lambda x: (order[x[4]], x[0], x[1])):
        if field == "doc_lint":
            old_s, new_s = ("%d hits" % len(old or [])), ("%d hits" % len(new or []))
            added = sorted(set(new or []) - set(old or []))
            removed = sorted(set(old or []) - set(new or []))
            extra = ""
            if added:
                extra += " +" + ", ".join(added)
            if removed:
                extra += " -" + ", ".join(removed)
            lines.append("%-9s %-24s %-11s %s -> %s%s" % (sev, repo, field, old_s, new_s, extra))
        else:
            lines.append("%-9s %-24s %-11s %s -> %s" % (sev, repo, field, old, new))
    return "\n".join(lines)


def self_test():
    n = 0
    base = {
        "a": {"verdict": "pass", "n_claims": 2, "doc_lint": [], "tool_version": "v0.4.19",
              "claims_todo": "v0.8.3", "version_lag": True, "toolkit_sha": "aaaaaaaaaa"},
        "b": {"verdict": "pass_with_warnings", "n_claims": 0, "doc_lint": ["PROTOCOLS.md:50"],
              "tool_version": "v0.4.19", "claims_todo": "v0.8.3", "version_lag": True,
              "toolkit_sha": "aaaaaaaaaa"},
    }

    def fields(ch):
        return [(r, f, s) for r, f, _o, _n, s in ch]

    # identical state -> no changes at all
    assert diff(base, json.loads(json.dumps(base))) == [], "identical baseline must produce no diff"
    n += 1

    # verdict change is drift
    cur = json.loads(json.dumps(base))
    cur["a"]["verdict"] = "fail"
    ch = diff(base, cur)
    assert fields(ch) == [("a", "verdict", "drift")], fields(ch)
    n += 1

    # claim count change is drift; it moves the denominator of every registered claim
    cur = json.loads(json.dumps(base))
    cur["a"]["n_claims"] = 3
    assert fields(diff(base, cur)) == [("a", "n_claims", "drift")]
    n += 1

    # a lint hit appearing is drift
    cur = json.loads(json.dumps(base))
    cur["a"]["doc_lint"] = ["x.md:9"]
    ch = diff(base, cur)
    assert ("a", "doc_lint", "drift") in fields(ch), fields(ch)
    n += 1

    # the same file moving to another line is drift: the sentence was rewritten, re-read it
    cur = json.loads(json.dumps(base))
    cur["b"]["doc_lint"] = ["PROTOCOLS.md:51"]
    assert ("b", "doc_lint", "drift") in fields(diff(base, cur))
    n += 1

    # a gate upgrade alone is a notice, never drift
    cur = json.loads(json.dumps(base))
    for k in cur:
        cur[k]["tool_version"] = "v0.4.20"
        cur[k]["claims_todo"] = "v0.8.4"
        cur[k]["toolkit_sha"] = "bbbbbbbbbb"
    ch = diff(base, cur)
    assert all(s == "notice" for _r, _f, _o, _n, s in ch), ch
    assert len(ch) == 6, len(ch)
    n += 1

    # a repo that cannot be read is reported, not silently dropped
    cur = json.loads(json.dumps(base))
    del cur["b"]
    ch = diff(base, cur)
    assert ("b", "repo", "missing") in fields(ch), fields(ch)
    n += 1

    # a newly adopting repo is a notice, not drift
    cur = json.loads(json.dumps(base))
    cur["c"] = dict(base["a"])
    assert ("c", "repo", "notice") in fields(diff(base, cur))
    n += 1

    # an unreadable artifact is reported with its reason
    cur = json.loads(json.dumps(base))
    cur["a"] = {"error": "artifact absent in run 1"}
    ch = diff(base, cur)
    assert ("a", "artifact", "missing") in fields(ch), fields(ch)
    n += 1

    # rendering collapses the lint list to a count plus the added/removed ids
    cur = json.loads(json.dumps(base))
    cur["a"]["doc_lint"] = ["p.md:1", "q.md:2"]
    txt = render(diff(base, cur), 2)
    assert "2 hits" in txt and "+p.md:1" in txt, txt
    n += 1

    # no changes renders as a statement, not an empty string
    assert render([], 13).startswith("no drift"), render([], 13)
    n += 1

    # normalise keeps exactly the six compared fields from a gate payload
    g = {"verdict": "pass", "n_claims": 1, "version": "v0.4.19",
         "doc_lint": [{"file": "a.md", "line": 3}], "claims_todo": {"declared_version": "v0.8.3"},
         "ledger": {"version_lag": False}}
    rec = normalise(g)
    assert rec["doc_lint"] == ["a.md:3"], rec
    assert rec["tool_version"] == "v0.4.19" and rec["claims_todo"] == "v0.8.3"
    assert rec["version_lag"] is False
    n += 1

    print("self-test ok: %d assertions" % n)
    return 0


def main():
    ap = argparse.ArgumentParser(description="diff 13-repo CI verdicts against a committed baseline")
    ap.add_argument("--baseline", default="protocols/verdict-baseline.json")
    ap.add_argument("--repos", nargs="*", default=[])
    ap.add_argument("--update", action="store_true", help="rewrite baseline from live runs")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--version", action="store_true")
    args = ap.parse_args()

    if args.version:
        print(VERSION)
        return 0
    if args.self_test:
        return self_test()

    token = _token()
    if not token:
        print("GITHUB_TOKEN is not set; this tool reads artifacts and cannot run without it", file=sys.stderr)
        return 3

    repos = args.repos or DEFAULT_REPOS
    current = {}
    failed = 0
    for repo in repos:
        try:
            current[repo] = read_gate(repo, token)
            r = current[repo]
            print("%-26s %-20s n_claims=%s lint=%d tool=%s sha=%s"
                  % (repo, r["verdict"], r["n_claims"], len(r["doc_lint"]), r["tool_version"],
                     r.get("toolkit_sha")), file=sys.stderr)
        except Exception as e:
            current[repo] = {"error": "%s %s" % (type(e).__name__, str(e)[:120])}
            failed += 1
            print("%-26s READ_FAILED %s" % (repo, current[repo]["error"]), file=sys.stderr)

    if args.update:
        if failed:
            print("refusing to write a baseline with %d unreadable repos" % failed, file=sys.stderr)
            return 2
        out = {"version": VERSION, "date": time.strftime("%Y-%m-%d"), "repos": current}
        d = os.path.dirname(os.path.abspath(args.baseline))
        if d and not os.path.isdir(d):
            os.makedirs(d, exist_ok=True)
        with open(args.baseline, "w", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(out, ensure_ascii=False, indent=1))
        print("baseline written: %s (%d repos)" % (args.baseline, len(current)))
        return 2 if failed else 0

    if not os.path.exists(args.baseline):
        print("baseline not found: %s (run --update first)" % args.baseline, file=sys.stderr)
        return 3
    baseline = json.load(open(args.baseline, encoding="utf-8")).get("repos") or {}
    changes = diff(baseline, current)
    if args.json:
        print(json.dumps([{"repo": r, "field": f, "old": o, "new": nw, "severity": s}
                          for r, f, o, nw, s in changes], ensure_ascii=False, indent=1))
    else:
        print(render(changes, len(current)))
    if any(s == "drift" for _r, _f, _o, _n, s in changes):
        return 1
    if failed:
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
