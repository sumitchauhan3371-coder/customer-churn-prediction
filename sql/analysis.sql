-- Query 1. Reconcile the grouped holdout with the original sample.
SELECT split, COUNT(*) AS records, COUNT(DISTINCT profile_group) AS profiles,
       SUM(churn) AS churned, ROUND(AVG(churn)*100,2) AS churn_rate_pct
FROM observations GROUP BY split ORDER BY split;

-- Query 2. Any result would indicate an identical feature profile crossed the split.
SELECT profile_group
FROM observations GROUP BY profile_group HAVING COUNT(DISTINCT split)>1;

-- Query 3. How much better than random selection is a 100-account list?
WITH ranked AS (
  SELECT *, ROW_NUMBER() OVER (ORDER BY probability DESC,customer_id) AS pos
  FROM holdout
)
SELECT COUNT(*) AS accounts, SUM(churn) AS captured,
       ROUND(AVG(churn)*100,2) AS precision_pct,
       ROUND(SUM(churn)*100.0/(SELECT SUM(churn) FROM ranked),2) AS recall_pct,
       ROUND(AVG(churn)/(SELECT AVG(churn) FROM ranked),2) AS lift
FROM ranked WHERE pos<=100;

-- Query 4. Calibration at the dashboard's descriptive cut-offs.
SELECT risk_band, COUNT(*) AS accounts, ROUND(100*AVG(probability),2) AS predicted_pct,
       ROUND(100*AVG(churn),2) AS actual_pct
FROM holdout GROUP BY risk_band ORDER BY AVG(probability) DESC;

-- Query 5. Segment sizes matter when interpreting a rate.
SELECT plan_code, complaint, COUNT(*) AS accounts,
       SUM(churn) AS churned, ROUND(AVG(churn)*100,2) AS actual_pct
FROM holdout GROUP BY plan_code,complaint ORDER BY accounts DESC;

-- Query 6. Review the largest estimated risks that turned out to be false positives.
SELECT customer_id, tenure_months, calls, complaint, ROUND(probability*100,1) AS risk_pct
FROM holdout WHERE probability>=0.5 AND churn=0
ORDER BY probability DESC, customer_id LIMIT 10;
