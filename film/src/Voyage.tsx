import { ThreeCanvas } from "@remotion/three";
import { useEffect, useState } from "react";
import { AbsoluteFill, continueRender, delayRender, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { Loaded, loadAll } from "./load";
import { Overlay } from "./Overlay";
import { World } from "./Scene";

/** Rendered video: the deck camera looking straight ahead. The interactive version is src/player. */
export function Voyage() {
  const frame = useCurrentFrame();
  const { width, height } = useVideoConfig();
  const [handle] = useState(() => delayRender("Loading scene data"));
  const [state, setState] = useState<Loaded | null>(null);

  useEffect(() => {
    loadAll(staticFile).then((s) => { setState(s); continueRender(handle); });
  }, [handle]);

  if (!state) return null;
  return (
    <AbsoluteFill style={{ background: "#1b1712" }}>
      <ThreeCanvas width={width} height={height} gl={{ antialias: true, logarithmicDepthBuffer: true }}>
        <World data={state.data} hm={state.hm} palaeo={state.palaeo} frame={frame} />
      </ThreeCanvas>
      <Overlay data={state.data} frame={frame} width={width} height={height} />
    </AbsoluteFill>
  );
}
