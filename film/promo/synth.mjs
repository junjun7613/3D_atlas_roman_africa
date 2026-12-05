// Narration with a neural voice: AivisSpeech (local engine) or Google Cloud Text-to-Speech (Chirp 3 HD).
//
//   node promo/synth.mjs --engine aivis --list                 # speakers of the running AivisSpeech
//   node promo/synth.mjs --engine aivis --speaker 888753760 --scenes look --out ../out/voice_samples
//   node promo/synth.mjs --engine google --voice ja-JP-Chirp3-HD-Charon --scenes look --out ../out/voice_samples
//   node promo/synth.mjs --engine google --voice ja-JP-Chirp3-HD-Charon     # all scenes → promo/voice/
//
// AivisSpeech: start the app; its engine listens on http://127.0.0.1:10101 (VOICEVOX-compatible API).
// Google: an API key with the Cloud Text-to-Speech API enabled, in GOOGLE_TTS_API_KEY or in the file
// ~/.config/atlas-promo/google_tts_key. The narration text is sent to Google.
//
// readings.tsv is applied first (道路網 → どうろもう …). Its [[slnc N]] marks (macOS say) become, for
// AivisSpeech, a longer closure of the preceding っ; for Google they are dropped.
// Writes promo/voice/<scene>.wav (all scenes, or those given with --scenes; then run narrate.mjs to
// mix) or, with --out <dir>, <dir>/<engine>_<voice>_<scene>.wav for comparing voices.
import { readFile, writeFile, mkdir } from "node:fs/promises";
import { existsSync } from "node:fs";
import { join, dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { homedir } from "node:os";

const HERE = dirname(fileURLToPath(import.meta.url));
const argv = process.argv.slice(2);
const opt = (k, d) => argv.includes(`--${k}`) ? argv[argv.indexOf(`--${k}`) + 1] : d;
const ENGINE = opt("engine", "aivis");
const SAMPLE = argv.includes("--out"); // samples are named after engine and voice
const SCENES = opt("scenes", "") ? opt("scenes").split(",") : null;
const OUT = resolve(HERE, opt("out", process.env.PROMO_LANG === "en" ? "voice_en" : "voice"));
const AIVIS = opt("aivis-url", "http://127.0.0.1:10101");
// PROMO_LANG=en: English version (narration_en.tsv → voice_en/, voice en-US-…; readings.tsv is not used).
const EN = process.env.PROMO_LANG === "en";
const LANG_CODE = EN ? "en-US" : "ja-JP";

async function aivisList() {
  const r = await fetch(`${AIVIS}/speakers`).catch(() => null);
  if (!r?.ok) throw new Error(`AivisSpeech engine not reachable at ${AIVIS}: start the AivisSpeech app`);
  for (const s of await r.json()) for (const st of s.styles) console.log(`${String(st.id).padStart(12)}  ${s.name} / ${st.name}`);
}

// Text with [[slnc N]] after っ → { text, marks: [{ before, after, sec }] }: the kana around each
// marked っ (トゥッ[[slnc 100]]ガ → before "ゥ", after "ガ"), to find its mora in the engine's reading.
function splitMarks(text) {
  const marks = [];
  let plain = "";
  for (const part of text.split(/(\[\[slnc \d+\]\])/)) {
    const m = part.match(/^\[\[slnc (\d+)\]\]$/);
    if (m) { if (/[ッっ]$/.test(plain)) marks.push({ before: plain.at(-2), at: plain.length, sec: +m[1] / 1000 }); continue; }
    plain += part;
  }
  for (const k of marks) k.after = plain[k.at];
  return { text: plain, marks };
}

async function aivisSynth(text, speaker) {
  const { text: plain, marks } = splitMarks(text);
  const q = await fetch(`${AIVIS}/audio_query?speaker=${speaker}&text=${encodeURIComponent(plain)}`, { method: "POST" });
  if (!q.ok) throw new Error(`audio_query ${q.status}: ${await q.text()}`);
  const query = await q.json();
  // Lengthen the closure (vowel "cl") of each marked っ, found by the moras on either side. The
  // engine also reads っ the text does not write (六基 → ろっき), so they cannot be matched by count.
  const moras = query.accent_phrases.flatMap(p => p.moras);
  for (const k of marks) {
    let n = 0;
    moras.forEach((m, i) => {
      if (m.vowel === "cl" && moras[i - 1]?.text.endsWith(k.before) && moras[i + 1]?.text === k.after) { m.vowel_length += k.sec; n++; }
    });
    if (!n) console.warn(`  (no っ between ${k.before} and ${k.after} in the engine's reading; not lengthened)`);
  }
  const r = await fetch(`${AIVIS}/synthesis?speaker=${speaker}`, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(query) });
  if (!r.ok) throw new Error(`synthesis ${r.status}: ${await r.text()}`);
  return Buffer.from(await r.arrayBuffer());
}

