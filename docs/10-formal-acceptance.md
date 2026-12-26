# 10 形式化验证的接受协议（三证框架）

**协议 ID**：`FA-001`　**版本**：1.0　**对位仓库**：`TOE-SYLVA`, `toe-verification`, `proof-kernel-m0`, `ai-lean-math`, `sylva-*`

## 问题

`lake build` 通过只说明"按写出的命题检查通过"，不说明"写出的命题就是你要的结论"。形式正确不等于目标达成。

## 四个失效模式

| 失效模式 | 机制 | 现有检查能否发现 |
|---|---|---|
| 查错性质 | 形式化时加了限制前提，定理比验收要求弱一圈，内核检查全通过 | 否 |
| 共享盲区 | 生成者与验证器共享同一份写错的语义规范，同时失明 | 否 |
| 审计无限递归 | 每个验证器都需要下一个验证器担保 | 否（无终止声明） |
| 接受后失效 | 环境 / 目标 / 分布 / 信任基变化，旧结论仍被引用 | 否（无撤销机制） |

## 三证（操作条件，不保证结果为真）

1. **健全性 soundness**：验证器确实能查出这类错误。需给出**检出能力证据**（参照反例测试、已知错误集的检出率），而不是"它是内核所以可信"。
2. **独立性 independence**：验证器与生成者不共享盲区。换模型、换提示、多轮自我批评**都不自动构成**独立性证据。
3. **目标保真 fidelity**：形式化命题 = 利益相关者真正要解决的问题。需人工签署的规范复核。

## 接受的六要素

| 要素 | 内容 |
|---|---|
| 工件 | 被检查对象 + 版本 + 哈希 |
| 声明 | 查什么性质、边界在哪 |
| 验证器 | 内核 / 检查器 / 实验协议 + 版本 + 权限 |
| 证据集合 | 证明项、证书、日志、反例、批准记录 |
| 分层目标 | 谁想要什么、谁批准验收、形式规范是什么 |
| 风险与使用场景 | 影响多大、可不可逆、部署给谁 |

## 最小落地：`acceptance.yaml`

```yaml
protocol: FA-001
theorem: TOE-SYLVA/xxx
statement_hash: sha256:...
artifact_commit: <git sha>
checker:
  name: lean4
  version: "4.x"
  command: "lake build"
soundness_evidence: <参照反例测试记录 / 已知错误集检出率>
independent_checker:
  impl: <不同实现或不同模型>
  shared_spec_source: <与生成者不共享的规范来源>
fidelity:
  reviewer: <人工>
  spec_ref: <物理定义出处>
  reviewed_at: <YYYY-MM-DD>
risk_class: high | medium | low
trust_anchor: <信任链在此终止的公开假设>
revocation:
  trigger: <何种变化导致失效>
  process: <撤销流程>
  downstream: <受影响的下游清单>
status: accepted | provisional | unaccepted | revoked
```

## 硬规则

- 无 `trust_anchor` → `status: unaccepted`，禁止在报告里表述为"已验证"。
- `risk_class: high` 且无 `independent_checker` → `unaccepted`。
- 任一字段变更 → `status` 重置为 `provisional`，需重新签署 `fidelity`。
- 信任链必须终止于公开可读的假设，不允许"相信某内部标准"作为终点。

## 已知缺口

- "独立性证据"无操作化标准（如何证明两个验证器不共享盲区）。
- 健全性证据的采集方法未定义。
