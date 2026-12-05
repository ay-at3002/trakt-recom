"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const { loadApp, loadAppRealLoad, plain, tile } = require("./harness");

const insights = (over = {}) => ({
  freshness: { now: 10000, last_check: 9990, poll_seconds: 60, tiers: [] },
  profile: { genres: [], subgenres: [], languages: [], rating_hist: [0, 0, 1, 0, 0, 0, 0, 0, 0, 2], avg_rating: 7.5, agree_pct: 0.5, crowd_gap: 0 },
  quality: { curves: [], profile_target: "absolute", baseline: null, best_alpha: null },
  ...over,
});
const withInsights = (over) => { const h = loadApp(); h.app.insights = insights(over); return h.app; };

// ---- helpers ----
test("dur switches from minutes to hours at one hour", () => {
  const { app } = loadApp();
  assert.equal(app.dur(59), "1 min");
  assert.equal(app.dur(600), "10 min");
  assert.equal(app.dur(3599), "60 min");
  assert.equal(app.dur(3600), "1 h");
  assert.equal(app.dur(5400), "2 h");
});

test("ago formats seconds, minutes and hours and never goes negative", () => {
  const app = withInsights();
  assert.equal(app.ago(10000), "0 s ago");
  assert.equal(app.ago(9950), "50 s ago");
  assert.equal(app.ago(9910), "90 s ago".replace("90 s", "2 min"));   // 90 s rounds into the minute band
  assert.equal(app.ago(10000 - 3000), "50 min ago");
  assert.equal(app.ago(10000 - 7200), "2 h ago");
  assert.equal(app.ago(10500), "0 s ago", "a timestamp from the future clamps to now");
});

test("barPct scales to the largest value and survives empty or zero input", () => {
  const { app } = loadApp();
  assert.equal(app.barPct(5, [5, 10]), 50);
  assert.equal(app.barPct(10, [5, 10]), 100);
  assert.equal(app.barPct(0, []), 0);
  assert.equal(app.barPct(3, [0, 0]), 300, "documented behaviour: the divisor floors at 1");
});

test("fmt prints two decimals and a dash for null", () => {
  const { app } = loadApp();
  assert.equal(app.fmt(0.5), "0.50");
  assert.equal(app.fmt(null), "–");
  assert.equal(app.fmt(undefined), "–");
});

test("freshPct clamps to 0..1 and nextRefresh never goes negative", () => {
  const app = withInsights();
  assert.equal(app.freshPct({ fetched_at: 9000, ttl: 2000 }), 0.5);
  assert.equal(app.freshPct({ fetched_at: 0, ttl: 100 }), 1);
  assert.equal(app.freshPct({ fetched_at: 20000, ttl: 100 }), 0);
  assert.equal(app.nextRefresh({ fetched_at: 0, ttl: 100 }), "0 min");
  assert.equal(app.nextRefresh({ fetched_at: 9400, ttl: 3600 }), "50 min");
});

test("tasteSentence lists the top three genres and the crowd agreement", () => {
  const app = withInsights({ profile: { ...insights().profile, genres: ["drama", "crime", "comedy", "horror"].map((tag) => ({ tag })), agree_pct: 0.62 } });
  assert.equal(app.tasteSentence(), "You rate drama, crime and comedy highest. You land within a point of the crowd on 62% of titles.");
});

test("tasteSentence copes with one genre, none, and a missing agreement", () => {
  let app = withInsights({ profile: { ...insights().profile, genres: [{ tag: "drama" }], agree_pct: null } });
  assert.equal(app.tasteSentence(), "You rate drama highest.");
  app = withInsights({ profile: { ...insights().profile, genres: [], agree_pct: null } });
  assert.equal(app.tasteSentence(), "");
  app = withInsights({ profile: { ...insights().profile, genres: [{ tag: "a" }, { tag: "b" }], agree_pct: 0 } });
  assert.equal(app.tasteSentence(), "You rate a and b highest. You land within a point of the crowd on 0% of titles.");
});

