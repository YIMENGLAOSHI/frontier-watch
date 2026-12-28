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


def self_test():
    """Assert the tolerance formula and the t quantile. No network, no fixtures.

    This function decides compatible/incompatible for every reproduction claim, and until now
    nothing checked it. A wrong band does not fail loudly - it flips verdicts, and a flipped
    verdict reads exactly like a real mismatch.
    """
    fails = []
    passed = [0]

    def check(name, cond, detail=""):
        if cond:
            print("[OK]   %s" % name); passed[0] += 1
        else:
            print("[FAIL] %s %s" % (name, detail)); fails.append(name)

    def close(a, b, rel=1e-6):
        return abs(a - b) <= rel * max(1.0, abs(b))

    # --- 1. t quantile against published two-sided 95% values
    for df, tv in [(1, 12.706), (2, 4.303), (3, 3.182), (5, 2.571), (10, 2.228),
                   (20, 2.086), (30, 2.042)]:
        check("t(df=%d)=%.3f" % (df, tv), close(t_quantile(df), tv))
    check("df<=0 -> NaN", t_quantile(0) != t_quantile(0))
    check("负数 df -> NaN", t_quantile(-3) != t_quantile(-3))

    # --- 2. the Cornish-Fisher fallback above the table must stay within 0.1%
    for df, ex in [(40, 2.021), (60, 2.000), (100, 1.984), (120, 1.980)]:
        ap = t_quantile(df)
        check("df=%d 近似误差<0.1%%" % df, abs(ap - ex) / ex < 1e-3, "%.5f vs %.3f" % (ap, ex))
    check("大 df 趋近 1.96", abs(t_quantile(10 ** 6) - 1.95996) < 1e-4)

    # --- 3. bounds: shape and the known worked example
    check("n<2 返回 None", bounds([1.0]) is None)
    b = bounds([1, 2, 3, 4, 5])
    check("n=5", b["n"] == 5)
    check("mean=3", close(b["mean"], 3.0))
    check("sd=sqrt(2.5)", close(b["sd"], math.sqrt(2.5)))
    check("t 取 df=4 表值", close(b["t"], 2.776))
    check("stat_term=4.808173", close(b["stat_term"], 4.808173, 1e-5), str(b["stat_term"]))
    check("floor_term=0.03", close(b["floor_term"], 0.03))
    check("tolerance 取较大项", close(b["tolerance"], b["stat_term"]))
    check("binding=t*sd", b["binding"] == "t*sd")

    # --- 4. the 1% floor exists so a reference with no spread is not a trap
    z = bounds([2.0, 2.0, 2.0])
    check("零方差 sd=0", z["sd"] == 0.0)
    check("零方差 stat_term=0", z["stat_term"] == 0.0)
    check("零方差 tolerance=1%*mean", close(z["tolerance"], 0.02))
    check("零方差 binding=floor", z["binding"] == "floor")
    check("零方差容差不为 0", z["tolerance"] > 0)

    # --- 5. floor 可调，且高于统计项时接管
    z2 = bounds([2.0, 2.0, 2.0], floor_pct=0.05)
    check("floor=5% 时容差=0.1", close(z2["tolerance"], 0.1))
    big = bounds([1, 2, 3, 4, 5], floor_pct=2.0)
    check("floor 压倒统计项", big["binding"] == "floor")

    # --- 6. band 的几何性质
    check("区间对称", close(b["low"] + b["high"], 2 * b["mean"]))
    check("low=mean-tol", close(b["low"], b["mean"] - b["tolerance"]))
    check("high=mean+tol", close(b["high"], b["mean"] + b["tolerance"]))
    check("上边界包含", b["low"] <= b["high"] <= float("inf") and b["high"] >= b["mean"])

    # --- 7. 尺度不变：整体放大 10 倍，容差同步放大
    s = bounds([10, 20, 30, 40, 50])
    check("尺度不变的容差", close(s["tolerance"], b["tolerance"] * 10, 1e-5),
          "%.6f vs %.6f" % (s["tolerance"], b["tolerance"] * 10))
    check("尺度不变 binding 一致", s["binding"] == b["binding"])

    # --- 8. 负均值走绝对值，不产生负容差
    neg = bounds([-1, -2, -3, -4, -5])
    check("负均值容差为正", neg["tolerance"] > 0)
    check("负均值 floor 用绝对值", close(neg["floor_term"], 0.03))

    print("\n%d assertions, %d failed" % (passed[0] + len(fails), len(fails)))
    if fails:
        print("FAILED: %s" % ", ".join(fails)); return 1
    print("selftest: PASS")
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--trials", help="comma separated reference re-run values")
    ap.add_argument("--trials-file", help="one value per line")
    ap.add_argument("--new", type=float, help="the new reproduction value")
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--floor", type=float, default=0.01, help="relative floor, default 1%%")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    if args.self_test:
        return self_test()
    if args.new is None:
        sys.stderr.write("--new is required (unless --self-test)\n")
        return 3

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
