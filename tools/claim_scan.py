#!/usr/bin/env python3
"""Find quantitative assertions in Markdown, CSV/TSV ledgers and JSON ledgers so their authors
can decide what to register.

Purpose: a repo with an empty protocols/claims.json passes the CI gate trivially, which means
"adopted the protocol" and "constrained by the protocol" are different states. This tool bridges
them by listing every number that looks like a claim, with its location. It does not judge truth
and does not write claims.json - registration stays a human decision.

    # local checkout (works in CI)
    python tools/claim_scan.py --path . --out protocols/claims-todo.md

    # remote repos, needs GITHUB_TOKEN
    python tools/claim_scan.py --repos YIMENGLAOSHI/medimaging-audit --out /tmp/x.md

    # machine readable
    python tools/claim_scan.py --path . --json

Why tables matter (v0.6.0): a repo can keep its real ledger in ledger/*.csv or registry/*.json and
have almost no numbers in Markdown. Scanning Markdown alone reported 0 candidates for
solid-state-audit while ledger/claims.csv held 14 rows of claims. A clean Markdown scan is not
evidence that a repo has nothing to register - it may just mean the ledger lives elsewhere.

What it catches: percentages, multipliers (x / 倍), money with a comparison verb, agent metrics.
What it misses: Chinese numerals ("三倍", "一半"), ranges ("60 to 80"), numbers split across lines,
numbers packed purely in a numeric column with no percent sign (e.g. energy_density_wh_kg=400).
What it over-reports: preregistered thresholds, budget tables, audit criteria - all of which are
inputs rather than results, and should be registered as kind="general" or left out entirely.
Typed ledgers (v0.7.0): tables were scanned by string cues only, so registry/claims/*.claim.json
entries shaped like {"value": 0.986, "unit": "proportion"} were invisible - they carry no percent
sign. The more disciplined the ledger, the lower the recall, which is exactly backwards. Now an
entry with a numeric value key plus a unit key is a candidate regardless of punctuation. Pass
--no-schema to get the v0.6.0 behaviour back.

Silent reads (v0.8.0): remote file reads failed quietly before, via bare `continue`. A file that
could not be fetched looked identical to a file with nothing in it, so a scan could lose
candidates and still print a clean table. Failures are now retried twice, then reported: the
result carries "failures", the todo template prints a warning banner, and the CLI line shows
READ_FAILED=n. Turning that on immediately exposed the next bug: paths were never URL-quoted, so
every non-ASCII filename (docs/审计方法.md and friends) had never been scanned at all. Across the
13 audit repos that was 29 missing candidates out of 101. Percent-encode before you request.

Text-only entries (v0.8.1): the schema path required two flat fields before it looked at
anything, so an entry shaped {"text": "..."} was dropped whole. That is precisely the shape of
materials-ria-audit's registry/claims/*.claim.json and of any JSON ledger written by someone who
would otherwise have written a Markdown list. Prose is still a place claims live; if the entry
carries a quantifier, it is a candidate. Note the direction of the fix: the tool now sees more,
it does not decide more. Whether a scanned entry is this repo's own result or a claim it is
auditing stays a human judgement - and for materials-ria-audit it is the latter.

Self-test (v0.8.2): 41 assertions, `--self-test`, no network. Three versions shipped before the
first assertion existed, and two of them carried defects that a five-line test would have caught.
The text-only miss above was found by the self-test on its first run, after the v0.7.0 and v0.8.0
retrospectives had both declared the scanner fixed. Reading the code and reasoning about it did
not find it; executing a claim about it did.

Magnitude signals (v0.8.2): classify() only accepted percentages, multiples and priced
comparisons, so every absolute quantity - "3.8 万颗", ">1000 万用户", "260-480 Wh/kg",
"9024 台" - produced no candidate at all. On leo-constellation-audit that hid the repo's single
most important number, the 3.8 万 wanxing total, which a human had registered by hand while the
scanner reported four percentage lines. Recall, not verdicts: an unlisted number cannot be
reviewed, and "the scanner found nothing" was being read as "there is nothing to register".
Two limits keep the new rule from flooding the list. Currency amounts are stripped before the
match, so "预算是 500 万元" stays out (a budget is not a result). In ledger tables the rule only
reads result columns: test_method, reference_standard, source, as_of and *_est/_plan/_weeks/
_status columns are excluded, because a sample plan of "3 台/型号" is a method parameter and was
the single largest noise source (14 of 42 new candidates on minilidar-supply-audit).
Measured before merging, per the same discipline as v0.8.0: 13 audit repos, 131 -> 160
candidates (+22.1%), 29 new, ~17% of those already registered by hand, remaining noise two
currency-plus-magnitude lines. Detail in frontier-watch docs/104-numeric-signal-recall-gap.md.
"""
import argparse
import csv
import datetime
import io
import json
import os
import re
import sys


