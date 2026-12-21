import pandas as pd

from src.transform.common import (
    get_match_files,
    load_json_file
)


def transform_teams():

    records = {}

    for file_path in get_match_files():

        matches = load_json_file(file_path)

        for match in matches:

            for team_key in ("team1", "team2"):

                team = match.get(team_key) or {}

                team_id = team.get("teamId")

                if team_id is None:
                    continue

                team_id = int(team_id)

                records[team_id] = {

                    "team_id": team_id,

                    "team_name": team.get("teamName"),

                    "short_name": team.get("shortName"),

                    "icon_url": team.get("teamIconUrl")
                }

    df = pd.DataFrame(
        list(records.values()),
        columns=["team_id", "team_name", "short_name", "icon_url"]
    )

    if df.empty:
        raise ValueError("No teams found.")

    if df["team_name"].isna().any():
        raise ValueError("A team has no team name.")

    return df
