// Photos taken on site, shared by the detail map (site.html) and the 3D models (model.html, monument.html), on top of
// the expert editing (edit.js): an editor takes a photo with the phone's camera; the page notes where (the photo's own
// GPS if it kept one, else the phone's position at that moment) and which way (the compass), makes it smaller (2000
// px; the camera's metadata is left behind), and lets the position and the heading be set right on the map or the
// model. The image goes to the edit service (worker/: POST /photo, kept in R2), what it shows and where as the
// operation photo.add in data/edits/site-<city>.json (photo.set corrects one), reviewed as every edit is.
// Without a connection the photo waits on the phone (IndexedDB) and is sent when one comes back.
//   PHOTO.button(attrs)          "＋ 現地の写真を加える": a real file input inside a label, so that the tap itself opens
//                                the camera or the photos (a script's click on an input is not allowed everywhere);
//                                the photo chosen comes as the event "photo-file" ({ detail: { file } }) on the label
//   PHOTO.sensors()              start the position (and the compass where no permission is asked), on that tap
//   PHOTO.compassNow()           from another tap: the compass (iOS asks for it) → the heading now
//   PHOTO.prepare(file)          → { full, thumb (Blobs), url, w, h, exif: { at, heading, taken } }
//   PHOTO.send(file, op, prep)   upload, then propose; offline → queued. → "sent" | "queued"
//   PHOTO.collect(ops, kept)     the photos the operations describe and those in the folders (PHOTO.kept), corrections applied
//   PHOTO.card(p), PHOTO.form(el, …)
const PHOTO = {
  pos: null, heading: null, _watch: null,
  LICENSES: ["CC BY 4.0", "CC BY-SA 4.0", "CC0 1.0"],
  // (from the folder where it has been taken over there — p.file — else from the edit service)
  url(p, thumb = false) { return p.file ? `data/${thumb ? p.file.replace(/\.jpg$/, "_t.jpg") : p.file}` : `${EDIT.api}/photo/${p.id}${thumb ? "_t" : ""}.jpg`; },
  // the photos in the folders of the site and its buildings (site-photos/, by way of site.json)
  kept(S) { return [...(S.site_photos || []), ...S.buildings.flatMap(b => b.site_photos || [])]; },

  button(attrs = "") {
    return `<label class="edit-btn photo-pick" ${attrs}>＋ 現地の写真を加える<input type="file" accept="image/*" class="photo-file"></label>`;
  },
  // --- the phone's position and compass. iOS asks before it gives the compass, and only from a tap of its own: not
  // on the tap that opens the camera (one prompt a tap), but from the form (compassNow).
  get askCompass() { return typeof DeviceOrientationEvent?.requestPermission === "function"; },
  sensors() {
    if (!this._watch && navigator.geolocation) this._watch = navigator.geolocation.watchPosition(
      p => { this.pos = { at: [p.coords.longitude, p.coords.latitude], acc: p.coords.accuracy, t: p.timestamp }; },
      () => {}, { enableHighAccuracy: true, maximumAge: 5000, timeout: 30000 });
    if (!this.askCompass) this._listen();
  },
  async compassNow() {
    if (this.askCompass) { try { if (await DeviceOrientationEvent.requestPermission() !== "granted") return null; } catch { return null; } }
    this._listen(); this.heading = null;
    for (let i = 0; i < 20 && this.heading == null; i++) await new Promise(r => setTimeout(r, 100));
    return this.heading;
  },
  _listen() {
    if (this._compass) return;
    this._compass = e => {
      if (e.webkitCompassHeading != null) { this.heading = e.webkitCompassHeading; return; }   // (iOS: already from north)
      if (!e.absolute || e.alpha == null) return;
      // the way the back camera looks: the device's −z, turned by alpha, beta, gamma, as east and north
      const r = Math.PI / 180, a = e.alpha * r, b = (e.beta || 0) * r, g = (e.gamma || 0) * r;
      const x = -Math.cos(a) * Math.sin(g) - Math.sin(a) * Math.sin(b) * Math.cos(g), y = -Math.sin(a) * Math.sin(g) + Math.cos(a) * Math.sin(b) * Math.cos(g);
      if (Math.hypot(x, y) > 0.2) this.heading = (Math.atan2(x, y) / r + 360) % 360;
    };
    addEventListener("ondeviceorientationabsolute" in window ? "deviceorientationabsolute" : "deviceorientation", this._compass);
  },

  // --- the photo: its own GPS, heading and time (EXIF), and the smaller copies sent
  exif(buf) {
    const d = new DataView(buf), out = {};
    if (d.getUint16(0) !== 0xffd8) return out;
    let o = 2;
    while (o + 4 < d.byteLength) {
      const m = d.getUint16(o), len = d.getUint16(o + 2);
      if (m === 0xffe1 && d.getUint32(o + 4) === 0x45786966) {          // "Exif"
        const t = o + 10, le = d.getUint16(t) === 0x4949, u16 = p => d.getUint16(t + p, le), u32 = p => d.getUint32(t + p, le);
        const ifd = p => { const n = u16(p), e = {}; for (let i = 0; i < n; i++) { const q = p + 2 + 12 * i; e[u16(q)] = { type: u16(q + 2), n: u32(q + 4), at: q + 8 }; } return e; };
        const off = x => x.n * ({ 2: 1, 5: 8 }[x.type] || 4) > 4 ? u32(x.at) : x.at;
        const rat = (x, k = 0) => { const p = off(x) + 8 * k; return u32(p) / (u32(p + 4) || 1); };
        const str = x => { let s = ""; for (let i = 0; i < x.n - 1; i++) s += String.fromCharCode(d.getUint8(t + off(x) + i)); return s; };
        const top = ifd(u32(4));
        if (top[0x8769]) { const ex = ifd(u32(top[0x8769].at)), dt = ex[0x9003] || top[0x0132]; if (dt) out.taken = str(dt).replace(/^(\d+):(\d+):(\d+) /, "$1-$2-$3T"); }
        if (top[0x8825]) {
          const g = ifd(u32(top[0x8825].at)), dms = x => rat(x, 0) + rat(x, 1) / 60 + rat(x, 2) / 3600;
          if (g[2] && g[4]) {
            const la = dms(g[2]) * (g[1] && str(g[1]) === "S" ? -1 : 1), lo = dms(g[4]) * (g[3] && str(g[3]) === "W" ? -1 : 1);
            if (la || lo) out.at = [lo, la];
          }
          if (g[17]) out.heading = rat(g[17]) % 360;
        }
        break;
      }
      if (m === 0xffda) break;
      o += 2 + len;
    }
    return out;
  },
  async prepare(file) {
    let exif = {}; try { exif = this.exif(await file.slice(0, 256 << 10).arrayBuffer()); } catch { /* none */ }
    const img = new Image(), src = URL.createObjectURL(file); img.src = src;
    try { await img.decode(); } catch { URL.revokeObjectURL(src); throw new Error("この形式の画像は読めません（JPEG で撮ってください）"); }
    const shrink = (L, q) => new Promise((res, rej) => {  // (drawn again: the image's turn applied, its metadata gone)
      const k = Math.min(1, L / Math.max(img.naturalWidth, img.naturalHeight)), c = document.createElement("canvas");
      c.width = Math.round(img.naturalWidth * k); c.height = Math.round(img.naturalHeight * k); c.getContext("2d").drawImage(img, 0, 0, c.width, c.height);
      c.toBlob(b => b?.size ? res(b) : rej(new Error(`写真を縮められませんでした（${img.naturalWidth}×${img.naturalHeight}）`)), "image/jpeg", q);
    });
    if (!img.naturalWidth) { URL.revokeObjectURL(src); throw new Error("写真を読めませんでした"); }
    const [full, thumb] = [await shrink(2000, 0.85), await shrink(480, 0.8)]; URL.revokeObjectURL(src);
    // just taken (within 10 minutes): the phone's position and compass now are those of the photo; one chosen from
    // before keeps only what it recorded itself
    const when = exif.taken ? Date.parse(exif.taken) : file.lastModified, fresh = !!when && Math.abs(Date.now() - when) < 600000;
    return { full, thumb, url: URL.createObjectURL(thumb), w: img.naturalWidth, h: img.naturalHeight, exif, fresh };
  },

  // --- sending, and the photos that wait for a connection
  async _db() {
    return this.__db ??= new Promise((res, rej) => { const q = indexedDB.open("atlas-photos", 1); q.onupgradeneeded = () => q.result.createObjectStore("wait", { keyPath: "k", autoIncrement: true }); q.onsuccess = () => res(q.result); q.onerror = () => rej(q.error); });
  },
  async _store(mode, f) { const db = await this._db(); return new Promise((res, rej) => { const t = db.transaction("wait", mode), r = f(t.objectStore("wait")); t.oncomplete = () => res(r?.result); t.onerror = () => rej(t.error); }); },
  async waiting() { try { return await this._store("readonly", s => s.getAll()); } catch { return []; } },
  async _now(file, op, prep) {
    if (!prep.photoId) {             // (once: sent again, only the record goes)
      if (!(prep.full?.size && prep.thumb?.size)) throw new Error("写真のデータがありません");
      const fd = new FormData(); fd.append("full", prep.full, "full.jpg"); fd.append("thumb", prep.thumb, "thumb.jpg");
      let r;
      try { r = await fetch(`${EDIT.api}/photo`, { method: "POST", headers: { Authorization: `Bearer ${EDIT.session}` }, body: fd }); }
      catch (e) { throw Object.assign(new Error(`通信できませんでした（${e.message || e}）`), { network: true }); }
      const j = await r.json().catch(() => ({}));
      if (!r.ok) throw Object.assign(new Error(`写真を受け取ってもらえませんでした（${j.error || `HTTP ${r.status}`}、${Math.round(prep.full.size / 1024)}KB）`), { refused: true });
      prep.photoId = j.id;
    }
    try { return await EDIT.propose(file, { ...op, kind: "photo.add", photo: prep.photoId }); }
    catch (e) { throw Object.assign(new Error(`写真は届いたが、記録を送れませんでした（${e.message || e}）`), { refused: !(e instanceof TypeError), network: e instanceof TypeError }); }
  },
  async send(file, op, prep) {
    const keep = () => this._store("readwrite", s => s.add({ file, op, full: prep.full, thumb: prep.thumb, photoId: prep.photoId || null, made: Date.now() })).then(() => "queued");
    if (!navigator.onLine) return keep();
    try { await this._now(file, op, prep); return "sent"; }
    catch (e) {
      // the network failing, or the photo there but not its record: kept, to be sent again; else the reason shown
      if (!e.network && !prep.photoId) throw e;
      this.lastError = e.message; await keep();
      if (!e.network) throw new Error(`${e.message}。写真はこの端末の送信待ちに残したので、直ったら「今すぐ送る」で送り直せます`);
      return "queued";
    }
  },
  // Send what waits (on load and when the connection comes back). → how many went
  // A failure is kept as lastError for the page to show; a photo refused stays too, to be sent again or let go.
  async flush() {
    if (!EDIT.editor || !navigator.onLine) return 0;
    let n = 0; this.lastError = null;
    for (const w of await this.waiting()) {
      try { await this._now(w.file, w.op, w); await this._store("readwrite", s => s.delete(w.k)); n++; }
      catch (e) { this.lastError = e.message; if (w.photoId) await this._store("readwrite", s => s.put(w)); console.warn("photo not sent", e); break; }
    }
    return n;
  },
  async drop() { await this._store("readwrite", s => s.clear()); },
  // The line under the button: how many wait, why the last try failed, and buttons to send them now or let them go
  async waitHtml() {
    const n = (await this.waiting()).length; if (!n) return "";
    return `<div class="photo-wait">送信待ち ${n}枚${this.lastError ? `<br>送れなかった理由：${esc(this.lastError)}` : "（電波が戻ったら送る）"}<br><button type="button" class="edit-btn" data-photo-flush>今すぐ送る</button><button type="button" class="edit-btn" data-photo-drop>送信待ちを消す</button></div>`;
  },

  // --- taking a photo away (any editor; its files deleted by the service at once)
  async remove(file, p) {
    if (!confirm(`この写真を消します。${p.file ? "サイトのデータに入った写しは、承認のあとの更新で消えます（変更の履歴には残ります）" : "写真のファイルもすぐに消え、元に戻せません"}。よいですか？\n\n${p.caption || ""}`)) return false;
    const why = prompt("消す理由（任意。記録に残ります）", "") ?? null; if (why === null) return false;
    await EDIT.propose(file, { kind: "photo.set", photo: p.id, set: { removed: true }, src: `写真の削除（${EDIT.me?.login || ""}）`, ...(why.trim() ? { note: why.trim() } : {}) });
    return true;
  },
  // --- whether the camera marks are shown (map and models alike; kept in this browser)
  get marks() { try { return localStorage.getItem("atlas-photo-marks") !== "0"; } catch { return true; } },
  set marks(on) { try { localStorage.setItem("atlas-photo-marks", on ? "1" : "0"); } catch {} },
  marksToggle(n) { return `<label class="row photo-marks"><input type="checkbox" data-photo-marks ${this.marks ? "checked" : ""}> カメラの印を表示${n != null ? `（${n}枚）` : ""}</label>`; },

  // --- the photos the operations describe
  collect(ops, kept = []) {
    const by = new Map(kept.map(p => [p.id, { ...p, edits: [] }]));
    for (const op of ops || []) {
      if (op.kind === "photo.add") by.set(op.photo, { ...by.get(op.photo), id: op.photo, by: op.by, on: op.at, src: op.src, ...op.set, edits: [op] });
      else if (op.kind === "photo.set" && by.has(op.photo)) { const p = by.get(op.photo); Object.assign(p, op.set); p.edits.push(op); }
    }
    return [...by.values()].filter(p => !p.removed && p.at);
  },
  dir(h) { return h == null ? "" : `${["北", "北東", "東", "南東", "南", "南西", "西", "北西"][Math.round(h / 45) % 8]}（${Math.round(h)}°）`; },
  card(p, { actions = "" } = {}) {
    const lic = { "CC BY 4.0": "https://creativecommons.org/licenses/by/4.0/deed.ja", "CC BY-SA 4.0": "https://creativecommons.org/licenses/by-sa/4.0/deed.ja", "CC0 1.0": "https://creativecommons.org/publicdomain/zero/1.0/deed.ja" }[p.license];
    return `<figure class="photo-card"><a href="${this.url(p)}" target="_blank" rel="noopener"><img src="${this.url(p, true)}" alt="${esc(p.caption || "現地の写真")}" loading="lazy" onerror="this.replaceWith('（写真のファイルは消されています）')"></a>
      <figcaption>${p.caption ? `<b>${esc(p.caption)}</b><br>` : ""}撮影：${esc(p.credit || p.by)}${p.taken ? `（${esc(p.taken.slice(0, 10))}）` : ""} · ${lic ? `<a href="${lic}" target="_blank" rel="noopener">${esc(p.license)}</a>` : esc(p.license || "")}<br>
      <span class="photo-meta">位置：${p.at.map(n => (+n).toFixed(6)).reverse().join(", ")}${p.place === "gps" && p.acc ? `（GPS、誤差 約${Math.round(p.acc)}m）` : p.place === "exif" ? "（写真の位置情報）" : "（地図かモデルで指定）"}${p.heading != null ? ` · 向き：${this.dir(p.heading)}` : ""}</span>
      ${EDIT.credit(p.edits)}${actions}</figcaption></figure>`;
  },
  // The form for a new photo (or to correct one: prep null, p the photo). where: { label, pick(cb → [lon, lat] or
  // { at, xyz }), pickDir?(at, cb → heading) }. buildings: [[id, name]]. onSubmit({ set, src, note }) → a promise.
  form(el, { prep = null, p = {}, where, buildings = [], onSubmit, onCancel }) {
    const now = new Date().toISOString().slice(0, 10);
    let at = p.at || null, xyz = p.xyz || null, place = p.place || null, acc = p.acc ?? null;
    if (prep) {
      if (prep.exif.at) { at = prep.exif.at; place = "exif"; }
      else if (prep.fresh && this.pos && Date.now() - this.pos.t < 120000) { at = this.pos.at; acc = this.pos.acc; place = "gps"; }
    }
    const heading0 = p.heading ?? (prep ? prep.exif.heading ?? (prep.fresh ? this.heading : null) : null);
    el.innerHTML = `<form class="edit-form photo-form"><h3>${prep ? "現地の写真を加える" : "写真の位置・説明を直す"}</h3>
      ${prep ? `<img class="photo-prev" src="${prep.url}" alt="">` : `<img class="photo-prev" src="${this.url(p, true)}" alt="">`}
      <label><span>説明（何を、どこから写したか）</span><textarea name="caption" rows="2">${esc(p.caption || "")}</textarea></label>
      ${buildings.length ? `<label><span>建物</span><select name="b"><option value="">（建物なし）</option>${buildings.map(([v, l]) => `<option value="${esc(v)}"${(p.b || "") === v ? " selected" : ""}>${esc(l)}</option>`).join("")}</select></label>` : ""}
      <label><span>撮った位置 *</span><span class="edit-point"><input name="at" readonly placeholder="位置を指定してください"><button type="button" data-where>${esc(where.label)}</button></span><small data-place></small></label>
      <label><span>向き（北から時計回りの度。分からなければ空欄）</span><span class="edit-point"><input name="heading" type="number" min="0" max="360" step="1" value="${heading0 == null ? "" : Math.round(heading0)}">${where.pickDir ? `<button type="button" data-dir>写した先を指定</button>` : ""}</span>${prep?.fresh ? `<button type="button" class="edit-btn" data-compass>スマホの今の向きを入れる</button>` : ""}<small>スマホの方位計は20°ほど狂うことがある</small></label>
      ${prep ? `<label><span>撮影者の表示名</span><input name="credit" value="${esc(EDIT.me?.name || EDIT.me?.login || "")}"></label>
      <label><span>ライセンス</span><select name="license">${this.LICENSES.map(l => `<option${l === "CC BY 4.0" ? " selected" : ""}>${l}</option>`).join("")}</select><small>人の顔や車のナンバーが写っていないか確かめてください</small></label>` : ""}
      <label><span>典拠 *</span><input name="src" value="${esc(p.src || `現地での撮影（${now}）`)}"></label>
      <label><span>注記（任意）</span><textarea name="note" rows="2"></textarea></label>
      <div class="edit-actions"><button type="submit">${prep ? "写真を送る" : "直しを送る"}</button><button type="button" data-cancel>取り消し</button></div>
      <p class="edit-msg"></p><p class="edit-small">送った写真は管理者の確認のあとで公開されます。それまではログインした専門家にだけ「審査中」として見えます。電波がないときは、この端末に溜めておき、つながったときに送ります。</p></form>`;
    const fm = el.querySelector("form"), msg = el.querySelector(".edit-msg");
    const show = () => {
      fm.elements.at.value = at ? `${at[1].toFixed(6)}, ${at[0].toFixed(6)}` : "";
      fm.querySelector("[data-place]").textContent = !at ? (prep ? (prep.fresh ? "スマホの位置が取れていません。地図かモデルの上で指定してください" : "前に撮った写真で、位置の記録がありません。地図かモデルの上で指定してください") : "")
        : place === "gps" ? `スマホの GPS（誤差 約${Math.round(acc)}m）。違っていれば指定し直す` : place === "exif" ? "写真に記録された位置。違っていれば指定し直す" : "指定した位置";
    };
    show();
    fm.querySelector("[data-where]").onclick = () => { msg.textContent = `${where.label}：写した場所をクリック（タップ）してください`; where.pick(r => { if (Array.isArray(r)) { at = r; xyz = null; } else { at = r.at; xyz = r.xyz || null; } place = "pick"; acc = null; show(); msg.textContent = ""; }); };
    fm.querySelector("[data-dir]")?.addEventListener("click", () => { if (!at) { msg.textContent = "先に位置を指定してください"; return; } msg.textContent = "写した先（見ていた方）をクリック（タップ）してください"; where.pickDir(at, h => { fm.elements.heading.value = Math.round(h); msg.textContent = ""; }); });
    fm.querySelector("[data-compass]")?.addEventListener("click", async () => {
      msg.textContent = "写した方へスマホを向けてください…"; const h = await this.compassNow();
      if (h == null) msg.textContent = "方位計が使えません（許可されていないか、端末にない）。分かれば数字で入れてください";
      else { fm.elements.heading.value = Math.round(h); msg.textContent = ""; }
    });
    fm.querySelector("[data-cancel]").onclick = onCancel;
    fm.onsubmit = async e => {
      e.preventDefault();
      if (!at) { msg.textContent = "撮った位置を指定してください"; return; }
      const v = k => fm.elements[k]?.value.trim() ?? "", h = v("heading");
      if (!v("src")) { msg.textContent = "典拠を入れてください"; return; }
      if (h !== "" && !(+h >= 0 && +h <= 360)) { msg.textContent = "向きは0〜360の度で"; return; }
      const set = { at: at.map(n => +(+n).toFixed(7)), place, ...(acc != null && place === "gps" ? { acc: Math.round(acc) } : {}), ...(xyz ? { xyz: xyz.map(n => +n.toFixed(2)), model: where.model } : {}),
        ...(h !== "" ? { heading: +h % 360 } : {}), caption: v("caption"), ...(buildings.length ? { b: v("b") } : {}),
        ...(prep ? { license: v("license"), credit: v("credit") || EDIT.me?.login, taken: prep.exif.taken || new Date().toISOString().slice(0, 19) } : {}) };
      fm.querySelector("[type=submit]").disabled = true; msg.textContent = "送っています…";
      try { msg.textContent = (await onSubmit({ set, src: v("src"), ...(v("note") ? { note: v("note") } : {}) })) === "queued" ? `送れなかったので、この端末に溜めました。つながったら送ります。（${this.lastError || "電波がありません"}）` : "送りました。"; }
      catch (err) { msg.textContent = `送れませんでした：${err.message}`; fm.querySelector("[type=submit]").disabled = false; }
    };
  },
};
// (the tap on the button: the position starts; the photo chosen: to the page, as an event on the button)
document.addEventListener("click", e => { if (e.target.closest?.(".photo-pick")) PHOTO.sensors(); }, true);
document.addEventListener("change", e => {
  const i = e.target; if (!i.classList?.contains("photo-file") || !i.files?.[0]) return;
  const file = i.files[0]; i.value = ""; i.closest(".photo-pick").dispatchEvent(new CustomEvent("photo-file", { bubbles: true, detail: { file } }));
});
addEventListener("online", () => PHOTO.flush().then(() => dispatchEvent(new Event("photos-sent"))));
// "今すぐ送る", "送信待ちを消す" (wherever the line is shown)
document.addEventListener("click", async e => {
  const b = e.target.closest?.("[data-photo-flush], [data-photo-drop]"); if (!b) return;
  if (b.hasAttribute("data-photo-drop")) { if (!confirm("この端末で送信待ちの写真を消します。よいですか？")) return; await PHOTO.drop(); }
  else { b.disabled = true; b.textContent = "送っています…"; await PHOTO.flush(); }
  dispatchEvent(new Event("photos-sent"));
});
document.head.insertAdjacentHTML("beforeend", `<style>
  .photo-card { margin: 8px 0; } .photo-card img { width: 100%; border-radius: 4px; display: block; background: #0003; }
  .photo-card figcaption { font-size: 12px; margin-top: 4px; } .photo-card figcaption a { color: var(--accent); }
  .photo-meta { color: var(--muted); font-size: 11px; }
  .photo-prev { width: 100%; max-height: 220px; object-fit: contain; border-radius: 4px; background: #0003; margin-bottom: 8px; }
  .photo-thumbs { display: grid; grid-template-columns: repeat(auto-fill, minmax(84px, 1fr)); gap: 4px; margin: 6px 0; }
  .photo-thumbs button { padding: 0; border: 2px solid transparent; background: none; cursor: pointer; border-radius: 4px; overflow: hidden; aspect-ratio: 4 / 3; }
  .photo-thumbs button.on { border-color: var(--accent); } .photo-thumbs img { width: 100%; height: 100%; object-fit: cover; display: block; }
  .photo-wait { font-size: 11px; color: var(--accent); }
  .photo-pick { position: relative; display: inline-block; overflow: hidden; }
  .photo-pick input { position: absolute; inset: 0; opacity: 0; width: 100%; height: 100%; cursor: pointer; font-size: 0; }
</style>`);
