"""Do the rules work on tiny examples, and do they reach the expected catch rate on the full data?"""
import sqlite3
from pathlib import Path

import pandas as pd
import pytest

from clean import check_amounts
from quality_engine import failing_ids, load_rules, score

SRC = Path(__file__).resolve().parents[1] / "src"


@pytest.mark.parametrize("rule, failing", [
    ({"check": "not_null"}, ["3"]),
    ({"check": "regex", "pattern": r"[a-z]+@x\.com"}, ["2"]),
    ({"check": "allowed", "values": ["a@x.com"]}, ["2", "4"]),
    ({"check": "unique"}, ["5"]),
])
def test_each_check_flags_only_the_bad_rows(rule, failing):
    d = pd.DataFrame({"customer_id": list("12345"), "email": ["a@x.com", "broken", None, "b@x.com", "a@x.com"]})
    ids, applies = failing_ids({"id": "T", "table": "customers", "column": "email", **rule}, {"customers": d}, sqlite3.connect(":memory:"))
    assert list(ids) == failing and applies == 5


def test_unknown_check_is_rejected():
    with pytest.raises(ValueError):
        failing_ids({"id": "T", "table": "customers", "column": "customer_id", "check": "typo"}, {"customers": pd.DataFrame({"customer_id": ["1"]})}, None)


def test_every_rule_has_an_owner_and_a_target():
    rules = load_rules()
    assert len({r["id"] for r in rules}) == len(rules)
    for r in rules:
        assert r["owner"] and 0 < r["target"] <= 100 and r["action"] in {"fix", "verify", "quarantine", "review"}


def test_critical_rules_count_three_times_as_much_as_minor():
    d = pd.DataFrame({"table": "t", "severity": ["critical", "minor"], "pass_rate_pct": [80.0, 100.0], "meets_target": [False, True], "failed": [1, 0]})
    assert score(d, "table").score.iloc[0] == 85


def test_balance_decides_what_happens_to_a_suspicious_amount():
    accounts = pd.DataFrame({"account_id": ["A", "B", "C"], "opening_balance": [0.0, 0.0, 0.0], "balance": [50.0, 9000.0, 1.0]})
    tx = pd.DataFrame({"txn_id": ["1", "2", "3"], "account_id": ["A", "B", "C"], "txn_type": "deposit", "amount": [5000.0, 9000.0, 7000.0]})
    issues = pd.DataFrame({"record_id": ["1", "2", "3"], "rule_id": "TXN-03", "action": "verify"})
    out = check_amounts({"accounts": accounts, "transactions": tx}, issues).set_index("txn_id")
    assert out.decision.to_dict() == {"1": "corrected", "2": "confirmed genuine", "3": "unresolved"}
    assert out.proposed["1"] == 50


def test_only_evaluate_reads_the_answer_key():
    readers = {p.name for p in SRC.glob("*.py") if "ANSWER_KEY" in p.read_text()}
    assert readers == {"settings.py", "generate_data.py", "evaluate.py"}


def test_catch_rate_and_false_alarms(report):
    s = report("catch_rate_summary").iloc[0]
    assert s.caught_pct > 95 and s.correct_alarms_pct > 97


def test_automatic_corrections_are_right(report):
    c = report("correction_accuracy")
    assert c.right.sum() / c.corrections.sum() > .99


def test_cleaning_makes_every_report_number_more_accurate(report):
    a = report("report_accuracy")
    assert (a.cleaned_error_pct.abs() <= a.raw_error_pct.abs()).all() and a.cleaned_error_pct.abs().max() < 2
