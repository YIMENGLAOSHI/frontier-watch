# DATA-003 隐私字段落地与索引对账

**日期**：2026-12-28　**涉及**：`garden-contamination`、`frontier-watch/protocols/protocols.json`
**结论**：`dp_epsilon` 与 `sample_level_privacy` 不是重复字段，是缺失判定；确实存在且已修复的真实漏洞是「隐私验证可以填 `unknown` 通过」。

## 1 先核对既有检查，再决定加不加字段

`protocols.json` 的 DATA-003 landing 原写：

```json
"deferred": ["dp_epsilon", "sample_level_privacy"],
"deferred_reason": "需先核对 admission_check.py 既有 22 项检查，避免重复字段；见 docs/93"
```

核对 `garden-contamination/tools/admission_check.py` 实测结果与索引记录不一致：

| 项 | 索引/摘要记录 | 实测 |
|---|---|---|
| 必填字段数 | 22 项检查 | `REQUIRED` 实为 **25 个字段** |
| 隐私相关字段 | — | `validation_privacy`、`validation_privacy_attack_strength` 已存在 |
| `validation_privacy` 判定方式 | — | 仅 `is_blank()` 非空判定，无内容校验 |
| DP 参数 | — | 全文件无 `epsilon` / `dp` 相关字段或常量 |

字段分布：`purpose_gap`+`gap_type` 2；`manifest_*` 5；`validation_*` 6；`ratio_*` 4；`ablation_*` 3；`owner_*` 5。合计 25。

因此"22 项"是旧口径错误，以实测 25 为准。

## 2 两个 deferred 字段都不是重复

### 2.1 `sample_level_privacy` 不是 `validation_privacy` 的重复

`validation_privacy` 是自由文本，同时承载两种强度完全不同的承诺：

- 样本级：单条真实记录不可被反推
- 分布级：只保证整体分布相似，不保证单条不可反推

这两者不能互换。用一个文本字段同时表达，结果是填"做了隐私验证"就能通过，无人知道承诺的是哪一级。`sample_level_privacy` 是把混在一处的两级承诺拆开成枚举，不是新增同义字段。

### 2.2 `dp_epsilon` 不是既有字段的重复

既有 25 个字段里没有任何隐私预算参数。声称差分隐私而不给 epsilon，等于做了一个不可检验的声明。这才是真正的缺失。

## 3 真实漏洞：隐私验证可以填 `unknown` 通过

`validation_privacy` 只判非空，`PLACEHOLDER` 集合也不含 `unknown`，于是：

```
validation_privacy: unknown     → 非空 → 通过（v0.4.x）
validation_privacy: 无           → 非空 → 通过（v0.4.x）
```

「没验证」被当成「验证过了」。这与仓库既有纪律（空声明必须写理由，区分"查过了没有结果"与"没查"）直接冲突。

## 4 实现（admission_check.py v0.5.0）

新增 `eval_privacy(kv)`，四条判定：

| 判定 | 严重级 | 说明 |
|---|---|---|
| `validation_privacy` ∈ {`unknown`,`none`,`无`,`未验证`,`未测`,…} | blocker | 否定/未知表述不是验证结果 |
| `sample_level_privacy` 缺失或不在 `{sample_level,distribution_level,not_claimed}` | blocker | 级别必须显式声明 |
| `sample_level_privacy=sample_level` 且攻击强度不含数字+指标词 | blocker | 样本级承诺必须有量化攻击结论 |
| 声称 DP（文本命中 `差分隐私`/`differential privacy`/`DP`/`epsilon`/`ε`/`隐私预算`）但 `dp_epsilon` 缺失/非数值/≤0 | blocker | 声明必须可检验 |
| `dp_epsilon` > 8 | warning | 保证偏弱 |
| 未声称 DP 却填 `dp_epsilon` | warning | 口径混乱，不阻断 |

附带修两处一致性问题：

- `PLACEHOLDER` 补 `待填`/`待定`/`未知`/`暂无`/`空`，原先只认英文占位符，中文占位符能通过。
- `admission` 字段与机器判定不一致时给 warning 并以机器判定为准（原先填表人的 `admission` 被静默忽略）。

