import * as THREE from 'three';
import { HeroAtlasMetadata, HeroLoadedAssets } from '../types';

/**
 * High-craft procedural 3-channel (albedo / OpenGL normal / emission) pixel-art sprite atlas.
 * Uses an exact orthographic 3D capsule/ellipsoid/prism Z-buffered pixel rasterizer so every
 * pixel of the hero's trench coat, shoulders, visor, boots, and electric stun baton carries
 * physically accurate 3D surface normals (OpenGL: +X right, +Y up, +Z toward camera).
 */

const FRAME_W = 96;
const FRAME_H = 96;
const COLS = 8;
const ROWS = 3; // 0: idle (6f), 1: run (8f), 2: slash (6f)

interface RGB {
  r: number;
  g: number;
  b: number;
}

interface FrameBuffer {
  w: number;
  h: number;
  z: Float32Array;
  albedo: Uint8ClampedArray;
  normal: Uint8ClampedArray;
  emission: Uint8ClampedArray;
}

function createFrameBuffer(w: number, h: number): FrameBuffer {
  const n = w * h;
  const z = new Float32Array(n);
  z.fill(-1e6);
  const albedo = new Uint8ClampedArray(n * 4);
  const normal = new Uint8ClampedArray(n * 4);
  const emission = new Uint8ClampedArray(n * 4);
  // Default flat normal (0, 0, 1) -> (128, 128, 255)
  for (let i = 0; i < n; i++) {
    normal[i * 4 + 0] = 128;
    normal[i * 4 + 1] = 128;
    normal[i * 4 + 2] = 255;
    normal[i * 4 + 3] = 255;
    emission[i * 4 + 3] = 255;
  }
  return { w, h, z, albedo, normal, emission };
}

function clamp(v: number, lo: number, hi: number): number {
  return v < lo ? lo : v > hi ? hi : v;
}

function hash2i(x: number, y: number): number {
  let n = (x * 374761393 + y * 668265263) ^ 0x5bf03635;
  n = (n ^ (n >>> 13)) * 1274126177;
  return ((n ^ (n >>> 16)) >>> 0) / 4294967295;
}

function writePixel(
  fb: FrameBuffer,
  px: number,
  py: number,
  depth: number,
  col: RGB,
  nx: number,
  ny: number,
  nz: number,
  em?: RGB
): void {
  if (px < 0 || px >= fb.w || py < 0 || py >= fb.h) return;
  const idx = py * fb.w + px;
  if (depth < fb.z[idx]) return;
  fb.z[idx] = depth;

  const len = Math.hypot(nx, ny, nz) || 1;
  const nnx = nx / len;
  const nny = ny / len;
  const nnz = nz / len;

  // Subtle pixel-art fabric grain (never muddy)
  const grain = (hash2i(px, py) - 0.5) * 10;

  const o = idx * 4;
  fb.albedo[o + 0] = clamp(Math.round(col.r + grain), 0, 255);
  fb.albedo[o + 1] = clamp(Math.round(col.g + grain), 0, 255);
  fb.albedo[o + 2] = clamp(Math.round(col.b + grain), 0, 255);
  fb.albedo[o + 3] = 255;

  // OpenGL normal encoding: R=+X (right), G=+Y (up), B=+Z (camera)
  fb.normal[o + 0] = clamp(Math.round((nnx * 0.5 + 0.5) * 255), 0, 255);
  fb.normal[o + 1] = clamp(Math.round((nny * 0.5 + 0.5) * 255), 0, 255);
  fb.normal[o + 2] = clamp(Math.round((nnz * 0.5 + 0.5) * 255), 0, 255);
  fb.normal[o + 3] = 255;

  if (em) {
    fb.emission[o + 0] = clamp(Math.round(em.r), 0, 255);
    fb.emission[o + 1] = clamp(Math.round(em.g), 0, 255);
    fb.emission[o + 2] = clamp(Math.round(em.b), 0, 255);
    fb.emission[o + 3] = 255;
  } else {
    fb.emission[o + 0] = 0;
    fb.emission[o + 1] = 0;
    fb.emission[o + 2] = 0;
    fb.emission[o + 3] = 255;
  }
}

