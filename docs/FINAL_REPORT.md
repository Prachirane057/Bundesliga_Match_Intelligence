# Final Project Report — TOUCHLINE//IQ

## Objective
Build an end-to-end Bundesliga match-intelligence system: reproducible PostgreSQL ETL from OpenLigaDB snapshots, documented data-quality controls, Elo ratings, Monte Carlo season projections, held-out model evaluation, and an interactive Streamlit dashboard answering football-analytics questions without hard-coded results or live API calls from the UI.

## Architecture
- **Raw layer:** `data/raw/` season JSON files for `bl1` and `bl2` (`2010`–`2025`), fetched with `--skip-existing`.
- **Orchestration:** Prefect flow in `src/pipeline/run_pipeline.py` with extract → transform → load → DQ and `retries=3` on every task; `python -m src.pipeline [--mode full|incremental]` is the one-command entrypoint.
- **Transformation:** `src/transform/run_transform.py` normalizes minutes/attendance, builds match/goal/standings tables, and writes a fresh staging directory for the loader.
- **Loading:** `src/load/load_data.py` performs idempotent upserts with run logging in `etl_run_log`; `src/load/load_model_eval.py` loads held-out Elo predictions and calibration buckets into `model_prediction_eval` and `model_calibration`.
- **Database:** PostgreSQL schema `sql/01_schema.sql`, indexes `sql/02_indexes.sql`, additive migration `sql/03_migration.sql`, model-evaluation tables `sql/04_model_evaluation.sql`, and 30 executed analytical query definitions covering the 18 required project tasks plus the PDF's first 12 analysis tasks.
- **Dashboard:** `app/app.py` + `app/queries.py` are SQL-only and use `@st.cache_data`.

## Data quality
- 21 configured DQ rules in `src/quality/run_dq_checks.py` persist results to `dq_results`.
- Official standings are reconciled against match-derived standings in `table_validation`; 0 point mismatches across all 576 team-season rows.
- Known source defects are preserved and reported: 321 finished matches have goal-event counts differing from scoreboard totals, 3,308 active goal events have NULL minutes, and 54 source records are rejected. The latest full DQ run found zero strict empty `0-0` placeholders.

## Models
- **Elo:** trained on `2010–2018`, tested on `2019–2025` (`K=14`, home bonus `60`). Reproduce the current holdout metrics from `elo_evaluation_metrics.json` after rebuilding the Elo model. Calibration is stored in `model_calibration`.
- **Monte Carlo:** seeded 10,000-simulation season projections at matchdays 10, 20, and 30 for all 18 teams in both leagues (`sim_results`).
- **Scoreline predictor:** Poisson matrix calibrated to Elo home/draw/away probabilities and league-average total goals; displayed with an annotated heatmap and most-likely scores.

## Streamlit dashboard — 8 primary pages
1. **01 Time Machine Table** — league/season/matchday selector (1–34), reconstructed standings table, points progression, and goals-per-matchday chart.
2. **02 Team Profile** — current Elo, 16-year Elo trajectory, home vs away points, last 10 matches, W/D/L record, longest unbeaten streak, and existing attack/defence charts.
3. **03 Match Predictor** — home/away Elo cards, win probabilities, most-likely scorelines, annotated scoreline heatmap, and head-to-head history.
4. **04 Title & Relegation Race** — league/season/matchday snapshot, team-wise Title/Top4/Relegation/Expected Points table, and three probability-trajectory line charts.
5. **05 Home Advantage Lab** — season-wise Home/Draw/Away % with 2020/21 highlight, Before/During/After COVID comparison, empty-vs-spectator split, and attendance caveat.
6. **06 Model Report Card** — Elo vs baseline Brier/log loss/accuracy, calibration curve, and predicted-vs-actual probability buckets.
7. **07 Data Health** — `etl_run_log`, `dq_results`, official-vs-computed validation, rejected-goal audit, and exceptions/remediation summary.

Goal Intelligence is now a primary page. Previous sections remain accessible as `EXTRA · Overview`, `EXTRA · Elo Rankings`, and `EXTRA · Match Centre`.

## Performance and validation
- `docs/PERFORMANCE_EXPLAIN_ANALYZE.md` documents before/after `EXPLAIN (ANALYZE, BUFFERS)` plans; the Time Machine filter improved from ~3.08 ms / 223 buffers (`Seq Scan`) to ~0.26 ms / 10 buffers (`Index Scan`).
- `python -m pytest -q`: 50 passed, 2 skipped (integration tests requiring dedicated isolated DBs).
- `python -m compileall -q app src tests`: clean.
- All 30 registered analytical SQL queries execute successfully against PostgreSQL.
- Dashboard HTTP smoke check: Streamlit server responds successfully on the local port.

## Limitations
- Attendance is unreliable as an empty-stadium proxy outside 2020/21 because many seasons contain widespread NULL values.
- Source goal-event feeds are incomplete for a subset of matches; scores are never altered to match events.
- Goal-event feeds are incomplete or inconsistent for a subset of matches; final scoreboards remain authoritative and event-based analyses are explicitly caveated.