test("crowdText and crowdPos cover below, above, equal and unknown", () => {
  const gap = (g) => withInsights({ profile: { ...insights().profile, crowd_gap: g } });
  assert.equal(gap(null).crowdText(), "");
  assert.equal(gap(0.1).crowdText(), "You rate almost exactly like the crowd on average.");
  assert.equal(gap(0.8).crowdText(), "You rate 0.8 points above the crowd on average.");
  assert.equal(gap(-1.234).crowdText(), "You rate 1.2 points below the crowd on average.");
  assert.equal(gap(0).crowdPos(), 50);
  assert.equal(gap(100).crowdPos(), 96);
  assert.equal(gap(-100).crowdPos(), 4);
});

test("langParts keeps five slices and folds the rest into Other", () => {
  const langs = (n) => Array.from({ length: n }, (_, i) => ({ lang: `l${i}`, count: 10 - i }));
  assert.equal(withInsights({ profile: { ...insights().profile, languages: langs(3) } }).langParts().length, 3);
  const parts = plain(withInsights({ profile: { ...insights().profile, languages: langs(8) } }).langParts());
  assert.equal(parts.length, 5);
  assert.deepEqual(parts[4], { label: "Other", count: 6 + 5 + 4 + 3 });
  assert.equal(parts[0].label, "L0");
});

test("histLabel and cloudWeight", () => {
  const app = withInsights({ profile: { ...insights().profile, subgenres: [{ affinity: 0.5 }, { affinity: 0.25 }] } });
  assert.equal(app.histLabel(), "Ratings 1 to 10: 1: 0, 2: 0, 3: 1, 4: 0, 5: 0, 6: 0, 7: 0, 8: 0, 9: 0, 10: 2. Average 7.5");
  assert.equal(app.cloudWeight({ affinity: 0.5 }), "1.50");
  assert.equal(app.cloudWeight({ affinity: -3 }), "0.85");
});

test("qualityBars is empty without curves and maps AUC to a 0..100 bar", () => {
  assert.deepEqual(plain(withInsights().qualityBars()), []);
  const curve = (label, v) => ({ label, absolute: v, residual: v });
  const app = withInsights({ quality: { curves: [curve("1 month", { auc: 0.5, blend_auc: 0.5 }), curve("1 year", { auc: 0.75, blend_auc: 1 })], profile_target: "absolute", baseline: 0.9, best_alpha: 0.7 } });
  const bars = plain(app.qualityBars());
  assert.deepEqual(bars.map((b) => [b.label, b.kind, b.pct]), [["Community rating alone", "base", 80], ["Your taste profile", "you", 50], ["Blend of both", "blend", 100]]);
});

test("qualityBars falls back to the first curve, clamps, and tolerates null values", () => {
  const app = withInsights({ quality: { curves: [{ label: "1 month", absolute: { auc: 1.4, blend_auc: null }, residual: null }], profile_target: "absolute", baseline: null, best_alpha: null } });
  const bars = plain(app.qualityBars());
  assert.equal(bars[0].pct, 0, "null reads as the 0.5 chance line");
  assert.equal(bars[1].pct, 100);
  assert.equal(bars[2].pct, 0);
  const missing = withInsights({ quality: { curves: [{ label: "1 year", absolute: null, residual: null }], profile_target: "residual", baseline: 0.9, best_alpha: null } });
  assert.deepEqual(plain(missing.qualityBars()), []);
});

