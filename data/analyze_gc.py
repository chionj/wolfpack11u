"""Pitch-by-pitch analysis for the report's Pitch by Pitch tab (DATA.gc in index.html).

python3 analyze_gc.py  -> writes gc.json next to this file (not committed; update_report.py reads it).
Works from the name-free files in raw/ via parse_gc.load_all().
"""
import json, os, re
from collections import Counter, defaultdict
from parse_gc import load_all, GAMES

HERE = os.path.dirname(os.path.abspath(__file__))
US = 'NC Wolfpack 11U'
SWING = set('SFTXU')
STRIKE = set('CSFTUX')
HITS = {'Single': 1, 'Double': 2, 'Triple': 3, 'Home Run': 4}
SIDE = {'3B': 'L', 'SS': 'L', 'LF': 'L', 'P': 'C', 'C': 'C', 'CF': 'C', '1B': 'R', '2B': 'R', 'RF': 'R'}
OF = {'LF', 'CF', 'RF'}
NOT_AB = {'Walk', 'Intentional Walk', 'Hit By Pitch', 'Sacrifice Fly', 'Sacrifice Bunt', "Catcher's Interference"}


def is_k(pa):
    return pa['label'] in ('Strikeout', 'Dropped 3rd Strike')


def reached(pa):
    L = pa['label']
    if L in HITS or L in ('Walk', 'Intentional Walk', 'Hit By Pitch', 'Error', "Fielder's Choice", "Catcher's Interference"):
        return True
    return L == 'Dropped 3rd Strike' and 'reaches' in pa['desc']


def onb(pa):
    return pa['label'] in HITS or pa['label'] in ('Walk', 'Intentional Walk', 'Hit By Pitch')


def new_acc():
    return Counter()


def add_pitches(c, pa):
    """Pitches from an unfinished plate appearance: pitch-level totals only."""
    st = 0
    for p in pa['seq']:
        c['pit'] += 1
        if p in SWING: c['sw'] += 1
        if p in STRIKE: c['str'] += 1
        if p == 'S': c['wh'] += 1
        if p == 'C': c['cstr'] += 1
        if p in 'FTU': c['foul'] += 1


def add_pa(c, pa, leadoff):
    """Accumulate one complete plate appearance into counter c."""
    s = pa['seq']
    c['PA'] += 1
    c['pit'] += len(s); c['pitPA'] += len(s)
    b = st = 0
    hit2 = hit3 = full = False
    for i, p in enumerate(s):
        if st == 2:
            hit2 = True
            c['p2k'] += 1
            if p in SWING: c['sw2k'] += 1
            if p == 'S': c['wh2k'] += 1
            if p in 'FTU': c['foul2'] += 1
        if b == 3: hit3 = True
        if b == 3 and st == 2: full = True
        if p in SWING: c['sw'] += 1
        if p in STRIKE: c['str'] += 1
        if p == 'S': c['wh'] += 1
        if p == 'C': c['cstr'] += 1
        if p in 'FTU': c['foul'] += 1
        if p in 'BI': b += 1
        elif p in 'CS': st += 1
        elif p in 'FTU' and st < 2: st += 1
    if st == 2: hit2 = True
    if b == 3: hit3 = True
    if s:
        f = s[0]
        if f in SWING: c['fpSw'] += 1
        if f in STRIKE: c['fpStr'] += 1; c['fsPA'] += 1; c['fsReach'] += reached(pa)
        else: c['fbPA'] += 1; c['fbReach'] += reached(pa)
        if f == 'X': c['fpX'] += 1
    k = is_k(pa)
    if hit2: c['r2'] += 1; c['surv'] += (not k)
    if hit3: c['r3'] += 1
    if full: c['full'] += 1
    if k:
        if s and s[-1] == 'C': c['KL'] += 1
        else: c['KS'] += 1
    L = pa['label']
    if L in ('Walk', 'Intentional Walk'): c['BB'] += 1
    if L == 'Hit By Pitch': c['HBP'] += 1
    h = L in HITS
    ab = not (L in NOT_AB) and not (L == 'Runner Out')
    c['AB'] += ab; c['H'] += h; c['TB'] += HITS.get(L, 0)
    c['reach'] += reached(pa); c['onb'] += onb(pa)
    if 'X' in s:
        if True:
            c['BIP'] += 1
            if pa['bb']: c[pa['bb']] += 1
            c['hard'] += pa['hard']
            if h:
                c['BIPH'] += 1
                if pa['bb']: c[pa['bb'].lower() + 'H'] += 1
            if L == 'Error': c['BIPE'] += 1
            if pa['fpos']:
                c['side' + SIDE[pa['fpos']]] += 1
                c['toOF' if pa['fpos'] in OF else 'toIF'] += 1
    bases = pa['start']['bases']; outs = pa['start']['outs']
    risp = 2 in bases or 3 in bases
    for tag, cond in (('risp', risp), ('risp2', risp and outs == 2), ('on', bool(bases)), ('empty', not bases)):
        if cond:
            c[tag + 'PA'] += 1; c[tag + 'AB'] += ab; c[tag + 'H'] += h
            c[tag + 'Onb'] += onb(pa)
            if tag == 'risp': c['rispK'] += k
    if leadoff:
        c['loPA'] += 1; c['loOn'] += reached(pa)


