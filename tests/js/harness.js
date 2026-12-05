// Loads the real static/charts.js and static/app.js into a vm sandbox with minimal browser stubs.
// No npm packages. Run with `node --test tests/js/*.test.js` (the glob form: on Node 22 passing the bare directory
// fails with MODULE_NOT_FOUND). bin/check does this and fails loudly if the glob matches nothing.
"use strict";
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

const STATIC = path.join(__dirname, "..", "..", "static");
const plain = (x) => JSON.parse(JSON.stringify(x === undefined ? null : x)); // strips the sandbox realm for deepEqual

function makeSandbox({ fetch } = {}) {
  const timers = [];
  const storage = new Map();
  const classes = new Set();
  const sandbox = {
    console, URL, URLSearchParams, AbortController, TextEncoder,
    timers, storage, classes,
    fetch: fetch || (async () => { throw new Error("unexpected fetch"); }),
    setTimeout: (fn, ms) => { timers.push({ fn, ms, cleared: false }); return timers.length; },
    clearTimeout: (id) => { if (timers[id - 1]) timers[id - 1].cleared = true; },
    requestAnimationFrame: (fn) => { fn(); return 0; },
    localStorage: { getItem: (k) => (storage.has(k) ? storage.get(k) : null), setItem: (k, v) => storage.set(k, String(v)) },
    matchMedia: () => ({ matches: false }),
    navigator: { platform: "Linux", userAgent: "node" },
    document: {
      documentElement: { dataset: {}, classList: { add: (c) => classes.add(c), remove: (c) => classes.delete(c) } },
      querySelector: () => null, addEventListener: () => {}, activeElement: null, hidden: false,
    },
  };
  sandbox.window = { scrollTo() {}, open() {} };
  return vm.createContext(sandbox);
}

function load(file, ctx) {
  vm.runInContext(fs.readFileSync(path.join(STATIC, file), "utf8"), ctx, { filename: file });
}

function loadCharts() {
  const ctx = makeSandbox();
  load("charts.js", ctx);
  return vm.runInContext("Charts", ctx);
}

/** A fresh app() instance. `fetchLog` records every request; `respond(url, init)` returns {ok,status,json}. */
function loadApp(respond, { charts = false, directives = false } = {}) {
  const fetchLog = [];
  const ctx = makeSandbox({
    fetch: async (url, init) => {
      fetchLog.push({ url: String(url), init, body: init && init.body ? JSON.parse(init.body) : undefined });
      const r = respond ? await respond(String(url), init) : {};
      return { ok: true, status: 200, json: async () => ({}), ...r };
    },
  });
  if (charts) load("charts.js", ctx);
  if (directives) ctx.window.__recomDirectives = true;
  load("app.js", ctx);
  const app = vm.runInContext("app()", ctx);
  // Alpine magics the component touches
  app.$nextTick = (fn) => fn();
  app.$refs = {};
  const calls = [];
  app.load = async (opts) => { calls.push(opts); };   // reaction code reschedules loads; record instead of fetching
  return { app, ctx, fetchLog, loadCalls: calls, timers: ctx.timers, vm, constants: () => vm.runInContext("({ MEMORY_DAYS, MEMORY_LABELS })", ctx) };
}

/** Same app but with the real load(), for testing request building and error handling. */
function loadAppRealLoad(respond) {
  const h = loadApp(respond);
  const real = vm.runInContext("app()", h.ctx).load;
  h.app.load = real;
  return h;
}

const tile = (id, over = {}) => ({ id, title: `T${id}`, tags: ["drama"], feedback: null, ...over });

module.exports = { loadCharts, loadApp, loadAppRealLoad, plain, tile };
