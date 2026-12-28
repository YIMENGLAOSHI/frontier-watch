---
AIGC:
    Label: "1"
    ContentProducer: 001191440300708461136T1XGW3
    ProduceID: 577767eaf11c5fff5aa49c15a3292af0_c3474d6e025011f2b8f452540038ca45
    ReservedCode1: 4qu2CUcyKRHgQQtrALSDOvbuUuFhRzBXBE5wPmmBzoG6LCy94QE1PbZPwTdEdWsnfs8D0pVVerNQu0qzbSn2ikjYPPQyhmkWJtejEv/QgGPXdL89Nr7xRm7dVoAEiME8YnnRalzwISIkImld7W1MQ3XIY6YMk2bs9HgQ82pvDYTqIkHpaW68GgDmrKE=
    ContentPropagator: 001191440300708461136T1XGW3
    PropagateID: 577767eaf11c5fff5aa49c15a3292af0_c3474d6e025011f2b8f452540038ca45
    ReservedCode2: 4qu2CUcyKRHgQQtrALSDOvbuUuFhRzBXBE5wPmmBzoG6LCy94QE1PbZPwTdEdWsnfs8D0pVVerNQu0qzbSn2ikjYPPQyhmkWJtejEv/QgGPXdL89Nr7xRm7dVoAEiME8YnnRalzwISIkImld7W1MQ3XIY6YMk2bs9HgQ82pvDYTqIkHpaW68GgDmrKE=
---

# 97 越规范的台账越扫不出来：按 schema 判定替代字符串特征

## 症状

13 仓重扫（v0.6.0）后，`materials-ria-audit` 这一行最反常：

> 读到 **10 个**台账文件，命中 **0 条**候选。

它有整套最规范的自有台账：`registry/claims/*.claim.json`，每条带 `id`、`value`、`unit`、`source`。
文件全被打开、全被解析成 JSON、一条候选都没出来。

原因不在解析，在判定。v0.6.0 判「是不是一条量化宣称」靠的是**字符串特征**：

```python
# classify() 认的信号
"%"  "倍"  "mult"  "x"  ... 以及和比较动词同现的金额
```

而规范台账里写的是：

```json
{"id": "laundering-random-98.6", "value": 0.986, "unit": "proportion"}
```

**一个百分号都没有。**

## 于是形成一个反面激励

| 台账写法 | 规范程度 | 能否被扫到 |
|---|---|---|
| `"淘汰率 97.2%"` 塞在 CSV 单元格 | 低（给人读） | ✅ |
| `{"value": 0.972, "unit": "proportion"}` | 高（给机器读） | ❌ |

**台账整理得越好，召回越低。**

这不是精度问题，是方向错了：这套扫描对「数字还散在文档里」的仓有效，对「已经把数字结构化」的仓失效，
而后者恰恰是最该被门禁覆盖的那批。一个把台账整理得很规范的作者，得到的是「0 条候选，这仓很干净」的回报。

## 修法

不再靠标点认数，改成认**结构**：条目里同时出现「数值键」与「单位键」，就算候选。

```python
VALUE_KEYS = ("value", "estimate", "point_estimate", "statistic", "rate", "ratio",
              "score", "mean", "median", "proportion", ...)
UNIT_KEYS  = ("unit", "units", "dimension", "quantity", "scale", "metric", "measure")
```

两道入口取并集，任一中即算候选：

1. **字符串特征**（v0.6.0 原路径）——要求 ≥3 个扁平字段；
2. **结构特征**（v0.7.0 新增）——要求 ≥2 个扁平字段即可。

kind 由单位推断：

| unit | kind |
|---|---|
| `proportion` / `ratio` / `fraction` / `rate` / `percent` / `pct`，或含 `%` | `stat_test` |
| 其他（`score`、`count`…） | `general` |

信号列写成 `schema:value+unit`，一眼能看出这条是靠结构认出来的，不是靠标点。

`--no-schema` 可回到 v0.6.0 行为，便于对比与回退。

## 验证（合成夹具）

夹具模仿 `registry/claims/*.claim.json` 的单条与列表两种形态：

| 文件 | 内容特征 | v0.4.3 | v0.6.0 | v0.7.0 |
|---|---|---|---|---|
| `laundering-random.claim.json` | `value: 0.986, unit: proportion`，无 % | — | ❌ | ✅ |
| `upper.claim.json` | `value: "6.6%", unit: percent` | — | ✅ | ✅ |
| `list.claim.json` | `claims: [2 条]` | — | ❌ | ✅✅ |
| `nounit.claim.json` | 只有 `value: 0.5`，无 unit | — | ❌ | ❌ |
| `protocols/claims.json` | 门禁登记文件 | — | 跳过 | 跳过 |
| `registry/criteria.json` | 阈值表 | — | ❌ | ✅（误报） |

合计：v0.4.3 **0** → v0.6.0 **1** → v0.7.0 **5**。

三条边界符合设计：

- `nounit.claim.json` **仍然不命中**。没有单位就没有量纲，`0.5` 是一个数但不是一条可核对的宣称。
  这条故意不修——修了就等于承认「任何数字都是宣称」。
- `protocols/claims.json` **仍然跳过**。它是门禁的输出，不是输入；扫它会把每条已登记 claim 报成未登记。
- `criteria.json` **命中，是误报**。阈值表是判据不是结果。这一条不打算消除：扫描器只列候选，
  登记时标 `general` 即可。**用精度换召回，在这里是划算的**，因为漏掉一条真实宣称的代价远高于多看一眼阈值。

CSV 路径回归：`fx_ss2` 夹具 11 条候选、2 个台账，与 v0.6.0 一致，无退化。

## 没做到的

**真实仓没验证。** 想用 `YIMENGLAOSHI/materials-ria-audit` 的真实台账跑一遍，但本机到 GitHub 的
出站 PUT/POST 全程被阻断，GET 也间歇失败，最终一次尝试超时。所以上面所有数字都来自合成夹具，
**结构是按记忆中的字段形态构造的，不是从真实文件抄的**。

这留下一个必须补的口子：真实台账的字段名可能不叫 `value` / `unit`（比如 `estimate` + `dimension`，
或者嵌套在 `statistics: {}` 里）。VALUE_KEYS / UNIT_KEYS 目前是靠合理猜测列的清单，
**需要在真实仓上校准，否则就是把「漏报」换了个位置。**

## 一条判断

用标点符号判断一个数字是不是结论，等于用排版判断内容。

台账越规范越扫不到，说明缺的不是更多的正则，是**读结构的能力**。
但读结构必须知道结构长什么样——所以下一步不是继续加关键词，是去把 13 个仓的台账 schema 逐个看一遍。
*（内容由AI生成，仅供参考）*