async function googleKey() {
  if (process.env.GOOGLE_TTS_API_KEY) return process.env.GOOGLE_TTS_API_KEY.trim();
  const f = join(homedir(), ".config/atlas-promo/google_tts_key");
  if (existsSync(f)) return (await readFile(f, "utf8")).trim();
  throw new Error("Google API key: set GOOGLE_TTS_API_KEY or write it to ~/.config/atlas-promo/google_tts_key");
}
async function googleSynth(text, voice, key) {
  const plain = text.replace(/\[\[slnc \d+\]\]/g, "");
  const r = await fetch("https://texttospeech.googleapis.com/v1/text:synthesize", {
    method: "POST", headers: { "content-type": "application/json", "x-goog-api-key": key },
    body: JSON.stringify({ input: { text: plain }, voice: { languageCode: LANG_CODE, name: voice },
      audioConfig: { audioEncoding: "LINEAR16", sampleRateHertz: 44100 } }) });
  if (!r.ok) throw new Error(`Google TTS ${r.status}: ${await r.text()}`);
  return Buffer.from((await r.json()).audioContent, "base64"); // LINEAR16 comes as a WAV file
}

if (argv.includes("--list")) {
  if (ENGINE === "aivis") await aivisList();
  else console.log("Google Chirp 3 HD voices: ja-JP-Chirp3-HD-<Name>, e.g. Charon, Puck, Fenrir, Orus (male), Aoede, Kore, Leda, Zephyr (female)");
  process.exit(0);
}

const lines = (await readFile(join(HERE, EN ? "narration_en.tsv" : "narration.tsv"), "utf8")).split("\n").filter(l => l.trim())
  .map(l => { const [id, ...t] = l.split("\t"); return [id.trim(), t.join("\t").trim()]; });
const readings = EN ? [] : (await readFile(join(HERE, "readings.tsv"), "utf8")).split("\n")
  .filter(l => l.trim() && !l.startsWith("#")).map(l => l.split("\t").map(x => x.trim()))
    .filter(([, , engines]) => !engines || engines.split(",").map(e => e.trim()).includes(ENGINE));
const voiceId = ENGINE === "aivis" ? opt("speaker") : opt("voice", `${LANG_CODE}-Chirp3-HD-Charon`);
if (!voiceId) throw new Error("--speaker <id> (see --list)");
const key = ENGINE === "google" ? await googleKey() : null;

await mkdir(OUT, { recursive: true });
for (const [id, script] of lines) {
  if (SCENES && !SCENES.includes(id)) continue;
  const text = readings.reduce((t, [w, r]) => t.split(w).join(r), script);
  const wav = ENGINE === "aivis" ? await aivisSynth(text, voiceId) : await googleSynth(text, voiceId, key);
  const name = SAMPLE ? `${ENGINE}_${String(voiceId).replace(/^[a-z]{2}-[A-Z]{2}-Chirp3-HD-/, "")}_${id}.wav` : `${id}.wav`;
  await writeFile(join(OUT, name), wav);
  console.log(`  ${name}`);
}