/**
 * Draw a 3D ellipsoid in pixel coordinates (x right, y UP from bottom=0..95, z toward camera).
 * Image row py = (FRAME_H - 1 - Math.round(y)).
 */
function drawEllipsoid(
  fb: FrameBuffer,
  cx: number,
  cy: number,
  cz: number,
  rx: number,
  ry: number,
  rz: number,
  col: RGB,
  em?: RGB,
  normalTiltX = 0,
  normalTiltY = 0
): void {
  const x0 = Math.max(0, Math.floor(cx - rx - 1));
  const x1 = Math.min(fb.w - 1, Math.ceil(cx + rx + 1));
  const y0 = Math.max(0, Math.floor(cy - ry - 1));
  const y1 = Math.min(fb.h - 1, Math.ceil(cy + ry + 1));

  for (let wy = y0; wy <= y1; wy++) {
    const dy = (wy - cy) / ry;
    const dy2 = dy * dy;
    if (dy2 > 1) continue;
    const py = fb.h - 1 - wy;
    for (let wx = x0; wx <= x1; wx++) {
      const dx = (wx - cx) / rx;
      const r2 = dx * dx + dy2;
      if (r2 > 1) continue;
      const dz = Math.sqrt(Math.max(0, 1 - r2));
      const depth = cz + dz * rz;
      const nx = dx / rx + normalTiltX;
      const ny = dy / ry + normalTiltY;
      const nz = dz / rz;
      // Subtle sculpted crease shading in albedo while keeping albedo clean for real PBR lighting
      const shade = 0.88 + 0.14 * dz;
      writePixel(
        fb,
        wx,
        py,
        depth,
        { r: col.r * shade, g: col.g * shade, b: col.b * shade },
        nx,
        ny,
        nz,
        em
      );
    }
  }
}

/**
 * Draw a 3D tapered capsule from (ax, ay, az) to (bx, by, bz) in Y-up pixel space.
 */
function drawCapsule(
  fb: FrameBuffer,
  ax: number,
  ay: number,
  az: number,
  bx: number,
  by: number,
  bz: number,
  rA: number,
  rB: number,
  col: RGB,
  em?: RGB,
  stripeColor?: RGB
): void {
  const maxR = Math.max(rA, rB) + 1;
  const x0 = Math.max(0, Math.floor(Math.min(ax, bx) - maxR));
  const x1 = Math.min(fb.w - 1, Math.ceil(Math.max(ax, bx) + maxR));
  const y0 = Math.max(0, Math.floor(Math.min(ay, by) - maxR));
  const y1 = Math.min(fb.h - 1, Math.ceil(Math.max(ay, by) + maxR));

  const vx = bx - ax;
  const vy = by - ay;
  const vLen2 = vx * vx + vy * vy || 1e-5;

  for (let wy = y0; wy <= y1; wy++) {
    const py = fb.h - 1 - wy;
    for (let wx = x0; wx <= x1; wx++) {
      const t = clamp(((wx - ax) * vx + (wy - ay) * vy) / vLen2, 0, 1);
      const px0 = ax + vx * t;
      const py0 = ay + vy * t;
      const pz0 = az + (bz - az) * t;
      const rad = rA + (rB - rA) * t;
      const dx = wx - px0;
      const dy = wy - py0;
      const d2 = dx * dx + dy * dy;
      if (d2 > rad * rad) continue;
      const dz = Math.sqrt(Math.max(0, rad * rad - d2));
      const depth = pz0 + dz;
      const nx = dx / rad;
      const ny = dy / rad;
      const nz = dz / rad;
      const useCol = stripeColor && t > 0.42 && t < 0.56 ? stripeColor : col;
      const shade = 0.88 + 0.14 * (dz / rad);
      writePixel(
        fb,
        wx,
        py,
        depth,
        { r: useCol.r * shade, g: useCol.g * shade, b: useCol.b * shade },
        nx,
        ny,
        nz,
        em
      );
    }
  }
}

