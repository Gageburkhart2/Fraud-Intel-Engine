from pathlib import Path

import duckdb

REPO_ROOT = Path(__file__).resolve().parents[1]
PREAUTH_SQL = REPO_ROOT / "sql" / "features" / "preauth.sql"
DATA_PATH = "data/PS_20174392719_1491204439457_log.csv"

HEADER = (
    "step,type,amount,nameOrig,oldbalanceOrg,newbalanceOrig,"
    "nameDest,oldbalanceDest,newbalanceDest,isFraud"
)

# Four TRANSFER rows to D: (step, amount) = (1,100), (1,200), (2,300), (5,400)
ROWS = "\n".join(
    f"{step},TRANSFER,{amount},O,{balance},0,D,0,0,0"
    for step, amount, balance in [
        (1, 100, 1000),
        (1, 200, 1000),
        (2, 300, 1000),
        (5, 400, 1000),
    ]
)


def test_dest_windows_exclude_current_step(tmp_path):
    csv_path = tmp_path / "small.csv"
    csv_path.write_text(f"{HEADER}\n{ROWS}\n")

    sql = PREAUTH_SQL.read_text().replace(DATA_PATH, str(csv_path))
    result = duckdb.sql(sql).df().sort_values(["step", "amount"]).reset_index(drop=True)

    assert result["dest_prior_count"].tolist() == [0, 0, 2, 3]
    assert result["dest_prior_amount"].tolist() == [0, 0, 300, 600]
    assert result["dest_age_steps"].isna().tolist() == [True, True, False, False]
    assert result["dest_age_steps"].dropna().tolist() == [1, 4]