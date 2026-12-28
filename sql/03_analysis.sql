CREATE OR REPLACE TABLE monthly_headline AS
SELECT
    reporting_period,
    month_label,
    max(CASE WHEN terminal_location = 'World' AND transaction_type = 'Card payments' AND remote_channel = 'All' AND unit_measure = 'EUR' THEN observation END) AS card_spend_eur,
    max(CASE WHEN terminal_location = 'World' AND transaction_type = 'Card payments' AND remote_channel = 'All' AND unit_measure = 'PN' THEN observation END) AS card_spend_volume,
    max(CASE WHEN terminal_location = 'Domestic' AND transaction_type = 'Card payments' AND remote_channel = 'All' AND unit_measure = 'EUR' THEN observation END) AS domestic_spend_eur,
    max(CASE WHEN terminal_location = 'Domestic' AND transaction_type = 'Card payments' AND remote_channel = 'Online' AND unit_measure = 'EUR' THEN observation END) AS domestic_online_eur,
    max(CASE WHEN terminal_location = 'Domestic' AND transaction_type = 'Card payments' AND remote_channel = 'POS' AND unit_measure = 'EUR' THEN observation END) AS domestic_pos_eur,
    max(CASE WHEN terminal_location = 'Rest of world' AND transaction_type = 'Card payments' AND remote_channel = 'All' AND unit_measure = 'EUR' THEN observation END) AS overseas_spend_eur,
    max(CASE WHEN terminal_location = 'World' AND transaction_type = 'Cash withdrawals' AND remote_channel = 'All' AND unit_measure = 'EUR' THEN observation END) AS cash_withdrawal_eur
FROM card_payments_clean
GROUP BY reporting_period, month_label
ORDER BY reporting_period;

CREATE OR REPLACE TABLE merchant_latest AS
SELECT
    merchant_code,
    merchant_name,
    sum(CASE WHEN unit_measure = 'EUR' THEN observation END) AS spend_eur,
    sum(CASE WHEN unit_measure = 'PN' THEN observation END) AS spend_volume
FROM merchant_payments_clean
WHERE reporting_period = (SELECT max(reporting_period) FROM merchant_payments_clean)
  AND terminal_location = 'World'
  AND remote_channel = 'All'
GROUP BY merchant_code, merchant_name;

CREATE OR REPLACE TABLE county_latest AS
SELECT
    county_name,
    sum(CASE WHEN transaction_type = 'Card payments' AND remote_channel = 'All' AND unit_measure = 'EUR' THEN observation END) AS spend_eur,
    sum(CASE WHEN transaction_type = 'Card payments, contactless' AND unit_measure = 'EUR' THEN observation END) AS contactless_eur
FROM county_payments_clean
WHERE reporting_period = (SELECT max(reporting_period) FROM county_payments_clean)
GROUP BY county_name;

CREATE OR REPLACE TABLE fraud_annual AS
SELECT
    report_year,
    transaction_type,
    fraud_flag,
    unit_measure,
    sum(observation) AS observation,
    count(*) AS half_year_rows,
    count(observation) AS published_rows
FROM payment_fraud_clean
GROUP BY report_year, transaction_type, fraud_flag, unit_measure;

CREATE OR REPLACE TABLE card_fraud_channel_annual AS
SELECT
    report_year,
    remote_channel,
    fraud_type,
    unit_measure,
    sum(observation) AS observation
FROM card_fraud_detail_clean
WHERE terminal_location = 'Domestic'
  AND transaction_type = 'Card payments'
  AND initiation_channel = 'Electronic'
  AND card_function = 'All'
  AND sca_status = 'All'
  AND remote_channel IN ('Online', 'POS')
  AND fraud_type IN ('Fraud', 'Total')
GROUP BY report_year, remote_channel, fraud_type, unit_measure;

CREATE OR REPLACE TABLE card_fraud_sca_latest AS
SELECT
    sca_status,
    unit_measure,
    sum(observation) AS observation
FROM card_fraud_detail_clean
WHERE report_year = (SELECT max(report_year) FROM card_fraud_detail_clean)
  AND terminal_location = 'Domestic'
  AND transaction_type = 'Card payments'
  AND initiation_channel = 'Electronic'
  AND remote_channel IN ('Online', 'POS')
  AND card_function = 'All'
  AND sca_status IN ('SCA', 'Non-SCA')
  AND fraud_type = 'Fraud'