SKIP_DIRS = (".git", ".github", "node_modules", "__pycache__", "venv", ".venv", ".lake")
# Markdown we never scan: the protocol text itself, the generated todo list, changelogs.
SKIP_NAMES = ("protocols.md", "changelog.md", "license.md", "claims-todo.md")
# Table/JSON files we never scan: package manifests carry version numbers that are not claims.
TABLE_SKIP_NAMES = ("package.json", "package-lock.json", "tsconfig.json", "composer.json")
TABLE_SKIP_SUFFIX = ("-lock.json", ".lock.json")
# The gate registry is the *output* of this process, so scanning it would report every registered
# claim as an unregistered candidate. Skip it by exact path, not by basename: a repo may keep its
# own authoritative ledger at registry/claims.json or registry/claims/*.claim.json, and those are
# exactly the files worth scanning.
GATE_REGISTRY = ("protocols/claims.json", "protocols/claims.example.json")
TABLE_EXTS = (".csv", ".tsv")
JSON_EXTS = (".json",)
# A JSON blob larger than this is raw harvested data, not a ledger of stated claims.
MAX_JSON_BYTES = 150_000
# Only descend into dict values whose key looks like a ledger container.
JSON_LEDGER_KEYS = ("claims", "claim", "statements", "statement", "conclusions", "conclusion",
                    "results", "result", "findings", "finding", "entries", "items", "rows",
                    "records", "checks", "assertions")
# Columns that carry the human sentence of the claim, preferred for the excerpt.
# v0.7.0: structural recognition of typed ledger entries.
# A ledger that stores {"value": 0.986, "unit": "proportion"} carries exactly the same
# claim as "98.6%" written in prose; only the second one is visible to regex.
VALUE_KEYS = ("value", "values", "estimate", "point_estimate", "statistic", "observed",
              "measured", "result", "p_value", "pvalue", "rate", "ratio", "score",
              "mean", "median", "proportion")
UNIT_KEYS = ("unit", "units", "dimension", "quantity", "scale", "metric", "measure")
USE_SCHEMA = True  # --no-schema turns the v0.7.0 structural path off
PROPORTION_UNITS = ("proportion", "ratio", "fraction", "rate", "percent", "pct",
                    "share", "fraction_of_total")
MAIN_COL_KEYS = ("claim_text", "claimtext", "claim", "statement", "text", "conclusion",
                 "finding", "描述", "宣称", "结论", "表述")

PCT = re.compile(r"\d+(?:\.\d+)?\s*%")
MULT = re.compile(r"\d+(?:\.\d+)?\s*[×倍]")
MAGNITUDE = re.compile(r"\d+(?:\.\d+)?\s*(?:万|亿|Wh/kg|Wh/Kg|GWh|MWh|kWh|kW|MW|GW|颗|款|台|件)")
MONEY_AMT = re.compile(r"[¥$￥]?\s*\d[\d,\.]*\s*(?:万|亿)?\s*(?:元|美元|RMB|USD)")
MAG_COL_EXCLUDE = ("test_method", "reference_standard", "method", "standard", "protocol",
                   "source", "sources", "as_of", "date", "note", "notes", "remark", "reason",
                   "url", "link", "evidence", "basis", "dimension", "id", "ref", "commit", "sha",
                   "sample_plan", "cost_band_cny_est", "lead_time_weeks_est", "closes_when", "price_status")
MAG_COL_EXCLUDE_RE = re.compile(r"(?:^|_)(?:est|plan|weeks|week|when|status|band|budget|target|forecast|deadline)$")
MONEY = re.compile(r"[¥$￥]\s*\d|\d+(?:\.\d+)?\s*(?:亿元|万元|亿美元|元/|美元)")
COMPARE = re.compile(r"提升|提高|降低|下降|优于|超过|快了|缩短|增长|减少|领先|劣于")
AGENT = re.compile(r"pass@k|pass\^k|pass_pow|准确率|召回|F1|AUROC|成功率|通过率|得分", re.I)
SAMPLE = re.compile(r"\bn\s*=\s*\d+|\d+\s*(?:个|道|条|例)(?:任务|题|样本|测试)")

# Bumped whenever the candidate rules change: a todo list that does not say which
# rules produced it cannot be told apart from one produced by older, narrower rules.
VERSION = "v0.8.3"

