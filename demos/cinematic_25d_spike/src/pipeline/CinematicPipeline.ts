import * as THREE from 'three';
import { SpikeParams, SpotlightDef, ViewMode } from '../types';

export const LOW_W = 640;
export const LOW_H = 360;
const HALF_W = 320;
const HALF_H = 180;
const QUARTER_W = 160;
const QUARTER_H = 90;
const ANAMORPHIC_W = 320;
const ANAMORPHIC_H = 90;
const MAX_VOL_SPOTS = 5;

const FULLSCREEN_VS = /* glsl */ `
  out vec2 vUv;
  void main() {
    vUv = uv;
    gl_Position = vec4(position.xy, 0.0, 1.0);
  }
`;

// T5: Half-Resolution (320x180) Sculpted Chiaroscuro Volumetric Spotlights + Alley Cyan Backlight
// Restrained, sharp mist shafts (maxCap <= 0.28) — ZERO chalky opaque yellow triangles!
const VOLUMETRIC_FS = /* glsl */ `
  precision highp float;

  in vec2 vUv;

  uniform sampler2D uDepthTex;
  uniform mat4 uInvViewProj;
  uniform vec3 uCamPos;
  uniform float uTime;
  uniform float uVolIntensity;
  uniform float uFogTransmittance;

  uniform int uSpotCount;
  uniform vec4 uSpotPosRange[${MAX_VOL_SPOTS}];     // xyz=pos, w=range
  uniform vec4 uSpotDirOuter[${MAX_VOL_SPOTS}];     // xyz=dir, w=outerCos
  uniform vec4 uSpotColInt[${MAX_VOL_SPOTS}];       // rgb=color, w=intensity
  uniform float uSpotInnerCos[${MAX_VOL_SPOTS}];

  out vec4 fragColor;

  float hash31(vec3 p) {
    p = fract(p * 0.1031);
    p += dot(p, p.yzx + 33.33);
    return fract((p.x + p.y) * p.z);
  }

  float noise3D(vec3 p) {
    vec3 i = floor(p);
    vec3 f = fract(p);
    f = f * f * (3.0 - 2.0 * f);
    float n000 = hash31(i + vec3(0,0,0));
    float n100 = hash31(i + vec3(1,0,0));
    float n010 = hash31(i + vec3(0,1,0));
    float n110 = hash31(i + vec3(1,1,0));
    float n001 = hash31(i + vec3(0,0,1));
    float n101 = hash31(i + vec3(1,0,1));
    float n011 = hash31(i + vec3(0,1,1));
    float n111 = hash31(i + vec3(1,1,1));
    float nx00 = mix(n000, n100, f.x);
    float nx10 = mix(n010, n110, f.x);
    float nx01 = mix(n001, n101, f.x);
    float nx11 = mix(n011, n111, f.x);
    float nxy0 = mix(nx00, nx10, f.y);
    float nxy1 = mix(nx01, nx11, f.y);
    return mix(nxy0, nxy1, f.z);
  }

  float fbmMist(vec3 p) {
    float v = 0.0;
    v += 0.62 * noise3D(p);
    v += 0.38 * noise3D(p * 2.17 + vec3(4.1, 1.7, 2.9));
    return v;
  }

  float ign(vec2 fragCoord) {
    vec3 magic = vec3(0.06711056, 0.00583715, 52.9829189);
    return fract(magic.z * fract(dot(fragCoord, magic.xy)));
  }

  void main() {
    float depth = texture(uDepthTex, vUv).r;
    vec4 clipPos = vec4(vUv * 2.0 - 1.0, depth * 2.0 - 1.0, 1.0);
    vec4 worldH = uInvViewProj * clipPos;
    vec3 sceneWorld = worldH.xyz / max(worldH.w, 1e-5);

    vec3 rayVec = sceneWorld - uCamPos;
    float sceneDist = length(rayVec);
    vec3 rayDir = rayVec / max(sceneDist, 1e-4);

    float marchStart = 3.2;
    float marchEnd = min(sceneDist, 23.0);
    if (marchEnd <= marchStart || uVolIntensity <= 0.001) {
      fragColor = vec4(0.0, 0.0, 0.0, 1.0);
      return;
    }

    const int STEPS = 32;
    float stepLen = (marchEnd - marchStart) / float(STEPS);
    float jitter = ign(gl_FragCoord.xy);

    vec3 accum = vec3(0.0);

    for (int s = 0; s < STEPS; s++) {
      float t = marchStart + (float(s) + jitter) * stepLen;
      vec3 p = uCamPos + rayDir * t;

      // Drifting 3D rain-mist filaments (driven by vfxTime so mist drifts during hitstop!)
      vec3 mistCoord = p * 0.56 + vec3(uTime * 0.32, uTime * 1.10, uTime * 0.12);
      float mist = 0.42 + 0.76 * fbmMist(mistCoord);

      for (int i = 0; i < ${MAX_VOL_SPOTS}; i++) {
        if (i >= uSpotCount) break;
        vec3 sPos = uSpotPosRange[i].xyz;
        float sRange = uSpotPosRange[i].w;
        vec3 sDir = normalize(uSpotDirOuter[i].xyz);
        float outerCos = uSpotDirOuter[i].w;
        float innerCos = uSpotInnerCos[i];
        vec3 sCol = uSpotColInt[i].rgb;
        float sInt = uSpotColInt[i].w;

        vec3 fromSpot = p - sPos;
        float dist = length(fromSpot);
        if (dist > sRange) continue;

        vec3 dirFromSpot = fromSpot / max(dist, 1e-4);
        float cosAng = dot(dirFromSpot, sDir);
        if (cosAng < outerCos) continue;

        // Sharp, sculpted cinema beam falloff (tight core, clean feathered edge)
        float cone = smoothstep(outerCos, max(outerCos + 0.015, innerCos), cosAng);
        cone = pow(cone, 1.35);
        float distFade = pow(clamp(1.0 - dist / sRange, 0.0, 1.0), 1.95);

        // Henyey-Greenstein forward scattering + gentle side-view rain mist
        float cosTheta = dot(rayDir, dirFromSpot);
        float g = 0.42;
        float hg = (1.0 - g * g) / (4.0 * 3.14159 * pow(max(0.18, 1.0 + g * g - 2.0 * g * cosTheta), 1.5));
        float phase = 0.16 + hg * 1.40;

        accum += sCol * sInt * cone * distFade * mist * phase * stepLen * 0.85;
      }
    }

    // Strict optical density cap (<= 0.28) so beams remain delicate translucent shafts, NEVER milky yellow washout!
    float maxCap = mix(0.30, 0.21, clamp(uFogTransmittance, 0.0, 1.0));
    accum = min(accum * uVolIntensity, vec3(maxCap));
    fragColor = vec4(accum, 1.0);
  }
`;

