# 128 — EVAL-005 的八条已知缺口，逐条钉成可复跑的判定

> 协议索引 v0.5.44 → v0.5.45；`tools/protocol_check.py` 仍为 v0.4.20（149,994 B，184 条断言），`tools/claim_eval` 相关工具 `tools/eval_validity.py` 仍为 v0.4.0（51,653 B，111 条断言）。本轮无门禁代码改动。

**一句话**：`docs/102` §6 列的八条缺口是「文档承认的边界」，本轮把它们变成八条可复跑的判定——每条给探针、给判定、给合规成本；结论是不新增任何检查，因为 13 仓里 EVAL-005 的真实落点是零。

## 1. 真实形态：EVAL-005 在 13 仓零落点

先数，再决定写不写检查。本轮量到的形态：

| 项 | 实测 |
| --- | --- |
| 13 仓 claims 合计 | 59（`quant_claim` 50 / `general` 7 / `stat_test` 2） |
| `kind=agent_eval` | **0 条** |
| 13 仓 274 个 `.json/.md/.py/.yml/.txt/.csv` 文件中 `contamination` | 0 处 |
| 同上，`method_limit` / `eval_total_evidence` / `zero_detection_meaning` / `runtime_retrieval` / `eval_validity` | 各 0 处 |
| 13 仓 `.github/workflows/protocols.yml` | 13/13 各 2,302 B，均只调 `protocol_check.py`（出现 1 次），`eval_validity` 出现 0 次 |
| `frontier-watch/.github/workflows/selftest.yml` | 1,118 B，6 个步骤，含 `eval_validity.py --self-test`——**只跑离线断言，从不对仓内数据运行** |

也就是说：C1–C27 这 27 条细粒度判据，从未判过任何一个被审计仓的真实声明；门禁侧与评测有关的唯一入口是 `check_agent()`，而它由 `kind == "agent_eval"` 一个字符串唯一触发，59 条 claim 里 0 次触发。

## 2. 门禁的 EVAL-005 臂只读 11 个字段，不读评测实质

`check_agent()` 做的事：`AGENT_REQUIRED` 11 个字段存在性（`id`/`kind`/`evidence`/`k`/`n`/`pass_at_k`/`pass_pow_k`/`ci95`/`paired`/`repeats`），然后 8 类算术——`pass_pow_k ≤ pass_at_k`、`pass@k - pass^k` 的可靠性塌陷、`ci95` 与二项 CI 的上下界比较、`pass^k=1.0` 时的 Clopper-Pearson 下界、`paired`/`repeats`、`reported_stat` 的 selection bias、`coverage_at_k` 与 `selected_accuracy` 的容量差、`judge` 的敏感度/特异度与 Rogan-Gladen 校正。`contamination`、`validation`、`runtime`、`prompt_template_hash`、`saturation` 五个块一个字段都不读。

拿 `protocols/eval.example.json` 第二条（`example-ngram-no-limit`）做探针：这条在 `eval_validity.py` 下是 `unaccepted`，三条 blocker 分别是「`claim=clean` 无 `detected`」「`ngram` 未写 `method_limit`」「字符串级方法不能单独支撑 `clean`」。补上 `check_agent` 要求的数值字段后喂给门禁 v0.4.20，只改 `kind` 一个值：

| 探针 | `kind` | 门禁 verdict | 门禁结果 | 同一份 JSON 的 `eval_validity` 判定 |
| --- | --- | --- | --- | --- |
| A1 | `agent_eval` | **`pass`** | `status=supported`，0 blocker 0 warning | `unaccepted`（3 blocker） |
| A2 | `quant_claim` | `fail` | 拦的是 `reconciled` / `can_be_quoted` / `source_date`，与评测无关 | `unaccepted`（同上） |
| A3 | `general` | `pass_with_warnings` | 唯一 warning：`kind=general: no protocol applies` | `unaccepted`（同上） |

三件事同时成立：**规则集完全由 `kind` 选择**；**`agent_eval` 是唯一会碰到评测规则的入口**；**碰到时它放行的正是 `eval_validity` 判死的声明**。这不是一个已发生的误判——13 仓 0 条 `agent_eval`，这臂从未被真实数据触发——但它意味着 EVAL-005 在门禁里目前只是「字段在不在、数字自洽不自洽」，评测有效性本身没有读者。

## 3. 八条缺口：逐条探针

用 `tools/eval_validity.py` v0.4.0（`--self-test` 111 条断言通过）对 `eval.example.json` 的合规样例做定点替换，每条只改一个字段。

