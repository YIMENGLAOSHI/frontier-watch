# docs/113 — `OBS-003` 触发条件复核：不做 arm 角色，只补漏登的幅度

`protocol_check.py` v0.4.12 ／ 协议索引 v0.5.24。

`OBS-003` 记的是「成对结论只登记一侧」：对照臂、双端口径里少登一半，登记纪律的缺口，不是工具缺口。它的 `next_trigger` 写得很克制：

> 出现可机器判定的成对形态再收：例如同一 evidence 文件内同一 metric 出现成对 range/pair 声明，或 quant_claim 增加 arm 角色字段且真实台账里出现两例以上；在此之前只做人工复核，不设自动检查。

这一轮就是去核对这两个条件有没有满足。

## 1. 量：12 个组，没有一组是「同一 metric 的成对声明」

13 仓 57 条 claim 里 49 条 `quant_claim`，落在 **17 个 evidence 组**，其中 **12 组有多条 claim**。逐组看：

| 仓库 / 文件 | 条数 | 结构 |
|---|---|---|
| solid-state-audit `ledger/claims.csv` | 11 | 11 个不同指标（阈值、样品数、淘汰率、成本差、装机、针刺温度） |
| ai-compute-audit `ledger/data_audit.csv` | 5 | PUE 两条 pair + 一条 range + 两条无关（FLOPs 比、吞吐） |
| medimaging-audit `docs/RESULTS.md` | 5 | 5 个不同指标（zeff、分类正确率、跨口径） |
| leo-constellation-audit | 4 | 4 个不同口径的星座规模 |
| materials-ria-audit `RETRACTION_LAUNDERING_STUDY.md` | 3 | 同一研究的随机/上界/对照三个口径 |
| 其余 7 组 | 2–3 | 各仓不同指标 |

`form` 字段的真实分布：`pair` **2 条**、`range` **1 条**，全在 ai-compute 一个文件里。

那 2 条 pair 是不是「同一 metric 的成对」？不是：

```
immersion-vs-air-pue-15.3   单相浸没   1.50 → 1.27   15.3%
tianyi-pue-145-to-118       天翼改造   1.45 → 1.18   （未声明）
```

两条都是 **1.45/1.50 → 1.18/1.27 这种「改造前 → 改造后」的独立对照**，不是同一比较的两臂。数值接近纯属 PUE 这个量本身的取值范围窄。

**结论：`next_trigger` 的第一个条件未命中。**

第二个条件（`quant_claim` 增加 arm 角色字段且真实台账出现两例以上）反过来依赖先有字段——先加字段再等实例，是典型的「写了规则但未经验证」。按既有纪律（`docs/109` 的等价性、`docs/112` 的 proportion 反解 z），**这一轮不实现 `arm` 角色字段**。

## 2. 但有一处真实的窄口：两端都写了，幅度整条不写

翻 `form=pair` 的既有检查时发现一个不对称：

```
delta_pct 写了、delta_formula 没写   → blocker（"needs delta_pct and delta_formula together"）
delta_pct 没写、delta_formula 写了   → blocker（同上）
两个都没写                            → note（"directional, but no delta declared"）
```

也就是说，**漏登幅度这件事一直在被记录，只是记成了 note**。note 不进 `verdict`，`ai-compute-audit` 整卷因此仍是 `pass`。

而 `OBS-003` 的 `consequence` 恰好点着这条：「N-16-11 只取单端会丢掉 15.3% 的改善幅度」。同文件里 `immersion-vs-air-pue-15.3` **写了** 15.3%，`tianyi-pue-145-to-118` **没写**——同一份台账、同一个量、同一种结构，一条写一条漏。这不是「原文没给」，是漏登。

所以把 note 升为 warn：

```
tianyi-pue-145-to-118    SUPPORTED_WITH_WARNINGS
    warning: form=pair 1.45->1.18 declares both ends but no delta_pct: the change is 18.6207%
             from-to, or -18.6207% the other way. Leaving it out is what lets a reader quote one
             side only (OBS-003) -- declare delta_pct with delta_formula and delta_metric
```

18.6207% 正是被漏掉的那一侧：原文结论里「1.45 → 1.18」是两端，读者要引「改善 18.6%」得自己算。

