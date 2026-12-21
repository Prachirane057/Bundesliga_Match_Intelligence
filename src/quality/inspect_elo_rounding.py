from sqlalchemy import text
from src.db import engine

query = text("""
    SELECT
        COUNT(*) AS mismatched_matches,
        ROUND(MAX(ABS(net_change))::numeric, 10) AS maximum_error,
        ROUND(AVG(ABS(net_change))::numeric, 10) AS average_error,
        ROUND(MIN(ABS(net_change))::numeric, 10) AS minimum_error
    FROM (
        SELECT
            match_id,
            SUM(rating_after - rating_before) AS net_change
        FROM elo_rating
        GROUP BY match_id
        HAVING ABS(SUM(rating_after - rating_before)) > 0.000001
    ) AS mismatches;
""")

samples = text("""
    SELECT
        match_id,
        ROUND(SUM(rating_after - rating_before)::numeric, 10) AS net_change
    FROM elo_rating
    GROUP BY match_id
    HAVING ABS(SUM(rating_after - rating_before)) > 0.000001
    ORDER BY ABS(SUM(rating_after - rating_before)) DESC
    LIMIT 10;
""")

with engine.connect() as conn:
    print("\n========== ERROR MAGNITUDE ==========")
    print(dict(conn.execute(query).mappings().one()))

    print("\n========== SAMPLE MISMATCHES ==========")
    for row in conn.execute(samples).mappings():
        print(dict(row))
