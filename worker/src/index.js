// Edit service of the atlas (Cloudflare Worker). Experts sign in with GitHub; those on the allowlist
// (web/data/edits/editors.json on the main branch) may propose edits. An edit is one operation, appended to
// web/data/edits/<file>.json on the branch EDIT_BRANCH, with one pull request from it to main kept open for the
// owner to review; the pages replay the operations of those files over the built data (web/edit.js).
//
// Endpoints
//   GET  /login?return=<page url>   → GitHub sign-in (no scope: the public profile only), back to /callback
//   GET  /callback                  → the page, with #edit_session=<signed session> (7 days)
//   GET  /me                        → { login, name, editor }                       (Authorization: Bearer <session>)
//   GET  /pending?file=<file>       → the file as on EDIT_BRANCH, and the ids of its operations not yet on main
//   POST /propose { file, op }      → appended; { id, pr }                          (editors only)
//   POST /photo  (multipart: full, thumb, JPEG) → kept in R2; { id }                 (editors only)
//   GET  /photo/<id>.jpg, /photo/<id>_t.jpg → the photo, its thumbnail                 (anyone)
//   GET  /health                    → whether the token reads the repository: { github, message } (no secret shown)
//
// Photos taken on site (web/photo.js): the image goes to the R2 bucket bound as PHOTOS, under an id nobody can guess;
// what it shows and where (photo.add: position, heading, caption, licence; photo.set: a correction, or with
// { removed: true } its removal, which deletes its files as well) is an operation
// like any other, reviewed in the pull request. Until it is merged only signed-in editors are shown it.
//
// Settings (wrangler.toml [vars] and `wrangler secret put`):
//   REPO             owner/name of the repository
//   ALLOWED_ORIGINS  comma-separated origins of the pages (e.g. https://owner.github.io,http://localhost:8766)
//   EDIT_BRANCH      branch the edits gather on (default "edits")
//   GITHUB_CLIENT_ID, GITHUB_CLIENT_SECRET   the GitHub OAuth app (callback URL: <worker>/callback)
//   GITHUB_TOKEN     a fine-grained token on REPO only: Contents read/write, Pull requests read/write
//   SESSION_SECRET   a long random string, to sign sessions and the sign-in state

const FILE_RE = /^(places|texts|milestones|inscriptions|finds|site-[a-z0-9_]+)$/;
const KINDS = new Set(["place.set", "place.add", "building.set", "building.add", "inscr.link", "inscr.add", "find.link", "find.add",
  "text.add", "milestone.add", "photo.add", "photo.set"]);
const PHOTO_ID = /^[a-z0-9]{6,12}-[0-9a-f]{8}$/;
const LICENSES = new Set(["CC BY 4.0", "CC BY-SA 4.0", "CC0 1.0"]);
const MAX_PHOTO = 6 << 20, MAX_THUMB = 600 << 10;   // bytes (the pages send about 2000 px and 480 px JPEGs)
const MAX_OP = 20000;            // bytes of one operation
const DAY = 86400;

const enc = new TextEncoder();
const b64u = buf => btoa(String.fromCharCode(...new Uint8Array(buf))).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
const unb64u = s => Uint8Array.from(atob(s.replace(/-/g, "+").replace(/_/g, "/")), c => c.charCodeAt(0));
async function hmac(env, data) {
  const key = await crypto.subtle.importKey("raw", enc.encode(env.SESSION_SECRET), { name: "HMAC", hash: "SHA-256" }, false, ["sign"]);
  return b64u(await crypto.subtle.sign("HMAC", key, enc.encode(data)));
}
async function sign(env, obj) { const body = b64u(enc.encode(JSON.stringify(obj))); return `${body}.${await hmac(env, body)}`; }
async function verify(env, tok) {
  if (!tok || !tok.includes(".")) return null;
  const [body, mac] = tok.split(".");
  if (mac !== await hmac(env, body)) return null;
  const obj = JSON.parse(new TextDecoder().decode(unb64u(body)));
  return obj.exp > Date.now() / 1000 ? obj : null;
}

