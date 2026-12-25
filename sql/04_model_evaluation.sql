-- ============================================
-- MODEL EVALUATION TABLES (held-out test predictions)
-- ============================================

CREATE TABLE IF NOT EXISTS model_prediction_eval (
    match_id INT PRIMARY KEY REFERENCES fact_match(match_id),
    league_shortcut VARCHAR(10) NOT NULL REFERENCES dim_league(league_shortcut),
    season_start_year SMALLINT NOT NULL,
    kickoff_utc TIMESTAMPTZ NOT NULL,
    home_team_id INT NOT NULL REFERENCES dim_team(team_id),
    away_team_id INT NOT NULL REFERENCES dim_team(team_id),
    home_goals_ft SMALLINT NOT NULL,
    away_goals_ft SMALLINT NOT NULL,
    actual_outcome VARCHAR(10) NOT NULL
        CHECK (actual_outcome IN ('home', 'draw', 'away')),
    elo_p_home DOUBLE PRECISION NOT NULL,
    elo_p_draw DOUBLE PRECISION NOT NULL,
    elo_p_away DOUBLE PRECISION NOT NULL,
    baseline_p_home DOUBLE PRECISION NOT NULL,
    baseline_p_draw DOUBLE PRECISION NOT NULL,
    baseline_p_away DOUBLE PRECISION NOT NULL,
    CHECK (elo_p_home BETWEEN 0 AND 1),
    CHECK (elo_p_draw BETWEEN 0 AND 1),
    CHECK (elo_p_away BETWEEN 0 AND 1),
    CHECK (baseline_p_home BETWEEN 0 AND 1),
    CHECK (baseline_p_draw BETWEEN 0 AND 1),
    CHECK (baseline_p_away BETWEEN 0 AND 1)
);

CREATE INDEX IF NOT EXISTS idx_model_eval_league_season
ON model_prediction_eval (league_shortcut, season_start_year);

CREATE TABLE IF NOT EXISTS model_calibration (
    model VARCHAR(30) NOT NULL,
    outcome_class VARCHAR(10) NOT NULL
        CHECK (outcome_class IN ('home', 'draw', 'away')),
    bin_lower NUMERIC(4,2) NOT NULL,
    bin_upper NUMERIC(4,2) NOT NULL,
    observation_count INT NOT NULL,
    mean_predicted_probability DOUBLE PRECISION NOT NULL,
    observed_frequency DOUBLE PRECISION NOT NULL,
    PRIMARY KEY (model, outcome_class, bin_lower, bin_upper)
);
