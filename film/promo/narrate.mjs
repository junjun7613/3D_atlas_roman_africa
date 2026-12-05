// Narration for the introduction video: lays the voice clips onto out/promo.mp4 (taken by capture.mjs)
// and writes out/promo_narrated.mp4. The picture is not taken again.
//
//   node promo/narrate.mjs --say [--voice Kyoko]   # make promo/voice/<scene>.wav from narration.tsv
//                                                   # with macOS `say`, then mix
//   node promo/narrate.mjs                          # mix the clips already in promo/voice/
//
// readings.tsv fixes words the synthetic voice misreads (道路網 → どうろもう …); it is applied with
// --say only, so narration.tsv stays a plain script.
//
// To replace the voice, put one clip per scene in promo/voice/ named after the scene (title.wav,
// overview.m4a, …; wav, m4a, mp3, aiff or flac) and run without --say. Each clip starts LEAD seconds
// into its scene (timing.mjs); a clip longer than its scene is reported, and would run into the next.
import { readFile, readdir, mkdir, rm } from "node:fs/promises";
import { existsSync } from "node:fs";
import { join, dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { spawnSync } from "node:child_process";
import { SCENE_DUR, LEAD, sceneStarts, LANG, SUFFIX } from "./timing.mjs";
// PROMO_LANG=en: narration_en.tsv, voice_en/, out/promo_en.mp4 → out/promo_narrated_en.mp4.

const HERE = dirname(fileURLToPath(import.meta.url));
const VOICE_DIR = join(HERE, `voice${SUFFIX}`);
const VIDEO = resolve(HERE, `../out/promo${SUFFIX}.mp4`);
const OUT = resolve(HERE, `../out/promo_narrated${SUFFIX}.mp4`);
const args = process.argv.slice(2);
const SAY = args.includes("--say");
const VOICE = args.includes("--voice") ? args[args.indexOf("--voice") + 1] : "Kyoko";
const EXTS = ["wav", "m4a", "mp3", "aiff", "flac"];

const run = (cmd, a) => {
  const r = spawnSync(cmd, a, { encoding: "utf8" });
  if (r.status !== 0) throw new Error(`${cmd} failed: ${r.stderr}`);
  return r.stdout;
};
const duration = f => +run("ffprobe", ["-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", f]);

const lines = (await readFile(join(HERE, LANG === "en" ? "narration_en.tsv" : "narration.tsv"), "utf8")).split("\n").filter(l => l.trim())
  .map(l => { const [id, ...t] = l.split("\t"); return [id.trim(), t.join("\t").trim()]; });
for (const [id] of lines) if (!(id in SCENE_DUR)) throw new Error(`narration.tsv: no scene ${id}`);

await mkdir(VOICE_DIR, { recursive: true });
if (SAY) {
  const readings = (await readFile(join(HERE, "readings.tsv"), "utf8")).split("\n")
    .filter(l => l.trim() && !l.startsWith("#")).map(l => l.split("\t").map(x => x.trim()))
    .filter(([, , engines]) => !engines || engines.split(",").map(e => e.trim()).includes("say"));
  for (const [id, script] of lines) {
    const text = readings.reduce((t, [w, r]) => t.split(w).join(r), script);
    for (const e of EXTS) await rm(join(VOICE_DIR, `${id}.${e}`), { force: true });
    run("say", ["-v", VOICE, "--file-format=WAVE", "--data-format=LEI16@44100", "-o", join(VOICE_DIR, `${id}.wav`), text]);
  }
  console.log(`voice: macOS say -v ${VOICE}`);
}

const files = await readdir(VOICE_DIR);
const starts = sceneStarts(), clips = [];
let over = 0;
for (const id of Object.keys(SCENE_DUR)) {
  const f = EXTS.map(e => `${id}.${e}`).find(n => files.includes(n));
  if (!f) { console.log(`  ${id.padEnd(9)} (no clip)`); continue; }
  const path = join(VOICE_DIR, f), d = duration(path), room = SCENE_DUR[id] - LEAD;
  const flag = d > room ? `  ← ${(d - room).toFixed(1)} s longer than the scene` : "";
  if (flag) over++;
  console.log(`  ${id.padEnd(9)} ${d.toFixed(1).padStart(5)} s of ${room.toFixed(1)} s${flag}`);
  clips.push({ path, at: starts[id] + LEAD });
}
if (!existsSync(VIDEO)) throw new Error(`${VIDEO} not found: run capture.mjs first`);

const inputs = clips.flatMap(c => ["-i", c.path]);
const chains = clips.map((c, i) => `[${i + 1}:a]aresample=48000,aformat=channel_layouts=mono,adelay=${Math.round(c.at * 1000)}:all=1[a${i}]`);
const filter = `${chains.join(";")};${clips.map((_, i) => `[a${i}]`).join("")}amix=inputs=${clips.length}:normalize=0:dropout_transition=0,` +
  `loudnorm=I=-16:TP=-1.5:LRA=11,aformat=channel_layouts=stereo[out]`;
run("ffmpeg", ["-y", "-v", "error", "-i", VIDEO, ...inputs, "-filter_complex", filter,
  "-map", "0:v", "-map", "[out]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", OUT]);
console.log(`${clips.length} clips → ${OUT}${over ? ` (${over} too long: shorten the text, or lengthen the scene in timing.mjs and take the video again)` : ""}`);
