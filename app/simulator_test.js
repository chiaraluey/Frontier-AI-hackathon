// node app/simulator_test.js — validates the in-page FEM (script#fem in app/simulator.html).
const fs = require("fs"), path = require("path"), assert = require("assert");
const html = fs.readFileSync(path.join(__dirname, "simulator.html"), "utf8");
new Function(html.match(/<script id="fem">([\s\S]*?)<\/script>/)[1])();
const FEM = globalThis.FEM;

// Rectangular cantilever vs delta = F L^3 / (3 E I)
const L = 200, H = 46, t = 2.5, F = 49.05, E = 3500;
const P = [[0, 0], [L, 0], [L, -H], [0, -H]];
const geo = FEM.analyze(P);
const r = FEM.evaluate(geo, P, {kg: F / 9.81, pos: "tip", k: 1, t});
const theory = F * L ** 3 / (3 * E * (t * H ** 3 / 12));
const err = r.defl / theory - 1;
console.log(`cantilever: FEM ${r.defl.toFixed(4)} mm, theory ${theory.toFixed(4)} mm, error ${(100 * err).toFixed(1)}%, solve ${geo.ms.toFixed(0)} ms`);
assert(Math.abs(err) < 0.10, "tip deflection more than 10% off beam theory");

const presets = {
  robust: {t: 14, P: [[0, 0], [200, 0], [200, -20], [8, -120], [0, -120]]},
  fragile: {t: 2.5, P: [[0, 0], [200, 0], [200, -47], [0, -47]]},
  slotted: {t: 10, P: [[0, 0], [200, 0], [200, -6], [40, -6], [40, -34], [200, -34], [200, -40], [0, -40]]},
};
const out = {};
for (const [name, p] of Object.entries(presets)) {
  const g = FEM.analyze(p.P);
  const cases = FEM.runCases(g, p.P, p.t);
  out[name] = {g, p, nominal: FEM.evaluate(g, p.P, {kg: 5, pos: "tip", k: 1, t: p.t}),
    at20: FEM.evaluate(g, p.P, {kg: 20, pos: "tip", k: 1, t: p.t}), survival: cases.filter(c => c.pass).length / cases.length};
  console.log(`${name}: ${g.els.length} el, ${g.ms.toFixed(0)} ms, 5 kg SF ${out[name].nominal.sf.toFixed(2)} (beam ${out[name].nominal.beamSF.toFixed(2)}), 20 kg ${out[name].at20.pass ? "PASS" : "FAIL"}, survival ${out[name].survival}`);
  assert(g.ms < 1000, "solve too slow");
}
assert(out.robust.nominal.pass && out.robust.at20.pass && out.robust.survival === 1);
assert(out.fragile.nominal.pass && !out.fragile.at20.pass && out.fragile.survival < 0.5);
assert(out.slotted.nominal.beamSF >= 2 && !out.slotted.nominal.pass, "slotted: beam should pass, FEM should fail");
console.log("ok");
