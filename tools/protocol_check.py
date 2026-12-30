#!/usr/bin/env python3
"""Unified protocol gate: EVAL-005 (agent evaluation) + STAT-006 (statistical integrity).

Reads a declarative claims file, validates each claim, and lints docs for unsupported
assertions. v0.4.0 adds four checks that were previously only prose:

  1. CI-vs-n consistency  - a CI implausibly tight for the declared n is fabricated or mis-computed
  2. judge correction     - LLM judges have sensitivity/specificity; uncorrected rates are biased
  3. harness pinning      - cross-version/cross-harness comparison needs version + task-set hash
  4. preregistration time - a prereg file committed after the evidence is HARKing, checkable via git
  5. source date precision - a month-level figure must declare its precision, not leave a digit missing
  6. stat_report arithmetic - v0.4.5 checks the places a report contradicts itself: a CI excluding
     its own point estimate, p outside [0,1], df not following from the design, an effect below the
     declared MDE reported as the significant one, an i.i.d. standard error on clustered data

    python tools/protocol_check.py --claims protocols/claims.json [--docs .] [--repo .] [--json]

Exit codes: 0 all supported, 1 warnings only, 2 any unsupported claim, 3 usage error.
"""
import argparse
import json
import math
import os
import re
import subprocess
import sys

AGENT_REQUIRED = ["id", "kind", "evidence", "k", "n", "pass_at_k", "pass_pow_k", "ci95", "paired", "repeats"]
STAT_REQUIRED = ["id", "kind", "evidence", "multiplicity", "power", "leak_status"]
BANNED = ["显著提升", "大幅提升", "基本成立", "大致可靠", "已验证", "毋庸置疑", "业界领先", "完全解决"]
Z = 1.959963985
VERSION = "v0.4.5"
# 精度等级：声明只能比日期更粗，不能更细。粗精度是合法结论，缺声明不是。
DATE_PRECISION = {"year": 1, "month": 2, "day": 3}
FORM_ENDPOINTS = {"range": ("lower", "upper"), "pair": ("from", "to")}
DELTA_FORMULAS = {
    "(from-to)/from": lambda f, z: (f - z) / f * 100.0,
    "(to-from)/from": lambda f, z: (z - f) / f * 100.0,
}
DELTA_TOL = 0.1


def _is_num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def _close(x, y, tol=1e-9):
    return _is_num(x) and _is_num(y) and abs(float(x) - float(y)) <= tol


def cp_lower(n, alpha=0.05):
    """Clopper-Pearson one-sided lower bound when all n trials succeeded."""
    if n <= 0:
        return 0.0
    return alpha ** (1.0 / n)


def ci_from_n(p, n):
    """Half-width of the 95% binomial CI, in percentage points."""
    if not n or p is None:
        return None
    se = math.sqrt(max(p * (1.0 - p), 0.0) / n)
    return Z * se * 100.0


def rogan_gladen(p_obs, sens, spec):
    """Correct an observed rate for imperfect judge sensitivity/specificity."""
    denom = sens + spec - 1.0
    if denom <= 0:
        return None
    return (p_obs + spec - 1.0) / denom


def git_first_commit(root, path):
    """Timestamp of the earliest commit that added `path`, or None."""
    p = os.path.join(root, path)
    if not os.path.exists(p):
        return None
    try:
        out = subprocess.run(["git", "-C", root, "log", "--diff-filter=A", "--format=%at",
                              "--", path], capture_output=True, timeout=20)
    except (OSError, subprocess.SubprocessError):
        return None
    vals = [l.strip() for l in out.stdout.decode("utf-8", "replace").split() if l.strip().isdigit()]
    return min(int(v) for v in vals) if vals else None


def check_prereg(c, root, blockers, warns, notes):
    pre = c.get("prereg")
    if not pre:
        return
    path = pre.get("path") if isinstance(pre, dict) else pre
    if not path:
        blockers.append("prereg declared without path")
        return
    t_pre = git_first_commit(root, path)
    t_ev = git_first_commit(root, c.get("evidence"))
    if t_pre is None:
        warns.append("prereg file not found in git history: %s" % path)
        return
    if t_ev is None:
        warns.append("evidence file not found in git history: %s" % c.get("evidence"))
        return
    if t_pre > t_ev:
        blockers.append("preregistration committed AFTER evidence (%s vs %s): post-hoc hypothesis"
                        % (path, c.get("evidence")))
    else:
        notes.append("prereg precedes evidence by %d days ok" % int((t_ev - t_pre) / 86400))