// 50mm Anamorphic Depth of Field Pass (640x360)
// Keeps hero (z=0) & playable street (-2.2 <= z <= +2.25) 100% razor-sharp (CoC = 0),
// applies creamy 24-tap Vogel bokeh to far megastructures (z < -2.35) AND gentle foreground bokeh to framing girders (z > +2.35)!
const DOF_FS = /* glsl */ `
  precision highp float;

  in vec2 vUv;

  uniform sampler2D uColorTex;
  uniform sampler2D uDepthTex;
  uniform mat4 uInvViewProj;
  uniform vec2 uTexelSize;
  uniform float uDofStrength;

  out vec4 fragColor;

  float getWorldZ(vec2 uv) {
    float d = texture(uDepthTex, uv).r;
    if (d >= 0.9999) return -32.0;
    vec4 clip = vec4(uv * 2.0 - 1.0, d * 2.0 - 1.0, 1.0);
    vec4 wh = uInvViewProj * clip;
    return wh.z / max(wh.w, 1e-5);
  }

  void main() {
    vec3 centerCol = texture(uColorTex, vUv).rgb;
    if (uDofStrength <= 0.001) {
      fragColor = vec4(centerCol, 1.0);
      return;
    }

    float wz = getWorldZ(vUv);

    // 1. Far-background bokeh (creamy 24-tap bokeh on far skyline, monorail & megastructures behind z < -4.2)
    float farCoc = smoothstep(4.2, 13.5, -wz) * uDofStrength * 2.75;
    // 2. Subtle near-foreground bokeh ONLY on extreme foreground framing girders (wz > 2.35, NEVER touching z=0 hero!)
    float nearCoc = smoothstep(2.35, 3.25, wz) * uDofStrength * 1.15;

    float coc = max(farCoc, nearCoc);
    if (coc < 0.12) {
      fragColor = vec4(centerCol, 1.0);
      return;
    }

    bool isNear = nearCoc > farCoc;

    vec3 accum = centerCol * 1.25;
    float weightSum = 1.25;
    const int TAPS = 24;
    const float GOLDEN_ANGLE = 2.39996323;

    for (int i = 0; i < TAPS; i++) {
      float frac = (float(i) + 0.5) / float(TAPS);
      float r = sqrt(frac) * coc;
      float ang = float(i) * GOLDEN_ANGLE;
      // Subtle 1.18x vertical anamorphic oval bokeh squeeze!
      vec2 off = vec2(cos(ang) * 0.92, sin(ang) * 1.14) * r * uTexelSize;
      vec2 tapUv = clamp(vUv + off, vec2(0.001), vec2(0.999));

      float tapZ = getWorldZ(tapUv);
      float w = 0.0;
      if (isNear) {
        // Near foreground girder softly blends with surrounding scene without bleeding over hero
        float tapNear = smoothstep(2.1, 3.2, tapZ);
        w = (0.25 + 0.75 * tapNear) * (1.0 - 0.35 * frac);
      } else {
        // Far background rejects playable street/hero pixels strictly so silhouettes stay razor crisp!
        float tapFar = smoothstep(3.8, 14.5, -tapZ);
        w = step(0.05, tapFar) * (0.45 + 0.55 * tapFar) * (1.0 - 0.35 * frac);
      }
      accum += texture(uColorTex, tapUv).rgb * w;
      weightSum += w;
    }

    fragColor = vec4(accum / weightSum, 1.0);
  }
`;

