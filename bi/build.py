"""Rebuild both BI projects using only the standard library and the tested predictions."""
import csv
import io
import json
from pathlib import Path
from powerbi import make_powerbi
from tableau import make_tableau

HERE = Path(__file__).resolve().parent
DATA = HERE.parent / 'outputs'
# Field names and types are shared so both native engines receive the same table.
TYPES = dict(Customer='string', Priority='int64', Risk='double', Band='string',
             Plan='string', Complaint='string', Tenure='int64', Calls='int64',
             Messages='int64', Outcome='string', Churn='int64', Accounts='int64',
             Cumulative='double', RandomShare='double', BandOrder='int64',
             FailedCalls='int64', ChargeBand='int64', CallSeconds='int64', DistinctNumbers='int64')


def snapshot():
    with (DATA / 'holdout.csv').open(encoding='utf-8-sig', newline='') as f:
        items = sorted(csv.DictReader(f), key=lambda r: (-float(r['probability']),r['customer_id']))
    metrics = json.loads((DATA / 'metrics.json').read_text())
    n = len(items)
    total = sum(int(i['churn']) for i in items)
    if n != metrics['test'] or total != metrics['positives'] or len({r['customer_id'] for r in items}) != n:
        raise ValueError('Holdout and evaluation results disagree')
    out = io.StringIO(newline='')
    writer = csv.writer(out, lineterminator='\r\n')
    writer.writerow(TYPES)
    found = 0
    for rank,r in enumerate(items,1):
        y = int(r['churn'])
        found += y
        p = float(r['probability'])
        expected = 'High' if p>=.5 else 'Medium' if p>=.2 else 'Low'
        if not 0<=p<=1 or expected!=r['risk_band'] or y not in (0,1):
            raise ValueError(r['customer_id'])
        writer.writerow([r['customer_id'],rank,r['probability'],expected,
                         {'1':'Pay as you go','2':'Contract'}[r['plan_code']],
                         {'1':'Yes','0':'No'}[r['complaint']],r['tenure_months'],r['calls'],
                         r['sms'],'Churned' if y else 'Stayed',y,1,found/total,rank/n,
                         ['High','Medium','Low'].index(expected)+1,r['failed_calls'],
                         r['charge_band'],r['call_seconds'],r['distinct_numbers']])
    return out.getvalue().encode('utf-8'), n


if __name__ == '__main__':
    data, size = snapshot()
    make_powerbi(HERE / 'PowerBI', data, TYPES, size)
    make_tableau(HERE / 'Tableau', data, TYPES, size)
    print(f'Built both reports from {size} scored customers.')
