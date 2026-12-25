"""Switchboard • Streamlit application for the historical telecom holdout."""
import csv

import pandas as pd
import streamlit as st

from src import ui
from src.dataset import DATA
from src.outreach import calibration, campaign, load, score_upload
from src.score import probability, risk_band

TEAL = "#087871"
PAGES = ["Outreach planner", "Customer review", "Risk simulator", "Batch scoring", "Model checks"]
page = ui.start("Switchboard", "Telecom retention", PAGES,
                "UCI Iranian Churn · 3,150 records\n\n629 held-out accounts · 99 churn events", "📞")
accounts, model, metrics = load()
fields = model["fields"]


def planner():
    ui.title("Outreach planner", "How many customers who later left appeared on the call list?")
    with st.sidebar:
        limit = st.slider("Contact limit", 1, len(accounts), 100, key="limit")
        st.subheader("Campaign assumptions")
        cost = st.number_input("Cost per call", 0, 10000, 10, key="cost")
        value = st.number_input("Value per retained account", 0, 100000, 500, key="value")
        rate = st.slider("Share retained if contacted (%)", 0, 100, 10, key="rate")
        st.caption("Use the same currency for both amounts. These inputs are hypothetical.")
    result = campaign(accounts, limit, cost, value, rate)
    ui.cards(("Churners reached", f"{result['found']} / {metrics['positives']}"),
             ("Precision", f"{result['precision']:.1%}"), ("Recall", f"{result['recall']:.1%}"),
             ("Lift over random", f"{result['lift']:.2f}×"))
    left, right = st.columns([1.7, 1])
    with left, st.container(border=True):
        st.subheader("Reach by call capacity")
        curve = pd.DataFrame({"Calls": range(len(accounts)+1),
                              "Risk ranking": [0] + accounts.churn.cumsum().tolist()})
        curve["Random selection"] = curve.Calls * accounts.churn.mean()
        ui.lines(curve, "Calls", ["Risk ranking", "Random selection"], [TEAL, ui.MUTED])
        st.caption(f"With {limit} calls, random selection would reach {result['random']:.1f} churners on average. "
                   f"The ranked list misses {result['missed']}.")
    with right, st.container(border=True):
        st.subheader("Campaign scenario")
        st.metric("Estimated net value", f"{result['net']:,.2f}")
        st.write(f"Call costs total **{result['spend']:,.0f}**. The scenario assumes {rate}% of the "
                 f"{result['found']} churners reached would stay because of the call.")
        be = result["break_even"]
        st.write(f"Break-even retention rate: **{be:.1%}**" if be is not None and be <= 1
                 else ("No spend to recover." if result['spend'] == 0 else "Break-even is out of reach under these assumptions."))
        st.caption("Historical outcomes measure ranking quality. The dataset contains no treatment trial.")
    shortlist = accounts.head(limit)[["priority", "customer_id", "probability", "risk_band", "complaint", "tenure_months"]]
    st.subheader(f"Top {limit} accounts")
    st.dataframe(shortlist, hide_index=True, width="stretch", height=245,
                 column_config={"priority": "Rank", "customer_id": "Account", "risk_band": "Risk band",
                                "complaint": "Complaint", "tenure_months": "Tenure (months)",
                                "probability": st.column_config.ProgressColumn("Risk", min_value=0., max_value=1., format="%.3f")})
    ui.export(shortlist, "retention_shortlist", "Download shortlist")


def customers():
    ui.title("Customer review", "Inspect the historical predictions and outcomes for a segment.")
    a, b, c = st.columns(3)
    band = a.selectbox("Risk band", ["All", "High", "Medium", "Low"])
    complaint = b.selectbox("Complaint on record", ["Either", "Yes", "No"])
    query = c.text_input("Customer ID", placeholder="C2350").strip().upper()
    rows = accounts.loc[accounts.customer_id.str.contains(query, regex=False)]
    if band != "All":
        rows = rows.loc[rows.risk_band == band]
    if complaint != "Either":
        rows = rows.loc[rows.complaint == int(complaint == "Yes")]
    if rows.empty:
        st.info("No matching accounts. Clear the ID or widen the filters.")
        return
    ui.cards(("Accounts", f"{len(rows):,}"), ("Mean predicted risk", f"{rows.probability.mean():.1%}"),
             ("Observed churn", f"{rows.churn.mean():.1%}"))
    st.dataframe(rows[["priority", "customer_id", "risk_band", "probability", "churn"]+fields],
                 width="stretch", hide_index=True)
    ui.export(rows, "customer_review")


def simulator():
    ui.title("Risk simulator", "Change a profile and compare it with its original score. Differences measure model sensitivity.")
    cid = st.selectbox("Starting account", accounts.customer_id.tolist(), key="account")
    original = accounts[accounts.customer_id == cid].iloc[0]
    names = ["Failed calls", "Complaint (0 or 1)", "Tenure in months", "Charge band", "Call seconds",
             "Calls", "Text messages", "Distinct numbers", "Plan code"]
    def reset():
        for field in fields:
            st.session_state[f"{cid}_{field}"] = int(original[field])
    st.button("Reset to original values", on_click=reset)
    values = []
    cols = st.columns(3)
    for i, (name, field, bounds) in enumerate(zip(names, fields, model["bounds"])):
        values.append(cols[i % 3].number_input(name, *bounds, int(original[field]), key=f"{cid}_{field}"))
    p = probability(model, values)
    ui.cards(("Original risk", f"{original.probability:.2%}"), ("Scenario risk", f"{p:.2%}"),
             ("Change", f"{(p-original.probability)*100:+.2f} pp"), ("Risk band", risk_band(p)))
    st.caption("High risk starts at 50%, medium at 20%. Some combinations may be rare or absent in the training data.")


def batch_page():
    ui.title("Batch scoring", "Score up to 10,000 anonymous profiles using the same nine predictors.")
    st.caption("Use sample data only. Files go to the running Streamlit server. The app does not save uploads.")
    sample = (DATA/"example.csv").read_bytes()
    st.download_button("Download example CSV", sample, "example.csv", "text/csv", on_click="ignore")
    file = st.file_uploader("CSV file up to 2 MB", type="csv")
    if not file:
        st.caption("Showing the three example profiles until you upload a file.")
    try:
        scores = score_upload(file.getvalue() if file else sample, model)
    except (ValueError, csv.Error) as exc:
        st.error(str(exc))
        return
    st.dataframe(scores, hide_index=True, width="stretch")
    ui.export(scores, "risk_scores", "Download scores")


def diagnostics():
    ui.title("Model checks", "Test split by distinct input profile. Identical profiles stay together.")
    scored = metrics["test_metrics"]["Calibrated trees"]
    lo, hi = metrics["auc_interval"]
    ui.cards(("ROC AUC", f"{scored['roc_auc']:.3f}"), ("Average precision", f"{scored['average_precision']:.3f}"),
             ("Brier loss", f"{scored['brier']:.3f}"))
    st.caption(f"95% bootstrap interval for ROC AUC: {lo:.3f} to {hi:.3f}, based on 500 grouped resamples.")
    st.dataframe(pd.DataFrame(metrics["test_metrics"]).T.round(4), width="stretch")
    st.subheader("Calibration by predicted risk")
    bands = calibration(accounts)
    st.dataframe(bands.round(4), hide_index=True, width="stretch")
    st.caption("Each row pools a 20-point probability band. A positive difference means observed churn exceeded the prediction.")
    ui.export(bands, "calibration")


[planner, customers, simulator, batch_page, diagnostics][PAGES.index(page)]()
