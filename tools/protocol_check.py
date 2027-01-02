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
  7. proportion arithmetic - when a ledger gives k of n, the rate, the complement and the quoted
     interval become recomputable; SR9-SR11 check exactly that, on the shape 54 of the 54 real
     claims actually use (none of them was registered as stat_test)
  8. clustered se on design - v0.4.7 honours design.se_method as well as ci.se_method; the point
     is that SR5 only runs once clustering is declared, so undeclared clustering passes silently
     (see docs/108 and OBS-006)
  9. threshold test - v0.4.8 recomputes a one-sided test against a declared threshold p0 (SR12).
     This is the shape the audit ledgers actually report -- measured X against the pre-registered
     criterion Y -- and it was the only place where a p-value was quoted with no way to check it.
     An exact binomial p is recomputable; a normal approximation must not be labelled exact
     (60/60 against p0=0.90 is p=0.001797 exact, p=0.004912 approximated -- a factor of 2.7)
 10. graded distribution - v0.4.9 makes a level table arithmetic (D1-D6): the declared count of
     each level, the ids listed under it, the total and the universe have to agree with each
     other. A ledger may acknowledge a known inconsistency, but only by naming which checks it
     expects to fail -- otherwise the acknowledgement would be a blanket exemption
 11. independence sensitivity - v0.4.10 does not require a cluster-robust standard error, it asks what
     the result depends on (SR13): given n observations in g units, the critical within-unit
     correlation rho* is closed-form, and a conclusion that only survives below rho=0.08 is weaker
     than one that survives below 0.5 -- the number belongs in the ledger, not in a footnote
12. empirical independence - v0.4.13 stops treating rho as an assumption whenever the ledger has
     the per-cluster counts (IC6-IC10): the design effect, the cluster-robust standard error and
     the observed within-unit correlation are recomputed from the rows themselves, and an
     icc_assumed below the observed value warns because that sensitivity is optimistic. IC11 then
     makes the choice of caliber explicit: when one side says "significant" under i.i.d. and
     "not significant" under cluster-robust, the ledger may not simply quote the friendlier one --
     independence.compare.caliber has to say which one is being reported, and why if it is i.i.d.

13. absent source date - v0.4.14 stops treating a missing date as background noise:
    a quant_claim may carry no date, but only if the claim itself says why (source_date_absent_reason,
    >= 20 chars). A repo-level note that explains the gap does not count as a claim-level declaration.

14. evidence targets - v0.4.15 asks whether the cited file is in the repository at all:
    evidence used to be checked only for being a non-empty string, and evidence_extra had no
    reader. claim_status, when declared, must be one of the four states - there is no fifth.

15. withdrawal reaches the document - v0.4.20 asks where a withdrawal is written. A claim marked
    unaccepted/revoked is a statement that must not be repeated; the ledger holding that mark is
    not the page anyone reads, the evidence file is. If that file never names the claim, the
    retracted sentence stands as written and the withdrawal exists only for machines. Scope was
    measured first: of 59 registered claims exactly one is retracted, while 18 carry
    can_be_quoted=false and 17 of those are quoting limits on claims nobody withdrew -- so the
    check reads the state, not the quoting flag.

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
# v0.4.21: units that are present but say nothing. Deleting `unit` was already a blocker
# (required list); leaving it as an empty string passed every check, which the mutation run
# in docs/129 measured: 50 of 59 real claims carry a unit, and 49 of those 50 mutants left
# the verdict untouched. The list is ASCII placeholders only - Chinese "无量纲" is a real
# statement, not a placeholder, so it stays outside the table.
UNIT_PLACEHOLDERS = ["", "-", "--", "n/a", "na", "none", "null", "unknown", "tbd", "todo", "?"]

# v0.4.17: four false-positive classes the word list never handled. Measured first: all eight
# doc_lint hits across the 13 repos were one word (已验证) and none of them was a sourceless
# assertion -- three said the opposite ("不得当已验证能力引用"), two quoted the object under audit
# or the pre-registration, two gave the source as an inline code path, one wrapped the phrase in a
# whole-sentence quote. Discrimination was 0/8, so the rule was producing noise, not signal.
NEGATORS = ("不得", "不可", "不能", "禁止", "不应", "不宜", "勿", "称不上", "算不上", "不是")
CODE_PATH = re.compile(r"`[^`]*[\w\-./]+\.(?:json|csv|md|py|txt|ya?ml)`")
REF_LINE = re.compile(r"[\w\-./]+\.(?:md|csv|json|py|txt|ya?ml):\d+")
SPAN = re.compile(r"[「『\"'\u201c]([^「」『』\"'\u201d]{4,})[」』\"'\u201d]")
PREREG = re.compile(r"prereg", re.I)


def _negated(line, word):
    """The word sits inside a prohibition, e.g. 不得当已验证能力引用."""
    idx = line.find(word)
    if idx < 0:
        return False
    return any(n in line[max(0, idx - 8):idx] for n in NEGATORS)


def _in_span(line, word):
    """The word sits inside a quotation of four or more characters: a mention, not an assertion."""
    for m in SPAN.finditer(line):
        if word in m.group(1):
            return True
    return False
Z = 1.959963985
VERSION = "v0.4.21"
# 精度等级：声明只能比日期更粗，不能更细。粗精度是合法结论，缺声明不是。
DATE_PRECISION = {"year": 1, "month": 2, "day": 3}
ABSENT_REASON_MIN = 20       # absent date: the claim itself must say why, a repo note does not count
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

    unit = c.get("unit")
    if not isinstance(unit, str):
        warns.append("unit=%r is not a string: the unit has to be written down, not inferred" % (unit,))
    elif unit.strip().lower() in UNIT_PLACEHOLDERS:
        warns.append("unit=%r carries nothing: the unit is the number's object identity (OBS-002), "
                     "an empty one cannot be told apart from a dimensionless quantity; write the "
                     "unit, or the ratio the figure is measured against" % (unit,))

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
                            if float(a) == 0.0:
                                warns.append("form=pair from=0 with no delta_pct: a relative change is "
                                    "undefined and the magnitude is left out entirely (OBS-003)")
                            else:
                                _fwd = (float(a) - float(z)) / float(a) * 100.0
                                warns.append("form=pair %r->%r declares both ends but no delta_pct. The "
                                    "arithmetic would give %.4f%% from-to (or %.4f%% the other way), but that "
                                    "number is not in the source unless the source states it, and a same-looking "
                                    "figure may belong to a different quantity -- which is why delta_metric "
                                    "exists. Leaving the delta out is what lets a reader quote one side only "
                                    "(OBS-003): declare delta_pct with delta_formula and delta_metric only when "
                                    "the source states the magnitude" % (a, z, _fwd, -_fwd))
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
    _absent = str(c.get("source_date_absent_reason") or "").strip()
    if sd and _absent:
        warns.append("source_date=%r present together with source_date_absent_reason: the claim says "
                     "both that it has a date and that it has none" % (sd,))
    if not sd:
        if c.get("kind") == "general":
            warns.append("source_date missing: a figure without a date cannot age")
        elif len(_absent) >= ABSENT_REASON_MIN:
            notes.append("source_date absent, reason declared (%d chars): the figure cannot be aged "
                         "or compared across time until a date is found" % len(_absent))
            if c.get("can_be_quoted") is True:
                warns.append("can_be_quoted=true with no source_date: the claim may be quoted but "
                             "the quotation cannot say when the figure held; cite the reason or "
                             "downgrade can_be_quoted until a date exists")
        else:
            blockers.append("quant_claim without source_date and without source_date_absent_reason "
                            "(>= %d chars): a number needs a date to age; if the evidence carries no "
                            "date, say on the claim what the evidence does give and why no date "
                            "exists, a repo-level note is not a claim-level declaration"
                            % ABSENT_REASON_MIN)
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

    check_proportion(c, blockers, warns, notes)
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
    check_stat_report(c, blockers, warns, notes, root)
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


# ---------------------------------------------------------------- proportion

CI_ROUND_TOL = 0.15          # 自述区间按一位小数（百分点）舍入
PROP_METHODS = ("wilson", "normal", "agresti-coull", "clopper-pearson")


def wilson_ci(k, n, z=Z):
    """Wilson score interval in percentage points."""
    p = float(k) / n
    d = 1.0 + z * z / n
    center = (p + z * z / (2.0 * n)) / d
    half = z / d * math.sqrt(p * (1.0 - p) / n + z * z / (4.0 * n * n))
    return max(0.0, center - half) * 100.0, min(1.0, center + half) * 100.0


def normal_ci(k, n, z=Z):
    """Wald interval in percentage points."""
    p = float(k) / n
    half = z * math.sqrt(max(p * (1.0 - p), 0.0) / n)
    return max(0.0, p - half) * 100.0, min(1.0, p + half) * 100.0


def agresti_coull_ci(k, n, z=Z):
    """Agresti-Coull interval in percentage points."""
    nn = n + z * z
    p = (k + z * z / 2.0) / nn
    half = z * math.sqrt(p * (1.0 - p) / nn)
    return max(0.0, p - half) * 100.0, min(1.0, p + half) * 100.0


def check_proportion(c, blockers, warns, notes):
    """A count that is also a rate: k of n, with the interval it claims.

    This is the shape most of the audit ledgers actually use -- rate + base count +
    quoted interval -- and it was being registered as a bare quant_claim, which left
    the k/n relation and the interval uncheckable. Three things become arithmetic once
    k and n are declared:
      SR9  k/n relation: 0 <= k <= n, and the declared value must be that rate
           (or its complement, but it has to say which)
      SR10 the interval must contain the rate it belongs to, inside [0, 100]; ci_on says
           which one the interval is about, because a complement (98.6% non-disclosure)
           and its rate (1.4% disclosure) do not share an interval
      SR11 if a closed-form method is named, the interval is recomputable; if the
           numbers disagree, the label is wrong
    Rounding tolerance is 0.15 percentage points: the ledgers quote one decimal.
    """
    prop = c.get("proportion")
    if not prop:
        return
    if not isinstance(prop, dict):
        blockers.append("proportion must be an object")
        return

    k, n = prop.get("k"), prop.get("n")
    if not (_num(k) and _num(n)):
        blockers.append("proportion without numeric k and n: a rate without its base count "
                        "cannot be recomputed")
        return
    if n <= 0:
        blockers.append("proportion.n=%s: base count must be positive" % _fmt(n))
        return
    if k < 0 or k > n:
        blockers.append("proportion.k=%s outside [0, n=%s]" % (_fmt(k), _fmt(n)))
        return
    if abs(k - round(k)) > 1e-9:
        blockers.append("proportion.k=%s is not an integer count" % _fmt(k))

    rate = float(k) / n * 100.0
    mapping = (prop.get("maps_to_value") or "").strip().lower()
    value = c.get("value")
    point = None
    if mapping == "complement":
        point = 100.0 - rate
    elif mapping in ("direct", "same"):
        point = rate
    elif mapping:
        blockers.append("proportion.maps_to_value=%r: must be 'direct' or 'complement'" % mapping)
    else:
        warns.append("proportion without maps_to_value: cannot tell whether value is the rate "
                     "or its complement (k/n = %s%%)" % ("%.4f" % rate))

    if point is not None and _num(value):
        if abs(value - point) > CI_ROUND_TOL:
            blockers.append("proportion %s/%s gives %s%%, but value=%s%% (%s)"
                            % (_fmt(k), _fmt(n), "%.4f" % point, _fmt(value),
                               "complement of the rate" if mapping == "complement" else "rate"))
        else:
            notes.append("proportion %s/%s = %.4f%% matches value=%s%% (%s)"
                         % (_fmt(k), _fmt(n), rate, _fmt(value), mapping or "unmapped"))
    elif point is not None and not _num(value):
        warns.append("proportion declared without a value to check against")

    ci = prop.get("ci95")
    method = (prop.get("ci_method") or "").strip().lower()
    if ci is None:
        if method:
            warns.append("proportion.ci_method=%r but no ci95 to compare with" % method)
        return
    if not (isinstance(ci, (list, tuple)) and len(ci) == 2 and _num(ci[0]) and _num(ci[1])):
        blockers.append("proportion.ci95 must be [lower, upper] in percentage points")
        return
    lo, hi = float(ci[0]), float(ci[1])
    if lo > hi:
        blockers.append("proportion.ci95 lower %s > upper %s" % (_fmt(lo), _fmt(hi)))
        return
    if lo < 0.0 or hi > 100.0:
        blockers.append("proportion.ci95 [%s, %s] outside [0, 100] percentage points"
                        % (_fmt(lo), _fmt(hi)))
    ci_on = (prop.get("ci_on") or "rate").strip().lower()
    ci_point = point
    if ci_on == "rate":
        ci_point = rate
    elif ci_on == "complement":
        ci_point = 100.0 - rate
    elif ci_on != "value":
        blockers.append("proportion.ci_on=%r: must be 'rate', 'complement' or 'value'" % ci_on)
        ci_point = rate
    if ci_point is not None and not (lo - CI_ROUND_TOL <= ci_point <= hi + CI_ROUND_TOL):
        blockers.append("proportion.ci95 [%s, %s] excludes the estimate it belongs to (%s = %.4f%%)"
                        % (_fmt(lo), _fmt(hi), ci_on, ci_point))

    if method not in PROP_METHODS:
        if method:
            warns.append("proportion.ci_method=%r is not closed-form here: only containment "
                         "checked, the interval itself is not recomputable" % method)
        else:
            warns.append("proportion.ci95 without ci_method: interval not recomputable")
        return

    if method == "wilson":
        exp = wilson_ci(k, n)
    elif method == "normal":
        exp = normal_ci(k, n)
    elif method == "agresti-coull":
        exp = agresti_coull_ci(k, n)
    else:  # clopper-pearson
        if k == n:
            exp = ((0.05 ** (1.0 / n)) * 100.0, 100.0)
        elif k == 0:
            exp = (0.0, (1.0 - 0.05 ** (1.0 / n)) * 100.0)
        else:
            warns.append("proportion.ci_method=clopper-pearson with 0<k<n needs a Beta quantile: "
                         "only containment checked")
            return

    if abs(lo - exp[0]) > CI_ROUND_TOL or abs(hi - exp[1]) > CI_ROUND_TOL:
        blockers.append("proportion.ci_method=%s recomputes to [%.3f, %.3f]%% but the ledger "
                        "quotes [%s, %s]%%: the label does not match the arithmetic"
                        % (method, exp[0], exp[1], _fmt(lo), _fmt(hi)))
    else:
        notes.append("proportion.ci95 recomputed as %s [%.3f, %.3f]%%" % (method, exp[0], exp[1]))


