from sqlalchemy import text
from src.db import engine

query = text("""
    SELECT
        match_id,
        COUNT(*) AS team_rows,
        ROUND(SUM(rating_after - rating_before)::numeric, 6) AS net_change
    FROM elo_rating
    GROUP BY match_id
    HAVING ABS(SUM(rating_after - rating_before)) > 0.000001
    ORDER BY ABS(SUM(rating_after - rating_before)) DESC
    LIMIT 10;
""")

details = text("""
    SELECT match_id, team_id, rating_before, rating_after, k_factor,
           ROUND((rating_after - rating_before)::numeric, 6) AS change
    FROM elo_rating
    WHERE match_id = :match_id
    ORDER BY team_id;
""")

with engine.connect() as conn:
    rows = conn.execute(query).mappings().all()

    print("\n========== TOP 10 ZERO-SUM MISMATCHES ==========")

    for row in rows:
        print("\nMatch:", row["match_id"], "| Net change:", row["net_change"])
        for team in conn.execute(
            details, {"match_id": row["match_id"]}
        ).mappings():
            print(dict(team))
