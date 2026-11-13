window.__recomDirectives = true;   // app.js checks this: if directives.js failed to load, rows would never mount
/* Alpine directives: x-reveal (fade in when scrolled into view) and x-countup (animate a number). */
document.addEventListener("alpine:init", () => {
  const reduce = () => matchMedia("(prefers-reduced-motion: reduce)").matches;

  Alpine.directive("reveal", (el, _, { cleanup }) => {
    el.classList.add("reveal");
    if (reduce() || !("IntersectionObserver" in window)) { el.classList.add("in"); return; }
    const io = new IntersectionObserver((entries) => {
      if (entries[0].isIntersecting) { el.classList.add("in"); io.disconnect(); }
    }, { threshold: 0.08, rootMargin: "0px 0px -4% 0px" });
    io.observe(el);
    cleanup(() => io.disconnect());
  });

  // x-inview="flag": set flag = true once the element is within 700px of the viewport. Rows use it to
  // mount their tiles lazily, which keeps the initial DOM and the number of reactive bindings small.
  Alpine.directive("inview", (el, { expression }, { evaluateLater, cleanup }) => {
    const set = evaluateLater(`${expression} = true`);
    if (!("IntersectionObserver" in window)) { set(); return; }
    const io = new IntersectionObserver((entries) => {
      if (entries[0].isIntersecting) { set(); io.disconnect(); }
    }, { rootMargin: "700px 0px" });
    io.observe(el);
    cleanup(() => io.disconnect());
  });

  Alpine.directive("countup", (el, { expression }, { evaluateLater, effect }) => {
    const get = evaluateLater(expression);
    let shown = 0, frame = 0;
    const write = (v, decimals) => {
      el.textContent = v.toLocaleString(undefined, { minimumFractionDigits: decimals, maximumFractionDigits: decimals });
    };
    effect(() => get((target) => {
      cancelAnimationFrame(frame);
      if (target == null || Number.isNaN(Number(target))) { el.textContent = "–"; return; }
      target = Number(target);
      const decimals = (String(target).split(".")[1] || "").length;
      if (reduce()) { shown = target; write(target, decimals); return; }
      const from = shown, start = performance.now(), duration = 900;
      const tick = (now) => {
        const p = Math.min(1, (now - start) / duration), eased = 1 - Math.pow(1 - p, 3);
        shown = from + (target - from) * eased;
        write(shown, decimals);
        if (p < 1) frame = requestAnimationFrame(tick);
      };
      frame = requestAnimationFrame(tick);
    }));
  });
});