const origins = env => (env.ALLOWED_ORIGINS || "").split(",").map(s => s.trim()).filter(Boolean);
function cors(env, req, res) {
  const o = req.headers.get("Origin");
  const h = new Headers(res.headers);
  if (o && origins(env).includes(o)) { h.set("Access-Control-Allow-Origin", o); h.set("Vary", "Origin"); }
  h.set("Access-Control-Allow-Headers", "Authorization, Content-Type");
  h.set("Access-Control-Allow-Methods", "GET, POST, OPTIONS");
  return new Response(res.body, { status: res.status, headers: h });
}
const json = (obj, status = 200) => new Response(JSON.stringify(obj), { status, headers: { "Content-Type": "application/json; charset=utf-8" } });

// GitHub REST, as the repository's token
async function gh(env, path, init = {}) {
  const r = await fetch(`https://api.github.com${path}`, { ...init, headers: {
    // (the token trimmed: a secret pasted with its line's end)
    Authorization: `Bearer ${String(env.GITHUB_TOKEN || "").trim()}`, Accept: "application/vnd.github+json", "User-Agent": "atlas-edit-worker",
    "X-GitHub-Api-Version": "2022-11-28", ...(init.body ? { "Content-Type": "application/json" } : {}) } });
  return r;
}
// (GitHub's refusal, with its reason, e.g. "github 403: Resource not accessible by personal access token")
async function ghFail(r, what) {
  const t = await r.text().catch(() => ""); let m; try { m = JSON.parse(t).message; } catch { m = t.replace(/\s+/g, " ").slice(0, 160); }
  return new Error(`github ${r.status}${m ? `: ${m}` : ""}${what ? ` (${what})` : ""}`);
}
const branch = env => env.EDIT_BRANCH || "edits";
const filePath = f => `web/data/edits/${f}.json`;
const fromB64 = s => new TextDecoder().decode(Uint8Array.from(atob(s.replace(/\n/g, "")), c => c.charCodeAt(0)));
const toB64 = s => { const b = enc.encode(s); let out = ""; for (let i = 0; i < b.length; i += 0x8000) out += String.fromCharCode(...b.subarray(i, i + 0x8000)); return btoa(out); };

async function readFile(env, f, ref) {
  const r = await gh(env, `/repos/${env.REPO}/contents/${filePath(f)}?ref=${encodeURIComponent(ref)}`);
  if (r.status === 404) return { doc: { ops: [] }, sha: null };
  if (!r.ok) throw await ghFail(r, `read ${f}@${ref}`);
  const j = await r.json();
  return { doc: JSON.parse(fromB64(j.content)), sha: j.sha };
}
async function editors(env) {
  const { doc } = await readFile(env, "editors", "main");
  return new Set((doc.editors || []).map(s => String(s).toLowerCase()));
}
async function session(env, req) {
  const tok = (req.headers.get("Authorization") || "").replace(/^Bearer\s+/i, "");
  return verify(env, tok);
}
async function openPr(env) {
  const [owner] = env.REPO.split("/");
  const r = await gh(env, `/repos/${env.REPO}/pulls?state=open&head=${owner}:${branch(env)}&base=main`);
  const list = r.ok ? await r.json() : [];
  return list[0] || null;
}
// The branch the edits gather on: made from main when missing, or when no pull request from it is open (the last
// one was merged or closed: start again from main).
async function ensureBranch(env) {
  const m = await gh(env, `/repos/${env.REPO}/git/ref/heads/main`); if (!m.ok) throw await ghFail(m, "read main");
  const main = await m.json();
  const cur = await gh(env, `/repos/${env.REPO}/git/ref/heads/${branch(env)}`);
  let r = null;
  if (cur.status === 404) {
    r = await gh(env, `/repos/${env.REPO}/git/refs`, { method: "POST", body: JSON.stringify({ ref: `refs/heads/${branch(env)}`, sha: main.object.sha }) });
  } else if (!(await openPr(env))) {
    r = await gh(env, `/repos/${env.REPO}/git/refs/heads/${branch(env)}`, { method: "PATCH", body: JSON.stringify({ sha: main.object.sha, force: true }) });
  }
  if (r && !r.ok) throw await ghFail(r, `make the branch ${branch(env)}`);
}