def check_quant(c, root):
    """A number that is neither an evaluation nor a test, but is quoted outward.

    Audit repos are full of these: a media figure reconciled against a launch ledger, a
    measurement compared to a tolerance. They need no n or CI, but they do need to carry
    their own verdict - and the two fields that decide whether anyone may cite them.
    """
    blockers, warns, notes = [], [], []
    for k in ("id", "kind", "evidence", "value", "unit"):
        if k not in c:
            blockers.append("missing: %s" % k)
    if blockers:
        return blockers, warns, notes

    ev = c.get("evidence")
    if not isinstance(ev, str) or not ev:
        blockers.append("evidence path must be a non-empty string")

    reconciled = c.get("reconciled")
    quotable = c.get("can_be_quoted")
    if not isinstance(reconciled, bool):
        blockers.append("reconciled must be true or false (no 'mostly')")
    if not isinstance(quotable, bool):
        blockers.append("can_be_quoted must be true or false")

    if reconciled is False and quotable is True:
        blockers.append("reconciled=false but can_be_quoted=true: an unreconciled figure "
                        "must not be citable")

    dev, tol = c.get("deviation_pct"), c.get("tolerance_pct")
    if reconciled is True:
        if dev is None or tol is None:
            if c.get("derivation"):
                notes.append("reconciled by derivation: %s" % str(c["derivation"])[:60])
            else:
                blockers.append("reconciled=true requires either deviation_pct+tolerance_pct "
                                "or derivation (how the figure was built)")
        elif abs(dev) > tol:
            blockers.append("reconciled=true but |deviation|=%.2f%% exceeds tolerance %.2f%%: "
                            "the verdict contradicts its own numbers" % (abs(dev), tol))
        else:
            notes.append("reconciled within tolerance (%.2f%% of %.2f%%)" % (abs(dev), tol))

    if quotable is True and not c.get("quote_scope"):
        blockers.append("can_be_quoted=true requires quote_scope (where this number may be used)")

    form = c.get("form")
    present = [k for keys in FORM_ENDPOINTS.values() for k in keys if k in c]
    if form is None:
        if present:
            blockers.append("endpoint fields (%s) present without form: declare form=range "
                            "(order-free interval) or form=pair (directional before/after). "
                            "Guessing the direction produces a delta the source never stated"
                            % "/".join(sorted(present)))
    else:
        fstr = str(form).strip().lower()
        d_pct, d_form = c.get("delta_pct"), c.get("delta_formula")
        if fstr not in FORM_ENDPOINTS:
            blockers.append("form=%r not in %s" % (c.get("form"), sorted(FORM_ENDPOINTS)))
        else:
            lo_k, hi_k = FORM_ENDPOINTS[fstr]
            if lo_k not in c or hi_k not in c:
                blockers.append("form=%s requires both %s and %s" % (fstr, lo_k, hi_k))
            else:
                a, z = c.get(lo_k), c.get(hi_k)
                before = len(blockers)
                if not (_is_num(a) and _is_num(z)):
                    blockers.append("form=%s endpoints must be numbers, got %r / %r"
                                    % (fstr, a, z))
                elif fstr == "range":
                    if a > z:
                        blockers.append("form=range endpoints out of order: %r > %r (a range is "
                                        "order-free; swap them, or use form=pair if the order "
                                        "carries meaning)" % (a, z))
                    if d_pct is not None or d_form is not None:
                        blockers.append("form=range with delta_pct/delta_formula: an order-free "
                                        "interval has no direction, so a derived delta is not a "
                                        "conclusion of the source")
                    v = c.get("value")
                    if _is_num(v) and not (min(a, z) <= v <= max(a, z)):
                        blockers.append("form=range but value=%r lies outside %r..%r" % (v, a, z))
                    if len(blockers) == before:
                        notes.append("form=range %r..%r: endpoints carry no direction, no derived "
                                     "delta allowed" % (a, z))
                else:
                    if a == z:
                        blockers.append("form=pair with from==to (%r): a before/after pair must "
                                        "differ" % (a,))
                    v = c.get("value")
                    if _is_num(v) and not (_close(v, a) or _close(v, z)):
                        blockers.append("form=pair but value=%r is neither endpoint (%r, %r)"
                                        % (v, a, z))
                    if d_pct is None and d_form is None:
                        if len(blockers) == before:
                            notes.append("form=pair %r->%r: directional, but no delta declared"
                                         % (a, z))
                    elif d_pct is None or d_form is None:
                        blockers.append("form=pair needs delta_pct and delta_formula together: a "
                                        "signed delta without its formula is ambiguous, "
                                        "(from-to)/from and (to-from)/from differ only by sign")
                    elif not str(c.get("delta_metric") or "").strip():
                        blockers.append("form=pair with delta needs delta_metric (the quantity the "
                                        "delta belongs to): a PUE drop and a throughput gain can "
                                        "both round to 18.6%, and a recompute then 'confirms' a "
                                        "number that belongs to something else")
                    elif str(d_form).strip() not in DELTA_FORMULAS:
                        blockers.append("delta_formula=%r not in %s"
                                        % (d_form, sorted(DELTA_FORMULAS)))
                    elif not _is_num(d_pct):
                        blockers.append("delta_pct must be a number, got %r" % (d_pct,))
                    elif float(a) == 0.0:
                        blockers.append("form=pair with from=0: a relative delta is undefined")
                    else:
                        calc = DELTA_FORMULAS[str(d_form).strip()](float(a), float(z))
                        if abs(calc - float(d_pct)) > DELTA_TOL:
                            blockers.append("form=pair delta: declared %.6g%% but %s over %r->%r "
                                            "gives %.6g%% (tolerance %.2f pp)"
                                            % (float(d_pct), str(d_form).strip(), a, z, calc,
                                               DELTA_TOL))
                        else:
                            tok = str(c.get("delta_metric") or "").strip().lower().split()[0]
                            if tok and tok not in str(c.get("unit") or "").lower():
                                warns.append("delta_metric=%r does not appear in unit=%r: confirm "
                                             "the delta refers to the same quantity"
                                             % (c.get("delta_metric"), c.get("unit")))
                            if len(blockers) == before:
                                notes.append("form=pair %r->%r delta recomputed %.6g%% vs declared "
                                             "%.6g%%" % (a, z, calc, float(d_pct)))

    sd, prec = c.get("source_date"), c.get("source_date_precision")
    prec = None if prec is None else str(prec).strip().lower()
    if not sd:
        warns.append("source_date missing: a figure without a date cannot age")
    else:
        sds = str(sd).strip()
        if re.match(r"^\d{4}-\d{2}-\d{2}$", sds):
            have = "day"
        elif re.match(r"^\d{4}-\d{2}$", sds):
            have = "month"
        elif re.match(r"^\d{4}$", sds):
            have = "year"
        else:
            have = None
        if have is None:
            warns.append("source_date is not ISO YYYY-MM-DD / YYYY-MM / YYYY, got %r" % sd)
        elif prec is not None and prec not in DATE_PRECISION:
            blockers.append("source_date_precision=%r not in %s"
                            % (c.get("source_date_precision"), DATE_PRECISION))
        elif prec is None and have != "day":
            warns.append("source_date=%r is %s-level without source_date_precision: declare the "
                         "precision instead of leaving a digit missing" % (sd, have))
        elif prec is not None and DATE_PRECISION[prec] > DATE_PRECISION[have]:
            blockers.append("source_date=%r is %s-level but source_date_precision=%s: a claim cannot "
                            "be more precise than the date it cites" % (sd, have, prec))
        elif prec is not None and DATE_PRECISION[prec] == DATE_PRECISION[have] and have != "day":
            if not str(c.get("source_date_note") or "").strip():
                warns.append("source_date_precision=%s without source_date_note: why the finer digits "
                             "are unknown must be written, otherwise the precision is only a gap" % prec)
            else:
                notes.append("source_date %s (%s precision, declared): citable to %s only"
                             % (sds, prec, prec))
        elif prec is not None and DATE_PRECISION[prec] < DATE_PRECISION[have]:
            notes.append("source_date %s declared at %s precision: citation downgraded on purpose"
                         % (sds, prec))

    check_prereg(c, root, blockers, warns, notes)
    return blockers, warns, notes


