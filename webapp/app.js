/* Author: Lokmane AMARI - Atlas of world science: rendering */
{
const W = window.WORLD, Y = W.years, LAST = Y[Y.length - 1], LI = Y.length - 1;
const C = W.countries, E = W.egos;
const SER = ['--s1', '--s2', '--s3', '--s4', '--s5', '--s6'].map(v => getComputedStyle(document.documentElement).getPropertyValue(v).trim());
const $ = id => document.getElementById(id);
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const fmt = n => n == null ? '–' : Math.round(n).toLocaleString('en-US');
const big = n => n >= 1e6 ? (n / 1e6).toFixed(n >= 1e7 ? 0 : 1) + 'M' : n >= 1e4 ? Math.round(n / 1e3) + 'k' : fmt(n);
const pct = (x, d = 1) => x == null ? '–' : (x * 100).toFixed(d) + '%';
const name = c => C[c] ? C[c].name : c;
const THE = new Set(['US', 'GB', 'NL', 'AE', 'PH', 'CD', 'CF', 'DO', 'BS', 'GM']);
const tname = c => (THE.has(c) ? 'the ' : '') + name(c);
const Tname = c => { const s = tname(c); return s[0].toUpperCase() + s.slice(1); };
const share = (c, i = LI) => C[c].out[i] / W.total[i];
const tip = $('tip');
const showTip = (ev, html) => { tip.innerHTML = html; tip.hidden = false; const r = tip.getBoundingClientRect();
  let x = ev.clientX + 14, y = ev.clientY + 14; if (x + r.width > innerWidth - 8) x = ev.clientX - r.width - 14; if (y + r.height > innerHeight - 8) y = ev.clientY - r.height - 14;
  tip.style.left = x + 'px'; tip.style.top = y + 'px'; };
const hideTip = () => { tip.hidden = true; };

/* ---------------- headline figures (computed, never typed) */
const egoList = Object.keys(E);
const byShare = egoList.slice().sort((a, b) => share(b) - share(a));
const lead = byShare[0], second = byShare[1];
const cross = (() => { // year the leader overtook the second
  for (let i = 0; i < Y.length; i++) if (C[lead].out[i] > C[second].out[i]) return Y[i]; return null; })();
const fc = W.forecast, ev = W.eval;
const g25 = ev[String(LAST)] || ev[LAST];
$('h-title').textContent = cross && cross > Y[0]
  ? `${Tname(lead)} overtook ${tname(second)} in ${cross} and now signs ${pct(share(lead), 0)} of the world's research`
  : `${Tname(lead)} signs ${pct(share(lead), 0)} of the world's research`;
$('h-lede').textContent = `${fmt(W.total[LI])} papers in ${LAST}, each counted for the countries of its authors' institutions. Lines join the countries that publish together most. Click a country.`;
const totGrowth = W.total[LI] / W.total[0];
const intlTop = W.pairs[0];
$('figs').innerHTML = [
  [big(W.total[LI]), `papers in ${LAST}, ${totGrowth.toFixed(1)}× ${Y[0]}`],
  [Object.keys(C).length, 'countries with research output'],
  [big(intlTop[2]), `papers co-signed by ${tname(intlTop[0])} and ${tname(intlTop[1])}, the largest partnership`, true],
  [W.symmetry.pairs_checked.toLocaleString('en-US'), `country pairs counted from both sides: ${pct(W.symmetry.exact / W.symmetry.pairs_checked, 1)} agree exactly`]
].map(([v, l, a]) => `<div><b class="${a ? 'acc' : ''}">${esc(v)}</b><span>${esc(l)}</span></div>`).join('');

/* ---------------- world map */
const mapEl = $('map');
const feats = topojson.feature(WORLD_MAP, WORLD_MAP.objects.countries).features;
const byNum = {}; Object.entries(C).forEach(([k, v]) => { if (v.n) byNum[String(+v.n)] = k; });
const maxOut = d3.max(Object.values(C), v => v.out[LI]);
const color = d3.scaleSequentialLog([100, maxOut], d3.interpolateRgb('#173f66', '#8fd3ff')).clamp(true);
let selected = lead;
function drawMap() {
  const w = mapEl.clientWidth, h = Math.round(w * 0.52);
  const proj = d3.geoNaturalEarth1().fitExtent([[4, 4], [w - 4, h - 4]], { type: 'Sphere' });
  const path = d3.geoPath(proj);
  const P = c => proj([C[c].lon, C[c].lat]);
  const arcs = W.pairs.filter(p => E[p[0]] && E[p[1]] || C[p[0]] && C[p[1]]).slice(0, 40);
  const maxP = arcs[0][2];
  const arcPath = (a, b) => { const [x1, y1] = P(a), [x2, y2] = P(b); const dx = x2 - x1, dy = y2 - y1, d = Math.hypot(dx, dy);
    const mx = (x1 + x2) / 2 - dy * 0.18, my = (y1 + y2) / 2 + dx * 0.18 - d * 0.12; return `M${x1},${y1}Q${mx},${my} ${x2},${y2}`; };
  const selArcs = selected && E[selected] ? E[selected].partners.slice(0, 5).map(([d, n]) => [selected, d, n]) : [];
  mapEl.innerHTML = `<svg viewBox="0 0 ${w} ${h}" width="${w}" height="${h}" role="img" aria-label="World map">
    <path d="${path({ type: 'Sphere' })}" fill="#0b2a49"/>
    ${feats.map(f => { const c = byNum[String(+f.id)]; const v = c && C[c].out[LI];
      return `<path class="c${c === selected ? ' sel' : ''}" data-c="${esc(c || '')}" d="${path(f)}" fill="${v ? color(v) : '#11304f'}"/>`; }).join('')}
    ${arcs.map(p => `<path class="arc" d="${arcPath(p[0], p[1])}" stroke-width="${(0.6 + 4 * p[2] / maxP).toFixed(2)}" stroke-opacity="${(0.25 + 0.5 * p[2] / maxP).toFixed(2)}"/>`).join('')}
    ${selArcs.filter(p => C[p[1]]).map(p => `<path class="arc hot" d="${arcPath(p[0], p[1])}" stroke-width="${(1 + 3 * p[2] / selArcs[0][2]).toFixed(2)}"/>`).join('')}
  </svg>`;
  mapEl.querySelectorAll('path.c').forEach(el => {
    const c = el.dataset.c;
    el.addEventListener('mousemove', e => { if (!c) return hideTip();
      showTip(e, `<b>${esc(name(c))}</b><span>${fmt(C[c].out[LI])} papers in ${LAST} · ${pct(share(c), 2)} of the world</span>`); });
    el.addEventListener('mouseleave', hideTip);
    el.addEventListener('click', () => { if (c) select(c); });
  });
}
$('map-legend').innerHTML = `<span>Papers in ${LAST}</span><span>100</span><span class="ramp"></span><span>${big(maxOut)}</span>
  <span><svg width="34" height="10"><path d="M2 8Q17 -2 32 8" stroke="var(--sky)" fill="none" stroke-width="2"/></svg> largest partnerships</span>
  <span><svg width="34" height="10"><path d="M2 8Q17 -2 32 8" stroke="var(--pink)" fill="none" stroke-width="2"/></svg> partners of the selected country</span>`;

function spark(vals, w = 290, h = 56) {
  const mx = Math.max(...vals), pts = vals.map((v, i) => `${(i / (vals.length - 1) * (w - 4) + 2).toFixed(1)},${(h - 4 - v / mx * (h - 10)).toFixed(1)}`);
  return `<svg viewBox="0 0 ${w} ${h}" width="100%" height="${h}" aria-hidden="true"><polyline points="${pts.join(' ')}" fill="none" stroke="var(--sky)" stroke-width="2"/>
    <circle cx="${pts[pts.length - 1].split(',')[0]}" cy="${pts[pts.length - 1].split(',')[1]}" r="4" fill="var(--pink)"/></svg>`;
}
function select(c) {
  selected = c; drawMap();
  const v = C[c], e = E[c], i10 = LI - 10;
  const g10 = v.out[i10] ? Math.pow(v.out[LI] / v.out[i10], 0.1) - 1 : null;
  $('country').innerHTML = `<h3>${esc(v.name)}</h3><p class="sub">${esc(v.region)}${e ? ' · one of the 40 largest producers' : ''}</p>
   <div class="kv"><div><b>${big(v.out[LI])}</b><span>papers in ${LAST}</span></div><div><b>${pct(share(c), 2)}</b><span>of world output</span></div>
   <div><b>${g10 == null ? '–' : (g10 >= 0 ? '+' : '') + pct(g10, 1)}</b><span>growth per year since ${Y[i10]}</span></div><div><b>${pct(v.oa[LI] / v.out[LI], 0)}</b><span>open access</span></div></div>
   <div class="note">Papers per year, ${Y[0]}–${LAST}</div>${spark(v.out)}
   ${e ? `<h3 style="font-size:15px;margin:14px 0 8px">Main partners</h3><div class="rows">${e.partners.slice(0, 5).map(([d, n]) =>
      `<div class="row" style="grid-template-columns:minmax(0,8em) minmax(0,1fr) 4em"><span>${esc(name(d))}</span><div class="track"><div class="fill" style="width:${(n / e.partners[0][1] * 100).toFixed(1)}%"></div></div><span class="n">${big(n)}</span></div>`).join('')}</div>
      <h3 style="font-size:15px;margin:14px 0 6px">Specialised in</h3><p class="note" style="margin:0">${e.rca_top.slice(0, 3).map(([f, r]) => `${esc(f)} <b>${r.toFixed(2)}×</b>`).join(' · ')}</p>`
    : '<p class="note">International partnerships are measured for the 40 largest producers.</p>'}`;
}

/* ---------------- the shift: share of world output */
const shiftC = byShare.slice(0, 6);
function drawShift() {
  const el = $('share-chart'), w = el.clientWidth, h = Math.max(280, Math.min(420, w * 0.45)), m = { l: 44, r: 120, t: 12, b: 28 };
  const x = d3.scaleLinear([Y[0], LAST], [m.l, w - m.r]);
  const ymax = d3.max(shiftC, c => d3.max(Y.map((_, i) => share(c, i))));
  const y = d3.scaleLinear([0, ymax * 1.08], [h - m.b, m.t]).nice();
  const line = c => Y.map((yr, i) => `${i ? 'L' : 'M'}${x(yr).toFixed(1)},${y(share(c, i)).toFixed(1)}`).join('');
  const ends = shiftC.map((c, k) => ({ c, k, y: y(share(c)) })).sort((a, b) => a.y - b.y);
  for (let i = 1; i < ends.length; i++) if (ends[i].y - ends[i - 1].y < 16) ends[i].y = ends[i - 1].y + 16;
  el.innerHTML = `<svg viewBox="0 0 ${w} ${h}" height="${h}">
   <g class="grid">${y.ticks(5).map(t => `<line x1="${m.l}" x2="${w - m.r}" y1="${y(t)}" y2="${y(t)}"/>`).join('')}</g>
   <g class="axis">${y.ticks(5).map(t => `<text x="${m.l - 8}" y="${y(t) + 4}" text-anchor="end">${Math.round(t * 100)}%</text>`).join('')}
   ${x.ticks(Math.min(8, Math.floor(w / 90))).map(t => `<text x="${x(t)}" y="${h - 6}" text-anchor="middle">${t}</text>`).join('')}</g>
   ${shiftC.map((c, k) => `<path d="${line(c)}" fill="none" stroke="${SER[k]}" stroke-width="2.2"/>`).join('')}
   ${ends.map(e => `<circle cx="${x(LAST)}" cy="${y(share(e.c))}" r="4" fill="${SER[e.k]}" stroke="var(--bg2)" stroke-width="2"/><text class="lbl" x="${x(LAST) + 10}" y="${e.y + 4}">${esc(name(e.c))} ${pct(share(e.c), 0)}</text>`).join('')}
   <line id="xh" y1="${m.t}" y2="${h - m.b}" stroke="var(--ink2)" stroke-dasharray="3 3" visibility="hidden"/>
   <rect x="${m.l}" y="${m.t}" width="${w - m.l - m.r}" height="${h - m.t - m.b}" fill="transparent" id="hit"/></svg>`;
  const hit = el.querySelector('#hit'), xh = el.querySelector('#xh');
  hit.addEventListener('mousemove', e => { const r = hit.getBoundingClientRect(); const yr = Math.round(x.invert(m.l + (e.clientX - r.left) * (w - m.l - m.r) / r.width)); const i = Y.indexOf(yr); if (i < 0) return;
    xh.setAttribute('x1', x(yr)); xh.setAttribute('x2', x(yr)); xh.setAttribute('visibility', 'visible');
    showTip(e, `<b>${yr}</b>` + shiftC.slice().sort((a, b) => share(b, i) - share(a, i)).map(c => `<span style="display:block"><i style="display:inline-block;width:10px;height:10px;border-radius:5px;background:${SER[shiftC.indexOf(c)]};margin-right:6px"></i>${esc(name(c))}: ${pct(share(c, i), 1)}</span>`).join('')); });
  hit.addEventListener('mouseleave', () => { xh.setAttribute('visibility', 'hidden'); hideTip(); });
}
const s0 = Y.indexOf(2000) >= 0 ? 0 : 0;
const riser = shiftC.slice().sort((a, b) => (share(b) - share(b, s0)) - (share(a) - share(a, s0)))[0];
const faller = shiftC.slice().sort((a, b) => (share(a) - share(a, s0)) - (share(b) - share(b, s0)))[0];
$('s-title').textContent = `${Tname(riser)} went from ${pct(share(riser, 0), 0)} to ${pct(share(riser), 0)} of world output; ${tname(faller)} from ${pct(share(faller, 0), 0)} to ${pct(share(faller), 0)}`;

/* ---------------- partnerships and brokers */
const pairs = W.pairs.slice(0, 12);
$('pairs').innerHTML = `<div class="rows">${pairs.map(([a, b, n, n14]) => `<div class="row"><span>${esc(name(a))} – ${esc(name(b))}</span>
  <div class="track" title="${fmt(n14)} in 2014, ${fmt(n)} in ${LAST}"><div class="fill" style="width:${(n / pairs[0][2] * 100).toFixed(1)}%"></div><div class="tick" style="left:${(n14 / pairs[0][2] * 100).toFixed(1)}%"></div></div>
  <span class="n">${big(n)}</span></div>`).join('')}</div><p class="note">White tick: 2014.</p>`;
const brokers = egoList.slice().sort((a, b) => E[b].betweenness - E[a].betweenness).slice(0, 10);
$('brokers').innerHTML = `<div class="rows">${brokers.map(c => `<div class="row"><span>${esc(name(c))}</span><div class="track"><div class="fill" style="background:var(--s6);width:${(E[c].betweenness / E[brokers[0]].betweenness * 100).toFixed(1)}%"></div></div><span class="n">${E[c].betweenness.toFixed(3)}</span></div>`).join('')}</div>`;
$('p-title').textContent = `${Tname(pairs[0][0])} and ${tname(pairs[0][1])} co-sign more papers than any other pair`;

/* ---------------- forecast */
const LBL = { gravity_poisson: 'Gravity model (Poisson)', last_value: 'Same as 2 years before', linear_trend: 'Linear trend', compound_growth: 'Compound growth' };
const tests = Object.keys(ev).filter(k => /^\d+$/.test(k)).sort();
const best = t => Object.entries(ev[t].methods).sort((a, b) => a[1].wape - b[1].wape)[0][0];
$('eval').innerHTML = `<div class="scroll"><table><thead><tr><th>Method</th>${tests.map(t => `<th class="num">Error ${t}</th>`).join('')}<th class="num">Total ${tests[tests.length - 1]}</th></tr></thead><tbody>
  ${Object.keys(LBL).map(k => `<tr class="${k === best(tests[tests.length - 1]) ? 'win' : ''}"><td>${LBL[k]}</td>${tests.map(t => `<td class="num">${ev[t].methods[k].wape.toFixed(1)}%</td>`).join('')}<td class="num">${ev[tests[tests.length - 1]].methods[k].total_error_pct > 0 ? '+' : ''}${ev[tests[tests.length - 1]].methods[k].total_error_pct.toFixed(1)}%</td></tr>`).join('')}
  </tbody></table></div>`;
$('eval-note').textContent = `Weighted absolute error over ${fmt(ev[tests[tests.length - 1]].pairs)} country pairs with at least 20 joint papers, forecast two years ahead. Total: error on the sum of all pairs.`;
const fast = fc.filter(r => r.n_2025 >= 3000).sort((a, b) => b.growth - a.growth).slice(0, 10);
const fmax = d3.max(fast, r => r.hi);
$('fast').innerHTML = `<div class="rows">${fast.map(r => `<div class="row"><span>${esc(name(r.a))} – ${esc(name(r.b))}<span class="pill">+${pct(r.growth, 0)}</span></span>
  <div class="track" title="${fmt(r.n_2025)} in ${LAST}; ${fmt(r.f_2027)} forecast for 2027 (80%: ${fmt(r.lo)}–${fmt(r.hi)})"><div class="fill fc" style="width:${(r.f_2027 / fmax * 100).toFixed(1)}%;opacity:.35"></div><div class="fill" style="width:${(r.n_2025 / fmax * 100).toFixed(1)}%"></div>
  <div class="iv" style="left:${(r.lo / fmax * 100).toFixed(1)}%;width:${((r.hi - r.lo) / fmax * 100).toFixed(1)}%"></div></div><span class="n">${big(r.f_2027)}</span></div>`).join('')}</div>`;
const gBest = best(tests[tests.length - 1]);
const wins = tests.filter(t => best(t) === 'gravity_poisson');
const gap = t => { const m = ev[t].methods, o = Object.entries(m).filter(([k]) => k !== 'gravity_poisson').sort((a, b) => a[1].wape - b[1].wape)[0]; return [o[0], m.gravity_poisson.wape - o[1].wape]; };
const lost = tests.filter(t => !wins.includes(t)).map(t => { const [k, d] = gap(t); return Math.abs(d) < 0.25 ? `ties the ${LBL[k].toLowerCase()} in ${t}` : `loses to the ${LBL[k].toLowerCase()} in ${t}`; });
const fastTxt = fast[0] ? `; fastest-growing large partnership to 2027: ${name(fast[0].a)}–${name(fast[0].b)}` : '';
$('f-title').textContent = wins.length === tests.length
  ? `The gravity model is the most accurate on every unseen year${fastTxt}`
  : `The gravity model is the most accurate in ${wins.join(' and ')} and ${lost.join(', ')}${fastTxt}`;

/* ---------------- researcher futures */
const X = window.FUTURES_EXAMPLES || {};
let ctl = null;
function renderFuture(r, live) {
  const t = r.test, lift = t.apDecay && t.random ? t.apDecay / t.random : null;
  const egoW = $('futures-out').clientWidth || 800;
  $('futures-out').innerHTML = `<div class="result">
   <h2 style="font-size:32px">${esc(r.seed.name)}</h2>
   <p class="note">${esc(r.seed.inst || '')}${r.seed.country ? ' · ' + esc(name(r.seed.country)) : ''} · ${fmt(r.nWorks)} papers read, ${fmt(r.nAuthors)} people in the network${live ? '' : ' · computed on ' + esc(r.computedOn)}</p>
   <h3 style="margin-top:20px">First, the tool tests itself: trained on papers up to ${t.trainedUpTo}, how well did it foresee ${t.testYears[0]}–${t.testYears[1]}?</h3>
   ${t.newLinks ? `<div class="score"><div><b class="acc">${lift ? lift.toFixed(1) + '×' : '–'}</b><span>better than a random ranking (average precision)</span></div>
     <div><b>${t.hits10} / 10</b><span>top-ranked people who did become co-authors (random: ${t.hits10Random.toFixed(1)})</span></div>
     <div><b>${fmt(t.newLinks)}</b><span>new co-authors among ${fmt(t.candidates)} candidates</span></div>
     <div><b>${t.apAA ? (t.apDecay / t.apAA).toFixed(2) + '×' : '–'}</b><span>gain of recency weighting over classic Adamic-Adar</span></div></div>`
    : `<p class="warn">Not enough new collaborations in ${t.testYears[0]}–${t.testYears[1]} to test the method on this person: read the forecast with care.</p>`}
   <div class="two"><div><h3>Most likely new collaborators</h3><ol class="pred">${r.predictions.slice(0, 10).map(p => `<li><b>${esc(p.name)}</b><span>through ${p.via.map(esc).join(', ')}</span></li>`).join('')}</ol>
     <p class="note">People ${esc(r.seed.name)} has never written with, ranked by shared co-authors weighted by how recent the shared papers are.</p></div>
   <div class="ego" id="ego"></div></div></div>`;
  drawEgo(r);
}
function drawEgo(r) {
  const el = $('ego'); if (!el) return;
  const w = el.clientWidth, h = Math.min(460, w), cx = w / 2, cy = h / 2, R1 = h * 0.24, R2 = h * 0.43;
  const co = r.coauthors.slice(0, 18), pr = r.predictions.slice(0, 10);
  const pos = {}; co.forEach((c, i) => { const a = i / co.length * 2 * Math.PI - Math.PI / 2; pos[c.name] = [cx + R1 * Math.cos(a), cy + R1 * Math.sin(a)]; });
  const pp = pr.map((p, i) => { const a = (i + 0.5) / pr.length * 2 * Math.PI - Math.PI / 2; return [cx + R2 * Math.cos(a), cy + R2 * Math.sin(a), p]; });
  const maxN = Math.max(...co.map(c => c.n));
  el.innerHTML = `<h3>Network now, and the predicted links</h3><svg viewBox="0 0 ${w} ${h}" height="${h}" role="img" aria-label="Co-authors and predicted collaborators">
   ${pp.map(([x, y, p]) => p.via.filter(v => pos[v]).map(v => `<line x1="${x}" y1="${y}" x2="${pos[v][0]}" y2="${pos[v][1]}" stroke="var(--rule)"/>`).join('')).join('')}
   ${co.map(c => `<line x1="${cx}" y1="${cy}" x2="${pos[c.name][0]}" y2="${pos[c.name][1]}" stroke="var(--sky)" stroke-opacity=".5" stroke-width="${1 + 3 * c.n / maxN}"/>`).join('')}
   ${pp.map(([x, y]) => `<line x1="${cx}" y1="${cy}" x2="${x}" y2="${y}" stroke="var(--pink)" stroke-dasharray="4 4" stroke-opacity=".7"/>`).join('')}
   ${co.map(c => `<circle cx="${pos[c.name][0]}" cy="${pos[c.name][1]}" r="${4 + 5 * c.n / maxN}" fill="var(--s1)" stroke="var(--bg2)" stroke-width="2"><title>${esc(c.name)}: ${c.n} joint papers, last in ${c.last}</title></circle>`).join('')}
   ${pp.map(([x, y, p]) => `<circle cx="${x}" cy="${y}" r="6" fill="var(--pink)" stroke="var(--bg2)" stroke-width="2"/><text x="${x + (x > cx ? 9 : -9)}" y="${y + 4}" text-anchor="${x > cx ? 'start' : 'end'}">${esc(p.name.length > 22 ? p.name.slice(0, 21) + '…' : p.name)}</text>`).join('')}
   <circle cx="${cx}" cy="${cy}" r="11" fill="var(--ink)"/></svg>
   <p class="note">White: ${esc(r.seed.name)}. Blue: current co-authors (size: joint papers). Pink, dashed: predicted. Hover a blue dot for its name.</p>`;
}
const status = (html) => { $('q-status').innerHTML = html; };
async function liveRun(seed) {
  if (ctl) ctl.abort(); ctl = new AbortController(); $('q-results').innerHTML = '';
  status(`<div class="prog"><i id="pg"></i></div><span id="pt">Starting…</span>`);
  try {
    const data = await Futures.crawl(seed, { last: 2025, signal: ctl.signal, progress: (i, n, m) => { const g = $('pg'); if (g) g.style.width = (i / n * 100) + '%'; const t = $('pt'); if (t) t.textContent = m; } });
    status(''); renderFuture(Futures.analyse(data), true);
  } catch (e) { if (e.name !== 'AbortError') status(`<p class="warn">${esc(e.message)}</p>`); }
}
let offline = false;
$('q-form').addEventListener('submit', async ev => {
  ev.preventDefault(); const q = $('q').value.trim(); if (!q) return;
  if (offline) return status(`<p class="warn">This copy of the atlas cannot reach OpenAlex (outside requests are blocked here). Open <b>webapp/index.html</b> from the project on your computer to search anyone live, or pick a ready-made example below.</p>`);
  status('Searching OpenAlex…');
  try {
    const list = await Futures.searchAuthors(q);
    if (!list.length) return status('No researcher found with this name.');
    status('Pick the right person (homonyms are common):');
    $('q-results').innerHTML = `<div class="cands">${list.map((a, i) => `<button type="button" class="cand" data-i="${i}"><b>${esc(a.name)}</b><span>${esc(a.inst || '')}${a.country ? ' · ' + esc(name(a.country)) : ''} · ${fmt(a.works)} works · h ${a.h ?? '–'}</span></button>`).join('')}</div>`;
    $('q-results').querySelectorAll('.cand').forEach(b => b.addEventListener('click', () => liveRun(list[+b.dataset.i])));
  } catch (e) { if (/budget|did not answer/.test(e.message)) return status(`<p class="warn">${esc(e.message)}</p>`); offline = true; status(`<p class="warn">OpenAlex cannot be reached from this page (in a hosted copy, outside requests are blocked). Open <b>webapp/index.html</b> from the project to search anyone live; meanwhile, the examples below were computed by the same code.</p>`); }
});
const xs = Object.values(X);
$('examples').innerHTML = xs.length ? `<span>Examples:</span>` + xs.map((r, i) => `<button type="button" class="chip" data-i="${i}">${esc(r.seed.name)}</button>`).join('') : '';
$('examples').querySelectorAll('.chip').forEach(b => b.addEventListener('click', () => { status(''); renderFuture(xs[+b.dataset.i], false); }));
if (xs.length) renderFuture(xs[0], false);

/* ---------------- provenance */
$('prov').textContent = 'Merkle roots (SHA-256): ' + Object.entries(W.manifest).map(([k, v]) => `${k} ${v.slice(0, 16)}…`).join(' · ') + `. World data crawled on ${W.crawled_on}.`;

/* ---------------- draw and redraw */
select(lead); drawShift();
let tm; const ro = new ResizeObserver(() => { clearTimeout(tm); tm = setTimeout(() => { drawMap(); drawShift(); const r = $('ego') && $('ego').dataset; }, 120); });
ro.observe(document.body);
}
