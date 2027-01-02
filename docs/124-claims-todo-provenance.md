# 124 候选清单不写生成版本：131 条与 167 条之间的 36 条没有痕迹

## 问题

13 个审计仓的 `protocols/claims-todo.md` 是登记流程的起点：它把仓库里带数字的表述摆出来，作者据此决定哪几条进 `claims.json`。清单开头固定写着「本文件由 `frontier-watch/tools/claim_scan.py` 生成」。

问题在于，这句话只说了工具名，没说**哪一版**、**哪一天**、**用什么参数**扫的。

扫描规则本身会变。v0.8.2 给扫描器补了量级信号，直接后果是候选集合扩大——按该版本 docstring 的记录，13 仓从 131 条变成 160 条。这意味着同一份文件、同一句「由 claim_scan.py 生成」，可能对应两套差别 20% 以上的候选集合，而清单本身不留任何可区分的痕迹。

清单不完整时，缺的不是结论，是**审阅机会**：未列出的数字无法被审阅，未登记的量化表述对外不构成结论。清单少 36 条，就等于 36 处数字从未进入作者的视线，而且没人知道它们被漏掉了。

## 普查（2027-01-02，13 仓远端 main）

先量现状。13 仓 `protocols/` 下都有 `claims-todo.md`，与 `claims.json` 并列。各仓清单自称的候选数与当前扫描器实扫结果：

| 仓 | 清单声明候选数 | 当前扫描器产出 | 差 |
| --- | --- | --- | --- |
| leo-constellation-audit | 7 | 16 | +9 |
| materials-ria-audit | 19 | 27 | +8 |
| surgical-robot-audit | 8 | 13 | +5 |
| solid-state-audit | 16 | 19 | +3 |
| minilidar-supply-audit | 9 | 13 | +4 |
| medimaging-audit | 26 | 28 | +2 |
| semi-equip-audit | 10 | 12 | +2 |
| evtol-cost-audit | 3 | 5 | +2 |
| eda-coverage-audit | 2 | 3 | +1 |
| ai-compute-audit | 22 | 22 | 0 |
| cavegs-audit | 5 | 5 | 0 |
| seam-audit | 3 | 3 | 0 |
| hopto-audit | 1 | 1 | 0 |
| **合计** | **131** | **167** | **+36** |

痕迹检查，13 份清单全文计数：

| 痕迹类型 | 命中数 |
| --- | --- |
| `vX.Y.Z` 形式的版本号 | 0 / 13 份 |
| 扫描日期或生成日期 | 0 / 13 份 |
| 扫描参数（`--max-files` / `--max-tables` / `--no-schema` 等） | 0 / 13 份 |

即：13 份清单都自称出自 `claim_scan.py`，但没有一份能证明自己出自哪一版。131 这个数字不可核对——它既可能是 v0.8.1 的结果，也可能是 v0.8.2 早期参数下的结果，无从判断。

## 36 条的构成

把清单行与当前扫描器输出逐行比对：

| 项 | 数量 |
| --- | --- |
| 新清单相对旧清单新增行 | 47 |
| 新清单相对旧清单移除行 | 11 |
| 移除行中仍出现在新清单里的（仅 kind/信号标签变化） | 11 |
| 移除行中真正消失的候选 | 0 |
| 位置级净增 | 36 |

三点需要说清：

**其一，主因是量级信号。** 新增的 47 行里，40 行（85%）带 `magnitude` 信号（27 行纯 `magnitude`、10 行 `pct,magnitude`、2 行 `money,magnitude`、1 行 `pct,magnitude,field:text`）。这与 `surgical-robot-audit` 清单里的一句自述对得上：达芬奇装机量那种「3.8 万」「>1000 万用户」表述，v0.8.1 不识别，v0.8.2 补上量级后成为候选。差额集中在 `leo-constellation-audit`（+13，其中 13 条新增里 12 条带 magnitude）与 `materials-ria-audit`（+10），正是量级表述密集的两个仓。

**其二，移除不是丢失。** 11 行移除全部仍在新清单中，只是分类变了——旧版把「1.68%–10.33%」这类区间记成 `stat_test / pct`，当前版记成 `proportion` 或带 `ci` 的形式，行文本因此不同。逐位置核对结果：消失 0 条。重生成清单不会导致任何候选从视野里消失。