def finish(c, name):
    r = lambda a, b, n=1: round(a / b * 100, n) if b else 0.0
    rn = lambda a, b: round(a / b * 100, 1) if b else None
    d = dict(name=name, PA=c['PA'], pit=c['pit'], ppa=round(c['pitPA'] / c['PA'], 2) if c['PA'] else 0.0,
             swPct=r(c['sw'], c['pit']), whPct=r(c['wh'], c['sw']), cstrPct=r(c['cstr'], c['pit']), foulPct=r(c['foul'], c['sw']),
             fpSwPct=r(c['fpSw'], c['PA']), fpStrPct=r(c['fpStr'], c['PA']), fpX=c['fpX'],
             sw2kPct=rn(c['sw2k'], c['p2k']), wh2kPct=rn(c['wh2k'], c['sw2k']), r2=c['r2'], survPct=rn(c['surv'], c['r2']),
             foul2=c['foul2'], r3=c['r3'], full=c['full'], KL=c['KL'], KS=c['KS'], BB=c['BB'], HBP=c['HBP'], BIP=c['BIP'],
             gbPct=r(c['GB'], c['BIP']), ldPct=r(c['LD'], c['BIP']), fbPct=r(c['FB'], c['BIP']), puPct=r(c['PU'], c['BIP']), buPct=r(c['BU'], c['BIP']),
             GB=c['GB'], LD=c['LD'], FB=c['FB'], PU=c['PU'], BU=c['BU'], hard=c['hard'], BIPH=c['BIPH'], BIPE=c['BIPE'],
             bipAvg=round(c['BIPH'] / c['BIP'], 3) if c['BIP'] else 0.0, sideL=c['sideL'], sideC=c['sideC'], sideR=c['sideR'],
             toOF=c['toOF'], toIF=c['toIF'], ldH=c['ldH'], gbH=c['gbH'], fbH=c['fbH'])
    for t in ('risp', 'risp2', 'on', 'empty'):
        d[t + 'PA'] = c[t + 'PA']; d[t + 'AB'] = c[t + 'AB']; d[t + 'H'] = c[t + 'H']
        if t in ('risp', 'empty', 'on'): d[t + 'Onb'] = c[t + 'Onb']
    d['rispK'] = c['rispK']
    for k in ('loPA', 'loOn', 'AB', 'H', 'TB', 'reach', 'onb', 'fsPA', 'fsReach', 'fbPA', 'fbReach'): d[k] = c[k]
    return d


