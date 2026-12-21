/**
 * LUDUS-HARNESS v8.15 — Universal Cinematic 2.5D Pixel-Noir Three.js WebGL2 Runtime Kit
 * (`design_v2/runtime/ludus_cinematic_25d_three_kit.js`)
 *
 * 100% game-agnostic, zero-CDN, dependency-injected Three.js WebGL2 runtime kit encoding:
 *   1. `parseLudusActorGlb` + `createPixelNoir3DActor` (`ludus.actor_glb.v1` hardware-skinned
 *      3D actors with 64-slot O(1) outfit palette remapping, array+map `frame_flags` normalization,
 *      4-band fwidth painterly lighting, 96-TPM headSafeMask cloth micro-weave, 70/30 noir AO,
 *      rain cloth wetness darkening + clearcoat, 1.5px directional rim + Sel-Out anchor).
 *   2. `createSkinned3DGhostTrail` (`vfxDt`-decoupled pooled DataTexture frozen bone-matrix
 *      afterimage trail with premultiplied luminescent blending — zero geometry cloning).
 *   3. `createPlanarWetGround` (Half-HD planar mirror RenderTarget + seamless periodic 256x256
 *      RGBA FBM puddle/grain/oil noise + animated raindrop ripple normals + A/B reflection toggle).
 *   4. `createCinematic25DPostPipeline` (HDR HalfFloat RT + DepthTexture, Beer-Lambert volumetric
 *      light shafts with playable transmittance >= 0.80, creamy far/near bokeh DoF, dual bloom +
 *      film halation, 3-layer peripheral lens raindrops, Depth-Jump Suppressed CAS + sub-pixel
 *      silhouette AA, and Troy Sobotka AgX Punchy tone mapping with chromatic noir shadow floor).
 *   5. `createCoupledWeatherController` (Day/Dusk/Night-Rain/Storm state machine coupling rain,
 *      puddle wetness, lens droplets, shelter-aware actor wetness, and lightning flashes).
 *   6. `createCinematic25DCameraRig`, `createAlwaysLandscapeDpadRig` (90-deg auto-rotated portrait
 *      stage + un-inverted 8-way D-pad + `probeDpadDirections()` telemetry), and
 *      `createNativeHdGpuGovernor` (Retina/mobile DPR + zoom lock).
 */

export const LUDUS_CINEMATIC_25D_KIT_VERSION = '8.16.0';
export const MAX_ACTOR_3D_MATERIALS = 64;
export const MAX_DYNAMIC_LIGHTS = 8;

// ---------------------------------------------------------------------------
// 1. `ludus.actor_glb.v1` Metadata & Flag Normalization (handles string[] AND object!)
// ---------------------------------------------------------------------------
function parseJsonExtra(val) {
  if (!val) return null;
  if (typeof val === 'string') {
    try {
      return JSON.parse(val);
    } catch {
      return null;
    }
  }
  return typeof val === 'object' ? val : null;
}

export function normalizeFlagSet(rawFlags, outSet = new Set()) {
  if (!rawFlags) return outSet;
  if (Array.isArray(rawFlags)) {
    for (let i = 0; i < rawFlags.length; i++) {
      const k = rawFlags[i];
      if (k) outSet.add(String(k));
    }
  } else if (typeof rawFlags === 'object') {
    for (const [k, v] of Object.entries(rawFlags)) {
      if (v) outSet.add(String(k));
    }
  } else if (typeof rawFlags === 'string') {
    for (const tok of rawFlags.split(',')) {
      const t = tok.trim();
      if (t) outSet.add(t);
    }
  }
  return outSet;
}

export function parseLudusActorGlb(gltf) {
  let actorMeta = null;
  const searchObj = (obj) => {
    if (!obj || actorMeta) return;
    const ud = obj.userData || obj.extras || null;
    if (ud && ud.ludus_actor_glb) {
      const parsed = parseJsonExtra(ud.ludus_actor_glb);
      if (parsed && parsed.schema === 'ludus.actor_glb.v1') {
        actorMeta = parsed;
      }
    }
  };
  if (gltf?.scene) {
    gltf.scene.traverse(searchObj);
  }
  if (!actorMeta && gltf?.userData) searchObj({ userData: gltf.userData });
  return actorMeta;
}

function parseMeshMeta(mesh) {
  const ud = mesh?.userData || null;
  if (ud && ud.ludus_mesh_meta) {
    const parsed = parseJsonExtra(ud.ludus_mesh_meta);
    if (parsed && typeof parsed === 'object') return parsed;
  }
  const name = String(mesh?.name || '');
  if (name === 'actor_core' || name.startsWith('actor_core.')) return { kind: 'core' };
  if (name.startsWith('outfit__')) {
    return { kind: 'outfit', garment_id: name.slice('outfit__'.length).split('.')[0] };
  }
  if (name.startsWith('flag__')) return { kind: 'flag' };
  return { kind: 'core' };
}

// ---------------------------------------------------------------------------
// 2. Hybrid 3D Pixel-Noir Hardware-Skinned Actor (`createPixelNoir3DActor`)
// ---------------------------------------------------------------------------
const ACTOR_3D_VS = /* glsl */ `
  out vec2 vUv;
  out vec3 vWorldPos;
  out vec3 vWorldNormal;
  out float vLocalY;
  out vec3 vObjPos;

  #include <skinning_pars_vertex>

  void main() {
    vUv = uv;
    vObjPos = position;
    #include <beginnormal_vertex>
    #include <skinbase_vertex>
    #include <skinnormal_vertex>
    #include <begin_vertex>
    #include <skinning_vertex>

    vLocalY = transformed.y;
    vec4 wp = modelMatrix * vec4(transformed, 1.0);
    vWorldPos = wp.xyz;
    vWorldNormal = normalize(mat3(modelMatrix) * objectNormal);
    gl_Position = projectionMatrix * viewMatrix * wp;
  }
`;

const ACTOR_3D_FS = /* glsl */ `
  precision highp float;

  in vec2 vUv;
  in vec3 vWorldPos;
  in vec3 vWorldNormal;
  in float vLocalY;
  in vec3 vObjPos;

  uniform vec4 uMatBaseRough[${MAX_ACTOR_3D_MATERIALS}];
  uniform vec4 uMatEmiMetal[${MAX_ACTOR_3D_MATERIALS}];
  uniform float uMatPorosity[${MAX_ACTOR_3D_MATERIALS}];
  uniform float uActorRestHeight;

  uniform float uFlash;
  uniform vec3 uFlashColor;
  uniform float uEmissiveBoost;
  uniform float uOpacity;
  uniform float uReflectPass;
  uniform float uClipY;

  uniform vec3 uCamPos;
  uniform vec3 uAmbientSky;
  uniform vec3 uAmbientGround;
  uniform vec3 uSunDir;
  uniform vec3 uSunColor;
  uniform float uSunIntensity;
  uniform float uActorWetness;

  uniform int uLightCount;
  uniform vec4 uLightPosRad[${MAX_DYNAMIC_LIGHTS}];
  uniform vec4 uLightColInt[${MAX_DYNAMIC_LIGHTS}];

  out vec4 fragColor;

  float smoothStepped4Band(float x) {
    float s = clamp(x, 0.0, 1.0) * 3.0;
    float baseBand = floor(s);
    float bandFrac = s - baseBand;
    float fw = clamp(fwidth(s), 0.04, 0.45);
    float smoothFrac = smoothstep(0.5 - fw, 0.5 + fw, bandFrac);
    return clamp((baseBand + smoothFrac) / 3.0, 0.0, 1.0);
  }

  float stylizedSpec2Band(float ndh, float rough) {
    float sharpness = mix(96.0, 18.0, rough);
    float lobe = pow(max(ndh, 0.0), sharpness);
    float fw = clamp(fwidth(lobe), 0.03, 0.25);
    float b1 = smoothstep(0.34 - fw, 0.34 + fw, lobe) * 0.36;
    float b2 = smoothstep(0.74 - fw, 0.74 + fw, lobe) * 0.64;
    return (b1 + b2) * (1.0 - rough * 0.78);
  }

  void main() {
    if (uReflectPass > 0.5 && vWorldPos.y < uClipY) discard;
    if (uOpacity < 0.05) discard;

    int matIdx = int(clamp(floor(vUv.x * ${MAX_ACTOR_3D_MATERIALS}.0), 0.0, ${MAX_ACTOR_3D_MATERIALS - 1}.0));
    vec4 baseRough = uMatBaseRough[matIdx];
    vec4 emiMetal = uMatEmiMetal[matIdx];
    float rawPorosity = clamp(uMatPorosity[matIdx], 0.0, 1.0);

    vec3 albedo = baseRough.rgb;
    float baseRoughness = clamp(baseRough.a, 0.08, 0.98);
    vec3 emission = emiMetal.rgb;
    float metalMask = clamp(emiMetal.a, 0.0, 1.0);

    vec3 N = normalize(vWorldNormal);
    if (!gl_FrontFacing) N = -N;
    vec3 V = normalize(uCamPos - vWorldPos);
    float ndv = clamp(dot(N, V), 0.001, 1.0);
    float fresnel = pow(1.0 - ndv, 2.2);
    float clearcoatFresnel = 0.04 + 0.96 * pow(1.0 - ndv, 4.0);
    float rimEdge = uReflectPass < 0.5 ? smoothstep(0.46, 0.90, pow(1.0 - ndv, 3.4)) : 0.0;

    float normY = clamp(vLocalY / max(uActorRestHeight, 0.5), 0.0, 1.2);
    float bindNormY = clamp(vObjPos.y / max(uActorRestHeight, 0.5), 0.0, 1.2);

    // 96-TPM bind-pose cloth micro-weave (strictly suppressed on head/face normY >= 0.84 & metals)
    vec3 vox96 = floor(vObjPos * 96.0);
    vec3 p3 = fract(vox96 * vec3(0.1031, 0.1030, 0.0973));
    p3 += dot(p3, p3.yzx + 33.33);
    float weaveHash = fract((p3.x + p3.y) * p3.z);
    float twill = mod(vox96.x + vox96.y + vox96.z, 2.0) * 2.0 - 1.0;
    float clothTexel = clamp(mix(weaveHash * 2.0 - 1.0, twill, 0.35), -1.0, 1.0);
    float headSafeMask = 1.0 - smoothstep(0.72, 0.84, max(normY, bindNormY));
    float clothWeaveWeight = rawPorosity * (1.0 - metalMask) * headSafeMask;
    albedo *= (1.0 + 0.045 * clothTexel * clothWeaveWeight);
    baseRoughness = clamp(baseRoughness + 0.05 * clothTexel * clothWeaveWeight, 0.08, 0.98);

    float wet = clamp(uActorWetness, 0.0, 1.0);
    albedo *= (1.0 - 0.18 * wet * rawPorosity * (1.0 - metalMask));

    float upperBodyMask = smoothstep(0.40, 0.78, normY);
    float wetFilmMask = wet * smoothstep(0.05, 0.72, N.y);
    float shoulderWetMask = wetFilmMask * (0.45 + 0.55 * upperBodyMask);
    float effRough = mix(baseRoughness, 0.12, shoulderWetMask * 0.78);

    float hemi = clamp(N.y * 0.5 + 0.5, 0.0, 1.0);
    float verticalAo = mix(0.56, 1.0, smoothstep(0.0, 0.58, normY));
    float creaseAo = mix(0.76, 1.0, smoothstep(-0.45, 0.35, N.y));
    vec3 ambient = mix(uAmbientGround * 0.42, uAmbientSky * 0.52, hemi) * verticalAo * creaseAo;

    vec3 diffuseAccum = vec3(0.0);
    vec3 rimAccum = vec3(0.0);
    vec3 specAccum = vec3(0.0);
    vec3 bounceAccum = vec3(0.0);

    vec3 F0 = mix(vec3(0.04), max(albedo, vec3(0.22)), metalMask);
    float groundBounceMask = smoothstep(1.15, 0.0, vWorldPos.y) * smoothstep(0.35, -0.55, N.y);
    float wetSpecBoost = mix(0.28, 1.75, wet);
    float rough2 = effRough * effRough;
    float alpha2 = max(rough2 * rough2, 0.0025);

    vec3 reflDir = reflect(-V, N);
    specAccum +=
      mix(uAmbientGround * 1.55, uAmbientSky * 2.15, smoothstep(-0.35, 0.65, reflDir.y))
      * F0 * metalMask * (0.38 + 0.62 * fresnel) * 0.50;

    if (uSunIntensity > 0.01) {
      vec3 sL = normalize(uSunDir);
      float sNdl = clamp((dot(N, sL) + 0.14) / 1.14, 0.0, 1.0);
      diffuseAccum += uSunColor * uSunIntensity * mix(sNdl, smoothStepped4Band(sNdl), 0.72) * 0.62;
      vec3 sH = normalize(sL + V);
      float sNdh = max(dot(N, sH), 0.0);
      float sDenom = sNdh * sNdh * (alpha2 - 1.0) + 1.0;
      float sD = alpha2 / (3.14159265 * sDenom * sDenom);
      vec3 sF = F0 + (1.0 - F0) * pow(1.0 - max(dot(sH, V), 0.0), 5.0);
      float sCoat = (pow(sNdh, 132.0) + pow(sNdh, 38.0) * 0.10) * clearcoatFresnel * wetFilmMask;
      specAccum += uSunColor * uSunIntensity * (sD * sF * 0.24 * metalMask + vec3(stylizedSpec2Band(sNdh, effRough) * 0.09 * (1.0 - metalMask)) + vec3(sCoat * 0.26));
      float sRimDir = smoothstep(-0.05, 0.55, dot(N.xy, normalize(sL.xy + vec2(1e-4))));
      rimAccum += uSunColor * uSunIntensity * rimEdge * sRimDir * (0.18 + 0.30 * wetFilmMask) * 0.32;
    }

    for (int i = 0; i < ${MAX_DYNAMIC_LIGHTS}; i++) {
      if (i >= uLightCount) break;
      vec3 lPos = uLightPosRad[i].xyz;
      float lRad = max(uLightPosRad[i].w, 0.1);
      vec3 lCol = uLightColInt[i].rgb;
      float lInt = uLightColInt[i].w;
      vec3 toL = lPos - vWorldPos;
      float dist = length(toL);
      vec3 L = toL / max(dist, 1e-4);
      float dNorm = clamp(1.0 - dist / lRad, 0.0, 1.0);
      float atten = (dNorm * dNorm) / (1.0 + 0.14 * dist * dist);

      float ndl = clamp((dot(N, L) + 0.16) / 1.16, 0.0, 1.0);
      float ndlStepped = mix(ndl, smoothStepped4Band(ndl), 0.72);
      float frontWeight = smoothstep(-0.45, 0.35, L.z);
      diffuseAccum += lCol * lInt * atten * ndlStepped * mix(0.11, 0.34, frontWeight);

      vec3 H = normalize(L + V);
      float ndh = max(dot(N, H), 0.0);
      float denom = ndh * ndh * (alpha2 - 1.0) + 1.0;
      float ggxD = alpha2 / (3.14159265 * denom * denom);
      vec3 fresnelF = F0 + (1.0 - F0) * pow(1.0 - max(dot(H, V), 0.0), 5.0);
      float rainCoatLobe = (pow(ndh, 152.0) * 0.26 + pow(ndh, 44.0) * 0.06 * upperBodyMask) * clearcoatFresnel * wetSpecBoost * shoulderWetMask;
      specAccum += lCol * lInt * atten * (ggxD * fresnelF * 0.30 * metalMask + vec3(stylizedSpec2Band(ndh, effRough) * 0.10 * (1.0 - metalMask)) + vec3(rainCoatLobe));
      bounceAccum += lCol * lInt * atten * groundBounceMask * 0.07;

      float lSideCatch = smoothstep(-0.04, 0.58, dot(N.xy, normalize(L.xy + vec2(1e-4))));
      rimAccum += lCol * lInt * atten * rimEdge * lSideCatch * mix(0.95, 2.15, smoothstep(0.15, -0.75, L.z)) * (0.55 + 0.36 * wetFilmMask);
    }

    float diffLum = dot(diffuseAccum, vec3(0.2126, 0.7152, 0.0722));
    if (diffLum > 1e-4) diffuseAccum *= (diffLum / (1.0 + diffLum * 0.65)) / diffLum;
    float rimLum = dot(rimAccum, vec3(0.2126, 0.7152, 0.0722));
    if (rimLum > 1e-4) rimAccum *= (rimLum / (1.0 + rimLum * 0.80)) / rimLum;
    float specLum = dot(specAccum, vec3(0.2126, 0.7152, 0.0722));
    if (specLum > 1e-4) specAccum *= (specLum / (1.0 + specLum * 0.60)) / specLum;

    float dynamicRimEnergy = dot(rimAccum, vec3(0.2126, 0.7152, 0.0722));
    float keyLum = dot(diffuseAccum, vec3(0.2126, 0.7152, 0.0722));
    float litSideGate = clamp(dynamicRimEnergy * 1.8 + keyLum * 1.25, 0.0, 1.0);
    vec3 skyRimTint = mix(vec3(0.30, 0.76, 0.96), max(uAmbientSky * 2.15, vec3(0.12, 0.28, 0.38)), 0.48);
    vec3 streetRimTint = mix(vec3(0.96, 0.62, 0.28), max(uAmbientGround * 2.4, vec3(0.26, 0.16, 0.09)), 0.40);
    vec3 dualToneRim = (skyRimTint * smoothstep(-0.08, 0.78, N.y) * (0.26 + 0.32 * shoulderWetMask) + streetRimTint * pow(abs(N.x), 1.25) * 0.18) * rimEdge * litSideGate;
    vec3 totalRim = rimAccum + dualToneRim;

    vec3 shadowHueShift = mix(vec3(0.76, 0.84, 0.98), vec3(1.0), clamp(keyLum * 1.85, 0.0, 1.0));
    vec3 diffuseAlbedo = albedo * (1.0 - 0.32 * metalMask);
    float unlitGrazing = rimEdge * (1.0 - clamp(dynamicRimEnergy * 1.4, 0.0, 1.0));
    diffuseAlbedo *= mix(1.0, 0.66, unlitGrazing);

    vec3 litColor = diffuseAlbedo * ((ambient * shadowHueShift) + diffuseAccum + bounceAccum)
      + specAccum + totalRim * (0.30 + albedo * 0.56) + emission * (2.4 * uEmissiveBoost);

    vec3 alleyFogFloor = max(uAmbientSky * 0.36, vec3(0.015, 0.026, 0.036));
    litColor = mix(litColor, alleyFogFloor, 0.05);

    float flashAmt = clamp(uFlash, 0.0, 1.0);
    litColor = mix(litColor, litColor * 0.68 + uFlashColor * (0.55 + 0.75 * rimEdge), flashAmt * 0.56);
    fragColor = vec4(litColor, uOpacity);
  }
`;

