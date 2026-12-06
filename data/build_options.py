"""Rebuild the data block in options.html (Wolfpack Chart Options) from the report and the game database.

Run after build_db.py and after index.html has been updated:  python3 build_options.py
- games / players / pitchers: copied from the report's data in index.html
- sg (per-game splits) and pl (pitch log): built from the plays in wolfpack.db
"""
import json, os, re, sqlite3

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
HITS = {'Single': '1B', 'Double': '2B', 'Triple': '3B', 'Home Run': 'HR'}

def report_data():
    s = open(os.path.join(ROOT, 'index.html')).read()
    return json.loads(re.search(r'const DATA = (\{.*?\});\n', s, re.S).group(1))

def code_of(pa):
    L = pa['result']
    if L in HITS: return HITS[L]
    if pa['is_k']: return 'KL' if pa['k_type'] == 'L' else 'K'
    return {'Walk': 'BB', 'Intentional Walk': 'BB', 'Hit By Pitch': 'HBP', 'Ground Out': 'G', 'Batter Out': 'G',
            'Fly Out': 'F', 'Pop Out': 'F', 'Infield Fly': 'F', 'Line Out': 'L', 'Error': 'E', "Catcher's Interference": 'E',
            'Double Play': 'DP', "Fielder's Choice": 'FC', 'Sacrifice Fly': 'SF', 'Sacrifice Bunt': 'SAC',
            'Dropped 3rd Strike': 'K'}.get(L, 'inc')

def build():
    R = report_data()
    key = {p['name']: (p.get('pk') or p['num']) for p in R['players']}
    pkey = {p['name']: (p.get('pk') or p['num']) for p in R['pitchers']}
    out = dict(
        games=[{k: g[k] for k in ('date', 'opp', 'result', 'rs', 'ra')} for g in R['games']],
        players=[dict(name=p['name'], num=p['num'], pk=p.get('pk'),
                      pergame=[{k: x.get(k, 0) for k in ('date', 'pos', 'order', 'AB', 'R', 'H', 'RBI', 'BB', 'SO', 'TB', 'SB', 'HBP')} for x in p['pergame']])
                 for p in R['players']],
        pitchers=[dict(name=p['name'], num=p['num'], pk=p.get('pk'),
                       pergame=[{k: x[k] for k in ('date', 'pc', 'st', 'bf')} for x in p['pergame']]) for p in R['pitchers']],
        sg=[], pl=[])
    db = sqlite3.connect(os.path.join(HERE, 'wolfpack.db')); db.row_factory = sqlite3.Row
    for (g,) in db.execute('SELECT game_id FROM games ORDER BY game_id'):
        pas = db.execute('SELECT * FROM plate_appearances WHERE game_id=? ORDER BY seq', (g,)).fetchall()
        slot = {}
        for pa in pas:
            if pa['batting_team'] == 'opp' and pa['complete'] and pa['batter'] not in slot:
                slot[pa['batter']] = len(slot) + 1   # an unnamed batter holds a slot but is not counted
        mid = 3 if len([b for b in slot if b]) <= 9 else 4   # top 1-3, middle next four (three in a 9-batter lineup), bottom the rest
        thirds = [dict(pa=0, k=0, bb=0, h=0, roe=0, outsInPlay=0, onBase=0) for _ in range(3)]
        sb = dict(oppSB=0, usSB=0, usCS=0, oppOn=0, oppEmpty=0, usOn=0, usEmpty=0)
        for side, kind in db.execute('SELECT p.batting_team, r.kind FROM runner_events r JOIN plate_appearances p USING (pa_id) WHERE p.game_id=?', (g,)):
            if kind == 'stolen_base': sb['usSB' if side == 'us' else 'oppSB'] += 1
            if kind in ('caught_stealing', 'picked_off') and side == 'us': sb['usCS'] += 1
        bat, pit = [], []
        for pa in pas:
            if not pa['complete']:
                if pa['batting_team'] == 'opp' and pa['pitch_seq']:
                    pit.append([pkey.get(pa['pitcher'], '?'), ''.join('b' if ch in 'BI' else 'S' for ch in pa['pitch_seq']), 'inc'])
                continue
            side, code = pa['batting_team'], code_of(pa)
            seq = ''.join('b' if ch in 'BI' else 'S' for ch in (pa['pitch_seq'] or ''))
            if side == 'us': bat.append([key.get(pa['batter'], '?'), seq, code])
            else: pit.append([pkey.get(pa['pitcher'], '?'), seq, code])
            if pa['is_hit']:
                on = bool(pa['on_1b'] or pa['on_2b'] or pa['on_3b'])
                sb[('us' if side == 'us' else 'opp') + ('On' if on else 'Empty')] += 1
            if side == 'opp' and pa['batter']:
                s_ = slot[pa['batter']]
                t = thirds[0 if s_ <= 3 else 1 if s_ <= 3 + mid else 2]
                t['pa'] += 1
                if pa['is_k']: t['k'] += 1
                elif pa['is_hit']: t['h'] += 1
                elif code == 'E': t['roe'] += 1
                elif code in ('G', 'F', 'L', 'DP', 'FC', 'SF', 'SAC'): t['outsInPlay'] += 1
                t['onBase'] = t['pa'] - t['k'] - t['outsInPlay']
        out['sg'].append(dict(date=g, thirds=thirds, **sb))
        out['pl'].append(dict(date=g, bat=bat, pit=pit))
    return out

def main(check_only=False):
    new = build()
    path = os.path.join(ROOT, 'options.html')
    s = open(path).read()
    lines = s.split('\n')
    i = next(k for k, l in enumerate(lines) if l.startswith('const DATA='))
    if check_only: return new, json.loads(lines[i][len('const DATA='):].rstrip().rstrip(';'))
    lines[i] = 'const DATA=' + json.dumps(new, separators=(',', ':'), ensure_ascii=False) + ';'
    # date labels: "Oct 25 (1)" / "Oct 25 (2)" when two games share a day
    import datetime
    ds = [g['date'] for g in new['games']]
    def lab(d):
        base = datetime.date.fromisoformat(d[:10]); txt = base.strftime('%b ') + str(base.day)
        if sum(x[:10] == d[:10] for x in ds) > 1: txt += ' (2)' if d.endswith('b') else ' (1)'
        return txt
    j = next(k for k, l in enumerate(lines) if l.startswith('const LAB='))
    lines[j] = 'const LAB={' + ','.join(f"'{d}':'{lab(d)}'" for d in ds) + '};'
    open(path, 'w').write('\n'.join(lines))
    print('options.html data rebuilt:', len(new['games']), 'games')

if __name__ == '__main__':
    main()
