# Zippto Night Owl: answers

Queries are in `sql/02_questions.sql` (labelled Q1–Q12), cleaning in `sql/01_clean.sql`. Run both SQL files in DuckDB from the dataset folder. Data since launch covers 28 Sep – 22 Nov 2026 (56 nights).

| # | Question | Answer |
|---|---|---|
| 1 | Delivered orders, 16 weeks | 316,981 |
| 2 | Net GMV since launch (₹) | 1. Bengaluru 32,123,771.74 · 2. Mumbai 29,164,027.49 · 3. Gurugram 17,017,372.66 · 4. Hyderabad 16,815,852.52 |
| 3 | Night share of orders | 16.89% (29,343 of 173,726) |
| 4 | AOV (GMV) | Night ₹475.08 · Day ₹575.30 |
| 5 | On-time | Night 80.31% · Day 66.58% |
| 6 | Contribution margin per order | Night −₹21.52 · Day +₹97.17 |
| 7 | Worst city per night order | Hyderabad, −₹52.14 |
| 8 | Night repeat rate | 85.72% (7,687 of 8,968) |
| 9 | Refund rate | Night 2.72% · Day 1.81% |
| 10 | Duplicate rows removed | 3,702 (3,579 order rows + 123 refund rows) |
| 11 | Raw rows stamped UTC | 102,224 |
| 12 | Night orders per assigned user | Free 0.7467 · Control 0.6501 · lift +14.85% |

## Judgement calls
- **Q6/Q7 and refunds:** the cost sheet defines net revenue as 22% × (GMV − discount) + delivery fee, so refunds are not deducted. Deducting the full refunded amount gives night −₹34.44 and day +₹86.76. Hyderabad is then still worst (−₹63.64), only just behind Gurugram (−₹63.53).
- **Duplicates:** one row kept per `order_id`, preferring the `app` copy. Copies agree on GMV and on time once converted to IST.
- **UTC:** timestamps ending in `Z` (all from `legacy_pos`) are shifted by +5:30.
- **Refunds:** linked by removing the `-R` suffix, and counted with the original order's date and hour band.