| # | 缺口（docs/102 §6） | 探针 | 判定 | 结论 |
| --- | --- | --- | --- | --- |
| 1 | `method_limit` 质量无法机器判定 | 两支边界都写成 `没有边界问题`（6 汉字） | `provisional`，0 blocker | 通过；写成 `无`（1 字）→ `unaccepted`，占位符表拦下。**合规成本 = 6 个汉字** |
| 2 | `eval_total_evidence` 只判「指得到」 | 定位改成 `README 表 7 第 4 行（编造，实际不存在）` | `provisional`，note 原文 `eval_total_source=official backed by evidence: README 表 7 第 4 行（编造，实际不存在）` | 编造串被当成出处采信 |
| 3 | `method_union_coverage` 是自述数字 | 合规样例本身两支各填 1055（= `eval_total`） | `provisional`，note `lower bound 1055 covers scanned 1055` | 每支填满即通过，真实漏检率仍不可知 |
| 4 | `zero_detection_meaning` 是自述枚举 | `true_zero` | `provisional`，note `方法适用且确实零检出` | 「适用」由声明方自述，工具无法验证 |
| 5 | `eval_total_source` 无法交叉核验 | 同 #2；另测不写定位 | 写了编造定位 → `provisional`；不写定位 → `unaccepted`（C25 blocker） | C25 只挡「不写」，不挡「编一个」 |
| 6 | 时间保护豁免仍可能被滥用 | `example-time-protected` 的 `eval_date_evidence` 换成编造串 | **`accepted`**，0 warning，note `eval_date assignment backed by evidence: 官方发布说明（编造，未给可定位条目）` | 纯时间保护路径上，编造出处连 warning 都不产生 |
| 7 | 「语义级」本身仍是黑箱 | `methods=["model_based"]` + `method_limits={"model_based":"没有边界问题"}` | `provisional` | C18 放行 `clean`、C20 只要求写了边界，两条合起来不保证盲区小 |
| 8 | C24 方法适用性是粗分类 | 同 #7 探针 | `provisional`，note `方法适用且确实零检出（model_based）` | `model_based` 被自动视为检测型，工具不问它在 1055 题上是否适用 |

八条全部复现。第 6 条最值得记：docs/102 说 C26「要求日期出处但只警告」，实测更弱一层——**给了编造出处时连 warning 都没有，只有一条写着「backed by evidence」的 note**。警告只在出处缺失时出现。

## 4. 为什么不新增检查

三条理由，都落在实测上：

1. **真实形态是零**。0 条 `agent_eval`、0 处 `contamination`。此刻加一条 EV7 检查（例如「`agent_eval` 带评测块而未被 `eval_validity` 判定」），13 仓命中 0、verdict 全部不变——这正是 `OBS-009` / v0.5.25 处理过的形态：窄口零命中不发布新检查，改登记观测项。
2. **加字段不解决，只是把缺口换个位置**。八条缺口的共同结构是「能检查声明的一致性，不能检查声明为真」。若为了让 #1 可判而要求边界说明含失效动词，一张否定词表既挡不住「这里没有边界问题」，又给写了废话的声明制造合规外观——docs/102 §6 已经为此拒绝过一次，本轮探针给出的是同一结论的量化版本：现在通过需要的成本是 6 个汉字，加了结构检查后成本会变成 6 个汉字加一个动词。
3. **门禁与细工具的接缝才是真问题，而它需要先有真实实例**。A1/A2/A3 证明规则集由 `kind` 选择，所以「把评测声明写成 `general`」比「写成 `agent_eval`」更容易过闸（前者只吃一条 warning）。这条接缝的修补方式不是加字段，而是让 `agent_eval` 必须附带 `eval_validity` 的判定输出；但在第一条真实 `agent_eval` claim 出现之前，无法验证这个要求会不会把合法声明全部拦死。

## 5. 本轮落地与不落地

**落地**：本文档、`protocols/protocols.json` 的 `OBS-023` 条目、`CHANGELOG.md` 条目。

**不落地**：不改 `tools/protocol_check.py`（`check_agent` 保持现状，不搬 C1–C27 进门禁）；不改 `tools/eval_validity.py`（八条缺口不在本轮修补）；不改 `protocols/eval.example.json`（七条示例的判定与 docs/102 描述一致，探针用的是副本）；13 仓 workflow 不动。

## 6. 复跑方式

```bash
# 八条缺口的判定（离线）
python tools/eval_validity.py --claims <probe.json> --json
python tools/eval_validity.py --self-test

# 门禁侧的 EVAL-005 臂（离线，需一个含 evidence 指向文件的 --repo）
python tools/protocol_check.py --claims <probe.json> --docs <docs> --repo <repo> --json
```

探针文件与判定输出保存在 `temp/probe_gap/`、`temp/probe_eval/`（本地工作区，不进仓）。

## 7. 与既有观测的关系

- 与 `OBS-018`（台账声明的版本没有读者）同族但不同层：那一条是「字段有值、没人读」，本条是「工具判得动、没有入口」。
- 与 `OBS-014`（证据内容与 claim 数值矛盾）不同：那条问证据里有没有这个数，本条问声明本身能不能被判定为真。
- 与 `OBS-015`（文档声称某字段存在、实测零存在）相邻：本轮顺带核了一处**文档与代码的严重度差异**——docs/102 写 C26「只警告」，实测给了编造出处时是 note 不是 warning。差异方向是文档比代码更严，故修文档表述，不改代码。

## 8. `OBS-023` 的 next_trigger

出现第一条 `agent_eval` claim 进入任一被审计仓的 `protocols/claims.json`（或任一仓文件中出现 `contamination` 块）时：要求该 claim 在 `note` 里给出 `eval_validity.py --claims` 的输出定位，并把「`agent_eval` 携带 `contamination`/`validation`/`runtime` 块而门禁未判」从无提示升为 blocker，同跑 13 仓全量回归给出逐仓 verdict 差异。在此之前不扩 `check_agent`、不把 C1–C27 搬进门禁。
