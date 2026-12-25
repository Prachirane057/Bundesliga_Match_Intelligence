import re
import pandas as pd

from src.transform.common import (
    get_standings_files,
    load_json_file,
    safe_int
)


def get_league_and_season(filename):

    match = re.match(
        r"^(bl1|bl2)_(\d{4})(?:_standings)?$",
        filename.stem,
        flags=re.IGNORECASE
    )

    if not match:
        raise ValueError(
            f"Unexpected standings filename: {filename.name}"
        )

    return match.group(1).lower(), int(match.group(2))


def validate_official_standings(df):
    required = [
        "league_shortcut",
        "season_start_year",
        "team_id",
        "official_points",
        "official_goals_for",
        "official_goals_against",
        "official_goal_difference",
        "official_matches",
        "official_won",
        "official_draw",
        "official_lost",
    ]
    missing = set(required) - set(df.columns)
    if missing:
        raise ValueError(
            f"Missing official standings source fields: {sorted(missing)}"
        )
    if df[required].isna().any().any():
        raise ValueError(
            "Official standings contain NULL source values."
        )


def calculate_match_standings(matches_df):
    required = {
        "match_id",
        "league_shortcut",
        "season_start_year",
        "home_team_id",
        "away_team_id",
        "home_goals_ft",
        "away_goals_ft",
        "is_finished",
    }
    missing = required - set(matches_df.columns)
    if missing:
        raise ValueError(
            f"Match data is missing standings fields: {sorted(missing)}"
        )

    finished = matches_df[matches_df["is_finished"].eq(True)].copy()
    if finished.empty:
        raise ValueError("No finished matches available for standings.")

    if finished["match_id"].duplicated().any():
        raise ValueError("Duplicate finished match IDs in standings input.")

    required_values = [
        "league_shortcut",
        "season_start_year",
        "home_team_id",
        "away_team_id",
        "home_goals_ft",
        "away_goals_ft",
    ]
    if finished[required_values].isna().any().any():
        raise ValueError(
            "Finished matches contain NULL standings inputs; "
            "refusing to derive computed standings."
        )

    stats = {}

    def team_stats(key):
        return stats.setdefault(
            key,
            {
                "computed_matches": 0,
                "computed_won": 0,
                "computed_draw": 0,
                "computed_lost": 0,
                "computed_goals_for": 0,
                "computed_goals_against": 0,
                "computed_points": 0,
            },
        )

    for match in finished.itertuples(index=False):
        league = str(match.league_shortcut)
        season = int(match.season_start_year)
        home_id = int(match.home_team_id)
        away_id = int(match.away_team_id)
        home_goals = int(match.home_goals_ft)
        away_goals = int(match.away_goals_ft)

        if home_id == away_id:
            raise ValueError(
                f"Match {match.match_id} has identical home and away teams."
            )
        if home_goals < 0 or away_goals < 0:
            raise ValueError(
                f"Match {match.match_id} has a negative full-time score."
            )

        home = team_stats((league, season, home_id))
        away = team_stats((league, season, away_id))
        home["computed_matches"] += 1
        away["computed_matches"] += 1
        home["computed_goals_for"] += home_goals
        home["computed_goals_against"] += away_goals
        away["computed_goals_for"] += away_goals
        away["computed_goals_against"] += home_goals

        if home_goals > away_goals:
            home["computed_won"] += 1
            away["computed_lost"] += 1
            home["computed_points"] += 3
        elif home_goals < away_goals:
            away["computed_won"] += 1
            home["computed_lost"] += 1
            away["computed_points"] += 3
        else:
            home["computed_draw"] += 1
            away["computed_draw"] += 1
            home["computed_points"] += 1
            away["computed_points"] += 1

    records = [
        {
            "league_shortcut": key[0],
            "season_start_year": key[1],
            "team_id": key[2],
            **values,
        }
        for key, values in stats.items()
    ]
    return pd.DataFrame(records)


def reconstruct_bl2_2010(matches_df, computed_standings=None):
    matches = matches_df[
        (matches_df["league_shortcut"] == "bl2")
        & (matches_df["season_start_year"] == 2010)
        & (matches_df["is_finished"] == True)
    ]
    if len(matches) != 306:
        raise ValueError(
            f"BL2 2010 requires 306 finished matches; found {len(matches)}"
        )

    if computed_standings is None:
        computed_standings = calculate_match_standings(matches)

    standings = computed_standings[
        (computed_standings["league_shortcut"] == "bl2")
        & (computed_standings["season_start_year"] == 2010)
    ].copy()
    if len(standings) != 18:
        raise ValueError(
            f"Expected 18 BL2 2010 teams; found {len(standings)}"
        )
    if standings["computed_matches"].ne(34).any():
        raise ValueError("Each BL2 2010 team must have 34 matches.")
    if (
        standings["computed_won"]
        + standings["computed_draw"]
        + standings["computed_lost"]
    ).ne(standings["computed_matches"]).any():
        raise ValueError("Invalid BL2 2010 computed W/D/L totals.")
    if standings["computed_matches"].sum() != 612:
        raise ValueError("Invalid BL2 2010 aggregate match count.")

    total_wins = int(standings["computed_won"].sum())
    total_draws = int(standings["computed_draw"].sum())
    if total_draws % 2 or total_wins + total_draws // 2 != 306:
        raise ValueError("Invalid aggregate BL2 2010 results.")

    standings["official_points"] = standings["computed_points"]
    standings["official_goals_for"] = standings["computed_goals_for"]
    standings["official_goals_against"] = standings[
        "computed_goals_against"
    ]
    standings["official_goal_difference"] = (
        standings["official_goals_for"]
        - standings["official_goals_against"]
    )
    standings["official_matches"] = standings["computed_matches"]
    standings["official_won"] = standings["computed_won"]
    standings["official_draw"] = standings["computed_draw"]
    standings["official_lost"] = standings["computed_lost"]

    return {
        int(row.team_id): {
            column: int(getattr(row, column))
            for column in (
                "official_points",
                "official_goals_for",
                "official_goals_against",
                "official_goal_difference",
                "official_matches",
                "official_won",
                "official_draw",
                "official_lost",
            )
        }
        for row in standings.itertuples(index=False)
    }


