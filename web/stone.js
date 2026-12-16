// Dressed stone for the outdoor monuments (monument.html): the limestone of the fountain in the house of the Laberii
// (model.html: beds, stains, pits, chisel marks, and its relief), laid as masonry by the material itself. Each stone
// of a wall or a pavement has its own piece of the picture, shade and slight lean, worn edges and mortar between.
import * as THREE from "three";

let seed = 11; const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
function picture(W, f, srgb) {
  const c = document.createElement("canvas"); c.width = c.height = W; const g = c.getContext("2d"), im = g.createImageData(W, W), d = im.data;
  for (let y = 0, i = 0; y < W; y++) for (let x = 0; x < W; x++, i += 4) { const v = f(x, y); d[i] = v[0] * 255; d[i + 1] = v[1] * 255; d[i + 2] = v[2] * 255; d[i + 3] = 255; }
  g.putImageData(im, 0, 0);
  const t = new THREE.CanvasTexture(c); t.wrapS = t.wrapT = THREE.RepeatWrapping; t.anisotropy = 8; if (srgb) t.colorSpace = THREE.SRGBColorSpace; return t;
}
const noise = (n, m = n) => {                      // repeats every n cells
  const a = Float32Array.from({ length: n * m }, rnd);
  return (u, v) => {
    const x = (u - Math.floor(u)) * n, y = (v - Math.floor(v)) * m, i = Math.floor(x), j = Math.floor(y), p = x - i, q = y - j, s = p * p * (3 - 2 * p), t = q * q * (3 - 2 * q);
    const i0 = i % n, i1 = (i + 1) % n, j0 = j % m * n, j1 = (j + 1) % m * n;
    return (a[j0 + i0] * (1 - s) + a[j0 + i1] * s) * (1 - t) + (a[j1 + i0] * (1 - s) + a[j1 + i1] * s) * t;
  };
};
// A metre square of limestone, and its relief as a normal map
function limestone(W) {
  const n4 = noise(4), n9 = noise(9), n24 = noise(24), n70 = noise(70), n200 = noise(200), n500 = noise(500), bed = noise(5, 40), h = new Float32Array(W * W), pit = new Float32Array(W * W), at = (x, y) => ((y + 2 * W) % W) * W + (x + 2 * W) % W, k1 = W / 1024;
  for (let k = 0; k < 380; k++) {
    const x = Math.round(rnd() * W), y = Math.round(rnd() * W), r = (1.2 + 5 * rnd() ** 3) * k1, e = 0.5 + rnd();
    for (let b = -8; b <= 8; b++) for (let a = -8; a <= 8; a++) { const q = Math.hypot(a * e, b) / r; if (q < 1) { const i = at(x + a, y + b); pit[i] = Math.max(pit[i], 1 - q * q); } }
  }
  for (let k = 0; k < 1500; k++) {
    const x = rnd() * W, y = rnd() * W, l = (14 + 26 * rnd()) * k1, a = -0.95 + (rnd() - 0.5) * 1.5, s = 0.25 + 0.45 * rnd(), cx = Math.cos(a), cy = Math.sin(a);
    for (let t = 0; t < l; t++) for (let b = -1; b <= 1; b++) { const i = at(Math.round(x + cx * t), Math.round(y + cy * t) + b); h[i] = Math.min(h[i], -s * (b ? 0.5 : 1) * Math.sin(Math.PI * t / l)); }
  }
  for (let y = 0, i = 0; y < W; y++) for (let x = 0; x < W; x++, i++) { const u = x / W, v = y / W; h[i] += 2.2 * n24(u, v) + 1.3 * n70(u, v) + 0.75 * n200(u, v) + 0.4 * n500(u, v) - 2.2 * pit[i]; }
  const map = picture(W, (x, y) => {
    const u = x / W, v = y / W, i = y * W + x, big = 0.6 * n4(u, v) + 0.4 * n9(u, v), b = bed(u, v), f = n200(u, v) - 0.5, st = Math.max(0, n9(v, u) * 0.6 + n24(u, v) * 0.5 - 0.66) * 1.5;
    const l = 0.86 + 0.13 * (big - 0.5) + 0.06 * (b - 0.5) + 0.09 * f + 0.07 * (n500(u, v) - 0.5) + 0.05 * Math.min(0, h[i] - 2) - 0.17 * pit[i] - 0.12 * st, w = 0.06 * (n4(v, u) - 0.5) + 0.03 * (b - 0.5);
    return [Math.min(1, l + w), Math.min(1, l * 0.935), Math.max(0, Math.min(1, l * 0.80 - w * 1.2))];
  }, true);
  const relief = picture(W, (x, y) => { const dx = (h[at(x + 1, y)] - h[at(x - 1, y)]) * 0.55, dy = (h[at(x, y + 1)] - h[at(x, y - 1)]) * 0.55, l = Math.hypot(dx, dy, 1); return [0.5 - dx / l / 2, 0.5 + dy / l / 2, 0.5 + 0.5 / l]; }, false);
  return { map, relief };
}

