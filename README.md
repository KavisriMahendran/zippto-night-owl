# Zippto Night Owl
Cleaning pipeline, SQLite analytics, experiment analysis, Streamlit dashboard and CFO memo.

## Run on Windows (PowerShell, Python 3.12)
    py -3.12 -m venv .venv
    .venv\Scripts\python -m pip install -r requirements.txt
    Expand-Archive zippto_night_owl_v1.1.zip data\raw -Force
    .venv\Scripts\python src\pipeline.py
    .venv\Scripts\python -m pytest -q
    .venv\Scripts\python -m streamlit run app.py

## Deploy (Streamlit Community Cloud)
1. Create a public GitHub repo, then: `git init; git add .; git commit -m "Night Owl"; git branch -M main; git remote add origin <repo-url>; git push -u origin main`
2. At share.streamlit.io choose Create app, pick the repo, branch `main`, file `app.py`. Under Advanced settings choose Python 3.12.
3. Open the app and upload the dataset ZIP once. Repeat after the app restarts or sleeps.

The raw data is not committed because redistribution permission is unknown. If you have permission, remove the `data/raw/*` line from `.gitignore` and commit the files, and no upload is needed.
Note that `reports/` holds aggregate results; remove it from the repo if those may not be public.

## Method
- Duplicates: one row per `order_id`, keeping the app copy. The audit shows the copies agree on time and city after normalisation.
- `legacy_pos` is UTC (+5:30); `app` is already IST. Night is 00:00 up to, not including, 04:00.
- Refunds are attributed to the original order's city, date and period.
- Contribution = 22% x (GMV - discount) + fee - rider - ₹7. Night also carries ₹2,300 per store-night, shared over that store-night's orders; empty store-nights would still count in the total.
- Contribution excludes refunds, following the official formula.
- Experiment: customer level, 5,000 bootstraps, seed 42. Fixed cost is not split between groups.

Outputs: `data/cleaned/`, `data/processed/` (`store_night_costs.csv`, `zippto.db`), `reports/`. SQL is in `sql/`.

## AI assistance and human validation
AI (Claude) wrote the code and SQL, investigated data quality, ran the experiment analysis and built the dashboard and memo. Its own tests are not independent validation.
Before submitting, a person should check (not yet done):
- [ ] business definitions against `questions.md`
- [ ] cost accounting on a few store-nights
- [ ] statistical interpretation
- [ ] the recommendation

## Limitations
8 post-launch weeks; no session data; slight tenure imbalance between groups; p-values not corrected for multiple tests; upload is shared by all visitors and lost on restart.
