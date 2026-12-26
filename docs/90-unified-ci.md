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
