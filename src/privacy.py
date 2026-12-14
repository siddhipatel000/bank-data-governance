"""Find personal data by looking at the values, then build a masked copy that analysts can use.

This is pseudonymisation, not anonymisation: whoever holds the key can rebuild the tokens, so under GDPR
the masked copy still counts as personal data and still needs access control.
"""
import hashlib
import hmac
import os
import sqlite3

import pandas as pd
import yaml

from settings import AS_OF, CONFIG, DB_PATH, PRIMARY_KEYS, REPORTS

# Demo key so the project runs anywhere. A real deployment sets MASKING_KEY from a secret store.
KEY = os.environ.get("MASKING_KEY", "demo-key-for-synthetic-data-only").encode()
MIN_GROUP = 10                 # every combination of age band, country and signup year must cover 10+ people
QUASI = ["age_band", "country", "signup_year"]
VALUE_PATTERNS = {"email address": r"[^@\s]+@[^@\s]+\.[a-z]{2,}", "phone number": r"\+\d{10,14}", "national ID": r"[A-Z]{3}-\d{8}",
                  "person name": r"[A-Z][A-Za-z]+ [A-Z][A-Za-z]+"}
BANDS = [0, 25, 35, 45, 55, 65, 200]
BAND_NAMES = ["18-24", "25-34", "35-44", "45-54", "55-64", "65+"]


def load_catalog():
    return yaml.safe_load((CONFIG / "catalog.yml").read_text())


def detect_personal_data(tables):
    """Flag a column if most of its values look personal. Country names also look like names, so few distinct values = not a name."""
    found = []
    for table, d in tables.items():
        for col in d.columns:
            v = d[col].dropna().astype(str)
            kind = next((k for k, p in VALUE_PATTERNS.items() if v.str.fullmatch(p).mean() > .5), None)
            if kind == "person name" and v.nunique() < 50:
                kind = None
            if "birth" in col:
                kind = "birth date"
            if kind:
                found.append({"table": table, "column": col, "detected_as": kind})
    return pd.DataFrame(found)


def token(value):
    return None if pd.isna(value) else hmac.new(KEY, str(value).encode(), hashlib.sha256).hexdigest()[:16]


def mask_table(d, columns):
    out = pd.DataFrame(index=d.index)
    for col, (_, _, method, _) in columns.items():
        if method == "keep":
            out[col] = d[col]
        elif method == "token":
            out[col.replace("_id", "_token")] = d[col].map(token)
        elif method == "month":
            out[col.replace("_date", "").replace("_ts", "") + "_month"] = d[col].str[:7]
        elif method == "age_band":
            age = (pd.Timestamp(AS_OF) - pd.to_datetime(d[col])).dt.days / 365.25
            out["age_band"] = pd.cut(age.where(age.between(18, 110)), BANDS, right=False, labels=BAND_NAMES).astype(object).fillna("unknown")
        elif method != "drop":
            raise ValueError(f"unknown masking method '{method}' for {col}")
    return out


def group_sizes(m):
    return m.groupby(QUASI)["customer_token"].transform("size")


def protect_small_groups(m):
    """Hide details until nobody stands out: first the age band, then the country, then the row itself."""
    m = m.assign(signup_year=m.signup_month.str[:4]).drop(columns="signup_month")
    before = int(group_sizes(m).min())
    touched = pd.Series(False, index=m.index)
    for col in ("age_band", "country"):
        small = group_sizes(m) < MIN_GROUP
        touched |= small
        m.loc[small, col] = "hidden"
    small = group_sizes(m) < MIN_GROUP
    return m[~small], before, int(touched.sum()), int(small.sum())


if __name__ == "__main__":
    con = sqlite3.connect(DB_PATH)
    catalog = load_catalog()["tables"]
    raw = {t: pd.read_sql(f"SELECT * FROM {t}", con) for t in PRIMARY_KEYS}
    found = detect_personal_data(raw)
    found.to_csv(REPORTS / "personal_data_found.csv", index=False)

    for table in ("customers", "accounts", "transactions", "loans"):
        masked = mask_table(pd.read_sql(f"SELECT * FROM trusted_{table}", con), catalog[table]["columns"])
        if table == "customers":
            masked, before, hidden, removed = protect_small_groups(masked)
            masked.head(200).to_csv(REPORTS / "masked_customers_sample.csv", index=False)
            summary = {"personal_columns_found": len(found), "smallest_group_before": before, "smallest_group_after": int(group_sizes(masked).min()),
                       "customers_with_hidden_details": hidden, "customers_removed": removed, "customers_in_masked_copy": len(masked)}
            pd.DataFrame([summary]).to_csv(REPORTS / "privacy_summary.csv", index=False)
            print(found.to_string(index=False)); print(summary)
        masked.to_sql(f"masked_{table}", con, if_exists="replace", index=False)