export function createPixelNoir3DActor(THREE, SkeletonUtils, gltf, options = {}) {
  const meta = parseLudusActorGlb(gltf) || {
    schema: 'ludus.actor_glb.v1',
    name: options.name || 'actor',
    default_outfit: 'default',
    rest_height_m: 1.8,
    materials: [],
    outfits: {},
    clips: {},
  };

  const matBaseRough = Array.from({ length: MAX_ACTOR_3D_MATERIALS }, () => new THREE.Vector4(0.45, 0.48, 0.54, 0.55));
  const matEmiMetal = Array.from({ length: MAX_ACTOR_3D_MATERIALS }, () => new THREE.Vector4(0, 0, 0, 0));
  const matPorosity = new Float32Array(MAX_ACTOR_3D_MATERIALS).fill(0.5);
  const lightPosRad = Array.from({ length: MAX_DYNAMIC_LIGHTS }, () => new THREE.Vector4(0, 3, 2, 10));
  const lightColInt = Array.from({ length: MAX_DYNAMIC_LIGHTS }, () => new THREE.Vector4(1, 0.9, 0.75, 0));

  const material = new THREE.ShaderMaterial({
    glslVersion: THREE.GLSL3,
    vertexShader: ACTOR_3D_VS,
    fragmentShader: ACTOR_3D_FS,
    side: THREE.DoubleSide,
    transparent: false,
    depthWrite: true,
    depthTest: true,
    uniforms: {
      uMatBaseRough: { value: matBaseRough },
      uMatEmiMetal: { value: matEmiMetal },
      uMatPorosity: { value: matPorosity },
      uActorRestHeight: { value: Number(meta.rest_height_m) || 1.8 },
      uFlash: { value: 0 },
      uFlashColor: { value: new THREE.Color(1, 1, 1) },
      uEmissiveBoost: { value: 1.0 },
      uOpacity: { value: 1.0 },
      uReflectPass: { value: 0.0 },
      uClipY: { value: 0.0 },
      uCamPos: { value: new THREE.Vector3(0, 2.0, 10.0) },
      uAmbientSky: { value: new THREE.Color(0.24, 0.36, 0.48) },
      uAmbientGround: { value: new THREE.Color(0.14, 0.16, 0.22) },
      uSunDir: { value: new THREE.Vector3(0.4, 0.8, 0.5).normalize() },
      uSunColor: { value: new THREE.Color(0.75, 0.85, 1.0) },
      uSunIntensity: { value: 0.65 },
      uActorWetness: { value: 0.5 },
      uLightCount: { value: 0 },
      uLightPosRad: { value: lightPosRad },
      uLightColInt: { value: lightColInt },
    },
  });

  const group = new THREE.Group();
  const cloned = SkeletonUtils.clone(gltf.scene);
  const facingYawRad = ((options.facingYawDeg ?? 68) * Math.PI) / 180;
  cloned.rotation.set(0, facingYawRad, 0);
  group.add(cloned);

  const meshBindings = [];
  let totalTriangles = 0;
  cloned.traverse((obj) => {
    if (obj.isMesh) {
      obj.material = material;
      obj.frustumCulled = false;
      const geo = obj.geometry;
      const triCount = geo
        ? (geo.index ? Math.floor(geo.index.count / 3) : Math.floor((geo.attributes.position?.count || 0) / 3))
        : 0;
      totalTriangles += triCount;
      meshBindings.push({ mesh: obj, meta: parseMeshMeta(obj), triCount });
    }
  });

  const mixer = new THREE.AnimationMixer(cloned);
  const actions = new Map();
  for (const clip of gltf.animations || []) {
    if (!clip?.name) continue;
    const act = mixer.clipAction(clip);
    const clipMeta = meta.clips?.[clip.name];
    const shouldLoop = clipMeta ? Boolean(clipMeta.loop) : (clip.name === 'idle' || clip.name === 'walk' || clip.name === 'run');
    act.setLoop(shouldLoop ? THREE.LoopRepeat : THREE.LoopOnce, shouldLoop ? Infinity : 1);
    act.clampWhenFinished = !shouldLoop;
    actions.set(clip.name, act);
  }

  let facing = 1;
  let activeOutfitId = options.outfitId || meta.default_outfit || Object.keys(meta.outfits || {})[0] || '';
  let activeClipName = '';
  let activeAction = null;
  let activeFrameIdx = 0;
  let flashTimer = 0;
  const flagScratch = new Set();

  function updateVisibility(clipName, frameIdx) {
    const outfitDef = activeOutfitId ? meta.outfits?.[activeOutfitId] : null;
    const outfitSlots = outfitDef?.slots || {};
    flagScratch.clear();
    normalizeFlagSet(outfitDef?.flags, flagScratch);

    const clipMeta = meta.clips?.[clipName];
    if (clipMeta && Array.isArray(clipMeta.frame_flags) && clipMeta.frame_flags.length > 0) {
      const fIdx = Math.max(0, Math.min(clipMeta.frame_flags.length - 1, frameIdx));
      normalizeFlagSet(clipMeta.frame_flags[fIdx], flagScratch);
    } else if (clipName === 'shoot') {
      flagScratch.add('weapon_ranged');
    } else if (['combo1', 'combo2', 'combo3', 'attack', 'slash', 'parry'].includes(clipName)) {
      flagScratch.add('weapon_melee');
    }

    const matchesOutfit = (m) => {
      if (!m.garment_id) return true;
      if (m.slot_group && Object.prototype.hasOwnProperty.call(outfitSlots, m.slot_group)) {
        return outfitSlots[m.slot_group] === m.garment_id;
      }
      const vals = Object.values(outfitSlots);
      return vals.length === 0 || vals.includes(m.garment_id);
    };

    for (let i = 0; i < meshBindings.length; i++) {
      const b = meshBindings[i];
      const m = b.meta;
      if (m.kind === 'core') {
        b.mesh.visible = true;
      } else if (m.kind === 'outfit') {
        b.mesh.visible = matchesOutfit(m);
      } else {
        let vis = matchesOutfit(m);
        if (vis && m.visible_when) {
          const req = normalizeFlagSet(m.visible_when, new Set());
          if (req.size > 0) {
            vis = [...req].some((fl) => flagScratch.has(fl));
          }
        }
        if (vis && m.hidden_when) {
          const hid = normalizeFlagSet(m.hidden_when, new Set());
          if (hid.size > 0 && [...hid].some((fl) => flagScratch.has(fl))) {
            vis = false;
          }
        }
        b.mesh.visible = vis;
      }
    }
  }

  function setOutfit(outfitId) {
    const resolved = (outfitId && meta.outfits?.[outfitId])
      ? outfitId
      : (meta.default_outfit || Object.keys(meta.outfits || {})[0] || '');
    activeOutfitId = resolved;
    const outfitDef = resolved ? meta.outfits?.[resolved] : null;
    const matByKey = new Map();
    for (const m of meta.materials || []) matByKey.set(m.key, m);
    for (const m of meta.materials || []) {
      if (m.id < 0 || m.id >= MAX_ACTOR_3D_MATERIALS) continue;
      const remapKey = outfitDef?.material_remaps?.[m.key];
      const src = (remapKey && matByKey.get(remapKey)) || m;
      const base = src.base_linear || [0.5, 0.5, 0.5];
      const emi = src.emissive_linear || [0, 0, 0];
      const es = Number(src.emissive_strength ?? 0);
      matBaseRough[m.id].set(base[0], base[1], base[2], Number(src.roughness ?? 0.6));
      matEmiMetal[m.id].set(emi[0] * es, emi[1] * es, emi[2] * es, Number(src.metallic ?? 0));
      matPorosity[m.id] = Number(src.porosity ?? 0.5);
    }
    updateVisibility(activeClipName || 'idle', activeFrameIdx);
  }

  function resolveClip(name) {
    if (actions.has(name)) return name;
    const fallbacks = {
      attack: ['combo1', 'slash', 'idle'],
      slash: ['combo1', 'attack', 'idle'],
      combo2: ['combo1', 'idle'],
      combo3: ['combo1', 'idle'],
      walk: ['run', 'idle'],
      run: ['walk', 'idle'],
      stagger: ['hit', 'idle'],
    }[name] || ['idle'];
    for (const alt of fallbacks) if (actions.has(alt)) return alt;
    const first = actions.keys().next();
    return first.done ? '' : first.value;
  }

  function setAnimation(clipName, timeSec = 0, frameIdx = undefined) {
    const resolved = resolveClip(clipName);
    if (resolved && resolved !== activeClipName) {
      if (activeAction) activeAction.stop();
      activeAction = actions.get(resolved) || null;
      activeClipName = resolved;
      if (activeAction) {
        activeAction.reset();
        activeAction.enabled = true;
        activeAction.setEffectiveWeight(1.0);
        activeAction.play();
      }
    }
    let resolvedFrameIdx = frameIdx;
    if (resolvedFrameIdx === undefined) {
      const clipMeta = meta.clips?.[activeClipName];
      const flagArr = Array.isArray(clipMeta?.frame_flags) ? clipMeta.frame_flags : null;
      const fps = Number(clipMeta?.fps || 12);
      if (flagArr && flagArr.length > 0) {
        const rawIdx = Math.floor(Math.max(0, timeSec) * fps);
        const shouldLoop = clipMeta ? Boolean(clipMeta.loop) : (activeClipName === 'idle' || activeClipName === 'walk' || activeClipName === 'run');
        resolvedFrameIdx = shouldLoop ? (rawIdx % flagArr.length) : Math.min(flagArr.length - 1, rawIdx);
      } else {
        resolvedFrameIdx = 0;
      }
    }
    activeFrameIdx = resolvedFrameIdx;
    if (activeAction) {
      const clipObj = activeAction.getClip();
      const dur = Math.max(1e-4, clipObj.duration);
      const isLoop = activeAction.loop === THREE.LoopRepeat;
      activeAction.time = isLoop ? (((timeSec % dur) + dur) % dur) : Math.max(0, Math.min(dur - 1e-4, timeSec));
      mixer.update(0);
    }
    updateVisibility(resolved || clipName, resolvedFrameIdx);
  }

  function captureGhostSnapshot(reuseBoneTex = null) {
    group.updateMatrixWorld(true);
    let sharedSkeleton = null;
    const parts = [];
    for (let i = 0; i < meshBindings.length; i++) {
      const b = meshBindings[i];
      if (!b.mesh.visible) continue;
      if (b.meta.kind === 'flag') {
        const vw = normalizeFlagSet(b.meta.visible_when, new Set());
        if ([...vw].some((fl) => fl.startsWith('smear_') || fl === 'muzzle_flash')) continue;
      }
      const isSkinned = Boolean(b.mesh.isSkinnedMesh && b.mesh.skeleton);
      if (isSkinned && !sharedSkeleton) sharedSkeleton = b.mesh.skeleton;
      parts.push({
        geometry: b.mesh.geometry,
        isSkinned,
        bindMatrix: isSkinned ? b.mesh.bindMatrix.clone() : new THREE.Matrix4(),
        rigidWorldMatrix: b.mesh.matrixWorld.clone(),
      });
    }
    if (parts.length === 0) return null;
    let boneTex = null;
    if (sharedSkeleton) {
      if (!sharedSkeleton.boneTexture) sharedSkeleton.computeBoneTexture();
      sharedSkeleton.update();
      const src = sharedSkeleton.boneMatrices;
      const texSize = sharedSkeleton.boneTexture.image.width;
      if (reuseBoneTex && reuseBoneTex.image.width === texSize && reuseBoneTex.image.data.length === src.length) {
        reuseBoneTex.image.data.set(src);
        reuseBoneTex.needsUpdate = true;
        boneTex = reuseBoneTex;
      } else {
        const copy = new Float32Array(src.length);
        copy.set(src);
        boneTex = new THREE.DataTexture(copy, texSize, texSize, THREE.RGBAFormat, THREE.FloatType);
        boneTex.minFilter = THREE.NearestFilter;
        boneTex.magFilter = THREE.NearestFilter;
        boneTex.generateMipmaps = false;
        boneTex.needsUpdate = true;
      }
    }
    return { parts, boneTex };
  }

  setOutfit(activeOutfitId);
  setAnimation('idle', 0, 0);

  return {
    group,
    material,
    meta,
    totalTriangles,
    get activeOutfitId() { return activeOutfitId; },
    get facing() { return facing; },
    setFacing(dir) {
      facing = dir >= 0 ? 1 : -1;
      cloned.rotation.y = facing * facingYawRad;
    },
    setOutfit,
    setAnimation,
    setWetness(w) { material.uniforms.uActorWetness.value = Math.max(0, Math.min(1, w)); },
    setReflectPass(enabled, clipY = 0) {
      material.uniforms.uReflectPass.value = enabled ? 1.0 : 0.0;
      material.uniforms.uClipY.value = clipY;
    },
    triggerFlash(colorHex = 0xffffff, duration = 0.09) {
      material.uniforms.uFlashColor.value.set(colorHex);
      flashTimer = Math.max(flashTimer, duration);
      material.uniforms.uFlash.value = 1.0;
    },
    updateLighting({ camPos, ambientSky, ambientGround, sunDir, sunColor, sunIntensity, lights = [] }, vfxDt = 0) {
      if (camPos) material.uniforms.uCamPos.value.copy(camPos);
      if (ambientSky) material.uniforms.uAmbientSky.value.copy(ambientSky);
      if (ambientGround) material.uniforms.uAmbientGround.value.copy(ambientGround);
      if (sunDir) material.uniforms.uSunDir.value.copy(sunDir).normalize();
      if (sunColor) material.uniforms.uSunColor.value.copy(sunColor);
      if (sunIntensity !== undefined) material.uniforms.uSunIntensity.value = sunIntensity;
      const n = Math.min(MAX_DYNAMIC_LIGHTS, lights.length);
      material.uniforms.uLightCount.value = n;
      for (let i = 0; i < n; i++) {
        const l = lights[i];
        lightPosRad[i].set(l.x, l.y, l.z, l.radius ?? 10);
        lightColInt[i].set(l.r ?? 1, l.g ?? 0.9, l.b ?? 0.75, l.intensity ?? 1.5);
      }
      if (flashTimer > 0 && vfxDt > 0) {
        flashTimer = Math.max(0, flashTimer - vfxDt);
        material.uniforms.uFlash.value = Math.min(1, flashTimer / 0.09);
      }
    },
    captureGhostSnapshot,
  };
}

