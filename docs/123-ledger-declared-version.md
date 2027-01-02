# 123 台账自称的判据集版本：一个被复制了 13 次的模板值

## 问题

13 个审计仓的 `protocols/claims.json` 顶层都有一个 `protocols_version` 字段。它本应回答一个可审计的问题：**这批 claim 是按哪一版判据集写下来的**。如果这个值可信，维护者就能判断某条结论的登记依据是否需要随判据升级而重审。

实测这个值不可信，而且错得很整齐。

## 普查（2027-01-02，13 仓远端 main）

| 仓 | `protocols_version` | claim 数 |
| --- | --- | --- |
| surgical-robot-audit | v0.4.2 | 2 |
| semi-equip-audit | v0.4.2 | 1 |
| seam-audit | v0.4.2 | 3 |
| minilidar-supply-audit | v0.4.2 | 4 |
| medimaging-audit | v0.4.2 | 9 |
| materials-ria-audit | v0.4.2 | 6 |
| hopto-audit | v0.4.2 | 0 |
| evtol-cost-audit | v0.4.2 | 3 |
| eda-coverage-audit | v0.4.2 | 2 |
| cavegs-audit | v0.4.2 | 5 |
| ai-compute-audit | v0.4.2 | 9 |
| solid-state-audit | v0.4.3 | 11 |
| leo-constellation-audit | v0.4.14 | 4 |

字段存在率 13/13，取值分布 11 / 1 / 1。而同一时间 13 仓的 CI 实际门禁版本是 v0.4.17——workflow 全部 checkout `frontier-watch@main`，13 仓 `toolkit-sha.txt` 指向同一个 toolkit commit。

也就是说：13 个仓在台账里自称按 v0.4.2 到 v0.4.14 的判据集写，实际却一直被 v0.4.17 判定。这中间的十几次判据变更，没有任何一处在台账里留痕。

## 值的来源：模板硬编码

`protocols/claims.example.json` 第 3 行：

```json
"repo": "example",
"protocols_version": "v0.4.2",
"note": "复制到目标仓 protocols/claims.json 后填写；未列出的数字不进门禁。新增字段全部可选。",
```

模板自己写明了「复制后填写」，但它给了一个看起来像真值的 `v0.4.2`。11 个仓的取值与模板逐字相同——不是「11 个仓都在 v0.4.2 时期登记过」，而是这 11 个仓从未改动过这一行。

另外两个仓改过：`solid-state-audit` 写 v0.4.3（对应 `claim_scan.py` v0.4.3 时期重扫台账那次），`leo-constellation-audit` 写 v0.4.14（对应 v0.4.14 落地 `source_date_absent_reason` 并命中它三条 claim 那次）。两处都对应「该仓最后一次改台账时工具的版本」——这确认了字段的语义是**写台账时的工具版本**，不是台账格式版本，也不是协议索引版本（协议索引是 v0.5.x，命名空间不同）。

## 消费者审计：零

| 位置 | `protocols_version` 出现次数 |
| --- | --- |
| `tools/protocol_check.py`（139365 B） | 0 |
| `tools/claim_scan.py`（34851 B） | 0 |
| `docs/` 全部 43 个 md | 0 |
| 13 仓 `README.md` | 0 |

没有代码读它，没有文档定义它，没有仓解释它。它不是「读得不严」，是根本没有读者。

顺带把台账顶层键的消费者一次查清：

| 顶层键 | 被 `protocol_check.py` 读取 |
| --- | --- |
| `claims` | 是 |
| `zero_claim_reason` | 是（EV3） |
| `repo` | 否 |
| `note` | 否 |
| `protocols_version` | 否 |
| `unregistered_note` | 否 |

`repo`／`note`／`unregistered_note` 不读是可以接受的——它们是给人看的说明文字，不承担机器语义。`protocols_version` 不同：它的形式（`vX.Y.Z`）看起来就是机器可比的，位置（台账顶层）看起来就是元数据，读起来就是在陈述事实。一个形式与位置都像机器语义、实际无人校验的字段，和一句写在文档里的断言没有区别。

## v0.4.18 落地 EV4