# ------------------------------------------------------- threshold test (SR12)

P0_EXACT = ("exact_binomial", "binomial_exact", "exact", "binomial", "fisher_exact")
P0_APPROX = ("normal_approx", "normal", "z", "wald", "asymptotic")
P0_TOL = 0.05                # 精确二项 p 值按「两三位有效数字」写法留的余量


def binom_tail(k, n, p0):
    """Exact one-sided binomial tail: P(X>=k) when k/n > p0, P(X<=k) when k/n < p0."""
    k, n = int(round(k)), int(round(n))
    if k > n * p0:
        lo, hi = k, n
    else:
        lo, hi = 0, k
    logs = []
    for i in range(lo, hi + 1):
        logs.append(math.lgamma(n + 1) - math.lgamma(i + 1) - math.lgamma(n - i + 1)
                    + i * math.log(p0) + (n - i) * math.log(1.0 - p0))
    if not logs:
        return None
    m = max(logs)
    return math.exp(m) * sum(math.exp(x - m) for x in logs)


def check_threshold_test(c, blockers, warns, notes):
    """SR12: a one-sided test against a declared threshold.

    Audit ledgers mostly report "measured X against the pre-registered criterion Y". Once
    the threshold p0 and the counts are declared, three things stop being prose:
      SR12a p0 must be a rate in (0, 1); a threshold outside that range is not a threshold
      SR12b when point is the difference against p0, the difference interval must exclude 0;
            an interval containing 0 means the threshold is not rejected, so the claim cannot
            be read as "better than Y"
      SR12c with method=exact_binomial the one-sided p is recomputable exactly; a normal
            approximation labelled exact is off by a factor of 2-3 at small n
    Nothing here judges whether the threshold is the right threshold.
    """
    rep = c.get("stat_report")
    if not isinstance(rep, dict):
        return
    test = rep.get("test")
    if not isinstance(test, dict):
        return
    p0 = test.get("p0")
    if p0 is None:
        return
    if not (_num(p0) and 0.0 < p0 < 1.0):
        blockers.append("stat_report.test.p0=%r outside (0,1): a threshold must be a rate" % (p0,))
        return

    method = str(test.get("method") or "").strip().lower()
    k, n = test.get("k"), test.get("n")
    counts_ok = _num(k) and _num(n) and n > 0 and 0 <= k <= n
    if not counts_ok:
        if k is not None or n is not None:
            blockers.append("stat_report.test.k=%r / n=%r: counts must satisfy 0 <= k <= n with n > 0"
                            % (k, n))
            return
        warns.append("stat_report.test.p0=%s without k and n: the p-value against it is not "
                     "recomputable" % _fmt(p0))
        return

    rate = float(k) / n
    point = _point_of(c, rep)
    ci = rep.get("ci") or {}
    lo, hi = ci.get("lower"), ci.get("upper")
    diff = (rate - p0) * 100.0
    diff_shaped = _num(point) and abs(point - diff) <= CI_ROUND_TOL
    if _num(point) and not diff_shaped:
        warns.append("point=%s is not the difference against p0 (that would be %s): "
                     "threshold containment not checked" % (_fmt(point), "%.4f" % diff))
    elif diff_shaped and _num(lo) and _num(hi):
        if lo - CI_ROUND_TOL <= 0.0 <= hi + CI_ROUND_TOL:
            blockers.append("difference interval [%s, %s] contains 0: p0=%s is not rejected at the "
                            "declared level, so the result cannot be read as better than the "
                            "threshold" % (_fmt(lo), _fmt(hi), _fmt(p0)))
        else:
            notes.append("difference vs p0=%s is %s pp, interval [%s, %s] excludes 0"
                         % (_fmt(p0), "%.4f" % diff, _fmt(lo), _fmt(hi)))

    p_rep = test.get("p_value")
    p_exact = binom_tail(k, n, p0)
    if method in P0_EXACT:
        if not _num(p_rep):
            warns.append("test.method=exact_binomial without p_value: nothing to compare the "
                         "recomputed %s against" % ("%.6g" % p_exact))
        elif p_exact is None:
            warns.append("test p-value not recomputable for k=%s n=%s p0=%s" % (_fmt(k), _fmt(n), _fmt(p0)))
        elif abs(p_rep - p_exact) > max(1e-12, P0_TOL * abs(p_exact)):
            blockers.append("p_value=%s disagrees with the exact one-sided binomial tail %s "
                            "(%s/%s vs p0=%s): an exact test is arithmetic"
                            % ("%.6g" % p_rep, "%.6g" % p_exact, _fmt(k), _fmt(n), _fmt(p0)))
        else:
            notes.append("exact one-sided p=%s recomputed for %s/%s vs p0=%s"
                         % ("%.6g" % p_exact, _fmt(k), _fmt(n), _fmt(p0)))
    elif method in P0_APPROX:
        warns.append("test.method=%s: the p-value is an approximation; the exact one-sided value "
                     "is %s (the quoted p is x%.2f it)"
                     % (method, "%.6g" % p_exact,
                        (p_rep / p_exact) if _num(p_rep) and p_exact else 0.0))
    elif _num(p_rep):
        warns.append("test.p_value given without test.method: cannot tell an exact tail from an "
                     "approximation (the exact value here is %s)" % ("%.6g" % p_exact))


# -------------------------------------------------- graded distribution (D1-D6)

DIST_CODES = ("D1", "D2", "D3", "D4", "D5", "D6")




# --------------------------------------- evidence targets and claim status (v0.4.15)

CLAIM_STATUSES = ("accepted", "provisional", "unaccepted", "revoked")


def _target_ok(root, path):
    """Return (ok, why) for one evidence target string."""
    s = str(path).strip()
    if not s:
        return False, "empty"
    if re.match(r"^https?://", s):
        return True, "url"
    if not root:
        return True, "unchecked"
    if not os.path.exists(os.path.join(root, s)):
        return False, "missing"
    return True, "present"


def check_evidence_targets(c, root, blockers, warns, notes):
    """EV1 evidence and evidence_extra must point at files that exist in the repository.

    Until v0.4.15 the gate only asked whether `evidence` was a non-empty string. A path to a
    file that is not in the repository passed every check, so everything stacked on top of it
    was unfalsifiable. `evidence_extra` (added in v0.4.13) had no reader at all.
    """
    targets = []
    ev = c.get("evidence")
    if isinstance(ev, str):
        targets.append(("evidence", ev))
    extra = c.get("evidence_extra")
    if extra is not None:
        items = extra if isinstance(extra, list) else [extra]
        for x in items:
            targets.append(("evidence_extra", x))
    for field, val in targets:
        ok, why = _target_ok(root, val)
        if ok:
            if why == "present":
                notes.append("%s=%r found in the repository" % (field, str(val)))
            continue
        if why == "empty":
            blockers.append("%s must be a non-empty path or URL" % field)
        elif why == "missing":
            blockers.append("%s=%r is not in the repository: an evidence file nobody can open "
                            "cannot support a claim" % (field, str(val)))


RETRACTED_STATES = ("unaccepted", "revoked")


def check_retraction_marked(c, root, blockers, warns, notes):
    """EV6 a claim that must not be quoted has to say so where its evidence is read.

    Scope is claim_status=unaccepted/revoked, deliberately not can_be_quoted=false. Measured
    first: of 59 registered claims, 18 are unquotable but only 1 is retracted, and 17 of those
    18 are quoting limits on claims nobody has withdrawn. Requiring an id marker for the 17
    would demand a convention the repos never agreed to, and the first draft that did so flipped
    three repos from pass to pass_with_warnings on that alone.
    """
    state = str(c.get("claim_status") or "").strip().lower()
    if state not in RETRACTED_STATES:
        return
    ev = c.get("evidence")
    if not isinstance(ev, str) or "://" in ev or not root:
        return
    path = os.path.join(root, ev.replace("/", os.sep))
    if not os.path.isfile(path):
        return
    try:
        text = open(path, encoding="utf-8", errors="replace").read()
    except OSError:
        notes.append("evidence=%r could not be read for a withdrawal mark" % ev)
        return
    cid = str(c.get("id") or "")
    if cid and cid in text:
        notes.append("%s is marked in %s, where a reader will see it" % (state, ev))
        return
    warns.append("%s but %s never names %r: the sentence a reader sees still stands, and the "
                 "withdrawal exists only in the ledger" % (state, ev, cid))


def check_claim_meta(c, blockers, warns, notes):
    """EV2 claim_status, when declared, must be one of the four states."""
    st = c.get("claim_status")
    if st is None:
        return
    s = str(st).strip().lower()
    if s not in CLAIM_STATUSES:
        blockers.append("claim_status=%r not in %s: there is no fifth state, a claim cannot be "
                        "basically true" % (st, CLAIM_STATUSES))
    else:
        notes.append("claim_status=%s declared" % s)

