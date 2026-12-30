# docs/111 — 独立性敏感性：不修标准误，先说清结论依赖什么（SR13）

`protocol_check.py` v0.4.10 ／ 协议索引 v0.5.22。本篇记录 `OBS-006` 的处置从「记录缺口」推进到「可量化的敏感性申报」。

## 1. 为什么不是「直接要求簇稳健标准误」

`OBS-006` 的原状：SR5 只在 claim 里出现 `clusters` 或 `cluster_key` 时才检查，不声明就静默通过。而真实材料恰好无法声明——`materials-ria-audit` 只有「37 篇 / 487 条」「20 篇 / 1455 条」两个总数，没有逐论文的引用数与披露数，算不出聚簇标准误。

两条路都不能走：

- **要求 `cluster_robust`**：算不出来，只能逼作者编一个数，制造合规外观。
- **词表启发式**（同时出现「N 篇」与「M 条」就 warn）：会误伤「统计 487 条新闻」，且拿不到簇数。

第三条路是**换问题**：不问「你的标准误对不对」，改问「你的结论在什么条件下成立」。这个问题只需要两个数——观测总数与簇数——而这两个数台账都有。

## 2. 闭式：临界簇内相关 ρ*

设计效应用一阶展开（`deff > 1` 表示方差高于简单随机抽样）：

```
deff(ρ) = 1 + (m̄ − 1) · ρ          m̄ = n / g     （n 观测数，g 簇数）
```

给定已报告的 z 与显著性水平 α，检验在 ρ 处失效的临界点是：

```
deff* = (z / z_α)²
ρ*    = (deff* − 1) / (m̄ − 1)
```

ρ* 的含义可以直接写进台账：**簇内相关超过这个数，结论就不再显著**。ρ* 越低，结论越脆。

一阶展开只保留 ρ 的一次项，忽略群规模变动带来的高阶项；这与「同一 ρ、按观测加权平均 m̄」的近似假设一致，所以它给的是**量级判断**，不是精确区间。这一点在文档和字段说明里都要写明，不夸大。

## 3. 四条判定

字段挂在 claim 顶层的 `independence` 下，与 `kind` 无关：

| 判定 | 内容 | 强度 |
|---|---|---|
| IC1 | `unit` 必须命名（论文 / 医院 / 批次…）；`n_units`、`n_obs` 为正整数且 `n_obs >= n_units` | blocker |
| IC2 | 能从 `test.statistic`（z 型）或 `test.p_value` 反解出 z 时，复算 ρ*；ρ* 低于经验下限 0.10 → warn，并把数字写进消息 | warn |
| IC3 | 声明 `icc_assumed` 时套用 `deff`，若校正后 p ≥ α 而原 p < α → blocker（结论只在独立假设下成立） | blocker |
| IC4 | 簇结构确实不可知的，可用 `unknown_reason` 替代计数：只 warn、永久可见；同时给计数与 `unknown_reason` 判自相矛盾 → blocker | warn / blocker |

两处刻意的设计：

- **IC2 的 0.10 是外部经验值，不是本仓标定**：来源是知乎《整群抽样忽略设计效应，为什么400个样本只顶得上23个？》（`https://zhuanlan.zhihu.com/p/2120519184689976558`）摘要给出的「ICC 大于 0.1 就已经值得处理了」，以及「按地理/机构/班级单元整群抽样，ICC 上 0.3–0.7 都是常规区间」。因此 0.10 写成 `icc_low` 可覆盖，`icc_reference` 缺失时警告文案会标「no icc_reference given」——阈值必须带出处。
- **IC4 是给「不可知」留的显式出口，不是免死金牌**：沉默通过和「查过了没问题」在输出里长得一模一样，这正是 `OBS-006` 的病根。`unknown_reason` 让「没查成」留下痕迹，且消息明确写「去补 n_units/n_obs，别估一个数来消警告」。

## 4. 真实数据：materials-ria-audit 的 4.13 个百分点

