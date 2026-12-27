# TOUCHLINE//IQ — Bundesliga Match Intelligence

TOUCHLINE//IQ is a Streamlit dashboard backed by PostgreSQL. It combines Bundesliga match and goal events, standings validation, Elo ratings, season simulations, and data-quality reporting.

## Requirements and configuration

- Python 3.13 was used for the current local validation.
- PostgreSQL 18.6 is the verified database version.
- Install the packages in `requirements.txt`.
- Set `DATABASE_URL` in a local `.env` file or the process environment. The value must be a PostgreSQL SQLAlchemy URL; never commit the URL or credentials. `.env` is ignored by Git.

Copy `.env.example` to `.env` and set the credentials for your environment. For a local container:

```powershell
docker compose up -d postgres
```

PowerShell setup:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

For a new, empty database, review the SQL files and apply the schema and indexes using an appropriately authorized account:

```powershell
psql "$env:DATABASE_URL" -f sql\01_schema.sql
psql "$env:DATABASE_URL" -f sql\02_indexes.sql
```

`sql/03_migration.sql` is the additive migration for an existing installation. Back up the database, verify its identity, and review the migration before applying it. It has already been applied to the production database described below; do not reapply it as part of routine startup.

`sql/04_model_evaluation.sql` creates the held-out prediction and calibration tables; `python -m src.load.load_model_eval` loads `data/processed/elo_test_predictions.csv` and `elo_calibration_summary.csv` idempotently. Analytical SQL is split into `sql/analysis_queries.sql` (Q01–Q10) and `sql/05_analysis_queries.sql` (Q11–Q18).

## Data pipeline

The Prefect flow in `src/pipeline/run_pipeline.py` orchestrates extract, transform, load, and DQ with `retries=3` on each task. Run the whole pipeline with:

```powershell
python -m src.pipeline --mode incremental
```

For manual staging, the pipeline is split into extraction (`src/extract`), transformation (`src/transform`), validation (`src/quality`), and loading (`src/load`). Transform to a new directory and use that exact directory for the incremental load; do not load from stale repository CSVs:

```powershell
$stage = Join-Path $env:TEMP ("bundesliga_etl_" + [guid]::NewGuid().ToString("N"))
python -m src.transform.run_transform --output-dir $stage --no-attendance-report
if ($LASTEXITCODE -ne 0) { throw "Transformation failed; do not load." }

python -m src.load.load_data --mode incremental --processed-dir $stage
if ($LASTEXITCODE -ne 0) { throw "ETL failed; inspect the run log before taking further action." }
```

Incremental API extraction skips complete historical seasons and only considers unfinished seasons or seasons whose cached and live `lastUpdateDateTime` sets differ:

```powershell
python -m src.extract.fetch_openligadb --all --incremental --output-root data/raw
```

To rebuild from existing raw snapshots without calling the API:

```powershell
python -m src.pipeline --mode incremental --from-raw
```

The incremental loader uses the configured primary/composite keys and records run status in `etl_run_log`. A failed load transaction is rolled back; the corresponding failed run-log entry is persisted separately. Review the extracted/loaded counts and verify database integrity after every production load.

The current verified PostgreSQL state has 9,792 matches, 27,929 active goal events, 54 rejected source records, 576 standings rows, 55 teams, 274 venues, and 2 leagues. The standings transformation derives computed points from finished match results and records `points_diff` as official minus computed points.

Run the configured database quality checks with:

```powershell
python -m src.quality.run_dq_checks
```

This command writes DQ run/result records to PostgreSQL and exits nonzero when an ERROR check fails. The latest full check run reported no strict empty 0–0 placeholders. Placeholder cleanup remains approval-controlled and should not be run without an explicit request and a validated persistent staging manifest.

## Models

- Elo ratings are implemented in `src/models/elo_model.py`; `src/models/run_elo.py` rebuilds and writes the production Elo table. The current project-selected settings are base K=14 and home bonus=60; 2010–2018 is used for training loss/calibration and 2019–2025 for testing. Do not rebuild stored Elo results unless their inputs or implementation have changed and a rebuild is approved.
- `src/models/evaluate_elo.py` evaluates stored pre-match ratings against the holdout matches and writes local prediction and metrics files.
- `src/models/run_simulation.py` produces seeded Monte Carlo season projections (10,000 simulations at matchdays 10, 20, and 30) and writes results to PostgreSQL. Rebuild model outputs only when necessary.

