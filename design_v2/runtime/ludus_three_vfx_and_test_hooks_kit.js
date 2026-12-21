/**
 * LUDUS-HARNESS v8.43.0 — Universal Three.js AAA VFX, Deterministic Test Hooks & Live Diagnostics Kit
 * (`design_v2/runtime/ludus_three_vfx_and_test_hooks_kit.js`)
 *
 * Zero-CDN UMD runtime kit shared across Track D-Web (`hd2d_html_threejs_diorama`) and
 * Track E (`cinematic_25d_pixel_pbr`). Distills universal first-principles contracts from
 * the 23-Book Canon (Gilland, Swink, Williams, Nystrom, Hodent) and `threejs-game-skills`:
 *   1. Deterministic Seeded PRNG (`createSeededRng`) — zero `Math.random()` in scrubbable VFX.
 *   2. NaN-Safe GLSL & 2-Pass Soft-Depth Intersection Shaders (`VFX_SHADERS`) — `safePow` /
 *      `safeNormalize` prevent `HalfFloatType` bloom NaN black-box corruption; `uHasDepth`
 *      guards soft depth intersections without WebGL depth feedback loops.
 *   3. 5-Beat Timing Grammar (`createFiveBeatVfxTimeline`) — Anticipation -> Telegraph ->
 *      Hold + Impact Climax (50-110ms stillness dip before 1-3f punch) -> Sustained Payload ->
 *      Cooling Aftermath, with zero-alloc scrubbable `evaluateAt(tSec)` & `setReducedMotion(on)`.
 *   4. 11 Anti-"Spinning-Circle" 3D VFX Topology Archetypes (`createVfxTopologyGeometry`).
 *   5. 4-Texture Shared Procedural VFX Pack (`createProceduralVfxTexturePack`, <=384px / <=256px).
 *   6. 2-Pass Opaque-Depth Separated Stage & Peak Combat Budget Governor (`createTwoPassVfxStage`).
 *   7. Standardized Browser Test Hooks (`installThreeGameTestHooks` -> `window.__THREE_GAME_TEST_HOOKS__`)
 *      and Live Renderer Diagnostics (`createThreeGameDiagnostics` -> `window.__THREE_GAME_DIAGNOSTICS__`).
 */