TMPL = """# claims 待登记清单（自动扫描，非结论）

本文件由 `frontier-watch/tools/claim_scan.py` **__SV__** 生成，扫描日 __SD__。
本次参数：`__SC__`
**它不是结论，也不判定真伪**——只是把带数字的表述摆出来，让作者决定哪些要登记。

> 版本行的用途：扫描规则变更会改变候选集合（v0.8.2 补量级信号时 13 仓 131 → 160）。
> 清单若由旧版生成，它列出的候选就不完整，而**未列出的数字无法被审阅**。

## 为什么要有这一步

`protocols/claims.json` 为空时，CI 门禁必然通过。这意味着**接入不等于受约束**：
真正的约束从第一条 claim 登记开始。本清单是那个起点。

规则：**未登记进 `claims.json` 的量化表述，对外不构成结论。**

## 扫描范围

本次扫描 __NF__ 个 Markdown 文件、__NT__ 个表格/JSON 台账文件，共命中 __NC__ 条量化表述候选
（Markdown __NMD__ 条，台账 __NTB__ 条）。

台账也算候选，是因为**宣称为不因换了文件格式就不算宣称**。把数字写进 `ledger/*.csv`
或 `registry/*.json` 不会让它消失，只会让只扫 Markdown 的工具漏掉它。

__TABLE__
## 怎么处理每一条

三种处置，选一种写进 `protocols/claims.json`：

| 处置 | 含义 | 示例 |
|---|---|---|
| 登记为 claim | 这是对外结论，需满足协议字段 | `{"id": "...", "kind": "stat_test", "evidence": "docs/RESULTS.md", ...}` |
| 标 `kind: general` | 是描述性数字，不构成结论 | 阈值、预算、参数设定 |
| 从文档删除 | 既不是结论又不该保留 | 无来源的漂亮数字 |

字段要求见 [docs/90-unified-ci.md](https://github.com/YIMENGLAOSHI/frontier-watch/blob/main/docs/90-unified-ci.md)，
阈值依据见 [docs/91-field-calibration.md](https://github.com/YIMENGLAOSHI/frontier-watch/blob/main/docs/91-field-calibration.md)。

**来自台账的候选**多一道工序：台账是自有权威记录，`protocols/claims.json` 只是门禁桥接。
桥接时不要复制台账全文，只登记那些**对外会被人引用**的行；台账其余行留在原地，
但它们同样受这条约束：未桥接 = 对外不构成结论。

## 建议 kind 的局限

自动给出的 `agent_eval` / `stat_test` 只是按上下文词猜的：

- 猜成 `agent_eval` 但本仓没有 k 次重复试验 → 应改 `stat_test` 或 `general`
- 猜成 `stat_test` 但其实是预注册阈值 → 应改 `general`

## 扫描器的已知漏报与误报

- **漏**：中文数字（"三倍""一半"）、区间表述（"60 到 80"）、表格跨行的数值
- **漏**：纯数值列（如 `energy_density_wh_kg=400`）没有百分号或倍数时抓不到，需人工看台账
- **误**：预注册判据表里的阈值、预算表里的金额、审计判据（如 `≥20%` 是判据不是结果）
- **误**：`data/*.json` 类原始采集数据里的统计量，不是本仓宣称

清单里出现不等于有问题；清单里不出现也不等于没问题。

**位置带 ⚠ 前缀的**：该路径在仓库文件树里不存在。登记前必须换成仓库内真实路径，否则 `evidence` 会指向不存在的文件，门禁无法核对。

## 当前状态

__STATUS__
"""


def _strip_money(t):
    """Drop currency amounts so budget lines are not read as magnitude signals."""
    return MONEY_AMT.sub(" ", t)


def classify(s, mag_scope=None):
    """Return (kind, signals) if the line looks like a quantitative claim, else None."""
    has_pct, has_mult, has_money = bool(PCT.search(s)), bool(MULT.search(s)), bool(MONEY.search(s))
    has_mag = bool(MAGNITUDE.search(_strip_money(s if mag_scope is None else mag_scope)))
    if not (has_pct or has_mult or has_mag or (has_money and COMPARE.search(s))):
        return None
    kind = "agent_eval" if (AGENT.search(s) or SAMPLE.search(s)) else "stat_test"
    sig = []
    if has_pct:
        sig.append("pct")
    if has_mult:
        sig.append("mult")
    if has_money:
        sig.append("money")
    if has_mag:
        sig.append("magnitude")
    if COMPARE.search(s):
        sig.append("compare")
    return kind, sig


