from sqlalchemy import text
from src.db import engine

queries = {
    "dim_league": "SELECT COUNT(*) FROM dim_league",
    "dim_team": "SELECT COUNT(*) FROM dim_team",
    "dim_venue": "SELECT COUNT(*) FROM dim_venue",
    "fact_match": "SELECT COUNT(*) FROM fact_match",
    "fact_goal": "SELECT COUNT(*) FROM fact_goal",
    "rejected_goal": "SELECT COUNT(*) FROM rejected_goal",
}

print("\n========== POSTGRESQL LOAD VERIFICATION ==========\n")

with engine.connect() as connection:
    for table, query in queries.items():
        count = connection.execute(text(query)).scalar_one()
        print(f"{table:<20}: {count:,}")

print("\nDATABASE VERIFICATION COMPLETED.")
