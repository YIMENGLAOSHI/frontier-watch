# 117 · 缺日期原先只是一句 warning，仓级说明不算 claim 级声明

> 2027-01-01 · `tools/protocol_check.py` v0.4.13 → v0.4.14 · 触发：`leo-constellation-audit` 三条 `quant_claim` 没有 `source_date`

## 1. 现象

v0.4.13 的 `check_quant` 对缺日期只有一句告警：

```python
sd, prec = c.get("source_date"), c.get("source_date_precision")
if not sd:
    warns.append("source_date missing: a figure without a date cannot age")
```

13 仓实测命中 3 条，全在 `leo-constellation-audit`：`wanxing-total-38k`、`media-40k`、`media-53k`。三条都带 `value` + `unit` + `reconciled`，其中 `wanxing-total-38k` 与 `media-40k` 还标了 `can_be_quoted=true`。

## 2. 仓里其实已经写过了，但写在了没人读的地方

该仓 `protocols/claims.json` 的 `unregistered_note` 原文：

> 既有三条 claim 均未写 `source_date`。其中 `media-40k` 与 `media-53k` 是时效敏感的媒体口径数字——星座总量逐月变化，同一句「4 万+」在不同月份可靠性不同，缺日期就无法判断是否已过时；建议作者补来源时点，此处不代为编造日期。

这句话判断是对的，问题是它挂在仓级、不在 claim 上。任何只读单条 claim 的消费者——别的仓的引用脚本、CI 摘要行、外部读者——都看不到它。于是一个「证据确实没有日期」的合法状态，和「作者漏写了」在数据上长得完全一样。

这正是本库反复出现的同型缺口：`unknown_reason`、`zero_claim_reason`、`n_units_note` 都是为同一件事加的——**缺什么可以，但要在缺的那个对象上写明为什么缺**。

## 3. 改动

新增字段 `source_date_absent_reason`（≥ `ABSENT_REASON_MIN = 20` 字符）：

| 情形 | 判定 |
|---|---|
| 有 `source_date` | 走原有精度矩阵，不变 |
| 无 `source_date`，无理由 | **blocker** |
| 无 `source_date`，理由 ≥20 字符 | note |
| 无 `source_date`，理由 ≥20 字符，且 `can_be_quoted=true` | note + **warn** |
| 无 `source_date`，理由非空但 <20 字符 | **blocker** |
| `source_date` 与理由同时存在 | warn（自相矛盾） |
| `kind=general` 无日期 | 仍是原 warning，不受新检查约束 |

`can_be_quoted=true` 单独加一条 warn 的理由：理由写清只说明"知道缺"，不说明"缺了还能引用"。可引用的数字说不清自己是什么时候成立的，引用的人写不出时点——这是引用纪律问题，不是算术问题，所以只 warn，不自动把 `can_be_quoted` 改成 false（改结论不是门禁该做的事）。

## 4. 三条真实命中

理由全部来自证据本身，没有编日期：

| claim | value | 证据里有什么 | 理由写了什么 |
|---|---|---|---|
| `wanxing-total-38k` | 38000 | `RESULTS.md` 只在顶部写复核日期 2026-12-22，三个分项无时点 | 千帆 1.5 万 / GW 1.3 万 / 鸿鹄 1 万均未给来源时点，无法判断合计对应哪个月份 |
| `media-40k` | 40000 | 未给「4 万+」这条媒体口径的报道日期 | 星座总量逐月变化，同一句「4 万+」在不同月份可靠性不同 |
| `media-53k` | 53000 | 未给「5.3 万」口径的报道日期 | 该口径本身已 UNRECONCILED 不得引用，缺日期使其更不可追溯 |

关键区分：`RESULTS.md` 顶部那行「日期：2026-12-22 · 判据冻结于代码，跑分即结论」是**复核日期**，不是这三个数字的来源时点。把复核日期填进 `source_date` 会让一个媒体口径数字看起来像 2026-12-22 的事实——比缺日期更有害。所以宁可留着空并写明为什么空。

## 5. 变异测试（在真实仓 claims 上做，不是造样本）

| 探针 | 改动 | 结果 |
|---|---|---|
| P1 | 删 `media-53k` 的理由 | `fail`（blocker） |
| P2 | `media-40k` 理由缩到「没日期」（3 字符） | `fail`（blocker） |
| P3 | `media-40k` 同时给 `source_date=2026-12-22` 与理由 | `pass_with_warnings`（自相矛盾 → warn，不是 block） |
| P4 | 两条 `can_be_quoted` 改 false，理由保留 | `pass`（无 warn） |
| P5 | 在干净的 `evtol-cost-audit` 里加一条无日期 `quant_claim` | `fail`（不是 leo 仓特例） |
| P6 | 在 `cavegs-audit` 里加一条无日期 `kind=general` | `pass_with_warnings`（不误伤描述性条目） |

P3 是这一版的分寸：日期和"没有日期"的声明同时存在时，门禁不猜哪个是真的，只把它标出来。

## 6. 回归

13 仓全量：12 仓 verdict 与 v0.4.13 逐仓一致（`pass` 5 个、`pass_with_warnings` 7 个）。

`leo-constellation-audit`：`pass_with_warnings` → `pass_with_warnings`，但 warning 从 3 条"缺日期"变成 2 条"可引用但无时点"，三条 claim 的判定由 `SUPPORTED`（带 source_date missing 告警）变为 `SUPPORTED`（带 reason declared 说明）。补齐理由前该仓是 `fail`。

自检 136 → 142 assertions（新增 S10 改写、S121–S126）。

## 7. 边界

- **理由内容不可查**：门禁只查有没有写、写了多长，不查理由对不对。写一句 20 个字的空话也能过。这与 `OBS-004`（自述字段只做一致性检查，不做真实性核验）同一边界，不写成"缺日期已解决"。
- **不代编日期**：`can_be_quoted=true` 的两条仍无日期，本轮不替作者补，也不据此改结论。
- **复核日期 ≠ 来源时点**：见 §4。
- **`kind=general` 不受约束**：描述性条目没有单一数值，强制日期只会制造假字段。
- 记为 `OBS-012`。