`laundering-random-vs-control-gap`（随机样本 7/487 对对照集 81/1455）补 `independence`：`n_units=57`（37+20 篇）、`n_obs=1942`、`unit=论文`。

- `m̄ = 1942/57 = 34.07`，`z = 3.7926`，`z_α = 1.959964`
- `deff* = (3.7926/1.959964)² = 3.7444` → **`ρ* = 0.0830`**
- 代回验证：`deff(0.0830) = 3.7444`，`z_adj = 1.9600`，`p_adj = 0.0500` — 临界点自洽

ρ* 与若干参考值的对照（同一 z）：

| ρ（簇内相关） | deff | z_adj | p_adj |
|---|---|---|---|
| 0.05 | 2.65 | 2.328 | 0.0199 |
| **0.10** | 4.31 | 1.827 | **0.0676** |
| 0.30 | 10.92 | 1.148 | 0.2511 |
| 0.70 | 24.15 | 0.772 | 0.4403 |

结论：**只要簇内相关达到 10%，这条 4.13 个百分点的差异就不显著了**。而 10% 恰好是文献说的「已经值得处理」的下限。门禁输出：

```
laundering-random-vs-control-gap SUPPORTED_WITH_WARNINGS
    warning: critical ICC 0.0830 is below the 0.10 experience floor (…): this conclusion stands
             only while within-论文 correlation stays under 8.30% …
    note:    independence: 1942 obs in 57 论文 (mean 34.07 per 论文); z=3.7926 declared;
             critical ICC 0.0830 -- above it the result is no longer significant at alpha=0.05
verdict: pass_with_warnings
```

`note` 里的「z=3.7926 declared」是有意的：z 来自台账自述的 `test.statistic`，不是本仓反解，IC2 会标明来源；若只给 p 值，消息会写成 `inverted from p (normal approximation)`。

## 5. 真实数据：medimaging-audit 的不可知

`cm1-j1b-exceeds-threshold` 的 60/60 来自合成层。`docs/RESULTS.md` 只写「`100%`（60/60）」与 `seed=20261222, trials=20`，**没有说明这 60 例是不是 60 次独立噪声实现**，也没有逐例模拟条件。模拟器共用同一组【假设】材料常数——那是参数不确定性，不是抽样簇。

能填 `n_units=60, n_obs=60` 让门禁变绿（`deff=1`，一条 note），但那是猜的。所以填 `unknown_reason`：

```
cm1-j1b-exceeds-threshold    SUPPORTED_WITH_WARNINGS
    warning: independence.unknown_reason: cluster structure not determined (…) -- the independence
             assumption behind this p-value is untested; supply n_units and n_obs, do not estimate
             them to clear this warning
```

这条 warn 会一直挂着，直到有人去原文说清 60 例的构成。这是本轮**唯一**让某个仓「从绿变黄」的改动，也是它值得做的原因。

## 6. 探针、回归与自检

| 改动 | 结果 |
|---|---|
| P1 基线 57/1942 | `pass_with_warnings`，ρ*=0.0830 低于 0.10 → warn |
| P2 `icc_assumed=0.10` | blocker：`deff=4.307`、`z=1.8275`、`p=0.06763 ≥ 0.05`，结论只在独立假设下成立 |
| P3 `n_units=100 > n_obs=50` | blocker：观测数少于簇数 |
| P4 `1942/1942`（一论文一引用） | `pass`，note「design effect 1」，无 warn |
| P5 `unknown_reason` 与计数并存 | blocker：自相矛盾，只允许二者之一 |
| P6 只写 `unknown_reason` | `pass_with_warnings`，警告提示去补计数 |
| P7 删掉整个 `independence` | **`pass`** |

P7 是这一轮最该记的一行：**删掉声明就回到了通过**。新规则没有消灭 `OBS-006` 的机制，它只是把一个原本只能写在 `note` 散文里的判断（「p 值偏乐观」）变成了一个可计算、可比较的数字（ρ*=0.0830）。下次谁引用这个 p 值，`docs/111` 能给出确切的条件，而不是一句「偏乐观」。

