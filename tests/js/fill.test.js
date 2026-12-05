"use strict";
// "Still looking": while /api/recs says filling: true the UI shows one short line, asks again after 4 s at most twice,
// and speaks once.
const test = require("node:test");
const assert = require("node:assert/strict");
const { loadAppRealLoad } = require("./harness");

const body = (filling) => ({ rows: [], chips: [], hidden: [], profile: null, vibe: [], ...(filling ? { filling: true } : {}) });
const reasks = (h) => h.timers.filter((t) => t.ms === 4000 && !t.cleared);   // pending only
const scheduled = (h) => h.timers.filter((t) => t.ms === 4000).length;   // ever scheduled

test("filling shows the line, speaks once and asks again at most twice", async () => {
  const h = loadAppRealLoad(async () => ({ json: async () => body(true) }));
  const a = h.app;
  await a.load();
  assert.equal(a.filling, true);
  assert.match(a.fillLine, /^Still looking for more titles/);
  assert.equal(a.fillSay, "Still looking for more titles that fit your vibe.");
  assert.equal(reasks(h).length, 1);
  await reasks(h)[0].fn();                       // first re-ask
  assert.equal(a.fillTries, 2);
  assert.equal(scheduled(h), 2);
  await reasks(h)[0].fn();                       // second re-ask
  assert.equal(scheduled(h), 2, "no third re-ask is scheduled");
  assert.equal(reasks(h).length, 0);
  assert.equal(a.fillGaveUp, true);
  assert.match(a.fillLine, /Check back in a minute/);
  assert.equal(a.fillSay, "Still looking for more titles that fit your vibe.");   // spoken text never changes, so it is announced once
});

test("the line disappears when the server stops filling, and a new load resets the count", async () => {
  let filling = true;
  const h = loadAppRealLoad(async () => ({ json: async () => body(filling) }));
  const a = h.app;
  await a.load();
  filling = false;
  await reasks(h)[0].fn();
  assert.equal(a.filling, false);
  assert.equal(a.fillLine, "");
  filling = true;
  await a.load();                                // user-driven load: count starts over, speech re-armed
  assert.equal(a.fillTries, 1);
  assert.equal(a.fillGaveUp, false);
});

test("no filling means no line and no re-ask", async () => {
  const h = loadAppRealLoad(async () => ({ json: async () => body(false) }));
  await h.app.load();
  assert.equal(h.app.fillLine, "");
  assert.equal(reasks(h).length, 0);
});
