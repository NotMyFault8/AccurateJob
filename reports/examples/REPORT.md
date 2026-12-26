# Example run report · 20261224T110347

<!-- Machine-readable version: report.json (same folder). Field notes are at the end. -->

- Model profile: **baseline** · Calls {} · embedding tfidf
- Input: `samples/jobs.json` (6 jobs)
- Persona: Alex Demo (fictional demo persona, not the user)
- Funnel: 6 → passed filters 4 → above cutoff 4 → tailored 4
- Total time 1.3 s

| # | Company · Job | Location | Status | Score | skills / semantic / llm | Needs review |
|---|---|---|---|---|---|---|
| 1 | Cedar Lane Health Data · Analytics Engineer | Vancouver, BC | tailored | 4 | 0.80 / 0.09 / — | 4 |
| 2 | Kingfisher Bikeshare · Data Analyst, Demand Forecasting | Toronto, ON | tailored | 4 | 0.93 / 0.36 / — | 4 |
| 3 | Maple Freight Analytics · Data Analyst | Toronto, ON | tailored | 4 | 0.90 / 0.26 / — | 4 |
| 4 | Lumen Transit Labs · Junior Data Engineer | Montreal, QC | tailored | 3 | 0.64 / 0.05 / — | — |
| 5 | Harbor Defense Systems · Machine Learning Engineer | Seattle, WA | filtered_out | — | — | — |
| 6 | Northwind Ledger · Senior Data Engineer | Toronto, ON | filtered_out | — | — | — |

## 1. Cedar Lane Health Data · Analytics Engineer

- Link: https://example.com/jobs/cedar-analytics-engineer
- Status: `tailored`
- Scoring reasons: No verifiable model checklist; scored on skills, semantics and job title
- Matched skills: python, sql, airflow, snowflake; Missing: dbt
- Resume: reordered roles None; Project order ['Bike rental model (course project)']; Top skills snowflake, sql, airflow, python, pandas, scikit-learn
- Materials: `output/examples/20261224T110347/queue/2026-12-24/04_cedar-lane-health-da_analytics-engineer_471013` (answers.md, cover_letter.md, package.json, report.md, resume.md)

### Why are you interested in this role at Cedar Lane Health Data?  ⚠️ Needs review
Retention 100% · Style similarity 0.87 · 101 words · Model none · Attempts 1 · Based on `why_role_analyst`
- Issue: LLM fact check unavailable; please confirm by hand
- Issue: No job-specific detail beyond the base answer; please check by hand

> Honestly, the part of data work I like most is the moment a model is wrong and I have to figure out why. In my internship I spent more time asking "is this number real?" than building anything fancy, and I liked that. This role looks like it has a lot of that. I'd get to work on messy operational data, and I'd get to explain what I find to people who actually use it. That's the job I want right now. I'm not chasing the biggest model, I want to get good at the boring parts that make models trustworthy.

### Tell us about a project you are proud of.  ⚠️ Needs review
Retention 100% · Style similarity 0.92 · 113 words · Model none · Attempts 1 · Based on `proud_project`
- Issue: LLM fact check unavailable; please confirm by hand

> The project I'm proudest of is a bike rental model I built on about 2 million rows. It's not proud in the "it worked first try" way. My first version looked great and then fell apart on newer months, because I had split the data randomly and the model was basically peeking at the future. I switched to a time-ordered split, rebuilt the features, and compared one global XGBoost model with smaller local ones. The final RMSE was about 14.6 on months it had never seen. The number matters less to me than the habit I got out of it: I don't trust a validation score until I know how it was made.

### Describe a time you solved a difficult technical problem.  ⚠️ Needs review
Retention 100% · Style similarity 0.85 · 98 words · Model none · Attempts 1 · Based on `hard_problem`
- Issue: LLM fact check unavailable; please confirm by hand

> The hardest problem I've solved was a model that was lying to me. My bike rental model had a great score, but it got worse every month after deployment in my tests. I went back through the pipeline step by step and found the problem was the split, not the model: random splitting let future trips leak into training. I rebuilt everything around a time-ordered split and the score dropped, which was annoying, but it was finally honest. After that I could actually improve it, and I ended up at an RMSE of about 14.6 on unseen months.

### Cover letter  ⚠️ Needs review
Retention 100% · Style similarity 0.86 · 125 words · Model none · Attempts 1 · Based on `cover_letter_base`
- Issue: LLM fact check unavailable; please confirm by hand
- Issue: No job-specific detail beyond the base answer; please check by hand

