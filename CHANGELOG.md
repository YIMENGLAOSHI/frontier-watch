## 2027-01-02 — 协议索引 v0.5.48：变异探针固化成工具，四档取代三档，两版门禁之间只动了 49 个变异体

> 协议索引 v0.5.47 → v0.5.48；新增 `tools/mutation_probe.py` v0.1.0；`tools/protocol_check.py` 仍为 v0.4.21（151,554 B，189 条断言，字节未变，13 仓 verdict 不受影响）；`tools/eval_validity.py` 仍为 v0.4.0，`tools/claim_scan.py` 仍为 v0.8.3。

**上一轮的 858 个变异体是脚本量的，这一轮把探针做成命令。** 一次性脚本的结论只能用一次：换一版门禁、加一个字段，就得把脚本重新写对一遍。`tools/mutation_probe.py` v0.1.0 对任意 `protocols/claims.json` 逐条 claim、逐个顶层字段做 `delete` 与 `corrupt`（12 个算子），进程内 import 同目录门禁重跑，只看该条 claim 的输出变化，按四级归类。`id` 与 `kind` 永不删除——它们决定适用哪套协议，删了测的就不是字段读者。工具不写被探测的仓。

| 类别 | 判据 | 含义 |
| --- | --- | --- |
| `blocked` | 状态变 `unsupported` 且新增 blocker | 字段被当硬条件读 |
| `warned` | 新增 warning，状态不变 | 字段被读，但只够告警 |
| `noted` | 只新增 note | 字段被读，门禁没有更强的话可说 |
| `silent` | 状态与全部消息一字不差 | 这条分支下没有代码读它 |

**`noted` 单独成档是这一轮改的口径。** 上一轮分三档，把「只出 note」并进「有反应」，于是 43 个只出 note 的变异体和 68 个出 warning 的变异体一起记成「111 个变成告警」。note 是记录、warning 是待处理项，混在一起会让「待处理项有多少」虚高 63%。

**四格：同一探针 × 两版门禁 × 两种 docs 基线**（13 仓 59 条 claim，858 变异体）：

| 门禁 | docs 基线 | 变异体 | blocked | warned | noted | silent |
| --- | --- | --- | --- | --- | --- | --- |
| v0.4.20 | 空桩 | 858 | 576 | 68 | 43 | 171 |
| v0.4.20 | 真实仓 | 858 | 576 | 68 | 43 | 171 |
| v0.4.21 | 空桩 | 858 | 576 | 117 | 43 | 122 |
| v0.4.21 | 真实仓 | 858 | 576 | 117 | 43 | 122 |

两件事因此确定：①**矩阵与 docs 基线无关**，上下两行逐格相等（`doc_lint` 是仓级检查，不挂 claim），所以 `docs/129` 在空桩上的测量可以直接用于 CI 的真实 docs 条件，此前需要说明的落差消掉；②**两版门禁之间只有 49 个变异体翻身**，`silent 171 → 122`、`warned 68 → 117`，`blocked` 与 `noted` 一位没动，这 49 个正是 EV7 抓的 `unit: ""`。

**与 `docs/129` 的对账**：其「111 个变成告警」= 68 warning + 43 note，「171 静默」在 v0.4.20 上精确成立——**旧数字不改，改的是读数方式**；现网 v0.4.21 应引用四档 **576 / 117 / 43 / 122**。`docs/129` 顶部已加指向 `docs/130` 的口径提示行。

| 检验 | 结果 |
| --- | --- |
| 自测 | 14 条断言（四档计数等于总数、`id`/`kind` 永不删除、删除必填字段变 `blocked`、自由文本字段永不 `blocked`、`silent` 必无新消息、`noted` 必有、缺文件返回 3），14/14 |
| 矩阵一致性 | 858 与上一轮手工脚本逐格相同，blocked 576 完全一致 |
| CI | run `53302054918`（commit `a9289d4291`）selftest job 7 个工具步骤全部 success，第 9 步 `mutation_probe.py self-test` success |
| 推送回读 | 工具 13,028 B / 文档 6,901 B / 协议 141,136 B，全部 MATCH、CRLF 0 |
| 13 仓 CI | 13/13 success，`toolkit-sha` 13/13 = `88b0679565`，门禁 `v0.4.21`，59 claim，`pass` 5 / `pass_with_warnings` 8 / `fail` 0，`doc_lint` 1；与上轮 artifact 逐仓比对 **13/13 仓级四元组相同、59/59 claim 零变化** |

**13 仓全量重跑不是形式**：`tools/protocol_check.py` 字节未变，但 13 仓 checkout 的是 `frontier-watch@main`，本轮往这个仓加了 `docs/130`、`docs/129` 提示行、`protocols.json`、`CHANGELOG.md`。实测 13/13 仓 verdict 与上轮完全一致、59 条 claim 的 status/warning 数/note 数零变化——「`frontier-watch` 侧只加文档不影响任何仓判定」由假设变成实测。

**逐仓（claims / 变异体 / blocked / warned / noted / silent）**：ai-compute 9/136/104/16/8/8、cavegs 5/51/35/6/3/7、eda-coverage 2/30/20/4/1/5、evtol-cost 3/45/33/6/3/3、hopto 0/0/0/0/0/0、leo-constellation 4/65/46/7/2/10、materials-ria 6/86/53/8/4/21、medimaging 9/118/72/12/9/25、minilidar-supply 4/58/42/8/4/4、seam 3/44/33/6/3/2、semi-equip 1/6/1/0/0/5、solid-state 11/185/116/36/5/28、surgical-robot 2/34/21/8/1/4。`hopto-audit` 台账为空变不出变异体；`semi-equip-audit` 只 1 条 claim、6 个变异体 5 个静默，样本不足以支撑「该仓字段普遍无读者」。

**不做的事**：不做组合变异（两字段同时改坏可能触发单点触发不到的规则，本层看不到）；不判「反应对不对」（EV7 选 warning 而非 blocker 属 `OBS-024` 的决定）；不把静默清零——`note` 23 条按设计无读者、`derivation` 在未走 reconcile 分支时不该被读，工具的价值是缩短并列明静默清单。`OBS-025.next_trigger`：门禁新增/改写字段语义、任一仓新增字段或新增 `kind`、`silent` 上升且上升来自非 `note` 非「分支不读」的字段——任一出现即重跑矩阵并对比逐仓表。

## 2027-01-02 — 协议索引 v0.5.47：858 个变异体量出字段有没有读者，落地 EV7（单位不能是空内容）

> 协议索引 v0.5.46 → v0.5.47；`tools/protocol_check.py` v0.4.20 → **v0.4.21**（151,554 B，189 条断言，新增 EV7）；`tools/eval_validity.py` 仍为 v0.4.0，`tools/claim_scan.py` 仍为 v0.8.3。

**这一轮问的不是「门禁有没有算错」，是「每个字段被改坏时有没有人喊」。** 底本用 13 仓 59 条真实 claim，逐字段做单点删除与改值，858 个变异体：

| 结果 | 数量 | 占比 |
| --- | --- | --- |
| 拦成 `unsupported` | 576 | 67.1% |
| 变成告警 | 111 | 12.9% |
| **完全静默** | **171** | **19.9%** |

反过来的一条好消息：删除 `value`、`unit`、`reconciled`、`evidence` 分别 50/50、50/50、50/50、52/59 被拦，21 个字段里 12 个的删除变异 100% 被拦——必填字段的存在性检查是真活着的。

**静默不是一种东西，是四类，只有一类是真缺口。**

| 静默 | 数量 | 性质 |
| --- | --- | --- |
| `note` | 23 | 自由文本，按设计没有读者 |
| `derivation` 24、`quote_scope` 4、`deviation_pct` 2 | 30 | 该 claim 走的判定分支不读它（`reconciled=false` / `can_be_quoted=false`） |
| `evidence` 7、`source_date` 8、`can_be_quoted` 2、`distribution` 1、`evidence_extra` 1 | 19 | 全部落在 `kind=general`（7 条）与 `kind=stat_test`（2 条）：`general` 只吃一条 `no protocol applies` 警告，携带的字段一个都不校验 |
| **`unit` 写成空字符串** | **49/50** | 真缺口：`unit` 必填，但填成 `""` 之后没有任何检查读它，而它是数值的对象身份（OBS-002） |

`value` 的 38/46 静默（数值 ×1.5 无人察觉）属 OBS-014 的边界，那一层已经判过不落地，本轮不重复。

**落地 EV7**：`unit` 存在但不是字符串 → warning；是字符串但落在 ASCII 占位符表（空串、空白、`-`、`--`、`n/a`、`na`、`none`、`null`、`unknown`、`tbd`、`todo`、`?`）→ warning「carries nothing」。中文「无量纲」不进表——它是真实陈述，不是占位符；这条边界沿用 OBS-017 八词表的取向。选 warning 而非 blocker：现网 50 条 `unit` 全部非空、零误报，但无量纲量确有合法写法。

| 检验 | 结果 |
| --- | --- |
| 自测 | 184 → 189 条断言（`EV7a`–`EV7e`），离线通过 |
| 变异召回 | 50 条 `unit` 全部改空，v0.4.21 报出 **50/50**（v0.4.20 只报 1/50，且报的是 `delta_metric` 不在 `unit` 里） |
| 真实回归 | 13 仓 59 条 claim，v0.4.20 vs v0.4.21 **差异 0 条**，告警 17 → 17（本地 stub docs 基线） |
| 13 仓 CI | 13/13 success，`toolkit-sha` = `d1bca6c8ac`，59 claim，`pass` 5 / `pass_with_warnings` 8 / `fail` 0，告警 16，`doc_lint` 1，**EV7 命中 0**，基线差分 drift 0 |

**看见了但不动的静默**：`stat_report` 删除 2/2（自测 `S54 absent stat_report is silent` 是明写的设计决定，2 条真实 `stat_test` 都带它，现网零影响）；`claim_status` 删除 1/1（不能要求 59 条都声明，EV6 升级路径在 `OBS-022.next_trigger`）；`independence` 5/5、`proportion` 4/5（OBS-010 已记的「声明后生效」结构）；`general` 类 7 条（加内容约束等于发明不存在的协议）。

**机制记录**：`kind` 既是规则集开关（OBS-023 结论），也是**字段读者**开关——把字段挂在 `general` 下，`evidence`/`source_date`/`can_be_quoted` 全部失效。现网 7 条 `general` 无一例滥用，仅作机制登记。`OBS-024.next_trigger` 三条：`stat_test` 缺 `stat_report` 且结论被引用、`claim_status` 删后结论仍对外、`unit` 为空但被当量纲使用——任一出现才升级。

## 2027-01-02 — 协议索引 v0.5.46：OBS-023 补 13 仓实测，verdict 与 v0.5.44 逐仓一致（无代码改动）

> 协议索引 v0.5.45 → v0.5.46；`tools/protocol_check.py` 仍为 v0.4.20，`tools/eval_validity.py` 仍为 v0.4.0，`tools/claim_scan.py` 仍为 v0.8.3。本轮只补证据。

**门禁代码没改，重跑是为了证明没改就没变。** 13 仓 `workflow_dispatch` 全部 success，`toolkit-sha.txt` 13/13 指向 `70af1f04ac`（本轮三条文档提交后的新头），从 `protocol-gate-result` artifact 直读门禁 JSON：

| 项 | v0.5.46 实测 | 与 v0.5.44 对比 |
| --- | --- | --- |
| 可读仓 | 13 / 13 | 一致 |
| claims 合计 | 59 | 一致 |
| verdict | `pass` 5 / `pass_with_warnings` 8 / `fail` 0 | 逐仓一致 |
| `doc_lint` | 1（`solid-state-audit/PROTOCOLS.md:50`） | 一致 |
| 告警合计 | 16 | 一致 |
| EV6 | warning 0 / note 1（`materials-ria-audit`） | 一致 |
| 基线差分 | 退出码 0，drift 0 | 一致；notice 仅 `tool_version`（v0.4.19 → v0.4.20）与 `toolkit_sha` |

**证据链路上的一个坑已修**：artifact 下载首个仓遇到 `WinError 10060`，原因是脚本只捕获 `HTTPError`、未捕获 `URLError`，异常直接中断整轮。改为捕获全部异常并记 `api_net_*` 后重试成功，13/13 全部读到，未静默跳过任何仓。

**没有动的**：门禁代码、`eval_validity.py`、`eval.example.json`、13 仓 workflow、`protocols/verdict-baseline.json`（verdict / `n_claims` / `doc_lint` 均无变化，无 drift 可记）。`OBS-023` 保持 `status=recorded`，`next_trigger` 不变：出现第一条 `agent_eval` claim 进任一被审计仓时，才把「携带评测块而门禁未判」升为 blocker。

## 2027-01-02 — 协议索引 v0.5.45：EVAL-005 的八条缺口逐条可复跑，且不新增检查（无代码改动）

> 协议索引 v0.5.44 → v0.5.45；`tools/protocol_check.py` 仍为 v0.4.20（149,994 B，184 断言），`tools/eval_validity.py` 仍为 v0.4.0（51,653 B，111 断言），`tools/claim_scan.py` 仍为 v0.8.3。本轮只落文档与台账。

**先把真实形态数清楚：EVAL-005 在 13 仓的落点是零。**

| 项 | 实测 |
| --- | --- |
| 13 仓 claims | 59（`quant_claim` 50 / `general` 7 / `stat_test` 2） |
| `kind=agent_eval` | **0 条** |
| 13 仓 274 个文本文件里 `contamination` / `method_limit` / `eval_total_evidence` / `zero_detection_meaning` / `runtime_retrieval` / `eval_validity` | 各 **0 处** |
| 13 仓 `.github/workflows/protocols.yml` | 13/13 各 2,302 B，只调 `protocol_check.py`，`eval_validity` 0 次 |
| `frontier-watch/selftest.yml` | 1,118 B，含 `eval_validity.py --self-test`——只跑离线断言，从不对仓内数据运行 |

C1–C27 这 27 条细粒度判据，从未判过任何被审计仓的真实声明。门禁侧与评测有关的唯一入口是 `check_agent()`：11 个必填字段加 8 类算术，由 `kind == "agent_eval"` 一个字符串唯一触发。

**八条缺口不是「文档承认的边界」就算完了，逐条给了探针与判定。** 用 v0.4.0 的合规样例，每条只改一个字段：

| # | 缺口 | 探针 | 判定 |
| --- | --- | --- | --- |
| 1 | `method_limit` 质量 | 两支都写 `没有边界问题`（6 汉字） | `provisional`，0 blocker；写 `无`（1 字）才被拦 |
| 2 | `eval_total_evidence` 只判指得到 | 填 `README 表 7 第 4 行（编造，实际不存在）` | `provisional`，note 把编造串标为 `backed by evidence` |
| 3 | `method_union_coverage` 自述 | 两支各填 1055 = `eval_total` | `provisional`，`lower bound 1055 covers scanned 1055` |
| 4 | `zero_detection_meaning` 自述 | `true_zero` | `provisional`，「方法适用」由声明方自述 |
| 5 | `eval_total_source` 无交叉核验 | 同 #2 / 另测不写定位 | 编造定位 → `provisional`；不写定位 → `unaccepted`（C25） |
| 6 | 时间保护豁免 | 纯 `time_split` 的 `eval_date_evidence` 换成编造串 | **`accepted`**，0 warning，note 记为 `backed by evidence` |
| 7 | 语义级黑箱 | `methods=["model_based"]` + 边界写空话 | `provisional` |
| 8 | C24 方法适用性粗分类 | 同 #7 | `provisional`，`model_based` 被自动视为检测型 |

八条全部复现。第 6 条比 `docs/102` 写得更弱一层：文档说 C26「只警告」，实测给了编造出处时连 warning 都没有，只有一条 note。合规外观的成本被量化到 6 个汉字 / 一个定位样式的串。

**门禁的评测臂一旦被触发，会放行 `eval_validity` 判死的声明。** 探针：`protocols/eval.example.json` 第二条 `example-ngram-no-limit` 在 `eval_validity` 下是 `unaccepted`（`claim=clean` 无 `detected`、`ngram` 无 `method_limit`、字符串级方法不能单独支撑 `clean`）。补上 `check_agent` 要的数值字段后，只改 `kind`：

| `kind` | 门禁 | 同一份 JSON 的 `eval_validity` |
| --- | --- | --- |
| `agent_eval` | **`pass`** / `supported` / 0 warning | `unaccepted`（3 blocker） |
| `quant_claim` | `fail`（拦 `reconciled`/`can_be_quoted`/`source_date`，与评测无关） | `unaccepted` |
| `general` | `pass_with_warnings`（唯一 warning：`no protocol applies`） | `unaccepted` |

规则集完全由 `kind` 选择，所以把评测声明写成 `general` 比写成 `agent_eval` 更容易过闸。这不是已发生的误判——13 仓 0 条 `agent_eval`，该臂从未被真实数据触发——它是一个尚未被使用的缺口。

**不新增检查。** 三条依据都落在实测上：13 仓命中 0，此刻加 EV7 只会得到一条永不触发的规则（与 `OBS-009`、v0.5.25 的处理一致）；加字段不解决「声明一致性 vs 声明为真」的结构，只会把缺口从「缺字段」变成「字段填错也不报」——现在通过需 6 个汉字，加结构检查后需 6 个汉字加一个动词；门禁与细工具的接缝需要先有真实实例，才能验证「要求附带 `eval_validity` 判定」会不会把合法声明全部拦死。

**落地**：`docs/128-eval005-gap-probes.md`、`protocols/protocols.json` 的 `OBS-023`（`status=recorded`）。**不落地**：`check_agent` 不动，C1–C27 不搬进门禁，`eval_validity.py` 与 `eval.example.json` 不改，13 仓 workflow 不动。`OBS-023.next_trigger`：出现第一条 `agent_eval` claim 进任一被审计仓时，才把「携带评测块而门禁未判」升为 blocker。

## 2027-01-02 — 协议索引 v0.5.44：EV6 已进 13 仓 CI，原文已修，告警按设计消失（无代码改动）

> 协议索引 v0.5.43 → v0.5.44；`tools/protocol_check.py` 仍为 v0.4.20，`tools/claim_scan.py` 仍为 v0.8.3，本轮无门禁代码改动，只有实测证据与被审计仓的一处原文修正。

**EV6 在真机上只报一条，报得准。** 13 仓 `workflow_dispatch` 全部 success，`toolkit-sha.txt` 13/13 指向 `504a8ae2d0`，从 `protocol-gate-result` artifact 直读门禁 JSON：

| 项 | v0.4.20 实测 |
| --- | --- |
| 可读仓 | 13 / 13（`leo-constellation-audit` 首次列举 artifact 失败 `list_-1`，重读成功，未静默跳过） |
| claims 合计 | 59 |
| verdict | `pass` 5 / `pass_with_warnings` 8 / `fail` 0，与基线逐仓一致 |
| `doc_lint` | 1（`solid-state-audit/PROTOCOLS.md:50`，未变） |
| 告警合计 | 17 |
| **EV6 命中** | **1**：`materials-ria-audit` / `laundering-control-underestimates-refuted` |
| 基线差分 | `verdict_baseline.py` 退出码 0，无 drift；仅 `tool_version` 与 `toolkit_sha` 两类 notice |

**这条告警不是要长期背着的负担，是缺陷坐标。** 处置落在被审计仓，不在门禁里：`results/RETRACTION_LAUNDERING_STUDY.md` 第 22 行原文保留（它是「当时这么解读」的记录，删掉就没法追溯被否的是什么），其下新增撤回标记——点名 claim id `laundering-control-underestimates-refuted`、写明 `claim_status: unaccepted`、给出簇稳健数字（`se_diff=0.026779`、`z=-1.5421`、`p=0.1230`）、指向 `results/CLUSTER_ROBUST.md`。文件 5,484 B → 5,881 B，CRLF 0，commit `42fc5a20c7`，逐字节回读 MATCH。

**改后同一条 claim 报的是 note，不是 warning**（run `53289854503`，success）：

```
unaccepted is marked in results/RETRACTION_LAUNDERING_STUDY.md, where a reader will see it
```

该仓告警 5 → 4，verdict 仍 `pass_with_warnings`，`n_claims` 6、`doc_lint` 0 未变，基线差分仍无 drift。**这是这条检查唯一被设计成会消失的方式**：修原文，而不是关检查或降级告警。

**没有动的东西**：门禁代码未改，13 仓 workflow 未改，`protocols/verdict-baseline.json` 未更新（verdict/`n_claims`/`doc_lint` 三者均无变化，无 drift 可记）。`OBS-022.next_trigger` 保持：出现「撤回态 claim 的证据文件被外部引用、且引用方引用的正是被否的那句话」的具体实例，才把 EV6 从 warning 升为 blocker。

## 2027-01-02 — 协议索引 v0.5.43：撤回只写在台账里，读者看到的原文照旧（新增 EV6）

> 协议索引 v0.5.42 → v0.5.43；`tools/protocol_check.py` v0.4.19 → v0.4.20（149,994 B，184 条断言）；`tools/claim_scan.py` 仍为 v0.8.3。

**台账标了撤回，不代表读者看不到那句话。** 13 仓 59 条 claim 里声明 `claim_status` 的只有 1 条：`materials-ria-audit` 的 `laundering-control-underestimates-refuted`，取值 `unaccepted`，`can_be_quoted=false`，`quote_scope` 明确写「不得把『对照集低估全领域程度』当作结论引用」。但台账不是读者读的那一页。它的证据文件 `results/RETRACTION_LAUNDERING_STUDY.md`（5,484 B，64 行）第 22 行仍是原样断言:

```
- 两样本一致指向“极高洗白”；随机样本更高（98.6% > 94.4%），符合预期：大案关注度略高，故对照集**低估**了全领域程度。
```

全文 `低估` 命中 1 次（就是这一行），`不成立` 0 次，`撤回` 0 次，`不可引用` 0 次，claim id 0 次。OBS-006 那轮簇稳健复算（`se_diff=0.026779`、`z=-1.5421`、`p=0.1230`，不显著）推翻的正是这句解读，但复算在 `results/CLUSTER_ROBUST.md`，顺着第 22 行走不到。**这条撤回对机器可见、对人不生效。**

**落地 EV6：读状态，不读引用标志。** `check_retraction_marked()` 只看 `claim_status` ∈ {`unaccepted`,`revoked`}：证据文件里出现该 claim id 记 note（读者看得到），未出现记 warning——`the sentence a reader sees still stands, and the withdrawal exists only in the ledger`。证据为 URL、无 `--repo`、证据文件不存在三种情形静默（文件缺失归 EV1，不重复报）。EV6 不判断被否结论真假，只判断撤回有没有到达读者。

**首版范围是错的，被全量回归拦下。** 第一版把触发条件写成「撤回态 **或** `can_be_quoted=false`」，理由是两者都「不该再引用」。13 仓回归立刻不同意：

| 口径 | 命中 | 影响 |
| --- | --- | --- |
| 撤回态 ∪ 不可引用（首版） | 19 条 / 8 仓 | 3 仓 verdict 由 `pass` 翻成 `pass_with_warnings`（`surgical-robot-audit`、`minilidar-supply-audit`、`eda-coverage-audit`） |
| 仅撤回态（落地版） | 1 条 / 1 仓 | 仅 `materials-ria-audit` 告警 4 → 5，verdict 不变 |

分开数：声明状态 1 条，`can_be_quoted=false` 18 条，两者兼具 1 条，**仅不可引用 17 条**。那 17 条是「不可直接引用」——语境依赖、需带限定、或只对本仓有效——**没有人说它不成立**。要求它们的证据文件写「本条已撤回」等于用一个从未约定过的约定去翻 3 个仓的 verdict。**撤回是结论被否，不可引用是引用纪律，两件事不能共用一条规则。**

**回归与基线。** 13 仓快照对照 v0.4.19：差异 1/13，`materials-ria-audit` 告警 4 → 5，verdict 仍 `pass_with_warnings`；`n_claims` 与 `doc_lint` 无变化，因此 `protocols/verdict-baseline.json` 不需更新，差分应为 `no drift`。自测 178 → 184 条断言（`EV6a`–`EV6f`）离线通过。

**下一步不是改检查，是改原文。** EV6 的产出不是又一条告警，而是指出了缺陷的位置：应在第 22 行加标记（点名 claim id、写明该解读在簇稳健口径下不成立、指向 `results/CLUSTER_ROBUST.md`）。告警在改对原文之后自然消失——这是这条检查唯一被设计成会消失的方式，不得关检查或降级。

## 2027-01-02 — 协议索引 v0.5.42：13 仓判定结果有了基线（新增 tools/verdict_baseline.py）

