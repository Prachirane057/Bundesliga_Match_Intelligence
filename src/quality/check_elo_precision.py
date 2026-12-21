from sqlalchemy import text
from src.db import engine

query = text("""
    SELECT
        column_name,
        data_type,
        numeric_precision,
        numeric_scale
    FROM information_schema.columns
    WHERE table_name = 'elo_rating'
      AND column_name IN (
          'rating_before',
          'rating_after',
          'k_factor'
      )
    ORDER BY column_name;
""")

with engine.connect() as conn:
    print("\n========== ELO COLUMN PRECISION ==========")
    for row in conn.execute(query).mappings():
        print(dict(row))
