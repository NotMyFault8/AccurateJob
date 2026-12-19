# 对比实验 · 20261219T000843923716

职位 5 条，通过过滤 3 条。

被过滤：
- Northwind Ledger · Senior Data Engineer：标题含排除词：senior; 要求 7+ 年经验（上限 3）
- Harbor Defense Systems · Machine Learning Engineer：需要安全许可（security clearance）; 要求美国公民

## 模型 profile

| profile | 可用 | 打分耗时 | 与 offline 排序一致性 | 分数 |
|---|---|---|---|---|
| offline | 是 | 0.4s | — | Maple Freight =3, Cedar Lane Hea=3, Lumen Transit =2 |

## 逐岗打分

| 职位 | 模式 | 技能 | 语义 | 模型 | 满足 / 部分 / 未满足 | 年限缺口 | 加权分 | 最终分 |
|---|---|---:|---:|---:|---|---:|---:|---:|
| Maple Freight Analytics · Data Analyst | **offline** | 0.875 | 0.141 | — | — | 0 | 0.569 | 3 |
| Cedar Lane Health Data · Analytics Engineer | **offline** | 0.800 | 0.047 | — | — | 0 | 0.486 | 3 |
| Lumen Transit Labs · Junior Data Engineer | **offline** | 0.500 | 0.027 | — | — | 0 | 0.303 | 2 |

分项与加权分为 0–1，最终分为 1–5。必要条件和年限缺口可能限制最终分。破折号表示没有可用数据。逐条要求与证据见 results.json。

## 写作：profile × min_retention

| profile | min_retention | 回答数 | 自检通过 | 需人工 | 平均保留率 | 风格相似度 | 平均尝试 | 平均字数 | 耗时 |
|---|---|---|---|---|---|---|---|---|---|
| offline | 0.60 | 8 | 0% | 100% | 1.000 | 0.879 | 1.000 | 121.250 | 0.0s |
| offline | 0.70 | 8 | 0% | 100% | 1.000 | 0.879 | 1.000 | 121.250 | 0.0s |
| offline | 0.80 | 8 | 0% | 100% | 1.000 | 0.879 | 1.000 | 121.250 | 0.0s |

## 怎么读

- offline 直接使用底稿，作为对照。不同模式可能有不同数量的职位进入写作环节。
- min_retention 是最低保留率要求。比较实际保留率和自检通过率时，也要看回答数与人工复核结果。
- 同质化指同类题在不同公司之间的最大相似度。样本少时不能据此判断写作质量。
- 原始运行目录的 drafts/ 保存草稿。发布的汇总文件为 results.json 和 results.csv。
