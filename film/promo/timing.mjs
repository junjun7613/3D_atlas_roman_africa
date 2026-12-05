// Scene order and lengths of the introduction video, shared by the capture (capture.mjs) and the
// narration mix (narrate.mjs). The lengths are fixed so that the voice can be replaced without
// taking the video again: each is the macOS "Kyoko" reading of narration.tsv plus ~3.5 s, room for a
// slower voice. Narration starts LEAD seconds into its scene.
// PROMO_LANG=en selects the English version (its own lengths, fitted to the English narration).
export const LANG = process.env.PROMO_LANG === "en" ? "en" : "ja";
export const SCENE_DUR = LANG === "en" ? {
  title: 10, overview: 16, time: 20, place: 19, miles: 17,
  utica: 14, look: 20, trip: 23, voyage: 13, credits: 11,
} : {
  title: 10, overview: 17, time: 24, place: 23, miles: 19,
  utica: 17, look: 24, trip: 27, voyage: 15, credits: 13,
};
export const LEAD = 1.0;
// Shown in the credits (part of the picture: after changing it, retake the credits scene with
// RESUME_FROM=credits).
export const VOICE_CREDIT = LANG === "en" ? "synthetic voice (Google Cloud Text-to-Speech, Chirp 3 HD Charon)"
  : "合成音声（Google Cloud Text-to-Speech・Chirp 3 HD Charon）";
// Output names: promo.mp4 / promo_narrated.mp4, and promo_en.mp4 / promo_narrated_en.mp4.
export const SUFFIX = LANG === "en" ? "_en" : "";

export const sceneStarts = () => {
  let t = 0;
  return Object.fromEntries(Object.entries(SCENE_DUR).map(([id, d]) => { const s = t; t += d; return [id, s]; }));
};
