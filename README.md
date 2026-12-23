# Switchboard · Customer churn prediction

A telecom retention team can call 100 customers. If it starts with the highest predicted risks, how many of the customers who leave will it reach?

**73 of 99 churners** were in the first 100 accounts on a 629-record test set. A random list of the same size would contain 15.7 churners on average. This measures ranking quality. The study did not test whether calls prevented churn.

[Open the private dashboard](https://switchboard-churn-sc3371.rationalcress128.chatgpt.site) · [Power BI and Tableau](bi/README.md) · [Data dictionary](data/README.md) · [SQL analysis](sql/analysis.sql) · [Model results](outputs/metrics.json)

![Cumulative capture curve showing 73 of 99 churners in the top 100 accounts, with 4.64 times the expected yield of random selection.](docs/capture.svg)

## Try it in one minute

The hosted dashboard requires its owner's ChatGPT account. Anyone with a copy of this repository can run the same dashboard offline.

1. Choose **Code → Download ZIP** on GitHub. In Windows, right-click the ZIP and choose **Extract All**.
2. Double-click **index.html** inside the extracted folder. Choose Chrome, Edge, Firefox or Safari if prompted. The GitHub file viewer shows HTML source.
3. In **Overview**, move **Contact limit** to 50. The top 50 include 49 recorded churners. At 100, the list includes 73. **Export shortlist** saves every selected row across all pages.
4. In **Customers**, search for **C2350**. Open that row and choose **Try in simulator**. Change **Complaint** from Yes to No. The score drops from 99.9% to 75.0%, with all other inputs held fixed. This is a model sensitivity check.
5. In **Risk simulator**, download **Example CSV**, load it using the file picker, then choose **Download scores**. The three examples should receive High, Medium and Low bands. The browser scores rows locally.
6. In **Model report**, inspect the baseline comparison and the observed churn rate in each risk band.

The dashboard embeds the trained model and test sample, so it works without a Python install, an API key, a local server or a database service. To change the included data or model, rebuild the dashboard.

## Power BI and Tableau

The [desktop reports](bi/README.md) use the same 629 historical predictions. Both include their data and a contact limit control. Extract the full repository before opening either file.

- **Power BI Desktop** — Open [Switchboard.pbip](bi/PowerBI/Switchboard.pbip), then select **Home → Refresh**. Explore Outreach planner and Customer review.
- **Tableau Desktop or Reader** — Open [Switchboard.twbx](bi/Tableau/Switchboard.twbx). Compare the shortlist with the full cohort on Model check.

## What the model predicts

The [UCI Iranian Churn dataset](https://doi.org/10.24432/C5JW3Z) records customer activity in months 1–9 and the churn outcome at month 12. The nine predictors describe service use, plan, subscription length, complaints, failed calls and charge band. Account status, age, age group and the undocumented customer value index are excluded. Charge band is an ordinal code. No monetary savings are inferred.

- **Preparation.** Python verifies the CSV, preserves repeated observations, and loads them into SQLite. [The SQL view](sql/features.sql) selects the inputs. Customer IDs are row references generated for this project.
- **Leakage control.** The 3,150 observations contain 2,785 distinct input profiles. Identical profiles always travel together across the split and training folds. Training uses 2,521 rows, with 629 held out. A time-based split is unavailable because all records belong to one study period.
- **Training.** A 150-tree gradient boosting classifier uses depth 3, a minimum of 10 records per leaf and a 0.06 learning rate. A logistic calibrator learns from out-of-fold scores across five grouped folds, with one prediction per training row. The final classifier fits all training rows. A constant model and a standardised logistic regression provide baselines.
- **Scoring.** Each tree contributes to a calibrated log-odds score. The browser and command-line scorer use the same numeric tree representation. Every exported training and test probability is checked against scikit-learn during the build.
- **Prioritisation.** Rank by descending risk and then by row ID to break ties. Bands are Low below 20%, Medium from 20% to below 50%, and High from 50%. The contact limit is independent of these display bands.

## Results on unseen profiles

| Model | ROC AUC ↑ | Average precision ↑ | Brier loss ↓ |
| --- | ---: | ---: | ---: |
| Training prevalence | 0.500 | 0.157 | 0.133 |
| Logistic regression | 0.914 | 0.739 | 0.073 |
| Calibrated boosted trees | **0.962** | **0.852** | **0.055** |

ROC AUC measures pairwise ranking. Average precision summarises precision as recall increases. Brier loss measures the mean squared error of probabilities. The 95% percentile bootstrap interval for ROC AUC is 0.942–0.979, using 500 resamples of entire test profiles. This interval holds the fitted model fixed.

| Contact budget | Churners found | Customers who stayed | Precision | Recall |
| ---: | ---: | ---: | ---: | ---: |
| 50 | 49 | 1 | 98.0% | 49.5% |
| 100 | 73 | 27 | 73.0% | 73.7% |
| 629 | 99 | 530 | 15.7% | 100.0% |

The next 50 calls after the first 50 would reach 24 additional churners in this historical sample. With 100 calls, 26 churners remain outside the list. Ties can make the result sensitive to the order of records at a cutoff.

### Limits

The files have no stable account identifiers, dated cohorts or recorded outreach treatments. Only 2 of the 46 contract customers in the test set churned. That is too few events to assess contract churn reliably. The high band averages 81.9% predicted risk against 76.9% observed. Check calibration on later data, assess segment performance and test retention offers using a randomised comparison before operational use. A high score alone does not justify an adverse decision.

## Optional developer tools

Run commands from the extracted project folder. On Windows, click the folder address bar, type `cmd` and press Enter. With Python 3.10 or later, these commands need only the standard library.

```bash
python verify.py
python score.py data/example.csv local_scores.csv
```

The scorer expects the same nine integer columns in the same order as [the template](data/example.csv). It rejects unsupported ranges, missing values and existing output paths. Each result identifies the source line, counting the header as line 1. Keep private files outside the repository. If the output already exists, choose a new filename.

**SQL.** Open [outputs/churn.sqlite](outputs/churn.sqlite) with a SQLite viewer and run the statements in [sql/analysis.sql](sql/analysis.sql) one at a time. Query 2 should return zero rows. Query 3 reproduces the top-100 result. [Power BI measures](docs/power-bi.md) use the same holdout scores.

**Rebuild the model on Windows** with Python 3.12 and the pinned training dependencies.

```bat
py -3.12 -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python train.py
.venv\Scripts\python verify.py
.venv\Scripts\python docs/report.py
```

On macOS or Linux, use `python3.12 -m venv .venv` and replace the interpreter in the next four commands with `.venv/bin/python`. To edit only the dashboard, change the files under [src](src) and run `python build.py`. With Node.js 18 or later, run `node tests/engine.test.js` to compare all 629 browser scores and check every valid contact limit. Both builds write the local HTML. The hosted copy is a separate deployment.

## Data credit

Iranian Churn [Dataset] (2020). UCI Machine Learning Repository. [DOI 10.24432/C5JW3Z](https://doi.org/10.24432/C5JW3Z). [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). See the [source, transformations and quality notes](data/README.md).
