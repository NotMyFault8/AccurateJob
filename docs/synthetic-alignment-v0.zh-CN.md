# 合成对齐样本 v0

AJ-302 / AJ-307 的虚构岗位要求与候选人证据对齐样本。所有要求、简历 bullet 与涉及的系统均属虚构，不含真实简历、真实公司或真实招聘启事。虚构声明仅保留在文档中，JSONL 样本本身不写“虚构 / fictional”等元标签。

## 文件

- 生成脚本：`scripts/generate_synthetic_alignment_v0.py`
- 产出：`data/synthetic-alignment-v0.jsonl`（恰好 20 行）

脚本按固定枚举生成，不使用随机数：真实感 JD 要求模板 × 精简技能词表 × 多样化简历 bullet 证据 × 每份样本一条构造规则。连续运行两次产出完全相同的字节；任一结构、平衡性、防泄漏或隐私校验失败时，进程以状态码 `1` 退出。

## 记录结构

每一行是一个 JSON 对象：

| 字段 | 含义 |
|---|---|
| `id` | `syn-v0-01` … `syn-v0-20` |
| `category` | 下面八类之一 |
| `source_template_id` | 要求模板编号，例如 `REQ-EQ-01` |
| `requirements` | `[{id: R1, text}]` |
| `evidence` | `[{id: E1, text}, …]` |
| `triples` | `[{requirement_id, evidence_id, tier, depth}]` |
| `rationale` | 一句话，写明命中规则、档位、行为依据与深度 |

- `tier` 只取 `0`、`0.5`、`1`。
- `depth` 取 `1`、`2`、`3` 或 `null`。所有 `tier: 0` 与纯技能清单（`LIST`）三元组固定为 `depth: null`；其余三元组取 `1`、`2` 或 `3`。
- 每条三元组引用的 `R*` / `E*` 都存在，且每条要求编号和证据编号至少被引用一次。

## 深度行为定义

证据文本用具体工作行为体现深度，不写显式标记：

- `1`：课堂练习、跟教程、本地沙盒小练习或自用小脚本。
- `2`：独立负责模块并做验证（基准压测、账本快照校验、Lighthouse/集成测试、KPI 对账或指标验证等）。仅周期运行（如夜间批处理）或日常看板维护算 `depth 2`。
- `3`：必须有明确的上线运行、支撑线上流量、值班、SLA/SLO 保障或主导故障/切主演练。
- `null`：档位为 `0`（未接触 / 由其他团队承担 / 无该技能年限证据）或纯技能清单（`LIST`，无项目上下文）。

## 防泄漏与真实性校验

`scripts/generate_synthetic_alignment_v0.py` 会禁止要求或证据文本中出现以下元标签与泄漏短语：`Depth marker`、`depth cue`、`registered alias`、`related to but not the same as`、`unrelated to`、`related entry for`、`The depth cue belongs to`、`fictional`、`虚构`、`not a bare skills list`、`rather than only on a skills inventory`、`posting term:`、`English label:`、`Show the level of` / `Describe the depth of` / `evidence at the level`、`0 years`、`process supervision scripts`。同时拦截邮箱、URL、电话号码、4 位公历年份，以及在 React 样本中出现 `parameter tuning`。

- `LIST` 要求写成普通 JD 技能要求；证据为纯技能清单行（`Skills: ...` / `Technical Skills: ...`）。
- `BI` 要求只保留中文（不含英文字母）；证据采用中英混合表达。
- 相关对选用争议小的同任务异工具：`Tableau` ↔ `Power BI`、`Looker` ↔ `Power BI`、`Apache Spark` ↔ `Hadoop MapReduce` / `pandas`、`PostgreSQL` ↔ `MySQL`、`Kubernetes` ↔ `Docker Compose`。

## 构造规则

每份样本只套用一条规则：

| 规则 | 类别 | 份数 | 档位判定 |
|---|---|---:|---|
| `EQ` | 等价 | 3 | 项目证据命中规范名或登记别名（`K8s`、`Postgres`）→ `1` |
| `REL` | 相关 | 2 | 项目证据命中同任务不同工具 → `0.5` |
| `NEG` | 否定 | 3 | 未接触该技能或由其他团队承担 → `0`（`depth: null`） |
| `OR` | OR | 2 | 命中其中一项规范名 → `1`；仅命中同任务相关工具 → `0.5` |
| `DEPTH` | 深度区分 | 3 | 同一要求配两条不同深度证据（`1`/`2`/`3`）；规范名 → `1`，相关工具 → `0.5` |
| `LIST` | 技能表降档 | 2 | 纯技能清单无项目证据降一档：`1 → 0.5`，`0.5 → 0`；`depth: null` |
| `YEARS` | 年限 | 3 | 档位只看技能：命中技能 → `1`（年限差距由本地规则单独计算、不进档位）；完全无该技能证据 → `0`（`depth: null`） |
| `BI` | 中英混合 | 2 | 纯中文要求 + 中英混合证据：登记译对 → `1`；跨语言同任务相关工具 → `0.5` |

20 份样本共 23 条三元组：`tier=0` 计 5 条、`tier=0.5` 计 7 条、`tier=1` 计 11 条（脚本校验强制 `tier=1` ≤ 11）；`depth=null` 计 6 条、`depth=1` 计 4 条、`depth=2` 计 7 条、`depth=3` 计 6 条。

## 重跑

在仓库根目录执行：

```bash
.venv/bin/python scripts/generate_synthetic_alignment_v0.py
```
