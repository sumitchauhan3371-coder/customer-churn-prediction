-- One row per source observation. Select only features available before month 12.
-- Omit age, age group, the non-active status proxy and the opaque customer value.
-- Retain the observed charge code 10 in seven rows. It is an ordinal, not money.
CREATE VIEW features AS
SELECT customer_id, failed_calls, complaint, tenure_months, charge_band,
       call_seconds, calls, sms, distinct_numbers, plan_code
FROM observations;
