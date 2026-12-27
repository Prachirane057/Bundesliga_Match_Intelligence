import pandas as pd

from app import queries


def test_team_performance_pools_all_seasons_and_recalculates_rates(monkeypatch):
    rows = pd.DataFrame([
        {
            "team_id": 7,
            "team_name": "Example FC",
            "league_shortcut": "bl1",
            "season_start_year": 2020,
            "scope_label": "BL1 2020/21",
            "played": 1,
            "wins": 1,
            "draws": 0,
            "losses": 0,
            "goals_for": 4,
            "goals_against": 0,
            "goal_difference": 4,
            "calculated_points": 3,
            "official_points": 3,
            "goals_for_per_match": 4.0,
            "goals_against_per_match": 0.0,
        },
        {
            "team_id": 7,
            "team_name": "Example FC",
            "league_shortcut": "bl1",
            "season_start_year": 2021,
            "scope_label": "BL1 2021/22",
            "played": 4,
            "wins": 1,
            "draws": 2,
            "losses": 1,
            "goals_for": 8,
            "goals_against": 6,
            "goal_difference": 2,
            "calculated_points": 5,
            "official_points": 5,
            "goals_for_per_match": 2.0,
            "goals_against_per_match": 1.5,
        },
    ])
    monkeypatch.setattr(queries, "read_query", lambda *_args, **_kwargs: rows)

    performance = queries.get_team_performance(None, None)

    assert len(performance) == 1
    pooled = performance.iloc[0]
    assert pooled["played"] == 5
    assert pooled["calculated_points"] == 8
    assert pooled["official_points"] == 8
    assert pooled["goals_for"] == 12
    assert pooled["goals_for_per_match"] == 2.4
    assert pooled["scope_label"] == "ALL SELECTED SEASONS"


def test_team_performance_pools_all_leagues_for_one_season(monkeypatch):
    rows = pd.DataFrame([
        {
            "team_id": 7,
            "team_name": "Example FC",
            "league_shortcut": "bl1",
            "season_start_year": 2022,
            "scope_label": "BL1 2022/23",
            "played": 2,
            "wins": 2,
            "draws": 0,
            "losses": 0,
            "goals_for": 5,
            "goals_against": 1,
            "goal_difference": 4,
            "calculated_points": 6,
            "official_points": 6,
            "goals_for_per_match": 2.5,
            "goals_against_per_match": 0.5,
        },
        {
            "team_id": 7,
            "team_name": "Example FC",
            "league_shortcut": "bl2",
            "season_start_year": 2022,
            "scope_label": "BL2 2022/23",
            "played": 1,
            "wins": 0,
            "draws": 1,
            "losses": 0,
            "goals_for": 2,
            "goals_against": 2,
            "goal_difference": 0,
            "calculated_points": 1,
            "official_points": 1,
            "goals_for_per_match": 2.0,
            "goals_against_per_match": 2.0,
        },
    ])
    monkeypatch.setattr(queries, "read_query", lambda *_args, **_kwargs: rows)

    performance = queries.get_team_performance(None, 2022)

    assert len(performance) == 1
    pooled = performance.iloc[0]
    assert pooled["league_shortcut"] == "all"
    assert pooled["season_start_year"] == 2022
    assert pooled["played"] == 3
    assert pooled["calculated_points"] == 7
    assert pooled["goals_for_per_match"] == 2.33
    assert pooled["scope_label"] == "ALL SELECTED LEAGUES · 2022/23"


def test_time_machine_combines_same_club_across_league_seasons(monkeypatch):
    standings = pd.DataFrame([
        {
            "league_shortcut": "bl1",
            "season_start_year": 2020,
            "team_id": 7,
            "team": "Example FC",
            "short_name": "EXA",
            "played": 2,
            "won": 2,
            "drawn": 0,
            "lost": 0,
            "goals_for": 5,
            "goals_against": 1,
            "goal_difference": 4,
            "points": 6,
            "position": 1,
        },
        {
            "league_shortcut": "bl2",
            "season_start_year": 2021,
            "team_id": 7,
            "team": "Example FC",
            "short_name": "EXA",
            "played": 3,
            "won": 1,
            "drawn": 1,
            "lost": 1,
            "goals_for": 4,
            "goals_against": 3,
            "goal_difference": 1,
            "points": 4,
            "position": 3,
        },
    ])
    monkeypatch.setattr(
        queries, "read_query", lambda *_args, **_kwargs: standings
    )

    pooled = queries.get_time_machine_standings(None, None, None)

    assert len(pooled) == 1
    assert pooled.iloc[0]["league_shortcut"] == "all"
    assert pooled.iloc[0]["season_start_year"] is None
    assert pooled.iloc[0]["played"] == 5
    assert pooled.iloc[0]["points"] == 10
    assert pooled.iloc[0]["position"] == 1


