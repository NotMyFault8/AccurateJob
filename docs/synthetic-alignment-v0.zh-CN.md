# 合成对齐样本 v0

AJ-302 的虚构岗位要求与候选人证据对齐样本。文件里的项目和候选人证据都是编造的，不是真实简历，也不是真实招聘启事。

## 文件

- 生成脚本：`scripts/generate_synthetic_alignment_v0.py`
- 产出：`data/synthetic-alignment-v0.jsonl`（恰好 20 行）

脚本按固定枚举生成：要求句式库 × 技能词表 × 证据句式库 × 每份样本一条构造规则。不使用随机数。再跑一次，输出字节不变。校验失败时进程以状态码 1 退出。

## 记录

每一行是一个 JSON 对象：

| 字段 | 含义 |
|---|---|
| `id` | `syn-v0-01` … `syn-v0-20` |
| `category` | 下面八类之一 |
| `source_template_id` | 要求模板编号，例如 `REQ-EQ-01` |
| `requirements` | `[{id: R1, text}]` |
| `evidence` | `[{id: E1, text}, …]` |
| `triples` | `[{requirement_id, evidence_id, tier, depth}]` |
| `rationale` | 一句话，写明构造规则、档位和深度 |

`tier` 只取 `0`、`0.5`、`1`。`depth` 只取 `1`、`2`、`3`。每条三元组引用的 `R*` / `E*` 都存在，每条要求编号和证据编号也至少被引用一次。

## 模板库

- 要求模板：`REQ-EQ-*`、`REQ-REL-*`、`REQ-NEG-*`、`REQ-OR-*`、`REQ-DEP-*`、`REQ-LIST-*`、`REQ-YRS-*`、`REQ-BI-*`。每个模板用一次。
- 证据模板：`EV-PROJECT`、`EV-ALIAS`、`EV-RELATED`、`EV-DENY`、`EV-UNRELATED`、`EV-OR-ONE`、`EV-DEPTH`、`EV-LIST`、`EV-LIST-RELATED`、`EV-YEARS`、`EV-BI`。
- 技能词表：英文规范名、登记中文译名、一个别名、一个相关说法、一个无关说法。

## 构造规则

每份样本只套用一条规则。除技能清单样本外，深度就是该条证据里唯一的 `Depth marker`。技能清单没有项目，深度固定为 1。

| 规则 | 类别 | 档位 |
|---|---|---|
| `EQ` | 等价 | 项目叙述里使用规范名或登记别名 → 1 |
| `REL` | 相关 | 使用相关说法，且不是规范名或别名 → 0.5 |
| `NEG` | 否定 | 明确否定，或落在无关词表 → 0 |
| `OR` | OR | 要求写成 A 或 B，证据只等价满足其中一项 → 1 |
| `DEPTH` | 深度区分 | 技能等价，档位 1；深度 1=用过/入门，2=调参或验证/熟练，3=上生产/专家 |
| `LIST` | 技能表降档 | 只有清单、没有项目时降一档：等价 1→0.5，相关 0.5→0；深度 1 |
| `YEARS` | 年限 | 技能等价后比较年限：证据年限 ≥ 要求年限 → 1；0 < 证据年限 < 要求年限 → 0.5；证据年限为 0 → 0 |
| `BI` | 中英混合 | 登记中英译对 → 1；跨语言相关说法 → 0.5 |

按上表类别顺序，份数是 3、2、3、2、3、2、3、2（每类 2 或 3 份，合计 20）。

## 重跑

在仓库根目录执行：

```bash
.venv/bin/python scripts/generate_synthetic_alignment_v0.py
```
