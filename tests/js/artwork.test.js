"use strict";
// Artwork URLs are validated where data enters the app (safeArtUrl / cleanArt), and x-html is limited to the Charts renderers.
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const { loadApp, plain } = require("./harness");

const h = loadApp();
const safe = vm.runInContext("safeArtUrl", h.ctx);
const clean = vm.runInContext("cleanArt", h.ctx);

test("safeArtUrl keeps https URLs on trakt.tv and its subdomains", () => {
  assert.equal(safe("https://media.trakt.tv/shows/245/medium/poster.webp"), "https://media.trakt.tv/shows/245/medium/poster.webp");
  assert.equal(safe("https://trakt.tv/a.jpg"), "https://trakt.tv/a.jpg");
  assert.equal(safe("https://walter-r2.trakt.tv/images/x.jpg.webp"), "https://walter-r2.trakt.tv/images/x.jpg.webp");
});

test("safeArtUrl rejects other hosts, schemes, credentials and quote breakouts", () => {
  for (const bad of [
    "http://media.trakt.tv/a.jpg", "https://evil.example/a.jpg", "https://trakt.tv.evil.example/a.jpg", "https://nottrakt.tv/a.jpg",
    "https://evil.example/?x=.trakt.tv", "https://user:pw@media.trakt.tv/a.jpg", "https://media.trakt.tv@evil.example/a.jpg",
    "javascript:alert(1)", "data:image/png;base64,AAAA", "//media.trakt.tv/a.jpg", "media.trakt.tv/a.jpg", "",
    "https://media.trakt.tv/a.jpg');background:url('https://evil.example/x", "https://media.trakt.tv/a b.jpg", "https://media.trakt.tv/a(1).jpg",
    "https://media.trakt.tv/a\\b.jpg", "https://media.trakt.tv/\"x.jpg", null, undefined, 42,
  ]) assert.equal(safe(bad), null, String(bad));
});

test("cleanArt nulls bad poster, fanart and logo and leaves other fields alone", () => {
  const it = clean({ id: 1, title: "T", poster: "https://media.trakt.tv/p.webp", fanart: "https://evil.example/f.jpg", logo: "javascript:1" });
  assert.deepEqual(plain(it), { id: 1, title: "T", poster: "https://media.trakt.tv/p.webp", fanart: null, logo: null });
  assert.deepEqual(plain(clean({ id: 2 })), { id: 2 });   // missing keys stay missing
});

test("apply and search results go through the artwork check", () => {
  const { app } = loadApp();
  app.apply({ rows: [{ id: "top", title: "t", items: [{ id: 1, title: "A", tags: [], poster: "https://evil.example/p.jpg", fanart: "https://media.trakt.tv/f.webp", why: [] }] }], chips: [], hidden: [], profile: null });
  assert.equal(app.rows[0].items[0].poster, null);
  assert.equal(app.rows[0].items[0].fanart, "https://media.trakt.tv/f.webp");
});

test("x-html is used only with the Charts renderers", () => {
  const dir = path.join(__dirname, "..", "..", "static");
  const files = fs.readdirSync(dir).filter((f) => /\.(html|js)$/.test(f) && f !== "alpine.min.js");
  let found = 0;
  for (const f of files) {
    const src = fs.readFileSync(path.join(dir, f), "utf8");
    for (const m of src.matchAll(/x-html\s*=\s*"([^"]*)"/g)) {
      found++;
      assert.match(m[1], /^Charts\.(radar|donut|ring|activity)\(/, `${f}: x-html="${m[1]}"`);
    }
    const rest = src.replace(/x-html\s*=\s*"[^"]*"/g, "");
    assert.doesNotMatch(rest, /\.innerHTML\s*=|insertAdjacentHTML|document\.write/, `${f} writes HTML outside the Charts renderers`);
    if (f.endsWith(".html")) assert.doesNotMatch(rest, /x-html/, `${f} has an x-html that is not a plain quoted attribute`);
  }
  assert.ok(found >= 5, "expected the Charts bindings to be found");
});