function checkOp(op) {
  if (!op || typeof op !== "object" || !KINDS.has(op.kind)) return "unknown kind";
  if (JSON.stringify(op).length > MAX_OP) return "too large";
  if (!op.src || typeof op.src !== "string" || !op.src.trim()) return "a source (src) is required";
  if (op.kind.startsWith("place.") && !/^(\d+|x-[a-z0-9-]+)$/.test(String(op.place || ""))) return "place id";
  if (op.kind.startsWith("building.") && !/^[a-z0-9_-]+$/i.test(String(op.b || ""))) return "building id";
  if (op.kind.startsWith("photo.")) {
    if (!PHOTO_ID.test(String(op.photo || ""))) return "photo id";
    const set = op.set || {}, num = (v, a, b) => typeof v === "number" && isFinite(v) && v >= a && v <= b;
    if (set.at != null && !(Array.isArray(set.at) && set.at.length === 2 && num(set.at[0], -180, 180) && num(set.at[1], -90, 90))) return "position";
    if (op.kind === "photo.add" && set.at == null) return "a position (set.at) is required";
    if (set.heading != null && !num(set.heading, 0, 360)) return "heading";
    if (set.xyz != null && !(Array.isArray(set.xyz) && set.xyz.length === 3 && set.xyz.every(v => num(v, -1e5, 1e5)))) return "model point";
    if (op.kind === "photo.add" && !LICENSES.has(set.license)) return "licence";
    if (set.b != null && set.b !== "" && !/^[a-z0-9_-]+$/i.test(String(set.b))) return "building id";
    if (set.removed != null && set.removed !== true) return "removed";
    if (op.kind === "photo.add" && set.removed) return "removed";
  }
  return null;
}
const target = op => op.photo || op.place || op.b || op.key || op.wikidata || op.set?.cite || op.set?.place || "";

async function propose(env, user, body) {
  const f = String(body.file || "");
  if (!FILE_RE.test(f)) return json({ error: "file" }, 400);
  const bad = checkOp(body.op);
  if (bad) return json({ error: bad }, 400);
  await ensureBranch(env);
  if (body.op.kind === "photo.add" && !(await env.PHOTOS?.head(`photos/${body.op.photo}.jpg`))) return json({ error: "no such photo: upload it first" }, 400);
  const op = { ...body.op, id: `${Date.now().toString(36)}-${crypto.randomUUID().slice(0, 8)}`, by: user.login, at: new Date().toISOString() };
  for (let tries = 0; tries < 4; tries++) {
    const { doc, sha } = await readFile(env, f, branch(env));
    doc.ops = [...(doc.ops || []), op];
    const r = await gh(env, `/repos/${env.REPO}/contents/${filePath(f)}`, { method: "PUT", body: JSON.stringify({
      message: `edit(${f}): ${op.kind} ${target(op)} by ${user.login}`, branch: branch(env),
      content: toB64(JSON.stringify(doc, null, 1) + "\n"), ...(sha ? { sha } : {}) }) });
    if (r.ok) {
      let pr = await openPr(env);
      if (!pr) {
        const c = await gh(env, `/repos/${env.REPO}/pulls`, { method: "POST", body: JSON.stringify({ title: "専門家による編集", head: branch(env), base: "main",
          body: "ログインした専門家がアトラスの編集画面から提案した変更です（web/data/edits/）。各変更の内容と典拠はコメントにあります。マージして Pages に反映すると公開されます。" }) });
        pr = c.ok ? await c.json() : null;
      }
      if (pr) await gh(env, `/repos/${env.REPO}/issues/${pr.number}/comments`, { method: "POST", body: JSON.stringify({
        body: `**${op.kind}** \`${f}\` ${target(op)} — ${user.login}（${op.at}）\n\n典拠: ${op.src}${op.note ? `\n\n注記: ${op.note}` : ""}\n\n\`\`\`json\n${JSON.stringify(op, null, 1)}\n\`\`\`` }) });
      // A photo taken away (photo.set { removed: true }, by its photographer or another editor): its files go too,
      // so that it is gone at once, also for those who have its link (cannot be undone)
      if (op.kind === "photo.set" && op.set?.removed && env.PHOTOS) await env.PHOTOS.delete([`photos/${op.photo}.jpg`, `photos/${op.photo}_t.jpg`]);
      return json({ id: op.id, pr: pr?.html_url || null });
    }
    if (r.status !== 409 && r.status !== 422) return json({ error: (await ghFail(r, "write")).message }, 502);
  }
  return json({ error: "busy, try again" }, 503);
}