> 协议索引 v0.5.41 → v0.5.42；`tools/protocol_check.py` 仍为 v0.4.19，`tools/claim_scan.py` 仍为 v0.8.3；新增 `tools/verdict_baseline.py` v0.1.0（15,555 B）与 `protocols/verdict-baseline.json`（13 仓）。

**13 个仓的 verdict 由 `frontier-watch@main` 决定，不由被判定仓决定。** 工作流一律 `ref: main`（13/13），仓内也没有任何位置声明「我被哪一版门禁判定」（0/13）。所以同一份台账、同一份文档、零改动的仓，其 verdict 与告警数可以随工具仓一次推送而变——v0.4.16→v0.4.17 只改 `doc_lint` 排除规则，13 仓 `doc_lint` 合计即从 8 条降到 1 条，期间没有任何仓被编辑。

**问题不在升级，在记录。** 每次发版，「这次改动有没有动到某个仓的结论」都是人工逐个读 13 个 artifact 得出的，本会话 v0.4.15→v0.4.19 共 5 轮、约 65 次人工读数，其中两轮结果只落在 `temp/` 快照里，字段还不统一。判定是否漂移本质是一次差分，需要一个可读的上一端点，而这个端点此前不存在。artifact 解决「这一次读得到」，不解决「和上一次比」。

**落地：一个工具加一份基线。** `tools/verdict_baseline.py` 读每仓最近一次已完成 run 的 `protocol-gate-result` artifact，把门禁 JSON 归约为六个字段与基线差分：

| 字段 | 变化时 |
| --- | --- |
| `verdict` / `n_claims` / `doc_lint` | **drift** |
| `tool_version` / `claims_todo` / `version_lag` / `toolkit_sha` | notice（解释漂移，本身不是漂移） |

`doc_lint` 以 `file:line` 为标识而非按词：改句子保留词不该读成漂移，同文件换行说明那句话被改写、应重读。读不到的仓不静默跳过（severity 记 `missing`），理由照 v0.8.0——读取失败与「没有内容」必须可区分。退出码 0 无漂移 / 1 有 drift / 2 有仓读不到 / 3 用法错误，`--update` 拒绝在任何仓读不到时写基线。

**基线就是 v0.4.19 那轮人工读数的固化**：合计 59 claim、`pass` 5 / `pass_with_warnings` 8 / `fail` 0，`doc_lint` 仅 `solid-state-audit/PROTOCOLS.md:50` 一条，清单声明 13/13 为 v0.8.3。不是另测一套。

**变异验证**：把基线副本改成三个错值外加一处门禁版本推进，真实差分输出 3 drift + 1 notice，分类正确，退出码 1；同基线自比得 `no drift: 13 repos match the baseline`，退出码 0。自测 12 条断言离线通过，已接入 `selftest.yml`。

**工具不进 CI 是取舍。** 读 13 个别的仓的 artifact 需要跨仓 token，挂在被审计仓的 runner 上风险大于收益。分工：CI 只跑 `--self-test`（离线、无凭据），差分由人手动跑并提交新基线——与 `claim_scan.py`「工具列候选、登记是人决定」同构。

**没有动的东西**：13 仓 workflow 的 `ref: main` 未改，门禁与扫描器均未改版，13 仓本轮无需重跑 CI。把 `ref` 固定到 commit 这件事，条件是出现「verdict 在无人察觉下变化并影响对外表述」的具体实例，已写入 `OBS-021.next_trigger`。

## 2027-01-02 — 协议索引 v0.5.41：候选数的绝对值不可比，131→160 与 138→167 是同一组规则（无代码改动）

> 协议索引 v0.5.40 → v0.5.41；`tools/protocol_check.py` 仍为 v0.4.19，`tools/claim_scan.py` 仍为 v0.8.3，本轮无代码改动。

**上一轮留了一个没归因的差额，这轮把它算清了。** 124 号文档写过一处「v0.8.2 的 docstring 记 131 → 160，今天同版扫描器重扫得 167，多 7 条，逐条归因未做」。这个差额不查清，清单头写版本与扫描日就只是仪式：读者看到两份清单候选数不同，仍然判断不了是规则变了还是文档变了。

**口径先摆正：两个不同时点的候选数不能直接相减。** 131 与 167 相差六天，中间既有规则变化也有 13 仓文档变化，相减得到的是混合量。要分离，必须固定文档状态、只换规则版本。取 v0.8.2 交付时点 t0 = `2026-12-29T23:45:36Z`（`frontier-watch` `c3b29fd19c`）的 13 仓快照为文档基线，扫描器取 t0 的父提交 `87ae2c1663`（v0.8.1，31,401 B，blob `a96aacada4`）与今日 v0.8.3（36,680 B，blob `1a60e8ab98`），参数统一 `--max-files 14 --max-tables 20`：

| 文档状态 | v0.8.1（无量级信号） | v0.8.3（含量级信号） | 规则增量 |
| --- | --- | --- | --- |
| t0 快照（2026-12-29） | 131 | 160 | +29 |
| 今天快照（2027-01-02） | 138 | 167 | +29 |
| **文档增量** | **+7** | **+7** | — |

**两个方向的差各自稳定，说明 docstring 没记错。** 纵向都是 +29，横向都是 +7。今天的 167 不是规则又变了，而是 t0 之后文档变了 7 条。**规则增量 +29、文档增量 +7，可加不可混。**

**7 条全部来自一个仓的一个新文件。** 12 个仓在四个格子里完全相等；唯一漂移在 `materials-ria-audit`（19/20 → 26/27，两套规则下都是 +7）。新增候选全部落在 `materials-ria-audit/results/CLUSTER_ROBUST.md`（3,678 B，t0 快照中不存在），即 OBS-006 那轮逐簇复算的结果表：三簇的 `p̂`/`deff`/`rho`、合并 57 篇的 `rho_pooled=0.4729`、「对照集低估」被否的更正段。

**而且这 7 条不是漏登。** 该仓 `claims.json` 6 条 claim 中 5 条已引用该文件（三个洗白率各 1 处 `evidence`，差值一条 1 处 `evidence_extra` 加 1 处 `note`，被否结论一条 1 处 `note`），7 条候选无一落在未登记的文件上。差额归因完毕，无剩余。

**顺带证伪一个担心。** t0→今天，13 仓在两套规则下条数无一下降；加上 124 已证 v0.8.1→v0.8.3 的 11 条「移除行」全部仍在新清单里，两个独立方向都是 0 消失——重扫不会丢候选。

**本轮仍然不改代码，这是有意的。** 候选集合没变、数字也没错，缺的只是日期与文档基线。补这两行要升 v0.8.4，而版本常量是清单头字段，13 份清单得全部改版本，同一轮里还须抬门禁 `SCANNER_VERSION`、重生成推送 13 份清单、再跑 13 仓 CI 验证 verdict 不变。为两行注释付一整轮发布与 13 次 CI，不划算；下次识别逻辑变更发版时顺带补上。记 `OBS-020`，`status=recorded`。

**口径要求写进协议库了。** 此后凡引用「规则变化导致候选集合变化 N 条」，必须给出同一文档状态下的两个数并写明文档基线提交；清单头两行（版本 + 扫描日）让清单可追溯，但仍不能让读者复算差额，这一点已在 `docs/125` 写明。

## 2027-01-02 — 协议索引 v0.5.40：v0.4.19 的 13 仓 CI 实测（无代码改动）

> 协议索引 v0.5.39 → v0.5.40；`tools/protocol_check.py` 仍为 v0.4.19，`tools/claim_scan.py` 仍为 v0.8.3，本轮无代码改动。

**13 仓全部重跑，把 EV5 的输出从本地验证换成 CI 实测。** 13 仓 `workflow_dispatch` 全部完成，`toolkit-sha.txt` 13/13 指向 `4c4179cb48`，从 `protocol-gate-result` artifact 直读：

| 仓 | verdict | n_claims | exit | run | doc_lint | claims_todo |
| --- | --- | --- | --- | --- | --- | --- |
| `surgical-robot-audit` | `pass` | 2 | 0 | 53271134759 | 0 | v0.8.3 静默 |
| `solid-state-audit` | `pass_with_warnings` | 11 | 1 | 53271137565 | 1 | v0.8.3 静默 |
| `semi-equip-audit` | `pass_with_warnings` | 1 | 1 | 53271140326 | 0 | v0.8.3 静默 |
| `seam-audit` | `pass` | 3 | 0 | 53271143427 | 0 | v0.8.3 静默 |
| `minilidar-supply-audit` | `pass` | 4 | 0 | 53271146812 | 0 | v0.8.3 静默 |
| `medimaging-audit` | `pass_with_warnings` | 9 | 1 | 53271149727 | 0 | v0.8.3 静默 |
| `materials-ria-audit` | `pass_with_warnings` | 6 | 1 | 53271153613 | 0 | v0.8.3 静默 |
| `leo-constellation-audit` | `pass_with_warnings` | 4 | 1 | 53271156172 | 0 | v0.8.3 静默 |
| `hopto-audit` | `pass_with_warnings` | 0 | 1 | 53271159097 | 0 | v0.8.3 静默 |
| `evtol-cost-audit` | `pass` | 3 | 0 | 53271161773 | 0 | v0.8.3 静默 |
| `eda-coverage-audit` | `pass` | 2 | 0 | 53271164340 | 0 | v0.8.3 静默 |
| `cavegs-audit` | `pass_with_warnings` | 5 | 1 | 53271168153 | 0 | v0.8.3 静默 |
| `ai-compute-audit` | `pass_with_warnings` | 9 | 1 | 53271170564 | 0 | v0.8.3 静默 |

**逐仓 verdict 与 v0.4.18 一致 13/13，合计 59 claim、`pass` 5 / `pass_with_warnings` 8 / `fail` 0，`doc_lint` 仍为 1。** 新产出 blocker 0，warning 仍只有 `hopto-audit` 那条 EV3 既有的空台账提示。

**EV5 在 13 仓全部静默，这是它该有的结果。** 清单已用 v0.8.3 重生成，13 仓 `declared_version` 全为 v0.8.3、`stale` 为真的仓数 0、note 合计 0。也就是说这条检查今天对 verdict 的贡献是 0——它的作用点在下一次扫描规则变更之后：那时旧清单会自己暴露出来，而不是等某个数字被外部引用才被发现。

**`version_lag` 仍为 13/13 真。** 台账声明版本没有变动（11 个 v0.4.2、`solid-state-audit` v0.4.3、`leo-constellation-audit` v0.4.14），门禁从 v0.4.18 走到 v0.4.19 后滞后继续存在，各仓 ledger note 各 1 条，属 `OBS-018` 的既有产出，未在本轮处理。

## 2027-01-02 — 协议索引 v0.5.39：扫描器 v0.8.3 与门禁 v0.4.19，候选清单开始写自己是谁

> 协议索引 v0.5.38 → v0.5.39；`tools/claim_scan.py` v0.8.2 → v0.8.3（34,851 B → 36,666 B）；`tools/protocol_check.py` v0.4.18 → v0.4.19（142,141 B → 146,182 B，自检 173 → 178）。

**问题不在候选对不对，而在清单不写它出自哪一版规则。** 13 仓 `protocols/claims-todo.md` 开头都写着「本文件由 `frontier-watch/tools/claim_scan.py` 生成」，仅此而已。版本、扫描日、扫描参数三项在 13/13 份中命中数均为 0——连一个 `vX.Y.Z` 都搜不到。而 `claim_scan.py` 自己也没有 VERSION 常量，版本只散落在 docstring 的历史叙述里。于是同一句「由 claim_scan.py 生成」，可以对应差别两成以上的候选集合。

**清单自称 131 条，当前扫描器扫出 167 条。** 逐仓：

| 仓 | 清单声明 | 当前扫描器 | 差 |
| --- | --- | --- | --- |
| `surgical-robot-audit` | 8 | 13 | +5 |
| `solid-state-audit` | 16 | 19 | +3 |
| `semi-equip-audit` | 10 | 12 | +2 |
| `seam-audit` | 3 | 3 | 0 |
| `minilidar-supply-audit` | 9 | 13 | +4 |
| `medimaging-audit` | 26 | 28 | +2 |
| `materials-ria-audit` | 19 | 27 | +8 |
| `leo-constellation-audit` | 7 | 16 | +9 |
| `hopto-audit` | 1 | 1 | 0 |
| `evtol-cost-audit` | 3 | 5 | +2 |
| `eda-coverage-audit` | 2 | 3 | +1 |
| `cavegs-audit` | 5 | 5 | 0 |
| `ai-compute-audit` | 22 | 22 | 0 |
| **合计** | **131** | **167** | **+36** |

**36 条差额的构成查清楚了，而且不是「旧清单丢了东西」。** 逐行比对：新增 47 行、移除 11 行、位置级净增 36 条。移除的 11 行**全部仍在新清单里**，只是 kind/信号标签变了（旧版把「1.68%–10.33%」这类区间记成 `stat_test/pct`，新版记成 `proportion`），真正消失的候选 0 条——重生成清单不会让任何候选从视野里掉出去。新增的 47 行中 40 行（85%）带 `magnitude` 信号，与 v0.8.2 补量级信号这一改动方向吻合，差额也因此压在量级表述最密的两个仓（`leo` +9、`materials` +8）。另一个数字值得记下：新增的 47 条里 21 条（45%）落在某条 claim 的 `evidence` 已指向的文件上，行号级一致 0 条——这些文件此前就被引用过，但同一文件内**其他**带数字的表述从未被逐条登记过。也就是说这 36 条缺的不是新文件，是同一份文件里没被看见的那几行。

**扫描器 v0.8.3：清单头三行。** 新增 `VERSION = "v0.8.3"`；清单模板头改为「本文件由 `frontier-watch/tools/claim_scan.py` **v0.8.3** 生成，扫描日 2027-01-02。本次参数：`max_files=14, max_tables=20, schema=on`」；`render()` 接受 `res["scanner"]` 注入并回落到 `VERSION`／当天／`(not recorded)`；新增 `--version`；自检 41 → 45 条断言。

参数行只记白名单（`max_files` / `max_tables` / `schema`），**不记命令行原文**。第一版实现记的正是 `" ".join(sys.argv[1:])`，实测把 `--out C:\Users\...\temp\todo_new\surgical-robot-audit.md` 这类本机绝对路径写进了 13 仓文件——既泄漏环境也不可读，改白名单后清单头才干净。

**v0.8.3 不动识别逻辑。** 41 条原有断言全过；13 仓逐仓候选数与 v0.8.2 完全相同（13/13，合计同为 167）。版本戳只回答「用哪一版扫的」，不回答「扫全了吗」。

**门禁 v0.4.19：EV5 读清单的版本戳。** 新增 `SCANNER_VERSION = "v0.8.3"` 与 `check_todo()`，自检 173 → 178 条断言，判据集：

| 清单情形 | 判定 |
| --- | --- |
| 文件不存在 | 静默 |
| 有文件但抓不到版本号 | note：无戳清单与旧规则产物无法区分 |
| 版本低于 `SCANNER_VERSION` | note：只被新规则捕获的候选不在清单上 |
| 版本高于 `SCANNER_VERSION` | note：门禁不为不认识的规则背书 |
| 版本相等 | 静默 |

**全部 note，不进 verdict。** 清单不是结论，是登记的输入，处在判定对象的上游；且 13 仓当前 13/13 全部命中「无戳」，若判 warning，5 个原本 `pass` 的仓会一起翻黄，让一条统一的、可批量修复的陈旧性问题与真正的证据问题共用同一档告警。这个取舍写进了 `docs/124`，免得下一个改判定的人以为它是漏判。

**13 仓清单已用 v0.8.3 重生成，双向验证。** 候选合计 167，与 v0.8.2 时点逐仓一致；每份头部含 `v0.8.3` 与 `扫描日 2027-01-02`；占位符 `__SV__`／`__SD__`／`__SC__` 残留 0；正文不含本机路径。重生成前 13 份清单抓不到版本、13/13 命中 note；重生成后 13/13 抓到 v0.8.3、13/13 静默。

**没有改 13 仓 `claims.json`。** 台账写的是结论，清单写的是候选，重扫清单不改变任何一条已登记 claim 的依据。一处未归因的差额如实留在 `docs/124` 与 `OBS-019` 里：v0.8.2 的 docstring 记「131 → 160」，今天同规则重扫得 167，多 7 条；因 v0.8.3 不改识别逻辑，这 7 条应来自 v0.8.2 那次记录之后 13 仓文档自身新增的数字表述，**未逐条归因**。

## 2027-01-02 — 协议索引 v0.5.38：v0.4.18 的 13 仓 CI 实测（无代码改动）

> 协议索引 v0.5.37 → v0.5.38；`tools/protocol_check.py` 仍为 v0.4.18，本轮无代码改动。

**13 仓全部重跑，把 EV4 的输出从本地推测换成 CI 实测。** 13 仓 `workflow_dispatch` 全部完成，`toolkit-sha.txt` 一致指向 `1e20c59f05`，从 `protocol-gate-result` artifact 直读：

| 仓 | verdict | n_claims | exit | run | doc_lint | declared |
| --- | --- | --- | --- | --- | --- | --- |
| `surgical-robot-audit` | `pass` | 2 | 0 | 53265275898 | 0 | v0.4.2 |
| `solid-state-audit` | `pass_with_warnings` | 11 | 1 | 53265278341 | 1 | v0.4.3 |
| `semi-equip-audit` | `pass_with_warnings` | 1 | 1 | 53265281052 | 0 | v0.4.2 |
| `seam-audit` | `pass` | 3 | 0 | 53265283879 | 0 | v0.4.2 |
| `minilidar-supply-audit` | `pass` | 4 | 0 | 53265286653 | 0 | v0.4.2 |
| `medimaging-audit` | `pass_with_warnings` | 9 | 1 | 53265289367 | 0 | v0.4.2 |
| `materials-ria-audit` | `pass_with_warnings` | 6 | 1 | 53265291819 | 0 | v0.4.2 |
| `leo-constellation-audit` | `pass_with_warnings` | 4 | 1 | 53265294311 | 0 | v0.4.14 |
| `hopto-audit` | `pass_with_warnings` | 0 | 1 | 53265296982 | 0 | v0.4.2 |
| `evtol-cost-audit` | `pass` | 3 | 0 | 53265299825 | 0 | v0.4.2 |
| `eda-coverage-audit` | `pass` | 2 | 0 | 53265302462 | 0 | v0.4.2 |
| `cavegs-audit` | `pass_with_warnings` | 5 | 1 | 53265304970 | 0 | v0.4.2 |
| `ai-compute-audit` | `pass_with_warnings` | 9 | 1 | 53265307494 | 0 | v0.4.2 |

**逐仓 verdict 与 v0.4.17 一致 13/13，合计 59 claim、`pass` 5 / `pass_with_warnings` 8 / `fail` 0，`doc_lint` 仍为 1。** 这是 EV4 该有的结果：它只增加信息，不改变任何结论。

**13 个仓的 `version_lag` 全部为真，13 个仓的 ledger 新增 note 各 1 条。** `declared_version` 从 artifact 读回来与普查值逐仓相符：11 个 v0.4.2、`solid-state-audit` v0.4.3、`leo-constellation-audit` v0.4.14。也就是说，现在任何一个仓的 gate JSON 里都能读到「这份台账是照着哪一版判据集写的」，并且知道它比当前门禁落后多少。这个信息此前在 13 个仓里都不存在——字段有值，但没有读者，所以没人发现它一直错着。

**ledger 层新产出 blocker 0 条、warning 0 条。** `hopto-audit` 的 1 条 warning 是 EV3 既有的空台账提示，与 EV4 无关。唯一一处需要说明的取证边界：v0.4.17 那轮的 artifact 读取脚本只保存了汇总，没有留存逐 claim `status`，所以 CI 层只能比 verdict 与总数；claim 级一致性由本地对 13 仓全部 59 条 claim 的两版逐条对跑承担（差异 0/13）。v0.4.18 起 `verdict_v0418.json` 保存了逐 claim `status`，下一轮可以直接比。

**`frontier-watch` 自身 selftest 五次推送全部 success**：`c388403c92`（工具 v0.4.18）、`5133cf43c9`（docs/123）、`f4841f4d53`（模板）、`b9f52ce8aa`（协议索引 v0.5.37）、`1e20c59f05`（CHANGELOG）。

## 2027-01-02 — 协议索引 v0.5.37：台账自称的版本与实际门禁脱节（v0.4.18 落地 EV4）

> `tools/protocol_check.py` v0.4.17 → v0.4.18；协议索引 v0.5.36 → v0.5.37；新增 `docs/123-ledger-declared-version.md` 与 `OBS-018`。

**13 个仓都在台账顶层写着自己按哪一版判据集登记，13 个仓都写错了。** 取值分布：v0.4.2 × 11、v0.4.3 × 1（`solid-state-audit`）、v0.4.14 × 1（`leo-constellation-audit`）。同期 13 仓 workflow 全部 checkout `frontier-watch@main`，`toolkit-sha.txt` 13/13 指向同一个 toolkit commit，实际门禁是 v0.4.17。这中间隔着十余次判据变更，台账里一处痕迹都没有。

**11 个仓的 v0.4.2 不是历史事实，是模板残留。** `protocols/claims.example.json` 第 3 行写死 `"protocols_version": "v0.4.2"`，同一条 `note` 却写着「复制到目标仓后填写」。11 个仓的取值与模板逐字相同，说明这一行从未被改过。改过的两个仓恰好印证语义：`leo-constellation-audit` 写 v0.4.14，对应 v0.4.14 落地 `source_date_absent_reason` 并命中它三条 claim 那次；`solid-state-audit` 写 v0.4.3，对应扫描器重扫台账那次。两处都是「该仓最后一次改台账时工具的版本」，不是台账格式版本，也不是协议索引版本。

**这个字段没有读者。** `protocols_version` 在 `tools/protocol_check.py`（139365 B）出现 0 次、`tools/claim_scan.py`（34851 B）0 次、`docs/` 全部 43 个 md 0 次、13 仓 `README.md` 0 次。顺带把台账顶层键的消费者一次查清：只有 `claims` 与 `zero_claim_reason` 被读，`repo`／`note`／`unregistered_note`／`protocols_version` 都不读。前三个不读可以接受，它们是给人看的说明；`protocols_version` 不同——形式是 `vX.Y.Z`，位置在台账顶层，读法像在陈述事实，实际没有任何校验。一个形式与位置都像机器语义、实际无读者的字段，和一句写在文档里的断言没有区别。

**v0.4.18 只做机器能判断的三件事。**

| 情形 | 判定 |
| --- | --- |
| 不可解析为 `vX.Y.Z` | warning |
| 高于当前 `VERSION` | blocker |
| 低于当前 `VERSION` | note |
| 缺失 / 相等 | 静默 |

滞后只记 note，不进 `verdict`。这一条是刻意的：版本滞后是常态，升成告警会让 13 个仓同时变色，把真正的告警淹没掉。JSON 的 `ledger` 对象增加 `declared_version`／`tool_version`／`version_lag`，文本输出多一行 `declared version`。自检 167 → 173（EV4a–EV4f）。

**变异抓到唯一一处 verdict 翻转。** 干净合成台账（单条 `general` claim，evidence 与 `--repo` 都指向真实存在的本地文件）五变体对跑：无该字段 `pass_with_warnings`、声明 v0.4.18 不变、**声明 v9.9.9 → `fail`**、声明 `0.4.2` 仍有 1 条 ledger warning、声明 v0.4.2 不变且 `version_lag` 为真。只有「声称按未来判据集写过」是硬错。`leo` 真实台账上的 9 个变体只能证明判定分支正确，因为该台账本地基线本身是 `fail`（缺 repo 上下文时 EV1 找不到 evidence 文件），证明不了 verdict 翻转。

**13 仓回归零差异。** v0.4.17 与 v0.4.18 逐仓对跑：verdict 差异 0/13、逐 claim `status` 差异 0/13、新增 13 条 note 全部是滞后提示、新产出 blocker 与 warning 均为 0（`hopto-audit` 的 warning 是 EV3 既有空台账提示）。

**没改 13 仓的数据。** 改它要回答一个无权代答的问题：这批 claim 究竟写在哪一版判据集下？`solid-state-audit` 的 11 条横跨多次登记，`surgical-robot-audit` 的 2 条是 v0.8.2 扫描器补量级信号后才登记（见其 `note`）。统一改成当前版本是编造，统一改成某个历史版本也是编造。能做的只有两件，都做了：让门禁把这个差异显示出来（EV4），以及让模板不再散播一个假值。

## 2027-01-02 — 协议索引 v0.5.36：v0.4.17 的 13 仓 CI 实测（无代码改动）

> 协议索引 v0.5.35 → v0.5.36；`tools/protocol_check.py` 仍为 v0.4.17，本轮无代码改动。

