# 129 — 858 个变异体：哪些字段真的有读者（EV7）

> 协议索引 v0.5.46 → v0.5.47；`tools/protocol_check.py` v0.4.20 → v0.4.21（151,554 B，189 条断言，新增 EV7）；`tools/eval_validity.py` 仍为 v0.4.0，`tools/claim_scan.py` 仍为 v0.8.3。

> **口径更新（本文数字不动）**：探针已固化为 `tools/mutation_probe.py`，并把「有反应」拆成四档。本文的「111 个变成告警」= 68 个 warning + 43 个 note；「171 个静默」在 v0.4.20 上精确成立。现网 v0.4.21 的四档数字是 576 / 117 / 43 / 122，见 `docs/130-mutation-probe-tool.md`。

**一句话**：把 13 仓 59 条真实 claim 逐字段做单点变异（删除 / 改值），858 个变异体里 576 个被立刻拦下、111 个变成告警、**171 个完全静默**；静默里只有一类是真缺口——`unit` 写成空字符串，50 条里 49 条判 `supported`。这条落地为 EV7，其余静默逐类给出原因，不加检查。

## 1. 方法

变异测试要回答的问题不是「门禁有没有错」，而是「**每个字段被改坏时，有没有人喊**」。底本用 13 仓真实 `protocols/claims.json`（59 条，`hopto-audit` 0 条故无变异体），不动任何声明内容，只做单点改动，逐次重跑门禁、只看该条 claim 的输出变化。

两类算子：

| 算子 | 做法 | 目的 |
| --- | --- | --- |
| `delete` | 删除该 claim 的某一个顶层字段（`id`/`kind` 除外） | 测「字段不见了会不会报」 |
| `corrupt` | 把该字段改成该类型的不合法值：数值 ×1.5、`unit: ""`、布尔改成 `"mostly"`、日期改成 `not-a-date`、`evidence` 指向不存在的文件、`derivation: "TODO"`、`*_pct: 0` | 测「字段还在但写坏了会不会报」 |

判定三档：`blocked`（该条变 `unsupported`）、`warned`（出现了新的告警/note 但状态未变）、`silent`（状态与消息完全不变——这个字段在这条 claim 上**没有读者**）。

基线校验：本地用 `snap13` 快照加 stub `docs` 跑 v0.4.20，得到 `pass` 6 / `pass_with_warnings` 7，与 13 仓 CI 的 5 / 8 差 1 个仓——差的是 `solid-state-audit`，因为 stub `docs` 里没有 `PROTOCOLS.md:50` 那条 `doc_lint`。claim 级状态与 CI 全一致，故变异比较不受影响。

## 2. 总矩阵

| 结果 | 数量 | 占比 |
| --- | --- | --- |
| `blocked` | 576 | 67.1% |
| `warned` | 111 | 12.9% |
| **`silent`** | **171** | **19.9%** |
| 合计 | 858 | 100% |

按「字段 × 算子」拆静默，全部 171 条在此：