def scan_text(text, rel):
    out = []
    in_fence = False
    for i, raw in enumerate(text.splitlines(), 1):
        if raw.strip().startswith(("```", "~~~")):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        s = raw.strip()
        if len(s) < 8 or s.startswith(("|--", "|---")) or "frontier-watch/blob" in s or "protocols/claims" in s:
            continue
        c = classify(s)
        if not c:
            continue
        kind, sig = c
        out.append({"file": rel, "pos": str(i), "src": "md", "kind": kind, "signals": sig,
                    "excerpt": re.sub(r"\s+", " ", s)[:110]})
    return out


def _main_cell(pairs):
    for k, v in pairs:
        if k.lower() in MAIN_COL_KEYS:
            return v
    return ""


def scan_table(text, rel):
    """Scan a CSV/TSV ledger row by row. Row numbers are real file line numbers."""
    out = []
    if text.startswith("\ufeff"):
        text = text[1:]
    delim = "\t" if rel.lower().endswith(".tsv") else ","
    try:
        rows = list(csv.reader(io.StringIO(text), delimiter=delim))
    except Exception:
        return out
    if len(rows) < 2:
        return out
    head = [h.strip() for h in rows[0]]
    if len(head) < 2:
        return out  # a single column is a list, not a ledger
    for i, row in enumerate(rows[1:], 2):
        if not any(c.strip() for c in row):
            continue
        pairs = [(h, v.strip()) for h, v in zip(head, row)
                 if v.strip() and v.strip().upper() not in ("NA", "N/A", "-")]
        if not pairs:
            continue
        joined = " | ".join("%s=%s" % (h, v) for h, v in pairs)
        mag_scope = " | ".join(v for h, v in pairs
                               if h.lower() not in MAG_COL_EXCLUDE
                               and not MAG_COL_EXCLUDE_RE.search(h.lower()))
        c = classify(joined, mag_scope)
        if not c:
            continue
        kind, sig = c
        main = _main_cell(pairs)
        out.append({"file": rel, "pos": str(i), "src": "table", "kind": kind, "signals": sig,
                    "excerpt": re.sub(r"\s+", " ", (main or joined))[:110],
                    "row": {h: v for h, v in pairs}})
    return out


def _is_num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _schema_signal(flat):
    """A typed ledger entry is a candidate even when no string signal fires.

    v0.6.0 judged everything by string cues ("%", "\u500d", "mult"). That misses the most
    disciplined ledgers on purpose: registry/claims/*.claim.json stores
    {"value": 0.986, "unit": "proportion"}, which contains no percent sign at all.
    The cleaner a repo's ledger, the more invisible it became. This closes that gap by
    recognising the (value, unit) pair structurally instead of lexically.
    """
    if not USE_SCHEMA:
        return None
    vkey = None
    for k in flat:
        if k.lower() in VALUE_KEYS and _is_num(flat[k]):
            vkey = k
            break
    if vkey is None:
        return None
    ukey = None
    unit = None
    for k in flat:
        if k.lower() in UNIT_KEYS:
            v = flat[k]
            if isinstance(v, str) and v.strip():
                ukey, unit = k, v.strip()
                break
    if ukey is None:
        return None
    low = unit.lower()
    if low in PROPORTION_UNITS or "%" in low or "pct" in low or "percent" in low:
        kind = "stat_test"
    else:
        kind = "general"
    return kind, ["schema:%s+%s" % (vkey, ukey), "unit=%s" % unit]


def _text_signal(flat):
    """An entry whose only content is prose still carries its claim in that prose.

    v0.7.0 required >= 2 flat fields, so claims shaped {text: "..."} were dropped whole before
    any check ran. Those are the exact shape materials-ria-audit uses, and also what a JSON
    ledger looks like when someone writes it the way a Markdown list would have been written.
    """
    for k, v in flat.items():
        if isinstance(v, str) and len(v) >= 8:
            c = classify(v)
            if c:
                return c[0], c[1] + ["field:%s" % k]
    return None


