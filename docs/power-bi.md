# Power BI report guide

Open the extracted [Switchboard project](../bi/PowerBI/Switchboard.pbip) in Power BI Desktop. Keep both sibling folders. Choose **Home → Refresh** and allow the embedded Power Query tables to load. No connection credentials or local file edits are required. If the project extension does not open directly, select `Switchboard.Report/definition.pbir` in Desktop. [Microsoft project guide](https://learn.microsoft.com/en-us/power-bi/developer/projects/projects-overview).

## Report pages

- **Outreach planner** compares ranking against random selection, with a contact-limit selector, shortlist results and a breakdown by complaint and plan.
- **Customer review** filters customers by plan, band and complaint. Clear each slicer to return to all 629 records. For Contract, the four cards should show 46 customers, 2 churners, mean risk and an observed rate of 4.3%.

## How the calculations work

The [semantic model](../bi/PowerBI/Switchboard.SemanticModel/model.bim) contains 15 DAX measures and the import data. The Scores table has one row per held-out customer. The disconnected Capacity table supplies a contact budget. For example, these measures count people who actually churned within a single global shortlist.

```dax
Contact limit = SELECTEDVALUE(Capacity[Contacts], 100)

Churners = SUM(Scores[Churn])

Found =
VAR k = [Contact limit]
RETURN COALESCE(
    CALCULATE([Churners], KEEPFILTERS(Scores[Priority] <= k)),
    0
)

Recall = DIVIDE([Found], [Churners])
```

The predicate preserves the plan and complaint context of a row while applying the original global rank. A segment with zero churners has undefined recall and displays a blank.

Refresh reads the embedded snapshot. Use the [BI build instructions](../bi/README.md) to replace it after training. The desktop model uses the [TMSL project format](https://learn.microsoft.com/en-us/power-bi/developer/projects/projects-dataset) and the [report uses PBIR](https://learn.microsoft.com/en-us/power-bi/developer/projects/projects-report).