def check_distribution(c, blockers, warns, notes):
    """A level table is arithmetic: counts, ids, total and universe must agree.

    Shape (from semi-equip-audit docs/RESULTS.md §2):

        | R0 x5 | S-02/03/05/07/08/09 中的 6 条 ... |

    The row says 5 and lists 6 ids, and the four rows add up to 10 while the section
    heading says 11. None of that needs a domain opinion -- it is counting.

      D1 each level's declared count equals the number of ids listed under it
      D2 the sum of declared counts equals the declared denominator
      D3 the sum of listed ids equals the declared denominator
      D4 no id appears under two levels
      D5 no level name appears twice
      D6 if a universe is declared, the listed ids are exactly that set (no gap, no extra)

    D2 and D3 are deliberately separate: a table can add up by ids while its counts do not
    add up (that is exactly the semi-equip case, 6+3+1+1=11 against 5+3+1+1=10).
    """
    dist = c.get("distribution")
    if dist is None:
        return
    if not isinstance(dist, dict):
        blockers.append("distribution must be an object")
        return

    den = dist.get("denominator")
    if not (_num(den) and den > 0 and abs(den - round(den)) < 1e-9):
        blockers.append("distribution.denominator=%r: the declared total must be a positive integer"
                        % (den,))
        return
    den = int(round(den))
    if not dist.get("denominator_source"):
        warns.append("distribution.denominator given without denominator_source: the total cannot "
                     "be traced back to a line")

    levels = dist.get("levels")
    if not (isinstance(levels, list) and levels):
        blockers.append("distribution.levels must be a non-empty list")
        return

    violations = []          # (code, message)

    seen_levels = {}
    seen_ids = {}
    sum_count = 0
    sum_ids = 0
    parsed = []
    for idx, lv in enumerate(levels):
        if not isinstance(lv, dict):
            blockers.append("distribution.levels[%d] must be an object" % idx)
            return
        name = str(lv.get("level") or "").strip()
        if not name:
            blockers.append("distribution.levels[%d] without a level name" % idx)
            return
        cnt = lv.get("count")
        ids = lv.get("ids")
        if not (_num(cnt) and cnt >= 0 and abs(cnt - round(cnt)) < 1e-9):
            blockers.append("distribution.levels[%d].count=%r: a level count must be a "
                            "non-negative integer" % (idx, cnt))
            return
        if not (isinstance(ids, list) and all(isinstance(x, str) and x.strip() for x in ids)):
            blockers.append("distribution.levels[%d].ids must be a list of non-empty strings; "
                            "a count with no ids cannot be checked against anything" % idx)
            return
        cnt = int(round(cnt))
        ids = [x.strip() for x in ids]
        parsed.append((name, cnt, ids, lv.get("source_line")))
        sum_count += cnt
        sum_ids += len(ids)
        if name in seen_levels:
            violations.append(("D5", "level name %r appears twice (levels %d and %d)"
                               % (name, seen_levels[name], idx)))
        else:
            seen_levels[name] = idx
        if cnt != len(ids):
            violations.append(("D1", "level %s declares %d but lists %d ids (%s)"
                               % (name, cnt, len(ids), ", ".join(ids))))
        for x in ids:
            if x in seen_ids:
                violations.append(("D4", "id %s appears under both %s and %s"
                                   % (x, seen_ids[x], name)))
            else:
                seen_ids[x] = name

    if sum_count != den:
        violations.append(("D2", "declared counts add up to %d but the denominator is %d "
                           "(%s)" % (sum_count, den,
                                     " + ".join("%d" % p[1] for p in parsed))))
    if sum_ids != den:
        violations.append(("D3", "listed ids add up to %d but the denominator is %d"
                           % (sum_ids, den)))

    universe = dist.get("universe")
    if universe is not None:
        if not (isinstance(universe, list) and all(isinstance(x, str) and x.strip() for x in universe)):
            blockers.append("distribution.universe must be a list of non-empty strings")
        else:
            uni = set(x.strip() for x in universe)
            listed = set(seen_ids)
            gap, extra = sorted(uni - listed), sorted(listed - uni)
            if gap:
                violations.append(("D6", "universe members missing from every level: %s"
                                   % ", ".join(gap)))
            if extra:
                violations.append(("D6", "ids listed but not in the declared universe: %s"
                                   % ", ".join(extra)))
            if not gap and not extra and not dist.get("universe_source"):
                warns.append("distribution.universe matches the levels but has no "
                             "universe_source: the set itself is self-declared")

    codes = sorted(set(v[0] for v in violations))
    ack = dist.get("known_inconsistency")
    if ack:
        if not isinstance(ack, dict):
            blockers.append("distribution.known_inconsistency must be an object")
            ack = None
    if ack is not None and violations:
        expects = ack.get("expects")
        if not (isinstance(expects, list) and expects):
            blockers.append("distribution.known_inconsistency without expects: an acknowledgement "
                            "must name which checks it fails, or it is a blanket exemption")
            expects = []
        exp = set(str(x).strip().upper() for x in expects)
        for code, msg in violations:
            if code in exp:
                warns.append("acknowledged %s: %s" % (code, msg))
            else:
                blockers.append("%s: %s (not covered by known_inconsistency.expects)" % (code, msg))
        if not ack.get("reason"):
            warns.append("distribution.known_inconsistency without reason")
        notes.append("distribution acknowledged as inconsistent: %d check(s) failed as declared "
                     "(%s)" % (len(codes), ", ".join(codes)))
        return
    if ack is not None and not violations:
        warns.append("distribution.known_inconsistency declares an inconsistency but every check "
                     "passes: stale acknowledgement, remove it")
        notes.append("distribution %d levels, %d ids, denominator %d, universe consistent"
                     % (len(parsed), sum_ids, den))
        return

    for code, msg in violations:
        blockers.append("%s: %s" % (code, msg))
    if not violations:
        notes.append("distribution %d levels, %d ids, denominator %d, all consistent"
                     % (len(parsed), sum_ids, den))


# ---------------------------------------------- independence sensitivity (SR13)

INDEP_ICC_LOW = 0.10         # 外部经验下限：ICC>0.1 即值得处理（见 docs/111 引文）
INDEP_ICC_HIGH = 0.70        # 整群抽样的常见上端
INDEP_TOL = 1e-12
EMP_MIN_UNITS = 10           # 少于 10 个簇时线性化簇稳健 SE 本身不稳，只能当参考
EMP_COUNT_TOL = 1e-9
EMP_SE_TOL = 5e-4            # 声明值按 6 位小数舍入
EMP_DEFF_TOL = 5e-3
EMP_RHO_TOL = 5e-3
CALIBERS = ("iid", "cluster_robust", "both")


def _load_cluster_rows(emp, root, blockers):
    """Per-cluster (n_i, k_i) pairs, from inline rows or from a JSON file inside the repo.

    Inline `rows` wins when present, so a claim can be self-contained. Otherwise `source` is read
    and must exist: a path that silently resolves to nothing would turn a "recomputed from the
    rows" claim into an unchecked assertion -- the same failure OBS-006 describes for an absent
    cluster structure.
    """
    rows = emp.get("rows")
    if rows is None:
        src = emp.get("source")
        if not src:
            blockers.append("independence.empirical needs either inline rows or a source path: the "
                            "recomputation has to read the per-unit counts, not a summary of them")
            return None
        if not root or not os.path.isdir(str(root)):
            blockers.append("independence.empirical.source=%r cannot be read: no repo root given, "
                            "so the per-unit counts are unverifiable" % (src,))
            return None
        path = os.path.join(str(root), str(src).replace("/", os.sep))
        if not os.path.isfile(path):
            blockers.append("independence.empirical.source=%r does not exist in the repo" % (src,))
            return None
        try:
            with open(path, "r", encoding="utf-8") as fh:
                doc = json.load(fh)
        except Exception as exc:
            blockers.append("independence.empirical.source=%r is not readable JSON (%s)"
                            % (src, exc))
            return None
        rp = str(emp.get("rows_path") or "")
        if isinstance(doc, list) and not rp:
            rows = doc
        else:
            rp = rp or "rows"
            rows = doc
            for part in rp.split("."):
                if isinstance(rows, dict) and part in rows:
                    rows = rows[part]
                else:
                    blockers.append("independence.empirical.rows_path=%r not found under source %r"
                                    % (rp, src))
                    return None
    if not isinstance(rows, list) or len(rows) < 2:
        blockers.append("independence.empirical rows must be a list of at least 2 units (got %r)"
                        % (len(rows) if isinstance(rows, list) else type(rows).__name__,))
        return None
    nf = str(emp.get("n_field") or "n")
    kf = str(emp.get("k_field") or "k")
    pairs = []
    for i, r in enumerate(rows):
        if not isinstance(r, dict):
            blockers.append("independence.empirical rows[%d] is not an object" % i)
            return None
        ni, ki = r.get(nf), r.get(kf)
        if not (_num(ni) and _num(ki)):
            blockers.append("independence.empirical rows[%d]: fields %r/%r must be numeric"
                            % (i, nf, kf))
            return None
        if ni < 0 or ki < 0 or ki > ni:
            blockers.append("independence.empirical rows[%d]: need 0 <= %s <= %s (got %s, %s)"
                            % (i, kf, nf, _fmt(ki), _fmt(ni)))
            return None
        pairs.append((float(ni), float(ki)))
    return pairs


def _empirical_stats(pairs):
    """Linearised cluster-robust quantities for a pooled rate (IC6-IC8).

    p        = sum k_i / sum n_i, the same pooled rate the ledger quotes
    se_srs   = sqrt(p(1-p)/n), what an i.i.d. claim implies
    se_cl    = sqrt( g/(g-1) * sum (k_i - p n_i)^2 / n^2 ), the linearisation of a ratio
               estimator over units -- no assumption about within-unit correlation
    deff     = (se_cl / se_srs)^2, and rho_obs = (deff-1)/(m_bar-1) inverts deff(rho)
    """
    g = len(pairs)
    n = sum(ni for ni, _ in pairs)
    k = sum(ki for _, ki in pairs)
    if n <= 0:
        return None
    p = k / n
    se_srs = math.sqrt(p * (1.0 - p) / n) if 0.0 < p < 1.0 else 0.0
    num = sum((ki - p * ni) ** 2 for ni, ki in pairs)
    se_cl = math.sqrt(g / (g - 1.0) * num / (n * n)) if num > 0 else 0.0
    mbar = n / g
    if se_srs > 0:
        deff = (se_cl / se_srs) ** 2
        rho = (deff - 1.0) / (mbar - 1.0) if mbar > 1.0 + INDEP_TOL else 0.0
    else:
        deff, rho = 0.0, 0.0
    return {"G": g, "n": int(round(n)), "k": int(round(k)), "p": p, "se_srs": se_srs,
            "se_cluster": se_cl, "deff": deff, "mbar": mbar, "rho": rho}


def _norm_sf(z):
    """Upper tail of the standard normal."""
    return 0.5 * math.erfc(z / math.sqrt(2.0))


def _z_two_sided(p):
    """z such that 2 * P(Z > z) = p."""
    if not (_num(p) and 0.0 < p < 1.0):
        return None
    lo, hi = 0.0, 12.0
    for _ in range(200):
        mid = (lo + hi) / 2.0
        if 2.0 * _norm_sf(mid) > p:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2.0


def _z_of_report(rep):
    """The z statistic behind the reported p, or None.

    Uses test.statistic only when the test name says it is a z-type statistic (a chi2 or t
    statistic is not a z). Otherwise inverts the reported two-sided p under normality, which is
    an approximation and is labelled as such in the note.
    """
    if not isinstance(rep, dict):
        return None
    test = rep.get("test") or {}
    name = str(test.get("name") or "").lower()
    st = test.get("statistic")
    if _num(st) and ("z" in name or "proportion" in name or "binomial" in name):
        return abs(float(st)), "declared"
    p = test.get("p_value")
    z = _z_two_sided(p)
    if z is None:
        return None
    return z, "inverted from p (normal approximation)"


def _report_rho_correction(z, rho, mbar, alpha, rep, warns, notes, tag="rho"):
    """Apply deff(rho) to a z and say what happens to the verdict.

    When rho comes from the rows rather than from an assumption, a result that stops being
    significant is not a blocker -- it is a measured fact about this data. It is still a warning,
    because the ledger would otherwise keep only the i.i.d. number.
    """
    deff = 1.0 + (mbar - 1.0) * rho
    z_adj = z / math.sqrt(deff)
    p_adj = 2.0 * _norm_sf(z_adj)
    test = (rep or {}).get("test") or {}
    p_rep = test.get("p_value")
    msg = ("%s rho=%.4f -> deff %.3f, z %s -> %.4f, p %s -> %.4g"
           % (tag, rho, deff, "%.4f" % z, z_adj,
              ("%.4g" % p_rep) if _num(p_rep) else "n/a", p_adj))
    if _num(p_rep) and p_rep < alpha and p_adj >= alpha:
        warns.append(msg + ": significant under independence, not significant at the measured "
                     "within-unit correlation -- report both numbers, the i.i.d. p-value alone is "
                     "the optimistic one")
    else:
        notes.append(msg)
    return p_adj


def check_independence_empirical(c, ind, nu, no, unit, root, blockers, warns, notes):
    """IC6-IC9: recompute the cluster-robust quantities from the per-unit counts.

    SR13 could only say "this conclusion stands while rho stays under X". When the ledger carries
    the per-unit rows, that is no longer an assumption: the design effect and rho are measured.
    Three things follow, and each is the failure mode of skipping it:

      IC6 the declared counts must equal the rows (g units, n observations, k events); a summary
          that disagrees with its own source is not a recomputation
      IC7 the declared se_cluster / deff / rho_obs must equal the recomputed ones -- quoting a
          rounder number than the data supports is how an optimistic figure survives review
      IC8 fewer than 10 units: the linearised variance is itself unstable, say so
      IC9 rho_obs above 1 or below 0 is reported, not silently clipped
    """
    emp = ind.get("empirical")
    pairs = _load_cluster_rows(emp, root, blockers)
    if pairs is None:
        return None
    st = _empirical_stats(pairs)
    if st is None:
        blockers.append("independence.empirical: the rows carry no observations at all")
        return None

    g_decl = emp.get("n_units", ind.get("n_units"))
    n_decl = emp.get("n_obs", ind.get("n_obs"))
    k_decl = emp.get("k_total")
    for name, decl, actual in (("n_units", g_decl, st["G"]), ("n_obs", n_decl, st["n"]),
                               ("k_total", k_decl, st["k"])):
        if decl is None:
            continue
        if not _num(decl) or abs(float(decl) - float(actual)) > EMP_COUNT_TOL:
            blockers.append("independence.empirical.%s=%r but the rows sum to %s: the declared "
                            "counts and the per-unit data disagree" % (name, decl, _fmt(actual)))
            return None
    # 配对声明里 self_* 描述的是本侧；顶层 n_units/n_obs 描述合并设计（SR13 用），两者本来不同
    cmp_ = ind.get("compare")
    if not isinstance(cmp_, dict):
        cmp_ = {}
    nu_exp, no_exp = nu, no
    if _num(cmp_.get("self_units")):
        nu_exp = int(round(float(cmp_.get("self_units"))))
    if _num(cmp_.get("self_obs")):
        no_exp = int(round(float(cmp_.get("self_obs"))))
    if g_decl is not None and nu_exp != st["G"]:
        blockers.append("independence empirical describes %d %s but this side declares %d "
                        "(compare.self_units wins over the pooled n_units)"
                        % (st["G"], unit, nu_exp))
        return None
    if n_decl is not None and no_exp != st["n"]:
        blockers.append("independence empirical rows sum to %d observations but this side declares "
                        "%d (compare.self_obs wins over the pooled n_obs)" % (st["n"], no_exp))
        return None

    checks = (("se_cluster", st["se_cluster"], EMP_SE_TOL, 6),
              ("deff", st["deff"], EMP_DEFF_TOL, 4),
              ("rho_obs", st["rho"], EMP_RHO_TOL, 4))
    for name, actual, tol, digits in checks:
        decl = emp.get(name)
        if decl is None:
            blockers.append("independence.empirical.%s missing: recomputing it is the point of "
                            "declaring the rows (recomputed value %.6f)" % (name, actual))
            return None
        if not _num(decl) or abs(float(decl) - actual) > tol:
            blockers.append("independence.empirical.%s=%r but the rows give %s"
                            % (name, decl, ("%%.%df" % digits) % actual))
            return None

    pct = st["p"] * 100.0
    notes.append("independence.empirical: %d %s, %d obs, %d events (%.4f%%); cluster-robust se "
                 "%.6f vs i.i.d. %.6f (x%.3f), deff %.4f, observed rho %.4f -- measured from the "
                 "rows, not assumed" % (st["G"], unit, st["n"], st["k"], pct, st["se_cluster"],
                                        st["se_srs"], (st["se_cluster"] / st["se_srs"])
                                        if st["se_srs"] else float("nan"), st["deff"], st["rho"]))
    if st["G"] < EMP_MIN_UNITS:
        warns.append("independence.empirical: only %d %s -- a linearised cluster-robust variance "
                     "over fewer than %d units is itself unstable, so rho_obs=%.4f is an "
                     "indication, not a calibration" % (st["G"], unit, EMP_MIN_UNITS, st["rho"]))
    if st["rho"] >= 1.0 or st["rho"] < 0.0:
        warns.append("independence.empirical: rho_obs=%.4f outside [0,1) -- negative within-%s "
                     "correlation is possible but unusual here; state the mechanism rather than "
                     "letting the number stand alone" % (st["rho"], unit))
    return st


