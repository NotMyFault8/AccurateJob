# Experiment · 20261224T105011765531

**Small sample.** Only 2 jobs per group went to the writing stage (--limit 2), with the small qwen3:4b-instruct on a 4-core CPU, not the recommended qwen3:8b. Too few to compare retention limits or judge quality in general. Other work ran on the same computer, so the times are not a benchmark.

6 jobs, 4 passed filters.

Filtered out: 
- Northwind Ledger · Senior Data Engineer: Title has an excluded word: senior; Requires 7+ years (limit 3)
- Harbor Defense Systems · Machine Learning Engineer: Needs security clearance; Requires US citizenship

## Model profile

| profile | Available | Models | Scoring time | Rank agreement with baseline | Score |
|---|---|---|---|---|---|
| baseline | Yes | embeddings tfidf | 0.7s | — | Maple Freight =4, Cedar Lane Hea=4, Lumen Transit =3, Kingfisher Bik=4 |
| local | Yes | local qwen3:4b-instruct, embeddings nomic-embed-text | 1186.9s | 1.000 | Maple Freight =4, Cedar Lane Hea=4, Lumen Transit =4, Kingfisher Bik=4 |

## Scores per job

| Job | Mode | Skills | Semantic | Model | Met / partly / not met | Years short | Weighted | Final |
|---|---|---:|---:|---:|---|---:|---:|---:|
| Maple Freight Analytics · Data Analyst | **baseline** | 0.900 | 0.259 | — | — | 0 | 0.725 | 4 |
| Cedar Lane Health Data · Analytics Engineer | **baseline** | 0.800 | 0.085 | — | — | 0 | 0.627 | 4 |
| Lumen Transit Labs · Junior Data Engineer | **baseline** | 0.642 | 0.049 | — | — | 0 | 0.546 | 3 |
| Kingfisher Bikeshare · Data Analyst, Demand Forecasting | **baseline** | 0.926 | 0.359 | — | — | 0 | 0.767 | 4 |
| Maple Freight Analytics · Data Analyst | **local** | 0.900 | 0.543 | 1.000 | 6 / 0 / 0 | 0 | 0.851 | 4 |
| Cedar Lane Health Data · Analytics Engineer | **local** | 0.800 | 0.576 | 0.854 | 3 / 2 / 1 | 0 | 0.766 | 4 |
| Lumen Transit Labs · Junior Data Engineer | **local** | 0.650 | 0.527 | 0.854 | 2 / 1 / 0 | 0 | 0.701 | 4 |
| Kingfisher Bikeshare · Data Analyst, Demand Forecasting | **local** | 0.926 | 0.598 | 1.000 | 6 / 0 / 0 | 0 | 0.874 | 4 |

Component and weighted scores are 0–1; final scores are 1–5. Required items and missing years can cap the final score. A dash means no data. Each requirement and its evidence is in results.json.

## Writing: profile × min_retention

| profile | min_retention | Answers | Written by a model | Checks passed | With an unsourced claim | Needs review | Avg retention | Style similarity | Avg attempts | Avg words | Time |
|---|---|---|---|---|---|---|---|---|---|---|---|
| baseline | any | 8 | 0 | 0% | 0% | 100% | 1.000 | 0.875 | 1.000 | 109.125 | 0.1s |
| local | 0.60 | 8 | 8 | 50% | 50% | 50% | 0.955 | 0.880 | 1.500 | 143.375 | 1050.6s |
| local | 0.70 | 8 | 8 | 50% | 50% | 50% | 0.954 | 0.888 | 1.625 | 138.625 | 740.6s |
| local | 0.80 | 8 | 8 | 50% | 50% | 50% | 0.953 | 0.885 | 1.625 | 151.250 | 799.7s |

**What the checks found · baseline · any** (answers with this problem)

- LLM fact check unavailable; please confirm by hand: 8
- No job-specific detail beyond the base answer; please check by hand: 4

**What the checks found · local · 0.60** (answers with this problem)

- LLM judged unsupported: 4
- Length: 3
- Skill without a source: 2
- Cover letter should be: 2

**What the checks found · local · 0.70** (answers with this problem)

- LLM judged unsupported: 4
- Length: 2
- Cover letter should be: 2
- Skill without a source: 1

**What the checks found · local · 0.80** (answers with this problem)

- LLM judged unsupported: 4
- Length: 3
- Cover letter should be: 2
- Skill without a source: 1

## How to read this

- Checks passed counts what the automatic checks found. Needs review also counts drafts a person must read anyway: your unchanged text, and every answer extended with a style profile.
- min_retention only matters where a model rewrites your text. With "any" no model wrote, so the limit had nothing to act on. With a style profile, answers keep all your sentences and gain new ones, so only letters can differ.
- baseline is not a model profile: it uses the base text as is, to compare with. Different modes may send different numbers of jobs to the writing stage.
- min_retention is the minimum retention required. When comparing actual retention and pass rates, also look at the number of answers and the manual review.
- Homogeneity is the highest similarity between answers to the same question type at different companies. With few samples it says little about writing quality.
- Drafts are kept in drafts/ in the original run folder. The published summaries are results.json and results.csv.