(function (root, factory) {
  if (typeof module === 'object' && module.exports) {
    module.exports = factory();
  } else {
    root.LudusThreeVfxAndTestHooksKit = factory();
  }
})(typeof globalThis !== 'undefined' ? globalThis : typeof self !== 'undefined' ? self : this, function () {
  'use strict';

  var KIT_VERSION = '8.43.0';

  var CANONICAL_UI_STATES = Object.freeze([
    'title',
    'gameplay',
    'pause',
    'settings',
    'fail_retry',
    'win_milestone',
    'loading',
    'touch_controls',
  ]);

  var TOPOLOGY_ARCHETYPES = Object.freeze([
    'crossed_planes',
    'tapered_ribbon_arc',
    'conical_thrust_spear',
    'toroidal_shockwave_ring',
    'helical_vortex_coil',
    'hemisphere_dome_shell',
    'faceted_shard_burst',
    'ground_fissure_strip',
    'layered_magic_sigil_stack',
    'beam_core_and_sheath',
    'aftermath_ember_column',
  ]);

  var PEAK_VFX_BUDGETS = Object.freeze({
    desktop: Object.freeze({
      maxDrawCalls: 45,
      maxProceduralTexturePx: 384,
      maxActivePointLights: 3,
      maxFullscreenOverdrawPasses: 3,
      bloomThresholdFloor: 1.05,
      bloomRadiusRange: Object.freeze([0.22, 0.34]),
      bloomStrengthRange: Object.freeze([0.25, 0.45]),
    }),
    mobile: Object.freeze({
      maxDrawCalls: 20,
      maxProceduralTexturePx: 256,
      maxActivePointLights: 1,
      maxFullscreenOverdrawPasses: 2,
      bloomThresholdFloor: 1.05,
      bloomRadiusRange: Object.freeze([0.22, 0.34]),
      bloomStrengthRange: Object.freeze([0.25, 0.40]),
    }),
  });

  function clamp(v, lo, hi) {
    return v < lo ? lo : v > hi ? hi : v;
  }

  function smoothstep(edge0, edge1, x) {
    var denom = edge1 - edge0;
    if (Math.abs(denom) < 1e-6) return x >= edge1 ? 1.0 : 0.0;
    var t = clamp((x - edge0) / denom, 0.0, 1.0);
    return t * t * (3.0 - 2.0 * t);
  }

  // ---------------------------------------------------------------------------
  // 1. Deterministic Seeded PRNG (Mulberry32)
  // ---------------------------------------------------------------------------
  function createSeededRng(initialSeed) {
    var state = (Number(initialSeed) || 1) >>> 0;
    if (state === 0) state = 0x6d2b79f5;

    function nextFloat() {
      state = (state + 0x6d2b79f5) >>> 0;
      var t = Math.imul(state ^ (state >>> 15), 1 | state);
      t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296.0;
    }

    return {
      setSeed: function (s) {
        state = (Number(s) || 1) >>> 0;
        if (state === 0) state = 0x6d2b79f5;
        return state;
      },
      getSeed: function () {
        return state >>> 0;
      },
      nextFloat: nextFloat,
      range: function (minVal, maxVal) {
        return minVal + (maxVal - minVal) * nextFloat();
      },
      intRange: function (minInt, maxInt) {
        var lo = Math.ceil(minInt);
        var hi = Math.floor(maxInt);
        if (hi <= lo) return lo;
        return lo + Math.floor(nextFloat() * (hi - lo + 1));
      },
      jitter: function (amplitude) {
        return (nextFloat() * 2.0 - 1.0) * amplitude;
      },
    };
  }

  // ---------------------------------------------------------------------------
  // 2. NaN-Safe GLSL & 2-Pass Soft-Depth Intersection Shader Library
  // ---------------------------------------------------------------------------
  var NAN_SAFE_GLSL_CHUNK = [
    'float safePow(float baseVal, float expVal) {',
    '  return pow(max(0.0001, baseVal), expVal);',
    '}',
    'vec3 safePow3(vec3 baseVec, float expVal) {',
    '  return pow(max(vec3(0.0001), baseVec), vec3(expVal));',
    '}',
    'vec3 safeNormalize(vec3 v) {',
    '  return normalize(v + vec3(1e-5, 1e-5, 1e-5));',
    '}',
    'float linearizePerspectiveDepth(float rawDepth, float nearZ, float farZ) {',
    '  float zNdc = rawDepth * 2.0 - 1.0;',
    '  float denom = max(0.0001, farZ + nearZ - zNdc * (farZ - nearZ));',
    '  return (2.0 * nearZ * farZ) / denom;',
    '}',
    'float sampleSoftDepthFade(sampler2D depthTex, vec2 screenUv, float fragLinearDepth, float nearZ, float farZ, float softness, float hasDepth) {',
    '  if (hasDepth < 0.5) return 1.0;',
    '  float rawScene = texture2D(depthTex, clamp(screenUv, vec2(0.001), vec2(0.999))).r;',
    '  float sceneLinear = linearizePerspectiveDepth(rawScene, nearZ, farZ);',
    '  float gap = sceneLinear - fragLinearDepth;',
    '  return clamp(gap / max(0.01, softness), 0.0, 1.0);',
    '}',
  ].join('\n');

  var FIVE_BEAT_SHOCKWAVE_RIBBON_VERT = [
    'varying vec2 vUv;',
    'varying vec3 vViewPos;',
    'varying vec3 vViewNormal;',
    'void main() {',
    '  vUv = uv;',
    '  vec4 mvPos = modelViewMatrix * vec4(position, 1.0);',
    '  vViewPos = mvPos.xyz;',
    '  vViewNormal = normalize(normalMatrix * normal + vec3(1e-5));',
    '  gl_Position = projectionMatrix * mvPos;',
    '}',
  ].join('\n');

  var FIVE_BEAT_SHOCKWAVE_RIBBON_FRAG = [
    'uniform vec3 uCoreColor;',
    'uniform vec3 uMidColor;',
    'uniform vec3 uSmokeRimColor;',
    'uniform float uOpacity;',
    'uniform float uErosion;',
    'uniform float uCoreHdrBoost;',
    'uniform float uHasDepth;',
    'uniform float uNearZ;',
    'uniform float uFarZ;',
    'uniform float uSoftDepthM;',
    'uniform vec2 uResolution;',
    'uniform sampler2D uOpaqueDepthTex;',
    'uniform sampler2D uErosionTex;',
    'varying vec2 vUv;',
    'varying vec3 vViewPos;',
    'varying vec3 vViewNormal;',
    NAN_SAFE_GLSL_CHUNK,
    'void main() {',
    '  float radial = 1.0 - abs(vUv.y * 2.0 - 1.0);',
    '  float noiseVal = texture2D(uErosionTex, vUv * vec2(2.5, 1.25)).r;',
    '  float shapeMask = smoothstep(uErosion, min(0.99, uErosion + 0.24), radial * (0.68 + 0.32 * noiseVal));',
    '  if (shapeMask < 0.02) discard;',
    '  vec3 viewDir = safeNormalize(-vViewPos);',
    '  float fresnel = safePow(1.0 - abs(dot(safeNormalize(vViewNormal), viewDir)), 2.2);',
    '  float coreMask = smoothstep(0.66, 0.96, radial) * (1.0 - 0.35 * fresnel);',
    '  float midMask = smoothstep(0.28, 0.72, radial);',
    '  vec3 threeValueCol = mix(uSmokeRimColor, uMidColor, midMask);',
    '  threeValueCol = mix(threeValueCol, uCoreColor * max(1.0, uCoreHdrBoost), coreMask);',
    '  vec2 screenUv = gl_FragCoord.xy / max(vec2(1.0), uResolution);',
    '  float softFade = sampleSoftDepthFade(uOpaqueDepthTex, screenUv, -vViewPos.z, uNearZ, uFarZ, uSoftDepthM, uHasDepth);',
    '  float outAlpha = clamp(shapeMask * softFade * uOpacity, 0.0, 1.0);',
    '  if (outAlpha < 0.015) discard;',
    '  gl_FragColor = vec4(threeValueCol, outAlpha);',
    '}',
  ].join('\n');

  var DORMANT_IMPACT_POST_FRAG = [
    'uniform sampler2D uInputTex;',
    'uniform float uIntensity;',
    'uniform float uChromaticShift;',
    'varying vec2 vUv;',
    'void main() {',
    '  if (uIntensity <= 0.001) {',
    '    gl_FragColor = texture2D(uInputTex, vUv);',
    '    return;',
    '  }',
    '  vec2 dir = vUv - vec2(0.5);',
    '  vec2 shift = dir * (uChromaticShift * uIntensity);',
    '  float r = texture2D(uInputTex, clamp(vUv + shift, vec2(0.001), vec2(0.999))).r;',
    '  vec4 base = texture2D(uInputTex, vUv);',
    '  float b = texture2D(uInputTex, clamp(vUv - shift, vec2(0.001), vec2(0.999))).b;',
    '  vec3 flashed = mix(vec3(r, base.g, b), vec3(1.0, 0.97, 0.92), 0.18 * uIntensity);',
    '  gl_FragColor = vec4(flashed, base.a);',
    '}',
  ].join('\n');

  var VFX_SHADERS = Object.freeze({
    NAN_SAFE_GLSL_CHUNK: NAN_SAFE_GLSL_CHUNK,
    FIVE_BEAT_SHOCKWAVE_RIBBON_VERT: FIVE_BEAT_SHOCKWAVE_RIBBON_VERT,
    FIVE_BEAT_SHOCKWAVE_RIBBON_FRAG: FIVE_BEAT_SHOCKWAVE_RIBBON_FRAG,
    DORMANT_IMPACT_POST_FRAG: DORMANT_IMPACT_POST_FRAG,
  });

  // ---------------------------------------------------------------------------
  // 3. 5-Beat Timing Grammar Evaluator (Zero-Alloc, Scrubbable `evaluateAt(t)`)
  // ---------------------------------------------------------------------------
  function createFiveBeatVfxTimeline(opts) {
    var cfg = opts || {};
    var anticipationSec = Math.max(0.04, Number(cfg.anticipationSec !== undefined ? cfg.anticipationSec : 0.12));
    var telegraphSec = Math.max(0.06, Number(cfg.telegraphSec !== undefined ? cfg.telegraphSec : 0.18));
    // Mandatory 50-110ms pre-impact stillness dip before 1-3f punch + shockwave!
    var holdDipMs = clamp(Number(cfg.holdDipMs !== undefined ? cfg.holdDipMs : 72), 50, 110);
    var holdDipSec = holdDipMs / 1000.0;
    var punchFrames = clamp(Math.round(Number(cfg.punchFrames !== undefined ? cfg.punchFrames : 2)), 1, 3);
    var punchSec = punchFrames / 60.0;
    var climaxSec = holdDipSec + punchSec;
    var payloadSec = Math.max(0.08, Number(cfg.sustainedPayloadSec !== undefined ? cfg.sustainedPayloadSec : 0.24));
    var aftermathSec = Math.max(0.12, Number(cfg.coolingAftermathSec !== undefined ? cfg.coolingAftermathSec : 0.36));

    var t1 = anticipationSec;
    var t2 = t1 + telegraphSec;
    var t2HoldEnd = t2 + holdDipSec;
    var t3 = t2 + climaxSec;
    var t4 = t3 + payloadSec;
    var totalDurationSec = t4 + aftermathSec;

    var reducedMotion = Boolean(cfg.reducedMotion);
    var disposed = false;

    // Reusable scratch evaluation object — ZERO heap allocation inside `evaluateAt(t)`!
    var scratch = {
      timeSec: 0.0,
      normalizedTime: 0.0,
      beat: 'idle',
      beatIndex: 0,
      beatProgress: 0.0,
      inStillnessHoldDip: false,
      inImpactPunch: false,
      energy: 0.0,
      scaleMultiplier: 1.0,
      erosion: 1.0,
      coreHdrBoost: 1.0,
      shockwaveRadiusNorm: 0.0,
      impactPostIntensity: 0.0,
      reducedMotion: reducedMotion,
      complete: false,
    };

    function evaluateAt(rawTimeSec) {
      var t = Math.max(0.0, Number(rawTimeSec) || 0.0);
      scratch.timeSec = t;
      scratch.normalizedTime = clamp(t / totalDurationSec, 0.0, 1.0);
      scratch.reducedMotion = reducedMotion;
      scratch.inStillnessHoldDip = false;
      scratch.inImpactPunch = false;
      scratch.complete = t >= totalDurationSec;
      var rmScale = reducedMotion ? 0.35 : 1.0;

      if (t < t1) {
        var p1 = t / t1;
        scratch.beat = 'anticipation';
        scratch.beatIndex = 1;
        scratch.beatProgress = p1;
        scratch.energy = 0.25 * smoothstep(0.0, 1.0, p1);
        scratch.scaleMultiplier = 1.0 - 0.16 * smoothstep(0.0, 1.0, p1);
        scratch.erosion = 0.72 - 0.18 * p1;
        scratch.coreHdrBoost = 1.0 + 0.15 * p1;
        scratch.shockwaveRadiusNorm = 0.0;
        scratch.impactPostIntensity = 0.0;
      } else if (t < t2) {
        var p2 = (t - t1) / telegraphSec;
        scratch.beat = 'telegraph';
        scratch.beatIndex = 2;
        scratch.beatProgress = p2;
        scratch.energy = 0.25 + 0.45 * smoothstep(0.0, 1.0, p2);
        scratch.scaleMultiplier = 0.84 + 0.24 * p2;
        scratch.erosion = 0.54 - 0.22 * p2;
        scratch.coreHdrBoost = 1.15 + 0.35 * p2;
        scratch.shockwaveRadiusNorm = 0.12 * p2;
        scratch.impactPostIntensity = 0.0;
      } else if (t < t3) {
        var p3 = (t - t2) / climaxSec;
        scratch.beat = 'hold_impact_climax';
        scratch.beatIndex = 3;
        scratch.beatProgress = p3;
        if (t < t2HoldEnd) {
          var ph = (t - t2) / holdDipSec;
          scratch.inStillnessHoldDip = true;
          scratch.energy = 0.18 * (1.0 - 0.45 * ph);
          scratch.scaleMultiplier = 0.76;
          scratch.erosion = 0.46;
          scratch.coreHdrBoost = 1.1;
          scratch.shockwaveRadiusNorm = 0.10;
          scratch.impactPostIntensity = 0.0;
        } else {
          var pp = (t - t2HoldEnd) / Math.max(1e-5, punchSec);
          scratch.inImpactPunch = true;
          scratch.energy = 1.0;
          scratch.scaleMultiplier = 1.0 + 0.42 * rmScale * (1.0 - 0.25 * pp);
          scratch.erosion = 0.06;
          scratch.coreHdrBoost = 1.0 + 1.15 * rmScale;
          scratch.shockwaveRadiusNorm = 0.15 + 0.55 * pp;
          scratch.impactPostIntensity = (1.0 - 0.35 * pp) * rmScale;
        }
      } else if (t < t4) {
        var p4 = (t - t3) / payloadSec;
        scratch.beat = 'sustained_payload';
        scratch.beatIndex = 4;
        scratch.beatProgress = p4;
        scratch.energy = 0.88 - 0.32 * p4;
        scratch.scaleMultiplier = 1.18 - 0.14 * p4;
        scratch.erosion = 0.10 + 0.34 * p4;
        scratch.coreHdrBoost = 1.0 + 0.55 * (1.0 - p4) * rmScale;
        scratch.shockwaveRadiusNorm = 0.70 + 0.22 * p4;
        scratch.impactPostIntensity = Math.max(0.0, (0.28 - 0.55 * p4) * rmScale);
      } else {
        var p5 = clamp((t - t4) / aftermathSec, 0.0, 1.0);
        scratch.beat = 'cooling_aftermath';
        scratch.beatIndex = 5;
        scratch.beatProgress = p5;
        scratch.energy = 0.56 * (1.0 - smoothstep(0.0, 1.0, p5));
        scratch.scaleMultiplier = 1.04 - 0.18 * p5;
        scratch.erosion = 0.44 + 0.56 * smoothstep(0.0, 1.0, p5);
        scratch.coreHdrBoost = 1.0;
        scratch.shockwaveRadiusNorm = 0.92 + 0.08 * p5;
        scratch.impactPostIntensity = 0.0;
      }
      return scratch;
    }

    return {
      totalDurationSec: totalDurationSec,
      holdDipMs: holdDipMs,
      punchFrames: punchFrames,
      evaluateAt: evaluateAt,
      setReducedMotion: function (on) {
        reducedMotion = Boolean(on);
        scratch.reducedMotion = reducedMotion;
        return reducedMotion;
      },
      isReducedMotion: function () {
        return reducedMotion;
      },
      reset: function () {
        return evaluateAt(0.0);
      },
      dispose: function () {
        disposed = true;
      },
      isDisposed: function () {
        return disposed;
      },
    };
  }

  // ---------------------------------------------------------------------------
  // 4. 11 Anti-"Spinning-Circle" 3D VFX Topology Archetype Geometry Builders
  // ---------------------------------------------------------------------------
  function buildBufferGeometryFromArrays(THREE, positions, normals, uvs, indices) {
    var geom = new THREE.BufferGeometry();
    var posArr = new Float32Array(positions);
    var nrmArr = new Float32Array(normals);
    var uvArr = new Float32Array(uvs);
    if (typeof THREE.BufferAttribute === 'function') {
      geom.setAttribute('position', new THREE.BufferAttribute(posArr, 3));
      geom.setAttribute('normal', new THREE.BufferAttribute(nrmArr, 3));
      geom.setAttribute('uv', new THREE.BufferAttribute(uvArr, 2));
      if (indices && indices.length > 0 && typeof geom.setIndex === 'function') {
        geom.setIndex(indices);
      }
    } else {
      geom.attributes = {
        position: { array: posArr, itemSize: 3, count: posArr.length / 3 },
        normal: { array: nrmArr, itemSize: 3, count: nrmArr.length / 3 },
        uv: { array: uvArr, itemSize: 2, count: uvArr.length / 2 },
      };
      geom.index = { array: new Uint16Array(indices || []), count: (indices || []).length };
    }
    geom.userData = geom.userData || {};
    return geom;
  }

  function createVfxTopologyGeometry(THREE, archetype, opts) {
    var cfg = opts || {};
    var kind = String(archetype || 'tapered_ribbon_arc');
    if (TOPOLOGY_ARCHETYPES.indexOf(kind) === -1) {
      throw new Error('Unknown VFX 3D topology archetype: ' + kind);
    }
    var radius = Math.max(0.1, Number(cfg.radius || 1.2));
    var height = Math.max(0.08, Number(cfg.height || 0.9));
    var segs = clamp(Math.round(Number(cfg.segments || 18)), 6, 64);

    var positions = [];
    var normals = [];
    var uvs = [];
    var indices = [];

    function pushQuad(p0, p1, p2, p3, nrm, u0, u1) {
      var base = positions.length / 3;
      positions.push(p0[0], p0[1], p0[2], p1[0], p1[1], p1[2], p2[0], p2[1], p2[2], p3[0], p3[1], p3[2]);
      for (var k = 0; k < 4; k += 1) normals.push(nrm[0], nrm[1], nrm[2]);
      uvs.push(u0, 0.0, u1, 0.0, u1, 1.0, u0, 1.0);
      indices.push(base, base + 1, base + 2, base, base + 2, base + 3);
    }

    if (kind === 'crossed_planes' || kind === 'beam_core_and_sheath') {
      var planes = kind === 'beam_core_and_sheath' ? 3 : 2;
      for (var pi = 0; pi < planes; pi += 1) {
        var ang = (Math.PI * pi) / planes;
        var c = Math.cos(ang) * radius * 0.5;
        var s = Math.sin(ang) * radius * 0.5;
        pushQuad(
          [-c, 0.0, -s],
          [c, 0.0, s],
          [c, height, s],
          [-c, height, -s],
          [-Math.sin(ang), 0.0, Math.cos(ang)],
          0.0,
          1.0
        );
      }
    } else if (kind === 'tapered_ribbon_arc' || kind === 'helical_vortex_coil') {
      var arcSpan = Number(cfg.arcRadians || Math.PI * 1.35);
      var turns = kind === 'helical_vortex_coil' ? 2.0 : 1.0;
      for (var i = 0; i < segs; i += 1) {
        var t0 = i / segs;
        var t1 = (i + 1) / segs;
        var a0 = t0 * arcSpan * turns;
        var a1 = t1 * arcSpan * turns;
        var w0 = height * 0.35 * Math.sin(Math.PI * Math.max(0.05, t0));
        var w1 = height * 0.35 * Math.sin(Math.PI * Math.max(0.05, t1));
        var y0 = kind === 'helical_vortex_coil' ? t0 * height : 0.12 * height * Math.sin(t0 * Math.PI);
        var y1 = kind === 'helical_vortex_coil' ? t1 * height : 0.12 * height * Math.sin(t1 * Math.PI);
        pushQuad(
          [Math.cos(a0) * (radius - w0), y0, Math.sin(a0) * (radius - w0)],
          [Math.cos(a1) * (radius - w1), y1, Math.sin(a1) * (radius - w1)],
          [Math.cos(a1) * (radius + w1), y1 + w1 * 0.35, Math.sin(a1) * (radius + w1)],
          [Math.cos(a0) * (radius + w0), y0 + w0 * 0.35, Math.sin(a0) * (radius + w0)],
          [0.0, 1.0, 0.0],
          t0,
          t1
        );
      }
    } else if (kind === 'toroidal_shockwave_ring' || kind === 'layered_magic_sigil_stack') {
      var layers = kind === 'layered_magic_sigil_stack' ? 2 : 1;
      for (var li = 0; li < layers; li += 1) {
        var rIn = radius * (0.68 - li * 0.2);
        var rOut = radius * (1.0 - li * 0.18);
        var yLvl = li * height * 0.25;
        for (var ri = 0; ri < segs; ri += 1) {
          var u0 = ri / segs;
          var u1 = (ri + 1) / segs;
          var th0 = u0 * Math.PI * 2.0;
          var th1 = u1 * Math.PI * 2.0;
          pushQuad(
            [Math.cos(th0) * rIn, yLvl, Math.sin(th0) * rIn],
            [Math.cos(th1) * rIn, yLvl, Math.sin(th1) * rIn],
            [Math.cos(th1) * rOut, yLvl + 0.08 * height, Math.sin(th1) * rOut],
            [Math.cos(th0) * rOut, yLvl + 0.08 * height, Math.sin(th0) * rOut],
            [0.0, 1.0, 0.0],
            u0,
            u1
          );
        }
      }
    } else {
      // Conical spear / hemisphere dome / faceted shards / ground fissure / aftermath column
      for (var si = 0; si < segs; si += 1) {
        var f0 = si / segs;
        var f1 = (si + 1) / segs;
        var phi0 = f0 * Math.PI * 2.0;
        var phi1 = f1 * Math.PI * 2.0;
        var topR = kind === 'conical_thrust_spear' ? radius * 0.04 : radius * 0.45;
        pushQuad(
          [Math.cos(phi0) * radius, 0.0, Math.sin(phi0) * radius],
          [Math.cos(phi1) * radius, 0.0, Math.sin(phi1) * radius],
          [Math.cos(phi1) * topR, height, Math.sin(phi1) * topR],
          [Math.cos(phi0) * topR, height, Math.sin(phi0) * topR],
          [Math.cos((phi0 + phi1) * 0.5), 0.25, Math.sin((phi0 + phi1) * 0.5)],
          f0,
          f1
        );
      }
    }

    var geom = buildBufferGeometryFromArrays(THREE, positions, normals, uvs, indices);
    geom.userData.vfxTopologyArchetype = kind;
    return geom;
  }

  // ---------------------------------------------------------------------------
  // 5. Shared 4-Texture Baked Procedural VFX Pack (<= 384px Desktop / <= 256px Mobile)
  // ---------------------------------------------------------------------------
  function createProceduralVfxTexturePack(THREE, opts) {
    var cfg = opts || {};
    var isMobile = Boolean(cfg.isMobile);
    var budgetCap = isMobile ? PEAK_VFX_BUDGETS.mobile.maxProceduralTexturePx : PEAK_VFX_BUDGETS.desktop.maxProceduralTexturePx;
    var defaultSize = isMobile ? 192 : 256;
    var size = clamp(Math.round(Number(cfg.size || defaultSize)), 32, budgetCap);
    var rng = createSeededRng(cfg.seed !== undefined ? cfg.seed : 84301);

    function makeRgbaTex(fillPixelFn) {
      var data = new Uint8Array(size * size * 4);
      for (var y = 0; y < size; y += 1) {
        var ny = (y + 0.5) / size;
        for (var x = 0; x < size; x += 1) {
          var nx = (x + 0.5) / size;
          var idx = (y * size + x) * 4;
          fillPixelFn(nx, ny, data, idx);
        }
      }
      var tex;
      if (typeof THREE.DataTexture === 'function') {
        tex = new THREE.DataTexture(data, size, size);
      } else {
        tex = { image: { data: data, width: size, height: size }, dispose: function () {} };
      }
      tex.needsUpdate = true;
      return tex;
    }

    // Precompute deterministic Voronoi cell seeds for crisp organic erosion
    var cellSeeds = [];
    for (var ci = 0; ci < 24; ci += 1) {
      cellSeeds.push([rng.nextFloat(), rng.nextFloat()]);
    }

    var softRadialCore = makeRgbaTex(function (u, v, out, i) {
      var dx = u * 2.0 - 1.0;
      var dy = v * 2.0 - 1.0;
      var d = Math.sqrt(dx * dx + dy * dy);
      var core = Math.round(255 * Math.pow(clamp(1.0 - d, 0.0, 1.0), 2.2));
      out[i] = core;
      out[i + 1] = core;
      out[i + 2] = core;
      out[i + 3] = core;
    });

    var voronoiErosionNoise = makeRgbaTex(function (u, v, out, i) {
      var minD = 10.0;
      for (var k = 0; k < cellSeeds.length; k += 1) {
        var sx = cellSeeds[k][0];
        var sy = cellSeeds[k][1];
        var dx = Math.abs(u - sx);
        var dy = Math.abs(v - sy);
        if (dx > 0.5) dx = 1.0 - dx;
        if (dy > 0.5) dy = 1.0 - dy;
        var dist = Math.sqrt(dx * dx + dy * dy);
        if (dist < minD) minD = dist;
      }
      var val = Math.round(255 * clamp(1.0 - minD * 3.1, 0.0, 1.0));
      out[i] = val;
      out[i + 1] = val;
      out[i + 2] = val;
      out[i + 3] = 255;
    });

    var directionalStreakLut = makeRgbaTex(function (u, v, out, i) {
      var headTail = Math.sin(Math.PI * clamp(u, 0.0, 1.0));
      var cross = 1.0 - Math.abs(v * 2.0 - 1.0);
      var streak = Math.round(255 * Math.pow(clamp(headTail * cross, 0.0, 1.0), 1.6));
      out[i] = streak;
      out[i + 1] = streak;
      out[i + 2] = streak;
      out[i + 3] = streak;
    });

    var shockwaveRingGradient = makeRgbaTex(function (u, v, out, i) {
      var dx = u * 2.0 - 1.0;
      var dy = v * 2.0 - 1.0;
      var r = Math.sqrt(dx * dx + dy * dy);
      var ring = smoothstep(0.52, 0.78, r) * (1.0 - smoothstep(0.80, 0.98, r));
      var c = Math.round(255 * clamp(ring, 0.0, 1.0));
      out[i] = c;
      out[i + 1] = c;
      out[i + 2] = c;
      out[i + 3] = c;
    });

    var textures = {
      softRadialCore: softRadialCore,
      voronoiErosionNoise: voronoiErosionNoise,
      directionalStreakLut: directionalStreakLut,
      shockwaveRingGradient: shockwaveRingGradient,
    };

    return {
      size: size,
      textureCount: 4,
      isMobile: isMobile,
      textures: textures,
      dispose: function () {
        Object.keys(textures).forEach(function (k) {
          if (textures[k] && typeof textures[k].dispose === 'function') {
            textures[k].dispose();
          }
        });
      },
    };
  }

  // ---------------------------------------------------------------------------
  // 6. 2-Pass Opaque-Depth Separated VFX Stage & Peak Combat Budget Governor
  // ---------------------------------------------------------------------------
  function createTwoPassVfxStage(THREE, opts) {
    var cfg = opts || {};
    var isMobile = Boolean(cfg.isMobile);
    var budget = isMobile ? PEAK_VFX_BUDGETS.mobile : PEAK_VFX_BUDGETS.desktop;
    var opaqueGroup = new THREE.Group();
    opaqueGroup.name = 'LudusOpaqueSceneGroup';
    var vfxRootGroup = new THREE.Group();
    vfxRootGroup.name = 'LudusVfxRootGroup';

    var maxLights = clamp(
      Number(cfg.maxPointLights !== undefined ? cfg.maxPointLights : budget.maxActivePointLights),
      0,
      budget.maxActivePointLights
    );
    var lightPool = [];
    for (var li = 0; li < maxLights; li += 1) {
      var pt = typeof THREE.PointLight === 'function'
        ? new THREE.PointLight(0xffcc88, 0.0, 6.0, 2.0)
        : { visible: false, intensity: 0.0, position: { set: function () {} } };
      pt.visible = false;
      lightPool.push(pt);
      vfxRootGroup.add(pt);
    }

    var impactPostIntensity = 0.0;

    function checkBudget(telemetry) {
      var tel = telemetry || {};
      var violations = [];
      var drawCalls = Number(tel.drawCalls || 0);
      var maxTexPx = Number(tel.maxProceduralTexturePx || 0);
      var activeLights = Number(
        tel.activePointLights !== undefined
          ? tel.activePointLights
          : lightPool.filter(function (l) { return l.visible && l.intensity > 0.001; }).length
      );
      var overdrawPasses = Number(tel.fullscreenOverdrawPasses || 1);

      if (drawCalls > budget.maxDrawCalls) {
        violations.push('VFX_BUDGET_DRAW_CALLS:' + drawCalls + '>' + budget.maxDrawCalls);
      }
      if (maxTexPx > budget.maxProceduralTexturePx) {
        violations.push('VFX_BUDGET_TEXTURE_DIM:' + maxTexPx + '>' + budget.maxProceduralTexturePx);
      }
      if (activeLights > budget.maxActivePointLights) {
        violations.push('VFX_BUDGET_POINT_LIGHTS:' + activeLights + '>' + budget.maxActivePointLights);
      }
      if (overdrawPasses > budget.maxFullscreenOverdrawPasses) {
        violations.push('VFX_BUDGET_FULLSCREEN_OVERDRAW:' + overdrawPasses + '>' + budget.maxFullscreenOverdrawPasses);
      }
      return {
        ok: violations.length === 0,
        platform: isMobile ? 'mobile' : 'desktop',
        violations: violations,
        budget: budget,
      };
    }

    return {
      opaqueGroup: opaqueGroup,
      vfxRootGroup: vfxRootGroup,
      lightPool: lightPool,
      budget: budget,
      acquirePointLight: function (x, y, z, colorHex, intensity) {
        for (var i = 0; i < lightPool.length; i += 1) {
          if (!lightPool[i].visible) {
            var lt = lightPool[i];
            lt.visible = true;
            lt.intensity = Number(intensity || 1.2);
            if (lt.color && typeof lt.color.setHex === 'function' && colorHex !== undefined) {
              lt.color.setHex(colorHex);
            }
            if (lt.position && typeof lt.position.set === 'function') {
              lt.position.set(x, y, z);
            }
            return lt;
          }
        }
        return null;
      },
      releaseAllPointLights: function () {
        for (var i = 0; i < lightPool.length; i += 1) {
          lightPool[i].visible = false;
          lightPool[i].intensity = 0.0;
        }
      },
      setImpactPostIntensity: function (val) {
        impactPostIntensity = clamp(Number(val) || 0.0, 0.0, 1.0);
        return impactPostIntensity;
      },
      isImpactPostDormant: function () {
        return impactPostIntensity <= 0.001;
      },
      checkBudget: checkBudget,
      dispose: function () {
        lightPool.length = 0;
      },
    };
  }

  // ---------------------------------------------------------------------------
  // 7. Deterministic Browser Test Hooks & Live Renderer Diagnostics
  // ---------------------------------------------------------------------------
  function installThreeGameTestHooks(targetWindow, callbacks) {
    var win = targetWindow || (typeof window !== 'undefined' ? window : {});
    var cb = callbacks || {};
    var rng = cb.rng || createSeededRng(cb.initialSeed || 1337);
    var currentState = String(cb.initialState || 'title');
    var pausedForScreenshot = false;
    var allowedStates = Array.isArray(cb.allowedStates) && cb.allowedStates.length > 0
      ? cb.allowedStates.slice()
      : CANONICAL_UI_STATES.slice();

    var api = {
      version: KIT_VERSION,
      allowedStates: allowedStates,
      setSeed: function (seedVal) {
        var applied = rng.setSeed(seedVal);
        if (typeof cb.onSeedChange === 'function') cb.onSeedChange(applied);
        return { seed: applied, ok: true };
      },
      getSeed: function () {
        return rng.getSeed();
      },
      setState: function (stateName) {
        var next = String(stateName || '').trim();
        if (!next) {
          return { state: currentState, ok: false, error: 'EMPTY_STATE_NAME' };
        }
        currentState = next;
        if (typeof cb.onStateChange === 'function') cb.onStateChange(next);
        return { state: currentState, ok: true };
      },
      getState: function () {
        return currentState;
      },
      setPausedForScreenshot: function (on) {
        pausedForScreenshot = Boolean(on);
        if (typeof cb.onPauseForScreenshot === 'function') {
          cb.onPauseForScreenshot(pausedForScreenshot);
        }
        return { pausedForScreenshot: pausedForScreenshot, state: currentState, ok: true };
      },
      isPausedForScreenshot: function () {
        return pausedForScreenshot;
      },
      stepFixedFrames: function (frameCount, fixedDt) {
        var count = clamp(Math.round(Number(frameCount) || 1), 1, 600);
        var dt = clamp(Number(fixedDt || 1 / 60), 1 / 240, 0.1);
        if (typeof cb.onStepFixedFrame === 'function') {
          for (var i = 0; i < count; i += 1) {
            cb.onStepFixedFrame(dt, i);
          }
        }
        return { steppedFrames: count, dt: dt, state: currentState, ok: true };
      },
    };

    win.__THREE_GAME_TEST_HOOKS__ = api;
    return api;
  }

  function createThreeGameDiagnostics(targetWindow, opts) {
    var win = targetWindow || (typeof window !== 'undefined' ? window : {});
    var cfg = opts || {};
    var diag = {
      version: KIT_VERSION,
      frame: 0,
      state: String(cfg.initialState || 'title'),
      seed: Number(cfg.initialSeed || 1337),
      pausedForScreenshot: false,
      score: 0,
      objective: String(cfg.initialObjective || ''),
      complete: false,
      failed: false,
      playerPosition: { x: 0, y: 0, z: 0 },
      drawCalls: 0,
      triangles: 0,
      textures: 0,
      geometries: 0,
      frameTimeMs: 0.0,
      vfxBudgetOk: true,
    };

    win.__THREE_GAME_DIAGNOSTICS__ = diag;

    return {
      diagnostics: diag,
      update: function (renderer, frameState) {
        var st = frameState || {};
        diag.frame += 1;
        if (st.state !== undefined) diag.state = String(st.state);
        if (st.seed !== undefined) diag.seed = Number(st.seed);
        if (st.pausedForScreenshot !== undefined) diag.pausedForScreenshot = Boolean(st.pausedForScreenshot);
        if (st.score !== undefined) diag.score = Number(st.score);
        if (st.objective !== undefined) diag.objective = String(st.objective);
        if (st.complete !== undefined) diag.complete = Boolean(st.complete);
        if (st.failed !== undefined) diag.failed = Boolean(st.failed);
        if (st.frameTimeMs !== undefined) diag.frameTimeMs = Math.round(Number(st.frameTimeMs) * 100) / 100;
        if (st.vfxBudgetOk !== undefined) diag.vfxBudgetOk = Boolean(st.vfxBudgetOk);
        if (st.playerPosition) {
          diag.playerPosition.x = Math.round((Number(st.playerPosition.x) || 0) * 1000) / 1000;
          diag.playerPosition.y = Math.round((Number(st.playerPosition.y) || 0) * 1000) / 1000;
          diag.playerPosition.z = Math.round((Number(st.playerPosition.z) || 0) * 1000) / 1000;
        }
        if (renderer && renderer.info) {
          var rInfo = renderer.info.render || {};
          var mInfo = renderer.info.memory || {};
          diag.drawCalls = Number(rInfo.calls || 0);
          diag.triangles = Number(rInfo.triangles || 0);
          diag.textures = Number(mInfo.textures || 0);
          diag.geometries = Number(mInfo.geometries || 0);
        }
        return diag;
      },
    };
  }

  return {
    KIT_VERSION: KIT_VERSION,
    CANONICAL_UI_STATES: CANONICAL_UI_STATES,
    TOPOLOGY_ARCHETYPES: TOPOLOGY_ARCHETYPES,
    PEAK_VFX_BUDGETS: PEAK_VFX_BUDGETS,
    VFX_SHADERS: VFX_SHADERS,
    createSeededRng: createSeededRng,
    createFiveBeatVfxTimeline: createFiveBeatVfxTimeline,
    createVfxTopologyGeometry: createVfxTopologyGeometry,
    createProceduralVfxTexturePack: createProceduralVfxTexturePack,
    createTwoPassVfxStage: createTwoPassVfxStage,
    installThreeGameTestHooks: installThreeGameTestHooks,
    createThreeGameDiagnostics: createThreeGameDiagnostics,
  };
});