**把 13 仓全部重跑一遍，看排除规则在真实仓库上的效果。** 13 仓 `workflow_dispatch` 全部完成，`toolkit-sha.txt` 一致指向 `95a1405416`，从 `protocol-gate-result` artifact 直读：

| 仓 | verdict | n_claims | exit | run | doc_lint |
| --- | --- | --- | --- | --- | --- |
| `surgical-robot-audit` | `pass` | 2 | 0 | 53262619838 | 0 |
| `solid-state-audit` | `pass_with_warnings` | 11 | 1 | 53262623311 | 1 |
| `semi-equip-audit` | `pass_with_warnings` | 1 | 1 | 53262666850 | 0 |
| `seam-audit` | `pass` | 3 | 0 | 53262669742 | 0 |
| `minilidar-supply-audit` | `pass` | 4 | 0 | 53262672857 | 0 |
| `medimaging-audit` | `pass_with_warnings` | 9 | 1 | 53262687181 | 0 |
| `materials-ria-audit` | `pass_with_warnings` | 6 | 1 | 53262690341 | 0 |
| `leo-constellation-audit` | `pass_with_warnings` | 4 | 1 | 53262693324 | 0 |
| `hopto-audit` | `pass_with_warnings` | 0 | 1 | 53262696641 | 0 |
| `evtol-cost-audit` | `pass` | 3 | 0 | 53262699864 | 0 |
| `eda-coverage-audit` | `pass` | 2 | 0 | 53262708907 | 0 |
| `cavegs-audit` | `pass_with_warnings` | 5 | 1 | 53262712296 | 0 |
| `ai-compute-audit` | `pass_with_warnings` | 9 | 1 | 53262715263 | 0 |

**`doc_lint` 合计 8 → 1，逐仓 verdict 与 v0.4.16 一致 13/13。** `medimaging-audit` 2 → 0、`materials-ria-audit` 2 → 0、`hopto-audit` 3 → 0，`solid-state-audit` 1 → 1。四仓 verdict 不变不是巧合：`medimaging-audit` 与 `materials-ria-audit` 的 `pass_with_warnings` 另有 claim 级告警，`hopto-audit` 另有 EV3.5 的 ledger 警告，`doc_lint` 从来不是它们判定的唯一来源。所以消掉这 7 条假警不改任何一个仓的结论，改的是维护者还会不会去看这条检查。

**保留的那 1 条是这版唯一的目的。** `solid-state-audit/PROTOCOLS.md:50`「5.4 已验证但未满足的告警不靠放宽格式消除」——把告警从 8 条压到 1 条，留下的必须是需要人动手的那条，而不是把 8 条一起归零。归零很容易做到：删掉 `已验证` 这个词就行，但那样连"不得当已验证能力引用"这种正确写法都写不出来了。

**`frontier-watch` 自身 selftest 四次推送各跑一次，全部 success**（`a4cf6c3f99`、`78f81fbb1b`、`31ab63e7b9`、`95a1405416`）。

## 2027-01-02 — protocol_check v0.4.17 ／ 协议索引 v0.5.35：措辞检查判了八次，八次全错

> `tools/protocol_check.py` v0.4.16 → v0.4.17；协议索引 v0.5.34 → v0.5.35。

**这一版不是加检查，是把一条一直在报假警的检查修回正轨。** `doc_lint` 用八词表扫「无来源的绝对化断言」。13 仓 CI 跑下来产出 8 条存量告警，全部落在同一个词 `已验证` 上。把 7 个文件从远端拉回、逐条读原文：3 条是明确禁止（`不得当已验证能力引用`／`不可当已验证能力`），2 条是引用被审计对象原文或预注册原文，2 条把来源以行内代码路径或 `file:line` 写在同一行，1 条修饰内部对象（`已验证但未满足的告警`）。**没有一条是无来源的结论宣称。判别力 0/8。**

**三条直觉修法都被实测排除。** 删掉 `已验证` 一词：该词在 `不得当已验证能力引用` 这类正确表述里不可缺，删词等于放弃对绝对化断言的全部检查。让作者改文档：`medimaging-audit/external/PREREGISTRATION.md` 是预注册原文，改它等于篡改预注册；`hopto-audit` 三处是否定句，改掉会把正确的禁止性表述改错。只排除否定词：只能消掉 3 条，剩 5 条照旧误报，维护者会整体忽略这条检查。

**v0.4.17 落地四类行内排除 + 一个文件级跳过。** ①否定语境：该词前 8 字窗口含 `不得`／`不可`／`不能`／`禁止`／`不应`／`不宜`／`勿`／`称不上`／`算不上`／`不是`；②整句引号：落在长度 ≥ 4 的引号对内视为提及；③行内代码路径：同行原文含反引号包裹的 `*.json`／`*.csv`／`*.md`／`*.py`／`*.txt`／`*.yml`；④`file:line` 引用：同行含 `<path>:<数字>`；⑤路径含 `prereg` 的文档整体不审，因为预注册是被审计对象、不是审计产出。第 3、4 类必须对**剥反引号前的原始行**匹配——`materials-ria-audit/README.md:51` 的来源就在反引号里，剥掉后来源消失，这正是它被误判的原因。自检 159 → 167 断言。

**八条走完剩一条，这条应该留。** `solid-state-audit/PROTOCOLS.md:50`「5.4 已验证但未满足的告警不靠放宽格式消除」——`已验证` 后面跟的是「但未满足的告警」，哪几条、按什么依据、为什么未满足，全靠读者补。这是真实的表述缺陷。留着它，等于证明这一版不是把告警清零，而是把 8 条噪音压成 1 条需要人改的问题。

**变异与回归。** 八个用例两版对跑：`这个方案已验证。` 与 `该方案带来显著提升。` 两版均命中（召回未受影响）；否定句、代码路径、`file:line`、整句引号、预注册文件五项两版由命中转为不命中。13 仓真实原文回放：v0.4.16 复现 **8/8**，与 CI artifact 的 `doc_lint` 明细逐条一致——这一步同时验证了回放路径可信，不是本地跑了个别的什么；v0.4.17 同批原文命中 1 条、新增 0 条。13 仓逐仓 verdict 两版一致 13/13。

**边界，不写成已验证。** 其余七个词零命中是无对象可判，不是判得准。四类排除按这 8 条的真实成因归纳，第九条若成因不同仍会误报。第 3、4 类只看来源写没写，不看指向的东西存不存在——「给了来源」不等于「来源成立」，这条进 `next_trigger`。

## 2027-01-02 — 协议索引 v0.5.34：13 仓 CI verdict 逐仓读回（无代码改动）

> 协议索引 v0.5.33 → v0.5.34；`tools/protocol_check.py` 仍为 v0.4.16，本轮无代码改动。

**先把上一版留下的"其余 5 仓"补完。** v0.5.33 发布时只能拿到 8 仓 artifact，这一轮 13 仓全部 `workflow_dispatch` 跑完并从 `protocol-gate-result` 直读：`pass` 5 仓、`pass_with_warnings` 8 仓、`fail` 0 仓，合计 claim 59 条（与台账普查一致），`toolkit-sha.txt` 全部指向 `569eed65c3`。

| 仓 | verdict | n_claims | exit | run | doc_lint |
| --- | --- | --- | --- | --- | --- |
| `surgical-robot-audit` | `pass` | 2 | 0 | 53255054184 | 0 |
| `solid-state-audit` | `pass_with_warnings` | 11 | 1 | 53255061453 | 1 |
| `semi-equip-audit` | `pass_with_warnings` | 1 | 1 | 53255107653 | 0 |
| `seam-audit` | `pass` | 3 | 0 | 53255115345 | 0 |
| `minilidar-supply-audit` | `pass` | 4 | 0 | 53255122362 | 0 |
| `medimaging-audit` | `pass_with_warnings` | 9 | 1 | 53255129556 | 2 |
| `materials-ria-audit` | `pass_with_warnings` | 6 | 1 | 53255214455 | 2 |
| `leo-constellation-audit` | `pass_with_warnings` | 4 | 1 | 53255222244 | 0 |
| `hopto-audit` | `pass_with_warnings` | 0 | 1 | 53255271707 | 3 |
| `evtol-cost-audit` | `pass` | 3 | 0 | 53255279078 | 0 |
| `eda-coverage-audit` | `pass` | 2 | 0 | 53255286116 | 0 |
| `cavegs-audit` | `pass_with_warnings` | 5 | 1 | 53255329898 | 0 |
| `ai-compute-audit` | `pass_with_warnings` | 9 | 1 | 53255336811 | 0 |

**这比 "job success" 强在哪。** `solid-state-audit` 的 11 条 claim 全部 `supported`，它的 `pass_with_warnings` 来自 `doc_lint` 1 处，不是 claim 级告警；此前只能写 "job success"，这两种情况在日志里长得一样。`hopto-audit` 的 `pass_with_warnings` 来自 EV3.5 新增的 ledger 警告——v0.4.16 之前它是静默 `pass`。

**边界，不写成已验证。** artifact 解决"读得到 verdict"，不解决"verdict 一定正确"；门禁判错时 artifact 只是把错判如实传出来。`evtol-cost-audit` 的 artifact 首次下载失败，重试后读回，属通道波动不是机制问题。

## 2027-01-02 — 协议索引 v0.5.33 ／ protocol_check v0.4.16：台账消失也是一种通过

> 协议索引 v0.5.32 → v0.5.33；`tools/protocol_check.py` v0.4.15 → v0.4.16。

**这一版补的不是统计判别力，是一条不留痕迹的绕过。** v0.4.15 读取台账只有 `if os.path.exists(args.claims)`：文件不存在或 `claims: []` 时 `claims=[]`，`n_claims=0`、`results=[]`、`verdict=pass`、退出码 0，既无 blocker 也无 warning。也就是说 `git rm protocols/claims.json` 一执行，CI 就绿，而 `n_claims`、`results`、`verdict` 三个字段全都看不出这件事发生过。此前记的 `OBS-006`、`OBS-010` 都是"删声明可退回旧形态"，退回后至少留一处字段缺失可查；这一条连痕迹都没有，台账消失本身就是"干净"。

**先普查，再决定。** 13 仓远端 `main` 逐仓拉回：claim 总数 59，缺 `claims.json` 的仓 0，`claims` 为空的仓 1（`hopto-audit`，带 73 字符 `zero_claim_reason`，写"empty by evidence, not by omission"），非空台账仍带 `zero_claim_reason` 的仓 1（`semi-equip-audit`，1 条 `kind=general` claim、理由 330 字符，开头写明"曾经为空，现为 1 条"）。

**这条普查直接否掉了一个看起来最自然的检查。** "有理由 + 非空台账 = 自相矛盾 → blocker"会否掉 `semi-equip-audit` 那条记录——它是把该字段当成带时间轴的说明在用，写的是正确的。工具对 `independence.unknown_reason` 与 `n_units` 并存之所以能直接 blocker，是因为那两个字段描述同一时点的同一对象；`zero_claim_reason` 的实际用法不是这样。

**改动。** EV3 六条：`claims` 文件不存在 → blocker；`claims` 非 list → blocker；0 条且无 `zero_claim_reason` → blocker；0 条且理由 `strip` 后 < 20 字符 → blocker；0 条且理由 ≥ 20 字符 → **warning**（保持可见，不算通过）；非空台账带理由 → note（记为历史状态，不阻断）。20 字符门槛沿用 `source_date_absent_reason` 的取值，不为这一条另立标准。JSON 新增顶层 `ledger` 字段，既有键不变。自检 151 → 159 断言。

**变异。** 用真实台账构造四种绕过，两版对跑：正常仓 `claims: []` 不给理由 `pass`→`fail`；正常仓删 `claims.json` `pass`→`fail`；零台账仓删理由 `pass`→`fail`；零台账仓理由写"无"（1 字符）`pass`→`fail`。合规零台账 `pass`→`pass_with_warnings`（本版意图之内），正常仓原样两版均 `pass`（零回归）。

**回归 12 / 13，唯一变化是它自己。** 13 仓最小镜像两版对跑，逐仓 `verdict` 与逐条 `status` 一致 12/13，差异只有 `hopto-audit` 从 `pass` 变 `pass_with_warnings`（EV3.5 让它可见）。分布 `pass 7 / pass_with_warnings 5 / fail 1` → `pass 6 / pass_with_warnings 6 / fail 1`。口径要说清：最小镜像只含被 claim 引用的 evidence 文件，`materials-ria-audit` 本地两版都 `fail`（缺 `results/` 下被引用的产物）而 CI 上是 `pass_with_warnings`，所以"一致 12/13"只用于两版对比，不等于 CI 判定。

**顺带把 CI 证据从 job 级抬到 verdict 级。** 13 仓 `protocols.yml` 改为门禁以 `--json` 把完整结果写入 `gate-out/protocol-gate.json`，落 `exit-code.txt` 与 `toolkit-sha.txt`（`git -C .frontier-watch rev-parse HEAD`），写 `$GITHUB_STEP_SUMMARY`，并以 `upload-artifact@v4`（`if: always()`）上传。门禁判定逻辑与 `exit 1 → 0` 的转换一字未动。13 仓逐字节回读全部 MATCH。v0.4.15 下已读回 8 仓真实 `verdict`：`pass` 3 仓（`surgical-robot-audit`、`evtol-cost-audit`、`eda-coverage-audit`）、`pass_with_warnings` 5 仓（`medimaging-audit`、`materials-ria-audit`、`leo-constellation-audit`、`cavegs-audit`、`hopto-audit`），`toolkit HEAD` 均为 `98cf2af47b`。

**边界，不写成已验证。** EV3 只查台账存在且有理由，不查理由真假：`hopto-audit` 的理由指向 `external/PREREGISTRATION.md`，本轮没解析该文件核对"确实无实测结果"，与 `OBS-004`、`OBS-012` 同一条边界。20 字符是沿用值，不是测出来的判别力。artifact 解决"读得到 verdict"，不解决"verdict 一定正确"。

## 2027-01-02 — 协议索引 v0.5.32：数值信号在台账侧的真实形态，单位不承载对象身份

> 协议索引 v0.5.31 → v0.5.32；`tools/protocol_check.py` 仍为 v0.4.15，**本轮无代码改动**。

**这轮量的是 `OBS-002` 从没量过的那一侧。** 那条观察说的是"数字信号只认百分比与倍数，量级与单位全漏"，但它此前的验证只在扫描器召回侧：2026-12-30 用离线语料比过保守/激进两套单位表，结论是不扩表，新增候选全落在 `ledger/claims.csv` 的输入行、零条审计结论。台账侧——已经登记进 `claims.json` 的数值，它们的 `unit` 长什么样、门禁拿它做了什么——一直没量。

**门禁几乎不读 `unit`。** 逐行读 v0.4.15，只有两个读取点：`check_quant` 第 154 行的必填字段存在性循环，和第 277 行"`delta_metric` 的记号是否出现在 `unit` 字符串里"。除此之外 `unit` 是自由文本，没有量纲一致性、量级一致性或类型枚举。百分比只活在 `deviation_pct`、`delta_pct`、`proportion.ci95` 这些显式字段上，是从字段推断的，不是从 `unit` 推断的。

**形态：21 百分比 / 2 倍数 / 27 量级单位。** 13 仓 50 条带 `value` 的 claim 里，含 `%` 的 21 条（纯 `%` 10 条、带括号限定语 11 条），含 `×`/`倍` 的 2 条，其余 27 条是量级或物理-工程单位（`satellites`、`PUE`、`TFLOPS (BF16 GEMM)`、`USD/h`、`km`、`m (p95)`、`℃ (针刺后最高温度)`、`GWh (2027 全年装机预计)`、`元/Wh (全固态下界)`、`万 (Starlink 用户数)`、`万例（累计手术量…）`、`款（QUALIFIED 车规资格）`、`项`、`分`、`CPS`，去重 23 种写法）。**这个比例和 `OBS-002` 的原始方向相反**：台账本身不偏向相对量，人工登记是有量级和单位的；漏只发生在候选召回侧。

**两条候选检查都被实测否掉。** 第一条，要求 `unit` 含 `%` 的 claim 必须有 `proportion` 复算：21 条里只有 5 条有（其中 3 条另有 `independence`），剩 16 条无任何支撑，但逐条看全是**被审计对象自述的百分比**——重启率、良率、淘汰率、ZeFF 提升、跨口径 90%/70%、60% 覆盖率。审计仓的职责是登记它们不是复算它们，加这条会一次性产出 16 条落在合法自述值上的 warn。第二条，把 `unit` 归一化（去括号限定语、小写、`percent`→`%`）后按仓库分组，找"组内 ≥2 条可引用且数值不同"：得 7 组 20 条，逐组对原文核对后**只有 1 组是真的**——`leo-constellation-audit` 的 `satellites` 38000（`wanxing-total-38k`）与 40000（`media-40k`），同一测量的不同来源口径。另外 6 组全是"同量纲不同对象"：`ai-compute-audit` 的 `%` 是 MFU 31 和吞吐提升 18.6 两个量；`PUE` 四值是不同机房与方案；`cavegs-audit` 的 `m (p95)` 是不同方法；`materials-ria-audit` 的 `%` 是 random/upper/control 三簇；`medimaging-audit` 的 `%` 是 ZeFF 提升、分类准确率、DE 三类指标；`seam-audit` 的 `%(重启率)` 是三种条件。判别力 **1/7**。

**判否的理由是量纲太粗，不是样本太少。** `%` 底下至少有良率、准确率、覆盖率、提升幅度、淘汰率、重启率六种不同的量，"同一个 `unit`"离"同一个测量"差了一整个对象身份字段。这和 `docs/119` 的结论同型：数值字面出现不等于证据位置正确，量纲字面一致也不等于对象一致。所以不落地任何单位一致性检查、不扩单位表，记进 `OBS-002.unit_signal_on_ledger`，`status` 保持 `recorded`。

**普查顺带抓到一个文档与数据不符。** `leo-constellation-audit/docs/RESULTS.md:31` 写着"目标数（远景）与在轨数口径不同，禁止混比——台账已用 `metric` 字段隔离"。实测该仓 4 条 claim 没有 `metric`，13 仓 59 条 claim 里 `metric` 出现 **0 次**，`metric_name`/`measure`/`caliber`/`scope`/`dimension` 都是 0 次（`quote_scope` 37 次）。隔离靠的是各自独立的 claim id 和 note 里的口径叙述，是人工阅读约定，没有字段也没有检查承载。而 7 组里唯一那组真并存恰好就在这一仓——缺的正是它。处置：**改文档不改数据**，把那句改成与台账一致的表述；不补 `metric` 空字段，补了没有读者，就是 `OBS-013` 里批评过的死字段。登记 `OBS-015`，`status=recorded`。

**边界，不写成已验证。** `real/` 只是远端 `main` 的 `claims.json` 快照，不含未被 claim 引用的 `ledger` 行；"真并存 / 假阳性"的判定是人工逐组读原文得出的，不是机器判定，不能自动推广到未来新增分组——`OBS-015.next_trigger` 设的就是这个缺口。本轮零 claim 改动、零代码改动，`protocol_check.py` 自检仍为 151 assertions。

## 2027-01-02 — 协议索引 v0.5.31：证据内容普查，零矛盾，不落地

> 协议索引 v0.5.30 → v0.5.31；`tools/protocol_check.py` 仍为 v0.4.15，**本轮无代码改动**。

**这轮只做一件事：把 `OBS-013.next_trigger` 的条件量出来，不猜。** 条件是"文件存在但内容数值不符"。办法是把 13 仓 59 条 claim 引用的 evidence 去重后的 19 个文件按远端原文全部拉回，对 50 条有 `value` 的 claim 做多格式定位：小数位 0–4、千分位、`%g`、科学计数，外加中文数量级归一化（`3.8 万` ↔ `38000`）。

**结果：50 / 50 可定位，真实矛盾 0 条。** 首版只用阿拉伯数字匹配时落空 3 条，全部是 `leo-constellation-audit` 的 `wanxing-total-38k` / `media-40k` / `media-53k`——文件里写"3.8 万颗""4 万+""5.3 万"。加中文数量级归一化后全部命中。这三条恰好是 v0.4.14 补 `source_date_absent_reason` 的三条。

**但按"数值出现"判定不成立。** 按判别力分层：strong（小数位 ≥2 或位数 ≥3）28 条、medium 6 条、weak（个位整数）16 条。weak 那 16 条逐条对原文：正确对位 10、**位置错位 5**、无字面支撑 1。位置错位指同一个数字在文件里出现多次，首次匹配落到别的行——`united-90pct-crosscaliber` 落到 J1b 阈值行的「≥ 90%」；`seam-with-claim-restart-0` 落到版本号「v0.2.0」；`gbt43568-full-solid-threshold` 落到同表的「差 3-5 倍」；`guoxuan-yield-90-selfdisclosed` 与 `catl-yield-target-90-q4` 都落到比亚迪行而不是各自的行。这 5 条的 claim 本身有支撑，错的是机器给出的位置。一条错误的"证据位置"比没有证据更糟——它看起来像证据。无字面支撑的 1 条是 `yiwei-no-gb-indicator-disclosure`：`value=0` 表达的是"未找到公开披露"，文件里没有任何字面 0。

**所以不落地成检查，记 `OBS-014`，状态 `recorded`。** 三条理由：数值出现不等于内容支持（weak 层 31% 位置错位）；数量型 0 在原文里往往写成"未找到/未披露"，无法数值检索；`kind=general` 的 9 条没有 `value`，内容级校验对它们无从谈起。按"能写成 schema 或 CI 检查的才进协议库"，这轮不新增任何检查，索引只增加一条观察项。

**将来要落地，判据得先立住。** `OBS-014.next_trigger` 写死三条锚定：实体名（如「宁德时代」「国轩」）必须与该数值同行、`unit` 的关键符号（`%`、`℃`、`款`、`项`）同行、数值在满足前两条的行内按容差匹配；数量型 0 走"未披露"声明通道，不参与数值检索；并须给出仓 / claim id / 文件行号 / 两个数值与各自量纲。

**边界，不写成已验证。** 50/50 可定位只说明登记的数字能在文件里找到字面来源，不说明这个数字是从这份证据推出来的，也不说明文件自身可信。5 条位置错位已在 `docs/119` 逐条列出，本轮未改动任何 claim。普查脚本只读，产物在 `temp/`，不入库。

## 2027-01-02 — 协议索引 v0.5.30：13 仓 CI 证据补进台账（无代码改动）

> 协议索引 v0.5.29 → v0.5.30；`tools/protocol_check.py` 仍为 v0.4.15，本轮无代码改动。

**v0.5.29 发布时只拿到 2 仓 job 级证据，剩下 11 仓缺。这一轮补上了。** 逐仓 `workflow_dispatch` 触发 `protocols.yml`，13 仓全部 `completed success`，job 级 `protocol-gate` 全部 success，`Run protocol gate` 步全部 success。`frontier-watch` 自身 selftest run `53160325291` @ `e3d8eb9528`，job `164619197026` 11 步全 success，含 `protocol_check.py self-test`（151 assertions）。

**这比 tree 列表核验更强，不只是"再确认一次"。** 上一轮的核验是拿 `git/trees/main?recursive=1` 的路径集合做字符串比对；CI 里 `--repo .` 指向的是真 checkout 出来的工作树，`os.path.exists` 在真实文件系统上逐条跑。两个证据说的是两件事：tree 核验证明路径登记正确，CI 绿证明门禁在真实仓里能跑通且不误拦。13 仓全绿还顺带说明 `evidence_extra`（只在 `materials-ria-audit` 有一条）在真实仓里可用。

**上轮遗留的 dispatch 失败已消除。** `evtol-cost-audit` 的 `workflow_dispatch` 在 v0.4.14 那次因通道超时未触发，本轮 run `53244627986` / job `164887627736` success，第一次拿到它的 CI 证据。

**证据强度照旧划线。** job 日志多次 403，证据只到 run / job / step 级，不写成"读出了 verdict 行"。CI 里 `exit 1` 被 workflow 转成 `exit 0` 并打 `::warning::`，所以 CI 绿只保证不是 `exit 2`，区分不了 `pass` 与 `pass_with_warnings`——要逐仓 verdict 只能看本地回归，那份在 v0.5.29 条目里。

## 2027-01-01 — 协议索引 v0.5.29 ／ protocol_check v0.4.15：证据文件在不在，从人工纪律变成机器拦截

> 协议索引 v0.5.28 → v0.5.29；`tools/protocol_check.py` v0.4.14 → v0.4.15。

**这一版的来源是一次字段审计，不是一次失败。** 把 59 条 claim 出现的 32 个顶层字段逐个对照门禁代码，发现三个字段"写进台账、没人读"：`note`（23 条，自由说明，不校验合理）、`evidence_extra`（1 条，v0.4.13 自己加的，加进去后没有任何检查读过它）、`claim_status`（1 条，四态纪律写在协议索引里，代码里没有枚举）。