**两个方向都列，不猜方向。** `(from-to)/from` 与 `(to-from)/from` 只差一个符号，台账没声明 `delta_formula`，所以警告把 18.6207% 和 −18.6207% 一起给出。这与 `form=pair needs delta_pct and delta_formula together` 的理由是同一条：一个没有公式的带符号增量，是歧义的。

`from=0` 时相对变化无定义，只报「幅度整条不写」不报数值——`S118` 盯住这一条，避免除零。

## 3. 那个 18.62% 不能补进台账——原文的 18.6% 是吞吐

警告出来后第一反应是「照着算出来的值补上 `delta_pct`，让这条回绿」。先去读原文：

```
N-16-13,连续工程实测,天翼云 20 台 8 卡 H100,改造前后 PUE/吞吐,
PUE 1.45→1.18、训练吞吐 +18.6%,自身改造前后对照,
吞吐增益来自消除最慢卡降频；回本约 4 个月,...
```

**18.6% 属于训练吞吐，不属于 PUE。** PUE 那一侧只给了两端 1.45→1.18。

而 PUE 降幅算出来是 18.6207%——和吞吐的 18.6% 几乎一模一样。**纯属巧合。** 后果很直接：如果按「反正数值对得上」把 `delta_pct=18.6` 填进 PUE 这条，`delta_pct` 的算术校验会通过，一个不属于 PUE 的数字就被「复算确认」了。这正是既有 blocker 里已经写着的那句话：

> a PUE drop and a throughput gain can both round to 18.6%, and a recompute then 'confirms' a number that belongs to something else

所以两件事同时做：

- **不补**。这条 warn 留着的意思就是「原文没给 PUE 幅度」，补上等于制造结论。
- **警告文案加限定**：算出来的 18.6207% 不是原文结论，且同形数值可能属于另一个量；只有在原文给了幅度时才该声明 `delta_pct`。`S120` 盯这句话。

顺带记下一条新观察 `OBS-008`：**同一行里两个量的巧合重合**——一个给两端不给幅度、一个给幅度不给两端，两者数值几乎相同。`delta_metric` 就是为防这个而存在，但它只在「已声明 delta」时被检查，未声明时不检查，等于把判断留给人。这一层无法机器化：判断「原文是否给了该量的幅度」必须读原文，与 `OBS-004` 的「能查声明一致性、不能查声明为真」同一条边界。

## 4. 影响面与自检

- **回归**：13 仓 57 条 claim，v0.4.11 与 v0.4.12 逐条比对 status、blocker 列表、warning 文本 —— **恰好 1 条变化**（`tianyi-pue-145-to-118`，`supported` → `supported_with_warnings`），其余 56 条零差异，两份整卷 `verdict` 均为 `pass_with_warnings`（ai-compute 本就有其他 warning）
- **自检**：117 → **121 条断言，121 ok / 0 failed**（S117–S120）

## 5. `OBS-003` 怎么记这一轮

不是「已解决」。记成三层：

1. **触发条件复核未命中**：12 个多 claim 组里没有一组是同一 metric 的成对 range/pair；2 条 pair 是不同改造的独立对照
2. **`arm` 角色字段仍不做**：等真实出现两例以上，否则是空转的 schema
3. **只补了能补的那一半**：pair 漏登幅度 note → warn，命中 1 条真实台账

`next_trigger` 收紧为可判别口径（原条件太宽）：现在「同一 evidence 内同一 metric 成对声明」要同时满足——两条 claim 的 `unit` 落在同一 quantity 上，且 `from`/`to` 之一相同（同一次改造的不同臂）。当前 2 条 pair 的 `from` 是 1.50 与 1.45，不同，所以不计入。

## 6. 没做的

- **跨 claim 自动配对**：`OBS-003` 原本就写明「按 value 相近或同一 evidence 文件配对会产生大量误报」。这一轮量化证实了这一点——solid-state 单文件 11 条、medimaging 单文件 5 条，全是不相干的指标。
- **`unregistered_note` 的机器化**：`OBS-003` 的 `resolution` 记录 4 条实例已靠人工复核收口（写明未登记理由）。「理由都写了」可查，「理由都对」不可查，与 `OBS-004` 同一条边界。
- **变异测试**仍未做成；替代证据是 S117–S120 四条断言与真实台账那 1 条命中。
