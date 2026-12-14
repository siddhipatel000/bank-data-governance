"""Rules engine: read config/rules.yml, find every failing record, and score each table.

Table score = average pass rate of its rules, weighted by severity (critical 3, major 2, minor 1).
Scores for data this size sit close to 100, so each rule is also judged against its own target.
"""
import sqlite3

import pandas as pd
import yaml

from settings import CONFIG, DB_PATH, MONTH_COLUMN, PRIMARY_KEYS, REPORTS

WEIGHT = {"critical": 3, "major": 2, "minor": 1}


def load_rules():
    return yaml.safe_load((CONFIG / "rules.yml").read_text())


def failing_ids(rule, tables, con):
    """Return (ids that fail, number of records the rule applies to)."""
    table, col, pk = rule["table"], rule["column"], PRIMARY_KEYS[rule["table"]]
    d = tables[table]
    if "where" in rule:
        d = d[d[pk].isin(pd.read_sql(f"SELECT {pk} FROM {table} WHERE {rule['where']}", con)[pk])]
    applies, v, kind = len(d), d[col], rule["check"]
    if kind == "sql":
        if "applies" in rule:
            applies = con.execute(rule["applies"]).fetchone()[0]
        return pd.read_sql(rule["sql"], con)["id"].drop_duplicates(), applies
    # blank values are the job of the not_null rules, so other checks skip them
    if kind == "not_null":
        bad = v.isna()
    elif kind == "regex":
        bad = v.notna() & ~v.astype(str).str.fullmatch(rule["pattern"])
    elif kind == "allowed":
        bad = v.notna() & ~v.isin(rule["values"])
    elif kind == "range":
        bad = v.notna() & ((v < rule["min"] if "min" in rule else False) | (v > rule["max"] if "max" in rule else False))
    elif kind == "unique":
        bad = v.notna() & v.duplicated(keep="first")      # the first record is kept, later copies fail
    elif kind == "foreign_key":
        bad = ~v.isin(tables[rule["parent"]][PRIMARY_KEYS[rule["parent"]]])
    else:
        raise ValueError(f"{rule['id']}: unknown check '{kind}'")
    return d.loc[bad, pk], applies


def run(con, rules):
    tables = {t: pd.read_sql(f"SELECT * FROM {t}", con) for t in PRIMARY_KEYS}
    results, issues = [], []
    for r in rules:
        ids, applies = failing_ids(r, tables, con)
        rate = 100 * (1 - len(ids) / applies)
        results.append({"rule_id": r["id"], "table": r["table"], "column": r["column"], "rule": r["name"], "dimension": r["dimension"],
                        "severity": r["severity"], "owner": r["owner"], "action": r["action"], "records_checked": applies,
                        "failed": len(ids), "pass_rate_pct": round(rate, 2), "target_pct": r["target"], "meets_target": rate >= r["target"]})
        issues.append(pd.DataFrame({"rule_id": r["id"], "table": r["table"], "column": r["column"], "record_id": ids.values,
                                    "severity": r["severity"], "owner": r["owner"], "action": r["action"]}))
    return pd.DataFrame(results), pd.concat(issues, ignore_index=True), tables


def score(results, by):
    d = results.assign(w=results.severity.map(WEIGHT))
    d["wp"] = d.w * d.pass_rate_pct
    g = d.groupby(by)
    return pd.DataFrame({"score": (g.wp.sum() / g.w.sum()).round(2), "rules": g.size(), "rules_below_target": g.meets_target.agg(lambda s: int((~s).sum())),
                         "failed_checks": g.failed.sum()}).reset_index()


def monthly(issues, tables):
    """Share of records that fail at least one rule, by the month the record arrived (2025)."""
    rows = []
    for table, col in MONTH_COLUMN.items():
        d = tables[table][[PRIMARY_KEYS[table], col]].copy()
        d["month"] = d[col].str[:7]
        d["bad"] = d[PRIMARY_KEYS[table]].isin(issues.loc[issues.table == table, "record_id"])
        m = d[d.month.between("2025-01", "2025-12")].groupby("month").bad.agg(["size", "sum"]).reset_index()
        rows.append(m.assign(table=table, pct_with_issue=(100 * m["sum"] / m["size"]).round(2)).rename(columns={"size": "records", "sum": "with_issue"}))
    return pd.concat(rows)[["table", "month", "records", "with_issue", "pct_with_issue"]]


def rules_by_month(issues, tables):
    """Failures per rule and month of 2025. A sudden jump usually points to a root cause."""
    rows = []
    for table, col in MONTH_COLUMN.items():
        d = tables[table].set_index(PRIMARY_KEYS[table])[col].str[:7]
        d = d[d.between("2025-01", "2025-12")]
        total = d.value_counts()
        for rule_id, g in issues[issues.table == table].groupby("rule_id"):
            n = g.record_id.map(d).value_counts().reindex(sorted(total.index), fill_value=0)
            rows.append(pd.DataFrame({"rule_id": rule_id, "month": n.index, "failed": n.values,
                                      "failed_pct": (100 * n / total.reindex(n.index)).round(2).values}))
    return pd.concat(rows)


if __name__ == "__main__":
    con = sqlite3.connect(DB_PATH)
    results, issues, tables = run(con, load_rules())
    results.to_csv(REPORTS / "rule_results.csv", index=False)
    issues.to_csv(REPORTS / "issue_log.csv", index=False)
    score(results, "table").to_csv(REPORTS / "score_by_table.csv", index=False)
    score(results, "dimension").to_csv(REPORTS / "score_by_dimension.csv", index=False)
    score(results, "owner").sort_values("failed_checks", ascending=False).to_csv(REPORTS / "score_by_owner.csv", index=False)
    monthly(issues, tables).to_csv(REPORTS / "quality_by_month.csv", index=False)
    rules_by_month(issues, tables).to_csv(REPORTS / "rule_failures_by_month.csv", index=False)
    pd.set_option("display.width", 220)
    print(results[["rule_id", "rule", "failed", "pass_rate_pct", "target_pct", "meets_target"]].to_string(index=False))
    print(score(results, "table").to_string(index=False))
