---
AIGC:
    Label: "1"
    ContentProducer: 001191440300708461136T1XGW3
    ProduceID: 577767eaf11c5fff5aa49c15a3292af0_6ba431f6039711f292fc5254008d8a86
    ReservedCode1: 2pR9vwgJ97wlCM37exAXmxyBbYk8ouUdtuR0SBlxGjNg6nhaYGA5Msis5tMyVxYWHkwKf7jilpY8sPVvOdR2yobzomnyeUcUyOgdjCU/GiQ0m5W5T8CW5qe208fZmbh0BsBwVBVQ3jDhnnboDo7vOTGN9Osrul+Os+s8iPEI8z5Pw46X9fHHl9K5Yew=
    ContentPropagator: 001191440300708461136T1XGW3
    PropagateID: 577767eaf11c5fff5aa49c15a3292af0_6ba431f6039711f292fc5254008d8a86
    ReservedCode2: 2pR9vwgJ97wlCM37exAXmxyBbYk8ouUdtuR0SBlxGjNg6nhaYGA5Msis5tMyVxYWHkwKf7jilpY8sPVvOdR2yobzomnyeUcUyOgdjCU/GiQ0m5W5T8CW5qe208fZmbh0BsBwVBVQ3jDhnnboDo7vOTGN9Osrul+Os+s8iPEI8z5Pw46X9fHHl9K5Yew=
---

# 103 分级分布型结论没有对应 kind

## 现象

`semi-equip-audit` 的 `docs/RESULTS.md` 第 1、2 节是该仓的核心结论：J1–J4 四条判据的 PASS/FAIL，以及 11 条宣称按 R0–R3 划分的可复现等级分布。但该仓 `protocols/claims.json` 一直是 `claims: []`。

不是没结论，是六个协议装不下它。

| kind | 判定形态 | 为什么装不下分级表 |
|---|---|---|
| `stat_test` | 组间检验 + `n_per_group` + 多重比较 | 分级表没有「组」，也没有检验。强行登记只会逼出 `n_per_group=?` 这种无意义字段 |
| `quant_claim` | 单值 + 容差 + 偏差百分比 | 分级表是一组计数，不是单值 |
| `agent_eval` | pass@k / pass^k + CI + harness | 与 agent 试验无关 |
| `general` | 描述性，不构成结论 | 它是结论。标 `general` 等于用分类把它降级成「不算结论」 |

登记成 `general` 最省事，但代价是一份真正的审计结论被贴上「描述性」标签，从此不进任何检查。这比空着更坏：空着至少 `zero_claim_reason` 留下了「这里查过」的记录。

## 这类表该被检查什么

不是逐个数字对不对（那要回到原始证据），而是表内自洽：

1. **计数守恒**：各级计数之和 = 总条目数
2. **单一归属**：同一编号不出现在两个级
3. **级别互斥且穷尽**
4. **分级依据可追溯到证据等级**（E0/E1/E2）

前三条是纯算术，不需要任何领域知识。

## 已经抓到的一处

`semi-equip-audit` 的 `RESULTS.md` 第 2 节：

- 标题写「阶梯分布（11 条）」
- `R0 ×5`，但列出 6 个编号：S-02 / S-03 / S-05 / S-07 / S-08 / S-09
- `R1 ×3`（S-01 / S-04 / S-06）、`R2 ×1`（S-10）、`R3 ×1`（S-11）
- 按标注合计 `5+3+1+1 = 10`，与标题的 11 不符；按列出的编号合计 `6+3+1+1 = 11`，与标题相符

也就是说：要么 R0 应为 `×6`，要么标题应为 10 条。两处必有一处错。

这不是第一次遇到数字表内部不一致，但它是第一次因为 `claims` 为空而完全没被任何检查碰到。11 条宣称的审计结论，此前从未经过一次算术核对。

## 为什么不现在收进协议

1. **只有一个案例、一张表。** 守恒检查要猜「哪一列是计数」，猜错的误报会超过收益。
2. **判定粒度不同。** 六个协议是逐条 claim 判定（这条宣称成立不成立）；守恒检查是表内自洽（这张表自己讲不讲得通）。前者能被 claim 字段驱动，后者要理解表格结构。
3. **更可能的落地形态不是新 kind**，而是 `claim_scan.py` 的一个附加提示：识别形如 `R0 ×5` 的计数标注，与同表编号列表比对。这条先记着，等第二个案例出现再定 schema。

## 当前处置

| 仓 | 原 `zero_claim_reason` | 现处置 |
|---|---|---|
| `semi-equip-audit` | 候选为预注册判据…尚无结果 | 改为「有结论、形态不匹配」，计数矛盾写进 `note` 待作者核对 |
| `surgical-robot-audit` | 所有带数字的候选均为预注册判据 | 修正：候选里混着审计引擎自检基准值（tau²=7、I²=87.5%、se=2），是工具正确性证据，不是被审计对象的数据 |
| `hopto-audit` | 候选为预注册判据，无实测结果 | 经核对准确，未改 |

## 附带发现

`surgical-robot-audit` 的 `tau²=7 / I²=87.5% / se=2` 出现在 `docs/审计方法.md` 与 `README.md`，是把已知答案喂给审计引擎的单元测试期望值。它有两种被误用的可能：

- 当成审计结论登记，等于把手算基准说成真实数据
- 完全不被记录，则「引擎在已知答案上通过」这一事实没有留下痕迹

当前的处置是后者：只写进 `zero_claim_reason` 的说明，不占一条 claim。若将来出现第二个仓也做同类的引擎自检，应考虑给它一个独立字段（例如 `tool_self_check`），而不是塞进业务台账。
*（内容由AI生成，仅供参考）*

## 第二个案例：清单计数

复核 `medimaging-audit` 的 28 条候选时，补登记了两条被漏掉的结论：

| 新增 claim | 为什么必须登记 |
|---|---|
| `siemens-70pct-crosscaliber-clean` | 台账原有 `united-90pct-crosscaliber`（联影 90% 跨口径不可比），却没记 M-04 西门子 70% 声明了对照、口径完整。只记不利判定、不记有利判定，台账本身就是选择性登记 |
| `medimaging-crosscaliber-violations-2` | 「违规 2 条」是判定结果，此前只存在于正文 |

违规计数这条走 `kind: general`，门禁给 warning（描述性、不构成结论）。这是第二次遇到同一类形态——**计数/清单型结论没有 kind**。

但它与 `semi-equip-audit` 的分级表不同：

| | semi-equip-audit | medimaging-audit |
|---|---|---|
| 形态 | 4 个层级 × 各自计数 + 编号列表 | 单条计数（违规 2 条） |
| 可做的不变量 | 计数守恒、单一归属、级别穷尽 | 只有一个数，无内部约束 |
| 能否被检查 | 能（纯算术） | 不能（要回到 RESULTS.md 逐条数） |

所以 `next_trigger` 里写的「先落地为 claim_scan 的附加提示」仍不成立：守恒检查只对分布表有意义，对单条计数无处施力。它要的是别的机制——即「正文提到的计数必须出现在台账里」这条覆盖规则，而这属于人工复核，不是算术。

**结论**：第二个案例确认了缺口存在，但形态不足，仍不收进协议。`OBS-001` 的 `next_trigger` 收窄为「出现第二张**分布表**」。