def check_independence(c, blockers, warns, notes, root=None):
    """SR13: what does this result depend on about the independence assumption?

    Clustered data are normal in audit ledgers: 487 citations under 37 retracted papers is not
    487 independent observations. A cluster-robust standard error needs per-cluster counts, which
    the ledger usually does not have. But the *sensitivity* is closed-form once the number of
    observations and the number of units are known:

        design effect      deff(rho) = 1 + (m_bar - 1) * rho,   m_bar = n / g
        critical rho       deff* = (z / z_alpha)^2,   rho* = (deff* - 1) / (m_bar - 1)

    rho* is the within-unit correlation at which the result stops being significant. Reporting it
    does not fix the standard error -- it states the condition the conclusion stands on.

      IC1 n_units and n_obs must be positive integers with n_obs >= n_units
      IC2 when a z is recoverable, rho* is computed; rho* below the external experience floor
          (0.10) warns, because clustered data routinely exceed it
      IC3 when icc_assumed is declared, the correction is applied and a claim that is only
          significant under independence blocks
      IC4 unknown cluster structure may be declared instead of counted, but only as a warning that
          stays visible -- silence would look the same as "checked and fine", which is the whole
          problem (OBS-006); declaring both the counts and the unknown reason contradicts itself
    """
    ind = c.get("independence")
    if ind is None:
        return
    if not isinstance(ind, dict):
        blockers.append("independence must be an object")
        return

    unit = str(ind.get("unit") or "").strip()
    if not unit:
        blockers.append("independence.unit missing: the correlation unit has to be named (paper, "
                        "hospital, batch, ...)")
        unit = "unit"

    nu, no = ind.get("n_units"), ind.get("n_obs")
    _cmp0 = ind.get("compare")
    if nu is None and no is None and isinstance(_cmp0, dict):
        su, so = _cmp0.get("self_units"), _cmp0.get("self_obs")
        if _num(su) and _num(so):
            nu, no = su, so
            notes.append("independence: taking this side's counts from compare.self_units/self_obs "
                         "(%s obs in %s %s) because the top level declares none"
                         % (_fmt(so), _fmt(su), unit))
    unk = str(ind.get("unknown_reason") or "").strip()
    if unk and (nu is not None or no is not None):
        blockers.append("independence declares unknown_reason together with n_units/n_obs: state "
                        "either the counts or that they are unknown, not both")
        return
    if unk and ind.get("empirical") is not None:
        blockers.append("independence declares unknown_reason together with empirical rows: the "
                        "cluster structure is either counted or unknown, not both")
        return
    if unk:
        if len(unk) < 20:
            blockers.append("independence.unknown_reason is too short to check: name what is missing "
                            "and what would make the cluster structure determinable")
        else:
            warns.append("independence.unknown_reason: cluster structure not determined (%s) -- the "
                         "independence assumption behind this p-value is untested; supply n_units and "
                         "n_obs, do not estimate them to clear this warning" % unk)
        return
    if not (_num(nu) and nu >= 1 and abs(nu - round(nu)) < 1e-9):
        blockers.append("independence.n_units=%r: must be a positive integer" % (nu,))
        return
    if not (_num(no) and no >= 1 and abs(no - round(no)) < 1e-9):
        blockers.append("independence.n_obs=%r: must be a positive integer" % (no,))
        return
    nu, no = int(round(nu)), int(round(no))
    if no < nu:
        blockers.append("independence.n_obs=%d < n_units=%d: fewer observations than units"
                        % (no, nu))
        return

    mbar = float(no) / float(nu)
    if mbar <= 1.0 + INDEP_TOL:
        notes.append("independence: %d %s with one observation each, no within-unit repetition, "
                     "design effect 1" % (nu, unit))
        return

    emp_stats = None
    if ind.get("empirical") is not None:
        if not isinstance(ind.get("empirical"), dict):
            blockers.append("independence.empirical must be an object with the per-unit counts")
        else:
            emp_stats = check_independence_empirical(c, ind, nu, no, unit, root, blockers, warns,
                                                     notes)

    rep = c.get("stat_report")
    got = _z_of_report(rep) if isinstance(rep, dict) else None
    if got is None:
        if emp_stats is not None:
            notes.append("independence: no z to invert on this claim, but the rows give the design "
                         "effect directly (deff %.4f, rho_obs %.4f) -- that is a measurement, not a "
                         "critical value" % (emp_stats["deff"], emp_stats["rho"]))
        elif isinstance(ind.get("compare"), dict):
            notes.append("independence: no test statistic on this claim (%d obs in %d %s), so no "
                         "critical ICC from a z; the paired interval crossing in "
                         "independence.compare carries the sensitivity instead" % (no, nu, unit))
        else:
            warns.append("independence declared (%d obs in %d %s) but no z statistic and no p-value "
                         "to invert: critical ICC not computed" % (no, nu, unit))
        return
    z, zsrc = got
    alpha = (rep or {}).get("alpha")
    if not (_num(alpha) and 0.0 < alpha < 1.0):
        alpha = 0.05
    zc = _z_two_sided(alpha)
    deff_crit = (z / zc) ** 2
    rho_crit = (deff_crit - 1.0) / (mbar - 1.0)

    lo = ind.get("icc_low", INDEP_ICC_LOW)
    hi = ind.get("icc_high", INDEP_ICC_HIGH)
    ref = str(ind.get("icc_reference") or "").strip()
    notes.append("independence: %d obs in %d %s (mean %.2f per %s); z=%s %s; critical ICC %.4f -- "
                 "above it the result is no longer significant at alpha=%s"
                 % (no, nu, unit, mbar, unit, "%.4f" % z, zsrc, rho_crit, _fmt(alpha)))

    if _num(lo) and rho_crit < lo:
        warns.append("critical ICC %.4f is below the %.2f experience floor%s: this conclusion stands "
                     "only while within-%s correlation stays under %.2f%%, and clustered data "
                     "commonly exceeds that -- report the assumption, or the cluster-robust interval"
                     % (rho_crit, lo, (" (%s)" % ref) if ref else " (no icc_reference given)", unit,
                        rho_crit * 100.0))
    elif _num(hi) and rho_crit >= hi:
        notes.append("critical ICC %.4f is above the %.2f common upper end: robust to plausible "
                     "within-%s correlation" % (rho_crit, hi, unit))

    icc = ind.get("icc_assumed")
    if icc is None:
        if emp_stats is not None and 0.0 <= emp_stats["rho"] < 1.0:
            _report_rho_correction(z, emp_stats["rho"], mbar, alpha, rep, warns, notes,
                                   tag="independence.empirical")
        return
    if not (_num(icc) and 0.0 <= icc < 1.0):
        blockers.append("independence.icc_assumed=%r outside [0,1)" % (icc,))
        return
    deff = 1.0 + (mbar - 1.0) * icc
    z_adj = z / math.sqrt(deff)
    p_adj = 2.0 * _norm_sf(z_adj)
    test = (rep or {}).get("test") or {}
    p_rep = test.get("p_value")
    if _num(p_rep) and p_rep < alpha and p_adj >= alpha:
        blockers.append("with icc_assumed=%.3f the design effect is %.3f, z %s becomes %.4f and "
                        "p becomes %.4g >= alpha=%s: the claim is significant only under "
                        "independence" % (icc, deff, "%.4f" % z, z_adj, p_adj, _fmt(alpha)))
    else:
        notes.append("icc_assumed=%.3f -> deff %.3f, z %s -> %.4f, p %s -> %.4g"
                     % (icc, deff, "%.4f" % z, z_adj,
                        ("%.4g" % p_rep) if _num(p_rep) else "n/a", p_adj))

    if emp_stats is not None and 0.0 <= emp_stats["rho"] < 1.0:
        robs = emp_stats["rho"]
        if icc + EMP_RHO_TOL < robs:
            warns.append("independence.icc_assumed=%.3f is below the measured rho_obs=%.4f on the "
                         "same rows: the sensitivity understates the design effect, so the "
                         "corrected p above is still the optimistic one -- either raise "
                         "icc_assumed to the measured value or say why the assumption is preferred"
                         % (icc, robs))
        else:
            notes.append("independence.icc_assumed=%.3f is not below the measured rho_obs=%.4f: "
                         "the assumption is at least as conservative as the rows" % (icc, robs))


# --------------------------------------- paired intervals under deff (SR13 / IC5)

DEFF_RHO_MAX = 0.95          # bisection ceiling: past this deff is no longer informative
DEFF_BISECT_N = 80


def _pair_interval(c):
    """Return (centre, half_width, why) of the interval a claim quotes, in percentage points.

    The centre is the midpoint of the quoted interval, deliberately NOT `value`: a claim whose
    proportion maps to its complement quotes an interval on the rate and a value on 100-rate,
    and mixing the two would place one side of the pair in the wrong place.
    """
    prop = c.get("proportion") or {}
    ci = prop.get("ci95")
    if isinstance(ci, (list, tuple)) and len(ci) == 2 and _num(ci[0]) and _num(ci[1]):
        lo, hi = float(ci[0]), float(ci[1])
        if lo <= hi:
            return (lo + hi) / 2.0, (hi - lo) / 2.0, None
        return None, None, "proportion.ci95 lower %s > upper %s" % (_fmt(lo), _fmt(hi))
    form = (c.get("form") or "").strip().lower()
    if form == "range" and _num(c.get("lower")) and _num(c.get("upper")):
        lo, hi = float(c.get("lower")), float(c.get("upper"))
        if lo <= hi:
            return (lo + hi) / 2.0, (hi - lo) / 2.0, None
        return None, None, "form=range lower %s > upper %s" % (_fmt(lo), _fmt(hi))
    return None, None, ("no interval to widen: need proportion.ci95 or form=range with "
                        "numeric lower/upper")


def _deff_pair_rho(sides, gap):
    """Smallest rho at which the two widened intervals touch, or None if they never do.

    sides: list of (mean_cluster_size, centre, half_width). Each half-width is multiplied by
    sqrt(deff(rho)) with deff(rho) = 1 + (m_bar - 1) * rho -- the same first-order design
    effect SR13 uses for the z statistic, applied to the interval instead of the test.
    """
    def reach(rho):
        return sum(h * math.sqrt(1.0 + (m - 1.0) * rho) for m, _, h in sides)
    if reach(DEFF_RHO_MAX) < gap:
        return None
    lo, hi = 0.0, DEFF_RHO_MAX
    for _ in range(DEFF_BISECT_N):
        mid = (lo + hi) / 2.0
        if reach(mid) < gap:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2.0


def _emp_pair_power(obj):
    """The numbers IC11 needs from one side: pooled rate and its two standard errors."""
    ind = obj.get("independence") or {}
    if not isinstance(ind, dict):
        return None
    emp = ind.get("empirical") or {}
    if not isinstance(emp, dict):
        return None
    try:
        n = float(emp.get("n_obs", ind.get("n_obs")))
        k = float(emp.get("k_total"))
        se_cl = float(emp.get("se_cluster"))
    except (TypeError, ValueError):
        return None
    if n <= 0 or not (0.0 <= k <= n) or se_cl < 0.0:
        return None
    p = k / n
    se_srs = math.sqrt(p * (1.0 - p) / n) if 0.0 < p < 1.0 else 0.0
    return {"p": p, "se_cl": se_cl, "se_srs": se_srs, "n": n, "k": k}


