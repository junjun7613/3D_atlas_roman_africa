import { Heightmap } from "./Scene";
import { Scene, smoothRoute } from "./timeline";

async function loadHeightmap(url: string): Promise<Heightmap> {
  const img = new Image();
  img.src = url;
  await img.decode();
  const c = document.createElement("canvas");
  c.width = img.width; c.height = img.height;
  const ctx = c.getContext("2d", { willReadFrequently: true })!;
  ctx.drawImage(img, 0, 0);
  const d = ctx.getImageData(0, 0, img.width, img.height).data;
  const n = img.width;
  const h = new Float32Array(n * n), water = new Uint8Array(n * n);
  for (let k = 0; k < n * n; k++) {
    h[k] = ((d[k * 4] << 8) + d[k * 4 + 1]) / 10 - 100;
    water[k] = d[k * 4 + 2] > 127 ? 1 : 0;
  }
  return { n, h, water };
}

export type Loaded = { data: Scene; hm: Heightmap; palaeo: any };

/** `url(name)` maps a data file name to its URL (staticFile in Remotion, a relative path in the web player). */
export async function loadAll(url: (name: string) => string): Promise<Loaded> {
  const [data, hm, palaeo] = await Promise.all([
    fetch(url("scene.json")).then((r) => r.json()),
    loadHeightmap(url("terrain.png")),
    fetch(url("palaeo_utica.geojson")).then((r) => r.json()),
  ]);
  return { data: smoothRoute(data), hm, palaeo };
}