test("qualityVerdict names the crowd weight and the profile target", () => {
  const verdict = (q) => withInsights({ quality: { curves: [], baseline: null, ...q } }).qualityVerdict();
  assert.match(verdict({ best_alpha: 0.7, profile_target: "absolute" }), /^The best blend leans 70% on the crowd's opinion\. Your tags tell us little/);
  assert.match(verdict({ best_alpha: null, profile_target: "residual" }), /^Your profile is trained on where you differ/);
});

// ---- rows and hero ----
test("hero is the first item of the first row; visibleItems skips it only while the hero is shown", () => {
  const { app } = loadApp();
  assert.equal(app.hero, null);
  app.rows = [{ id: "top", items: [] }];
  assert.equal(app.hero, null);
  app.rows = [{ id: "top", items: [tile(1), tile(2), tile(3)] }, { id: "other", items: [tile(4), tile(5)] }];
  assert.equal(app.hero.id, 1);
  assert.deepEqual(plain(app.visibleItems(app.rows[0])).map((i) => i.id), [2, 3]);
  assert.deepEqual(plain(app.visibleItems(app.rows[1])).map((i) => i.id), [4, 5]);
  app.collapsed = { hero: true };
  assert.deepEqual(plain(app.visibleItems(app.rows[0])).map((i) => i.id), [1, 2, 3]);
});

test("memoryHint explains the half-life and special-cases Lifetime", () => {
  const { app } = loadApp();
  app.memoryIdx = 2;
  assert.equal(app.memoryHint, "A rating from 1 year ago counts half as much as one from today.");
  app.memoryIdx = 4;
  assert.equal(app.memoryHint, "Everything you've rated counts equally.");
});

test("apply merges a response into existing objects so identities survive", () => {
  const { app } = loadApp();
  const res = (score) => ({ rows: [{ id: "top", title: "Top", items: [tile(1, { score }), tile(2, { score })] }], profile: { watched: 1 }, hidden: [], chips: ["drama"], profile_url: "https://trakt.tv/users/me" });
  app.apply(res(10));
  const row = app.rows[0], item = row.items[0];
  app.apply(res(20));
  assert.strictEqual(app.rows[0], row);
  assert.strictEqual(app.rows[0].items[0], item);
  assert.equal(item.score, 20);
  assert.equal(app.profileUrl, "https://trakt.tv/users/me");
  app.apply(null);
  assert.deepEqual(plain([app.rows, app.profile, app.chipsAvail, app.hidden]), [[], null, [], []]);
});

// ---- load ----
test("load builds the query from the current selection and applies the response", async () => {
  const body = { rows: [{ id: "top", items: [tile(1)] }], profile: {}, hidden: [], chips: [], profile_url: null };
  const h = loadAppRealLoad(async () => ({ json: async () => body }));
  h.app.kind = "movies"; h.app.memoryIdx = 1; h.app.vibe = "dark & cozy"; h.app.chips = ["drama", "crime"];
  await h.app.load({ refresh: true });
  const url = new URL("http://x" + h.fetchLog[0].url);
  assert.equal(url.pathname, "/api/recs");
  assert.deepEqual(Object.fromEntries(url.searchParams), { kind: "movies", halflife: "90", vibe: "dark & cozy", chips: "drama,crime", refresh: "1" });
  assert.equal(h.app.rows[0].items[0].id, 1);
  assert.equal(h.app.loading, false);
  assert.equal(h.app.error, "");
});

test("every request to /api/* carries the X-Recom header", async () => {
  const body = { rows: [], profile: {}, hidden: [], chips: [], profile_url: null, results: [] };
  const h = loadAppRealLoad(async () => ({ json: async () => body }));
  h.app.sq = "dune"; h.app.auth = true;
  await h.app.boot(true);           // /api/status
  await h.app.load();               // /api/recs
  await h.app.loadInsights();       // /api/insights
  await h.app.search();             // /api/search
  await h.app.send({ id: 1, tags: [], title: "T" }, "like");   // /api/feedback
  const urls = h.fetchLog.map((f) => new URL("http://x" + f.url).pathname).sort();
  assert.deepEqual(urls, ["/api/feedback", "/api/insights", "/api/recs", "/api/search", "/api/status"]);
  for (const f of h.fetchLog) assert.equal(f.init.headers["X-Recom"], "1", f.url);
  assert.equal(h.fetchLog.find((f) => f.url === "/api/feedback").init.headers["Content-Type"], "application/json");
});

test("load maps a 401 to the login screen and errors to a readable message", async () => {
  let h = loadAppRealLoad(async () => ({ ok: false, status: 401, json: async () => ({ error: "login" }) }));
  h.app.auth = true;
  await h.app.load();
  assert.equal(h.app.auth, false);
  h = loadAppRealLoad(async () => ({ ok: false, status: 503, json: async () => ({ error: "Trakt unreachable" }) }));
  await h.app.load();
  assert.match(h.app.error, /^Couldn't load recommendations: Trakt unreachable\./);
  assert.equal(h.app.loading, false);
});

// ---- feedback state transitions ----
const setup = (respond) => {
  const h = loadApp(respond);
  const a = tile(1, { title: "Alpha" }), b = tile(2, { title: "Beta" });
  h.app.rows = [{ id: "top", items: [a, b] }, { id: "other", items: [tile(1, { title: "Alpha" }), tile(3)] }];
  h.app.cache = { shows: { rows: [{ id: "top", items: [tile(1), tile(2)] }], hidden: [] } };
  h.app.hidden = [];
  return { ...h, a, b };
};
const posted = (h) => h.fetchLog.filter((f) => f.url === "/api/feedback").map((f) => f.body);

test("like sets the flag, posts the right body, and toasts with an undo", async () => {
  const h = setup();
  await h.app.react(h.a, "like");
  assert.equal(h.a.feedback, "like");
  assert.deepEqual(posted(h), [{ kind: "shows", id: 1, action: "like", tags: ["drama"], title: "Alpha" }]);
  assert.equal(h.fetchLog[0].init.method, "POST");
  assert.equal(h.fetchLog[0].init.headers["Content-Type"], "application/json");
  assert.equal(h.app.toast.msg, "Liked: Alpha");
  assert.equal(typeof h.app.toast.undo, "function");
  assert.equal(h.app.rows[0].items.length, 2, "a like keeps the tile");
});

test("liking a liked title clears the like; undo of a like sends clear", async () => {
  const h = setup();
  h.a.feedback = "like";
  await h.app.react(h.a, "like");
  assert.equal(h.a.feedback, null);
  assert.equal(posted(h)[0].action, "clear");
  assert.equal(h.app.toast.msg, "Like removed: Alpha");
  const h2 = setup();
  await h2.app.react(h2.a, "like");
  await h2.app.toast.undo();
  assert.deepEqual(posted(h2).map((p) => p.action), ["like", "clear"]);
  assert.equal(h2.app.toast.msg, "Undone: Alpha");
});

test("dislike and seen hide the title everywhere, in rows, cache and the hidden list", async () => {
  for (const [action, label] of [["dislike", "Hidden"], ["seen", "Marked as seen"]]) {
    const h = setup();
    await h.app.react(h.a, action);
    assert.ok(h.app.rows.every((r) => r.items.every((i) => i.id !== 1)), "gone from every row");
    assert.equal(h.app.cache.shows.rows[0].items.length, 1, "the per-kind cache is kept honest");
    assert.deepEqual(plain(h.app.hidden[0]), { id: 1, title: "Alpha", action, kind: "shows" });
    assert.deepEqual(plain(h.app.cache.shows.hidden[0]), { id: 1, title: "Alpha", action, kind: "shows" });
    assert.equal(h.app.toast.msg, `${label}: Alpha`);
  }
});

test("undo of a hide restores to the previous state: cleared, or the earlier like", async () => {
  const h = setup();
  await h.app.react(h.a, "dislike");
  await h.app.toast.undo();
  assert.deepEqual(posted(h).map((p) => p.action), ["dislike", "clear"]);
  assert.equal(h.app.toast.msg, "Undone: Alpha");
  assert.equal(h.app.toast.undo, undefined);
  assert.deepEqual(plain(h.loadCalls.at(-1)), { quiet: true });
  const h2 = setup();
  h2.a.feedback = "like";
  await h2.app.react(h2.a, "seen");
  await h2.app.toast.undo();
  assert.deepEqual(posted(h2).map((p) => p.action), ["seen", "like"]);
});

test("a failed save rolls everything back and offers no undo", async () => {
  const h = setup(async () => ({ ok: false, status: 500 }));
  const before = plain(h.app.rows);
  await h.app.react(h.a, "dislike");
  assert.deepEqual(plain(h.app.rows), before);
  assert.deepEqual(plain(h.app.hidden), []);
  assert.equal(h.a.feedback, null);
  assert.equal(h.app.toast.msg, "Couldn't save feedback. Try again.");
  assert.equal(h.app.toast.undo, undefined);
  assert.deepEqual(plain(h.loadCalls.at(-1)), { quiet: true });
  const h2 = setup(async () => ({ ok: false, status: 409 }));
  await h2.app.react(h2.a, "like");
  assert.equal(h2.a.feedback, null, "an optimistic like is reverted too");
});

test("undo acts on the kind the reaction was made in, even after switching tabs", async () => {
  const h = setup();
  await h.app.react(h.a, "dislike");
  h.app.kind = "movies";
  await h.app.toast.undo();
  assert.deepEqual(posted(h).map((p) => p.kind), ["shows", "shows"]);
  assert.equal(h.app.cache.shows, undefined, "the other kind's cache is dropped, not reloaded");
  assert.ok(!h.loadCalls.some((c) => c && c.quiet && h.app.kind === "shows"));
});

test("a reaction aborts the in-flight load and schedules one quiet rescore", async () => {
  const h = setup();
  let aborted = false;
  h.app.ctrl = { abort: () => { aborted = true; } };
  await h.app.react(h.a, "like");
  assert.ok(aborted);
  const rescore = h.timers.find((t) => t.ms === 700);
  assert.ok(rescore);
  rescore.fn();
  assert.deepEqual(plain(h.loadCalls.at(-1)), { quiet: true });
});

test("the rescore after a reaction drops the cache instead of loading when the kind changed", async () => {
  const h = setup();
  await h.app.react(h.a, "like");
  h.app.kind = "movies";
  h.timers.find((t) => t.ms === 700).fn();
  assert.equal(h.app.cache.shows, undefined);
});

test("restore sends clear for the title's own kind and removes it from the hidden list", async () => {
  const h = setup();
  h.app.hidden = [{ id: 7, title: "Gamma", action: "dislike", kind: "movies" }, { id: 8, title: "Delta", action: "seen", kind: "shows" }];
  let closed = false;
  h.app.$refs = { hiddenDlg: { close: () => { closed = true; }, querySelectorAll: () => [], querySelector: () => null }, search: { focus() {} } };
  await h.app.restore(h.app.hidden[0]);
  assert.deepEqual(posted(h), [{ kind: "movies", id: 7, action: "clear", tags: [], title: "Gamma" }]);
  assert.deepEqual(plain(h.app.hidden).map((x) => x.id), [8]);
  assert.equal(h.app.dlgMsg, "Restored: Gamma");
  assert.equal(closed, false, "the dialog stays while hidden titles remain");
  await h.app.restore(h.app.hidden[0]);
  assert.equal(closed, true);
  assert.equal(h.app.toast.msg, "Restored: Delta");
});

test("a failed restore shows the error in the dialog and as a toast", async () => {
  const h = setup(async () => ({ ok: false, status: 500 }));
  h.app.hidden = [{ id: 7, title: "Gamma", action: "dislike", kind: "shows" }];
  h.app.$refs = { hiddenDlg: {}, search: {} };
  await h.app.restore(h.app.hidden[0]);
  assert.equal(h.app.dlgErr, "Couldn't save feedback. Try again.");
  assert.equal(h.app.toast.msg, h.app.dlgErr);
  assert.equal(h.app.hidden.length, 1);
});

// ---- toast timing ----
test("toasts with an undo stay 10 s, plain ones 6 s, and pause and resume", () => {
  const { app, timers } = loadApp();
  app.say("plain");
  assert.equal(timers.at(-1).ms, 6000);
  app.say("with undo", () => {});
  assert.equal(timers.at(-1).ms, 10000);
  app.toastPause();
  assert.ok(timers.at(-1).cleared);
  app.toastResume();
  assert.equal(timers.at(-1).ms, 10000);
  timers.at(-1).fn();
  assert.equal(app.toast, null);
  app.toastResume();   // nothing to resume once the toast is gone
});

// ---- search ----
test("search ignores one-character queries and sends the selected memory", async () => {
  const h = setup(async () => ({ json: async () => ({ results: [{ id: 1, url: "u" }] }) }));
  h.app.sq = " a ";
  await h.app.search();
  assert.equal(h.fetchLog.length, 0);
  assert.equal(h.app.sOpen, false);
  h.app.sq = "dark matter"; h.app.memoryIdx = 3;
  await h.app.search();
  assert.equal(h.fetchLog[0].url, "/api/search?q=dark%20matter&halflife=1095");
  assert.equal(h.app.sIdx, 0);
  assert.equal(h.app.sResQ, "dark matter");
});

test("search failure clears results and toasts; 401 logs out", async () => {
  let h = setup(async () => ({ ok: false, status: 429, json: async () => ({ error: "Trakt rate limit, try again shortly" }) }));
  h.app.sq = "dark";
  await h.app.search();
  assert.equal(h.app.sError, true);
  assert.match(h.app.toast.msg, /^Search failed: Trakt rate limit/);
  h = setup(async () => ({ ok: false, status: 401, json: async () => ({}) }));
  h.app.auth = true; h.app.sq = "dark";
  await h.app.search();
  assert.equal(h.app.auth, false);
});

// ---- small state helpers ----
test("collapse helpers persist and toggle", () => {
  const h = loadApp();
  h.app.toggleCollapse("i-taste");
  assert.equal(h.app.isCollapsed("i-taste"), true);
  assert.equal(JSON.parse(h.ctx.storage.get("collapsed"))["i-taste"], true);
  assert.equal(h.app.allCollapsed([]), false);
  h.app.collapseAll(["a", "b"]);
  assert.equal(h.app.allCollapsed(["a", "b"]), true);
  h.app.collapseAll(["a", "b"]);
  assert.equal(h.app.allCollapsed(["a", "b"]), false);
});

test("toggleChip adds and removes, and kind switching resets the selection", () => {
  const h = loadApp();
  h.app.toggleChip("drama"); h.app.toggleChip("crime");
  assert.deepEqual(plain(h.app.chips), ["drama", "crime"]);
  h.app.toggleChip("drama");
  assert.deepEqual(plain(h.app.chips), ["crime"]);
  h.app.vibe = "x";
  h.app.setKind("movies");
  assert.deepEqual(plain([h.app.kind, h.app.chips, h.app.vibe]), ["movies", [], ""]);
  assert.equal(h.ctx.storage.get("kind"), JSON.stringify("movies"));
});

test("stored values survive bad JSON in localStorage", () => {
  const h = loadApp();
  assert.equal(h.ctx.localStorage.getItem("missing"), null);
  h.ctx.storage.set("view", "{broken");
  const again = loadApp();   // a fresh instance reads defaults without throwing
  assert.equal(again.app.view, "foryou");
});

test("vibeLine explains how a vibe was read, with zero and keyword-only cases", () => {
  const { app } = loadApp();
  assert.equal(app.vibeLine({ text: "scary", tags: ["horror", "haunting", "possession", "gore"], matches: 111 }), "“scary” read as horror, haunting, possession and 1 more. 111 titles.");
  assert.equal(app.vibeLine({ text: "funny", tags: ["comedy"], matches: 1 }), "“funny” read as comedy. 1 title.");
  assert.equal(app.vibeLine({ text: "x", tags: ["a", "b", "c"], matches: 2 }), "“x” read as a, b and c. 2 titles.");
  assert.equal(app.vibeLine({ text: "xyzzy", tags: [], keywords: ["xyzzy"], matches: 7 }), "“xyzzy” matched as the word xyzzy in descriptions. 7 titles.");
  assert.equal(app.vibeLine({ text: "a b", tags: [], keywords: ["a", "b"], matches: 3 }), "“a b” matched as the words a and b in descriptions. 3 titles.");
  assert.equal(app.vibeLine({ text: "q", tags: [], matches: 3 }), "“q” matched as words in descriptions. 3 titles.");
  assert.equal(app.vibeLine({ text: "zombies", tags: [], matches: 0 }), "No unseen titles fit “zombies” yet. Try another word.");
});

test("apply stores the vibe interpretation and defaults to empty", () => {
  const { app } = loadApp();
  const res = { rows: [], chips: [], hidden: [], profile: null, vibe: [{ text: "a", tags: [], matches: 0 }] };
  app.apply(res);
  assert.equal(app.vibeInfo.length, 1);
  app.apply({ ...res, vibe: undefined });
  assert.deepEqual(plain(app.vibeInfo), []);
});

test("the spoken vibe summary is set only after a 1200 ms pause and never uses symbols", () => {
  const { app, timers } = loadApp();
  app.apply({ rows: [], chips: [], hidden: [], profile: null, vibe: [{ text: "scary", tags: ["horror"], matches: 4 }] });
  assert.equal(app.vibeSay, "");                       // not announced yet
  const t = timers.filter((x) => x.ms === 1200 && !x.cleared).at(-1);
  t.fn();
  assert.equal(app.vibeSay, "“scary” read as horror. 4 titles.");
  assert.doesNotMatch(app.vibeSay, /[→·…]/);
});

test("switching kind clears the cached vibe lines", () => {
  const { app } = loadApp();
  app.cache.movies = { rows: [], chips: [], hidden: [], profile: null, vibe: [{ text: "old", tags: [], matches: 1 }] };
  app.load = () => {};
  app.setKind("movies");
  assert.deepEqual(plain(app.vibeInfo), []);
});
