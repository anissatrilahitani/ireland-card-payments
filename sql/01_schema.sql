CREATE OR REPLACE TABLE card_payments AS
SELECT * FROM card_payments_raw;

CREATE OR REPLACE TABLE county_payments AS
SELECT * FROM county_payments_raw;

CREATE OR REPLACE TABLE merchant_payments AS
SELECT * FROM merchant_payments_raw;

CREATE OR REPLACE TABLE card_issuance AS
SELECT * FROM card_issuance_raw;

CREATE OR REPLACE TABLE payment_fraud AS
SELECT * FROM payment_fraud_raw;

CREATE OR REPLACE TABLE card_fraud_detail AS
SELECT * FROM card_fraud_detail_raw;
