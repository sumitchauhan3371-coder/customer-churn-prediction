# Switchboard for Power BI and Tableau

Both reports contain the same 629 held-out records from [the churn model](../README.md). No Python, database connection, paid API or CSV selection is needed to view the reports. The web app remains the place to score a new customer.

## Open on Windows

Download the repository ZIP and choose **Extract All**. Use a short folder such as `C:\Churn` and keep the subfolders together.

| App | File | First step |
| --- | --- | --- |
| [Power BI Desktop](https://learn.microsoft.com/en-us/power-bi/fundamentals/desktop-get-the-desktop) | [PowerBI/Switchboard.pbip](PowerBI/Switchboard.pbip) | Open the project from the extracted folder. Select **Home → Refresh** to populate the model. |
| [Tableau Desktop](https://help.tableau.com/current/pro/desktop/en-us/save_savework_packagedworkbooks.htm) or [Tableau Reader](https://help.tableau.com/current/reader/desktop/en-us/open.htm) | [Tableau/Switchboard.twbx](Tableau/Switchboard.twbx) | Open the packaged workbook. Select **Outreach planner**. Leave the workbook itself zipped. |

Power BI uses an editable Desktop project. The `.pbip` is a shortcut to its two sibling folders. Keep both of them in place. If a computer does not recognise the extension, open the project from a current Power BI Desktop or open `Switchboard.Report/definition.pbir` directly. If needed, save a copy from Desktop in `.pbix` format after refreshing. See [Power BI measures](#power-bi-measures).

## Try these three checks

1. **100 contacts.** In both planners, expect 73 churners found out of 99. That means 73.0% of the list churned (precision) and 73.7% of all churners are on the list (recall). The lift over a random list is 4.64×.
2. **50 contacts.** In Power BI select 50 in the contact limit dropdown. In Tableau move the contact limit slider to 50. The shortlist contains 49 churners. The additional 50 contacts from 51 to 100 find 24 more churners.
3. **Risk bands.** In Power BI use **Customer review**. In Tableau use **Model check**. There are 91 high-risk customers and 70 churned. High risk starts at 50%, medium starts at 20% and low is below 20%.

## What changes when you interact

**Power BI** uses an independent capacity table. The default is 100 if no single value is selected. The shortlist KPIs, bar chart and segment table respond to the contact limit. The cumulative chart shows the full ranked cohort for comparison. On Customer review, the plan, risk band and complaint filters change the customer list and rates. Global priority starts at 1 and stays fixed after filtering.

**Tableau** uses a numeric Contact limit parameter from 1 through 629. The first dashboard updates the five headline metrics, two charts and ranked customer table. The second covers the whole test set so a narrowly selected list cannot distort calibration. Select the worksheet tabs to explore underlying figures.

## Data and scope

The two reports use a snapshot generated from the SQLite `holdout` table. Power Query decodes the in-project data during refresh. Tableau reads the CSV inside the workbook. The contact list sorts by risk descending and customer ID ascending for ties. It never uses the outcome to rank customers. The observed counts show historical targeting performance. They cannot establish that contacting customers saves revenue or prevents churn.

After retraining, rebuild both reports from the repository root with Python 3.10 or later. Close Desktop first. The generator replaces its own files, so save manual report edits separately.

```bash
python -m bi.build
python -m bi.verify_bi
```

The checks decode both sources and compare every score, outcome and input to SQLite. They also check report bindings, worksheet references, chart placement and reference results for all 629 possible list sizes. They do not launch either desktop application.

Data credit · [Iranian Churn (2020), UCI Machine Learning Repository](https://doi.org/10.24432/C5JW3Z) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The data was grouped, scored, ranked and given local customer references. [Source and limitations](../data/README.md).

## Power BI measures

The [semantic model](PowerBI/Switchboard.SemanticModel/model.bim) contains 15 DAX measures and the import data. The Scores table has one row per held-out customer. The disconnected Capacity table supplies a contact budget. For example, these measures count people who actually churned within a single global shortlist.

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

Refresh reads the embedded snapshot. The desktop model uses the [TMSL project format](https://learn.microsoft.com/en-us/power-bi/developer/projects/projects-dataset) and the [report uses PBIR](https://learn.microsoft.com/en-us/power-bi/developer/projects/projects-report).