/**
 * Sculpted trapezoidal trench-coat lower skirt with volumetric folds & wind sway.
 */
function drawCoatSkirt(
  fb: FrameBuffer,
  topX: number,
  topY: number,
  botY: number,
  topW: number,
  botW: number,
  swayX: number,
  cz: number,
  col: RGB,
  trimCol: RGB
): void {
  const y0 = Math.max(0, Math.floor(botY));
  const y1 = Math.min(fb.h - 1, Math.ceil(topY));
  const h = Math.max(1, topY - botY);

  for (let wy = y0; wy <= y1; wy++) {
    const t = clamp((topY - wy) / h, 0, 1); // 0 at waist, 1 at hem
    const halfW = topW + (botW - topW) * t;
    const centerX = topX + swayX * t * t;
    const py = fb.h - 1 - wy;

    const x0 = Math.max(0, Math.floor(centerX - halfW));
    const x1 = Math.min(fb.w - 1, Math.ceil(centerX + halfW));

    for (let wx = x0; wx <= x1; wx++) {
      const u = (wx - centerX) / Math.max(1, halfW); // -1..+1
      if (Math.abs(u) > 1) continue;
      // Front open slit slightly offset to right side (+0.22)
      if (t > 0.38 && u > 0.12 && u < 0.28) continue;

      // Vertical fabric folds
      const fold = Math.sin(u * Math.PI * 3.0 + t * 1.4) * 0.22;
      const cylZ = Math.sqrt(Math.max(0.05, 1 - u * u * 0.82));
      const depth = cz + cylZ * 6.5 + fold * 1.4;

      const nx = clamp(u * 0.92 + Math.cos(u * Math.PI * 3.0) * 0.24, -1, 1);
      // Slight downward tilt near hem, upward catch near waist pleats
      const ny = (0.35 - t * 0.55) * 0.55;
      const nz = Math.max(0.28, cylZ);

      const isHem = t > 0.9;
      const isLapel = Math.abs(u - 0.1) < 0.08 || Math.abs(u - 0.3) < 0.07;
      const base = isHem || isLapel ? trimCol : col;
      const shade = 0.86 + 0.16 * cylZ + fold * 0.08;
      writePixel(
        fb,
        wx,
        py,
        depth,
        { r: base.r * shade, g: base.g * shade, b: base.b * shade },
        nx,
        ny,
        nz
      );
    }
  }
}

/**
 * Draw glowing plasma slash arc in front of the hero during slash frames.
 */
function drawSlashArc(
  fb: FrameBuffer,
  cx: number,
  cy: number,
  cz: number,
  radius: number,
  startAng: number,
  endAng: number,
  thickness: number,
  intensity: number
): void {
  const x0 = Math.max(0, Math.floor(cx - radius - thickness - 2));
  const x1 = Math.min(fb.w - 1, Math.ceil(cx + radius + thickness + 2));
  const y0 = Math.max(0, Math.floor(cy - radius - thickness - 2));
  const y1 = Math.min(fb.h - 1, Math.ceil(cy + radius + thickness + 2));

  for (let wy = y0; wy <= y1; wy++) {
    const py = fb.h - 1 - wy;
    for (let wx = x0; wx <= x1; wx++) {
      const dx = wx - cx;
      const dy = wy - cy;
      const dist = Math.hypot(dx, dy);
      const radialErr = Math.abs(dist - radius);
      if (radialErr > thickness) continue;
      let ang = Math.atan2(dy, dx);
      if (ang < startAng - 0.4 && endAng > Math.PI * 0.5) ang += Math.PI * 2;
      if (ang < startAng || ang > endAng) continue;

      const arcProgress = (ang - startAng) / Math.max(0.01, endAng - startAng);
      const taper = Math.sin(arcProgress * Math.PI);
      const core = 1.0 - radialErr / Math.max(0.5, thickness * (0.45 + 0.65 * taper));
      if (core <= 0) continue;

      const hot = core * intensity;
      const col: RGB = {
        r: clamp(95 + hot * 160, 0, 255),
        g: clamp(220 + hot * 35, 0, 255),
        b: clamp(240 + hot * 15, 0, 255),
      };
      const em: RGB = {
        r: clamp(hot * 220, 0, 255),
        g: clamp(hot * 255, 0, 255),
        b: clamp(hot * 255, 0, 255),
      };
      const nx = dx / (dist || 1);
      const ny = dy / (dist || 1);
      writePixel(fb, wx, py, cz + 14 + core * 2, col, nx * 0.5, ny * 0.5, 0.86, em);
    }
  }
}

