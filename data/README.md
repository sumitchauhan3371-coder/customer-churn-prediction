# Source and data notes

Iranian Churn [Dataset] (2020). UCI Machine Learning Repository. [DOI 10.24432/C5JW3Z](https://doi.org/10.24432/C5JW3Z) · [UCI documentation](https://archive.ics.uci.edu/dataset/563/iranian+churn+dataset) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

The unmodified CSV here came from a [pinned mirror of the UCI file](https://github.com/Dhunsheth/customer-churn-analysis/blob/2a4ecd1b6b55b64a3c2112c2f3cda94af1a0e9b3/Customer%20Churn.csv). SHA-256 of these CRLF bytes is `90d5fb6bd1630cd4de4b4d28fcf8b4cb92a8f6ab7484605b0799d47386f7dbe1`. Only this public dataset was used from the mirror. Derived outputs rename fields, assign local row references, split records, remove columns and add predictions. UCI and the mirror have no role in the analysis.

Each record summarises the first nine months of a 12-month study. Churn is the recorded state at month 12. The exact business definition and calendar dates are unavailable. A customer could have subscribed before the study began.

| Input | Meaning | Observed range |
| --- | --- | --- |
| failed_calls | Call failures | 0–36 |
| complaint | At least one complaint | 0 or 1 |
| tenure_months | Subscription length | 3–47 |
| charge_band | Ordered charge code | 0–10 |
| call_seconds | Total calling time | 0–17,090 |
| calls | Frequency of use | 0–255 |
| sms | Text messages | 0–522 |
| distinct_numbers | Distinct called numbers | 0–97 |
| plan_code | 1 for pay as you go, 2 for contract | 1 or 2 |

## Audit decisions

- 3,150 rows, 495 positives, no missing cells. There are 300 repeated rows beyond their first occurrence and 365 repeated nine-input profiles. No stable customer identifier exists. Repeated records may be different customers, so we keep them and group matching profiles together during validation. Uncertainty estimates resample whole profiles.
- Seven charge codes are 10, above the documented maximum of 9. We keep the observed code and flag the discrepancy. The charge code cannot be treated as currency or revenue.
- In 120 rows the recorded distinct count exceeds frequency of use. The source does not reconcile the definitions, so neither field is silently rewritten. Check definitions before operational use.
- Age, age group, account status and an undocumented value index are excluded. Removing direct demographic fields does not establish fairness. The contract segment has only six churn events across the entire file.
- IDs like C0001 are local row references. All examples are historical. Keep private customer files outside version control.