**更要紧的是 `evidence` 本身。** grep 全部门禁代码，existence 类检查只有两处：`independence.empirical.source` 不存在警告、`rows_path` 不存在警告。`evidence` 只被当成"必须是非空字符串"。也就是说 `evidence: "docs/不存在.md"` 能走过每一道检查，而堆在它上面的比例复算、区间复算、簇稳健标准误全部照常通过。算术正确与证据可证是两件事；缺了存在性这一环，前者支撑不了后者。v0.5.25 那次窄口普查量到"evidence 路径不存在 0/57"，说明这条一直靠人守着，不是门禁守的。

**改动。** EV1：`evidence` 与 `evidence_extra`（字符串或字符串数组）必须指向仓内存在的文件，或 `http(s)://` URL；空字符串与纯空白 → blocker，路径不存在 → blocker，URL → 放行不核验。EV2：`claim_status` 声明时必须落在 `accepted / provisional / unaccepted / revoked` 内，否则 blocker；比较时 `strip().lower()`，`ACCEPTED` 视为 `accepted`，不做大小写惩罚，但 `mostly` 这类第五态一律拦下——"基本成立"不是状态。自检 142 → 151 assertions。

**先核验，再发布。** 上线前把 13 仓 59 条 claim 的 60 个证据目标（59 条 `evidence` + 1 条 `evidence_extra`）逐个对远端 `main` 文件树核验：缺失 0、大小写不符 0、文件树截断 0。这一步不能省——如果某个仓的路径大小写或相对路径有问题，那个仓的 CI 会直接红。

**回归第一次全红，红在语料不在代码。** 首轮 13 仓回归：12 仓 `fail`，全部报 `evidence is not in the repository`；`hopto-audit` 是 `pass_with_warnings`（0 条 claim）。实测确认根因是 `corpus/medimaging-audit/docs/RESULTS.md` 不存在——`corpus/` 是给 `claim_scan` 准备的离线语料，只存扫描需要的文件，不是完整仓镜像。旧检查不查存在性，这个缺口从未暴露；加上存在性检查后，不完整的夹具立刻全网打红。处置：按远端补齐 14 个被 `evidence` 引用的文件，并把回归输入从 `snap_v0527` 快照换成远端 `main` 的实际台账，此后回归等价于"真实台账 × 真实文件树"。`corpus/` 仍不是整仓镜像，这条写进 `OBS-013.open_edge`。

**回归。** 13 仓 verdict 与 v0.4.14 逐仓一致：`pass` 6、`pass_with_warnings` 7、`fail` 0，改动只新增 note，无 verdict 变化。真实台账零新增拦截——说明这 60 个目标此前靠人守，新版的价值是把人工纪律转成机器拦截，不是抓到了新问题。

**变异，同一输入两版对跑。** P1 `evidence` → `docs/NOT_THERE.md`：v0.4.14 `pass_with_warnings` → v0.4.15 `fail`。P2 `evidence_extra` → 不存在：`pass_with_warnings` → `fail`。P3 `claim_status` → `mostly`：`pass_with_warnings` → `fail`。P5 `evidence` → 三个空格：`pass_with_warnings` → `fail`。这四条是新版真实生效的证据。P4 `evidence` → `https://…`：两版均 `pass_with_warnings`（URL 放行，符合设计）。P6 删掉 `evidence`：两版均 `fail`，旧检查 `missing: evidence` 已拦，**不记作新版效果**。P7 `ACCEPTED`、P8 `./docs/RESULTS.md`、P9 `revoked`：两版均 `pass_with_warnings`。

**边界，不写成已解决。** 存在性只证明文件在仓里，不证明内容支持该 claim——文件在、内容与该 claim 无关，门禁看不出来，这与 `OBS-004`（自述字段只做一致性检查、不做真实性核验）同边界。URL 目标只放行不核验，是明确选择不是遗漏。回归夹具仍需人工把关。记 `OBS-013`，`next_trigger` 写死要求给出"文件存在但内容数值不一致"的仓 / claim id / 文件行号与两个数值。

## 2027-01-01 — 协议索引 v0.5.28 ／ protocol_check v0.4.14：缺日期可以，但要写在 claim 上

> 协议索引 v0.5.27 → v0.5.28；`tools/protocol_check.py` v0.4.13 → v0.4.14。

**这轮没有发明新指标，只关掉一条一直开着的无声明通道。** 顺带说明一句：`OBS-011` 的触发条件（`ci95` 下界与阈值显式比较且两口径跨阈值）本轮仍未命中，所以 v0.4.13 的 `ci95` 现状不动。

**原先只是一句 warning。** v0.4.13 的 `check_quant` 对缺 `source_date` 的处理是无条件的 `warns.append("source_date missing: a figure without a date cannot age")`。13 仓实测命中 3 条，全在 `leo-constellation-audit`（`wanxing-total-38k`、`media-40k`、`media-53k`），其中两条 `can_be_quoted=true`。warning 混在二十多条同类告警里，读不出任何东西。

**仓里其实已经写过了，写在了没人读的地方。** 该仓 `protocols/claims.json` 的 `unregistered_note` 原文写着「既有三条 claim 均未写 `source_date`……建议作者补来源时点，此处不代为编造日期」。判断是对的，但它挂在仓级、不在 claim 上。只读单条 claim 的消费者——别的仓的引用脚本、CI 摘要行、外部读者——都看不到它。于是「证据确实没有日期」这个合法状态，和「作者漏写」在数据上长得一模一样。`unknown_reason`、`zero_claim_reason`、`n_units_note` 当初都是为同一件事加的，这次补的是最后一条还没通道的字段。

**改动。** 新增 `source_date_absent_reason`（≥20 字符）：无日期且无理由 → blocker；无日期且理由够长 → note；理由够长但 `can_be_quoted=true` → note + **warn**；理由非空但太短 → blocker；日期与理由并存 → warn（自相矛盾，门禁不猜哪个是真的）；`kind=general` 不受约束。`can_be_quoted` 只 warn 不自动降级——改结论不是门禁该做的事。

**三条真实命中，没有一个日期是编的。** 理由全部来自证据本身：`RESULTS.md` 顶部那行「日期：2026-12-22 · 判据冻结于代码，跑分即结论」是**复核日期**，不是这三个数字的来源时点。把复核日期填进 `source_date` 会让一条媒体口径数字看起来像 2026-12-22 的事实，比留空更有害。所以留空、写明为什么空。

**变异测试（在真实仓 claims 上做）**：P1 删 `media-53k` 的理由 → blocker；P2 `media-40k` 理由缩到「没日期」→ blocker；P3 同时给 `source_date` 与理由 → `pass_with_warnings`（warn 而非 block）；P4 两条 `can_be_quoted` 改 false → `pass`；P5 在干净的 `evtol-cost-audit` 加一条无日期 claim → blocker（不是 leo 特例）；P6 在 `cavegs-audit` 加一条无日期 `kind=general` → `pass_with_warnings`（不误伤描述性条目）。

**回归。** 13 仓：12 仓 verdict 与 v0.4.13 逐仓一致（`pass` 5、`pass_with_warnings` 7）。`leo-constellation-audit` 补齐理由前是 `fail`，补齐后 `pass_with_warnings`，warning 由 3 条「缺日期」变成 2 条「可引用但无时点」。自检 136 → 142 assertions（S10 改写，新增 S121–S126）。

**边界，不写成已解决。** 门禁只查理由写了没有、写了多长，不查理由对不对——写一句 20 个字的空话也能过，这与 `OBS-004`（自述字段只做一致性检查、不做真实性核验）同一边界。`wanxing-total-38k` 与 `media-40k` 仍 `can_be_quoted=true` 且无日期：可引用却说不清何时成立，只 warn，不降级。`kind=general` 保持原 warning。记 `OBS-012`，`next_trigger` 写死要求给出「证据里明明有日期、claim 却登记为缺失」的仓/claim id/行号，届时再让理由与证据文本交叉校验。

## 2027-01-01 — 协议索引 v0.5.27：`ci95` 的口径被算术抓出来

> 协议索引 v0.5.26 → v0.5.27；`tools/protocol_check.py` 仍为 v0.4.13（本轮无代码改动）。

**一条新 claim 先被拦下，才发现字段名一直在说另一件事。** 给 `medimaging-audit` 补登记第四条判据 J2（EIG 负对照 UNRESOLVED 20/20）时，`proportion.ci95` 按双侧 95% 精确区间填 `[83.16,100]`（k=n=20），门禁直接回 blocker：重算是 `[86.089,100]`。读代码：`cp_lower(n, alpha=0.05)` 的 docstring 原文是 "Clopper-Pearson one-sided lower bound when all n trials succeeded"，返回 `alpha**(1/n)`。也就是说 `ci95` 一直是单侧 95% 下界，数值上等于双侧 90% 区间下界；双侧 95% 精确下界是 `0.025**(1/n)`。

**为什么以前没暴露。** `medimaging-audit/cm1-j1b-class-acc`（60/60）单侧 95.1297%、双侧 94.0371%，差 1.0927pp，判据 ≥90%，两种口径都过，note 里本就写了「95% 单侧下界」。n 掉到 20，差涨到 2.9325pp；阈值若落在 83.1567%–86.0892% 之间，口径选择就能翻转判定。方向上说清楚：单侧 95% 下界更宽松，是偏激进，不是偏保守。

**本轮不改字段。** 58 条 claim 里没有一条用 `ci95` 下界与阈值做显式比较，按「先量真实形态再写检查」等真实实例再拆 `ci95_low_onesided` / `ci95_low_twosided` + `ci_sided`。登记为 `OBS-011`，`next_trigger` 写死了触发条件必须给出仓、claim id、阈值与两种口径数值。

**覆盖扩充一条。** `medimaging-audit` claims 8 → 9：`cm1-j2-eig-negative-control`，`quant_claim`，value=100%，proportion 20/20，`ci95=[86.09,100]`（单侧口径），`quote_scope` 限定「负对照成立，指指标没把不可分误报成可分，不指 EIG 分辨率高」。J1 / J1b / J2 / J3 四条判据至此全部登记完毕。

**仍不登记的那条。** `docs/RESULTS.md` §3 的「11 条主张 E0=3 / E1=1 / E2=7」写不成 schema：`distribution` 要求每级给 `ids` 字符串清单（D1 count==len(ids)、D3 合计==分母），原文只给等级计数、未给 11 条 id，硬填会把 D1/D3 变成假满足。按纪律不登记，也不为它单独编一条只带数字的 `general`。

**回归。** `medimaging-audit` 8 → 9 条：新增 1 条 SUPPORTED；原 8 条 verdict 逐条不变（`cm1-j1b-exceeds-threshold` 的 SR5 常驻 warning 未消、`cm1-j4-power-gap` 与 `medimaging-crosscaliber-violations-2` 的 general 描述性 warning 未变）；仓级 verdict 仍 `pass_with_warnings`，无新 blocker。

**CI 证据补一条，并纠正上一次的口径。** `materials-ria-audit` 的 `protocols` workflow 是 checkout `frontier-watch` main 后跑门禁。它上一次 push 的 run 创建于 09:04:51Z，而 `protocol_check.py` v0.4.13 的提交是 09:05:37Z——那次的 success 用的是 v0.4.12，不能当 v0.4.13 的证据。补一次 `workflow_dispatch`：run `53117312637` @ 09:08:54Z **completed success**，job `164484420136` success，此时 main 已是 v0.4.13，`empirical` 与仓内 `source` 逐篇计数读取在真实 CI 上通过，job 级证据成立。job 日志仍未读到（`objects.githubusercontent.com` 连接超时，历史多次 403），不写成「读出了 verdict 行」。

## 2027-01-01 — 协议索引 v0.5.26 ／ protocol_check v0.4.13：逐簇计数落盘，`OBS-006` 触发落地

> 协议索引 v0.5.25 → v0.5.26；`tools/protocol_check.py` v0.4.12 → v0.4.13。

**先核对 `next_trigger`：这次命中了。** v0.5.25 条目收尾时写「下一轮真正可做的只有三件，且都等外部条件」，排第一的是 `OBS-006` 等某仓落盘逐簇计数表。核对 `materials-ria-audit/results/`：`launder_random.json`（37 篇）、`launder_pilot.json`（20 篇）、`launder_calib.json`（6 篇）三个文件的 `rows` 一直带逐篇 `sampled`/`disclosed`。条件满足，不必再等。

**rho 不再是假设。** 此前 SR13 与 IC5 只能给临界值。有 rows 之后同一个量可以直接量：`Var_cl=g/(g-1)·Σ(k_i-p̂n_i)²/n²`，`deff=(se_cl/se_srs)²`，`rho_obs=(deff-1)/(m̄-1)`。三组实测：随机样本 37 簇 487 条 7 披露 → deff 1.8448、rho 0.0695；对照集 20 簇 1455 条 81 披露 → deff 18.3622、rho 0.2420；全文定标 6 簇 783 条 52 披露 → deff 1.6628、rho 0.0051（簇数低于下限，只作指示）。

**翻了一条结论。** `laundering-random-vs-control-gap` 原按 i.i.d. 登记 z=3.7926、p=1.49e-4。两侧各自入方差：`se_diff=0.026779`、`z=-1.5421`、`p=0.1230`，不显著。原文第 22 行「随机样本更高（98.6% > 94.4%），故对照集**低估**全领域程度」据此登记为 `laundering-control-underestimates-refuted`（`unaccepted`、不可引用）。这是本轮唯一被推翻的结论，也是它值得记下来的原因：算术全对，错在方差口径。两侧洗白率本身、上界 6.6%（过近似）、非披露 ≥93% 都不受影响。

**六条新判据。** IC6 声明的 `n_units`/`n_obs`/`k_total` 必须等于 rows 合计（配对 claim 用 `compare.self_*` 对齐本侧，不是合并值）；IC7 `se_cluster`/`deff`/`rho_obs` 必须等于重算值，缺字段也拦——重算才是声明 rows 的意义；IC8 簇数 <10 时 rho 只作指示；IC9 rho 越出 [0,1) 如实报出；IC10 `icc_assumed` 低于实测 rho 即 warn，那份敏感性是乐观的；IC11 两口径结论不同时 `compare.caliber` 必填、选 `iid` 还要 `caliber_reason`。

**IC11 是这一版的核心。** 两个口径都算对，错的是事后挑一个支持句子的。门禁不替人选择，只要求把选择写下来。

**顺手修掉一处结构性缺口。** `independence` 此前只在 `stat_test` 上被读取，`quant_claim` 上写了不校验——单侧比例（`laundering-random-98.6`、`laundering-control-94.4`）正是这种形态。不补这一处，`empirical` 就是个没人验证的字段，与 `OBS-006` 描述的失效同型。

**变异测试（真实数据）**：P1 `se_cluster` 小 11% → blocker；P2 删 `caliber` → blocker（两口径仍冲突）；P3 `k_total` 81→80 → blocker；P5 `source` 指向不含 rows 的文件 → blocker；P6 `icc_assumed=0.05` 低于实测 → warn；**P4 删掉 `empirical` 退回旧形态 → pass_with_warnings**。

**边界**：P4 说明规则仍只在声明后生效，删声明即回绿，记 `OBS-010`；合并 57 篇的 `rho_pooled=0.4729` 把组间差吸收进簇内相关，不能用于组间比较；6 簇组只作指示；Wald 在小 p 下不稳；抽样上限 `PER_CITE=60/80`，非全量普查；**未做 cluster bootstrap 对照**，不写成已验证。

自检 121 → 136 assertions；13 仓 57 条 claim 与 v0.4.12 逐条零差异。新增 `docs/115-empirical-independence.md`、`OBS-010`；`OBS-006` 状态改为 `landed` 并附 `empirical_resolved`；`materials-ria-audit` 同步新增 `results/CLUSTER_ROBUST.md`。

## 2026-12-30 — 协议索引 v0.5.25：七条候选窄口全部零命中，本轮不发布新检查

> 协议索引 v0.5.24 → v0.5.25。`tools/protocol_check.py` **保持 v0.4.12**，`ci.version` 保持 v0.4.12 —— 这一篇记录的是「为什么没有 v0.4.13」。

**先核对触发条件，八条全未命中。** `OBS-001`～`OBS-008` 的 `next_trigger` 逐条看，全部是条件式，全部没被满足。此时不能凭感觉开工，得先在真实台账里找有命中的形态。

**七条候选，逐条量，全部零命中：** 百分比单位超过 100（0/57）、未来日期（0/57）、同仓重复 id（0/57）、evidence 路径不存在（0/57）、精度声明 `month` 但日期写到日（0/10）、`kind=general` 带可引用数字（0/6）、`can_be_quoted=true` 无 `quote_scope`（0/49）。另有两条看着像缺口、实测合法：`unit` 内含数字的 14 条全是 `BF16`/`@64`/`p95` 这类正常写法；`can_be_quoted=false` 却带 `quote_scope` 的 3 条是在说明「为何不可引用」。

**为什么不写。** 这七条都属于廉价守卫：写起来简单、永远绿、看起来门禁很完备，代价是每次改工具都要背自检、回归、文档和一次发布。自检里构造的用例只能证明分支能跑，证不了它在真实台账上有意义。C4（evidence 路径存在性）尤其要克制——57 条全部可解析，说明工作流已保证；做成 blocker 后，将来某仓把 evidence 写成外部 URL 就会被误伤。

**覆盖缺口 106 候选 vs 57 claim，但不是欠账。** 逐仓 `claim_scan.py` 对离线语料：候选是「句子里有数字」，一条 claim 常覆盖多个候选；相当比例是输入量（预算、并发数、浓度档）而非结论量；`hopto-audit` 的 0 条是**有理由的 0**——`zero_claim_reason` 写 `empty by evidence, not by omission`，唯一候选是预注册判据「250 g 挂载 100 跳成功率 ≥80%」，无实测结果，登记判据等于把「打算测什么」写成「测到了什么」。反方向的证据也在：`solid-state-audit` 候选 8 少于 claim 11，说明扫描器只认句内信号、会漏表内数字，候选数不能当覆盖率分母。

新增 `docs/114-narrow-check-census.md`；新增 `OBS-009`，把七条判据与命中数一起记下来，下次不必重测，任一条出现真实反例时按对应判据单点启用。

**下一轮真正可做的只有三件，且都等外部条件**：`OBS-006` 等逐簇计数表落盘才能做真正的簇稳健复算；`OBS-007` 等某仓把「未发现差异/不劣于」写成 claim 并给 `equivalence_margin`；`OBS-003` 等真实台账出现「同一 metric、from/to 之一相同」的成对声明（当前两条 pair 的 from 是 1.50 与 1.45，是两次不同改造）。在这三件事任一命中之前继续加检查，就是给门禁叠无用的绿。

## 2026-12-30 — 协议索引 v0.5.24 ／ protocol_check v0.4.12：`OBS-003` 触发条件复核（补漏登的幅度）

> 协议索引 v0.5.23 → v0.5.24；`tools/protocol_check.py` v0.4.11 → v0.4.12。

**先去核对 `next_trigger` 有没有被满足。** `OBS-003` 自己的条件是：同一 evidence 内同一 metric 出现成对 range/pair，或 `quant_claim` 有 arm 角色字段且真实出现两例以上。13 仓 57 条 claim 里 49 条 `quant_claim` 落在 **17 个 evidence 组**、其中 **12 组有多条**。逐组看：solid-state 单文件 11 条是 11 个不同指标；medimaging 5 条 5 个指标；leo 4 条 4 个口径。`form` 的真实分布是 `pair` **2 条**、`range` **1 条**，全在 ai-compute 一个文件里。

**那 2 条 pair 也不是同一比较的两臂：** `immersion-vs-air` 是 1.50→1.27（单相浸没），`tianyi` 是 1.45→1.18（天翼改造）。两条都是独立的「改造前→改造后」，数值接近只因 PUE 本身取值范围窄。**第一个条件未命中。**

**第二个条件反过来依赖先有字段。** 先加 `arm` 字段再等实例，是「写了规则但未经验证」。按 `docs/109`（等价性零命中记 `OBS-007`）与 `docs/112`（proportion 反解 z 无落点）的同一纪律，**这一轮不实现 `arm` 角色字段**。

**但翻既有检查时找到一处真实窄口。** `form=pair` 的检查原本不对称：`delta_pct` 与 `delta_formula` 写了一个不写另一个 → blocker；两个都不写 → 只 note。而 note 不进 `verdict`。`OBS-003` 的 `consequence` 恰好点着这条：「N-16-11 只取单端会丢掉 15.3% 的改善幅度」。

同文件中恰好有对照：`immersion-vs-air-pue-15.3` **写了** 15.3%，`tianyi-pue-145-to-118` **没写**。同一份台账、同一个量、同一种结构，一条写一条漏——不是原文没给，是漏登。所以 note 升为 warn：

```
form=pair 1.45->1.18 declares both ends but no delta_pct: the change is 18.6207% from-to, or
-18.6207% the other way. Leaving it out is what lets a reader quote one side only (OBS-003)
```

**两个方向都列，不猜方向。** `(from-to)/from` 与 `(to-from)/from` 只差符号，台账没声明 `delta_formula`，这与既有 blocker「a signed delta without its formula is ambiguous」是同一条理由。`from=0` 时相对变化无定义，只报「幅度整条不写」不报数值，`S118` 盯住除零。

**那个 18.62% 不能补进台账。** 警告出来后本想「照算出来的值补 `delta_pct` 让它回绿」，去读原文：

```
N-16-13 ... PUE 1.45→1.18、训练吞吐 +18.6% ...
```

**18.6% 属于训练吞吐，PUE 只给了两端。** 而 PUE 降幅算出来是 18.6207%——和吞吐几乎相同，**纯属巧合**。若按「反正对得上」补 `delta_pct=18.6`，算术校验会通过，一个不属于 PUE 的数字就被「复算确认」了。这正是既有 blocker 里那句话预言的场景。所以不补，warn 留着；文案里加了限定「算出来的不是原文结论、同形数值可能属于另一个量」，`S120` 盯这句话。顺带记 `OBS-008`：**同一行两个量巧合重合**——一个给两端不给幅度、一个给幅度不给两端。`delta_metric` 只在已声明 delta 时被检查，未声明时判断留给人，与 `OBS-004` 同一条边界。

**影响面。** 13 仓 57 条 claim，v0.4.11 与 v0.4.12 逐条比对：**恰好 1 条变化**（`tianyi-pue-145-to-118`，`supported` → `supported_with_warnings`），其余 56 条零差异，两份整卷 `verdict` 均 `pass_with_warnings`（ai-compute 本就有其他 warning）。自检 117 → **121 条断言，121 ok / 0 failed**（S117–S120）。

新增 `docs/113-obs003-trigger-recheck.md`；`OBS-003` 追加 `trigger_recheck_2026_12_30`，`next_trigger` 收紧为可判别口径（`unit` 同一 quantity 且 `from`/`to` 之一相同），并新增 `OBS-008`。**不写成「已解决」**：只补了「幅度漏登」这一半，`arm` 角色与 `unregistered_note` 的「理由都对」仍不可查（与 `OBS-004` 同一条边界）。变异测试仍未做成。

## 2026-12-30 — 协议索引 v0.5.23 ／ protocol_check v0.4.11：区间不重叠判据的临界 ρ*（IC5）

> 协议索引 v0.5.22 → v0.5.23；`tools/protocol_check.py` v0.4.10 → v0.4.11。

**上一轮留的待办先量了一遍。**「`proportion` 没有 p 值，IC2 反解不了 z」——13 仓 57 条 claim 的实际形态是 `quant_claim` 49 条、`general` 6 条、`stat_test` 2 条；49 条 `quant_claim` 里带 `proportion` 的只有 **4 条**，带 `form` 的 3 条，`lower/upper` 1 条。判据（「低于 6.6%」「≥ 90%」）全在 `derivation` 的中文散文里，不是字段。要算 ρ* 得先有「多大 ρ 时结论翻转」，这 4 条里一条也给不出。

**但没有外部阈值也能算，只要换判据。** 审计仓最常见的「显著」写法不是 p 值，是**两组区间不重叠**。它自己就是判据，不需要额外数字。簇内相关变大时两个区间都变宽，到某个 ρ 会碰在一起——那一刻「不重叠」这个理由失效了：

```
reach(ρ) = h₁·√(1+(m̄₁−1)ρ) + h₂·√(1+(m̄₂−1)ρ)
ρ* = 最小的 ρ 使 reach(ρ) ≥ |c₁ − c₂|      （单调，二分 80 次）
```

