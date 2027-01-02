# 126 13 仓的判定结果没有基线：每次发版靠人手读 13 个 artifact

## 问题

13 个审计仓的工作流用 `actions/checkout` 拉 `YIMENGLAOSHI/frontier-watch`，`ref: main`。也就是说：**判定一个仓的门禁，由工具仓 main 的 HEAD 决定，不由被判定仓决定。**

这个设计让升级变成一次推送即可覆盖 13 仓，代价是同一个仓的 verdict 可以在它自己一个字节都没改的情况下变化。实例不用找，本会话里就有：v0.4.16 → v0.4.17 那一版只改了 `doc_lint` 的排除规则，13 仓 `doc_lint` 合计从 8 条降到 1 条，期间没有任何仓被编辑。verdict 没翻（`solid-state-audit` 本来就是 `pass_with_warnings`），但告警数变了，而这正是「判定侧变了、被判定侧没变」的形态。

问题不在升级本身，在**记录方式**。每一次发版，「这次改动有没有动到某个仓的结论」都是由人逐个读 13 个 artifact 得出，然后写进 CHANGELOG 的散文表格里。本会话从 v0.4.15 到 v0.4.19 共 5 轮发布，每轮 13 个 artifact，合计约 65 次人工读数。其中 v0.4.18 与 v0.4.19 两轮的结果确实留在本地（`temp/verdict_v0418.json` 与 `temp/verdict_v0419b/`），但它们是临时目录里的东西：未入库、无版本、无格式约定，下一次对话就失联。

所以这个问题的准确表述是：**上一轮 13 仓的判定结果在哪里**——答案是「在上一次对话的记录里」。它不可机读、不可比对、不可复现。而「判定是否漂移」这个判断，本质是一次差分，需要两个可读的端点。

## 普查（2027-01-02）

先量现状，四条：

| 项 | 实测 |
| --- | --- |
| 13 仓工作流对 `frontier-watch` 的 `ref` | `main`，13/13，无一固定到 commit |
| 仓内声明「我被哪一版门禁判定」的位置 | 0/13（唯一的版本类字段是 `claims.json` 的 `protocols_version`，OBS-018 已证为模板残留且零消费者） |
| `frontier-watch` 内的 verdict 基线 | 0 处。`protocols.json` 的 `ci` 段只记 `adopted_by` 名单，不记各仓 verdict |
| 历史判定记录 | CHANGELOG 散文表格（不可机读）+ `temp/` 快照（未入库） |

第 1 条与第 4 条合起来构成缺口：判定结果会变，且变化的唯一记录是不可机读的散文。

顺带说清一个容易混淆的点：`protocol-gate-result` artifact 本身是好的，它把证据强度从 job/run 级抬到了门禁自身 verdict 级（v0.4.16 起）。但 artifact 有保留期，且每个仓只保存自己那一次；**artifact 解决「这一次读得到」，不解决「和上一次比」。**

## 落地：`tools/verdict_baseline.py` 与 `protocols/verdict-baseline.json`

新增一个工具（v0.1.0，15,555 B）与一份基线（13 仓）。工具做三件事：读每仓最近一次 `protocols.yml` 成功完成的 run，从中取 `protocol-gate-result` artifact，把门禁 JSON 归约成六个可比的字段，与基线差分。

**归约字段与判据**：

| 字段 | 含义 | 变化时的归类 |
| --- | --- | --- |
| `verdict` | `pass` / `pass_with_warnings` / `fail` | **drift** |
| `n_claims` | 该仓被判定 claim 数 | **drift**（分母变了，每条已登记 claim 的分量随之变） |
| `doc_lint` | 命中位置集合（`file:line`） | **drift** |
| `tool_version` | 门禁自述版本 | notice（解释漂移，本身不是漂移） |
| `claims_todo` | 清单声明版本 | notice |
| `version_lag` | 台账版本是否滞后 | notice |

**为什么 `doc_lint` 按 `file:line` 而不是按词**：修句子但保留那个词，不应被读成漂移；而同一文件换到另一行，说明那句话被改写过，应当重读——所以行号平移判 drift。这条取舍会带来噪声（纯排版调整也会触发），但方向是「宁可多看一眼」。

**退出码**：0 无漂移，1 有 drift，2 有仓读不到，3 用法错误。读不到的仓**不会被静默跳过**——它会以 `artifact` 字段进 diff，severity 记 `missing`。这一条是照 v0.8.0 的教训写的：读取失败与「没有内容」在输出上必须可区分。

