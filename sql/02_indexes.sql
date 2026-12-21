-- ============================================================
-- BUNDESLIGA MATCH INTELLIGENCE
-- Phase 8: Query Performance Indexes
-- ============================================================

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

ANALYZE fact_match;
ANALYZE fact_goal;
ANALYZE elo_rating;
ANALYZE sim_results;
ANALYZE table_validation;
