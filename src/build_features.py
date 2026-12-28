"""Materialize sql/features/preauth.sql to data/features.parquet; print row count."""

import os
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parent.parent
os.chdir(ROOT)  # SQL files reference data/... relatively

con = duckdb.connect()
query = Path("sql/features/preauth.sql").read_text()
con.execute(f"COPY ({query}) TO 'data/features.parquet' (FORMAT parquet)")
print(con.execute("SELECT count(*) FROM read_parquet('data/features.parquet')").fetchone()[0])