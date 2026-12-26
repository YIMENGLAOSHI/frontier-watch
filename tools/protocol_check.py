#!/usr/bin/env python3
"""Unified protocol gate: EVAL-005 (agent evaluation) + STAT-006 (statistical integrity).

Reads a declarative claims file, validates each claim against its protocol,
and optionally lints docs for unsupported assertions.

    python tools/protocol_check.py --claims protocols/claims.json [--docs .] [--json]

Exit codes: 0 all supported, 1 warnings only, 2 any unsupported claim, 3 usage error.

Rationale
---------
Both protocols share one idea: a number without its measurement conditions is not evidence.
pass@k without pass^k hides reliability loss; a p-value without multiplicity correction hides
selection; a claim without leakage status hides contamination. This gate refuses to let a
claim be "supported" unless its conditions are declared.
"""
import argparse
import json
import math
import os
import re
import sys

AGENT_REQUIRED = ["id", "kind", "evidence", "k", "n", "pass_at_k", "pass_pow_k", "ci95", "paired", "repeats"]
STAT_REQUIRED = ["id", "kind", "evidence", "multiplicity", "power", "leak_status"]
BANNED = ["显著提升", "大幅提升", "基本成立", "大致可靠", "已验证", "毋庸置疑"]


def cp_lower(n, alpha=0.05):
    """Clopper-Pearson one-sided lower bound when all n trials succeeded."""
    if n <= 0:
        return 0.0
    return alpha ** (1.0 / n)


def check_agent(c):
    blockers, warns = [], []
    missing = [k for k in AGENT_REQUIRED if k not in c]
    if missing:
        return ["missing: " + ", ".join(missing)], warns

    if not c.get("evidence") or not isinstance(c.get("evidence"), str):
        blockers.append("evidence path must be a non-empty string")

    pak, ppk = c.get("pass_at_k"), c.get("pass_pow_k")
    if isinstance(pak, (int, float)) and isinstance(ppk, (int, float)):
        if ppk > pak + 1e-9:
            blockers.append("pass_pow_k (%.4f) > pass_at_k (%.4f): impossible by definition" % (ppk, pak))
        gap = pak - ppk
        if gap > 0.5:
            warns.append("gap pass@k - pass^k = %.2f: reliability collapse, report both" % gap)
        if ppk >= 0.999:
            n = c.get("n") or 0
            lb = cp_lower(int(n)) if n else 0.0
            if lb < 0.9:
                warns.append("pass_pow_k reported as 1.0 with n=%s: 95%% lower bound is only %.3f" % (n, lb))
    else:
        blockers.append("pass_at_k / pass_pow_k must be numeric")

    ci = c.get("ci95")
    if not isinstance(ci, (int, float)) or ci <= 0:
        blockers.append("ci95 must be a positive number (percentage points)")
    elif ci < 1:
        warns.append("ci95=%.2f looks too tight; check whether repeats reduce variance correctly" % ci)

    if c.get("paired") is not True:
        warns.append("paired=false: version comparison not on the same task set")
    if (c.get("repeats") or 0) < 2:
        warns.append("repeats<2: single run cannot separate signal from noise")
    return blockers, warns


def check_stat(c):
    blockers, warns = [], []
    missing = [k for k in STAT_REQUIRED if k not in c]
    if missing:
        return ["missing: " + ", ".join(missing)], warns

    mult = c.get("multiplicity") or {}
    method = (mult.get("method") or "none").lower()
    n_tests = mult.get("n_tests") or 0
    if method == "none" and n_tests > 1:
        blockers.append("n_tests=%d but no multiplicity correction" % n_tests)
    if method not in ("none", "bonferroni", "holm", "fdr"):
        blockers.append("unknown multiplicity method: %s" % method)

    power = c.get("power") or {}
    if not power.get("n_per_group"):
        blockers.append("power.n_per_group missing")
    if c.get("conclusion") == "null":
        if not power.get("mde"):
            blockers.append("null conclusion requires power.mde (otherwise cannot assert no difference")

    het = c.get("heterogeneity") or {}
    if c.get("merged") is True:
        i2 = het.get("I2")
        if i2 is None:
            blockers.append("merged result without I2")
        elif isinstance(i2, (int, float)) and i2 > 75 and (het.get("funnel") or "standard") == "standard":
            blockers.append("I2=%.0f%% with standard funnel: use contour-enhanced or drop the claim" % i2)

    cal = c.get("calibration") or {}
    if cal:
        for k in ("ece", "bins", "n_samples"):
            if cal.get(k) is None:
                warns.append("calibration missing %s: ECE not comparable" % k)

    leak = c.get("leak_status")
    if leak not in ("answered", "unknown"):
        blockers.append("leak_status must be 'answered' or 'unknown'")
    elif leak == "unknown":
        blockers.append("leak_status=unknown: result cannot be used as a performance claim")

    return blockers, warns


def lint_docs(root):
    hits = []
    if not root or not os.path.isdir(root):
        return hits
    for dp, dirs, names in os.walk(root):
        dirs[:] = [d for d in dirs if d not in (".git", ".lake", "node_modules", ".frontier-watch", ".github")]
        for n in names:
            if not n.lower().endswith((".md", ".txt")):
                continue
            p = os.path.join(dp, n)
            try:
                lines = open(p, encoding="utf-8", errors="replace").read().splitlines()
            except OSError:
                continue
            for i, line in enumerate(lines, 1):
                for b in BANNED:
                    if b in line and "http" not in line:
                        hits.append((os.path.relpath(p, root), i, b))
    return hits


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--claims", default="protocols/claims.json")
    ap.add_argument("--docs", default=None)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    claims = []
    if os.path.exists(args.claims):
        try:
            data = json.load(open(args.claims, encoding="utf-8"))
            claims = data.get("claims", data if isinstance(data, list) else [])
        except ValueError as e:
            sys.stderr.write("claims file is not valid JSON: %s\n" % e)
            return 3

    results = []
    worst = 0
    for c in claims:
        kind = c.get("kind")
        if kind == "agent_eval":
            blockers, warns = check_agent(c)
        elif kind == "stat_test":
            blockers, warns = check_stat(c)
        elif kind == "general":
            blockers, warns = [], ["kind=general: no protocol applies, claim is descriptive only"]
        else:
            blockers, warns = ["unknown kind: %s" % kind], []

        status = "unsupported" if blockers else ("supported_with_warnings" if warns else "supported")
        worst = max(worst, 2 if blockers else (1 if warns else 0))
        results.append({"id": c.get("id"), "kind": kind, "status": status,
                        "blockers": blockers, "warnings": warns})

    lint = lint_docs(args.docs)
    if lint:
        worst = max(worst, 1)

    out = {"protocols": ["EVAL-005", "STAT-006"], "n_claims": len(claims),
           "results": results, "doc_lint": [{"file": f, "line": l, "phrase": p} for f, l, p in lint],
           "verdict": {0: "pass", 1: "pass_with_warnings", 2: "fail"}[worst]}

    if args.json:
        print(json.dumps(out, ensure_ascii=False, indent=2))
    else:
        for r in results:
            print("%-28s %s" % (r["id"], r["status"].upper()))
            for b in r["blockers"]:
                print("    blocker: " + b)
            for w in r["warnings"]:
                print("    warning: " + w)
        if lint:
            print("\ndoc lint (%d):" % len(lint))
            for f, l, p in lint:
                print("    %s:%d  banned phrase '%s' without source" % (f, l, p))
        print("\nverdict: " + out["verdict"])
    return worst


if __name__ == "__main__":
    sys.exit(main())
