#!/usr/bin/env python3
"""Find quantitative assertions in Markdown so their authors can decide what to register.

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

What it catches: percentages, multipliers (x / 倍), money with a comparison verb, agent metrics.
What it misses: Chinese numerals ("三倍", "一半"), ranges ("60 to 80"), numbers split across lines.
What it over-reports: preregistered thresholds, budget tables, audit criteria - all of which are
inputs rather than results, and should be registered as kind="general" or left out entirely.
"""
import argparse
import json
import os
import re
import sys

SKIP_DIRS = (".git", ".github", "node_modules", "__pycache__", "venv", ".venv", ".lake")
SKIP_NAMES = ("protocols.md", "changelog.md", "license.md", "claims-todo.md")

PCT = re.compile(r"\d+(?:\.\d+)?\s*%")
MULT = re.compile(r"\d+(?:\.\d+)?\s*[×倍]")
MONEY = re.compile(r"[¥$￥]\s*\d|\d+(?:\.\d+)?\s*(?:亿元|万元|亿美元|元/|美元)")
COMPARE = re.compile(r"提升|提高|降低|下降|优于|超过|快了|缩短|增长|减少|领先|劣于")
AGENT = re.compile(r"pass@k|pass\^k|pass_pow|准确率|召回|F1|AUROC|成功率|通过率|得分", re.I)
SAMPLE = re.compile(r"\bn\s*=\s*\d+|\d+\s*(?:个|道|条|例)(?:任务|题|样本|测试)")

TMPL = """# claims 待登记清单（自动扫描，非结论）

本文件由 `frontier-watch/tools/claim_scan.py` 生成。
**它不是结论，也不判定真伪**——只是把带数字的表述摆出来，让作者决定哪些要登记。

## 为什么要有这一步

`protocols/claims.json` 为空时，CI 门禁必然通过。这意味着**接入不等于受约束**：
真正的约束从第一条 claim 登记开始。本清单是那个起点。

规则：**未登记进 `claims.json` 的量化表述，对外不构成结论。**

## 扫描结果

本仓共扫描 __NF__ 个 Markdown 文件，命中 __NC__ 条量化表述候选。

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

## 建议 kind 的局限

自动给出的 `agent_eval` / `stat_test` 只是按上下文词猜的：

- 猜成 `agent_eval` 但本仓没有 k 次重复试验 → 应改 `stat_test` 或 `general`
- 猜成 `stat_test` 但其实是预注册阈值 → 应改 `general`

## 扫描器的已知漏报与误报

- **漏**：中文数字（"三倍""一半"）、区间表述（"60 到 80"）、表格跨行的数值
- **误**：预注册判据表里的阈值、预算表里的金额、审计判据（如 `≥20%` 是判据不是结果）

清单里出现不等于有问题；清单里不出现也不等于没问题。

**位置带 ⚠ 前缀的**：该路径在仓库文件树里不存在。登记前必须换成仓库内真实路径，否则 `evidence` 会指向不存在的文件，门禁无法核对。

## 当前状态

__STATUS__
"""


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
        has_pct, has_mult, has_money = bool(PCT.search(s)), bool(MULT.search(s)), bool(MONEY.search(s))
        if not (has_pct or has_mult or (has_money and COMPARE.search(s))):
            continue
        kind = "agent_eval" if (AGENT.search(s) or SAMPLE.search(s)) else "stat_test"
        sig = []
        if has_pct:
            sig.append("pct")
        if has_mult:
            sig.append("mult")
        if has_money:
            sig.append("money")
        if COMPARE.search(s):
            sig.append("compare")
        out.append({"file": rel, "line": i, "kind": kind, "signals": sig,
                    "excerpt": re.sub(r"\s+", " ", s)[:110]})
    return out


def scan_local(root, max_files=14):
    mds = []
    for dp, dirs, names in os.walk(root):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        for n in names:
            if n.lower().endswith(".md") and n.lower() not in SKIP_NAMES:
                mds.append(os.path.join(dp, n))
    mds.sort(key=lambda p: (0 if os.path.basename(p).lower().startswith("readme") else 1, p))
    mds = mds[:max_files]
    cands = []
    for p in mds:
        try:
            text = open(p, encoding="utf-8", errors="replace").read()
        except OSError:
            continue
        cands += scan_text(text, os.path.relpath(p, root))
    for c in cands:
        c["exists"] = os.path.exists(os.path.join(root, c["file"]))
    return {"repo": os.path.basename(os.path.abspath(root)), "n_files": len(mds), "candidates": cands}