def _check_caliber(c, other, cmp_spec, blockers, warns, notes):
    """IC11: when the two sides have per-unit rows, the caliber must not be picked after the fact.

    The same difference can be significant under i.i.d. and not significant cluster-robust. Both
    numbers are correct; what is wrong is quoting whichever one supports the sentence. So the
    ledger declares a caliber, and choosing i.i.d. on clustered data needs a stated reason.
    """
    a = _emp_pair_power(c)
    b = _emp_pair_power(other)
    cal = str(cmp_spec.get("caliber") or "").strip().lower()
    if cal and cal not in CALIBERS:
        blockers.append("independence.compare.caliber=%r must be one of %s"
                        % (cal, ", ".join(CALIBERS)))
        return
    if a is None or b is None:
        if cal:
            notes.append("independence.compare.caliber=%s declared, but at least one side has no "
                         "per-unit rows, so the two calibers cannot be put side by side" % cal)
        return
    alpha = 0.05
    rep = c.get("stat_report") or {}
    if _num(rep.get("alpha")):
        alpha = float(rep["alpha"])
    zc = _z_two_sided(alpha)
    gap = abs(a["p"] - b["p"])
    se_iid = math.sqrt(a["se_srs"] ** 2 + b["se_srs"] ** 2)
    se_cl = math.sqrt(a["se_cl"] ** 2 + b["se_cl"] ** 2)
    if se_iid <= 0.0 or se_cl <= 0.0:
        return
    z_iid, z_cl = gap / se_iid, gap / se_cl
    sig_iid, sig_cl = z_iid >= zc, z_cl >= zc
    base = ("independence.compare: the two sides differ by %.4f pp; i.i.d. gives z=%.4f (%s) while "
            "the per-unit rows give cluster-robust z=%.4f (%s)"
            % (gap * 100.0, z_iid, "significant" if sig_iid else "not significant",
               z_cl, "significant" if sig_cl else "not significant"))
    if sig_iid == sig_cl:
        notes.append(base + ": both calibers agree, the choice does not change the answer")
        return
    if not cal:
        blockers.append(base + ": the two calibers disagree, so quoting one without saying which "
                       "is choosing the friendlier number -- declare "
                       "independence.compare.caliber (iid / cluster_robust / both)")
        return
    why = str(cmp_spec.get("caliber_reason") or "").strip()
    if cal == "iid":
        if len(why) < 20:
            blockers.append(base + ": caliber=iid keeps the significant reading on clustered data, "
                           "so caliber_reason has to say what makes the clusters uninformative "
                           "here (at least 20 characters)")
            return
        warns.append(base + ": reporting the i.i.d. caliber because %s" % why)
    elif cal == "cluster_robust":
        notes.append(base + ": reporting the cluster-robust caliber")
    else:
        notes.append(base + ": both calibers reported")


def check_deff_pair(c, claims, blockers, warns, notes):
    """IC5: two claims quoting intervals, plus the rho at which they stop separating.

    "The intervals do not overlap" is the ledger's most common stand-in for "the difference is
    significant". Under clustering both intervals widen, so that shortcut dies earlier than the
    test does. This recomputes the crossing point instead of asserting a direction.

    Each side needs its own mean cluster size, because the two groups rarely share one. The
    counts on `independence` describe the pooled design (that is what IC2 uses for the z
    statistic); compare.self_units/self_obs and compare.other_units/other_obs override them per
    side when the ledger knows the split, e.g. 37 papers of 487 citations on this side against
    20 papers of 1455 on the other, pooled to 57 and 1942.
    """
    ind = c.get("independence")
    if not isinstance(ind, dict):
        return
    cmp_ = ind.get("compare")
    if cmp_ is None:
        return
    if not isinstance(cmp_, dict):
        blockers.append("independence.compare must be an object with claim_id, n_units, n_obs")
        return
    other_id = cmp_.get("claim_id")
    if not other_id:
        blockers.append("independence.compare without claim_id: cannot tell which claim is the "
                        "other side of the pair")
        return
    other = None
    for x in claims:
        if x.get("id") == other_id:
            other = x
            break
    if other is None:
        blockers.append("independence.compare.claim_id=%r: no such claim in this file (a paired "
                        "sensitivity needs both sides declared here)" % other_id)
        return
    if other is c:
        blockers.append("independence.compare.claim_id=%r points back at the same claim" % other_id)
        return

    a_mid, a_half, why_a = _pair_interval(c)
    b_mid, b_half, why_b = _pair_interval(other)
    if why_a or why_b:
        blockers.append("independence.compare cannot widen the pair: %s (this claim) / %s (%s)"
                        % (why_a or "ok", why_b or "ok", other_id))
        return

    sides = []
    for obj, mid, half in ((c, a_mid, a_half), (other, b_mid, b_half)):
        oi = cmp_ if obj is other else ind
        if obj is other:
            nu = cmp_.get("other_units", oi.get("n_units"))
            no = cmp_.get("other_obs", oi.get("n_obs"))
        else:
            nu = cmp_.get("self_units", oi.get("n_units"))
            no = cmp_.get("self_obs", oi.get("n_obs"))
        if (not (_num(nu) and _num(no))) or float(nu) <= 0 or float(no) <= 0 or float(no) < float(nu):
            blockers.append("independence.compare side %s: n_units/n_obs must be positive with "
                            "n_obs >= n_units (each side needs its own deff)" % obj.get("id"))
            return
        sides.append((float(no) / float(nu), mid, half))

    gap = abs(sides[0][1] - sides[1][1])
    reach0 = sides[0][2] + sides[1][2]
    _check_caliber(c, other, cmp_, blockers, warns, notes)
    if gap <= reach0 + INDEP_TOL:
        warns.append("independence.compare: the quoted intervals already overlap (centres %.3f "
                     "and %.3f, half-widths %.3f and %.3f): non-overlap is not what made this "
                     "difference significant" % (sides[0][1], sides[1][1], sides[0][2], sides[1][2]))
        return

    rho_pair = _deff_pair_rho(sides, gap)
    if rho_pair is None:
        notes.append("independence.compare: even at rho=%.2f the intervals stay apart (gap %.4f pp, "
                     "reach %.4f pp): non-overlap survives any within-%s correlation"
                     % (DEFF_RHO_MAX, gap, reach0, ind.get("unit") or "unit"))
        return

    floor = ind.get("icc_low")
    if not _num(floor):
        floor = INDEP_ICC_LOW
    floor = float(floor)
    msg = ("independence.compare: the pair stops being separable at rho=%.4f (gap %.4f pp, "
           "half-widths %.3f/%.3f, mean cluster sizes %.2f/%.2f; centres are interval midpoints, "
           "widening by sqrt(deff))" % (rho_pair, gap, sides[0][2], sides[1][2],
                                        sides[0][0], sides[1][0]))
    if rho_pair < floor:
        warns.append(msg + ": below the %.2f floor, so judging significance by non-overlapping "
                     "intervals is more fragile here than the test itself" % floor)
    else:
        notes.append(msg)


def check_stat_report(c, blockers, warns, notes, root=None):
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
        se_method = (ci.get("se_method") or design.get("se_method") or "").strip().lower()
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

    check_threshold_test(c, blockers, warns, notes)
    check_independence(c, blockers, warns, notes, root)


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
            rel_p = os.path.relpath(p, root)
            # The lint judges this repo's own audit prose. A pre-registration is the object under
            # audit: rewording it to satisfy a style check would be editing the pre-registration.
            if PREREG.search(rel_p):
                continue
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
                        if re.search(pattern, raw) or "http" in line:
                            continue
                        if (_negated(line, b) or _in_span(line, b)
                                or CODE_PATH.search(raw) or REF_LINE.search(raw)):
                            continue
                        hits.append((rel_p, i + 1, b, "line"))
                        continue
                    # 真正的跨行断词：本行以短语前半截结尾、下一行以前半截之后开始
                    if "http" in line or "http" in nxt:
                        continue
                    for k in range(1, len(b)):
                        if line.rstrip().endswith(b[:k]) and nxt.lstrip().startswith(b[k:]):
                            hits.append((os.path.relpath(p, root), i + 1, b, "cross-line"))
                            break
    return hits