// ---------------------------------------------------------------------------
// 3. Frozen 3D Bone-Matrix Snapshot Ghost Trail (`createSkinned3DGhostTrail`)
// ---------------------------------------------------------------------------
const GHOST_3D_VS = /* glsl */ `
  in vec4 skinIndex;
  in vec4 skinWeight;
  uniform highp sampler2D uGhostBoneTex;
  uniform mat4 uBindMatrix;
  uniform mat4 uRigidWorldMatrix;
  uniform float uIsSkinned;
  uniform vec3 uWorldOffset;
  out vec3 vWorldPos;
  out vec3 vWorldNormal;
  out vec3 vObjPos;

  mat4 getGhostBoneMatrix(const in float idx) {
    int size = textureSize(uGhostBoneTex, 0).x;
    int j = int(idx) * 4;
    int x = j % size;
    int y = j / size;
    return mat4(
      texelFetch(uGhostBoneTex, ivec2(x, y), 0),
      texelFetch(uGhostBoneTex, ivec2(x + 1, y), 0),
      texelFetch(uGhostBoneTex, ivec2(x + 2, y), 0),
      texelFetch(uGhostBoneTex, ivec2(x + 3, y), 0)
    );
  }

  void main() {
    vObjPos = position;
    vec3 wp;
    vec3 wn;
    if (uIsSkinned > 0.5) {
      mat4 sm =
        getGhostBoneMatrix(skinIndex.x) * skinWeight.x +
        getGhostBoneMatrix(skinIndex.y) * skinWeight.y +
        getGhostBoneMatrix(skinIndex.z) * skinWeight.z +
        getGhostBoneMatrix(skinIndex.w) * skinWeight.w;
      wp = (sm * (uBindMatrix * vec4(position, 1.0))).xyz + uWorldOffset;
      vec3 rn = mat3(sm) * (mat3(uBindMatrix) * normal);
      wn = length(rn) > 1e-5 ? normalize(rn) : vec3(0.0, 0.0, 1.0);
    } else {
      wp = (uRigidWorldMatrix * vec4(position, 1.0)).xyz + uWorldOffset;
      vec3 rn = mat3(uRigidWorldMatrix) * normal;
      wn = length(rn) > 1e-5 ? normalize(rn) : vec3(0.0, 0.0, 1.0);
    }
    vWorldPos = wp;
    vWorldNormal = wn;
    gl_Position = projectionMatrix * viewMatrix * vec4(wp, 1.0);
  }
`;

const GHOST_3D_FS = /* glsl */ `
  precision highp float;
  in vec3 vWorldPos;
  in vec3 vWorldNormal;
  in vec3 vObjPos;
  uniform vec3 uTint;
  uniform float uOpacity;
  uniform vec3 uCamPos;
  out vec4 fragColor;

  void main() {
    if (uOpacity < 0.015) discard;
    vec3 N = normalize(vWorldNormal);
    vec3 V = normalize(uCamPos - vWorldPos);
    float fresnel = pow(1.0 - clamp(dot(N, V), 0.0, 1.0), 1.70);
    float s = fresnel * 3.0;
    float fw = clamp(fwidth(s), 0.04, 0.35);
    float rim = mix(fresnel, (floor(s) + smoothstep(0.5 - fw, 0.5 + fw, fract(s))) / 3.0, 0.65);
    float scan = 0.80 + 0.20 * step(0.30, fract(vObjPos.y * 48.0));
    float effAlpha = clamp(uOpacity * (0.44 + 0.56 * rim), 0.0, 0.92);
    vec3 hdrGlow = uTint * (0.36 + 1.48 * rim) * scan * uOpacity * 1.50;
    fragColor = vec4(hdrGlow, effAlpha * 0.48);
  }
`;

export function createSkinned3DGhostTrail(THREE, options = {}) {
  const group = new THREE.Group();
  const entries = [];
  const boneTexPool = [];
  const lastCamPos = new THREE.Vector3(0, 2.2, 10.5);
  const maxGhosts = options.maxGhosts ?? 12;

  function disposeEntry(e) {
    group.remove(e.container);
    for (let i = 0; i < e.mats.length; i++) e.mats[i].dispose();
    if (e.boneTex) {
      if (boneTexPool.length < maxGhosts + 2) boneTexPool.push(e.boneTex);
      else e.boneTex.dispose();
    }
  }

  return {
    group,
    get activeCount() { return entries.length; },
    spawnFromActor(actor, tintRgb = [0.22, 0.92, 1.0], maxAge = 0.30, baseOpacity = 0.72, offsetZ = -0.02) {
      const pooled = boneTexPool.pop() || null;
      const snap = actor.captureGhostSnapshot(pooled);
      if (!snap || snap.parts.length === 0) {
        if (pooled) boneTexPool.push(pooled);
        return;
      }
      const container = new THREE.Group();
      const mats = [];
      const tint = new THREE.Color(tintRgb[0], tintRgb[1], tintRgb[2]);
      const worldOff = new THREE.Vector3(0, 0, offsetZ);
      for (let i = 0; i < snap.parts.length; i++) {
        const part = snap.parts[i];
        const mat = new THREE.ShaderMaterial({
          glslVersion: THREE.GLSL3,
          vertexShader: GHOST_3D_VS,
          fragmentShader: GHOST_3D_FS,
          transparent: true,
          depthTest: true,
          depthWrite: false,
          side: THREE.FrontSide,
          blending: THREE.CustomBlending,
          blendSrc: THREE.OneFactor,
          blendDst: THREE.OneMinusSrcAlphaFactor,
          blendEquation: THREE.AddEquation,
          uniforms: {
            uGhostBoneTex: { value: snap.boneTex },
            uBindMatrix: { value: part.bindMatrix },
            uRigidWorldMatrix: { value: part.rigidWorldMatrix },
            uIsSkinned: { value: part.isSkinned && snap.boneTex ? 1.0 : 0.0 },
            uWorldOffset: { value: worldOff },
            uTint: { value: tint },
            uOpacity: { value: baseOpacity },
            uCamPos: { value: lastCamPos.clone() },
          },
        });
        const m = new THREE.Mesh(part.geometry, mat);
        m.frustumCulled = false;
        m.renderOrder = 4;
        container.add(m);
        mats.push(mat);
      }
      group.add(container);
      entries.push({ container, mats, boneTex: snap.boneTex, age: 0, maxAge, baseOpacity });
      while (entries.length > maxGhosts) disposeEntry(entries.shift());
    },
    update(vfxDt, camPos) {
      if (camPos) lastCamPos.copy(camPos);
      const dt = Math.min(Math.max(0, vfxDt), 0.05);
      for (let i = entries.length - 1; i >= 0; i--) {
        const e = entries[i];
        e.age += dt;
        if (e.age >= e.maxAge) {
          disposeEntry(e);
          entries.splice(i, 1);
          continue;
        }
        const t = e.age / e.maxAge;
        const op = e.baseOpacity * (1.0 - t) * (1.0 - 0.35 * t);
        for (let m = 0; m < e.mats.length; m++) {
          e.mats[m].uniforms.uOpacity.value = op;
          e.mats[m].uniforms.uCamPos.value.copy(lastCamPos);
        }
      }
    },
    clear() {
      while (entries.length > 0) disposeEntry(entries.pop());
    },
  };
}

