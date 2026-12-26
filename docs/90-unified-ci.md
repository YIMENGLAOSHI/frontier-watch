---
AIGC:
    Label: "1"
    ContentProducer: 001191440300708461136T1XGW3
    ProduceID: 577767eaf11c5fff5aa49c15a3292af0_f3bb2c4d00ff11f292fc5254008d8a86
    ReservedCode1: ykA/ZpMiHLWAT+EcPtY1NRUnl/hMOJxGFyKq/rfjW1JhF0i5vhKmPRrUUMk3qkeAPo87sUYvcl5o45LtcIB1ErqsNmZtg0THr+YekA1dpV/VddNZBriOjSLCzDup5H/hJBLBoqtVPOCCCs1Zg/PZGfOsYXAA6wFJgUMdmYs3HR3yH6ZgqGiPKNe1bdk=
    ContentPropagator: 001191440300708461136T1XGW3
    PropagateID: 577767eaf11c5fff5aa49c15a3292af0_f3bb2c4d00ff11f292fc5254008d8a86
    ReservedCode2: ykA/ZpMiHLWAT+EcPtY1NRUnl/hMOJxGFyKq/rfjW1JhF0i5vhKmPRrUUMk3qkeAPo87sUYvcl5o45LtcIB1ErqsNmZtg0THr+YekA1dpV/VddNZBriOjSLCzDup5H/hJBLBoqtVPOCCCs1Zg/PZGfOsYXAA6wFJgUMdmYs3HR3yH6ZgqGiPKNe1bdk=
---

# 90 统一 CI：EVAL-005 + STAT-006

## 为什么这两个协议要合并成一道门

`EVAL-005`（Agent 评估）和 `STAT-006`（统计完整性）看起来无关，实则同一个主张：

> **一个数字没有测量条件，就不是证据。**

- `pass@k` 不给 `pass^k`，藏起可靠性塌陷
- p 值不做多重比较校正，藏起选择性报告
- 结论不给 `MDE`，把"样本不够"说成"没有差异"
- 结果不给泄漏状态，藏住污染

所以不用两套工具，用一道门、一个声明文件。

## 各仓如何接入

三步，每仓只需两个文件。

### 1. 声明式 claims 文件

`protocols/claims.json`：把仓里所有"对外宣称的数字"列出来。没列出来的数字视为描述性，不进门禁。

```json
{
  "repo": "your-repo",
  "claims": [
    {
      "id": "agent-pipeline-v2",
      "kind": "agent_eval",
      "evidence": "docs/agent_eval_2026-12.md",
      "k": 5,
      "n": 100,
      "pass_at_k": 0.99,
      "pass_pow_k": 0.078,
      "ci95": 9.0,
      "paired": true,
      "repeats": 3
    },
    {
      "id": "coverage-improvement",
      "kind": "stat_test",
      "evidence": "docs/coverage_report.md",
      "multiplicity": {"method": "holm", "n_tests": 6},
      "power": {"n_per_group": 52, "mde": 0.08},
      "leak_status": "answered",
      "merged": false,
      "conclusion": "difference"
    }
  ]
}
```

### 2. 复用工作流

`.github/workflows/protocols.yml` 直接调用本仓的检查器（通过 checkout 本仓取脚本，无外部依赖）：

```yaml
name: protocols
on: [push, pull_request]
jobs:
  protocol-gate:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/checkout@v4
        with:
          repository: YIMENGLAOSHI/frontier-watch
          path: .frontier-watch
      - uses: actions/setup-python@v5
        with: {python-version: "3.11"}
      - run: python .frontier-watch/tools/protocol_check.py --claims protocols/claims.json --docs .
```

### 3. 本地跑

```bash
python tools/protocol_check.py --claims protocols/claims.json --docs .
```

退出码：0 通过；1 有警告；2 有 unsupported。

## 检查规则

### `agent_eval`

