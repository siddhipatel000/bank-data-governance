"""Build the trusted copy of the data, using only the rule results. It never sees the answer key.

Safe corrections are applied automatically and logged. Suspicious amounts are checked against the account
balance, which is independent evidence: if dividing by 100 (or flipping the sign) makes the balance add up,
the amount is corrected; if the balance already adds up, the large payment is genuine and stays. Records marked "quarantine" are kept out of
reports until their owner decides. Anything that needs a human stays in, on the owner's review list.
"""
import sqlite3

import pandas as pd

from kpis import management_report
from quality_engine import load_rules, run
from settings import DB_PATH, PRIMARY_KEYS, REPORTS

COUNTRY = {"uk": "United Kingdom", "u.k.": "United Kingdom", "united kingdom": "United Kingdom", "great britain": "United Kingdom",
           "de": "Germany", "germany": "Germany", "deutschland": "Germany", "fr": "France", "france": "France",
           "es": "Spain", "espana": "Spain", "ie": "Ireland", "ireland": "Ireland"}
CURRENCY = {"US$": "USD", "Euro": "EUR", "STG": "GBP"}


def balance_gap(accounts, transactions):
    """Stated balance minus (opening balance + transactions), per account. Zero means the books agree."""
    signed = transactions.amount.where(transactions.txn_type == "deposit", -transactions.amount)
    net = signed.groupby(transactions.account_id).sum()
    a = accounts.set_index("account_id")
    return a.balance - a.opening_balance - net.reindex(a.index).fillna(0)


def check_amounts(t, issues):
    """Decide each suspicious amount: 'corrected', 'confirmed genuine' or 'unresolved'."""
    suspects = issues[(issues.action == "verify") & issues.record_id.isin(t["transactions"].txn_id)]
    d = t["transactions"].merge(suspects[["record_id", "rule_id"]], left_on="txn_id", right_on="record_id").drop(columns="record_id")
    d["gap"] = d.account_id.map(balance_gap(t["accounts"], t["transactions"]))
    d["proposed"] = (d.amount / 100).round(2).where(d.rule_id == "TXN-03", -d.amount)
    change = (d.proposed - d.amount) * d.txn_type.map(lambda k: 1 if k == "deposit" else -1)
    d["decision"] = "unresolved"
    d.loc[(d.gap.abs() <= 1) & (d.rule_id == "TXN-03"), "decision"] = "confirmed genuine"
    d.loc[(d.gap - change).abs() <= 1, "decision"] = "corrected"
    return d


def clean(tables, issues):
    t = {k: v.copy() for k, v in tables.items()}
    log = []

    def fix(rule_id, new_values):
        ids = issues.loc[issues.rule_id == rule_id, ["table", "column", "record_id"]]
        if ids.empty:
            return
        table, col, pk = ids.table.iloc[0], ids.column.iloc[0], PRIMARY_KEYS[ids.table.iloc[0]]
        d = t[table]
        mask = d[pk].isin(ids.record_id)
        new = new_values(d[mask])
        done = new.notna()                        # no safe correction available: leave the value alone
        log.append(pd.DataFrame({"rule_id": rule_id, "table": table, "column": col, "record_id": d.loc[new.index[done], pk],
                                 "old_value": d.loc[new.index[done], col], "new_value": new[done]}))
        d.loc[new.index[done], col] = new[done]

    crm_email = t["crm_contacts"].set_index("customer_id").email
    for rule in ("CUS-01", "CUS-02"):
        fix(rule, lambda d: d.customer_id.map(crm_email))
    fix("CUS-06", lambda d: d.country.str.lower().map(COUNTRY))
    fix("ACC-02", lambda d: d.currency.map(CURRENCY))
    fix("LOA-02", lambda d: (d.interest_rate * 100).round(2).where(d.interest_rate < 0.5))
    fix("LOA-04", lambda d: pd.Series(0.0, index=d.index))

    quarantined = issues[issues.action == "quarantine"].drop_duplicates(["table", "record_id"])
    for table, g in quarantined.groupby("table"):
        t[table] = t[table][~t[table][PRIMARY_KEYS[table]].isin(g.record_id)]

    amounts = check_amounts(t, issues)              # after double-loaded rows are gone, so balances are meaningful
    ok = amounts[amounts.decision == "corrected"]
    log.append(pd.DataFrame({"rule_id": ok.rule_id, "table": "transactions", "column": "amount", "record_id": ok.txn_id,
                             "old_value": ok.amount, "new_value": ok.proposed}))
    tx = t["transactions"]
    tx["amount"] = tx.txn_id.map(ok.set_index("txn_id").proposed).fillna(tx.amount)
    unresolved = amounts.loc[amounts.decision == "unresolved", "txn_id"]
    t["transactions"] = tx[~tx.txn_id.isin(unresolved)]
    quarantined = pd.concat([quarantined, issues[(issues.action == "verify") & issues.record_id.isin(unresolved)]])
    return t, pd.concat(log, ignore_index=True), quarantined, amounts


if __name__ == "__main__":
    con = sqlite3.connect(DB_PATH)
    _, issues, tables = run(con, load_rules())
    cleaned, log, quarantined, amounts = clean(tables, issues)
    cleaned["customers"].to_sql("trusted_customers", con, if_exists="replace", index=False)
    for name in ("accounts", "transactions", "loans"):
        cleaned[name].to_sql(f"trusted_{name}", con, if_exists="replace", index=False)
    amounts.decision.value_counts().rename_axis("decision").reset_index(name="transactions").to_csv(
        REPORTS / "suspicious_amount_decisions.csv", index=False)
    log.to_csv(REPORTS / "fix_log.csv", index=False)
    quarantined.to_csv(REPORTS / "quarantine.csv", index=False)
    names = ["customers", "accounts", "transactions", "loans"]
    before, after = (management_report(*[x[k] for k in names]) for x in (tables, cleaned))
    pd.DataFrame({"metric": before.keys(), "raw_data": before.values(), "cleaned_data": after.values()}).to_csv(
        REPORTS / "report_before_after.csv", index=False)
    print(amounts.groupby(["rule_id", "decision"]).size().to_string())
    print(f"{len(log):,} values corrected, {len(quarantined):,} records quarantined")
