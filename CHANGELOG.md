# CHANGELOG

## 2026-12-26 — v0.3.0

`EVAL-005` 与 `STAT-006` 合并为**一道** CI 门禁，并把协议引用批量挂到 P1 审计仓。

### 为什么合并

两道协议约束同一件事：**数字必须带测量条件**。`pass@k` 不给 `pass^k` 与 p 值不做校正，是同一个错误的两种形态。分两套工具会让各仓装两次、报两次、迟早只装一次。

### 新增到本仓

| 文件 | 作用 |
|---|---|
| `tools/protocol_check.py` | 统一检查器，纯标准库，读 `protocols/claims.json`，退出码 0/1/2 |
| `docs/90-unified-ci.md` | 接入说明、字段表、判级规则、设计取舍 |
| `protocols/claims.example.json` | 声明文件示例 |

### 检查规则（实测有效）

`agent_eval`：缺 `k/n/pass@k/pass^k/ci95` → blocker；`pass^k > pass@k` → blocker（定义上不可能）；`pass^k=1.0` 且 n 小 → warning 并给出 Clopper-Pearson 下界 `0.05^(1/n)`；`pass@k - pass^k > 0.5` → warning；`paired != true` / `repeats < 2` → warning。

`stat_test`：`n_tests>1` 无校正 → blocker；阴性结论缺 `MDE` → blocker；`merged` 缺 `I²` → blocker；`I²>75` 用普通漏斗图 → blocker；`leak_status=unknown` → blocker。

文档 lint：命中「显著提升 / 大幅提升 / 基本成立 / 大致可靠 / 已验证 / 毋庸置疑」且同行无链接 → warning，带文件行号。

### 实测

| 样例 | 退出码 | 结果 |
|---|---|---|
| 合规双 claim（pass@5=0.99, pass^5=0.078, CI=9） | 1 | SUPPORTED_WITH_WARNINGS，提示 gap=0.91 可靠性塌陷 |
| 违规双 claim（pass^5=1.0 且 n=20；n_tests=8 无校正、阴性无 MDE、I²=88 普通漏斗、leak=unknown） | 2 | 7 条 blocker 全部命中，含 `pass^k > pass@k` 与 n=20 下界仅 0.861 |

### P1 批量接入：13 个审计仓

每仓新增 3 个文件，共 39 个，全部推送成功：

`PROTOCOLS.md`（6 条协议适用性表 + 声明入口 + 反面证据要求）、`.github/workflows/protocols.yml`（复用本仓检查器）、`protocols/claims.json`（空声明，待作者逐条登记）。

仓库清单：`surgical-robot-audit`、`solid-state-audit`、`semi-equip-audit`、`seam-audit`、`minilidar-supply-audit`、`medimaging-audit`、`materials-ria-audit`、`leo-constellation-audit`、`hopto-audit`、`evtol-cost-audit`、`eda-coverage-audit`、`cavegs-audit`、`ai-compute-audit`。

### 记录一处口径差异

`docs/05-repo-map.md` 写的是「`*-audit`（12 仓）」，实际可写的 `*-audit` 仓库是 **13 个**，已按实际存在者全部接入。数字以 API 返回为准，不以本仓文档自述为准。

### 已知缺口

- `pass^k` 只给了"全成功"情形的精确下界，部分成功情形的 Clopper-Pearson 完整实现未做
- 文档 lint 是行级匹配，跨行表述检不出
- `claims.json` 为空时门禁必然通过，这是设计选择（无声明 = 无可校验结论），但也意味着接入不等于受约束，只有真正登记 claim 的仓才受约束
- `PROTOCOLS.md` 第 5 节「本仓专属条款」全部留空，各仓尚未声明更严的内部标准

---

## 2026-12-26 — v0.2.0



P0 落地：协议从文档变成可执行校验器。



### 新增到本仓



- `docs/80-gap-fills.md`：5 项缺口补齐结果与可操作化方案

- `docs/05-repo-map.md`：协议 → 仓库对位表（P0/P1/P2 分级）



### 已落地到目标仓库



| 仓库 | 新增文件 | 可执行 |

|---|---|---|

| `TOE-SYLVA` | `framework/acceptance/` 8 个文件（schema / 校验器 / 门禁 / 信任锚 / 示例 / 参照反例集） | `validate_acceptance.py`、`gate.py` |

| `garden-simulator` | `protocols/residual_attribution.md` + `engine/residual_attribution.py` + 示例 | 三分解 + CUSUM，实测通过 |

| `garden-contamination` | `protocols/synthetic_admission.md` + 模板 + `tools/admission_check.py` | 六字段校验 |

| `garden-registry` | `protocols/repro_dual_gate.md` + `tools/dual_gate.py` + 示例 | 双门判定 |



### 受阻



- `toe-verification` 已归档（只读，API 返回 403），无法写入。接受门改放 `TOE-SYLVA`，`status.json` 由归档仓的 `status_deriver` 产出后读取，功能不受影响。



### 实测结果



- `residual_attribution.py`：示例数据得 model_form 0.49 / parameter 0.49 / state_drift 0.001，无变点

- `validate_acceptance.py` + `gate.py`：示例记录判 `provisional`（statement weaker than intent），符合设计

- `admission_check.py`：空模板判 `rejected`，列出 22 项缺失

- `dual_gate.py`：numeric 通过 + audit 失败 → `reproduced=false` / `gate=numeric_only`



### 已知缺口更新



5 项缺口现已 4 项可操作化，仅 G1（模型形式不确定性的工程实现）待真实仿真器标定。



---



## 2026-12-26 — v0.1.0



首版。基于两轮公开前沿扫描（66 组查询、344 条原始结果）提取 6 个协议 + 1 个反面证据库。



新增：



- `FA-001` 形式化验证接受协议（三证框架）

- `SIM-002` 残差三分解

- `DATA-003` 合成数据准入

- `REPRO-004` 复现双门

- `EVAL-005` Agent 评估

- `STAT-006` 统计完整性（含数据泄漏四问）

- 反面证据库 6 例



已知缺口 5 项，见各协议末节。