def check_agent(c, root):
    blockers, warns, notes = [], [], []
    missing = [k for k in AGENT_REQUIRED if k not in c]
    if missing:
        return ["missing: " + ", ".join(missing)], warns, notes

    if not isinstance(c.get("evidence"), str) or not c["evidence"]:
        blockers.append("evidence path must be a non-empty string")

    pak, ppk, n = c.get("pass_at_k"), c.get("pass_pow_k"), c.get("n")
    if isinstance(pak, (int, float)) and isinstance(ppk, (int, float)):
        if ppk > pak + 1e-9:
            blockers.append("pass_pow_k (%.4f) > pass_at_k (%.4f): impossible by definition" % (ppk, pak))
        if pak - ppk > 0.5:
            warns.append("gap pass@k - pass^k = %.2f: reliability collapse, report both" % (pak - ppk))
    else:
        blockers.append("pass_at_k / pass_pow_k must be numeric")
        return blockers, warns, notes

    ci = c.get("ci95")
    repeats = c.get("repeats") or 1
    if not isinstance(ci, (int, float)) or ci <= 0:
        blockers.append("ci95 must be a positive number (percentage points)")
    else:
        base = ci_from_n(ppk, n)
        if base:
            floor = base / math.sqrt(max(repeats, 1))
            if ci < 0.4 * floor:
                blockers.append("ci95=%.2f is implausible for n=%s, p=%.3f (binomial CI is %.2f, "
                                "r=%s floor %.2f): recompute or you are understating uncertainty"
                                % (ci, n, ppk, base, repeats, floor))
            elif ci < 0.7 * floor:
                warns.append("ci95=%.2f tighter than the r=%s floor %.2f, verify the variance formula"
                             % (ci, repeats, floor))
            elif ci > 2.5 * base:
                warns.append("ci95=%.2f much wider than binomial CI %.2f: sample too small for the claim"
                             % (ci, base))
            else:
                notes.append("ci95 consistent with n=%s r=%s (binomial %.2f)" % (n, repeats, base))

    if ppk >= 0.999 and isinstance(n, int) and cp_lower(n) < 0.9:
        warns.append("pass_pow_k reported as 1.0 with n=%d: 95%% lower bound is only %.3f" % (n, cp_lower(n)))

    if c.get("paired") is not True:
        warns.append("paired=false: version comparison not on the same task set")
    if repeats < 2:
        warns.append("repeats<2: single run cannot separate signal from noise")

    stat = c.get("reported_stat")
    if stat in ("max", "best", "best_of"):
        blockers.append("reported_stat=%s is selection bias over %s runs; report mean and sd" % (stat, repeats))
    elif stat in ("mean", "median"):
        notes.append("reported_stat=%s ok" % stat)

    cov, sel = c.get("coverage_at_k"), c.get("selected_accuracy")
    if isinstance(cov, (int, float)) and isinstance(sel, (int, float)):
        if cov - sel > 0.3:
            warns.append("coverage %.2f vs selected %.2f: gap %.2f - sampling capacity is not harness quality"
                         % (cov, sel, cov - sel))
        notes.append("coverage/selected split declared")

    judge = c.get("judge") or {}
    if judge:
        jtype = (judge.get("type") or "").lower()
        if jtype in ("llm", "model", "judge"):
            sens, spec = judge.get("sensitivity"), judge.get("specificity")
            if sens is None or spec is None:
                blockers.append("llm judge without sensitivity/specificity: observed rate is biased, "
                                "cannot be used as accuracy")
            elif not judge.get("labeled_n"):
                blockers.append("judge sensitivity/specificity given without labeled_n: unverifiable")
            else:
                corr = rogan_gladen(pak, sens, spec)
                if corr is None:
                    blockers.append("judge uninformative (sensitivity + specificity <= 1)")
                elif corr > 1.0 or corr < 0.0:
                    blockers.append("judge-corrected rate %.3f outside [0,1]: with sen=%.2f spe=%.2f the "
                                    "judge cannot resolve a true rate near %.3f - improve the judge or "
                                    "report the observed value as a lower bound"
                                    % (corr, sens, spec, pak))
                else:
                    notes.append("judge-corrected pass@k = %.3f (observed %.3f, sen %.2f spe %.2f, n_label %s)"
                                 % (corr, pak, sens, spec, judge.get("labeled_n")))
                    if abs(corr - pak) > 0.05:
                        warns.append("observed %.3f vs judge-corrected %.3f: report the corrected value"
                                     % (pak, corr))

    comp = c.get("comparison") or {}
    if (comp.get("type") or "") in ("cross_version", "cross_harness", "leaderboard"):
        h = c.get("harness") or {}
        if not h.get("version") or not h.get("task_set_hash"):
            blockers.append("comparison.type=%s without harness.version and task_set_hash: "
                            "scores across harness versions are not comparable" % comp.get("type"))
        else:
            notes.append("harness pinned %s/%s" % (h.get("version"), h.get("task_set_hash")[:8]))

    budget = c.get("budget") or {}
    if budget:
        if not budget.get("price_date"):
            warns.append("budget declared without price_date: cost not reproducible")
        if not budget.get("time_budget_min"):
            warns.append("budget declared without time_budget_min")

    check_prereg(c, root, blockers, warns, notes)
    return blockers, warns, notes


