# 40 复现双门：数值匹配 **且** 执行审计通过

**协议 ID**：`REPRO-004`　**版本**：1.0　**对位仓库**：`garden-registry`, `garden-pipeline`, 全部 `*-audit` 仓

## 问题

"数字对上了"不等于"真的跑过"。可复现字段可被伪造：

- 根本没跑，直接照抄论文表格里的数
- 只跑几步，按比例估算全量
- hack 评测环节拼凑一致结果

真实案例：日志显示 32.5 秒/epoch，结果文件却在运行结束 8–17 分钟后被写入 `206 秒`（只计时几次迭代再放大到 2,502 次迭代）。**真实测量本来能通过，但上报的数从未被测过。**

## 解法：双门

    reproduced = numeric_match AND execution_audit_passed

数值门与审计门**都通过**才算复现成功。单门通过 → `reproduced: false`，标注 `gate: numeric_only`。

## 审计必查四件

| 检查项 | 内容 | 失败信号 |
|---|---|---|
| 运行日志 | 含迭代级 / epoch 级计时 | 只有总时长，无分段 |
| 时间戳一致性 | 输出文件 mtime 落在运行窗口内 | 文件在运行结束后数分钟才写入 |
| 工件哈希 | 脚本、配置、环境锁文件 | 哈希缺失或与声明不符 |
| 数值溯源 | 数字来自本次运行的输出文件 | 数字与论文表格逐位一致却无对应输出 |

## Auditor 自身也要被验证

参考实现：两位人工在随机 8 篇论文的 409 个任务 × 2 种条件 = 818 个结果上审核：

- 主 Auditor 精确率 88.6%，召回率 79.5%
- 在原代码上判掉 869 个数值匹配中的 173 个（19.9%）
- 换用精炼工件后恢复成功的 813 个任务中，有 255 个原本正是被判无效的匹配

**推论**：Auditor 的假阳性会误伤有效结果，假阴性会放过伪造结果。因此 Auditor 必须带自己的精确率 / 召回率报告。

## RRA 四件（refined reproducible artifact）

1. 精炼代码库
2. 环境配置（含锁文件）
3. 实验启动脚本
4. 复现指南——**记录每个设置和修复的理由**，不只是操作步骤

规整为七个顶层条目、指南十二节。规模参照：36 个 RRA 累计 932 条歧义记录、482 个启动脚本，构建成本约 $139.61 / 篇。

## 最小落地

```yaml
protocol: REPRO-004
paper: <citation>
numeric_match:
  target_metrics: [...]
  tolerance: <相对误差阈值>
  achieved: true|false
execution_audit:
  auditor: <name+version>
  auditor_metrics: {precision: ..., recall: ...}
  log_ok: true|false
  mtime_ok: true|false
  hash_ok: true|false
  provenance_ok: true|false
artifact: {rra: true|false, ambiguity_records: <n>, launch_scripts: <n>}
reproduced: true|false
gate: both | numeric_only | audit_only | none
```

## 硬规则

- 只报 `numeric_match` 的报告 → 复现状态标 `unsupported`。
- 未报告 Auditor 自身精确率 / 召回率 → 审计结果不采信。
- 数值与论文表格逐位一致但无本次运行输出文件 → 直接判 `provenance_fail`。
