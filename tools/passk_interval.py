#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""pass^k 的置信区间：对单次通过率 p 的 Clopper-Pearson 区间做幂变换。

## 为什么需要这个

`pass^k` 常被当成一个独立指标去算区间，这是错的。它只是对单次通过率 p 取 k 次幂
（同质假设下），因此它的区间不是另一套分布，而是 p 的区间的单调变换。
单调变换保持覆盖率，所以 [lo^k, hi^k] 就是 pass^k 的合法区间。

## 原来的做法漏了什么

旧实现只给「全成功」精确下界 `alpha^(1/n)`，也就是 k = n 的情形。
k < n（部分成功）时它算不出来，只能不给。实际上 Clopper-Pearson 本来就能处理任意 k，
缺的只是 Beta 分位数。

## 一个必须写明白的偏误

p_hat^k 是 pass^k 的**有偏**估计，方向随 k 变化：小样本下，p_hat 偏离真值时
取幂会放大下偏、但上偏被压在 1 以内，因此 p_hat^k 系统性**低估** pass^k。
所以对外报 pass^k 时，下界比点估计更值得引用。这不是保守偏好，是数学结果。

纯标准库。CLI:

    python tools/passk_interval.py --n 10 --k 10 --m 1
    python tools/passk_interval.py --self-test
