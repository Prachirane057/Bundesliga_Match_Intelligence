# Data Dictionary

## Dimensions
| Table | Column | Type | Meaning |
| --- | --- | --- | --- |
| `dim_league` | `league_shortcut` | varchar(10) PK | `bl1` (Bundesliga) or `bl2` (2. Bundesliga) |
| | `league_name`, `tier` | varchar, smallint | Full league name; `1` or `2` |
| `dim_team` | `team_id` | int PK | OpenLigaDB team identifier |
| | `team_name`, `short_name`, `icon_url` | varchar | Display name, short label, crest URL |
| `dim_venue` | `venue_id` | int PK | OpenLigaDB venue identifier |
| | `city`, `stadium` | varchar | Venue location/name |

## Match and goal facts
| Table | Column | Type | Meaning |
| --- | --- | --- | --- |
| `fact_match` | `match_id` | int PK | OpenLigaDB match identifier |
| | `league_shortcut`, `season_start_year`, `matchday` | FK, smallint, smallint | Competition, season start year, round |
| | `kickoff_utc` | timestamptz | Kickoff timestamp (UTC) |
| | `home_team_id`, `away_team_id` | int FK | Home/away teams; must differ |
| | `home_goals_ht`, `away_goals_ht` | smallint | Half-time score |
| | `home_goals_ft`, `away_goals_ft` | smallint | Full-time score |
| | `is_finished` | boolean | Whether the match is completed |
| | `attendance` | int | Spectators; `0`/`NULL` means unknown or empty |
| | `venue_id`, `last_update_utc` | int FK, timestamptz | Venue and source refresh time |
| `fact_goal` | `goal_id` | int PK | OpenLigaDB goal event identifier |
| | `match_id`, `scoring_team_id` | int FK | Match and scoring team |
| | `minute`, `scorer_id`, `scorer_name`, `comment` | smallint, int, varchar, text | Event minute, scorer, description |
| | `score_home_after`, `score_away_after` | smallint | Running score after the goal |
| | `is_penalty`, `is_own_goal`, `is_overtime` | boolean | Goal flags |
| `rejected_goal` | `goal_id`, `match_id`, `source_file`, `reason`, `raw_goal` | int PK, int FK, varchar, text, text | Audit trail for source records excluded from `fact_goal` |

## Validation, ratings, simulations, and model evaluation
| Table | Column | Type | Meaning |
| --- | --- | --- | --- |
| `table_validation` | `league_shortcut`, `season_start_year`, `team_id` | composite PK | Official final-table record |
| | `official_points`, `computed_points`, `points_diff` | int | Official vs reconstructed points and delta |
| | `official_goals_for`, `official_goals_against`, `official_goal_difference`, `official_matches`, `official_won`, `official_draw`, `official_lost` | int | Official season totals |
| | `computed_goals_for`, `computed_goals_against`, `computed_won`, `computed_draw`, `computed_lost` | int | Reconstructed totals from `fact_match` |
| | `standings_source`, `source_note` | varchar, text | Provenance (`openligadb_api` / `reconstructed_from_matches`) |
| `elo_rating` | `team_id`, `match_id` | composite PK | Team's pre/post rating for a match |
| | `rating_before`, `rating_after`, `k_factor` | numeric | Elo update (K=14, home bonus=60) |
| `sim_results` | `league_shortcut`, `season_start_year`, `as_of_matchday`, `team_id` | composite PK | Monte Carlo snapshot |
| | `expected_points`, `p_title`, `p_top4`, `p_relegation` | numeric | Projected points and probabilities |
| | `n_sims`, `run_at` | int, timestamptz | Simulations (10,000) and timestamp |
| `model_prediction_eval` | `match_id` | int PK FK | Held-out test match (`2019-2025`) |
| | `actual_outcome` | varchar | `home`, `draw`, or `away` |
| | `elo_p_home`, `elo_p_draw`, `elo_p_away` | float | Elo predicted probabilities |
| | `baseline_p_home`, `baseline_p_draw`, `baseline_p_away` | float | Historical-frequency baseline probabilities |
| `model_calibration` | `model`, `outcome_class`, `bin_lower`, `bin_upper` | composite PK | Probability bin for an outcome class |
| | `observation_count`, `mean_predicted_probability`, `observed_frequency` | int, float, float | Calibration bin counts and frequencies |

## Operations
| Table | Column | Type | Meaning |
| --- | --- | --- | --- |
| `etl_run_log` | `run_id` | bigint PK | Run identifier |
| | `pipeline_step`, `started_at`, `finished_at`, `status` | varchar, timestamptz, varchar | Step name, timing, `RUNNING`/`SUCCESS`/`FAILED` |
| | `rows_extracted`, `rows_loaded`, `watermark`, `error_message` | int, int, text, text | Throughput and diagnostics |
| `dq_results` | `check_id`, `run_id` | bigint PK, bigint FK | Check identifier and parent run |
| | `rule_name`, `table_name`, `severity`, `passed`, `failed_rows`, `checked_at` | varchar, varchar, varchar, boolean, int, timestamptz | One of the configured DQ rules and its outcome |

## Data-quality caveats
- `attendance = 0 OR NULL` is not a reliable empty-stadium flag outside 2020/21; 2020/21 BL1 has `295/306` such matches, while some other seasons also contain many NULLs. Dashboard charts annotate this caveat.
- The latest full DQ run found zero strict empty `0-0` placeholders in `fact_goal`. Placeholder cleanup is approval-controlled and remains separate from routine ETL.
- The source snapshots contain scoreboard/event goal gaps and unknown-minute events; the pipeline preserves and reports them instead of inventing events.