def transform_standings(matches_df):

    records = []
    files = get_standings_files()

    if not files:
        raise FileNotFoundError(
            "No JSON files found in data/raw/standings."
        )

    for file_path in files:

        league_shortcut, season_start_year = (
            get_league_and_season(file_path)
        )

        standings = load_json_file(file_path)

        if not isinstance(standings, list):
            raise ValueError(
                f"Expected a standings list in {file_path.name}"
            )

        for team in standings:

            team_id = team.get("teamId")

            if team_id is None:
                team_id = team.get("teamInfoId")

            records.append({
                "league_shortcut": league_shortcut,
                "season_start_year": season_start_year,
                "team_id": safe_int(team_id),
                "official_points": safe_int(team.get("points")),
                "official_goals_for": safe_int(team.get("goals")),
                "official_goals_against": safe_int(
                    team.get("opponentGoals")
                ),
                "official_goal_difference": safe_int(
                    team.get("goalDiff")
                ),
                "official_matches": safe_int(team.get("matches")),
                "official_won": safe_int(team.get("won")),
                "official_draw": safe_int(team.get("draw")),
                "official_lost": safe_int(team.get("lost")),
                "standings_source": "openligadb_api",
                "source_note":
                    "Official standings retrieved from OpenLigaDB API."
            })

    df = pd.DataFrame(records)

    if df.empty:
        raise ValueError("No standings records were extracted.")

    validate_official_standings(df)

    if df["team_id"].isna().any():
        raise ValueError("Missing team IDs in standings.")

    key_columns = [
        "league_shortcut",
        "season_start_year",
        "team_id"
    ]

    if df.duplicated(key_columns).any():
        raise ValueError("Duplicate team-season standings found.")

    if len(df) != 576:
        raise ValueError(f"Expected 576 standings records; found {len(df)}")

    official_columns = [
        "official_points",
        "official_goals_for",
        "official_goals_against",
        "official_goal_difference",
        "official_matches",
        "official_won",
        "official_draw",
        "official_lost",
    ]
    computed = calculate_match_standings(matches_df)
    df = df.merge(
        computed,
        on=key_columns,
        how="left",
        validate="one_to_one",
        indicator=True,
    )
    missing_computed = df["_merge"] != "both"
    if missing_computed.any():
        missing_keys = df.loc[missing_computed, key_columns].to_dict(
            orient="records"
        )
        raise ValueError(
            "No finished-match totals for official standings keys: "
            f"{missing_keys[:10]}"
        )
    df = df.drop(columns="_merge")

    # Reconstruct only the affected BL2 2010 season.
    reconstructed = reconstruct_bl2_2010(matches_df, computed)

    affected = (
        (df["league_shortcut"] == "bl2") &
        (df["season_start_year"] == 2010)
    )

    affected_ids = set(
        df.loc[affected, "team_id"].astype(int)
    )

    if affected.sum() != 18 or affected_ids != set(reconstructed):
        raise ValueError(
            "BL2 2010 API standings teams do not match match data."
        )

    for index in df.index[affected]:

        team_id = int(df.at[index, "team_id"])

        for column, value in reconstructed[team_id].items():
            df.at[index, column] = value

        df.at[index, "standings_source"] = (
            "reconstructed_from_matches"
        )

        df.at[index, "source_note"] = (
            "OpenLigaDB returned all-zero standings for BL2 2010. "
            "Official comparison values reconstructed from "
            "306 completed match records."
        )

    if df.loc[affected, "standings_source"].nunique() != 1:
        raise ValueError("BL2 2010 provenance validation failed.")

    if len(df.loc[~affected]) != 558:
        raise ValueError("Expected exactly 558 unaffected API records.")

    if df.loc[~affected, "standings_source"].ne(
        "openligadb_api"
    ).any():
        raise ValueError("Unexpected changes to other API records.")

    df["points_diff"] = (
        df["official_points"] - df["computed_points"]
    )
    df = df.drop(columns="computed_matches")

    required_output = [
        *key_columns,
        *official_columns,
        "computed_points",
        "points_diff",
        "computed_goals_for",
        "computed_goals_against",
        "computed_won",
        "computed_draw",
        "computed_lost",
        "standings_source",
        "source_note",
    ]
    if df[required_output].isna().any().any():
        raise ValueError(
            "Transformed standings contain NULL database fields."
        )

    print("BL2 2010 standings reconstructed: 18 teams")
    print("Other API standings preserved: 558 teams")

    return df