// ---------------------------------------------------------------------------
// 4. Planar Wet Ground & Puddle Mirror Kit (`createPlanarWetGround`)
// ---------------------------------------------------------------------------
function createSeamlessNoise2D(THREE, size = 256) {
  const data = new Uint8Array(size * size * 4);
  const hashP = (ix, iy, p, seed) => {
    const wx = ((ix % p) + p) % p;
    const wy = ((iy % p) + p) % p;
    let h = Math.imul(wx, 374761393) + Math.imul(wy, 668265263) + Math.imul(seed, 2147483647);
    h = Math.imul(h ^ (h >>> 13), 1274126177);
    h ^= h >>> 16;
    return (h >>> 0) / 4294967295;
  };
  const vNoise = (u, v, p, seed) => {
    const x = u * p;
    const y = v * p;
    const ix = Math.floor(x);
    const iy = Math.floor(y);
    let fx = x - ix;
    let fy = y - iy;
    fx = fx * fx * (3 - 2 * fx);
    fy = fy * fy * (3 - 2 * fy);
    const a = hashP(ix, iy, p, seed);
    const b = hashP(ix + 1, iy, p, seed);
    const c = hashP(ix, iy + 1, p, seed);
    const d = hashP(ix + 1, iy + 1, p, seed);
    return (a + (b - a) * fx) + ((c + (d - c) * fx) - (a + (b - a) * fx)) * fy;
  };
  for (let y = 0; y < size; y++) {
    const v = y / size;
    for (let x = 0; x < size; x++) {
      const u = x / size;
      const r = vNoise(u, v, 8, 11);
      const g = vNoise(u, v, 8, 29) * 0.57 + vNoise(u + 0.17, v + 0.31, 16, 37) * 0.29 + vNoise(u + 0.43, v + 0.13, 32, 47) * 0.14;
      const b = vNoise(u, v, 32, 53) * 0.55 + vNoise(u + 0.29, v + 0.61, 64, 71) * 0.45;
      const a = vNoise(u + r * 0.12, v + g * 0.12, 6, 83) * 0.6 + vNoise(u + 0.23, v + 0.41, 16, 97) * 0.4;
      const idx = (y * size + x) * 4;
      data[idx] = Math.round(r * 255);
      data[idx + 1] = Math.round(g * 255);
      data[idx + 2] = Math.round(b * 255);
      data[idx + 3] = Math.round(a * 255);
    }
  }
  const tex = new THREE.DataTexture(data, size, size, THREE.RGBAFormat, THREE.UnsignedByteType);
  tex.wrapS = THREE.RepeatWrapping;
  tex.wrapT = THREE.RepeatWrapping;
  tex.minFilter = THREE.LinearFilter;
  tex.magFilter = THREE.LinearFilter;
  tex.generateMipmaps = false;
  tex.needsUpdate = true;
  return tex;
}

const WET_GROUND_VS = /* glsl */ `
  out vec3 vWorldPos;
  out vec4 vClipPos;
  void main() {
    vec4 wp = modelMatrix * vec4(position, 1.0);
    vWorldPos = wp.xyz;
    vClipPos = projectionMatrix * viewMatrix * wp;
    gl_Position = vClipPos;
  }
`;

const WET_GROUND_FS = /* glsl */ `
  precision highp float;
  in vec3 vWorldPos;
  in vec4 vClipPos;

  uniform sampler2D uReflectTex;
  uniform sampler2D uNoiseTex;
  uniform float uTime;
  uniform float uWetness;
  uniform float uRainIntensity;
  uniform float uEnableReflections;
  uniform vec3 uCamPos;
  uniform vec3 uDryBaseColor;
  uniform vec3 uWetBaseColor;
  uniform vec3 uAmbientSky;
  uniform int uLightCount;
  uniform vec4 uLightPosRad[${MAX_DYNAMIC_LIGHTS}];
  uniform vec4 uLightColInt[${MAX_DYNAMIC_LIGHTS}];

  out vec4 fragColor;

  void main() {
    vec2 wUv = vWorldPos.xz * 0.085;
    vec4 n0 = texture(uNoiseTex, wUv);
    vec4 n1 = texture(uNoiseTex, vWorldPos.xz * 0.24 + vec2(0.31, 0.17));

    // Pixel-aligned plank / asphalt surface structure (48-TPM grit)
    vec2 cellPx = floor(vWorldPos.xz * 24.0);
    float seamX = step(0.92, fract(vWorldPos.x * 0.55));
    float seamZ = step(0.94, fract(vWorldPos.z * 1.45));
    float surfaceGroove = clamp(seamX * 0.35 + seamZ * 0.55, 0.0, 0.75);

    // Dual-band roughness puddle mask (matte [0.82-0.96] dry vs mirror [0.05-0.18] puddles)
    float puddleNoise = n0.g * 0.68 + n1.r * 0.32;
    float wet = clamp(uWetness, 0.0, 1.0);
    float puddleThresh = mix(0.92, 0.36, wet);
    float puddleMask = smoothstep(puddleThresh - 0.10, puddleThresh + 0.09, puddleNoise) * smoothstep(0.05, 0.22, wet);

    // Concentric animated raindrop meniscus ripples inside wet puddles
    vec2 rippleGrad = vec2(0.0);
    if (uRainIntensity > 0.02 && puddleMask > 0.02) {
      vec2 rp = vWorldPos.xz * 1.55;
      vec2 cell = floor(rp);
      vec2 f = fract(rp);
      vec2 rnd = fract(sin(vec2(dot(cell, vec2(127.1, 311.7)), dot(cell, vec2(269.5, 183.3)))) * 43758.5453);
      vec2 diff = f - (0.20 + 0.60 * rnd);
      float d = length(diff);
      float life = fract(uTime * 1.65 + rnd.x * 5.3 + rnd.y * 3.7);
      float dr = d - life * 0.38;
      float ring = -dr * 34.0 * exp(-(dr * dr) * 520.0) * smoothstep(0.0, 0.12, life) * (1.0 - life);
      rippleGrad = (diff / max(d, 0.002)) * ring * uRainIntensity * 0.045;
    }

    vec3 N = normalize(vec3(rippleGrad.x + (n1.b - 0.5) * 0.08 * (1.0 - puddleMask), 1.0, rippleGrad.y + (n0.a - 0.5) * 0.08 * (1.0 - puddleMask)));
    vec3 V = normalize(uCamPos - vWorldPos);
    float ndv = clamp(dot(N, V), 0.02, 1.0);
    float fresnel = 0.06 + 0.94 * pow(1.0 - ndv, 3.2);

    vec3 baseCol = mix(uDryBaseColor, uWetBaseColor, clamp(wet * 0.72 + puddleMask * 0.28, 0.0, 1.0));
    baseCol *= (0.86 + 0.24 * n1.b) * (1.0 - 0.22 * surfaceGroove);

    vec3 diffAccum = uAmbientSky * 0.32;
    vec3 specAccum = vec3(0.0);
    float rough = mix(0.88, 0.08, puddleMask);
    float specExp = mix(14.0, 140.0, 1.0 - rough);

    for (int i = 0; i < ${MAX_DYNAMIC_LIGHTS}; i++) {
      if (i >= uLightCount) break;
      vec3 lp = uLightPosRad[i].xyz;
      float lr = max(uLightPosRad[i].w, 0.1);
      vec3 lc = uLightColInt[i].rgb;
      float li = uLightColInt[i].w;
      vec3 toL = lp - vWorldPos;
      float dist = length(toL);
      vec3 L = toL / max(dist, 1e-4);
      float dNorm = clamp(1.0 - dist / lr, 0.0, 1.0);
      float atten = (dNorm * dNorm) / (1.0 + 0.10 * dist * dist);
      diffAccum += lc * li * atten * max(dot(N, L), 0.0) * 0.34;
      vec3 H = normalize(L + V);
      specAccum += lc * li * atten * pow(max(dot(N, H), 0.0), specExp) * mix(0.08, 0.92, puddleMask);
    }

    vec3 col = baseCol * diffAccum + specAccum;

    if (uEnableReflections > 0.5 && puddleMask > 0.01) {
      vec2 ndc = vClipPos.xy / max(vClipPos.w, 1e-4);
      vec2 reflUv = vec2(ndc.x * 0.5 + 0.5, 1.0 - (ndc.y * 0.5 + 0.5));
      reflUv += rippleGrad * 0.55 + vec2((n0.a - 0.5) * 0.004, (n1.b - 0.5) * 0.004);
      reflUv = clamp(reflUv, vec2(0.004), vec2(0.996));
      vec3 reflCol = texture(uReflectTex, reflUv).rgb;
      float reflStrength = puddleMask * clamp(0.42 + 0.54 * fresnel, 0.0, 0.94);
      col = mix(col, reflCol * 1.15 + specAccum * 0.45, reflStrength);
    }

    fragColor = vec4(col, 1.0);
  }
`;

export function createPlanarWetGround(THREE, options = {}) {
  const width = options.width ?? 64;
  const depth = options.depth ?? 22;
  const groundY = options.groundY ?? 0.0;
  const reflW = options.reflectWidth ?? 640;
  const reflH = options.reflectHeight ?? 360;

  const reflectRT = new THREE.WebGLRenderTarget(reflW, reflH, {
    type: THREE.HalfFloatType,
    minFilter: THREE.LinearFilter,
    magFilter: THREE.LinearFilter,
    depthBuffer: true,
    stencilBuffer: false,
  });
  const noiseTex = createSeamlessNoise2D(THREE, 256);
  const lightPosRad = Array.from({ length: MAX_DYNAMIC_LIGHTS }, () => new THREE.Vector4(0, 3, 0, 12));
  const lightColInt = Array.from({ length: MAX_DYNAMIC_LIGHTS }, () => new THREE.Vector4(1, 0.85, 0.6, 0));

  const material = new THREE.ShaderMaterial({
    glslVersion: THREE.GLSL3,
    vertexShader: WET_GROUND_VS,
    fragmentShader: WET_GROUND_FS,
    uniforms: {
      uReflectTex: { value: reflectRT.texture },
      uNoiseTex: { value: noiseTex },
      uTime: { value: 0 },
      uWetness: { value: 0.78 },
      uRainIntensity: { value: 0.72 },
      uEnableReflections: { value: 1.0 },
      uCamPos: { value: new THREE.Vector3(0, 2, 10) },
      uDryBaseColor: { value: new THREE.Color(options.dryColor ?? 0x26313c) },
      uWetBaseColor: { value: new THREE.Color(options.wetColor ?? 0x121922) },
      uAmbientSky: { value: new THREE.Color(0.24, 0.36, 0.48) },
      uLightCount: { value: 0 },
      uLightPosRad: { value: lightPosRad },
      uLightColInt: { value: lightColInt },
    },
  });

  const geo = new THREE.PlaneGeometry(width, depth, 1, 1);
  geo.rotateX(-Math.PI * 0.5);
  const mesh = new THREE.Mesh(geo, material);
  mesh.position.set(options.centerX ?? 0, groundY, options.centerZ ?? 0);
  mesh.renderOrder = 1;

  const reflectCamera = new THREE.PerspectiveCamera(38, 16 / 9, 0.1, 160);
  const tmpTarget = new THREE.Vector3();
  const tmpDir = new THREE.Vector3();

  return {
    mesh,
    material,
    reflectRT,
    groundY,
    setReflectionsEnabled(flag) {
      material.uniforms.uEnableReflections.value = flag ? 1.0 : 0.0;
    },
    isReflectionsEnabled() {
      return material.uniforms.uEnableReflections.value > 0.5;
    },
    update({ time, wetness, rainIntensity, camPos, ambientSky, lights = [] }) {
      if (time !== undefined) material.uniforms.uTime.value = time;
      if (wetness !== undefined) material.uniforms.uWetness.value = wetness;
      if (rainIntensity !== undefined) material.uniforms.uRainIntensity.value = rainIntensity;
      if (camPos) material.uniforms.uCamPos.value.copy(camPos);
      if (ambientSky) material.uniforms.uAmbientSky.value.copy(ambientSky);
      const n = Math.min(MAX_DYNAMIC_LIGHTS, lights.length);
      material.uniforms.uLightCount.value = n;
      for (let i = 0; i < n; i++) {
        const l = lights[i];
        lightPosRad[i].set(l.x, l.y, l.z, l.radius ?? 12);
        lightColInt[i].set(l.r ?? 1, l.g ?? 0.85, l.b ?? 0.6, l.intensity ?? 1.5);
      }
    },
    renderPlanarReflection(renderer, scene, mainCamera, setReflectPassCb) {
      if (material.uniforms.uEnableReflections.value < 0.5) return;
      reflectCamera.fov = mainCamera.fov;
      reflectCamera.aspect = mainCamera.aspect;
      reflectCamera.near = mainCamera.near;
      reflectCamera.far = mainCamera.far;
      reflectCamera.updateProjectionMatrix();

      mainCamera.getWorldDirection(tmpDir);
      tmpTarget.copy(mainCamera.position).add(tmpDir);
      reflectCamera.position.set(mainCamera.position.x, 2 * groundY - mainCamera.position.y, mainCamera.position.z);
      reflectCamera.up.set(0, 1, 0);
      reflectCamera.lookAt(tmpTarget.x, 2 * groundY - tmpTarget.y, tmpTarget.z);
      reflectCamera.updateMatrixWorld(true);

      const prevVis = mesh.visible;
      mesh.visible = false;
      if (setReflectPassCb) setReflectPassCb(true, groundY - 0.02);
      const prevTarget = renderer.getRenderTarget();
      renderer.setRenderTarget(reflectRT);
      renderer.clear(true, true, false);
      renderer.render(scene, reflectCamera);
      renderer.setRenderTarget(prevTarget);
      if (setReflectPassCb) setReflectPassCb(false, -999);
      mesh.visible = prevVis;
    },
    dispose() {
      reflectRT.dispose();
      noiseTex.dispose();
      geo.dispose();
      material.dispose();
    },
  };
}