// Selective Bloom Bright Extract
const BLOOM_EXTRACT_FS = /* glsl */ `
  precision highp float;
  in vec2 vUv;
  uniform sampler2D uColorTex;
  uniform float uThreshold;
  out vec4 fragColor;

  void main() {
    vec3 c = texture(uColorTex, vUv).rgb;
    float luma = dot(c, vec3(0.2126, 0.7152, 0.0722));
    float soft = clamp((luma - uThreshold) / max(0.35, uThreshold), 0.0, 1.0);
    vec3 bright = max(c - vec3(uThreshold * 0.72), vec3(0.0)) * soft;
    fragColor = vec4(min(bright, vec3(5.0)), 1.0);
  }
`;

// Separable 9-tap Gaussian Blur
const BLUR_FS = /* glsl */ `
  precision highp float;
  in vec2 vUv;
  uniform sampler2D uTex;
  uniform vec2 uStep;
  out vec4 fragColor;

  void main() {
    vec3 c = texture(uTex, vUv).rgb * 0.227027;
    c += texture(uTex, clamp(vUv + uStep * 1.0, vec2(0.001), vec2(0.999))).rgb * 0.1945946;
    c += texture(uTex, clamp(vUv - uStep * 1.0, vec2(0.001), vec2(0.999))).rgb * 0.1945946;
    c += texture(uTex, clamp(vUv + uStep * 2.0, vec2(0.001), vec2(0.999))).rgb * 0.1216216;
    c += texture(uTex, clamp(vUv - uStep * 2.0, vec2(0.001), vec2(0.999))).rgb * 0.1216216;
    c += texture(uTex, clamp(vUv + uStep * 3.0, vec2(0.001), vec2(0.999))).rgb * 0.054054;
    c += texture(uTex, clamp(vUv - uStep * 3.0, vec2(0.001), vec2(0.999))).rgb * 0.054054;
    c += texture(uTex, clamp(vUv + uStep * 4.0, vec2(0.001), vec2(0.999))).rgb * 0.016216;
    c += texture(uTex, clamp(vUv - uStep * 4.0, vec2(0.001), vec2(0.999))).rgb * 0.016216;
    fragColor = vec4(c, 1.0);
  }
`;

// Signature The Last Night Anamorphic Horizontal Lens Flare Pass (wide 1D horizontal stretch + subtle cyan/amber prism tint!)
const ANAMORPHIC_STREAK_FS = /* glsl */ `
  precision highp float;
  in vec2 vUv;
  uniform sampler2D uTex;
  uniform float uStepX;
  uniform float uTintPhase; // 0.0 = first pass (pure wide blur), 1.0 = final pass (subtle cinema cyan/amber anamorphic tint)
  out vec4 fragColor;

  void main() {
    // Wide 13-tap 1D horizontal exponential kernel (stretches bright neon/headlights into crisp anamorphic streaks!)
    vec3 sum = texture(uTex, vUv).rgb * 0.16;
    float wSum = 0.16;
    for (int i = 1; i <= 6; i++) {
      float fi = float(i);
      float w = exp(-fi * 0.34) * 0.15;
      float off = fi * uStepX;
      vec3 leftS = texture(uTex, clamp(vUv - vec2(off, 0.0), vec2(0.001), vec2(0.999))).rgb;
      vec3 rightS = texture(uTex, clamp(vUv + vec2(off, 0.0), vec2(0.001), vec2(0.999))).rgb;
      sum += (leftS + rightS) * w;
      wSum += 2.0 * w;
    }
    vec3 res = sum / wSum;
    if (uTintPhase > 0.5) {
      // Classic Panavision / Kowa anamorphic coating: subtle cool-cyan tint on neutral/blue highlights while preserving warm/red streaks!
      vec3 anamorphicTint = mix(vec3(0.76, 0.96, 1.24), vec3(1.12, 0.96, 0.88), clamp(res.r / max(res.b + 0.15, 0.15) * 0.45, 0.0, 1.0));
      res *= anamorphicTint;
    }
    fragColor = vec4(res, 1.0);
  }
`;