interface Pose {
  bobY: number;
  leanX: number;
  coatSway: number;
  lLegAng: number;
  rLegAng: number;
  lKneeBend: number;
  rKneeBend: number;
  lArmAng: number;
  rArmAng: number;
  batonAng: number;
  visorPulse: number;
  slashArc?: { start: number; end: number; intensity: number; radius: number };
}

// Cyberpunk trench-coat protagonist palette (clean mid-high albedo so dynamic 3D lighting sculpts form)
const PAL = {
  coatDark: { r: 74, g: 88, b: 108 },       // slate petrol trench coat (reads clearly in shadow + warm highlights)
  coatMid: { r: 96, g: 112, b: 134 },       // upper shoulders / collar catch light
  coatTrim: { r: 134, g: 110, b: 84 },      // weathered ochre leather piping & collar trim
  leather: { r: 158, g: 112, b: 68 },       // warm amber-tan chest strap & belt
  armor: { r: 122, g: 142, b: 158 },        // brushed steel shoulder pauldron & knee pads
  pants: { r: 62, g: 72, b: 88 },           // tactical trousers
  boots: { r: 54, g: 58, b: 68 },           // heavy cyberpunk boots
  bootAccent: { r: 145, g: 120, b: 86 },    // reflective cuff
  skin: { r: 186, g: 152, b: 132 },         // jaw / lower face under helmet
  helmet: { r: 108, g: 122, b: 142 },       // sculpted noir cyber-visor helmet / hood
  visorCol: { r: 110, g: 245, b: 250 },     // cyan visor
  visorEm: { r: 75, g: 245, b: 250 },       // visor glow
  amberLed: { r: 255, g: 175, b: 65 },      // shoulder comms LED
  batonHandle: { r: 85, g: 94, b: 108 },
  batonCore: { r: 145, g: 248, b: 255 },
  batonEm: { r: 95, g: 235, b: 255 },
};

