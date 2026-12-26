#!/usr/bin/env python3
"""ReproBridge-style compatibility test for a re-run of a reported number.

The rule, from Google's ReproBridge paper as reported on Zhihu (2026):

    tolerance = max(t * s * sqrt(1 + 1/reference_n), 0.01 * |mean_reference|)
    compatible iff |new_value - mean_reference| <= tolerance

Rationale: a single re-run never reproduces a number bit-for-bit. "Not identical" is not
"not reproduced"; the question is whether the new value falls outside the band that
re-running the reference procedure would itself produce. The 1% floor exists because a
reference with tiny spread would otherwise reject every honest re-run.

    python tools/repro_bounds.py --trials 1.02,0.99,1.01,1.00,0.98 --new 1.05
    python tools/repro_bounds.py --trials-file trials.txt --new 0.71 --json

Exit codes: 0 compatible, 1 incompatible, 3 usage error.
"""
import argparse
import json
import math
import sys

# two-sided 95% t quantiles, df = 1..30
T95 = {1: 12.706, 2: 4.303, 3: 3.182, 4: 2.776, 5: 2.571, 6: 2.447, 7: 2.365, 8: 2.306,
       9: 2.262, 10: 2.228, 11: 2.201, 12: 2.179, 13: 2.160, 14: 2.145, 15: 2.131,
       16: 2.120, 17: 2.110, 18: 2.101, 19: 2.093, 20: 2.086, 21: 2.080, 22: 2.074,
       23: 2.069, 24: 2.064, 25: 2.060, 26: 2.056, 27: 2.052, 28: 2.048, 29: 2.045,
       30: 2.042}


def t_quantile(df):
    if df in T95:
        return T95[df]
    if df <= 0:
        return float("nan")
    # Cornish-Fisher expansion around the normal quantile
    z, v = 1.959964, df
    return z + (z ** 3 + z) / (4 * v) + (5 * z ** 5 + 16 * z ** 3 + 3 * z) / (96 * v ** 2)


def bounds(trials, floor_pct=0.01):
    n = len(trials)
    if n < 2:
        return None
    mean = sum(trials) / n
    var = sum((x - mean) ** 2 for x in trials) / (n - 1)
    sd = math.sqrt(var)
    t = t_quantile(n - 1)
    stat_term = t * sd * math.sqrt(1.0 + 1.0 / n)
    floor_term = floor_pct * abs(mean)
    tol = max(stat_term, floor_term)
    return {"n": n, "mean": mean, "sd": sd, "t": t, "stat_term": stat_term,
            "floor_term": floor_term, "tolerance": tol,
            "low": mean - tol, "high": mean + tol,
            "binding": "floor" if floor_term >= stat_term else "t*sd"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--trials", help="comma separated reference re-run values")
    ap.add_argument("--trials-file", help="one value per line")
    ap.add_argument("--new", type=float, required=True, help="the new reproduction value")
    ap.add_argument("--floor", type=float, default=0.01, help="relative floor, default 1%%")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    raw = []
    if args.trials:
        raw = [x for x in args.trials.replace(" ", "").split(",") if x]
    elif args.trials_file:
        raw = [l.strip() for l in open(args.trials_file, encoding="utf-8") if l.strip()]
    try:
        trials = [float(x) for x in raw]
    except ValueError:
        sys.stderr.write("trial values must be numeric\n")
        return 3

    b = bounds(trials, args.floor)
    if b is None:
        sys.stderr.write("need at least 2 reference trials to estimate spread\n")
        return 3

    compat = b["low"] <= args.new <= b["high"]
    out = dict(b, new=args.new, compatible=compat,
               verdict="compatible" if compat else "incompatible",
               note=("within the band a re-run of the reference would itself occupy"
                     if compat else "outside the reference band: numeric mismatch, not just noise"))

    if args.json:
        print(json.dumps(out, ensure_ascii=False, indent=2))
    else:
        print("reference: n=%d mean=%.6g sd=%.4g t=%.3f" % (b["n"], b["mean"], b["sd"], b["t"]))
        print("tolerance: %.6g  (t*sd*sqrt(1+1/n)=%.6g, 1%% floor=%.6g, binding=%s)"
              % (b["tolerance"], b["stat_term"], b["floor_term"], b["binding"]))
        print("band: [%.6g, %.6g]   new=%.6g" % (b["low"], b["high"], args.new))
        print("verdict: %s - %s" % (out["verdict"], out["note"]))
    return 0 if compat else 1


if __name__ == "__main__":
    sys.exit(main())
