# 116 · `proportion.ci95` 是单侧 95% 下界，不是双侧 95% 区间

> 2027-01-01 · `tools/protocol_check.py` v0.4.13（本轮无代码改动，只记录实测） · 触发：`medimaging-audit` 新增 `cm1-j2-eig-negative-control`

## 1. 现象

新增条目 `k=n=20`，按双侧 95% 精确区间填 `proportion.ci95=[83.16,100]`，门禁回 blocker：

```
proportion.ci_method=clopper-pearson recomputes to [86.089, 100.000]% but the ledger
quotes [83.16, 100]%: the label does not match the arithmetic
```

改成 `[86.09,100]` 后该条 `SUPPORTED`，仓级 verdict 回到 `pass_with_warnings`。

## 2. 代码

`pc_v0413.py`：

```python
def cp_lower(n, alpha=0.05):
    """Clopper-Pearson one-sided lower bound when all n trials succeeded."""
    if n <= 0:
        return 0.0
    return alpha ** (1.0 / n)
```

`k=n` 时三种写法：

| 口径 | 公式 | 含义 |
|---|---|---|
| 单侧 95% 下界 | `0.05**(1/n)` | 门禁实际复算值，也是 `ci95` 承载的值 |
| 双侧 90% 下界 | `0.05**(1/n)` | 与上一行数值相同（单侧 95% ≡ 双侧 90%） |
| 双侧 95% 精确下界 | `0.025**(1/n)` | 常见统计软件的 `clopper-pearson 95%` |

所以 `ci_method=clopper-pearson` + 字段名 `ci95` 组合，读起来是第三种，算的是第一种。

## 3. 两条已登记 claim 的差

| claim | k/n | 单侧 95% | 双侧 95% | 差 | 判据 | 是否受影响 |
|---|---|---|---|---|---|---|
| `medimaging-audit/cm1-j1b-class-acc` | 60/60 | 95.1297% | 94.0371% | 1.0927pp | ≥90% | 否，两种口径都过 |
| `medimaging-audit/cm1-j2-eig-negative-control` | 20/20 | 86.0892% | 83.1567% | 2.9325pp | 20/20 全中 | 否，判据是「全部成立」 |

差随 n 减小而增大。若阈值落在两个下界之间（例：`k=n=20` 且判据「下界 ≥85%」），口径选择直接决定 pass 还是 fail——单侧 95% 下界更宽松，更容易声称越线，方向上是**偏激进**，不是偏保守。

## 4. 为什么不改

改字段语义要动已登记 claim 的 `note` 与 13 仓回归，而当前 58 条 claim 里没有一条用 `ci95` 下界与阈值做显式比较。按「先量真实形态再写检查」：等第一条真实实例出现再拆字段（`ci95_low_onesided` / `ci95_low_twosided` + `ci_sided`）。在此之前保留现状，并要求新登记 claim 的 `note` 写明用的是哪一种口径——本轮新增那条已按此写。

## 5. 边界

- 门禁两次算术都对：单侧口径算单侧值，只是字段名只表达了一种口径。
- 本条不改变任何既有 claim 的 verdict。`cm1-j1b-class-acc` 的 `ci95=[95.13,100]` 与 `note` 中「95% 单侧下界」一致，无需改。
- 记为 `OBS-011`，与 `OBS-008`（同形数值属于另一个量）互为对照：这次不是量搞错，是同一个量两种口径共用一个字段名。