// Final Composite + Chiaroscuro Noir Grade + Subtle Edge CA + Fine Film Grain + AgX Filmic Tonemapping (640x360 sRGB)
const COMPOSITE_FS = /* glsl */ `
  precision highp float;

  in vec2 vUv;

  uniform sampler2D uDofTex;
  uniform sampler2D uVolTex;
  uniform sampler2D uBloomTex;
  uniform sampler2D uAnamorphicTex;
  uniform sampler2D uRawTex;

  uniform float uBloomIntensity;
  uniform float uAnamorphicIntensity;
  uniform float uExposure;
  uniform float uTime;
  uniform int uMode; // 1=cinematic, 2=calib, 3=planeMask, 4=split

  out vec4 fragColor;

  // Authentic AgX Filmic Tonemapping (Troy Sobotka / Blender / Three.js AgX approximation)
  vec3 agxDefaultContrastApprox(vec3 x) {
    vec3 x2 = x * x;
    vec3 x4 = x2 * x2;
    return + 15.5 * x4 * x2
           - 40.14 * x4 * x
           + 31.96 * x4
           - 6.868 * x2 * x
           + 0.4298 * x2
           + 0.1191 * x
           - 0.00232;
  }

  vec3 agxTonemap(vec3 val) {
    const mat3 agx_mat = mat3(
      0.842479062253094, 0.0423282422610123, 0.0423756549057051,
      0.0784335999999992, 0.878468636469772, 0.0784336,
      0.0792237451477643, 0.0791661274605434, 0.879142973793104
    );
    const mat3 agx_mat_inv = mat3(
       1.19687900512017, -0.0528968517574562, -0.0529716355144438,
      -0.0980208811401368, 1.15190312990417, -0.0980434501171241,
      -0.0990297440797205, -0.0989611768448433, 1.15107367264116
    );
    val = max(val, vec3(1e-6));
    val = agx_mat * val;
    val = clamp(log2(val), -12.47393, 4.026069);
    val = (val - (-12.47393)) / (4.026069 - (-12.47393));
    val = agxDefaultContrastApprox(val);
    val = agx_mat_inv * val;
    val = pow(max(val, vec3(0.0)), vec3(2.2));
    return clamp(val, 0.0, 1.0);
  }

  vec3 linearToSRGB(vec3 c) {
    vec3 lo = c * 12.92;
    vec3 hi = 1.055 * pow(max(c, vec3(0.0)), vec3(1.0 / 2.4)) - 0.055;
    return mix(lo, hi, step(vec3(0.0031308), c));
  }

  float filmHash(vec2 p) {
    vec3 p3 = fract(vec3(p.xyx) * 0.1031);
    p3 += dot(p3, p3.yzx + 33.33);
    return fract((p3.x + p3.y) * p3.z);
  }

  void main() {
    // Mode 3: Direct readability plane mask
    if (uMode == 3) {
      vec3 maskCol = texture(uDofTex, vUv).rgb;
      fragColor = vec4(clamp(maskCol, 0.0, 1.0), 1.0);
      return;
    }

    // Mode 4 Left Half: Raw unlit pixel albedo
    if (uMode == 4 && vUv.x < 0.5) {
      vec3 rawCol = texture(uRawTex, vUv).rgb;
      fragColor = vec4(linearToSRGB(clamp(rawCol, 0.0, 1.0)), 1.0);
      return;
    }

    // Mode 2: Isolated R1/R2 Lighting Calibration Chamber
    if (uMode == 2) {
      vec3 calCol = texture(uDofTex, vUv).rgb * 1.15;
      vec3 mapped = agxTonemap(calCol);
      fragColor = vec4(linearToSRGB(mapped), 1.0);
      return;
    }

    // Mode 1 / Mode 4 Right Half: Full Anamorphic Cinematic Pipeline
    // Restrained Radial Edge Chromatic Aberration (0.0px in center so Hero pixels are 100% razor sharp, ~0.75px at corners!)
    vec2 fromCenter = vUv - vec2(0.5);
    float rad2 = dot(fromCenter, fromCenter);
    float caWeight = smoothstep(0.09, 0.45, rad2);
    vec2 caOffset = fromCenter * caWeight * vec2(0.75 / ${LOW_W}.0, 0.35 / ${LOW_H}.0);

    vec3 sceneCol;
    if (caWeight > 0.005) {
      sceneCol.r = texture(uDofTex, clamp(vUv + caOffset, vec2(0.001), vec2(0.999))).r;
      sceneCol.g = texture(uDofTex, vUv).g;
      sceneCol.b = texture(uDofTex, clamp(vUv - caOffset, vec2(0.001), vec2(0.999))).b;
    } else {
      sceneCol = texture(uDofTex, vUv).rgb;
    }

    vec3 volCol = texture(uVolTex, vUv).rgb;
    vec3 bloomCol = texture(uBloomTex, vUv).rgb;
    vec3 streakCol = texture(uAnamorphicTex, vUv).rgb;

    vec3 hdr = sceneCol + volCol + bloomCol * uBloomIntensity + streakCol * uAnamorphicIntensity;
    hdr *= uExposure;

    // Deep wet petroleum-blue Noir shadow floor (#050911 — never washed-out grey, never pure #000000)
    hdr = max(hdr, vec3(0.0025, 0.0050, 0.0105));

    // Subtle Noir split-tone: deepen dark petrol shadows slightly while keeping highlights rich & warm/cyan
    float hdrLuma = dot(hdr, vec3(0.2126, 0.7152, 0.0722));
    vec3 shadowTint = vec3(0.88, 0.96, 1.12);
    vec3 highTint = vec3(1.03, 1.00, 0.97);
    hdr *= mix(shadowTint, highTint, smoothstep(0.04, 0.55, hdrLuma));

    vec3 mapped = agxTonemap(hdr);

    // Subtle cinema lens edge vignette (frames the focal street canyon!)
    vec2 vigUv = vUv * 2.0 - 1.0;
    float vig = 1.0 - dot(vigUv * vec2(0.54, 0.62), vigUv * vec2(0.54, 0.62)) * 0.34;
    mapped *= clamp(vig, 0.66, 1.0);

    // Convert to sRGB FIRST, then apply ultra-fine 35mm cinema film grain in perceptual space
    // (eliminates linear->sRGB dark shadow snow while keeping silky velvety petrol-indigo shadows!)
    vec3 srgb = linearToSRGB(mapped);
    float grain = (filmHash(floor(vUv * vec2(${LOW_W}.0, ${LOW_H}.0)) + fract(uTime * 17.3) * 100.0) - 0.5) * 0.016;
    srgb = clamp(srgb + vec3(grain), 0.0, 1.0);

    fragColor = vec4(srgb, 1.0);
  }
`;

