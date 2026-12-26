# 05 仓库对位表



协议 → 本账号仓库的具体落点。仓库名均为实际存在的公开仓库。



## 集群 1：形式化数学物理（SYLVA / TOE）



| 仓库 | 现状推断 | 增量动作 | 优先级 |

|---|---|---|---|

| `TOE-SYLVA` | 主理论形式化 | 新增 `protocols/acceptance.yaml` 模板 + 每个定理一份 | P0 |

| `toe-verification` | 验证框架 | 接入三证字段；补 `trust_anchor` 与 `revocation` | P0 |

| `proof-kernel-m0` | 最小内核 | 补 `soundness_evidence`（参照反例测试集） | P1 |

| `ai-lean-math` | AI 生成证明 | 关键：证明生成者与检查器不能同源，需独立复核记录 | P0 |

| `sylva-*`（7 仓） | 分册 / 源码 | 定理条目统一挂 `status` 四态 | P1 |

| `claim-proof-graph` | 命题—证明图 | 节点加 `status` 与 `trust_anchor`，边加撤销传播 | P1 |



**本集群最薄弱一环**：`build` 通过即视为结论成立。协议 `FA-001` 直接针对此处。



## 集群 2：仿真与校准（garden-sim* / 城乡）



| 仓库 | 增量动作 | 优先级 |

|---|---|---|

| `garden-simulator` | 新增 `residual_attribution` 三分解模块 + `applicability_domain` | P0 |

| `garden-sim2real` | 真机 / 仿真差异必须归因到三类之一，而非只报总误差 | P0 |

| `urban-rural-cluster-sim` | 同上；另加变点检测分离"模型错"与"结构变" | P0 |

| `garden-cea` | 成本效益模型的不确定性来源分解 | P1 |

| `garden-forecast-null` | 与零模型对比时，需声明零模型的适用域 | P1 |

| `garden-sindy-null` | SINDy 的零假设检验需报模型形式误差量级 | P1 |



## 集群 3：数据治理（garden-contamination 等）



| 仓库 | 增量动作 | 优先级 |

|---|---|---|

| `garden-contamination` | 新增 `synthetic_admission` schema（六字段） | P0 |

| `garden-leakcheck` | 加入数据泄漏四问前置清单 | P0 |

| `garden-registry` | 复现状态从单字段升级为双门 + RRA 四件结构 | P0 |

| `garden-pipeline` | 流水线增加审计门未过即阻断 | P1 |

| `garden-benchmark` | 基准失效四分类（第一轮已识别）+ 双门复现 | P1 |

| `garden-baserate` | 报告基线率；避免仅凭命中率宣称效果 | P1 |

| `garden-opendata-test` | 合成数据准入的验证示例 | P2 |



## 集群 4：审计与证伪（全部 *-audit + falsify）



| 仓库 | 增量动作 | 优先级 |

|---|---|---|

| `garden-matfalsify` | 借用"为每条公理设计判决性实验 + 声明成功标准与证伪阈值"的结构 | P1 |

| `garden-medfalsify` | 同上 + 替代终点规范（SPIRIT/CONSORT 扩展） | P1 |

| `garden-claimcheck` | 宣称入库需满足反面证据库三条件（数字 / 来源 / 失效机制） | P1 |

| `*-audit`（12 仓） | 统一加 `EVAL-005` 报告格式：pass^k + CI + 配对 | P2 |

| `frontier-breakthrough` | 引用外部宣称时挂 `CE-xx` 或标 `provisional` | P1 |



## 集群 5：能源 / 材料 / 生物（petro-* / genome）



| 仓库 | 增量动作 | 优先级 |

|---|---|---|

| `petro-green-h2-nh3` | TEA 补制度接口变量（绿电直连、离网备用费、电解槽柔性负荷身份） | P2 |

| `petro-*`（14 仓） | 统一加 `STAT-006` 报告头 | P2 |

| `petro-registry` | 加双门复现字段 | P2 |

| `genome-evolution-platform` | 替代终点报告规范 | P2 |

| `bioir-spec`, `score-universal-ir`, `vehicle-universal-ir` | 知乎无对口内容，需 arXiv 补表示标准与授权条款 | 待定 |



## 集群 6：应用侧



| 仓库 | 增量动作 |

|---|---|

| `garden-openbim-adapter`, `garden-freecad-adapter` | 工程规范类，知乎渠道无前沿增量，改 arXiv / IFC 官方文档 |

| `garden-widgets`, `garden-demo` | 不需要 |

| `bloom-scores`, `bloombloomgarden` | 评分体系需 `STAT-006`（多重比较 + 校准） |



## 执行顺序建议



1. **P0 六项**：`FA-001` × 2 仓、`SIM-002` × 2 仓、`DATA-003` × 1 仓、`REPRO-004` × 1 仓

2. **P1**：其余仓库挂协议引用，不逐仓改代码

3. **P2**：统一报告头模板，一次性批量



## 一条判断



这批协议的共同点：**都不增加新能力，只增加"什么算通过"的定义**。对本账号 135 个仓库来说，加判据的收益远大于继续加仓库。

## 集群 4 落地记录（v0.3.0，已完成）

`*-audit` 一行原写「12 仓」，API 实数 **13 仓**，已全部接入：

| 仓库 | PROTOCOLS.md | protocols/claims.json | .github/workflows/protocols.yml |
|---|---|---|---|
| `ai-compute-audit` | 已推 | 空声明 | 已推 |
| `cavegs-audit` | 已推 | 空声明 | 已推 |
| `eda-coverage-audit` | 已推 | 空声明 | 已推 |
| `evtol-cost-audit` | 已推 | 空声明 | 已推 |
| `hopto-audit` | 已推 | 空声明 | 已推 |
| `leo-constellation-audit` | 已推 | 空声明 | 已推 |
| `materials-ria-audit` | 已推 | 空声明 | 已推 |
| `medimaging-audit` | 已推 | 空声明 | 已推 |
| `minilidar-supply-audit` | 已推 | 空声明 | 已推 |
| `seam-audit` | 已推 | 空声明 | 已推 |
| `semi-equip-audit` | 已推 | 空声明 | 已推 |
| `solid-state-audit` | 已推 | 空声明 | 已推 |
| `surgical-robot-audit` | 已推 | 空声明 | 已推 |

每仓的 `PROTOCOLS.md` 声明六条协议的适用性：`REPRO-004` 与 `STAT-006` 强制，`EVAL-005` / `FA-001` / `DATA-003` / `SIM-002` 条件强制（触发即强制，未触发须显式写 `not_applicable` 及理由）。

**接入 ≠ 受约束**：`claims.json` 为空时门禁必然通过。真正的约束从第一条 claim 登记开始。

新增 `protocols/claims.example.json` 与 `docs/90-unified-ci.md` 作为填写依据；检查器为 `tools/protocol_check.py`，无外部依赖。