| 检查 | 判级 |
|---|---|
| 缺 `k` / `n` / `pass_at_k` / `pass_pow_k` / `ci95` | blocker |
| `pass_pow_k > pass_at_k` | blocker（定义上不可能） |
| `pass_pow_k = 1.0` 且 n 小 | warning，附 Clopper-Pearson 下界 |
| `pass@k - pass^k > 0.5` | warning，提示可靠性塌陷 |
| `paired != true` | warning（版本比较没配对） |
| `repeats < 2` | warning（单次无法区分信号与噪声） |

**Clopper-Pearson 下界**：n 次全成功时，95% 单侧下界为 `0.05^(1/n)`。n=20 时只有 **0.862**，n=100 时 **0.970**。所以 `pass^k=1.0` 在小样本上不是 1.0。

### `stat_test`

| 检查 | 判级 |
|---|---|
| `n_tests > 1` 但 `multiplicity.method = none` | blocker |
| `conclusion = null` 但缺 `power.mde` | blocker |
| `merged = true` 但缺 `I2` | blocker |
| `I2 > 75` 且用普通漏斗图 | blocker |
| `leak_status = unknown` | blocker（不能作为性能宣称） |
| calibration 缺 `ece` / `bins` / `n_samples` | warning |

### 文档 lint

扫描 `.md` / `.txt`，命中「显著提升」「大幅提升」「基本成立」「大致可靠」「已验证」「毋庸置疑」且同行无链接的，报 warning，指出文件与行号。

这不是禁词表，是提醒：**这些词后面应该跟一个证据链接或一个 claim id。**

## 设计取舍

- **声明式而非扫描式**：自动从任意报告里抽数字不可靠，会误判。要求作者显式声明，代价是有人可能漏声明——但那属于诚信问题，不由 CI 兜底。
- **不阻断 critical**：所有 blocker 都是"该 claim 不得作为对外结论"，不是"代码有问题"。CI 失败意味着文档要改，不是代码要改。
- **无外部依赖**：纯标准库，避免各仓各自装包版本冲突。

## 已知缺口

- `pass^k` 的区间只给了"全成功"情形的精确下界；部分成功时需 Clopper-Pearson 完整实现，当前未做。
- 文档 lint 是行级匹配，跨行表述（"显著"在一行、"提升"在下一行）检不出。
*（内容由AI生成，仅供参考）*

## v0.4.0 新增检查（阈值依据见 91）

v0.3.0 只做了字段存在性检查。v0.4.0 加的是**字段之间的一致性**——存在但自相矛盾的声明，比缺失更能说明问题。

| 检查 | 触发条件 | 判级 |
|---|---|---|
| CI 与 n 自洽 | `ci95 < 0.4 ×` 二项区间下界（按 `pass^k`、`n`、`repeats` 计算） | blocker |
| 裁判校正 | LLM 裁判缺 `sensitivity`/`specificity`/`labeled_n` | blocker |
| 裁判无信息 | `sensitivity + specificity ≤ 1` | blocker |
| 跨版本比较未钉版本 | `comparison.type=cross_version/cross_harness/leaderboard` 缺 `harness.version` 或 `task_set_hash` | blocker |
| 预注册时序倒置 | `prereg` 文件首次提交时间晚于 `evidence` | blocker |
| 选择偏差 | `reported_stat ∈ {max,best,best_of}` | blocker |
| 中途查看数据 | `sequential.peeking=true` 且无 `alpha_spending` | blocker |
| 覆盖率≠准确率 | `coverage_at_k − selected_accuracy > 0.3` | warning |
| 阴性无等价边界 | `conclusion=null` 且无 `equivalence_margin` | warning |
| 成本不可复现 | `budget` 缺 `price_date` 或 `time_budget_min` | warning |
| 漏报检验 | 本文件 `stat_test` 条数 > 某条声明的 `n_tests` | warning |

新增可选字段：