**结果比检验脆近一倍。** materials 的随机 7/487（CI 0.7–2.9%，中点 1.80）对对照 81/1455（CI 4.5–6.9%，中点 5.70）：**ρ\*=0.0475**；而同一批数据的 z 检验临界 ρ 是 **0.0830**（`docs/111`）。原因在两侧 m̄ 差得太远——对照集一篇挂 72.75 条引用、本侧 13.16，膨胀主要由对侧推动。可抄的机制：**区间重叠判据对「簇数少、簇内观测多」的那一侧特别敏感**，而 37 篇 vs 20 篇这类不平衡结构在台账里很常见。

**中点取区间中点，不能取 `value`。** `laundering-control-94.4` 的 `maps_to_value` 是 `complement`：`value` 是 94.4（未披露率），区间 4.5–6.9 说的是披露率 5.6%。混用会把这一侧摆到 94.4 的位置，两个区间「不重叠」到天上去。这一条写进函数注释，因为它是语义坑不是编程坑。

**两侧各要自己的 m̄。** 检验用的合并计数（57 篇 / 1942 条，IC2 用）与区间用的分组计数（37/487、20/1455）不是同一个数。`compare` 里给 `self_units/self_obs`、`other_units/other_obs`，顶层不写计数时从 `self_*` 继承并留 note 说明来源，免得一条 claim 为两套口径写两遍。被引用的 claim 必须在同一个 claims.json——配对敏感性不接受「另一半在别的仓」。

**探针。** P2 引用不存在的 claim → blocker；P3 本侧改成一引用一篇（m̄=1）→ ρ* 升到 0.0619，仍 warn（只有对侧膨胀）；P4 `icc_low` 改 0.01 → 同一 ρ* 变 note，说明阈值可覆盖；**P5 删掉 `compare` → 回 `supported`**。P5 与 `docs/111` 的 P7 同源：声明式规则不消灭「沉默优于老实声明」，只是把「不重叠算不算显著」从口头判断变成一个可比数字。

**影响面。** 13 仓 57 条 claim，v0.4.10 与 v0.4.11 逐条比对 status、blocker 列表、warning 文本：除 `laundering-random-98.6`（本次新加 `compare`）由 `supported` 变 `supported_with_warnings` 外，**其余 56 条零差异**，两份整卷 `verdict` 均未变。自检 105 → **117 条断言，117 ok / 0 failed**（S105–S116）。

新增 `docs/112-paired-interval-crossing.md`；`OBS-006` 追加 `paired_interval_resolved`。**不声称这是簇稳健区间**：比例分母含大量零事件、两侧共用一个 ρ、中点只用于对齐数轴不用于点估计复算，都写在文档第 6 节。变异测试仍未做成。

## 2026-12-30 — 协议索引 v0.5.22 ／ protocol_check v0.4.10：独立性敏感性（SR13）

> 协议索引 v0.5.21 → v0.5.22；`tools/protocol_check.py` v0.4.9 → v0.4.10。

**`OBS-006` 的处置换了个问法。** 这个观察记的是「SR5 只在 claim 声明 `clusters`/`cluster_key` 后才检查，不声明就静默通过」，而真实材料恰好声明不了：`materials-ria-audit` 只有「37 篇 / 487 条」「20 篇 / 1455 条」两个总数，没有逐论文的引用数与披露数，簇稳健标准误算不出来。要求 `cluster_robust` 等于逼作者编数；词表启发式（同时出现「N 篇」和「M 条」就 warn）会误伤「统计 487 条新闻」。**所以不问「你的标准误对不对」，改问「你的结论在什么条件下成立」**——这个问题只需要观测总数与簇数，台账都有。

**闭式只有一步。** `deff(ρ) = 1 + (m̄−1)ρ`，`m̄ = n/g`；临界点 `deff* = (z/z_α)²`，`ρ* = (deff*−1)/(m̄−1)`。ρ* 能直接写进台账：**簇内相关超过这个数，结论就不再显著**。一阶展开只保留 ρ 一次项，忽略群规模变动的高阶项，所以它给的是量级判断、不是精确区间，字段说明里已写明，不夸大。

**真实数据上它给出的是一个具体数字。** `laundering-random-vs-control-gap` 补 `independence = {unit: 论文, n_units: 57, n_obs: 1942}`：`m̄=34.07`、`z=3.7926`、`deff*=3.7444` → **`ρ*=0.0830`**；代回自洽（`deff(0.0830)=3.7444`、`z_adj=1.9600`、`p_adj=0.0500`）。换算成可引用的说法：**簇内相关到 10%，这条 4.13 个百分点的差异就从 p=1.49e-4 变成 p=0.0676 不显著了**，而 10% 正是文献说的「已经值得处理」的下限。门禁由 `pass` 变 `pass_with_warnings`。

**阈值必须带出处，所以 0.10 是可覆盖的。** `ICC_LOW=0.10` 来自知乎《整群抽样忽略设计效应，为什么400个样本只顶得上23个？》摘要的「ICC 大于 0.1 就已经值得处理了」，`ICC_HIGH=0.70` 来自同文的「整群抽样 ICC 0.3–0.7 常规」；缺 `icc_reference` 时警告文案会标 `no icc_reference given`。另一篇提「单聚类标准误经验上至少 42 个簇」——**不设簇数下限**，设了会让 42 变成合规线，制造新的合规外观。

**「不可知」要有显式出口。** `medimaging-audit/cm1-j1b-exceeds-threshold` 的 60/60 来自合成层，原文只写结论与 `seed`、`trials`，没说这 60 例是不是 60 次独立噪声实现；填 `n_units=60, n_obs=60` 能让门禁变绿，但那是猜的。改填 `unknown_reason`：只 warn、常驻、消息直接写「去补 n_units 和 n_obs，别估一个数来消警告」。这是本轮唯一让某个仓从绿变黄的改动，也正是它值得做的原因——沉默通过和「查过了没问题」在输出里长得一模一样，`OBS-006` 的病根就在这里。

**四条判定的强度是分开的。** IC1（`unit` 命名、正整数、`n_obs≥n_units`）、IC3（声明 `icc_assumed` 后若由显著变不显著）、IC4 的自相矛盾（`unknown_reason` 与计数并存）都是 blocker；IC2 的 ρ* 低于经验下限、IC4 的单用 `unknown_reason` 只 warn。

**七项探针，其中 P7 最该记。** 删掉整个 `independence` 块 → **回 `pass`**。新规则没有消灭 `OBS-006` 的机制，它只是把「p 值偏乐观」从散文变成一个可计算、可比较的数字。这一点写进 `OBS-006.sensitivity_resolved.not_resolved`，不写成「已解决」。

**影响面。** 13 仓 55 条 claim，v0.4.9 与 v0.4.10 逐条比对 verdict、blocker 列表、warning 文案：**零差异**（存量无一条写 `independence`）。自检 95 → **105 条断言，105 ok / 0 failed**（S95–S104）。

新增 `docs/111-independence-sensitivity.md`；`OBS-006` 追加 `sensitivity_resolved` 并改写 `next_trigger`（逐簇计数表落盘后仍应升级为真正的簇稳健复算）。`proportion` 的 Wilson 区间同病但无 p 值、IC2 反解不了 z，记为待办，不假装覆盖。变异测试仍未做成，替代证据是探针表与临界点代回验算，强度低于变异测试，如实记录。

## 2026-12-30 — 协议索引 v0.5.21 ／ protocol_check v0.4.9：分级分布表的计数守恒（D1–D6）

> 协议索引 v0.5.20 → v0.5.21；`tools/protocol_check.py` v0.4.8 → v0.4.9。

**`OBS-001` 的最后一块。** 这个观察从 `docs/103` 起就写着三种非单值形态：区间、单条计数、分布表。前两种都在前面几轮落地了（`form=range/pair`、`proportion`），只剩分布表一直挂着「需第二张表且有确定列角色」。这一轮把它做完。

**先量：全库 127 个文件，表格行里带 `×N` 的共 23 行。** 逐行看，真正属于「级别 ×N + 编号列表」的分布表**只有 1 张**——`semi-equip-audit/docs/RESULTS.md` §2。其余 22 行是预算表（`2 人 × 1 人日`）、计数列（`37 篇 / 487 条`）、浓度档（`×3`）。按 `×N` 通配去拦会把预算表全部误伤。

**所以不写 Markdown 解析器。** 一是真实实例只有一张；二是这张表的编号用了压缩写法（`S-02/03/05` 要展开），格内还夹中文（`中的 6 条`），通用解析器必须做语义判断，误报会直接变成 CI 噪声。改成声明式：台账声明 `denominator`、`levels`、`universe`，门禁只做纯算术——与 `proportion` 同一条路，先把口径固定下来，再让算术去查。

**六条判定。** D1 每级 `count` 等于其 `ids` 个数；D2 各级 `count` 之和等于 `denominator`；D3 各级 `ids` 个数之和等于 `denominator`；D4 编号不得跨级重复；D5 级别名不得重复；D6 声明 `universe` 时编号并集必须恰好是它。前五条与 D6 都是 blocker；`denominator_source`、`universe_source` 缺失只 warn。

**D2 与 D3 刻意分开，这不是分类癖。** 真实数据上：按标注合计 `5+3+1+1=10`，标题写 11 → D2 失败；按列出编号合计 `6+3+1+1=11` → D3 通过。只写一条「合计对不上」能得到的只是「表与标题不一致」这种粗判断；分开之后结论精确到一格：**编号是完整的（S-01–S-11 一个不缺、无重复），矛盾唯一来源就是 `R0 ×5` 这个标注**。反方向也自洽：把 `denominator` 改成 10 做探针，D2 通过而 D3 失败，两条判定互不遮蔽。

**承认矛盾，但不给免死金牌。** 矛盾登记进台账会让 CI 变红，静默不登记又等于遗忘。受控出口是 `known_inconsistency`：必须写 `reason`，必须写 `expects`（预期失败哪几条），**实际失败集合必须等于 `expects`**——多出来的、没被覆盖的仍是 blocker 并标注 `not covered`；修好之后还留着这条声明，会 warn「stale acknowledgement」。探针验证：`expects: ["D1","D2"]` 只 warn；改成 `["D1"]` 时 D2 立刻回 blocker；把 R0 改成 6 条后出现 stale warn。

**真实数据结果。** `semi-equip-audit` 由 0 条变 1 条 claim（`graded-distribution-r0-r3`，`kind=general`，逐行照录原文、一个数字没改）：D1、D2 命中并降级为 warn，D3、D4、D5、D6 通过，整份 `verdict=pass_with_warnings`。可交付的订正建议是**把第 18 行 `R0 ×5` 改成 `R0 ×6`**，则全表与标题 11 条、与 S-01–S-11 全集完全自洽——被审计对象的原文数字本仓不擅改，等作者确认。

**影响面。** 13 仓 55 条 claim，v0.4.8 与 v0.4.9 逐条比对 verdict、blocker 列表、warning 计数：**零差异**（存量无一条写 `distribution`）。自检 82 → **95 条断言，95 ok / 0 failed**（S82–S94，计数下限 81 → 94）。

新增 `docs/110-distribution-table-arith.md`；`OBS-001` 追加 `distribution_form_resolved`，`next_trigger` 改为「三种形态均已落地」。变异测试仍未做成，替代证据是逐项探针表，强度低于变异测试，如实记录。

## 2026-12-30 — 协议索引 v0.5.20 ／ protocol_check v0.4.8：阈值检验的算术复算（SR12）

> 协议索引 v0.5.19 → v0.5.20；`tools/protocol_check.py` v0.4.7 → v0.4.8。

**换了一个形态。** 上一轮让 `stat_report` 第一次在真实台账上跑（两组比较），这一轮换到审计仓更常见的句式：「实测 X，判据 Y，结论 PASS」。`medimaging-audit/docs/RESULTS.md` 第 10 行原样写着 `| J1b PC 三材料分类正确率 | ≥ 90% | **100%**（60/60） | PASS |`。这种结论此前只能进 `quant_claim`，阈值躺在 `derivation` 的散文里，p 值根本不存在。

**先把等价性这条路的形态量清楚了。** `check_stat` 里 `conclusion=null` 要求 `equivalence_margin`，看起来是个现成的缺口。但 55 条真实 claim 全字段扫描：`conclusion`、`equivalence_margin`、`TOST` 零命中，`无差异/不显著/等价` 三词也零命中。审计仓只登记有数字的结论，「没发现问题」写在 README 里不进台账。**所以不扩等价性规则**——写了也只是自测里构造用例在跑，记为 `OBS-007`，等真有仓把它登记成 claim 再启用 TOST 算术。

**SR12 落在有真实数据的三件事上。** 阈值 `p0` 必须是 `(0,1)` 的比率；`point` 确为 `(k/n − p0)×100` 时，差值区间不得含 0（含 0 意味着阈值没被拒绝，不能读成「优于 Y」）；`method=exact_binomial` 时 p 值必须等于精确尾概率，相对容差 5%。近似法只 warn 不阻断——近似有多种实现，阻断会误伤；但把近似值标成精确是 blocker。

**第一条真实数据：medimaging J1b。** 新 `stat_test` 记 `60/60 对 90%`：精确单侧 `p = 0.9^60 = 0.00179701`，正态近似给 `0.004912`，**差 2.73 倍**——这就是 `method` 不能默认的原因。差值区间 `[5.13, 10]` 个百分点（由该条 CP 区间 `[95.13, 100]` 减 90），不含 0。MDE 不用声明的，用反算的：`k_crit=59`、实际检验水平 1.38%、80% power 需真实正确率 98.624%，即 **8.624 个百分点**，实测 10 个百分点刚越线。本地 `verdict=supported`，无 blocker 无 warning。

**逐项改坏证明三条真接在这条上。** `p0=1.2`→SR12a 拦；`p_value` 改成正态近似值→SR12c 拦；差值下界改 `-1`→SR12b 拦；`k=61`→定义域拦；`method=normal_approx` 留着近似值→只 warn；去掉 `method`→warn；`point=8.0`→SR7 与「不是差值」同时触发，两条规则不互相遮蔽。

**影响面。** 13 仓 55 条 claim，v0.4.7 与 v0.4.8 逐条比对 verdict、blocker 列表、warning 计数：**零差异**（存量台账没有一条写 `test.p0`，SR12 静默跳过）。自检 75 → **82 条断言，82 ok / 0 failed**（S75–S81，计数下限 70 → 81）。`medimaging-audit` 7 → 8 条 claim，门禁仍 `pass_with_warnings`，两条 warning 都来自既有 `kind=general` 条目。既有 `cm1-j1b-class-acc` 一字未动，新条目在 `note` 里与它互相指认，避免被读成同一结论登记两次。

新增 `docs/109-threshold-test-recompute.md`、新观察 `OBS-007`；`STAT-006` 追加 `v0_7_checks` 与 `v0_7_first_real`。变异测试仍未做成，替代证据是逐条探针表与手算数字的人工比对，强度低于变异测试，如实记录。

## 2026-12-30 — 协议索引 v0.5.19 ／ protocol_check v0.4.7：第一条真实 stat_test，以及 SR5 的绕过

> 协议索引 v0.5.18 → v0.5.19；`tools/protocol_check.py` v0.4.6 → v0.4.7。

**`stat_report` 第一次在真实台账上跑到。** `docs/107` 数出的 `stat_test=0` 没有立刻被解决——要让它跑，需要一条真正的两组比较。`materials-ria-audit` 有一条现成的：随机样本（37 篇 / 487 条 / 7 条披露）对最高被引对照集（20 篇 / 1455 条 / 81 条披露）。原文只给了两个点估计与各自的 Wilson 区间，加一句方向判断「大案关注度高，故对照集低估全领域程度」，没有做两组之间的检验。

**检验是本仓补做的，数字全部复算。** 差 4.1296 百分点，合并标准误 0.010889，`z=3.7926`，`p=1.49e-4`；Newcombe hybrid score 95% 区间 `[2.2902, 5.6247]` 百分点；Fisher 精确双侧 `p=4.32e-5`。方向与原文那句判断一致。登记为 `stat_test`，`verdict=supported`。

**为了证明八项真接在这条上，逐项改坏再跑。** `point` 落在区间外→SR1 拦；`p_value=1.5`→SR4 拦；`mde_abs` 放大到 8→SR7 拦；`alpha` 与 `level` 打架→SR2 拦；补 `cluster_key` 但 `se_method` 缺失或写 `iid`→SR5 拦。此前八项只在合成示例上跑过。

**但这条数据本身就是聚簇的，而 SR5 抓不到。** 487 条引用分布在 37 篇撤稿论文下，同篇论文的多条引用不独立。SR5 的触发条件是「已经声明了 clusters 或 cluster_key」：声明了才检查，不声明则整条规则不执行。台账只有论文总数与引用总数，没有逐论文计数，算不出聚簇标准误，于是登记时不声明——**门禁通过，而 `p` 值是偏乐观的方向**。这是一个新类型的缺口，记为 `OBS-006`：字段全真、算术全对，缺的是分组粒度，而规则只在声明后生效，所以「什么都不说」比「老实声明」更容易过。

**不为此加词表启发式。** 看到「N 篇」「M 条」就 warn 会误伤「统计 487 条新闻」，而且即使命中，词表只能给出「可能存在」，拿不到簇数，无法让检查前进一步——与 `docs/102` 第 6 节同一处置。这一轮的处置是：登记这条 claim，把 i.i.d. 假设与偏乐观方向写进 `note`，并把触发条件写在 `OBS-006.next_trigger`：某仓落盘逐簇计数表时，SR5 升级为必须报簇数与簇内相关处理，并闭式复算 `deff` 与聚簇校正有效样本量，校正后区间若不排除 0，`claim=clean` 降级。

**一处工具行为修正。** 上一版只认 `ci.se_method`，`design.se_method` 被当成没写，会把「写在 design 层」误判成「没声明」——已修，v0.4.7 两层都认（新增 S74 断言）。自检 74 → **75 条断言，75 ok / 0 failed**。

**影响面。** 13 仓 57 条 claim 中 `stat_test` 仍是 0 → 1（新增的一条在 `materials-ria-audit`），其余条目零回归；`materials-ria-audit` 由 4 条变 5 条 claim，门禁仍 exit 0。变异测试仍未做成，替代证据是逐条探针表与真实数字人工比对，强度低于变异测试，如实记录。

新增 `docs/108-stat-test-and-cluster-bypass.md`、新观察 `OBS-006`；`STAT-006` 追加 `first_real_stat_test` 记录。

# CHANGELOG

## 2026-12-30 — 协议索引 v0.5.18 ／ protocol_check v0.4.6：比例型结论的算术

> 协议索引 v0.5.17 → v0.5.18；`tools/protocol_check.py` v0.4.5 → v0.4.6。

**上一轮的八项检查在真实台账上一条都没跑到。** 把 13 仓 57 条 claim 按 kind 数一遍：`quant_claim` 52、`general` 5、`stat_test` **0**。`stat_report`（SR1–SR8）检查的是统计检验报告，而没有一条 claim 被登记成 `stat_test`——不是字段没人填，是这一层分类不在真实数据里。真实数据长这样：一个数字、一个区间、一个计数，外加一句自由文本 `derivation`。

**换到真实形态上，一上来就命中 4 条。** 比例型结论天然带基数，基数一给，区间就能闭式复算。新增 `proportion` 块（`k`、`n`、`maps_to_value`、`ci_on`、`ci_method`、`ci95`）与三项检查：SR9 校验 `0<=k<=n` 且 `value` 与 `k/n` 及其补量方向一致；SR10 校验自述区间含它所属的那个估计；SR11 方法名一给出就复算（Wilson／normal／Agresti-Coull 全量，Clopper-Pearson 只在全成功或全失败时，其余情形需要 Beta 分位，只判包含并 warn）。容差 0.15 百分点，来自「台账自述区间是一位小数」这一个事实，不是统计容差。

**一处语义错误，是写代码犯的，不是数据错。** 第一版 SR10 拿 `value` 判区间包含，`7/487` 立刻红：value 是 98.6%（非披露率），Wilson `[0.7, 2.9]` 是披露率的区间，98.6 当然不在里面。补量与比例本身不共享同一个区间——这是比例型结论的固有形态。改成显式 `ci_on`（默认 `rate`）后同批数据全绿。记下来是因为「省掉一个方向声明」会系统性误伤一半条目，而读代码看不出来。

**四条真实数据的复算结果。** `7/487`→98.5626% vs 声明 98.6%，Wilson 复算 0.698–2.937% vs 自述 0.7–2.9%；`81/1455`→94.4330% vs 94.4%，Wilson 4.502–6.866% vs 4.5–6.9%；`52/783`→6.6411% vs 6.6%（原文无区间）；`60/60`→100%，Clopper-Pearson 95.13–100%（原文无区间，区间为本仓复算并已在 `note` 标明）。全部一致。`60/60` 这条的价值是：精确下界 95.13% 仍高于 J1b 判据 90%，判据成立不依赖区间怎么写——这句话以前只能靠人读。

**只补了 4 条，其余没补。** `solid-state-audit` 的良率、`seam-audit` 的块数等比例型条目原文没给基数，编一个 k/n 就是把审计对象的主张换成自己算的数，不补。

**回归与自检。** 13 仓 v0.4.5 vs v0.4.6 逐条判定（verdict／blocker／warning）完全一致，零差异；新增检查只在 `proportion` 存在时生效。自检 57 → **74 条断言**，S58–S73 覆盖四条真实数据正例与十五种拦截/告警路径。**变异测试仍未做成**，替代证据是逐条打印真实判定输出、4 条真实数据人工比对、13 仓回归，强度低于变异测试，如实记录。

**`OBS-001` 追加第四个案例。** 单条计数的区间部分已可机器化，但前提是台账自己给了 k 与 n；分布表形态（守恒／单一归属／级别穷尽）仍未收，仍需第二张表且列角色确定。

**边界。** 74 条断言全离线；4 条 claim 只加字段、未改 `value`／`derivation`／`quote_scope`；`medimaging` 那条新增的区间已标注为本仓复算而非原文。

## 2026-12-30 — 协议索引 v0.5.17 ／ protocol_check v0.4.5：stat_report 内部算术八项

> 协议索引版本（`protocols/protocols.json`）v0.5.16 → v0.5.17；`tools/protocol_check.py` v0.4.4 → v0.4.5。这一轮的素材来自知乎检索，按「只抄机制、不抄结论」处理。

**换了一个问法。** 前面的 EVAL-005 v0.3.0/v0.4.0 一直在判「该声明的东西声明了没有」，这一轮改判「已声明的东西之间能不能同时成立」。前者需要枚举字段，后者只需要复算。三份材料给出的是读者该看什么的清单（效应量、置信区间、聚簇标准误、MDE、多重校正；p 值域与表格均值；自由度与设计），清单本身不能直接进协议，能进协议的是其中可复算的部分。

**八项，全部不需要新阈值。** SR1 区间必须含自己的点估计（包含关系）；SR2 `ci.level = 1 - alpha`（同一份报告的算术）；SR3 区间必须有方法名，去空白后不足 4 字符即拦；SR4 p 值在 [0,1]（定义域）；SR5 声明了聚簇就必须用 `cluster_robust`/`cluster_bootstrap`，写 `iid` 或留空即拦；SR6 自由度从设计反算——`two_sample` 用 `n1+n2-2`、`paired` 用 `n-1`、`one_way_anova` 用 `n-groups`、`ancova` 用 `n-groups-covariates`、`regression` 用 `n-predictors-1`，设计类型缺失只 warn；SR7 `|effect| < mde_abs` 且 `p < alpha` 是自相矛盾，反方向只 warn；SR8 Bonferroni 的 `alpha_adjusted` 必须等于 `alpha/n_tests`（相对容差 1e-3），Holm/BH 只要求声明不做数值校验，因为它们的调整量依赖 p 值排序而非闭式。

**不设的三个数。** 最小簇数、MDE 数值、效应量下限，一个都没编。聚簇校正的有效性确实随簇数变化，但「少于 N 个簇不能用」没有可靠外部标定，编一个数只会让合规看起来比事实更好——与 `docs/102` 第 6 节、`OBS-004` 是同一处置。

**先量影响面。** 13 仓 `protocols/claims.json` 中 `stat_report` 零命中；12 仓成功取回并与 v0.4.4 逐条比对，`verdict`、blocker、warning 全部一致零差异（`solid-state-audit` 本轮取回超时，记为未验证而非通过）。示例 `protocols/stat.example.json` 8 条：2 条通过、6 条被拦，每条拦截都由目标规则命中，没有靠别的规则顺带拦下的。其中 5 条仍带 `file-drawer` warning，那是 v0.4.2 已有规则，保留以便看清规则叠加时的输出形态。

