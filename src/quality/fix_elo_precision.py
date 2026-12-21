from pathlib import Path
import re
import shutil

from sqlalchemy import text
from src.db import engine

ROOT = Path(__file__).resolve().parents[2]

ELO_FILE = ROOT / "src" / "models" / "elo_model.py"
SCHEMA_FILE = ROOT / "sql" / "01_schema.sql"

# Read files while automatically removing UTF-8 BOM
elo_code = ELO_FILE.read_text(encoding="utf-8-sig")
schema_code = SCHEMA_FILE.read_text(encoding="utf-8-sig")

# Correct only the five named Elo expressions.
# effective_k occurs twice, so six replacements are expected.
pattern = (
    r'round\(row\["'
    r'(home_before|away_before|home_after|away_after|effective_k)'
    r'"\],\s*6\)'
)

elo_code, replacements = re.subn(
    pattern,
    lambda match: f'round(row["{match.group(1)}"], 8)',
    elo_code
)

if replacements != 6:
    raise RuntimeError(
        f"Expected 6 Elo precision replacements; got {replacements}. "
        "Files and database have not been modified."
    )

# Verify Python syntax before saving
compile(elo_code, str(ELO_FILE), "exec")

# Update schema definitions
schema_code = schema_code.replace(
    "NUMERIC(8,2)",
    "NUMERIC(14,8)"
)

# Ensure no BOM is written back
if elo_code.startswith("\ufeff") or schema_code.startswith("\ufeff"):
    raise RuntimeError("Unexpected BOM remains in source text.")

# Backups
shutil.copy2(
    ELO_FILE,
    ROOT / "src" / "models" / "elo_model.py.precision_backup"
)
shutil.copy2(
    SCHEMA_FILE,
    ROOT / "sql" / "01_schema.sql.precision_backup"
)

# Save clean UTF-8 files
ELO_FILE.write_text(elo_code, encoding="utf-8")
SCHEMA_FILE.write_text(schema_code, encoding="utf-8")

# Update database precision
with engine.begin() as connection:
    connection.execute(text("""
        ALTER TABLE elo_rating
            ALTER COLUMN rating_before TYPE NUMERIC(14,8),
            ALTER COLUMN rating_after TYPE NUMERIC(14,8),
            ALTER COLUMN k_factor TYPE NUMERIC(14,8);
    """))

    columns = connection.execute(text("""
        SELECT column_name, numeric_precision, numeric_scale
        FROM information_schema.columns
        WHERE table_name = 'elo_rating'
          AND column_name IN (
              'rating_before',
              'rating_after',
              'k_factor'
          )
        ORDER BY column_name;
    """)).mappings().all()

    if len(columns) != 3:
        raise RuntimeError("Could not verify all Elo columns.")

    if any(
        c["numeric_precision"] != 14 or c["numeric_scale"] != 8
        for c in columns
    ):
        raise RuntimeError("Database precision verification failed.")

print("\n========== PRECISION CORRECTION ==========")
print(f"PASS: {replacements} Python expressions updated")
print("PASS: Python syntax verified")
print("PASS: UTF-8 files saved without BOM")
print("PASS: SQL schema updated")

for column in columns:
    print(
        f"PASS: {column['column_name']} "
        f"NUMERIC({column['numeric_precision']},{column['numeric_scale']})"
    )

print("\nPRECISION CORRECTION SUCCESSFUL.")