// A photo from the page: the full image and its thumbnail, JPEG both (the page has made them smaller and left out the
// camera's metadata: where it was taken is in the operation, as the photographer confirms it).
const isJpeg = b => b.length > 3 && b[0] === 0xff && b[1] === 0xd8 && b[2] === 0xff;
async function upload(env, user, req) {
  if (!env.PHOTOS) return json({ error: "photos are not set up (R2 bucket PHOTOS)" }, 501);
  const form = await req.formData().catch(() => null), full = form?.get("full"), thumb = form?.get("thumb");
  if (!full?.arrayBuffer || !thumb?.arrayBuffer) return json({ error: "full and thumb are required" }, 400);
  const F = new Uint8Array(await full.arrayBuffer()), T = new Uint8Array(await thumb.arrayBuffer());
  if (!isJpeg(F) || !isJpeg(T)) return json({ error: "JPEG only" }, 400);
  if (F.length > MAX_PHOTO || T.length > MAX_THUMB) return json({ error: "too large" }, 413);
  const id = `${Date.now().toString(36)}-${crypto.randomUUID().replace(/-/g, "").slice(0, 8)}`, meta = { by: user.login, at: new Date().toISOString() };
  await env.PHOTOS.put(`photos/${id}_t.jpg`, T, { httpMetadata: { contentType: "image/jpeg" }, customMetadata: meta });
  await env.PHOTOS.put(`photos/${id}.jpg`, F, { httpMetadata: { contentType: "image/jpeg" }, customMetadata: meta });
  return json({ id });
}
async function servePhoto(env, name) {
  const m = name.match(/^([a-z0-9]{6,12}-[0-9a-f]{8})(_t)?\.jpg$/);
  if (!m || !env.PHOTOS) return json({ error: "not found" }, 404);
  const o = await env.PHOTOS.get(`photos/${m[1]}${m[2] || ""}.jpg`);
  if (!o) return json({ error: "not found" }, 404);
  return new Response(o.body, { headers: { "Content-Type": "image/jpeg", "Cache-Control": "public, max-age=31536000, immutable", "X-Content-Type-Options": "nosniff" } });
}