const HEAD = `
varying vec2 vPm; varying vec3 vOb, vOn; uniform sampler2D uLime, uLimeN, uSoft; uniform vec4 uB, uE; uniform vec3 uMean;
vec2 stTilt = vec2(0.0); vec3 stObj = vec3(0.0); float stRough = 0.0;
vec4 hash4(vec2 p) { vec4 q = fract(vec4(p.xyxy) * vec4(.1031, .1030, .0973, .1099)); q += dot(q, q.wzxy + 33.33); return fract((q.xxyz + q.yzzw) * q.zywx); }
float cracks(vec2 p) {                              // how near to the edge between two cells of a scattered net
  vec2 n = floor(p), f = p - n, g, r; float m = 8.0; vec2 mr, mg;
  for (int j = -1; j <= 1; j++) for (int i = -1; i <= 1; i++) { g = vec2(i, j); r = g + hash4(n + g).xy - f; float d = dot(r, r); if (d < m) { m = d; mr = r; mg = g; } }
  m = 8.0; for (int j = -2; j <= 2; j++) for (int i = -2; i <= 2; i++) { g = mg + vec2(i, j); r = g + hash4(n + g).xy - f; if (dot(mr - r, mr - r) > 1e-5) m = min(m, dot(0.5 * (mr + r), normalize(r - mr))); }
  return m;
}
float worn(float d, float r) { return 1.0 - smoothstep(0.0, r, d); }`;
// uB: height of a course, length of a stone, how unequal the lengths, half a joint (m)
// uE: breadth of the worn edge (m), range of shades, strength of the relief, shift from course to course
const BODY = `
  vec2 P = vPm, gx = dFdx(P), gy = dFdy(P); float px = max(max(length(gx), length(gy)), 1e-5);
  bool flatly = abs(vOn.y) > 0.7; vec3 lime; float tone = 1.0, warm = 0.0, joint = 0.0;
  vec3 soft = texture2D(uSoft, P * 0.045).rgb, soft2 = texture2D(uSoft, P * 0.19 + 0.37).rgb; float macro = soft.r * 0.6 + soft2.g * 0.4;
#if MODE == 1
  // round work: the picture from three sides, by the place in the model
  vec3 bw = pow(abs(normalize(vOn)), vec3(4.0)); bw /= bw.x + bw.y + bw.z;
  lime = texture2D(uLime, vOb.zy).rgb * bw.x + texture2D(uLime, vOb.xz).rgb * bw.y + texture2D(uLime, vOb.xy).rgb * bw.z;
  vec2 a = texture2D(uLimeN, vOb.zy).xy * 2.0 - 1.0, b = texture2D(uLimeN, vOb.xz).xy * 2.0 - 1.0, c = texture2D(uLimeN, vOb.xy).xy * 2.0 - 1.0;
  stObj = (vec3(0.0, a.y, a.x) * bw.x + vec3(b.x, 0.0, b.y) * bw.y + vec3(c.x, c.y, 0.0) * bw.z) * uE.z;
#elif MODE == 5
  // lime plaster: the trowel's sweeps, a fine grain, hair cracks here and there; uB: the floor's height, the dado's
  lime = mix(uMean, texture2D(uLime, P * 1.3).rgb, 0.35); float near = 1.0 - smoothstep(0.002, 0.012, px);
  vec2 w = P + (soft2.rg - 0.5) * 0.5, t = vec2(texture2D(uSoft, w * vec2(0.55, 1.1)).r - texture2D(uSoft, w * vec2(0.55, 1.1) + vec2(0.02, 0.0)).r, texture2D(uSoft, w * vec2(0.55, 1.1)).g - texture2D(uSoft, w * vec2(0.55, 1.1) + vec2(0.0, 0.02)).g);
  stTilt = t * 0.28 + (texture2D(uLimeN, P * 1.3).xy * 2.0 - 1.0) * uE.z * 0.35;
  float hair = near * smoothstep(0.50, 0.64, soft.b * 0.5 + soft2.r * 0.5) * (1.0 - smoothstep(0.0008, 0.0008 + max(px, 0.0015), cracks((P + (texture2D(uSoft, P * 1.9).rg - 0.5) * 0.12) / 0.8) * 0.8)); joint = hair * 0.45;
  tone = 1.0 - 0.10 * uE.y * smoothstep(0.45, 0.75, texture2D(uSoft, P * 0.6).g);
#else
  vec2 id = vec2(0.0); vec4 e = vec4(1e3);          // to the left, right, lower and upper edge of the stone
  #if MODE == 0
    float ry = P.y / uB.x, row = floor(ry); e.zw = vec2(ry - row, row + 1.0 - ry) * uB.x;
  #elif MODE == 3
    float row = flatly ? floor(vOb.y / uB.x + 0.5) - 1.0 : floor(P.y / uB.x); if (!flatly) { float ry = P.y / uB.x; e.zw = vec2(ry - row, row + 1.0 - ry) * uB.x; }
  #else
    float row = floor(vOb.y * 2.0 + 0.5);
  #endif
  #if MODE != 4
    vec4 hr = hash4(vec2(row, 7.0)); float x = P.x / uB.y + uE.w * (0.5 * mod(row, 2.0) + (hr.x - 0.5) * 0.5 + 8.0 * hr.y), i = floor(x);
    float b0 = i + (hash4(vec2(i, row)).x - 0.5) * uB.z; if (x < b0) i -= 1.0; else if (x >= i + 1.0 + (hash4(vec2(i + 1.0, row)).x - 0.5) * uB.z) i += 1.0;
    e.x = (x - i - (hash4(vec2(i, row)).x - 0.5) * uB.z) * uB.y; e.y = (i + 1.0 + (hash4(vec2(i + 1.0, row)).x - 0.5) * uB.z - x) * uB.y;
    id = vec2(i, row);
  #endif
  vec4 h = hash4(id + 0.5); vec2 q = P + h.xy * 7.0, dx = gx, dy = gy; float side = h.z > 0.5 ? -1.0 : 1.0; q.x *= side; dx.x *= side; dy.x *= side;
  lime = textureGrad(uLime, q, dx, dy).rgb; vec2 r = textureGrad(uLimeN, q, dx, dy).xy * 2.0 - 1.0; r.x *= side;
  float near = 1.0 - smoothstep(uE.x * 0.6, uE.x * 4.0, px), far = 1.0 - smoothstep(0.35, 1.1, px / uB.x);
  // the edges: not quite straight, chipped here and there, rounded off to the mortar
  float chip = texture2D(uSoft, P * 2.3).b - 0.5, rag = (chip * 0.5 + (texture2D(uSoft, P * 7.1).r - 0.5) * 0.35) * uE.x * 1.3 + max(0.0, chip - 0.22) * uE.x * -5.0;
  e += rag * near; float d = min(min(e.x, e.y), min(e.z, e.w)), R = uE.x;
  joint = (1.0 - smoothstep(uB.w, uB.w + max(px, 0.002), d)) * min(1.0, 2.5 * uB.w / px);
  stTilt = vec2(worn(e.y, R) - worn(e.x, R), worn(e.w, R) - worn(e.z, R)) * 0.8 * near * (1.0 - joint) + r * uE.z * (1.0 - 0.6 * joint) + (hash4(id + 9.5).xy - 0.5) * 0.045 * far;
  tone = mix(1.0 - uE.y * 0.5, 1.0 - uE.y * h.w, far); warm = (h.x - 0.5) * 0.11 * uE.y * 4.0 * far; tone *= 1.0 - 0.14 * worn(d, R * 1.6) * near;
#endif
  vec3 L = lime / uMean; L = mix(vec3(dot(L, vec3(0.3, 0.55, 0.15))), L, 0.55); L = mix(vec3(1.0), L, mix(1.15, 0.7, smoothstep(0.002, 0.02, px)));   // (its stains fade with the distance)
#if MODE == 5
  if (uB.y > 0.0 && !flatly) {                     // the painted dado, a pale line and a dark one over it
    float y = vOb.y - uB.x - uB.y + (texture2D(uSoft, P * 1.1).b - 0.5) * 0.006, a = max(fwidth(vOb.y), 0.002); vec3 red = vec3(0.25, 0.062, 0.034) * (0.75 + 0.5 * texture2D(uSoft, P * vec2(0.5, 0.9)).r);
    red = mix(red, diffuseColor.rgb * 0.62, 0.4 * smoothstep(0.72, 0.84, texture2D(uSoft, P * 1.7).g) * (1.0 - smoothstep(0.1, 0.9, vOb.y - uB.x)));
    diffuseColor.rgb = mix(red, diffuseColor.rgb, smoothstep(-a, a, y)); diffuseColor.rgb = mix(diffuseColor.rgb, vec3(0.06, 0.035, 0.03), smoothstep(-a, a, y - 0.05) * (1.0 - smoothstep(-a, a, y - 0.085)));
  }
#endif
  vec3 col = diffuseColor.rgb * max(L, 0.05) * tone * vec3(1.0 + warm, 1.0, 1.0 - warm * 1.3) * (0.88 + 0.24 * macro);
  if (!flatly) {                                  // rain's streaks; damp and dust at the foot
    float run = texture2D(uSoft, vec2(P.x * 0.31, P.y * 0.022)).g * 0.65 + texture2D(uSoft, vec2(P.x * 1.3, P.y * 0.05)).r * 0.35; col *= mix(vec3(1.0), vec3(0.86, 0.85, 0.83), smoothstep(0.56, 0.82, run) * (MODE == 5 ? 0.35 : 1.0));
    float y = vOb.y + (soft2.r - 0.5) * 0.5, foot;
    #if MODE == 5
      if (uB.y > 0.0) y -= uB.x;
    #endif
    foot = uB.y > 0.0 && MODE == 5 ? 1.0 - smoothstep(0.0, 0.6, abs(y)) : vOb.z > -4.0 ? 1.0 - smoothstep(0.0, 0.75, abs(y)) : 1.0 - smoothstep(0.0, 1.1, abs(y + 5.0)); col *= mix(vec3(1.0), vec3(0.80, 0.76, 0.68), foot);
  } else col *= mix(vec3(1.0), vec3(0.84, 0.80, 0.73), smoothstep(0.5, 0.8, soft2.b));      // trodden dust
  col = mix(col, diffuseColor.rgb * vec3(0.30, 0.26, 0.21) * (0.8 + 0.5 * macro), joint * 0.85);
  diffuseColor.rgb = col; stRough = (macro - 0.5) * 0.35 + joint * 0.3;`;