不要求它等于当前门禁——那会篡改历史（`solid-state-audit` 确实是在 v0.4.3 时期写的），也会让每次工具升级都要改 13 个仓的台账。只做三件机器能判断的事：

| 情形 | 判定 | 理由 |
| --- | --- | --- |
| `protocols_version` 不是 `vX.Y.Z` | warning | 不可解析的值无法与任何判据集对应 |
| 高于当前 `VERSION` | blocker | 台账不能声称按一个尚不存在的判据集写过 |
| 低于当前 `VERSION` | note | 台账写得比门禁早，之后新增的检查只在声明了对应字段处生效 |
| 缺失 | 静默 | 字段可选 |
| 等于当前 `VERSION` | 静默 | 一致 |

JSON 输出的 `ledger` 对象增加三个字段：`declared_version`（原值）、`tool_version`（当前门禁）、`version_lag`（布尔）。文本输出在 `ledger` 块里多一行 `declared version`。

滞后只记 note，不进 `verdict`。这一条是刻意的：**版本滞后是常态，不是缺陷**。台账写得早是正常的，把常态判成告警会让 13 个仓同时变 `pass_with_warnings`，把真正的告警淹没掉。

自检 167 → 173 断言（EV4a–EV4f）。

## 变体实测

同一份 `leo-constellation-audit` 真实台账，只改 `protocols_version`，v0.4.17 与 v0.4.18 对跑：

| 变体 | v0.4.17 | v0.4.18 | v0.4.18 ledger 输出 |
| --- | --- | --- | --- |
| P0 原样（v0.4.14） | fail | fail | note 1 条 |
| P1 改 v0.4.18 | fail | fail | 静默 |
| P2 改 v9.9.9 | fail | fail | blocker 1 条 |
| P3 改 `0.4.2` | fail | fail | warning 1 条 |
| P4 删除字段 | fail | fail | 静默 |
| P5 改 v0.0.1 | fail | fail | note 1 条 |
| P6 改 v0.4.17 | fail | fail | note 1 条 |
| P7 改数值 0.42 | fail | fail | warning 1 条 |
| P8 改 v0.4 | fail | fail | warning 1 条 |

`leo` 台账本地基线本身就是 `fail`（缺 repo 上下文时 EV1 找不到 evidence 文件），所以这组只能证明判定分支正确，证明不了 `verdict` 翻转。补一组干净合成台账（单条 `general` claim，evidence 指向真实存在的本地文件，`--repo` 指向含该文件的目录）：

| 变体 | v0.4.17 | v0.4.18 |
| --- | --- | --- |
| A 无该字段 | pass_with_warnings | pass_with_warnings |
| B 声明 v0.4.18 | pass_with_warnings | pass_with_warnings |
| C 声明 v9.9.9 | pass_with_warnings | **fail** |
| D 声明 `0.4.2` | pass_with_warnings | pass_with_warnings（ledger warning 1 条） |
| E 声明 v0.4.2 | pass_with_warnings | pass_with_warnings（lag 为真） |

C 是唯一的 verdict 翻转，符合设计：只有「声称按未来判据集写过」是硬错。A／B／E 不变，D 的 warning 存在但被基线已有的 warning 吸收。

## 13 仓回归

v0.4.17 与 v0.4.18 在 13 仓真实台账上逐仓对跑（同一 `--claims`、同一空 `--docs`、均不传 `--repo`，只比差异不比绝对值）：

- verdict 差异 **0 / 13**
- 逐 claim `status` 差异 **0 / 13**
- 新增 note 合计 **13** 条，全部是 EV4 滞后 note
- 新产出 blocker 0 条、新产出 warning 0 条（`hopto-audit` 的 warning 是 EV3 的既有空台账提示）

## 没有改 13 仓的数据

11 个仓的 `v0.4.2` 是模板残留，不是事实。但改它需要各仓作者回答一个我无权代答的问题：这批 claim 究竟是在哪一版判据集下写的？`solid-state-audit` 的 11 条 claim 横跨多次登记，可能对应不同版本；`surgical-robot-audit` 的 2 条在 v0.4.2 之后补登过（note 里写明 v0.8.2 扫描器补量级信号后才登记）。把这些统一改成当前版本是编造，统一改成某个历史版本也是编造。

