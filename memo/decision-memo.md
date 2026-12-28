# Ireland Card Payments and Fraud Monitor

**Question.** Where is Irish household card spending moving, and where is payment fraud concentrated for a bank, card scheme or payments firm?

**Data.** Central Bank of Ireland monthly card-payment statistics for personal cards, October 2022 to October 2026, and payment-fraud statistics for Irish resident payment service providers, 2022 to 2025. Download date: 28 December 2026.

**Counting rules.** Monthly card figures cover household personal cards only. Annual fraud figures cover payment service providers resident in Ireland, including banks, credit unions and e-money firms. Those two populations are not the same, so a monthly household card total is not the denominator for the annual fraud rate. Confidential fraud rows are left blank. Domestic online and POS card-fraud figures are a subset of national card fraud and are labelled that way.

## Findings

1. **Household card spend is still large, but the October total fell from last year.** In October 2026, Irish households spent €9.54 billion on personal cards across 260.8 million payments. That matches the Central Bank headline. Spend was 3.19% lower than October 2025, while the number of payments rose. Domestic spend was €7.76 billion, of which €3.40 billion was online and €4.36 billion was at the point of sale. Overseas spend was €1.78 billion. Cash withdrawals were €1.06 billion.

2. **The year-on-year decline is concentrated in financial-services card spend.** Domestic financial-services card spend fell from €2.12 billion in October 2025 to €1.33 billion in October 2026, a drop of €792 million, or 37.3%. That matches the Central Bank note that households are using account-to-account transfers instead of card top-ups. Groceries and perishables moved the other way: €1.88 billion in October 2026, the largest merchant category, and about 20% of card spend.

3. **Spend is concentrated in Dublin, but contactless intensity is higher in several other counties.** Dublin card spend was €4.10 billion in October 2026, with €1.12 billion contactless. Cork spend was €716 million, and Cork contactless spend was €350 million, matching the Central Bank Jazz Festival note. Among the largest counties, contactless was 27% of Dublin card spend and 49% of Cork card spend. A bank or acquirer that only watches Dublin totals will miss that mix.

4. **Card fraud value rose, while the card fraud rate fell.** Irish resident payment service providers reported €51.01 million of card-payment fraud in 2025, up from €43.01 million in 2024. The value-based card fraud rate was 0.027%, the lowest since 2022, because card payment value grew faster than recorded fraud. Card fraud still accounted for 429,000 fraudulent payments. Credit-transfer fraud was larger in euro terms, at €83.34 million.

5. **The published fraud file does not support a full reconstruction of the €179 million national total.** The Central Bank reported €179.04 million of payment fraud in 2025, including e-money, direct debit and remittance fraud. Several of those open-data rows are confidential, so this project charts only the fraud values that are published in the file: card payments, credit transfers and cash withdrawals. Domestic electronic card fraud is smaller again: €10.27 million online and €2.46 million at POS in 2025. Online fraud was split between SCA (€5.55 million) and non-SCA (€4.72 million). Debit cards carried most of that domestic fraud.

## Recommendation

Watch four numbers together: household card spend, the financial-services card line, the card fraud rate, and credit-transfer fraud. A payments team that only tracks the October card total will miss the shift from card top-ups to account-to-account transfers. A fraud team that only tracks card-fraud euro value will miss the falling rate, the larger credit-transfer loss, and the fact that most card-fraud volume still sits on cards. Domestic online fraud and SCA exceptions need a separate control check from the national card-fraud total.

## Limitations

- Monthly card statistics cover personal cards issued to Irish households. They exclude business cards.
- Annual fraud statistics cover Irish resident payment service providers and a wider payment population than the monthly household card file.
- Fraud files are half-yearly and can be revised. Confidential rows are omitted rather than treated as zero.
- Domestic online and POS fraud is not the national card-fraud total. Cross-border card fraud is outside that domestic slice.
- Merchant rankings use Central Bank sector and subsector totals. MCC codes sit underneath those totals and are not mixed into the same ranking.
- Westmeath county spend is missing in the October 2026 county file.
- Card issuance jumped in March 2023, so this dashboard does not treat the full cards-issued series as a clean growth trend.
