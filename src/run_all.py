"""Run every sql/*.sql in name order via DuckDB; print results, save CSVs."""

import os
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parent.parent
os.chdir(ROOT)  # SQL files reference data/... relatively

Path("docs/results").mkdir(parents=True, exist_ok=True)

con = duckdb.connect()
for sql_path in sorted(Path("sql").glob("*.sql")):
    df = con.execute(sql_path.read_text()).df()
    print(f"=== {sql_path.name} ===")
    print(df.to_string())
    df.to_csv(Path("docs/results") / f"{sql_path.stem}.csv", index=False)