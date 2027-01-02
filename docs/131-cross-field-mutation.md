# 131 — 组合变异：盲测 70 个零命中，定向 268 个里 195 个被拦

`docs/130` 把单字段变异做成了常设工具，留了一条 open_edge：只做单点，不做组合。
本轮把这条补上，结论是**组合变异在这个门禁上没有增量召回**——但这个否定结论是量出来的，
不是猜的，而且过程中翻出了四条新形态。

## 1. 盲测：只组合「单点全静默」的字段对，70 个全静默

如果一条 claim 的某个字段单独改坏没人喊，那么两个这样的字段一起改坏，会不会有人喊？
这正是「联合校验」可能藏身的地方。做法：取每条 claim 的单点矩阵静默字段集合，
两两组合（`delete+delete` 必做，`corrupt+corrupt` 仅当两字段都有算子），13 仓共 70 个组合。

| 结果 | 数量 |
| --- | --- |
| `blocked` / `warned` / `noted` | 0 |
| `silent` | **70** |

无一命中。但这不足以断言「不存在联合规则」——如果某条联合规则的两个成员中，
有一个单独改坏就已经被拦，那么它的配对根本进不了这个集合。所以需要定向构造。

## 2. 定向：把门禁里每一处跨字段判断找出来，逐条造实例

扫 `tools/protocol_check.py`（v0.4.21）源码，同一行里出现两个以上 claim 字段的判定共 **8 处**。
其中 R7（`judge.sensitivity`/`specificity`）属 `agent_eval` 分支，`claims` 里零实例，本轮不构造。
七条进实验，按「单点 A / 单点 B / 联合 AB」造变异体，13 仓共 **268 个**：

| 结果 | 数量 | 占比 |
| --- | --- | --- |
| `blocked` | 195 | 72.8% |
| `warned` | 49 | 18.3% |
| `noted` | 6 | 2.2% |
| `silent` | 18 | 6.7% |

| 规则 | 判的是什么 | 变异体 | 结果 |
| --- | --- | --- | --- |
| R1 | `reconciled` 与 `can_be_quoted` 互斥 | 106 | blocked 98 / silent 8 |
| R2 | `reconciled=true` 需要 dev+tol 或 derivation；`\|dev\|>tol` 矛盾 | 50 | blocked 42 / noted 6 / silent 2 |
| R3 | `form` 端点与 `delta_pct`/`delta_formula` 重算一致 | 6 | blocked 6 |
| R4 | `delta_metric` 必须出现在 `unit` 里 | 3 | warned 2 / blocked 1 |
| R5 | `source_date` 与 `source_date_absent_reason` 互斥；date 缺失需理由 | 102 | blocked 47 / warned 47 / silent 8 |
| R6 | `pass_at_k`/`pass_pow_k`/`n` 的算术 | 0 | **零实例** |
| R8 | `form=range` 的 `lower`/`upper` 顺序 | 1 | blocked 1 |

## 3. 结论：联合规则全部活着，且每条都能被单侧变化触发

把 268 个变异体逐条读，跨字段规则的形态只有两种：

- **「某字段为真/存在 → 另一字段必需」**（R2、R4、R5 的 date 缺失、R3 的 together）；
- **「两字段之间存在算术或序关系」**（R2 的 `|dev|>tol`、R3 的 delta 重算、R8 的端点顺序）。

这两种形态下，改坏任一侧就能触发判定——这正是单点矩阵量到的东西。所以：

**单点矩阵对这个门禁的召回是完整的，组合变异不提供增量。** 真正逃逸的是第三种形态：
两个字段同时偏移到**彼此一致**的错误值（`value` 与 `unit` 一起错成另一个口径、
`delta_pct` 与端点按同一错误方向一起算）。这种「共同错」不会互相触发，
内容级检查（按 OBS-014 已判不落地）才是那一层的工具，变异测试碰不到。

顺带把「定向」这一步也做进工具：`tools/mutation_probe.py` v0.2.0 新增 `--cross-field`，
规则表、适用条件、变异体清单全部内置，17 条自测。一条命令复现本节 268 个变异体。

## 4. 静默 18 条逐条读

| 静默 | 条数 | 读到什么 |
| --- | --- | --- |
| `reconciled:=False` 无人吭声 | 6 | 把一条已对账的 claim 降级成「未对账」，只要 `can_be_quoted` 本来就是 false，门禁一句话不说 |
| `can_be_quoted:=True` 无人吭声 | 2 | 真正闸门是 `quote_scope` 这个字符串；只要 scope 存在，把图改成「可引用」是免费的 |
| `del derivation` | 2 | 该 claim 同时带 dev+tol，走到 pct 分支，删 derivation 无影响——设计如此 |
| R5 的 8 条 | 4 claim × 2 | 全部是 `kind` 为 `stat_test`/`general`：date 与 absent_reason 的互斥检查只在 `quant_claim` 分支里执行 |

前两条是「降级自由」的两个新实例，与 `OBS-024` 记的 `claim_status` 删除同族：
**能改坏的方向上有人喊，能降级的方向上没人喊。** 现网没有实例把降级写进对外表述，
按该条目的处置方式登记 `next_trigger`，不加检查。

## 5. 三个数字上的不对称，值得记住

- `del derivation` → 36/38 被拦；`del deviation_pct` 与 `del tolerance_pct` 各 3 个变异体里只 1 个被拦，另 2 个落 note。
  自由文本的 `derivation` 比两个数字更「必需」——因为 dev+tol 是二选一的一支，
  而 derivation 是另一支的全部。删掉两个 pct 只 blocked 1、noted 2，说明多数 claim 靠 derivation 过关。
- `can_be_quoted:=True` 15 条被拦（缺 `quote_scope`）、2 条静默；
  `reconciled:=False` 33 条被拦（与 quotable=true 冲突）、6 条静默。
  布尔字段的强度完全取决于它对侧那个字段的状态，单看布尔本身没有意义。
- R3 的 delta 机制算术最严（6/6 拦，含 `delta_pct ×1.5` 重算到 15.33% vs 声明 22.95%），
  但全仓只有 **1 条** claim 用 `form=pair`。这是「单点执法」：规则很硬，覆盖面很薄。

## 6. 这个实验不做什么

- 不测「两字段同时错成彼此一致的值」——那需要内容级锚定，属 `OBS-014` 的边界，已判不落地。
- 不判规则强度是否合适（EV7 选 warning 而非 blocker 由 `OBS-024` 决定）。
- R6/R7 零实例：不构造、不推断，只登记为纸面规则。

## 下一次触发

- 任一门禁新增跨字段判断 → 加入 `_cross_rules()` 并重跑，看新规则是「单侧可触发」还是「两侧同时需」；
  若是后者，单点矩阵将无法覆盖，必须同时补定向变异，否则会形成不可测的组合规则。
- 出现第一条 `reconciled:=False` 或 `can_be_quoted:=True` 的改变进入了对外表述的实例
  （须给出仓 / claim id / 引用处），才把「降级自由」从登记改成检查。
- 出现第二条使用 `form=pair` 的 claim 时，R3 的算术重算从「单点执法」变成常规检查，值得复核容差。