def scan_json_ledger(text, rel):
    """Scan a JSON ledger. Only list-of-objects structures count; arbitrary blobs are ignored.

    Two ways in, either is enough:
      1. string cues via classify()  -- v0.6.0 behaviour, needs >= 3 flat fields;
      2. a structural (value, unit) pair -- v0.7.0, needs >= 2 flat fields.
    """
    try:
        doc = json.loads(text)
    except Exception:
        return []
    out = []

    def emit(flat, pos, kind, sig):
        joined = " | ".join("%s=%s" % (k, v) for k, v in flat.items())
        pairs = [(k, str(v)) for k, v in flat.items()]
        main = _main_cell(pairs)
        out.append({"file": rel, "pos": pos, "src": "table", "kind": kind,
                    "signals": sig,
                    "excerpt": re.sub(r"\s+", " ", (main or joined))[:110],
                    "row": {k: str(v) for k, v in flat.items()}})

    def walk(node, depth, idx):
        if depth > 3 or len(out) > 400:
            return
        pos = "/".join(idx) or "1"
        if isinstance(node, list):
            for i, it in enumerate(node, 1):
                walk(it, depth + 1, idx + [str(i)])
        elif isinstance(node, dict):
            flat = {k: v for k, v in node.items()
                    if isinstance(v, (str, int, float)) and not isinstance(v, bool)}
            if flat:
                c = None
                if len(flat) >= 3:
                    c = classify(" | ".join("%s=%s" % (k, v) for k, v in flat.items()))
                if c:
                    emit(flat, pos, c[0], c[1])
                else:
                    s = _schema_signal(flat) or _text_signal(flat)
                    if s:
                        emit(flat, pos, s[0], s[1])
            for k, v in node.items():
                if isinstance(v, (list, dict)) and str(k).lower() in JSON_LEDGER_KEYS:
                    walk(v, depth + 1, idx + [str(k)])

    walk(doc, 0, [])
    return out


def _skip_table(rel):
    """True if this table/JSON file must not be scanned.

    The gate registry is matched by full path (suffix-matched, so absolute paths work too), not by
    basename: a repo may keep its own authoritative ledger at registry/claims.json or
    registry/claims/*.claim.json, and those are exactly the files worth scanning.
    """
    low = rel.lower().replace("\\", "/")
    if any(low == g or low.endswith("/" + g) for g in GATE_REGISTRY):
        return True
    base = os.path.basename(low)
    return base in TABLE_SKIP_NAMES or base.endswith(TABLE_SKIP_SUFFIX)


def _collect(root):
    mds, tables = [], []
    for dp, dirs, names in os.walk(root):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        for n in names:
            low = n.lower()
            p = os.path.join(dp, n)
            if low.endswith(".md"):
                if low not in SKIP_NAMES:
                    mds.append(p)
            elif low.endswith(TABLE_EXTS) or low.endswith(JSON_EXTS):
                if _skip_table(p):
                    continue
                if low.endswith(JSON_EXTS):
                    try:
                        if os.path.getsize(p) > MAX_JSON_BYTES:
                            continue
                    except OSError:
                        continue
                tables.append(p)
    mds.sort(key=lambda p: (0 if os.path.basename(p).lower().startswith("readme") else 1, p))
    # Ledgers first: they are where the numbers actually live.
    tables.sort(key=lambda p: (0 if any(k in p.lower() for k in ("ledger", "claims", "registry", "result")) else 1, p))
    return mds, tables


def scan_local(root, max_files=14, max_tables=20):
    mds, tables = _collect(root)
    mds, tables = mds[:max_files], tables[:max_tables]
    cands = []
    for p in mds:
        try:
            text = open(p, encoding="utf-8", errors="replace").read()
        except OSError:
            continue
        cands += scan_text(text, os.path.relpath(p, root))
    for p in tables:
        try:
            text = open(p, encoding="utf-8", errors="replace").read()
        except OSError:
            continue
        rel = os.path.relpath(p, root)
        cands += scan_table(text, rel) if rel.lower().endswith(TABLE_EXTS) else scan_json_ledger(text, rel)
    for c in cands:
        c["exists"] = os.path.exists(os.path.join(root, c["file"]))
    return {"repo": os.path.basename(os.path.abspath(root)), "n_files": len(mds),
            "n_tables": len(tables), "candidates": cands}


