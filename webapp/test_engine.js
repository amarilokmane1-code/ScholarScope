// Author: Lokmane AMARI
// test_engine.js - unit tests of the browser engine (run by tests/test_webapp.py, or: node webapp/test_engine.js)
const assert = require('assert');
const F = require('./engine.js');

const W = (id, y, ...a) => ({ id, y, a: a.map(x => [x, x.toUpperCase()]) });
// s-z1 (2020), z1-x (2021), s-z2 (2015), z2-x (2015), z2-q (2015); after 2021: s-x (2023)
const works = [W('w1', 2020, 's', 'z1'), W('w2', 2021, 'z1', 'x'), W('w3', 2015, 's', 'z2'),
  W('w4', 2015, 'z2', 'x', 'q'), W('w5', 2023, 's', 'x'), W('w6', 2019, 'z1', 'r')];

// graph keeps the LAST year of joint work and ignores the future
const g = F.graph(works, 2021, 2014);
assert.strictEqual(g.get('s').get('z1'), 2020);
assert.ok(!g.get('s').has('x'), 'the 2023 link must not be visible in 2021');

// time-decayed Adamic-Adar by hand
const sc = F.scores(g, 's', 2021);
const e = (d) => Math.exp(-d / 2);
const expX = e(1) * e(0) / Math.log(3) + e(6) * e(6) / Math.log(3);   // via z1 (deg 3), via z2 (deg 3)
assert.ok(Math.abs(sc.decay.get('x') - expX) < 1e-12);
assert.ok(Math.abs(sc.aa.get('x') - 2 / Math.log(3)) < 1e-12);
assert.ok(sc.decay.get('x') > sc.decay.get('q'), 'recent paths must weigh more than old ones');
assert.ok(!sc.decay.has('z1') && !sc.decay.has('s'), 'existing links and the seed are not candidates');

// average precision
assert.strictEqual(F.ap(['a', 'b', 'c'], new Set(['a'])), 1);
assert.strictEqual(F.ap(['a', 'b', 'c'], new Set(['b'])), 0.5);
assert.ok(Math.abs(F.ap(['a', 'b', 'c'], new Set(['a', 'c'])) - (1 + 2 / 3) / 2) < 1e-12);

// full analysis: backtest finds the 2023 collaboration with x ranked first
const r = F.analyse({ seed: { id: 's', name: 'S' }, first: 2014, last: 2025, works, names: { s: 'S', x: 'X', q: 'Q', z1: 'Z1', z2: 'Z2', r: 'R' } });
assert.strictEqual(r.test.trainedUpTo, 2021);
assert.strictEqual(r.test.newLinks, 1);
assert.strictEqual(r.test.apDecay, 1);
assert.ok(r.predictions.every(p => p.id !== 'x' && p.id !== 'z1'), 'forecast excludes current co-authors');
console.log('engine tests: all passed');