可做的只有两件，都做了：让门禁把这个差异显示出来（EV4），以及不再让模板继续散播一个假值。

`protocols/claims.example.json` 的 `protocols_version` 由 `"v0.4.2"` 改为 `"vX.Y.Z"`，并在 `note` 里写明该字段的语义与作用范围。模板从未被任何代码引用（`claims.example.json` 在 `protocol_check.py` 中出现 0 次），改它不影响任何判定。

## 登记 OBS-018

`OBS-018`：台账自称的判据集版本与门禁版本脱节，且该字段在协议库、工具、扫描器、仓文档中均无定义与消费者。

`status = landed`（EV4 已把差异变成机器输出）。

不做的部分写清楚边界：

- **不强制等于当前版本**：会篡改历史，且每次升级要改 13 仓台账
- **不删字段**：会丢失「按哪版写」的登记意图
- **不把滞后升为 warning**：滞后是常态，升告警会 13 仓同时变色

`next_trigger`：出现「台账声明的版本与实际判定集不符、且该不符改变了结论」的具体实例——例如某仓 claim 依赖一个只在更高版本才引入的字段，而该字段在那仓声明的版本里语义不同——才考虑引入 per-check 引入版本表，并把滞后从 note 升为 warning。在此之前，滞后只作信息输出。

## 13 仓 CI 实测（v0.4.18）

13 仓 `workflow_dispatch` 全部完成，`toolkit-sha.txt` 一致指向 `1e20c59f05`，从 `protocol-gate-result` artifact 直读：

| 仓 | verdict | n_claims | exit | declared | lag |
| --- | --- | --- | --- | --- | --- |
| `surgical-robot-audit` | `pass` | 2 | 0 | v0.4.2 | True |
| `solid-state-audit` | `pass_with_warnings` | 11 | 1 | v0.4.3 | True |
| `semi-equip-audit` | `pass_with_warnings` | 1 | 1 | v0.4.2 | True |
| `seam-audit` | `pass` | 3 | 0 | v0.4.2 | True |
| `minilidar-supply-audit` | `pass` | 4 | 0 | v0.4.2 | True |
| `medimaging-audit` | `pass_with_warnings` | 9 | 1 | v0.4.2 | True |
| `materials-ria-audit` | `pass_with_warnings` | 6 | 1 | v0.4.2 | True |
| `leo-constellation-audit` | `pass_with_warnings` | 4 | 1 | v0.4.14 | True |
| `hopto-audit` | `pass_with_warnings` | 0 | 1 | v0.4.2 | True |
| `evtol-cost-audit` | `pass` | 3 | 0 | v0.4.2 | True |
| `eda-coverage-audit` | `pass` | 2 | 0 | v0.4.2 | True |
| `cavegs-audit` | `pass_with_warnings` | 5 | 1 | v0.4.2 | True |
| `ai-compute-audit` | `pass_with_warnings` | 9 | 1 | v0.4.2 | True |

逐仓 verdict 与 v0.4.17 一致 13/13，合计 59 claim、`pass` 5 / `pass_with_warnings` 8 / `fail` 0，`doc_lint` 仍为 1。13 仓 `version_lag` 全部为真，ledger 各新增 note 1 条，新产出 blocker 与 warning 均为 0（`hopto-audit` 的 warning 是 EV3 既有空台账提示）。

`declared_version` 从 artifact 读回与普查值逐仓相符：11 个 v0.4.2、`solid-state-audit` v0.4.3、`leo-constellation-audit` v0.4.14。此后任一仓的 gate JSON 都能读到「这份台账照哪一版判据集写」以及它落后多少，这个信息此前不存在。

取证边界：v0.4.17 那轮的 artifact 读取只保存了汇总，未留存逐 claim `status`，所以 CI 层只比 verdict 与总数；claim 级一致性由本地对 13 仓全部 59 条 claim 的两版逐条对跑承担（差异 0/13）。
