import * as THREE from "three";
import { CLOUD_GLSL, CLOUD_UNIFORMS } from "./clouds";

/**
 * Anime-style cel lighting for every MeshToonMaterial, patched into three's shaders once
 * at start-up (import this module before anything renders).
 *
 * - Crisp light/shade terminator instead of the soft 4-step ramp.
 * - Shade is lit by the sky alone (SkyLight.tsx), so it takes the sky's colour at every time of day.
 * - The sun's cast shadows go through the same terminator, so they get the same
 *   edge and the same sky-lit colour as surfaces turned away from the sun.
 * - Optional sunlit rim glow on silhouettes (`TOON_RIM` define, used on foliage).
 *
 * Per-material knobs (material.defines):
 *   TOON_SOFTNESS  width of the terminator in N·L units (default 0.045; terrain uses wider)
 *   TOON_RIM       enable the rim glow
 *   TOON_TRANSLUCENT  leaves: sunlight glows through when the camera looks toward the sun
 */

const LIGHTS_PARS = /* glsl */ `
varying vec3 vViewPosition;
${CLOUD_GLSL}

#ifndef TOON_SOFTNESS
#define TOON_SOFTNESS 0.045
#endif

// < 0 while shading non-directional lights; the sun loop sets it to its shadow factor
float toonShadow = -1.0;

struct ToonMaterial {
	vec3 diffuseColor;
};

void RE_Direct_Toon( const in IncidentLight directLight, const in vec3 geometryPosition, const in vec3 geometryNormal, const in vec3 geometryViewDir, const in vec3 geometryClearcoatNormal, const in ToonMaterial material, inout ReflectedLight reflectedLight ) {
	float dotNL = dot( geometryNormal, directLight.direction );
	float w = TOON_SOFTNESS + fwidth( dotNL ) * 0.75;
	float lit = smoothstep( -w, w, dotNL - 0.03 );
	vec3 irradiance;
	if ( toonShadow >= 0.0 ) {
		// sharpen the filtered shadow-map edge into a clean cel boundary; drifting cloud shade on top
		lit *= smoothstep( 0.3, 0.7, toonShadow ) * cloudShadow( cameraPosition + transpose( mat3( viewMatrix ) ) * geometryPosition );
		// the shaded side gets no sun at all: its colour comes from the sky probe (SkyLight.tsx)
		irradiance = lit * mix( 0.88, 1.0, saturate( dotNL ) ) * directLight.color;
	} else {
		// lanterns and other local lights: lit side only
		irradiance = lit * directLight.color;
	}
	toonShadow = -1.0;
	reflectedLight.directDiffuse += irradiance * BRDF_Lambert( material.diffuseColor );
}

void RE_IndirectDiffuse_Toon( const in vec3 irradiance, const in vec3 geometryPosition, const in vec3 geometryNormal, const in vec3 geometryViewDir, const in vec3 geometryClearcoatNormal, const in ToonMaterial material, inout ReflectedLight reflectedLight ) {
	reflectedLight.indirectDiffuse += irradiance * BRDF_Lambert( material.diffuseColor );
}

#define RE_Direct				RE_Direct_Toon
#define RE_IndirectDiffuse		RE_IndirectDiffuse_Toon
`;

const RIM = /* glsl */ `
#if defined( TOON_RIM ) && NUM_DIR_LIGHTS > 0
{
	float toonFres = 1.0 - saturate( dot( normal, normalize( -vViewPosition ) ) );
	float toonRim = smoothstep( 0.6, 0.74, toonFres );
	float toonSun = saturate( dot( normal, directionalLights[ 0 ].direction ) + 0.4 );
	outgoingLight += diffuseColor.rgb * directionalLights[ 0 ].color * toonRim * toonSun * 0.16;
}
#endif
#if defined( TOON_TRANSLUCENT ) && NUM_DIR_LIGHTS > 0
{
	// light passing through thin leaves: strongest looking straight into the sun,
	// tinted warm-yellow like sunlit foliage
	vec3 toonView = normalize( vViewPosition );
	float toonBack = clamp( dot( toonView, -directionalLights[ 0 ].direction ) * -1.0, 0.0, 1.0 );
	toonBack = toonBack * toonBack * toonBack;
	outgoingLight += diffuseColor.rgb * vec3( 1.15, 1.1, 0.6 ) * directionalLights[ 0 ].color * toonBack * 0.32;
}
#endif
`;

