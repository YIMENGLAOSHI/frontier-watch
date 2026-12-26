# CHANGELOG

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