**自检 31 → 57 条。** 新增 S32–S57：区间含点估计正反例、level 与 alpha 矛盾、无名区间、p 值上溢与下溢、四类设计的 df 正确与错位、无 `design.type` 只 warn、聚簇三条路径（iid 拦／缺 `se_method` 拦／`cluster_bootstrap` 放行）、MDE 双向、Bonferroni 正确与错位、无 `stat_report` 静默、非对象类型拦、alpha 越界、区间边界非数值。首跑 57 全过。**变异测试仍未做成**，与 v0.4.0 同因，替代证据是逐条打印真实判定输出与 12 仓新旧版对照，证据强度低于变异测试，如实记录。

**新观察 OBS-005：算术自洽不等于结论成立。** 两篇区间算术实录的自洽率是 96.5%（906 份）与 85.5%（10,413 份），这个数字反过来说明：绝大多数条目本来就没问题，检查器的边际价值集中在少数低级错误上。一份被整体编造或整体算错的报告可以完全自洽，只要每一处都用同一个错误数字算下去。因此「通过算术检查」只能当结论成立的必要条件，不能折算成质量分数。表格均值复算与多轮采样口径因此不进协议：要判「均值是否选错了被平均的对象」需要读语义，等能自动取得带列结构的真实台账、且有两例以上真实需求时再做。

**边界。** 57 条断言全离线，不联网核验外部内容；示例数字全部构造，不取自任何真实研究。

## 2026-12-30 — 协议索引 v0.5.16 ／ eval_validity v0.4.0：四项自述字段机器化

> 协议索引版本（`protocols/protocols.json` 的 `version`），非工具版本。`tools/eval_validity.py` v0.3.0 → v0.4.0。

v0.3.0 留下六条已知缺口，本轮先把「能不能机器化」逐条判一遍，结论是**两条不做、四条做**。

**两条不做，理由不是难做，是做了有害。** `method_limit` 的内容质量：曾考虑加「边界说明必须含失效动词（抓不到/漏/绕过/无法）」的结构检查，放弃——一张否定词表挡不住「这里没有边界问题」这种写法，却会给写了废话的声明制造合规外观，判表述形式不是判内容，不加比加好。语义级方法本身是黑箱：C18 用它放行、C20 要求它写边界，两件合起来只保证「声明方说清了盲区」，再往前一步没有可核验的抓手。

**四条做了，都只推到一致性为止。** C24：`detected=0` 必须声明是哪一种 0，枚举 `true_zero` / `below_threshold` / `not_applicable`，`not_applicable` 配 `clean` 是 blocker（该检测器在这套数据上不工作，0 检出是空转）。C25：`official`/`paper`/`readme` 支撑 `clean` 必须附 `eval_total_evidence`，把「声称官方」压成「指出在哪」。C26：纯 `time_split` 支撑 `clean` 必须附日期出处，warning 级。C27：`method_union_coverage` 给条数或比率，取其下界（一定成立的并集下界），低于 `scanned` 且 `clean` 即 blocker——纯算术矛盾，不需要外部标定。

**一处设计错误是在写示例时发现的，不在写规则时。** C24 第一版无条件对 `detected=0` 生效，于是纯 `time_split` 的声明也必须填 `zero_detection_meaning`。但时间保护不产生检出，那个 0 是「这里没有检测型方法」的占位，逼它填 `true_zero` 等于用一个看起来合规的值掩盖「根本没做检测」，字段语义直接写错位。改为只对检测型方法生效，`time_split` 排除，这类声明归 C26 管。自检补了一条断言专门盯这个边界。

**先量影响面再动手。** 新字段在现有示例里零命中（逐一统计过字段集合），但新规则会让存量声明降级：5 条示例在 v0.3.0 下 `accepted=1, provisional=1, unaccepted=3`，直接升 v0.4.0 变成 `accepted=0, provisional=1, unaccepted=4`——降级的是那条「哈希+嵌入+官方口径」，因为它只有来源词、没有定位。加 `--legacy-v030` 回退后与 v0.3.0 逐条一致，零差异，才推。示例随后补足字段并扩到 7 条，新增「写 official 但无定位」与「并集覆盖率 0.6 撑不起 1055 条」两条拦截用例，回归为 `accepted=1, provisional=1, unaccepted=5`。

**自检 84 → 111 条，首跑 15 条失败。** 全部是 BASE 缺新字段导致原本 `accepted` 的断言变 `provisional`，属预期降级；补 BASE 后剩 4 条，这 4 条的意图是「不该被 blocker 拦」，于是改成断言「无 blocker + 正确降级」，并各补一条「补齐新字段后 accepted」的正向断言。`S46` 计数下限 83 → 109 同步上调。**变异测试没做成**：动态改写规则再执行的两次尝试都被环境拦下，改用逐条打印真实判定输出、人工核对 13 个 case 的 blocker/warn/note，以及 `--legacy-v030`/`--legacy-v020` 两档回退对照。证据强度低于变异测试，如实记录。

**新缺口 8 条，共同结构写在 docs/102 第 6 节。** 本轮把「无法检查」推进到「可以检查声明的一致性」，没有推进到「可以检查声明为真」：定位串只判「指不指得到」不判「写得对不对」，`method_union_coverage` 是自述条数，`zero_detection_meaning` 是自述枚举，`eval_date` 是自述日期。继续加字段不会补上这个缺口，只会把「缺字段」变成「字段填错也不报」。这条记为 `OBS-004`，触发条件是出现可自动核验的来源形态（定位指向本仓文件且门禁能读、或官方提供机器可读题数清单被两例以上引用）。

**边界。** 111 条断言全离线，不联网核验任何外部内容；示例是合成数据，补齐的定位串是「形如」的写法，不代表真实基准的题数。CI 四次推送 `selftest` 均 `completed success`。

## 2026-12-30 — 协议索引 v0.5.15：单位表实测完毕，结论是不扩

> 协议索引版本（`protocols/protocols.json` 的 `version`），非工具版本。`tools/claim_scan.py` 仍为 v0.8.2，本轮未改代码。

`OBS-002` 上一段修的是「量级信号全漏」（`claim_scan.py` v0.8.2，131 → 160 候选），当时留了个触发条件：**若出现帧/人/kW·h 变体/元每 Wh 单价，先量增量再扩单位表**。这轮把它执行完，结论与触发条件相反。

**先解决测不准。** 在线全仓扫受通道波动影响，同一件事两次测可能两个数。改为按 `claim_scan.py` 同一套筛选规则（`SKIP_DIRS`、`SKIP_NAMES`、`_skip_table`、`TABLE_EXTS`、`JSON_EXTS`、`MAX_JSON_BYTES`，每仓 md ≤14、表格/JSON ≤20）把 13 仓语料缓存到本地，共 114 个文件，之后所有对比都在同一份缓存上跑。**离线跑基线口径复现 160 条候选，与在线基线计数一致**，增量才可信。

**两套扩展，两次都否。** 保守扩展（帧/秒、fps、帧、Wh、元/Wh、美元/Wh、元/kWh、元/W、元/瓦、TOPS、PFLOPS、TFLOPS、套、座、枚、人天、人月、nm、μm）：160 → 164，+4 条，+2.5%。激进扩展再加人、人次、条、项、次、篇、GB、TB、kg、吨、年、月、天、小时：160 → 228，+68 条，+42.5%。

**保守那 4 条，零条是结论。** 全部落在 `ledger/*.csv` 台账输入行：`eda-coverage-audit` 的负对照 J1 标注、`evtol-cost-audit` 的「E20 5 座 200 km 航程」、`semi-equip-audit` 的「刻蚀/薄膜覆盖 7/14nm」与「国产设备受限 14nm 以下」。这些是被审计对象的构型与技术节点参数，登记成 claim 反而不成立；而多 4 条候选意味着 13 仓差额复核全部重做一遍。

**激进那 68 条，噪音出在「计数」不在「结论量」。** README 文件清单（`8 条主张`、`11 项 unittest`、`26 条评分`）、预算表（`0.5 人日`、`2 人 × 1 人日`）、结果表单元格（`140 kg → 32.0 km`）、方法叙述（`数月级运行数据`）。台/件能靠列过滤挡住参数列，`条/项/人日/年/月` 挡不住——它们嵌在正文叙述里，不在可过滤的列上。

**判定：不扩。** 区分「参数/计数/工时」与「结论量」靠的是数字在句子里扮演什么角色，不是后面跟什么单位。单位表是形态匹配，编码不了语义角色；硬做成检查器要么放过 68 条噪音（候选基线抬到 228，逐仓复核作废重做），要么再加一层按列/按文件的白名单——那不是修召回，是给结论挑样本。**能写成 schema 或 CI 检查的才进协议库**，这条写不成，只记录为观察并写明不收的理由。

**触发条件随之改掉。** 原写「出现帧/人/kW·h/元每 Wh 就量增量扩表」，实测推翻：同类单位在真实台账里主要是参数与计数，出现它们本身不构成扩表理由。改为「仅在出现单位明确、确为审计结论量、且确被漏扫的具体实例时才单点扩表」，须给出仓/文件/行号/原文与判为结论量的理由，并同跑 13 仓全量回归给出逐仓 `verdict` 差异。

**边界。** 离线语料每仓有上限，不是 13 仓全文件，漏配若只存在于未缓存文件里本轮测不到；基线复现 160 条是计数一致，不等同于逐条同一。两套扩展均为一次性对比实验，未进扫描器。

**顺带把全仓 AIGC 注入扫描做完。** 上一轮只确认了关键文件干净——code search 与 raw 并行两条通道都超时，全仓扫描停在那里。这轮改用 API 逐文件读：`frontier-watch` 37 个文本文件（md/json/yml/py/csv）全读一遍，按硬标记（行首 AIGC 键、AI 生成注脚、生产方/传播方 ID 与保留字段）筛出 3 个被注入的：`docs/90-unified-ci.md` 与 `docs/97-schema-ledger-scan.md` 各带 10 行 AIGC YAML 头（含生产 ID、传播 ID 与保留字段），`docs/95-passk-interval.md` 只有末尾一行生成声明注脚。三处已删（`4aee51f7`、`0bf37983`、`37f7e3d5`），删后复扫 37 个文件、污染 0。

另有 3 个文件命中关键词但不处理：`docs/05-repo-map.md` 的「AI 生成证明」（协议内容）、`docs/105` 描述注入这件事本身、`docs/92` 引述「AI 生成虚假新闻」。**关键词命中不等于被注入**，这 3 处删了就是把内容删了。

注入源仍未确认：本地文件没有这些头，写入走 API 直传，头是写入之后被加的。能确认的是「已发现的三处已清干净」，不能写成「注入已解决」。

## 2026-12-30 — 协议索引 v0.5.14 ／ protocol_check v0.4.4：区间形态落地

> 协议索引版本（`protocols/protocols.json` 的 `version`），非工具版本。工具版本 v0.4.4。

`OBS-001` 的三个形态里，区间/双端是唯一「能算但没地方算」、也是唯一**不加字段就会算出假结论**的。`ai-compute-audit` 已积了三行实例（N-16-11 / N-16-12 / N-16-13），够定 schema，于是在 `quant_claim` 上补可选字段，不开第七个 kind。

**字段。** `form` 在出现任一 `lower`/`upper`/`from`/`to` 时**必填**，缺声明直接 blocker——不默认成任何一种，因为同是两个数，`range` 与 `pair` 语义相反。`form=range` 只查端点序与 `value` 落区，并**禁止** `delta_pct`；`form=pair` 要求 `value` 是某一端、`from != to`、`from=0` 时相对量无定义。`delta_pct` 必须配 `delta_formula`（枚举 `(from-to)/from` 与 `(to-from)/from`，两者只差符号）与 `delta_metric`，反算误差 > 0.1pp 为 blocker。

**一处订正，比新功能重要。** 上一稿 docs/103 把 N-16-13 写成「声明改善 18.6%、反算 18.621%、一致」。台账原文是「PUE 1.45→1.18、**训练吞吐 +18.6%**」——18.6% 属于吞吐。PUE 从 1.45 到 1.18 的降幅确实是 18.621%，但原文从未声明过这个数，两者只差 0.021 个百分点。**一次对得上的反算不构成证据，除非先确认被反算的数字属于同一个量。** 数值巧合比算错更难发现，因为它通过全部算术检查。这条直接决定了 `delta_metric` 的必填，也写进 docs/103 的订正小节。

**自检 15 → 31 条**。新增覆盖端点缺 `form`、端点逆序、`value` 越界、`range` 带 `delta`、`pair` 缺端点、反算误差、缺 `delta_formula`、缺 `delta_metric`、`delta_metric` 与 `unit` 不符、`from==to`、未知 `form`、`value` 非端点、`from=0`。首跑一处失败：断言计数下限写成 `>= 31` 而当时只有 30 条——与 `eval_validity.py` 的 `S46` 同类，断言自己把自己算错了。

**先量影响面再动手。** 加检查前先统计 51 条存量 claim 的字段集合：没有任何一条用过端点字段，所以这次是纯增量、不构成破坏性变更。改完用 v0.4.3 与 v0.4.4 各跑一遍 13 仓，`verdict` 与 blocker 列表逐仓一致、零差异。

**首登记。** `ai-compute-audit` claims 6 → 9：N-16-12 用 `form=range`（1.18–1.26，`value` 取上界）；N-16-11 用 `form=pair` + `delta_pct 15.3%`（`delta_metric=PUE`，反算 15.333%）；N-16-13 拆成两条——PUE pair（1.45→1.18，台账无派生量）与训练吞吐 18.6%，两条 `quote_scope` 都写明不得互相替代。此前这行是「拒登 + `unregistered_note`」，那条被引用的改善幅度在台账里根本不存在。

**仍不可机器判定。** `delta_metric` 是自述字段（与 `eval_total_source`、`dp_epsilon` 同源）；`delta_metric` 与 `unit` 只能做字符串软匹配，不一致降级为 warning；开闭区间（`(1.18, 1.26]`）还没有声明位置；区间是否来自多柜多月包络仍写在 `derivation` 自由文本里。`OBS-001` 仍为 recorded——分布表与单条计数两个形态没动。

**落盘校验。** `tools/protocol_check.py`、`docs/103`、`protocols.json`、`ai-compute-audit/protocols/claims.json` 全部经 API 直读 + 字节比对，一致、LF。`protocols.json` 的深度差异只有 `/version`、`/ci/version`、`OBS-001` 的 `next_trigger` 与新增 `interval_form_resolved`、新增 `quant_claim_forms`。

## 2026-12-30 — 协议索引 v0.5.13 ／ 13 仓在 160 基线下复核

> 协议索引版本（`protocols/protocols.json` 的 `version`），非工具版本。

上一轮把候选基线从 131 抬到 160，等于宣布此前按 131 做完的差额复核全部过期。本轮把这 13 仓在 160 基线上重新收口：**160 条候选 / 51 条 claim**，判据是「每条候选要么已登记、要么有成文理由」，只有两者都没有才算缺口。结果是 3 处缺口，全部落在文本层。

**一处读数纪律。** 候选里的 `exists` 字段只表示源文件读到了，不表示已登记。把它当登记状态会系统性高估覆盖度——本轮三次误判都出在这里，写进 `docs/105` 第 2 节。

**`materials-ria-audit`：对照臂整条漏登。** 同一个研究登了主估计（随机样本 98.6%，37 篇 / 487 条 / 7 条披露，Wilson 0.7–2.9%）与过近似上界（6.6%，783 / 52），唯独没登对照集：最高被引 20 篇 / 1455 条引用 / 81 条披露，洗白率 **94.4%**，Wilson 95% CI **4.5–6.9%**。不是证据弱，是登记时只挑了两头。已补登 `laundering-control-94.4`，`quote_scope` 写死 1455 基数、Wilson 区间与「随机样本更高，故对照集低估全领域」的方向说明——把 94.4% 当上限引用会得出与原文相反的结论。

**`medimaging-audit`：7 条对象宣称既未登记也无说明。** M-02 商业化家数、M-05 价格差（E0）、M-06 7T（E0）、M-08/M-10/M-11 获批状态、M-09 5T 累计订单 70000 套（E2，订单口径非装机）。0 登记 + 0 说明，读者无法区分「查过判为不登记」与「没查」。已在 `unregistered_note` 逐条写明，并注明本仓只登记产生了跨口径可比性判定的三条（M-01/M-03/M-04）。

**`semi-equip-audit`：空声明覆盖不到台账。** 原 `zero_claim_reason` 只讲「分级分布形态无对应 kind」，对 `ledger/claims.csv` 的 S-01–S-11 一字未提——而那是扫描器命中最多的地方（含「High NA EUV 出货 8 台 / 6 台运行」「先进制程替代率 >30%」）。它们是被审计对象的**主张与 E0–E2 证据分级**，属审计输入；审计产出是 R0–R3 分级本身。边界已写进 `zero_claim_reason` 与 `note`，避免「0 claim」被读成「无结论」。

**为什么记 `OBS-003` 而不收进协议。** 四次实例（`materials-ria` 漏对照集、`medimaging` 漏口径完整的西门子 70%、`solid-state` 同一良率的 90% / 82% 双口径、`ai-compute` 的 N-16-11 / N-16-13 双端）指向同一失效方式：**少登一侧就能让「不可比 / 改善幅度 / 方向」消失**。但 `quant_claim` 没有「主估计 / 对照臂 / 上界」角色字段，机器无法判断两条 claim 属于同一次比较，按 value 相近或同文件配对会大量误报，故只作观察并写死触发条件。

**边界。** 能保证的是「每条未登记项都有成文理由」，不能保证「理由都对」——判断质量仍靠人工复核。`docs/105` 第 7 节列了三条局限，其中一条是候选召回本身仍由 `claim_scan.py` 决定，纯定性表述不在视野内。

**落盘校验。** 三仓 `claims.json`、`docs/105`、`protocols.json` 全部经 API 直读 + SHA-256 比对，字节一致、LF，未依赖 raw 通道。`protocols.json` 的深度差异仅 `/version` 与新增 `observations[2]`，其余零改动。

## 2026-12-30 — 协议索引 v0.5.12 ／ claim_scan v0.8.2

> 协议索引版本（`protocols/protocols.json` 的 `version`），非工具版本。工具版本见各工具头部。

`OBS-002` 从「recorded」进入「fixed」。顺序按上一轮自己定的纪律走：先量增量，再改代码。

**实测。** 同一 13 仓、同一快照跑两版扫描器：

| 版本 | 候选 | 新增 | 相对基线 |
|---|---|---|---|
| v0.8.1 基线 | 131 | — | — |
| 加量级信号，无列过滤 | 192 | 68 | +54.8% |
| v0.8.2：货币剥离 + 结果列过滤 | 160 | 29 | +22.1% |

第一版超阈值（>50%），原因可定位：68 条新增里 14 条来自 `minilidar-supply-audit/ledger/e1_actions.csv` 的方法列——`sample_plan` 的「3 台/型号」、`test_method` 的 100 klx 氙灯、IP6KX、CISPR 25。不是结论数字，是试验参数。噪音集中在单一列的单一形态，属可结构性消除。

**两条护栏。** 其一，量级匹配前先剥离货币金额，`预算是 500 万元` 仍然不命中——原版靠 `has_money and COMPARE` 挡住预算，量级信号不能把这道护栏拆掉。其二，台账表格只读结果列：`test_method`、`reference_standard`、`source`、`as_of`、`dimension` 以及 `*_est`/`*_plan`/`*_weeks`/`*_status`/`*_band` 结尾的列不参与量级匹配；计划、估算工期、报价区间是计划不是结果。Markdown 正文不设列过滤。

**合入的 29 条新增。** `leo-constellation-audit` +9（3.8 万颗分项与总分、600 万/1000 万用户、5.3 万口径作废）、`surgical-robot-audit` +5（达芬奇装机 9024 台 / 12100 台 STALE）、`minilidar-supply-audit` +4（3 款全 `INSUFFICIENT_EVIDENCE`）、`solid-state-audit` +3（400 Wh/kg、260–480 Wh/kg、2.3 GWh）、其余 5 仓 +8（8 台 High NA EUV、7 万套订单、66 台交付、11 款工具等）。其中 5 条（17.2%）的数字已出现在该仓 `claims.json` 的 `value`/`lower`/`upper`/`from`/`to` 中——不是噪音，是人工登记过的条目现在也能被扫到，正是漏报被修的证据。残余噪音 2 条，均为「金额 + 量级」同时命中的预算行。

**自检从 34 条加到 41 条**，覆盖万颗/千万用户/Wh-per-kg 命中、`signals` 标注、预算不命中、表格计划列不命中、表格结果列仍命中。合入后 `--self-test` 41 条全过。

**这条改动的后果要说清。** 13 仓候选基线从 131 条变成 160 条。此前按 131 条做完的差额复核（`surgical-robot-audit`、`semi-equip-audit`、`hopto-audit`、`medimaging-audit`、`ai-compute-audit`、`solid-state-audit`、`minilidar-supply-audit`、`leo-constellation-audit`）需要按新候选重扫；`leo`（+9）与 `surgical`（+5）新增最多，优先。

`docs/104-numeric-signal-recall-gap.md` 更新至 7230B；`protocols.json` v0.5.12 只在 `OBS-002` 下新增 `resolution` 并改写 `next_trigger`。

## 2026-12-30 — 协议索引 v0.5.11

> 协议索引版本（`protocols/protocols.json` 的 `version`），非工具版本。

新增 `OBS-002`。与 `OBS-001` 不是同一类缺口：`OBS-001` 是「装不下」，`OBS-002` 是「没扫到」。

**机制。** `claim_scan.py` 的 `classify()` 入口条件是 `has_pct or has_mult or (has_money and COMPARE)`。一句话要成为候选，必须有百分号、必须有倍数，或者必须有货币且带比较词。量级单位（万、亿、Wh/kg、颗、款、台）不在任何一路里。

**实测三处漏报**（直接调用 `classify()`）：

| 文本 | 返回 |
|---|---|
| Starlink 用户数 600 万 / 1000 万 | `None` |
| 千帆 1.5 万 + GW 1.3 万 + 鸿鹄 1 万 = 3.8 万颗 | `None` |
| 260–480 Wh/kg、400 Wh/kg | `None` |

同仓带百分号的偏差句全部扫到。不是随机漏，是系统性偏向相对量。

**后果。** `leo-constellation-audit` 最重要的结论 `wanxing-total-38k`（38000 颗）原文被 `classify()` 判 `None`——它从未出现在候选清单里，是人工登记进去的。同一仓被扫到的四条候选全是「4 万+ → +5.3%」「5.3 万 → +39.5%」这类偏差句：扫描器看到的是偏差，不是总量。

**为什么不这一轮就改扫描器。** 加一路量级信号（`\d+\s*(?:万|亿|Wh/kg|颗|款|台|件)`）会把 13 仓 131 条候选全量重算，增量未知可能数倍，每仓差额都要重做；误报风险也高于百分比，词边界与白名单必须用真实台账校准——`VALUE_KEYS`/`UNIT_KEYS` 已经踩过一次「按合理猜测列清单、合成夹具全过、真实台账未校准」。先量出增量，再决定合不合。

**与 OBS-001 的关系。** `OBS-001` 是数字扫到了但没有 kind 承载；`OBS-002` 是连候选都不是。两者叠加是双重漏——先漏识别，再漏承载，修其一不够。

**本轮顺带完成**：`leo-constellation-audit` 补登 `starlink-users-10m-mid2026`（人工识别，`source_date: 2026-06`、`reconciled: false`、`can_be_quoted: false`），并暴露该仓三条既有 claim 全部缺 `source_date`（`media-40k`/`media-53k` 是时效敏感媒体口径，缺日期无法判断是否过时，未代为编造日期）；`minilidar-supply-audit` 补登 JT128/JT16 两条价格条目，并修正资格条目表述（16 维中 0 维达 E1，10–11 维连厂商声称都没有，其余 5–6 维仅 E2）；`solid-state-audit` 补登国轩良率、宁德目标、比亚迪 60Ah 低温与循环共 3 条。

`docs/104-numeric-signal-recall-gap.md` 4229B。

## 2026-12-30 — 协议索引 v0.5.10

> 协议索引版本（`protocols/protocols.json` 的 `version`），非工具版本。

`OBS-001` 出现第三个案例，形态是区间/双端，与前两例都不同。三例下来，缺口的正确表述不是「分级分布型」，而是「非单值型」。

**第三例的数据。** `ai-compute-audit` 的 `ledger/data_audit.csv` 有三行带的不是单值：`N-16-12`（广东 14 个冷板柜 8 个月实测，冷板 PUE 1.18–1.26，同机房风冷对照 1.42–1.55）、`N-16-11`（风冷 1.50 / 单相浸没 1.27，改善 15.3%）、`N-16-13`（天翼云 20 台 8 卡 H100，PUE 1.45→1.18、训练吞吐 +18.6%）。`quant_claim` 只能装一个 `value`，于是出现两种处置：`N-16-12` 取上界 1.26 加 `quote_scope` 声明「不可当典型值」；`N-16-11`、`N-16-13` 拒登，理由写进 `unregistered_note`。

