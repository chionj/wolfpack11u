"""Update the Wolfpack 11U Report's data from the GameChanger pulls in raw/.

python3 analyze_gc.py && python3 update_report.py <report.html>
Rewrites `const DATA = {...};` and the date-label map in the given report file in place.
New games are added; every game's batting and pitching lines are refreshed from GameChanger's box scores.
"""
import re, json, os, sys, datetime
from collections import Counter
from parse_gc import load_all

HERE = os.path.dirname(os.path.abspath(__file__))
US = 'NC Wolfpack 11U'
SRC = sys.argv[1]
s = open(SRC).read()
m = re.search(r'const DATA = (\{.*?\});\n', s, re.S)
D = json.loads(m.group(1))
A = load_all()
GC = json.load(open(os.path.join(HERE, 'gc.json')))
changes = []


def short(full):
    f = full.split(); n = f[0][0] + ' ' + ' '.join(f[1:]) if len(f) > 1 else full
    return {'N Koletsou': 'N Koletsos'}.get(n, n)


def parse_list(txt):
    out = Counter()
    for part in (txt or '').split(', '):
        if not part: continue
        mm = re.match(r'^(.+?)(?: (\d+))?$', part)
        out[short(mm[1])] += int(mm[2] or 1)
    return out


def header(g):
    return open(os.path.join(HERE, 'raw', f'box_{g}.txt')).readline()


# ---------- new games ----------
P = {p['name']: p for p in D['players']}
known = {gm['date'] for gm in D['games']}
for g, v in A.items():
    if g in known: continue
    box = v['box']; opp = v['opp']; us = box[US]
    hdr = header(g)
    lines = re.findall(r'((?:\d+|X)(?:\t(?:\d+|X))+)', hdr.split('R\tH\tE')[0])
    lu = [int(x) if x.isdigit() else x for x in lines[1].split('\t')]; lo = [int(x) if x.isdigit() else x for x in lines[2].split('\t')]
    if hdr.index(US) > hdr.index(opp): lu, lo = lo, lu
    rs = sum(x for x in lu if isinstance(x, int)); ra = sum(x for x in lo if isinstance(x, int))
    he = re.findall(r'R\tH\tE (\d+)\t(\d+)\t(\d+) (\d+)\t(\d+)\t(\d+)', hdr)[0]
    ha, hb = (he[:3], he[3:]) if hdr.index(US) < hdr.index(opp) else (he[3:], he[:3])
    D['games'].append(dict(date=g, opp=opp, result='W' if rs > ra else 'L' if rs < ra else 'T', rs=rs, ra=ra, ncwl_line=lu, opp_line=lo,
                           h_us=int(ha[1]), e_us=int(ha[2]), h_opp=int(hb[1]), e_opp=int(hb[2])))
    order = []
    for pa in v['pas']:
        if pa['batting'] == 'us' and not pa['incomplete'] and pa['batter'] not in order: order.append(pa['batter'])
    for b in us['bat']:
        n = short(b['name'])
        if n not in P:
            P[n] = dict(name=n, num=b.get('num') or '', pergame=[]); D['players'].append(P[n]); changes.append(('player', g, n, 'new player'))
        pos = (b['pos'] or '—').split(',')[0].strip()
        P[n]['pergame'].append(dict(date=g, pos=pos, order=order.index(b['name']) + 1 if b['name'] in order else len(order) + 1))
        if pos != '—' and pos not in P[n].get('positions', []): P[n].setdefault('positions', []).append(pos)
    changes.append(('game', g, 'added'))
D['games'].sort(key=lambda x: x['date'])
D['meta']['rs'] = sum(x['rs'] for x in D['games']); D['meta']['ra'] = sum(x['ra'] for x in D['games'])
w = sum(x['result'] == 'W' for x in D['games']); l = sum(x['result'] == 'L' for x in D['games']); t = sum(x['result'] == 'T' for x in D['games'])
D['meta']['record'] = f'{w}-{l}-{t}'

# ---------- batting per game ----------
for g, v in A.items():
    box = v['box'][US]; ex = box['extra']
    TB = parse_list(ex.get('TB')); SB = parse_list(ex.get('SB')); D2 = parse_list(ex.get('2B')); D3 = parse_list(ex.get('3B'))
    HBP = Counter()
    for pa in v['pas']:
        if pa['batting'] == 'us' and not pa['incomplete'] and pa['label'] == 'Hit By Pitch': HBP[short(pa['batter'])] += 1
    for b in box['bat']:
        n = short(b['name']); p = P[n]
        pg = [x for x in p['pergame'] if x['date'] == g]
        if not pg: raise SystemExit('missing pergame ' + n + ' ' + g)
        x = pg[0]
        new = dict(AB=b['AB'], R=b['R'], H=b['H'], RBI=b['RBI'], BB=b['BB'], SO=b['SO'], TB=TB.get(n, 0) or 0, SB=SB.get(n, 0), HBP=HBP.get(n, 0))
        if new['TB'] == 0 and new['H']: new['TB'] = new['H']
        diff = {k: (x.get(k), vv) for k, vv in new.items() if x.get(k) != vv}
        if diff: changes.append(('bat', g, n, diff))
        x.update(new); x['2B'] = D2.get(n, 0); x['3B'] = D3.get(n, 0)


