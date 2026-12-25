BEGIN;

ALTER TABLE fact_goal
    ADD COLUMN IF NOT EXISTS scoring_team_id INTEGER,
    ADD COLUMN IF NOT EXISTS comment TEXT;

ALTER TABLE table_validation
    ADD COLUMN IF NOT EXISTS official_goals_for INTEGER,
    ADD COLUMN IF NOT EXISTS official_goals_against INTEGER,
    ADD COLUMN IF NOT EXISTS official_goal_difference INTEGER,
    ADD COLUMN IF NOT EXISTS official_matches INTEGER,
    ADD COLUMN IF NOT EXISTS official_won INTEGER,
    ADD COLUMN IF NOT EXISTS official_draw INTEGER,
    ADD COLUMN IF NOT EXISTS official_lost INTEGER,
    ADD COLUMN IF NOT EXISTS computed_goals_for INTEGER,
    ADD COLUMN IF NOT EXISTS computed_goals_against INTEGER,
    ADD COLUMN IF NOT EXISTS computed_won INTEGER,
    ADD COLUMN IF NOT EXISTS computed_draw INTEGER,
    ADD COLUMN IF NOT EXISTS computed_lost INTEGER;

CREATE TABLE IF NOT EXISTS rejected_goal (
    goal_id INTEGER PRIMARY KEY,
    match_id INTEGER,
    source_file VARCHAR(150) NOT NULL,
    reason TEXT NOT NULL,
    raw_goal TEXT
);

CREATE INDEX IF NOT EXISTS idx_match_season_league
    ON fact_match (league_shortcut, season_start_year);

CREATE INDEX IF NOT EXISTS idx_match_matchday
    ON fact_match (matchday);

CREATE INDEX IF NOT EXISTS idx_match_home_team
    ON fact_match (home_team_id);

CREATE INDEX IF NOT EXISTS idx_match_away_team
    ON fact_match (away_team_id);

CREATE INDEX IF NOT EXISTS idx_goal_match
    ON fact_goal (match_id);

CREATE INDEX IF NOT EXISTS idx_goal_scorer
    ON fact_goal (scorer_id);

CREATE INDEX IF NOT EXISTS idx_elo_team_match
    ON elo_rating (team_id, match_id);

CREATE INDEX IF NOT EXISTS idx_simulation_season
    ON sim_results (league_shortcut, season_start_year, as_of_matchday);

COMMIT;
BEGIN;

ALTER TABLE fact_goal
    ADD COLUMN IF NOT EXISTS scoring_team_id INTEGER,
    ADD COLUMN IF NOT EXISTS comment TEXT;

ALTER TABLE table_validation
    ADD COLUMN IF NOT EXISTS official_goals_for INTEGER,
    ADD COLUMN IF NOT EXISTS official_goals_against INTEGER,
    ADD COLUMN IF NOT EXISTS official_goal_difference INTEGER,
    ADD COLUMN IF NOT EXISTS official_matches INTEGER,
    ADD COLUMN IF NOT EXISTS official_won INTEGER,
    ADD COLUMN IF NOT EXISTS official_draw INTEGER,
    ADD COLUMN IF NOT EXISTS official_lost INTEGER,
    ADD COLUMN IF NOT EXISTS computed_goals_for INTEGER,
    ADD COLUMN IF NOT EXISTS computed_goals_against INTEGER,
    ADD COLUMN IF NOT EXISTS computed_won INTEGER,
    ADD COLUMN IF NOT EXISTS computed_draw INTEGER,
    ADD COLUMN IF NOT EXISTS computed_lost INTEGER,
    ADD COLUMN IF NOT EXISTS standings_source VARCHAR(40),
    ADD COLUMN IF NOT EXISTS source_note TEXT;

CREATE TABLE IF NOT EXISTS rejected_goal (
    goal_id INTEGER PRIMARY KEY,
    match_id INTEGER,
    source_file VARCHAR(150) NOT NULL,
    reason TEXT NOT NULL,
    raw_goal TEXT
);

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1
        FROM pg_constraint
        WHERE conname = 'rejected_goal_match_fk'
          AND conrelid = 'rejected_goal'::regclass
    ) THEN
        ALTER TABLE rejected_goal
            ADD CONSTRAINT rejected_goal_match_fk
            FOREIGN KEY (match_id) REFERENCES fact_match(match_id);
    END IF;
END
$$;

CREATE INDEX IF NOT EXISTS idx_match_league_season_matchday
    ON fact_match (league_shortcut, season_start_year, matchday);
CREATE INDEX IF NOT EXISTS idx_match_kickoff
    ON fact_match (kickoff_utc);
CREATE INDEX IF NOT EXISTS idx_match_home_team
    ON fact_match (home_team_id);
CREATE INDEX IF NOT EXISTS idx_match_away_team
    ON fact_match (away_team_id);
CREATE INDEX IF NOT EXISTS idx_goal_match
    ON fact_goal (match_id);
CREATE INDEX IF NOT EXISTS idx_goal_scorer
    ON fact_goal (scorer_id);
CREATE INDEX IF NOT EXISTS idx_elo_team_match
    ON elo_rating (team_id, match_id);
CREATE INDEX IF NOT EXISTS idx_sim_league_season_snapshot
    ON sim_results (league_shortcut, season_start_year, as_of_matchday);
CREATE INDEX IF NOT EXISTS idx_validation_league_season
    ON table_validation (league_shortcut, season_start_year);

COMMIT;
