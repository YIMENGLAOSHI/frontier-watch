# docs/112 — 用区间重叠判断显著性，比检验早死一倍（SR13 / IC5）

`protocol_check.py` v0.4.11 ／ 协议索引 v0.5.23。这一篇接 `docs/111` 留下的待办：「`proportion` 的临界 ρ* 反解不了 z，怎么办」。

## 1. 先量：这条路本来没多少落点

13 仓 57 条 claim 的实际形态：

| kind | 条数 |
|---|---|
| `quant_claim` | 49 |
| `general` | 6 |
| `stat_test` | 2 |

49 条 `quant_claim` 里，字段频率：`proportion` **4 条**、`form` 3 条（`range`/`pair`）、`lower`/`upper` 1 条。其余 40 多条只有一个 `value` 加一句 `derivation` 散文。

也就是说，**「从区间反解 z」最多能碰到 4 条**。而且这 4 条里没有一条带机器可读的判定阈值——判据（「低于 6.6%」「≥ 90%」）全躺在 `derivation` 的中文句子里。要算 ρ*，先得要「ρ 大到多少时结论翻转」，而这个「结论」在台账里不是个字段。

按 `docs/109` 的先例（等价性零命中也记成 `OBS-007` 而不是硬写规则），到这里本可以停。但这次不需要外部阈值也能算，只要换一个判据。

## 2. 换的判据：区间不再重叠

审计仓最常见的「显著」写法不是 p 值，是**两组区间不重叠**：

```
materials-ria-audit
  随机样本  7/487   Wilson 95% CI  0.7 – 2.9%    (中点 1.80)
  对照集   81/1455  Wilson 95% CI  4.5 – 6.9%    (中点 5.70)
```

区间不重叠 → 说「对照集披露率明显更高」。这个判据不需要阈值，它自己就是判据。簇内相关变大时两个区间都变宽，到某个 ρ 就会碰在一起——那一刻，「不重叠」这个理由失效了。这正是 ρ*。

```
reach(ρ) = h₁·√(1+(m̄₁−1)ρ) + h₂·√(1+(m̄₂−1)ρ)
ρ* = 最小的 ρ 使 reach(ρ) ≥ |c₁ − c₂|
```

单调递增，直接二分（80 次，精度远超需要）。`h` 是半宽、`c` 是区间中点。**中点必须取 (lo+hi)/2，不能用 `value`**：`laundering-control-94.4` 的 `maps_to_value` 是 `complement`，`value` 是 94.4（未披露率），而区间 4.5–6.9 说的是披露率 5.6%。混用会把这一侧放到 94.4 的位置，两个区间直接「不重叠」到天上去。

## 3. 结果：0.0475 对 0.0830

同一批数据，两种判据：

| 判据 | 临界 ρ* | 说明 |
|---|---|---|
| z 检验（`docs/111`，materials 的 gap claim） | **0.0830** | 4.13pp 差异，z=3.7926 |
| 区间不重叠（本篇，random vs control） | **0.0475** | gap 3.90pp，半宽 1.10/1.20 |

**用「区间不重叠」看显著性，簇内相关到 4.75% 就失效；用正式检验能撑到 8.30%。** 差接近一倍。

原因在两侧的 m̄ 差得太远：

```
本侧（随机样本）  m̄ = 487 / 37  = 13.16   deff(0.0475) = 1.578  √ = 1.256
对侧（对照集）    m̄ = 1455 / 20 = 72.75   deff(0.0475) = 4.411  √ = 2.100
```

对照集一篇撤稿论文平均挂 72 条引用，它的区间膨胀得比本侧快得多，所以「碰在一起」主要由它推动。这是可抄的机制：**区间重叠判据对簇数少、簇内观测多的那一侧特别敏感**，而台账里这类不平衡结构（37 篇 vs 20 篇）非常常见。

门禁输出：

```
laundering-random-98.6    SUPPORTED_WITH_WARNINGS
    warning: independence.compare: the pair stops being separable at rho=0.0475 (gap 3.9000 pp,
             half-widths 1.100/1.200, mean cluster sizes 13.16/72.75; centres are interval
             midpoints, widening by sqrt(deff)): below the 0.10 floor, so judging significance by
             non-overlapping intervals is more fragile here than the test itself
    note:    independence: taking this side's counts from compare.self_units/self_obs
             (487 obs in 37 论文) because the top level declares none
```

## 4. 声明形态：两侧各要自己的 m̄

`deff` 里的 m̄ 是**本组**的，不是合并的。检验用的合并 m̄（57 篇 / 1942 条）与区间用的分组 m̄（37/487、20/1455）不是同一个数，混用会把两个 ρ* 都算错。所以 `compare` 里给逐侧计数：