export default {
  async fetch(req, env) {
    const url = new URL(req.url);
    if (req.method === "OPTIONS") return cors(env, req, new Response(null, { status: 204 }));
    try {
      if (url.pathname === "/login") {
        const ret = url.searchParams.get("return") || "";
        if (!origins(env).includes(new URL(ret).origin)) return new Response("return page not allowed", { status: 400 });
        const state = await sign(env, { ret, exp: Date.now() / 1000 + 600 });
        const gh = new URL("https://github.com/login/oauth/authorize");
        gh.searchParams.set("client_id", env.GITHUB_CLIENT_ID);
        gh.searchParams.set("redirect_uri", `${url.origin}/callback`);
        gh.searchParams.set("state", state);
        gh.searchParams.set("allow_signup", "false");
        return Response.redirect(gh.toString(), 302);
      }
      if (url.pathname === "/callback") {
        const st = await verify(env, url.searchParams.get("state"));
        if (!st) return new Response("sign-in expired: try again", { status: 400 });
        const t = await (await fetch("https://github.com/login/oauth/access_token", { method: "POST",
          headers: { Accept: "application/json", "Content-Type": "application/json", "User-Agent": "atlas-edit-worker" },
          body: JSON.stringify({ client_id: env.GITHUB_CLIENT_ID, client_secret: env.GITHUB_CLIENT_SECRET, code: url.searchParams.get("code") }) })).json();
        if (!t.access_token) return new Response("GitHub sign-in failed", { status: 400 });
        const u = await (await fetch("https://api.github.com/user", { headers: { Authorization: `Bearer ${t.access_token}`, "User-Agent": "atlas-edit-worker" } })).json();
        // the user's token is not kept: only the login, in a signed session
        const s = await sign(env, { login: u.login, name: u.name || u.login, exp: Math.floor(Date.now() / 1000) + 7 * DAY });
        return Response.redirect(`${st.ret}#edit_session=${s}`, 302);
      }
      if (url.pathname === "/health") {
        const r = await gh(env, `/repos/${env.REPO}/contents/${filePath("editors")}?ref=main`), t = await r.text();
        let m = ""; try { m = JSON.parse(t).message || ""; } catch { m = t.replace(/\s+/g, " ").slice(0, 160); }
        // (and whether the token may write: GitHub's own answer on it, as the repository's permissions)
        const p = r.ok ? (await (await gh(env, `/repos/${env.REPO}`)).json().catch(() => ({}))).permissions : null;
        // (the same without the token: whether GitHub refuses this service, or the token)
        return cors(env, req, json({ github: r.status, message: r.ok ? "ok" : m, write: p ? !!p.push : null }));
      }
      if (url.pathname.startsWith("/photo/") && req.method === "GET") return cors(env, req, await servePhoto(env, url.pathname.slice(7)));
      const user = await session(env, req);
      if (url.pathname === "/me") {
        if (!user) return cors(env, req, json({ error: "not signed in" }, 401));
        return cors(env, req, json({ login: user.login, name: user.name, editor: (await editors(env)).has(user.login.toLowerCase()) }));
      }
      if (url.pathname === "/pending") {
        if (!user) return cors(env, req, json({ error: "not signed in" }, 401));
        const f = url.searchParams.get("file") || "";
        if (!FILE_RE.test(f)) return cors(env, req, json({ error: "file" }, 400));
        const pr = await openPr(env);
        const onMain = (await readFile(env, f, "main")).doc.ops || [];
        const doc = pr ? (await readFile(env, f, branch(env))).doc : { ops: onMain };
        const known = new Set(onMain.map(o => o.id));
        return cors(env, req, json({ ops: doc.ops || [], pending: (doc.ops || []).filter(o => !known.has(o.id)).map(o => o.id), pr: pr?.html_url || null }));
      }
      if (url.pathname === "/propose" && req.method === "POST") {
        if (!user) return cors(env, req, json({ error: "not signed in" }, 401));
        if (!(await editors(env)).has(user.login.toLowerCase())) return cors(env, req, json({ error: "not an editor" }, 403));
        return cors(env, req, await propose(env, user, await req.json()));
      }
      if (url.pathname === "/photo" && req.method === "POST") {
        if (!user) return cors(env, req, json({ error: "not signed in" }, 401));
        if (!(await editors(env)).has(user.login.toLowerCase())) return cors(env, req, json({ error: "not an editor" }, 403));
        return cors(env, req, await upload(env, user, req));
      }
      return cors(env, req, json({ error: "not found" }, 404));
    } catch (e) {
      console.error(`${req.method} ${url.pathname}: ${e.message || e}`);   // (seen with wrangler tail)
      return cors(env, req, json({ error: String(e.message || e) }, 500));
    }
  },
};
