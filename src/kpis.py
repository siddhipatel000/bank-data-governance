"""The bank's management report. The same code runs on true, raw and cleaned data so results are comparable."""
import pandas as pd

from settings import AS_OF, FX_TO_USD


def management_report(customers, accounts, transactions, loans):
    t = transactions.merge(accounts[["account_id", "currency"]], on="account_id", how="left")
    ts = pd.to_datetime(t.txn_ts)
    usd = t.amount * t.currency.map(FX_TO_USD)          # an unknown currency cannot be converted and drops out
    age = (pd.Timestamp(AS_OF) - pd.to_datetime(customers.date_of_birth)).dt.days / 365.25
    return {
        "Customers": float(len(customers)),
        "UK customers": float((customers.country == "United Kingdom").sum()),
        "Average customer age": float(age.mean()),
        "Transaction volume 2025 (USD)": float(usd[ts.dt.year == 2025].sum()),
        "Average loan rate (%)": float(loans.interest_rate.mean()),
        "Outstanding loans (USD)": float(loans.outstanding.sum()),
    }