const NORMAL = `
#if MODE == 1
  normal = normalize(normal + stToView * stObj);
#else
  { vec3 q0 = dFdx(-vViewPosition), q1 = dFdy(-vViewPosition); vec2 s0 = dFdx(vPm), s1 = dFdy(vPm);
    vec3 a = cross(q1, normal), b = cross(normal, q0), T = a * s0.x + b * s1.x, B = a * s0.y + b * s1.y; float m = max(dot(T, T), dot(B, B)), k = m == 0.0 ? 0.0 : inversesqrt(m);
    normal = normalize(T * (stTilt.x * k) + B * (stTilt.y * k) + normal); }
#endif`;

let shared;
const MODE = { blocks: 0, round: 1, slabs: 2, steps: 3, plain: 4, plaster: 5 };
function stone(small) {
  shared ??= (() => { const l = limestone(small ? 512 : 1024), s = [0, 1, 2].map(() => [noise(8), noise(19), noise(47)]), m = [0, 0, 0], c = l.map.image.getContext("2d").getImageData(0, 0, l.map.image.width, l.map.image.width).data;
    for (let i = 0; i < c.length; i += 4) for (let k = 0; k < 3; k++) m[k] += new THREE.Color().setRGB(c[i + k] / 255, 0, 0, THREE.SRGBColorSpace).r;
    return { ...l, mean: new THREE.Vector3(...m.map(v => v / (c.length / 4))), soft: picture(256, (x, y) => s.map(n => { const v = n[0](x / 256, y / 256) * 0.5 + n[1](x / 256, y / 256) * 0.3 + n[2](x / 256, y / 256) * 0.2; return Math.min(1, Math.max(0, 0.5 + (v - 0.5) * 1.5)); }), false) }; })();
  return shared;
}
/** The picture of a metre square of the limestone, to lay under letters. */
export const limestonePicture = small => stone(small).map.image;
/** A material of dressed stone. mode: "blocks" in courses, "slabs" with upright joints only, "steps", "round" work
 *  or a "plain" face without joints. The meshes' texture coordinates are metres on the face, up the wall. */
