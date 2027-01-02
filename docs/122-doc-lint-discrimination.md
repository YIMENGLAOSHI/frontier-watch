# 122 · 措辞检查为什么判错了八次

> `tools/protocol_check.py` v0.4.16 → v0.4.17。`doc_lint` 保留八个禁用词，新增四类排除和一个文件级跳过。对应 `OBS-017`。

## 1. 先看它到底抓到了什么

13 仓 CI 跑完，`doc_lint` 一共 8 条存量告警。全部是同一个词：`已验证`。其余七个词（`显著提升`、`大幅提升`、`基本成立`、`大致可靠`、`毋庸置疑`、`业界领先`、`完全解决`）零命中。

8 条逐条读原文：

| 位置 | 原文 | 这是什么 |
| --- | --- | --- |
| `solid-state-audit/PROTOCOLS.md:50` | 5.4 已验证但未满足的告警不靠放宽格式消除 | 修饰内部对象 |
| `medimaging-audit/protocols/claims-todo.md:46` | C-M1 已验证测量链（PC 0.64% / DE 1.5% / EIG 不可分，负对照 20/20） | 引用被审计对象原文，来源在同行第一列 |
| `medimaging-audit/external/PREREGISTRATION.md:37` | C-M1 已验证测量链（同上） | 预注册原文本身 |
| `materials-ria-audit/README.md:51` | ## L0 · 已验证锚点图谱（`registry/anchors.json`） | 来源以行内代码路径给出 |
| `materials-ria-audit/README.md:72` | 核验"这些 flag 确由此套已验证锚点得出" | 整句在引号内 |
| `hopto-audit/README.md:20` | 不得当已验证能力引用（G4 缺口确认） | 否定 |
| `hopto-audit/docs/审计方法.md:11` | J2 场景外推（主张场景超出证据覆盖）→ 不可当已验证能力 | 否定 |
| `hopto-audit/docs/RESULTS.md:13` | 该主张不得当已验证能力引用，与立项书 G4 验证缺口一致 | 否定 |

八条里没有一条是"没有来源的绝对化断言"。这条检查的本意是后者。判对 0 条，判错 8 条。

## 2. 三条看起来合理但其实不成立的路

**删掉「已验证」这个词。** 它出现在正确写法里：「不得当已验证能力引用」本身就是规范表述，删掉这个词，这类禁止性说明反而写不出来了。

**让作者改文档。** `medimaging-audit/external/PREREGISTRATION.md` 是预注册原文，改它等于事后篡改预注册。`hopto-audit` 那三处是否定句，改掉就把"禁止这么写"改成了别的意思。

**只排除否定词。** 只能消掉 3 条，剩 5 条照旧误报。维护者看到 5 条假警就会整体忽略这条检查，检查等于不存在。

## 3. v0.4.17 加了什么

四类行内排除，命中任一类即不计：

1. **否定语境** — 该词前 8 个字符内出现 `不得`／`不可`／`不能`／`禁止`／`不应`／`不宜`／`勿`／`称不上`／`算不上`／`不是`。
2. **整句引号** — 该词落在长度 ≥ 4 的引号对内，是提及不是断言。
3. **行内代码路径** — 同一行原文含反引号包裹的 `*.json`／`*.csv`／`*.md`／`*.py`／`*.txt`／`*.yml`，来源已给出。
4. **`file:line` 引用** — 同一行含 `<path>:<数字>`，来源已给出。

一个文件级跳过：

5. **预注册文档不审** — 路径含 `prereg`（不区分大小写）的文档整体不进入 `doc_lint`。理由是 `doc_lint` 审的是本仓的审计叙述，预注册是被审计对象；对预注册做措辞审查，等于要求审计者修改被审计物。

判定用的是原始行（`raw`）还是剥掉反引号后的行（`line`），这一点很关键：`materials-ria-audit/README.md:51` 的来源写在反引号里，剥掉反引号后来源就消失了，所以第 3、4 类必须对 `raw` 做匹配，否则会继续判错。

## 4. 八条走完还剩一条，这条该留

`solid-state-audit/PROTOCOLS.md:50`：

```
**5.4 已验证但未满足的告警不靠放宽格式消除。**
```

「已验证」后面跟的是「但未满足的告警」。这句话要说什么需要读者自己补：哪几条告警已验证、按什么依据算验证过、为什么未满足。这是真实的表述缺陷，不是误报。留着它，等于证明这一版不是把告警清零，而是把 8 条噪音压成 1 条需要人改的问题。

## 5. 变异与回归

八条用例两版对跑，结果如下：

| 用例 | v0.4.16 | v0.4.17 |
| --- | --- | --- |
| 这个方案已验证。 | 命中 | 命中 |
| 该方案带来显著提升。 | 命中 | 命中 |
| 该主张不得当已验证能力引用。 | 命中 | 不命中 |
| ## 已验证锚点图谱（`registry/anchors.json`） | 命中 | 不命中 |
| \| `docs/x.md:12` \| C 已验证测量链 \| | 命中 | 不命中 |
| 核验"这些确由已验证锚点得出" | 命中 | 不命中 |
| 预注册文件内含 C-M1 已验证测量链 | 命中 | 不命中 |
| 术语表：「已验证」属于禁用措辞。 | 不命中 | 不命中 |

前两行是召回，仍在命中，说明排除没有伤到真检查。

13 仓真实原文回放：从远端拉回 8 条告警所在的 7 个文件，直接调用 `lint_docs(root)`。v0.4.16 复现 **8/8**，与 CI artifact 里的 `doc_lint` 明细逐条一致，这一步同时验证了回放路径本身可信；v0.4.17 在同一批原文上命中 1 条、新增 0 条。13 仓逐仓 verdict 两版一致 13/13。

## 6. 这条改动不承诺什么

- 不承诺剩余七词有判别力。它们零命中，是无对象可判，不是判得准。等真命中再说。
- 不承诺排除规则覆盖了所有误报形态。四类是按这 8 条的真实成因归纳的，第九条若成因不同仍会误报。
- 不承诺「给了来源」等于「来源成立」。第 3、4 类只看来源写没写，不看指向的东西存不存在。这条写进 `next_trigger`。

## 7. 13 仓 CI 实测（v0.4.17）

13 仓全部 `workflow_dispatch`，`toolkit-sha.txt` 一致指向 `95a1405416`，从 `protocol-gate-result` 直读：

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

合计 claim 59 条，`pass` 5 仓、`pass_with_warnings` 8 仓、`fail` 0 仓，`doc_lint` 合计 **8 → 1**。

逐仓 verdict 与 v0.4.16 完全一致（13/13），变化只在 `doc_lint` 计数：`medimaging-audit` 2 → 0、`materials-ria-audit` 2 → 0、`hopto-audit` 3 → 0、`solid-state-audit` 1 → 1。四个仓的 verdict 本来就不是由 `doc_lint` 单独决定的——`medimaging-audit` 与 `materials-ria-audit` 的 `pass_with_warnings` 另有 claim 级告警，`hopto-audit` 另有 EV3.5 的 ledger 警告——所以消掉这 7 条假警不影响任何一仓的判定，只影响维护者是否还愿意看 `doc_lint`。

`frontier-watch` 自身 `selftest` 在四次推送后各跑一次，全部 success（`a4cf6c3f99`、`78f81fbb1b`、`31ab63e7b9`、`95a1405416`）。
