// Phones and tablets, shared by the atlas (index.html), the city maps (site.html) and the 3D models (model.html).
// Upright, the panel (<aside>) is a sheet at the bottom edge in three heights: its title alone, half the screen, nearly
// all of it; dragged by its head or set with the button there. Lying, or on any other touch screen, it stays at the
// side with a tab to fold it away. With a mouse on a wide window nothing changes. On <html>: class "sheet" or "side",
// and "small" on a phone; --peek = what the folded sheet covers of the bottom edge.
const SHEET = (() => {
  const root = document.documentElement, q = s => matchMedia(s);
  const UP = q("(max-width: 900px) and (orientation: portrait), (max-width: 640px)"), TOUCH = q("(pointer: coarse)"), LOW = q("(max-height: 500px)"), NARROW = q("(max-width: 900px)");
  const all = [], subs = [];
  const S = {
    get on() { return UP.matches; }, get side() { return !UP.matches && (TOUCH.matches || LOW.matches || NARROW.matches); },
    get touch() { return TOUCH.matches; }, get small() { return UP.matches && innerWidth < 640 || LOW.matches; },
    byFinger: TOUCH.matches,          // what touched last: a finger or pen, or a mouse
    aside: null, detail: null,
    change(f) { subs.push(f); },
    // How much of the bottom edge is covered now; the offset that puts a point in the middle of what is left.
    get cover() { return UP.matches ? Math.max(0, ...all.filter(p => p.shown).map(p => p.height(p.pos))) : 0; },
    get offset() { return [0, -Math.min(this.cover, innerHeight * 0.5) / 2]; },
    // The padding for framing a stretch of map: what the caller has for a wide window, else by the sheet.
    pad(wide, m = 30) {
      if (UP.matches) return { top: m + 20, left: m, right: m, bottom: Math.min(this.cover, innerHeight * 0.5) + m };
      return this.small ? { top: m, bottom: m, left: m, right: m } : wide;
    },
  };
  function panel(el, { start = "peek", label = "" } = {}) {
    const p = {
      el, pos: start, folded: false,
      get shown() { return getComputedStyle(el).display !== "none"; },
      height(pos) {
        const H = innerHeight, head = el.querySelector("header, .sh-title, h3");
        if (pos === "peek") {   // (its head, without the sign-in line, which goes when folded)
          const login = head?.querySelector(".edit-login");
          return Math.max(66, Math.min(150, 22 + (head ? head.offsetHeight - (login?.offsetHeight ? login.offsetHeight + 4 : 0) : 44)));
        }
        return Math.round(H * (pos === "half" ? 0.46 : 0.9));
      },
      set(pos) { p.pos = pos; p.draw(); },
      least(pos) { if (pos === "half" && p.pos === "peek") p.set("half"); },
      most(pos) { if (pos === "peek" ? p.pos !== "peek" : p.pos === "full") p.set(pos); },
      fold(f) { p.folded = f; p.draw(); },
      draw() {
        el.dataset.pos = p.pos;
        el.style.height = UP.matches ? p.height(p.pos) + "px" : "";
        if (UP.matches && p.pos === "peek") el.scrollTop = 0;
        btn.textContent = p.pos === "peek" ? `${label} ▲`.trim() : "▼";
        btn.setAttribute("aria-label", p.pos === "peek" ? "パネルを開く" : "パネルを畳む");
        if (p === S.aside) {
          root.classList.toggle("folded", S.side && p.folded);
          root.style.setProperty("--peek", (UP.matches ? p.height("peek") : 0) + "px");
          tab.textContent = p.folded === (tab.dataset.at === "right") ? "◀" : "▶";
          tab.setAttribute("aria-label", p.folded ? "パネルを開く" : "パネルを畳む");
        }
      },
    };
    const grip = document.createElement("div"); grip.className = "sh-grip"; el.prepend(grip);
    const btn = document.createElement("button"); btn.className = "sh-btn"; btn.type = "button"; grip.append(btn);
    btn.onclick = () => p.set(p.pos === "peek" ? "half" : "peek");
    // Dragged by the grip or the head; let go, it settles at the nearest height, or the next one in a quick flick.
    let d = null;
    el.addEventListener("pointerdown", e => {
      if (!UP.matches || !e.target.closest(".sh-grip, header") || e.target.closest("a, button, input")) return;
      d = { y: e.clientY, h: el.offsetHeight, last: e.clientY, t: e.timeStamp, v: 0, id: e.pointerId, moved: false };
    });
    addEventListener("pointermove", e => {
      if (!d || e.pointerId !== d.id) return;
      if (!d.moved && Math.abs(e.clientY - d.y) < 6) return;
      d.moved = true; el.classList.add("dragging");
      const dt = e.timeStamp - d.t; if (dt > 0) d.v = 0.6 * d.v + 0.4 * (d.last - e.clientY) / dt;
      d.last = e.clientY; d.t = e.timeStamp;
      el.style.height = Math.max(p.height("peek"), Math.min(innerHeight * 0.95, d.h + d.y - e.clientY)) + "px";
    });
    const end = e => {
      if (!d || e.pointerId !== d.id) return;
      const { moved, v } = d, h = el.offsetHeight, steps = ["peek", "half", "full"]; d = null; el.classList.remove("dragging");
      if (!moved) { if (e.type === "pointerup") p.set(p.pos === "peek" ? "half" : p.pos === "half" ? "full" : "half"); return; }
      const at = steps.map(s => p.height(s));
      let k = at.reduce((b, a, i) => Math.abs(a - h) < Math.abs(at[b] - h) ? i : b, 0);
      if (Math.abs(v) > 0.45) k = v > 0 ? at.findIndex(a => a > h) : at.findLastIndex(a => a < h);
      p.set(steps[k < 0 ? (v > 0 ? 2 : 0) : k]);
    };
    addEventListener("pointerup", end); addEventListener("pointercancel", end);
    all.push(p); return p;
  }
  const tab = document.createElement("button"); tab.className = "sh-tab"; tab.type = "button";
  S.init = ({ label, at = "right", start = "peek" }) => {
    const el = document.querySelector("aside");
    tab.dataset.at = at; root.dataset.aside = at; document.body.append(tab);
    S.aside = panel(el, { start, label }); S.aside.folded = LOW.matches;
    tab.onclick = () => S.aside.fold(!S.aside.folded);
    // A second panel over it (the atlas's details): opened at half height, its own title when folded.
    const det = document.getElementById("detail");
    if (det) {
      S.detail = panel(det, { start: "half", label: "詳細" });
      let title = "", was = false;
      const look = () => {
        const now = det.style.display === "block", t = det.querySelector("h3")?.textContent ?? "";
        if (now && (!was || t !== title)) { det.scrollTop = 0; if (!was || S.detail.pos === "peek") S.detail.pos = "half"; S.aside.most("peek"); if (S.side && S.small) S.aside.fold(true); }
        was = now; title = t; root.classList.toggle("detail-open", now); S.detail.draw();
      };
      new MutationObserver(look).observe(det, { attributes: true, attributeFilter: ["style"] });
      new MutationObserver(look).observe(document.getElementById("detail-body"), { childList: true });
    }
    // What is typed must stay above the keyboard
    el.addEventListener("focusin", e => { if (UP.matches && S.touch && e.target.matches("input[type=search], input[type=text], textarea")) S.aside.set("full"); });
    const lay = () => {
      root.classList.toggle("sheet", UP.matches); root.classList.toggle("side", S.side); root.classList.toggle("small", S.small); root.classList.toggle("touch", TOUCH.matches);
      all.forEach(p => p.draw()); subs.forEach(f => f());
    };
    for (const m of [UP, TOUCH, LOW, NARROW]) m.addEventListener("change", lay);
    addEventListener("resize", lay); lay();
    const head = el.querySelector("header"); if (head) new ResizeObserver(() => all.forEach(p => p.draw())).observe(head);
  };
  addEventListener("pointerdown", e => { S.byFinger = e.pointerType !== "mouse"; }, true);
  return S;
})();
document.head.insertAdjacentHTML("beforeend", `<style>
  .sh-grip, .sh-tab { display: none; }
  html.sheet body, html.side body { overflow: hidden; overscroll-behavior: none; }
  /* (two fingers on a panel would enlarge the page itself, its panels out of reach) */
  html.touch body { touch-action: pan-x pan-y; } html.touch aside, html.touch #detail, html.touch #lookbar { touch-action: pan-y; }
  html.touch button, html.touch label, html.touch a, html.touch li, html.touch summary { touch-action: manipulation; }
  /* The sheet at the bottom: everything in it scrolls together, under its head. */
  html.sheet aside, html.sheet #detail { position: fixed; top: auto; left: 0; right: 0; bottom: 0; width: 100%; max-height: none; padding: 0; display: block;
    border: 0; border-top: 1px solid var(--line); border-radius: 14px 14px 0 0; overflow-y: auto; overscroll-behavior: contain; box-shadow: 0 -4px 18px rgba(0,0,0,.35);
    transition: height .22s ease-out; z-index: 4; -webkit-overflow-scrolling: touch; }
  html.sheet aside, html.sheet #detail { background: #201b15; }
  html.sheet #detail { display: none; z-index: 5; padding: 0 16px 24px; }
  html.sheet.detail-open aside { visibility: hidden; }
  html.sheet aside:not([data-pos=full]) .edit-login { display: none; }
  html.sheet aside { scroll-padding: 110px 0 20px; }
  html.sheet aside h1 small { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  html.sheet aside.dragging, html.sheet #detail.dragging { transition: none; }
  html.sheet aside[data-pos=peek], html.sheet #detail[data-pos=peek] { overflow: hidden; }
  html.sheet .sh-grip { display: block; position: sticky; top: 0; height: 22px; z-index: 3; background: #201b15; touch-action: none; cursor: grab; }
  html.sheet #detail .sh-grip { margin: 0 -16px; }
  html.sheet .sh-grip::before { content: ""; position: absolute; left: 50%; top: 8px; width: 44px; height: 5px; margin-left: -22px; border-radius: 3px; background: var(--muted); opacity: .7; }
  html.sheet .sh-btn { position: absolute; right: 10px; top: 14px; min-width: 44px; height: 40px; padding: 0 14px; border-radius: 20px; background: #3a2e1c; color: var(--accent); border: 1px solid var(--accent); font: inherit; font-size: 13px; cursor: pointer; }
  html.sheet #detail .sh-btn { right: 60px; }
  html.sheet aside header { position: sticky; top: 22px; z-index: 2; background: #201b15; padding: 0 120px 10px 16px; touch-action: none; }
  html.sheet aside .scroll, html.sheet aside #body, html.side.small aside .scroll, html.side.small aside #body, html.side aside.foot-in #body { overflow: visible; flex: none; }
  html.sheet aside .credits, html.sheet aside footer, html.side.small aside .credits, html.side.small aside footer, html.side aside.foot-in footer { height: auto; max-height: none; resize: none; overflow: visible; padding-bottom: 24px; }
  /* At the side, with a tab to fold it away */
  html.side.small aside, html.side aside.foot-in { overflow-y: auto; display: block; overscroll-behavior: contain; }
  html.side .sh-tab { display: block; position: fixed; top: 50%; height: 72px; margin-top: -36px; width: 30px; padding: 0; z-index: 4; background: #2a231a; color: var(--accent); border: 1px solid var(--line); font-size: 13px; cursor: pointer; }
  html.side .sh-tab[data-at=left] { left: calc(12px + var(--aw, 300px)); border-radius: 0 10px 10px 0; border-left: 0; }
  html.side .sh-tab[data-at=right] { right: var(--aw, 400px); border-radius: 10px 0 0 10px; border-right: 0; }
  html.side.small { --aw: min(340px, 46vw); }
  html.side.small aside { width: var(--aw); }
  html.folded aside { display: none !important; }
  html.folded .sh-tab[data-at=left] { left: 0; } html.folded .sh-tab[data-at=right] { right: 0; }
  /* Fingers: larger targets; text fields at 16px, or Safari zooms the page into them */
  html.touch input[type=search], html.touch input[type=text], html.touch input:not([type]), html.touch input[type=number], html.touch textarea, html.touch select { font-size: 16px !important; }
  html.touch label.row, html.touch .ovrow { min-height: 38px; margin: 0; }
  html.touch input[type=checkbox] { width: 20px; height: 20px; flex: none; }
  html.touch input[type=range] { height: 32px; }
  html.touch .presets, html.touch .views, html.touch .cents { gap: 8px; }
  html.touch .presets button, html.touch .views button, html.touch .trip-mode button, html.touch .seg button, html.touch .cents button, html.touch .seasons button, html.touch .edit-btn,
  html.touch #detail button.look, html.touch #detail .tripset button, html.touch #lookbar button { min-height: 38px; padding-left: 12px; padding-right: 12px; font-size: 13.5px; }
  html.touch .sea-band button { padding-left: 4px; padding-right: 4px; }
  html.touch .preset-region { margin: 8px 0 -2px; }
  html.touch ul.blist li, html.touch #results li { min-height: 42px; }
  html.touch #results li { padding: 11px 6px; } html.touch #results { max-height: 46vh; }
  html.touch header a.back, html.touch .back2, html.touch .edit-login a { display: inline-block; padding: 8px 12px 8px 0; font-size: 13px; }
  html.touch .model-btn { padding: 11px 16px; }
  html.touch details summary { padding: 8px 0; }
  html.touch .ep-chip { padding: 5px 10px; border-radius: 14px; }
  html.sheet h1, html.side.small h1 { margin-top: 0; font-size: 18px; }
</style>`);