**其三，新增的大多不是全新文件。** 47 条新增中 21 条（45%）落在某条 claim 的 `evidence` 已指向的文件上；行号级一致 0 条（现有 evidence 几乎都是文件级路径，不写行号）。也就是说，这些文件此前已被引用过，但同一文件内**其他**带数字的表述从未被逐条登记。

一处未归因的差额需要如实记下：v0.8.2 的 docstring 记「131 → 160」。今天用同一版扫描器重扫 13 仓得 167，比记录多 7。v0.8.3 只加版本戳、不动识别逻辑（见下），因此这 7 条不是规则差异，而应来自 v0.8.2 那次记录之后 13 仓文档自身新增的数字表述。**逐条归因未做**，此处只给结论方向，不给清单。

## 落地一：扫描器 v0.8.3 写清自己是谁

`tools/claim_scan.py` 从 v0.8.2 升到 v0.8.3，34,851 B → 36,666 B，改动 8 处：

1. 新增 `VERSION = "v0.8.3"` 常量（此前该文件没有任何版本常量，版本只存在于 docstring 的历史叙述里）；
2. 清单模板头改为三行：`本文件由 frontier-watch/tools/claim_scan.py **v0.8.3** 生成，扫描日 2027-01-02。` / `本次参数：max_files=14, max_tables=20, schema=on`；
3. `render()` 接受 `res["scanner"]` 注入的版本、日期、参数，缺省回落到 `VERSION`、当天日期、`(not recorded)`；
4. `main()` 为每个结果注入 scanner 元信息；
5. 新增 `--version`；
6. 自检 41 → 45 条断言。

参数行只记白名单（`max_files` / `max_tables` / `schema`），**不记命令行原文**。第一版实现记录的是 `" ".join(sys.argv[1:])`，实测生成的清单头出现 `--out C:\Users\...\temp\todo_new\surgical-robot-audit.md`——把本机绝对路径写进 13 仓文件，既泄漏环境也不可读，因此改为白名单语义参数。

v0.8.3 **不改识别逻辑**：41 条原有断言全过，且 13 仓逐仓候选数与 v0.8.2 完全一致（13/13，合计同为 167）。版本戳只回答「用哪一版扫的」，不回答「扫全了吗」。

## 落地二：门禁 v0.4.19 读清单的版本戳

`tools/protocol_check.py` v0.4.18 → v0.4.19，142,141 B → 146,182 B，新增 `SCANNER_VERSION = "v0.8.3"` 与 `check_todo()`，自检 173 → 178 条断言。

判据集：

| 清单情形 | 判定 |
| --- | --- |
| 文件不存在 | 静默（未启用扫描的仓不该被牵连） |
| 有文件、但抓不到 `claim_scan.py` 后的版本号 | note：无戳清单与旧规则产物无法区分 |
| 版本低于 `SCANNER_VERSION` | note：只被新规则捕获的候选不在清单上，审阅的是不完整集合 |
| 版本高于 `SCANNER_VERSION` | note：门禁不为它不认识的规则背书 |
| 版本相等 | 静默 |

**全部 note，不进 verdict。** 理由是清单与台账性质不同：清单是登记的输入，不是结论；它不是判定对象，而是判定对象的上游。且 13 仓当前 13/13 全部命中「无戳」，若判 warning，5 个原本 `pass` 的仓会一起变黄，把一条统一的、可批量修复的陈旧性问题和真正的证据问题混在一起——那会让告警失去分辨力。这条取舍写进文档，是为了下一个改这个判定的人知道它是有意为之，不是漏判。

JSON 输出新增顶层 `claims_todo`：`{file, exists, declared_version, expected_version, stale, notes}`。文本输出在 verdict 之前多一段 `claims-todo (<path>): scanner v0.8.3 (gate expects v0.8.3)`。

## 重生成与回归

13 仓清单用 v0.8.3 重生成（`--repos YIMENGLAOSHI/<repo>`，参数 `max_files=14, max_tables=20, schema=on`）：

- 候选合计 167，与 v0.8.2 时点逐仓完全一致（13/13）；
- 每份清单头部含 `v0.8.3` 与 `扫描日 2027-01-02`；
- `__SV__` / `__SD__` / `__SC__` 占位符残留 0；
- 清单正文不含本机路径。

