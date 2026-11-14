"use strict";
// The match breakdown (/api/recs item.breakdown) as the UI uses it: breakdown(), breakdownText(), ringLabel(),
// plus the degraded-mode flags set by init(). Written against the final app.js behaviour.
const test = require("node:test");
const assert = require("node:assert/strict");
const { loadApp, plain } = require("./harness");

const { app } = loadApp();
const labels = { consensus: "Community rating 8.0", taste: "Taste fit 62%", source: "Trakt recommends it", vibe: "No vibe set", feedback: "No feedback yet" };
const item = (breakdown, score = 77) => ({ id: 1, title: "T", score, breakdown });
const shares = (over = {}) => ({ consensus: 50, taste: 30, source: 20, vibe: 0, feedback: 0, labels, ...over });
const view = (it) => plain(app.breakdown(it));

test("an item without a breakdown shows nothing and the ring label has no suffix", () => {
  for (const it of [item(undefined), item(null), item("x"), item(7), item(true), {}, null, undefined]) {
    assert.deepEqual(view(it), [], JSON.stringify(it));
    assert.equal(app.breakdownText(it), "");
  }
  assert.equal(app.ringLabel(item(undefined)), "77% match (crowd + taste)");
  assert.equal(app.ringLabel(item(null)), "77% match (crowd + taste)");
  assert.ok(!app.ringLabel(item(undefined)).includes(":"));
});

test("valid shares become labelled parts in the fixed order, zeros dropped", () => {
  const parts = view(item(shares()));
  assert.deepEqual(parts.map((p) => [p.key, p.label, p.pct]), [["consensus", "Crowd rating", 50], ["taste", "Your taste", 30], ["source", "Trakt signals", 20]]);
  assert.equal(parts[0].note, "Community rating 8.0");
});

test("zero shares everywhere give no parts, and the ring label falls back to the plain form", () => {
  const zero = shares({ consensus: 0, taste: 0, source: 0, vibe: 0, feedback: 0 });
  assert.deepEqual(view(item(zero)), []);
  assert.equal(app.ringLabel(item(zero)), "77% match (crowd + taste)");
  assert.equal(app.breakdownText(item(zero)), "");
});

test("non-numeric, null, NaN and infinite values are dropped; numeric strings are accepted and rounded", () => {
  const messy = { consensus: "abc", taste: null, source: NaN, vibe: Infinity, feedback: "12.6", labels: { ...labels, feedback: "Close to X, which you liked" } };
  assert.deepEqual(view(item(messy)).map((p) => [p.key, p.pct]), [["feedback", 13]]);
  assert.deepEqual(view(item({ consensus: {}, taste: [], source: undefined, labels })).map((p) => p.key), []);
  assert.deepEqual(view(item({ consensus: -5, taste: 0.4, labels })), [], "negative and sub-1% values read as nothing");
});

test("fields missing from the object are ignored, and labels may be missing entirely", () => {
  assert.deepEqual(view(item({ consensus: 60 })).map((p) => [p.key, p.pct, p.note]), [["consensus", 60, ""]]);
  assert.deepEqual(view(item({ consensus: 60, labels: null })).map((p) => p.note), [""]);
});

test("neutral notes never surface as a reason, even with a positive share", () => {
  const neutralFeedback = view(item(shares({ feedback: 10, labels: { ...labels, feedback: "Your likes and dislikes" } })));
  assert.ok(!neutralFeedback.some((p) => p.key === "feedback"));
  assert.ok(!view(item(shares({ vibe: 10 }))).some((p) => p.key === "vibe"), "'No vibe set' is not a vibe reason");
  assert.ok(view(item(shares({ feedback: 10, labels: { ...labels, feedback: "Close to X, which you liked" } }))).some((p) => p.key === "feedback"));
  assert.ok(view(item(shares({ vibe: 10, labels: { ...labels, vibe: "Vibe match 40%" } }))).some((p) => p.key === "vibe"));
});