def scan_remote(repo, max_files=14):
    import base64
    import urllib.request

    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")

    def api(url):
        tok = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
        h = {"Accept": "application/vnd.github+json", "User-Agent": "claim_scan"}
        if tok:
            h["Authorization"] = "Bearer " + tok
        r = urllib.request.Request(url, headers=h)
        r.add_header("User-Agent", "claim-scan")
        r.add_header("Accept", "application/vnd.github+json")
        if token:
            r.add_header("Authorization", "token " + token)
        with urllib.request.urlopen(r, timeout=30) as x:
            return json.loads(x.read().decode())

    tree = api("https://api.github.com/repos/%s/git/trees/main?recursive=1" % repo)
    paths = [t["path"] for t in tree.get("tree", []) if t["type"] == "blob"]
    mds = [p for p in paths if p.lower().endswith(".md") and not any(s in p for s in SKIP_DIRS)
           and os.path.basename(p).lower() not in SKIP_NAMES]
    mds.sort(key=lambda p: (0 if os.path.basename(p).lower().startswith("readme") else 1, p))
    mds = mds[:max_files]
    cands = []
    for p in mds:
        try:
            cur = api("https://api.github.com/repos/%s/contents/%s" % (repo, p))
            text = base64.b64decode(cur["content"]).decode("utf-8")
        except Exception:
            continue
        cands += scan_text(text, p)
    known = set(paths)
    for c in cands:
        c["exists"] = c["file"] in known
    return {"repo": repo, "n_files": len(mds), "candidates": cands}


def render(res):
    cands = res["candidates"]
    if cands:
        rows = ["| 位置 | 建议 kind | 信号 | 摘录 |", "|---|---|---|---|"]
        for c in cands:
            ex = c["excerpt"].replace("|", "\\|")
            if len(ex) > 96:
                ex = ex[:93] + "..."
            loc = "%s:%d" % (c["file"], c["line"])
            if c.get("exists") is False:
                loc = "\u26a0 " + loc
            rows.append("| `%s` | %s | %s | %s |" % (loc, c["kind"], ",".join(c["signals"]), ex))
        table = "\n".join(rows) + "\n\n"
        status = "%d 条候选，**均未登记**。在登记之前，本仓的量化结论对外不成立。\n" % len(cands)
    else:
        table = ""
        status = ("未命中量化表述候选。可能原因：本仓 Markdown 较少（本次扫描 __NF__ 个），"
                  "或表述不含百分号与倍数。**这不代表本仓没有对外宣称**，只是扫描器没抓到。\n")
    return (TMPL.replace("__NF__", str(res["n_files"])).replace("__NC__", str(len(cands)))
            .replace("__TABLE__", table).replace("__STATUS__", status))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--path", help="local repo root")
    ap.add_argument("--repos", nargs="*", default=[], help="owner/name list")
    ap.add_argument("--max-files", type=int, default=14)
    ap.add_argument("--out", help="write combined Markdown here")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    results = []
    if args.path:
        results.append(scan_local(args.path, args.max_files))
    for r in args.repos:
        try:
            results.append(scan_remote(r, args.max_files))
        except Exception as e:
            sys.stderr.write("%s failed: %s\n" % (r, str(e)[:120]))

    if not results:
        sys.stderr.write("nothing scanned\n")
        return 3

    if args.json:
        print(json.dumps(results, ensure_ascii=False, indent=2))
    else:
        for res in results:
            print("%-30s files=%2d candidates=%3d" % (res["repo"], res["n_files"], len(res["candidates"])))
            for c in res["candidates"][:8]:
                print("    %s:%d [%s] %s" % (c["file"], c["line"], c["kind"], c["excerpt"][:85]))

    if args.out:
        body = render(results[0]) if len(results) == 1 else "\n\n---\n\n".join(render(r) for r in results)
        os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
        open(args.out, "w", encoding="utf-8").write(body)
        print("\nwrote " + args.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
