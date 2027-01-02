# 127 — 撤回写在台账里，读者看到的原文照旧（EV6）

> 协议索引 v0.5.42 → v0.5.43；`tools/protocol_check.py` v0.4.19 → v0.4.20（149,994 B，184 条断言，新增 EV6）；`tools/claim_scan.py` 仍为 v0.8.3。

**一句话**：台账把某条结论标成「已撤回」，不等于读者在原文里看不到它。EV6 只问一件事——被撤回的 claim，其证据文件里有没有一行字告诉读者这件事被撤回了。

## 现象：撤回只活在台账里

13 仓 59 条 claim 里，声明 `claim_status` 的只有 1 条：

| 仓 | claim id | claim_status | can_be_quoted | evidence |
| --- | --- | --- | --- | --- |
| `materials-ria-audit` | `laundering-control-underestimates-refuted` | `unaccepted` | `false` | `results/RETRACTION_LAUNDERING_STUDY.md` |

这条 claim 的 `quote_scope` 写得很清楚：「反面证据：不得把『对照集低估全领域程度』当作结论引用」。但台账不是读者读的那一页。证据文件 `results/RETRACTION_LAUNDERING_STUDY.md`（5,484 B，64 行）第 22 行仍为原样断言：

```
- 两样本一致指向“极高洗白”；随机样本更高（98.6% > 94.4%），符合预期：大案关注度略高，故对照集**低估**了全领域程度。
```

全文检索：`低估` 命中 1 次（就是第 22 行），`不成立` 0 次，`撤回` 0 次，`不可引用` 0 次，claim id 0 次。OBS-006 那轮逐簇复算（簇稳健 `se_diff=0.026779`、`z=-1.5421`、`p=0.1230`，不显著）推翻的是这句解读，但推翻的证据在 `results/CLUSTER_ROBUST.md`，读者顺着第 22 行走不到那里。

结论：**这条 claim 的撤回，对机器可见、对人不生效**。读者打开证据文件，看到的仍是那句被否的结论。

## 首版范围是错的，这是实测纠正的

EV6 第一版把触发条件写成「`claim_status` 为 `unaccepted`/`revoked`，**或** `can_be_quoted=false`」。理由是两者都是「不该再被引用」。跑 13 仓回归才发现这个合并错了：

| 口径 | 命中 | 影响 |
| --- | --- | --- |
| 撤回态 ∪ 不可引用（首版） | **19 条 / 8 仓** | 3 仓 verdict 由 `pass` 变 `pass_with_warnings`（`surgical-robot-audit`、`minilidar-supply-audit`、`eda-coverage-audit`） |
| 仅撤回态（落地版） | **1 条 / 1 仓** | 仅 `materials-ria-audit` 告警 4 → 5，verdict 不变 |

分开数一遍：

| 类别 | 条数 |
| --- | --- |
| 声明 `claim_status` 四态之一 | 1（`unaccepted`；`accepted`/`provisional`/`revoked` 各 0） |
| `can_be_quoted=false` | 18 |
| 两者兼具 | 1 |
| **仅不可引用、未撤回** | **17** |

17 条是「这条结论不能直接引用」——语境依赖、需带限定、或只对自己仓内部有效——**没有人说它不成立**。要求这 17 条的证据文件写明「本条已撤回」既不成立也不必要；真按首版落地，等于用一个从未约定过的约定去翻 3 个仓的 verdict。所以落地版把范围收回到撤回态：**撤回是结论被否，不可引用是引用纪律，两件事不能共用一条规则。**

这一条记在这里，是因为首版差一点就这么发了：如果只看「1 条 claim 声明了状态」就写检查、写完不再跑全量回归，19 条命中不会暴露，3 个仓的 verdict 翻转会被当成「新检查的正常代价」写进 CHANGELOG。

## 落地：EV6 读状态，不读引用标志

`check_retraction_marked()`：

| 条件 | 行为 |
| --- | --- |
| `claim_status` ∈ {`unaccepted`, `revoked`} | 进入检查；其余状态与未声明状态一律不看 |
| 证据文件里出现该 claim id | note：`… is marked in … , where a reader will see it` |
| 未出现 | **warning**：`… never names … : the sentence a reader sees still stands, and the withdrawal exists only in the ledger` |

边界（都是为了避免同一错误报两次或误伤）：

