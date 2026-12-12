"""Check the plays against GameChanger's box scores: python3 validate.py [game ...]
Per hitter: AB, H, BB, SO (and HBP from the notes); per pitcher: batters faced, H, BB, SO; runs by inning vs the line score."""
import re, sys, os
from collections import Counter, defaultdict
from parse_gc import load_all, GAMES

HERE = os.path.dirname(os.path.abspath(__file__))
HITS = ('Single', 'Double', 'Triple', 'Home Run')
NOT_AB = ('Walk', 'Intentional Walk', 'Hit By Pitch', 'Sacrifice Fly', 'Sacrifice Bunt', "Catcher's Interference")
A = load_all()
games = sys.argv[1:] or GAMES
bad = 0
for g in games:
    v = A[g]; box = v['box']; opp = v['opp']
    probs = []
    for side, team, pteam in (('us', 'NC Wolfpack 11U', opp), ('opp', opp, 'NC Wolfpack 11U')):
        bat = defaultdict(Counter); pit = defaultdict(Counter)
        for pa in v['pas']:
            if pa['batting'] != side or pa['incomplete']: continue
            L = pa['label']; c = bat[pa['batter']]; p = pit[pa['pitcher']]
            c['AB'] += L not in NOT_AB; c['H'] += L in HITS; c['BB'] += L in ('Walk', 'Intentional Walk')
            c['SO'] += L in ('Strikeout', 'Dropped 3rd Strike')
            p['BF'] += 1; p['H'] += L in HITS; p['BB'] += L in ('Walk', 'Intentional Walk'); p['SO'] += L in ('Strikeout', 'Dropped 3rd Strike')
        for b in box[team]['bat']:
            c = bat.get(b['name'], Counter())
            for k in ('AB', 'H', 'BB', 'SO'):
                if c[k] != b[k]: probs.append(f"{side} bat {b['name']} {k} plays {c[k]} box {b[k]}")
        for b in box[pteam]['pit']:
            p = pit.get(b['name'], Counter())
            bf = box[pteam]['Batters Faced'].get(b['name'], 0)
            if p['BF'] != bf: probs.append(f"{side} pit {b['name']} BF plays {p['BF']} box {bf}")
            for k in ('H', 'BB', 'SO'):
                if p[k] != b[k]: probs.append(f"{side} pit {b['name']} {k} plays {p[k]} box {b[k]}")
    # runs by inning
    hdr = open(os.path.join(HERE, 'raw', f'box_{g}.txt')).readline()
    lines = re.findall(r'((?:\d+|X)(?:\t(?:\d+|X))+)', hdr.split('R\tH\tE')[0])
    lu, lo = lines[1].split('\t'), lines[2].split('\t')
    if hdr.index('NC Wolfpack 11U') > hdr.index(opp): lu, lo = lo, lu
    runs = {'us': Counter(), 'opp': Counter()}
    for pa in v['pas']:
        runs[pa['batting']][pa['inn']] += len(pa['runs_play']) + len(pa['runs_pitch'])
    for side, ln in (('us', lu), ('opp', lo)):
        for i, x in enumerate(ln, 1):
            if x.isdigit() and runs[side][i] != int(x): probs.append(f'runs {side} inning {i}: plays {runs[side][i]} line {x}')
    print(g, 'OK' if not probs else f'{len(probs)} differences')
    for p in probs: print('   ', p)
    bad += len(probs)