POSN = r'(pitcher|catcher|first baseman|second baseman|third baseman|shortstop|left fielder|center fielder|right fielder)'


def runner_events(pa):
    """(kind, runner) for each runner event in a play, in order."""
    out = []
    for e in pa['ev']:
        m = re.match(r'^(.*?) ?steals (2nd|3rd)$', e)
        if m: out.append(('SB' + m[2][0], m[1])); continue
        m = re.match(r'^(.*?) ?scores on steal of home$', e)
        if m: out.append(('SBh', m[1])); continue
        m = re.match(r'^(.*?) ?caught stealing', e)
        if m: out.append(('CS', m[1])); continue
        m = re.match(r'^(.*?) ?picked off', e)
        if m: out.append(('PO', m[1])); continue
        m = re.match(r'^(.*?) ?scores on (?:a )?(?:wild pitch|passed ball)', e)
        if m: out.append(('WPPBH', m[1])); continue
        m = re.match(r'^(.*?) ?advances to \w+ on (?:a )?(?:wild pitch|passed ball)', e)
        if m: out.append(('WPPB', m[1])); continue
        m = re.match(r'^(.*?) ?advances to \w+ on defensive indifference', e)
        if m: out.append(('DI', m[1])); continue
    out += [('PKA', None)] * sum(1 for x in pa['toks'] if x.startswith('P'))
    return out


def extra_bases(pa):
    """Runners' extra-base chances on a single or double: (runner, took_extra, out_advancing)."""
    L = pa['label']
    if L not in ('Single', 'Double') or pa['incomplete']: return []
    bases = pa['start']['bases']; d = pa['desc']; res = []
    for base, runner in bases.items():
        if L == 'Single' and base == 3: continue
        if L == 'Double' and base != 1: continue
        need = 3 if (L == 'Single' and base == 1) else 4
        scored = re.search(re.escape(runner) + r' scores', d) is not None
        to3 = re.search(re.escape(runner) + r' advances to 3rd', d) is not None
        out = re.search(re.escape(runner) + r' (out advancing|is out)', d) is not None
        took = scored if need == 4 else (scored or to3)
        res.append((runner, took, out))
    return res