// Exact Nearest-Neighbor Pixel Upscale from 640x360 to full viewport canvas + Optional 2.35:1 Cinema Letterbox Bars!
// Letterbox is rendered HERE (after tonemappedRT) so GPU metrics & calibration readbacks stay 100% unpolluted!
const UPSCALE_FS = /* glsl */ `
  precision highp float;
  in vec2 vUv;
  uniform sampler2D uFinalTex;
  uniform float uLetterboxBar; // 0.0 = off, 0.055 = 2.35:1 sleek cinema letterbox
  out vec4 fragColor;

  void main() {
    if (uLetterboxBar > 0.001) {
      if (vUv.y < uLetterboxBar || vUv.y > 1.0 - uLetterboxBar) {
        // Ultra-sleek deep obsidian cinema matte bar with delicate 1px petrol hairline border
        float distEdge = min(abs(vUv.y - uLetterboxBar), abs(vUv.y - (1.0 - uLetterboxBar)));
        if (distEdge < 0.0018) {
          fragColor = vec4(0.07, 0.13, 0.19, 1.0);
        } else {
          fragColor = vec4(0.018, 0.025, 0.036, 1.0);
        }
        return;
      }
    }

    vec2 texDim = vec2(${LOW_W}.0, ${LOW_H}.0);
    vec2 snappedUv = (floor(vUv * texDim) + 0.5) / texDim;
    fragColor = texture(uFinalTex, snappedUv);
  }
`;

export class CinematicPipeline {
  public readonly reflectRT: THREE.WebGLRenderTarget;
  public readonly sceneRT: THREE.WebGLRenderTarget;
  public readonly rawRT: THREE.WebGLRenderTarget;
  public readonly volumetricRT: THREE.WebGLRenderTarget;
  public readonly dofRT: THREE.WebGLRenderTarget;
  public readonly bloomExtractRT: THREE.WebGLRenderTarget;
  public readonly bloomPingRT: THREE.WebGLRenderTarget;
  public readonly bloomPongRT: THREE.WebGLRenderTarget;
  public readonly anamorphicExtractRT: THREE.WebGLRenderTarget;
  public readonly anamorphicPingRT: THREE.WebGLRenderTarget;
  public readonly anamorphicPongRT: THREE.WebGLRenderTarget;
  public readonly tonemappedRT: THREE.WebGLRenderTarget;

