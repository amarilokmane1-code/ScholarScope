/*
 * Author: Lokmane AMARI
 *
 * engine.js - "Research futures" engine: predicts the next collaborators of ANY researcher
 * indexed by OpenAlex, and measures its own accuracy on that researcher before predicting.
 * The same file runs in the browser (window.Futures) and in Node (module.exports), so the
 * examples shipped with the app are produced by exactly the code the user runs.
 *
 * Method (validated in chapter 7 of the report on 35,899 pairs, 2026 hold-out):
 *   score(seed, x) = sum over shared co-authors z of  exp(-(T - y_sz)/tau) * exp(-(T - y_zx)/tau) / log(deg z)
 *   (time-decayed Adamic-Adar, tau = 2 years; y = last year of joint work).
 * Self-backtest: graph up to T0 = last-4, label = new co-authors of the seed in T0+1..last,
 * metrics = average precision vs random and hits in the top 10.
 */
(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory();
  else root.Futures = factory();
})(typeof self !== 'undefined' ? self : this, function () {
  const API = 'https://api.openalex.org';
  const TAU = 2;
  const short = id => String(id).replace('https://openalex.org/', '');

  async function getJSON(url, signal) {
    for (let i = 0; i < 3; i++) {
      const r = await fetch(url, { signal });
      if (r.ok) return r.json();
      if (r.status === 429) throw new Error('The free OpenAlex budget of this network is used up for today. Try again tomorrow.');
      await new Promise(res => setTimeout(res, 600 * (i + 1)));
    }
    throw new Error('OpenAlex did not answer. Check the connection and try again.');
  }

  async function searchAuthors(q, signal) {
    const js = await getJSON(`${API}/authors?search=${encodeURIComponent(q)}&per_page=6&select=id,display_name,works_count,cited_by_count,last_known_institutions,summary_stats`, signal);
    return js.results.map(a => ({
      id: short(a.id), name: a.display_name, works: a.works_count, cites: a.cited_by_count,
      h: a.summary_stats ? a.summary_stats.h_index : null,
      inst: (a.last_known_institutions || [])[0] ? a.last_known_institutions[0].display_name : '',
      country: (a.last_known_institutions || [])[0] ? a.last_known_institutions[0].country_code : ''
    }));
  }

  async function worksOf(aid, y0, y1, signal) {
    const js = await getJSON(`${API}/works?filter=author.id:${aid},publication_year:${y0}-${y1}&per_page=200&sort=publication_year:desc&select=id,publication_year,authorships`, signal);
    return js.results.filter(w => w.authorships.length <= 30).map(w => ({
      id: short(w.id), y: w.publication_year,
      a: w.authorships.map(x => [short(x.author.id), x.author.display_name])
    }));
  }

  /* crawl: the seed + its strongest co-authors (their own works give the 2-hop graph) */
  async function crawl(seed, opt = {}) {
    const last = opt.last || new Date().getFullYear() - 1, first = last - 11;
    const K = opt.coauthors || 25, on = opt.progress || (() => {});
    const works = new Map(), names = new Map();
    const add = ws => ws.forEach(w => { works.set(w.id, w); w.a.forEach(([i, n]) => names.set(i, n)); });
    on(0, K + 1, 'Reading the publications of ' + seed.name);
    add(await worksOf(seed.id, first, last, opt.signal));
    const joint = new Map();
    for (const w of works.values()) for (const [i] of w.a) if (i !== seed.id) joint.set(i, (joint.get(i) || 0) + 1);
    const top = [...joint].sort((x, y) => y[1] - x[1]).slice(0, K).map(x => x[0]);
    for (let k = 0; k < top.length; k++) {
      on(k + 1, top.length + 1, 'Reading co-author ' + (k + 1) + ' of ' + top.length + ': ' + names.get(top[k]));
      add(await worksOf(top[k], first, last, opt.signal));
    }
    return { seed, first, last, works: [...works.values()], names: Object.fromEntries(names), visited: top };
  }

  /* graph of co-authorship up to year T: adjacency with the last year of joint work */
  function graph(works, T, from) {
    const adj = new Map();
    const link = (u, v, y) => {
      if (!adj.has(u)) adj.set(u, new Map());
      const m = adj.get(u);
      if (!m.has(v) || m.get(v) < y) m.set(v, y);
    };
    for (const w of works) {
      if (w.y > T || w.y < from) continue;
      const ids = [...new Set(w.a.map(x => x[0]))];
      for (let i = 0; i < ids.length; i++) for (let j = i + 1; j < ids.length; j++) {
        link(ids[i], ids[j], w.y); link(ids[j], ids[i], w.y);
      }
    }
    return adj;
  }

  function scores(adj, s, T) {
    const N = adj.get(s) || new Map(), out = new Map(), aa = new Map();
    for (const [z, ysz] of N) {
      const Nz = adj.get(z), dz = Nz.size;
      if (dz < 2) continue;
      for (const [x, yzx] of Nz) {
        if (x === s || N.has(x)) continue;
        const v = Math.exp(-(T - ysz) / TAU) * Math.exp(-(T - yzx) / TAU) / Math.log(dz);
        out.set(x, (out.get(x) || 0) + v);
        aa.set(x, (aa.get(x) || 0) + 1 / Math.log(dz));
      }
    }
    return { decay: out, aa };
  }

  function ap(ranked, pos) {
    let hit = 0, sum = 0;
    ranked.forEach((x, i) => { if (pos.has(x)) { hit++; sum += hit / (i + 1); } });
    return pos.size ? sum / pos.size : null;
  }

  function analyse(data) {
    const s = data.seed.id, L = data.last, T0 = L - 4;
    // ---- self-backtest: what would the method have said 4 years ago?
    const past = graph(data.works, T0, data.first);
    const sc = scores(past, s, T0);
    const fut = graph(data.works, L, T0 + 1).get(s) || new Map();
    const cands = [...sc.decay.keys()];
    const pos = new Set(cands.filter(x => fut.has(x)));
    const rank = m => [...m].sort((a, b) => b[1] - a[1] || (a[0] < b[0] ? -1 : 1)).map(x => x[0]);
    const rd = rank(sc.decay), ra = rank(sc.aa);
    const base = cands.length ? pos.size / cands.length : 0;
    const test = {
      trainedUpTo: T0, testYears: [T0 + 1, L], candidates: cands.length, newLinks: pos.size,
      random: base, apDecay: ap(rd, pos), apAA: ap(ra, pos),
      hits10: rd.slice(0, 10).filter(x => pos.has(x)).length,
      hits10Random: Math.min(10, cands.length) * base,
      examples: rd.slice(0, 10).filter(x => pos.has(x)).map(x => ({ name: data.names[x], rank: rd.indexOf(x) + 1 }))
    };
    // ---- forecast: people the seed has never written with
    const now = graph(data.works, L, data.first);
    const sn = scores(now, s, L);
    const N = now.get(s) || new Map();
    const pred = rank(sn.decay).slice(0, 15).map(x => {
      const via = [...N.keys()].filter(z => now.get(z) && now.get(z).has(x))
        .sort((a, b) => now.get(x).get(b) - now.get(x).get(a)).slice(0, 3);
      return { id: x, name: data.names[x], score: +sn.decay.get(x).toFixed(4), via: via.map(z => data.names[z]) };
    });
    const strongest = [...N].map(([z, y]) => ({ id: z, name: data.names[z], last: y,
      n: data.works.filter(w => w.a.some(a => a[0] === s) && w.a.some(a => a[0] === z)).length }))
      .sort((a, b) => b.n - a.n).slice(0, 24);
    return { seed: data.seed, last: L, nWorks: data.works.length, nAuthors: Object.keys(data.names).length,
      nCoauthors: N.size, test, predictions: pred, coauthors: strongest };
  }

  return { searchAuthors, crawl, analyse, graph, scores, ap };
});
