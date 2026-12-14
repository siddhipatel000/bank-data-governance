"""Create a fictional digital bank's data, then damage it on purpose.

Step 1 builds clean tables. Step 2 plants 26 kinds of error and writes each one to an answer key.
Some are easy to spot (a blank email), some are hard, and some look perfectly valid (a birth year
that is off by one). The data also contains unusual but CORRECT records, such as twins and large
house-sale deposits, so the rules can raise false alarms as they would in real life.
"""
import json

import numpy as np
import pandas as pd

from kpis import management_report
from settings import ANSWER_KEY, RAW, SEED

rng = np.random.default_rng(SEED)
FIRST = "Ava Liam Noah Emma Mia Lucas Zara Omar Priya Arjun Chen Mei Sofia Mateo Lena Jonas Aisha Yusuf Nina Ivan Ruth Samuel Grace Daniel".split()
LAST = "Archer Bello Costa Dunn Evans Fischer Garcia Haddad Ito Jones Khan Lopez Moreau Novak Okafor Patel Quinn Rossi Singh Turner Ueda Vogel Walsh Young".split()
COUNTRIES = {"United Kingdom": .38, "Germany": .22, "France": .18, "Spain": .12, "Ireland": .10}
VARIANTS = {"United Kingdom": ["UK", "U.K.", "united kingdom", "Great Britain"], "Germany": ["DE", "germany", "Deutschland"],
            "France": ["FR", "france"], "Spain": ["ES", "Espana"], "Ireland": ["IE", "ireland"]}
CURRENCY = {"United Kingdom": "GBP"}
DAY = pd.Timedelta(days=1)
N_CUST, N_TXN, N_LOAN = 8000, 60000, 2500


def days(start, end, n):
    start, end = pd.Timestamp(start), pd.Timestamp(end)
    return start + pd.to_timedelta(rng.integers(0, (end - start).days + 1, n), unit="D")


def clean_tables():
    n = N_CUST
    cid = np.array([f"C{i:06d}" for i in range(1, n + 1)])
    first, last = rng.choice(FIRST, n), rng.choice(LAST, n)
    signup = days("2023-01-01", "2025-12-20", n)
    cust = pd.DataFrame({
        "customer_id": cid, "full_name": [f"{a} {b}" for a, b in zip(first, last)],
        "email": [f"{a}.{b}{i}@example.com".lower() for i, (a, b) in enumerate(zip(first, last), 1)],
        "phone": [f"+9990{x:08d}" for x in rng.choice(10**8, n, replace=False)],
        "national_id": [f"SYN-{x:08d}" for x in rng.choice(10**8, n, replace=False)],
        "date_of_birth": days("1945-01-01", "2006-12-31", n),
        "country": rng.choice(list(COUNTRIES), n, p=list(COUNTRIES.values())),
        "kyc_status": rng.choice(["verified", "pending"], n, p=[.94, .06]), "signup_date": signup})
    cust["kyc_date"] = (cust.signup_date + pd.to_timedelta(rng.integers(0, 6, n), unit="D")).where(cust.kyc_status == "verified")
    # correct but unusual: twins who share a birthday and a family phone number
    for i in range(0, 32, 2):
        cust.loc[i + 1, ["date_of_birth", "phone"]] = cust.loc[i, ["date_of_birth", "phone"]].values

    m = 11000
    owner = np.r_[np.arange(n), rng.integers(0, n, m - n)]
    acc = pd.DataFrame({"account_id": [f"A{i:06d}" for i in range(1, m + 1)], "customer_id": cid[owner],
                        "account_type": rng.choice(["current", "savings"], m, p=[.7, .3]),
                        "currency": [CURRENCY.get(c, "EUR") for c in cust.country.values[owner]],
                        "opened_date": signup[owner] + pd.to_timedelta(rng.integers(0, 8, m), unit="D"),
                        "opening_balance": rng.lognormal(8, 1, m).round(2)})
    acc.loc[rng.random(m) < .08, "currency"] = "USD"

    a = rng.integers(0, m, N_TXN)
    lo = np.maximum(acc.opened_date.values[a], np.datetime64("2025-01-01"))
    span = (np.datetime64("2025-12-31") - lo) / np.timedelta64(1, "s")
    ts = pd.DatetimeIndex(lo + (rng.random(N_TXN) * span).astype("timedelta64[s]")).sort_values()
    # sorting keeps ids in time order; pick accounts that were open on that day
    opened = acc.opened_date.values
    for _ in range(200):
        bad = opened[a] > ts.values
        if not bad.any():
            break
        a[bad] = rng.integers(0, m, bad.sum())
    ok = opened[a] <= ts.values
    a, ts = a[ok], ts[ok]
    k = len(a)
    kind = rng.choice(["deposit", "withdrawal", "card", "transfer_out"], k, p=[.25, .12, .48, .15])
    median = pd.Series(kind).map({"deposit": 800, "withdrawal": 120, "card": 35, "transfer_out": 300}).values
    amount = np.maximum(median * rng.lognormal(0, .8, k), 1).round(2)
    big = np.flatnonzero((kind == "deposit") & (rng.random(k) < .002))       # correct: house sales, inheritances
    amount[big] = (amount[big] * rng.uniform(50, 120, len(big))).round(2)
    tx = pd.DataFrame({"txn_id": [f"T{i:07d}" for i in range(1, k + 1)], "account_id": acc.account_id.values[a], "txn_ts": ts,
                       "txn_type": kind, "amount": amount,
                       "merchant_category": np.where(kind == "card", rng.choice(["grocery", "travel", "dining", "retail", "utilities"], k), None)})
    tx["load_date"] = (tx.txn_ts.dt.normalize() + pd.to_timedelta(rng.integers(0, 3, k), unit="D")).clip(upper=pd.Timestamp("2025-12-31"))
    signed = tx.amount.where(tx.txn_type == "deposit", -tx.amount)
    acc["balance"] = (acc.opening_balance + signed.groupby(tx.account_id).sum().reindex(acc.account_id).fillna(0).values).round(2)

    principal = (rng.lognormal(9.4, .7, N_LOAN)).round(-2).clip(1000)
    closed = rng.random(N_LOAN) < .25
    o = rng.integers(0, n, N_LOAN)
    loans = pd.DataFrame({"loan_id": [f"L{i:05d}" for i in range(1, N_LOAN + 1)], "customer_id": cid[o], "principal": principal,
                          "interest_rate": rng.normal(7.5, 2, N_LOAN).clip(2, 18).round(2), "status": np.where(closed, "closed", "active"),
                          "start_date": pd.Series(signup[o] + pd.to_timedelta(rng.integers(10, 400, N_LOAN), unit="D")).clip(upper=pd.Timestamp("2025-12-28")),
                          "outstanding": np.where(closed, 0, (principal * rng.uniform(.1, 1, N_LOAN)).round(2))})

    crm = cust.loc[rng.random(n) < .70, ["customer_id", "email", "phone"]].copy()
    stale = crm.index[rng.random(len(crm)) < .006]        # correct in the bank, out of date in the CRM
    crm.loc[stale, "email"] = [f"old.address{i}@example.com" for i in stale]
    return {"customers": cust, "accounts": acc, "transactions": tx, "loans": loans, "crm_contacts": crm}