function renderHeroPose(pose: Pose): FrameBuffer {
  const fb = createFrameBuffer(FRAME_W, FRAME_H);

  // Ground foot level is y = 4 (out of 96), head top ~ y = 89 -> hero height ~85px (~1.77m at 48tpm)
  const cx = 46 + pose.leanX;
  const hipY = 39 + pose.bobY;
  const torsoTopY = 66 + pose.bobY;
  const headY = 78 + pose.bobY;

  // 1. Back leg (left leg, deeper z)
  const lHipX = cx - 3;
  const lKneeX = lHipX + Math.sin(pose.lLegAng) * 16;
  const lKneeY = hipY - Math.cos(pose.lLegAng) * 16;
  const lFootX = lKneeX + Math.sin(pose.lLegAng - pose.lKneeBend) * 17;
  const lFootY = Math.max(4, lKneeY - Math.cos(pose.lLegAng - pose.lKneeBend) * 17);
  drawCapsule(fb, lHipX, hipY, -4, lKneeX, lKneeY, -3, 5.2, 4.4, PAL.pants);
  drawCapsule(fb, lKneeX, lKneeY, -3, lFootX, lFootY + 2, -2, 4.4, 4.0, PAL.boots, undefined, PAL.bootAccent);
  drawEllipsoid(fb, lFootX + 2.5, lFootY + 1.5, -1, 5.2, 2.8, 3.8, PAL.boots);

  // 2. Back arm (left arm, deeper z)
  const lShX = cx - 6;
  const lShY = torsoTopY - 2;
  const lElbX = lShX + Math.sin(pose.lArmAng) * 12;
  const lElbY = lShY - Math.cos(pose.lArmAng) * 12;
  const lHandX = lElbX + Math.sin(pose.lArmAng + 0.45) * 11;
  const lHandY = lElbY - Math.cos(pose.lArmAng + 0.45) * 11;
  drawCapsule(fb, lShX, lShY, -5, lElbX, lElbY, -4, 4.4, 3.6, PAL.coatDark);
  drawCapsule(fb, lElbX, lElbY, -4, lHandX, lHandY, -2, 3.5, 3.0, PAL.coatMid);
  drawEllipsoid(fb, lHandX, lHandY, -1, 3.0, 2.8, 3.0, PAL.boots);

  // 3. Front leg (right leg, closer z)
  const rHipX = cx + 3;
  const rKneeX = rHipX + Math.sin(pose.rLegAng) * 16;
  const rKneeY = hipY - Math.cos(pose.rLegAng) * 16;
  const rFootX = rKneeX + Math.sin(pose.rLegAng - pose.rKneeBend) * 17;
  const rFootY = Math.max(4, rKneeY - Math.cos(pose.rLegAng - pose.rKneeBend) * 17);
  drawCapsule(fb, rHipX, hipY, 2, rKneeX, rKneeY, 3, 5.4, 4.5, PAL.pants);
  drawEllipsoid(fb, rKneeX + 1, rKneeY, 5.5, 3.6, 3.2, 3.2, PAL.armor);
  drawCapsule(fb, rKneeX, rKneeY, 3, rFootX, rFootY + 2, 4, 4.6, 4.2, PAL.boots, undefined, PAL.bootAccent);
  drawEllipsoid(fb, rFootX + 2.8, rFootY + 1.6, 5, 5.5, 2.8, 4.0, PAL.boots);

  // 4. Sculpted trench-coat lower skirt (layered around hips & thighs)
  drawCoatSkirt(fb, cx - 1, hipY + 5, 16 + pose.bobY * 0.4, 10.5, 15.5, pose.coatSway, 1.5, PAL.coatDark, PAL.coatTrim);

  // 5. Torso & chest armor / coat upper body
  drawEllipsoid(fb, cx, (hipY + torsoTopY) * 0.5 + 1, 2, 11.5, 15.5, 9.5, PAL.coatMid);
  // Broad sculpted shoulders (strong +Y top normals for R1 top-lighting!)
  drawEllipsoid(fb, cx - 7, torsoTopY - 1, 2.5, 6.2, 5.2, 6.0, PAL.armor, undefined, -0.25, 0.35);
  drawEllipsoid(fb, cx + 6, torsoTopY - 1, 5.5, 6.4, 5.2, 6.2, PAL.armor, undefined, 0.25, 0.35);

  // Cross-body leather strap & waist belt
  drawCapsule(fb, cx - 8, torsoTopY + 1, 9.2, cx + 8, hipY + 3, 9.6, 2.1, 2.1, PAL.leather);
  drawCapsule(fb, cx - 10, hipY + 3, 9.5, cx + 10, hipY + 3, 9.8, 2.3, 2.3, PAL.leather);
  // Glowing amber comms badge on shoulder/chest
  drawEllipsoid(fb, cx + 4, torsoTopY - 5, 10.8, 1.8, 1.6, 1.5, PAL.amberLed, {
    r: 235,
    g: 150,
    b: 40,
  });

  // 6. Upturned Noir trench-coat collar
  drawEllipsoid(fb, cx - 1, torsoTopY + 4, 4.5, 9.5, 4.8, 7.5, PAL.coatTrim, undefined, 0, 0.25);

  // 7. Head + Sculpted Cyber-Helmet / Hair + Glowing Cyan Visor (faces +X right!)
  drawEllipsoid(fb, cx + 1, headY - 1.5, 5.5, 6.5, 6.8, 6.8, PAL.skin);
  // Helmet / hood crown (strong +Y top normal, +X front, -X back)
  drawEllipsoid(fb, cx + 0.5, headY + 2.2, 6.2, 8.2, 7.2, 8.2, PAL.helmet, undefined, 0, 0.3);
  // Visor slit facing right (+X)
  const vEm: RGB = {
    r: PAL.visorEm.r * pose.visorPulse,
    g: PAL.visorEm.g * pose.visorPulse,
    b: PAL.visorEm.b * pose.visorPulse,
  };
  drawCapsule(fb, cx + 2.5, headY + 1.2, 12.2, cx + 8.2, headY + 0.6, 11.4, 1.7, 1.4, PAL.visorCol, vEm);

  // 8. Front arm (right arm holding electrified stun-baton)
  const rShX = cx + 5;
  const rShY = torsoTopY - 2;
  const rElbX = rShX + Math.sin(pose.rArmAng) * 12.5;
  const rElbY = rShY - Math.cos(pose.rArmAng) * 12.5;
  const rHandX = rElbX + Math.sin(pose.rArmAng + 0.55) * 11.5;
  const rHandY = rElbY - Math.cos(pose.rArmAng + 0.55) * 11.5;

  drawCapsule(fb, rShX, rShY, 6, rElbX, rElbY, 8, 4.5, 3.7, PAL.coatMid);
  drawCapsule(fb, rElbX, rElbY, 8, rHandX, rHandY, 10, 3.6, 3.1, PAL.coatMid);
  drawEllipsoid(fb, rHandX, rHandY, 11, 3.1, 3.0, 3.1, PAL.boots);

  // 9. Electrified Stun-Baton
  const bLen = pose.slashArc ? 23 : 18;
  const bTipX = rHandX + Math.cos(pose.batonAng) * bLen;
  const bTipY = rHandY + Math.sin(pose.batonAng) * bLen;
  const bMidX = rHandX + Math.cos(pose.batonAng) * 6;
  const bMidY = rHandY + Math.sin(pose.batonAng) * 6;
  drawCapsule(fb, rHandX, rHandY, 11.5, bMidX, bMidY, 12.0, 2.0, 1.9, PAL.batonHandle);
  const batonBoost = pose.slashArc ? 1.0 : 0.72;
  drawCapsule(fb, bMidX, bMidY, 12.0, bTipX, bTipY, 12.6, 1.9, 1.4, PAL.batonCore, {
    r: PAL.batonEm.r * batonBoost,
    g: PAL.batonEm.g * batonBoost,
    b: PAL.batonEm.b * batonBoost,
  });

  // 10. Optional Slash Plasma Arc
  if (pose.slashArc) {
    drawSlashArc(
      fb,
      cx + 10,
      torsoTopY - 8,
      10,
      pose.slashArc.radius,
      pose.slashArc.start,
      pose.slashArc.end,
      5.5,
      pose.slashArc.intensity
    );
  }

  return fb;
}

