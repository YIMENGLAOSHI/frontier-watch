# 118 · 证据文件存在性：三条一直靠人守的纪律，写进代码

> 2027-01-01 · `tools/protocol_check.py` v0.4.15 · 协议索引 v0.5.29 · 触发：59 条 claim 的字段审计

## 1. 起因：审计出三个"写进台账但没人读"的字段

把 59 条 claim 出现的 32 个顶层字段逐个对照门禁代码，三个字段有写入、无读者：

| 字段 | 条数 | 门禁读取 | 判断 |
|---|---|---|---|
| `note` | 23 | 0 | 自由说明，不校验合理 |
| `evidence_extra` | 1 | 0 | v0.4.13 自己加的，加进去后没有任何检查读过它 |
| `claim_status` | 1 | 0 | 四态纪律写在协议索引里，代码里没有枚举 |
| `from` / `to` | 2 / 2 | 0（直读） | 经 `FORM_ENDPOINTS` 间接读，不是缺口 |

更要紧的是：grep 全部门禁代码，existence 类检查只有 `independence.empirical.source` 与 `rows_path` 两处。**`evidence` 本身没有文件存在性检查**，只校验"是个非空字符串"。于是 `evidence: "docs/不存在.md"` 能走过每一道检查——堆在它上面的比例复算、区间复算、簇稳健标准误全部照常通过。算术正确与证据可证是两件事，缺了存在性这一环，前者支撑不了后者。

## 2. 改动

**EV1 — 证据目标必须存在。** `evidence` 与 `evidence_extra`（字符串或字符串数组）必须指向仓内存在的文件，或 `http(s)://` URL。空字符串与纯空白 → blocker；路径不存在 → blocker；URL → 放行不核验。

**EV2 — `claim_status` 只能取四态。** 声明时必须在 `accepted / provisional / unaccepted / revoked` 内，否则 blocker。比较时 `strip().lower()`：`ACCEPTED` 视为 `accepted`，不做大小写惩罚，但 `mostly` 这类第五态一律拦下——"基本成立"不是状态。

自检 142 → 151 assertions，151/151 通过。

## 3. 核验：60 个目标逐个对远端文件树

真仓核验不能靠离线语料代替。用 `git/trees/main?recursive=1` 取 13 仓文件树，逐仓读 `protocols/claims.json`，把 60 个目标（59 条 `evidence` + 1 条 `evidence_extra`）逐个比对：

| 项 | 结果 |
|---|---|
| 覆盖仓库 | 13 / 13 |
| 覆盖 claim | 59 条 |
| 证据目标 | 60 个 |
| 缺失 | **0** |
| 大小写不符 | **0** |
| 文件树被截断 | 0 |

这轮真实台账零新增拦截。这说明这 60 个目标此前是被人守着的，不是被门禁守着的——新增能力只能在变异上验证，不能在真实数据上制造拦截来"证明"自己有用。

## 4. 回归的第一次全红，暴露的是语料缺陷

首轮 13 仓回归：12 仓 `fail`，全部报 `evidence is not in the repository`；`hopto-audit` 是 `pass_with_warnings`（0 条 claim，无可查目标）。

实测确认根因：`temp/corpus/medimaging-audit/docs/RESULTS.md` 不存在。`corpus/` 是给 `claim_scan` 准备的离线语料，只存扫描需要的文件，不是完整仓镜像。旧检查不查存在性，这个缺口从未暴露；一旦加上存在性检查，不完整的夹具立刻全网打红。

处置：按远端补齐 14 个被 `evidence` 引用的文件（`docs/RESULTS.md` × 9 仓、`ledger/claims.csv` × 2 仓、`ledger/data_audit.csv`、`ledger/datasheets.csv`、`artifacts/demo_v02_report.md`、`docs/benchmark_protocol.md`、`registry/claims/kairos-prophet.claim.json`），并把回归输入从 `snap_v0527` 快照换成远端 `main` 上的实际台账。此后回归等价于"真实台账 × 真实文件树"。

`corpus/` 仍不是整仓镜像。将来任何新的文件类检查，都要先确认夹具完整，否则会重复这次假红。这条写进 `OBS-013.open_edge`。

## 5. 回归与变异（修复基线后）

**回归**：13 仓 verdict 与 v0.4.14 **逐仓一致**——`pass` 6 仓（`surgical-robot-audit`、`solid-state-audit`、`seam-audit`、`minilidar-supply-audit`、`evtol-cost-audit`、`eda-coverage-audit`）、`pass_with_warnings` 7 仓、`fail` 0 仓。改动只新增 note，无 verdict 变化。