> Hi,
> 
> I'm applying for the Analytics Engineer role at Cedar Lane Health Data because I want to work on data that real people depend on.
> 
> Last summer I interned at Demo Logistics, where I wrote weekly SQL reports on shipment delays and cleaned up messy GPS data in pandas. On my own I built a bike rental model on about 2 million rows. The most useful thing I learned there was that a random split can make a model look much better than it is. I switched to a time-ordered split and got an honest RMSE of about 14.6.
> 
> I'm still early in my career, so I want a team where I can learn fast and own a real problem.
> 
> Thanks for reading,
> Alex Demo

## 2. Kingfisher Bikeshare · Data Analyst, Demand Forecasting

- Link: https://example.com/jobs/kingfisher-data-analyst
- Status: `tailored`
- Scoring reasons: No verifiable model checklist; scored on skills, semantics and job title
- Matched skills: python, sql, pandas, scikit-learn, xgboost, airflow, docker, machine learning; Missing: —
- Resume: reordered roles ['Demo Logistics Co.']; Project order ['Bike rental model (course project)']; Top skills pandas, sql, xgboost, python, machine learning, scikit-learn
- Materials: `output/examples/20261224T110347/queue/2026-12-24/04_kingfisher-bikeshare_data-analyst-demand-forec_810db2` (answers.md, cover_letter.md, package.json, report.md, resume.md)

### Why are you interested in this role at Kingfisher Bikeshare?  ⚠️ Needs review
Retention 100% · Style similarity 0.87 · 101 words · Model none · Attempts 1 · Based on `why_role_analyst`
- Issue: LLM fact check unavailable; please confirm by hand
- Issue: No job-specific detail beyond the base answer; please check by hand

> Honestly, the part of data work I like most is the moment a model is wrong and I have to figure out why. In my internship I spent more time asking "is this number real?" than building anything fancy, and I liked that. This role looks like it has a lot of that. I'd get to work on messy operational data, and I'd get to explain what I find to people who actually use it. That's the job I want right now. I'm not chasing the biggest model, I want to get good at the boring parts that make models trustworthy.

### Tell us about a project you are proud of.  ⚠️ Needs review
Retention 100% · Style similarity 0.92 · 113 words · Model none · Attempts 1 · Based on `proud_project`
- Issue: LLM fact check unavailable; please confirm by hand

> The project I'm proudest of is a bike rental model I built on about 2 million rows. It's not proud in the "it worked first try" way. My first version looked great and then fell apart on newer months, because I had split the data randomly and the model was basically peeking at the future. I switched to a time-ordered split, rebuilt the features, and compared one global XGBoost model with smaller local ones. The final RMSE was about 14.6 on months it had never seen. The number matters less to me than the habit I got out of it: I don't trust a validation score until I know how it was made.

### Describe a time you solved a difficult technical problem.  ⚠️ Needs review
Retention 100% · Style similarity 0.85 · 98 words · Model none · Attempts 1 · Based on `hard_problem`
- Issue: LLM fact check unavailable; please confirm by hand

> The hardest problem I've solved was a model that was lying to me. My bike rental model had a great score, but it got worse every month after deployment in my tests. I went back through the pipeline step by step and found the problem was the split, not the model: random splitting let future trips leak into training. I rebuilt everything around a time-ordered split and the score dropped, which was annoying, but it was finally honest. After that I could actually improve it, and I ended up at an RMSE of about 14.6 on unseen months.

### Cover letter  ⚠️ Needs review
Retention 100% · Style similarity 0.86 · 125 words · Model none · Attempts 1 · Based on `cover_letter_base`
- Issue: LLM fact check unavailable; please confirm by hand
- Issue: No job-specific detail beyond the base answer; please check by hand

> Hi,
> 
> I'm applying for the Data Analyst, Demand Forecasting role at Kingfisher Bikeshare because I want to work on data that real people depend on.
> 
> Last summer I interned at Demo Logistics, where I wrote weekly SQL reports on shipment delays and cleaned up messy GPS data in pandas. On my own I built a bike rental model on about 2 million rows. The most useful thing I learned there was that a random split can make a model look much better than it is. I switched to a time-ordered split and got an honest RMSE of about 14.6.
> 
> I'm still early in my career, so I want a team where I can learn fast and own a real problem.
> 
> Thanks for reading,
> Alex Demo

## 3. Maple Freight Analytics · Data Analyst

- Link: https://example.com/jobs/maple-freight-data-analyst
- Status: `tailored`
- Scoring reasons: No verifiable model checklist; scored on skills, semantics and job title
- Matched skills: python, sql, pandas, scikit-learn, xgboost, airflow, snowflake; Missing: tableau
- Resume: reordered roles ['Demo Logistics Co.']; Project order ['Bike rental model (course project)']; Top skills sql, snowflake, python, pandas, scikit-learn, xgboost
- Materials: `output/examples/20261224T110347/queue/2026-12-24/04_maple-freight-analyt_data-analyst_6799c4` (answers.md, cover_letter.md, package.json, report.md, resume.md)