function buildIdlePose(i: number, count: number): Pose {
  const t = (i / count) * Math.PI * 2;
  return {
    bobY: Math.sin(t) * 1.1,
    leanX: 0,
    coatSway: -2.2 + Math.sin(t - 0.6) * 2.1,
    lLegAng: -0.14,
    rLegAng: 0.16,
    lKneeBend: 0.06,
    rKneeBend: 0.08,
    lArmAng: -0.22 + Math.sin(t) * 0.06,
    rArmAng: 0.25 - Math.sin(t) * 0.05,
    batonAng: -0.35 + Math.sin(t) * 0.05,
    visorPulse: 0.88 + 0.12 * Math.sin(t),
  };
}

function buildRunPose(i: number, count: number): Pose {
  const t = (i / count) * Math.PI * 2;
  const stride = Math.sin(t);
  return {
    bobY: Math.abs(Math.cos(t)) * 2.4 - 1.2,
    leanX: 3.5,
    coatSway: -9.5 - Math.sin(t * 2) * 2.5,
    lLegAng: -stride * 0.68,
    rLegAng: stride * 0.68,
    lKneeBend: Math.max(0.05, -Math.cos(t) * 0.65 + 0.25),
    rKneeBend: Math.max(0.05, Math.cos(t) * 0.65 + 0.25),
    lArmAng: stride * 0.62 - 0.1,
    rArmAng: -stride * 0.55 + 0.15,
    batonAng: -0.55 - stride * 0.25,
    visorPulse: 0.95,
  };
}

