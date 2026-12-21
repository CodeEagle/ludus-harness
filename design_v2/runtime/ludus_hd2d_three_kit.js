/**
 * LUDUS-HARNESS v8.41.0 — Universal Zero-CDN HTML5 + Three.js WebGL2 HD-2D Runtime Kit
 * (`design_v2/runtime/ludus_hd2d_three_kit.js`)
 *
 * UMD module supporting both Node.js `require(...)` (pure deterministic physics, layered over/under
 * bridge elevation routing, 3D arc-length follower trails, wall-push footstep suppression, and GLSL
 * contract inspection without WebGL) and browser `window.LudusHD2DThreeKit` with Three.js WebGL2.
 *
 * Zero external CDN dependencies. Zero game-specific identifiers.
 */
(function (root, factory) {
  'use strict';
  const api = factory();
  if (typeof module === 'object' && module.exports) {
    module.exports = api;
  }
  if (root && typeof root === 'object') {
    root.LudusHD2DThreeKit = api;
  }
})(typeof globalThis !== 'undefined' ? globalThis : (typeof window !== 'undefined' ? window : this), function () {
  'use strict';

  const KIT_VERSION = '8.42.1';
  const DIR8_NAMES = ['e', 'se', 's', 'sw', 'w', 'nw', 'n', 'ne'];

  function clamp(v, lo, hi) {
    return v < lo ? lo : (v > hi ? hi : v);
  }

  function lerp(a, b, t) {
    return a + (b - a) * t;
  }

  function smoothstep(edge0, edge1, x) {
    const span = Math.max(1e-6, edge1 - edge0);
    const t = clamp((x - edge0) / span, 0.0, 1.0);
    return t * t * (3.0 - 2.0 * t);
  }

  function moveToward(current, target, maxDelta) {
    if (Math.abs(target - current) <= maxDelta) return target;
    return current + Math.sign(target - current) * maxDelta;
  }

  function normalizePoint3D(pt) {
    if (Array.isArray(pt)) {
      return {
        x: Number(pt[0]) || 0,
        y: Number(pt[1]) || 0,
        z: Number(pt[2]) || 0,
      };
    }
    return {
      x: Number(pt && pt.x) || 0,
      y: Number(pt && pt.y) || 0,
      z: Number(pt && pt.z) || 0,
    };
  }

  // ============================================================================
  // 1. PURE DETERMINISTIC CORE (Node.js & Browser — No WebGL Required)
  // ============================================================================

  function evalFloorRecordAt(fl, x, z, eps) {
    if (!fl || typeof fl !== 'object') return null;
    const x0 = Number(fl.x);
    const z0 = Number(fl.z);
    const x1 = Number(fl.X);
    const z1 = Number(fl.Z);
    const y0 = Number(fl.y);
    if (!Number.isFinite(x0) || !Number.isFinite(z0) || !Number.isFinite(x1) || !Number.isFinite(z1) || !Number.isFinite(y0)) {
      return null;
    }
    if (x < x0 - eps || x > x1 + eps || z < z0 - eps || z > z1 + eps) {
      return null;
    }
    const axis = String(fl.axis || '').toLowerCase();
    const surface = String(fl.surface || 'stone');
    if (axis === 'x' && Number.isFinite(Number(fl.end))) {
      const span = Math.max(1e-6, x1 - x0);
      const t = clamp((x - x0) / span, 0.0, 1.0);
      return { y: lerp(y0, Number(fl.end), t), isRamp: true, surface };
    }
    if (axis === 'z' && Number.isFinite(Number(fl.end))) {
      const span = Math.max(1e-6, z1 - z0);
      const t = clamp((z - z0) / span, 0.0, 1.0);
      return { y: lerp(y0, Number(fl.end), t), isRamp: true, surface };
    }
    return { y: y0, isRamp: false, surface };
  }

  function sampleLayeredFloorInfo(floors, x, z, prevY, stepLimit) {
    if (!Array.isArray(floors) || floors.length === 0) return null;
    const eps = 1e-4;
    const limit = Number.isFinite(stepLimit) ? Number(stepLimit) : 0.36;
    const candidates = [];
    for (let i = 0; i < floors.length; i += 1) {
      const hit = evalFloorRecordAt(floors[i], x, z, eps);
      if (hit !== null) {
        candidates.push(hit);
      }
    }
    if (candidates.length === 0) return null;

    if (prevY === null || prevY === undefined || !Number.isFinite(Number(prevY))) {
      candidates.sort(function (a, b) { return a.y - b.y; });
      return candidates[0];
    }

    const refY = Number(prevY);
    const within = [];
    for (let i = 0; i < candidates.length; i += 1) {
      const c = candidates[i];
      const diff = Math.abs(c.y - refY);
      if (diff <= limit + 1e-6) {
        within.push({ y: c.y, isRamp: c.isRamp, surface: c.surface, diff: diff });
      }
    }
    if (within.length === 0) return null;

    const ramps = within.filter(function (item) { return item.isRamp; });
    if (ramps.length > 0) {
      ramps.sort(function (a, b) { return a.diff - b.diff; });
      return ramps[0];
    }
    within.sort(function (a, b) { return a.diff - b.diff; });
    return within[0];
  }

  /**
   * Resolves continuous floor elevation at `(x, z)` across overlapping multi-elevation surfaces
   * (e.g., over/under-bridge decks), prioritizing `axis: 'x'|'z'` sloped ramps within `stepLimit`.
   */
  function sampleLayeredFloorHeight(floors, x, z, prevY = null, stepLimit = 0.36) {
    const info = sampleLayeredFloorInfo(floors, x, z, prevY, stepLimit);
    return info === null ? null : info.y;
  }

  function resolveCapsuleBarrierPushout(x, z, y, radius, actorHeight, barriers) {
    let cx = x;
    let cz = z;
    let hitAny = false;
    if (!Array.isArray(barriers) || barriers.length === 0) {
      return { x: cx, z: cz, hit: false };
    }
    const footMin = y + 0.04;
    const headMax = y + actorHeight;

    for (let pass = 0; pass < 2; pass += 1) {
      for (let i = 0; i < barriers.length; i += 1) {
        const br = barriers[i];
        if (!br || typeof br !== 'object') continue;
        const yMin = Number.isFinite(Number(br.y_min)) ? Number(br.y_min)
          : (Number.isFinite(Number(br.yMin)) ? Number(br.yMin) : -1e6);
        const yMax = Number.isFinite(Number(br.y_max)) ? Number(br.y_max)
          : (Number.isFinite(Number(br.yMax)) ? Number(br.yMax) : 1e6);
        if (headMax < yMin || footMin > yMax) continue;

        if (Number.isFinite(Number(br.r)) && Number.isFinite(Number(br.cx)) && Number.isFinite(Number(br.cz))) {
          const bcx = Number(br.cx);
          const bcz = Number(br.cz);
          const minDist = radius + Math.max(0.01, Number(br.r));
          const dx = cx - bcx;
          const dz = cz - bcz;
          const d = Math.hypot(dx, dz);
          if (d < minDist) {
            hitAny = true;
            if (d > 1e-6) {
              const push = (minDist - d) / d;
              cx += dx * push;
              cz += dz * push;
            } else {
              cx += minDist;
            }
          }
          continue;
        }

        const bx0 = Number(br.x);
        const bz0 = Number(br.z);
        const bx1 = Number(br.X);
        const bz1 = Number(br.Z);
        if (!Number.isFinite(bx0) || !Number.isFinite(bz0) || !Number.isFinite(bx1) || !Number.isFinite(bz1)) {
          continue;
        }

        const qx = clamp(cx, bx0, bx1);
        const qz = clamp(cz, bz0, bz1);
        const dx = cx - qx;
        const dz = cz - qz;
        const distSq = dx * dx + dz * dz;

        if (distSq > 1e-10) {
          const dist = Math.sqrt(distSq);
          if (dist < radius) {
            hitAny = true;
            const push = (radius - dist) / dist;
            cx += dx * push;
            cz += dz * push;
          }
        } else {
          // Capsule center penetrated inside AABB: push out along shallowest axis
          hitAny = true;
          const penLeft = Math.abs(cx - bx0) + radius;
          const penRight = Math.abs(bx1 - cx) + radius;
          const penTop = Math.abs(cz - bz0) + radius;
          const penBot = Math.abs(bz1 - cz) + radius;
          const minPen = Math.min(penLeft, penRight, penTop, penBot);
          if (minPen === penLeft) cx = bx0 - radius;
          else if (minPen === penRight) cx = bx1 + radius;
          else if (minPen === penTop) cz = bz0 - radius;
          else cz = bz1 + radius;
        }
      }
    }
    return { x: cx, z: cz, hit: hitAny };
  }

  /**
   * Capsule tangential slide movement (`HD2D-ENV-BOUNDARY-01`) over `worldData.floors` + `worldData.barriers`.
   * Zero coordinate-clamp air walls; returns `{ x, y, z, realSpeed, blocked, surface }`.
   */
  function moveAndSlide3D(pos, velXZ, dt, worldData, opts) {
    const options = opts || {};
    const radius = Number.isFinite(Number(options.radius)) ? Math.max(0.04, Number(options.radius)) : 0.28;
    const stepLimit = Number.isFinite(Number(options.stepLimit)) ? Math.max(0.04, Number(options.stepLimit)) : 0.36;
    const actorHeight = Number.isFinite(Number(options.actorHeight)) ? Math.max(0.5, Number(options.actorHeight)) : 1.75;

    const startX = Number(pos && pos.x) || 0;
    const startZ = Number(pos && pos.z) || 0;
    const floors = (worldData && Array.isArray(worldData.floors)) ? worldData.floors : [];
    const barriers = (worldData && Array.isArray(worldData.barriers)) ? worldData.barriers : [];

    const hasStartY = pos && pos.y !== undefined && pos.y !== null && Number.isFinite(Number(pos.y));
    const initInfo = sampleLayeredFloorInfo(floors, startX, startZ, hasStartY ? Number(pos.y) : null, stepLimit);
    let cx = startX;
    let cz = startZ;
    let cy = initInfo !== null ? initInfo.y : (hasStartY ? Number(pos.y) : 0);
    let currentSurface = initInfo !== null ? initInfo.surface : 'stone';

    const rawDt = Number(dt) || 0;
    if (rawDt <= 0) {
      return { x: cx, y: cy, z: cz, realSpeed: 0, blocked: false, surface: currentSurface };
    }
    const safeDt = Math.min(rawDt, 0.1);
    const vx = Number(velXZ && (velXZ.x !== undefined ? velXZ.x : velXZ.vx)) || 0;
    const vz = Number(velXZ && (velXZ.z !== undefined ? velXZ.z : velXZ.vz)) || 0;
    const totalDx = vx * safeDt;
    const totalDz = vz * safeDt;
    const desiredDist = Math.hypot(totalDx, totalDz);

    if (desiredDist < 1e-8) {
      return { x: cx, y: cy, z: cz, realSpeed: 0, blocked: false, surface: currentSurface };
    }

    const substeps = Math.max(1, Math.min(8, Math.ceil(desiredDist / Math.max(0.06, radius * 0.45))));
    const stepDx = totalDx / substeps;
    const stepDz = totalDz / substeps;
    let blocked = false;

    for (let s = 0; s < substeps; s += 1) {
      const candX = cx + stepDx;
      const candZ = cz + stepDz;
      const pushed = resolveCapsuleBarrierPushout(candX, candZ, cy, radius, actorHeight, barriers);
      if (pushed.hit) blocked = true;

      const floorFull = floors.length > 0
        ? sampleLayeredFloorInfo(floors, pushed.x, pushed.z, cy, stepLimit)
        : { y: cy, surface: currentSurface };

      if (floorFull !== null) {
        cx = pushed.x;
        cz = pushed.z;
        cy = floorFull.y;
        currentSurface = floorFull.surface;
        continue;
      }

      // Cliff / floor-edge tangential slide fallback: try X-only then Z-only
      blocked = true;
      let slid = false;

      if (Math.abs(stepDx) > 1e-7) {
        const pushX = resolveCapsuleBarrierPushout(cx + stepDx, cz, cy, radius, actorHeight, barriers);
        const floorX = sampleLayeredFloorInfo(floors, pushX.x, pushX.z, cy, stepLimit);
        if (floorX !== null) {
          cx = pushX.x;
          cz = pushX.z;
          cy = floorX.y;
          currentSurface = floorX.surface;
          slid = true;
        }
      }

      if (!slid && Math.abs(stepDz) > 1e-7) {
        const pushZ = resolveCapsuleBarrierPushout(cx, cz + stepDz, cy, radius, actorHeight, barriers);
        const floorZ = sampleLayeredFloorInfo(floors, pushZ.x, pushZ.z, cy, stepLimit);
        if (floorZ !== null) {
          cx = pushZ.x;
          cz = pushZ.z;
          cy = floorZ.y;
          currentSurface = floorZ.surface;
          slid = true;
        }
      }
    }

    const actualDist = Math.hypot(cx - startX, cz - startZ);
    if (desiredDist > 1e-5 && actualDist < desiredDist * 0.85) {
      blocked = true;
    }
    const realSpeed = actualDist / safeDt;

    return {
      x: cx,
      y: cy,
      z: cz,
      realSpeed: realSpeed,
      blocked: blocked,
      surface: currentSurface,
    };
  }

  /**
   * Maps XZ velocity `(vx, vz)` (`+X=e`, `-X=w`, `+Z=s`, `-Z=n`) to canonical 8-direction names.
   */
  function vectorToDir8(vx, vz, fallback = 's') {
    const x = Number(vx) || 0;
    const z = Number(vz) || 0;
    if (x * x + z * z < 1e-6) return fallback || 's';
    const deg = Math.atan2(z, x) * (180.0 / Math.PI);
    if (deg >= -22.5 && deg < 22.5) return 'e';
    if (deg >= 22.5 && deg < 67.5) return 'se';
    if (deg >= 67.5 && deg < 112.5) return 's';
    if (deg >= 112.5 && deg < 157.5) return 'sw';
    if (deg >= 157.5 || deg < -157.5) return 'w';
    if (deg >= -157.5 && deg < -112.5) return 'nw';
    if (deg >= -112.5 && deg < -67.5) return 'n';
    return 'ne';
  }

  /**
   * Samples a party follower along a 3D breadcrumb polyline (`breadcrumbs[0]` = leader) at
   * cumulative 3D arc-length `targetArcDist`, preserving true bridge/stair `Y` height.
   */
  function samplePolyline3DTrail(breadcrumbs, targetArcDist) {
    if (!Array.isArray(breadcrumbs) || breadcrumbs.length === 0) {
      return {
        position: { x: 0, y: 0, z: 0 },
        tangentXZ: { x: 0, z: 1 },
        dir8: 's',
      };
    }
    const pts = breadcrumbs.map(normalizePoint3D);
    const target = Math.max(0, Number(targetArcDist) || 0);
    if (pts.length === 1 || target <= 0) {
      let tx = 0;
      let tz = 1;
      if (pts.length >= 2) {
        const dx = pts[0].x - pts[1].x;
        const dz = pts[0].z - pts[1].z;
        const len = Math.hypot(dx, dz);
        if (len > 1e-5) {
          tx = dx / len;
          tz = dz / len;
        }
      }
      return {
        position: { x: pts[0].x, y: pts[0].y, z: pts[0].z },
        tangentXZ: { x: tx, z: tz },
        dir8: vectorToDir8(tx, tz),
      };
    }

    let accum = 0.0;
    for (let i = 0; i < pts.length - 1; i += 1) {
      const p0 = pts[i];
      const p1 = pts[i + 1];
      const segLen = Math.hypot(p1.x - p0.x, p1.y - p0.y, p1.z - p0.z);
      if (segLen < 1e-5) continue;
      if (accum + segLen >= target) {
        const frac = clamp((target - accum) / segLen, 0.0, 1.0);
        const pos = {
          x: lerp(p0.x, p1.x, frac),
          y: lerp(p0.y, p1.y, frac),
          z: lerp(p0.z, p1.z, frac),
        };
        const fdx = p0.x - p1.x;
        const fdz = p0.z - p1.z;
        const flen = Math.hypot(fdx, fdz);
        const tangentXZ = flen > 1e-5 ? { x: fdx / flen, z: fdz / flen } : { x: 0, z: 1 };
        return {
          position: pos,
          tangentXZ: tangentXZ,
          dir8: vectorToDir8(tangentXZ.x, tangentXZ.z),
        };
      }
      accum += segLen;
    }

    const lastIdx = pts.length - 1;
    const tail = pts[lastIdx];
    const prev = pts[lastIdx - 1];
    const tdx = prev.x - tail.x;
    const tdz = prev.z - tail.z;
    const tlen = Math.hypot(tdx, tdz);
    const tailTangent = tlen > 1e-5 ? { x: tdx / tlen, z: tdz / tlen } : { x: 0, z: 1 };
    return {
      position: { x: tail.x, y: tail.y, z: tail.z },
      tangentXZ: tailTangent,
      dir8: vectorToDir8(tailTangent.x, tailTangent.z),
    };
  }

  /**
   * Real-displacement footstep cadence tracker (`HD2D-OCCLUSION-CLEAR-RIM-01`).
   * Suppresses phantom wall-push footsteps whenever `realSpeed < minRealSpeed` (default `0.18`).
   */
  function createFootstepTracker(opts) {
    const options = opts || {};
    const stride = Number.isFinite(Number(options.stride)) ? Math.max(0.15, Number(options.stride)) : 1.35;
    const minRealSpeed = Number.isFinite(Number(options.minRealSpeed)) ? Math.max(0.05, Number(options.minRealSpeed)) : 0.18;
    const onStep = typeof options.onStep === 'function' ? options.onStep : null;

    let distanceAccum = 0.0;
    let stepCount = 0;

    return {
      stride: stride,
      minRealSpeed: minRealSpeed,
      update: function (dt, realSpeed, surface = 'stone', worldPos = null) {
        const safeDt = Math.max(0, Math.min(Number(dt) || 0, 1.0));
        const spd = Number(realSpeed) || 0;
        const surf = String(surface || 'stone');
        if (safeDt <= 0 || spd < minRealSpeed) {
          return {
            triggered: false,
            surface: surf,
            distanceAccum: distanceAccum,
            stepCount: stepCount,
            suppressed: spd < minRealSpeed,
          };
        }
        distanceAccum += spd * safeDt;
        let triggered = false;
        while (distanceAccum >= stride) {
          distanceAccum -= stride;
          stepCount += 1;
          triggered = true;
          if (onStep) {
            onStep({ surface: surf, worldPos: worldPos, stepCount: stepCount, realSpeed: spd });
          }
        }
        return {
          triggered: triggered,
          surface: surf,
          distanceAccum: distanceAccum,
          stepCount: stepCount,
          suppressed: false,
        };
      },
      reset: function () {
        distanceAccum = 0.0;
        stepCount = 0;
      },
      getState: function () {
        return { distanceAccum: distanceAccum, stepCount: stepCount, stride: stride, minRealSpeed: minRealSpeed };
      },
    };
  }

  // ============================================================================
  // 2. WEBGL2 / THREE.JS SHADER LIBRARY (`SHADERS`)
  // ============================================================================

  const POST_VERT = /* glsl */ `
varying vec2 vUv;
void main() {
  vUv = uv;
  gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
}
`;

  const POST_TILTSHIFT_AGX_FRAG = /* glsl */ `
precision highp float;
varying vec2 vUv;

uniform sampler2D u_sceneTex;
uniform vec2 u_resolution;
uniform float u_time;
uniform float u_exposure;
uniform float u_shoulderCap;
uniform float u_topBlurEnd;
uniform float u_bottomBlurStart;
uniform float u_maxBlurPx;
uniform float u_bokehBoost;
uniform float u_vignette;
uniform float u_grainStrength;
uniform float u_mobileFast;
uniform float u_dialogueFocus;
uniform float u_inputIsLinear;
uniform sampler2D u_depthTex;
uniform float u_hasDepthTex;
uniform float u_cameraNear;
uniform float u_cameraFar;
uniform float u_focusNear;
uniform float u_focusFar;
uniform float u_nearTransition;
uniform float u_farTransition;
uniform float u_ssaoStrength;
uniform float u_ssaoRadiusPx;
uniform float u_bloomStrength;
uniform float u_bloomThreshold;
uniform float u_depthFogStrength;
uniform vec3 u_depthFogColor;
uniform vec3 u_shadowTint;
uniform vec3 u_highlightTint;

// Troy Sobotka AgX inset & outset matrices
const mat3 AGX_INSET = mat3(
  0.842479062253094, 0.0423282422610123, 0.0423756549057051,
  0.0784335999999992, 0.878468636469772, 0.0784336,
  0.0792237451477643, 0.0791661274605434, 0.879142973793104
);

const mat3 AGX_OUTSET = mat3(
  1.19687900512017, -0.0528968517574562, -0.0529716355144438,
  -0.0980208811401368, 1.15190312990417, -0.0980434501171241,
  -0.0990297440797205, -0.0989611768448433, 1.15107367264116
);

vec3 agxDefaultContrastApprox(vec3 x) {
  vec3 x2 = x * x;
  vec3 x4 = x2 * x2;
  return 15.5 * x4 * x2
       - 40.14 * x4 * x
       + 31.96 * x4
       - 6.868 * x2 * x
       + 0.4298 * x2
       + 0.1191 * x
       - 0.00232;
}

vec3 agxTonemap(vec3 linearColor) {
  vec3 val = max(AGX_INSET * (linearColor * max(u_exposure, 0.05)), vec3(1e-6));
  val = clamp((log2(val) + 10.0) / 14.0, 0.0, 1.0);
  val = agxDefaultContrastApprox(val);
  val = clamp(AGX_OUTSET * val, 0.0, 1.0);
  vec3 srgb = pow(val, vec3(1.0 / 2.2));
  // Soft highlight shoulder cap <= 0.94 prevents blown-out lantern clipping
  float capLim = clamp(u_shoulderCap, 0.80, 0.94);
  return min(srgb, vec3(capLim));
}

float filmHash(vec2 p) {
  return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453);
}

float viewZFromDepth(float depthSample) {
  float zNdc = depthSample * 2.0 - 1.0;
  float denom = max(1e-5, (u_cameraFar + u_cameraNear - zNdc * (u_cameraFar - u_cameraNear)));
  return (2.0 * u_cameraNear * u_cameraFar) / denom;
}

float computeDepthCoc(float viewZ) {
  float nearCoc = clamp((u_focusNear - viewZ) / max(0.5, u_nearTransition), 0.0, 1.0);
  float farCoc = clamp((viewZ - u_focusFar) / max(1.0, u_farTransition), 0.0, 1.0);
  return max(nearCoc, farCoc);
}

void main() {
  // Note: WebGL UV.y = 0 at bottom, 1 at top; map screen-top fraction (1.0 - vUv.y) to match u_topBlurEnd <= 0.16 & u_bottomBlurStart >= 0.86
  float screenY = 1.0 - vUv.y;
  float effTopEnd = mix(u_topBlurEnd, min(0.24, u_topBlurEnd + 0.08), u_dialogueFocus);
  float effBotStart = mix(u_bottomBlurStart, max(0.78, u_bottomBlurStart - 0.06), u_dialogueFocus);

  float tTop = clamp((effTopEnd - screenY) / max(effTopEnd, 0.001), 0.0, 1.0);
  float tBot = clamp((screenY - effBotStart) / max(1.0 - effBotStart, 0.001), 0.0, 1.0);
  float tScreenBand = max(tTop, tBot);

  float centerDepth = (u_hasDepthTex > 0.5) ? texture2D(u_depthTex, vUv).x : 0.5;
  float centerZ = (u_hasDepthTex > 0.5) ? viewZFromDepth(centerDepth) : 20.0;
  float depthCoc = (u_hasDepthTex > 0.5) ? computeDepthCoc(centerZ) : 0.0;
  // Physical camera-space Depth-DoF combined with subtle miniature peripheral tilt-shift
  float tBlur = (u_hasDepthTex > 0.5) ? max(depthCoc, tScreenBand * 0.36) : tScreenBand;
  float curve = tBlur * tBlur * (3.0 - 2.0 * tBlur);

  vec2 invRes = 1.0 / max(u_resolution, vec2(1.0));
  float radiusPx = curve * mix(u_maxBlurPx, u_maxBlurPx * 1.25, u_dialogueFocus);

  vec3 acc = texture2D(u_sceneTex, vUv).rgb;
  float wSum = 1.0;
  const float GOLDEN_ANGLE = 2.39996323;

  if (radiusPx > 0.25) {
    if (u_mobileFast > 0.5) {
      // Thermal-safe 4-tap Vogel disk bokeh for mobile WebGL2
      for (int i = 0; i < 4; i++) {
        float fi = float(i);
        float r = sqrt((fi + 0.5) / 4.0) * radiusPx;
        float ang = fi * GOLDEN_ANGLE + 0.45;
        vec2 sUv = clamp(vUv + vec2(cos(ang), sin(ang)) * invRes * r, vec2(0.001), vec2(0.999));
        vec3 s = texture2D(u_sceneTex, sUv).rgb;
        float depthGuard = 1.0;
        if (u_hasDepthTex > 0.5) {
          float sZ = viewZFromDepth(texture2D(u_depthTex, sUv).x);
          float sCoc = computeDepthCoc(sZ);
          depthGuard = (sZ < centerZ - 1.0 && sCoc < 0.22) ? 0.14 : 1.0;
        }
        float luma = max(dot(s, vec3(0.2126, 0.7152, 0.0722)), 0.0);
        float w = (1.0 + luma * luma * u_bokehBoost * curve) * depthGuard;
        acc += s * w;
        wSum += w;
      }
    } else {
      // Film-grade 12-tap Vogel disk bokeh for desktop with foreground anti-bleed guard
      for (int i = 0; i < 12; i++) {
        float fi = float(i);
        float r = sqrt((fi + 0.5) / 12.0) * radiusPx;
        float ang = fi * GOLDEN_ANGLE;
        vec2 sUv = clamp(vUv + vec2(cos(ang), sin(ang)) * invRes * r, vec2(0.001), vec2(0.999));
        vec3 s = texture2D(u_sceneTex, sUv).rgb;
        float depthGuard = 1.0;
        if (u_hasDepthTex > 0.5) {
          float sZ = viewZFromDepth(texture2D(u_depthTex, sUv).x);
          float sCoc = computeDepthCoc(sZ);
          depthGuard = (sZ < centerZ - 1.0 && sCoc < 0.22) ? 0.14 : 1.0;
        }
        float luma = max(dot(s, vec3(0.2126, 0.7152, 0.0722)), 0.0);
        float luma2 = luma * luma;
        float w = (1.0 + luma2 * luma2 * u_bokehBoost * curve) * depthGuard;
        acc += s * w;
        wSum += w;
      }
    }
  }

  vec3 rawScene = max(acc / wSum, vec3(0.0));
  // Three.js WebGLRenderTarget stores linear radiance; avoid double-gamma shadow crushing!
  vec3 linearScene = mix(pow(rawScene, vec3(2.2)), rawScene, clamp(u_inputIsLinear, 0.0, 1.0));

  // Symmetric-pair Laplacian Depth-Crevice SSAO: zero darkening on flat floors/ramps, crisp contact AO in corners!
  if (u_hasDepthTex > 0.5 && centerDepth < 0.9985 && u_ssaoStrength > 0.001) {
    float aoSum = 0.0;
    float aoPairs = (u_mobileFast > 0.5) ? 2.0 : 4.0;
    float baseRad = max(3.0, u_ssaoRadiusPx);
    for (int i = 0; i < 4; i++) {
      if (u_mobileFast > 0.5 && i >= 2) break;
      float fi = float(i);
      float ang = fi * 0.78539816 + 0.35;
      float rPx = baseRad * (0.65 + 0.35 * mod(fi, 2.0));
      vec2 off = vec2(cos(ang), sin(ang)) * invRes * rPx;
      float zPlus = viewZFromDepth(texture2D(u_depthTex, clamp(vUv + off, vec2(0.001), vec2(0.999))).x);
      float zMinus = viewZFromDepth(texture2D(u_depthTex, clamp(vUv - off, vec2(0.001), vec2(0.999))).x);
      float pairAvg = 0.5 * (zPlus + zMinus);
      float lap = centerZ - pairAvg;
      float rangeW = smoothstep(1.65, 0.25, abs(zPlus - zMinus)) * smoothstep(1.80, 0.12, lap);
      aoSum += smoothstep(0.025, 0.38, lap) * rangeW;
    }
    float aoFactor = 1.0 - clamp((aoSum / aoPairs) * 1.35, 0.0, 0.65) * clamp(u_ssaoStrength, 0.0, 1.0);
    linearScene *= aoFactor;
  }

  // Through-arch atmospheric perspective depth haze
  if (u_hasDepthTex > 0.5 && centerDepth < 0.9992 && u_depthFogStrength > 0.001) {
    float hazeT = smoothstep(u_focusFar + 1.5, u_focusFar + 28.0, centerZ) * clamp(u_depthFogStrength, 0.0, 0.65);
    linearScene = mix(linearScene, u_depthFogColor, hazeT);
  }

  // Selective multi-ring warm HDR bloom BEFORE AgX tonemapping (lanterns, torches & glowing mullioned windows)
  if (u_bloomStrength > 0.001) {
    vec3 bloomAcc = vec3(0.0);
    float bCount = (u_mobileFast > 0.5) ? 4.0 : 8.0;
    for (int i = 0; i < 8; i++) {
      if (u_mobileFast > 0.5 && i >= 4) break;
      float fi = float(i);
      float ang = fi * GOLDEN_ANGLE + 0.25;
      float rad = mix(10.0, 28.0, (fi + 0.5) / bCount);
      vec2 bUv = clamp(vUv + vec2(cos(ang), sin(ang)) * invRes * rad, vec2(0.001), vec2(0.999));
      vec3 bs = max(texture2D(u_sceneTex, bUv).rgb, vec3(0.0));
      vec3 bLin = mix(pow(bs, vec3(2.2)), bs, clamp(u_inputIsLinear, 0.0, 1.0));
      float bLuma = dot(bLin, vec3(0.2126, 0.7152, 0.0722));
      float knee = max(0.0, bLuma - u_bloomThreshold);
      bloomAcc += bLin * (knee / (knee + 0.65));
    }
    linearScene += (bloomAcc / bCount) * clamp(u_bloomStrength, 0.0, 1.2);
  }

  vec3 graded = agxTonemap(linearScene);

  // Subtle cool-shadow / warm-amber highlight split-tone
  float lum = dot(graded, vec3(0.2126, 0.7152, 0.0722));
  graded = mix(graded * u_shadowTint, graded * u_highlightTint, smoothstep(0.22, 0.74, lum));

  // Elliptical corner vignette (never flat black bars)
  vec2 centered = (vUv - vec2(0.5, 0.48)) * vec2(1.08, 1.18);
  float vig = smoothstep(0.46, 0.98, length(centered)) * mix(u_vignette, u_vignette * 1.25, u_dialogueFocus);
  graded *= (1.0 - clamp(vig, 0.0, 0.65));

  if (u_mobileFast < 0.5 && u_grainStrength > 0.0005) {
    float g = (filmHash(vUv * 512.0 + vec2(fract(u_time), 0.0)) - 0.5) * u_grainStrength;
    graded = clamp(graded + vec3(g), vec3(0.0), vec3(0.94));
  }

  gl_FragColor = vec4(graded, 1.0);
}
`;

  const OCCLUDED_SILHOUETTE_VERT = /* glsl */ `
varying vec2 vUv;
void main() {
  vUv = uv;
  gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
}
`;

  const OCCLUDED_SILHOUETTE_FRAG = /* glsl */ `
precision highp float;
varying vec2 vUv;

uniform sampler2D u_map;
uniform vec2 u_texSize;
uniform vec4 u_uvBounds;
uniform vec4 u_rimColor;
uniform vec3 u_fillColor;
uniform float u_fillAlpha;
uniform float u_outlinePx;
uniform float u_strength;
uniform float u_time;

float sampleAtlasAlpha(vec2 p) {
  if (p.x < u_uvBounds.x || p.x > u_uvBounds.z || p.y < u_uvBounds.y || p.y > u_uvBounds.w) {
    return 0.0;
  }
  return texture2D(u_map, p).a;
}

void main() {
  if (u_strength < 0.01) {
    discard;
  }
  // Note: spriteGeom UVs are already mapped into atlas space [u0..u1, v0..v1] by applyAtlasFrame;
  // do NOT double-remap vUv through u_uvBounds!
  vec2 atlasUv = vUv;
  float a = sampleAtlasAlpha(atlasUv);
  if (a < 0.35) {
    discard;
  }

  vec2 texel = max(u_outlinePx, 1.0) / max(u_texSize, vec2(1.0));
  float nbMin = 1.0;
  nbMin = min(nbMin, sampleAtlasAlpha(atlasUv + vec2( texel.x,  0.0)));
  nbMin = min(nbMin, sampleAtlasAlpha(atlasUv + vec2(-texel.x,  0.0)));
  nbMin = min(nbMin, sampleAtlasAlpha(atlasUv + vec2( 0.0,  texel.y)));
  nbMin = min(nbMin, sampleAtlasAlpha(atlasUv + vec2( 0.0, -texel.y)));
  nbMin = min(nbMin, sampleAtlasAlpha(atlasUv + vec2( texel.x,  texel.y)));
  nbMin = min(nbMin, sampleAtlasAlpha(atlasUv + vec2(-texel.x,  texel.y)));
  nbMin = min(nbMin, sampleAtlasAlpha(atlasUv + vec2( texel.x, -texel.y)));
  nbMin = min(nbMin, sampleAtlasAlpha(atlasUv + vec2(-texel.x, -texel.y)));

  float isRim = 1.0 - smoothstep(0.20, 0.45, nbMin);
  float pulse = 0.90 + 0.10 * sin(u_time * 3.2);
  vec3 col = mix(u_fillColor, u_rimColor.rgb * (1.25 * pulse), isRim);
  float outA = mix(u_fillAlpha, u_rimColor.a, isRim) * clamp(u_strength, 0.0, 1.0);
  if (outA < 0.02) discard;
  if (isRim < 0.08 && u_fillAlpha < 0.02) discard;

  gl_FragColor = vec4(col, 1.0);
}
`;

  const ROOF_CUTAWAY_IGN_CHUNK = /* glsl */ `
// Stationary opaque-pass Interleaved Gradient Noise (IGN) radial + eave-to-ridge dissolve
if (u_cutawayAmount > 0.001) {
  float rcRad = length(vLudusWorldPos.xz - u_focusWorldPos.xz) / max(0.5, u_cutawayRadius);
  float rcEave = clamp((u_eaveWorldZ - vLudusWorldPos.z) / max(1.0, u_cutawayRadius * 1.15), 0.0, 1.0);
  float rcDelay = clamp(rcRad * 0.28 + rcEave * 0.22, 0.0, 0.48);
  float rcLocalT = clamp((u_cutawayAmount * 1.52) - rcDelay, 0.0, 1.0);
  float rcIgn = fract(52.9829189 * fract(0.06711056 * gl_FragCoord.x + 0.00583715 * gl_FragCoord.y));
  if (rcLocalT >= 0.995 || rcLocalT > rcIgn) {
    discard;
  }
  ludusCutawayEdge = smoothstep(0.16, 0.0, abs(rcLocalT - rcIgn))
    * smoothstep(0.0, 0.12, rcLocalT)
    * smoothstep(1.0, 0.86, rcLocalT);
}
`;

  const RAIN_PUDDLE_VERT = /* glsl */ `
varying vec2 vUv;
varying vec3 vWorldPos;
varying vec4 vClipPos;
void main() {
  vUv = uv;
  vec4 wp = modelMatrix * vec4(position, 1.0);
  vWorldPos = wp.xyz;
  vClipPos = projectionMatrix * viewMatrix * wp;
  gl_Position = vClipPos;
}
`;

  const RAIN_PUDDLE_FRAG = /* glsl */ `
precision highp float;
varying vec2 vUv;
varying vec3 vWorldPos;
varying vec4 vClipPos;

uniform sampler2D u_reflTex;
uniform float u_hasPlanarRefl;
uniform float u_puddleAmount;
uniform float u_rainIntensity;
uniform float u_freezeAmount;
uniform float u_daylightFactor;
uniform float u_time;
uniform vec3 u_skyReflectColor;
uniform vec3 u_warmReflectColor;
uniform vec4 u_actorRipple;

float pHash(vec2 p) {
  p = fract(p * vec2(123.34, 456.21));
  p += dot(p, p + 45.32);
  return fract(p.x * p.y);
}

float pNoise(vec2 p) {
  vec2 i = floor(p);
  vec2 f = fract(p);
  f = f * f * (3.0 - 2.0 * f);
  return mix(
    mix(pHash(i), pHash(i + vec2(1.0, 0.0)), f.x),
    mix(pHash(i + vec2(0.0, 1.0)), pHash(i + vec2(1.0, 1.0)), f.x),
    f.y
  );
}

float puddleRainRing(vec2 wUv, float t) {
  vec2 cid = floor(wUv);
  vec2 f = fract(wUv) - 0.5;
  float h = pHash(cid);
  float ph = fract(t * (0.72 + h * 0.42) + h);
  vec2 ctr = (vec2(pHash(cid + 13.7), pHash(cid + 29.1)) - 0.5) * 0.44;
  float d = length(f - ctr);
  float rr = ph * 0.44;
  float ring1 = smoothstep(0.016, 0.0, abs(d - rr)) * (1.0 - ph) * (1.0 - ph);
  float ring2 = smoothstep(0.012, 0.0, abs(d - rr * 0.62)) * (1.0 - ph) * 0.35;
  return ring1 + ring2;
}

void main() {
  float effFill = max(u_puddleAmount, u_freezeAmount * 0.72);
  if (effFill < 0.02) discard;

  vec2 q = vUv * 2.0 - 1.0;
  float rad = length(q);
  float shapeNoise = pNoise(vWorldPos.xz * 1.35) * 0.65 + pNoise(vWorldPos.xz * 3.10) * 0.35;
  float lim = mix(0.32, 0.92, effFill);
  float field = rad - (shapeNoise - 0.46) * 0.42;
  float liquidMask = smoothstep(lim, lim - 0.10, field);
  float dampFringe = smoothstep(lim + 0.16, lim - 0.03, field) * (1.0 - liquidMask * 0.85);
  float mask = max(liquidMask, dampFringe);
  if (mask < 0.015) discard;

  float liquidState = clamp(1.0 - u_freezeAmount, 0.0, 1.0);
  float rainRings = (
    puddleRainRing(vWorldPos.xz * 1.85, u_time * 1.05) +
    puddleRainRing(vWorldPos.xz * 2.65 + vec2(4.2, 7.9), u_time * 1.28 + 0.35)
  ) * u_rainIntensity * liquidState;

  float stepWave = 0.0;
  float stepAge = u_time - u_actorRipple.z;
  if (u_actorRipple.w > 0.01 && stepAge >= 0.0 && stepAge < 1.25 && liquidState > 0.15) {
    float dStep = length(vWorldPos.xz - u_actorRipple.xy);
    float waveR = stepAge * 2.15 + 0.08;
    float decay = 1.0 - stepAge / 1.25;
    stepWave = smoothstep(0.11, 0.0, abs(dStep - waveR)) * decay * u_actorRipple.w * liquidState;
  }

  float ripple = clamp(rainRings + stepWave * 1.35, 0.0, 1.8);
  vec3 viewDir = normalize(cameraPosition - vWorldPos);
  vec3 norm = normalize(vec3(ripple * 0.18 * sin(vWorldPos.x * 12.0 + u_time * 5.0), 1.0, ripple * 0.18 * cos(vWorldPos.z * 12.0 - u_time * 4.5)));
  float fresnel = pow(1.0 - clamp(dot(norm, viewDir), 0.0, 1.0), 2.3);

  vec2 ndc = vClipPos.xy / max(vClipPos.w, 0.0001);
  vec2 screenUv = ndc * 0.5 + 0.5;
  vec2 reflUv = clamp(vec2(screenUv.x, 1.0 - screenUv.y) + norm.xz * 0.035, vec2(0.004), vec2(0.996));

  vec3 baseDark = mix(vec3(0.016, 0.028, 0.056), u_skyReflectColor * 0.48, u_daylightFactor * 0.60);
  vec3 mirrorCol = baseDark;
  if (u_hasPlanarRefl > 0.5) {
    vec3 reflSample = texture2D(u_reflTex, reflUv).rgb;
    mirrorCol = mix(baseDark, reflSample * 0.96, clamp(0.70 + 0.22 * fresnel, 0.0, 0.92));
  } else {
    float warmShimmer = 0.5 + 0.5 * sin(vWorldPos.z * 9.0 + u_time * 3.4);
    mirrorCol = mix(baseDark, u_skyReflectColor, clamp(0.32 + fresnel * 0.58, 0.0, 0.88));
    mirrorCol = mix(mirrorCol, u_warmReflectColor, warmShimmer * (1.0 - u_daylightFactor * 0.8) * 0.26);
  }

  vec3 iceCol = mix(vec3(0.32, 0.44, 0.62), vec3(0.56, 0.70, 0.86), clamp(fresnel * 0.5 + shapeNoise * 0.5, 0.0, 1.0));
  vec3 surfCol = mix(vec3(0.018, 0.025, 0.042), mix(mirrorCol, iceCol, u_freezeAmount), liquidMask);
  surfCol += vec3(0.76, 0.88, 1.0) * ripple * 0.24 * liquidMask;

  float baseA = mix(0.82, 0.36, u_freezeAmount);
  float outAlpha = clamp(max(liquidMask * (baseA * effFill + fresnel * 0.10), dampFringe * 0.34 * effFill), 0.0, 0.90);
  gl_FragColor = vec4(surfCol, outAlpha);
}
`;

  const TRANSLUCENT_WATER_VERT = /* glsl */ `
varying vec2 vUv;
varying vec3 vWorldPos;
varying vec4 vClipPos;
void main() {
  vUv = uv;
  vec4 wp = modelMatrix * vec4(position, 1.0);
  vWorldPos = wp.xyz;
  vClipPos = projectionMatrix * viewMatrix * wp;
  gl_Position = vClipPos;
}
`;

  const TRANSLUCENT_WATER_FRAG = /* glsl */ `
precision highp float;
varying vec2 vUv;
varying vec3 vWorldPos;
varying vec4 vClipPos;

uniform sampler2D u_reflTex;
uniform float u_hasPlanarRefl;
uniform float u_time;
uniform float u_speed;
uniform float u_rainRings;
uniform float u_daylightFactor;
uniform vec3 u_shallowTint;
uniform vec3 u_deepTint;
uniform vec3 u_skyReflectColor;
uniform vec3 u_causticColor;

float wHash(vec2 p) {
  p = fract(p * vec2(123.34, 456.21));
  p += dot(p, p + 45.32);
  return fract(p.x * p.y);
}

float causticPattern(vec2 p, float t) {
  vec2 uv1 = p * 2.4 + vec2(t * 0.35, -t * 0.28);
  vec2 uv2 = p * 2.9 + vec2(-t * 0.31, t * 0.24);
  float c1 = abs(sin(uv1.x + sin(uv1.y * 1.4)) * cos(uv1.y + cos(uv1.x * 1.3)));
  float c2 = abs(sin(uv2.x * 1.2 - cos(uv2.y)) * cos(uv2.y * 1.1 + sin(uv2.x)));
  return pow(clamp(1.0 - min(c1, c2), 0.0, 1.0), 4.5);
}

float rainRingLayer(vec2 wUv, float t) {
  vec2 cid = floor(wUv);
  vec2 f = fract(wUv) - 0.5;
  float h = wHash(cid);
  float ph = fract(t * (0.62 + h * 0.35) + h);
  vec2 ctr = (vec2(wHash(cid + 11.7), wHash(cid + 27.3)) - 0.5) * 0.44;
  float d = length(f - ctr);
  return smoothstep(0.036, 0.0, abs(d - ph * 0.44)) * (1.0 - ph) * (1.0 - ph);
}

void main() {
  float t = u_time * max(0.1, u_speed);
  vec2 wUv = vWorldPos.xz * 0.85;

  float w1 = sin(wUv.x * 4.2 + t * 1.5 + sin(wUv.y * 2.3 - t * 1.1) * 0.7);
  float w2 = cos(wUv.y * 3.5 - t * 1.2 + cos(wUv.x * 3.3 + t * 0.8) * 0.6);
  float wave = (w1 + w2) * 0.35;

  vec3 norm = normalize(vec3(cos(wUv.x * 4.2 + t * 1.5) * 0.10, 1.0, sin(wUv.y * 3.5 - t * 1.2) * 0.10));
  vec3 viewDir = normalize(cameraPosition - vWorldPos);
  float fresnel = pow(1.0 - clamp(dot(norm, viewDir), 0.0, 1.0), 2.4);

  float edge = min(min(vUv.x, 1.0 - vUv.x), min(vUv.y, 1.0 - vUv.y));
  float depthFactor = smoothstep(0.02, 0.32, edge);
  float foam = smoothstep(0.048, 0.008, edge + wave * 0.012);

  // Dynamic submerged riverbed caustics visible through crystal-clear shallow/mid water
  float caustics = causticPattern(wUv, t) * mix(0.85, 0.35, depthFactor) * (0.35 + 0.65 * u_daylightFactor);
  float rings = (rainRingLayer(wUv * 1.4, t) + rainRingLayer(wUv * 2.0 + 5.7, t * 1.2 + 0.3)) * u_rainRings;

  vec2 ndc = vClipPos.xy / max(vClipPos.w, 0.0001);
  vec2 screenUv = ndc * 0.5 + 0.5;
  vec2 reflUv = clamp(vec2(screenUv.x, 1.0 - screenUv.y) + norm.xz * 0.025, vec2(0.005), vec2(0.995));
  vec3 reflRgb = (u_hasPlanarRefl > 0.5) ? texture2D(u_reflTex, reflUv).rgb : u_skyReflectColor;

  vec3 bodyCol = mix(u_shallowTint, u_deepTint, depthFactor) * mix(0.62, 1.04, u_daylightFactor);
  bodyCol += u_causticColor * caustics * 0.48;
  vec3 surfCol = mix(bodyCol, reflRgb, clamp(0.24 + fresnel * 0.48, 0.0, 0.72));
  surfCol = mix(surfCol, vec3(0.88, 0.95, 0.99), clamp(foam * 0.46 + rings * 0.38, 0.0, 0.85));

  // Beer-Lambert translucent clear water alpha (0.20 shallow .. 0.64 deep)
  float baseAlpha = mix(0.22, mix(0.52, 0.40, u_daylightFactor), depthFactor);
  float outAlpha = clamp(baseAlpha + fresnel * 0.20 + foam * 0.28 + rings * 0.22, 0.18, 0.68);
  gl_FragColor = vec4(surfCol, outAlpha);
}
`;

  const MAGIC_CIRCLE_VERT = /* glsl */ `
varying vec2 vUv;
void main() {
  vUv = uv;
  gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
}
`;

  const MAGIC_CIRCLE_FRAG = /* glsl */ `
precision highp float;
varying vec2 vUv;

uniform float u_time;
uniform float u_rotSpeed;
uniform float u_reveal;
uniform float u_peakAlpha;
uniform vec3 u_tintColor;
uniform vec3 u_coreColor;

vec2 rot2d(vec2 v, float a) {
  float c = cos(a);
  float s = sin(a);
  return vec2(v.x * c - v.y * s, v.x * s + v.y * c);
}

float gaussRing(float d, float w) {
  float q = d / max(0.004, w);
  return exp(-(q * q));
}

void main() {
  vec2 p = vUv * 2.0 - 1.0;
  float r = length(p);
  if (r > 0.995) discard;

  float ang = atan(p.y, p.x);
  float aOuter = ang + u_time * u_rotSpeed;
  float rings = max(
    max(gaussRing(r - 0.86, 0.016), gaussRing(r - 0.74, 0.011) * 0.8),
    max(gaussRing(r - 0.58, 0.014) * 0.9, gaussRing(r - 0.28, 0.012) * 0.82)
  );
  float spokes = smoothstep(0.12, 0.02, abs(sin(aOuter * 4.0)))
    * smoothstep(0.72, 0.76, r) * smoothstep(0.92, 0.87, r);

  vec2 q1 = rot2d(p, -u_time * u_rotSpeed * 0.85);
  vec2 q2 = rot2d(p, -u_time * u_rotSpeed * 0.85 + 0.78539816);
  float octagram = max(
    gaussRing(max(abs(q1.x), abs(q1.y)) - 0.41, 0.013),
    gaussRing(max(abs(q2.x), abs(q2.y)) - 0.41, 0.013)
  ) * smoothstep(0.61, 0.55, r);

  float pat = clamp(max(max(rings, spokes), octagram), 0.0, 1.0);
  float revealMask = smoothstep(max(0.02, u_reveal * 1.04), max(0.0, u_reveal * 1.04 - 0.14), r);
  float alpha = clamp(pat * revealMask * min(u_peakAlpha, 0.50), 0.0, 0.50);
  if (alpha < 0.005) discard;

  vec3 col = mix(u_tintColor, u_coreColor, pat * 0.65) * (1.15 + 0.15 * sin(u_time * 3.5));
  gl_FragColor = vec4(col, alpha);
}
`;

  const SLASH_ARC_VERT = /* glsl */ `
varying vec2 vUv;
void main() {
  vUv = uv;
  gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
}
`;

  const SLASH_ARC_FRAG = /* glsl */ `
precision highp float;
varying vec2 vUv;

uniform float u_progress;
uniform float u_erosion;
uniform vec3 u_tintColor;
uniform vec3 u_coreColor;

void main() {
  vec2 p = vUv * 2.0 - 1.0;
  float r = length(p);
  if (r > 0.99 || r < 0.34) discard;

  float ang = (atan(p.y, p.x) + 3.14159265) / 6.2831853;
  float head = clamp(u_progress, 0.0, 1.0);
  float tail = clamp(head - 0.48, 0.0, 1.0);
  float arcMask = smoothstep(tail, tail + 0.08, ang) * smoothstep(head + 0.04, head - 0.05, ang);
  float radialBand = smoothstep(0.36, 0.54, r) * smoothstep(0.98, 0.76, r);
  float erodeNoise = fract(sin(dot(vUv * 42.0, vec2(12.9898, 78.233))) * 43758.5453);
  float mask = arcMask * radialBand;
  if (mask < u_erosion * (0.45 + 0.55 * erodeNoise) || mask < 0.02) {
    discard;
  }

  float hotEdge = smoothstep(0.62, 0.88, r) * arcMask;
  vec3 col = mix(u_tintColor, u_coreColor, clamp(hotEdge * 0.85, 0.0, 1.0)) * 1.35;
  gl_FragColor = vec4(col, clamp(mask * 0.92, 0.0, 0.95));
}
`;

  const SHADERS = Object.freeze({
    POST_VERT: POST_VERT,
    POST_TILTSHIFT_AGX_FRAG: POST_TILTSHIFT_AGX_FRAG,
    OCCLUDED_SILHOUETTE_VERT: OCCLUDED_SILHOUETTE_VERT,
    OCCLUDED_SILHOUETTE_FRAG: OCCLUDED_SILHOUETTE_FRAG,
    ROOF_CUTAWAY_IGN_CHUNK: ROOF_CUTAWAY_IGN_CHUNK,
    RAIN_PUDDLE_VERT: RAIN_PUDDLE_VERT,
    RAIN_PUDDLE_FRAG: RAIN_PUDDLE_FRAG,
    TRANSLUCENT_WATER_VERT: TRANSLUCENT_WATER_VERT,
    TRANSLUCENT_WATER_FRAG: TRANSLUCENT_WATER_FRAG,
    MAGIC_CIRCLE_VERT: MAGIC_CIRCLE_VERT,
    MAGIC_CIRCLE_FRAG: MAGIC_CIRCLE_FRAG,
    SLASH_ARC_VERT: SLASH_ARC_VERT,
    SLASH_ARC_FRAG: SLASH_ARC_FRAG,
  });

  // ============================================================================
  // 3. THREE.JS HD-2D SCENE FACTORY FUNCTIONS
  // ============================================================================

  /**
   * Creates the offscreen RenderTarget + Tilt-Shift Bokeh DoF & Troy Sobotka AgX Post-Process Pipeline.
   * Defaults enforce crisp center focal band (`topBlurEnd = 0.14 <= 0.16`, `bottomBlurStart = 0.87 >= 0.86`)
   * and AgX highlight shoulder cap `<= 0.94`.
   */
  function createHD2DPostPipeline(THREE, renderer, opts) {
    const options = opts || {};
    const width = Math.max(1, Number(options.width) || 1280);
    const height = Math.max(1, Number(options.height) || 720);
    const dpr = clamp(Number(options.dpr) || 1.0, 0.5, 2.0);
    const rtW = Math.max(1, Math.round(width * dpr));
    const rtH = Math.max(1, Math.round(height * dpr));

    const rtOpts = {
      depthBuffer: true,
      stencilBuffer: false,
    };
    if (THREE && THREE.LinearFilter !== undefined) {
      rtOpts.minFilter = THREE.LinearFilter;
      rtOpts.magFilter = THREE.LinearFilter;
    }
    if (THREE && THREE.HalfFloatType !== undefined && options.useHalfFloat !== false) {
      rtOpts.type = THREE.HalfFloatType;
    }

    const renderTarget = new THREE.WebGLRenderTarget(rtW, rtH, rtOpts);
    if (typeof THREE.DepthTexture === 'function' && options.useDepthTexture !== false) {
      const depthTex = new THREE.DepthTexture(rtW, rtH);
      if (THREE.UnsignedIntType !== undefined) {
        depthTex.type = THREE.UnsignedIntType;
      }
      renderTarget.depthTexture = depthTex;
    }
    const topBlurEnd = clamp(Number.isFinite(Number(options.topBlurEnd)) ? Number(options.topBlurEnd) : 0.14, 0.02, 0.16);
    const bottomBlurStart = clamp(Number.isFinite(Number(options.bottomBlurStart)) ? Number(options.bottomBlurStart) : 0.87, 0.86, 0.98);
    const shoulderCap = clamp(Number.isFinite(Number(options.shoulderCap)) ? Number(options.shoulderCap) : 0.94, 0.80, 0.94);

    const uniforms = {
      u_sceneTex: { value: renderTarget.texture },
      u_depthTex: { value: renderTarget.depthTexture || null },
      u_hasDepthTex: { value: renderTarget.depthTexture ? 1.0 : 0.0 },
      u_cameraNear: { value: 0.25 },
      u_cameraFar: { value: 165.0 },
      u_focusNear: { value: Number.isFinite(Number(options.focusNear)) ? Number(options.focusNear) : 16.0 },
      u_focusFar: { value: Number.isFinite(Number(options.focusFar)) ? Number(options.focusFar) : 24.5 },
      u_nearTransition: { value: Number.isFinite(Number(options.nearTransition)) ? Number(options.nearTransition) : 5.5 },
      u_farTransition: { value: Number.isFinite(Number(options.farTransition)) ? Number(options.farTransition) : 13.5 },
      u_ssaoStrength: { value: Number.isFinite(Number(options.ssaoStrength)) ? Number(options.ssaoStrength) : 0.44 },
      u_ssaoRadiusPx: { value: Number.isFinite(Number(options.ssaoRadiusPx)) ? Number(options.ssaoRadiusPx) : 9.0 },
      u_bloomStrength: { value: Number.isFinite(Number(options.bloomStrength)) ? Number(options.bloomStrength) : 0.38 },
      u_bloomThreshold: { value: Number.isFinite(Number(options.bloomThreshold)) ? Number(options.bloomThreshold) : 0.78 },
      u_depthFogStrength: { value: Number.isFinite(Number(options.depthFogStrength)) ? Number(options.depthFogStrength) : 0.22 },
      u_depthFogColor: { value: new THREE.Vector3(0.42, 0.54, 0.74) },
      u_resolution: { value: new THREE.Vector2(rtW, rtH) },
      u_time: { value: 0.0 },
      u_exposure: { value: Number.isFinite(Number(options.exposure)) ? Number(options.exposure) : 1.05 },
      u_shoulderCap: { value: shoulderCap },
      u_topBlurEnd: { value: topBlurEnd },
      u_bottomBlurStart: { value: bottomBlurStart },
      u_maxBlurPx: { value: Number.isFinite(Number(options.maxBlurPx)) ? Number(options.maxBlurPx) : 6.2 },
      u_bokehBoost: { value: Number.isFinite(Number(options.bokehBoost)) ? Number(options.bokehBoost) : 0.34 },
      u_vignette: { value: Number.isFinite(Number(options.vignette)) ? Number(options.vignette) : 0.14 },
      u_grainStrength: { value: Number.isFinite(Number(options.grainStrength)) ? Number(options.grainStrength) : 0.010 },
      u_mobileFast: { value: options.mobileFast ? 1.0 : 0.0 },
      u_dialogueFocus: { value: options.dialogueFocus ? 1.0 : 0.0 },
      u_inputIsLinear: { value: options.inputIsLinear === false ? 0.0 : 1.0 },
      u_shadowTint: { value: new THREE.Vector3(0.95, 0.98, 1.05) },
      u_highlightTint: { value: new THREE.Vector3(1.04, 1.00, 0.94) },
    };

    const postMaterial = new THREE.ShaderMaterial({
      uniforms: uniforms,
      vertexShader: POST_VERT,
      fragmentShader: POST_TILTSHIFT_AGX_FRAG,
      depthTest: false,
      depthWrite: false,
    });

    const postScene = new THREE.Scene();
    const postCamera = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1);
    const quadGeom = new THREE.PlaneGeometry(2, 2);
    const quadMesh = new THREE.Mesh(quadGeom, postMaterial);
    quadMesh.frustumCulled = false;
    postScene.add(quadMesh);

    return {
      renderTarget: renderTarget,
      uniforms: uniforms,
      postMaterial: postMaterial,
      quadMesh: quadMesh,
      setSize: function (w, h, nextDpr = 1.0) {
        const effDpr = clamp(Number(nextDpr) || 1.0, 0.5, 2.0);
        const nw = Math.max(1, Math.round(Math.max(1, w) * effDpr));
        const nh = Math.max(1, Math.round(Math.max(1, h) * effDpr));
        renderTarget.setSize(nw, nh);
        uniforms.u_resolution.value.set(nw, nh);
      },
      setDialogueFocus: function (active) {
        uniforms.u_dialogueFocus.value = active ? 1.0 : 0.0;
      },
      setMobileFast: function (enabled) {
        uniforms.u_mobileFast.value = enabled ? 1.0 : 0.0;
      },
      setExposure: function (exp) {
        uniforms.u_exposure.value = clamp(Number(exp) || 1.0, 0.1, 4.0);
      },
      setBands: function (topEnd, bottomStart) {
        uniforms.u_topBlurEnd.value = clamp(Number(topEnd) || 0.14, 0.02, 0.16);
        uniforms.u_bottomBlurStart.value = clamp(Number(bottomStart) || 0.87, 0.86, 0.98);
      },
      setDepthFocus: function (focusNear, focusFar, nearTrans, farTrans) {
        if (Number.isFinite(Number(focusNear))) uniforms.u_focusNear.value = Math.max(1.0, Number(focusNear));
        if (Number.isFinite(Number(focusFar))) uniforms.u_focusFar.value = Math.max(uniforms.u_focusNear.value + 1.0, Number(focusFar));
        if (Number.isFinite(Number(nearTrans))) uniforms.u_nearTransition.value = Math.max(0.5, Number(nearTrans));
        if (Number.isFinite(Number(farTrans))) uniforms.u_farTransition.value = Math.max(1.0, Number(farTrans));
      },
      setAtmosphere: function (cfg) {
        if (!cfg) return;
        if (Number.isFinite(Number(cfg.ssaoStrength))) uniforms.u_ssaoStrength.value = clamp(Number(cfg.ssaoStrength), 0.0, 1.0);
        if (Number.isFinite(Number(cfg.bloomStrength))) uniforms.u_bloomStrength.value = clamp(Number(cfg.bloomStrength), 0.0, 1.2);
        if (Number.isFinite(Number(cfg.bloomThreshold))) uniforms.u_bloomThreshold.value = clamp(Number(cfg.bloomThreshold), 0.2, 2.5);
        if (Number.isFinite(Number(cfg.depthFogStrength))) uniforms.u_depthFogStrength.value = clamp(Number(cfg.depthFogStrength), 0.0, 0.65);
        if (cfg.depthFogColor && uniforms.u_depthFogColor.value && typeof uniforms.u_depthFogColor.value.set === 'function') {
          uniforms.u_depthFogColor.value.set(cfg.depthFogColor.r, cfg.depthFogColor.g, cfg.depthFogColor.b);
        }
      },
      render: function (scene, camera, timeSec = 0.0) {
        uniforms.u_time.value = Number(timeSec) || 0.0;
        if (camera) {
          if (Number.isFinite(Number(camera.near))) uniforms.u_cameraNear.value = Math.max(0.05, Number(camera.near));
          if (Number.isFinite(Number(camera.far))) uniforms.u_cameraFar.value = Math.max(uniforms.u_cameraNear.value + 1.0, Number(camera.far));
          const dof = camera.userData && camera.userData.ludusDof;
          if (dof) {
            if (Number.isFinite(Number(dof.focusNear))) uniforms.u_focusNear.value = Number(dof.focusNear);
            if (Number.isFinite(Number(dof.focusFar))) uniforms.u_focusFar.value = Number(dof.focusFar);
            if (Number.isFinite(Number(dof.nearTransition))) uniforms.u_nearTransition.value = Number(dof.nearTransition);
            if (Number.isFinite(Number(dof.farTransition))) uniforms.u_farTransition.value = Number(dof.farTransition);
          }
        }
        const prevTarget = renderer.getRenderTarget ? renderer.getRenderTarget() : null;
        renderer.setRenderTarget(renderTarget);
        renderer.clear();
        renderer.render(scene, camera);
        renderer.setRenderTarget(prevTarget);
        renderer.render(postScene, postCamera);
      },
      dispose: function () {
        renderTarget.dispose();
        quadGeom.dispose();
        postMaterial.dispose();
      },
    };
  }

  /**
   * Telephoto HD-2D Camera Rig (`HD2D-OVERWORLD-CAM-FRAMING-01`, `HD2D-PARTY-DOF-AB-01`):
   *   - Locks pitch within `[-35, -15]` deg & telephoto FOV within `[18, 34]` deg
   *   - Portrait/narrow viewport actor frustum containment (`clampFocusToKeepActorOnScreen`)
   *   - Party-span depth focus (`updatePartyDepthFocus`), directional trauma, focus rack & deterministic A/B snap
   */
  function createHD2DCameraRig(THREE, camera, opts) {
    const options = opts || {};
    let mode = String(options.mode || 'overworld');
    let pitchDeg = clamp(Number.isFinite(Number(options.pitchDeg)) ? Number(options.pitchDeg) : -22.0, -35.0, -15.0);
    let baseFovDeg = clamp(Number.isFinite(Number(options.fovDeg)) ? Number(options.fovDeg) : 26.0, 18.0, 34.0);
    let viewportFovDeg = baseFovDeg;
    let baseDistance = Math.max(5.0, Number(options.distance) || 20.5);
    let desiredDistance = baseDistance;
    let currentDistance = baseDistance;
    let orbitYawRad = 0.0;
    let desiredYawRad = 0.0;
    let aspect = Number(options.aspect) || (16.0 / 9.0);
    let reducedMotion = Boolean(options.reducedMotion);

    let bounds = options.bounds || null; // { minX, maxX, minZ, maxZ }
    let hasTrackedActor = false;
    const trackedActorPos = { x: 0, y: 0, z: 0 };
    const targetFocus = { x: 0, y: 1.0, z: 0 };
    const currentFocus = { x: 0, y: 1.0, z: 0 };

    let trauma = 0.0;
    let traumaTime = 0.0;
    const kickOffset = { x: 0, z: 0 };
    let zoomPunchDeg = 0.0;
    let partyDepthState = { minDepth: 12.0, maxDepth: 26.0, nearPad: 3.8, farPad: 6.2 };

    function updateViewportFraming() {
      if (aspect < 1.0) {
        viewportFovDeg = clamp(baseFovDeg + 6.5, 24.0, 34.0);
        desiredDistance = mode === 'battle'
          ? baseDistance * 1.52
          : baseDistance * clamp(1.18 + (1.0 - aspect) * 0.40, 1.18, 1.44);
      } else if (aspect < 1.45) {
        viewportFovDeg = clamp(baseFovDeg, 18.0, 34.0);
        desiredDistance = baseDistance * 1.10;
      } else {
        viewportFovDeg = clamp(baseFovDeg, 18.0, 34.0);
        desiredDistance = baseDistance;
      }
      if (camera) {
        camera.fov = viewportFovDeg;
        camera.aspect = aspect;
        if (typeof camera.updateProjectionMatrix === 'function') {
          camera.updateProjectionMatrix();
        }
      }
    }

    function clampFocusToKeepActorOnScreen(desiredFocusPt, actorWorldPt, viewportAspect) {
      const effAspect = Math.max(0.35, Number(viewportAspect) || aspect);
      const focusIn = normalizePoint3D(desiredFocusPt);
      const actorIn = normalizePoint3D(actorWorldPt);
      if (mode === 'battle') return focusIn;

      const d = Math.max(4.0, desiredDistance);
      const vFovRad = viewportFovDeg * (Math.PI / 180.0);
      const halfH = d * Math.tan(vFovRad * 0.5);
      const halfW = halfH * effAspect;
      const sinPitch = Math.max(0.26, Math.sin(Math.abs(pitchDeg) * (Math.PI / 180.0)));
      const groundHalfZ = halfH / sinPitch;

      const maxLat = Math.max(0.65, halfW * 0.46);
      const maxDep = Math.max(0.65, groundHalfZ * 0.36);

      const dx = focusIn.x - actorIn.x;
      const dz = focusIn.z - actorIn.z;
      const cy = Math.cos(desiredYawRad);
      const sy = Math.sin(desiredYawRad);
      const lat = clamp(dx * cy - dz * sy, -maxLat, maxLat);
      const dep = clamp(dx * sy + dz * cy, -maxDep, maxDep);

      return {
        x: actorIn.x + lat * cy + dep * sy,
        y: focusIn.y,
        z: actorIn.z - lat * sy + dep * cy,
      };
    }

    function applyCameraTransform() {
      if (!camera) return;
      const pitchRad = pitchDeg * (Math.PI / 180.0);
      const offX = Math.sin(orbitYawRad) * Math.cos(pitchRad) * currentDistance;
      const offY = -Math.sin(pitchRad) * currentDistance;
      const offZ = Math.cos(orbitYawRad) * Math.cos(pitchRad) * currentDistance;

      const sq = reducedMotion ? 0.0 : (trauma * trauma);
      const microH = (Math.sin(traumaTime * 1.37) * 0.65 + Math.cos(traumaTime * 2.91) * 0.35) * sq * 0.14;
      const microV = (Math.cos(traumaTime * 1.61) * 0.65 + Math.sin(traumaTime * 3.17) * 0.35) * sq * 0.10;
      const shakeX = reducedMotion ? 0.0 : (kickOffset.x + microH);
      const shakeY = reducedMotion ? 0.0 : (kickOffset.z * 0.55 + microV);

      camera.position.set(
        currentFocus.x + offX + shakeX,
        currentFocus.y + offY + shakeY,
        currentFocus.z + offZ
      );
      camera.fov = clamp(viewportFovDeg - (reducedMotion ? 0.0 : zoomPunchDeg), 18.0, 34.0);
      if (typeof camera.updateProjectionMatrix === 'function') {
        camera.updateProjectionMatrix();
      }
      if (typeof camera.lookAt === 'function') {
        camera.lookAt(currentFocus.x + shakeX, currentFocus.y + shakeY, currentFocus.z);
      }
      if (!reducedMotion && sq > 1e-4 && camera.rotation) {
        camera.rotation.z += Math.sin(traumaTime * 1.73) * sq * (2.2 * Math.PI / 180.0);
      }
    }

    updateViewportFraming();
    applyCameraTransform();

    return {
      camera: camera,
      clampFocusToKeepActorOnScreen: clampFocusToKeepActorOnScreen,
      configureMode: function (nextMode, nextPitchDeg, nextFovDeg, nextDist, nextBounds = null) {
        mode = String(nextMode || 'overworld');
        pitchDeg = clamp(Number(nextPitchDeg), -35.0, -15.0);
        baseFovDeg = clamp(Number(nextFovDeg), 18.0, 34.0);
        baseDistance = Math.max(5.0, Number(nextDist) || 20.5);
        bounds = nextBounds;
        desiredYawRad = 0.0;
        orbitYawRad = 0.0;
        updateViewportFraming();
        applyCameraTransform();
      },
      setViewportSize: function (w, h) {
        if (w > 1 && h > 1) {
          aspect = w / h;
          updateViewportFraming();
          if (hasTrackedActor) {
            const safe = clampFocusToKeepActorOnScreen(targetFocus, trackedActorPos, aspect);
            targetFocus.x = safe.x;
            targetFocus.z = safe.z;
          }
          applyCameraTransform();
        }
      },
      setViewportAspect: function (w, h) {
        if (w > 1 && h > 1) {
          aspect = w / h;
          updateViewportFraming();
          if (hasTrackedActor) {
            const safe = clampFocusToKeepActorOnScreen(targetFocus, trackedActorPos, aspect);
            targetFocus.x = safe.x;
            targetFocus.z = safe.z;
          }
          applyCameraTransform();
        }
      },
      setFollowActor: function (actorWorldPt, desiredFocusPt = null, immediate = false) {
        const actor = normalizePoint3D(actorWorldPt);
        trackedActorPos.x = actor.x;
        trackedActorPos.y = actor.y;
        trackedActorPos.z = actor.z;
        hasTrackedActor = true;

        const rawFocus = desiredFocusPt ? normalizePoint3D(desiredFocusPt) : actor;
        let fx = rawFocus.x;
        let fz = rawFocus.z;
        if (bounds) {
          if (Number.isFinite(bounds.minX) && Number.isFinite(bounds.maxX)) fx = clamp(fx, bounds.minX, bounds.maxX);
          if (Number.isFinite(bounds.minZ) && Number.isFinite(bounds.maxZ)) fz = clamp(fz, bounds.minZ, bounds.maxZ);
        }
        const safe = clampFocusToKeepActorOnScreen({ x: fx, y: rawFocus.y + 1.0, z: fz }, actor, aspect);
        targetFocus.x = safe.x;
        targetFocus.y = safe.y;
        targetFocus.z = safe.z;

        if (immediate) {
          currentFocus.x = targetFocus.x;
          currentFocus.y = targetFocus.y;
          currentFocus.z = targetFocus.z;
          currentDistance = desiredDistance;
          applyCameraTransform();
        }
      },
      updatePartyDepthFocus: function (partyPositions, hasOccludedMember = false) {
        if (!Array.isArray(partyPositions) || partyPositions.length === 0 || !camera) {
          return partyDepthState;
        }
        const camX = camera.position.x;
        const camY = camera.position.y;
        const camZ = camera.position.z;
        const fwdX = currentFocus.x - camX;
        const fwdY = currentFocus.y - camY;
        const fwdZ = currentFocus.z - camZ;
        const fwdLen = Math.hypot(fwdX, fwdY, fwdZ) || 1.0;
        const nx = fwdX / fwdLen;
        const ny = fwdY / fwdLen;
        const nz = fwdZ / fwdLen;

        let minDepth = 1e9;
        let maxDepth = 0.0;
        for (let i = 0; i < partyPositions.length; i += 1) {
          const p = normalizePoint3D(partyPositions[i]);
          const depth = Math.max(1.0, (p.x - camX) * nx + (p.y - camY) * ny + (p.z - camZ) * nz);
          if (depth < minDepth) minDepth = depth;
          if (depth > maxDepth) maxDepth = depth;
        }
        const nearPad = hasOccludedMember ? 4.4 : 2.8;
        const farPad = 4.6;
        const span = Math.max(0.0, maxDepth - minDepth);
        const focusNear = Math.max(2.4, minDepth - nearPad);
        const focusFar = Math.max(focusNear + 3.0, maxDepth + farPad);
        partyDepthState = {
          minDepth: minDepth,
          maxDepth: maxDepth,
          nearDistance: focusNear,
          farDistance: focusFar,
          focusNear: focusNear,
          focusFar: focusFar,
          nearTransition: hasOccludedMember ? 7.2 : 5.2,
          farTransition: 13.5,
          recommendedTopBlurEnd: clamp(0.14 - Math.min(0.03, span * 0.004), 0.08, 0.16),
          recommendedBottomBlurStart: clamp(0.87 + (hasOccludedMember ? 0.02 : 0.0), 0.86, 0.94),
        };
        if (camera) {
          camera.userData = camera.userData || {};
          camera.userData.ludusDof = {
            focusNear: partyDepthState.focusNear,
            focusFar: partyDepthState.focusFar,
            nearTransition: partyDepthState.nearTransition,
            farTransition: partyDepthState.farTransition,
          };
        }
        return partyDepthState;
      },
      addDirectionalTrauma: function (amount, hitDirXZ, zoomPunch = 1.2) {
        if (reducedMotion) return;
        const amt = clamp(Number(amount) || 0, 0.0, 1.0);
        trauma = clamp(trauma + amt, 0.0, 1.0);
        const hx = Number(hitDirXZ && hitDirXZ.x) || 1.0;
        const hz = Number(hitDirXZ && hitDirXZ.z) || 0.0;
        const hLen = Math.hypot(hx, hz) || 1.0;
        kickOffset.x += (hx / hLen) * amt * 0.28;
        kickOffset.z += (hz / hLen) * amt * 0.28;
        const kLen = Math.hypot(kickOffset.x, kickOffset.z);
        if (kLen > 0.45) {
          kickOffset.x = (kickOffset.x / kLen) * 0.45;
          kickOffset.z = (kickOffset.z / kLen) * 0.45;
        }
        zoomPunchDeg = clamp(zoomPunchDeg + clamp(Number(zoomPunch) || 0, 0.0, 3.5), 0.0, 3.5);
      },
      setReducedMotion: function (enabled) {
        reducedMotion = Boolean(enabled);
        if (reducedMotion) {
          trauma = 0.0;
          kickOffset.x = 0.0;
          kickOffset.z = 0.0;
          zoomPunchDeg = 0.0;
        }
      },
      focusRack: function (worldPos, yawDeg = 0.0, distOverride = -1.0) {
        const pt = normalizePoint3D(worldPos);
        hasTrackedActor = false;
        targetFocus.x = pt.x;
        targetFocus.y = pt.y + 1.0;
        targetFocus.z = pt.z;
        desiredYawRad = (Number(yawDeg) || 0.0) * (Math.PI / 180.0);
        const baseD = distOverride > 0 ? Number(distOverride) : baseDistance;
        desiredDistance = (mode === 'battle' && aspect < 1.0) ? baseD * 1.48 : baseD;
      },
      snapForABCapture: function (focusWorldPos, yawDeg = 0.0, distOverride = -1.0) {
        const pt = normalizePoint3D(focusWorldPos);
        trauma = 0.0;
        kickOffset.x = 0.0;
        kickOffset.z = 0.0;
        zoomPunchDeg = 0.0;
        hasTrackedActor = false;
        targetFocus.x = pt.x;
        targetFocus.y = pt.y + 1.0;
        targetFocus.z = pt.z;
        currentFocus.x = targetFocus.x;
        currentFocus.y = targetFocus.y;
        currentFocus.z = targetFocus.z;
        desiredYawRad = (Number(yawDeg) || 0.0) * (Math.PI / 180.0);
        orbitYawRad = desiredYawRad;
        if (distOverride > 0) {
          desiredDistance = Number(distOverride);
        }
        currentDistance = desiredDistance;
        applyCameraTransform();
      },
      update: function (dt) {
        const safeDt = Math.max(0, Math.min(Number(dt) || 0, 0.1));
        const posAlpha = Math.min(1.0, safeDt * 7.2);
        currentFocus.x = lerp(currentFocus.x, targetFocus.x, posAlpha);
        currentFocus.y = lerp(currentFocus.y, targetFocus.y, posAlpha);
        currentFocus.z = lerp(currentFocus.z, targetFocus.z, posAlpha);
        orbitYawRad = lerp(orbitYawRad, desiredYawRad, Math.min(1.0, safeDt * 4.5));
        currentDistance = lerp(currentDistance, desiredDistance, Math.min(1.0, safeDt * 5.0));

        if (!reducedMotion) {
          trauma = Math.max(0.0, trauma - safeDt * 1.8);
          traumaTime += safeDt * 26.0;
          const kickDecay = Math.min(1.0, safeDt * 14.0);
          kickOffset.x = lerp(kickOffset.x, 0.0, kickDecay);
          kickOffset.z = lerp(kickOffset.z, 0.0, kickDecay);
          zoomPunchDeg = lerp(zoomPunchDeg, 0.0, Math.min(1.0, safeDt * 10.5));
        }
        applyCameraTransform();
      },
      getState: function () {
        return {
          mode: mode,
          pitchDeg: pitchDeg,
          fovDeg: camera ? camera.fov : viewportFovDeg,
          distance: currentDistance,
          focus: { x: currentFocus.x, y: currentFocus.y, z: currentFocus.z },
          partyDepth: partyDepthState,
        };
      },
    };
  }

  /**
   * Builds an HD-2D 2D pixel sprite character in 3D space (`HD2D-MAT-01a`, `HD2D-ACTOR-HEIGHT-01`, `HD2D-OCCLUSION-RIM-01`):
   *   - Enforces `THREE.NearestFilter` (zero blurry bilinear pixel sprites) & `alphaTest: 0.35`
   *   - `obliqueHeightCompensation: 1.12` so characters stand with proper presence under -22 deg pitch
   *   - `THREE.GreaterDepth` hollow warm-golden 2px silhouette child mesh (`u_fillAlpha = 0.0`, `discard`)
   *   - Grounded soft contact shadow disc (`y = 0.014`)
   *   - Rain/snow physical weather shading (`wetness`, `snowFrost`, `isSheltered`) & combat dash `spawnAfterimage`
   */
  function createSpriteActor(THREE, texture, atlasCols = 1, atlasRows = 1, opts) {
    const options = opts || {};
    const cols = Math.max(1, Math.floor(Number(atlasCols) || 1));
    const rows = Math.max(1, Math.floor(Number(atlasRows) || 1));
    const obliqueHeightCompensation = Number.isFinite(Number(options.obliqueHeightCompensation))
      ? Number(options.obliqueHeightCompensation)
      : 1.12;
    const widthWorld = Number(options.width) || 1.18;
    const heightWorld = (Number(options.height) || 1.56) * obliqueHeightCompensation;
    const shadowRadius = Number(options.shadowRadius) || 0.46;

    if (texture) {
      if (THREE.NearestFilter !== undefined) {
        texture.magFilter = THREE.NearestFilter;
        texture.minFilter = THREE.NearestFilter;
      }
      texture.generateMipmaps = false;
      texture.needsUpdate = true;
    }

    const texImg = texture && texture.image;
    const texW = Math.max(1, Number((texImg && texImg.width) || options.texWidth || cols * 64));
    const texH = Math.max(1, Number((texImg && texImg.height) || options.texHeight || rows * 64));

    const group = new THREE.Group();
    group.name = String(options.name || 'HD2DSpriteActor');

    // Bottom-anchored quad so feet rest flush at y = 0.0
    const spriteGeom = new THREE.PlaneGeometry(widthWorld, heightWorld);
    if (typeof spriteGeom.translate === 'function') {
      spriteGeom.translate(0, heightWorld * 0.5, 0);
    }

    const mainMat = new THREE.MeshStandardMaterial({
      map: texture || null,
      alphaTest: 0.35,
      transparent: false,
      roughness: 0.92,
      metalness: 0.0,
      side: THREE.DoubleSide,
    });

    const spriteMesh = new THREE.Mesh(spriteGeom, mainMat);
    spriteMesh.name = 'ActorSpriteMesh';
    spriteMesh.castShadow = true;
    spriteMesh.receiveShadow = true;
    spriteMesh.renderOrder = 16;
    group.add(spriteMesh);

    // Pass-1 / GreaterDepth hollow golden silhouette contour mesh
    // Rendered in opaque pass at renderOrder=12 (AFTER world buildings/bridges/trees at 0,
    // BEFORE all actor spriteMeshes at 16) so teammates NEVER trigger golden outlines on each other!
    const occUniforms = {
      u_map: { value: texture || null },
      u_texSize: { value: new THREE.Vector2(texW, texH) },
      u_uvBounds: { value: new THREE.Vector4(0.0, (rows - 1) / rows, 1.0 / cols, 1.0) },
      u_rimColor: { value: new THREE.Vector4(1.0, 0.86, 0.44, 0.96) },
      u_fillColor: { value: new THREE.Vector3(0.18, 0.34, 0.56) },
      u_fillAlpha: { value: 0.0 },
      u_outlinePx: { value: Number.isFinite(Number(options.outlinePx)) ? Number(options.outlinePx) : 1.25 },
      u_strength: { value: Number.isFinite(Number(options.occlusionStrength)) ? Number(options.occlusionStrength) : 1.0 },
      u_time: { value: 0.0 },
    };

    const occMat = new THREE.ShaderMaterial({
      uniforms: occUniforms,
      vertexShader: OCCLUDED_SILHOUETTE_VERT,
      fragmentShader: OCCLUDED_SILHOUETTE_FRAG,
      transparent: false,
      depthTest: true,
      depthWrite: false,
      depthFunc: THREE.GreaterDepth,
      side: THREE.DoubleSide,
    });

    const silhouetteMesh = new THREE.Mesh(spriteGeom, occMat);
    silhouetteMesh.name = 'OccludedSilhouetteMesh';
    // Offset +0.028m in front of spriteMesh so GreaterDepth strictly rejects ground/self depth
    // while passing cleanly behind true foreground bridges, roofs, and trees!
    silhouetteMesh.position.z = 0.028;
    silhouetteMesh.castShadow = false;
    silhouetteMesh.receiveShadow = false;
    silhouetteMesh.renderOrder = 12;
    group.add(silhouetteMesh);

    // Grounded soft contact shadow disc
    const shadowGeom = new THREE.CircleGeometry(shadowRadius, 18);
    if (typeof shadowGeom.rotateX === 'function') {
      shadowGeom.rotateX(-Math.PI * 0.5);
    }
    const shadowMat = new THREE.MeshBasicMaterial({
      color: 0x050912,
      transparent: true,
      opacity: 0.48,
      depthWrite: false,
    });
    const shadowMesh = new THREE.Mesh(shadowGeom, shadowMat);
    shadowMesh.name = 'ContactShadow';
    shadowMesh.position.y = 0.014;
    shadowMesh.renderOrder = 1;
    group.add(shadowMesh);

    let currentCol = 0;
    let currentRow = 0;
    let flipX = false;
    let wetness = 0.0;
    let snowFrost = 0.0;
    let isSheltered = false;
    let flashTimer = 0.0;
    const baseColor = new THREE.Color(0xffffff);
    const activeAfterimages = [];
    const animations = Object.assign({}, options.animations || {});
    let activeAnimName = '';
    let activeAnimIndex = 0;
    let activeAnimTimer = 0.0;
    let activeAnimLoop = true;

    function applyAtlasFrame(col, row, nextFlipX) {
      currentCol = clamp(Math.floor(col), 0, cols - 1);
      currentRow = clamp(Math.floor(row), 0, rows - 1);
      flipX = Boolean(nextFlipX);

      const u0 = currentCol / cols;
      const u1 = (currentCol + 1) / cols;
      // Row 0 = top row of sprite sheet
      const v1 = 1.0 - (currentRow / rows);
      const v0 = 1.0 - ((currentRow + 1) / rows);
      occUniforms.u_uvBounds.value.set(u0, v0, u1, v1);

      const uvAttr = spriteGeom.attributes && spriteGeom.attributes.uv;
      if (uvAttr && uvAttr.array && uvAttr.array.length >= 8) {
        const leftU = flipX ? u1 : u0;
        const rightU = flipX ? u0 : u1;
        // PlaneGeometry vertex UV layout: (0,1), (1,1), (0,0), (1,0)
        uvAttr.array[0] = leftU;  uvAttr.array[1] = v1;
        uvAttr.array[2] = rightU; uvAttr.array[3] = v1;
        uvAttr.array[4] = leftU;  uvAttr.array[5] = v0;
        uvAttr.array[6] = rightU; uvAttr.array[7] = v0;
        uvAttr.needsUpdate = true;
      }
    }

    applyAtlasFrame(0, 0, false);

    return {
      group: group,
      spriteMesh: spriteMesh,
      silhouetteMesh: silhouetteMesh,
      shadowMesh: shadowMesh,
      obliqueHeightCompensation: obliqueHeightCompensation,
      setFrame: applyAtlasFrame,
      registerAnimations: function (animMap) {
        Object.assign(animations, animMap || {});
      },
      play: function (animName, loop = true) {
        if (!animations[animName]) return;
        if (activeAnimName === animName) return;
        activeAnimName = animName;
        activeAnimIndex = 0;
        activeAnimTimer = 0.0;
        activeAnimLoop = Boolean(loop);
        const first = animations[animName].frames[0];
        if (first) applyAtlasFrame(first.col || 0, first.row || 0, Boolean(first.flipX));
      },
      setOcclusionStrength: function (val) {
        occUniforms.u_strength.value = clamp(Number(val) || 0, 0.0, 1.0);
      },
      setWeatherState: function (state) {
        if (!state) return;
        isSheltered = Boolean(state.isSheltered);
        if (Number.isFinite(Number(state.wetness))) wetness = clamp(Number(state.wetness), 0.0, 1.0);
        if (Number.isFinite(Number(state.snowFrost))) snowFrost = clamp(Number(state.snowFrost), 0.0, 1.0);
      },
      applyHitFlash: function (hexColor = 0xfff0d8, duration = 0.14) {
        flashTimer = Math.max(0.03, Number(duration) || 0.14);
        mainMat.color.setHex(hexColor);
      },
      spawnAfterimage: function (parentOrScene, tintHex = 0x6be0ff, lifetime = 0.24) {
        const host = parentOrScene || group.parent;
        if (!host) return null;
        const ghostGeom = spriteGeom.clone();
        const ghostMat = new THREE.MeshBasicMaterial({
          map: texture || null,
          color: tintHex,
          transparent: true,
          opacity: 0.48,
          depthWrite: false,
          side: THREE.DoubleSide,
        });
        const ghost = new THREE.Mesh(ghostGeom, ghostMat);
        ghost.position.copy(group.position);
        if (ghost.quaternion && typeof ghost.quaternion.copy === 'function' && spriteMesh.quaternion) {
          ghost.quaternion.copy(spriteMesh.quaternion);
        } else if (ghost.rotation && spriteMesh.rotation) {
          ghost.rotation.y = spriteMesh.rotation.y;
        }
        ghost.scale.copy(group.scale);
        ghost.renderOrder = 2;
        host.add(ghost);
        const record = { mesh: ghost, geom: ghostGeom, mat: ghostMat, age: 0.0, life: Math.max(0.06, Number(lifetime) || 0.24) };
        activeAfterimages.push(record);
        return ghost;
      },
      update: function (dt, camera = null, weatherEnv = null) {
        const safeDt = Math.max(0, Math.min(Number(dt) || 0, 0.1));
        occUniforms.u_time.value += safeDt;
        if (texture && texture.image && texture.image.width > 0 && texture.image.height > 0) {
          if (occUniforms.u_texSize.value.x !== texture.image.width || occUniforms.u_texSize.value.y !== texture.image.height) {
            occUniforms.u_texSize.value.set(texture.image.width, texture.image.height);
          }
        }

        // Y-axis locked upright billboard toward active camera
        if (camera && camera.position) {
          const dx = camera.position.x - group.position.x;
          const dz = camera.position.z - group.position.z;
          if (dx * dx + dz * dz > 1e-6) {
            const yaw = Math.atan2(dx, dz);
            spriteMesh.rotation.y = yaw;
            silhouetteMesh.rotation.y = yaw;
          }
        }

        // Physical rain soaking & sheltered drying + winter snow frost shading
        if (weatherEnv) {
          isSheltered = Boolean(weatherEnv.isSheltered);
          const weatherId = String(weatherEnv.weather || 'clear');
          const raining = weatherId === 'rain' || weatherId === 'storm';
          if (raining && !isSheltered) {
            wetness = moveToward(wetness, weatherId === 'storm' ? 1.0 : 0.90, safeDt * 0.42);
          } else {
            wetness = moveToward(wetness, 0.0, safeDt * (isSheltered ? 0.38 : 0.25));
          }
          if (weatherId === 'snow' && !isSheltered) {
            snowFrost = moveToward(snowFrost, 0.85, safeDt * 0.35);
          } else {
            snowFrost = moveToward(snowFrost, 0.0, safeDt * 0.45);
          }
        }

        if (flashTimer > 0) {
          flashTimer -= safeDt;
        } else {
          // Wet cloth darkens optically (0.68x) & gains specular sheen; snow adds cool frost lift
          const wetShade = lerp(1.0, 0.68, wetness);
          const r = clamp(wetShade + snowFrost * 0.16, 0.2, 1.15);
          const g = clamp(wetShade + snowFrost * 0.19, 0.2, 1.18);
          const b = clamp(wetShade * (1.0 + wetness * 0.06) + snowFrost * 0.24, 0.2, 1.22);
          baseColor.setRGB(r, g, b);
          mainMat.color.copy(baseColor);
          mainMat.roughness = lerp(0.92, 0.58, wetness);
        }

        // Step active sprite animation
        const anim = animations[activeAnimName];
        if (anim && Array.isArray(anim.frames) && anim.frames.length > 0) {
          const fps = Math.max(1, Number(anim.fps) || 8);
          activeAnimTimer += safeDt * fps;
          if (activeAnimTimer >= 1.0) {
            const adv = Math.floor(activeAnimTimer);
            activeAnimTimer -= adv;
            if (activeAnimLoop) {
              activeAnimIndex = (activeAnimIndex + adv) % anim.frames.length;
            } else {
              activeAnimIndex = Math.min(anim.frames.length - 1, activeAnimIndex + adv);
            }
            const f = anim.frames[activeAnimIndex];
            if (f) applyAtlasFrame(f.col || 0, f.row || 0, Boolean(f.flipX));
          }
        }

        // Decay & clean up combat dash afterimages
        for (let i = activeAfterimages.length - 1; i >= 0; i -= 1) {
          const g = activeAfterimages[i];
          g.age += safeDt;
          const t = g.age / g.life;
          if (t >= 1.0) {
            if (g.mesh.parent) g.mesh.parent.remove(g.mesh);
            g.geom.dispose();
            g.mat.dispose();
            activeAfterimages.splice(i, 1);
          } else {
            g.mat.opacity = 0.48 * (1.0 - t) * (1.0 - t);
          }
        }
      },
      getWeatherState: function () {
        return { wetness: wetness, snowFrost: snowFrost, isSheltered: isSheltered };
      },
    };
  }

  /**
   * Hooks stationary opaque-pass IGN radial + front-eave roof/wall dissolve into a Three.js material
   * (`HD2D-ROOF-CUTAWAY-01` & `HD2D-ROOM-FRONT-CUTAWAY-01`). Never mutates mesh `.scale`!
   */
  function applyRoofCutawayMaterial(THREE, material, sharedUniforms) {
    const uniforms = Object.assign(
      {
        u_cutawayAmount: { value: 0.0 },
        u_focusWorldPos: { value: new THREE.Vector3(0, 0, 0) },
        u_eaveWorldZ: { value: 0.0 },
        u_cutawayRadius: { value: 6.0 },
        u_edgeRimColor: { value: new THREE.Vector3(1.0, 0.82, 0.46) },
        u_weatherWet: { value: 0.0 },
        u_weatherSnow: { value: 0.0 },
      },
      sharedUniforms || {}
    );

    if (!material) return uniforms;
    if (typeof material.roughness === 'number') {
      material.roughness = Math.max(0.88, material.roughness);
    }
    material.userData = material.userData || {};
    material.userData.ludusRoofCutawayUniforms = uniforms;

    material.onBeforeCompile = function (shader) {
      Object.assign(shader.uniforms, uniforms);
      shader.vertexShader = 'varying vec3 vLudusWorldPos;\n' + shader.vertexShader.replace(
        '#include <worldpos_vertex>',
        '#include <worldpos_vertex>\n  vLudusWorldPos = (modelMatrix * vec4(transformed, 1.0)).xyz;'
      );
      shader.fragmentShader = [
        'varying vec3 vLudusWorldPos;',
        'uniform float u_cutawayAmount;',
        'uniform vec3 u_focusWorldPos;',
        'uniform float u_eaveWorldZ;',
        'uniform float u_cutawayRadius;',
        'uniform vec3 u_edgeRimColor;',
        'uniform float u_weatherWet;',
        'uniform float u_weatherSnow;',
        shader.fragmentShader,
      ].join('\n').replace(
        'void main() {',
        'void main() {\n  float ludusCutawayEdge = 0.0;\n' + ROOF_CUTAWAY_IGN_CHUNK
      ).replace(
        '#include <dithering_fragment>',
        '#include <dithering_fragment>\n  gl_FragColor.rgb = mix(gl_FragColor.rgb, gl_FragColor.rgb * 0.68, u_weatherWet * 0.85);\n  gl_FragColor.rgb += u_edgeRimColor * ludusCutawayEdge * 0.85;'
      );
    };
    material.needsUpdate = true;
    return uniforms;
  }

  function pointInAABB(pt, box, margin = 0.0) {
    return (
      pt.x >= box.minX - margin && pt.x <= box.maxX + margin &&
      pt.y >= box.minY - margin && pt.y <= box.maxY + margin &&
      pt.z >= box.minZ - margin && pt.z <= box.maxZ + margin
    );
  }

  /**
   * Stationary architectural dollhouse cutaway controller (`registerBuilding` / `update` / `isPositionSheltered`).
   * Dissolves BOTH roofs AND camera-facing front walls above the floor plinth via IGN stipple while keeping
   * rear/side walls intact and NEVER scaling `.scale` on roof nodes.
   */
  function createRoofCutawayController(THREE) {
    const zones = [];
    const roofNameRe = /roof|eave|gable|shingle|rafter|canopy/i;
    const frontNameRe = /front|facade|lintel|shutter|sign|plaque/i;

    return {
      registerBuilding: function (cfg) {
        const rawBox = cfg && (cfg.triggerAABB || cfg.bounds);
        if (!rawBox) return null;
        const box = (rawBox.min && rawBox.max)
          ? {
            minX: Number(rawBox.min.x),
            maxX: Number(rawBox.max.x),
            minY: Number.isFinite(Number(rawBox.min.y)) ? Number(rawBox.min.y) : -1.0,
            maxY: Number.isFinite(Number(rawBox.max.y)) ? Number(rawBox.max.y) : 6.0,
            minZ: Number(rawBox.min.z),
            maxZ: Number(rawBox.max.z),
          }
          : {
            minX: Number.isFinite(Number(rawBox.minX)) ? Number(rawBox.minX) : Number(rawBox.x),
            maxX: Number.isFinite(Number(rawBox.maxX)) ? Number(rawBox.maxX) : Number(rawBox.X),
            minY: Number.isFinite(Number(rawBox.minY)) ? Number(rawBox.minY) : (Number.isFinite(Number(rawBox.y_min)) ? Number(rawBox.y_min) : -1.0),
            maxY: Number.isFinite(Number(rawBox.maxY)) ? Number(rawBox.maxY) : (Number.isFinite(Number(rawBox.y_max)) ? Number(rawBox.y_max) : 6.0),
            minZ: Number.isFinite(Number(rawBox.minZ)) ? Number(rawBox.minZ) : Number(rawBox.z),
            maxZ: Number.isFinite(Number(rawBox.maxZ)) ? Number(rawBox.maxZ) : Number(rawBox.Z),
          };
        const frontLocalZMin = Number.isFinite(Number(cfg.frontLocalZMin)) ? Number(cfg.frontLocalZMin) : 1.15;
        const plinthLocalYMax = Number.isFinite(Number(cfg.plinthLocalYMax))
          ? Number(cfg.plinthLocalYMax)
          : (Number.isFinite(Number(cfg.plinthY)) ? Number(cfg.plinthY) : 0.68);
        const cutawayRadius = Number.isFinite(Number(cfg.cutawayRadius)) ? Number(cfg.cutawayRadius) : 6.2;
        const eaveWorldZ = Number.isFinite(Number(cfg.eaveWorldZ)) ? Number(cfg.eaveWorldZ) : box.maxZ;
        const exitMargin = Number.isFinite(Number(cfg.exitMargin)) ? Number(cfg.exitMargin) : 0.55;

        const zoneUniforms = {
          u_cutawayAmount: { value: 0.0 },
          u_focusWorldPos: { value: new THREE.Vector3((box.minX + box.maxX) * 0.5, box.minY, (box.minZ + box.maxZ) * 0.5) },
          u_eaveWorldZ: { value: eaveWorldZ },
          u_cutawayRadius: { value: cutawayRadius },
          u_edgeRimColor: { value: new THREE.Vector3(1.0, 0.82, 0.46) },
          u_weatherWet: { value: 0.0 },
          u_weatherSnow: { value: 0.0 },
        };

        const targetMeshes = [];
        const explicit = []
          .concat(Array.isArray(cfg.roofMeshes) ? cfg.roofMeshes : [])
          .concat(Array.isArray(cfg.frontWallMeshes) ? cfg.frontWallMeshes : []);

        if (explicit.length > 0) {
          for (let i = 0; i < explicit.length; i += 1) {
            if (explicit[i]) targetMeshes.push(explicit[i]);
          }
        } else if (cfg.root && typeof cfg.root.traverse === 'function') {
          cfg.root.traverse(function (node) {
            if (!node || !node.isMesh) return;
            const nm = String(node.name || '');
            const ly = node.position ? Number(node.position.y) || 0 : 0;
            const lz = node.position ? Number(node.position.z) || 0 : 0;
            const isRoof = roofNameRe.test(nm) || ly > 2.85;
            const isFrontWall = (ly > plinthLocalYMax) && (frontNameRe.test(nm) || lz >= frontLocalZMin);
            if (isRoof || isFrontWall) {
              targetMeshes.push(node);
            }
          });
        }

        for (let i = 0; i < targetMeshes.length; i += 1) {
          const mesh = targetMeshes[i];
          if (mesh.material) {
            const clonedMat = typeof mesh.material.clone === 'function' ? mesh.material.clone() : mesh.material;
            applyRoofCutawayMaterial(THREE, clonedMat, zoneUniforms);
            mesh.material = clonedMat;
          }
        }

        const zone = {
          id: cfg.id !== undefined ? String(cfg.id) : ('building_' + zones.length),
          root: cfg.root || null,
          aabb: box,
          exitMargin: exitMargin,
          meshes: targetMeshes,
          uniforms: zoneUniforms,
          openDuration: Math.max(0.12, Number(cfg.openDuration) || 0.36),
          closeDuration: Math.max(0.12, Number(cfg.closeDuration) || 0.42),
          active: false,
          progress: 0.0,
        };
        zones.push(zone);
        return zone;
      },
      update: function (actorWorldPos, dt, weatherState = null) {
        const pt = normalizePoint3D(actorWorldPos);
        const probe = { x: pt.x, y: pt.y + 0.65, z: pt.z };
        const safeDt = Math.max(0, Math.min(Number(dt) || 0, 0.1));
        const wet = weatherState && Number.isFinite(Number(weatherState.wetness)) ? Number(weatherState.wetness) : 0.0;
        const snow = weatherState && Number.isFinite(Number(weatherState.snow)) ? Number(weatherState.snow) : 0.0;

        for (let i = 0; i < zones.length; i += 1) {
          const z = zones[i];
          if (!z.active) {
            if (pointInAABB(probe, z.aabb, 0.0)) z.active = true;
          } else if (!pointInAABB(probe, z.aabb, z.exitMargin)) {
            z.active = false;
          }

          const dur = z.active ? z.openDuration : z.closeDuration;
          z.progress = moveToward(z.progress, z.active ? 1.0 : 0.0, safeDt / dur);
          const smoothT = z.progress * z.progress * (3.0 - 2.0 * z.progress);

          z.uniforms.u_cutawayAmount.value = smoothT;
          z.uniforms.u_weatherWet.value = wet;
          z.uniforms.u_weatherSnow.value = snow;
          if (z.active || z.progress > 0.01) {
            z.uniforms.u_focusWorldPos.value.set(pt.x, pt.y, pt.z);
          }

          for (let m = 0; m < z.meshes.length; m += 1) {
            const mesh = z.meshes[m];
            mesh.castShadow = smoothT < 0.45;
            mesh.visible = smoothT < 0.998;
          }
        }
      },
      isPositionSheltered: function (worldPos) {
        const pt = normalizePoint3D(worldPos);
        const probe = { x: pt.x, y: pt.y + 0.65, z: pt.z };
        for (let i = 0; i < zones.length; i += 1) {
          if (pointInAABB(probe, zones[i].aabb, 0.15)) {
            return true;
          }
        }
        return false;
      },
      getCutawayAmount: function (id) {
        const key = String(id);
        for (let i = 0; i < zones.length; i += 1) {
          if (zones[i].id === key) {
            return zones[i].progress;
          }
        }
        return 0.0;
      },
      getZones: function () {
        return zones;
      },
    };
  }

  /**
   * Mirror-reflective rain puddle mesh factory (`RAIN_PUDDLE_VERT` / `RAIN_PUDDLE_FRAG`).
   */
  function createRainPuddleMesh(THREE, opts) {
    const options = opts || {};
    const width = Number(options.width) || 3.4;
    const depth = Number(options.depth) || 2.6;
    const geom = new THREE.PlaneGeometry(width, depth);
    if (typeof geom.rotateX === 'function') {
      geom.rotateX(-Math.PI * 0.5);
    }

    const uniforms = {
      u_reflTex: { value: options.reflTex || null },
      u_hasPlanarRefl: { value: options.reflTex ? 1.0 : 0.0 },
      u_puddleAmount: { value: Number.isFinite(Number(options.puddleAmount)) ? Number(options.puddleAmount) : 0.85 },
      u_rainIntensity: { value: Number.isFinite(Number(options.rainIntensity)) ? Number(options.rainIntensity) : 0.80 },
      u_freezeAmount: { value: Number.isFinite(Number(options.freezeAmount)) ? Number(options.freezeAmount) : 0.0 },
      u_daylightFactor: { value: Number.isFinite(Number(options.daylightFactor)) ? Number(options.daylightFactor) : 0.35 },
      u_time: { value: 0.0 },
      u_skyReflectColor: { value: new THREE.Vector3(0.16, 0.28, 0.48) },
      u_warmReflectColor: { value: new THREE.Vector3(1.0, 0.76, 0.36) },
      u_lightningFlash: { value: 0.0 },
      u_actorRipple: { value: new THREE.Vector4(0.0, 0.0, -99.0, 0.0) },
    };
    uniforms.u_skyColor = uniforms.u_skyReflectColor;

    const mat = new THREE.ShaderMaterial({
      uniforms: uniforms,
      vertexShader: RAIN_PUDDLE_VERT,
      fragmentShader: RAIN_PUDDLE_FRAG,
      transparent: true,
      depthWrite: false,
    });

    const mesh = new THREE.Mesh(geom, mat);
    mesh.name = String(options.name || 'HD2DRainPuddle');
    mesh.position.set(Number(options.x) || 0, Number.isFinite(Number(options.y)) ? Number(options.y) : 0.018, Number(options.z) || 0);
    mesh.renderOrder = 2;

    const rtSize = Number(options.reflectionSize) || 256;
    const renderTarget = typeof THREE.WebGLRenderTarget === 'function'
      ? new THREE.WebGLRenderTarget(rtSize, rtSize, {
        minFilter: THREE.LinearFilter,
        magFilter: THREE.LinearFilter,
        depthBuffer: true,
      })
      : null;
    const reflCamera = typeof THREE.PerspectiveCamera === 'function'
      ? new THREE.PerspectiveCamera(25.5, 16 / 9, 0.2, 160)
      : null;
    const tmpFwd = typeof THREE.Vector3 === 'function' ? new THREE.Vector3() : { x: 0, y: 0, z: -1 };
    let reflFrameCounter = 0;

    const triggerRipple = function (worldX, worldZ, strength = 1.0) {
      uniforms.u_actorRipple.value.set(Number(worldX) || 0, Number(worldZ) || 0, uniforms.u_time.value, clamp(Number(strength) || 1.0, 0.0, 1.5));
    };

    return {
      mesh: mesh,
      uniforms: uniforms,
      renderTarget: renderTarget,
      reflCamera: reflCamera,
      triggerFootstepRipple: triggerRipple,
      setActorRipple: triggerRipple,
      updateReflection: function (renderer, scene, mainCamera, dt, rainWetness, isMobile) {
        const safeDt = Math.max(0, Math.min(Number(dt) || 0, 0.1));
        uniforms.u_time.value += safeDt;
        const wet = clamp(Number(rainWetness) || 0.0, 0.0, 1.0);
        uniforms.u_puddleAmount.value = wet;
        uniforms.u_rainIntensity.value = wet;
        mesh.visible = wet >= 0.02 || uniforms.u_freezeAmount.value >= 0.02;
        if (!mesh.visible || isMobile || wet < 0.08 || !renderer || !scene || !mainCamera || !renderTarget || !reflCamera) {
          uniforms.u_hasPlanarRefl.value = 0.0;
          return false;
        }
        reflFrameCounter += 1;
        if ((reflFrameCounter % 2) !== 0 && uniforms.u_hasPlanarRefl.value > 0.5) {
          return true;
        }
        const planeY = mesh.position.y;
        reflCamera.fov = mainCamera.fov;
        reflCamera.aspect = mainCamera.aspect;
        reflCamera.near = mainCamera.near;
        reflCamera.far = mainCamera.far;
        reflCamera.updateProjectionMatrix();
        reflCamera.position.set(mainCamera.position.x, 2.0 * planeY - mainCamera.position.y, mainCamera.position.z);
        if (typeof mainCamera.getWorldDirection === 'function') {
          mainCamera.getWorldDirection(tmpFwd);
          const tx = mainCamera.position.x + tmpFwd.x * 12.0;
          const ty = mainCamera.position.y + tmpFwd.y * 12.0;
          const tz = mainCamera.position.z + tmpFwd.z * 12.0;
          reflCamera.lookAt(tx, 2.0 * planeY - ty, tz);
        }
        const prevRT = typeof renderer.getRenderTarget === 'function' ? renderer.getRenderTarget() : null;
        mesh.visible = false;
        renderer.setRenderTarget(renderTarget);
        renderer.render(scene, reflCamera);
        renderer.setRenderTarget(prevRT);
        mesh.visible = true;
        uniforms.u_reflTex.value = renderTarget.texture;
        uniforms.u_hasPlanarRefl.value = 1.0;
        return true;
      },
      update: function (timeSec, env = null) {
        uniforms.u_time.value = Number(timeSec) || 0.0;
        if (env) {
          if (env.reflTex !== undefined) {
            uniforms.u_reflTex.value = env.reflTex;
            uniforms.u_hasPlanarRefl.value = env.reflTex ? 1.0 : 0.0;
          }
          if (Number.isFinite(Number(env.puddleAmount))) uniforms.u_puddleAmount.value = clamp(Number(env.puddleAmount), 0.0, 1.0);
          if (Number.isFinite(Number(env.rainIntensity))) uniforms.u_rainIntensity.value = clamp(Number(env.rainIntensity), 0.0, 1.0);
          if (Number.isFinite(Number(env.freezeAmount))) uniforms.u_freezeAmount.value = clamp(Number(env.freezeAmount), 0.0, 1.0);
          if (Number.isFinite(Number(env.daylightFactor))) uniforms.u_daylightFactor.value = clamp(Number(env.daylightFactor), 0.0, 1.0);
        }
      },
    };
  }

  /**
   * Crystal-clear translucent water surface + submerged caustics factory (`TRANSLUCENT_WATER_VERT` / `TRANSLUCENT_WATER_FRAG`).
   */
  function createTranslucentWaterMesh(THREE, opts) {
    const options = opts || {};
    const width = Number(options.width) || 14.0;
    const depth = Number(options.depth) || 8.0;
    const geom = new THREE.PlaneGeometry(width, depth, 16, 16);
    if (typeof geom.rotateX === 'function') {
      geom.rotateX(-Math.PI * 0.5);
    }

    const uniforms = {
      u_reflTex: { value: options.reflTex || null },
      u_hasPlanarRefl: { value: options.reflTex ? 1.0 : 0.0 },
      u_time: { value: 0.0 },
      u_speed: { value: Number.isFinite(Number(options.speed)) ? Number(options.speed) : 0.90 },
      u_rainRings: { value: Number.isFinite(Number(options.rainRings)) ? Number(options.rainRings) : 0.0 },
      u_daylightFactor: { value: Number.isFinite(Number(options.daylightFactor)) ? Number(options.daylightFactor) : 0.65 },
      u_shallowTint: { value: new THREE.Vector3(0.18, 0.62, 0.62) },
      u_deepTint: { value: new THREE.Vector3(0.05, 0.26, 0.38) },
      u_skyReflectColor: { value: new THREE.Vector3(0.30, 0.50, 0.74) },
      u_causticColor: { value: new THREE.Vector3(0.72, 0.95, 0.92) },
    };

    const mat = new THREE.ShaderMaterial({
      uniforms: uniforms,
      vertexShader: TRANSLUCENT_WATER_VERT,
      fragmentShader: TRANSLUCENT_WATER_FRAG,
      transparent: true,
      depthWrite: false,
    });

    const mesh = new THREE.Mesh(geom, mat);
    mesh.name = String(options.name || 'HD2DTranslucentWater');
    mesh.position.set(Number(options.x) || 0, Number.isFinite(Number(options.y)) ? Number(options.y) : -0.18, Number(options.z) || 0);
    mesh.renderOrder = 2;

    return {
      mesh: mesh,
      uniforms: uniforms,
      update: function (timeSec, env = null) {
        uniforms.u_time.value = Number(timeSec) || 0.0;
        if (env) {
          if (env.reflTex !== undefined) {
            uniforms.u_reflTex.value = env.reflTex;
            uniforms.u_hasPlanarRefl.value = env.reflTex ? 1.0 : 0.0;
          }
          if (Number.isFinite(Number(env.rainRings))) uniforms.u_rainRings.value = clamp(Number(env.rainRings), 0.0, 1.0);
          if (Number.isFinite(Number(env.daylightFactor))) uniforms.u_daylightFactor.value = clamp(Number(env.daylightFactor), 0.0, 1.0);
        }
      },
    };
  }

  /**
   * Procedural Break & Boost / 5-phase combat attack choreography VFX spawners (`MAGIC_CIRCLE`, `SLASH_ARC`, shield shatter).
   */
  function createCombatVFXHelpers(THREE, scene) {
    const active = [];

    function registerEffect(mesh, geom, mat, duration, onTick) {
      if (scene && typeof scene.add === 'function') {
        scene.add(mesh);
      }
      const item = { mesh: mesh, geom: geom, mat: mat, age: 0.0, duration: Math.max(0.08, duration), onTick: onTick };
      active.push(item);
      return mesh;
    }

    function colorToVec3(c, fallback) {
      if (c && typeof c === 'object' && Number.isFinite(c.x)) return new THREE.Vector3(c.x, c.y, c.z);
      if (typeof c === 'number' && typeof THREE.Color === 'function') {
        const col = new THREE.Color(c);
        return new THREE.Vector3(col.r, col.g, col.b);
      }
      return new THREE.Vector3(fallback[0], fallback[1], fallback[2]);
    }

    return {
      spawnMagicCircle: function (worldPos, opts) {
        const isObjCall = worldPos && typeof worldPos === 'object' && worldPos.position !== undefined && !opts;
        const options = isObjCall ? worldPos : (opts || {});
        const pt = normalizePoint3D(isObjCall ? worldPos.position : worldPos);
        const radius = Number(options.radius) || 1.65;
        const duration = Number(options.duration) || 0.95;
        const geom = new THREE.PlaneGeometry(radius * 2.0, radius * 2.0);
        if (typeof geom.rotateX === 'function') geom.rotateX(-Math.PI * 0.5);

        const uniforms = {
          u_time: { value: 0.0 },
          u_rotSpeed: { value: Number(options.rotSpeed) || 0.85 },
          u_reveal: { value: 0.05 },
          u_peakAlpha: { value: clamp(Number(options.peakAlpha) || 0.42, 0.05, 0.50) },
          u_tintColor: { value: colorToVec3(options.color, [1.0, 0.78, 0.30]) },
          u_coreColor: { value: colorToVec3(options.coreColor, [1.0, 0.96, 0.84]) },
        };
        const mat = new THREE.ShaderMaterial({
          uniforms: uniforms,
          vertexShader: MAGIC_CIRCLE_VERT,
          fragmentShader: MAGIC_CIRCLE_FRAG,
          transparent: true,
          depthWrite: false,
          blending: THREE.AdditiveBlending,
          side: THREE.DoubleSide,
        });
        const mesh = new THREE.Mesh(geom, mat);
        mesh.position.set(pt.x, pt.y + 0.03, pt.z);
        mesh.renderOrder = 4;

        return registerEffect(mesh, geom, mat, duration, function (t, age) {
          uniforms.u_time.value = age;
          uniforms.u_reveal.value = smoothstep(0.0, 0.28, t);
          uniforms.u_peakAlpha.value = 0.42 * (1.0 - smoothstep(0.72, 1.0, t));
        });
      },
      spawnSlashArc: function (worldPos, dirXZ, opts) {
        const isObjCall = worldPos && typeof worldPos === 'object' && worldPos.position !== undefined && !dirXZ;
        const options = isObjCall ? worldPos : (opts || {});
        const pt = normalizePoint3D(isObjCall ? worldPos.position : worldPos);
        const dir = isObjCall ? (worldPos.dirXZ || worldPos.direction || { x: 1, z: 0 }) : dirXZ;
        const radius = Number(options.radius) || 1.35;
        const duration = Number(options.duration) || 0.28;
        const geom = new THREE.PlaneGeometry(radius * 2.0, radius * 2.0);

        const uniforms = {
          u_progress: { value: 0.1 },
          u_erosion: { value: 0.0 },
          u_tintColor: { value: colorToVec3(options.color, [0.38, 0.86, 1.0]) },
          u_coreColor: { value: colorToVec3(options.coreColor, [1.0, 0.98, 0.92]) },
        };
        const mat = new THREE.ShaderMaterial({
          uniforms: uniforms,
          vertexShader: SLASH_ARC_VERT,
          fragmentShader: SLASH_ARC_FRAG,
          transparent: true,
          depthWrite: false,
          blending: THREE.AdditiveBlending,
          side: THREE.DoubleSide,
        });
        const mesh = new THREE.Mesh(geom, mat);
        mesh.position.set(pt.x, pt.y + 0.85, pt.z);
        const dx = Number(dir && dir.x) || 1.0;
        const dz = Number(dir && dir.z) || 0.0;
        mesh.rotation.y = Math.atan2(dx, dz);
        mesh.rotation.x = -0.35;
        mesh.renderOrder = 5;

        return registerEffect(mesh, geom, mat, duration, function (t) {
          uniforms.u_progress.value = clamp(t * 1.25, 0.05, 1.0);
          uniforms.u_erosion.value = smoothstep(0.45, 1.0, t);
        });
      },
      spawnHitSparkBurst: function (worldPos, opts) {
        const isObjCall = worldPos && typeof worldPos === 'object' && worldPos.position !== undefined && !opts;
        const options = isObjCall ? worldPos : (opts || {});
        const pt = normalizePoint3D(isObjCall ? worldPos.position : worldPos);
        const duration = Number(options.duration) || 0.34;
        const count = Math.max(4, Math.min(20, Number(options.count) || 10));
        const col = typeof options.color === 'number' ? options.color : 0xffe082;
        const group = new THREE.Group();
        group.position.set(pt.x, pt.y + 0.85, pt.z);
        const sparks = [];
        const geom = new THREE.PlaneGeometry(0.14, 0.045);
        const mat = new THREE.MeshBasicMaterial({
          color: col,
          transparent: true,
          opacity: 0.95,
          depthWrite: false,
          blending: THREE.AdditiveBlending,
          side: THREE.DoubleSide,
        });
        for (let i = 0; i < count; i += 1) {
          const ang = (i / count) * Math.PI * 2 + (i % 3) * 0.21;
          const m = new THREE.Mesh(geom, mat);
          m.rotation.z = ang;
          m.renderOrder = 6;
          group.add(m);
          sparks.push({ m: m, vx: Math.cos(ang) * (1.8 + (i % 3) * 0.6), vy: Math.sin(ang) * (1.4 + (i % 2) * 0.5) });
        }
        return registerEffect(group, geom, mat, duration, function (t) {
          for (let i = 0; i < sparks.length; i += 1) {
            sparks[i].m.position.set(sparks[i].vx * t * 0.65, sparks[i].vy * t * 0.65, 0);
          }
          mat.opacity = 0.95 * (1.0 - t);
        });
      },
      spawnShieldBreakBurst: function (worldPos, opts) {
        const options = opts || {};
        const pt = normalizePoint3D(worldPos);
        const duration = Number(options.duration) || 0.46;
        const geom = new THREE.RingGeometry(0.18, 0.34, 8);
        const mat = new THREE.MeshBasicMaterial({
          color: 0xffd66b,
          transparent: true,
          opacity: 0.92,
          depthWrite: false,
          blending: THREE.AdditiveBlending,
          side: THREE.DoubleSide,
        });
        const mesh = new THREE.Mesh(geom, mat);
        mesh.position.set(pt.x, pt.y + 0.9, pt.z);
        mesh.renderOrder = 5;

        return registerEffect(mesh, geom, mat, duration, function (t) {
          const s = 1.0 + t * 4.2;
          mesh.scale.set(s, s, s);
          mesh.rotation.z = t * 2.4;
          mat.opacity = 0.92 * (1.0 - t);
        });
      },
      update: function (dt) {
        const safeDt = Math.max(0, Math.min(Number(dt) || 0, 0.1));
        for (let i = active.length - 1; i >= 0; i -= 1) {
          const fx = active[i];
          fx.age += safeDt;
          const t = clamp(fx.age / fx.duration, 0.0, 1.0);
          if (fx.onTick) fx.onTick(t, fx.age);
          if (fx.age >= fx.duration) {
            if (fx.mesh.parent) fx.mesh.parent.remove(fx.mesh);
            fx.geom.dispose();
            fx.mat.dispose();
            active.splice(i, 1);
          }
        }
      },
      clear: function () {
        while (active.length > 0) {
          const fx = active.pop();
          if (fx.mesh.parent) fx.mesh.parent.remove(fx.mesh);
          fx.geom.dispose();
          fx.mat.dispose();
        }
      },
      getActiveCount: function () {
        return active.length;
      },
    };
  }

  /**
   * Mobile & HiDPI Thermal Governor (`HD2D-MOBILE-THERMAL-GOV-01`):
   *   - Caps mobile DPR `<= 1.75` and desktop Retina DPR `<= 2.0`
   *   - Caps mobile frame rate to `45 FPS` (22.22 ms budget) and disables mobile planar reflection RT
   */
  function createMobileThermalGovernor(renderer, opts) {
    const options = opts || {};
    const autoMobile = (typeof navigator !== 'undefined' && /Android|iPhone|iPad|iPod|Mobile/i.test(navigator.userAgent || '')) ||
      (typeof window !== 'undefined' && Math.min(window.innerWidth || 1280, window.innerHeight || 720) <= 640);
    let isMobile = options.isMobile !== undefined ? Boolean(options.isMobile) : autoMobile;

    const maxMobileDpr = Math.min(1.75, Number(options.maxMobileDpr || options.mobileDprCap) || 1.75);
    const maxDesktopDpr = Math.min(2.0, Number(options.maxDesktopDpr || options.desktopDprCap) || 2.0);
    const mobileFpsCap = Math.min(45, Number(options.mobileFpsCap || options.mobileMaxFps) || 45);
    const desktopFpsCap = Number(options.desktopFpsCap || options.desktopMaxFps) || 60;
    const rawDpr = Number(options.devicePixelRatio) ||
      (typeof window !== 'undefined' && Number(window.devicePixelRatio)) ||
      1.0;

    let effectiveDpr = clamp(rawDpr, 1.0, isMobile ? maxMobileDpr : maxDesktopDpr);
    let targetFps = isMobile ? mobileFpsCap : desktopFpsCap;
    let minFrameIntervalMs = 1000.0 / targetFps;
    let planarReflectionEnabled = !isMobile && options.enablePlanarReflection !== false;

    if (renderer && typeof renderer.setPixelRatio === 'function') {
      renderer.setPixelRatio(effectiveDpr);
    }

    let lastRenderMs = -1e9;

    const gov = {
      isMobile: isMobile,
      effectiveDpr: effectiveDpr,
      targetFps: targetFps,
      planarReflectionEnabled: planarReflectionEnabled,
      setMobile: function (nextMobile) {
        isMobile = Boolean(nextMobile);
        const curRaw = Number(options.devicePixelRatio) || (typeof window !== 'undefined' && Number(window.devicePixelRatio)) || 1.0;
        effectiveDpr = clamp(curRaw, 1.0, isMobile ? maxMobileDpr : maxDesktopDpr);
        targetFps = isMobile ? mobileFpsCap : desktopFpsCap;
        minFrameIntervalMs = 1000.0 / targetFps;
        planarReflectionEnabled = !isMobile && options.enablePlanarReflection !== false;
        gov.isMobile = isMobile;
        gov.effectiveDpr = effectiveDpr;
        gov.targetFps = targetFps;
        gov.planarReflectionEnabled = planarReflectionEnabled;
      },
      getTargetFps: function () {
        return targetFps;
      },
      applyToRenderer: function (width, height) {
        if (!renderer) return effectiveDpr;
        if (typeof renderer.setPixelRatio === 'function') {
          renderer.setPixelRatio(effectiveDpr);
        }
        if (width > 0 && height > 0 && typeof renderer.setSize === 'function') {
          renderer.setSize(width, height, false);
        }
        return effectiveDpr;
      },
      applyDPR: function (width, height) {
        if (!renderer) return effectiveDpr;
        if (typeof renderer.setPixelRatio === 'function') {
          renderer.setPixelRatio(effectiveDpr);
        }
        if (width > 0 && height > 0 && typeof renderer.setSize === 'function') {
          renderer.setSize(width, height, false);
        }
        return effectiveDpr;
      },
      shouldRenderFrame: function (nowMs) {
        const t = Number(nowMs) || 0;
        const elapsed = t - lastRenderMs;
        if (isMobile && elapsed < minFrameIntervalMs - 0.5) {
          return { shouldRender: false, dtSec: 0.0 };
        }
        const dtSec = lastRenderMs < -1e8 ? (1.0 / targetFps) : Math.min(0.1, Math.max(0.001, elapsed * 0.001));
        lastRenderMs = t;
        return { shouldRender: true, dtSec: dtSec };
      },
      shouldUpdatePlanarReflection: function (frameIndex, isWetOrWaterVisible = true) {
        if (!planarReflectionEnabled || !isWetOrWaterVisible) return false;
        // 30 Hz half-rate reflection refresh on desktop saves 50% reflection pass fillrate
        return (Math.floor(Number(frameIndex) || 0) % 2) === 0;
      },
      getProfile: function () {
        return {
          isMobile: isMobile,
          maxMobileDpr: maxMobileDpr,
          maxDesktopDpr: maxDesktopDpr,
          effectiveDpr: effectiveDpr,
          targetFps: targetFps,
          planarReflectionEnabled: planarReflectionEnabled,
          mobileFastBokeh: isMobile,
        };
      },
    };
    return gov;
  }

  /**
   * Collect ONLY genuine diegetic emissive materials (lanterns, windows, beacons, glowing cores).
   * Guards against the Three.js GLTFLoader trap where every MeshStandardMaterial defaults to
   * `emissiveIntensity = 1.0` with black `emissive = (0,0,0)`.
   */
  function collectDiegeticEmissiveMaterials(root, opts) {
    const options = opts || {};
    const nameRe = options.namePattern instanceof RegExp
      ? options.namePattern
      : /(?:lantern|window|glow|lamp|beacon|fire|emissive|glass_lit|bell_core)/i;
    const matched = [];
    const seen = new Set();
    if (!root || typeof root.traverse !== 'function') return matched;
    root.traverse(function (node) {
      if (!node || !node.isMesh || !node.material) return;
      const mats = Array.isArray(node.material) ? node.material : [node.material];
      for (let i = 0; i < mats.length; i += 1) {
        const m = mats[i];
        if (!m || seen.has(m)) continue;
        const em = m.emissive;
        const emSum = em ? ((Number(em.r) || 0) + (Number(em.g) || 0) + (Number(em.b) || 0)) : 0.0;
        const nameMatch = Boolean(m.name && nameRe.test(m.name)) || Boolean(node.name && nameRe.test(node.name));
        if (emSum > 0.08 || nameMatch) {
          seen.add(m);
          if (options.preserveEmissiveMap !== false && m.map && !m.emissiveMap) {
            m.emissiveMap = m.map;
          }
          matched.push(m);
        }
      }
    });
    return matched;
  }

  /**
   * Configure a pixel-art 3D surface albedo texture (`HD2D-WEB-ANTI-PROGRAMMER-TEXTURE-LOCAL-UV-01`):
   * crisp NearestFilter close-up magnification paired with LinearMipmapLinearFilter distant anti-shimmer.
   */
  function configurePixelSurfaceTexture(THREE, tex, opts) {
    if (!tex || !THREE) return tex;
    const options = opts || {};
    if (THREE.NearestFilter !== undefined) {
      tex.magFilter = THREE.NearestFilter;
    }
    if (options.disableMipmaps) {
      if (THREE.NearestFilter !== undefined) tex.minFilter = THREE.NearestFilter;
      tex.generateMipmaps = false;
    } else if (THREE.LinearMipmapLinearFilter !== undefined) {
      tex.minFilter = THREE.LinearMipmapLinearFilter;
      tex.generateMipmaps = true;
    }
    if (Number.isFinite(Number(options.anisotropy))) {
      tex.anisotropy = Math.max(1, Number(options.anisotropy));
    } else {
      tex.anisotropy = 4;
    }
    tex.needsUpdate = true;
    return tex;
  }

  /**
   * Bottom-anchored opaque alpha-cutout pixel-art billboard/crossed prop (`HD2D-WEB-ARCHITECTURAL-CRAFT-ENCLOSURE-01`).
   * Writes exact pixel silhouettes into WebGL2 DepthTexture (for Depth-DoF & SSAO) and shadow maps!
   */
  function createPixelBillboardProp(THREE, texture, opts) {
    const options = opts || {};
    const height = Math.max(0.25, Number(options.height) || 2.8);
    let width = Number(options.width);
    if (!Number.isFinite(width) || width <= 0) {
      const img = texture && texture.image;
      const aspect = (img && img.width > 0 && img.height > 0) ? (img.width / img.height) : 0.82;
      width = height * aspect;
    }
    const mode = String(options.mode || 'y-billboard');
    const swayAmp = Number.isFinite(Number(options.swayAmp)) ? Number(options.swayAmp) : 0.018;
    const swayPhase = Number(options.swayPhase) || 0.0;

    if (texture) {
      configurePixelSurfaceTexture(THREE, texture, { disableMipmaps: false, anisotropy: 4 });
    }

    const group = new THREE.Group();
    group.name = String(options.name || 'PixelBillboardProp');

    const mat = new THREE.MeshStandardMaterial({
      map: texture || null,
      alphaTest: 0.45,
      transparent: false,
      depthWrite: true,
      roughness: Math.max(0.90, Number(options.roughness) || 0.94),
      metalness: 0.0,
      side: THREE.DoubleSide,
    });
    if (options.emissiveHex !== undefined && mat.emissive && typeof mat.emissive.setHex === 'function') {
      if (texture && !mat.emissiveMap) mat.emissiveMap = texture;
      mat.emissive.setHex(options.emissiveHex);
      mat.emissiveIntensity = Number(options.emissiveIntensity) || 0.65;
    }

    const cardGeom = new THREE.PlaneGeometry(width, height);
    cardGeom.translate(0, height * 0.5, 0);
    const cardMesh = new THREE.Mesh(cardGeom, mat);
    cardMesh.castShadow = options.castShadow !== false;
    cardMesh.receiveShadow = options.receiveShadow !== false;
    group.add(cardMesh);

    if (mode === 'crossed') {
      const cardMesh2 = new THREE.Mesh(cardGeom.clone(), mat);
      cardMesh2.rotation.y = Math.PI * 0.5;
      cardMesh2.castShadow = cardMesh.castShadow;
      cardMesh2.receiveShadow = cardMesh.receiveShadow;
      group.add(cardMesh2);
    }

    let shadowDisc = null;
    if (options.groundShadow !== false) {
      const sRad = Math.max(0.18, Number(options.shadowRadius) || (width * 0.42));
      const sGeom = new THREE.CircleGeometry(sRad, 14);
      sGeom.rotateX(-Math.PI * 0.5);
      const sMat = new THREE.MeshBasicMaterial({
        color: 0x090e1c,
        transparent: true,
        opacity: Number.isFinite(Number(options.shadowOpacity)) ? Number(options.shadowOpacity) : 0.34,
        depthWrite: false,
      });
      shadowDisc = new THREE.Mesh(sGeom, sMat);
      shadowDisc.position.y = 0.014;
      group.add(shadowDisc);
    }

    return {
      group: group,
      mesh: cardMesh,
      material: mat,
      shadowDisc: shadowDisc,
      mode: mode,
      update: function (camera, timeSec = 0.0) {
        if (mode === 'y-billboard' && camera && camera.position) {
          const dx = camera.position.x - group.position.x;
          const dz = camera.position.z - group.position.z;
          cardMesh.rotation.y = Math.atan2(dx, dz);
        }
        if (swayAmp > 0.0001) {
          cardMesh.rotation.z = Math.sin((Number(timeSec) || 0.0) * 1.45 + swayPhase) * swayAmp;
        }
      },
    };
  }

  /**
   * Volumetric additive warm/cool radial glow halo + optional flickering PointLight
   * for fire braziers, bridge torches, harbor lamps, and hot-spring lanterns.
   */
  function createVolumetricLightHalo(THREE, opts) {
    const options = opts || {};
    const radius = Math.max(0.25, Number(options.radius) || 1.65);
    const colorHex = options.color !== undefined ? options.color : 0xffaa44;
    const baseOpacity = clamp(Number.isFinite(Number(options.opacity)) ? Number(options.opacity) : 0.42, 0.05, 0.90);
    const flickerAmp = Number.isFinite(Number(options.flickerAmp)) ? Number(options.flickerAmp) : 0.14;
    const flickerPhase = Number(options.flickerPhase) || 0.0;

    let glowTex = null;
    if (typeof THREE.DataTexture === 'function') {
      const sz = 64;
      const data = new Uint8Array(sz * sz * 4);
      for (let y = 0; y < sz; y += 1) {
        for (let x = 0; x < sz; x += 1) {
          const nx = (x / (sz - 1)) * 2.0 - 1.0;
          const ny = (y / (sz - 1)) * 2.0 - 1.0;
          const d = Math.hypot(nx, ny);
          const falloff = Math.exp(-d * d * 4.4) * clamp(1.0 - d, 0.0, 1.0);
          const idx = (y * sz + x) * 4;
          data[idx] = 255;
          data[idx + 1] = 236;
          data[idx + 2] = 196;
          data[idx + 3] = Math.round(clamp(falloff * 255.0, 0, 255));
        }
      }
      glowTex = new THREE.DataTexture(data, sz, sz);
      glowTex.needsUpdate = true;
    }

    const haloMat = new THREE.MeshBasicMaterial({
      map: glowTex,
      color: colorHex,
      transparent: true,
      opacity: baseOpacity,
      depthWrite: false,
      blending: THREE.AdditiveBlending,
      side: THREE.DoubleSide,
    });
    const haloGeom = new THREE.PlaneGeometry(radius * 2.0, radius * 2.0);
    const haloMesh = new THREE.Mesh(haloGeom, haloMat);
    haloMesh.renderOrder = 14;

    const group = new THREE.Group();
    group.name = String(options.name || 'VolumetricLightHalo');
    group.add(haloMesh);

    let light = null;
    if (options.attachPointLight && typeof THREE.PointLight === 'function') {
      light = new THREE.PointLight(
        colorHex,
        Number(options.lightIntensity) || 2.8,
        Number(options.lightDistance) || 10.5,
        Number(options.lightDecay) || 1.7
      );
      group.add(light);
    }

    return {
      group: group,
      haloMesh: haloMesh,
      material: haloMat,
      light: light,
      update: function (camera, timeSec = 0.0, intensityScale = 1.0) {
        const t = Number(timeSec) || 0.0;
        const flick = 1.0 + Math.sin(t * 7.3 + flickerPhase) * flickerAmp * 0.65 + Math.cos(t * 13.1 + flickerPhase * 1.7) * flickerAmp * 0.35;
        const eff = clamp(intensityScale, 0.0, 2.0) * flick;
        haloMat.opacity = clamp(baseOpacity * eff, 0.0, 0.92);
        haloMesh.visible = haloMat.opacity > 0.015;
        if (camera && camera.position) {
          const dx = camera.position.x - group.position.x;
          const dz = camera.position.z - group.position.z;
          haloMesh.rotation.y = Math.atan2(dx, dz);
        }
        if (light) {
          light.intensity = (Number(options.lightIntensity) || 2.8) * eff;
        }
      },
    };
  }

  return {
    VERSION: KIT_VERSION,
    KIT_VERSION: KIT_VERSION,
    DIR8_NAMES: DIR8_NAMES,
    SHADERS: SHADERS,
    sampleLayeredFloorHeight: sampleLayeredFloorHeight,
    moveAndSlide3D: moveAndSlide3D,
    samplePolyline3DTrail: samplePolyline3DTrail,
    vectorToDir8: vectorToDir8,
    createFootstepTracker: createFootstepTracker,
    createHD2DPostPipeline: createHD2DPostPipeline,
    createHD2DCameraRig: createHD2DCameraRig,
    createSpriteActor: createSpriteActor,
    applyRoofCutawayMaterial: applyRoofCutawayMaterial,
    createRoofCutawayController: createRoofCutawayController,
    createRainPuddleMesh: createRainPuddleMesh,
    createTranslucentWaterMesh: createTranslucentWaterMesh,
    createCombatVFXHelpers: createCombatVFXHelpers,
    createMobileThermalGovernor: createMobileThermalGovernor,
    collectDiegeticEmissiveMaterials: collectDiegeticEmissiveMaterials,
    configurePixelSurfaceTexture: configurePixelSurfaceTexture,
    createPixelBillboardProp: createPixelBillboardProp,
    createVolumetricLightHalo: createVolumetricLightHalo,
  };
});