ABSENT_REASON_SAMPLE = ("the evidence dates only the audit run, the components it combines carry no "
                       "source date of their own")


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
    expect("S10 missing date blocks a quant claim (v0.4.14)",
           b(q(source_date=_DROP), "without source_date_absent_reason"))
    _s121 = q(source_date=_DROP, source_date_absent_reason=ABSENT_REASON_SAMPLE)
    expect("S121 absent date with a declared reason is a note",
           n(_s121, "reason declared") and not b(_s121, "source_date_absent_reason")
           and not w(_s121, "source_date missing"))
    expect("S122 short absent reason still blocks",
           b(q(source_date=_DROP, source_date_absent_reason="no date"), "without source_date_absent_reason"))
    expect("S123 blank absent reason blocks",
           b(q(source_date=_DROP, source_date_absent_reason="   "), "without source_date_absent_reason"))
    expect("S124 general claim without date still only warns",
           w(q(kind="general", source_date=_DROP), "source_date missing"))
    _s126 = q(source_date=_DROP, can_be_quoted=True,
              source_date_absent_reason=ABSENT_REASON_SAMPLE)
    expect("S126 citable figure without a date warns",
           w(_s126, "cannot say when the figure held") and not b(_s126, "source_date_absent_reason"))
    expect("S125 date plus absent reason warns",
           w(q(source_date="2026-12-01", source_date_absent_reason=ABSENT_REASON_SAMPLE),
             "together with source_date_absent_reason"))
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
    def pr(prop, extra=None):
        c = dict(Q_BASE)
        c["proportion"] = prop
        if extra:
            c.update(extra)
        bl, wr, nt = [], [], []
        check_proportion(c, bl, wr, nt)
        return bl, wr, nt

    expect("S58 7/487 with Wilson 0.7-2.9 passes",
           not b(pr({"k": 7, "n": 487, "maps_to_value": "complement", "ci_method": "wilson",
                     "ci95": [0.7, 2.9]}, {"value": 98.6}), "proportion"))
    expect("S59 7/487 Wilson label is recomputed as a note",
           n(pr({"k": 7, "n": 487, "maps_to_value": "complement", "ci_method": "wilson",
                 "ci95": [0.7, 2.9]}, {"value": 98.6}), "recomputed as wilson"))
    expect("S60 81/1455 with Wilson 4.5-6.9 passes",
           not b(pr({"k": 81, "n": 1455, "maps_to_value": "complement", "ci_method": "wilson",
                     "ci95": [4.5, 6.9]}, {"value": 94.4}), "proportion"))
    expect("S61 60/60 with clopper-pearson 95.13-100 passes",
           not b(pr({"k": 60, "n": 60, "maps_to_value": "direct",
                     "ci_method": "clopper-pearson", "ci95": [95.13, 100]}, {"value": 100}),
                 "proportion"))
    expect("S62 wrong maps_to_value blocks on the value check",
           b(pr({"k": 7, "n": 487, "maps_to_value": "direct", "ci_method": "wilson",
                 "ci95": [0.7, 2.9]}, {"value": 98.6}), "but value="))
    expect("S63 k greater than n blocks",
           b(pr({"k": 500, "n": 487}), "outside [0, n="))
    expect("S64 n zero blocks", b(pr({"k": 0, "n": 0}), "must be positive"))
    expect("S65 non-integer k blocks",
           b(pr({"k": 7.5, "n": 487}), "not an integer"))
    expect("S66 missing k or n blocks",
           b(pr({"k": 7}), "without numeric k and n"))
    expect("S67 interval excluding its own rate blocks",
           b(pr({"k": 7, "n": 487, "maps_to_value": "complement", "ci_method": "wilson",
                 "ci95": [3.0, 4.0]}, {"value": 98.6}), "excludes the estimate it belongs to"))
    expect("S67b interval on the complement is judged against the complement",
           not b(pr({"k": 7, "n": 487, "maps_to_value": "complement", "ci_on": "complement",
                     "ci_method": "bootstrap", "ci95": [97.1, 99.3]}, {"value": 98.6}),
                 "excludes the estimate"))
    expect("S68 wilson interval misquoted blocks",
           b(pr({"k": 7, "n": 487, "maps_to_value": "complement", "ci_method": "wilson",
                 "ci95": [0.2, 1.2]}, {"value": 98.6}), "does not match the arithmetic"))
    expect("S69 bootstrap interval only warns",
           w(pr({"k": 7, "n": 487, "maps_to_value": "complement", "ci_method": "bootstrap",
                 "ci95": [0.7, 2.9]}, {"value": 98.6}), "not closed-form"))
    expect("S70 missing ci_method warns",
           w(pr({"k": 7, "n": 487, "maps_to_value": "complement", "ci95": [0.7, 2.9]},
                {"value": 98.6}), "without ci_method"))
    expect("S71 missing maps_to_value warns",
           w(pr({"k": 52, "n": 783}, {"value": 6.6}), "cannot tell whether value"))
    expect("S72 ci95 outside 0-100 blocks",
           b(pr({"k": 7, "n": 487, "maps_to_value": "complement", "ci95": [-1.0, 2.9]},
                {"value": 98.6}), "outside [0, 100]"))
    expect("S73 absent proportion is silent", pr(None) == ([], [], []))
    expect("S74 clustered se_method declared on design is honoured",
           not b(sr({**GOOD_REP, "design": {"cluster_key": "paper", "se_method": "cluster_robust"},
                     "ci": {**GOOD_REP["ci"], "clusters": 37}}), "understates it"))
    T_BASE = {"alpha": 0.05, "point": 10.0, "mde_abs": 5.0,
              "ci": {"method": "Clopper-Pearson exact shifted to the difference",
                     "level": 0.95, "lower": 5.13, "upper": 10.0},
              "test": {"name": "exact binomial one-sided vs p0", "method": "exact_binomial",
                       "k": 60, "n": 60, "p0": 0.90, "p_value": 0.001797}}
    expect("S75 60/60 against p0=0.90 recomputes the exact p and passes",
           n(sr(T_BASE), "exact one-sided p=0.00179701")
           and not b(sr(T_BASE), "disagrees")
           and not b(sr(T_BASE), "contains 0"))
    expect("S76 threshold outside (0,1) blocks",
           b(sr({**T_BASE, "test": {**T_BASE["test"], "p0": 1.2}}), "outside (0,1)"))
    expect("S77 exact p quoted as the normal approximation blocks",
           b(sr({**T_BASE, "test": {**T_BASE["test"], "p_value": 0.004912}}),
             "disagrees with the exact one-sided"))
    expect("S78 a declared approximation only warns",
           w(sr({**T_BASE, "test": {**T_BASE["test"], "method": "normal_approx",
                                    "p_value": 0.004912}}), "approximation")
           and not b(sr({**T_BASE, "test": {**T_BASE["test"], "method": "normal_approx",
                                            "p_value": 0.004912}}), "disagrees"))
    expect("S79 difference interval containing 0 blocks",
           b(sr({**T_BASE, "ci": {**T_BASE["ci"], "lower": -1.0}}), "contains 0"))
    expect("S80 threshold without counts only warns",
           w(sr({**T_BASE, "test": {"p0": 0.9}}), "not recomputable"))
    expect("S81 p-value without a method only warns",
           w(sr({**T_BASE, "test": {"p0": 0.9, "k": 60, "n": 60, "p_value": 0.001797}}),
             "without test.method"))
    def dt(dist):
        c = dict(Q_BASE)
        if dist is not None:
            c["distribution"] = dist
        bl, wr, nt = [], [], []
        check_distribution(c, bl, wr, nt)
        return bl, wr, nt

    D_GOOD = {"denominator": 3, "denominator_source": "docs/x.md §2 (3 条)",
              "universe": ["A-1", "A-2", "A-3"], "universe_source": "docs/x.md S-01..S-03",
              "levels": [{"level": "L0", "count": 2, "ids": ["A-1", "A-2"]},
                         {"level": "L1", "count": 1, "ids": ["A-3"]}]}
    expect("S82 a consistent level table is silent",
           dt(D_GOOD) == ([], [], dt(D_GOOD)[2]) and not dt(D_GOOD)[1]
           and not dt(D_GOOD)[0])
    expect("S83 level count disagreeing with its ids blocks",
           b(dt({**D_GOOD, "levels": [{"level": "L0", "count": 5, "ids": ["A-1", "A-2"]},
                                      {"level": "L1", "count": 1, "ids": ["A-3"]}]}), "D1:"))
    expect("S84 declared counts not adding up to the denominator blocks",
           b(dt({**D_GOOD, "levels": [{"level": "L0", "count": 1, "ids": ["A-1"]},
                                      {"level": "L1", "count": 1, "ids": ["A-2"]}]}), "D2:"))
    expect("S85 ids not adding up to the denominator are reported separately from D2",
           b(dt({**D_GOOD, "levels": [{"level": "L0", "count": 1, "ids": ["A-1"]}]}), "D3:"))
    expect("S86 the same id under two levels blocks",
           b(dt({**D_GOOD, "levels": [{"level": "L0", "count": 2, "ids": ["A-1", "A-2"]},
                                      {"level": "L1", "count": 1, "ids": ["A-2"]}]}), "D4:"))
    expect("S87 a duplicated level name blocks",
           b(dt({**D_GOOD, "levels": [{"level": "L0", "count": 2, "ids": ["A-1", "A-2"]},
                                      {"level": "L0", "count": 1, "ids": ["A-3"]}]}), "D5:"))
    expect("S88 a universe member missing from every level blocks",
           b(dt({**D_GOOD, "universe": ["A-1", "A-2", "A-3", "A-4"]}), "D6:"))
    expect("S89 a non-integer level count blocks",
           b(dt({**D_GOOD, "levels": [{"level": "L0", "count": 1.5, "ids": ["A-1"]},
                                      {"level": "L1", "count": 1, "ids": ["A-3"]}]}), "non-negative"))
    _s90 = dt({**D_GOOD, "levels": [{"level": "L0", "count": 5, "ids": ["A-1", "A-2"]},
                                    {"level": "L1", "count": 1, "ids": ["A-3"]}],
               "known_inconsistency": {"reason": "ledger typo", "expects": ["D1", "D2"]}})
    expect("S90 an acknowledged inconsistency that names its failures only warns",
           w(_s90, "acknowledged D1") and not b(_s90, "D1:"))
    expect("S91 an acknowledgement not covering every failure leaves the rest blocking",
           b(dt({**D_GOOD, "levels": [{"level": "L0", "count": 5, "ids": ["A-1", "A-2"]},
                                      {"level": "L1", "count": 1, "ids": ["A-3"]}],
               "known_inconsistency": {"reason": "ledger typo", "expects": ["D1"]}}),
             "not covered by known_inconsistency.expects"))
    expect("S92 an acknowledgement without expects is a blanket exemption and blocks",
           b(dt({**D_GOOD, "levels": [{"level": "L0", "count": 5, "ids": ["A-1", "A-2"]},
                                      {"level": "L1", "count": 1, "ids": ["A-3"]}],
               "known_inconsistency": {"reason": "ledger typo"}}), "blanket exemption"))
    expect("S93 a stale acknowledgement warns instead of passing silently",
           w(dt({**D_GOOD, "known_inconsistency": {"reason": "old", "expects": ["D1"]}}), "stale"))
    expect("S94 absent distribution is silent", dt(None) == ([], [], []))
    def ind(ib, rep=None):
        c = dict(Q_BASE)
        c["independence"] = ib
        c["stat_report"] = rep if rep is not None else GOOD_REP
        bl, wr, nt = [], [], []
        check_independence(c, bl, wr, nt)
        return bl, wr, nt

    PA = {"k": 7, "n": 487, "ci95": [0.7, 2.9], "ci_method": "wilson"}
    PB = {"k": 81, "n": 1455, "ci95": [4.5, 6.9], "ci_method": "wilson"}
    IB = {"unit": "paper", "n_units": 37, "n_obs": 487}

    def pair(ib, prop_a=None, prop_b=None, cmp_=None):
        A = {"id": "A", "kind": "quant_claim", "proportion": prop_a if prop_a else PA}
        B = {"id": "B", "kind": "quant_claim", "proportion": prop_b if prop_b else PB}
        ib = dict(ib)
        ib["compare"] = cmp_ if cmp_ is not None else {"claim_id": "B", "n_units": 20, "n_obs": 1455}
        A["independence"] = ib
        bl, wr, nt = [], [], []
        check_deff_pair(A, [A, B], bl, wr, nt)
        return bl, wr, nt

    def rho_of(wr, nt):
        for m in list(wr) + list(nt):
            if "rho=" in m:
                try:
                    return float(m.split("rho=")[1].split()[0])
                except Exception:
                    return None
        return None

    bl, wr, nt = pair(IB)
    _r = rho_of(wr, nt)
    expect("S105 paired intervals: crossing rho recomputed (0.0475)",
           (not bl) and _r is not None and abs(_r - 0.0475) < 0.002)
    expect("S106 paired intervals: crossing below the floor -> warning",
           bool(wr) and "below the 0.10 floor" in wr[0])
    bl, wr, nt = pair(IB, cmp_={"n_units": 20, "n_obs": 1455})
    expect("S107 compare without claim_id -> blocker", any("without claim_id" in b for b in bl))
    bl, wr, nt = pair(IB, cmp_={"claim_id": "Z", "n_units": 20, "n_obs": 1455})
    expect("S108 compare pointing at a missing claim -> blocker", any("no such claim" in b for b in bl))
    bl, wr, nt = pair(IB, cmp_={"claim_id": "A", "n_units": 20, "n_obs": 1455})
    expect("S109 compare pointing back at itself -> blocker", any("points back" in b for b in bl))
    bl, wr, nt = pair(IB, prop_b={"k": 1, "n": 10})
    expect("S110 side without an interval -> blocker", any("cannot widen the pair" in b for b in bl))
    bl, wr, nt = pair(IB, cmp_={"claim_id": "B", "n_units": 20})
    expect("S111 side without n_obs -> blocker", any("each side needs its own deff" in b for b in bl))
    bl, wr, nt = pair(IB, prop_b={"k": 5, "n": 100, "ci95": [1.0, 9.0], "ci_method": "wilson"})
    expect("S112 already overlapping pair -> warning, no rho",
           bool(wr) and "already overlap" in wr[0] and rho_of(wr, nt) is None)
    bl, wr, nt = [], [], []
    check_deff_pair({"id": "A", "independence": {"unit": "paper", "n_units": 5, "n_obs": 50}}, [], bl, wr, nt)
    expect("S113 no compare block -> silent", not (bl or wr or nt))
    bl, wr, nt = pair(IB, prop_a={"k": 5, "n": 100, "ci95": [5.0, 5.0], "ci_method": "wilson"},
                      prop_b={"k": 5, "n": 100, "ci95": [9.0, 9.0], "ci_method": "wilson"})
    expect("S114 zero-width pair survives any rho", any("stay apart" in m for m in nt))

    bl, wr, nt = pair(IB, cmp_={"claim_id": "B", "self_units": 37, "self_obs": 487,
                                "other_units": 20, "other_obs": 1455})
    expect("S115 per-side counts override the pooled ones",
           (not bl) and rho_of(wr, nt) is not None and abs(rho_of(wr, nt) - 0.0475) < 0.002)
    bl, wr, nt = pair(IB, cmp_={"claim_id": "B", "self_units": 487, "self_obs": 487,
                                "other_units": 1455, "other_obs": 1455})
    expect("S116 one citation per paper on both sides -> pair never fails",
           any("stay apart" in m for m in nt))

    expect("S117 pair without delta warns with both directions",
           w(q(form="pair", **{"from": 1.5, "to": 1.27}, value=1.27, unit="PUE"), "15.3333")
           and w(q(form="pair", **{"from": 1.5, "to": 1.27}, value=1.27, unit="PUE"), "-15.3333"))
    expect("S118 pair from=0 without delta warns and does not divide",
           w(q(form="pair", **{"from": 0.0, "to": -1.0}, value=-1.0, unit="PUE"), "left out entirely"))
    expect("S120 pair without delta says the computed value is not a source conclusion",
           w(q(form="pair", **{"from": 1.45, "to": 1.18}, value=1.18, unit="PUE"),
             "not in the source unless the source states it"))
    expect("S119 pair with a full delta does not trigger the OBS-003 warning",
           not w(q(form="pair", **{"from": 1.5, "to": 1.27}, value=1.27, delta_pct=15.3,
                 delta_formula="(from-to)/from", delta_metric="PUE"), "no delta_pct"))

    def ind_none():
        c = dict(Q_BASE)
        bl, wr, nt = [], [], []
        check_independence(c, bl, wr, nt)
        return bl, wr, nt

    REP_Z5 = {"alpha": 0.05, "point": 12.0, "mde_abs": 5.0,
              "ci": {"method": "Newcombe hybrid score", "level": 0.95, "lower": 8.0, "upper": 16.0},
              "test": {"name": "two-proportion z (pooled)", "statistic": 5.0, "p_value": 5.7e-7}}
    REP_Z38 = {"alpha": 0.05, "point": 4.1296, "mde_abs": 2.0,
               "ci": {"method": "Newcombe hybrid score", "level": 0.95, "lower": 2.29, "upper": 5.62},
               "test": {"name": "two-proportion z (pooled)", "statistic": 3.7926, "p_value": 0.000149}}
    I_REAL = {"unit": "论文", "n_units": 57, "n_obs": 1942,
              "icc_reference": "zhihu deff"}
    expect("S95 robust critical ICC is silent",
           not b(ind(I_REAL, REP_Z5), "") and not w(ind(I_REAL, REP_Z5), "")
           and n(ind(I_REAL, REP_Z5), "critical ICC 0.1666"))
    expect("S96 more units than observations blocks",
           b(ind({"unit": "u", "n_units": 100, "n_obs": 50}, REP_Z5), "fewer observations"))
    expect("S97 one observation per unit needs no design effect",
           n(ind({"unit": "u", "n_units": 1942, "n_obs": 1942}, REP_Z5), "design effect 1")
           and not w(ind({"unit": "u", "n_units": 1942, "n_obs": 1942}, REP_Z5), ""))
    expect("S98 a critical ICC below the experience floor warns with the number",
           w(ind(I_REAL, REP_Z38), "critical ICC 0.0830 is below the 0.10 experience floor"))
    _ia = dict(I_REAL); _ia["icc_assumed"] = 0.10
    expect("S99 an assumed ICC that kills significance blocks",
           b(ind(_ia, REP_Z38), "significant only under independence"))
    expect("S100 no z and no p warns instead of guessing",
           w(ind(I_REAL, {"alpha": 0.05, "point": 1.0, "ci": {"method": "bootstrap", "lower": 0.5, "upper": 1.5}}),
             "critical ICC not computed"))
    expect("S101 a missing unit name blocks",
           b(ind({"n_units": 57, "n_obs": 1942}, REP_Z5), "correlation unit has to be named"))
    expect("S102 absent independence block is silent", ind_none() == ([], [], []))
    expect("S103 an unknown cluster structure warns and stays visible",
           w(ind({"unit": "\u8bba\u6587", "unknown_reason": "\u8bc1\u636e\u53ea\u7ed9\u603b\u6570\uff0c"
                     "\u672a\u8bf4 60 \u4f8b\u662f\u5426\u6765\u81ea 60 \u4e2a\u72ec\u7acb\u68c0\u67e5"}, REP_Z5),
             "cluster structure not determined")
           and not b(ind({"unit": "x", "unknown_reason": "\u8bc1\u636e\u53ea\u7ed9\u603b\u6570\uff0c"
                     "\u672a\u8bf4 60 \u4f8b\u662f\u5426\u6765\u81ea 60 \u4e2a\u72ec\u7acb\u68c0\u67e5"}, REP_Z5), ""))
    expect("S104 counts plus an unknown reason contradicts itself",
           b(ind({"unit": "x", "n_units": 57, "n_obs": 1942, "unknown_reason": "\u4e0d\u77e5\u9053"}, REP_Z5),
             "not both"))
    # ---- v0.4.13 empirical independence (IC6-IC11)
    EMP_R4 = [{"n": 10, "k": 1}, {"n": 10, "k": 0}, {"n": 10, "k": 0}, {"n": 10, "k": 0}]
    EMP_R5 = [{"n": 13, "k": 1}, {"n": 14, "k": 1}, {"n": 12, "k": 0}, {"n": 11, "k": 0},
              {"n": 15, "k": 0}]
    EMP_R2 = [{"n": 50, "k": 10}, {"n": 50, "k": 0}]
    E_OK = {"n_units": 4, "n_obs": 40, "k_total": 1, "se_cluster": 0.025,
            "deff": 1.0256, "rho_obs": 0.0028, "rows": EMP_R4}
    E_NEG = {"n_units": 5, "n_obs": 65, "k_total": 2, "se_cluster": 0.0184289,
             "deff": 0.7402, "rho_obs": -0.02165, "rows": EMP_R5}
    E_BIG = {"n_units": 2, "n_obs": 100, "k_total": 10, "se_cluster": 0.1,
             "deff": 11.1111, "rho_obs": 0.20635, "rows": EMP_R2}
    IE4 = {"unit": "paper", "n_units": 4, "n_obs": 40, "empirical": E_OK}

    def indr(ib, rep=None, root=None):
        c = dict(Q_BASE)
        c["independence"] = ib
        c["stat_report"] = rep if rep is not None else REP_Z5
        bl, wr, nt = [], [], []
        check_independence(c, bl, wr, nt, root)
        return bl, wr, nt

    def no_rows(d, **kw):
        out = {k: v for k, v in d.items() if k != "rows"}
        out.update(kw)
        return out

    expect("S105 inline rows are recomputed, not trusted",
           not b(indr(IE4), "") and n(indr(IE4), "measured from the rows"))
    expect("S106 a declared se_cluster the rows do not give blocks",
           b(indr({"unit": "paper", "n_units": 4, "n_obs": 40,
                   "empirical": dict(E_OK, se_cluster=0.02)}), "empirical.se_cluster"))
    expect("S107 a k_total that disagrees with the rows blocks",
           b(indr({"unit": "paper", "n_units": 4, "n_obs": 40,
                   "empirical": dict(E_OK, k_total=3)}), "empirical.k_total"))
    expect("S108 fewer than ten units warns that rho is an indication",
           w(indr(IE4), "only 4 paper"))
    expect("S109 a source path not in the repo blocks",
           b(indr({"unit": "paper", "n_units": 4, "n_obs": 40,
                   "empirical": no_rows(E_OK, source="results/nope.json")}, root="."),
             "does not exist"))
    expect("S110 a source without a repo root blocks instead of passing",
           b(indr({"unit": "paper", "n_units": 4, "n_obs": 40,
                   "empirical": no_rows(E_OK, source="results/x.json")}), "no repo root"))
    expect("S111 omitting rho_obs blocks: recomputing it is the point",
           b(indr({"unit": "paper", "n_units": 4, "n_obs": 40,
                   "empirical": {k: v for k, v in E_OK.items() if k != "rho_obs"}}),
             "empirical.rho_obs missing"))
    expect("S112 empirical rows and unknown_reason contradict each other",
           b(indr({"unit": "paper", "unknown_reason": "证据只给总数，未说是否来自独立检查",
                   "empirical": E_OK}), "either counted or unknown"))
    expect("S113 negative within-unit correlation is reported, not clipped",
           w(indr({"unit": "paper", "n_units": 5, "n_obs": 65, "empirical": E_NEG}),
             "outside [0,1)"))
    expect("S114 an icc_assumed below the measured rho warns as optimistic",
           w(indr({"unit": "paper", "n_units": 2, "n_obs": 100, "empirical": E_BIG,
                   "icc_assumed": 0.05}), "below the measured rho_obs"))

    def pair_emp(cal=None, why=None):
        A = {"id": "A", "kind": "quant_claim", "proportion": PA,
             "stat_report": dict(REP_Z38),
             "independence": {"unit": "paper", "n_units": 37, "n_obs": 487,
                              "compare": {"claim_id": "B", "self_units": 37, "self_obs": 487,
                                          "other_units": 20, "other_obs": 1455},
                              "empirical": {"n_units": 37, "n_obs": 487, "k_total": 7,
                                            "se_cluster": 0.007326, "deff": 1.8448,
                                            "rho_obs": 0.0695}}}
        B = {"id": "B", "kind": "quant_claim", "proportion": PB,
             "independence": {"unit": "paper", "n_units": 20, "n_obs": 1455,
                              "empirical": {"n_units": 20, "n_obs": 1455, "k_total": 81,
                                            "se_cluster": 0.025758, "deff": 18.3622,
                                            "rho_obs": 0.2420}}}
        if cal:
            A["independence"]["compare"]["caliber"] = cal
        if why:
            A["independence"]["compare"]["caliber_reason"] = why
        bl, wr, nt = [], [], []
        check_deff_pair(A, [A, B], bl, wr, nt)
        return bl, wr, nt

    expect("S115 two calibers that disagree without a declared caliber block",
           b(pair_emp(), "calibers disagree"))
    expect("S116 caliber=iid without a reason still blocks",
           b(pair_emp("iid"), "caliber_reason"))
    expect("S117 caliber=iid with a reason warns and keeps the number visible",
           w(pair_emp("iid", "引用图按论文聚簇但每篇只贡献少量引用，簇效应可忽略"),
             "reporting the i.i.d. caliber"))
    expect("S118 caliber=cluster_robust is a note, not a blocker",
           not b(pair_emp("cluster_robust"), "calibers disagree")
           and n(pair_emp("cluster_robust"), "cluster-robust caliber"))
    expect("S119 an unknown caliber is blocked by name",
           b(pair_emp("bootstrap"), "must be one of"))

    expect("S28 assertion count >= 135", ok + len(fail) >= 135)

    import tempfile as _tf
    def _ev(c, root):
        _b, _w, _n = [], [], []
        check_evidence_targets(c, root, _b, _w, _n)
        return _b, _w, _n
    def _st(c):
        _b, _w, _n = [], [], []
        check_claim_meta(c, _b, _w, _n)
        return _b, _w, _n
    with _tf.TemporaryDirectory() as _td:
        open(os.path.join(_td, "docs_x.md"), "w", encoding="utf-8").write("x")
        open(os.path.join(_td, "extra.md"), "w", encoding="utf-8").write("y")
        _base = {"id": "e", "kind": "quant_claim", "evidence": "docs_x.md"}
        expect("EV1a existing evidence is a note",
               n(_ev(dict(_base), _td), "found in the repository")
               and not b(_ev(dict(_base), _td), "not in the repository"))
        expect("EV1b missing evidence blocks",
               b(_ev(dict(_base, evidence="docs_missing.md"), _td), "not in the repository"))
        expect("EV1c evidence URL is not a file check",
               not b(_ev(dict(_base, evidence="https://example.org/x"), _td), "not in the repository"))
        expect("EV1d empty evidence blocks",
               b(_ev(dict(_base, evidence="  "), _td), "non-empty path or URL"))
        expect("EV1e evidence_extra missing blocks",
               b(_ev(dict(_base, evidence_extra=["extra.md", "gone.md"]), _td), "not in the repository"))
        expect("EV1f no repo root means no check",
               not b(_ev(dict(_base, evidence="whatever.md"), None), "not in the repository"))
    expect("EV2a unknown claim_status blocks",
           b(_st({"id": "s", "claim_status": "mostly"}), "no fifth state"))
    expect("EV2b unaccepted is a state",
           not b(_st({"id": "s", "claim_status": "unaccepted"}), "claim_status")
           and n(_st({"id": "s", "claim_status": "unaccepted"}), "declared"))
    expect("EV2c absent claim_status is silent",
           _st({"id": "s"}) == ([], [], []))

    def _rm(c, root):
        _b, _w, _n = [], [], []
        check_retraction_marked(c, root, _b, _w, _n)
        return _b, _w, _n
    with _tf.TemporaryDirectory() as _td6:
        open(os.path.join(_td6, "doc.md"), "w", encoding="utf-8").write("nothing to see\n")
        open(os.path.join(_td6, "marked.md"), "w", encoding="utf-8").write(
            "> 本条不成立，见 `r-1`\n")
        expect("EV6a an unaccepted claim its evidence never names warns",
               w(_rm({"id": "r-1", "claim_status": "unaccepted", "evidence": "doc.md"}, _td6),
                 "the sentence a reader sees still stands"))
        expect("EV6b the same claim marked in the evidence is a note",
               n(_rm({"id": "r-1", "claim_status": "unaccepted", "evidence": "marked.md"}, _td6),
                 "where a reader will see it")
               and not w(_rm({"id": "r-1", "claim_status": "unaccepted", "evidence": "marked.md"}, _td6),
                         "still stands"))
        expect("EV6c can_be_quoted=false without a retracted state is silent",
               _rm({"id": "r-2", "can_be_quoted": False, "evidence": "doc.md"}, _td6) == ([], [], []))
        expect("EV6d no state and no false is silent",
               _rm({"id": "r-3", "evidence": "doc.md"}, _td6) == ([], [], []))
        expect("EV6e a missing evidence file is left to EV1",
               _rm({"id": "r-4", "claim_status": "revoked", "evidence": "gone.md"}, _td6) == ([], [], []))
        expect("EV6f a URL evidence is not a text check",
               _rm({"id": "r-5", "claim_status": "revoked", "evidence": "https://x/y"}, _td6) == ([], [], []))
    # v0.4.21 / EV7: a unit that is present but empty
    expect("EV7a an empty unit warns",
           w(q(unit=""), "carries nothing"))
    expect("EV7b a whitespace unit warns",
           w(q(unit="   "), "carries nothing"))
    expect("EV7c an ASCII placeholder unit warns",
           w(q(unit="-"), "carries nothing"))
    expect("EV7d a real unit is silent",
           not w(q(unit="%"), "carries nothing"))
    expect("EV7e a missing unit still blocks (required list, not EV7)",
           b(q(unit=_DROP), "missing: unit"))
    _lg_exist = os.path.abspath(__file__)
    _lg_missing = os.path.join(_tf.gettempdir(), "zz_no_such_claims_ledger.json")

    def _lg(d, cl, p=_lg_exist):
        return check_ledger(d, cl, p)

    expect("EV3a empty ledger without a reason blocks",
           b(_lg({}, []), "without zero_claim_reason"))
    expect("EV3b a blank reason blocks",
           b(_lg({"zero_claim_reason": "   "}, []), "without zero_claim_reason"))
    expect("EV3c a reason under 20 chars blocks",
           b(_lg({"zero_claim_reason": "no data yet"}, []), "too short to check"))
    expect("EV3d 20 chars is a warning, not a blocker",
           (lambda r: not r[0] and bool(r[1]))(_lg({"zero_claim_reason": "x" * 20}, [])))
    expect("EV3e a missing claims file blocks",
           b(_lg({}, [], _lg_missing), "claims file not found"))
    expect("EV3f claims that are not a list block",
           b(_lg({"claims": {}}, {}), "must be a list"))
    expect("EV3g a reason on a non-empty ledger is a note",
           (lambda r: not r[0] and not r[1] and bool(r[2]))(
               _lg({"zero_claim_reason": "x" * 30}, [{"id": "a"}])))
    expect("EV3h a non-empty ledger without a reason is silent",
           _lg({}, [{"id": "a"}]) == ([], [], []))

    expect("EV4a a ledger declaring the current version is silent",
           _lg({"protocols_version": VERSION}, [{"id": "a"}]) == ([], [], []))
    expect("EV4b an older declared version is a note, not a warning",
           (lambda r: not r[0] and not r[1] and bool(r[2]))(
               _lg({"protocols_version": "v0.0.1"}, [{"id": "a"}])))
    expect("EV4c a future declared version blocks",
           b(_lg({"protocols_version": "v9.9.9"}, [{"id": "a"}]), "newer than the gate"))
    expect("EV4d an unparseable declared version warns",
           (lambda r: not r[0] and bool(r[1]))(
               _lg({"protocols_version": "0.4.2"}, [{"id": "a"}])))
    expect("EV4e an absent declared version is silent",
           _lg({}, [{"id": "a"}]) == ([], [], []))
    expect("EV4f a lag note coexists with the empty-ledger reason note",
           (lambda r: not r[0] and not r[1] and len(r[2]) == 2)(
               _lg({"protocols_version": "v0.0.1", "zero_claim_reason": "x" * 30}, [{"id": "a"}])))

    _todo_dir = os.path.join(_tf.gettempdir(), "zz_todo_%d" % os.getpid())
    os.makedirs(_todo_dir, exist_ok=True)

    def _td(body, name="claims-todo.md"):
        fp = os.path.join(_todo_dir, name)
        open(fp, "w", encoding="utf-8").write(body)
        return check_todo(fp)

    expect("EV5a an absent candidate list is silent",
           check_todo(os.path.join(_todo_dir, "no_such.md"))["notes"] == [])
    expect("EV5b an unstamped list is flagged stale",
           bool(_td("本文件由 `frontier-watch/tools/claim_scan.py` 生成。\n")["notes"]))
    expect("EV5c an older scanner version is flagged stale",
           (lambda i: i["stale"] is True and i["declared_version"] == "v0.8.2")(
               _td("本文件由 `frontier-watch/tools/claim_scan.py` **v0.8.2** 生成。\n")))
    expect("EV5d the current scanner version is silent",
           (lambda i: i["stale"] is False and i["notes"] == [])(
               _td("本文件由 `frontier-watch/tools/claim_scan.py` **%s** 生成。\n" % SCANNER_VERSION)))
    expect("EV5e a newer scanner version is reported, not blocked",
           (lambda i: i["stale"] is False and bool(i["notes"]))(
               _td("本文件由 `frontier-watch/tools/claim_scan.py` **v9.9.9** 生成。\n")))

    def _lint_case(body, name="doc.md"):
        with _tf.TemporaryDirectory() as _ld:
            fp = os.path.join(_ld, name)
            os.makedirs(os.path.dirname(fp), exist_ok=True)
            open(fp, "w", encoding="utf-8").write(body)
            return lint_docs(_ld)

    expect("DL1 a bare assertion still flags",
           any(x[2] == "已验证" for x in _lint_case("这个方案已验证。\n")))
    expect("DL2 a negation does not flag",
           not _lint_case("该主张不得当已验证能力引用。\n"))
    expect("DL3 a code path counts as a source",
           not _lint_case("## 已验证锚点图谱（`registry/anchors.json`）\n"))
    expect("DL4 a file:line reference counts as a source",
           not _lint_case("| `docs/x.md:12` | C 已验证测量链 |\n"))
    expect("DL5 a whole-sentence quote is a mention",
           not _lint_case('核验"这些确由已验证锚点得出"\n'))
    expect("DL6 a pre-registration file is not linted",
           not _lint_case("C-M1 已验证测量链。\n", os.path.join("external", "PREREGISTRATION.md")))
    expect("DL7 a bare quoted word is still a mention",
           not _lint_case("术语表：「已验证」属于禁用措辞。\n"))
    expect("DL8 an unrelated banned word still flags",
           any(x[2] == "显著提升" for x in _lint_case("该方案带来显著提升。\n")))
    print("%s self-test: %d assertions, %d ok, %d failed" % (VERSION, ok + len(fail), ok, len(fail)))
    for f in fail:
        print("  [XX] " + f)
    if not fail:
        print("selftest: PASS")
    return 0 if not fail else 1


