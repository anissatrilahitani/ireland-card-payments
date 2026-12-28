# Tableau Public

The packaged workbook is already built:

`tableau/Ireland Card Payments and Fraud Monitor.twbx`

1. Open that file in Tableau Public.
2. Check the dashboard `Ireland Household Card Spending`. It should show October 2026 spend of €9.54 billion, groceries at €1.88 billion, and Dublin as the largest county.
3. Open the dashboard `Ireland Payment Fraud Monitor`. It should show 2025 card fraud of €51.01 million, a 0.027% card fraud rate, and credit-transfer fraud of €83.34 million.
4. Use File → Save to Tableau Public As...
5. Sign in with your own Tableau Public account.
6. Save the workbook as `Ireland Card Payments and Fraud Monitor`.
7. Copy the public link after Tableau finishes publishing.

The published dashboards are:

- [Ireland Household Card Spending](https://public.tableau.com/app/profile/anissa.tri.lahitani5833/viz/IrelandCardPaymentsandFraudMonitor/IrelandHouseholdCardSpending)
- [Ireland Payment Fraud Monitor](https://public.tableau.com/app/profile/anissa.tri.lahitani5833/viz/IrelandCardPaymentsandFraudMonitor/IrelandPaymentFraudMonitor)

Do not publish a practice workbook named `Book3`. The public title should be the card-payments and fraud monitor, not a default workbook name.

To rebuild the workbook after the analysis changes:

```powershell
python scripts/build_analysis.py
python scripts/build_tableau_workbook.py
```
