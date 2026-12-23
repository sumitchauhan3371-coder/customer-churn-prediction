"""Render the GitHub figure directly from the saved holdout predictions."""
import csv
from itertools import accumulate
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
with (ROOT / "outputs/holdout.csv").open() as f:
    records = list(csv.DictReader(f))
found = [0, *accumulate(int(r["churn"]) for r in records)]
n, total, k = len(records), found[-1], 100
cx = lambda i: 103 + 654*i/n
cy = lambda v: 308 - 200*v/total
parts = ['''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1120 405" width="1120" height="405" role="img" aria-labelledby="title">
<title id="title">Observed churn capture for the ranked test set and a random contact policy</title>
<rect width="1120" height="405" rx="19" fill="#151833"/>
<g font-family="Arial, sans-serif" fill="#ffffff">
<text x="40" y="47" font-size="24" font-weight="bold">Churn capture by contact limit</text>
<text x="40" y="76" font-size="16" fill="#c7cbe3">Share of all churners reached, ranked by predicted risk</text>
''']
for j in [0, 25, 50, 75, 100]:
    y = 308-2*j
    parts.append(f'<path stroke="#393f61" stroke-dasharray="4 4" d="M103 {y}h654"/><text x="90" y="{y+5}" text-anchor="end" font-size="14" fill="#c5cae0">{j}%</text>')
for j in [0,100,200,300,400,500,n]:
    parts.append(f'<text x="{cx(j):.2f}" y="334" text-anchor="middle" font-size="14" fill="#c5cae0">{j}</text>')
path="M103 308"+''.join(f'H{cx(j):.2f}V{cy(found[j]):.2f}' for j in range(1,n+1) if found[j]>found[j-1])+'H757'
parts.append(f'''<path d="{path}V308Z" fill="#302e5d"/>
<path d="M103 308L757 108" stroke="#bec5e2" stroke-width="2" stroke-dasharray="7 6" fill="none"/>
<path d="{path}" stroke-linejoin="round" stroke="#ada5ff" stroke-width="3.3" fill="none"/>
<path d="M{cx(k):.2f} 308V{cy(found[k]):.2f}" stroke="#69e0c3" stroke-dasharray="4 3" stroke-width="2"/>
<circle cx="{cx(k):.2f}" cy="{cy(found[k]):.2f}" r="6" stroke="#151833" stroke-width="2" fill="#69e0c3"/>
<text x="430" y="374" text-anchor="middle" fill="#c5cae0" font-size="16">Number of customers contacted</text>
<path d="M810 40V365" stroke="#383e5c"/>
<text x="843" y="66" font-weight="bold" font-size="15" fill="#c7cbe3" letter-spacing="1.4">TOP {k} ACCOUNTS</text>
<text x="843" y="131" font-size="49" fill="#77e1c9" font-weight="bold">{found[k]} of {total}</text>
<text x="843" y="161" font-size="17">churners found</text>
<text x="843" y="222" font-size="34" font-weight="bold">{found[k]*n/(total*k):.2f}×</text>
<text x="843" y="250" font-size="17">lift over random selection</text>
<path d="M843 304h34" stroke="#ada5ff" stroke-width="4"/>
<path d="M843 338h34" stroke="#bec5e2" stroke-width="2" stroke-dasharray="6 5"/>
<text x="892" y="310" font-size="16" fill="#e8eafa">Model ranking</text>
<text x="892" y="344" font-size="16" fill="#e8eafa">Random selection</text>
</g></svg>''')
(ROOT / "docs/capture.svg").write_text("\n".join(parts)+"\n", encoding="utf-8")