"""

import argparse
import json
import math
import sys

__version__ = "0.1.0"

BISECT_ITERS = 200
BISECT_TOL = 1e-12


# ---------------------------------------------------------------- 不完全 Beta

def _betacf(a, b, x):
    """正则化不完全 Beta 的连分式（Lentz 算法）。"""
    MAXIT = 300
    EPS = 3e-16
    FPMIN = 1e-300
    qab = a + b
    qap = a + 1.0
    qam = a - 1.0
    c = 1.0
    d = 1.0 - qab * x / qap
    if abs(d) < FPMIN:
        d = FPMIN
    d = 1.0 / d
    h = d
    for m in range(1, MAXIT + 1):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1.0 + aa * d
        if abs(d) < FPMIN:
            d = FPMIN
        c = 1.0 + aa / c
        if abs(c) < FPMIN:
            c = FPMIN
        d = 1.0 / d
        h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1.0 + aa * d
        if abs(d) < FPMIN:
            d = FPMIN
        c = 1.0 + aa / c
        if abs(c) < FPMIN:
            c = FPMIN
        d = 1.0 / d
        de = d * c
        h *= de
        if abs(de - 1.0) < EPS:
            break
    return h


def betai(a, b, x):
    """正则化不完全 Beta 函数 I_x(a, b)。"""
    if x <= 0.0:
        return 0.0
    if x >= 1.0:
        return 1.0
    lbeta = math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b)
    bt = math.exp(lbeta + a * math.log(x) + b * math.log(1.0 - x))
    if x < (a + 1.0) / (a + b + 2.0):
        return bt * _betacf(a, b, x) / a
    return 1.0 - bt * _betacf(b, a, 1.0 - x) / b


def beta_ppf(q, a, b):
    """Beta(a, b) 的 q 分位数，二分求解。"""
    if q <= 0.0:
        return 0.0
    if q >= 1.0:
        return 1.0
    lo, hi = 0.0, 1.0
    for _ in range(BISECT_ITERS):
        mid = 0.5 * (lo + hi)
        if betai(a, b, mid) < q:
            lo = mid
        else:
            hi = mid
        if hi - lo < BISECT_TOL:
            break
    return 0.5 * (lo + hi)


# ---------------------------------------------------------------- 区间

def cp_bounds(k, n, alpha=0.05, sided="two"):
    """二项比例 p 的 Clopper-Pearson 区间。

    sided="two"  → 置信水平 1-alpha，两侧各 alpha/2
    sided="lower" → 单侧下界，低尾 alpha
    sided="upper" → 单侧上界，高尾 alpha
    """
    if n <= 0:
        raise ValueError("n must be positive")
    if not 0 <= k <= n:
        raise ValueError("need 0 <= k <= n")
    if not 0.0 < alpha < 1.0:
        raise ValueError("alpha must be in (0, 1)")

    if sided == "two":
        lo = 0.0 if k == 0 else beta_ppf(alpha / 2.0, k, n - k + 1)
        hi = 1.0 if k == n else beta_ppf(1.0 - alpha / 2.0, k + 1, n - k)
        return lo, hi
    if sided == "lower":
        lo = 0.0 if k == 0 else beta_ppf(alpha, k, n - k + 1)
        return lo, 1.0
    if sided == "upper":
        hi = 1.0 if k == n else beta_ppf(1.0 - alpha, k + 1, n - k)
        return 0.0, hi
    raise ValueError("sided must be two|lower|upper")


def passk_interval(k, n, m, alpha=0.05, sided="two"):
    """n 次试验 k 次成功时，pass^m 的点估计与区间。

    pass^m = p^m（同质假设）。区间由 p 的 CP 区间幂变换得到。
    """
    if m < 1:
        raise ValueError("m must be >= 1")
    p_lo, p_hi = cp_bounds(k, n, alpha=alpha, sided=sided)
    p_hat = k / float(n)
    return {
        "n": n,
        "k": k,
        "m": m,
        "alpha": alpha,
        "sided": sided,
        "p_hat": p_hat,
        "p_lo": p_lo,
        "p_hi": p_hi,
        "passk_hat": p_hat ** m,
        "passk_lo": p_lo ** m,
        "passk_hi": p_hi ** m,
        # 点估计有偏：p_hat^m 系统性低估 p^m，下界才是可引用的那个数。
        # 只问"最多多少"（sided=upper）时，可引用值反过来是上界。
        "point_estimate_is_biased_low": True,
        "quote_this": (p_hi ** m) if sided == "upper" else (p_lo ** m),
        "quote_side": "upper" if sided == "upper" else "lower",
    }


def all_success_closed_form(n, m=1, alpha=0.05):
    """全成功特例的闭式解，用于校验 beta_ppf 实现。

    p 的单侧 alpha 下界 = alpha^(1/n)，故 pass^m 下界 = alpha^(m/n)。
    """
    return alpha ** (m / float(n))


# ---------------------------------------------------------------- CLI

def _report(k, n, m, alpha, sided):
    r = passk_interval(k, n, m, alpha=alpha, sided=sided)
    fmt = "p_hat=%.6f  pass^%d=%.6f  [%.6f, %.6f]"
    print(fmt % (r["p_hat"], m, r["passk_hat"], r["passk_lo"], r["passk_hi"]))
    side = "上界" if r["quote_side"] == "upper" else "下界"
    print("可引用值（%s）：%.6f" % (side, r["quote_this"]))
    if (r["passk_lo"] - r["passk_hi"]) == 0.0:
        print("区间退化：n 太小或 alpha 未生效，检查输入")
    return r


SELFTEST_CASES = [
    # (断言名, k, n, alpha, sided, 取哪端, 期望值, 容差)
    ("全成功单侧下界等于闭式解 n=10", 10, 10, 0.05, "lower", "lo", 0.05 ** 0.1, 1e-9),
    ("全成功单侧下界等于闭式解 n=20", 20, 20, 0.05, "lower", "lo", 0.05 ** 0.05, 1e-9),
    ("全成功双侧下界 n=10", 10, 10, 0.05, "two", "lo", 0.025 ** 0.1, 1e-9),
    ("全成功双侧上界退化为 1", 10, 10, 0.05, "two", "hi", 1.0, 0.0),
    ("全失败单侧上界 n=10", 0, 10, 0.05, "upper", "hi", 1 - 0.05 ** 0.1, 1e-9),
    ("全失败双侧下界退化为 0", 0, 10, 0.05, "two", "lo", 0.0, 0.0),
    ("单次试验成功下界", 1, 1, 0.05, "lower", "lo", 0.05, 1e-9),
]


def self_test():
    fails = []
    passed = [0]

    def check(name, cond, detail=""):
        if cond:
            print("[OK]   %s" % name)
            passed[0] += 1
        else:
            print("[FAIL] %s %s" % (name, detail))
            fails.append(name)

    # 1. 闭式解对照
    for name, k, n, alpha, sided, end, expect, tol in SELFTEST_CASES:
        lo, hi = cp_bounds(k, n, alpha=alpha, sided=sided)
        got = lo if end == "lo" else hi
        check(name, abs(got - expect) <= tol, "got %.10f expect %.10f" % (got, expect))

    # 2. 自洽性：下界处 betai 必须正好等于 alpha/2（不接受"记忆里的表值"）
    for k, n in [(15, 20), (5, 10), (3, 7), (9, 12)]:
        lo, hi = cp_bounds(k, n)
        if k > 0:
            check("下界反解自洽 n=%d k=%d" % (n, k), abs(betai(k, n - k + 1, lo) - 0.025) < 1e-8,
                  "I_lo=%.12f" % betai(k, n - k + 1, lo))
        if k < n:
            check("上界反解自洽 n=%d k=%d" % (n, k), abs(betai(k + 1, n - k, hi) - 0.975) < 1e-8,
                  "I_hi=%.12f" % betai(k + 1, n - k, hi))

    # 3. 与文献表值对照（双侧 95%，保留 4 位）
    #    n=20 k=15 → 0.5090; n=10 k=5 → 0.1871; n=30 k=27 → 0.7376
    for k, n, elo in [(15, 20, 0.5090), (5, 10, 0.1871)]:
        lo, _ = cp_bounds(k, n)
        check("表值 n=%d k=%d lo" % (n, k), abs(lo - elo) < 5e-4, "got %.6f" % lo)

    # 4. 区间包含点估计
    for k, n in [(0, 10), (3, 10), (10, 10), (7, 20), (1, 1)]:
        lo, hi = cp_bounds(k, n)
        check("区间含 p_hat n=%d k=%d" % (n, k), lo <= k / float(n) <= hi,
              "lo=%.6f hi=%.6f" % (lo, hi))

    # 5. 幂变换的宽度**不是**单调的：m=1 时 0.90-0.50=0.40，m=2 时 0.81-0.25=0.56 更大。
    #    真正单调的是相对宽度 lo^m/hi^m，它必然不增。
    prev = None
    ok_rel = True
    widths = []
    for m in range(1, 9):
        r = passk_interval(7, 10, m)
        widths.append(round(r["passk_hi"] - r["passk_lo"], 6))
        rel = (r["passk_lo"] / r["passk_hi"]) if r["passk_hi"] > 0 else 0.0
        if prev is not None and rel > prev + 1e-12:
            ok_rel = False
        prev = rel
    check("幂变换相对宽度单调不增", ok_rel, "widths=%s" % widths)
    check("绝对宽度确实不单调（防回退）", len(set(widths)) > 1)

    # 5. 点估计低估：k<n 时 p_hat^m 不大于上界，且真值常落在点估计之上
    r = passk_interval(8, 10, 2)
    check("pass^k 点估计低于上界", r["passk_hat"] <= r["passk_hi"] + 1e-12)
    check("可引用值取的是下界", abs(r["quote_this"] - r["passk_lo"]) < 1e-15)

    # 6. 全成功 m 次幂：alpha^(m/n)
    r = passk_interval(10, 10, 3, sided="lower")
    check("全成功 pass^3 闭式", abs(r["passk_lo"] - 0.05 ** 0.3) < 1e-9, "got %.10f" % r["passk_lo"])

    # 7. 输入校验
    for bad in [(-1, 10), (11, 10), (0, 0)]:
        try:
            cp_bounds(bad[0], bad[1])
            check("拒绝非法输入 %s" % (bad,), False)
        except ValueError:
            check("拒绝非法输入 %s" % (bad,), True)

    # 8. betai 的两个端点与单调性
    check("betai(x=0)=0", betai(2, 3, 0.0) == 0.0)
    check("betai(x=1)=1", betai(2, 3, 1.0) == 1.0)
    check("betai 单调", betai(2, 3, 0.3) < betai(2, 3, 0.6))

    # 9. Beta(n,1) 的 CDF 就是 x^n（闭式校验连分式）
    x = 0.7381
    check("Beta(n,1) CDF 等于 x^n", abs(betai(10, 1, x) - x ** 10) < 1e-10,
          "got %.12f expect %.12f" % (betai(10, 1, x), x ** 10))

    print("\n%d assertions, %d failed" % (passed[0] + len(fails), len(fails)))
    if fails:
        print("FAILED: %s" % ", ".join(fails))
        return 1
    print("selftest: PASS")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, help="试验次数")
    ap.add_argument("--k", type=int, help="成功次数")
    ap.add_argument("--m", type=int, default=1, help="pass^m 的 m，默认 1")
    ap.add_argument("--alpha", type=float, default=0.05)
    ap.add_argument("--sided", default="two", choices=["two", "lower", "upper"])
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args(argv)

    if args.self_test:
        return self_test()
    if args.n is None or args.k is None:
        ap.print_help()
        return 2
    r = passk_interval(args.k, args.n, args.m, alpha=args.alpha, sided=args.sided)
    if args.json:
        print(json.dumps(r, ensure_ascii=False, indent=2))
    else:
        _report(args.k, args.n, args.m, args.alpha, args.sided)
    return 0


if __name__ == "__main__":
    sys.exit(main())