def main():
    A = load_all()
    acc = defaultdict(Counter); pacc = defaultdict(Counter); team = {'us': Counter(), 'opp': Counter()}
    counts = {'us': defaultdict(Counter), 'opp': defaultdict(Counter)}
    games = defaultdict(set); R = defaultdict(Counter)
    fld = defaultdict(Counter); csby = Counter(); boxE = Counter()
    for g in GAMES:
        v = A[g]
        for part in (v['box'][US]['extra'].get('E') or '').split(', '):
            if part:
                m = re.match(r'^(.+?)(?: (\d+))?$', part); boxE[m[1]] += int(m[2] or 1)
        first_in_half = set()
        for pa in v['pas']:
            side = pa['batting']; t = team[side]
            pc = pacc[pa['pitcher']] if side == 'opp' else None
            # runner events (also on plays that did not finish)
            for kind, runner in runner_events(pa):
                if runner and side == 'us':
                    R[runner]['SB' if kind in ('SB2', 'SB3', 'SBh') else kind] += kind in ('SB2', 'SB3', 'SBh', 'CS', 'PO', 'DI')
                    if kind in ('SB2', 'SB3', 'SBh'): R[runner][kind] += 1
                    if kind in ('WPPB', 'WPPBH'): R[runner]['WPadv'] += 1
                if kind in ('SB2', 'SB3'): t['SB'] += 1
                elif kind == 'SBh': t['SBH'] += 1
                else: t[kind] += 1
                if kind == 'WPPBH': t['WPPB'] += 0
                if pc is not None:
                    pc[{'SB2': 'sbA', 'SB3': 'sbA', 'SBh': 'sbA', 'CS': 'csA', 'PO': 'poA', 'PKA': 'pkA', 'WPPB': 'wppbA', 'WPPBH': 'wppbA', 'DI': 'diA'}[kind]] += 1
            toks = pa['toks']
            for j, x in enumerate(toks[:-1]):
                if side == 'opp' and x.startswith('{') and ('caught stealing' in x or 'picked off' in x):
                    m = re.match(r'^\{' + POSN + r' (.+)\}$', toks[j + 1])
                    if m: csby[(m[2], m[1])] += 1
            for runner, took, out in extra_bases(pa):
                c = R[runner] if side == 'us' else Counter()
                c['XBo'] += 1; c['XB'] += took; c['XBout'] += out
                t['XBo'] += 1; t['XB'] += took; t['XBout'] += out
            if pa['incomplete']:
                add_pitches(t, pa)
                if pc is not None: add_pitches(pc, pa)
                continue
            key = (pa['inn'], pa['half']); lead = key not in first_in_half; first_in_half.add(key)
            add_pa(t, pa, lead)
            if side == 'us':
                add_pa(acc[pa['batter']], pa, lead); games[pa['batter']].add(g)
            else:
                add_pa(pc, pa, lead)
                if 'X' in pa['seq'] and pa['fpos'] and pa['fname']:
                    f = fld[(pa['fname'], pa['fpos'])]; f['BIP'] += 1
                    if pa['label'] in HITS: f['H'] += 1
                    elif pa['label'] == 'Error': f['E'] += 1
                    else: f['O'] += 1
            b = st = 0; seen = set()
            for p in pa['seq']:
                cnt = f'{b}-{st}'
                if cnt not in seen:
                    seen.add(cnt); c = counts[side][cnt]
                    c['PA'] += 1; c['reach'] += reached(pa) and pa['label'] != "Catcher's Interference"; c['K'] += is_k(pa)
                    c['BB'] += pa['label'] in ('Walk', 'Intentional Walk'); c['H'] += pa['label'] in HITS
                if p in 'BI': b += 1
                elif p in 'CS': st += 1
                elif p in 'FTU' and st < 2: st += 1
    hitters = []
    for n, c in acc.items():
        d = finish(c, n); d['games'] = len(games[n])
        for k in ('SB', 'SB2', 'SB3', 'SBh', 'CS', 'PO', 'WPadv', 'DI', 'XB', 'XBo', 'XBout'): d[k] = R[n][k]
        hitters.append(d)
    pitchers = []
    for n, c in pacc.items():
        d = finish(c, n); d['BF'] = c['PA']; d['LOface'] = c['loPA']; d['LOon'] = c['loOn']
        for k in ('sbA', 'csA', 'pkA', 'poA', 'wppbA'): d[k] = c[k]
        d['strPct'] = round(c['str'] / c['pit'] * 100, 1) if c['pit'] else 0.0
        pitchers.append(d)
    tm = {}
    for s_ in ('us', 'opp'):
        tm[s_] = finish(team[s_], s_)
        for k in ('SB', 'SBH', 'CS', 'PO', 'WPPB', 'WPPBH', 'DI', 'PKA', 'XB', 'XBo', 'XBout'): tm[s_][k] = team[s_][k]
    out = dict(hitters=hitters, pitchers=pitchers, team=tm,
               fielders=[dict(name=n, pos=p, BIP=c['BIP'], O=c['O'], H=c['H'], E=c['E']) for (n, p), c in fld.items()],
               csBy=[dict(name=n, pos=p, n=k) for (n, p), k in csby.items()], boxE=dict(boxE),
               counts={s_: {k: dict(c) for k, c in counts[s_].items()} for s_ in counts}, nGames=len(GAMES),
               nPA={s_: team[s_]['PA'] for s_ in team}, nPit={s_: team[s_]['pit'] for s_ in team})
    json.dump(out, open(os.path.join(HERE, 'gc.json'), 'w'))
    return out


if __name__ == '__main__':
    o = main(); print('gc.json:', len(o['hitters']), 'hitters,', len(o['pitchers']), 'pitchers')
