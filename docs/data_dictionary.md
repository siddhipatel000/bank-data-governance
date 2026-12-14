# Data dictionary

Generated from `config/catalog.yml` and `config/rules.yml` by `src/build_docs.py`. Do not edit by hand.

## customers

One row per customer. **Owner:** Customer Onboarding. **Source:** Mobile app and branch onboarding.

| Column | Description | Sensitivity | Personal data | In the masked copy | Quality rules |
|---|---|---|---|---|---|
| `customer_id` | Customer number used to join tables | confidential | no | token | - |
| `full_name` | Legal name | restricted | yes | drop | - |
| `email` | Contact email | restricted | yes | drop | CUS-01, CUS-02, CUS-03 |
| `phone` | Mobile number in international format | restricted | yes | drop | CUS-08 |
| `national_id` | Government ID number (synthetic) | restricted | yes | drop | CUS-07 |
| `date_of_birth` | Birth date | restricted | yes | age band | CUS-04, CUS-05 |
| `country` | Country of residence (standard English name) | internal | no | keep | CUS-06 |
| `kyc_status` | Identity check result: verified or pending | confidential | no | keep | - |
| `signup_date` | Date the customer joined | internal | no | month | - |
| `kyc_date` | Date the identity check was passed | confidential | no | drop | CUS-09 |

## accounts

One row per bank account. **Owner:** Core Banking. **Source:** Core banking system.

| Column | Description | Sensitivity | Personal data | In the masked copy | Quality rules |
|---|---|---|---|---|---|
| `account_id` | Account number | confidential | no | token | - |
| `customer_id` | Customer who owns the account | confidential | no | token | ACC-01 |
| `account_type` | current or savings | internal | no | keep | - |
| `currency` | ISO currency code | internal | no | keep | ACC-02 |
| `opened_date` | Date the account was opened | internal | no | month | ACC-03 |
| `opening_balance` | Balance at the start of 2025 or at opening | confidential | no | keep | - |
| `balance` | Balance on 31 Dec 2025 | confidential | no | keep | ACC-04 |

## transactions

One row per money movement in 2025. **Owner:** Payments. **Source:** Payment processor, nightly file.

| Column | Description | Sensitivity | Personal data | In the masked copy | Quality rules |
|---|---|---|---|---|---|
| `txn_id` | Transaction number | internal | no | token | TXN-07 |
| `account_id` | Account the money moved in or out of | confidential | no | token | TXN-01 |
| `txn_ts` | Date and time of the transaction | confidential | no | month | TXN-04 |
| `txn_type` | deposit, withdrawal, card or transfer_out | internal | no | keep | - |
| `amount` | Amount in account currency (always positive) | confidential | no | keep | TXN-02, TXN-03 |
| `merchant_category` | Type of shop (card payments only) | internal | no | keep | TXN-06 |
| `load_date` | Date the row reached the database | internal | no | drop | TXN-05 |

## loans

One row per loan. **Owner:** Lending. **Source:** Loan management system.

| Column | Description | Sensitivity | Personal data | In the masked copy | Quality rules |
|---|---|---|---|---|---|
| `loan_id` | Loan number | confidential | no | token | - |
| `customer_id` | Customer who took the loan | confidential | no | token | LOA-01 |
| `principal` | Amount borrowed | confidential | no | keep | - |
| `interest_rate` | Yearly rate in percent, e.g. 7.5 | confidential | no | keep | LOA-02 |
| `status` | active or closed | internal | no | keep | - |
| `start_date` | Date the loan started | internal | no | month | - |
| `outstanding` | Amount still owed | confidential | no | keep | LOA-03, LOA-04 |

## crm_contacts

Second copy of contact details, used to cross-check the bank's own records. **Owner:** CRM Team. **Source:** CRM system.

| Column | Description | Sensitivity | Personal data | In the masked copy | Quality rules |
|---|---|---|---|---|---|
| `customer_id` | Customer number | confidential | no | token | - |
| `email` | Contact email held in the CRM | restricted | yes | drop | - |
| `phone` | Phone number held in the CRM | restricted | yes | drop | - |
