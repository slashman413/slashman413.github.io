#!/usr/bin/env python3
"""Data and unit check for the 0050 vs 0056 monthly-investing calculator.

  etf_dca_0050_0056.py build          write data/etf_dca_0050_0056.json from the published dataset
  etf_dca_0050_0056.py check [PUBLIC] recompute and compare: this script = data file = static/js/etf-dca.js
                                      = the default table in the built HTML under PUBLIC, to the NT$1

Input is static/etf-measurements/2026-12/, the same month-end closes and TWSE dividends the page's
measured table uses. Buys at each month-end close from the start month to END inclusive; a dividend
goes to units held before its ex-date and, if reinvested, buys units at (last close - dividend).
"""
import csv, json, math, os, re, subprocess, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC, DATA, JS = (os.path.join(ROOT, p) for p in ('static/etf-measurements/2026-12', 'data/etf_dca_0050_0056.json', 'static/js/etf-dca.js'))
START, END, DEFAULT = '2009-01', '2026-11', dict(start=0, monthly=5000, lump=0, reinvest=True)
PAGES = {'en': 'blog/0050-vs-0056-taiwan-etf/index.html', 'zh-tw': 'zh-tw/blog/0050-vs-0056-taiwan-etf/index.html'}
rows = lambda f: list(csv.DictReader(open(os.path.join(SRC, f))))
idx = lambda m: (int(m[:4]) - int(START[:4])) * 12 + int(m[5:7]) - int(START[5:7])
half_up = lambda x: math.floor(x + 0.5)


def load(end):
    R = [r for r in rows('total-return-index-monthly.csv') if START <= r['month'] <= end]
    assert [idx(r['month']) for r in R] == list(range(idx(end) + 1)), 'gap in months'
    funds = {}
    for s, col in (('0050', '0050_close_split_adj'), ('0056', '0056_close')):
        div = []
        for d in rows(f'dividends-{s}-twse.csv'):
            if START <= d['ex'][:7] <= end:
                q = round(float(d['div_paid']) / float(d['div_split_adj']))  # 4 before 0050's 2025 split, else 1
                div.append([idx(d['ex']), float(d['div_split_adj']), float(d['preclose']) / q])
        funds[s] = dict(close=[float(r[col]) for r in R], div=div)
    return funds


def simulate(f, start, monthly, lump, reinvest):
    close, n = f['close'], len(f['close'])
    units = paid = cash = 0.0; flows = []
    for i in range(start, n):
        out = 0.0
        for m, d, pre in f['div']:
            if m == i:
                got = units * d; cash += got
                if reinvest: units = units * pre / (pre - d)
                else: out += got
        pay = monthly + (lump if i == start else 0)
        units += pay / close[i]; paid += pay; flows.append(pay - out)
    value = units * close[n - 1]; irr = None
    if n - 1 - start >= 12 and paid > 0:
        lo, hi = -0.9, 1.0
        for _ in range(100):
            r = (lo + hi) / 2; fv = 0.0
            for x in flows: fv = fv * (1 + r) + x
            if fv < value: lo = r
            else: hi = r
        irr = (1 + r) ** 12 - 1
    return dict(paid=paid, value=value, cash=cash, irr=irr)


def shown(r): return dict(paid=half_up(r['paid']), value=half_up(r['value']), cash=half_up(r['cash']), irr=None if r['irr'] is None else round(r['irr'] * 100, 4))


def build():
    funds = load(END)
    out = dict(
        source='Yahoo Finance month-end closes for 0050.TW and 0056.TW, corrected against official closes, and the TWSE ex-dividend record (TWT49U). Built from static/etf-measurements/2026-12/ by scripts/etf_dca_0050_0056.py.',
        fetched='2027-01-01', start=START, end=END,
        columns='close: month-end close in NT$, split-adjusted, one per month from start to end. div: [month index, dividend per share, last close before the ex-date], split-adjusted.',
        funds=funds, default={**DEFAULT, 'results': {s: shown(simulate(f, **DEFAULT)) for s, f in funds.items()}})
    with open(DATA, 'w') as fh: fh.write(re.sub(r'\n {4,}(?=[-\d\]])|(?<=\[)\n\s+(?=[-\d])', ' ', json.dumps(out, indent=1)).replace('[ ', '[') + '\n')
    print(json.dumps(out['default'], indent=1))


