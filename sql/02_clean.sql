-- Monthly household card files are already in euro and transaction counts.
-- Fraud files store observations in millions, so those values are scaled here.
-- Confidential fraud rows stay null and are not treated as zero.

CREATE OR REPLACE TABLE card_payments_clean AS
SELECT
    CAST(reporting_period AS DATE) AS reporting_period,
    strftime(CAST(reporting_period AS DATE), '%Y-%m') AS month_label,
    terminal_location,
    transaction_type,
    remote_channel,
    unit_measure,
    observation
FROM card_payments
WHERE observation IS NOT NULL;

CREATE OR REPLACE TABLE county_payments_clean AS
SELECT
    CAST(reporting_period AS DATE) AS reporting_period,
    strftime(CAST(reporting_period AS DATE), '%Y-%m') AS month_label,
    county_name,
    transaction_type,
    initiation_channel,
    remote_channel,
    unit_measure,
    observation
FROM county_payments
WHERE observation IS NOT NULL
  AND county_name <> 'All';

CREATE OR REPLACE TABLE merchant_payments_clean AS
SELECT
    CAST(reporting_period AS DATE) AS reporting_period,
    strftime(CAST(reporting_period AS DATE), '%Y-%m') AS month_label,
    terminal_location,
    remote_channel,
    merchant_code,
    merchant_name,
    unit_measure,
    observation
FROM merchant_payments
WHERE observation IS NOT NULL;

CREATE OR REPLACE TABLE card_issuance_clean AS
SELECT
    CAST(strptime(reporting_period, '%d/%m/%Y') AS DATE) AS reporting_period,
    strftime(CAST(strptime(reporting_period, '%d/%m/%Y') AS DATE), '%Y-%m') AS month_label,
    card_function,
    observation AS cards_issued
FROM card_issuance
WHERE observation IS NOT NULL;

CREATE OR REPLACE TABLE payment_fraud_clean AS
SELECT
    CAST(reporting_period AS DATE) AS reporting_period,
    CAST(strftime(CAST(reporting_period AS DATE), '%Y') AS INTEGER) AS report_year,
    counterpart_area,
    transaction_type,
    fraud_flag,
    unit_measure,
    CASE
        WHEN observation IS NULL THEN NULL
        WHEN units = 'Millions' THEN observation * 1000000
        ELSE observation
    END AS observation,
    confidentiality_flag
FROM payment_fraud
WHERE role_code = '1'
  AND counterpart_area = 'World';

CREATE OR REPLACE TABLE card_fraud_detail_clean AS
SELECT
    CAST(reporting_period AS DATE) AS reporting_period,
    CAST(strftime(CAST(reporting_period AS DATE), '%Y') AS INTEGER) AS report_year,
    terminal_location,
    transaction_type,
    initiation_channel,
    remote_channel,
    card_function,
    sca_status,
    fraud_type,
    unit_measure,
    CASE
        WHEN observation IS NULL THEN NULL
        WHEN units = 'Millions' THEN observation * 1000000
        ELSE observation
    END AS observation,
    confidentiality_flag
FROM card_fraud_detail
WHERE role_code = '1'
  AND counterpart_area = 'World'
  AND observation IS NOT NULL
  AND confidentiality_flag <> 'C';