def check_stat(c, root):
    blockers, warns, notes = [], [], []
    check_stat_report(c, blockers, warns, notes)
    missing = [k for k in STAT_REQUIRED if k not in c]
    if missing:
        return ["missing: " + ", ".join(missing)], warns, notes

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
            blockers.append("null conclusion requires power.mde")
        if not c.get("equivalence_margin"):
            warns.append("null conclusion without equivalence_margin: absence of evidence is not "
                         "evidence of absence unless a TOST margin is declared")

    het = c.get("heterogeneity") or {}
    if c.get("merged") is True:
        i2 = het.get("I2")
        if i2 is None:
            blockers.append("merged result without I2")
        elif isinstance(i2, (int, float)) and i2 > 75 and (het.get("funnel") or "standard") == "standard":
            blockers.append("I2=%.0f%% with standard funnel: use contour-enhanced or drop the claim" % i2)

    cal = c.get("calibration") or {}
    if cal:
        for key in ("ece", "bins", "n_samples"):
            if cal.get(key) is None:
                warns.append("calibration missing %s: ECE not comparable" % key)

    leak = c.get("leak_status")
    if leak not in ("answered", "unknown"):
        blockers.append("leak_status must be 'answered' or 'unknown'")
    elif leak == "unknown":
        blockers.append("leak_status=unknown: result cannot be used as a performance claim")

    stat = c.get("reported_stat")
    if stat in ("max", "best", "best_of"):
        blockers.append("reported_stat=%s: best-of-n on a test statistic is selection bias" % stat)

    seq = c.get("sequential") or {}
    if seq.get("peeking") is True and not seq.get("alpha_spending"):
        blockers.append("peeking (looked mid-experiment and stopped at significance) without "
                        "alpha_spending: nominal p is invalid, must declare a spending function")

    check_prereg(c, root, blockers, warns, notes)
    return blockers, warns, notes


# ---------------------------------------------------------------- stat_report

SE_METHODS_CLUSTER = ("cluster_robust", "cluster_bootstrap")
SE_METHODS_NAIVE = ("iid", "naive", "none", "independent", "homoskedastic")
MIN_CI_METHOD_CHARS = 4
ARITH_TOL = 1e-6


def _num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def _fmt(x):
    return "%d" % x if abs(x - round(x)) < 1e-9 else "%.6g" % x


def _point_of(c, rep):
    for src in (rep, c):
        for k in ("point", "point_estimate", "value"):
            v = src.get(k)
            if _num(v):
                return v
    return None


