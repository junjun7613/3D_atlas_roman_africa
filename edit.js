// Expert editing, shared by the atlas (index.html) and the city detail maps (site.html).
// Edits are operations kept in data/edits/<file>.json ("places", "site-<key>"), replayed over the built data when a
// page loads; they are proposed through the edit service (worker/, its URL in data/edits/config.json), which signs
// experts in with GitHub, lets only those on data/edits/editors.json propose, and gathers the operations on one
// branch with a pull request for the owner. Signed-in editors see the pending operations too, marked 審査中.
// Without a service URL the login link is not shown and the pages only read the published operations.
const EDIT = {
  api: "", session: null, me: null, pending: new Set(), pr: null,
  async init() {
    const cfg = await fetch("data/edits/config.json", { cache: "no-store" }).then(r => r.json()).catch(() => ({}));
    this.api = (cfg.api || "").replace(/\/$/, "");
    this.session = localStorage.getItem("edit_session");
    if (this.api && this.session) {
      const r = await fetch(`${this.api}/me`, { headers: { Authorization: `Bearer ${this.session}` } }).catch(() => null);
      if (r?.ok) this.me = await r.json(); else if (r?.status === 401) this.logout(false);
    }
    return this;
  },
  get editor() { return !!this.me?.editor; },
  login() { location.href = `${this.api}/login?return=${encodeURIComponent(location.href.split("#")[0])}`; },
  logout(reload = true) { localStorage.removeItem("edit_session"); this.session = null; this.me = null; if (reload) location.reload(); },
  // The small sign-in line: nothing without a service; "専門家ログイン"; or the login, its rights and sign-out.
  widget(el) {
    if (!el || !this.api) return;
    if (!this.me) { el.innerHTML = `<a href="#" data-edit-login>専門家ログイン（編集）</a>`; }
    else el.innerHTML = `${esc(this.me.login)} としてログイン中 · ${this.editor ? "編集できます" : "編集の権限がありません（管理者に依頼してください）"}`
      + `${this.pr ? ` · <a href="${esc(this.pr)}" target="_blank" rel="noopener">審査中の変更 ↗</a>` : ""} · <a href="#" data-edit-logout>ログアウト</a>`;
    el.onclick = e => {
      if (e.target.closest("[data-edit-login]")) { e.preventDefault(); this.login(); }
      if (e.target.closest("[data-edit-logout]")) { e.preventDefault(); this.logout(); }
    };
  },
  // The operations of a file: the published ones; for editors, those of the open pull request as well.
  async ops(file) {
    if (this.editor) {
      const r = await fetch(`${this.api}/pending?file=${file}`, { headers: { Authorization: `Bearer ${this.session}` } }).catch(() => null);
      if (r?.ok) { const j = await r.json(); j.pending.forEach(id => this.pending.add(id)); this.pr = j.pr; return j.ops; }
    }
    return (await fetch(`data/edits/${file}.json`, { cache: "no-store" }).then(r => r.ok ? r.json() : { ops: [] }).catch(() => ({ ops: [] }))).ops || [];
  },
  async propose(file, op) {
    const r = await fetch(`${this.api}/propose`, { method: "POST", headers: { Authorization: `Bearer ${this.session}`, "Content-Type": "application/json" },
      body: JSON.stringify({ file, op }) });
    const j = await r.json().catch(() => ({}));
    if (!r.ok) throw new Error(j.error || `HTTP ${r.status}`);
    return j;
  },
  // "Edited by" lines for a thing's operations.
  credit(ops) {
    if (!ops?.length) return "";
    return `<div class="edit-credit">${ops.map(o => `専門家による${o.kind.endsWith(".add") ? "追加" : o.kind.endsWith(".link") ? "結び付け" : "修正"}：${esc(o.by)}（${esc(o.at.slice(0, 10))}）${this.pending.has(o.id) ? " <span class=\"edit-pending\">審査中</span>" : ""} · 典拠：${esc(o.src)}${o.note ? ` · ${esc(o.note)}` : ""}`).join("<br>")}</div>`;
  },
  // A form: fields [{ k, label, type: text|textarea|number|select|list|point, options: [[value, label]], req, hint }],
  // values; onSubmit(values) → a promise. A point field asks for a click on the map (pickPoint). The source (典拠)
  // and the note on the edit are always asked. sendAll (additions): every filled field is sent, prefilled or not.
  form(el, { title, fields, values = {}, onSubmit, onCancel, pickPoint, sendAll = false }) {
    const all = [...fields, { k: "src", label: "典拠（文献・調査など）", type: "text", req: true, hint: "例：Poinssot 1958, p. 12; 2019年の現地調査" },
      { k: "note", label: "注記（変更の理由など、任意）", type: "textarea" }];
    const val = f => values[f.k] ?? (f.type === "list" ? [] : "");
    el.innerHTML = `<form class="edit-form"><h3>${esc(title)}</h3>${all.map(f => `<label><span>${esc(f.label)}${f.req ? " *" : ""}</span>${
      f.type === "textarea" ? `<textarea name="${f.k}" rows="4">${esc(val(f))}</textarea>`
      : f.type === "select" ? `<select name="${f.k}">${f.options.map(([v, l]) => `<option value="${esc(v)}"${String(val(f)) === String(v) ? " selected" : ""}>${esc(l)}</option>`).join("")}</select>`
      : f.type === "list" ? `<textarea name="${f.k}" rows="2" placeholder="1行に1つ">${esc(val(f).join("\n"))}</textarea>`
      : f.type === "point" ? `<span class="edit-point"><input name="${f.k}" value="${val(f) ? val(f).map(n => (+n).toFixed(6)).join(", ") : ""}" placeholder="経度, 緯度"><button type="button" data-pick="${f.k}">地図で指定</button></span>`
      : `<input name="${f.k}" type="${f.type === "number" ? "number" : "text"}" value="${esc(val(f))}"${f.type === "number" ? ' step="1"' : ""}>`
    }${f.hint ? `<small>${esc(f.hint)}</small>` : ""}</label>`).join("")}
      <div class="edit-actions"><button type="submit">提案を送る</button><button type="button" data-cancel>取り消し</button></div>
      <p class="edit-msg"></p>
      <p class="edit-small">送った変更は管理者の確認（GitHub のプルリクエスト）のあとで公開されます。それまではログインした専門家にだけ「審査中」として見えます。</p></form>`;
    const fm = el.querySelector("form"), msg = el.querySelector(".edit-msg");
    fm.querySelectorAll("[data-pick]").forEach(b => b.onclick = () => {
      msg.textContent = "地図をクリックして位置を指定してください";
      pickPoint(ll => { fm.elements[b.dataset.pick].value = `${ll[0].toFixed(6)}, ${ll[1].toFixed(6)}`; msg.textContent = ""; });
    });
    fm.querySelector("[data-cancel]").onclick = onCancel;
    fm.onsubmit = async e => {
      e.preventDefault();
      const out = {};
      for (const f of all) {
        const raw = fm.elements[f.k].value.trim();
        if (f.req && !raw) { msg.textContent = `「${f.label}」を入れてください`; return; }
        if (!raw) continue;
        if (f.type === "number") { if (!/^-?\d+$/.test(raw)) { msg.textContent = `「${f.label}」は整数（紀元前は負）で`; return; } out[f.k] = +raw; }
        else if (f.type === "list") out[f.k] = raw.split("\n").map(s => s.trim()).filter(Boolean);
        else if (f.type === "point") {
          const n = raw.split(/[,\s]+/).map(Number);
          if (n.length !== 2 || n.some(isNaN) || Math.abs(n[0]) > 180 || Math.abs(n[1]) > 90) { msg.textContent = "位置は「経度, 緯度」で"; return; }
          out[f.k] = n;
        } else out[f.k] = raw;
      }
      // fields left as they were are not sent (an edit says only what it changes); src and note always
      const changed = sendAll ? out : Object.fromEntries(Object.entries(out).filter(([k, v]) => k === "src" || k === "note" || JSON.stringify(v) !== JSON.stringify(values[k])));
      if (!sendAll && Object.keys(changed).every(k => k === "src" || k === "note")) { msg.textContent = "変更がありません"; return; }
      fm.querySelector("[type=submit]").disabled = true; msg.textContent = "送っています…";
      try { await onSubmit(changed); msg.textContent = "送りました。"; }
      catch (err) { msg.textContent = `送れませんでした：${err.message}`; fm.querySelector("[type=submit]").disabled = false; }
    };
  },
};
// The session the sign-in brings back in the hash (#edit_session=…): taken at once, before a page's map rewrites the
// hash with its view.
{
  const m = location.hash.match(/edit_session=([^&]+)/);
  if (m) {
    localStorage.setItem("edit_session", m[1]);
    history.replaceState(null, "", location.href.replace(/#?&?edit_session=[^&]+/, "").replace(/#$/, ""));
  }
}
const EDIT_CSS = `
  .edit-login { font-size: 11px; color: var(--muted); margin-top: 4px; }
  .edit-login a { color: var(--accent); }
  .edit-btn { background: none; border: 1px solid var(--accent); color: var(--accent); border-radius: 4px; padding: 2px 8px; font-size: 12px; cursor: pointer; margin: 6px 6px 0 0; }
  .edit-credit { font-size: 11px; color: var(--muted); border-left: 2px solid var(--accent); padding-left: 6px; margin: 6px 0; }
  .edit-pending { color: #1b1712; background: #e8c069; border-radius: 3px; padding: 0 4px; font-size: 10px; }
  .edit-form h3 { margin: 4px 0 8px; }
  .edit-form label { display: block; margin: 0 0 8px; font-size: 12px; }
  .edit-form label > span { display: block; color: var(--muted); margin-bottom: 2px; }
  .edit-form input, .edit-form textarea, .edit-form select { width: 100%; box-sizing: border-box; font: inherit; font-size: 13px; padding: 4px 6px; border-radius: 4px; border: 1px solid #6b5a45; background: #fffaf0; color: #1b1712; }
  .edit-form small, .edit-small { display: block; color: var(--muted); font-size: 11px; margin-top: 2px; }
  .edit-point { display: flex; gap: 4px; } .edit-point button { white-space: nowrap; }
  .edit-actions { display: flex; gap: 8px; margin-top: 10px; }
  .edit-actions button { font: inherit; font-size: 13px; padding: 4px 12px; border-radius: 4px; border: 1px solid var(--accent); background: var(--accent); color: #1b1712; cursor: pointer; }
  .edit-actions button[data-cancel] { background: none; color: var(--accent); }
  .edit-msg { font-size: 12px; color: var(--accent); min-height: 1em; }`;
document.head.insertAdjacentHTML("beforeend", `<style>${EDIT_CSS}</style>`);
