// Run in the signed-in GameChanger web page (Claude in Chrome javascript tool).
// On a game's /box-score page: gcBox() returns the box_<game>.txt text.
// On its /plays page: gcPlays() returns the plays_<game>.txt text (chronological).
// Both replace the page's <main> with a <pre> holding the text, so it can be read with get_page_text.
window.gcBox = function () {
  const L = document.querySelector('main').innerText.split('\n').map(x => x.replace(/ /g, ' ').trim()).filter(x => x !== '');
  const r = L.indexOf('Recap'); const out = [L.slice(0, r).join(' ')]; let i = L.indexOf('Info') + 1;
  const isNum = x => /^\d+(\.\d)?$/.test(x);
  const HEAD = new Set(['LINEUP', 'AB', 'R', 'H', 'RBI', 'BB', 'SO', 'PITCHING', 'IP', 'ER']);
  while (i < L.length) {
    const x = L[i];
    if (x === '2B' && L[i + 1] === 'Doubles') break;
    if (HEAD.has(x)) { i++; continue; }
    if (x === 'TEAM') { const n = []; i++; while (i < L.length && isNum(L[i])) { n.push(L[i]); i++; } out.push('TEAM ' + n.join(' ')); continue; }
    if (x.includes(':')) { out.push(x); i++; continue; }
    if (L[i + 1] && L[i + 1].startsWith('#') && isNum(L[i + 2] || '')) { const n = []; let j = i + 2; while (j < L.length && isNum(L[j]) && n.length < 6) { n.push(L[j]); j++; } out.push(x + ' ' + L[i + 1] + ' ' + n.join(' ')); i = j; continue; }
    if (isNum(L[i + 1] || '')) { const n = []; let j = i + 1; while (j < L.length && isNum(L[j]) && n.length < 6) { n.push(L[j]); j++; } out.push(x + ' ' + n.join(' ')); i = j; continue; }
    out.push(x); i++;
  }
  return out.join('\n');
};
window.gcPlays = function () {
  const unk = new Set(); const rows = []; let inn = '';
  const code = t => {
    t = t.replace(/ /g, ' ').trim().replace(/[,.]$/, '').trim();
    if (/^Ball \d+$/.test(t)) return 'B'; if (/^Intentional ball/i.test(t)) return 'I';
    if (/^Strike \d+ looking$/.test(t)) return 'C'; if (/^Strike \d+ swinging$/.test(t)) return 'S';
    if (/^Strike \d+ foul tip$/i.test(t) || /^Foul tip/i.test(t)) return 'T';
    if (/^Foul bunt$/i.test(t) || /^Strike \d+ foul bunt$/i.test(t)) return 'U';
    if (/^Foul$/.test(t)) return 'F'; if (/^In play$/.test(t)) return 'X';
    const m = t.match(/^Pickoff attempt at (1st|2nd|3rd)$/); if (m) return 'P' + m[1][0];
    if (/^(Strike|Ball|Foul|Pitch)/.test(t)) unk.add(t);
    return t.split(', ').map(x => '{' + x + '}').join('');   // "X caught stealing 3rd, catcher Y" -> two events, as in earlier pulls
  };
  for (const e of document.querySelectorAll('.BatsPlays__inningText, .BatsPlays__play')) {
    if (e.classList.contains('BatsPlays__inningText')) { const m = e.textContent.replace(/ /g, ' ').match(/^(Top|Bottom)\s+(\d+)/); inn = (m[1] === 'Top' ? 'T' : 'B') + m[2]; continue; }
    const name = e.querySelector('.BatsPlays__playName').textContent.trim();
    const det = [...e.querySelectorAll('.BatsPlays__playDetails')];
    const txt = e.innerText.replace(/ /g, ' ').split('\n').map(x => x.trim()).filter(Boolean);
    const detTxt = det.map(d => d.innerText.replace(/ /g, ' ').replace(/\n/g, ' ').trim());
    const extras = txt.filter(x => x !== name && !detTxt.some(d => d.includes(x))).map(x => x.replace(/ \| /g, ' / '));
    const items = d => [...d.querySelectorAll('.BatsPlays__atPlateDetails')].map(s => s.textContent);
    const isP = d => items(d).some(t => /^(Ball \d|Strike \d|Foul|In play|Intentional|Pickoff)/.test(t.trim()));
    let pitches = '', desc = '';
    if (det.length >= 2) { pitches = items(det[0]).map(code).join(''); desc = detTxt.slice(1).join(' '); }
    else if (det.length === 1) { if (isP(det[0])) pitches = items(det[0]).map(code).join(''); else desc = detTxt[0]; }
    rows.push([inn, name + (extras.length ? '/' + extras.join(' / ') : ''), pitches, desc].join(' ~ '));
  }
  rows.reverse();
  return { text: rows.join('\n'), unknown: [...unk] };
};
window.gcDump = function (text) {
  document.querySelector('main').innerHTML = '<article><pre id="dump"></pre></article>';
  document.getElementById('dump').textContent = text; return text.split('\n').length;
};