**为什么这是三例里最该做检查的一例。** 分布表能靠文本解析（`R0 ×5` 与编号列表在同一张表里），单条计数无从算起，而区间的两个数和派生量都在正文，反算一次就能验：`(1.50−1.27)/1.50 = 15.333%` 对声明 15.3%，`(1.45−1.18)/1.45 = 18.621%` 对声明 18.6%，两条都一致。但 `quant_claim` 只有 `value` 与 `unit`，把 1.26 塞进去之后，机器分不清「实测就是 1.26」和「区间上界是 1.26」；`quote_scope` 里那句「不可当典型值」是自然语言，删掉不会有任何反应。

**同是两个数，语义可以相反。** `N-16-11` / `N-16-13` 是两点对照（from/to），方向有意义；`N-16-12` 是范围（lower/upper），方向无意义——按 from/to 算得 `(1.18−1.26)/1.18 = −6.78%`，会得出「PUE 下降 6.78%」这种原文没有的结论。这是三例中唯一「不加字段就会算出假结论」的形态。

**处置。** 仍不收进协议，但触发条件改了。原来写「出现第二张分布表」，这个条件把另外两个形态永久挡住：只要没有第二张分布表，最容易做成纯算术检查的区间形态就得一直等。改为分形态触发——分布表第二例做 `claim_scan` 附加提示；区间/双端第二例先强制声明 `range` / `pair` 再做端点序与派生量反算，补可选字段而非开新 kind；单条计数不做检查器，只做人工覆盖复核。`OBS-001` 的 `title` 随之改为「非单值型结论没有对应 kind（分布表 / 计数 / 区间）」，`id` 不变。

三形态对照：

| 形态 | 案例 | 可机器检查的不变量 | 缺的东西 |
|---|---|---|---|
| 分布表 | `semi-equip-audit` §2 | 计数守恒、单一归属、级别穷尽 | 表结构没有声明位置 |
| 单条计数 | `medimaging-audit` 违规 2 条 | 无内部不变量 | 覆盖规则（人工） |
| 区间 / 双端 | `ai-compute-audit` N-16-11/12/13 | 端点序、派生量反算 | `range` / `pair` 语义无字段 |

`docs/103-graded-distribution-gap.md` 已扩写至 11798B，含第三例、三形态对照与收口判断，标题同步改为「非单值型结论没有对应 kind」。

## 2026-12-29 — 协议索引 v0.5.9

> 协议索引版本（`protocols/protocols.json` 的 `version`），非工具版本。

`medimaging-audit` 的 28 条候选复核后补登记两条，其中一条暴露了选择性登记。

**漏掉的正面判定。** 台账原有 `united-90pct-crosscaliber`（联影「剂量降低 90%」缺对照口径，判跨口径不可比），但没有对应的西门子 M-04「剂量降低 70%」——后者声明了 vs 传统 CT 的对照，口径完整，正文判「干净」。只记不利判定、不记有利判定，台账本身就是选择性登记。已补 `siemens-70pct-crosscaliber-clean`，`reconciled: true` 但 `can_be_quoted: false`：口径完整不等于可横向比较，不得把 70% 与 90% 直接比大小。

**漏掉的计数。** 「违规 2 条」是判定结果，此前只存在于正文，已补 `medimaging-crosscaliber-violations-2`（`kind: general`，门禁给 warning）。

这条是 `OBS-001` 的第二个案例，但形态不足：它是单条计数，不是分布表，没有内部不变量可查。守恒检查只在分布表上有意义，单条计数要回到正文逐条核对，属于人工复核而非算术。因此仍不收进协议，`OBS-001` 的触发条件收窄为「出现第二张**分布表**」。

## 2026-12-29 — 协议索引 v0.5.8

> 协议索引版本（`protocols/protocols.json` 的 `version`），非工具版本。

本轮没有加判定，只加了一条观察：`semi-equip-audit` 的核心结论没有任何 kind 装得下。

### 三个空声明仓复核

三个 `claims: []` 的仓此前各写了一句理由。复核候选清单后发现其中两处理由不准：

- `semi-equip-audit` 写「尚无结果」，但 `docs/RESULTS.md` 有 J1–J4 四条判据的 PASS/FAIL 和 11 条宣称按 R0–R3 的分级分布。这是本仓最重要的结论，不是「没结果」。
- `surgical-robot-audit` 写「所有带数字的候选均为预注册判据」，但它还把 `tau²=7 / I²=87.5% / se=2` 写在 `docs/审计方法.md` 与 `README.md`——那是喂给审计引擎的已知答案，是工具正确性证据，不是被审计对象的数据。两类混在一句话里，读的人分不出来。
- `hopto-audit` 的理由经核对准确（唯一候选是 250 g 负载 100 跳成功率 ≥80% 的预注册判据），未改。

两处已改为按类分列，并把理由写成「有结论但形态不匹配」与「自检基准值不是业务结论」。

### 为什么不能塞进现成的 kind

分级分布表不满足 `stat_test`（没有组，没有检验，登记会逼出 `n_per_group=?`）、`quant_claim`（不是单值加容差）、`agent_eval`（与 agent 试验无关）。剩下 `general` 最省事，但它把结论降级成「描述性、不构成结论」，从此不进任何检查——比空着更坏，空着至少 `zero_claim_reason` 留了「查过」的记录。

### 顺带抓到一处算术矛盾

`semi-equip-audit` 的 `RESULTS.md` 第 2 节标题写「阶梯分布（11 条）」：`R0 ×5` 却列出 6 个编号（S-02/03/05/07/08/09），`R1 ×3`、`R2 ×1`、`R3 ×1`。按标注合计 `5+3+1+1 = 10`，按列出的编号合计 `6+3+1+1 = 11`。要么 R0 应写 ×6，要么标题应是 10 条。

这是第一次出现「因为 `claims` 为空，一张结论表从未经过任何算术核对」。11 条宣称的可复现分级，此前没有任何检查碰过它。

### 为什么不收进协议

单案例、单张表；守恒检查要先猜「哪一列是计数」，猜错的误报会超过收益；而且判定粒度不同——六个协议是逐条 claim 判定，守恒是表内自洽。先把观察记在 `docs/103-graded-distribution-gap.md`（`OBS-001`），等第二个分级表出现，先落地为 `claim_scan.py` 的附加提示，再考虑新 kind。

## 2026-12-29 — 协议索引 v0.5.7

> 协议索引版本（`protocols/protocols.json` 的 `version`），非工具版本。

三处本地改动此前只有代码、没有断言输出：`protocol_check.py` v0.4.3、`admission_check.py` v0.7.1、SIM-002 模型形式不确定性 G1。这一版把它们跑出证据，补上索引与 CI，并修正两条自己写反的断言。

### 日期精度可以声明，但不能补

`solid-state-audit` 有 4 条 claim 的 `source_date` 只到月（`solid-vs-lfp-cost-gap`、`install-2027-2.3gwh`、`byd-nail-32c`、`byd-yield-90-or-82`），CI 一直报 warning。台账与原始报道都没有日，补日期就是编造，所以走声明而不是补数：`protocol_check.py` v0.4.3 接受 `source_date_precision`（`year`/`month`/`day`）与 `source_date_note`。声明精度只能比日期更粗，不能更细；粗精度缺理由仍是 warning，有理由则从 warning 降为 note，并写明「可引用到月」。同仓另 4 条有精确日（`2026-07-01`、`2026-12-22`、`2026-10-13`、`2026-12-01`），说明台账并非一律记到月，这条规则只解决记录粒度，不改变任何一条的引用条件。

实跑结果：4 条从 warning 转 note，`verdict` 由 `pass_with_warnings` 变为 `pass`。

### 子群一致性是两个数的不等式

`admission_check.py` v0.7.1 在 v0.7.0「必须报最差一端」之上，要求最差值与会汇总值可比：`privacy_risk` 方向最差不低于汇总，`utility` 方向最不高于汇总，矛盾即 blocker；两值相等 warning；只填一个 warning；DP 下子群相对误差低于汇总相对误差 blocker。这是纯不等式不是阈值——代码能发现矛盾，不能发现口径偏移，两个口径不同但方向恰好一致的数字仍会通过。自检 85 → 100 条。

### 模型形式不确定性不设默认容差

SIM-002 新增 G1。`engine/model_form_uncertainty.py` v0.1.0 对同一数据点上多个模型形式的预测取包络：极差超过调用方容差判 `model_form_dominant`，不超过判 `parameter_dominant`，参考值落在包络外判 `form_set_incomplete`，只有单一形式判 `insufficient_forms`。容差必须由调用方给出并附 `tolerance_basis`，缺容差退出码 3——内置默认容差等于替调用方决定物理阈值。`tolerance_basis` 为空只 warning，因为「有数字但没人署名」比「没有数字」轻一档。26 条断言；示例是合成算例，已在文件内标注不构成物理结论。

### 两条断言写反了

`protocol_check.py --self-test` 首跑 2 条失败（`S3`/`S8`）。不是代码错，是断言拿 warnings 探针去查本该进 notes 的信息：已声明精度属于「交代清楚了」，进 notes；未声明才是 warning。改为 notes 探针并补反向断言「不在 warnings、不在 blockers」，15 条全通过。与 `eval_validity.py` 的 `S12` 同类——读代码看不出，跑断言立刻暴露。

### 三处自检

`protocol_check.py` 15 条、`admission_check.py` 100 条、`model_form_uncertainty.py` 26 条，全部通过。三项都已进 CI：前两项在 `selftest.yml`，第三项单独加一步到 garden-simulator 的 `ci.yml`，与 `sim_selftest.py` 并列执行而不耦合进同一文件——自检失败要指向具体模块，混进一个大文件里只会得到「某处错了」。run 52540570382 第 4 步 success。

## 2026-12-29 — 协议索引 v0.5.6

> 协议索引版本（`protocols/protocols.json` 的 `version`），非工具版本。

v0.5.5 把四条缺口写进了文档，但没有机器化——写进「已知缺口」段落的问题，读的人知道，检查器不知道。这一版全部机器化，`eval_validity.py` 从 v0.2.0 升到 v0.3.0。

### 四条新判定

**C20 — 语义级方法也要写边界。** C18 把 `embedding`/`model_based` 变成了通过 `clean` 的通行证，通行证本身却不带边界说明：只要方法集合里有一个语义级方法就能过，方法抓不到什么无人交代。CoDeC 是最清楚的反例——它检测的是「是否记住了某个 Benchmark 的精确 Token 序列」，比「训练过该领域数据」窄得多，作者本人只主张用于跨模型相对比较（同一基准上 Qwen 68% vs Gemma 5.5%），且对格式敏感。这一条的代价是承认任何单一方法都不足以单独支撑 `clean`；这不影响枚举存在，只把 `clean` 的含义从「某个检测器没抓到」改成「说清了该检测器抓不到什么，且要么有语义级方法、要么有时间保护」。

**C21 — 分母必须有来源，时间保护豁免。** `scanned == eval_total` 只证明两个数字相等。滚动基准让分母成为时间的函数：LiveCodeBench 按训练截止过滤并滚动收录至 1055 题，写 1055 而不写口径，分母就是声明方的自由变量。现在 `eval_total_source` 落在 `official`/`paper`/`readme`/`estimated`/`unknown` 内，只有前三种支撑 `clean`；`estimated`/`unknown` 配 `clean` 直接 blocker。反过来，`time_split` 单独支撑的 `clean` 跳过本条：MathArena 用当年 2 月公开的 30 道全新竞赛题闭卷，保护来自设计，扫描覆盖率不在论证链上，此时要求分母来源只会让最稳的一类声明凭空多一道 blocker。

**C22 — 占位符不算边界。** 写 `method_limit="无"` 与不写是同一件事，此前两者判定相反。现在占位符清单（无、没有、无限制、不适用、none、n/a、tbd 等）与去标点后不足 6 字的文本都不计为边界说明。

**C23 — 逐条边界不构成并集覆盖。** `method_limits` 回答「每个方法各自抓不到什么」，不回答「合起来还漏什么」。哈希的上限是精确匹配（归一化哈希反连接实测 744 条），嵌入的上限是阈值附近的改写与蒸馏样本；不同族不等于互补——同义改写叠加跨语言翻译可以同时落进两个盲区。多方法且 `claim=clean` 缺 `method_union` 是 blocker，非 `clean` 是 warning。要求写定性说明，不要求给数字：联合漏检率要由各方法漏检率估计合成，这两个估计值目前没有可靠来源。

### 自检 84 条

从 64 条增至 84 条。首跑 3 条失败，三类错各不相同：

- `S12` 不是笔误，是 v0.2.0 的旧断言正面断言「embedding 不写 `method_limit` 也可以」。它与 C20 直接冲突，只能翻转，不能删除——删掉就失去了「这条规则被改过」的证据。v0.2.0 行为改由 `--legacy-v020` 保留。
- `S78` 把 `method_union` 写在了 claim 顶层，规则读的是 `claim.contamination.method_union`，字段路径错。这类错只有跑断言才会暴露，读代码时两边看起来都合理。
- `S46` 是断言计数下限没随新增条数上调：断言自身不计入计数，所以 N 条断言的下限只能是 N-1。

### 示例 5 条

示例从 4 条增至 5 条，回归 `accepted=1, provisional=1, unaccepted=3`。第一条仍是 accepted，但它现在同时是 C21 豁免的回归用例——分母没有来源，判定不变，这是「分母来源缺失但不影响判定」的唯一情形。第四条补 `method_union` 与 `eval_total_source=official` 后回到 provisional，原因仍是时间上可被摄入而非污染维度。新增第五条演示 C21b：分母是估算值却声明 `clean`。

`--legacy-v020` 可关闭 C20–C23 回退 v0.2.0 判定，用于复核历史声明的判定漂移。

### 还剩什么

`method_limit` 的内容质量、`method_union` 的定性性质、`eval_total_source` 的自述性质、时间保护豁免的滥用空间、语义级方法的黑箱性、`detected=0` 的方法依赖性——六条写入 `docs/102-eval-validity.md` 第 6 节，均不设编造数值。

详见 `docs/102-eval-validity.md`。

## 2026-12-29 — 协议索引 v0.5.5

> 协议索引版本（`protocols/protocols.json` 的 `version`），非工具版本。

v0.5.4 留下了两个自己文档里点名的缺口：多方法并存未建模、扫描覆盖率不可算。这一版都补上，`eval_validity.py` 从 v0.1.0 升到 v0.2.0。

### 两条新判定

**C18 — 纯字符串级方法不能支撑 `clean`。** v0.1.0 只要求弱方法写边界，问题是边界写了、声明照样能过。现在只要 `claim=clean` 的方法集合全部落在 `exact_hash`/`ngram` 里，直接 blocker。理由不是偏好：既然重述与翻译能绕过字符串级检测，那么只做了字符串级检测的评测集，其「干净」的成立范围被限制在「没被逐字复制」这一种情形，而污染的实际形态包含改写、翻译、合成、蒸馏、多轮混合。结论的适用范围与主张不匹配。

放行 `clean` 的两条路：至少一种语义级方法（`embedding`/`model_based`），或走时间保护（`eval_date > model_date`）。后者不需要检测方法有覆盖力，所以 `time_split` 不在弱方法集合里、也不触发 C18。

**C19 — 扫描量必须对齐总量。** `scanned=100`、`detected=0`、`claim=clean` 看着完整，实际只证明被扫的 100 条里没有原题。评测集若有 1055 题，剩下 955 题状态未知。现在 `scanned < eval_total` 时 `clean` 直接 blocker，`not_detected` 只 warning 并写明「检出率只代表被扫描部分」；`scanned > eval_total` 是数据错误，一律 blocker。

### 多方法建模

`methods`（数组）优先于 `method`（单值），每条弱方法各写一段 `method_limits[方法名]`。旧写法仍可用，单方法时 `method_limit` 照样生效；多方法时不复用单值字段——一处说明覆盖不了两种方法。

### 自检 64 条

自检从 50 条增至 64 条。首跑 3 条失败，全部是断言文本没跟上提示语改动（blocker 文案已从 `method_limit` 改成 `limit statement`），不是逻辑错。其中一条还顺带暴露断言缺前提：`S45` 测空白边界的用例，在 base 方法改成 `embedding` 之后不再触发规则，补上 `method=exact_hash` 才真正测到。

跑示例时还发现示例本身缺 `eval_total`，第一条因此从 accepted 降为 provisional——新规则在自己的示例上先起效了一次。

### 还剩什么

`eval_total` 没有来源校验，分母可随手填；多方法的覆盖是「逐条」而非「联合」，联合漏检率算不出来；语义级方法仍不要求写边界，而这与 C18 存在张力：一旦要求它也写，等于承认任何方法都不足以单独支撑 `clean`，那 `clean` 这个枚举值本身就不该存在。这个取舍留给下一版。

详见 `docs/102-eval-validity.md`。

## 2026-12-29 — 协议索引 v0.5.4

> 协议索引版本（`protocols/protocols.json` 的 `version`），非工具版本。

这一版拆的是「这个基准干净，所以分数可信」这句话。它压掉了三个互不可推的命题：题目进了训练集（训练污染）、题目没泄但校验器判不准（校验器失效）、训练时没见过题但评测中联网搜到了（运行时污染）。

把评测有效性压成一个 `valid` 字段来报，等于允许三者互相顶替。本版新增 `tools/eval_validity.py` v0.1.0，把它们分成三条各自独立的判据。

### 关键反例

一次公开审计：SWE-bench Pro 731 道公开题，自动管线标出 200 道（27.4%）破坏性问题，五名工程师人工复核标出 249 道（34.1%），随后按 30% 左右量级撤回了四个多月前的推荐。**这批题没有泄题。** 坏在隐藏测试要求题面没写的实现细节、题面漏掉测试隐含要求、测试覆盖不足让残缺修复也判通过。模型没背过题，分数照样失真。

另一条：Terminal-Bench 2.1 的 89 道题重写 88 个 prompt 和全部 89 个校验器，断言从平均 9 个提到 46 个，不公开地重测，掉分 Grok 4.5 −11、Kimi K3 −10、GLM-5.2 −9、GLM-5.3 −7。题面没变难，校验器变严了。

### 改了什么

19 条判定，blocker → `unaccepted`，warning → `provisional`：

- `claim=clean` 必须配 `method`（不能是 `none`/`unknown`）、`detected=0`、两个截止日期齐全。缺任一即 blocker。
- `method` 为 `exact_hash`/`ngram` 时，`method_limit` 必填。这是本版最核心的一条：字符串级方法的天花板是「没抓到」，不是「没有」，四份独立材料指向同一结论。
- `claim=not_detected` 永久降级为 `provisional`，且 `detected>0` 时直接 blocker——有检出不能叫未检出。
- `claim=unknown` 必须写 `unknown_reason`，把「没查」和「查过没有」分开。
- `runtime.tool_access=true` 时 `network_allowed` 与 `retrieval_traced` 均必填，缺任一即 blocker。「没写」在这类声明里最常被读成「没开」。
- 有 `comparison` 而缺 `prompt_template_hash` → blocker。有实证说评测提示词末尾多一个空格能让分数差好几个点。
- `canary_guid` 非 UUID → blocker，缺失 → warning；`saturation.known=false` 而缺 `headroom` → warning。

### 没设的线

n 值下限、断言数下限、污染率阈值、headroom 饱和线，全部没设。理由具体：Natural Questions 有 52% 被判污染却几乎不影响分数，BIG-Bench Hard 则是 26–41 分虚高——同一个污染比例对应的影响相差两个数量级，任何单一阈值都会误判。9 个断言与 46 个断言是两个真实基准的实测值，但 9 本身不是「不合格」的界线，它只说明两者不可比。

### 自检 50 条

`python tools/eval_validity.py --self-test`，50 条断言，离线。首跑 46 条中 2 条失败：一条是我断言写错（有 warning 就是 provisional，我却期望 accepted），另一条是真缺陷——空声明被判成 `provisional`，等于让「什么都没写」看起来可用。补了 `unknown_reason` 必填规则，空声明才落到 `unaccepted`。

写示例时又暴露第三个缺口：`detected=12` 却声明 `not_detected`，而当时的规则只对 `clean` 查这个矛盾。补了 C7b。

### 与 STAT-006 的分工

`protocol_check.py` 的 `leak_status` 只有 `answered`/`unknown` 二值，是声明级粗粒度门禁，继续用于 13 仓 claims 逐条过闸。本工具是细粒度展开，不改动 `protocol_check.py` 任何既有行为，13 仓现有 38 条 claim 的门禁结果不受影响。

详见 `docs/102-eval-validity.md`。

## 2026-12-28 — 协议索引 v0.5.3

> 协议索引版本（`protocols/protocols.json` 的 `version`），非工具版本。

v0.6.0 之后仍留着同一个漏洞的下一层：工作点也是汇总的。

`privacy_attack_tpr: 0.48` 说的是整批数据的灵敏度。这个数字与"某个稀薄子群已经泄漏"完全可以同时为真。三条机制指向同一处：

1. 差分隐私的失真在子群间不均匀。比较引入与不引入 DP 的普查数据，不同族裔群体的失真程度不同——汇总误差不是分组误差。
2. 噪声按绝对量注入，子群却是个小计数，相对误差随之按 1/计数增长。这是算术：汇总相对误差无法给子群相对误差定上界。
3. 稀有属性组合本身就是准标识符（年龄 × 邮编 × 就诊时间 × 罕见疾病）。子群越稀薄，合成样本离某个真实个体越近，泄漏往计数小的地方集中。

### 改了什么

`admission_check.py` v0.7.0 新增六条判定，全部是结构判定，不含编造阈值：

- `subgroup_scope` 必填 `declared|none`；主张隐私证据却缺该字段 rejected。
- `none` 是合法结果，但必须写 `subgroup_none_reason`——写不出理由就是没做分层。
- `subgroup_definition` 必须写出分组维度，"已分层"三个字不算。
- `subgroup_aggregation` 的 `mean` 一律 rejected。一个子群彻底泄漏，取平均后可以完全看不出来，这不是风格差异而是让检查失效的写法。
- 保守端随指标方向变：风险型取 `max`，效用型取 `min`。只给聚合方式不问方向，无法判断是否保守，所以两者必须同时给。
- `subgroup_worst_case` 必须带数字。只列达标子群等于没分层。

### 没设的线

子群最小计数阈值没有设。设它需要一个"多小的子群必须单独报"的经验线，目前没有真实准入案例可标定，设出来就是编造。协议只强制"必须分层、必须报最差一端"，阈值留领域判断并记录在案。

子群权重加总为 1、最差子群必然劣于总体这两类一致性也没校验，因为需要先固定指标口径与权重来源，目前口径随任务变。

### 顺带修掉一个既存缺陷

`none` 在 `privacy_distance_metric` 与 `subgroup_scope` 里都是合法枚举值，而 `is_blank()` 把 `none` 列进占位符。v0.6.0 因此把 `privacy_distance_metric=none` 报成"字段缺失"——结论 rejected 相同，但给出的理由误导（实际是"没有样本级证据"，不是"没填")。v0.7.0 改为按空串判定，并加了一条只检查错误信息的回归断言。

这个缺陷是我写 v0.7.0 时新增断言才暴露的：v0.6.0 的断言只查 verdict 不查消息，所以当时看着是通过的。

### 自检 85 条

自检从 65 条增至 85 条，全部通过。首次运行 3 条失败：两条是旧断言没跟上新规则（DP 用例现在要求子群相对误差），一条就是这个 `none` 缺陷。

详见 `docs/101-zhihu-subgroup-privacy.md`。

## 2026-12-28 — 协议索引 v0.5.2

> 协议索引版本（`protocols/protocols.json` 的 `version`），非工具版本。

从知乎取材，把 DATA-003 的隐私项从"报一个数字"改成"报一组可判定的证据"。

### 推翻旧判据的那条实测

SynPAR 的成员推断审计给出一个反例：影子标准化密度取得 AUC 0.967，但在秩校准 1% 目标处灵敏度只有 0.480（实际 FPR 1.04%）。同一个攻击器，整体判别力很高，真按 1% 误报去用却近乎失效。

这说明 v0.5.0 只要求"给出量化攻击指标"是不够的——**允许只报一个总括数字本身就是漏洞**。AUC 度量全阈值区间的排序能力，而隐私风险发生在低假阳性那一端。

### 改了什么

`admission_check.py` v0.6.0 新增三组判定：

