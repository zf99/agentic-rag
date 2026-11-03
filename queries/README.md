# Development-set SQL queries

The questions are in `questions/dev_questions.json`. Look up IDs `q_008`,
`q_011`, `q_018`, and `q_022`. Public reference answers are in
`questions/dev_questions_with_answers.json`.

The queries are in `queries/dev_sql.sql`. Use them for manual review and as a
reference when developing the SQL tool. The final submission's root-level
`dev_answers.json` should contain the final system's actual outputs for all
10 development questions. These four SQL exercises are an intermediate validation
step; they do not constitute the complete submission.

## Running the queries

From the project root, run the following command. It opens the database in
read-only mode:

```bash
sqlite3 -readonly -header -column data/financials.db < queries/dev_sql.sql
```

If you are already at the `sqlite>` prompt, run:

```text
.headers on
.mode column
.read /Users/zf/agentic-rag-takehome-fw/queries/dev_sql.sql
```

To run one query at a time, copy the complete `SELECT` or `WITH ... SELECT`
statement after its `.print` label, including the final semicolon.
The `.print` and `.bail` commands belong to the sqlite3 CLI. When executing a
query through a Python SQL tool, pass only the SQL statement.

## Validation method

All queries were executed against the local database. The captured output is in
`queries/dev_sql_results.txt`.

1. Compare the calculated answers with the public reference answers. Compare
   numerical values at the reference answer's displayed precision and check the
   winning company for ranking questions.
2. Inspect the complete rankings for q_011 and q_018, and the absolute revenue
   increases for all three companies for q_022. This verifies the comparison,
   rather than checking only the expected winner.
3. For q_022, reconcile each year's segment revenue with consolidated revenue.
   Include hedging as a reconciliation item, separately from business segments.
   The validation query checks all nine company/year combinations; every
   `residual_usd` must equal zero.
4. Reconcile the winning company's change in consolidated revenue with the sum
   of its segment changes and the hedging change, using unrounded dollar values.

These checks validate the four queries against the supplied dataset. They do not
measure the quality of the complete agentic RAG system or its PDF retrieval.

## Verified results

| Question | Local database result | Reference comparison |
| --- | --- | --- |
| q_008 | MSFT FY2025: 144,546,000,000 / 281,724,000,000 × 100 = 51.3% rounded to one decimal place | Matches |
| q_011 | FY2024 to FY2025: GOOGL 15.090%, MSFT 14.932%, AAPL 6.426%; GOOGL ranks first | Matches approximately 15.1% |
| q_018 | FY2025: GOOGL 2.0053, MSFT 1.3534, AAPL 0.8933; GOOGL ranks first | Matches approximately 2.01 |
| q_022 | FY2024 to FY2025: GOOGL increased by $52.818B, MSFT by $36.602B, AAPL by $25.126B | Matches; GOOGL ranks first |

For q_022, GOOGL's revenue change breaks down as follows. B denotes billions of
US dollars; the SQL output retains the original integer dollar amounts.

| Revenue component | FY2024 ($B) | FY2025 ($B) | Change ($B) |
| --- | ---: | ---: | ---: |
| Google Services | 304.930 | 342.721 | 37.791 |
| Google Cloud | 43.229 | 58.705 | 15.476 |
| Other Bets | 1.648 | 1.537 | -0.111 |
| Business subtotal | 349.807 | 402.963 | 53.156 |
| Hedging gains (losses), reconciliation item | 0.211 | -0.127 | -0.338 |
| Consolidated revenue | 350.018 | 402.836 | 52.818 |

The three business segments contributed a combined increase of $53.156B,
which exceeds the consolidated increase by $0.338B. Including the change in
hedging reconciles the totals exactly:

```text
37.791 + 15.476 - 0.111 - 0.338 = 52.818 billion USD
```

Including hedging also produces a zero `residual_usd` for all nine company/year
combinations in the annual reconciliation query.

## Query logic and implications for the SQL tool

- **q_008:** Join geographic and consolidated revenue on `company_ticker`,
  `period_end`, and `period_type`, then filter the region to `United States`.
- **q_011:** Use `LAG` to retrieve each company's previous fiscal-year revenue,
  then select each company's latest fiscal year and rank the growth rates in
  one SQL statement. Filtering to the latest year before computing `LAG` would
  remove the required previous-year row.
- **q_018:** Select each company's latest annual balance sheet, then divide
  current assets by current liabilities.
- **q_022:** Compare the absolute changes in consolidated revenue first, select
  the largest, then break down its segments over the same two fiscal years.
  If a segment lacks a comparative year, retain the row and return NULL for
  its change instead of assuming that missing revenue is zero.
- Rank using unrounded values; use `ROUND` only for display. Multiply by `1.0`
  or `100.0` to avoid SQLite integer division. Use `NULLIF(..., 0)` to guard
  against zero denominators. Report missing data rather than treating NULL as
  a valid numerical answer.
- Restrict these queries to `period_type = 'FY'`. Compare companies using
  `fiscal_year`; their fiscal year-end dates differ. The current dataset has
  one FY record per company/year. Additional restatements or duplicate annual
  records would require an explicit record-selection policy.
- Hedging appears in both the segment and geographic tables. Use it within
  each corresponding reconciliation; do not count it twice across tables.
- Apple's `Americas` revenue cannot establish its US revenue. Explain when
  geographic definitions prevent a like-for-like comparison.
- The database covers FY2023–2025, while the supplied PDFs cover FY2024–2025.
  Account for this difference when combining SQL and PDF evidence.
- Use a read-only database connection for the future SQL tool and return column
  names, raw values, company identifiers, fiscal years, and units so that
  generated answers have inspectable evidence.