- 证据是 URL（含 `://`）时不检查——仓外页面不归门禁管。
- 无 `--repo` 时不检查——没有仓根就无从判断「读者在哪读」。
- 证据文件不存在时静默——文件缺失由 EV1 负责，EV6 不重复报。
- 不判断被撤回的结论是否「真的不成立」。EV6 只管撤回有没有到达读者，真值判断在人在复算。

## 回归

| 仓 | v0.4.19 | v0.4.20 | EV6 命中 |
| --- | --- | --- | --- |
| `materials-ria-audit` | `pass_with_warnings`（4 warn） | `pass_with_warnings`（5 warn） | `laundering-control-underestimates-refuted` |
| 其余 12 仓 | — | 与 v0.4.19 逐仓相同 | 0 |

13 仓快照离线回归：差异 1/13，verdict 变化 0，`n_claims`/`doc_lint` 无变化，因此 `protocols/verdict-baseline.json` 无需更新，差分应为 `no drift`。自测 178 → 184 条断言（`EV6a`–`EV6f`），离线通过。

## 下一个动作不是改检查，是改原文

EV6 的产出不是「又一条告警」，而是指出了一个真实缺陷的位置。正确处置是在 `results/RETRACTION_LAUNDERING_STUDY.md` 第 22 行加标记（点名 claim id、写明该解读在簇稳健口径下不成立、指向 `results/CLUSTER_ROBUST.md`），而不是把 EV6 关掉或降级。告警在改对原文之后自然消失——这是这条检查唯一被设计成会消失的方式。

## 未覆盖

- 只查 `claim_status` 声明的撤回。台账里 `note` 写了「此结论已否」但没声明状态的情形，EV6 看不见（当前 0 例）。
- 只在证据文件内做 id 字符串匹配。改用自然语言写「此解读已撤回」而不写 id 的，会被判成未标记——宁可误报，不猜语义。
- `can_be_quoted=false` 的 17 条不做任何检查，已在上文说明理由。

## 发布后实测（v0.4.20 已进 13 仓 CI）

13 仓 `workflow_dispatch` 全部 success，`toolkit-sha.txt` 13/13 指向 `504a8ae2d0`，从 `protocol-gate-result` artifact 直读门禁 JSON：

| 项 | 结果 |
| --- | --- |
| 可读仓 | 13 / 13（`leo-constellation-audit` 首次 `list_-1` 网络失败，重读成功） |
| claims 合计 | 59 |
| verdict | `pass` 5 / `pass_with_warnings` 8 / `fail` 0（与基线逐仓一致） |
| `doc_lint` | 1（`solid-state-audit/PROTOCOLS.md:50`，未变） |
| 告警合计 | 17 |
| **EV6 命中** | **1**，`materials-ria-audit` / `laundering-control-underestimates-refuted` |
| 基线差分 | `tools/verdict_baseline.py` 退出码 0，无 drift；仅有 `tool_version` v0.4.19 → v0.4.20 与 `toolkit_sha` 两类 notice |

EV6 的原文告警：

```
unaccepted but results/RETRACTION_LAUNDERING_STUDY.md never names
'laundering-control-underestimates-refuted': the sentence a reader sees still
stands, and the withdrawal exists only in the ledger
```

## 原文已修，告警按设计消失

`results/RETRACTION_LAUNDERING_STUDY.md` 第 22 行未改动（保留为当时解读的记录），其下新增一行撤回标记：点名 claim id `laundering-control-underestimates-refuted`、写明 `claim_status: unaccepted`、给出簇稳健数字（`se_diff=0.026779`、`z=-1.5421`、`p=0.1230`）、指向 `results/CLUSTER_ROBUST.md`。文件 5,484 B → 5,881 B，CRLF 0，commit `42fc5a20c7`，逐字节回读 MATCH。

改后重跑 `materials-ria-audit`（run `53289854503`，success）：EV6 由 warning 变 note——`unaccepted is marked in results/RETRACTION_LAUNDERING_STUDY.md, where a reader will see it`；该仓告警 5 → 4，verdict 仍 `pass_with_warnings`，`n_claims` 6、`doc_lint` 0 均未变，基线差分仍无 drift。

这就是这条检查的工作方式：**告警是缺陷坐标，不是要长期背着的负担。修原文之后它自己会走。**