### Why are you interested in this role at Maple Freight Analytics?  ⚠️ Needs review
Retention 100% · Style similarity 0.87 · 101 words · Model none · Attempts 1 · Based on `why_role_analyst`
- Issue: LLM fact check unavailable; please confirm by hand
- Issue: No job-specific detail beyond the base answer; please check by hand

> Honestly, the part of data work I like most is the moment a model is wrong and I have to figure out why. In my internship I spent more time asking "is this number real?" than building anything fancy, and I liked that. This role looks like it has a lot of that. I'd get to work on messy operational data, and I'd get to explain what I find to people who actually use it. That's the job I want right now. I'm not chasing the biggest model, I want to get good at the boring parts that make models trustworthy.

### Tell us about a project you are proud of.  ⚠️ Needs review
Retention 100% · Style similarity 0.92 · 113 words · Model none · Attempts 1 · Based on `proud_project`
- Issue: LLM fact check unavailable; please confirm by hand

> The project I'm proudest of is a bike rental model I built on about 2 million rows. It's not proud in the "it worked first try" way. My first version looked great and then fell apart on newer months, because I had split the data randomly and the model was basically peeking at the future. I switched to a time-ordered split, rebuilt the features, and compared one global XGBoost model with smaller local ones. The final RMSE was about 14.6 on months it had never seen. The number matters less to me than the habit I got out of it: I don't trust a validation score until I know how it was made.

### Describe a time you solved a difficult technical problem.  ⚠️ Needs review
Retention 100% · Style similarity 0.85 · 98 words · Model none · Attempts 1 · Based on `hard_problem`
- Issue: LLM fact check unavailable; please confirm by hand

> The hardest problem I've solved was a model that was lying to me. My bike rental model had a great score, but it got worse every month after deployment in my tests. I went back through the pipeline step by step and found the problem was the split, not the model: random splitting let future trips leak into training. I rebuilt everything around a time-ordered split and the score dropped, which was annoying, but it was finally honest. After that I could actually improve it, and I ended up at an RMSE of about 14.6 on unseen months.

### Cover letter  ⚠️ Needs review
Retention 100% · Style similarity 0.86 · 124 words · Model none · Attempts 1 · Based on `cover_letter_base`
- Issue: LLM fact check unavailable; please confirm by hand
- Issue: No job-specific detail beyond the base answer; please check by hand

> Hi,
> 
> I'm applying for the Data Analyst role at Maple Freight Analytics because I want to work on data that real people depend on.
> 
> Last summer I interned at Demo Logistics, where I wrote weekly SQL reports on shipment delays and cleaned up messy GPS data in pandas. On my own I built a bike rental model on about 2 million rows. The most useful thing I learned there was that a random split can make a model look much better than it is. I switched to a time-ordered split and got an honest RMSE of about 14.6.
> 
> I'm still early in my career, so I want a team where I can learn fast and own a real problem.
> 
> Thanks for reading,
> Alex Demo

## 4. Lumen Transit Labs · Junior Data Engineer

- Link: https://example.com/jobs/lumen-junior-de
- Status: `tailored`
- Scoring reasons: No verifiable model checklist; scored on skills, semantics and job title
- Matched skills: python, sql, docker, etl; Missing: pyspark, databricks
- Resume: reordered roles None; Project order ['Bike rental model (course project)']; Top skills python, sql, docker, pandas, scikit-learn, xgboost
- Materials: `output/examples/20261224T110347/queue/2026-12-24/03_lumen-transit-labs_junior-data-engineer_e53ace` (package.json, report.md, resume.md)

## 5. Harbor Defense Systems · Machine Learning Engineer

- Link: https://example.com/jobs/harbor-ml-seattle
- Status: `filtered_out`
- Filtered because: Needs security clearance; Requires US citizenship

## 6. Northwind Ledger · Senior Data Engineer

- Link: https://example.com/jobs/northwind-senior-de
- Status: `filtered_out`
- Filtered because: Title has an excluded word: senior; Requires 7+ years (limit 3)

---

## Field notes for agents (report.json)

- `jobs[].status`: filtered_out (see filter_reasons) / scored (below cutoff) / tailored (materials generated)
- `jobs[].components`: the three score components, 0–1;`raw_score` is the weighted total,`score` = 1 + round(raw×4)
- `jobs[].answers[].metrics`: retention (share of original wording kept), style_similarity (to your own style), words
- `jobs[].answers[].needs_review`: true means checks failed or no model was used; must be edited by hand
- `jobs[].resume.order`: bullets ordered for the job (verbatim from profile.yaml)
- The demo persona's experience is fictional and must not be used in real applications.