EV5 双向实测：

| 清单 | 抓到的版本 | 判定 | note |
| --- | --- | --- | --- |
| 重生成前（13 份旧清单） | 无 | stale | 13/13 命中 |
| 重生成后（13 份新清单） | v0.8.3 | 静默 | 0/13 |

重生成是否丢东西，逐位置核对过：旧清单的 11 条移除行全部仍在新清单中，消失 0 条；`claims.json` 未做任何改动——台账写的是结论，清单写的是候选，重扫清单不改变任何一条已登记 claim 的依据。

## 13 仓 CI 实测（v0.4.19）

13 仓 `workflow_dispatch` 全部完成，`toolkit-sha.txt` 13/13 指向 `4c4179cb48`，从 `protocol-gate-result` artifact 直读：

| 仓 | verdict | n_claims | exit | doc_lint | claims_todo | lag |
| --- | --- | --- | --- | --- | --- | --- |
| surgical-robot-audit | `pass` | 2 | 0 | 0 | v0.8.3，静默 | true |
| solid-state-audit | `pass_with_warnings` | 11 | 1 | 1 | v0.8.3，静默 | true |
| semi-equip-audit | `pass_with_warnings` | 1 | 1 | 0 | v0.8.3，静默 | true |
| seam-audit | `pass` | 3 | 0 | 0 | v0.8.3，静默 | true |
| minilidar-supply-audit | `pass` | 4 | 0 | 0 | v0.8.3，静默 | true |
| medimaging-audit | `pass_with_warnings` | 9 | 1 | 0 | v0.8.3，静默 | true |
| materials-ria-audit | `pass_with_warnings` | 6 | 1 | 0 | v0.8.3，静默 | true |
| leo-constellation-audit | `pass_with_warnings` | 4 | 1 | 0 | v0.8.3，静默 | true |
| hopto-audit | `pass_with_warnings` | 0 | 1 | 0 | v0.8.3，静默 | true |
| evtol-cost-audit | `pass` | 3 | 0 | 0 | v0.8.3，静默 | true |
| eda-coverage-audit | `pass` | 2 | 0 | 0 | v0.8.3，静默 | true |
| cavegs-audit | `pass_with_warnings` | 5 | 1 | 0 | v0.8.3，静默 | true |
| ai-compute-audit | `pass_with_warnings` | 9 | 1 | 0 | v0.8.3，静默 | true |

合计 59 claim、`pass` 5 / `pass_with_warnings` 8 / `fail` 0，`doc_lint` 1（仍为 `solid-state-audit/PROTOCOLS.md:50`），逐仓 verdict 与 v0.4.18 一致 13/13。`claims_todo` 13/13 抓到 v0.8.3、`stale` 全为 false、note 全为 0；新产出 blocker 0，warning 仍只有 `hopto-audit` 那条 EV3 既有的空台账提示。

这是 EV5 该有的结果：它只在清单过期时出声，清单重生成之后一句不说。也说明这条检查当前对 verdict 的贡献是 0——它的价值在下一次扫描规则变更之后，而不是今天。

## 边界

- 清单的版本戳证明「用哪一版扫的」，不证明「扫全了」。扫描器仍有识别不到的表述形态，戳只能保证下一次规则变化时，读者能看出清单是否过期。
- `SCANNER_VERSION` 是门禁里的字面量，与 `tools/claim_scan.py` 的 `VERSION` 靠人工同步。两者不同步时门禁会误报——这是有意的：门禁不应在运行时去执行扫描器以获取版本，那会把只读检查变成有副作用的调用。
- 36 条的差额是候选，不是缺陷。其中 45% 落在已被引用过的文件上，说明这些文件的可审阅面此前是不完整的；但「已登记 claim 是否正确」不在本条范围内。
- 13 仓清单由自动扫描生成，重生成是幂等的、可回溯的（每次头部带版本与日期）。清单不含人工内容：13 份清单表格外的正文逐行比对后共 66 种行，其中 29 种在 13 份中完全一致（模板固定文字），其余 37 种均为扫描器填充的两个数字（「本次扫描 N 个 Markdown 文件、M 个台账文件，共命中 K 条」与「K 条候选，均未登记」）——没有任何一段是人工写在清单里的。