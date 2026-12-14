"""Shared paths and settings."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
ANSWER_KEY = ROOT / "data" / "answer_key"     # read ONLY by evaluate.py, never by the rules or the cleaning
DB_PATH = ROOT / "data" / "bank.db"
CONFIG = ROOT / "config"
DOCS = ROOT / "docs"
OUT = ROOT / "output"
REPORTS = OUT / "reports"

SEED = 11
AS_OF = "2025-12-31"
FX_TO_USD = {"USD": 1.0, "EUR": 1.10, "GBP": 1.28}      # fixed reporting rates
PRIMARY_KEYS = {"customers": "customer_id", "accounts": "account_id", "transactions": "txn_id",
                "loans": "loan_id", "crm_contacts": "customer_id"}
# which month a record belongs to when quality is tracked over time
MONTH_COLUMN = {"customers": "signup_date", "accounts": "opened_date", "transactions": "load_date", "loans": "start_date"}

for p in (RAW, ANSWER_KEY, DOCS, REPORTS):
    p.mkdir(parents=True, exist_ok=True)
