# Entity-Relationship Diagram

```mermaid
erDiagram
    dim_league ||--o{ fact_match : contains
    dim_team ||--o{ fact_match : "home / away"
    dim_venue ||--o{ fact_match : hosts
    fact_match ||--o{ fact_goal : "goal events"
    dim_team ||--o{ fact_goal : "scoring_team_id"
    fact_match ||--o{ elo_rating : "pre/post ratings"
    dim_team ||--o{ elo_rating : rated
    fact_match ||--o| model_prediction_eval : evaluated
    dim_league ||--o{ model_prediction_eval : contains
    dim_team ||--o{ model_prediction_eval : "home / away"
    dim_league ||--o{ sim_results : projects
    dim_team ||--o{ sim_results : projects
    dim_league ||--o{ table_validation : validates
    dim_team ||--o{ table_validation : validates
    etl_run_log ||--o{ dq_results : "run checks"
    fact_match ||--o{ rejected_goal : "audit"

    dim_league {
        varchar league_shortcut PK
        varchar league_name
        smallint tier
    }
    dim_team {
        int team_id PK
        varchar team_name
        varchar short_name
        varchar icon_url
    }
    dim_venue {
        int venue_id PK
        varchar city
        varchar stadium
    }
    fact_match {
        int match_id PK
        varchar league_shortcut FK
        smallint season_start_year
        smallint matchday
        timestamptz kickoff_utc
        int home_team_id FK
        int away_team_id FK
        smallint home_goals_ht
        smallint away_goals_ht
        smallint home_goals_ft
        smallint away_goals_ft
        boolean is_finished
        int attendance
        int venue_id FK
        timestamptz last_update_utc
    }
    fact_goal {
        int goal_id PK
        int match_id FK
        smallint minute
        int scorer_id
        varchar scorer_name
        int scoring_team_id FK
        text comment
        smallint score_home_after
        smallint score_away_after
        boolean is_penalty
        boolean is_own_goal
        boolean is_overtime
    }
    table_validation {
        varchar league_shortcut PK,FK
        smallint season_start_year PK
        int team_id PK,FK
        int official_points
        int computed_points
        int points_diff
        varchar standings_source
    }
    elo_rating {
        int team_id PK,FK
        int match_id PK,FK
        numeric rating_before
        numeric rating_after
        numeric k_factor
    }
    sim_results {
        varchar league_shortcut PK,FK
        smallint season_start_year PK
        smallint as_of_matchday PK
        int team_id PK,FK
        numeric expected_points
        numeric p_title
        numeric p_top4
        numeric p_relegation
        int n_sims
        timestamptz run_at
    }
    model_prediction_eval {
        int match_id PK,FK
        varchar league_shortcut FK
        smallint season_start_year
        timestamptz kickoff_utc
        int home_team_id FK
        int away_team_id FK
        smallint home_goals_ft
        smallint away_goals_ft
        varchar actual_outcome
        float elo_p_home
        float elo_p_draw
        float elo_p_away
        float baseline_p_home
        float baseline_p_draw
        float baseline_p_away
    }
    model_calibration {
        varchar model PK
        varchar outcome_class PK
        numeric bin_lower PK
        numeric bin_upper PK
        int observation_count
        float mean_predicted_probability
        float observed_frequency
    }
    etl_run_log {
        bigint run_id PK
        varchar pipeline_step
        timestamptz started_at
        timestamptz finished_at
        varchar status
        int rows_extracted
        int rows_loaded
        text watermark
        text error_message
    }
    dq_results {
        bigint check_id PK
        bigint run_id FK
        varchar rule_name
        varchar table_name
        varchar severity
        boolean passed
        int failed_rows
        timestamptz checked_at
    }
    rejected_goal {
        int goal_id PK
        int match_id FK
        varchar source_file
        text reason
        text raw_goal
    }
```
