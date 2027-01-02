# 台账存在性：清空一个空数组就能让门禁无痕变绿

日期：2027-01-02 · 判据冻结于代码，跑分即结论

本文记录 `EV3` 的落地依据。它不是一次统计判别力讨论，而是补上本工具唯一一条**不留痕迹**的绕过通道。相关工作项：`OBS-016`。

## 1. 缺口不在某条 claim 上，在台账本身

v0.4.15 的 `main()` 读取台账只有这一段：

```python
claims = []
if os.path.exists(args.claims):
    try:
        data = json.load(open(args.claims, encoding="utf-8"))
        claims = data.get("claims", data if isinstance(data, list) else [])
    except ValueError as e:
        sys.stderr.write("claims file is not valid JSON: %s\n" % e)
        return 3
```

三种情况会走到同一个结果：

| 形态 | `n_claims` | `results` | `verdict` | 退出码 | 记录 |
|---|---|---|---|---|---|
| 文件不存在 | 0 | `[]` | `pass` | 0 | 无 |
| `claims: []` | 0 | `[]` | `pass` | 0 | 无 |
| 文件不是合法 JSON | 0 | — | — | 3 | stderr 一行 |

前两行就是缺口：`git rm protocols/claims.json`，或者把 `claims` 置成空数组，CI 立刻回绿，而 `n_claims`、`results`、`verdict` 三个字段全都看不出这件事发生过。

这和此前记录的绕过不是同一类。`OBS-006`（删 `independence.empirical` 声明可回绿）和 `OBS-010`（`empirical` 从可选升必填前可退回旧形态）都会在台账里留下一处字段缺失，事后可查；`unregistered_note` 至少还有一句话在那。这一条什么都不留：台账消失本身就是"干净"。

## 2. 13 仓真实形态普查

普查对象是远端 `main` 的 `protocols/claims.json`，13 仓全部拉回：

| 项 | 结果 |
|---|---|
| claim 总数 | 59（与既有台账一致） |
| 缺 `claims.json` 的仓 | 0 |
| `claims` 为空的仓 | 1（`hopto-audit`） |
| 空台账带 `zero_claim_reason` | 1（`hopto-audit`，理由 73 字符） |
| 非空台账仍带 `zero_claim_reason` | 1（`semi-equip-audit`，1 条 claim、理由 330 字符） |

两个真实形态决定了检查的形状：

**`hopto-audit` 的零台账是合规的，而且理由写得好。** `claims: []`，`zero_claim_reason` 为"empty by evidence, not by omission — 见 note 与 external/PREREGISTRATION.md"，`note` 说明候选是预注册判据（250 g 挂载 100 跳成功率 ≥80%），无实测结果。这是"证据里没有"而不是"没登记"，正是 `zero_claim_reason` 该记录的差别。

**`semi-equip-audit` 把同一字段当时态记录在用。** 它有 1 条 claim（`graded-distribution-r0-r3`，`kind=general`），却仍保留 330 字的 `zero_claim_reason`，开头写明"曾经为空，现为 1 条且不是统计结论"。这是正确的记录，不是矛盾。

所以"有理由 + 非空台账 = 自相矛盾 → blocker"这条看似自然的检查**必须否掉**：它会否掉一条写得很准确的记录。工具对 `independence.unknown_reason` 与 `n_units` 并存之所以能直接 blocker，是因为那两个字段描述的是同一个时点的同一个对象；`zero_claim_reason` 被实际用成了带时间轴的说明，性质不同。

## 3. EV3 规则

```
EV3.1  claims 文件不存在            → blocker（无法声明理由，且读作零台账）
EV3.2  claims 不是 list             → blocker（台账无法枚举）
EV3.3  claims 为 0 条且无 zero_claim_reason      → blocker
EV3.4  claims 为 0 条且理由 strip 后 < 20 字符   → blocker
EV3.5  claims 为 0 条且理由 ≥ 20 字符            → warning（保持可见，不算通过）
EV3.6  claims 非空且带 zero_claim_reason         → note（记为历史状态，不阻断）
```

20 字符门槛与 `source_date_absent_reason` 取其一致，不为这一条另立标准。`EV3.5` 刻意给 warning 而不是静默：零台账的仓应当每次 CI 都被看见"这次什么都没检查"，理由在不在是对另一件事的容忍，不是对"检查过了"的宣称。

JSON 输出新增顶层 `ledger` 字段：`{file, exists, n_claims, blockers, warnings, notes}`。这是新增键，既有的 `n_claims`、`results`、`verdict`、`doc_lint` 不变。

## 4. 变异：用真实台账构造四种绕过

两版对跑，镜像来自 `surgical-robot-audit`（2 条 claim，正常仓）与 `hopto-audit`（0 条 claim，理由合规）。