class Planter:
    """Changes values and writes each change to the answer key. A record gets at most one error."""

    def __init__(self, tables, keys):
        self.t, self.keys, self.log = tables, keys, []
        self.used = {k: set() for k in tables}

    def pick(self, table, rate, mask=None):
        d = self.t[table]
        pool = d.index if mask is None else d.index[mask]
        pool = np.array([i for i in pool if i not in self.used[table]])
        rate = np.asarray(rate)[pool] if np.ndim(rate) else rate
        idx = pool[rng.random(len(pool)) < rate]
        self.used[table].update(idx)
        return idx

    def note(self, table, idx, column, kind):
        d = self.t[table].loc[idx]
        self.log += [{"table": table, "record_id": p, "column": column, "error_type": kind, "true_value": v}
                     for p, v in zip(d[self.keys[table]], d[column])]

    def set(self, table, kind, column, rate, new, mask=None):
        idx = self.pick(table, rate, mask)
        self.note(table, idx, column, kind)
        self.t[table].loc[idx, column] = new(self.t[table].loc[idx])

    def append(self, table, rows, column, kind):
        start = len(self.t[table])
        rows.index = range(start, start + len(rows))
        self.t[table] = pd.concat([self.t[table], rows])
        self.used[table].update(rows.index)
        self.note(table, rows.index, column, kind)