def scan_remote(repo, max_files=14, max_tables=20):
    import base64
    import urllib.parse
    import urllib.request

    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")

    def api(url):
        h = {"Accept": "application/vnd.github+json", "User-Agent": "claim_scan"}
        if token:
            h["Authorization"] = "Bearer " + token
        r = urllib.request.Request(url, headers=h)
        with urllib.request.urlopen(r, timeout=40) as x:
            return json.loads(x.read().decode())

    tree = api("https://api.github.com/repos/%s/git/trees/main?recursive=1" % repo)
    blobs = [(t["path"], t.get("size", 0)) for t in tree.get("tree", []) if t["type"] == "blob"]
    paths = [p for p, _ in blobs]

    def ok(p, exts):
        low = os.path.basename(p).lower()
        if any(s in p for s in SKIP_DIRS):
            return False
        return p.lower().endswith(exts)

    mds = [p for p in paths if ok(p, (".md",)) and os.path.basename(p).lower() not in SKIP_NAMES]
    tables = []
    for p, size in blobs:
        if _skip_table(p):
            continue
        if not ok(p, TABLE_EXTS + JSON_EXTS):
            continue
        if p.lower().endswith(JSON_EXTS) and size > MAX_JSON_BYTES:
            continue
        tables.append(p)
    mds.sort(key=lambda p: (0 if os.path.basename(p).lower().startswith("readme") else 1, p))
    tables.sort(key=lambda p: (0 if any(k in p.lower() for k in ("ledger", "claims", "registry", "result")) else 1, p))
    mds, tables = mds[:max_files], tables[:max_tables]

    cands = []
    failures = []
    for p in mds + tables:
        text = None
        for attempt in range(3):
            try:
                cur = api("https://api.github.com/repos/%s/contents/%s"
                         % (repo, urllib.parse.quote(p)))
                text = base64.b64decode(cur["content"]).decode("utf-8", "replace")
                break
            except Exception:
                if attempt < 2:
                    import time as _t
                    _t.sleep(1.5)
        if text is None:
            # Silence here is how a scan loses candidates and still looks clean:
            # one unreachable file reads exactly like a file with nothing in it.
            failures.append(p)
            continue
        if p.lower().endswith(TABLE_EXTS):
            cands += scan_table(text, p)
        elif p.lower().endswith(JSON_EXTS):
            cands += scan_json_ledger(text, p)
        else:
            cands += scan_text(text, p)
    known = set(paths)
    for c in cands:
        c["exists"] = c["file"] in known
    return {"repo": repo, "n_files": len(mds), "n_tables": len(tables),
            "candidates": cands, "failures": failures}


def render(res):
    sc = res.get("scanner") or {}
    sv = sc.get("version") or VERSION
    sd = sc.get("date") or datetime.date.today().isoformat()
    scmd = sc.get("cmd") or "(not recorded)"
    cands = res["candidates"]
    failures = res.get("failures") or []
    n_tables = res.get("n_tables", 0)
    n_md = sum(1 for c in cands if c.get("src") != "table")
    n_tb = len(cands) - n_md
    if cands:
        rows = ["| 位置 | 来源 | 建议 kind | 信号 | 摘录 |", "|---|---|---|---|---|"]
        for c in cands:
            ex = c["excerpt"].replace("|", "\\|")
            if len(ex) > 96:
                ex = ex[:93] + "..."
            loc = "%s:%s" % (c["file"], c["pos"])
            if c.get("exists") is False:
                loc = "\u26a0 " + loc
            src = "台账" if c.get("src") == "table" else "Markdown"
            rows.append("| `%s` | %s | %s | %s | %s |" % (loc, src, c["kind"], ",".join(c["signals"]), ex))
        table = "\n".join(rows) + "\n\n"
        status = "%d 条候选，**均未登记**。在登记之前，本仓的量化结论对外不成立。\n" % len(cands)
    else:
        table = ""
        status = ("未命中量化表述候选。可能原因：本仓 Markdown 与台账都较少（本次扫描 __NF__ 个 Markdown、"
                  "__NT__ 个台账），或表述不含百分号与倍数。**这不代表本仓没有对外宣称**，只是扫描器没抓到。\n")
    if failures:
        warn = ("\n> **本次有 %d 个文件读取失败，候选数不完整。** 失败文件不等于无候选，"
                "重跑后再下结论。\n>\n> " % len(failures)) + "、".join("`%s`" % f for f in failures[:10]) + "\n"
    else:
        warn = ""
    return (TMPL.replace("__NF__", str(res["n_files"])).replace("__NT__", str(n_tables))
             .replace("__NC__", str(len(cands))).replace("__NMD__", str(n_md))
            .replace("__NTB__", str(n_tb))
            .replace("__SV__", sv).replace("__SD__", sd).replace("__SC__", scmd)
            .replace("__TABLE__", table).replace("__STATUS__", warn + status))


