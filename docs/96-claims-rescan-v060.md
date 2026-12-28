---
AIGC:
    Label: "1"
    ContentProducer: 001191440300708461136T1XGW3
    ProduceID: 577767eaf11c5fff5aa49c15a3292af0_48bbcf7b01b511f2b8f452540038ca45
    ReservedCode1: kpAd3sQQFa6WMHVYxk8I6Iko6SLE/mdcEdeyLZ3g/21ZQCZVoqsgLBG2qxQ53PcFp0df+izp8tcrPZNrjuhWU9/w4p9ai5QxsCCPVXIp/k9d0sE6kesNY5cZkGSVWlNyCuIGxx/bNoIA+n2qMpCCyXr/3w1uMQPEGZyMh1KdAELmBWkj5zgo3mTBHQM=
    ContentPropagator: 001191440300708461136T1XGW3
    PropagateID: 577767eaf11c5fff5aa49c15a3292af0_48bbcf7b01b511f2b8f452540038ca45
    ReservedCode2: kpAd3sQQFa6WMHVYxk8I6Iko6SLE/mdcEdeyLZ3g/21ZQCZVoqsgLBG2qxQ53PcFp0df+izp8tcrPZNrjuhWU9/w4p9ai5QxsCCPVXIp/k9d0sE6kesNY5cZkGSVWlNyCuIGxx/bNoIA+n2qMpCCyXr/3w1uMQPEGZyMh1KdAELmBWkj5zgo3mTBHQM=
---

# 96 13 仓 v0.6.0 重扫：101 条候选，24 条来自台账

## 全量对比

| 仓库 | v0.4.3 | v0.6.0 | 其中台账 | 增量来源 |
|---|---:|---:|---:|---|
| `materials-ria-audit` | 18 | 18 | 0 | — |
| `medimaging-audit` | 16 | 18 | 2 | 台账 +2 |
| `ai-compute-audit` | 7 | **15** | 8 | 台账 +8 |
| `minilidar-supply-audit` | 5 | **9** | 4 | 台账 +4 |
| `semi-equip-audit` | 7 | 8 | 1 | 台账 +1 |
| `solid-state-audit` | **0** | **8** | 8 | 台账 +8 |
| `cavegs-audit` | 5 | 5 | 0 | — |
| `leo-constellation-audit` | 5 | 5 | 0 | — |
| `seam-audit` | 3 | 3 | 0 | — |
| `evtol-cost-audit` | 3 | 3 | 0 | — |
| `surgical-robot-audit` | 6 | 6 | 0 | — |
| `hopto-audit` | 1 | 1 | 0 | — |
| `eda-coverage-audit` | 1 | 2 | 1 | 台账 +1 |
| **合计** | **77** | **101** | **24** | **+24** |

77 + 24 = 101，账对得上。**新增的 24 条全部来自台账，Markdown 一条没多。**

这个分布本身就是结论：漏掉的不是表述，是文件格式。

## 最刺眼的一行不是 solid-state

`solid-state-audit` 从 0 到 8 是预期内的——已知它的宣称全在 `ledger/claims.csv`。修完就该这样。

真正该看的是这一行：

> `materials-ria-audit`：读到 **10 个** 台账文件，命中 **0 条**候选。

它有最规范的自有台账：`registry/claims/*.claim.json`，每条带 `id`、`value`、`unit`、`source`。
10 个文件全被打开、全被解析，一条候选都没出来。

原因：**扫描器靠字符串信号判定**（`%`、`倍`、`mult`）。而规范台账里的数字是

```json
{"id": "laundering-random-98.6", "value": 0.986, "unit": "proportion"}
```

没有百分号。`classify()` 看不见它。

### 于是出现一个反面激励

| 台账写法 | 规范程度 | 能否被扫到 |
|---|---|---|
| `"淘汰率 97.2%"` 写在 CSV 单元格里 | 低（人读的） | ✅ 能 |
| `{"value": 0.972, "unit": "proportion"}` | 高（机器读的） | ❌ 不能 |

**台账越规范，越扫不出来。**

这不是小 bug。它意味着这套扫描对"刚开始整理、数字都散在文档里"的仓有效，
对"已经把数字结构化好"的仓失效——而后者恰恰是最该被纳入门禁的仓。

## 修法要说清楚，但这一轮没做

正确做法不是再加字符串特征（`proportion`、`ratio`、`p_value`…），那是把正则换成更长的正则。应该换成**按 schema 判定**：

```
JSON 台账中，条目同时含（value 或 estimate）与（unit 或 量纲字段） → 直接算候选，不看字符串
```

这样 `0.986 + proportion` 与 `97.2%` 等价，规范与否不再影响召回。

这一轮**没有实现**。原因是它要先定义「什么算一条带量纲的条目」，而 13 个仓的台账 schema 各不相同
（`registry/claims/*.claim.json` 一种、`ledger/claims.csv` 一种、`protocols/claims.json` 第三种）。
按 schema 判定必须先有归一化层，不是加一段 if 能完事。**先记为已知缺口，不硬塞半成品。**

## 一个操作教训

首轮批量扫描撞了两轮坑，都值得记：

1. **子进程没带 `GITHUB_TOKEN`**。`claim_scan.py` 支持 token，但 `subprocess.run` 默认不继承我设置的
   环境变量，于是 13 仓批量扫变成了匿名 60 次/小时——第二批直接 `403 rate limit exceeded`。
   前两个仓能过，是因为匿名额度还没耗尽。**「前几次成功了」不能证明配置对。**
2. **单批太大触发上游超时**。一次跑 6 仓时整批被截断，已扫结果没落盘。
   改成**每仓扫完立即写 JSON**，中断后可从断点继续，重跑只补失败的那几个。

第 2 条是通用的：批量作业的中间结果要即时落盘，否则超时等于全丢。

## 状态

- 扫描结果：`temp/scan13.json`（13 仓完整候选，含 `src` 字段）
- 待登记清单：`temp/todos/*.md`（13 份，已按 v0.6.0 重新渲染）
- **清单尚未推送到各仓**——本轮推送阶段设备端持续超时，见下一轮。
*（内容由AI生成，仅供参考）*
