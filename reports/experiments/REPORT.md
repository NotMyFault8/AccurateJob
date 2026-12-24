# Experiment · 20261224T094822745705

**No model took part.** These numbers only show the baseline: rule scores and the applicant's own text, unchanged. They say nothing about how well a model writes.

6 jobs, 4 passed filters.

Filtered out: 
- Northwind Ledger · Senior Data Engineer: Title has an excluded word: senior; Requires 7+ years (limit 3)
- Harbor Defense Systems · Machine Learning Engineer: Needs security clearance; Requires US citizenship

## Model profile

| profile | Available | Models | Scoring time | Rank agreement with offline | Score |
|---|---|---|---|---|---|
| offline | Yes | embeddings tfidf | 1.2s | — | Maple Freight =4, Cedar Lane Hea=4, Lumen Transit =3, Kingfisher Bik=4 |

## Scores per job

| Job | Mode | Skills | Semantic | Model | Met / partly / not met | Years short | Weighted | Final |
|---|---|---:|---:|---:|---|---:|---:|---:|
| Maple Freight Analytics · Data Analyst | **offline** | 0.900 | 0.259 | — | — | 0 | 0.725 | 4 |
| Cedar Lane Health Data · Analytics Engineer | **offline** | 0.800 | 0.085 | — | — | 0 | 0.627 | 4 |
| Lumen Transit Labs · Junior Data Engineer | **offline** | 0.642 | 0.049 | — | — | 0 | 0.546 | 3 |
| Kingfisher Bikeshare · Data Analyst, Demand Forecasting | **offline** | 0.926 | 0.359 | — | — | 0 | 0.767 | 4 |

Component and weighted scores are 0–1; final scores are 1–5. Required items and missing years can cap the final score. A dash means no data. Each requirement and its evidence is in results.json.

## Writing: profile × min_retention

| profile | min_retention | Answers | Written by a model | Checks passed | With an unsourced claim | Needs review | Avg retention | Style similarity | Avg attempts | Avg words | Time |
|---|---|---|---|---|---|---|---|---|---|---|---|
| offline | any | 16 | 0 | 0% | 0% | 100% | 1.000 | 0.875 | 1.000 | 109.188 | 0.4s |

**What the checks found · offline · any** (answers with this problem)

- LLM fact check unavailable; please confirm by hand: 16
- No job-specific detail beyond the base answer; please check by hand: 8

## How to read this

- Checks passed counts what the automatic checks found. Needs review also counts drafts a person must read anyway: your unchanged text, and every answer extended with a style profile.
- min_retention only matters where a model rewrites your text. With "any" no model wrote, so the limit had nothing to act on. With a style profile, answers keep all your sentences and gain new ones, so only letters can differ.
- offline uses the base text as is, as the baseline. Different modes may send different numbers of jobs to the writing stage.
- min_retention is the minimum retention required. When comparing actual retention and pass rates, also look at the number of answers and the manual review.
- Homogeneity is the highest similarity between answers to the same question type at different companies. With few samples it says little about writing quality.
- Drafts are kept in drafts/ in the original run folder. The published summaries are results.json and results.csv.