function buildSlashPose(i: number): Pose {
  // 6 crisp combat keyframes: windup -> launch -> impact peak -> wide arc -> follow-through -> recover
  const poses: Pose[] = [
    // 0: Wind-up
    {
      bobY: -1.5,
      leanX: -3.5,
      coatSway: -6.0,
      lLegAng: -0.35,
      rLegAng: 0.32,
      lKneeBend: 0.25,
      rKneeBend: 0.2,
      lArmAng: 0.45,
      rArmAng: -1.05,
      batonAng: 2.2,
      visorPulse: 1.0,
    },
    // 1: Snap forward + bright high arc
    {
      bobY: 0.5,
      leanX: 5.5,
      coatSway: -11.5,
      lLegAng: -0.45,
      rLegAng: 0.55,
      lKneeBend: 0.18,
      rKneeBend: 0.35,
      lArmAng: -0.55,
      rArmAng: 0.95,
      batonAng: 0.65,
      visorPulse: 1.0,
      slashArc: { start: -0.2, end: 1.35, intensity: 0.92, radius: 26 },
    },
    // 2: IMPACT PEAK — full blazing wide arc!
    {
      bobY: 0.0,
      leanX: 7.5,
      coatSway: -13.0,
      lLegAng: -0.52,
      rLegAng: 0.62,
      lKneeBend: 0.15,
      rKneeBend: 0.38,
      lArmAng: -0.68,
      rArmAng: 1.25,
      batonAng: -0.15,
      visorPulse: 1.0,
      slashArc: { start: -0.95, end: 1.15, intensity: 1.0, radius: 28 },
    },
    // 3: Lower sweeping trail
    {
      bobY: -0.8,
      leanX: 6.5,
      coatSway: -11.0,
      lLegAng: -0.45,
      rLegAng: 0.52,
      lKneeBend: 0.18,
      rKneeBend: 0.3,
      lArmAng: -0.5,
      rArmAng: 0.85,
      batonAng: -0.85,
      visorPulse: 1.0,
      slashArc: { start: -1.15, end: 0.25, intensity: 0.72, radius: 27 },
    },
    // 4: Follow-through settle
    {
      bobY: -0.5,
      leanX: 3.5,
      coatSway: -7.0,
      lLegAng: -0.3,
      rLegAng: 0.35,
      lKneeBend: 0.14,
      rKneeBend: 0.2,
      lArmAng: -0.32,
      rArmAng: 0.55,
      batonAng: -0.7,
      visorPulse: 0.94,
    },
    // 5: Recovery
    {
      bobY: 0.0,
      leanX: 1.0,
      coatSway: -3.5,
      lLegAng: -0.2,
      rLegAng: 0.2,
      lKneeBend: 0.08,
      rKneeBend: 0.1,
      lArmAng: -0.25,
      rArmAng: 0.32,
      batonAng: -0.42,
      visorPulse: 0.9,
    },
  ];
  return poses[clamp(i, 0, poses.length - 1)];
}