| 变异 | v0.4.15 | v0.4.16 | exit |
|---|---|---|---|
| P1 正常仓 `claims: []`，不给理由 | `pass` | `fail` | 0 → 2 |
| P2 正常仓删掉 `claims.json` | `pass` | `fail` | 0 → 2 |
| P3 零台账仓删掉 `zero_claim_reason` | `pass` | `fail` | 0 → 2 |
| P4 零台账仓理由写成"无"（1 字符） | `pass` | `fail` | 0 → 2 |
| P5 零台账仓理由合规（基线） | `pass` | `pass_with_warnings` | 0 → 1 |
| P6 正常仓原样（基线） | `pass` | `pass` | 0 → 0 |

P1–P4 是绕过形态，四项全部从绿转红，`blocker` 文案分别落在"未声明理由""文件不存在""理由过短"。P5 是合规零台账，从静默通过变成可见的警告，这是本版意图之内的判定变化，不改其理由。P6 证明正常仓零回归。

## 5. 13 仓回归

最小镜像 = 远端 `claims.json` 快照 + 该仓 evidence 文件按原相对路径落盘，两版对跑同一镜像：

- 逐仓 `verdict` 与逐条 `status` 一致：**12 / 13**
- 唯一变化：`hopto-audit` `pass` → `pass_with_warnings`（EV3.5，预期）
- `semi-equip-audit` 新增一条 `ledger` note（EV3.6），`verdict` 不变
- 分布：v0.4.15 `pass 7 / pass_with_warnings 5 / fail 1` → v0.4.16 `pass 6 / pass_with_warnings 6 / fail 1`

**绝对值的口径要说清。** 最小镜像只含被 claim 引用的 evidence 文件，`materials-ria-audit` 在本地两版都是 `fail`（缺 `results/` 下被引用的产物），而它在 CI 上是 `pass_with_warnings`。所以本节的"一致"只用于两版对比，不能当作该仓的 CI 判定；逐仓 CI 判定由第 6 节的 artifact 直接读出。

自检断言 151 → 159，新增 EV3a–EV3h 八条，全绿。

## 6. 顺带把 CI 证据从 job 级抬到 verdict 级

此前每一轮发布都只能写"job / run / step 级 success"，原因是 `exit 1` 被 workflow 转成 `exit 0` 并打 `::warning::`，而 job 日志多次 403 读不到。CI 绿只保证不是 `exit 2`，区分不了 `pass` 与 `pass_with_warnings`。

13 仓的 `protocols.yml` 已改为：门禁以 `--json` 把完整结果写入 `gate-out/protocol-gate.json`，同时落 `exit-code.txt` 与 `toolkit-sha.txt`（`git -C .frontier-watch rev-parse HEAD`），写 `$GITHUB_STEP_SUMMARY` 表格，并以 `actions/upload-artifact@v4`（`if: always()`）上传 `protocol-gate-result`。门禁判定逻辑与 `exit 1 → 0` 的转换一字未动。

13 仓改造后逐字节回读全部 MATCH（2302 B，CRLF 0）。artifact 下载需手动跟随 302 到签名存储地址且不带 `Authorization`，读回内容确认可用。

v0.4.16 发布后用 `workflow_dispatch` 触发 13 仓 `protocols.yml`，逐仓从 artifact 读回完整结果（不是 job 级 success，是门禁自己写出的 `verdict`）：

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

合计 claim 59 条（与台账普查一致），`pass` 5 仓、`pass_with_warnings` 8 仓、`fail` 0 仓，`toolkit-sha.txt` 全部指向 `569eed65c3`。`solid-state-audit` 的 11 条 claim 全部 `supported`，它的 `pass_with_warnings` 来自 `doc_lint`（1 处），不是 claim 级告警——这正是此前只能写 "job success" 时看不出来的区别。`hopto-audit` 的 `pass_with_warnings` 来自 EV3.5 新增的 ledger 警告，是 v0.4.16 让它从静默 `pass` 变成可见的那一条。

这张表与本地回归的差异（`materials-ria-audit` 本地 `fail`、CI 为 `pass_with_warnings`）直接印证了第 5 节的口径说明：本地最小镜像不能替代 CI 判定。`toolkit-sha.txt` 还顺带把"这次跑的是哪一版门禁"变成可核对的字段——此前只能靠人记得。

## 7. 边界，不写成已验证

- EV3 只检查台账**存在且有理由**，不检查理由是否真实。`hopto-audit` 的理由指向 `external/PREREGISTRATION.md`，本轮没有解析该文件去核对"确实无实测结果"，这与 `OBS-004`、`OBS-012` 是同一条边界：存在性通过不等于内容为真。
- 20 字符门槛是沿用的经验值，不是测出来的判别力。它挡住"无""N/A""待补"这类占位，挡不住一句 20 字的敷衍话。
- `zero_claim_reason` 被用作时态记录时，工具只给 note，不判断该记录是否与台账历史一致——这需要读取 git 历史，门禁当前不读。
- 第 6 节的 artifact 机制解决的是"读得到 verdict"，不解决"verdict 一定正确"；门禁判错时 artifact 只是把错判如实传出来。