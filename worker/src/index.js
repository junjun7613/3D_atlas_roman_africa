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
  "text.add", "milestone.add"]);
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
    Authorization: `Bearer ${env.GITHUB_TOKEN}`, Accept: "application/vnd.github+json", "User-Agent": "atlas-edit-worker",
    "X-GitHub-Api-Version": "2022-11-28", ...(init.body ? { "Content-Type": "application/json" } : {}) } });
  return r;
}
const branch = env => env.EDIT_BRANCH || "edits";
const filePath = f => `web/data/edits/${f}.json`;
const fromB64 = s => new TextDecoder().decode(Uint8Array.from(atob(s.replace(/\n/g, "")), c => c.charCodeAt(0)));
const toB64 = s => { const b = enc.encode(s); let out = ""; for (let i = 0; i < b.length; i += 0x8000) out += String.fromCharCode(...b.subarray(i, i + 0x8000)); return btoa(out); };

async function readFile(env, f, ref) {
  const r = await gh(env, `/repos/${env.REPO}/contents/${filePath(f)}?ref=${encodeURIComponent(ref)}`);
  if (r.status === 404) return { doc: { ops: [] }, sha: null };
  if (!r.ok) throw new Error(`read ${f}@${ref}: ${r.status}`);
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
  const main = await (await gh(env, `/repos/${env.REPO}/git/ref/heads/main`)).json();
  const cur = await gh(env, `/repos/${env.REPO}/git/ref/heads/${branch(env)}`);
  if (cur.status === 404) {
    await gh(env, `/repos/${env.REPO}/git/refs`, { method: "POST", body: JSON.stringify({ ref: `refs/heads/${branch(env)}`, sha: main.object.sha }) });
  } else if (!(await openPr(env))) {
    await gh(env, `/repos/${env.REPO}/git/refs/heads/${branch(env)}`, { method: "PATCH", body: JSON.stringify({ sha: main.object.sha, force: true }) });
  }
}

function checkOp(op) {
  if (!op || typeof op !== "object" || !KINDS.has(op.kind)) return "unknown kind";
  if (JSON.stringify(op).length > MAX_OP) return "too large";
  if (!op.src || typeof op.src !== "string" || !op.src.trim()) return "a source (src) is required";
  if (op.kind.startsWith("place.") && !/^(\d+|x-[a-z0-9-]+)$/.test(String(op.place || ""))) return "place id";
  if (op.kind.startsWith("building.") && !/^[a-z0-9_-]+$/i.test(String(op.b || ""))) return "building id";
  return null;
}
const target = op => op.place || op.b || op.key || op.wikidata || op.set?.cite || op.set?.place || "";

async function propose(env, user, body) {
  const f = String(body.file || "");
  if (!FILE_RE.test(f)) return json({ error: "file" }, 400);
  const bad = checkOp(body.op);
  if (bad) return json({ error: bad }, 400);
  await ensureBranch(env);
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
      return json({ id: op.id, pr: pr?.html_url || null });
    }
    if (r.status !== 409 && r.status !== 422) return json({ error: `github ${r.status}` }, 502);
  }
  return json({ error: "busy, try again" }, 503);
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
      return cors(env, req, json({ error: "not found" }, 404));
    } catch (e) {
      return cors(env, req, json({ error: String(e.message || e) }, 500));
    }
  },
};