// ---------------------------------------------------------------------------
// 5. Cinematic 2.5D Post Pipeline (HDR + Volumetric Haze + Creamy DoF +
//    Lens Raindrops + Depth-Jump CAS + AgX Punchy Tone Mapping)
// ---------------------------------------------------------------------------
const FULLSCREEN_VS = /* glsl */ `
  out vec2 vUv;
  void main() {
    vUv = uv;
    gl_Position = vec4(position.xy, 0.0, 1.0);
  }
`;

const BLUR_FS = /* glsl */ `
  precision highp float;
  in vec2 vUv;
  uniform sampler2D uTex;
  uniform vec2 uDirStep;
  uniform float uThreshold;
  out vec4 fragColor;

  void main() {
    float w[5];
    w[0] = 0.227027; w[1] = 0.1945946; w[2] = 0.1216216; w[3] = 0.054054; w[4] = 0.016216;
    vec3 acc = vec3(0.0);
    for (int i = -4; i <= 4; i++) {
      vec3 s = texture(uTex, clamp(vUv + uDirStep * float(i), vec2(0.002), vec2(0.998))).rgb;
      if (uThreshold > 0.0) {
        float lum = dot(s, vec3(0.2126, 0.7152, 0.0722));
        s *= smoothstep(uThreshold, uThreshold + 0.65, lum);
      }
      acc += s * w[abs(i)];
    }
    fragColor = vec4(acc, 1.0);
  }
`;

const COMPOSITE_25D_FS = /* glsl */ `
  precision highp float;
  in vec2 vUv;
  uniform sampler2D uSceneTex;
  uniform sampler2D uDepthTex;
  uniform sampler2D uBlurTex;
  uniform sampler2D uBloomTex;
  uniform vec2 uRes;
  uniform float uTime;
  uniform float uExposure;
  uniform float uBloomIntensity;
  uniform float uFogDensity;
  uniform vec3 uFogColor;
  uniform float uLensWetness;
  uniform float uNearDofPlane;
  uniform float uFarDofPlane;
  uniform float uFocusDepth;
  uniform float uNearClip;
  uniform float uFarClip;
  uniform float uLightningFlash;
  uniform float uWarmGrade;

  out vec4 fragColor;

  float linearizeDepth(float d) {
    float z = d * 2.0 - 1.0;
    return (2.0 * uNearClip * uFarClip) / max(uFarClip + uNearClip - z * (uFarClip - uNearClip), 1e-4);
  }

  vec3 softKneeHdr(vec3 x, float knee, float ceilVal) {
    float l = dot(x, vec3(0.2126, 0.7152, 0.0722));
    if (l <= knee || l < 1e-5) return x;
    float over = l - knee;
    float compressed = knee + (ceilVal - knee) * (over / (over + (ceilVal - knee)));
    return x * (compressed / l);
  }

  // Troy Sobotka AgX Punchy filmic curve (prevents clipped neon white washout)
  vec3 agxTonemapPunchy(vec3 col) {
    const mat3 agxMat = mat3(
      0.842479062253094, 0.0423282422610123, 0.0423756549057051,
      0.0784335999999992, 0.878468636469772, 0.0784336,
      0.0792237451477643, 0.0791661274605434, 0.879142973793104
    );
    const mat3 agxInv = mat3(
      1.19687900512017, -0.0528968517574562, -0.0529716355144438,
      -0.0980208811401368, 1.15190312990417, -0.0980434501171241,
      -0.0990297440797205, -0.0989611768448433, 1.15107367264116
    );
    vec3 v = agxMat * max(col, vec3(1e-5));
    v = clamp((log2(v) + 12.47393) / 16.5, 0.0, 1.0);
    vec3 x2 = v * v;
    vec3 x4 = x2 * x2;
    v = 15.5 * x4 * x2 - 40.14 * x4 * v + 31.96 * x4 - 6.868 * x2 * v + 0.4298 * x2 + 0.1191 * v - 0.00232;
    v = clamp(agxInv * v, 0.0, 1.0);
    // Punchy contrast look
    float lum = dot(v, vec3(0.2126, 0.7152, 0.0722));
    v = mix(vec3(lum), v, 1.14);
    return clamp(pow(max(v, vec3(0.0)), vec3(1.12)), 0.0, 0.96);
  }

  vec3 linearToSRGB(vec3 c) {
    return pow(clamp(c, 0.0, 1.0), vec3(1.0 / 2.2));
  }

  float hash12(vec2 p) {
    vec3 p3 = fract(vec3(p.xyx) * 0.1031);
    p3 += dot(p3, p3.yzx + 33.33);
    return fract((p3.x + p3.y) * p3.z);
  }

  void main() {
    vec2 px = 1.0 / max(uRes, vec2(1.0));
    float rawD = texture(uDepthTex, vUv).r;
    float linD = linearizeDepth(rawD);

    // Depth-Jump Suppressed CAS + Sub-Pixel Silhouette AA on in-focus 3D actors
    float farStart = max(uFocusDepth + 1.8, 0.5);
    float farEnd = max(uFarDofPlane, farStart + 1.5);
    float farBlur = smoothstep(farStart, farEnd, linD);
    // Guard against GLSL smoothstep edge inversion during camera close-ups (focusDepth < nearDofPlane + 2.0)
    float nearStart = max(0.35, uFocusDepth - 2.0);
    float nearEnd = min(uNearDofPlane, max(0.05, nearStart - 0.65));
    float nearBlur = smoothstep(nearStart, nearEnd, linD);
    float blurW = clamp(max(farBlur * 0.78, nearBlur * 0.92), 0.0, 0.94);
    float inFocus = 1.0 - smoothstep(0.15, 0.65, blurW);

    vec3 sharp = texture(uSceneTex, vUv).rgb;
    if (inFocus > 0.02) {
      float dN = texture(uDepthTex, clamp(vUv + vec2(0.0, px.y), vec2(0.001), vec2(0.999))).r;
      float dS = texture(uDepthTex, clamp(vUv - vec2(0.0, px.y), vec2(0.001), vec2(0.999))).r;
      float dE = texture(uDepthTex, clamp(vUv + vec2(px.x, 0.0), vec2(0.001), vec2(0.999))).r;
      float dW = texture(uDepthTex, clamp(vUv - vec2(px.x, 0.0), vec2(0.001), vec2(0.999))).r;
      float depthEdge = smoothstep(0.0015, 0.006, max(max(abs(rawD - dN), abs(rawD - dS)), max(abs(rawD - dE), abs(rawD - dW))));

      vec3 nN = texture(uSceneTex, clamp(vUv + vec2(0.0, px.y), vec2(0.001), vec2(0.999))).rgb;
      vec3 nS = texture(uSceneTex, clamp(vUv - vec2(0.0, px.y), vec2(0.001), vec2(0.999))).rgb;
      vec3 nE = texture(uSceneTex, clamp(vUv + vec2(px.x, 0.0), vec2(0.001), vec2(0.999))).rgb;
      vec3 nW = texture(uSceneTex, clamp(vUv - vec2(px.x, 0.0), vec2(0.001), vec2(0.999))).rgb;
      vec3 avg4 = 0.25 * (nN + nS + nE + nW);
      vec3 mn = min(sharp, min(min(nN, nS), min(nE, nW)));
      vec3 mx = max(sharp, max(max(nN, nS), max(nE, nW)));
      float casGain = 0.18 * inFocus * (1.0 - depthEdge);
      sharp = clamp(sharp + (sharp - avg4) * casGain, mn, mx);
      sharp = mix(sharp, avg4, 0.30 * depthEdge * inFocus);
    }

    vec3 blurred = texture(uBlurTex, vUv).rgb;
    vec3 sceneCol = mix(sharp, blurred, blurW);

    // Beer-Lambert volumetric atmospheric haze (clamped >= 0.80 transmittance in playable lane!)
    float fogDist = max(0.0, linD - (uFocusDepth - 1.5));
    float trans = mix(max(0.82, exp(-fogDist * uFogDensity * 0.55)), max(0.28, exp(-fogDist * uFogDensity)), smoothstep(uFocusDepth + 1.5, uFarDofPlane, linD));
    vec3 volHaze = uFogColor * (1.0 - trans);
    vec3 bloomCol = texture(uBloomTex, vUv).rgb * uBloomIntensity;
    vec3 stormLift = vec3(0.22, 0.30, 0.42) * uLightningFlash * smoothstep(0.18, 0.92, vUv.y) * 0.35;
    vec3 hdr = (sceneCol * trans + volHaze + bloomCol + stormLift) * uExposure;

    // Peripheral rain-on-lens refractive bokeh droplets & sliding rivulets (center 40% kept crystal clear)
    float periph = smoothstep(0.24, 0.54, length((vUv - vec2(0.5)) * vec2(0.95, 1.18)));
    if (uLensWetness > 0.02 && periph > 0.01) {
      float aspect = uRes.x / max(uRes.y, 1.0);
      vec2 pAsp = (vUv - vec2(0.5)) * vec2(aspect, 1.0);
      vec2 g1 = pAsp * vec2(7.0, 4.2);
      vec2 c1 = floor(g1);
      vec2 f1 = fract(g1) - 0.5;
      float r1 = hash12(c1 + 11.7);
      float dropY = fract(uTime * (0.06 + 0.08 * r1) + r1 * 6.28);
      vec2 dVec = f1 - vec2((r1 - 0.5) * 0.45, 0.38 - dropY * 0.76);
      float dist = length(dVec);
      float rad = 0.09 + 0.08 * r1;
      float dropMask = smoothstep(rad, rad * 0.42, dist) * step(0.42, r1) * periph * uLensWetness;
      if (dropMask > 0.01) {
        vec2 refrUv = clamp(vUv - (dVec / max(rad, 0.01)) * 0.022 * dropMask, vec2(0.005), vec2(0.995));
        vec3 refrCol = (texture(uBlurTex, refrUv).rgb + texture(uBloomTex, refrUv).rgb * (uBloomIntensity * 1.6)) * uExposure;
        float caustic = smoothstep(0.35, 0.85, -dVec.y / max(rad, 0.01)) * dropMask;
        hdr = mix(hdr, refrCol * 1.18 + vec3(0.14, 0.22, 0.28) * caustic, dropMask * 0.88);
      }
    }

    // Soft-knee HDR shoulder + AgX Punchy (note: Troy Sobotka's AgX polynomial already outputs
    // display-encoded sRGB values; never double-gamma-encode with linearToSRGB after AgX!)
    hdr = softKneeHdr(hdr, 2.2, 6.8);
    vec3 mapped = agxTonemapPunchy(hdr);

    // Subtle cinema vignette + post-vignette chromatic noir shadow floor (deep velvety indigo/sepia,
    // strictly above dead-black 0.012 without milky washout!)
    vec2 vigUv = vUv * 2.0 - 1.0;
    mapped *= clamp(1.0 - dot(vigUv * vec2(0.54, 0.64), vigUv * vec2(0.54, 0.64)) * 0.36, 0.64, 1.0);
    vec3 noirFloorSrgb = mix(vec3(0.018, 0.028, 0.040), vec3(0.036, 0.028, 0.020), uWarmGrade);
    float luma = dot(mapped, vec3(0.2126, 0.7152, 0.0722));
    vec3 srgb = clamp(mapped + noirFloorSrgb * (1.0 - smoothstep(0.014, 0.11, luma)), 0.0, 0.98);
    float grain = (hash12(floor(gl_FragCoord.xy) + fract(uTime * 13.7) * 91.0) - 0.5) * 0.004;
    fragColor = vec4(clamp(srgb + vec3(grain), 0.0, 1.0), 1.0);
  }
`;