- **工作点**：`privacy_attack_fpr_target` + `privacy_attack_tpr` + `privacy_nonmember_independent`。报 AUC 而无工作点，`sample_level` 下 rejected、`distribution_level` 下 warning；工作点两字段只给一个 rejected；样本级承诺要求非成员集独立（非独立非成员集上的 FPR 会高估隐私水平）。
- **距离指标**：`privacy_distance_metric` 枚举 `dcr|privet|z_u|none`。DCR 不能单独使用——SMOTE 隐私分析（ICLR 2026）明确 DCR 无法捕捉其泄漏。`privet` 找个别被背下的点（样本级），`z_u` 用 Mann-Whitney U 判模型整体是否比测试集更贴近训练集（模型级），两者不是同一问题。
- **DP 双参数**：`dp_delta` 与 `dp_epsilon` 同条件必填。只报 ε 的 (ε,δ) 声明是一半的声明。

### 自检 65 条，2 条失败是我断言写错

`_as_fraction("1")` 我断言为 1%，实际应为 100%——裸数字语义不能靠猜；另一条 `dp_delta=1` 的断言忘了设 DP 声明文本，测的其实是"未声称 DP 时 delta 不参与判定"。两处都是断言错，实现未改。

### 没抄什么

37% 还原率、ε=5 最佳平衡点属单次业务实验结论，不外推。原文"接近随机猜测的 1%"一句本身有误（二分类随机猜测是 50%），整句弃用。

### 待观察（写不成检查）

小样本记忆化的样本量阈值（Adult 200/400/600 的实验只给方向）、TPR 下限、高价值子群分层报告。三项都缺真实准入案例标定，不设编造数值。

详见 `docs/100-zhihu-privacy-metrics.md`。

## 2026-12-28 — 协议索引 v0.5.1

> 本节记的是**协议索引版本**（`protocols/protocols.json` 的 `version`），
> 与工具版本（`ci.version` / `tools/*.py` 的 `VERSION`，当前 v0.4.2 / v0.8.2）是两套号。
> 此前把两者混记为「protocols.json v0.4.2」，是错的。

DATA-003 的 `deferred` 挂了两项（`dp_epsilon`、`sample_level_privacy`），理由是
「需先核对 admission_check.py 既有 22 项检查，避免重复字段」。核对完了，结论和理由都不一样。

### 核对结果：22 项是错的，实际 25 个字段

`garden-contamination/tools/admission_check.py` 的 `REQUIRED` 实为 **25 个字段**
（`purpose_gap`+`gap_type` 2、`manifest_*` 5、`validation_*` 6、`ratio_*` 4、`ablation_*` 3、`owner_*` 5）。
且全文件没有任何 DP 参数，`validation_privacy` 只做 `is_blank()` 非空判定。

所以两个 deferred 字段**不是重复字段，是缺失判定**，已落地，`deferred` 清空。

### 真正该修的漏洞：隐私验证填 `unknown` 能通过

`PLACEHOLDER` 集合不含 `unknown`，于是 `validation_privacy: unknown` 非空即通过。
「没验证」被判成「验证过了」，与本仓「空声明必须写理由」的纪律直接冲突。

`admission_check.py` v0.5.0 新增 `eval_privacy()` 四条 blocker：否定/未知表述、
`sample_level_privacy` 枚举缺失、样本级承诺无量化攻击指标、声称 DP 但 `dp_epsilon` 缺失/非数值/≤0。
配套 `--no-privacy-v2` 可回退四项判定。对隐私有意不向后兼容，理由同 FA-001 v2 的 `coverage` 升必填。

### 自检 45 条，抓到一次真实误判

DP 关键词用 `eps\b` 匹配时，`steps=100` 被判成差分隐私声明，进而要求 `dp_epsilon`。
改 `\beps\b` 修复，并把 `steps=100`、`next step.` 两个反例固化为断言。
误判方向是「多要字段」，比「少要字段」安全，但仍是错判，必须修。

### 顺带对账出的索引漂移

- **SIM-002**：`known_gap` 仍写「缺候选模型类比较（边际似然）」、`deferred: ["decision_threshold"]`，
  但两项已于 2026-12-26 实装（`engine/model_class_compare.py`、`engine/sim_selftest.py` 的 `sim002_` 段）。索引滞后，已修正。
- **`implemented` 字段位置不统一**：六个协议里只有 EVAL-005、STAT-006 把 `implemented` 放在顶层，
  其余四个只在 `landing` 里。机器读 `protocol["implemented"]` 会漏掉 4/6。已统一为两层都有。
- `ci.toolkit_paths` 补 `tools/passk_interval.py`（`selftest.yml` 已在跑它，索引漏记）。

详见 `docs/99-data003-privacy-fields.md`。

## 2026-12-28 — v0.8.2

容差公式此前没有任何断言。它决定每条复现 claim 判 compatible 还是 incompatible，
判错不报错——只把判决翻个面，而翻面的判决读起来和真不符一模一样。

### 改了什么

- `repro_bounds.py` 新增 `--self-test`，38 条断言：t 分位对齐标准双侧 95% 表值
  （df 1/2/3/5/10/20/30）、df≤0 返回 NaN、表外 Cornish-Fisher 近似误差 <0.1%
  （df 40/60/100/120，实测最大 0.028%）、`bounds()` 已知算例
  （`[1,2,3,4,5]` → mean 3、sd √2.5、t 2.776、tol 4.808173、binding `t*sd`）、
  零方差走 1% floor、floor 可调并能压倒统计项、区间对称、尺度不变、负均值取绝对值。
- `--new` 由 argparse 必填改为手动校验：缺参时明确提示并返回 3，`--self-test` 才能单独运行。

### 1% floor 的理由现在有断言了

reference 三次复跑完全一致（sd=0）时统计项为 0，容差若也是 0，任何诚实复跑都会被判不符。
floor 把它兜在 `1% × |mean|`。这条理由此前只写在注释里，现在是断言「零方差容差不为 0」。

### CI

新增 `.github/workflows/selftest.yml`：每次 push 跑 `claim_scan`、`repro_bounds`、`passk_interval`
三个自检，全部离线、不读 token。本仓此前没有任何 workflow——工具对不对，只靠人读代码。
三个自检本地均 rc=0（34 / 38 / 34 条断言）。

## 2026-12-28 — v0.8.1

自检上线当天就抓出一个漏项：JSON 台账里形如 `{"text": "..."}` 的条目被整条丢弃。
v0.7.0 的 schema 判定要求条目至少两个扁平字段才肯看，而这类条目的全部内容就是一个字符串，
在进入任何判定之前已经出局。`materials-ria-audit` 的 `registry/claims/*.claim.json` 正是这个形状。

### 改了什么

- 新增 `_text_signal()`：条目里任一字符串值长度 ≥8 且命中量化信号即为候选，并标注 `field:<键名>`。
  判定顺序改为「三字段以上拼串 → schema → 文本」，三条路径都不中才落空。
- 新增 `--self-test`：34 条断言、零网络依赖。覆盖 `classify()` 七种信号形态与 kind 选择、
  围栏代码块与表格分隔行跳过、CSV 真实行号、JSON 三种条目形态、跳过规则（门禁登记文件排除、
  自有台账保留）、中文路径编码、失败横幅、以及落盘端到端（含中文文件名）。

### 实测

13 仓重扫 **131 条**（v0.8.0 为 130），唯一增量是 `materials-ria-audit` 18 → 19。
预期它大涨，实际只 +1：那批 claim 档案的 `text` 大多不含百分号或倍数，写的是定性表述。
这个结果本身值得记——**改了召回路径，不代表召回会按预期涨**。

### 为什么现在才补自检

0.6 / 0.7 / 0.8 三个版本，零断言。其中两个带着缺陷发布，而且都是「输出看起来完全正常」那一类：
读不到的文件和空文件在表格里长得一样；编码漏掉的 29 条候选消失得比出现更干净。
两次复盘都在读代码、辩逻辑，两次都把「已修完」写进了文档。
第一次执行断言用了不到一秒，就找到第三次遗漏。
**读代码得出的结论，和执行一条断言得到的结论，不是同一种证据。**

## 2026-12-28 — v0.8.0（补记）

`except Exception: continue` 把「读不到」伪装成「没候选」。静默失败比报错难查，因为输出永远合理。

### 改了什么

- `scan_remote` 读取失败重试两次，仍失败写入 `failures`；`render()` 顶部打失败横幅，
  CLI 汇总行显示 `READ_FAILED=n`。
- 远端路径改为 `urllib.parse.quote()`。`urllib` 不会替你编码非 ASCII，
  中文文件名此前从未被请求过——不是读失败，是根本没发出去。
- 模块文档补记静默失败与非 ASCII 路径两条教训。

### 实测

13 仓 **130 条**（v0.6.0 为 101），读取失败 0。增量 29 条全部来自中文文件名：
`medimaging-audit` 16 → 26（`docs/审计方法.md` 8 条）、`solid-state-audit` 8 → 16、
`ai-compute-audit` 15 → 22，其余仓不变。

### 真正起作用的是哪一处

不是 `quote()`，是把 `except: continue` 改成显式 `failures`。
两个 bug 叠加时，修掉看得见的那个，看不见的会接管症状：数字变小，看起来同样合理。
判据不是「有没有报错」，是「读到的文件数是否等于应有的文件数」。

## 2026-12-28 — v0.7.0（补记）

越规范的台账越难被抓到。v0.6.0 按字符串线索扫台账，于是 `{"value": 0.986, "unit": "proportion"}`
这种最该登记的条目反而隐形——它没有百分号。

### 改了什么

- 新增 schema 判定：条目里同时出现数值键（`value` / `rate` / `pct` / `score` 等）
  与单位键（`unit` / `units` / `scale` 等）即判候选，与标点无关。
- `--no-schema` 回退 v0.6.0 行为。
- 合成夹具：v0.4.3 0 条 → v0.6.0 1 条 → v0.7.0 5 条；CSV 夹具 11 条无退化。

### 一处必须记下的误判

当时把 `materials-ria-audit` 的 0 条台账候选当成本工具的缺陷，并把结论写进了上一轮复盘的一半。
真实情况相反：`registry/claims/*.claim.json` 记的是**被审计对象的主张与反驳证据**
（`id`、`product`、`claims[].text`、`counter_evidence`、`anchors`），不是本仓的结果台账，
0 条是正确行为。schema 判定保留，但它不是为这个仓做的。
`VALUE_KEYS` / `UNIT_KEYS` 至今仍是按合理猜测列的清单——合成夹具通过，真实台账未校准。

## 2026-12-26 — v0.6.0

`claim_scan.py` 只扫 Markdown，于是 `solid-state-audit` 报了 0 条候选——它的 14 行宣称全在 `ledger/claims.csv` 里。
一份干净的 Markdown 扫描结果不等于"本仓无宣称"，只等于"宣称不在 Markdown 里"。这一版让它去看台账。

### 改了什么

- 新增 CSV/TSV 台账扫描：按表头逐行拼成 `列名=值`，复用同一套信号判定，位置报真实行号（表头算第 1 行）。
- 新增 JSON 台账扫描：只认 list-of-objects 结构，且只沿语义键（`claims` / `statements` / `results` / `findings` 等）下钻；超过 150 KB 的 JSON 视为原始采集数据跳过。
- 候选增加 `src` 字段（`md` / `table`），清单表格多一列「来源」，正文分开报 Markdown 与台账条数。
- `--no-tables` 恢复 v0.4.3 行为；`--max-tables` 控制台账数量（默认 20，按 `ledger` / `claims` / `registry` / `results` 路径优先）。

### 一个必须精确的跳过规则

第一版把 `claims.json` 按文件名整个跳过，结果 `materials-ria-audit` 的 `registry/claims/*.claim.json` 也一起被跳过——
而那是它的**自有权威台账**，正是最该扫的东西。现在只跳过 `protocols/claims.json` 与 `protocols/claims.example.json`
两个精确路径（后缀匹配，绝对路径也生效）。门禁登记文件是本工具的**输出**，自有台账是**输入**，两者不能共用一个文件名规则。

### 实测

| 仓 | v0.4.3 | v0.6.0 |
|---|---|---|
| `solid-state-audit` | Markdown 3 个文件，0 条候选 | 台账 1 个文件，**8 条**候选（含第 14 行「320 家仅 9 家」） |

漏报仍在：纯数值列（`energy_density_wh_kg=400`）没有百分号或倍数时抓不到。台账 14 行只扫出 8 条，
其余 6 行要靠人看。这一条已写进清单模板的「已知漏报」。

### 顺带发现

`garden-simulator` 的 `engine/sim_selftest.py` 从未覆盖 `residual_attribution.py`：分解能算、变点能找，但没人证明它算对。
已在该仓 SIM-002 扩展里补了 17 条断言，见 `protocols/residual_attribution.md` 第 7 节。

## 2026-12-26 — v0.5.0

补另外三条协议的现场依据。结果是一条实装、一条明确不装、一条定位出真实缺口。

### FA-001 → v2（已实装，落 TOE-SYLVA）

触发事件：某联合声明宣布 comparator 与官方内核均通过，却不公布工具版本与日志；捆绑检查器返回退出码 2，页面注明"不代表证明被拒绝"。

新增四条硬检查：

| 检查 | 判级 |
|---|---|
| `checker.version` 含 `4.x`/`latest`/`TBD` 等通配写法 | unaccepted |
| `checker.exit_codes` 缺失，或非零码无 `meaning` | unaccepted |
| `coverage.scope` 或 `coverage.out_of_scope` 为空 | unaccepted |
| `claimed_bit_identical=true` 但 build hash 不足两个或不相等 | unaccepted |

`coverage` 升为必填，**旧记录不补直接 unaccepted**——这次变更本身就是在纠正"已证明但说不清证明范围"，对旧记录放宽等于保留那个状态。

实测：示例仍 `provisional`（statement weaker than intent，符合原设计）；反面样例四条 blocker 全中。

### DATA-003 → 明确不装

检索到三个可执行点（效用与披露风险独立、样本级隐私度量用极值理论、ε 取 1–10），但 `admission_check.py` 已有六件套与三档攻击强度。
没核对现有 22 项检查就加字段，很可能造出两个名字指同一件事。**暂不实装，先核对。**

### SIM-002 → 定位出真实缺口

三步法的第一步——用边际似然比较候选模型类——当前实现没有。现有 `residual_attribution.py` 只做方差分解 + CUSUM，能回答"误差里有多少不是参数问题"，不能回答"那是哪种结构问题"。

这是实现缺口，不是文档缺口，记为 `known_gap` 而非待办。

### 附带修掉的分叉

`gate.py` 原本各持一套判断逻辑，v2 的四条新检查只进了 `validate_acceptance.py`。分叉的后果是**弱的那一个成为绕过路径**。
现改为 `gate.py` 直接调用 `validate_acceptance.check`，只保留它独有的锚点注册表交叉校验与 `status.json` 合并。
实测两工具判决完全一致：示例 `provisional` exit 1 / 0 blocker，反面样例 `unaccepted` exit 2 / 4 blocker。

### 新增文档

`docs/93-cross-protocol-findings.md`：三条协议各自的可抄点、实装决策、以及不装的理由。

---

## 2026-12-26 — v0.4.3

`claim_scan.py` 打出的位置可能是错的，这一版让它自己知道。

### 问题

首轮 13 仓清单里，`materials-ria-audit` 记的是 `KAIROS_PROPHET.md:3`、`RETRACTION_LAUNDERING_STUDY.md:7`，
按这两条去仓库根 GET 返回 404。真实路径是 `experiments/prophet/KAIROS_PROPHET.md`、`results/RETRACTION_LAUNDERING_STUDY.md`。
清单本身没有假数字，但它指向的位置不存在——照抄进 `claims.json` 的 `evidence`，门禁永远核不上，等于给了一条看不见的错误来源。

### 改法

`scan_local()` 与 `scan_remote()` 给每条候选补 `exists` 字段：本地用 `os.path.exists(join(root, file))`，远端用 tree 返回的路径集合判定。
`render()` 对 `exists=false` 的位置加 `⚠` 前缀，清单开头写明「带 ⚠ 的登记前必须换成仓库内真实路径」。
只标不删：位置判错不等于数字是假的，扫描器没有资格替人决定删哪条。

### 顺带统一的口径：空声明必须写理由

13 仓里有一批仓库本来就不该有 claim——`surgical-robot-audit` 的候选全是预注册判据（手术时间差 ≥20% = 定量揭示），
`semi-equip-audit` 的 ±5% 是主判据且 C-S2 状态 `EXTERNAL_NOT_RUN`，`hopto-audit` 的 100 跳 ≥80% 同为判据。
这三仓的 `claims.json` 现在写 `claims: []` 加 `zero_claim_reason`，说明「空是因为没有结果，不是因为没登记」。
空数组和空理由在 CI 上同样是绿的，区别只在于：一个是查过了，一个是没查。

## 2026-12-26 — v0.4.2

新增第三种 claim 类型 `quant_claim`：既不是评测也不是检验，但会被对外引用的数字。

### 为什么需要它

`claim_scan.py` 扫出 77 条候选，其中价值最高的一类无法归类：
`leo-constellation-audit` 的「媒体口径 4 万+ 与 3.8 万分项对账，偏差 5.3%，可引用；5.3 万口径偏差 39.5%，不得引用」。
它是 `stat_test` 吗？不是，没有假设检验。是 `general` 吗？也不是，它决定一个数字能不能对外用。

### 规则

`reconciled` 与 `can_be_quoted` 必须为布尔并被机器互相绑定：**未对账却声明可引用 → blocker**。
`reconciled=true` 但 `|deviation| > tolerance` → blocker（判决与自身数字矛盾）。
`can_be_quoted=true` 缺 `quote_scope` → blocker（没说能在哪用）。
不要求 `n`：分项求和不需要样本量，需要对账过程，故允许 `derivation` 替代偏差。

### 首个真实登记

`leo-constellation-audit/protocols/claims.json` 从空声明变为 3 条，全部逐字取自 `docs/RESULTS.md` 第 16–20 行：

| claim | 值 | 判决 | 可引用 |
|---|---|---|---|
| `wanxing-total-38k` | 38000 颗 | 由分项求和（derivation） | 是 |
| `media-40k` | 40000 颗 | 偏差 5.3% ≤ 10% 阈 | 是 |
| `media-53k` | 53000 颗 | 偏差 39.5%，「3 万」无官方分项 | **否** |

实测 exit 1：三条全部 SUPPORTED_WITH_WARNINGS，唯一警告是 `source_date missing`——文档确实没写这个数何时成立。
这警告是对的，不是噪音。

### 传播

13 仓工作流已指向 `frontier-watch@main`，`quant_claim` 对全部生效。11 仓仍是空声明。

---

## 2026-12-26 — v0.4.1

把"接入"推进到"受约束"：13 个审计仓的 `claims.json` 原本全是空的，而空声明下门禁必然通过。这一步补的是那个缺口。

### 新增

| 文件 | 作用 |
|---|---|
| `tools/claim_scan.py` | 扫 Markdown 中带数字的表述，输出位置清单。支持本地目录与远端仓库，不判真伪、不写 claims.json |
| `docs/92-claims-registration.md` | 登记推进说明、首次全量扫描结果、扫描器边界 |

### 首次全量扫描

13 仓、77 条候选，每仓生成 `protocols/claims-todo.md`：

| 仓库 | 候选 | 仓库 | 候选 |
|---|---|---|---|
| `materials-ria-audit` | 18 | `cavegs-audit` | 5 |
| `medimaging-audit` | 16 | `seam-audit` | 3 |
| `semi-equip-audit` | 7 | `evtol-cost-audit` | 3 |
| `ai-compute-audit` | 7 | `hopto-audit` | 1 |
| `surgical-robot-audit` | 6 | `eda-coverage-audit` | 1 |
| `minilidar-supply-audit` | 5 | `solid-state-audit` | 0 |
| `leo-constellation-audit` | 5 | | |

### 扫描暴露的实情

候选不能自动定 kind，因为三类东西混在一起：

- **结果断言**（`medimaging-audit`：Z_eff 误差阈值 5%、实测 0.64% PASS）→ 标准 claim，要 `evidence`/`n`/CI
- **判据而非结果**（`surgical-robot-audit`：手术时间差 ≥20% 才算定量揭示）→ 是阈值，应标 `general`；误判成 `stat_test` 会逼它交 `n_per_group`，对阈值毫无意义
- **口径裁决**（`leo-constellation-audit`：「4 万+」+5.3% 可引用，「5.3 万」+39.5% 不得引用）→ 最该登记，它决定哪个数字能对外用

`solid-state-audit` 命中 0 条，但它只有 3 个 Markdown。**0 候选不等于 0 宣称。**

### 实测

- 本地模式对自己仓库跑：14 个文件、32 条候选，退出 0
- 远端模式对 13 仓跑：全部成功，逐仓生成清单并推送

### 已知边界

漏：中文数字（"三倍"）、区间（"60 到 80"）、跨行数值。
误：预注册阈值表、预算金额表、审计判据。

---

## 2026-12-26 — v0.4.0

v0.3.0 查字段有没有，v0.4.0 查字段之间**是否自相矛盾**。核心判断：一个存在但与自己矛盾的声明，比一个缺失的声明更能说明问题。

### 新增检查（8 条）

| 检查 | 触发 | 判级 |
|---|---|---|
| CI 与 n 自洽 | `ci95 < 0.4 ×` 二项区间下界（按 `pass^k`/`n`/`repeats` 算） | blocker |
| 裁判须报灵敏度 | LLM 裁判缺 `sensitivity`/`specificity`/`labeled_n` | blocker |
| 裁判无信息 | `sensitivity + specificity ≤ 1` | blocker |
| 跨 harness 未钉版本 | `comparison.type=cross_version` 缺 `harness.version`/`task_set_hash` | blocker |
| 预注册时序倒置 | `prereg` 首次提交晚于 `evidence`（git 时间戳） | blocker |
| 选择偏差 | `reported_stat ∈ {max,best,best_of}` | blocker |
| 偷看数据 | `sequential.peeking=true` 无 `alpha_spending` | blocker |
| 覆盖率≠准确率 | `coverage_at_k − selected_accuracy > 0.3` | warning |
| 阴性无等价边界 | `conclusion=null` 无 `equivalence_margin` | warning |
| 成本不可复现 | `budget` 缺 `price_date` | warning |
| 漏报检验 | `stat_test` 条数 > 声明的 `n_tests` | warning |

### 自检发现并修掉的两个缺陷

v0.4.0 推送后立刻拿自己的仓库做首次真实审计，暴露两处问题：

1. **禁词 lint 判自己违规**：`docs/90` 里那张禁词表被当成断言命中 20 次。修法：跳过代码块与行内代码、跳过引号包裹的点名、跨行匹配改为真正的断词检测。修复后本仓文档 0 误报，植入样例三种情形判定均正确。
2. **裁判校正值可以超过 1**：`pass@k=0.99` 配 `sen=0.90/spe=0.85` 校正出 **1.120**，一个不可能的正确率被放过。修法：校正值越出 [0,1] 判 blocker，提示裁判分辨率不足该量级。

第二个缺陷是设计漏洞而不是笔误：Rogan-Gladen 在 `p̂` 接近 1 且特异度不高时会发散。不设上界，等于给"高准确率宣称"开了后门。

### 新增工具

`tools/repro_bounds.py`：ReproBridge 双边区间判定，`容差 = max(t·s·√(1+1/n), 1%·|均值|)`。

意义：区分"数字不同"与"复现失败"。参考值极稳时 1% 下限接管，否则任何诚实复跑都会被判失败。

### 新增文档

`docs/91-field-calibration.md`：**每条阈值从哪来**——带具体数字与来源链接。不收进协议的三条也写了理由。

### 实测

| 样例 | 结果 |
|---|---|
| n=50, p=0.48, ci95=13.9 | 与二项区间 13.85 吻合，pass（并提示 repeats<2） |
| 同参数但 ci95=1.2 | blocker：区间与 n 不自洽 |
| 预注册提交晚于证据 | blocker：事后假设 |
| 裁判观测 0.80 / sen=0.90 / spe=0.85 | 校正后 0.867，偏差 6.7pp 触发警告 |
| 跨版本比较无 harness | blocker：不可比 |
| `reported_stat=best` | blocker：best-of-n 选择偏差 |
| `peeking=true` 无 spending | blocker；补 `O'Brien-Fleming` 后 pass |
| `repro_bounds` 三例 | 相容 / 不相容 / 1% 下限接管后不相容 |

### 降级行为

本机未安装 git，`prereg` 检查在本地降级为 warning（不中断），GitHub Actions runner 自带 git，CI 上按 blocker 生效。这是有意的：门禁不能因为环境缺工具就假装通过。

### 传播

13 个审计仓的工作流 checkout `frontier-watch@main`，因此 v0.4.0 对它们**立即生效**，无需改各仓文件。新增字段全部可选，旧 `claims.json` 不会报错。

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