```json
{
  "judge": {"type": "llm", "sensitivity": 0.90, "specificity": 0.85, "labeled_n": 200},
  "harness": {"name": "tau2", "version": "2.0.0", "task_set_hash": "abcdef1234567890"},
  "comparison": {"type": "cross_version"},
  "coverage_at_k": 0.98,
  "selected_accuracy": 0.42,
  "reported_stat": "mean",
  "prereg": {"path": "docs/prereg.md"},
  "sequential": {"peeking": true, "alpha_spending": "O'Brien-Fleming"},
  "equivalence_margin": 0.05,
  "budget": {"multiplier": 1.0, "time_budget_min": 30, "price_date": "2026-12-26"}
}
```

文档 lint 精确化（v0.4.0 自检后修正）：

- 跳过代码块与行内代码——**列禁词表的文档不能因为列了禁词就判自己违规**
- 跳过被引号或「」包裹的出现（`「基本成立」` 是点名，不是断言）
- 跨行只在**真正断词**时命中（本行以短语前半截结尾、下一行从后半截开始），不再把下一行的命中重复报到上一行

实测：本仓全部文档 0 误报；植入的真实断言、跨行断词、带链接的对照句三种情形判定均正确。

## 复现相容性工具

`tools/repro_bounds.py` 实现 ReproBridge 的双边区间判定，与双门（`REPRO-004`）配合使用：

```bash
python tools/repro_bounds.py --trials 1.020,0.990,1.010,1.000,0.980 --new 1.005
```

退出码 0 相容、1 不相容。双门判"能不能算复现"，本工具判"数字差多少还算同一个数"——**先判相容，再过双门**。

## 升级注意

13 个审计仓的工作流 checkout 的是 `frontier-watch@main`，因此 v0.4.0 的检查对它们**立即生效**，无需改各仓文件。新增字段全部可选，旧 `claims.json` 不会因此报错；但一旦声明了 `judge` / `comparison` / `prereg`，对应硬规则立即生效。

## v0.4.2 新增 kind：`quant_claim`（口径裁决）

`agent_eval` 和 `stat_test` 之外，审计仓还有第三类数字：既不是评测也不是检验，但**会被对外引用**。
典型形态是"媒体口径 4 万+ 与分项之和 3.8 万对账偏差 5.3%，在 10% 阈内，可引用；5.3 万口径偏差 39.5%，不得引用"。

这类数字不需要 `n` 和 CI，但它自带一个判决——**能不能引用**。判决必须与其数字自洽。

### 必填与判级

| 字段 | 缺失/矛盾 | 判级 |
|---|---|---|
| `id` `kind` `evidence` `value` `unit` | 缺任一 | blocker |
| `reconciled` 必须为布尔 | 缺或写成「部分成立」 | blocker |
| `can_be_quoted` 必须为布尔 | 缺 | blocker |
| `reconciled=false` 且 `can_be_quoted=true` | 未对账却声明可引用 | blocker |
| `reconciled=true` 缺 `deviation_pct`+`tolerance_pct` 且无 `derivation` | 判决无依据 | blocker |
| `reconciled=true` 但 `|deviation|>tolerance` | 判决与自身数字矛盾 | blocker |
| `can_be_quoted=true` 缺 `quote_scope` | 没说能在哪用 | blocker |
| `source_date` 缺失或非 ISO | — | warning |

### 为什么不要求 n

要求它是错的：外推分项之和不需要样本量，需要对账过程。所以 `reconciled=true` 允许两种依据——
偏差在容差内（`deviation_pct`+`tolerance_pct`），或给得出构造过程的 `derivation`（如「千帆 1.5 万 + GW 1.3 万 + 鸿鹄 1 万」）。

### 为什么这条规则值得写

一个仓库最容易出错的地方不是算错，是**把不该引用的数字引用出去**。`can_be_quoted` 与 `reconciled`
一旦被机器绑定，删掉文档里那句「不得引用」就不再能悄悄绕过——CI 会红。