export function masonry({ mode = "blocks", color, course = 0.5, length = 1, uneven = 0.3, joint = 0.003, edge = 0.014, shades = 0.2, relief = 0.8, shift = 1, roughness = 0.85, small = false }) {
  stone(small);
  const m = new THREE.MeshStandardMaterial({ color, roughness });
  m.onBeforeCompile = p => {
    Object.assign(p.uniforms, { uLime: { value: shared.map }, uLimeN: { value: shared.relief }, uSoft: { value: shared.soft }, uMean: { value: shared.mean }, uB: { value: new THREE.Vector4(course, length, uneven, joint) }, uE: { value: new THREE.Vector4(edge, shades, relief, shift) } });
    p.vertexShader = p.vertexShader.replace("#include <common>", "#include <common>\nvarying vec2 vPm; varying vec3 vOb, vOn; varying mat3 stToView;").replace("#include <begin_vertex>", "#include <begin_vertex>\nvPm = vec2(uv.x, 1.0 - uv.y); vOb = position; vOn = normal; stToView = normalMatrix;");
    p.fragmentShader = p.fragmentShader.replace("#include <common>", `#include <common>\n#define MODE ${MODE[mode]}\nvarying mat3 stToView;` + HEAD).replace("#include <map_fragment>", "{" + BODY + "}")
      .replace("#include <roughnessmap_fragment>", "#include <roughnessmap_fragment>\nroughnessFactor = clamp(roughnessFactor + stRough, 0.2, 1.0);").replace("#include <normal_fragment_maps>", NORMAL);
  };
  m.customProgramCacheKey = () => "masonry" + mode;
  return m;
}
