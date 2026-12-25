from pathlib import Path

import pandas as pd

from src.transform.common import (
    get_match_files,
    load_json_file,
    get_halftime_result,
    get_fulltime_result,
    safe_int
)


MAX_REASONABLE_ATTENDANCE = 100000


def transform_matches(write_attendance_report=True):

    records = []
    attendance_anomalies = []

    for file_path in get_match_files():

        matches = load_json_file(file_path)

        for match in matches:

            halftime = get_halftime_result(match)
            fulltime = get_fulltime_result(match)

            team1 = match.get("team1") or {}
            team2 = match.get("team2") or {}
            group = match.get("group") or {}
            location = match.get("location") or {}

            original_attendance = safe_int(
                match.get("numberOfViewers")
            )

            attendance = original_attendance

            # Flag implausibly high source attendance.
            if (
                attendance is not None
                and attendance > MAX_REASONABLE_ATTENDANCE
            ):

                attendance_anomalies.append({
                    "match_id": safe_int(match.get("matchID")),
                    "source_file": file_path.name,
                    "league_shortcut": match.get("leagueShortcut"),
                    "season_start_year": safe_int(
                        match.get("leagueSeason")
                    ),
                    "matchday": safe_int(
                        group.get("groupOrderID")
                    ),
                    "home_team": team1.get("teamName"),
                    "away_team": team2.get("teamName"),
                    "original_attendance": attendance,
                    "corrected_attendance": None,
                    "reason": "Source attendance exceeds 100000"
                })

                print(
                    "DQ WARNING: Implausible attendance replaced with NULL | "
                    f"Match: {match.get('matchID')} | "
                    f"Original attendance: {attendance}"
                )

                attendance = None

            records.append({

                "match_id": safe_int(match.get("matchID")),

                "league_shortcut": match.get("leagueShortcut"),

                "season_start_year": safe_int(
                    match.get("leagueSeason")
                ),

                "matchday": safe_int(
                    group.get("groupOrderID")
                ),

                "kickoff_utc": match.get("matchDateTimeUTC"),

                "home_team_id": safe_int(team1.get("teamId")),

                "away_team_id": safe_int(team2.get("teamId")),

                "home_goals_ht": (
                    safe_int(halftime.get("pointsTeam1"))
                    if halftime else None
                ),

                "away_goals_ht": (
                    safe_int(halftime.get("pointsTeam2"))
                    if halftime else None
                ),

                "home_goals_ft": (
                    safe_int(fulltime.get("pointsTeam1"))
                    if fulltime else None
                ),

                "away_goals_ft": (
                    safe_int(fulltime.get("pointsTeam2"))
                    if fulltime else None
                ),

                "is_finished": bool(
                    match.get("matchIsFinished", False)
                ),

                "attendance": attendance,

                "venue_id": safe_int(
                    location.get("locationID")
                ),

                "last_update_utc": match.get("lastUpdateDateTime")
            })

    df = pd.DataFrame(records)

    if df.empty:
        raise ValueError("No match records found.")

    if df["match_id"].isna().any():
        raise ValueError("Missing match IDs.")

    if df["match_id"].duplicated().any():
        raise ValueError("Duplicate match IDs found.")

    if df["league_shortcut"].isna().any():
        raise ValueError("Missing league shortcuts.")

    if df["kickoff_utc"].isna().any():
        raise ValueError("Missing kickoff timestamps.")

    if df["matchday"].isna().any():
        raise ValueError("Missing matchday values.")

    if (df["home_team_id"] == df["away_team_id"]).any():
        raise ValueError("A match has the same home and away team.")

    finished_without_score = df[
        df["is_finished"]
        & (
            df["home_goals_ft"].isna()
            | df["away_goals_ft"].isna()
        )
    ]

    if not finished_without_score.empty:

        ids = finished_without_score["match_id"].head(20).tolist()

        raise ValueError(
            "Finished matches have no recognised full-time result. "
            f"Example match IDs: {ids}"
        )

    anomaly_columns = [
        "match_id",
        "source_file",
        "league_shortcut",
        "season_start_year",
        "matchday",
        "home_team",
        "away_team",
        "original_attendance",
        "corrected_attendance",
        "reason"
    ]

    anomalies_df = pd.DataFrame(
        attendance_anomalies,
        columns=anomaly_columns
    )

    print("\n========== ATTENDANCE DQ SUMMARY ==========")
    print("Anomalies detected:", len(anomalies_df))

    if write_attendance_report:
        report_path = (
            Path(__file__).resolve().parents[2]
            / "data"
            / "processed"
            / "attendance_anomalies.csv"
        )
        report_path.parent.mkdir(parents=True, exist_ok=True)
        anomalies_df.to_csv(report_path, index=False)
        print("Anomaly report:", report_path)

    return df