def test_points_progression_pools_round_points_before_cumulative_sum(monkeypatch):
    progression = pd.DataFrame([
        {
            "league_shortcut": "bl1",
            "season_start_year": 2020,
            "matchday": 1,
            "team_id": 7,
            "team_name": "Example FC",
            "matchday_points": 3,
            "cumulative_points": 3,
        },
        {
            "league_shortcut": "bl2",
            "season_start_year": 2021,
            "matchday": 1,
            "team_id": 7,
            "team_name": "Example FC",
            "matchday_points": 1,
            "cumulative_points": 1,
        },
        {
            "league_shortcut": "bl1",
            "season_start_year": 2020,
            "matchday": 2,
            "team_id": 7,
            "team_name": "Example FC",
            "matchday_points": 0,
            "cumulative_points": 3,
        },
        {
            "league_shortcut": "bl2",
            "season_start_year": 2021,
            "matchday": 2,
            "team_id": 7,
            "team_name": "Example FC",
            "matchday_points": 3,
            "cumulative_points": 4,
        },
    ])
    monkeypatch.setattr(
        queries, "read_query", lambda *_args, **_kwargs: progression
    )

    pooled = queries.get_points_progression(None, None)

    assert pooled["matchday_points"].tolist() == [4, 3]
    assert pooled["cumulative_points"].tolist() == [4, 7]
    assert pooled["league_shortcut"].tolist() == ["all", "all"]


def test_simulation_probabilities_pool_by_simulation_count(monkeypatch):
    simulations = pd.DataFrame([
        {
            "league_shortcut": "bl1",
            "season_start_year": 2020,
            "as_of_matchday": 10,
            "team_id": 7,
            "team_name": "Example FC",
            "short_name": "EXA",
            "scenario_label": "Example FC · BL1 2020/21",
            "expected_points": 10.0,
            "p_title": 0.25,
            "p_top4": None,
            "p_relegation": 0.4,
            "n_sims": 100,
            "run_at": "2021-01-01",
        },
        {
            "league_shortcut": "bl2",
            "season_start_year": 2021,
            "as_of_matchday": 12,
            "team_id": 7,
            "team_name": "Example FC",
            "short_name": "EXA",
            "scenario_label": "Example FC · BL2 2021/22",
            "expected_points": 14.0,
            "p_title": 0.5,
            "p_top4": 0.8,
            "p_relegation": 0.2,
            "n_sims": 300,
            "run_at": "2022-01-01",
        },
    ])
    monkeypatch.setattr(
        queries, "read_query", lambda *_args, **_kwargs: simulations
    )

    pooled = queries.get_season_simulation(None, None)

    assert len(pooled) == 1
    assert pooled.iloc[0]["scenario_label"] == "Example FC"
    assert pooled.iloc[0]["p_title"] == 0.4375
    assert pooled.iloc[0]["p_top4"] == 0.8
    assert pooled.iloc[0]["expected_points"] == 13.0
    assert pooled.iloc[0]["scenario_count"] == 2


def test_home_advantage_uses_match_weighted_outcome_rates(monkeypatch):
    by_season = pd.DataFrame([
        {
            "season_start_year": 2020,
            "matches": 2,
            "home_wins": 2,
            "draws": 0,
            "away_wins": 0,
            "home_win_pct": 100.0,
            "draw_pct": 0.0,
            "away_win_pct": 0.0,
            "empty_or_null_attendance": 0,
            "reported_attendance_matches": 2,
            "reported_attendance_total": 60000,
            "avg_attendance": 30000,
        },
        {
            "season_start_year": 2021,
            "matches": 8,
            "home_wins": 2,
            "draws": 2,
            "away_wins": 4,
            "home_win_pct": 25.0,
            "draw_pct": 25.0,
            "away_win_pct": 50.0,
            "empty_or_null_attendance": 2,
            "reported_attendance_matches": 1,
            "reported_attendance_total": 30000,
            "avg_attendance": 30000,
        },
    ])
    monkeypatch.setattr(
        queries, "read_query", lambda *_args, **_kwargs: by_season
    )

    pooled = queries.get_home_advantage_by_season(None, None)
    row = pooled.iloc[0]

    assert row["matches"] == 10
    assert row["home_win_pct"] == 40
    assert row["draw_pct"] == 20
    assert row["away_win_pct"] == 40
    assert row["avg_attendance"] == 30000
