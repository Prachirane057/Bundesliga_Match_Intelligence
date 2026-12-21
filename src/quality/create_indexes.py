from sqlalchemy import text
from src.db import engine

sql_file = "sql/02_indexes.sql"

with open(sql_file, "r", encoding="utf-8-sig") as file:
    sql = file.read()

statements = [
    statement.strip()
    for statement in sql.split(";")
    if statement.strip()
]

with engine.begin() as conn:
    for statement in statements:
        conn.execute(text(statement))

print(f"PASS: {len(statements)} SQL statements executed.")
print("PASS: Indexes created or already existed.")
print("PASS: ANALYZE completed.")
