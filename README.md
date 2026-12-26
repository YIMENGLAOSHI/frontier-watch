# frontier-watch

**前沿协议雷达（Frontier Protocol Radar）**

本仓库不产出原创研究。它做一件事：把公开前沿讨论里已经成型的**验收协议**剥离出来，改写成可执行的最小判据，然后映射到本账号已有的审计 / garden / petro / SYLVA 仓库上。

判定标准只有一条：**能不能写成 schema 或 CI 检查**。写不成的，只记录为"待观察"，不进协议库。

## 为什么需要这个仓库

本账号有 135 个公开仓库，覆盖形式化数学、仿真校准、数据审计、材料证伪、能源经济、医疗基因组等集群。这些仓库普遍强在"建了结构"，弱在"给了判据"：

- 有 `reproduced` 字段，但没定义什么算复现成功
- 有校准报告，但只报 RMSE，不分残差来源
- 有污染申报，但没有准入门槛
- 有形式化证明，但 `build` 通过就被当成结论成立

本仓库就是把这些"软字段"逐个替换成硬判据。

## 文档结构

| 文件 | 协议 | 对位仓库 |
|---|---|---|
| `docs/10-formal-acceptance.md` | 三证接受框架：健全性 / 独立性 / 目标保真 + 信任链终止 + 撤销 | `TOE-SYLVA`, `toe-verification`, `proof-kernel-m0`, `ai-lean-math`, `sylva-*` |
| `docs/20-residual-attribution.md` | 残差三分解：模型形式 / 参数 / 状态漂移 | `garden-simulator`, `garden-sim2real`, `urban-rural-cluster-sim`, `garden-cea` |
| `docs/30-synthetic-data-admission.md` | 合成数据准入六件套 + 五类验证报告 + 责任链 | `garden-contamination`, `garden-leakcheck`, `garden-registry` |
| `docs/40-repro-audit.md` | 复现双门：数值匹配 **且** 执行审计通过 | `garden-registry`, `garden-pipeline`, 全审计仓 |
| `docs/50-agent-eval.md` | `pass@k` / `pass^k` / 置信区间 / 配对比较 / CUJ 门禁 | 全仓（目前无基线） |
| `docs/60-stat-integrity.md` | 多重比较、统计功效、发表偏倚、概率校准 | 全仓带指标对比的报告 |
| `docs/70-counter-evidence.md` | 反面证据库：被推翻或未复现的前沿宣称 | `garden-matfalsify`, `garden-medfalsify`, `garden-claimcheck` |
| `protocols/protocols.json` | 机器可读协议索引 | CI 可读取 |
| `docs/00-method.md` | 采集方法与质量分级 | — |

## 使用方式

1. 在目标仓库新增 `protocols/` 目录，把对应协议改成该仓的 schema。
2. 在 CI 里加一条检查：字段缺失即 fail。
3. 报告里凡引用外部结论，附 `source` 字段指向本仓库协议 ID。

## 状态约定

任何结论只有四种状态：

- `accepted`：满足全部必填字段，含 `trust_anchor`
- `provisional`：证据不足但方向明确，需标注缺口
- `unaccepted`：缺 `trust_anchor` 或审计未通过
- `revoked`：曾接受，后因环境 / 目标 / 数据变化失效

**没有第五种状态。** 不允许用"基本成立""大致可靠"这类表述替代。

## 落地状态（v0.2.0）

协议已不只是文档，4 个仓库有可执行校验器：

| 协议 | 落点仓库 | 状态 |
|---|---|---|
| `FA-001` | `TOE-SYLVA/framework/acceptance/` | 已落地，含 schema + 双校验器 + 信任锚登记 |
| `SIM-002` | `garden-simulator/engine/residual_attribution.py` | 已落地，实测通过 |
| `DATA-003` | `garden-contamination/tools/admission_check.py` | 已落地，含人类可填模板 |
| `REPRO-004` | `garden-registry/tools/dual_gate.py` | 已落地，实测通过 |
| `EVAL-005` / `STAT-006` | 待接入 | 协议已定，无校验器 |

`toe-verification` 已归档（只读），接受门改放 `TOE-SYLVA`；`status.json` 仍由归档仓的 `status_deriver` 产出。