  private readonly quadScene = new THREE.Scene();
  private readonly quadCamera = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1);
  private readonly quadMesh: THREE.Mesh;

  private readonly volMat: THREE.ShaderMaterial;
  private readonly dofMat: THREE.ShaderMaterial;
  private readonly bloomExtractMat: THREE.ShaderMaterial;
  private readonly blurMat: THREE.ShaderMaterial;
  private readonly anamorphicStreakMat: THREE.ShaderMaterial;
  private readonly compositeMat: THREE.ShaderMaterial;
  private readonly upscaleMat: THREE.ShaderMaterial;

  private readonly spotPosRange: THREE.Vector4[] = [];
  private readonly spotDirOuter: THREE.Vector4[] = [];
  private readonly spotColInt: THREE.Vector4[] = [];
  private readonly spotInnerCos: number[] = [];

  private readonly pixelReadBuffer = new Uint8Array(LOW_W * LOW_H * 4);
  private readonly invViewProj = new THREE.Matrix4();

  constructor() {
    const depthTex = new THREE.DepthTexture(LOW_W, LOW_H);
    depthTex.format = THREE.DepthFormat;
    depthTex.type = THREE.UnsignedIntType;
    depthTex.minFilter = THREE.NearestFilter;
    depthTex.magFilter = THREE.NearestFilter;

    this.sceneRT = new THREE.WebGLRenderTarget(LOW_W, LOW_H, {
      type: THREE.HalfFloatType,
      minFilter: THREE.NearestFilter,
      magFilter: THREE.NearestFilter,
      depthBuffer: true,
      stencilBuffer: false,
      depthTexture: depthTex,
    });

    this.reflectRT = new THREE.WebGLRenderTarget(LOW_W, LOW_H, {
      type: THREE.HalfFloatType,
      minFilter: THREE.LinearFilter,
      magFilter: THREE.LinearFilter,
      depthBuffer: true,
    });

    this.rawRT = new THREE.WebGLRenderTarget(LOW_W, LOW_H, {
      type: THREE.HalfFloatType,
      minFilter: THREE.NearestFilter,
      magFilter: THREE.NearestFilter,
      depthBuffer: true,
    });

    this.volumetricRT = new THREE.WebGLRenderTarget(HALF_W, HALF_H, {
      type: THREE.HalfFloatType,
      minFilter: THREE.LinearFilter,
      magFilter: THREE.LinearFilter,
      depthBuffer: false,
    });

    this.dofRT = new THREE.WebGLRenderTarget(LOW_W, LOW_H, {
      type: THREE.HalfFloatType,
      minFilter: THREE.NearestFilter,
      magFilter: THREE.NearestFilter,
      depthBuffer: false,
    });

    this.bloomExtractRT = new THREE.WebGLRenderTarget(HALF_W, HALF_H, {
      type: THREE.HalfFloatType,
      minFilter: THREE.LinearFilter,
      magFilter: THREE.LinearFilter,
      depthBuffer: false,
    });

    this.bloomPingRT = new THREE.WebGLRenderTarget(QUARTER_W, QUARTER_H, {
      type: THREE.HalfFloatType,
      minFilter: THREE.LinearFilter,
      magFilter: THREE.LinearFilter,
      depthBuffer: false,
    });

    this.bloomPongRT = new THREE.WebGLRenderTarget(QUARTER_W, QUARTER_H, {
      type: THREE.HalfFloatType,
      minFilter: THREE.LinearFilter,
      magFilter: THREE.LinearFilter,
      depthBuffer: false,
    });

    this.anamorphicExtractRT = new THREE.WebGLRenderTarget(ANAMORPHIC_W, ANAMORPHIC_H, {
      type: THREE.HalfFloatType,
      minFilter: THREE.LinearFilter,
      magFilter: THREE.LinearFilter,
      depthBuffer: false,
    });

    this.anamorphicPingRT = new THREE.WebGLRenderTarget(ANAMORPHIC_W, ANAMORPHIC_H, {
      type: THREE.HalfFloatType,
      minFilter: THREE.LinearFilter,
      magFilter: THREE.LinearFilter,
      depthBuffer: false,
    });

    this.anamorphicPongRT = new THREE.WebGLRenderTarget(ANAMORPHIC_W, ANAMORPHIC_H, {
      type: THREE.HalfFloatType,
      minFilter: THREE.LinearFilter,
      magFilter: THREE.LinearFilter,
      depthBuffer: false,
    });

    this.tonemappedRT = new THREE.WebGLRenderTarget(LOW_W, LOW_H, {
      type: THREE.UnsignedByteType,
      minFilter: THREE.NearestFilter,
      magFilter: THREE.NearestFilter,
      depthBuffer: false,
    });

    for (let i = 0; i < MAX_VOL_SPOTS; i++) {
      this.spotPosRange.push(new THREE.Vector4(0, 4, 0, 6));
      this.spotDirOuter.push(new THREE.Vector4(0, -1, 0, 0.8));
      this.spotColInt.push(new THREE.Vector4(1, 0.7, 0.3, 1));
      this.spotInnerCos.push(0.95);
    }

    this.volMat = new THREE.ShaderMaterial({
      glslVersion: THREE.GLSL3,
      vertexShader: FULLSCREEN_VS,
      fragmentShader: VOLUMETRIC_FS,
      depthTest: false,
      depthWrite: false,
      uniforms: {
        uDepthTex: { value: depthTex },
        uInvViewProj: { value: new THREE.Matrix4() },
        uCamPos: { value: new THREE.Vector3() },
        uTime: { value: 0 },
        uVolIntensity: { value: 1.0 },
        uFogTransmittance: { value: 0.86 },
        uSpotCount: { value: 0 },
        uSpotPosRange: { value: this.spotPosRange },
        uSpotDirOuter: { value: this.spotDirOuter },
        uSpotColInt: { value: this.spotColInt },
        uSpotInnerCos: { value: this.spotInnerCos },
      },
    });

    this.dofMat = new THREE.ShaderMaterial({
      glslVersion: THREE.GLSL3,
      vertexShader: FULLSCREEN_VS,
      fragmentShader: DOF_FS,
      depthTest: false,
      depthWrite: false,
      uniforms: {
        uColorTex: { value: this.sceneRT.texture },
        uDepthTex: { value: depthTex },
        uInvViewProj: { value: new THREE.Matrix4() },
        uTexelSize: { value: new THREE.Vector2(1 / LOW_W, 1 / LOW_H) },
        uDofStrength: { value: 1.0 },
      },
    });

    this.bloomExtractMat = new THREE.ShaderMaterial({
      glslVersion: THREE.GLSL3,
      vertexShader: FULLSCREEN_VS,
      fragmentShader: BLOOM_EXTRACT_FS,
      depthTest: false,
      depthWrite: false,
      uniforms: {
        uColorTex: { value: this.dofRT.texture },
        uThreshold: { value: 1.05 },
      },
    });

    this.blurMat = new THREE.ShaderMaterial({
      glslVersion: THREE.GLSL3,
      vertexShader: FULLSCREEN_VS,
      fragmentShader: BLUR_FS,
      depthTest: false,
      depthWrite: false,
      uniforms: {
        uTex: { value: this.bloomExtractRT.texture },
        uStep: { value: new THREE.Vector2(1 / QUARTER_W, 0) },
      },
    });

    this.anamorphicStreakMat = new THREE.ShaderMaterial({
      glslVersion: THREE.GLSL3,
      vertexShader: FULLSCREEN_VS,
      fragmentShader: ANAMORPHIC_STREAK_FS,
      depthTest: false,
      depthWrite: false,
      uniforms: {
        uTex: { value: this.anamorphicExtractRT.texture },
        uStepX: { value: 2.2 / ANAMORPHIC_W },
        uTintPhase: { value: 0.0 },
      },
    });

    this.compositeMat = new THREE.ShaderMaterial({
      glslVersion: THREE.GLSL3,
      vertexShader: FULLSCREEN_VS,
      fragmentShader: COMPOSITE_FS,
      depthTest: false,
      depthWrite: false,
      uniforms: {
        uDofTex: { value: this.dofRT.texture },
        uVolTex: { value: this.volumetricRT.texture },
        uBloomTex: { value: this.bloomPongRT.texture },
        uAnamorphicTex: { value: this.anamorphicPongRT.texture },
        uRawTex: { value: this.rawRT.texture },
        uBloomIntensity: { value: 0.42 },
        uAnamorphicIntensity: { value: 0.46 },
        uExposure: { value: 1.15 },
        uTime: { value: 0 },
        uMode: { value: 1 },
      },
    });

    this.upscaleMat = new THREE.ShaderMaterial({
      glslVersion: THREE.GLSL3,
      vertexShader: FULLSCREEN_VS,
      fragmentShader: UPSCALE_FS,
      depthTest: false,
      depthWrite: false,
      uniforms: {
        uFinalTex: { value: this.tonemappedRT.texture },
        uLetterboxBar: { value: 0.055 },
      },
    });

    this.quadMesh = new THREE.Mesh(new THREE.PlaneGeometry(2, 2), this.upscaleMat);
    this.quadScene.add(this.quadMesh);
  }

  private renderQuad(renderer: THREE.WebGLRenderer, mat: THREE.ShaderMaterial, target: THREE.WebGLRenderTarget | null): void {
    this.quadMesh.material = mat;
    renderer.setRenderTarget(target);
    renderer.render(this.quadScene, this.quadCamera);
  }

  public renderPostProcess(
    renderer: THREE.WebGLRenderer,
    camera: THREE.PerspectiveCamera,
    spotlights: SpotlightDef[],
    vfxTime: number,
    params: SpikeParams,
    mode: ViewMode
  ): void {
    camera.updateMatrixWorld();
    this.invViewProj.multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse).invert();

    const isCinematic = mode === 1 || mode === 4;

    if (isCinematic) {
      // Pass 3: Half-res (320x180) Sculpted Volumetric Spotlights & Alley Backlight
      const sCount = Math.min(spotlights.length, MAX_VOL_SPOTS);
      this.volMat.uniforms.uSpotCount.value = sCount;
      for (let i = 0; i < sCount; i++) {
        const s = spotlights[i];
        this.spotPosRange[i].set(s.position.x, s.position.y, s.position.z, s.range);
        this.spotDirOuter[i].set(s.direction.x, s.direction.y, s.direction.z, s.outerCos);
        this.spotColInt[i].set(s.color.r, s.color.g, s.color.b, s.intensity);
        this.spotInnerCos[i] = s.innerCos;
      }
      (this.volMat.uniforms.uInvViewProj.value as THREE.Matrix4).copy(this.invViewProj);
      (this.volMat.uniforms.uCamPos.value as THREE.Vector3).copy(camera.position);
      this.volMat.uniforms.uTime.value = vfxTime;
      this.volMat.uniforms.uVolIntensity.value = params.volumetricIntensity;
      this.volMat.uniforms.uFogTransmittance.value = params.fogTransmittance;
      this.renderQuad(renderer, this.volMat, this.volumetricRT);

      // Pass 4: 50mm Anamorphic Bokeh DoF (640x360)
      (this.dofMat.uniforms.uInvViewProj.value as THREE.Matrix4).copy(this.invViewProj);
      this.dofMat.uniforms.uDofStrength.value = params.dofStrength;
      this.renderQuad(renderer, this.dofMat, this.dofRT);

      // Pass 5a: Compact Isotropic Selective Bloom
      this.bloomExtractMat.uniforms.uThreshold.value = params.bloomThreshold;
      this.renderQuad(renderer, this.bloomExtractMat, this.bloomExtractRT);

      this.blurMat.uniforms.uTex.value = this.bloomExtractRT.texture;
      (this.blurMat.uniforms.uStep.value as THREE.Vector2).set(1.2 / QUARTER_W, 0);
      this.renderQuad(renderer, this.blurMat, this.bloomPingRT);

      this.blurMat.uniforms.uTex.value = this.bloomPingRT.texture;
      (this.blurMat.uniforms.uStep.value as THREE.Vector2).set(0, 1.2 / QUARTER_H);
      this.renderQuad(renderer, this.blurMat, this.bloomPongRT);

      this.blurMat.uniforms.uTex.value = this.bloomPongRT.texture;
      (this.blurMat.uniforms.uStep.value as THREE.Vector2).set(1.9 / QUARTER_W, 0);
      this.renderQuad(renderer, this.blurMat, this.bloomPingRT);

      this.blurMat.uniforms.uTex.value = this.bloomPingRT.texture;
      (this.blurMat.uniforms.uStep.value as THREE.Vector2).set(0, 1.9 / QUARTER_H);
      this.renderQuad(renderer, this.blurMat, this.bloomPongRT);

      // Pass 5b: Signature Anamorphic Horizontal Streak Bloom (high-threshold 1D multi-pass streak!)
      this.bloomExtractMat.uniforms.uThreshold.value = params.bloomThreshold + 0.38;
      this.renderQuad(renderer, this.bloomExtractMat, this.anamorphicExtractRT);

      // Streak pass 1: medium-width horizontal smear
      this.anamorphicStreakMat.uniforms.uTex.value = this.anamorphicExtractRT.texture;
      this.anamorphicStreakMat.uniforms.uStepX.value = 2.4 / ANAMORPHIC_W;
      this.anamorphicStreakMat.uniforms.uTintPhase.value = 0.0;
      this.renderQuad(renderer, this.anamorphicStreakMat, this.anamorphicPingRT);

      // Streak pass 2: wide cinema flare wing
      this.anamorphicStreakMat.uniforms.uTex.value = this.anamorphicPingRT.texture;
      this.anamorphicStreakMat.uniforms.uStepX.value = 5.4 / ANAMORPHIC_W;
      this.anamorphicStreakMat.uniforms.uTintPhase.value = 0.0;
      this.renderQuad(renderer, this.anamorphicStreakMat, this.anamorphicPongRT);

      // Streak pass 3: ultra-wide subtle lens coating streak + cyan/amber prism tint
      this.anamorphicStreakMat.uniforms.uTex.value = this.anamorphicPongRT.texture;
      this.anamorphicStreakMat.uniforms.uStepX.value = 9.5 / ANAMORPHIC_W;
      this.anamorphicStreakMat.uniforms.uTintPhase.value = 1.0;
      this.renderQuad(renderer, this.anamorphicStreakMat, this.anamorphicPingRT);

      // Copy final wide streak to anamorphicPongRT (or point composite directly to ping!)
      this.compositeMat.uniforms.uAnamorphicTex.value = this.anamorphicPingRT.texture;
      this.compositeMat.uniforms.uDofTex.value = this.dofRT.texture;
    } else {
      // Modes 2 & 3 bypass DoF/Bloom/Volumetrics for clean diagnostic evaluation
      this.compositeMat.uniforms.uDofTex.value = this.sceneRT.texture;
    }

    // Pass 6: Composite + Chiaroscuro Grade + Edge CA + Film Grain + AgX Filmic Tonemapping -> 640x360 tonemappedRT
    this.compositeMat.uniforms.uBloomIntensity.value = params.bloomIntensity;
    this.compositeMat.uniforms.uAnamorphicIntensity.value = params.anamorphicIntensity;
    this.compositeMat.uniforms.uExposure.value = params.exposure;
    this.compositeMat.uniforms.uTime.value = vfxTime;
    this.compositeMat.uniforms.uMode.value = mode;
    this.renderQuad(renderer, this.compositeMat, this.tonemappedRT);

    // Pass 7: Crisp Nearest-Neighbor Upscale + Optional 2.35:1 Cinema Letterbox Bars -> Viewport Canvas
    this.upscaleMat.uniforms.uLetterboxBar.value = isCinematic && params.letterbox ? 0.055 : 0.0;
    this.renderQuad(renderer, this.upscaleMat, null);
  }

  public readLowResPixels(renderer: THREE.WebGLRenderer): Uint8Array {
    renderer.readRenderTargetPixels(this.tonemappedRT, 0, 0, LOW_W, LOW_H, this.pixelReadBuffer);
    return this.pixelReadBuffer;
  }
}