function patch() {
  const chunks = THREE.ShaderChunk as Record<string, string>;
  if (chunks.lights_fragment_begin_toon) return;

  // Copy of the light loop where the sun's shadow is handed to the toon shader separately
  // instead of being multiplied into the light colour.
  const SHADOW_LINE = /directLight\.color \*= \( directLight\.visible && receiveShadow \) \? (getShadow\( directionalShadowMap\[ i \][^;]*\)) : 1\.0;/;
  const begin = chunks.lights_fragment_begin;
  const dirStart = begin.indexOf("getDirectionalLightInfo( directionalLight, directLight );");
  if (dirStart < 0 || !SHADOW_LINE.test(begin)) {
    console.warn("toonShading: three.js light chunk changed; using stock toon lighting");
    return;
  }
  chunks.lights_fragment_begin_toon = begin
    .replace("getDirectionalLightInfo( directionalLight, directLight );", "getDirectionalLightInfo( directionalLight, directLight );\n\t\ttoonShadow = 1.0;")
    .replace(
      SHADOW_LINE,
      `\n\t\t#if UNROLLED_LOOP_INDEX == 1 && NUM_DIR_LIGHT_SHADOWS > 1
\t\ttoonShadow = 1.0; // the far cascade is a shadow-only light; the sun reads it (cascadeShadow)
\t\t#else
\t\ttoonShadow = ( directLight.visible && receiveShadow ) ? cascadeShadow( $1 ) : 1.0;
\t\t#endif\n`,
    );
  chunks.lights_toon_pars_fragment = LIGHTS_PARS;

  const toon = THREE.ShaderLib.toon;
  Object.assign(toon.uniforms, CLOUD_UNIFORMS); // shared objects: every toon material reads the same drift
  toon.fragmentShader = toon.fragmentShader
    .replace("#include <shadowmap_pars_fragment>", "#include <shadowmap_pars_fragment>\n" + SHADOW_CASCADE_GLSL)
    .replace("#include <lights_fragment_begin>", "#include <lights_fragment_begin_toon>")
    .replace(
      "vec3 outgoingLight = reflectedLight.directDiffuse + reflectedLight.indirectDiffuse + totalEmissiveRadiance;",
      `vec3 outgoingLight = reflectedLight.directDiffuse + reflectedLight.indirectDiffuse + totalEmissiveRadiance;\n${RIM}`,
    );
}

/**
 * Sun shadow with a far cascade: directional light 0 is the sun's sharp map around the explorer,
 * light 1 (World.tsx FarShadow, no light of its own) a coarse map of the whole view. Past the near
 * map's edge the far one takes over, blended over the last 8% so the seam doesn't show.
 * Include after <shadowmap_pars_fragment>.
 */
export const SHADOW_CASCADE_GLSL = /* glsl */ `
#if defined( USE_SHADOWMAP ) && NUM_DIR_LIGHT_SHADOWS > 1
// the far map, read with 4 plain taps: soft (PCSS) filtering there cost ~15% fps for detail nobody
// sees at 100 m+. High quality's PCSS turns maps into plain depth textures, other presets compare.
float farShadow( vec4 sc ) {
	sc.xyz /= sc.w;
	sc.z += directionalLightShadows[ 1 ].shadowBias;
	if ( any( lessThan( sc.xy, vec2( 0.0 ) ) ) || any( greaterThan( sc.xyz, vec3( 1.0 ) ) ) ) return 1.0;
	vec2 d = 0.5 / directionalLightShadows[ 1 ].shadowMapSize;
	float s = 0.0;
	for ( int k = 0; k < 4; k ++ ) {
		vec2 uv = sc.xy + vec2( k == 1 || k == 3 ? d.x : -d.x, k >= 2 ? d.y : -d.y );
	#if defined( SHADOWMAP_TYPE_PCF )
		s += texture( directionalShadowMap[ 1 ], vec3( uv, sc.z ) );
	#else
		s += step( sc.z, texture2D( directionalShadowMap[ 1 ], uv ).r );
	#endif
	}
	return s * 0.25;
}
#endif
float cascadeShadow( float nearShadow ) {
#if defined( USE_SHADOWMAP ) && NUM_DIR_LIGHT_SHADOWS > 1
	vec2 c = vDirectionalShadowCoord[ 0 ].xy;
	float toFar = smoothstep( 0.42, 0.5, max( abs( c.x - 0.5 ), abs( c.y - 0.5 ) ) );
	if ( toFar > 0.0 ) {
		nearShadow = mix( nearShadow, farShadow( vDirectionalShadowCoord[ 1 ] ), toFar );
	}
#endif
	return nearShadow;
}
// the sun's shadow alone (not lanterns), cascaded: for hand-written lit shaders
float sunShadow() {
#if defined( USE_SHADOWMAP ) && NUM_DIR_LIGHT_SHADOWS > 0
	DirectionalLightShadow s = directionalLightShadows[ 0 ];
	return cascadeShadow( getShadow( directionalShadowMap[ 0 ], s.shadowMapSize, s.shadowIntensity, s.shadowBias, s.shadowRadius, vDirectionalShadowCoord[ 0 ] ) );
#else
	return 1.0;
#endif
}
`;

patch();

/** Let sunlight glow through a toon material when it is back-lit (thin leaves). */
export function withTranslucency<T extends THREE.Material>(m: T): T {
  m.defines = { ...(m.defines ?? {}), TOON_TRANSLUCENT: "" };
  return m;
}

/** Widen the light/shade terminator (0.045 is crisp cel; ~0.45 reads as soft painted light). */
export function withSoftness<T extends THREE.Material>(m: T, width: number): T {
  m.defines = { ...(m.defines ?? {}), TOON_SOFTNESS: width.toFixed(3) };
  return m;
}

/** Turn on the sunlit rim glow for a toon material. */
export function withRim<T extends THREE.Material>(m: T): T {
  m.defines = { ...(m.defines ?? {}), TOON_RIM: "" };
  return m;
}