function blitFrame(
  dstCtx: CanvasRenderingContext2D,
  rgba: Uint8ClampedArray,
  col: number,
  row: number
): void {
  const imgData = new ImageData(new Uint8ClampedArray(rgba), FRAME_W, FRAME_H);
  dstCtx.putImageData(imgData, col * FRAME_W, row * FRAME_H);
}

function makeNearestTexture(canvas: HTMLCanvasElement, isColor: boolean): THREE.CanvasTexture {
  const tex = new THREE.CanvasTexture(canvas);
  tex.minFilter = THREE.NearestFilter;
  tex.magFilter = THREE.NearestFilter;
  tex.generateMipmaps = false;
  tex.wrapS = THREE.ClampToEdgeWrapping;
  tex.wrapT = THREE.ClampToEdgeWrapping;
  tex.colorSpace = isColor ? THREE.SRGBColorSpace : THREE.NoColorSpace;
  tex.needsUpdate = true;
  return tex;
}

export function createProceduralHeroAtlas(): HeroLoadedAssets {
  const atlasW = FRAME_W * COLS;
  const atlasH = FRAME_H * ROWS;

  const albedoCanvas = document.createElement('canvas');
  const normalCanvas = document.createElement('canvas');
  const emissionCanvas = document.createElement('canvas');
  for (const c of [albedoCanvas, normalCanvas, emissionCanvas]) {
    c.width = atlasW;
    c.height = atlasH;
  }

  const aCtx = albedoCanvas.getContext('2d')!;
  const nCtx = normalCanvas.getContext('2d')!;
  const eCtx = emissionCanvas.getContext('2d')!;

  // Fill neutral normal background & black emission
  nCtx.fillStyle = 'rgb(128,128,255)';
  nCtx.fillRect(0, 0, atlasW, atlasH);
  eCtx.fillStyle = 'rgb(0,0,0)';
  eCtx.fillRect(0, 0, atlasW, atlasH);

  // Row 0: Idle (6 frames)
  for (let i = 0; i < 6; i++) {
    const fb = renderHeroPose(buildIdlePose(i, 6));
    blitFrame(aCtx, fb.albedo, i, 0);
    blitFrame(nCtx, fb.normal, i, 0);
    blitFrame(eCtx, fb.emission, i, 0);
  }
  // Row 1: Run (8 frames)
  for (let i = 0; i < 8; i++) {
    const fb = renderHeroPose(buildRunPose(i, 8));
    blitFrame(aCtx, fb.albedo, i, 1);
    blitFrame(nCtx, fb.normal, i, 1);
    blitFrame(eCtx, fb.emission, i, 1);
  }
  // Row 2: Slash (6 frames)
  for (let i = 0; i < 6; i++) {
    const fb = renderHeroPose(buildSlashPose(i));
    blitFrame(aCtx, fb.albedo, i, 2);
    blitFrame(nCtx, fb.normal, i, 2);
    blitFrame(eCtx, fb.emission, i, 2);
  }

  const meta: HeroAtlasMetadata = {
    frameWidth: FRAME_W,
    frameHeight: FRAME_H,
    cols: COLS,
    rows: ROWS,
    normalConvention: 'opengl',
    // 96px frame at 48 tpm = 2.0m quad height (hero body occupies ~86px ≈ 1.79m)
    worldHeightM: FRAME_H / 48,
    texelDensityTpm: 48,
    clips: {
      idle: { row: 0, startCol: 0, frameCount: 6, fps: 8, loop: true },
      run: { row: 1, startCol: 0, frameCount: 8, fps: 12, loop: true },
      slash: { row: 2, startCol: 0, frameCount: 6, fps: 16, loop: false },
    },
  };

  return {
    albedo: makeNearestTexture(albedoCanvas, true),
    normal: makeNearestTexture(normalCanvas, false),
    emission: makeNearestTexture(emissionCanvas, true),
    meta,
    source: 'procedural_fallback',
  };
}