ZERO_CLAIM_MIN_REASON = 20
# The scanner version this gate expects for protocols/claims-todo.md. Bumped in lockstep
# with tools/claim_scan.py; kept as a literal so the gate never shells out to the scanner.
SCANNER_VERSION = "v0.8.3"
TODO_VERSION_RE = re.compile(r"claim_scan\.py`?\s*\*{0,2}(v\d+\.\d+\.\d+)")
# Ledger self-declared judgement-set version: checked for parseability and ordering only,
# never required to equal the running gate.
DECL_VERSION_RE = re.compile(r"^v(\d+)\.(\d+)\.(\d+)$")


def _ver_tuple(s):
    mt = DECL_VERSION_RE.match(str("" if s is None else s).strip())
    if not mt:
        return None
    return tuple(int(x) for x in mt.groups())


def check_todo(path, expected=None):
    """A candidate list that does not name the rules that produced it cannot be told
    apart from one produced by older, narrower rules. v0.8.2 widened the candidate set
    on these 13 repos from 131 to 160; a list generated before that simply omits 29
    candidates, and a number that is not on the list cannot be reviewed.

    Notes only, never warnings: the list is an input to registration, not a verdict, and
    marking every stale list would turn five passing repos yellow for the same reason.
    """
    expected = expected or SCANNER_VERSION
    info = {"file": path, "exists": False, "declared_version": None,
            "expected_version": expected, "stale": None, "notes": []}
    if not path or not os.path.exists(path):
        return info
    info["exists"] = True
    try:
        txt = open(path, encoding="utf-8", errors="replace").read()
    except Exception:
        return info
    mt = TODO_VERSION_RE.search(txt)
    if not mt:
        info["stale"] = True
        info["notes"].append("claims-todo.md does not name the claim_scan version that produced it: an unstamped list is indistinguishable from one produced by older rules, and the candidates only newer rules catch are missing without a trace")
        return info
    dec = mt.group(1)
    info["declared_version"] = dec
    dt, et = _ver_tuple(dec), _ver_tuple(expected)
    if dt and et and dt < et:
        info["stale"] = True
        info["notes"].append("claims-todo.md was produced by claim_scan %s, current is %s: anything only the newer rules catch is not on the list, so a review of it reviews an incomplete candidate set" % (dec, expected))
    elif dt and et and dt > et:
        info["stale"] = False
        info["notes"].append("claims-todo.md names claim_scan %s, newer than the %s this gate was built against: the gate cannot vouch for rules it does not know" % (dec, expected))
    else:
        info["stale"] = False
    return info