**变异**（在真实 `leo-constellation-audit` 台账上做，同一输入分别跑 v0.4.14 与 v0.4.15）：

| 探针 | 改动 | v0.4.14 | v0.4.15 | 结论 |
|---|---|---|---|---|
| P1 | `evidence` → `docs/NOT_THERE.md` | pass_with_warnings | **fail** | 新增拦截 |
| P2 | `evidence_extra` → 不存在 | pass_with_warnings | **fail** | 新增拦截 |
| P3 | `claim_status` → `mostly` | pass_with_warnings | **fail** | 新增拦截 |
| P5 | `evidence` → 三个空格 | pass_with_warnings | **fail** | 新增拦截 |
| P4 | `evidence` → `https://…` | pass_with_warnings | pass_with_warnings | URL 放行，符合设计 |
| P6 | 删掉 `evidence` | fail | fail | 旧检查 `missing: evidence` 已拦，**不记作新版效果** |
| P7 | `claim_status` → `ACCEPTED` | pass_with_warnings | pass_with_warnings | 大小写不敏感 |
| P8 | `evidence` → `./docs/RESULTS.md` | pass_with_warnings | pass_with_warnings | 相对路径前缀可解析 |
| P9 | `claim_status` → `revoked` | pass_with_warnings | pass_with_warnings | 合法状态不拦 |

真正证明新版生效的是 P1 / P2 / P3 / P5 四条：v0.4.14 上全过、v0.4.15 上全拦。

## 6. 边界，不写成已解决

- **存在性 ≠ 内容支持。** 文件在仓里，内容与该 claim 无关，门禁看不出来。与 `OBS-004`（自述字段只做一致性检查、不做真实性核验）同边界。
- **URL 目标只放行、不核验。** 无法在门禁里判断外链是否仍可访问，放行是明确选择，不是遗漏。
- **回归夹具仍需人工把关。** `corpus/` 已补齐被引用的文件，但不是整仓镜像。
- **真实台账零命中。** 这一版的价值是"把人工纪律转成机器拦截"，不是"抓到了新问题"。写成抓到了新问题是不诚实的。

## 7. 触发条件

`OBS-013.next_trigger`：出现 `evidence` 指向的文件确实存在、但文件内容与 claim 登记的数值不一致的实例（须给出仓 / claim id / 文件中的行号与两个数值）时，把 existence 升级为内容级交叉校验——至少要求 claim 的关键数值能在 evidence 文件里按行定位，并同跑 13 仓全量回归。在此之前只做存在性、非空与 URL 放行。

## 8. CI 验证：13 仓全绿

发布后逐仓 `workflow_dispatch` 触发 `protocols.yml`，13 仓 run 级与 job 级全部 success：

| 仓 | run | job | 结论 |
|---|---|---|---|
| `surgical-robot-audit` | 53244606830 | 164887555470 | success |
| `solid-state-audit` | 53244609556 | 164887563428 | success |
| `semi-equip-audit` | 53244612183 | 164887572811 | success |
| `seam-audit` | 53244616444 | 164887585366 | success |
| `minilidar-supply-audit` | 53244619304 | 164887593901 | success |
| `medimaging-audit` | 53244622382 | 164887604192 | success |
| `materials-ria-audit` | 53160362490 | 164619319820 | success |
| `leo-constellation-audit` | 53160357979 | 164619305614 | success |
| `hopto-audit` | 53244625226 | 164887615524 | success |
| `evtol-cost-audit` | 53244627986 | 164887627736 | success |
| `eda-coverage-audit` | 53244667623 | 164887751692 | success |
| `cavegs-audit` | 53244670278 | 164887765976 | success |
| `ai-compute-audit` | 53244673081 | 164887769518 | success |

`frontier-watch` 自身 selftest：run `53160325291` @ `e3d8eb9528`，job `164619197026`，11 步全 success，含 `protocol_check.py self-test`（151 assertions）。

**这一层证据比第 3 节的 tree 核验更强。** tree 核验拿远端路径集合做字符串比对；CI 里 `--repo .` 指向真 checkout 出来的工作树，`os.path.exists` 在真实文件系统上跑。两个证据各自成立：tree 核验证明登记正确，CI 绿证明门禁在真实仓里能跑通且不误拦。

**证据强度的上限。** job 日志 403，证据只到 run / job / step 级。workflow 把 `exit 1` 转成 `exit 0` 并打 `::warning::`，所以 CI 绿只保证不是 `exit 2`；`pass` 与 `pass_with_warnings` 的区分只能看本地回归（第 5 节）。
