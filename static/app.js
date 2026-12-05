const MEMORY_DAYS = [30, 90, 365, 1095, 36500];
const API_HEADERS = { "X-Recom": "1" };   // every /api/* request carries it; the server rejects requests without it
const MEMORY_LABELS = ["1 month", "3 months", "1 year", "3 years", "Lifetime"];
const INSIGHT_IDS = ["i-taste", "i-glance", "i-rating", "i-decades", "i-lang", "i-activity", "i-health", "i-quality", "i-fresh"];

function stored(key, fallback) {
  try { return JSON.parse(localStorage.getItem(key)) ?? fallback; } catch { return fallback; }
}
function store(key, value) {
  try { localStorage.setItem(key, JSON.stringify(value)); } catch { /* private mode */ }
}
const PARTS = [["consensus", "Crowd rating"], ["taste", "Your taste"], ["source", "Trakt signals"], ["vibe", "Vibe"], ["feedback", "Your feedback"]];
const reduced = () => matchMedia("(prefers-reduced-motion: reduce)").matches;
// Artwork URLs end up in src attributes and in a CSS url('...'): accept only https URLs on trakt.tv or its subdomains,
// with no credentials and nothing that could break out of the quotes. Anything else becomes null (no image).
function safeArtUrl(u) {
  if (typeof u !== "string" || /[\s'"()<>\\]/.test(u)) return null;
  try {
    const x = new URL(u);
    const ok = x.protocol === "https:" && !x.username && !x.password && (x.hostname === "trakt.tv" || x.hostname.endsWith(".trakt.tv"));
    return ok ? x.href : null;
  } catch { return null; }
}
function cleanArt(it) {
  if (it) for (const k of ["poster", "fanart", "logo"]) if (k in it) it[k] = safeArtUrl(it[k]);
  return it;
}
const listOf = (a) => (a.length < 2 ? a.join("") : a.slice(0, -1).join(", ") + " and " + a[a.length - 1]);

function app() {
  return {
    auth: null,           // null while checking, then true/false
    view: stored("view", "foryou"),
    kind: stored("kind", "shows"),
    theme: document.documentElement.dataset.theme || "dark",
    density: document.documentElement.dataset.density || "comfortable",
    collapsed: stored("collapsed", {}),   // widget id -> true when collapsed
    insightIds: INSIGHT_IDS,
    filling: false, fillTries: 0, fillGaveUp: false, fillSay: "", fillTimer: null,   // thin vibe being filled in the background
    vibe: "", chips: [], vibeInfo: [], vibeSay: "",   // vibeInfo: how the server read each vibe; vibeSay: its spoken summary
    memoryIdx: stored("memoryIdx", 2),
    memoryLabels: MEMORY_LABELS,
    rows: [], profile: null, chipsAvail: [], hidden: [], insights: null, profileUrl: "",
    degradedMsg: "", loadStatus: "",
    detail: null, titleMsg: "",   // title detail dialog: { it, kind }
    degraded: false,      // a script failed to load: show a banner and mount rows without lazy loading
    loading: false, slow: false, loadingInsights: false, error: "", toast: null, dlgErr: "", dlgMsg: "",
    sq: "", sRes: [], sResQ: "", sError: false, sOpen: false, sIdx: -1, sLoading: false,
    cache: {},            // last response per kind, so the toggle is instant
    lastLoad: 0,
    ctrl: null, insCtrl: null, sCtrl: null, rescoreTimer: null, toastTimer: null, slowTimer: null,

    isMac: /Mac|iPhone|iPad/.test(navigator.platform || navigator.userAgent),
    get searchKey() { return this.isMac ? "⌘K" : "Ctrl K"; },
    get searchKeyAria() { return this.isMac ? "Meta+K" : "Control+K"; },

    // The first-sync promise is only true before any data has arrived.
    get loadingCopy() {
      return !this.profile && !Object.keys(this.cache).length
        ? "Syncing your Trakt history. The first sync can take up to about 20 seconds; after that it stays fast."
        : "Loading recommendations…";
    },

    get hero() { return this.rows.length && this.rows[0].items.length ? this.rows[0].items[0] : null; },
    // The first row's lead title is shown in the hero while it is expanded, so the carousel starts after it.
    visibleItems(row) { return row.id === "top" && this.hero && !this.isCollapsed("hero") ? row.items.slice(1) : row.items; },

    get memoryHint() {
      return this.memoryIdx === 4 ? "Everything you've rated counts equally."
        : `A rating from ${MEMORY_LABELS[this.memoryIdx]} ago counts half as much as one from today.`;
    },

    async init() {
      if (this._inited) return;   // Alpine calls init() itself; never register listeners twice
      this._inited = true;
      const noRows = window.__recomDirectives !== true, noCharts = typeof Charts === "undefined";
      this.degraded = noRows || noCharts;
      this.degradedMsg = [noRows && "Rows load without the lazy loader, so the page may feel slow.", noCharts && "Charts are unavailable."].filter(Boolean).join(" ");
      // Returning to the tab after watching something: re-check Trakt so seen titles disappear.
      document.addEventListener("visibilitychange", () => {
        if (this.auth && !document.hidden && Date.now() - this.lastLoad > 30000) this.load({ fresh: true });
      });
      // Cmd+K (macOS) / Ctrl+K focuses the search box. A modifier chord, so WCAG 2.1.4 does not apply.
      // Alt+Z undoes the last feedback while its toast is up (keyboard users cannot reach the toast in time).
      document.addEventListener("keydown", (e) => {
        if (!this.auth) return;
        if (e.key.toLowerCase() === "k" && (this.isMac ? e.metaKey : e.ctrlKey) && !e.altKey && !e.shiftKey) {
          if (document.querySelector("dialog[open]")) return;
          e.preventDefault(); this.$refs.search.focus(); this.$refs.search.select();
        } else if (e.altKey && e.code === "KeyZ" && this.toast && this.toast.undo) {
          e.preventDefault(); this.toast.undo();
        }
      });
      await this.boot();
    },

    async boot(retry = false) {
      this.error = "";
      try {
        let r = !retry && window.__status ? await window.__status : null;   // started in <head>
        if (!r) r = await fetch("/api/status", { headers: API_HEADERS });
        this.auth = (await r.json()).loggedIn;
      } catch {
        this.auth = null;
        this.error = "Can't reach Recom. Check that the server is running.";
        return;
      }
      if (this.auth) {
        this.load();
        if (this.view === "insights") this.loadInsights();
      }
    },

    // ---- appearance and layout ----
    toggleTheme() {
      this.theme = this.theme === "dark" ? "light" : "dark";
      document.documentElement.dataset.theme = this.theme;
      store("theme", this.theme);
      const m = document.querySelector("meta[name=theme-color]");
      if (m) m.content = this.theme === "light" ? "#f4f4f6" : "#0e0e10";
    },
    toggleDensity() {
      this.density = this.density === "compact" ? "comfortable" : "compact";
      document.documentElement.dataset.density = this.density;
      store("density", this.density);
    },
    isCollapsed(id) { return !!this.collapsed[id]; },
    toggleCollapse(id) {
      this.collapsed = { ...this.collapsed, [id]: !this.collapsed[id] };
      store("collapsed", this.collapsed);
    },
    foryouIds() { return ["hero", ...this.rows.map(r => r.id)]; },
    allCollapsed(ids) { return ids.length > 0 && ids.every(id => this.collapsed[id]); },
    collapseAll(ids) {
      // Animating up to 18 rows at once lays out the whole page every frame: switch transitions off for this change.
      const root = document.documentElement;
      root.classList.add("no-anim");
      requestAnimationFrame(() => requestAnimationFrame(() => root.classList.remove("no-anim")));
      const target = !this.allCollapsed(ids);
      this.collapsed = { ...this.collapsed, ...Object.fromEntries(ids.map(id => [id, target])) };
      store("collapsed", this.collapsed);
    },

    // ---- navigation ----
    home() {
      this.setView("foryou");
      this.vibe = ""; this.chips = []; this.sq = ""; this.sOpen = false;
      window.scrollTo({ top: 0, behavior: reduced() ? "auto" : "smooth" });
      this.load();
    },
    setView(view) {
      this.view = view; store("view", view);
      if (view === "insights") this.loadInsights();
    },
    setKind(kind) {
      if (kind === this.kind) return;
      this.kind = kind; store("kind", kind);
      this.chips = []; this.vibe = ""; this.insights = null;
      this.apply(this.cache[kind]);   // show the last result immediately, then refresh quietly
      this.vibeInfo = [];   // the cached lines belong to a vibe that is no longer typed
      this.load();
      if (this.view === "insights") this.loadInsights();
    },
    memoryChanged() {
      this.load();
      if (this.view === "insights") this.loadInsights();
    },
    reload() {
      this.load({ refresh: true });
      if (this.view === "insights") this.loadInsights();
    },
    toggleChip(c) {
      this.chips = this.chips.includes(c) ? this.chips.filter(x => x !== c) : [...this.chips, c];
      this.load();
    },
    nudge(ev, dir) {
      const track = ev.currentTarget.closest(".row").querySelector(".track:not(.track-ph)");
      track.scrollBy({ left: dir * track.clientWidth * 0.85, behavior: reduced() ? "auto" : "smooth" });
    },

    // One line per vibe: how the server read it and how many unseen titles fit.
    // Plain words only (no arrows or dots): screen readers speak those symbols aloud.
    vibeLine(v) {
      const q = `\u201c${v.text}\u201d`;
      if (!v.matches) return `No unseen titles fit ${q} yet. Try another word.`;
      const n = `${v.matches} title${v.matches === 1 ? "" : "s"}`;
      const tags = v.tags || [], words = v.keywords || [];
      if (!tags.length) return words.length ? `${q} matched as the word${words.length === 1 ? "" : "s"} ${listOf(words)} in descriptions. ${n}.` : `${q} matched as words in descriptions. ${n}.`;
      const more = tags.length - 3;
      return `${q} read as ${more > 0 ? tags.slice(0, 3).join(", ") + ` and ${more} more` : listOf(tags)}. ${n}.`;
    },
    // Spoken summary, updated only after typing has paused, so partial words are never announced.
    announceVibe() {
      clearTimeout(this._vs);
      this._vs = setTimeout(() => { this.vibeSay = this.vibeInfo.map(v => this.vibeLine(v)).join(" "); }, 1200);
    },

    // ---- data ----
    // Merge a response into the existing row and item objects, so unchanged tiles keep their identity
    // and Alpine re-runs effects only for fields that really changed.
    apply(res) {
      if (!res) { this.rows = []; this.vibeInfo = []; this.profile = null; this.chipsAvail = []; this.hidden = []; return; }
      res.rows.forEach(r => r.items.forEach(cleanArt));   // artwork is validated once, where data enters
      const same = (x, y) => x === y || JSON.stringify(x) === JSON.stringify(y);
      const oldRows = new Map(this.rows.map(r => [r.id, r]));
      this.rows = res.rows.map(nr => {
        const old = oldRows.get(nr.id);
        if (!old) return nr;
        for (const k of Object.keys(nr)) if (k !== "items" && !same(old[k], nr[k])) old[k] = nr[k];
        const oldItems = new Map(old.items.map(i => [i.id, i]));
        const items = nr.items.map(ni => {
          const oi = oldItems.get(ni.id);
          if (!oi) return ni;
          for (const k of Object.keys(ni)) if (!same(oi[k], ni[k])) oi[k] = ni[k];
          return oi;
        });
        if (items.length !== old.items.length || items.some((x, i) => x !== old.items[i])) old.items = items;
        return old;
      });
      this.vibeInfo = res.vibe || [];
      this.announceVibe();
      this.profile = res.profile; this.hidden = res.hidden; this.chipsAvail = res.chips;
      this.profileUrl = res.profile_url || this.profileUrl;
    },

    // quiet: refetch without touching the loading state (used after feedback, so nothing dims or flickers)
    get fillLine() {
      if (!this.filling) return "";
      return this.fillGaveUp ? "Still looking in the background. Check back in a minute for more." : "Still looking for more titles that fit\u2026";
    },

    async load({ refresh = false, fresh = false, quiet = false, fill = false } = {}) {
      store("memoryIdx", this.memoryIdx);
      clearTimeout(this.fillTimer);
      if (!fill) { this.fillTries = 0; this.fillGaveUp = false; this.fillSay = ""; }   // only a re-ask keeps the count
      if (this.ctrl) this.ctrl.abort();           // drop the stale in-flight request
      const ctrl = this.ctrl = new AbortController();
      const kind = this.kind;
      const qs = new URLSearchParams({
        kind, halflife: MEMORY_DAYS[this.memoryIdx], vibe: this.vibe, chips: this.chips.join(","),
        ...(refresh && { refresh: 1 }), ...(fresh && { fresh: 1 }),
      });
      this.error = "";
      if (!quiet) {
        this.loading = true;
        if (!this.rows.length) this.loadStatus = this.loadingCopy;
        clearTimeout(this.slowTimer);
        this.slowTimer = setTimeout(() => { if (ctrl === this.ctrl) this.slow = true; }, 300);   // dim only if it drags
      }
      try {
        // first load: reuse the request started in <head> when it asked for the same thing
        const pre = window.__recs && window.__recsKey === qs.toString() ? await window.__recs : null;
        window.__recs = null;
        const r = pre || await fetch("/api/recs?" + qs, { signal: ctrl.signal, headers: API_HEADERS });
        if (ctrl.signal.aborted) return;
        if (r.status === 401) { this.auth = false; return; }
        const res = await r.json();
        if (!r.ok) throw new Error(res.error || "Request failed");
        this.cache[kind] = res;
        const wasEmpty = !this.rows.length;
        if (kind === this.kind) this.apply(res);
        if (wasEmpty && !quiet && this.rows.length) this.loadStatus = "Recommendations loaded";
        this.lastLoad = Date.now();
        if (kind === this.kind) this.askAgain(res);
      } catch (e) {
        if (e.name !== "AbortError") { this.vibeInfo = []; this.error = `Couldn't load recommendations: ${e.message}. Check your connection and try again.`; }
      } finally {
        if (ctrl === this.ctrl) { this.loading = false; this.slow = false; clearTimeout(this.slowTimer); }
      }
    },

    // The server is fetching more titles for a thin vibe (res.filling): ask again in a few seconds, at most twice,
    // and speak up once. A change of kind or vibe cancels this, because load() clears the timer.
    askAgain(res) {
      this.filling = res.filling === true;
      if (!this.filling) return;
      if (!this.fillTries) this.fillSay = "Still looking for more titles that fit your vibe.";   // one announcement
      if (this.fillTries >= 2) { this.fillGaveUp = true; return; }
      this.fillTries++;
      this.fillTimer = setTimeout(() => this.load({ quiet: true, fill: true }), 4000);
    },

    async loadInsights() {
      if (this.insCtrl) this.insCtrl.abort();
      const ctrl = this.insCtrl = new AbortController();
      const qs = new URLSearchParams({ kind: this.kind, halflife: MEMORY_DAYS[this.memoryIdx] });
      this.loadingInsights = true; this.error = "";
      try {
        const r = await fetch("/api/insights?" + qs, { signal: ctrl.signal, headers: API_HEADERS });
        if (r.status === 401) { this.auth = false; return; }
        const res = await r.json();
        if (!r.ok) throw new Error(res.error || "Request failed");
        this.insights = res;
      } catch (e) {
        if (e.name !== "AbortError") this.error = `Couldn't load insights: ${e.message}. Try again in a moment.`;
      } finally {
        if (ctrl === this.insCtrl) this.loadingInsights = false;
      }
    },

    // ---- title search (header dropdown) ----
    async search() {
      const q = this.sq.trim();
      if (this.sCtrl) this.sCtrl.abort();
      this.sError = false;
      if (q.length < 2) { this.sRes = []; this.sResQ = ""; this.sOpen = false; this.sLoading = false; return; }
      const ctrl = this.sCtrl = new AbortController(); this.sLoading = true; this.sOpen = true;
      try {
        const r = await fetch("/api/search?q=" + encodeURIComponent(q) + "&halflife=" + MEMORY_DAYS[this.memoryIdx], { signal: ctrl.signal, headers: API_HEADERS });
        if (r.status === 401) { this.auth = false; return; }
        const res = await r.json();
        if (!r.ok) throw new Error(res.error || "Search failed");
        this.sRes = res.results.map(cleanArt); this.sResQ = q; this.sIdx = res.results.length ? 0 : -1;
      } catch (e) {
        if (e.name !== "AbortError") { this.sRes = []; this.sResQ = ""; this.sError = true; this.say(`Search failed: ${e.message}. Try again.`); }
      } finally {
        if (ctrl === this.sCtrl) this.sLoading = false;
      }
    },
    sMove(d) {
      if (!this.sRes.length) return;
      this.sOpen = true;
      this.sIdx = (this.sIdx + d + this.sRes.length) % this.sRes.length;
      this.$nextTick(() => document.getElementById("sr-" + this.sIdx)?.scrollIntoView({ block: "nearest" }));
    },
    sGo() {
      if (this.sLoading || this.sResQ !== this.sq.trim()) return;   // results belong to an older query
      this.openResult(this.sRes[this.sIdx]);
    },
    openResult(r) {
      if (!r) return;
      this.sOpen = false;
      this.openTitle(r, r.kind || (r.type === "movie" ? "movies" : "shows"), this.$refs.search);
    },

    // ---- title detail dialog ----
    // Plain clicks open the in-app view; modified clicks keep the link's normal behaviour (new tab).
    go(ev, it, kind) {
      if (ev.metaKey || ev.ctrlKey || ev.shiftKey || ev.altKey || ev.button) return;
      ev.preventDefault();
      this.openTitle(it, kind || this.kind, ev.currentTarget);
    },
    openTitle(it, kind, opener) {
      this.detail = { it, kind: kind || this.kind }; this.titleMsg = "";
      // where focus should land if the opener is gone when the dialog closes
      const tile = opener && opener.closest ? opener.closest(".tile") : null;
      this._origin = opener === this.$refs.search ? "search" : tile ? "tile" : opener && opener.closest && opener.closest(".hero-actions, .hero-poster, .hero-logo-box") ? "hero" : "";
      this._tile = tile;
      if (document.body) document.body.style.overflow = "hidden";   // lock page scroll behind the modal
      this.$nextTick(() => this.openDlg(this.$refs.titleDlg, opener));
    },
    titleClosed() {
      if (document.body) document.body.style.overflow = "";
      const lost = () => { const a = document.activeElement; return !a || a === document.body || a === document.documentElement; };
      const usable = (el) => el && el.isConnected && !el.disabled && !el.closest("[inert]") && el.getClientRects().length > 0;
      if (lost()) {   // the opener may be gone (dropdown option) or never focused (Safari links): walk the fallbacks
        const hero = () => document.querySelector(".hero-actions .btn");
        const order = [this._opener, ...(this._origin === "search" ? [this.$refs.search] : this._origin === "tile" ? [this._tile && this._tile.querySelector(".t-title a")] : this._origin === "hero" ? [hero()] : [])];
        const target = order.find(usable);
        if (target) target.focus();
      }
      if (lost()) { const m = document.getElementById("main"); if (m) { m.tabIndex = -1; m.focus(); } }
      this.detail = null; this.sOpen = false;   // returning focus to the search box must not reopen its list
    },
    async titleReact(action) {
      const d = this.detail;
      if (!d) return;
      if (action !== "like") this.closeDlg(this.$refs.titleDlg);   // the tile is gone after a hide: close first so focus lands sensibly
      await this.react(d.it, action, d.kind);
      if (action === "like") this.titleMsg = d.it.feedback === "like" ? `Liked: ${d.it.title}` : `Like removed: ${d.it.title}`;
    },
    async copyLink(it) {
      let ok = false;
      try { await navigator.clipboard.writeText(it.url); ok = true; }
      catch {
        try {   // legacy fallback
          const t = document.createElement("textarea");
          t.value = it.url; t.setAttribute("readonly", ""); t.style.position = "fixed"; t.style.opacity = "0";
          document.body.appendChild(t); t.select(); ok = document.execCommand("copy"); t.remove();
        } catch { ok = false; }
      }
      this.titleMsg = ok ? "Link copied" : "Couldn't copy the link. Use Open on Trakt and copy it from the address bar.";
      this.say(this.titleMsg);
    },
    typeLabel(d) { return (d.it.type || (d.kind === "movies" ? "movie" : "show")) === "movie" ? "Movie" : "Show"; },
    fitValue(it) { return it.score ?? it.fit ?? null; },
    votesText(it) { return it.votes ? ` (${Number(it.votes).toLocaleString()} votes)` : ""; },
    titleChips(it) {
      const seen = new Set();
      return [...(it.genres || []), ...(it.tags || [])].filter(t => { const k = String(t).toLowerCase(); return !seen.has(k) && seen.add(k); }).slice(0, 12);
    },

    // ---- feedback ----
    async send(it, action, kind = this.kind) {
      const r = await fetch("/api/feedback", {
        method: "POST", headers: { "Content-Type": "application/json", ...API_HEADERS },
        body: JSON.stringify({ kind, id: it.id, action, tags: it.tags || [], title: it.title }),
      });
      if (!r.ok) throw new Error("Couldn't save feedback");
    },

    removeEverywhere(id) {
      this.rows.forEach(row => { row.items = row.items.filter(x => x.id !== id); });
    },

    // kind: the item's own kind (a search result can belong to the other kind than the page shows)
    async react(it, action, kind = this.kind) {
      const here = kind === this.kind;
      const previous = it.feedback;
      const hides = action !== "like";
      const next = action === "like" && previous === "like" ? "clear" : action;
      const snapshot = here ? this.rows.map(row => ({ ...row, items: [...row.items] })) : null;
      const hiddenBefore = here ? [...this.hidden] : null;
      if (here && this.ctrl) this.ctrl.abort();   // an in-flight load predates this feedback and would overwrite it
      // keyboard users: remember where focus was so it can move to the neighbouring tile after a hide
      const tile = here && hides && document.activeElement ? document.activeElement.closest(".tile") : null;
      const next$ = tile && (tile.nextElementSibling || tile.previousElementSibling);
      const track = tile && tile.closest(".track");
      // optimistic UI: change the card now, rescore in the background
      if (hides) {
        const entry = { id: it.id, title: it.title, action, kind };
        if (here) { this.removeEverywhere(it.id); this.hidden.unshift(entry); }
        const c = this.cache[kind];   // keep the per-kind cache honest, or switching back would flash the title
        if (c) { c.rows.forEach(r => { r.items = r.items.filter(x => x.id !== it.id); }); if (!c.hidden.some(h => h.id === it.id)) c.hidden = [entry, ...c.hidden]; }
        if (tile) this.$nextTick(() => (next$ && next$.isConnected ? next$.querySelector(".ov-actions button") : track)?.focus());
      }
      else it.feedback = next === "clear" ? null : "like";
      try {
        await this.send(it, next, kind);
      } catch (e) {
        it.feedback = previous;
        if (here && kind === this.kind) { this.rows = snapshot; this.hidden = hiddenBefore; this.load({ quiet: true }); }
        else delete this.cache[kind];
        return this.say(`${e.message}. Try again.`);
      }
      const label = { like: "Liked", dislike: "Hidden", seen: "Marked as seen", clear: "Like removed" }[next];
      this.say(`${label}: ${it.title}`, () => this.undo(it, previous, kind));
      clearTimeout(this.rescoreTimer);
      this.rescoreTimer = setTimeout(() => { if (this.kind === kind) this.load({ quiet: true }); else delete this.cache[kind]; }, 700);
    },

    async undo(it, previous, kind) {
      this.toast = null;
      try { await this.send(it, previous || "clear", kind); }   // back to what it was: liked, or no feedback
      catch (e) { return this.say(`${e.message}. Try again.`); }
      if (this.kind === kind) this.load({ quiet: true }); else delete this.cache[kind];
      this.say(`Undone: ${it.title}`);
    },

    async restore(h) {
      this.dlgErr = ""; this.dlgMsg = "";
      const dlg = this.$refs.hiddenDlg;
      const at = this.hidden.findIndex(x => x.id === h.id);
      try {
        await this.send({ id: h.id, tags: [], title: h.title }, "clear", h.kind || this.kind);
        this.hidden = this.hidden.filter(x => x.id !== h.id);
        const msg = `Restored: ${h.title}`;
        if (!this.hidden.length) {
          this.closeDlg(dlg); this.$refs.search.focus(); this.sOpen = false; this.say(msg);   // dialog gone: toast announces
        } else {
          this.dlgMsg = msg;
          this.$nextTick(() => { const b = dlg.querySelectorAll("li button"); (b[Math.min(at, b.length - 1)] || dlg.querySelector("form button"))?.focus(); });
        }
        this.load({ quiet: true });
      } catch (e) {
        this.dlgErr = `${e.message}. Try again.`;   // the toast sits behind the open dialog
        this.say(this.dlgErr);
      }
    },

    say(msg, undo) {
      this.toast = { msg, undo };
      this.toastRun(undo ? 10000 : 6000);
    },
    toastRun(ms) { clearTimeout(this.toastTimer); this.toastTimer = setTimeout(() => (this.toast = null), ms); },
    toastPause() { clearTimeout(this.toastTimer); },
    toastResume() { if (this.toast) this.toastRun(this.toast.undo ? 10000 : 6000); },

    // ---- match breakdown (from /api/recs item.breakdown; absent means: show nothing) ----
    breakdown(it) {
      const b = it && it.breakdown;
      if (!b || typeof b !== "object") return [];
      const labels = b.labels || {};
      const neutral = (p) => (p.key === "feedback" && (p.note === "Your likes and dislikes" || p.note.startsWith("No "))) || (p.key === "vibe" && p.note.startsWith("No "));
      return PARTS.map(([key, label]) => ({ key, label, pct: Math.round(Number(b[key])), note: labels[key] || "" }))
        .filter(p => Number.isFinite(p.pct) && p.pct > 0 && !neutral(p));   // zero and neutral parts say nothing
    },
    breakdownText(it) {
      return this.breakdown(it).sort((a, b) => b.pct - a.pct).slice(0, 2).map(p => `${p.label} ${p.pct}%`).join(", ");
    },
    ringLabel(it) {
      const rows = this.breakdown(it).sort((a, b) => b.pct - a.pct);
      if (!rows.length) return `${it.score}% match (crowd + taste)`;
      const top = rows.slice(0, 2).map(p => `${p.label} ${p.pct}%`).join(", ");
      return `${it.score}% match (crowd + taste): ${rows[0].pct > 50 ? "mostly" : "largest parts"} ${top}`;
    },

    // ---- dialogs (fall back to the open attribute where <dialog> is unsupported) ----
    openDlg(dlg, opener) {
      this._opener = opener || document.activeElement;
      if (typeof dlg.showModal === "function") { dlg.showModal(); return; }
      dlg.setAttribute("open", "");   // legacy fallback: no focus trap, but Escape and initial focus work
      dlg.querySelector("button, a")?.focus();
      if (!dlg._esc) { dlg._esc = true; dlg.addEventListener("keydown", (e) => { if (e.key === "Escape") this.closeDlg(dlg); }); }
    },
    closeDlg(dlg) {
      if (typeof dlg.close === "function") dlg.close(); else { dlg.removeAttribute("open"); this._opener?.focus(); }
    },

    // ---- insights helpers ----
    barPct(n, all) { return Math.round(n / Math.max(...all, 1) * 100); },
    fmt(v) { return v == null ? "–" : v.toFixed(2); },
    dur(seconds) { return seconds >= 3600 ? `${Math.round(seconds / 3600)} h` : `${Math.round(seconds / 60)} min`; },
    ago(ts) {
      const s = Math.max(0, Math.round(this.insights.freshness.now - ts));
      if (s < 90) return `${s} s ago`;
      if (s < 5400) return `${Math.round(s / 60)} min ago`;
      return `${Math.round(s / 3600)} h ago`;
    },
    freshPct(t) { return Math.min(1, Math.max(0, (this.insights.freshness.now - t.fetched_at) / t.ttl)); },
    nextRefresh(t) { return this.dur(Math.max(0, t.ttl - (this.insights.freshness.now - t.fetched_at))); },
    langParts() {   // at most 5 slices, so palette colours never repeat
      const all = this.insights.profile.languages.map(l => ({ label: l.lang.toUpperCase(), count: l.count }));
      if (all.length <= 5) return all;
      return [...all.slice(0, 4), { label: "Other", count: all.slice(4).reduce((s, l) => s + l.count, 0) }];
    },
    histLabel() {
      const p = this.insights.profile;
      return `Ratings 1 to 10: ${p.rating_hist.map((n, i) => `${i + 1}: ${n}`).join(", ")}` + (p.avg_rating ? `. Average ${p.avg_rating}` : "");
    },
    cloudWeight(g) {
      const max = Math.max(...this.insights.profile.subgenres.map(x => x.affinity), 0.01);
      return (0.85 + 0.65 * Math.max(g.affinity, 0) / max).toFixed(2);
    },
    tasteSentence() {
      const p = this.insights.profile, top = p.genres.slice(0, 3).map(g => g.tag);
      let s = top.length ? `You rate ${listOf(top)} highest. ` : "";
      if (p.agree_pct != null) s += `You land within a point of the crowd on ${Math.round(p.agree_pct * 100)}% of titles.`;
      return s.trim();
    },
    crowdText() {
      const g = this.insights.profile.crowd_gap;
      if (g == null) return "";
      if (Math.abs(g) < 0.15) return "You rate almost exactly like the crowd on average.";
      return `You rate ${Math.abs(g).toFixed(1)} points ${g > 0 ? "above" : "below"} the crowd on average.`;
    },
    crowdPos() { return Math.max(4, Math.min(96, 50 + (this.insights.profile.crowd_gap || 0) * 25)); },
    qualityBars() {
      const q = this.insights.quality;
      if (!q.curves.length) return [];
      const cur = q.curves.find(c => c.label === "1 year") || q.curves[0], v = cur[q.profile_target];
      if (!v) return [];
      const bar = (label, value, kind) => ({ label, value, kind, pct: Math.max(0, Math.min(100, ((value ?? 0.5) - 0.5) / 0.5 * 100)) });
      return [bar("Community rating alone", q.baseline, "base"), bar("Your taste profile", v.auc, "you"), bar("Blend of both", v.blend_auc, "blend")];
    },
    qualityVerdict() {
      const q = this.insights.quality;
      const w = q.best_alpha != null ? Math.round(q.best_alpha * 100) : null;
      const lead = w != null ? `The best blend leans ${w}% on the crowd's opinion. ` : "";
      return lead + (q.profile_target === "residual"
        ? "Your profile is trained on where you differ from the crowd, which helped on the hold-out."
        : "Your tags tell us little beyond the crowd's opinion here, so the crowd rating carries most of the weight.");
    },
  };
}