def check_ledger(data, claims, path):
    """EV3: the ledger itself, not any single claim.

    Two things are checked. A ledger with zero claims must carry zero_claim_reason of at least
    ZERO_CLAIM_MIN_REASON characters, because "empty by evidence" and "empty by omission" look
    identical in every other field. A missing claims file blocks outright: it reads as zero claims,
    so deleting the file would otherwise pass the gate with nothing written down.

    A zero_claim_reason kept on a non-empty ledger is only a note. semi-equip-audit uses the field
    that way on purpose -- it says "was empty, is now 1 claim" and explains where the remaining
    numbers went -- so treating reason-plus-claims as a contradiction would reject a correct record.
    """
    blockers, warns, notes = [], [], []
    if not os.path.exists(path):
        blockers.append("claims file not found: %s -- an absent ledger reads as zero claims, so "
                        "removing the file would pass the gate without a trace; restore the file "
                        "and declare zero_claim_reason there instead" % path)
        return blockers, warns, notes
    if not isinstance(claims, list):
        blockers.append("claims must be a list, got %s: the ledger cannot be enumerated"
                        % type(claims).__name__)
        return blockers, warns, notes
    _dv = data.get("protocols_version") if isinstance(data, dict) else None
    if _dv is not None:
        _dt = _ver_tuple(_dv)
        _tt = _ver_tuple(VERSION)
        if _dt is None:
            warns.append("protocols_version=%r is not vX.Y.Z: the field records which judgement set the ledger was written against, and an unparseable value cannot be tied to any of them" % (_dv,))
        elif _tt is not None and _dt > _tt:
            blockers.append("protocols_version=%s claims a judgement set newer than the gate itself (%s): a ledger cannot be read against checks that do not exist yet" % (_dv, VERSION))
        elif _tt is not None and _dt < _tt:
            notes.append("protocols_version=%s is older than the gate (%s): the ledger was written for older checks, and every check added after %s applies only where its own fields are declared" % (_dv, VERSION, _dv))
    reason = data.get("zero_claim_reason") if isinstance(data, dict) else None
    if claims:
        if reason is not None:
            notes.append("zero_claim_reason is declared on a ledger holding %d claims: kept as a "
                         "record of the earlier empty state, not read as a contradiction"
                         % len(claims))
        return blockers, warns, notes
    txt = str(reason or "").strip()
    if not txt:
        blockers.append("ledger declares 0 claims without zero_claim_reason: an empty ledger has to "
                        "say why it is empty, otherwise a cleared or truncated ledger is "
                        "indistinguishable from a finished one")
    elif len(txt) < ZERO_CLAIM_MIN_REASON:
        blockers.append("zero_claim_reason is too short to check (%d chars < %d): name what is "
                        "missing and where it would have come from"
                        % (len(txt), ZERO_CLAIM_MIN_REASON))
    else:
        warns.append("ledger declares 0 claims, so nothing was checked: the reason is on record "
                     "(%s)" % txt[:60])
    return blockers, warns, notes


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
    data = {}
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

    # v0.4.16 / EV3: before this, an empty ledger passed without a trace. `claims: []`, or no
    # claims file at all, produced n_claims=0 with no blocker and no warning, so removing the
    # ledger turned the gate green and nothing downstream could tell it had happened. Every other
    # bypass in this tool leaves a record (OBS-006, OBS-010); this one left none (OBS-016).
    ledger_blockers, ledger_warns, ledger_notes = check_ledger(data, claims, args.claims)
    _todo_info = check_todo(os.path.join(args.repo, "protocols", "claims-todo.md")
                            if args.repo else None)
    _ledger_dev = data.get("protocols_version") if isinstance(data, dict) else None
    _ledger_dt, _ledger_tt = _ver_tuple(_ledger_dev), _ver_tuple(VERSION)
    _ledger_lag = bool(_ledger_dt and _ledger_tt and _ledger_dt < _ledger_tt)
    if ledger_blockers:
        worst = max(worst, 2)
    elif ledger_warns:
        worst = max(worst, 1)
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
        check_distribution(c, blockers, warns, notes)
        check_evidence_targets(c, args.repo, blockers, warns, notes)
        check_retraction_marked(c, args.repo, blockers, warns, notes)
        check_claim_meta(c, blockers, warns, notes)
        # v0.4.13: a quant_claim can carry independence too (single-side rates do). Until now the
        # block was only read on stat_test, so an empirical declaration there would have been a
        # field nobody validated -- exactly the shape OBS-006 is about.
        if kind != "stat_test" and isinstance(c.get("independence"), dict):
            check_independence(c, blockers, warns, notes, args.repo)
        check_deff_pair(c, claims, blockers, warns, notes)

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
           "ledger": {"file": args.claims, "exists": os.path.exists(args.claims),
                      "n_claims": len(claims),
                      "declared_version": _ledger_dev, "tool_version": VERSION,
                      "version_lag": _ledger_lag,
                      "blockers": ledger_blockers, "warnings": ledger_warns,
                      "notes": ledger_notes},
           "claims_todo": _todo_info,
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
        if ledger_blockers or ledger_warns or ledger_notes:
            print("\nledger (%s): %d claims" % (args.claims, len(claims)))
            if _ledger_dev is not None:
                print("    declared version: %s (gate %s%s)" % (_ledger_dev, VERSION, ", lagging" if _ledger_lag else ""))
            for _lg_b in ledger_blockers:
                print("    blocker: " + _lg_b)
            for _lg_w in ledger_warns:
                print("    warning: " + _lg_w)
            for _lg_n in ledger_notes:
                print("    note:    " + _lg_n)
        if _todo_info["exists"]:
            print("\nclaims-todo (%s): scanner %s (gate expects %s)"
                  % (_todo_info["file"], _todo_info["declared_version"] or "unstated",
                     _todo_info["expected_version"]))
            for _td_n in _todo_info["notes"]:
                print("    note:    " + _td_n)
        print("\nverdict: " + out["verdict"])
    return worst


if __name__ == "__main__":
    sys.exit(main())
