# 115 · 实测簇内相关：当 rho 不再是假设

> 版本：v0.4.13 / protocols v0.5.26 · 日期：2027-01-01 · 触发：`OBS-006.next_trigger` 命中

## 0. 为什么现在做

`OBS-006` 的 `next_trigger` 写的是：**「某仓 evidence 落盘逐簇计数表（每篇论文的引用数与披露数）时，SR5 升级为真正的簇稳健复算：须报簇数与簇内相关」**。

在 v0.4.10–v0.4.12 期间，这项条件是未命中的：`materials-ria-audit` 的台账只写「随机样本 37 篇 / 487 条引用 / 7 条披露」这样的汇总，逐篇计数没有落盘，所以 SR13 只能把 ρ 当假设，给一个临界值 ρ\*。

本轮确认条件已经命中。该仓 `results/` 下两个结果文件带有逐篇 rows：

| 文件 | 记录数 | 单篇字段 |
|---|---:|---|
| `results/launder_random.json` | 37 | `sampled`（该篇撤稿后引用抽样数）、`disclosed`（其中引用撤稿通告数） |
| `results/launder_pilot.json` | 20 | 同上 |
| `results/launder_calib.json` | 6 | `epmc_citing_D`、`epmc_mention_M`（全文定标口径） |

有了逐簇计数，「设计效应多大」就不再需要猜。v0.4.13 的做法是：让台账声明 rows，门禁自己算。

## 1. 复算口径

对一个合并比例 p̂ = Σk_i / Σn_i（i 为簇，n_i 条观测、k_i 次事件），用比值估计的线性化方差：

```
Var_cl   = g/(g-1) · Σ (k_i - p̂·n_i)² / n²
se_srs   = sqrt( p̂(1-p̂) / n )
deff     = (se_cl / se_srs)²
ρ_obs    = (deff - 1) / (m̄ - 1),    m̄ = n / g
```

不假设簇内相关形式，也不从外部经验取 ρ——直接由数据给出。ρ_obs 与 SR13 闭式 `deff(ρ)=1+(m̄-1)ρ` 中的 ρ 同一定义，因此可以和既有的临界值并列比较。

## 2. 三组真实结果

| 组 | g（簇数） | n | k | p̂ | se_srs | se_cluster | 倍数 | deff | m̄ | **ρ_obs** |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 随机样本 `random37` | 37 | 487 | 7 | 1.4374% | 0.005394 | 0.007326 | ×1.358 | 1.8448 | 13.16 | **0.0695** |
| 对照集 `pilot20` | 20 | 1455 | 81 | 5.5670% | 0.006011 | 0.025758 | ×4.285 | 18.3622 | 72.75 | **0.2420** |
| 全文定标 `calib6` | 6 | 783 | 52 | 6.6411% | 0.008899 | 0.011475 | ×1.290 | 1.6628 | 130.50 | **0.0051** |

三行都可以从 rows 原样复算，无需信任本文的数字。

## 3. 结论在哪里翻转

既有两个临界值（都在把 ρ 当假设时算出来的）：

- IC5（区间不重叠判据，v0.4.11）：ρ\* = **0.0475**
- SR13（z 检验反解，v0.4.10）：ρ\* = **0.0830**

实测值落在中间：随机样本 ρ_obs = **0.0695**，高于 0.0475、低于 0.0830。于是两个口径给出不同答案：

**区间不重叠口径。** 把两侧各自的 m̄ 与 ρ 代入 IC5 的 reach：

```
reach = 1.10·sqrt(1 + 12.162·0.0695) + 1.20·sqrt(1 + 71.75·0.2420) = 6.6362 pp
gap   = |1.80 - 5.70| = 3.9000 pp
```

reach > gap，两个区间在实测簇结构下**重叠**，不再是「不重叠所以显著」。

**直接簇稳健差值检验。** 两侧独立，差值方差为各自簇稳健方差之和：

```
差值 = 1.4374% - 5.5670% = -4.1296 pp
se_diff(i.i.d.)  = 0.008076  →  z = -5.1135,  p = 3.16e-07
se_diff(cluster) = 0.026779  →  z = -1.5421,  p = 0.1230
```

i.i.d. 口径下这是「高度显著」，簇稳健口径下**不显著**。

**由此产生的实质更正。** 原文 `results/RETRACTION_LAUNDERING_STUDY.md` 第 22 行写「两样本一致指向极高洗白；随机样本更高（98.6% > 94.4%），符合预期：大案关注度略高，故对照集**低估**了全领域程度」。按该仓自己的逐篇计数，这个方向性解读在簇稳健口径下站不住：两点估计之差不可区分。已登记为反面证据 `laundering-control-underestimates-refuted`（`claim_status: unaccepted`，`can_be_quoted: false`）。

**没有被推翻的部分。** 两侧洗白率各自极高（98.6% 与 94.4%）是各自的单侧估计，不受本次更正影响；「真实非披露 ≥93%」的上界论证由 `laundering-upper-6.6`（783/52，过近似）承担，同样不受影响。更正的范围只有「对照集低估」这一句。

## 4. 为什么 SR13 会乐观，以及合并量为什么不能救

SR13 用**单一 ρ** 加**合并 m̄ = 34.07**（57 篇 / 1942 条）。但两侧结构差得很远：

| 侧 | g | n | m̄ | ρ_obs |
|---|---:|---:|---:|---:|
| 随机样本 | 37 | 487 | 13.16 | 0.0695 |
| 对照集 | 20 | 1455 | 72.75 | 0.2420 |