test("a title pulled down by feedback shows no feedback part (the server sends 0)", () => {
  const down = shares({ consensus: 60, taste: 25, source: 15, feedback: 0, labels: { ...labels, feedback: "Close to something you hid: lowers the match" } });
  assert.ok(!view(item(down)).some((p) => p.key === "feedback"));
  assert.ok(!app.ringLabel(item(down)).includes("feedback"));
});

test("breakdownText names the two largest parts, largest first, without mutating the source", () => {
  assert.equal(app.breakdownText(item(shares({ consensus: 20, taste: 50, source: 30 }))), "Your taste 50%, Trakt signals 30%");
  assert.equal(app.breakdownText(item(shares({ consensus: 100, taste: 0, source: 0 }))), "Crowd rating 100%");
  const it = item(shares());
  const before = JSON.stringify(it);
  app.breakdownText(it); app.ringLabel(it);
  assert.equal(JSON.stringify(it), before);
});

test("ties keep the fixed part order", () => {
  assert.equal(app.breakdownText(item(shares({ consensus: 40, taste: 40, source: 20 }))), "Crowd rating 40%, Your taste 40%");
});

test("ringLabel says mostly above 50% and largest parts otherwise, always with (crowd + taste)", () => {
  assert.equal(app.ringLabel(item(shares({ consensus: 51, taste: 29, source: 20 }), 80)),
    "80% match (crowd + taste): mostly Crowd rating 51%, Your taste 29%");
  assert.equal(app.ringLabel(item(shares({ consensus: 50, taste: 30, source: 20 }), 80)),
    "80% match (crowd + taste): largest parts Crowd rating 50%, Your taste 30%");
  assert.equal(app.ringLabel(item(shares({ consensus: 100, taste: 0, source: 0 }), 64)),
    "64% match (crowd + taste): mostly Crowd rating 100%");
  assert.equal(app.ringLabel(item(shares({ consensus: 34, taste: 33, source: 33 }), 1)),
    "1% match (crowd + taste): largest parts Crowd rating 34%, Your taste 33%");
});

test("a real server-shaped breakdown round-trips through the helpers", () => {
  const server = { consensus: 59, taste: 28, source: 13, vibe: 0, feedback: 0, labels: { consensus: "Community rating 9.2", taste: "Taste fit 63%", source: "Trakt recommends it", vibe: "No vibe set", feedback: "No feedback yet" } };
  assert.equal(app.ringLabel(item(server, 91)), "91% match (crowd + taste): largest parts Crowd rating 59%, Your taste 28%".replace("largest parts", "mostly"));
});

// ---- degraded mode (init) ----
const initFlags = async (opts) => {
  const h = loadApp(async (url) => ({ json: async () => ({ loggedIn: false }) }), opts);
  await h.app.init();
  return plain({ degraded: h.app.degraded, msg: h.app.degradedMsg });
};

test("degraded is on when the directives script did not run, with a specific message", async () => {
  const r = await initFlags({ charts: true, directives: false });
  assert.equal(r.degraded, true);
  assert.match(r.msg, /lazy loader/);
  assert.doesNotMatch(r.msg, /Charts/);
});

test("degraded is on when the charts script is missing, and both messages combine", async () => {
  const noCharts = await initFlags({ charts: false, directives: true });
  assert.equal(noCharts.degraded, true);
  assert.equal(noCharts.msg, "Charts are unavailable.");
  const neither = await initFlags({ charts: false, directives: false });
  assert.match(neither.msg, /lazy loader.*Charts are unavailable/);
});

test("degraded is off when both scripts loaded", async () => {
  assert.deepEqual(await initFlags({ charts: true, directives: true }), { degraded: false, msg: "" });
});

test("init only registers its listeners once", async () => {
  const h = loadApp(async () => ({ json: async () => ({ loggedIn: false }) }), { charts: true, directives: true });
  let added = 0;
  h.ctx.document.addEventListener = () => { added += 1; };
  await h.app.init();
  await h.app.init();
  assert.equal(added, 2, "visibilitychange and keydown, once each");
});