def agg_bat(p):
    p['pergame'].sort(key=lambda x: x['date']); pg = p['pergame']
    t = {k: sum(x.get(k, 0) for x in pg) for k in ('AB', 'R', 'H', 'RBI', 'BB', 'SO', 'TB', 'SB', 'HBP', '2B', '3B')}
    t['games'] = len(pg); t['PA'] = t['AB'] + t['BB'] + t['HBP']
    avg = t['H'] / t['AB'] if t['AB'] else 0; obp = (t['H'] + t['BB'] + t['HBP']) / t['PA'] if t['PA'] else 0; slg = t['TB'] / t['AB'] if t['AB'] else 0
    t.update(avg=round(avg, 3), obp=round(obp, 3), slg=round(slg, 3), ops=round(obp + slg, 3))
    t['kpct'] = round(t['SO'] / t['PA'] * 100, 1) if t['PA'] else 0
    t['bbpct'] = round(t['BB'] / t['PA'] * 100, 1) if t['PA'] else 0
    t['orders'] = [x['order'] for x in pg]; t['orderAvg'] = round(sum(t['orders']) / len(pg), 1)
    return t


for p in D['players']: p.update(agg_bat(p))
tb = {k: sum(p[k] for p in D['players']) for k in ('PA', 'AB', 'H', 'R', 'RBI', 'BB', 'SO', 'TB', 'SB', 'HBP')}
avg = tb['H'] / tb['AB']; obp = (tb['H'] + tb['BB'] + tb['HBP']) / tb['PA']; slg = tb['TB'] / tb['AB']
tb.update(avg=round(avg, 3), obp=round(obp, 3), slg=round(slg, 3), ops=round(obp + slg, 3))
D['teamBat'] = tb

# ---------- pitching per game ----------
PI = {p['name']: p for p in D['pitchers']}
for g, v in A.items():
    box = v['box'][US]
    for b in box['pit']:
        n = short(b['name'])
        if n not in PI:
            PI[n] = dict(name=n, num=b.get('num') or '', pergame=[]); D['pitchers'].append(PI[n]); changes.append(('pit', g, n, 'new pitcher'))
        p = PI[n]
        pcs = box['Pitches-Strikes'][b['name']]; bf = box['Batters Faced'].get(b['name'], 0)
        new = dict(ip=float(b['ip']), H=b['H'], R=b['R'], ER=b['ER'], BB=b['BB'], SO=b['SO'], pc=pcs[0], st=pcs[1], bf=bf)
        pg = [x for x in p['pergame'] if x['date'] == g]
        if not pg:
            p['pergame'].append(dict(date=g, **new)); changes.append(('pit', g, n, 'added')); continue
        x = pg[0]
        diff = {k: (x.get(k), vv) for k, vv in new.items() if x.get(k) != vv}
        if diff: changes.append(('pit', g, n, diff))
        x.update(new)
    names = {short(b['name']) for b in box['pit']}
    for p in D['pitchers']:
        for x in p['pergame']:
            if x['date'] == g and p['name'] not in names: raise SystemExit('pitcher not in box ' + p['name'] + g)


def ipo(x):
    w = int(round(x * 10)); return (w // 10) * 3 + w % 10


def agg_pit(p):
    pg = sorted(p['pergame'], key=lambda x: x['date']); p['pergame'] = pg
    outs = sum(ipo(x['ip']) for x in pg)
    r = dict(apps=len(pg), outs=outs, ip=f"{outs // 3}.{outs % 3}", ipNum=round(outs / 3, 2),
             pitches=sum(x['pc'] for x in pg), strikes=sum(x['st'] for x in pg), BF=sum(x['bf'] for x in pg),
             H=sum(x['H'] for x in pg), R=sum(x['R'] for x in pg), ER=sum(x['ER'] for x in pg), BB=sum(x['BB'] for x in pg), SO=sum(x['SO'] for x in pg))
    r['era'] = round(r['ER'] * 18 / outs, 2) if outs else None
    r['stpct'] = round(r['strikes'] / r['pitches'] * 100) if r['pitches'] else 0
    r['whip'] = round((r['H'] + r['BB']) / (outs / 3), 2) if outs else None
    return r


for p in D['pitchers']: p.update(agg_pit(p))
D['meta']['nPitchers'] = len(D['pitchers'])

# ---------- pitch-by-pitch block ----------
num = {p['name']: p['num'] for p in D['players']}
for r in GC['hitters'] + GC['pitchers'] + GC['fielders']: r['num'] = num.get(r['name'], '')
GC['teamE'] = sum(x['e_us'] for x in D['games'])
D['gc'] = GC
D.pop('pitchLog', None)

s = s[:m.start(1)] + json.dumps(D, separators=(', ', ': '), ensure_ascii=False) + s[m.end(1):]
# date labels: "Oct 25 (1)" / "Oct 25 (2)" when two games share a day
ds = [x['date'] for x in D['games']]
def lab(d):
    b = datetime.date.fromisoformat(d[:10]); txt = b.strftime('%b ') + str(b.day)
    if sum(x[:10] == d[:10] for x in ds) > 1: txt += ' (2)' if d.endswith('b') else ' (1)'
    return txt
s = re.sub(r'const gd=d=>\(\{.*?\}\[d\]\|\|d\);', lambda _: 'const gd=d=>({' + ','.join(f'"{d}":"{lab(d)}"' for d in ds) + '}[d]||d);', s, count=1)
open(SRC, 'w').write(s)
print(len(changes), 'changes')
for c in changes: print(c)
print('record', D['meta']['record'], 'teamBat', {k: D['teamBat'][k] for k in ('PA', 'avg', 'obp', 'SB')})
