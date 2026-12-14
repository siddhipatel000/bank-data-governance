"""Is personal data really gone from the masked copy, and is the catalog complete?"""
import pandas as pd

from privacy import MIN_GROUP, QUASI, load_catalog, token

PEOPLE = ["full_name", "email", "phone", "national_id", "customer_id"]


def test_catalog_describes_every_column_in_the_database(con):
    for table, t in load_catalog()["tables"].items():
        real = [c[1] for c in con.execute(f"PRAGMA table_info({table})")]
        assert list(t["columns"]) == real, table


def test_scanner_finds_exactly_the_personal_columns_in_the_catalog(report):
    found = set(map(tuple, report("personal_data_found")[["table", "column"]].values))
    listed = {(t, c) for t, d in load_catalog()["tables"].items() for c, v in d["columns"].items() if v[1]}
    assert found == listed


def test_no_original_value_survives_masking(con):
    raw = pd.read_sql("SELECT * FROM customers", con)
    secret = set(raw[PEOPLE].astype(str).values.ravel()) - {"nan", "None"}
    for table in ("customers", "accounts", "transactions", "loans"):
        m = pd.read_sql(f"SELECT * FROM masked_{table}", con)
        for col in m.select_dtypes("object"):
            assert not secret & set(m[col].dropna().astype(str)), (table, col)


def test_nobody_is_in_a_small_group(con):
    m = pd.read_sql("SELECT * FROM masked_customers", con)
    assert m.groupby(QUASI).size().min() >= MIN_GROUP


def test_tokens_are_stable_so_masked_tables_still_join(con):
    assert token("C000001") == token("C000001") != token("C000002")
    joined = con.execute("SELECT COUNT(*) FROM masked_accounts JOIN masked_customers USING (customer_token)").fetchone()[0]
    assert joined > 10000