| 字段 | 算子 | 变异数 | 静默 | 说明 |
| --- | --- | --- | --- | --- |
| `unit` | corrupt | 50 | **49** | 改空字符串无任何反应（唯一被拦的那条触发的是 `delta_metric` 不在 `unit` 里） |
| `value` | corrupt | 46 | **38** | 数值 ×1.5，8 条被拦（阈值型），其余无反应 |
| `note` | delete | 23 | 23 | 自由文本，设计如此 |
| `derivation` | delete | 48 | 12 | 12 条 claim `reconciled=false`，该路径不读 `derivation` |
| `derivation` | corrupt | 48 | 12 | 同上（写成 `TODO` 也无人看） |
| `evidence` | delete | 59 | 7 | 7 条全是 `kind=general` |
| `independence` | delete | 5 | 5 | 整块可选，删了退回不检查 |
| `source_date` | corrupt | 51 | 4 | 4 条全是 `stat_test`/`general`，格式检查只在 `quant_claim` 路径 |
| `source_date` | delete | 51 | 4 | 同上 |
| `proportion` | delete | 5 | 4 | 声明了才做算术，删掉退回纯 `value` 检查 |
| `quote_scope` | delete | 37 | 4 | 4 条 `can_be_quoted=false`，该路径不要求 `quote_scope` |
| `stat_report` | delete | 2 | 2 | 整组统计算术以它存在为前提（见 §5） |
| `can_be_quoted` | corrupt | 51 | 1 | 那 1 条是 `kind=general`，布尔校验只在 `quant_claim` 路径 |
| `can_be_quoted` | delete | 51 | 1 | 同上 |
| `claim_status` | delete | 1 | 1 | 撤回态删掉，EV6 随之消失且无痕（见 §5） |
| `deviation_pct` | corrupt / delete | 4 | 1 / 1 | 该条走 `derivation` 路径，不看 `deviation_pct` |
| `distribution` | delete | 1 | 1 | `kind=general`，无协议适用 |
| `evidence_extra` | delete | 1 | 1 | 单条携带，删掉无检查 |

反过来也值得记：**删除 `value`、`unit`、`reconciled`、`evidence` 全部 50～59/59 被拦**，说明必填字段的存在性检查是真的活着；21 个字段里 12 个的删除变异 100% 被拦。

## 3. 静默不是一种东西，是四种

上表 171 条静默拆开看，性质完全不同：

1. **设计如此**：`note` 23 条。自由文本字段按定义没有读者，删了不报是对的。
2. **该路径不读它**：`derivation` 24 条、`quote_scope` 4 条、`deviation_pct` 2 条。字段写进了 claim，但这个 claim 走的判定分支（`reconciled=false` / `can_be_quoted=false` / 无 `deviation_pct`）不看它。属于「声明冗余」，不是漏洞——但它意味着**同一字段在不同 claim 上有不同读者**，读代码才能知道，读台账看不出来。
3. **`kind` 决定读者**：`evidence` 7 条、`source_date` 8 条、`can_be_quoted` 2 条、`distribution` 1 条、`evidence_extra` 1 条，全部落在 `kind=general`（7 条）与 `kind=stat_test`（2 条）上。`general` 只吃一条 `no protocol applies` 警告，因此它携带的 `evidence`/`source_date`/`can_be_quoted`/`quote_scope` 一个都不被校验。这与 EVAL-005 那轮量到的「`kind` 是主开关」是同一件事，只是这次在 59 条上逐字段量过。
4. **真缺口**：`unit` 空字符串 49 条。`unit` 必填（删了 blocker），但填成 `""` 之后没有任何检查读它，而 `unit` 是数值的对象身份（OBS-002 的结论）。这一条落地。

`value` 的 38 条静默属于第五类，但**不由门禁解决**：数值内容是否与证据一致，是 OBS-014 的边界（需实体名 + 单位 + 数值同行锚定），那边已经判过不落地。

## 4. 落地：EV7 单位不能是空内容

```python
unit = c.get("unit")
if not isinstance(unit, str):
    warns.append("unit=%r is not a string: ...")
elif unit.strip().lower() in UNIT_PLACEHOLDERS:
    warns.append("unit=%r carries nothing: the unit is the number's object identity (OBS-002), "
                 "an empty one cannot be told apart from a dimensionless quantity; ...")
```

`UNIT_PLACEHOLDERS` 只收 ASCII 占位符（`""` / `-` / `--` / `n/a` / `na` / `none` / `null` / `unknown` / `tbd` / `todo` / `?`）。中文「无量纲」是真实陈述而非占位，不进表——这条边界与 OBS-017 那张八词表的处理一致：宁可不拦，也不给废话制造合规外观。

为什么是 warning 而不是 blocker：13 仓 50 条 `unit` 全部非空，现网零误报；但「无量纲量」确有合法写法（比值、倍数），一律 blocker 会把未来的合法写法挡在门外。选 warning 与 OBS-011/OBS-014 的处置风格一致：先让它可见，等出现真实误报再谈升降。

