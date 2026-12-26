# 20 残差归因：把"准不准"改成"错在哪"

**协议 ID**：`SIM-002`　**版本**：1.0　**对位仓库**：`garden-simulator`, `garden-sim2real`, `urban-rural-cluster-sim`, `garden-cea`, `garden-forecast-null`

## 问题

校准报告只报 RMSE/R² 时，"残差小"可以是**把诊断信号拟合掉**的结果。残差里混着三种来源不同的信号，都表现为"非白噪声的系统性偏差"：

| 信号 | 来源 | 是否可调参消除 | 意义 |
|---|---|---|---|
| 模型形式误差 | 简化假设与真实世界不一致 | 否 | 先天缺陷 |
| 参数误差 | 参数取值不对 | 是 | 可修 |
| 状态漂移 / 结构变化 | 真实损伤、工况迁移 | 不应消除 | **这正是要检测的东西** |

## 量级事实

模型形式误差往往**大于**真实信号：

- 桥梁毫米级损伤 → 形变变化约 0.1 mm
- 边界假设不准 → 偏差可达 0.5 mm

因此必须区分来源，否则无法判断"结构是否真出问题"。

## 盲目拟合的三个后果

1. 参数被调到恰好抵消模型形式误差，残差归零，模型显示"很准"；换工况立即失效。
2. 模型以高置信度输出错误结果——它从未被允许"承认没见过这个场景"。
3. 真实损伤信号被当误差拟掉，输出"一切正常"。

## 正确做法（有量化先例）

**两套本体分工**（KG4DT 路线）：

- `OntoModel`：管物理模型的描述（组件、方程、适用工况），从 OntoCAPE 扩展
- `OntoProcess`：管过程知识
- 工况一换 → **重新选模型**，而不是沿用旧参数
- 报告结果：误差 34.2% → 7.2%（并公开承认三条边界）

## 最小落地

```yaml
protocol: SIM-002
model: <name>
applicability_domain: <工况族 / 输入范围>
calibration_set:
  state: normal | damaged | unknown
  recorded: true   # 必须显式声明校准时的结构状态
residual_report:
  model_form: {estimate: <值>, method: <方法>}
  parameter:  {estimate: <值>, method: <方法>}
  state_drift:{estimate: <值>, method: <方法>, changepoints: [<时间戳>]}
out_of_domain_behavior: flag | refuse   # 禁止 silent extrapolation
```

## 硬规则

- 校准报告**禁止只报** RMSE / R² / MAE。缺三分解 → 报告标 `unsupported`。
- 模型越界时必须输出 `out_of_domain: true`，不得静默外推。
- 残差时序必须做结构变点检测（CUSUM / 逐时残差漂移），变点报告与"模型误差"**分开归档**。
- 校准集来自"无损伤 / 无异常"状态时必须写明前提，否则残差归因不成立。

## 已知缺口

- 模型形式不确定性的**量化流程**没有现成方法，目前只能定性声明 + 量级估计。
- 变点检测的阈值选取会直接影响"结构变化"的假阳性率，尚无统一校准方式。