def check_stat_report(c, blockers, warns, notes):
    """Arithmetic inside one reported statistical result.

    None of this judges whether a study is right. These are the places where the report
    is wrong on its own terms:
      SR1 a confidence interval that excludes its own point estimate
      SR2/3 an interval level that contradicts the declared alpha, or a nameless interval
      SR4 a p-value outside [0, 1]
      SR5 an i.i.d. standard error on clustered data (understates it, inflates significance)
      SR6 degrees of freedom that do not follow from the declared design
      SR7 an effect below the declared MDE, reported as the significant one
      SR8 Bonferroni is arithmetic: alpha/n_tests is recomputable, so recompute it
    """
    rep = c.get("stat_report")
    if not rep:
        return
    if not isinstance(rep, dict):
        blockers.append("stat_report must be an object")
        return

    alpha = rep.get("alpha")
    if alpha is not None:
        if not (_num(alpha) and 0.0 < alpha < 1.0):
            blockers.append("stat_report.alpha=%r outside (0,1)" % (alpha,))
            alpha = None

    ci = rep.get("ci") or {}
    point = _point_of(c, rep)
    test = rep.get("test") or {}
    design = rep.get("design") or {}

    if ci:
        lo, hi = ci.get("lower"), ci.get("upper")
        if not (_num(lo) and _num(hi)):
            blockers.append("stat_report.ci without numeric lower/upper: interval cannot be checked")
        else:
            if lo > hi:
                blockers.append("stat_report.ci lower %s > upper %s" % (_fmt(lo), _fmt(hi)))
            elif point is None:
                warns.append("stat_report.ci without a point estimate: interval not checkable against it")
            elif not (lo - ARITH_TOL <= point <= hi + ARITH_TOL):
                blockers.append("stat_report.ci [%s, %s] excludes its own point estimate %s: "
                                "the interval and the estimate describe different quantities"
                                % (_fmt(lo), _fmt(hi), _fmt(point)))
        method = (ci.get("method") or "").strip()
        if len(method) < MIN_CI_METHOD_CHARS:
            blockers.append("stat_report.ci.method missing or too short (%r): an interval without a "
                            "method is not reproducible" % method)
        level = ci.get("level")
        if level is not None:
            if not (_num(level) and 0.0 < level < 1.0):
                blockers.append("stat_report.ci.level=%r outside (0,1)" % (level,))
            elif alpha is not None and abs((1.0 - alpha) - level) > ARITH_TOL:
                blockers.append("stat_report.ci.level %.6g contradicts alpha %.6g (1-alpha = %.6g)"
                                % (level, alpha, 1.0 - alpha))

        clusters = ci.get("clusters")
        if clusters is None:
            clusters = design.get("cluster_key")
        se_method = (ci.get("se_method") or "").strip().lower()
        if clusters is not None:
            if not se_method or se_method in SE_METHODS_NAIVE:
                blockers.append("clustered data (%r) with se_method=%r: an i.i.d. standard error "
                                "understates it, use cluster_robust or cluster_bootstrap"
                                % (clusters, se_method or "absent"))
            elif se_method not in SE_METHODS_CLUSTER:
                warns.append("clustered data with unrecognised se_method=%r" % se_method)

    p = test.get("p_value")
    if p is not None:
        if not _num(p):
            blockers.append("stat_report.test.p_value is not numeric: %r" % (p,))
        elif p < 0.0 or p > 1.0:
            blockers.append("stat_report.test.p_value=%s outside [0,1]: arithmetic impossibility"
                            % _fmt(p))

    df = test.get("df")
    if _num(df):
        dtype = (design.get("type") or "").strip().lower()
        n = design.get("n")
        groups = design.get("groups")
        cov = design.get("covariates")
        expect_df = None
        if dtype in ("two_sample", "two-sample", "independent"):
            n1, n2 = design.get("n1"), design.get("n2")
            if _num(n1) and _num(n2):
                expect_df = n1 + n2 - 2
        elif dtype in ("paired", "paired_sample"):
            if _num(n):
                expect_df = n - 1
        elif dtype in ("one_way_anova", "anova"):
            if _num(n) and _num(groups):
                expect_df = n - groups
        elif dtype == "ancova":
            if _num(n) and _num(groups):
                expect_df = n - groups - (cov if _num(cov) else 1)
        elif dtype in ("regression", "ols"):
            preds = design.get("predictors")
            if _num(n) and _num(preds):
                expect_df = n - preds - 1

        if expect_df is None:
            if not dtype:
                warns.append("stat_report.test.df=%s without design.type: df cannot be recomputed"
                             % _fmt(df))
            else:
                warns.append("stat_report.test.df=%s but design.type=%r lacks the counts to "
                             "recompute it" % (_fmt(df), dtype))
        elif abs(df - expect_df) > ARITH_TOL:
            blockers.append("design.type=%s implies df=%s, report claims df=%s: degrees of freedom "
                            "do not follow from the design"
                            % (dtype, _fmt(expect_df), _fmt(df)))
        else:
            notes.append("df=%s recomputed from design.type=%s" % (_fmt(df), dtype))

    mde = rep.get("mde_abs")
    if _num(mde) and _num(point) and _num(p) and alpha is not None:
        if abs(point) < mde and p < alpha:
            blockers.append("|effect|=%s is below mde_abs=%s yet p=%s < alpha=%s: the test cannot "
                            "resolve an effect this small, so the significance is not about it"
                            % (_fmt(abs(point)), _fmt(mde), _fmt(p), _fmt(alpha)))
        elif abs(point) >= mde and p >= alpha:
            warns.append("|effect|=%s exceeds mde_abs=%s but p=%s is not significant: check power "
                         "before concluding" % (_fmt(abs(point)), _fmt(mde), _fmt(p)))

    if alpha is not None:
        mult = rep.get("multiplicity") or c.get("multiplicity") or {}
        method = (mult.get("method") or "none").lower()
        n_tests = mult.get("n_tests")
        adj = mult.get("alpha_adjusted")
        if method == "bonferroni":
            if not _num(n_tests) or n_tests < 1:
                warns.append("multiplicity.method=bonferroni without n_tests: adjusted alpha not "
                             "checkable")
            else:
                expect = alpha / n_tests
                if _num(adj):
                    if abs(adj - expect) > max(1e-9, 1e-3 * expect):
                        blockers.append("alpha_adjusted=%s but alpha/n_tests=%s"
                                        % (_fmt(adj), _fmt(expect)))
                    else:
                        notes.append("bonferroni alpha_adjusted=%s matches alpha/n_tests"
                                     % _fmt(adj))
                else:
                    warns.append("multiplicity.method=bonferroni without alpha_adjusted")


