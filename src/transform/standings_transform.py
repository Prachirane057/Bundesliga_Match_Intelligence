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


def reconstruct_bl2_2010(matches_df):

    matches = matches_df[
        (matches_df["league_shortcut"] == "bl2") &
        (matches_df["season_start_year"] == 2010) &
        (matches_df["is_finished"] == True)
    ].copy()

    if len(matches) != 306:
        raise ValueError(
            f"BL2 2010 requires 306 finished matches; found {len(matches)}"
        )

    required = [
        "home_team_id",
        "away_team_id",
        "home_goals_ft",
        "away_goals_ft"
    ]

    if matches[required].isna().any().any():
        raise ValueError("Missing team IDs or full-time scores in BL2 2010.")

    teams = set(matches["home_team_id"].astype(int))
    teams.update(matches["away_team_id"].astype(int))

    if len(teams) != 18:
        raise ValueError(
            f"Expected 18 BL2 2010 teams; found {len(teams)}"
        )

    stats = {
        team_id: {
            "played": 0,
            "won": 0,
            "draw": 0,
            "lost": 0,
            "goals_for": 0,
            "goals_against": 0,
            "points": 0
        }
        for team_id in teams
    }

    for match in matches.itertuples(index=False):

        home = int(match.home_team_id)
        away = int(match.away_team_id)

        home_goals = int(match.home_goals_ft)
        away_goals = int(match.away_goals_ft)

        h = stats[home]
        a = stats[away]

        h["played"] += 1
        a["played"] += 1

        h["goals_for"] += home_goals
        h["goals_against"] += away_goals

        a["goals_for"] += away_goals
        a["goals_against"] += home_goals

        if home_goals > away_goals:
            h["won"] += 1
            a["lost"] += 1
            h["points"] += 3

        elif home_goals < away_goals:
            a["won"] += 1
            h["lost"] += 1
            a["points"] += 3

        else:
            h["draw"] += 1
            a["draw"] += 1
            h["points"] += 1
            a["points"] += 1

    reconstructed = {}

    for team_id, s in stats.items():

        if s["played"] != 34:
            raise ValueError(
                f"Team {team_id}: expected 34 matches, "
                f"found {s['played']}"
            )

        if s["won"] + s["draw"] + s["lost"] != s["played"]:
            raise ValueError(f"Invalid W/D/L totals for team {team_id}")

        reconstructed[team_id] = {
            "official_points": s["points"],
            "official_goals_for": s["goals_for"],
            "official_goals_against": s["goals_against"],
            "official_goal_difference":
                s["goals_for"] - s["goals_against"],
            "official_matches": s["played"],
            "official_won": s["won"],
            "official_draw": s["draw"],
            "official_lost": s["lost"]
        }

    if sum(s["played"] for s in stats.values()) != 612:
        raise ValueError("Invalid aggregate match count.")

    total_wins = sum(s["won"] for s in stats.values())
    total_draws = sum(s["draw"] for s in stats.values())

    if total_draws % 2 != 0:
        raise ValueError("Aggregate draw count must be even.")

    if total_wins + total_draws // 2 != 306:
        raise ValueError(
            "Invalid aggregate results: "
            f"{total_wins} wins and {total_draws // 2} draws."
        )

    return reconstructed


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
                    "Original standings returned by OpenLigaDB API"
            })

    df = pd.DataFrame(records)

    if df.empty:
        raise ValueError("No standings records were extracted.")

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

    # Reconstruct only the affected BL2 2010 season.
    reconstructed = reconstruct_bl2_2010(matches_df)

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
            "OpenLigaDB returned all-zero standings. "
            "Reconstructed from 306 completed match records."
        )

    if df.loc[affected, "standings_source"].nunique() != 1:
        raise ValueError("BL2 2010 provenance validation failed.")

    if len(df.loc[~affected]) != 558:
        raise ValueError("Expected exactly 558 unaffected API records.")

    if df.loc[~affected, "standings_source"].ne(
        "openligadb_api"
    ).any():
        raise ValueError("Unexpected changes to other API records.")

    print("BL2 2010 standings reconstructed: 18 teams")
    print("Other API standings preserved: 558 teams")

    return df

