# claims 登记现状（2026-12-26）

13 个 P1 审计仓的门禁此前全部通过，但只有 1 个仓里有 claim——**绿是因为没东西可查，不是因为查过了**。本轮把 10 个仓的数字钉下来，另 3 个仓写明「空是因为没有结果」。

## 总表

| 仓库 | claim 数 | 类型分布 | 检查器 | 状态 |
|---|---:|---|---|---|
| `solid-state-audit` | 8 | quant_claim×8 | exit 1 | 受约束 |
| `medimaging-audit` | 5 | quant_claim×4, general×1 | exit 1 | 受约束 |
| `cavegs-audit` | 5 | quant_claim×3, general×2 | exit 1 | 受约束 |
| `ai-compute-audit` | 4 | quant_claim×3, general×1 | exit 1 | 受约束 |
| `seam-audit` | 3 | quant_claim×3 | exit 0 | 受约束 |
| `materials-ria-audit` | 3 | quant_claim×3 | exit 0 | 受约束 |
| `leo-constellation-audit` | 3 | quant_claim×3 | exit 1 | 受约束 |
| `evtol-cost-audit` | 3 | quant_claim×3 | exit 0 | 受约束 |
| `minilidar-supply-audit` | 2 | quant_claim×2 | exit 0 | 受约束 |
| `eda-coverage-audit` | 2 | quant_claim×2 | exit 0 | 受约束 |
| `surgical-robot-audit` | 0 | — | exit 0 | 空声明（已写理由） |
| `semi-equip-audit` | 0 | — | exit 0 | 空声明（已写理由） |
| `hopto-audit` | 0 | — | exit 0 | 空声明（已写理由） |

合计 **38 条 claim**，10/13 仓受约束。

## 三条判例

1. **口径裁决优先于结果断言**。`eda-coverage-audit` 的「中望替代 Ansys ≥60%」不是待核实的数字，而是已被判 E0 的数字：`reconciled=false` + `can_be_quoted=false`，机器上锁死。同一模式用于 `solid-state-audit` 的「320 家仅 9 家通过」。
2. **两个 0 必须分开**。`minilidar-supply-audit` 一个 0 是「公开域 6 款全超 50 g」（物理不可行），另一个 0 是「3 款车规资格全无证据」（未知）。混为一谈会把「没查」说成「不行」。
3. **判据不是结果**。`surgical-robot-audit`、`semi-equip-audit`、`hopto-audit` 的全部数字候选都是预注册阈值（≥20%、±5%、≥80%）。登记为 claim 会逼它们交 `n`，而阈值没有 `n`；故写 `claims: []` + `zero_claim_reason`。

## 仍未消除的警告

- `source_date` 只到月（`2026-12`）的四条 `solid-state-audit` claim 报 warning。正确修法是补日期，不是放宽格式——台账本身只记到月，就不该假装有日。
- `general` 类型必然携带 `no protocol applies` warning。这不是缺陷，是提醒它不可当结论引用。

## 扫描器自身的一处修复

远端读取原先不带 token，13 仓连扫会撞匿名 60 次/小时上限，`ai-compute-audit`、`seam-audit`、`solid-state-audit` 三个仓因此三次扫描全空。现在 `claim_scan.py` 读 `GITHUB_TOKEN`/`GH_TOKEN`，重扫一次即通：前两仓分别出 7 条与 3 条候选，`solid-state-audit` 出 0 条——而它其实有 14 行台账在 CSV 里。**扫描器只扫 Markdown 这件事本身，成了它最大的漏项。**
