from pathlib import Path
from sqlalchemy import inspect
import pandas as pd

from src.db import engine

output = []

def write(message=""):
    output.append(str(message))

write("=" * 70)
write("BUNDESLIGA PROJECT - FINAL DATABASE AUDIT")
write("=" * 70)

write("\n1. PROCESSED CSV FILES")

for file in sorted(Path("data/processed").glob("*.csv")):
    df = pd.read_csv(file)
    write(f"\nFILE: {file.name}")
    write(f"ROWS: {len(df)}")
    write(f"COLUMNS: {list(df.columns)}")
    write(f"DATA TYPES:\n{df.dtypes.to_string()}")

write("\n2. SQL FILES")

for file in sorted(Path(".").rglob("*.sql")):
    if any(x in str(file) for x in [".venv", "__pycache__"]):
        continue
    write(f"\nFILE: {file}")
    write(file.read_text(encoding="utf-8-sig"))

write("\n3. DATABASE TABLE STRUCTURE")

inspector = inspect(engine)

for table in sorted(inspector.get_table_names()):
    write(f"\nTABLE: {table}")

    for column in inspector.get_columns(table):
        write(
            f"  {column['name']} | {column['type']} | "
            f"nullable={column['nullable']}"
        )

    write(f"  PRIMARY KEY: {inspector.get_pk_constraint(table)}")

    for fk in inspector.get_foreign_keys(table):
        write(f"  FOREIGN KEY: {fk}")

    for unique in inspector.get_unique_constraints(table):
        write(f"  UNIQUE: {unique}")

    for index in inspector.get_indexes(table):
        write(f"  INDEX: {index}")

write("\n4. DATABASE CONNECTION")
write("PostgreSQL connection: SUCCESS")

report = "\n".join(output)

Path("database_final_audit.txt").write_text(
    report,
    encoding="utf-8"
)

print(report)
print("\nAUDIT SAVED: database_final_audit.txt")