对照集每篇平均 72.75 条引用，披露集中在少数几篇上，簇内相关高出随机样本 3.5 倍。用一个把它们平均掉的 ρ，无论取 0.0830 还是 0.10，都是在替数据决定方差。

把 57 篇直接合并算，会得到 ρ_pooled = **0.4729**（deff 16.64）——这个数字**更大**，但不能用来做组间比较：组间差异（4.13 pp）本身就是被当成「簇效应」吸收进去的，等于把要检验的东西算进噪声里。**合并量对组间比较是错的，分侧才是对的**，这一点写进 `OBS-010`。

## 5. 规则：IC6–IC11

v0.4.13 在 `independence` 下新增可选块 `empirical`：

```json
"empirical": {
  "source": "results/launder_random.json",   // 仓内路径，或省略并用 inline rows
  "rows_path": "rows",                       // JSON 内的列表路径；顶层即数组时可省略
  "n_field": "sampled", "k_field": "disclosed",
  "n_units": 37, "n_obs": 487, "k_total": 7,
  "se_cluster": 0.007326, "deff": 1.8448, "rho_obs": 0.0695
}
```

| 编号 | 判据 | 违规后果 |
|---|---|---|
| IC6 | 声明的 `n_units`/`n_obs`/`k_total` 必须等于 rows 的合计；配对 claim 用 `compare.self_*` 而不是合并值对齐 | blocker |
| IC7 | 声明的 `se_cluster`/`deff`/`rho_obs` 必须等于重算值（容差 5e-4 / 5e-3 / 5e-3）；缺字段也 blocker——重算才是声明 rows 的意义 | blocker |
| IC8 | 簇数 < 10：线性化方差本身不稳，`rho_obs` 只能当指示 | warning |
| IC9 | `rho_obs` 越出 [0,1)：如实报出，不静默截断 | warning |
| IC10 | `icc_assumed` 低于实测 `rho_obs`：那份敏感性是乐观的 | warning |
| IC11 | `independence.compare` 两侧都有 rows、且 i.i.d. 与簇稳健给出不同结论时，必须声明 `caliber`（`iid`/`cluster_robust`/`both`）；选 `iid` 还要 `caliber_reason`（≥20 字） | blocker |

IC11 是这一版的核心：**两个口径都算对，错的是事后挑一个支持句子的**。门禁不替人做选择，只要求把选择写下来。

另外修掉一处结构性缺口：此前 `independence` 只在 `stat_test` 上被读取，`quant_claim` 上写了也不校验——单侧比例（`laundering-random-98.6`、`laundering-control-94.4`）正是这种形态。v0.4.13 起 `quant_claim` 的 `independence` 同样过 IC1–IC11，否则 `empirical` 会变成一个没人验证的字段，与 `OBS-006` 描述的失效同型。

## 6. 变异测试（真实数据，不是构造样例）

在 `materials-ria-audit` 的实盘 claims 上逐项破坏，看门禁是否真的挡住：

| 编号 | 变异 | 结果 |
|---|---|---|
| P1 | `se_cluster` 0.007326 → 0.0065（小 11%） | blocker：`empirical.se_cluster=0.0065 but the rows give 0.007326` |
| P2 | 删掉 `compare.caliber`（两口径仍冲突） | blocker：`the two calibers disagree ... declare caliber` |
| P3 | `k_total` 81 → 80 | blocker：`k_total=80 but the rows sum to 81` |
| P4 | 删掉 `empirical`（退回只写 n_units/n_obs 的旧形态） | **pass_with_warnings** ← 见 §7 |
| P5 | `source` 指向仓内不存在/不含 rows 的文件 | blocker |
| P6 | `icc_assumed` = 0.05（低于实测 0.0695 与 0.2420） | warning：`below the measured rho_obs` |

## 7. 边界（不藏）

1. **删声明回绿**（P4）。`empirical` 是可选的：不写就回到 SR13 的假设口径，verdict 回到 `pass_with_warnings`。这与 `OBS-006` 原来的问题同型——规则只在声明后生效。要把它变成必填，门禁得按仓约定路径主动探测逐簇计数文件，那是扫描式而非声明式，本轮不做。登记为 `OBS-010`，触发条件写在里面。
2. **calib6 只作指示**。6 个簇低于 IC8 下限，`rho_obs=0.0051` 不能当校准值用，`laundering-upper-6.6` 也因此常驻一条 IC8 warning。
3. **Wald 在小 p 下不稳**。random37 的簇稳健 Wald 下界为 0.000015，贴着 0；区间宽度可以报，但不要把它当精确覆盖率。
4. **不是全量普查**。抽样上限 `PER_CITE=60/80`，`sampled` 可能小于 `post_cites_total`，逐簇方差继承这个截断。
5. **本轮没有做 cluster bootstrap 对照**。线性化与 bootstrap 在 37/20/6 个簇上可能给出不同宽度，未验证，不写成已验证。
6. **更正只针对一句话**。「对照集低估全领域程度」被否；洗白率本身、（过近似）上界、非披露 ≥93% 的结论都未被触到。

## 8. 结论

- `OBS-006` 的触发条件已命中，SR5 的簇稳健复算落地为 IC6–IC11，首个实盘案例是 `materials-ria-audit` 三组逐篇计数。
- 实测 ρ 让 `laundering-random-vs-control-gap` 从「i.i.d. 显著」变成「簇稳健不显著」，原文的方向性解读被登记为反面证据。这是本轮唯一被推翻的结论，也是它值得被记下来的原因：算术全对，结论仍可能错在方差口径上。