export function createCinematic25DPostPipeline(THREE, renderer, options = {}) {
  const width = options.width ?? 1280;
  const height = options.height ?? 720;
  const halfW = Math.max(320, Math.round(width * 0.5));
  const halfH = Math.max(180, Math.round(height * 0.5));

  const supportsHalfFloat = Boolean(
    renderer?.capabilities?.isWebGL2 &&
    (renderer.extensions.has('EXT_color_buffer_half_float') || renderer.extensions.has('EXT_color_buffer_float'))
  );
  const rtType = supportsHalfFloat ? THREE.HalfFloatType : THREE.UnsignedByteType;

  const depthTex = new THREE.DepthTexture(width, height);
  depthTex.format = THREE.DepthFormat;
  depthTex.type = THREE.UnsignedIntType;
  depthTex.minFilter = THREE.NearestFilter;
  depthTex.magFilter = THREE.NearestFilter;

  const sceneRT = new THREE.WebGLRenderTarget(width, height, {
    type: rtType,
    minFilter: THREE.LinearFilter,
    magFilter: THREE.LinearFilter,
    depthBuffer: true,
    depthTexture: depthTex,
  });
  const blurPingRT = new THREE.WebGLRenderTarget(halfW, halfH, { type: rtType, minFilter: THREE.LinearFilter, magFilter: THREE.LinearFilter, depthBuffer: false });
  const blurPongRT = new THREE.WebGLRenderTarget(halfW, halfH, { type: rtType, minFilter: THREE.LinearFilter, magFilter: THREE.LinearFilter, depthBuffer: false });
  const bloomPingRT = new THREE.WebGLRenderTarget(halfW, halfH, { type: rtType, minFilter: THREE.LinearFilter, magFilter: THREE.LinearFilter, depthBuffer: false });
  const bloomPongRT = new THREE.WebGLRenderTarget(halfW, halfH, { type: rtType, minFilter: THREE.LinearFilter, magFilter: THREE.LinearFilter, depthBuffer: false });

  const quadScene = new THREE.Scene();
  const quadCam = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1);
  const quadGeo = new THREE.PlaneGeometry(2, 2);

  const blurMat = new THREE.ShaderMaterial({
    glslVersion: THREE.GLSL3,
    vertexShader: FULLSCREEN_VS,
    fragmentShader: BLUR_FS,
    depthTest: false,
    depthWrite: false,
    uniforms: {
      uTex: { value: sceneRT.texture },
      uDirStep: { value: new THREE.Vector2(1 / halfW, 0) },
      uThreshold: { value: 0.0 },
    },
  });

  const compositeMat = new THREE.ShaderMaterial({
    glslVersion: THREE.GLSL3,
    vertexShader: FULLSCREEN_VS,
    fragmentShader: COMPOSITE_25D_FS,
    depthTest: false,
    depthWrite: false,
    uniforms: {
      uSceneTex: { value: sceneRT.texture },
      uDepthTex: { value: depthTex },
      uBlurTex: { value: blurPongRT.texture },
      uBloomTex: { value: bloomPongRT.texture },
      uRes: { value: new THREE.Vector2(width, height) },
      uTime: { value: 0 },
      uExposure: { value: options.exposure ?? 1.15 },
      uBloomIntensity: { value: options.bloomIntensity ?? 0.52 },
      uFogDensity: { value: options.fogDensity ?? 0.042 },
      uFogColor: { value: new THREE.Color(options.fogColor ?? 0x10202e) },
      uLensWetness: { value: 0.0 },
      uNearDofPlane: { value: options.nearDofPlane ?? 5.5 },
      uFarDofPlane: { value: options.farDofPlane ?? 26.0 },
      uFocusDepth: { value: options.focusDepth ?? 11.2 },
      uNearClip: { value: 0.1 },
      uFarClip: { value: 160.0 },
      uLightningFlash: { value: 0.0 },
      uWarmGrade: { value: 0.0 },
    },
  });

  const quadMesh = new THREE.Mesh(quadGeo, compositeMat);
  quadScene.add(quadMesh);
  let lastMainPassDrawCalls = 0;

  return {
    sceneRT,
    compositeMat,
    get lastMainPassDrawCalls() { return lastMainPassDrawCalls; },
    setSize(w, h) {
      const nw = Math.max(320, Math.round(w));
      const nh = Math.max(180, Math.round(h));
      const hw = Math.max(160, Math.round(nw * 0.5));
      const hh = Math.max(90, Math.round(nh * 0.5));
      sceneRT.setSize(nw, nh);
      blurPingRT.setSize(hw, hh);
      blurPongRT.setSize(hw, hh);
      bloomPingRT.setSize(hw, hh);
      bloomPongRT.setSize(hw, hh);
      compositeMat.uniforms.uRes.value.set(nw, nh);
    },
    render(scene, camera, params = {}) {
      const u = compositeMat.uniforms;
      if (params.time !== undefined) u.uTime.value = params.time;
      if (params.exposure !== undefined) u.uExposure.value = params.exposure;
      if (params.bloomIntensity !== undefined) u.uBloomIntensity.value = params.bloomIntensity;
      if (params.fogDensity !== undefined) u.uFogDensity.value = params.fogDensity;
      if (params.fogColor) u.uFogColor.value.copy(params.fogColor);
      if (params.lensWetness !== undefined) u.uLensWetness.value = params.lensWetness;
      if (params.focusDepth !== undefined) u.uFocusDepth.value = params.focusDepth;
      if (params.nearDofPlane !== undefined) u.uNearDofPlane.value = params.nearDofPlane;
      if (params.farDofPlane !== undefined) u.uFarDofPlane.value = params.farDofPlane;
      if (params.lightningFlash !== undefined) u.uLightningFlash.value = params.lightningFlash;
      if (params.warmGrade !== undefined) u.uWarmGrade.value = params.warmGrade;
      u.uNearClip.value = camera.near;
      u.uFarClip.value = camera.far;

      // 1. Main HDR scene render into sceneRT (capturing exact main-pass draw call count)
      const prevAutoReset = renderer.info ? renderer.info.autoReset : true;
      if (renderer.info) {
        renderer.info.autoReset = false;
        renderer.info.reset();
      }
      renderer.setRenderTarget(sceneRT);
      renderer.clear(true, true, false);
      renderer.render(scene, camera);
      if (renderer.info) {
        lastMainPassDrawCalls = Number(renderer.info.render?.calls || 0);
      }

      const hw = blurPingRT.width;
      const hh = blurPingRT.height;

      // 2. Separable creamy DoF blur pass (Half-HD)
      quadMesh.material = blurMat;
      blurMat.uniforms.uThreshold.value = 0.0;
      blurMat.uniforms.uTex.value = sceneRT.texture;
      blurMat.uniforms.uDirStep.value.set(1.75 / hw, 0);
      renderer.setRenderTarget(blurPingRT);
      renderer.render(quadScene, quadCam);

      blurMat.uniforms.uTex.value = blurPingRT.texture;
      blurMat.uniforms.uDirStep.value.set(0, 1.75 / hh);
      renderer.setRenderTarget(blurPongRT);
      renderer.render(quadScene, quadCam);

      // 3. Separable HDR bloom extract + blur pass (Half-HD)
      blurMat.uniforms.uThreshold.value = 0.85;
      blurMat.uniforms.uTex.value = sceneRT.texture;
      blurMat.uniforms.uDirStep.value.set(2.2 / hw, 0);
      renderer.setRenderTarget(bloomPingRT);
      renderer.render(quadScene, quadCam);

      blurMat.uniforms.uThreshold.value = 0.0;
      blurMat.uniforms.uTex.value = bloomPingRT.texture;
      blurMat.uniforms.uDirStep.value.set(0, 2.2 / hh);
      renderer.setRenderTarget(bloomPongRT);
      renderer.render(quadScene, quadCam);

      // 4. Final composite (DoF + volumetric haze + lens raindrops + Depth-Jump CAS + AgX Punchy)
      quadMesh.material = compositeMat;
      renderer.setRenderTarget(null);
      renderer.render(quadScene, quadCam);
      if (renderer.info) {
        renderer.info.autoReset = prevAutoReset;
      }
    },
    dispose() {
      sceneRT.dispose();
      blurPingRT.dispose();
      blurPongRT.dispose();
      bloomPingRT.dispose();
      bloomPongRT.dispose();
      quadGeo.dispose();
      blurMat.dispose();
      compositeMat.dispose();
    },
  };
}

// ---------------------------------------------------------------------------
// 6. Coupled Day/Night + Weather + Shelter Wetness State Machine
// ---------------------------------------------------------------------------
const DEFAULT_WEATHER_PRESETS = {
  night_rain: {
    label: 'NIGHT RAIN',
    rainIntensity: 0.72,
    groundWetness: 0.84,
    lensTarget: 0.58,
    fogDensity: 0.036,
    fogColor: [0.028, 0.062, 0.095],
    ambientSky: [0.16, 0.28, 0.42],
    ambientGround: [0.09, 0.12, 0.18],
    sunColor: [0.55, 0.75, 0.98],
    sunIntensity: 0.36,
    exposure: 1.24,
    bloomIntensity: 0.62,
    warmGrade: 0.0,
    lightningRate: 0.0,
  },
  storm: {
    label: 'STORM',
    rainIntensity: 1.0,
    groundWetness: 0.96,
    lensTarget: 0.95,
    fogDensity: 0.044,
    fogColor: [0.022, 0.052, 0.088],
    ambientSky: [0.13, 0.24, 0.38],
    ambientGround: [0.07, 0.10, 0.16],
    sunColor: [0.58, 0.78, 1.0],
    sunIntensity: 0.30,
    exposure: 1.22,
    bloomIntensity: 0.72,
    warmGrade: 0.0,
    lightningRate: 0.18,
  },
  sunset_clear: {
    label: 'SUNSET CLEAR',
    rainIntensity: 0.0,
    groundWetness: 0.22,
    lensTarget: 0.0,
    fogDensity: 0.024,
    fogColor: [0.20, 0.12, 0.08],
    ambientSky: [0.46, 0.30, 0.24],
    ambientGround: [0.22, 0.15, 0.12],
    sunColor: [1.0, 0.66, 0.36],
    sunIntensity: 1.12,
    exposure: 1.08,
    bloomIntensity: 0.38,
    warmGrade: 0.85,
    lightningRate: 0.0,
  },
  overcast_day: {
    label: 'OVERCAST DAY',
    rainIntensity: 0.18,
    groundWetness: 0.48,
    lensTarget: 0.10,
    fogDensity: 0.030,
    fogColor: [0.14, 0.19, 0.23],
    ambientSky: [0.42, 0.50, 0.56],
    ambientGround: [0.22, 0.25, 0.28],
    sunColor: [0.85, 0.90, 0.96],
    sunIntensity: 0.78,
    exposure: 1.04,
    bloomIntensity: 0.32,
    warmGrade: 0.15,
    lightningRate: 0.0,
  },
};

