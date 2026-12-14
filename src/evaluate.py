"""Compare the rules with the answer key: how many planted errors were caught, and how many alarms were false?

An error counts as caught only if a rule flags the right record AND the right column.
Alarms that match no planted error fall into two groups:
  * knock-on     the account balance does not add up because one of its transactions is wrong (a real problem, found indirectly)
  * false alarm  the record is actually correct
"""
import json

import pandas as pd

from settings import ANSWER_KEY, RAW, REPORTS

KEY = ["table", "record_id", "column"]


def evaluate(planted, issues, transactions):
    flagged = issues.drop_duplicates(KEY)
    caught = planted.merge(flagged[KEY], on=KEY, how="left", indicator=True)._merge.eq("both")
    by_type = planted.assign(caught=caught.values).groupby(["table", "error_type"]).caught.agg(planted="size", caught="sum").reset_index()
    by_type["caught_pct"] = (100 * by_type.caught / by_type.planted).round(1)

    extra = issues.merge(planted[KEY], on=KEY, how="left", indicator=True)
    extra = extra[extra._merge == "left_only"].drop(columns="_merge")
    # accounts touched by a bad transaction: their balance cannot add up
    damaged = planted[(planted.table == "transactions") & planted.error_type.isin(
        ["negative amount", "decimal point shifted", "wrong but normal amount", "transaction loaded twice"])]
    touched = set(transactions.loc[transactions.txn_id.isin(damaged.record_id), "account_id"])
    touched |= set(planted.loc[planted.error_type == "transaction without an account", "true_value"])
    knock_on = (extra.rule_id == "ACC-04") & extra.record_id.isin(touched)
    return by_type, extra, knock_on


if __name__ == "__main__":
    planted = pd.read_csv(ANSWER_KEY / "planted_errors.csv")
    truth = json.loads((ANSWER_KEY / "true_report.json").read_text())
    issues = pd.read_csv(REPORTS / "issue_log.csv")
    by_type, extra, knock_on = evaluate(planted, issues, pd.read_csv(RAW / "transactions.csv"))
    by_type.sort_values("caught_pct").to_csv(REPORTS / "catch_rate_by_error.csv", index=False)
    print(by_type.sort_values("caught_pct").to_string(index=False))
    summary = {"planted": len(planted), "caught": int(by_type.caught.sum()), "caught_pct": round(100 * by_type.caught.sum() / len(planted), 1),
               "error_kinds": len(by_type), "kinds_caught_99pct": int((by_type.caught_pct >= 99).sum()), "alarms": len(issues),
               "knock_on_alarms": int(knock_on.sum()), "false_alarms": int((~knock_on).sum()),
               "correct_alarms_pct": round(100 * (1 - (~knock_on).sum() / len(issues)), 1)}
    pd.DataFrame([summary]).to_csv(REPORTS / "catch_rate_summary.csv", index=False)
    extra[~knock_on].groupby("rule_id").size().rename("false_alarms").reset_index().to_csv(REPORTS / "false_alarms.csv", index=False)
    print(summary, extra[~knock_on].groupby("rule_id").size().to_dict())

    # did the automatic corrections restore the true value?
    fixes = pd.read_csv(REPORTS / "fix_log.csv").merge(planted, on=KEY, how="left")
    same = fixes.new_value.astype(str).eq(fixes.true_value.astype(str))
    num = pd.to_numeric(fixes.new_value, errors="coerce") - pd.to_numeric(fixes.true_value, errors="coerce")
    fixes["right"] = same | (num.abs() < 0.011)
    acc = fixes.groupby("rule_id").right.agg(corrections="size", right="sum").reset_index()
    acc.to_csv(REPORTS / "correction_accuracy.csv", index=False)
    print(acc.to_string(index=False))

    ba = pd.read_csv(REPORTS / "report_before_after.csv")
    ba["true_value"] = ba.metric.map(truth)
    for k in ("raw_data", "cleaned_data"):
        ba[k.replace("data", "error_pct")] = (100 * (ba[k] / ba.true_value - 1)).round(2)
    ba.round(2).to_csv(REPORTS / "report_accuracy.csv", index=False)
    print(ba.round(2).to_string(index=False))
