# Optional Power BI exercise

Import `outputs/holdout.csv` using **Get data → Text/CSV** in Power BI Desktop. Name the table `holdout`. Set `probability` to Decimal Number and `churn` to Whole Number. Keep the IDs as text. Each row is one held-out observation.

Create the following measures separately.

```dax
Customers = COUNTROWS(holdout)

Churners = SUM(holdout[churn])

Observed churn = DIVIDE([Churners], [Customers])

Mean risk = AVERAGE(holdout[probability])

Top 100 churners =
VAR Shortlist =
    TOPN(100, holdout, holdout[probability], DESC, holdout[customer_id], ASC)
RETURN SUMX(Shortlist, holdout[churn])

Top 100 recall = DIVIDE([Top 100 churners], [Churners])
```

Format the two rates and recall as percentages. Use cards for Customers, Churners and Top 100 recall. For a clustered column chart, put risk_band on the horizontal axis and Mean risk and Observed churn on the vertical axis. Add a slicer for plan_code, where 1 means pay as you go and 2 means contract.

With no filters the cards should show 629, 99 and 73.7%. The top-100 calculation is recomputed within the filtered population. The contract-only filter has no observed churners, so recall is undefined. Save your report with a new filename. This optional exercise is separate from the working HTML dashboard.
