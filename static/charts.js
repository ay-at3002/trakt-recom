/* Pure SVG chart builders. Each returns a markup string for x-html; every dynamic string is escaped. */
const Charts = (() => {
  const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const PALETTE = ["var(--red)", "var(--c2)", "var(--c3)", "var(--c4)", "var(--c5)"];

  /** Radar of the strongest genres. items: [{tag, affinity}] */
  function radar(items) {
    items = (items || []).slice(0, 8);
    const n = items.length;
    if (n < 3) return "";
    const size = 420, c = size / 2, R = 118, max = Math.max(...items.map((g) => g.affinity), 0.01);
    const at = (i, r) => { const a = -Math.PI / 2 + (i * 2 * Math.PI) / n; return [c + r * Math.cos(a), c + r * Math.sin(a)]; };
    const ring = (f) => items.map((_, i) => at(i, R * f).map((v) => v.toFixed(1)).join(",")).join(" ");
    const rings = [0.25, 0.5, 0.75, 1].map((f) => `<polygon class="c-grid" points="${ring(f)}"/>`).join("");
    const spokes = items.map((_, i) => { const [x, y] = at(i, R); return `<line class="c-grid" x1="${c}" y1="${c}" x2="${x.toFixed(1)}" y2="${y.toFixed(1)}"/>`; }).join("");
    const pts = items.map((g, i) => at(i, (R * Math.max(g.affinity, 0)) / max));
    const poly = pts.map((p) => p.map((v) => v.toFixed(1)).join(",")).join(" ");
    const dots = pts.map((p, i) => `<circle class="c-dot" cx="${p[0].toFixed(1)}" cy="${p[1].toFixed(1)}" r="4"><title>${esc(items[i].tag)}: ${items[i].affinity.toFixed(2)}</title></circle>`).join("");
    const labels = items.map((g, i) => {
      const [x, y] = at(i, R + 20);
      const anchor = x < c - 6 ? "end" : x > c + 6 ? "start" : "middle";
      return `<text class="c-label" x="${x.toFixed(1)}" y="${y.toFixed(1)}" text-anchor="${anchor}" dominant-baseline="middle">${esc(g.tag)}</text>`;
    }).join("");
    return `<svg viewBox="0 0 ${size} ${size}" role="img" aria-label="${esc("Strongest genres: " + items.map((g) => `${g.tag} ${g.affinity.toFixed(2)}`).join(", "))}">${rings}${spokes}<polygon class="c-poly" points="${poly}"/>${dots}${labels}</svg>`;
  }

  /** Donut: parts [{label, count}] -> svg only (legend is plain HTML). */
  function donut(parts) {
    const total = parts.reduce((s, p) => s + p.count, 0);
    if (!total) return "";
    const r = 42, circ = 2 * Math.PI * r;
    let offset = 0;
    const arcs = parts.map((p, i) => {
      const len = (p.count / total) * circ;
      const arc = `<circle class="c-arc" cx="60" cy="60" r="${r}" stroke="${PALETTE[i % PALETTE.length]}" stroke-dasharray="${len.toFixed(2)} ${(circ - len).toFixed(2)}" stroke-dashoffset="${(-offset).toFixed(2)}"><title>${esc(p.label)}: ${p.count}</title></circle>`;
      offset += len;
      return arc;
    }).join("");
    return `<svg viewBox="0 0 120 120" role="img" aria-label="${esc("Languages: " + parts.map((p) => `${p.label} ${p.count}`).join(", "))}"><circle class="c-track" cx="60" cy="60" r="${r}"/>${arcs}<text class="c-center" x="60" y="60" text-anchor="middle" dominant-baseline="middle">${total}</text></svg>`;
  }

  /** Gauge ring for a 0..1 value. */
  function ring(value, label) {
    const v = Math.max(0, Math.min(1, value ?? 0)), r = 30, circ = 2 * Math.PI * r;
    return `<svg viewBox="0 0 80 80" role="img" aria-label="${esc(label)}: ${Math.round(v * 100)}%"><circle class="c-track" cx="40" cy="40" r="${r}"/><circle class="c-ring" cx="40" cy="40" r="${r}" style="--len:${(v * circ).toFixed(1)};--circ:${circ.toFixed(1)}" stroke-dasharray="${(v * circ).toFixed(1)} ${circ.toFixed(1)}"/><text class="c-center sm" x="40" y="40" text-anchor="middle" dominant-baseline="middle">${value == null ? "–" : Math.round(v * 100) + "%"}</text></svg>`;
  }

  /** Two-series area chart. months: [{month, watched, rated}] */
  function activity(months) {
    if (!months || months.length < 2) return "";
    const W = 640, H = 170, padX = 8, top = 10, bottom = 26;
    const max = Math.max(...months.map((m) => Math.max(m.watched, m.rated)), 1);
    const x = (i) => padX + (i * (W - 2 * padX)) / (months.length - 1);
    const y = (v) => top + (1 - v / max) * (H - top - bottom);
    const line = (key) => months.map((m, i) => `${i ? "L" : "M"}${x(i).toFixed(1)} ${y(m[key]).toFixed(1)}`).join(" ");
    const area = (key) => `${line(key)} L${x(months.length - 1).toFixed(1)} ${H - bottom} L${x(0).toFixed(1)} ${H - bottom} Z`;
    const grid = [0.25, 0.5, 0.75, 1].map((f) => `<line class="c-grid" x1="${padX}" x2="${W - padX}" y1="${y(max * f).toFixed(1)}" y2="${y(max * f).toFixed(1)}"/>`).join("");
    const ticks = months.map((m, i) => (i % 3 === 0 ? `<text class="c-axis" x="${x(i).toFixed(1)}" y="${H - 6}" text-anchor="middle">${esc(m.month.slice(2))}</text>` : "")).join("");
    const dots = months.map((m, i) => `<circle class="c-hit" cx="${x(i).toFixed(1)}" cy="${y(Math.max(m.watched, m.rated)).toFixed(1)}" r="9"><title>${esc(m.month)}: ${m.watched} watched, ${m.rated} rated</title></circle>`).join("");
    const table = `<table class="sr-only"><caption>Titles watched and rated per month</caption><thead><tr><th>Month</th><th>Watched</th><th>Rated</th></tr></thead><tbody>${months.map((m) => `<tr><td>${esc(m.month)}</td><td>${m.watched}</td><td>${m.rated}</td></tr>`).join("")}</tbody></table>`;
    return `${table}<svg viewBox="0 0 ${W} ${H}" preserveAspectRatio="none" aria-hidden="true"><defs><linearGradient id="gw" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="var(--c4)" stop-opacity=".45"/><stop offset="1" stop-color="var(--c4)" stop-opacity="0"/></linearGradient><linearGradient id="gr" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="var(--red)" stop-opacity=".5"/><stop offset="1" stop-color="var(--red)" stop-opacity="0"/></linearGradient></defs>${grid}<path d="${area("watched")}" fill="url(#gw)"/><path class="c-line w" d="${line("watched")}"/><path d="${area("rated")}" fill="url(#gr)"/><path class="c-line r" d="${line("rated")}"/>${ticks}${dots}</svg>`;
  }

  return { radar, donut, ring, activity, esc, PALETTE };
})();
