
-- ============================================
-- BUNDESLIGA MATCH INTELLIGENCE
-- DATABASE SCHEMA
-- ============================================

-- 1. LEAGUE DIMENSION
CREATE TABLE IF NOT EXISTS dim_league (
    league_shortcut VARCHAR(10) PRIMARY KEY,
    league_name VARCHAR(100) NOT NULL,
    tier SMALLINT NOT NULL CHECK (tier IN (1, 2))
);

-- 2. TEAM DIMENSION
CREATE TABLE IF NOT EXISTS dim_team (
    team_id INT PRIMARY KEY,
    team_name VARCHAR(100) NOT NULL,
    short_name VARCHAR(50),
    icon_url VARCHAR(300)
);

-- 3. VENUE DIMENSION
CREATE TABLE IF NOT EXISTS dim_venue (
    venue_id INT PRIMARY KEY,
    city VARCHAR(100),
    stadium VARCHAR(150)
);

-- 4. MATCH FACT TABLE
CREATE TABLE IF NOT EXISTS fact_match (
    match_id INT PRIMARY KEY,

    league_shortcut VARCHAR(10)
        REFERENCES dim_league(league_shortcut),

    season_start_year SMALLINT NOT NULL,
    matchday SMALLINT NOT NULL,

    kickoff_utc TIMESTAMPTZ NOT NULL,

    home_team_id INT REFERENCES dim_team(team_id),
    away_team_id INT REFERENCES dim_team(team_id),

    home_goals_ht SMALLINT,
    away_goals_ht SMALLINT,

    home_goals_ft SMALLINT,
    away_goals_ft SMALLINT,

    is_finished BOOLEAN NOT NULL,
    attendance INT,

    venue_id INT REFERENCES dim_venue(venue_id),

    last_update_utc TIMESTAMPTZ,

    CONSTRAINT different_teams
        CHECK (
            home_team_id IS NULL
            OR away_team_id IS NULL
            OR home_team_id <> away_team_id
        ),

    CONSTRAINT unique_fixture
        UNIQUE (
            league_shortcut,
            season_start_year,
            home_team_id,
            away_team_id
        ),

    CONSTRAINT valid_scores
        CHECK (
            (home_goals_ft IS NULL OR home_goals_ft >= 0)
            AND
            (away_goals_ft IS NULL OR away_goals_ft >= 0)
        )
);

-- 5. GOAL FACT TABLE
CREATE TABLE IF NOT EXISTS fact_goal (
    goal_id INT PRIMARY KEY,

    match_id INT NOT NULL
        REFERENCES fact_match(match_id),

    minute SMALLINT,
    scorer_id INT,
    scorer_name VARCHAR(100),
    scoring_team_id INTEGER,
    comment TEXT,

    score_home_after SMALLINT NOT NULL,
    score_away_after SMALLINT NOT NULL,

    is_penalty BOOLEAN NOT NULL DEFAULT FALSE,
    is_own_goal BOOLEAN NOT NULL DEFAULT FALSE,
    is_overtime BOOLEAN NOT NULL DEFAULT FALSE,

    CHECK (score_home_after >= 0),
    CHECK (score_away_after >= 0)
);

-- 6. OFFICIAL TABLE VALIDATION
CREATE TABLE IF NOT EXISTS table_validation (
    league_shortcut VARCHAR(10)
        REFERENCES dim_league(league_shortcut),

    season_start_year SMALLINT NOT NULL,
    team_id INT REFERENCES dim_team(team_id),

    official_points INT NOT NULL,
    computed_points INT NOT NULL,
    points_diff INT NOT NULL,
    official_goals_for INTEGER,
    official_goals_against INTEGER,
    official_goal_difference INTEGER,
    official_matches INTEGER,
    official_won INTEGER,
    official_draw INTEGER,
    official_lost INTEGER,
    computed_goals_for INTEGER,
    computed_goals_against INTEGER,
    computed_won INTEGER,
    computed_draw INTEGER,
    computed_lost INTEGER,
    standings_source VARCHAR(40),
    source_note TEXT,

    PRIMARY KEY (
        league_shortcut,
        season_start_year,
        team_id
    )
);

-- 7. ELO RATINGS
CREATE TABLE IF NOT EXISTS elo_rating (
    team_id INT REFERENCES dim_team(team_id),
    match_id INT REFERENCES fact_match(match_id),

    rating_before NUMERIC(14,8) NOT NULL,
    rating_after NUMERIC(14,8) NOT NULL,
    k_factor NUMERIC(14,8) NOT NULL,

    PRIMARY KEY (team_id, match_id)
);

-- 8. SEASON SIMULATION RESULTS
CREATE TABLE IF NOT EXISTS sim_results (
    league_shortcut VARCHAR(10)
        REFERENCES dim_league(league_shortcut),

    season_start_year SMALLINT NOT NULL,
    as_of_matchday SMALLINT NOT NULL,
    team_id INT REFERENCES dim_team(team_id),

    expected_points NUMERIC(5,1) NOT NULL,
    p_title NUMERIC(5,4) NOT NULL,
    p_top4 NUMERIC(5,4) NOT NULL,
    p_relegation NUMERIC(5,4) NOT NULL,

    n_sims INT NOT NULL,
    run_at TIMESTAMPTZ NOT NULL,

    PRIMARY KEY (
        league_shortcut,
        season_start_year,
        as_of_matchday,
        team_id
    )
);

-- 9. ETL RUN LOG
CREATE TABLE IF NOT EXISTS etl_run_log (
    run_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    pipeline_step VARCHAR(100) NOT NULL,

    started_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    finished_at TIMESTAMPTZ,

    status VARCHAR(20) NOT NULL
        CHECK (status IN ('RUNNING', 'SUCCESS', 'FAILED')),

    rows_extracted INT,
    rows_loaded INT,

    watermark TEXT,
    error_message TEXT
);

-- 10. DATA QUALITY RESULTS
CREATE TABLE IF NOT EXISTS dq_results (
    check_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    run_id BIGINT REFERENCES etl_run_log(run_id),

    rule_name VARCHAR(150) NOT NULL,
    table_name VARCHAR(100) NOT NULL,

    severity VARCHAR(10) NOT NULL
        CHECK (severity IN ('ERROR', 'WARN')),

    passed BOOLEAN NOT NULL,
    failed_rows INT NOT NULL DEFAULT 0,

    checked_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- 11. REJECTED GOAL AUDIT
CREATE TABLE IF NOT EXISTS rejected_goal (
    goal_id INTEGER PRIMARY KEY,
    match_id INTEGER REFERENCES fact_match(match_id),
    source_file VARCHAR(150) NOT NULL,
    reason TEXT NOT NULL,
    raw_goal TEXT
);
