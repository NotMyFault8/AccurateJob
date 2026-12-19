# 例子运行报告 · 20261219T000843

<!-- 机器可读版本：report.json（同目录）。字段说明见文末。 -->

- 模型 profile：**offline** · 调用 {} · embedding tfidf
- 输入：`samples/jobs.json`（5 个职位）
- 人物：Alex Demo（虚构演示人物，不代表用户）
- 漏斗：5 → 通过过滤 3 → 达到分数线 2 → 已定制 2
- 总耗时 0.6 秒

| # | 公司 · 职位 | 地点 | 状态 | 分数 | skills / semantic / llm | 需人工 |
|---|---|---|---|---|---|---|
| 1 | Cedar Lane Health Data · Analytics Engineer | Vancouver, BC | tailored | 3 | 0.80 / 0.05 / — | — |
| 2 | Maple Freight Analytics · Data Analyst | Toronto, ON | tailored | 3 | 0.88 / 0.14 / — | — |
| 3 | Lumen Transit Labs · Junior Data Engineer | Montreal, QC | scored | 2 | 0.50 / 0.03 / — | — |
| 4 | Harbor Defense Systems · Machine Learning Engineer | Seattle, WA | filtered_out | — | — | — |
| 5 | Northwind Ledger · Senior Data Engineer | Toronto, ON | filtered_out | — | — | — |

## 1. Cedar Lane Health Data · Analytics Engineer

- 链接：https://example.com/jobs/cedar-analytics-engineer
- 状态：`tailored`
- 打分理由：没有可核实的模型清单，按技能和语义打分
- 命中技能：python, sql, airflow, snowflake；缺失：dbt
- 简历：调整顺序的经历 无；项目顺序 ['Bike rental model (course project)']；技能前列 snowflake, sql, airflow, python, pandas, scikit-learn
- 材料：`output/examples/20261219T000843/queue/2026-12-19/03_cedar-lane-health-da_analytics-engineer_471013`（package.json, report.md, resume.md）

## 2. Maple Freight Analytics · Data Analyst

- 链接：https://example.com/jobs/maple-freight-data-analyst
- 状态：`tailored`
- 打分理由：没有可核实的模型清单，按技能和语义打分
- 命中技能：python, sql, pandas, scikit-learn, xgboost, airflow, snowflake；缺失：tableau
- 简历：调整顺序的经历 ['Demo Logistics Co.']；项目顺序 ['Bike rental model (course project)']；技能前列 sql, snowflake, python, pandas, scikit-learn, xgboost
- 材料：`output/examples/20261219T000843/queue/2026-12-19/03_maple-freight-analyt_data-analyst_6799c4`（package.json, report.md, resume.md）

## 3. Lumen Transit Labs · Junior Data Engineer

- 链接：https://example.com/jobs/lumen-junior-de
- 状态：`scored`

## 4. Harbor Defense Systems · Machine Learning Engineer

- 链接：https://example.com/jobs/harbor-ml-seattle
- 状态：`filtered_out`
- 过滤原因：需要安全许可（security clearance）; 要求美国公民

## 5. Northwind Ledger · Senior Data Engineer

- 链接：https://example.com/jobs/northwind-senior-de
- 状态：`filtered_out`
- 过滤原因：标题含排除词：senior; 要求 7+ 年经验（上限 3）

---

## 给 agent 的字段说明（report.json）

- `jobs[].status`：filtered_out（过滤掉，见 filter_reasons）/ scored（低于分数线）/ tailored（已生成材料）
- `jobs[].components`：打分三项，0–1；`raw_score` 为加权综合，`score` = 1 + round(raw×4)
- `jobs[].answers[].metrics`：retention（保留原话比例）、style_similarity（与本人风格相似度）、words
- `jobs[].answers[].needs_review`：true 表示自检未通过或无模型，必须人工改
- `jobs[].resume.order`：按职位排好的 bullet（逐字来自 profile.yaml）
- 演示人物的经历是虚构的，不能用作真实申请材料。