def check(public):
    bad = []
    def ok(c, m): print('PASS' if c else 'FAIL', m); bad.append(m) if not c else None
    D = json.load(open(DATA)); funds = load(END)
    ok(D['funds'] == funds and (D['start'], D['end']) == (START, END), 'data file matches the published CSVs')
    ok({k: D['default'][k] for k in DEFAULT} == DEFAULT, f'default scenario is {DEFAULT}')
    M = json.load(open(os.path.join(SRC, 'metrics.json')))['funds']; to_dec = load('2026-12')
    for s, f in to_dec.items():  # same 215 purchases, valued one month later = the page's measured table row
        v = simulate(f, 0, 10000, 0, True)['value'] - 10000; w = M[s]['full']['dca_value']
        ok(abs(v / w - 1) < 1e-6, f'{s}: NT$10,000 a month valued at 2026-12 = {v:,.0f}, measured table source = {w:,.0f}')
    cases = [DEFAULT] + [dict(start=a, monthly=m, lump=l, reinvest=r) for a in (0, 7, 60, 120, 196, 202, 203, 213, 214) for m, l in ((5000, 0), (0, 100000), (12345, 678900), (0, 0)) for r in (True, False)]
    js = json.loads(subprocess.run(['node', '-e', 'const d=require(process.argv[1]),c=require(process.argv[2]),q=JSON.parse(process.argv[3]);console.log(JSON.stringify(q.map(x=>Object.fromEntries(Object.keys(d.funds).map(s=>[s,c.simulate(d.funds[s],x)])))))', DATA, JS, json.dumps(cases)], check=True, capture_output=True, text=True).stdout)
    worst = 0; diff = []
    for c, j in zip(cases, js):
        for s in funds:
            p = simulate(funds[s], **c)
            for k in ('paid', 'value', 'cash'):
                worst = max(worst, abs(p[k] - j[s][k]))
                if half_up(p[k]) != half_up(j[s][k]): diff.append((c, s, k))
            if (p['irr'] is None) != (j[s]['irr'] is None) or (p['irr'] is not None and abs(p['irr'] - j[s]['irr']) > 1e-9): diff.append((c, s, 'irr'))
    ok(not diff, f'Python = JavaScript to the NT$1 in {len(cases)} scenarios x 2 funds (largest raw gap NT${worst:.1e}) {diff[:3]}')
    for s in funds:
        r = simulate(funds[s], 0, 0, 100000, True); cagr = (r['value'] / 100000) ** (12 / (len(funds[s]['close']) - 1)) - 1
        ok(abs(r['irr'] - cagr) < 1e-9, f'{s}: lump sum only, IRR {r["irr"]:.4%} = CAGR')
    now = {s: shown(simulate(f, **DEFAULT)) for s, f in funds.items()}
    ok(now == D['default']['results'], f'default recomputed = data file: {now}')
    if public:
        for lang, p in PAGES.items():
            h = re.sub(r'<script\b.*?</script>', '', open(os.path.join(public, p)).read(), flags=re.S)
            got = {(s, k): re.sub(r'[^\d.]', '', re.sub('<[^>]+>', '', v)) for s, k, v in re.findall(r'<td[^>]*?data-dca="?(\d{4})-(\w+)"?[^>]*>(.*?)</td>', h)}
            want = {(s, k): (f'{v:.1f}' if k == 'irr' else str(v)) for s, r in now.items() for k, v in r.items()}
            ok(got == want, f'{lang}: static HTML default table = script: {got}')
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    if sys.argv[1:2] == ['build']: build()
    elif sys.argv[1:2] == ['check']: check(sys.argv[2] if len(sys.argv) > 2 else None)
    else: sys.exit(__doc__)