```json
"independence": {
  "unit": "论文",
  "icc_reference": "docs/111 ...",
  "compare": {
    "claim_id": "laundering-control-94.4",
    "self_units": 37,  "self_obs": 487,
    "other_units": 20, "other_obs": 1455
  }
}
```

- 顶层不写 `n_units`/`n_obs` 时，从 `compare.self_units/self_obs` 继承（并留一条 note 说明来源），这样一条 claim 不必为「检验的合计」和「区间的本侧」写两套数
- `compare.other_*` 描述对侧，对侧不需要自己的 `independence` 块
- 被引用的 claim 必须在**同一个 claims.json** 里——配对敏感性不接受「另一半在别的仓」

## 5. 探针与回归

| 改动 | 结果 |
|---|---|
| P1 基线（37/487 vs 20/1455） | ρ*=0.0475，低于 0.10 → `supported_with_warnings` |
| P2 `claim_id` 指向不存在的 id | `unsupported`：`no such claim in this file` |
| P3 本侧改成一引用一篇（m̄=1） | ρ* 升至 **0.0619**，仍 warn：只有对照侧在膨胀 |
| P4 `icc_low` 改 0.01 | 同一 ρ*=0.0475 变 note，`supported`：阈值可覆盖 |
| P5 删掉整个 `compare` | **回 `supported`** |

P5 与 `docs/111` 的 P7 是同一个病：**删声明就回绿**。IC5 和 SR13 一样，只在声明后生效，`OBS-006` 的机制没被消灭。区别是现在台账里多了一个可比数字（4.75%），下次谁用「区间不重叠」下结论，能把条件写清楚。

**回归**：13 仓 57 条 claim，v0.4.10 与 v0.4.11 逐条比对 `status`、blocker 列表、warning 文本 —— 除 `laundering-random-98.6`（本次新加 `compare`）由 `supported` 变 `supported_with_warnings` 外，**其余 56 条零差异**，两份整卷 `verdict` 均未变。

**自检**：105 → **117 条断言，117 ok / 0 failed**（S105–S116）。

## 6. 没做与说不准的

- **ρ 的语义在比例场景下仍是近似**：`deff = 1+(m̄−1)ρ` 描述的是「同一篇论文里的引用在是否披露上同向的程度」。分母 487 条引用里只有 7 条披露，其余都是零事件——公式仍是标准近似，但 m̄ 会被这些零事件放大。**不声称这是精确的簇稳健区间**。
- **两侧共用一个 ρ**：`compare` 里只有一个隐含的 ρ，无法表达「随机组 ρ=0.05、对照组 ρ=0.2」。真实情况可能不同，此处只做同 ρ 扫描。
- **中点用区间中点而非点估计**：对 Wilson 这类非对称区间，中点不等于 p̂。用它只为了把两侧放到同一条数轴上，不参与任何点估计的复算（点估计由 SR9/SR10 单独查）。
- **`form=range` 的配对未在真实数据上跑过**：代码支持，但 13 仓只有 1 条 `form=range`，且没有配对的另一半。只在自检里覆盖。
- **变异测试仍未做成**：动态改写执行被环境拦截。替代证据是第 5 节探针表与第 3 节的逐项数字。

## 7. 来源与可抄点

| 来源 | 可抄点 | 落点 |
|---|---|---|
| 统计实现局《整群抽样忽略设计效应，为什么400个样本只顶得上23个？》`https://zhuanlan.zhihu.com/p/2120519184689976558` | `DEFF=1+(m−1)ρ`；ICC>0.1 值得处理 | `ICC_LOW` 依据、两侧 deff 计算 |
| 一个名字而已《脑电实验里的伪重复，以及几种正确做法的代价》`https://zhuanlan.zhihu.com/p/2108423521286230130` | 簇内当独立时误报率的量级（ICC=0.05 时试次检验误报 18.0%） | 「4.75% 就失效」的量级参照 |
| 阿阳有秘密《抽样设计效应deff》`https://zhuanlan.zhihu.com/p/382341116` | `deff` = 同 n 下设计方差 / 简单随机方差 | 区间半宽乘 `√deff` 的合法性 |
| 统计之光《Meta分析实操:三招搞定异质性来源与稳健性》`https://zhuanlan.zhihu.com/p/2108255319931605401` | 敏感性分析是「说明结论在哪些条件下成立、何时改变」 | 整个 IC5 的立意：报临界点而不是报结论 |

**诚实限定**：以上均为知乎检索摘要，未逐篇读全文（部分需登录）；数字按摘要转述、未二次核对，只用于确定阈值量级与命名，不参与任何计算。本篇所有数字（0.0475、0.0619、deff 值）由本仓按台账自述的 k、n、区间与计数独立算出。