GROUP BY sca_status, unit_measure;

CREATE OR REPLACE TABLE merchant_sector_latest AS
SELECT
    merchant_name,
    spend_eur,
    spend_volume
FROM merchant_latest
WHERE merchant_code IN ('RETAIL', 'SERVICES', 'SOCIAL', 'MISC');

CREATE OR REPLACE TABLE merchant_subsector_latest AS
SELECT
    merchant_code,
    merchant_name,
    spend_eur,
    spend_volume
FROM merchant_latest
WHERE merchant_code NOT IN ('RETAIL', 'SERVICES', 'SOCIAL', 'MISC')
  AND merchant_code !~ '^[0-9]+$'
  AND merchant_code NOT IN ('G300', 'G335', 'G350')
  AND spend_eur > 0;

CREATE OR REPLACE TABLE county_contactless_latest AS
SELECT
    county_name,
    spend_eur,
    contactless_eur,
    contactless_eur / spend_eur AS contactless_share
FROM county_latest
WHERE spend_eur IS NOT NULL
  AND contactless_eur IS NOT NULL;

CREATE OR REPLACE TABLE financial_services_monthly AS
SELECT
    month_label,
    terminal_location,
    sum(CASE WHEN unit_measure = 'EUR' THEN observation END) AS spend_eur
FROM merchant_payments_clean
WHERE merchant_code = 'FINSVC'
  AND remote_channel = 'All'
GROUP BY month_label, terminal_location;

CREATE OR REPLACE TABLE card_fraud_rate_annual AS
SELECT
    fraud.report_year,
    fraud.observation AS fraud_eur,
    total.observation AS total_eur,
    fraud.observation / total.observation AS fraud_rate
FROM fraud_annual AS fraud
JOIN fraud_annual AS total
  ON fraud.report_year = total.report_year
WHERE fraud.transaction_type = 'Card payments'
  AND fraud.fraud_flag = 'Fraud'
  AND fraud.unit_measure = 'EUR'
  AND total.transaction_type = 'Card payments'
  AND total.fraud_flag = 'Total'
  AND total.unit_measure = 'EUR';

CREATE OR REPLACE TABLE payment_fraud_published_latest AS
SELECT
    transaction_type,
    observation AS fraud_eur
FROM fraud_annual
WHERE report_year = (SELECT max(report_year) FROM fraud_annual)
  AND fraud_flag = 'Fraud'
  AND unit_measure = 'EUR'
  AND observation IS NOT NULL
  AND observation > 0
  AND transaction_type IN (
      'Card payments',
      'Credit transfers',
      'Cash withdrawals using cards'
  );

CREATE OR REPLACE TABLE card_fraud_function_latest AS
SELECT
    remote_channel,
    card_function,
    unit_measure,
    sum(observation) AS observation
FROM card_fraud_detail_clean
WHERE report_year = (SELECT max(report_year) FROM card_fraud_detail_clean)
  AND terminal_location = 'Domestic'
  AND transaction_type = 'Card payments'
  AND initiation_channel = 'Electronic'
  AND remote_channel IN ('Online', 'POS')
  AND card_function IN ('Debit card', 'Credit card')
  AND sca_status = 'All'
  AND fraud_type = 'Fraud'
GROUP BY remote_channel, card_function, unit_measure;

CREATE OR REPLACE TABLE card_fraud_sca_channel_latest AS
SELECT
    remote_channel,
    sca_status,
    unit_measure,
    sum(observation) AS observation
FROM card_fraud_detail_clean
WHERE report_year = (SELECT max(report_year) FROM card_fraud_detail_clean)
  AND terminal_location = 'Domestic'
  AND transaction_type = 'Card payments'
  AND initiation_channel = 'Electronic'
  AND remote_channel IN ('Online', 'POS')
  AND card_function = 'All'
  AND sca_status IN ('SCA', 'Non-SCA')
  AND fraud_type = 'Fraud'
GROUP BY remote_channel, sca_status, unit_measure;
