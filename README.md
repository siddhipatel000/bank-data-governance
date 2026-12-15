# Bank Data Governance

![CI](https://github.com/siddhipatel000/bank-data-governance/actions/workflows/ci.yml/badge.svg)

A fictional digital bank does not trust its own reports. This project finds out **what is wrong with the data, how much it distorts the reports, why it broke and who should fix it**, and it protects customers' personal data along the way.

> All data is **synthetic**. The generator first builds clean tables, then plants 3,835 errors of 26 kinds and keeps an answer key. That makes it possible to measure how many errors the rules really catch. The rules and the cleaning never read the answer key, and a test checks this.

![How wrong the management report was](output/report_accuracy.png)

## Results

| Question | Answer |
|---|---|
| **How wrong were the reports?** | Outstanding loans were overstated by **18.2%** and yearly transaction volume by **11.4%**. After cleaning, all six report numbers are within **1%** of the truth. |
| **Where is the data broken?** | 23 of 24 rules are below target. The most common failure is an account balance that does not match its transactions (9.3% of accounts). |
| **Why did it break?** | Three root causes explain the jumps: a new app made birth date optional (July), the nightly load kept failing (September), and one transaction file was loaded twice (October). |
| **Who must fix it?** | Every rule has an owner. Data Engineering (1,529 failed checks) and Finance (1,028) come first. Many of Finance's failures are knock-on effects of bad transactions. |
| **Can the rules be trusted?** | They caught **96.2%** of planted errors. 72 of 4,688 alarms (1.5%) were false. |
| **Is personal data protected?** | All 7 columns with personal data were found by scanning the values. The masked customer copy has no names, contact details or ID numbers. |

![Root causes](output/root_causes.png)

**Dashboard:** [open the live dashboard](https://siddhipatel000.github.io/bank-data-governance/output/dashboard.html), or download [`output/dashboard.html`](output/dashboard.html) and open it in a browser. It includes every rule and a searchable data catalog.

## How it works

**1. Quality rules ([`config/rules.yml`](config/rules.yml)).** 24 rules cover completeness, validity, uniqueness, consistency, accuracy and timeliness. Each has an owner, a severity, a target and an action. Simple checks need one line of YAML, and complex ones use SQL.

**2. Cleaning (`src/clean.py`).** Safe corrections are automatic and logged: 888 values, of which 887 match the true value. 860 records that cannot be fixed safely are set aside for their owner.

**3. Using the balance as evidence.** A very large payment may be a typing error or a house sale. The first version removed them all, which pushed transaction volume 9% too *low*. Now each suspicious amount is checked against the account balance:
- the balance adds up only if the amount is divided by 100 (or its sign is flipped) → correct it
- the balance already adds up → the payment is genuine, keep it
- neither → set it aside

**4. Privacy (`src/privacy.py`).** Customer, account, loan and transaction numbers become keyed tokens, so masked tables still join. Birth dates become age bands. Details are hidden until every combination of age band, country and signup year covers at least 10 people.

**5. Catalog and lineage.** [`config/catalog.yml`](config/catalog.yml) describes every column, its owner and its sensitivity. The [data dictionary](docs/data_dictionary.md) and [lineage diagram](docs/lineage.md) are generated from it.

## What the rules miss

- **Wrong values that look normal:** none of the 42 birth years that are off by one, and none of the 72 wrong-but-plausible amounts, were flagged by a rule for that field. Such amounts do make the account balance fail, so they can be traced from there.
- **Mistyped but valid emails:** 60% are caught, because only customers who are also in the CRM can be cross-checked.
- **The catch rate is optimistic.** The same person designed the errors and the rules. Real data would contain surprises.
- **Masked is not anonymous.** Whoever holds the key can rebuild the tokens, and exact amounts are kept. The masked copy still needs access control. The key in the code is for this demo only; set `MASKING_KEY` to use your own.

## Run it

```bash
pip install -r requirements.txt pytest
python src/run_all.py
pytest
```

GitHub Actions runs the pipeline and all 17 tests on every push.

## Structure

```
config/    rules.yml (24 quality rules), catalog.yml (every column described)
src/       generate_data -> build_db -> quality_engine -> clean -> evaluate -> privacy -> build_docs -> dashboard
sql/       landing tables (SQLite)
data/      raw files, and the answer key used only for scoring
docs/      generated data dictionary and lineage
output/    dashboard, charts and CSV reports (issue log, fix log, quarantine, scores)
tests/     rule, cleaning, privacy and catalog tests
```

**Tools:** Python, pandas, SQL (SQLite, window functions), YAML, Plotly, Matplotlib, pytest, GitHub Actions