向后兼容：`--no-privacy-v2` 回退隐私四项判定，其余不变。对隐私**有意不向后兼容**，理由同 FA-001 v2 的 `coverage` 升必填——旧表不补应判 rejected，而不是放宽新规则去迁就它。

## 5 自检

`python tools/admission_check.py --self-test` → **45 条断言，0 failed**，零网络依赖。

自检首次运行后追加的一组回归断言来自真实误判：DP 关键词用 `eps\b` 匹配时，`steps=100` 被判定为差分隐私声明，进而要求 `dp_epsilon`。改为 `\beps\b` 后修复，并把 `steps=100`、`next step.` 两个反例固化为断言。

这类误判方向是"多要字段"，比"少要字段"安全，但仍属错误判定，必须修。

## 6 顺带对账出的第二处漂移：SIM-002

`protocols.json` 的 SIM-002 landing 仍写：

```json
"known_gap": "缺候选模型类比较（边际似然），当前只做方差分解+CUSUM",
"deferred": ["decision_threshold"]
```

但该实现已于 2026-12-26 落地 `garden-simulator`：`engine/model_class_compare.py`（Laplace 边际似然 + `decision_threshold` 默认 1.0）、`protocols/residual_attribution.md`、`engine/sim_selftest.py` 中的 `sim002_` 段落。索引与实际实现脱节，本轮一并修正。

## 7 口径纠正

`protocols.json` 顶层 `version` 实测为 **v0.5.0**（`updated` 2026-12-26），而顶层 `ci.version` 为 v0.4.2——后者是 `protocol_check.py` toolkit 版本。此前把两者混记为"protocols.json v0.4.2"是错的，本轮起分开表述：

- 协议索引版本：`protocols.json` 的 `version` 字段
- 门禁工具版本：`ci.version` 与 `tools/protocol_check.py` 的 `VERSION`

## 8 未解决

- 隐私定量指标仍不唯一（成员推断 AUC / 最近真实样本距离 / 攻击成功率不可互换），本协议只强制"给量化指标"，不指定唯一指标。
- 五类验证的样本量阈值未定：无真实已填准入表可标定，不虚构数值。
- `dp_epsilon` 与 `validation_privacy` 的联动靠关键词匹配，存在新表述漏识别的可能。漏识别方向的代价是少要一个字段，已在协议 §8 记录。

## 9 CI 接入

`garden-contamination/.github/workflows/ci.yml` 原本只有 `contamination selftest`（`tools/selftest.py`）、`compileall`、结构与 ledger 校验，**没有任何步骤跑 `admission_check.py`**。协议落点工具本身不受 CI 约束，等于判定逻辑出错只能靠人读代码发现——这正是 `frontier-watch` 三个工具此前的处境。

已加入一步：

```yaml
      - name: admission checker selftest (DATA-003)
        run: python tools/admission_check.py --self-test
```

实测：提交 `5c36819` 的 `ci #50` **completed successfully**（21s）。该 workflow 无 `continue-on-error`，job 成功即该 step 未失败。自检离线、不读 token、不依赖网络。

## 10 本轮推送清单

| 仓库 | 文件 | 结果 |
|---|---|---|
| `garden-contamination` | `tools/admission_check.py` | v0.5.0，已回读校验一致 |
| `garden-contamination` | `templates/合成数据准入表.md` | 已回读校验一致 |
| `garden-contamination` | `protocols/synthetic_admission.md` | 已回读校验一致 |
| `garden-contamination` | `.github/workflows/ci.yml` | 已接入自检，CI #50 通过 |
| `frontier-watch` | `protocols/protocols.json` | v0.5.1，已回读校验一致 |
| `frontier-watch` | `docs/99-data003-privacy-fields.md` | 已回读校验一致 |
| `frontier-watch` | `CHANGELOG.md` | 已回读校验一致 |

回读方法：`raw.githubusercontent.com` 取回原文与本地逐字节比对 sha256。`protocols.json` 首次比对出现 391 字节差，定位为 CRLF/LF 差异（391 行），内容逐行 `diff` 为 0，语义一致。

推送过程中一次 `409`（sha 快照过期，同仓连续提交导致），重取 sha 后成功；`api.github.com` 多次超时，`raw.githubusercontent.com` 稳定，故读取走 raw、写入走 API 分通道。