## Dashboard

### Streamlit Community Cloud

Streamlit Community Cloud runs outside the local network, so `localhost`,
`127.0.0.1`, Docker-only ports, and a PostgreSQL instance behind a private
router cannot be reached directly. Use a managed PostgreSQL provider or a
publicly reachable database that permits connections from Streamlit Cloud,
and restrict access with TLS and least-privilege credentials.

In the Streamlit app settings, add this secret:

```toml
DATABASE_URL = "postgresql+psycopg2://USER:PASSWORD@HOST:5432/DATABASE"
```

Do not add `.env`, credentials, or `.streamlit/secrets.toml` to Git.
Set the repository main-file to `app/app.py`, use Python 3.13 if supported,
and deploy the `main` branch. The cloud database must already contain the
schema and required rows in `dim_team`, `fact_match`, `elo_rating`,
`sim_results`, `table_validation`, `dq_results`, `etl_run_log`, and the
dashboard model-evaluation tables.

Launch locally from the repository root:

```powershell
python -m streamlit run app/app.py
```

The eight primary pages are `01 Time Machine Table`, `02 Team Profile`, `03 Goal Intelligence`, `04 Match Predictor`, `05 Title & Relegation Race`, `06 Home Advantage Lab`, `07 Model Report Card`, and `08 Data Health`. Previous sections remain available as `EXTRA · Overview`, `EXTRA · Elo Rankings`, and `EXTRA · Match Centre`. They read their data through `app/queries.py`; the application does not call external APIs or run ETL/model writes when rendering pages.

The Competition Control sidebar filters league, season, club, and matchday. Selecting all leagues or seasons pools completed-match results for aggregate KPIs and club totals instead of displaying separate season rows. Season-specific selections retain their league-season detail. Monte Carlo probabilities are pooled by simulation count; Data Health remains a global operational view.

Project documentation is in `docs/` (`ER_DIAGRAM.md`, `DATA_DICTIONARY.md`, `FINAL_REPORT.md`, `PERFORMANCE_EXPLAIN_ANALYZE.md`).

## Validation

Run unit and configured integration tests:

```powershell
python -m pytest -q
python -m compileall -q app src tests
git diff --check
```

PostgreSQL integration tests require dedicated isolated databases—not the production database—configured through `BUNDESLIGA_ETL_TEST_DATABASE_URL` and `BUNDESLIGA_GOAL_TEST_DATABASE_URL`. The goal-remediation integration test also requires `BUNDESLIGA_GOAL_STAGING_DIR` pointing to a fresh validated stage. The tests reject database names that do not use their dedicated `bmi_etl_test_` and `bmi_goal_cleanup_test_` prefixes.

## Known source-data limitations

The source snapshots contain known gaps and inconsistencies; the project preserves and reports them rather than inventing events or changing match scores:

- 321 finished matches have goal-event counts that differ from their scoreboard goals; source event totals should not be substituted for final match scores.
- 3,308 active goal events have NULL minutes.
- BL2 2010 and BL2 2011 have large known scoreboard/event differences.
- Seven fixtures have repeated scorer/minute patterns.
- BL1 2025 match 77430 has inconsistent source score snapshots.
- Invalid minute 901 and implausible attendance 450,000 are normalized to NULL by the existing transformation rules.
- The latest full DQ run found zero strict empty 0–0 placeholders. Metadata-bearing 0–0 events and rejected goal 4140 are distinct and preserved.

## Verified production state

As of 2026-12-27, the repository's 50 tests pass and 2 integration tests are skipped without their dedicated isolated databases. The 30 analytical SQL queries execute successfully against the production database. The latest full DQ run passed 20 of 21 rules; the only failed rule is WARN-level goal-event/scoreboard reconciliation (321 mismatched matches). No Elo/simulation rebuild or placeholder cleanup is part of dashboard rendering.
