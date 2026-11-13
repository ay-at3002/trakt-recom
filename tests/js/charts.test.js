"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const { loadCharts } = require("./harness");

const Charts = loadCharts();
const EVIL = `<img src=x onerror="alert(1)">&'`;

test("esc escapes the five HTML-significant characters and coerces non-strings", () => {
  assert.equal(Charts.esc(EVIL), "&lt;img src=x onerror=&quot;alert(1)&quot;&gt;&amp;&#39;");
  assert.equal(Charts.esc(42), "42");
  assert.equal(Charts.esc(null), "null");
});

test("radar needs at least three genres and tolerates missing input", () => {
  assert.equal(Charts.radar(), "");
  assert.equal(Charts.radar(null), "");
  assert.equal(Charts.radar([{ tag: "a", affinity: 0.5 }, { tag: "b", affinity: 0.4 }]), "");
});

test("radar escapes tags in the title, label and aria-label", () => {
  const svg = Charts.radar([{ tag: EVIL, affinity: 0.9 }, { tag: "b", affinity: 0.5 }, { tag: "c", affinity: 0.2 }]);
  assert.ok(svg.startsWith("<svg"));
  assert.ok(!svg.includes("<img"), "raw markup must not survive");
  assert.ok(svg.includes("&lt;img src=x"));
  assert.equal((svg.match(/class="c-dot"/g) || []).length, 3);
});

test("radar caps at eight axes and survives all-zero or negative affinities", () => {
  const many = Array.from({ length: 12 }, (_, i) => ({ tag: `g${i}`, affinity: 0 }));
  const svg = Charts.radar(many);
  assert.equal((svg.match(/class="c-dot"/g) || []).length, 8);
  assert.ok(!/NaN|Infinity/.test(svg));
  assert.ok(!/NaN/.test(Charts.radar([{ tag: "a", affinity: -1 }, { tag: "b", affinity: -2 }, { tag: "c", affinity: -3 }])));
});

test("donut is empty for no data or all-zero counts, and escapes labels", () => {
  assert.equal(Charts.donut([]), "");
  assert.equal(Charts.donut([{ label: "EN", count: 0 }]), "");
  const svg = Charts.donut([{ label: EVIL, count: 3 }, { label: "FR", count: 1 }]);
  assert.ok(!svg.includes("<img"));
  assert.equal((svg.match(/class="c-arc"/g) || []).length, 2);
  assert.ok(svg.includes(">4</text>"), "total in the centre");
});

test("donut with one slice fills the whole ring", () => {
  const svg = Charts.donut([{ label: "EN", count: 5 }]);
  const circ = (2 * Math.PI * 42).toFixed(2);
  assert.ok(svg.includes(`stroke-dasharray="${circ} 0.00"`));
});

test("donut cycles through the palette without crashing past five slices", () => {
  const svg = Charts.donut(Array.from({ length: 7 }, (_, i) => ({ label: `L${i}`, count: i + 1 })));
  assert.equal((svg.match(/class="c-arc"/g) || []).length, 7);
});

test("ring clamps to 0..100 percent and shows a dash for null", () => {
  assert.ok(Charts.ring(2, "x").includes("100%"));
  assert.ok(Charts.ring(-1, "x").includes("0%"));
  assert.ok(Charts.ring(0.456, "Coverage").includes('aria-label="Coverage: 46%"'));
  const none = Charts.ring(null, "Coverage");
  assert.ok(none.includes("–"));
  assert.ok(!none.includes("NaN"));
  assert.ok(!Charts.ring(0.5, EVIL).includes("<img"));
});

test("activity needs two months and renders an accessible table", () => {
  assert.equal(Charts.activity(), "");
  assert.equal(Charts.activity([]), "");
  assert.equal(Charts.activity([{ month: "2026-01", watched: 1, rated: 1 }]), "");
  const svg = Charts.activity([{ month: "2026-01", watched: 3, rated: 1 }, { month: "2026-02", watched: 0, rated: 2 }]);
  assert.ok(svg.includes('<table class="sr-only">'));
  assert.ok(svg.includes("<td>2026-01</td><td>3</td><td>1</td>"));
  assert.ok(!/NaN|Infinity/.test(svg));
});

test("activity escapes month labels and survives all-zero data", () => {
  const svg = Charts.activity([{ month: `20${EVIL}`, watched: 0, rated: 0 }, { month: "2026-02", watched: 0, rated: 0 }]);
  assert.ok(!svg.includes("<img"));
  assert.ok(!/NaN|Infinity/.test(svg));
});

test("palette exposes five colours", () => {
  assert.equal(Charts.PALETTE.length, 5);
});
