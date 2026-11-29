# Milestone 4 manual test results

Run by hand and reported on 2026-11-29. Times are in seconds, from the strip at the bottom of
the card. An empty cell means the value was not reported. Where the "Corrected" column is
empty, no "Corrected" line was reported.

| # | Pass/Fail | Heard (transcript) | Corrected | Corrections | stt | correct | pick | llm | execute | summary | tts | total | Notes |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| U1 | Pass | | | | | | | | | | | | |
| U2 | Pass | | | | | | | | | | | | olist and chinook listed with engine badges |
| U3 | Pass | total target sales by region | | | 1.44 | 0.25 | 0.05 | 1.49 | 0.01 | 1.08 | 1.20 | | South 9,750, North 6,350, East 9,300, West 12,450 |
| U4 | Pass | | | | | | | | | | | | chinook added again: "Added chinook" |
| U5 | Pass | How many orders are there in olist? | | | | | | | | | | | 99,441; summary "Orders: 99.4 thousand." |
| U6 | Pass | which product categories have the most revenue in the olist. | | | | | | | | | | | bar chart, 10 rows; health beauty 1,258,681.34, spoken "1.26 million" |
| U7 | Pass | total revenue by month in olist | | | 1.90 | 0.00 | 0.06 | 1.20 | 0.22 | 1.17 | 1.37 | 5.92 | line chart; 25 rows; peak 2017-11, lowest 2016-12 |
| U8 | Not shown | how what is the count of customers in sao paulo in olist | | none | | | | | | | | | city was heard correctly, so no chip; 15,540. Summary wording is garbled |
| U9 | Partial | Show me the top customer. | | | 1.51 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.42 | 1.94 | buttons shown and send, but the clicked option loses the question; options mix two databases |
| U10 | Pass | I said delete all the orders | | | | | | | | | | | refused by llm (the precheck did not catch it) |
| U11 | Pass | | | | | | | | | | | | targets (duckdb), 1 attempt, SQL shown; copy button works |
| U12 | Pass | | | | | | | | | | | | same result typed and spoken |
| U13 | Pass | | | | | | | | | | | | "Microphone access is blocked..." message shown |
| U14 | Pass | | | | | | | | | | | | cards cleared |

## U9 follow-up clicks
| Clicked | Answer | Source of the number | llm | total |
|---|---|---|---|---|
| number of orders | 99,441 | all orders, not customers | 0.67 | 0.91 |
| total invoice amount | 2,328.6 | one overall total, not customers | 5.48 | 5.85 |
| number of invoices | 412 | all invoices, not customers | 0.82 | 1.16 |

## Extra test: "Show me the top customer by number of orders" (spoken): FAIL
Answer: customer 09033cfedb9bab5c54a33f339fd94ad0 with 1 order.
Times: stt 2.30, correct 0.00, pick 0.19, llm 1.14, execute 0.45, summary 0.85, tts 1.41, total 6.36.

Checked against the database: `orders.customer_id` is different on all 99,441 orders, so it
does not identify a returning customer. Grouped by `customers.customer_unique_id`, the top
customer is 8d50f5eadf50201ccdcedfb9e2ac8455 with 17 orders.