**自测 12 条断言**（`--self-test`，离线）：相同状态产出空 diff；verdict 变化判 drift；`n_claims` 变化判 drift；新增 lint 命中判 drift；同一文件换行判 drift；仅门禁升级时六个字段全为 notice 且条数精确；仓丢失报 `missing`；新加入的仓报 notice；artifact 读不到报 `missing` 且带原因；`render()` 把 lint 集合收成计数加增删 id；空 diff 输出一句话而不是空串；`normalise()` 恰好保留六个字段。

**基线内容**（2027-01-02，门禁 v0.4.19）：

| 仓 | verdict | n_claims | doc_lint | 清单声明 |
| --- | --- | --- | --- | --- |
| `surgical-robot-audit` | `pass` | 2 | 0 | v0.8.3 |
| `solid-state-audit` | `pass_with_warnings` | 11 | 1（`PROTOCOLS.md:50`） | v0.8.3 |
| `semi-equip-audit` | `pass_with_warnings` | 1 | 0 | v0.8.3 |
| `seam-audit` | `pass` | 3 | 0 | v0.8.3 |
| `minilidar-supply-audit` | `pass` | 4 | 0 | v0.8.3 |
| `medimaging-audit` | `pass_with_warnings` | 9 | 0 | v0.8.3 |
| `materials-ria-audit` | `pass_with_warnings` | 6 | 0 | v0.8.3 |
| `leo-constellation-audit` | `pass_with_warnings` | 4 | 0 | v0.8.3 |
| `hopto-audit` | `pass_with_warnings` | 0 | 0 | v0.8.3 |
| `evtol-cost-audit` | `pass` | 3 | 0 | v0.8.3 |
| `eda-coverage-audit` | `pass` | 2 | 0 | v0.8.3 |
| `cavegs-audit` | `pass_with_warnings` | 5 | 0 | v0.8.3 |
| `ai-compute-audit` | `pass_with_warnings` | 9 | 0 | v0.8.3 |

合计 59 claim、`pass` 5 / `pass_with_warnings` 8 / `fail` 0，与 v0.4.19 那轮人工读数逐仓一致——基线写进去的就是那一轮的结果，不是另测一套。

**变异验证**：把基线副本改成三个错值（`solid-state-audit` verdict 改 `pass`、`surgical-robot-audit` n_claims 改 3、`medimaging-audit` 加一条 lint）外加一处门禁版本推进（`hopto-audit` 改 v0.4.20），用真实基线跑差分：

```
drift     medimaging-audit         doc_lint    0 hits -> 1 hits +RESULTS.md:31
drift     solid-state-audit        verdict     pass_with_warnings -> pass
drift     surgical-robot-audit     n_claims    2 -> 3
notice    hopto-audit              tool_version v0.4.19 -> v0.4.20
```

3 drift + 1 notice，分类正确，退出码 1。同一份基线与自己差分得 `no drift: 13 repos match the baseline`，退出码 0。

## 为什么工具不进 CI

读 13 个别的仓的 artifact 需要一个能读这些仓的 token。把它放进 CI 就要在 workflow 里挂一个跨仓只读凭据，而这台 runner 跑的是被审计方自己的仓库——给 13 个仓各配一份能读别人的 token，风险大于收益。

因此分工是：**CI 只跑 `--self-test`（离线、无网络、无凭据），差分由人手动跑并提交新基线。** 这与 `claim_scan.py` 的定位一致：工具列出候选，登记是人的决定；这里工具列出漂移，接受漂移也是人的决定。

基线更新走 `--update`，且**拒绝在有任何仓读不到时写基线**——一份缺了几个仓的基线，会让「这些仓没漂移」与「这些仓没读到」变得不可区分，正是 v0.8.0 修掉的那个 bug 的同类。

## 边界

- 只比「最近一次有 artifact 的 run」。中间跳过的几次 run 的抖动看不见；如果某仓连续三次 run 都失败于 `exit 2`，基线只会读到最新的那次。
- `doc_lint` 按 `file:line` 比较，纯排版导致的整段位移会被判 drift。有意的噪声，代价是多看几眼。
- 基线是人工 `--update` 写入的，没有签名。它的作用是**让变化可见**，不是防止变化；任何人改基线即可让漂移消失。真正的把关仍在评审。
- `toolkit_sha` 只作信息记录，不进 drift/notice 判据的主列（单独一条 notice）。本轮基线里 2 仓（`surgical-robot-audit`、`hopto-audit`）指向 `f5bf81e2f4`，其余 11 仓指向 `4c4179cb48`：两者门禁版本同为 v0.4.19，sha 差异只反映 main HEAD 前移，不代表判定不同。
- 基线只覆盖 verdict 侧，不覆盖 `claims.json` 内容。台账改动导致 `n_claims` 变化时会报 drift，但改动本身是否合规仍由门禁判。