**验证四件套**：

| 检验 | 结果 |
| --- | --- |
| 自测 | 184 → 189 条断言（`EV7a`–`EV7e`），离线通过 |
| 变异召回 | 13 仓 50 条 `unit` 全部改空，v0.4.21 报出 **50/50**（v0.4.20 只报 1/50） |
| 真实回归 | 13 仓 59 条 claim，v0.4.20 vs v0.4.21 **差异 0 条**，告警 17 → 17（本地 stub docs 基线） |
| 13 仓 CI | 13/13 success，`toolkit-sha` = `d1bca6c8ac`，59 claim，`pass` 5 / `pass_with_warnings` 8 / `fail` 0，告警 16，`doc_lint` 1，**EV7 命中 0**，基线差分 drift 0 |

## 5. 看见了但不落地的静默

| 静默 | 为什么不动 |
| --- | --- |
| `stat_report` 删除 2/2 | 自测 `S54 absent stat_report is silent` 是**明写的设计决定**：`stat_test` 的统计报告不是必填。代价是删掉它之后整组统计算术（重算 z / CI 自洽 / p 值 / MDE / 区间穿越）全部不执行，而 `STAT_REQUIRED` 不含该字段。2 条真实 `stat_test` 都带 `stat_report`，现网零影响。动它等于推翻既有设计决定，需要先有实例。 |
| `claim_status` 删除 1/1 | 撤回态删掉后 EV6 不再触发，且无任何提示——这是「删声明即关检查」的第 N 个实例（OBS-010 / OBS-016 同族）。不能要求 59 条都声明 `claim_status`（只有 1 条需要），EV6 的升级路径已登记在 `OBS-022.next_trigger`。 |
| `independence` 5/5、`proportion` 4/5 | 整块/字段可选，声明后才生效。OBS-010 已记录该结构，并要求「出现同一 compare 两侧都有逐簇计数却未声明 empirical」才升级。 |
| `general` 类 7 条 | `kind=general` 的语义就是「无协议适用的描述性条目」，它已有一条 warning。给它加内容约束等于发明一个不存在的协议。 |
| `value` 38/46、`unit` 1 条 | 内容级，OBS-014 边界。 |

## 6. 复跑方式

```bash
# 变异矩阵（离线，需 13 仓快照 + 一个 stub docs 目录）
python temp/mut_run.py 0 13          # 逐仓生成变异体并落 mut_result.json

# 自测与回归
python tools/protocol_check.py --self-test
python temp/reg0421.py               # v0.4.20 vs v0.4.21 逐条对照
python temp/ev7_all.py               # 50 条 unit 改空的召回
```

## 7. 与既有观测的关系

- 与 `OBS-018`（台账声明的版本没有读者）同族：那条是一个字段，本条是**858 个逐字段变异体**——把「有没有读者」从个案变成矩阵。
- 与 `OBS-014`（证据内容与 claim 数值矛盾）划清：那条问证据里有没有这个数，本条问**字段被改坏时门禁喊不喊**。`value` 的 38 条静默正是 OBS-014 的边界在这一层的投影，不重复落地。
- 与 `OBS-023`（EVAL-005 八条缺口）衔接：那轮量到 `kind` 是规则集的主开关，本轮在 59 条上用变异证明同一结论——`general` 7 条携带的 `evidence`/`source_date`/`can_be_quoted` 一个都没有读者。

## 8. `OBS-024` 的 next_trigger

出现下列任一实例时再动：① 某条 `kind=stat_test` 的 claim 缺 `stat_report`，而其结论被对外引用（须给出仓 / claim id / 引用处），则把该静默从「设计决定」改为 warning；② 某条 claim 的 `claim_status` 被删后，其被否结论出现在对外表述里，则把「证据文件出现撤回字样而台账无状态」做成阻塞项；③ `unit` 为空但被下游当量纲使用（给出引用处），则把 EV7 从 warning 升为 blocker。
