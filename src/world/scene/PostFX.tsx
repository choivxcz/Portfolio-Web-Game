import { Bloom, EffectComposer, GodRays, N8AO, ToneMapping, Vignette } from "@react-three/postprocessing";
import { BlendFunction, Effect, EffectAttribute, LUT3DEffect, ToneMappingMode } from "postprocessing";
import { useEffect, useMemo } from "react";
import * as THREE from "three";
import { ENV } from "../config";
import { LIGHT } from "../lightState";
import { gradeLUT } from "./grade";

/**
 * Contrast-adaptive sharpening: boosts each pixel against its four neighbours, but
 * limits the overshoot to the local contrast so edges get crisper without halos.
 * It samples the rendered frame directly, so it runs first in the chain.
 */
class SharpenEffect extends Effect {
  constructor(strength: number) {
    super(
      "SharpenEffect",
      /* glsl */ `
uniform float strength;
void mainImage(const in vec4 inputColor, const in vec2 uv, out vec4 outputColor) {
  vec3 c = inputColor.rgb;
  vec3 n = texture2D(inputBuffer, uv + vec2(0.0, texelSize.y)).rgb;
  vec3 s = texture2D(inputBuffer, uv - vec2(0.0, texelSize.y)).rgb;
  vec3 e = texture2D(inputBuffer, uv + vec2(texelSize.x, 0.0)).rgb;
  vec3 w = texture2D(inputBuffer, uv - vec2(texelSize.x, 0.0)).rgb;
  vec3 mn = min(c, min(min(n, s), min(e, w)));
  vec3 mx = max(c, max(max(n, s), max(e, w)));
  vec3 sharp = c + (4.0 * c - n - s - e - w) * strength;
  vec3 room = (mx - mn) * 0.35;
  outputColor = vec4(max(clamp(sharp, mn - room, mx + room), 0.0), inputColor.a);
}`,
      {
        attributes: EffectAttribute.CONVOLUTION,
        blendFunction: BlendFunction.NORMAL,
        uniforms: new Map([["strength", new THREE.Uniform(strength)]]),
      },
    );
  }
}

interface PostFXProps {
  multisampling: number;
  bloom: boolean;
  vignette: boolean;
  sharpen: boolean;
  ao: boolean;
  /** Sun disc to trace light shafts from (null = no shafts). */
  shafts: THREE.Mesh | null;
}

export function PostFX({ multisampling, bloom, vignette, sharpen: sharpenOn, ao, shafts }: PostFXProps) {
  // fresh effect objects for each chain: the old composer disposes the ones it held
  const chain = `${bloom}${vignette}${sharpenOn}${ao}${!!shafts}`;
  const s = LIGHT.p.shafts;
  const sharpen = useMemo(() => new SharpenEffect(0.55), [chain]);
  // the time of day's colour grade, baked into a 3D LUT (grade.ts); tetrahedral = smooth hue ramps
  const grade = useMemo(() => new LUT3DEffect(gradeLUT(LIGHT.p.grade), { tetrahedralInterpolation: true }), [chain, LIGHT.p]);
  useEffect(() => () => grade.lut.dispose(), [grade]);
  return (
    // keyed so the effect chain is rebuilt cleanly when a toggle changes
    <EffectComposer key={chain} multisampling={multisampling}>
      {/* soft cool-blue contact shading in corners, under eaves and where things meet the ground */}
      {ao && <N8AO aoRadius={2.2} distanceFalloff={0.6} intensity={2.4} color="#25305e" halfRes quality="performance" />}
      {sharpenOn && <primitive object={sharpen} />}
      {/* light shafts through the trees when the sun is low */}
      {shafts && <GodRays sun={shafts} samples={48} density={0.95} decay={0.93} weight={0.32 * s} exposure={0.42} clampMax={1} blur />}
      {bloom && <Bloom mipmapBlur intensity={LIGHT.p.bloom} luminanceThreshold={ENV.post.bloomThreshold} luminanceSmoothing={0.22} radius={0.72} />}
      <ToneMapping mode={ToneMappingMode.NEUTRAL} />
      <primitive object={grade} />
      {vignette && <Vignette offset={0.42} darkness={0.2} />}
    </EffectComposer>
  );
}