export function createCoupledWeatherController(customPresets = {}) {
  const presets = { ...DEFAULT_WEATHER_PRESETS, ...customPresets };
  const order = Object.keys(presets);
  let activeId = order.includes('night_rain') ? 'night_rain' : order[0];
  const state = {
    presetId: activeId,
    rainIntensity: presets[activeId].rainIntensity,
    groundWetness: presets[activeId].groundWetness,
    lensWetness: presets[activeId].lensTarget,
    actorWetness: presets[activeId].rainIntensity * 0.75,
    underShelter: false,
    lightningFlash: 0,
    fogDensity: presets[activeId].fogDensity,
    fogColor: [...presets[activeId].fogColor],
    ambientSky: [...presets[activeId].ambientSky],
    ambientGround: [...presets[activeId].ambientGround],
    sunColor: [...presets[activeId].sunColor],
    sunIntensity: presets[activeId].sunIntensity,
    exposure: presets[activeId].exposure,
    bloomIntensity: presets[activeId].bloomIntensity,
    warmGrade: presets[activeId].warmGrade,
  };
  let lightningCooldown = 3.2;

  const lerp = (a, b, t) => a + (b - a) * t;
  const lerp3 = (dst, src, t) => {
    dst[0] = lerp(dst[0], src[0], t);
    dst[1] = lerp(dst[1], src[1], t);
    dst[2] = lerp(dst[2], src[2], t);
  };

  return {
    state,
    presets,
    getState() { return state; },
    setPreset(id, instant = false) {
      if (!presets[id]) return;
      activeId = id;
      state.presetId = id;
      if (instant) {
        const p = presets[id];
        state.rainIntensity = p.rainIntensity;
        state.groundWetness = p.groundWetness;
        state.lensWetness = p.lensTarget;
        state.actorWetness = state.underShelter ? 0.1 : p.rainIntensity * 0.85;
        state.fogDensity = p.fogDensity;
        state.fogColor = [...p.fogColor];
        state.ambientSky = [...p.ambientSky];
        state.ambientGround = [...p.ambientGround];
        state.sunColor = [...p.sunColor];
        state.sunIntensity = p.sunIntensity;
        state.exposure = p.exposure;
        state.bloomIntensity = p.bloomIntensity;
        state.warmGrade = p.warmGrade;
      }
    },
    cyclePreset() {
      const idx = (order.indexOf(activeId) + 1) % order.length;
      this.setPreset(order[idx], false);
      return activeId;
    },
    update(dt, { underShelter = false } = {}) {
      const d = Math.min(Math.max(0, dt), 0.05);
      const p = presets[activeId];
      const blend = 1 - Math.exp(-d * 3.5);
      state.underShelter = Boolean(underShelter);
      state.rainIntensity = lerp(state.rainIntensity, p.rainIntensity, blend);
      state.groundWetness = lerp(state.groundWetness, p.groundWetness, blend);
      const targetLens = state.underShelter ? p.lensTarget * 0.25 : p.lensTarget;
      state.lensWetness = lerp(state.lensWetness, targetLens, 1 - Math.exp(-d * (targetLens > state.lensWetness ? 1.8 : 3.2)));
      const targetActorWet = state.underShelter ? 0.0 : p.rainIntensity * 0.92;
      const wetRate = state.underShelter ? 0.65 : 1.4;
      state.actorWetness = lerp(state.actorWetness, targetActorWet, 1 - Math.exp(-d * wetRate));
      state.fogDensity = lerp(state.fogDensity, p.fogDensity, blend);
      lerp3(state.fogColor, p.fogColor, blend);
      lerp3(state.ambientSky, p.ambientSky, blend);
      lerp3(state.ambientGround, p.ambientGround, blend);
      lerp3(state.sunColor, p.sunColor, blend);
      state.sunIntensity = lerp(state.sunIntensity, p.sunIntensity, blend);
      state.exposure = lerp(state.exposure, p.exposure, blend);
      state.bloomIntensity = lerp(state.bloomIntensity, p.bloomIntensity, blend);
      state.warmGrade = lerp(state.warmGrade, p.warmGrade, blend);

      state.lightningFlash = Math.max(0, state.lightningFlash - d * 4.5);
      if (p.lightningRate > 0) {
        lightningCooldown -= d;
        if (lightningCooldown <= 0) {
          state.lightningFlash = 0.92;
          lightningCooldown = 2.8 + (1.0 / Math.max(0.05, p.lightningRate)) * 0.65;
        }
      }
      return state;
    },
  };
}

// ---------------------------------------------------------------------------
// 7. Eye-Level 2.5D Camera Rig (Z-Depth Street Swivel + Roll Hit Shake)
// ---------------------------------------------------------------------------
export function createCinematic25DCameraRig(THREE, options = {}) {
  const fovDeg = options.fovDeg ?? 37;
  const baseDist = options.baseDist ?? 11.2;
  const baseHeight = options.baseHeight ?? 2.05;
  const lookHeight = options.lookHeight ?? 1.45;
  const camera = new THREE.PerspectiveCamera(fovDeg, options.aspect ?? 16 / 9, 0.1, 160);

  let trauma = 0;
  let shakeTime = 0;
  let lastRollDeg = 0;
  let swivelYaw = 0;
  const targetPos = new THREE.Vector3(0, lookHeight, 0);

  return {
    camera,
    get lastRollDeg() { return lastRollDeg; },
    get swivelYawDeg() { return (swivelYaw * 180) / Math.PI; },
    addTrauma(amount = 0.45) {
      trauma = Math.min(1.0, trauma + amount);
    },
    update(dt, focus = { x: 0, y: 0, z: 0, facing: 1, inDepthAlley: false }) {
      const d = Math.min(Math.max(0, dt), 0.05);
      shakeTime += d;
      trauma = Math.max(0, trauma - d * 2.4);

      // Smooth Z-depth alley swivel: keeps horizontal side-scroller readability as player walks deeper in -Z
      const depthNorm = Math.max(0, Math.min(1, (-focus.z - 0.5) / 4.0));
      const targetSwivel = (focus.inDepthAlley ? 0.28 : 0.16) * depthNorm;
      swivelYaw += (targetSwivel - swivelYaw) * (1 - Math.exp(-d * 5.0));

      const lookX = focus.x + (focus.facing ?? 1) * 0.55;
      const lookY = focus.y + lookHeight;
      const lookZ = focus.z;
      targetPos.x += (lookX - targetPos.x) * (1 - Math.exp(-d * 7.5));
      targetPos.y += (lookY - targetPos.y) * (1 - Math.exp(-d * 7.5));
      targetPos.z += (lookZ - targetPos.z) * (1 - Math.exp(-d * 7.5));

      const shakeSq = trauma * trauma;
      const offX = Math.sin(shakeTime * 47.0) * 0.16 * shakeSq;
      const offY = Math.cos(shakeTime * 53.0) * 0.12 * shakeSq;
      const rollRad = Math.sin(shakeTime * 41.0) * 0.022 * shakeSq;
      lastRollDeg = (rollRad * 180) / Math.PI;

      const camDist = baseDist - depthNorm * 1.1;
      camera.position.set(
        targetPos.x + Math.sin(swivelYaw) * camDist + offX,
        targetPos.y + (baseHeight - lookHeight) + offY,
        targetPos.z + Math.cos(swivelYaw) * camDist
      );
      camera.lookAt(targetPos);
      camera.rotation.z += rollRad;
      camera.updateMatrixWorld(true);
    },
  };
}

// ---------------------------------------------------------------------------
// 8. Always-Landscape Auto-Rotated Portrait Stage & Un-Inverted 5-Way D-Pad
// ---------------------------------------------------------------------------
export function mapScreenDeltaToLandscapeDpad(dxScreen, dyScreen, autoRotatedLandscape, radiusPx = 58) {
  // When stage is rotated +90deg CW in portrait mode, screen +Y maps to landscape +X, screen -X maps to landscape +Y (down)!
  const lx = autoRotatedLandscape ? dyScreen : dxScreen;
  const ly = autoRotatedLandscape ? -dxScreen : dyScreen;
  const dist = Math.hypot(lx, ly);
  if (dist < radiusPx * 0.16) {
    return { x: 0, y: 0, moveX: 0, moveY: 0, up: false, down: false, left: false, right: false };
  }
  const nx = Math.max(-1, Math.min(1, lx / Math.max(1, radiusPx)));
  const ny = Math.max(-1, Math.min(1, ly / Math.max(1, radiusPx)));
  // moveX/moveY follow Cartesian game-world convention (+moveY = Up/North, matching ALWAYS-LANDSCAPE-DPAD-01!)
  const moveX = Number(nx.toFixed(3));
  const moveY = Number((-ny).toFixed(3));
  return {
    x: moveX,
    y: Number(ny.toFixed(3)),
    moveX,
    moveY,
    right: nx > 0.28,
    left: nx < -0.28,
    down: ny > 0.28,
    up: ny < -0.28,
  };
}

export function createAlwaysLandscapeDpadRig(options = {}) {
  const stageEl = options.stageEl || null;
  const dpadSizePx = Math.max(116, Number(options.dpadSizePx || 124));
  const actionBtnPx = Math.max(46, Number(options.actionBtnPx || 52));
  const minAspect = options.minAspect ?? 16 / 9;
  const maxAspect = options.maxAspect ?? 2.25;
  let autoRotated = false;
  let stageW = 1280;
  let stageH = 720;

  function applyLayout(vw, vh) {
    autoRotated = vh > vw;
    const availW = Math.max(1, autoRotated ? vh : vw);
    const availH = Math.max(1, autoRotated ? vw : vh);
    const availAspect = availW / availH;
    // Fill modern widescreen phones cleanly inside [16:9, 2.25] for 100% area coverage & 0 dead-void bars
    const clampedAspect = Math.max(minAspect, Math.min(maxAspect, availAspect));
    if (availAspect > clampedAspect) {
      stageH = Math.round(availH);
      stageW = Math.round(availH * clampedAspect);
    } else {
      stageW = Math.round(availW);
      stageH = Math.round(availW / clampedAspect);
    }
    if (stageEl) {
      stageEl.style.width = `${stageW}px`;
      stageEl.style.height = `${stageH}px`;
      stageEl.style.position = 'fixed';
      stageEl.style.left = '50%';
      stageEl.style.top = '50%';
      stageEl.style.transformOrigin = 'center center';
      stageEl.style.transform = autoRotated
        ? 'translate(-50%, -50%) rotate(90deg)'
        : 'translate(-50%, -50%)';
      stageEl.style.touchAction = 'none';
    }
    return { autoRotated, stageW, stageH, aspect: stageW / Math.max(1, stageH) };
  }

  function probeDpadDirections() {
    const r = dpadSizePx * 0.5;
    // Screen-space swipe vectors corresponding to landscape Up/Down/Left/Right/Up-Right
    const probe = (lx, ly) => {
      const sx = autoRotated ? -ly : lx;
      const sy = autoRotated ? lx : ly;
      return mapScreenDeltaToLandscapeDpad(sx, sy, autoRotated, r);
    };
    return {
      up: probe(0, -r * 0.85),
      down: probe(0, r * 0.85),
      left: probe(-r * 0.85, 0),
      right: probe(r * 0.85, 0),
      up_right: probe(r * 0.72, -r * 0.72),
    };
  }

  function getViewportTelemetry(vw, vh, extra = {}) {
    return {
      viewport_w: vw,
      viewport_h: vh,
      stage_css_w: stageW,
      stage_css_h: stageH,
      stage_w: stageW,
      stage_h: stageH,
      auto_rotated_landscape: autoRotated,
      dpad_size_css_px: dpadSizePx,
      action_btn_min_css_px: actionBtnPx,
      dpad_probe: probeDpadDirections(),
      ...extra,
    };
  }

  return {
    applyLayout,
    mapScreenDelta: (dx, dy) => mapScreenDeltaToLandscapeDpad(dx, dy, autoRotated, dpadSizePx * 0.5),
    probeDpadDirections,
    getViewportTelemetry,
    get autoRotated() { return autoRotated; },
    get stageW() { return stageW; },
    get stageH() { return stageH; },
  };
}

export function createNativeHdGpuGovernor(options = {}) {
  const maxDesktopDpr = options.maxDesktopDpr ?? 2.0;
  const maxMobileDpr = options.maxMobileDpr ?? 1.75;
  const minShortEdgePx = Math.max(720, options.minShortEdgePx ?? 720);
  const minScenePixels = Math.max(921600, options.minScenePixels ?? 921600);
  const maxScenePixels = options.maxScenePixels ?? 2_250_000;
  return {
    resolveDpr(rawDpr = 1, isMobile = false) {
      const cap = isMobile ? maxMobileDpr : maxDesktopDpr;
      return Math.max(1.0, Math.min(cap, Number(rawDpr) || 1.0));
    },
    resolveSceneResolution(stageW, stageH, isMobile = false) {
      const aspect = Math.max(1.2, Math.min(2.35, Number(stageW || 1280) / Math.max(1, Number(stageH || 720))));
      let targetH = isMobile ? minShortEdgePx : Math.max(minShortEdgePx, Math.min(1080, Math.round(stageH || 720)));
      let targetW = Math.round(targetH * aspect);
      if (targetW * targetH < minScenePixels) {
        const boost = Math.sqrt(minScenePixels / Math.max(1, targetW * targetH));
        targetH = Math.ceil(targetH * boost);
        targetW = Math.round(targetH * aspect);
      }
      if (targetW * targetH > maxScenePixels) {
        const shrink = Math.sqrt(maxScenePixels / Math.max(1, targetW * targetH));
        targetH = Math.max(minShortEdgePx, Math.floor(targetH * shrink));
        targetW = Math.round(targetH * aspect);
      }
      return { width: targetW, height: targetH };
    },
  };
}

export function collectRuntimeGpuTelemetry(renderer, postPipeline, actors = [], extra = {}) {
  const rtW = postPipeline?.sceneRT?.width || renderer?.domElement?.width || 1280;
  const rtH = postPipeline?.sceneRT?.height || renderer?.domElement?.height || 720;
  const actorTris = (Array.isArray(actors) ? actors : []).reduce(
    (sum, a) => sum + Number(a?.totalTriangles || 0),
    0
  );
  return {
    scene_wh: [rtW, rtH],
    scene_short_edge_px: Math.min(rtW, rtH),
    scene_pixels: rtW * rtH,
    main_pass_draw_calls: Number(postPipeline?.lastMainPassDrawCalls || renderer?.info?.render?.calls || 0),
    shadow_pass_draw_calls: Number(extra.shadow_pass_draw_calls ?? 0),
    continuous_cpu_vbo_uploads: Number(extra.continuous_cpu_vbo_uploads ?? 0),
    backdrop_filter_overlays: Number(extra.backdrop_filter_overlays ?? 0),
    canvas2d_shadow_blur_calls: Number(extra.canvas2d_shadow_blur_calls ?? 0),
    actor_render_mode: 'realtime_3d_glb',
    actor_mesh_triangles: actorTris,
    ...extra,
  };
}

// ---------------------------------------------------------------------------
// 9. Zero-CPU-Upload GPU Rain Field with Shelter-Zone AABB Cutouts
// ---------------------------------------------------------------------------
const MAX_RAIN_SHELTERS = 4;