def damage(t):
    p = Planter(t, {"customers": "customer_id", "accounts": "account_id", "transactions": "txn_id", "loans": "loan_id", "crm_contacts": "customer_id"})
    c = t["customers"]
    p.set("customers", "missing email", "email", .015, lambda d: None)
    p.set("customers", "broken email format", "email", .010, lambda d: d.email.str.replace("@", "", regex=False))
    p.set("customers", "mistyped but valid email", "email", .008, lambda d: d.email.str.replace("example.com", "exmaple.com"))
    # root cause 1: the new mobile app released in July 2025 made the birth date optional
    p.set("customers", "missing birth date", "date_of_birth", np.where(c.signup_date >= "2025-07-01", .09, .008), lambda d: pd.NaT)
    p.set("customers", "impossible birth date", "date_of_birth", .004, lambda d: d.date_of_birth + pd.DateOffset(years=100))
    p.set("customers", "birth year off by one", "date_of_birth", .005, lambda d: d.date_of_birth - pd.DateOffset(years=1))
    p.set("customers", "non-standard country", "country", .05, lambda d: [rng.choice(VARIANTS[x]) for x in d.country])
    p.set("customers", "verified without a check date", "kyc_date", .006, lambda d: pd.NaT, c.kyc_status == "verified")
    for kind, rate, col in [("duplicate customer, same ID number", .010, "national_id"), ("duplicate customer, new ID number", .006, "phone")]:
        rows = c.loc[p.pick("customers", rate)].copy()
        s = len(p.t["customers"])
        rows["customer_id"] = [f"C{i:06d}" for i in range(s + 1, s + len(rows) + 1)]
        rows["full_name"] = rows.full_name.str.upper()
        rows["email"] = [f"dup{i}@example.com" for i in range(s, s + len(rows))]
        if col == "phone":
            rows["national_id"] = [f"SYN-9{x:07d}" for x in rng.choice(10**7, len(rows), replace=False)]
        else:
            rows["phone"] = [f"+9991{x:08d}" for x in rng.choice(10**8, len(rows), replace=False)]
        p.append("customers", rows, col, kind)

    p.set("accounts", "account without a customer", "customer_id", .005, lambda d: [f"C9{i:05d}" for i in range(len(d))])
    p.set("accounts", "invalid currency code", "currency", .008, lambda d: d.currency.map({"USD": "US$", "EUR": "Euro", "GBP": "STG"}))
    p.set("accounts", "opened before signup", "opened_date", .004, lambda d: d.opened_date - 400 * DAY)
    p.set("accounts", "wrong balance", "balance", .010, lambda d: (d.balance + rng.choice([-1, 1], len(d)) * rng.lognormal(4, 2, len(d))).round(2))

    x = t["transactions"]
    p.set("transactions", "transaction without an account", "account_id", .003, lambda d: [f"A9{i:05d}" for i in range(len(d))])
    p.set("transactions", "negative amount", "amount", .002, lambda d: -d.amount)
    p.set("transactions", "decimal point shifted", "amount", .0015, lambda d: d.amount * 100)
    p.set("transactions", "wrong but normal amount", "amount", .001, lambda d: (d.amount * rng.uniform(1.1, 1.9, len(d))).round(2))
    p.set("transactions", "future date", "txn_ts", .001, lambda d: d.txn_ts + 400 * DAY)
    # root cause 2: the overnight load job kept failing in September 2025
    late = np.where(x.txn_ts.dt.month == 9, .12, .008)
    p.set("transactions", "late load", "load_date", late, lambda d: d.load_date + pd.to_timedelta(rng.integers(4, 15, len(d)), unit="D"), x.txn_ts < "2025-12-10")
    p.set("transactions", "missing merchant category", "merchant_category", .012, lambda d: None, x.txn_type == "card")
    # root cause 3: the transaction file for 14-16 October was loaded twice
    rows = x.loc[p.pick("transactions", .95, x.txn_ts.between("2025-10-14", "2025-10-17"))].copy()
    s = len(p.t["transactions"])
    rows["txn_id"] = [f"T{i:07d}" for i in range(s + 1, s + len(rows) + 1)]
    p.append("transactions", rows, "txn_id", "transaction loaded twice")

    p.set("loans", "loan without a customer", "customer_id", .006, lambda d: [f"C8{i:05d}" for i in range(len(d))])
    p.set("loans", "rate stored as a fraction", "interest_rate", .025, lambda d: (d.interest_rate / 100).round(4))
    p.set("loans", "owes more than was borrowed", "outstanding", .012, lambda d: d.principal * 10, t["loans"].status == "active")
    p.set("loans", "closed but still owing", "outstanding", .020, lambda d: (d.principal * .3).round(2), t["loans"].status == "closed")
    return p.t, pd.DataFrame(p.log)


if __name__ == "__main__":
    tables = clean_tables()
    truth = management_report(*[tables[k] for k in ["customers", "accounts", "transactions", "loans"]])
    tables, key = damage(tables)
    for name, d in tables.items():
        d.to_csv(RAW / f"{name}.csv", index=False)
        print(f"{name}: {len(d):,} rows")
    key.to_csv(ANSWER_KEY / "planted_errors.csv", index=False)
    (ANSWER_KEY / "true_report.json").write_text(json.dumps(truth, indent=2))
    print(f"planted {len(key):,} errors of {key.error_type.nunique()} kinds")