- **回归**：13 仓 55 条 claim，v0.4.9 与 v0.4.10 逐条比对 verdict、blocker 列表、warning 文案，**零差异**（存量无一条写 `independence`）
- **自检**：95 → **105 条断言，105 ok / 0 failed**（S95–S104）

## 7. 这一轮没做的

- **没有 `proportion` 的临界 ρ***：`materials-ria-audit` 的 7/487、81/1455 是 `quant_claim`，只有 Wilson 区间、没有 p 值，IC2 无法反解 z。理论上可从 CI 宽度反推，但 Wilson 区间含 z²/2n 修正项，反解要多解一个二次方程，且「区间按 i.i.d. 算」这一层与 `stat_test` 完全同病。记为待办，不假装覆盖。
- **没有簇数下限**：知乎另一篇《针对小样本面板数据标准误修正的方法》（`https://zhuanlan.zhihu.com/p/2020497419956155322`）摘要提到「单聚类标准误经验上至少要求聚类数量达到 42 个」，`momo`《双重差分03:聚类问题》指出簇数少时 CLT 近似可能很差。但这两条都是经验法则、且与本次数据（57 簇）无关，**不设硬阈值**——设了会让 42 变成合规线，制造新的外观。
- **IC2 的 z 来源是近似**：`test.statistic` 只在其名含 `z`/`proportion`/`binomial` 时当作 z 用（chi²、t 统计量不是 z）；否则从双侧 p 反解正态分位。后者对非正态检验是近似，消息里已如实标注 `inverted from p (normal approximation)`。
- **`icc_assumed` 目前无人使用**：IC3 只在构造用例上跑过。不为了让规则「看起来跑通」而给真实 claim 编一个 ρ。
- **变异测试仍未做成**：动态改写执行被环境拦截。替代证据是第 6 节探针表与第 4 节代回验算，强度低于变异测试。

## 8. 取材来源与可抄点

| 来源 | 可抄点 | 落点 |
|---|---|---|
| 统计实现局《整群抽样忽略设计效应，为什么400个样本只顶得上23个？》`https://zhuanlan.zhihu.com/p/2120519184689976558` | `DEFF = 1 + (m−1)ρ`；ICC>0.1 值得处理；整群抽样 0.3–0.7 常见 | `ICC_LOW=0.10` 的依据、`docs/111` 第 2–3 节 |
| 一个名字而已《脑电实验里的伪重复，以及几种正确做法的代价》`https://zhuanlan.zhihu.com/p/2108423521286230130` | 10 被试×100 试次、真实差为 0 时按试次做 t 检验 42.1% 显著；ICC=0.05 误报率 18.0% | 说明「簇内当独立」的失效量级，写入 `docs/111` 第 1 节背景 |
| 阿阳有秘密《抽样设计效应deff》`https://zhuanlan.zhihu.com/p/382341116` | `deff` 的定义（同 n 下设计方差 / 简单随机方差） | SR13 公式的语义基础 |
| 嘿嘿哈嘿（整群抽样算例）`https://www.zhihu.com/question/399612219/answer/1649684622` | `deff ≈ 1+(M−1)ρ = 2.4`（M=8、ρ=0.2）的闭式算例 | 自检夹具的独立核对值 |
| momo《双重差分03:聚类问题》`https://zhuanlan.zhihu.com/p/17262875516` | 簇数少时基于簇数的 CLT 近似可能很差 | 「不设簇数下限、只报 ρ*」的理由 |
| 星海舰长《针对小样本面板数据标准误修正的方法》`https://zhuanlan.zhihu.com/p/2020497419956155322` | 簇数经验下限 42 | 仅作方向性说明，不做阈值 |

**诚实限定**：以上均为知乎检索返回的**摘要**，未逐篇读全文（部分需登录）。摘要里的数字按原文转述，未做二次核对；因此它们只用于「阈值该取多少量级」与「机制叫什么名字」，不用于任何计算。本轮所有计算结果（ρ*=0.0830、deff、p_adj）都由本仓按台账自述的 n、g、z 独立算出，与知乎材料无数字依赖。
