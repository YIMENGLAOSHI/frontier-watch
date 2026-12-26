# 92 claims 登记推进：从接入到受约束

## 问题

v0.3.0 把协议引用挂到了 13 个审计仓，每仓三个文件：`PROTOCOLS.md`、`.github/workflows/protocols.yml`、`protocols/claims.json`。

但 `claims.json` 全是空数组。而空声明下门禁必然通过（exit 0，已实测）。

**结论：13 个仓"已接入"，0 个仓"受约束"。** 这不是执行疏漏，是设计上的必然——门禁只能校验已声明的东西。

## 办法

`tools/claim_scan.py`：扫 Markdown，把带数字的表述连位置一起摆出来。不判真伪，不写 claims.json。

```bash
python tools/claim_scan.py --path . --out protocols/claims-todo.md
python tools/claim_scan.py --repos YIMENGLAOSHI/medimaging-audit --json
```

作者看清单，对每条选一种处置：

| 处置 | 含义 |
|---|---|
| 登记为 claim | 是对外结论，需满足协议字段 |
| 标 `kind: general` | 描述性数字，不构成结论 |
| 从文档删除 | 既不是结论也不该保留 |

## 首次全量扫描结果（2026-12-26）

13 个仓，77 条候选：

| 仓库 | 候选数 | 仓库 | 候选数 |
|---|---|---|---|
| `materials-ria-audit` | 18 | `cavegs-audit` | 5 |
| `medimaging-audit` | 16 | `seam-audit` | 3 |
| `semi-equip-audit` | 7 | `evtol-cost-audit` | 3 |
| `ai-compute-audit` | 7 | `hopto-audit` | 1 |
| `surgical-robot-audit` | 6 | `eda-coverage-audit` | 1 |
| `minilidar-supply-audit` | 5 | `solid-state-audit` | 0 |
| `leo-constellation-audit` | 5 | | |

每仓已生成 `protocols/claims-todo.md`。

### 三类典型候选

扫描出的不是随机噪声，能看出各仓的宣称结构：

**A. 结果断言**（`medimaging-audit`）：`J1 PC 碘 Z_eff 相对误差 ≤5% 实测 0.64% PASS`。这是标准 claim，需要 `evidence`、`n`、CI。

**B. 判据而非结果**（`surgical-robot-audit`）：`手术时间差 ≥20% = 定量揭示`。这是预注册阈值，应标 `kind: general`——它规定了什么算发现，本身不是发现。

**C. 口径裁决**（`leo-constellation-audit`）：`「4 万+」口径 RECONCILED（+5.3%）可引用；「5.3 万」UNRECONCILED（+39.5%）不得引用`。这是审计结论，最该登记——它直接决定哪个数字能对外用。

三类混在一张表里，正说明**扫描不能自动判定 kind**。B 类若被误判成 `stat_test`，CI 会要求它给 `n_per_group` 和 `leak_status`，而这两项对阈值毫无意义。

## 扫描器的边界

| 类型 | 说明 |
|---|---|
| 漏报 | 中文数字（"三倍""一半"）、区间（"60 到 80"）、表格跨行的数值 |
| 误报 | 预注册阈值表、预算金额表、审计判据 |

`solid-state-audit` 命中 0 条，但它只有 3 个 Markdown。**0 候选不等于 0 宣称**，只等于扫描器没抓到。

## 一条判断

这一步的价值不在清单本身，在把"要不要为这个数字负责"变成一次显式选择。空 `claims.json` 是沉默，沉默在协议里等于没有结论——但读者不会这么理解，读者会把文档里的数字当结论。

**沉默是最贵的一种不声明。**

## 位置可能不存在（v0.4.3 修复）

首轮清单里 `materials-ria-audit` 的 `KAIROS_PROPHET.md`、`RETRACTION_LAUNDERING_STUDY.md` 在仓库根都不存在，
真实路径是 `experiments/prophet/` 与 `results/` 下的同名文件。原因是从本地镜像目录生成，未按仓库树校正。

现在每条候选带 `exists` 字段，不存在的位置在清单里以 `⚠` 前缀标出，模板顶部写明「登记前必须换成仓库内真实路径」。
本轮重扫后，`materials-ria-audit`（18 条）与 `medimaging-audit`（16 条）已全部解析到真实路径，无 ⚠ 条目。
