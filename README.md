# Switchboard · Customer churn prediction

**Python · Streamlit · SQLite**   |   [Run locally](#run-the-dashboard)   |   [Test results](https://github.com/sumitchauhan3371-coder/customer-churn-prediction/actions/workflows/test.yml)

A telecom retention team can call 100 customers. If it starts with the highest predicted risks, how many of the customers who leave will it reach?

**73 of 99 churners** were in the first 100 accounts on a 629-record test set. A random list of the same size would contain 15.7 churners on average. This measures ranking quality. The study did not test whether calls prevented churn.

[Power BI and Tableau](bi/README.md) · [Data dictionary](data/README.md) · [SQL analysis](sql/analysis.sql) · [Model results](data/metrics.json)

![Cumulative capture curve showing 73 of 99 churners in the top 100 accounts, with 4.64 times the expected yield of random selection.](docs/capture.svg)

## Explore the data

- **Outreach planner** compares a ranked list with random calls. Change the limit to 50 to capture 49 recorded churners. Set cost per call, retention value and hypothetical success rate to inspect break-even. Net value equals churners reached × assumed success rate × value per retained customer minus contact cost.
- **Customer review** filters by risk band, complaint and ID. Download the filtered rows or the complete shortlist.
- **Risk simulator** starts with C2350. Set the complaint flag to zero and compare the score with the original. This shows model sensitivity.
- **Batch scoring** checks the nine columns in the [sample](data/example.csv). Use anonymous data only. File contents reach the running Python server and are processed in memory.
- **Model checks** compares the fitted model with two baselines and shows predicted versus observed churn in 20-point risk bands.

## Run the dashboard

Use Python 3.12. Download the ZIP from **Code**, extract it and open a terminal in the directory containing `app.py`. On Windows, run these commands in PowerShell.

```powershell
py -3.12 -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m streamlit run app.py
```

For macOS or Linux, use `python3.12 -m venv .venv` and replace `.venv\Scripts\python` with `.venv/bin/python`. Once installed, the app reads the bundled snapshot locally. No account, API key or data download is needed to explore it. Stop the server with Ctrl+C.

## Export the data

Run `python -m src.dataset` from the project folder to export the 629 holdout predictions in `holdout.csv`. The command works offline and replaces matching CSV files in `exports/`. On Windows, use `.venv\Scripts\python -m src.dataset`.

## Verify the results

Run in the same environment. On Windows, substitute `.venv\Scripts\python` for `python` below.

```bash
python verify.py
python -m unittest discover -s tests -v
```

### Browser test

GitHub Actions checks the chart at desktop and phone widths and verifies the downloaded CSV row count. To repeat the check with Chrome installed, run `python -m pip install playwright==1.56.0` and then `python tests/browser_check.py` with port 8501 free.

## Power BI and Tableau

The [desktop reports](bi/README.md) use the same 629 historical predictions. Both include their data and a contact limit control. Extract the full repository before opening either file.

- **Power BI Desktop** — Open [Switchboard.pbip](bi/PowerBI/Switchboard.pbip), then select **Home → Refresh**. Explore Outreach planner and Customer review.
- **Tableau Desktop or Reader** — Open [Switchboard.twbx](bi/Tableau/Switchboard.twbx). Compare the shortlist with the full cohort on Model check.

## What the model predicts

The [UCI Iranian Churn dataset](https://doi.org/10.24432/C5JW3Z) records customer activity in months 1–9 and the churn outcome at month 12. The nine predictors describe service use, plan, subscription length, complaints, failed calls and charge band. Account status, age, age group and the undocumented customer value index are excluded. Charge band is an ordinal code. No monetary savings are inferred.

- **Preparation.** Python verifies the CSV, preserves repeated observations, and loads them into SQLite. [The SQL view](sql/features.sql) selects the inputs. Customer IDs are row references generated for this project.
- **Leakage control.** The 3,150 observations contain 2,785 distinct input profiles. Identical profiles always travel together across the split and training folds. Training uses 2,521 rows, with 629 held out. A time-based split is unavailable because all records belong to one study period.
- **Training.** A 150-tree gradient boosting classifier uses depth 3, a minimum of 10 records per leaf and a 0.06 learning rate. A logistic calibrator learns from out-of-fold scores across five grouped folds, with one prediction per training row. The final classifier fits all training rows. A constant model and a standardised logistic regression provide baselines.
- **Scoring.** Each tree contributes to a calibrated log-odds score. The Streamlit app and command-line scorer use the same numeric tree representation. Every exported training and test probability is checked against scikit-learn during the build.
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
python -m src.score data/example.csv local_scores.csv
```

The scorer expects the same nine integer columns in the same order as [the template](data/example.csv). It rejects unsupported ranges, missing values and existing output paths. Each result identifies the source line, counting the header as line 1. Keep private files outside the repository. If the output already exists, choose a new filename.

**SQL.** Open [data/churn.sqlite](data/churn.sqlite) with a SQLite viewer and run the statements in [sql/analysis.sql](sql/analysis.sql) one at a time. Query 2 should return zero rows. Query 3 reproduces the top-100 result. [Power BI measures](bi/README.md#power-bi-measures) use the same holdout scores.

## Rebuild the model

Install the full training environment in the same virtual environment. Training checks all probabilities against scikit-learn before saving. Back up any manual report edits before regenerating them.

```bash
python -m pip install -r requirements-train.txt
python -m src.train
python -m bi.build
python -m docs.report
python verify.py
```

## Data credit

Iranian Churn [Dataset] (2020). UCI Machine Learning Repository. [DOI 10.24432/C5JW3Z](https://doi.org/10.24432/C5JW3Z). [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). See the [source, transformations and quality notes](data/README.md).