def self_test():
    """Self-contained checks. No network. Fixtures go to a fixed temp subdir.

    Added late: this tool shipped 0.6/0.7/0.8 before it had a single assertion, and two of
    those versions carried silent defects that a self-test would have caught in seconds -
    unreadable files and unencoded paths both produced plausible-looking output. A tool that
    prints numbers must be able to prove its own.
    """
    import tempfile
    import urllib.parse

    fails = []
    passed = [0]

    def check(name, cond, detail=""):
        if cond:
            print("[OK]   %s" % name)
            passed[0] += 1
        else:
            print("[FAIL] %s %s" % (name, detail))
            fails.append(name)

    # --- 1. classify: what counts as a quantitative claim
    check("pct 命中", classify("良率 97.2% 通过认证") is not None)
    check("mult(倍) 命中", classify("成本差 3 倍") is not None)
    check("mult(x) 命中", classify("吞吐 2.5× 于基线") is not None)
    check("money+compare 命中", classify("单机成本降低 30 元/小时") is not None)
    check("money 无 compare 不命中", classify("预算是 500 万元") is None)
    check("纯数值不命中", classify("烘烤温度 400K 保持 30 分钟") is None)
    check("只有比较词不命中", classify("显著提升了整体表现") is None)

    # --- 1b. magnitude signals (v0.8.2): absolute quantities, without reading budgets
    check("magnitude 万颗命中", classify("千帆 1.5 万 + GW 1.3 万 = 3.8 万颗") is not None)
    check("magnitude 千万用户命中", classify("Starlink 用户数 >1000 万") is not None)
    check("magnitude 能量密度命中", classify("固态电池 260-480 Wh/kg") is not None)
    check("magnitude 计入 signals",
          "magnitude" in (classify("达芬奇装机 9024 台") or (None, []))[1])
    check("预算金额不触发量级", classify("预算是 500 万元") is None)
    check("表格 计划列不触发量级",
          scan_table("dimension,blocking,sample_plan,test_method\n"
                     "latency_ms,yes,3 台/型号,LED 与振镜同步台架\n", "x.csv") == [])
    check("表格 结果列仍触发",
          len(scan_table("claim_text,value,unit\n达芬奇装机 9024 台,9024,台\n", "x.csv")) >= 1)

    # --- 2. kind selection
    k = classify("准确率 92% 高于基线")
    check("agent_eval 由准确率触发", bool(k) and k[0] == "agent_eval", str(k))
    k2 = classify("失重率 0.3% 达标")
    check("stat_test 为默认", bool(k2) and k2[0] == "stat_test", str(k2))

    # --- 3. scan_text: fenced code and table separators are not claims
    md = "\n".join([
        "普通一行 良率 97.2% 达标",
        "```",
        "代码里 通过率 88% 不算",
        "```",
        "|---|---|",
        "更多 偏差 3 倍",
    ])
    positions = [c["pos"] for c in scan_text(md, "A.md")]
    check("围栏内不扫", "3" not in positions, str(positions))
    check("表格分隔行不扫", "5" not in positions, str(positions))
    check("保留真实行号", positions == ["1", "6"], str(positions))

    # --- 4. scan_table: header is line 1, row numbers are real
    rows = scan_table("id,metric,value\nA1,良率,97.2%\nA2,温度,400K\n", "L.csv")
    check("CSV 命中 1 条", len(rows) == 1, str(len(rows)))
    check("CSV 行号正确", bool(rows) and rows[0]["pos"] == "2")
    check("CSV 单列不扫", scan_table("value\n97.2%\n", "S.csv") == [])

    # --- 5. scan_json_ledger
    j_list = json.dumps({"claims": [{"id": "x", "value": 0.986, "unit": "proportion"}]})
    check("JSON 列表命中", len(scan_json_ledger(j_list, "L.json")) == 1)
    j_one = json.dumps({"id": "y", "value": 97.2, "unit": "percent", "source": "s"})
    check("JSON 单对象命中", len(scan_json_ledger(j_one, "O.json")) == 1)
    j_nounit = json.dumps({"id": "z", "value": 0.5, "source": "s"})
    check("无 unit 不命中", scan_json_ledger(j_nounit, "N.json") == [])
    j_str = json.dumps({"claims": [{"id": "w", "text": "良率 97.2% 达标"}]})
    check("字符串信号仍生效", len(scan_json_ledger(j_str, "S.json")) == 1)

    # --- 6. skip rules: gate registry out, own ledger in
    check("跳过门禁登记文件", _skip_table("protocols/claims.json"))
    check("跳过示例文件", _skip_table("protocols/claims.example.json"))
    check("不跳过自有台账", not _skip_table("registry/claims.json"))
    check("不跳过分项台账", not _skip_table("registry/claims/lk99.claim.json"))
    check("跳过 package.json", _skip_table("package.json"))
    check("绝对路径同样跳过", _skip_table("C:/x/y/protocols/claims.json"))

    # --- 7. non-ASCII paths must be percent-encoded before they reach the URL
    enc = urllib.parse.quote("docs/审计方法.md")
    check("中文路径被编码", "%" in enc and all(ord(ch) < 128 for ch in enc), enc)

    # --- 8. render: failures must be visible, not implied
    out = render({"repo": "r", "n_files": 2, "n_tables": 1, "candidates": [],
                  "failures": ["docs/审计方法.md"]})
    check("失败横幅出现", "读取失败" in out)
    check("失败文件名出现", "审计方法" in out)
    out2 = render({"repo": "r", "n_files": 2, "n_tables": 1, "candidates": [], "failures": []})
    check("无失败时不打横幅", "读取失败" not in out2)

    # --- 9. end-to-end on disk, including a non-ASCII filename
    tmp = os.path.join(tempfile.gettempdir(), "claim_scan_selftest")
    for sub in ("ledger", "protocols", "docs"):
        os.makedirs(os.path.join(tmp, sub), exist_ok=True)
    open(os.path.join(tmp, "ledger", "claims.csv"), "w", encoding="utf-8").write(
        "id,metric,value\nL1,良率,97.2%\n")
    open(os.path.join(tmp, "protocols", "claims.json"), "w", encoding="utf-8").write(
        json.dumps({"claims": [{"id": "gate", "value": 0.9, "unit": "proportion"}]}))
    open(os.path.join(tmp, "docs", "审计方法.md"), "w", encoding="utf-8").write(
        "判定标准：偏差 3 倍以上视为失效\n")
    r = scan_local(tmp)
    files = set(c["file"].replace(os.sep, "/") for c in r["candidates"])
    check("本地扫描读到台账", any("ledger/claims.csv" in f for f in files), str(files))
    check("本地扫描读到中文文件", any(f.startswith("docs/") or "/docs/" in f for f in files), str(files))
    check("本地扫描跳过门禁文件", not any("protocols/claims.json" in f for f in files), str(files))
    check("本地扫描无失败", not r.get("failures"), str(r.get("failures")))
    check("本地 exists 标记为真", all(c.get("exists") for c in r["candidates"]))

    # --- 10. render: the list must name the rules that produced it
    _o = render({"repo": "r", "n_files": 1, "n_tables": 0, "candidates": []})
    check("render names the scanner version", VERSION in _o, _o[:200])
    check("render names the scan date", datetime.date.today().isoformat() in _o, _o[:200])
    check("render leaves no version placeholder behind",
          "__SV__" not in _o and "__SD__" not in _o and "__SC__" not in _o, _o[:200])
    _o2 = render({"repo": "r", "n_files": 1, "n_tables": 0, "candidates": [],
                  "scanner": {"version": "v0.0.1", "date": "2020-01-01", "cmd": "--old"}})
    check("render echoes a supplied scanner stamp", "v0.0.1" in _o2 and "2020-01-01" in _o2,
          _o2[:200])

    print("\n%d assertions, %d failed" % (passed[0] + len(fails), len(fails)))
    if fails:
        print("FAILED: %s" % ", ".join(fails))
        return 1
    print("selftest: PASS")
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--path", help="local repo root")
    ap.add_argument("--repos", nargs="*", default=[], help="owner/name list")
    ap.add_argument("--max-files", type=int, default=14)
    ap.add_argument("--max-tables", type=int, default=20)
    ap.add_argument("--no-tables", action="store_true", help="Markdown only (v0.4.x behaviour)")
    ap.add_argument("--no-schema", action="store_true",
                    help="do not recognise typed (value, unit) ledger entries (v0.6.0 behaviour)")
    ap.add_argument("--out", help="write combined Markdown here")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--version", action="version", version=VERSION)
    args = ap.parse_args()
    if args.self_test:
        return self_test()
    global USE_SCHEMA
    USE_SCHEMA = not args.no_schema

    mt = 0 if args.no_tables else args.max_tables
    results = []
    if args.path:
        results.append(scan_local(args.path, args.max_files, mt))
    for r in args.repos:
        try:
            results.append(scan_remote(r, args.max_files, mt))
        except Exception as e:
            sys.stderr.write("%s failed: %s\n" % (r, str(e)[:120]))

    if not results:
        sys.stderr.write("nothing scanned\n")
        return 3

    _sc = {"version": VERSION, "date": datetime.date.today().isoformat(),
           "cmd": "max_files=%d, max_tables=%d, schema=%s"
                  % (args.max_files, args.max_tables, "on" if USE_SCHEMA else "off")}
    for res in results:
        res["scanner"] = _sc

    if args.json:
        print(json.dumps(results, ensure_ascii=False, indent=2))
    else:
        for res in results:
            print("%-30s md=%2d tables=%2d candidates=%3d%s"
                  % (res["repo"], res["n_files"], res.get("n_tables", 0), len(res["candidates"]),
                     "" if not res.get("failures") else "  READ_FAILED=%d" % len(res["failures"])))
            for c in res["candidates"][:8]:
                print("    %s:%s [%s/%s] %s" % (c["file"], c["pos"], c.get("src", "md"), c["kind"], c["excerpt"][:85]))

    if args.out:
        body = render(results[0]) if len(results) == 1 else "\n\n---\n\n".join(render(r) for r in results)
        os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
        open(args.out, "w", encoding="utf-8", newline="\n").write(body)
        print("\nwrote " + args.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
