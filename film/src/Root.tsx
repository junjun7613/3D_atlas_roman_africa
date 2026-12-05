import { Composition } from "remotion";
import { Voyage } from "./Voyage";
import { DURATION_S, FPS } from "./timeline";

export function RemotionRoot() {
  return (
    <Composition id="Voyage" component={Voyage} durationInFrames={DURATION_S * FPS} fps={FPS} width={1280} height={720} />
  );
}
