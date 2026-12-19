// Local test of the edit service: runs src/index.js on :8767 with a fake GitHub (files per branch, refs, pull requests,
// comments, OAuth). Set web/data/edits/config.json to {"api": "http://localhost:8767"}, serve web/ on :8766, sign in.
// /_user/<login> sets who signs in next; /_deny and /_allow, a token that may not write and one that may; /_state shows the pull request and its comments; /_merge "merges" it.
// Run: node worker/test/harness.mjs
import http from "node:http";
import fs from "node:fs";
const ROOT = new URL("../..", import.meta.url).pathname.replace(/\/$/, "");
const worker = (await import(ROOT + "/worker/src/index.js")).default;
// (R2, in memory)
const blobs = new Map();
const PHOTOS = { async put(k, v, o) { blobs.set(k, { body: new Uint8Array(v), ...o }); }, async head(k) { return blobs.has(k) ? { key: k } : null; },
  async delete(k) { for (const x of [].concat(k)) blobs.delete(x); },
  async get(k) { const b = blobs.get(k); return b ? { body: b.body, httpMetadata: b.httpMetadata } : null; } };
const env = { PHOTOS, REPO: "o/r", ALLOWED_ORIGINS: "http://localhost:8766", EDIT_BRANCH: "edits", GITHUB_CLIENT_ID: "cid", GITHUB_CLIENT_SECRET: "cs", GITHUB_TOKEN: "t", SESSION_SECRET: "s3cret-for-test" };
const files = { main: { "web/data/edits/editors.json": fs.readFileSync(ROOT + "/web/data/edits/editors.json", "utf8") } };
for (const f of fs.readdirSync(ROOT + "/web/data/edits")) files.main["web/data/edits/" + f] = fs.readFileSync(ROOT + "/web/data/edits/" + f, "utf8");
const refs = { main: "c0" }, pulls = [], comments = [], log = [];
let nextUser = "junjun7613", sha = 0, deny = false;   // deny: the token may not write (/_deny, /_allow)
const J = (o, s = 200) => new Response(JSON.stringify(o), { status: s, headers: { "Content-Type": "application/json" } });
const realFetch = globalThis.fetch;
globalThis.fetch = async (u, init = {}) => {
  u = new URL(String(u)); const m = init.method || "GET"; const body = init.body ? JSON.parse(init.body) : null;
  log.push(`${m} ${u.pathname}${u.search}`);
  if (u.host === "github.com" && u.pathname === "/login/oauth/access_token") return J({ access_token: "user-token" });
  if (u.pathname === "/user") return J({ login: nextUser, name: nextUser });
  let r;
  // (as GitHub: no User-Agent, refused)
  if (u.host === "api.github.com" && !(init.headers || {})["User-Agent"]) return J({ message: "Request forbidden by administrative rules. Please make sure your request has a User-Agent header" }, 403);
  if (deny && m !== "GET" && u.pathname.startsWith("/repos/")) return J({ message: "Resource not accessible by personal access token" }, 403);
  if ((r = u.pathname.match(/^\/repos\/o\/r\/contents\/(.+)$/))) {
    const p = decodeURIComponent(r[1]);
    if (m === "GET") { const br = u.searchParams.get("ref"); const c = files[br]?.[p]; return c == null ? J({}, 404) : J({ content: Buffer.from(c).toString("base64"), sha: br + ":" + p + ":" + c.length }); }
    if (m === "PUT") { const br = body.branch; const c = files[br]?.[p]; const cur = c == null ? null : br + ":" + p + ":" + c.length; if ((body.sha || null) !== cur) return J({}, 409); files[br][p] = Buffer.from(body.content, "base64").toString(); refs[br] = "c" + (++sha); return J({ content: {} }, 201); }
  }
  if ((r = u.pathname.match(/^\/repos\/o\/r\/git\/ref\/heads\/(.+)$/))) return refs[r[1]] ? J({ object: { sha: refs[r[1]] } }) : J({}, 404);
  if (u.pathname === "/repos/o/r/git/refs" && m === "POST") { const b = body.ref.replace("refs/heads/", ""); refs[b] = body.sha; files[b] = { ...files.main }; return J({}, 201); }
  if ((r = u.pathname.match(/^\/repos\/o\/r\/git\/refs\/heads\/(.+)$/)) && m === "PATCH") { refs[r[1]] = body.sha; files[r[1]] = { ...files.main }; return J({}); }
  if (u.pathname === "/repos/o/r/pulls" && m === "GET") return J(pulls.filter(p => p.state === "open"));
  if (u.pathname === "/repos/o/r/pulls" && m === "POST") { const p = { number: pulls.length + 1, state: "open", html_url: `https://github.com/o/r/pull/${pulls.length + 1}`, title: body.title }; pulls.push(p); return J(p, 201); }
  if ((r = u.pathname.match(/^\/repos\/o\/r\/issues\/(\d+)\/comments$/))) { comments.push(body.body); return J({}, 201); }
  return J({ message: "unmocked " + u }, 500);
};
http.createServer(async (req, res) => {
  if (req.url === "/_state") { res.end(JSON.stringify({ pulls, comments, photos: [...blobs.keys()], edits: files.edits ? Object.fromEntries(Object.entries(files.edits).filter(([k]) => /site-|places/.test(k) && k.endsWith(".json")).map(([k, v]) => [k, JSON.parse(v).ops.length])) : null })); return; }
  if (req.url === "/_deny" || req.url === "/_allow") { deny = req.url === "/_deny"; res.end(String(deny)); return; }
  if (req.url.startsWith("/_user/")) { nextUser = req.url.slice(7); res.end("ok"); return; }
  if (req.url === "/_merge") { files.main = { ...files.edits }; pulls.forEach(p => p.state = "closed"); res.end("merged"); return; }
  const chunks = []; for await (const c of req) chunks.push(c);
  const r = await worker.fetch(new Request("http://localhost:8767" + req.url, { method: req.method, headers: req.headers, body: chunks.length ? Buffer.concat(chunks) : undefined }), env);
  // the OAuth step: /login would go to github.com — short-circuit it to /callback
  if (r.status === 302 && r.headers.get("Location").startsWith("https://github.com/login/oauth/authorize")) {
    const L = new URL(r.headers.get("Location"));
    res.writeHead(302, { Location: `/callback?code=x&state=${L.searchParams.get("state")}` }); res.end(); return;
  }
  res.writeHead(r.status, Object.fromEntries(r.headers)); res.end(Buffer.from(await r.arrayBuffer()));
}).listen(8767, () => console.log("harness on 8767"));