const GPU_RAIN_VS = /* glsl */ `
  attribute vec4 aSeed;
  uniform float uTime;
  uniform float uRainIntensity;
  uniform float uWindX;
  uniform vec3 uBoundsMin;
  uniform vec3 uBoundsSize;
  uniform int uShelterCount;
  uniform vec4 uShelterXZ[${MAX_RAIN_SHELTERS}];
  uniform vec2 uShelterY[${MAX_RAIN_SHELTERS}];
  out float vAlpha;

  void main() {
    float speed = 13.5 + aSeed.w * 7.5;
    float fall = fract(aSeed.y - uTime * (speed / max(uBoundsSize.y, 1.0)));
    float y = uBoundsMin.y + fall * uBoundsSize.y;
    float x = uBoundsMin.x + fract(aSeed.x + uTime * (uWindX / max(uBoundsSize.x, 1.0))) * uBoundsSize.x;
    float z = uBoundsMin.z + aSeed.z * uBoundsSize.z;

    float isTail = position.y;
    vec3 wp = vec3(x - isTail * uWindX * 0.045, y + isTail * 0.55, z);

    float sheltered = 0.0;
    for (int i = 0; i < ${MAX_RAIN_SHELTERS}; i++) {
      if (i >= uShelterCount) break;
      vec4 xz = uShelterXZ[i];
      vec2 yr = uShelterY[i];
      if (wp.x >= xz.x && wp.x <= xz.y && wp.z >= xz.z && wp.z <= xz.w && wp.y <= yr.y) {
        sheltered = 1.0;
      }
    }
    vAlpha = uRainIntensity * (1.0 - sheltered) * mix(0.36, 0.05, isTail) * smoothstep(0.0, 0.08, fall);
    gl_Position = projectionMatrix * viewMatrix * vec4(wp, 1.0);
  }
`;

const GPU_RAIN_FS = /* glsl */ `
  precision mediump float;
  uniform vec3 uColor;
  in float vAlpha;
  out vec4 fragColor;
  void main() {
    if (vAlpha < 0.01) discard;
    fragColor = vec4(uColor, vAlpha);
  }
`;

export function createGpuRainField(THREE, options = {}) {
  const count = Math.max(64, Math.min(2400, Number(options.count || 720)));
  const boundsMin = options.boundsMin || [-18, 0, -5];
  const boundsSize = options.boundsSize || [36, 12, 10];
  const positions = new Float32Array(count * 2 * 3);
  const seeds = new Float32Array(count * 2 * 4);

  let s = 1337;
  const rand = () => {
    s = (s * 16807) % 2147483647;
    return (s - 1) / 2147483646;
  };
  for (let i = 0; i < count; i++) {
    const sx = rand(), sy = rand(), sz = rand(), sw = rand();
    for (let v = 0; v < 2; v++) {
      const pi = (i * 2 + v) * 3;
      positions[pi] = 0;
      positions[pi + 1] = v; // 0 = head, 1 = tail
      positions[pi + 2] = 0;
      const si = (i * 2 + v) * 4;
      seeds[si] = sx;
      seeds[si + 1] = sy;
      seeds[si + 2] = sz;
      seeds[si + 3] = sw;
    }
  }

  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.BufferAttribute(positions, 3));
  geo.setAttribute('aSeed', new THREE.BufferAttribute(seeds, 4));

  const shelterXZ = Array.from({ length: MAX_RAIN_SHELTERS }, () => new THREE.Vector4());
  const shelterY = Array.from({ length: MAX_RAIN_SHELTERS }, () => new THREE.Vector2());
  const shelters = Array.isArray(options.shelters) ? options.shelters : [];
  for (let i = 0; i < Math.min(MAX_RAIN_SHELTERS, shelters.length); i++) {
    const sh = shelters[i];
    shelterXZ[i].set(sh.xMin ?? 0, sh.xMax ?? 0, sh.zMin ?? -4, sh.zMax ?? 4);
    shelterY[i].set(sh.yMin ?? 0, sh.yMax ?? 3.6);
  }

  const mat = new THREE.ShaderMaterial({
    glslVersion: THREE.GLSL3,
    vertexShader: GPU_RAIN_VS,
    fragmentShader: GPU_RAIN_FS,
    transparent: true,
    depthWrite: false,
    blending: THREE.AdditiveBlending,
    uniforms: {
      uTime: { value: 0 },
      uRainIntensity: { value: 0.72 },
      uWindX: { value: options.windX ?? -2.4 },
      uBoundsMin: { value: new THREE.Vector3(...boundsMin) },
      uBoundsSize: { value: new THREE.Vector3(...boundsSize) },
      uShelterCount: { value: Math.min(MAX_RAIN_SHELTERS, shelters.length) },
      uShelterXZ: { value: shelterXZ },
      uShelterY: { value: shelterY },
      uColor: { value: new THREE.Color(options.color ?? 0x8cc2e0) },
    },
  });

  const mesh = new THREE.LineSegments(geo, mat);
  mesh.frustumCulled = false;

  return {
    mesh,
    material: mat,
    update(timeSec, rainIntensity, windX) {
      mat.uniforms.uTime.value = timeSec;
      mat.uniforms.uRainIntensity.value = Math.max(0, Math.min(1, Number(rainIntensity) || 0));
      if (windX !== undefined) mat.uniforms.uWindX.value = windX;
      mesh.visible = mat.uniforms.uRainIntensity.value > 0.02;
    },
    dispose() {
      geo.dispose();
      mat.dispose();
    },
  };
}

// ---------------------------------------------------------------------------
// 10. Volumetric Practical Light Cones (`createVolumetricLightCone`)
// ---------------------------------------------------------------------------
const VOL_CONE_VS = /* glsl */ `
  out vec2 vUv;
  out vec3 vNormalW;
  out vec3 vViewDir;
  void main() {
    vUv = uv;
    vec4 wp = modelMatrix * vec4(position, 1.0);
    vNormalW = normalize(mat3(modelMatrix) * normal);
    vViewDir = normalize(cameraPosition - wp.xyz);
    gl_Position = projectionMatrix * viewMatrix * wp;
  }
`;

const VOL_CONE_FS = /* glsl */ `
  precision mediump float;
  uniform vec3 uColor;
  uniform float uIntensity;
  in vec2 vUv;
  in vec3 vNormalW;
  in vec3 vViewDir;
  out vec4 fragColor;
  void main() {
    float fresnel = pow(abs(dot(normalize(vNormalW), normalize(vViewDir))), 1.75);
    float vertFade = smoothstep(0.0, 0.22, vUv.y) * smoothstep(1.0, 0.12, vUv.y);
    float alpha = fresnel * vertFade * uIntensity;
    if (alpha < 0.004) discard;
    fragColor = vec4(uColor * alpha, alpha);
  }
`;

export function createVolumetricLightCone(THREE, options = {}) {
  const height = options.height ?? 6.5;
  const radius = options.radius ?? 2.4;
  const geo = new THREE.ConeGeometry(radius, height, 20, 1, true);
  geo.translate(0, -height * 0.5, 0);
  const mat = new THREE.ShaderMaterial({
    glslVersion: THREE.GLSL3,
    vertexShader: VOL_CONE_VS,
    fragmentShader: VOL_CONE_FS,
    transparent: true,
    depthWrite: false,
    side: THREE.DoubleSide,
    blending: THREE.AdditiveBlending,
    uniforms: {
      uColor: { value: new THREE.Color(options.color ?? 0xffaa44) },
      uIntensity: { value: options.intensity ?? 0.26 },
    },
  });
  const mesh = new THREE.Mesh(geo, mat);
  mesh.frustumCulled = false;
  return {
    mesh,
    material: mat,
    setIntensity(v) {
      mat.uniforms.uIntensity.value = Math.max(0, Number(v) || 0);
    },
    dispose() {
      geo.dispose();
      mat.dispose();
    },
  };
}

// ---------------------------------------------------------------------------
// 11. NearestFilter 48-TPM Architectural Pixel-PBR Texture Factory
// ---------------------------------------------------------------------------
export function createPixelPbrTextureFactory(THREE) {
  const makeCanvasTex = (w, h, drawFn, repeatX = 1, repeatY = 1) => {
    const c = document.createElement('canvas');
    c.width = w;
    c.height = h;
    const ctx = c.getContext('2d');
    drawFn(ctx, w, h);
    const tex = new THREE.CanvasTexture(c);
    tex.magFilter = THREE.NearestFilter;
    tex.minFilter = THREE.NearestFilter;
    tex.generateMipmaps = false;
    tex.wrapS = THREE.RepeatWrapping;
    tex.wrapT = THREE.RepeatWrapping;
    tex.repeat.set(repeatX, repeatY);
    tex.colorSpace = THREE.SRGBColorSpace;
    tex.needsUpdate = true;
    return tex;
  };

  return {
    createRivetedPlate(opts = {}) {
      const base = opts.baseColor || '#262b30';
      const rust = opts.accentColor || '#4d3124';
      const seam = opts.seamColor || '#13161a';
      const rivet = opts.rivetColor || '#4a5560';
      return makeCanvasTex(64, 64, (ctx, w, h) => {
        ctx.fillStyle = base;
        ctx.fillRect(0, 0, w, h);
        for (let y = 0; y < h; y += 2) {
          for (let x = 0; x < w; x += 2) {
            const hash = Math.sin(x * 12.9898 + y * 78.233) * 43758.5453;
            const n = hash - Math.floor(hash);
            if (n > 0.80) {
              ctx.fillStyle = rust;
              ctx.fillRect(x, y, 2, 2);
            } else if (n < 0.14) {
              ctx.fillStyle = seam;
              ctx.fillRect(x, y, 2, 2);
            }
          }
        }
        ctx.fillStyle = seam;
        ctx.fillRect(0, 31, w, 2);
        ctx.fillRect(31, 0, 2, h);
        ctx.fillStyle = rivet;
        for (const rx of [4, 26, 36, 58]) {
          for (const ry of [4, 26, 36, 58]) {
            ctx.fillRect(rx, ry, 2, 2);
          }
        }
      }, opts.repeatX ?? 2, opts.repeatY ?? 2);
    },
    createHazardStripe(opts = {}) {
      const dark = opts.darkColor || '#181a1d';
      const stripe = opts.stripeColor || '#c98426';
      return makeCanvasTex(64, 16, (ctx, w, h) => {
        ctx.fillStyle = dark;
        ctx.fillRect(0, 0, w, h);
        ctx.fillStyle = stripe;
        for (let x = -16; x < w + 16; x += 16) {
          for (let y = 0; y < h; y++) {
            ctx.fillRect(x + y, y, 7, 1);
          }
        }
      }, opts.repeatX ?? 4, opts.repeatY ?? 1);
    },
    createWindowFacade(opts = {}) {
      const wall = opts.wallColor || '#1e242c';
      const mortar = opts.mortarColor || '#12161c';
      const warm = opts.warmColor || '#f2ad54';
      const cool = opts.coolColor || '#58c7d4';
      const unlit = opts.unlitColor || '#0c1118';
      const cols = opts.cols ?? 4;
      const rows = opts.rows ?? 3;
      const diffuse = makeCanvasTex(128, 96, (ctx, w, h) => {
        ctx.fillStyle = wall;
        ctx.fillRect(0, 0, w, h);
        ctx.fillStyle = mortar;
        for (let y = 0; y < h; y += 6) ctx.fillRect(0, y, w, 1);
        const cw = Math.floor(w / cols);
        const ch = Math.floor(h / rows);
        for (let r = 0; r < rows; r++) {
          for (let c = 0; c < cols; c++) {
            const lit = ((r * 7 + c * 13) % 5) !== 0;
            const col = !lit ? unlit : ((r + c) % 3 === 0 ? cool : warm);
            ctx.fillStyle = mortar;
            ctx.fillRect(c * cw + 5, r * ch + 5, cw - 10, ch - 10);
            ctx.fillStyle = col;
            ctx.fillRect(c * cw + 7, r * ch + 7, cw - 14, ch - 14);
            ctx.fillStyle = mortar;
            ctx.fillRect(c * cw + Math.floor(cw / 2), r * ch + 7, 2, ch - 14);
            ctx.fillRect(c * cw + 7, r * ch + Math.floor(ch / 2), cw - 14, 2);
          }
        }
      }, opts.repeatX ?? 1, opts.repeatY ?? 1);

      const emissive = makeCanvasTex(128, 96, (ctx, w, h) => {
        ctx.fillStyle = '#000000';
        ctx.fillRect(0, 0, w, h);
        const cw = Math.floor(w / cols);
        const ch = Math.floor(h / rows);
        for (let r = 0; r < rows; r++) {
          for (let c = 0; c < cols; c++) {
            const lit = ((r * 7 + c * 13) % 5) !== 0;
            if (!lit) continue;
            ctx.fillStyle = (r + c) % 3 === 0 ? cool : warm;
            ctx.fillRect(c * cw + 7, r * ch + 7, cw - 14, ch - 14);
            ctx.fillStyle = '#000000';
            ctx.fillRect(c * cw + Math.floor(cw / 2), r * ch + 7, 2, ch - 14);
            ctx.fillRect(c * cw + 7, r * ch + Math.floor(ch / 2), cw - 14, 2);
          }
        }
      }, opts.repeatX ?? 1, opts.repeatY ?? 1);
      return { diffuse, emissive };
    },
  };
}