def lint_docs(root):
    """Flag assertions that carry a verdict word but no source.

    Two false-positive classes are excluded on purpose:
      - text inside fenced code blocks or inline code spans (a doc that *lists* the banned
        words, like the protocol spec itself, must not flag itself)
      - the phrase wrapped in quotes/brackets (「基本成立」), which is a mention, not an assertion
    """
    hits = []
    if not root or not os.path.isdir(root):
        return hits
    fence = re.compile(r"^\s*(```|~~~)")
    quoted = re.compile(r"[「『\"'`]%s[」』\"'`]")
    for dp, dirs, names in os.walk(root):
        dirs[:] = [d for d in dirs if d not in (".git", ".lake", "node_modules", ".frontier-watch", ".github")]
        for n in names:
            if not n.lower().endswith((".md", ".txt")):
                continue
            p = os.path.join(dp, n)
            try:
                text = open(p, encoding="utf-8", errors="replace").read()
            except OSError:
                continue
            lines = text.splitlines()
            in_fence = False
            for i, raw in enumerate(lines):
                if fence.match(raw):
                    in_fence = not in_fence
                    continue
                if in_fence:
                    continue
                line = re.sub(r"`[^`]*`", "", raw)
                nxt = re.sub(r"`[^`]*`", "", lines[i + 1] if i + 1 < len(lines) else "")
                for b in BANNED:
                    pattern = quoted.pattern % re.escape(b)
                    if b in line:
                        if not re.search(pattern, raw) and "http" not in line:
                            hits.append((os.path.relpath(p, root), i + 1, b, "line"))
                        continue
                    # 真正的跨行断词：本行以短语前半截结尾、下一行以前半截之后开始
                    if "http" in line or "http" in nxt:
                        continue
                    for k in range(1, len(b)):
                        if line.rstrip().endswith(b[:k]) and nxt.lstrip().startswith(b[k:]):
                            hits.append((os.path.relpath(p, root), i + 1, b, "cross-line"))
                            break
    return hits


Q_BASE = {"id": "q-base", "kind": "quant_claim", "evidence": "docs/x.md", "value": 1.0,
          "unit": "x", "reconciled": True, "deviation_pct": 1.0, "tolerance_pct": 5.0,
          "can_be_quoted": False, "source_date": "2026-12-01"}


class _Drop:
    def __repr__(self):
        return "<DROP>"


_DROP = _Drop()


