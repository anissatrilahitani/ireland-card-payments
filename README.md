# Ireland Card Payments and Fraud Monitor

Data analyst portfolio project on household card spending and payment fraud in Ireland.

The project cleans Central Bank of Ireland card-payment and fraud files, calculates spending, merchant, county and fraud figures in SQL, checks the totals against the published Central Bank headlines, and builds a Tableau Public workbook with two dashboards.

## Business question

Where is Irish household card spending moving, and where is payment fraud concentrated for a bank, card scheme or payments firm?

## Sources

| Source | Use |
| --- | --- |
| [Monthly card payment statistics](https://www.centralbank.ie/statistics/data-and-analysis/monthly-card-payment-statistics) | Household card spend, channels, merchants, counties and cards issued |
| [Central Bank open data: monthly card payments](https://opendata.centralbank.ie/dataset/monthly-card-payment-statistics) | Monthly source files |
| [Payment fraud statistics](https://www.centralbank.ie/statistics/data-and-analysis/payment-fraud-statistics) | Annual fraud headlines and rates |
| [Central Bank open data: payment fraud](https://opendata.centralbank.ie/dataset/payment-fraud-statistics) | Half-yearly fraud files |

Data were downloaded on 28 December 2026. Monthly card files run from October 2022 to October 2026. Fraud files cover 2022 to 2025.

## Method

1. Download the source files with `scripts/download_data.py`.
2. Load the Central Bank files and clean labels, units and confidential fraud rows with `sql/02_clean.sql`.
3. Calculate monthly spend, merchant rankings, county spend, fraud values and fraud rates with `sql/03_analysis.sql`.
4. Export Tableau files to `data/tableau/`.
5. Read the decision memo in `memo/decision-memo.md`.

Monthly household card totals and annual payment-service-provider fraud totals come from different populations. The dashboard keeps those series apart. Fraud observations in the source files are stored in millions and are scaled to euro and payment counts. Confidential fraud rows are treated as missing.

## Main result

In October 2026, Irish households spent €9.54 billion on personal cards. That matches the Central Bank headline. Spend was 3.19% lower than a year earlier, mainly because domestic financial-services card spend fell by €792 million. Groceries and perishables were the largest merchant category, at €1.88 billion.

In 2025, Irish resident payment service providers reported €51.01 million of card-payment fraud. The card fraud rate was 0.027% of card payment value. Credit-transfer fraud was €83.34 million.

## Dashboard

The published workbook is [Ireland Card Payments and Fraud Monitor](https://public.tableau.com/app/profile/anissa.tri.lahitani5833/viz/IrelandCardPaymentsandFraudMonitor/IrelandHouseholdCardSpending).

- [Ireland Household Card Spending](https://public.tableau.com/app/profile/anissa.tri.lahitani5833/viz/IrelandCardPaymentsandFraudMonitor/IrelandHouseholdCardSpending): monthly spend, online and POS channels, sectors, merchant categories, counties and contactless share.
- [Ireland Payment Fraud Monitor](https://public.tableau.com/app/profile/anissa.tri.lahitani5833/viz/IrelandCardPaymentsandFraudMonitor/IrelandPaymentFraudMonitor): card fraud value, card fraud rate, published fraud by payment type, domestic online and POS fraud, SCA status, and debit versus credit card fraud.

The packaged workbook is `tableau/Ireland Card Payments and Fraud Monitor.twbx`.

## Rebuild

```powershell
python -m pip install -r requirements.txt
python scripts/download_data.py
python scripts/build_analysis.py
python scripts/build_tableau_workbook.py
```

Open `tableau/Ireland Card Payments and Fraud Monitor.twbx` in Tableau Public.

## Tableau files

| File | Contents |
| --- | --- |
| `data/tableau/monthly_headline.csv` | Monthly household card spend and channels |
| `data/tableau/merchant_sector_latest.csv` | October 2026 sector spend |
| `data/tableau/merchant_subsector_latest.csv` | October 2026 merchant subsector spend |
| `data/tableau/county_contactless_latest.csv` | October 2026 county spend and contactless share |
| `data/tableau/fraud_annual.csv` | Annual payment totals and published fraud |
| `data/tableau/card_fraud_rate_annual.csv` | Card fraud value, card payment value and fraud rate |
| `data/tableau/card_fraud_channel_annual.csv` | Domestic online and POS card fraud |
| `data/tableau/card_fraud_sca_channel_latest.csv` | 2025 domestic card fraud by SCA status |

## Limitations

The monthly card file and the annual fraud file cover different populations. Domestic online and POS fraud is not the national card-fraud total. Full notes are in the decision memo.
