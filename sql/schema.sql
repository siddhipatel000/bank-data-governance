-- Raw landing tables. There are deliberately no constraints: a landing area accepts whatever the source
-- systems send, and the quality rules (config/rules.yml) report what is wrong with it.
DROP TABLE IF EXISTS customers;
DROP TABLE IF EXISTS accounts;
DROP TABLE IF EXISTS transactions;
DROP TABLE IF EXISTS loans;
DROP TABLE IF EXISTS crm_contacts;

CREATE TABLE customers (customer_id TEXT, full_name TEXT, email TEXT, phone TEXT, national_id TEXT, date_of_birth TEXT,
                        country TEXT, kyc_status TEXT, signup_date TEXT, kyc_date TEXT);
CREATE TABLE accounts (account_id TEXT, customer_id TEXT, account_type TEXT, currency TEXT, opened_date TEXT,
                       opening_balance REAL, balance REAL);
CREATE TABLE transactions (txn_id TEXT, account_id TEXT, txn_ts TEXT, txn_type TEXT, amount REAL,
                           merchant_category TEXT, load_date TEXT);
CREATE TABLE loans (loan_id TEXT, customer_id TEXT, principal REAL, interest_rate REAL, status TEXT,
                    start_date TEXT, outstanding REAL);
CREATE TABLE crm_contacts (customer_id TEXT, email TEXT, phone TEXT);

CREATE INDEX idx_cust ON customers(customer_id);
CREATE INDEX idx_cust_phone ON customers(phone);
CREATE INDEX idx_acc ON accounts(account_id);
CREATE INDEX idx_txn_acc ON transactions(account_id);
