"""Load the raw files into SQLite."""
import sqlite3

import pandas as pd

from settings import DB_PATH, PRIMARY_KEYS, RAW, ROOT


def build(path=DB_PATH):
    con = sqlite3.connect(path)
    con.executescript((ROOT / "sql" / "schema.sql").read_text())
    for table in PRIMARY_KEYS:
        pd.read_csv(RAW / f"{table}.csv", dtype={"phone": str}).to_sql(table, con, if_exists="append", index=False)
    con.commit()
    return con


if __name__ == "__main__":
    con = build()
    for t in PRIMARY_KEYS:
        print(t, f"{con.execute(f'SELECT COUNT(*) FROM {t}').fetchone()[0]:,}")