def self_test():
    """Offline assertions for the source_date precision matrix (no git, no network)."""
    ok, fail = 0, []

    def expect(name, cond):
        nonlocal ok
        if cond:
            ok += 1
        else:
            fail.append(name)

    def q(**kw):
        c = dict(Q_BASE)
        for k, v in kw.items():
            if v is _DROP:
                c.pop(k, None)
            else:
                c[k] = v
        return check_quant(c, None)

    def w(res, needle):
        return any(needle in x for x in res[1])

    def b(res, needle):
        return any(needle in x for x in res[0])

    def n(res, needle):
        return any(needle in x for x in res[2])

    expect("S1 day date is silent", not w(q(), "source_date") and not b(q(), "source_date"))
    expect("S2 month without precision warns",
           w(q(source_date="2026-12"), "without source_date_precision"))
    _s3 = q(source_date="2026-12", source_date_precision="month",
            source_date_note="ledger records the month only")
    expect("S3 month declared with note is a note",
           n(_s3, "month precision") and not w(_s3, "source_date") and not b(_s3, "source_date"))
    expect("S3b month declared blocks no claim",
           not b(q(source_date="2026-12", source_date_precision="month", source_date_note="ledger month"), "source_date"))
    expect("S4 month declared without note warns",
           w(q(source_date="2026-12", source_date_precision="month"), "without source_date_note"))
    expect("S5 month declared as day blocked",
           b(q(source_date="2026-12", source_date_precision="day"), "cannot be more precise"))
    expect("S6 day declared as month is a downgrade note",
           n(q(source_date="2026-12-01", source_date_precision="month"), "downgraded on purpose"))
    expect("S7 year declared as day blocked",
           b(q(source_date="2026", source_date_precision="day"), "cannot be more precise"))
    _s8 = q(source_date="2026", source_date_precision="year", source_date_note="annual report")
    expect("S8 year declared with note is a note",
           n(_s8, "year precision") and not w(_s8, "source_date") and not b(_s8, "source_date"))
    expect("S9 non-ISO date warns", w(q(source_date="2026/12/01"), "not ISO"))
    expect("S10 missing date warns", w(q(source_date=_DROP), "source_date missing"))
    expect("S11 unknown precision enum blocked",
           b(q(source_date="2026-12", source_date_precision="week"), "not in"))
    expect("S12 explicit day precision is silent",
           not w(q(source_date_precision="day"), "source_date") and not n(q(source_date_precision="day"), "precision"))
    expect("S13 blank note is treated as missing",
           w(q(source_date="2026-12", source_date_precision="month", source_date_note="   "),
             "without source_date_note"))
    expect("S15 endpoint fields without form blocked",
           b(q(lower=1.18, upper=1.26, value=1.26), "without form"))
    expect("S16 form=range accepted and not directional",
           not b(q(form="range", lower=1.18, upper=1.26, value=1.26), "form=range")
           and n(q(form="range", lower=1.18, upper=1.26, value=1.26), "carry no direction"))
    expect("S17 form=range reversed endpoints blocked",
           b(q(form="range", lower=1.26, upper=1.18, value=1.2), "out of order"))
    expect("S18 form=range with delta blocked (no direction)",
           b(q(form="range", lower=1.18, upper=1.26, value=1.2, delta_pct=6.78), "no direction"))
    expect("S19 form=range value outside blocked",
           b(q(form="range", lower=1.18, upper=1.26, value=1.3), "outside"))
    expect("S20 form=pair missing endpoint blocked",
           b(q(form="pair", **{"from": 1.5}), "requires both"))
    expect("S21 form=pair delta recomputed",
           n(q(form="pair", **{"from": 1.5, "to": 1.27}, value=1.27, unit="PUE",
               delta_pct=15.3, delta_formula="(from-to)/from", delta_metric="PUE"), "recomputed")
           and not b(q(form="pair", **{"from": 1.5, "to": 1.27}, value=1.27, unit="PUE",
                       delta_pct=15.3, delta_formula="(from-to)/from", delta_metric="PUE"), "delta:"))
    expect("S22 form=pair wrong delta blocked",
           b(q(form="pair", **{"from": 1.5, "to": 1.27}, value=1.27, unit="PUE",
               delta_pct=20.0, delta_formula="(from-to)/from", delta_metric="PUE"), "declared"))
    expect("S23 form=pair delta without formula blocked",
           b(q(form="pair", **{"from": 1.5, "to": 1.27}, value=1.27, delta_pct=15.3), "together"))
    expect("S24 form=pair from==to blocked",
           b(q(form="pair", **{"from": 1.2, "to": 1.2}, value=1.2), "must differ"))
    expect("S25 unknown form blocked",
           b(q(form="interval", lower=1.0, upper=2.0, value=1.5), "not in"))
    expect("S26 form=pair value not an endpoint blocked",
           b(q(form="pair", **{"from": 1.5, "to": 1.27}, value=1.4), "neither endpoint"))
    expect("S27 form=pair from=0 with delta blocked",
           b(q(form="pair", **{"from": 0.0, "to": -1.0}, value=-1.0, unit="PUE", delta_pct=0.0,
               delta_formula="(to-from)/from", delta_metric="PUE"), "undefined"))
    expect("S29 form=pair delta without delta_metric blocked",
           b(q(form="pair", **{"from": 1.45, "to": 1.18}, value=1.18, unit="PUE",
               delta_pct=18.6, delta_formula="(from-to)/from"), "delta_metric"))
    expect("S30 delta_metric mismatching unit warns",
           w(q(form="pair", **{"from": 1.45, "to": 1.18}, value=1.18, unit="PUE",
               delta_pct=18.6, delta_formula="(from-to)/from", delta_metric="throughput"),
             "does not appear in unit"))
    expect("S31 delta_metric matching unit is silent",
           not w(q(form="pair", **{"from": 1.45, "to": 1.18}, value=1.18, unit="PUE",
                   delta_pct=18.6, delta_formula="(from-to)/from", delta_metric="PUE"),
                 "does not appear in unit"))
    def sr(rep, extra=None):
        c = dict(Q_BASE)
        c["stat_report"] = rep
        if extra:
            c.update(extra)
        bl, wr, nt = [], [], []
        check_stat_report(c, bl, wr, nt)
        return bl, wr, nt

    GOOD_REP = {"alpha": 0.05, "point": 2.6,
                "ci": {"method": "paired bootstrap", "level": 0.95, "lower": 1.1, "upper": 4.0},
                "test": {"name": "McNemar", "p_value": 0.03}}

    expect("S32 stat_report clean is silent", not b(sr(GOOD_REP), "") and not w(sr(GOOD_REP), ""))
    expect("S33 interval excluding its own point estimate blocks",
           b(sr({**GOOD_REP, "ci": {**GOOD_REP["ci"], "lower": 3.0, "upper": 4.0}}),
             "excludes its own point estimate"))
    expect("S34 inverted interval blocks",
           b(sr({**GOOD_REP, "ci": {"method": "bootstrap", "lower": 4.0, "upper": 1.0}}),
             "> upper"))
    expect("S35 level contradicting alpha blocks",
           b(sr({**GOOD_REP, "alpha": 0.05,
                 "ci": {**GOOD_REP["ci"], "level": 0.90}}), "contradicts alpha"))
    expect("S36 nameless interval blocks",
           b(sr({**GOOD_REP, "ci": {**GOOD_REP["ci"], "method": "CI"}}), "not reproducible"))
    expect("S37 p above 1 blocks",
           b(sr({**GOOD_REP, "test": {"name": "t", "p_value": 2.93}}), "outside [0,1]"))
    expect("S38 negative p blocks",
           b(sr({**GOOD_REP, "test": {"name": "t", "p_value": -0.1}}), "outside [0,1]"))
    expect("S39 ancova df matches n-groups-covariates",
           not b(sr({**GOOD_REP, "test": {"p_value": 0.03, "df": 116},
                     "design": {"type": "ancova", "n": 120, "groups": 3, "covariates": 1}}),
                 "degrees of freedom"))
    expect("S40 ancova df off by one blocks",
           b(sr({**GOOD_REP, "test": {"p_value": 0.03, "df": 117},
                 "design": {"type": "ancova", "n": 120, "groups": 3, "covariates": 1}}),
             "degrees of freedom"))
    expect("S41 paired df is n-1",
           not b(sr({**GOOD_REP, "test": {"p_value": 0.03, "df": 14},
                     "design": {"type": "paired", "n": 15}}), "degrees of freedom"))
    expect("S42 paired df n blocks",
           b(sr({**GOOD_REP, "test": {"p_value": 0.03, "df": 15},
                 "design": {"type": "paired", "n": 15}}), "degrees of freedom"))
    expect("S43 two_sample df is n1+n2-2",
           not b(sr({**GOOD_REP, "test": {"p_value": 0.03, "df": 16},
                     "design": {"type": "two_sample", "n1": 10, "n2": 8}}), "degrees of freedom"))
    expect("S44 one-way anova df is n-groups",
           not b(sr({**GOOD_REP, "test": {"p_value": 0.03, "df": 27},
                     "design": {"type": "one_way_anova", "n": 30, "groups": 3}}),
                 "degrees of freedom"))
    expect("S45 df without design.type only warns",
           w(sr({**GOOD_REP, "test": {"p_value": 0.03, "df": 27}}), "without design.type")
           and not b(sr({**GOOD_REP, "test": {"p_value": 0.03, "df": 27}}), "degrees of freedom"))
    expect("S46 clustered data with iid standard error blocks",
           b(sr({**GOOD_REP, "ci": {**GOOD_REP["ci"], "clusters": 42, "se_method": "iid"}}),
             "understates it"))
    expect("S47 clustered data with absent se_method blocks",
           b(sr({**GOOD_REP, "design": {"cluster_key": "repo"}}), "understates it"))
    expect("S48 cluster bootstrap passes",
           not b(sr({**GOOD_REP, "ci": {**GOOD_REP["ci"], "clusters": 42,
                                        "se_method": "cluster_bootstrap"}}), "understates it"))
    expect("S49 effect below MDE reported significant blocks",
           b(sr({**GOOD_REP, "point": 0.004, "mde_abs": 0.01,
                 "ci": {**GOOD_REP["ci"], "lower": 0.001, "upper": 0.008}}), "below mde_abs"))
    expect("S50 effect above MDE not significant warns",
           w(sr({**GOOD_REP, "point": 0.05, "mde_abs": 0.01, "test": {"p_value": 0.5},
                 "ci": {**GOOD_REP["ci"], "lower": 0.01, "upper": 0.09}}), "check power"))
    expect("S51 bonferroni alpha_adjusted matches alpha/n_tests",
           not b(sr({**GOOD_REP, "alpha": 0.05,
                     "multiplicity": {"method": "bonferroni", "n_tests": 10,
                                      "alpha_adjusted": 0.005}}), "alpha/n_tests"))
    expect("S52 bonferroni alpha_adjusted wrong blocks",
           b(sr({**GOOD_REP, "alpha": 0.05,
                 "multiplicity": {"method": "bonferroni", "n_tests": 10,
                                  "alpha_adjusted": 0.01}}), "alpha/n_tests"))
    expect("S53 bonferroni without alpha_adjusted warns",
           w(sr({**GOOD_REP, "alpha": 0.05,
                 "multiplicity": {"method": "bonferroni", "n_tests": 10}}), "without alpha_adjusted"))
    expect("S54 absent stat_report is silent", sr(None) == ([], [], []))
    expect("S55 non-object stat_report blocks",
           b(sr("CI 1.1-4.0"), "must be an object"))
    expect("S56 alpha outside (0,1) blocks",
           b(sr({**GOOD_REP, "alpha": 1.5}), "outside (0,1)"))
    expect("S57 interval without numeric bounds blocks",
           b(sr({**GOOD_REP, "ci": {"method": "bootstrap", "lower": "1.1"}}), "numeric lower/upper"))
    expect("S28 assertion count >= 50", ok + len(fail) >= 50)

    print("%s self-test: %d assertions, %d ok, %d failed" % (VERSION, ok + len(fail), ok, len(fail)))
    for f in fail:
        print("  [XX] " + f)
    if not fail:
        print("selftest: PASS")
    return 0 if not fail else 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--claims", default="protocols/claims.json")
    ap.add_argument("--docs", default=None)
    ap.add_argument("--repo", default=".", help="git root used for preregistration time checks")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--self-test", action="store_true", help="run offline assertions")
    args = ap.parse_args()

    if args.self_test:
        return self_test()

    claims = []
    if os.path.exists(args.claims):
        try:
            data = json.load(open(args.claims, encoding="utf-8"))
            claims = data.get("claims", data if isinstance(data, list) else [])
        except ValueError as e:
            sys.stderr.write("claims file is not valid JSON: %s\n" % e)
            return 3

    n_stat_claims = sum(1 for c in claims if c.get("kind") == "stat_test")
    results = []
    worst = 0
    for c in claims:
        kind = c.get("kind")
        if kind == "agent_eval":
            blockers, warns, notes = check_agent(c, args.repo)
        elif kind == "stat_test":
            blockers, warns, notes = check_stat(c, args.repo)
            declared = ((c.get("multiplicity") or {}).get("n_tests") or 0)
            if n_stat_claims > 1 and declared < n_stat_claims:
                warns.append("declares n_tests=%s but this file has %d stat_test claims: "
                             "possible unreported tests (file-drawer)" % (declared, n_stat_claims))
        elif kind == "quant_claim":
            blockers, warns, notes = check_quant(c, args.repo)
        elif kind == "general":
            blockers, warns, notes = [], ["kind=general: no protocol applies, claim is descriptive only"], []
        else:
            blockers, warns, notes = ["unknown kind: %s" % kind], [], []

        status = "unsupported" if blockers else ("supported_with_warnings" if warns else "supported")
        worst = max(worst, 2 if blockers else (1 if warns else 0))
        results.append({"id": c.get("id"), "kind": kind, "status": status,
                        "blockers": blockers, "warnings": warns, "notes": notes})

    coarse = [c.get("id") for c in claims
              if str(c.get("source_date_precision") or "").strip().lower() in ("month", "year")]

    lint = lint_docs(args.docs)
    if lint:
        worst = max(worst, 1)

    out = {"protocols": ["EVAL-005", "STAT-006"], "version": VERSION, "n_claims": len(claims),
           "results": results,
           "coarse_source_date_claims": coarse,
           "doc_lint": [{"file": f, "line": l, "phrase": p, "kind": k} for f, l, p, k in lint],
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
            for nt in r["notes"]:
                print("    note:    " + nt)
        if coarse:
            print("\ncoarse source_date (precision declared, citable coarser than day): %s"
                  % ", ".join(str(x) for x in coarse))
        if lint:
            print("\ndoc lint (%d):" % len(lint))
            for f, l, p, k in lint:
                print("    %s:%d  '%s' without source (%s)" % (f, l, p, k))
        print("\nverdict: " + out["verdict"])
    return worst


if __name__ == "__main__":
    sys.exit(main())
