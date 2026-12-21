import * as THREE from 'three';

export interface PixelPbrSet {
  albedo: THREE.CanvasTexture;
  normal: THREE.CanvasTexture;
  roughness: THREE.CanvasTexture;
  emission: THREE.CanvasTexture;
}

// Compact 5x7 crisp pixel bitmap font for cyberpunk signage
const FONT_5X7: Record<string, string[]> = {
  A: ['01110', '10001', '10001', '11111', '10001', '10001', '10001'],
  B: ['11110', '10001', '10001', '11110', '10001', '10001', '11110'],
  C: ['01111', '10000', '10000', '10000', '10000', '10000', '01111'],
  D: ['11110', '10001', '10001', '10001', '10001', '10001', '11110'],
  E: ['11111', '10000', '10000', '11110', '10000', '10000', '11111'],
  F: ['11111', '10000', '10000', '11110', '10000', '10000', '10000'],
  G: ['01111', '10000', '10000', '10111', '10001', '10001', '01111'],
  H: ['10001', '10001', '10001', '11111', '10001', '10001', '10001'],
  I: ['11111', '00100', '00100', '00100', '00100', '00100', '11111'],
  K: ['10001', '10010', '10100', '11000', '10100', '10010', '10001'],
  L: ['10000', '10000', '10000', '10000', '10000', '10000', '11111'],
  M: ['10001', '11011', '10101', '10101', '10001', '10001', '10001'],
  N: ['10001', '11001', '10101', '10011', '10001', '10001', '10001'],
  O: ['01110', '10001', '10001', '10001', '10001', '10001', '01110'],
  P: ['11110', '10001', '10001', '11110', '10000', '10000', '10000'],
  R: ['11110', '10001', '10001', '11110', '10100', '10010', '10001'],
  S: ['01111', '10000', '10000', '01110', '00001', '00001', '11110'],
  T: ['11111', '00100', '00100', '00100', '00100', '00100', '00100'],
  U: ['10001', '10001', '10001', '10001', '10001', '10001', '01110'],
  V: ['10001', '10001', '10001', '10001', '01010', '01010', '00100'],
  W: ['10001', '10001', '10001', '10101', '10101', '11011', '10001'],
  X: ['10001', '10001', '01010', '00100', '01010', '10001', '10001'],
  Y: ['10001', '10001', '01010', '00100', '00100', '00100', '00100'],
  Z: ['11111', '00001', '00010', '00100', '01000', '10000', '11111'],
  '0': ['01110', '10011', '10101', '10101', '11001', '10001', '01110'],
  '1': ['00100', '01100', '00100', '00100', '00100', '00100', '01110'],
  '2': ['01110', '10001', '00001', '00110', '01000', '10000', '11111'],
  '4': ['00010', '00110', '01010', '10010', '11111', '00010', '00010'],
  '7': ['11111', '00001', '00010', '00100', '01000', '01000', '01000'],
  '9': ['01110', '10001', '10001', '01111', '00001', '00001', '01110'],
  '-': ['00000', '00000', '00000', '11111', '00000', '00000', '00000'],
  '/': ['00001', '00010', '00010', '00100', '01000', '01000', '10000'],
  ' ': ['00000', '00000', '00000', '00000', '00000', '00000', '00000'],
};

// Crisp 9x9 pixel CJK glyphs for Neo-Noir vertical neon signs ("夜", "城", "酒", "光")
const CJK_9X9: Record<string, string[]> = {
  夜: [
    '000010000',
    '111111111',
    '001001000',
    '011011110',
    '101010010',
    '001001100',
    '001001100',
    '001010010',
    '001100001',
  ],
  城: [
    '010000100',
    '010111111',
    '111100100',
    '010111101',
    '010101101',
    '011101010',
    '110101010',
    '001000101',
    '010001011',
  ],
  酒: [
    '100111111',
    '010001010',
    '000111111',
    '100101011',
    '010110011',
    '000100001',
    '010111111',
    '100100001',
    '100111111',
  ],
  光: [
    '000010000',
    '010010010',
    '001010100',
    '111111111',
    '000101000',
    '000101000',
    '001001001',
    '010001001',
    '100000111',
  ],
};

function hash2(x: number, y: number): number {
  const s = Math.sin(x * 127.1 + y * 311.7) * 43758.5453123;
  return s - Math.floor(s);
}

function fbm2(x: number, y: number): number {
  let v = 0;
  let a = 0.5;
  let fx = x;
  let fy = y;
  for (let o = 0; o < 4; o++) {
    const ix = Math.floor(fx);
    const iy = Math.floor(fy);
    const ux = fx - ix;
    const uy = fy - iy;
    const sx = ux * ux * (3 - 2 * ux);
    const sy = uy * uy * (3 - 2 * uy);
    const n00 = hash2(ix, iy);
    const n10 = hash2(ix + 1, iy);
    const n01 = hash2(ix, iy + 1);
    const n11 = hash2(ix + 1, iy + 1);
    const nx0 = n00 + (n10 - n00) * sx;
    const nx1 = n01 + (n11 - n01) * sx;
    v += a * (nx0 + (nx1 - nx0) * sy);
    fx *= 2.03;
    fy *= 2.03;
    a *= 0.5;
  }
  return v;
}

export function drawPixelText(
  ctx: CanvasRenderingContext2D,
  text: string,
  x: number,
  y: number,
  scale: number,
  color: string
): void {
  ctx.fillStyle = color;
  let cx = x;
  for (const ch of text.toUpperCase()) {
    const glyph = FONT_5X7[ch] ?? FONT_5X7[' '];
    for (let gy = 0; gy < 7; gy++) {
      for (let gx = 0; gx < 5; gx++) {
        if (glyph[gy][gx] === '1') {
          ctx.fillRect(cx + gx * scale, y + gy * scale, scale, scale);
        }
      }
    }
    cx += 6 * scale;
  }
}

export function drawPixelCjk(
  ctx: CanvasRenderingContext2D,
  ch: string,
  x: number,
  y: number,
  scale: number,
  color: string
): void {
  const glyph = CJK_9X9[ch];
  if (!glyph) return;
  ctx.fillStyle = color;
  for (let gy = 0; gy < glyph.length; gy++) {
    for (let gx = 0; gx < glyph[gy].length; gx++) {
      if (glyph[gy][gx] === '1') {
        ctx.fillRect(x + gx * scale, y + gy * scale, scale, scale);
      }
    }
  }
}

function toNearestTex(
  canvas: HTMLCanvasElement,
  isColor: boolean,
  repeatX = 1,
  repeatY = 1
): THREE.CanvasTexture {
  const t = new THREE.CanvasTexture(canvas);
  t.minFilter = THREE.NearestFilter;
  t.magFilter = THREE.NearestFilter;
  t.generateMipmaps = false;
  t.wrapS = repeatX > 1 ? THREE.RepeatWrapping : THREE.ClampToEdgeWrapping;
  t.wrapT = repeatY > 1 ? THREE.RepeatWrapping : THREE.ClampToEdgeWrapping;
  if (repeatX > 1 || repeatY > 1) {
    t.repeat.set(repeatX, repeatY);
  }
  t.colorSpace = isColor ? THREE.SRGBColorSpace : THREE.NoColorSpace;
  t.needsUpdate = true;
  return t;
}

/**
 * Generates a height-derived OpenGL normal map canvas from an array of heights [0..1].
 */
function buildNormalCanvasFromHeight(w: number, h: number, height: Float32Array, strength = 2.6): HTMLCanvasElement {
  const c = document.createElement('canvas');
  c.width = w;
  c.height = h;
  const ctx = c.getContext('2d')!;
  const img = ctx.createImageData(w, h);
  for (let y = 0; y < h; y++) {
    for (let x = 0; x < w; x++) {
      const xm = (x - 1 + w) % w;
      const xp = (x + 1) % w;
      const ym = (y - 1 + h) % h;
      const yp = (y + 1) % h;
      const dx = (height[y * w + xp] - height[y * w + xm]) * strength;
      const dy = (height[yp * w + x] - height[ym * w + x]) * strength;
      let nx = -dx;
      let ny = dy;
      let nz = 1.0;
      const len = Math.hypot(nx, ny, nz) || 1;
      nx /= len;
      ny /= len;
      nz /= len;
      const o = (y * w + x) * 4;
      img.data[o + 0] = Math.round((nx * 0.5 + 0.5) * 255);
      img.data[o + 1] = Math.round((ny * 0.5 + 0.5) * 255);
      img.data[o + 2] = Math.round((nz * 0.5 + 0.5) * 255);
      img.data[o + 3] = 255;
    }
  }
  ctx.putImageData(img, 0, 0);
  return c;
}

/**
 * Gritty rain-soaked wet asphalt + domain-warped organic mirror puddles + weathered tar cracks
 * + subtle worn road markings (ZERO blocky brown rectangles!).
 */
export function createWetAsphaltTextures(): {
  albedo: THREE.CanvasTexture;
  normal: THREE.CanvasTexture;
  roughness: THREE.CanvasTexture;
} {
  const w = 256;
  const h = 256;

  const aCan = document.createElement('canvas');
  const rCan = document.createElement('canvas');
  aCan.width = rCan.width = w;
  aCan.height = rCan.height = h;

  const aCtx = aCan.getContext('2d')!;
  const rCtx = rCan.getContext('2d')!;
  const aImg = aCtx.createImageData(w, h);
  const rImg = rCtx.createImageData(w, h);
  const heights = new Float32Array(w * h);

  for (let y = 0; y < h; y++) {
    const v = y / h;
    for (let x = 0; x < w; x++) {
      const u = x / w;
      const grain = hash2(x, y);
      const micro = hash2(x * 3 + 11, y * 3 + 7);
      const patch = fbm2(u * 4.0, v * 4.0);

      // Domain-warped organic puddle elevation field (creates natural curved rainwater pools!)
      const warpX = fbm2(u * 3.0 + 1.3, v * 3.0 + 4.7) * 0.38;
      const warpY = fbm2(u * 3.0 + 8.2, v * 3.0 + 2.1) * 0.38;
      const puddleField = fbm2((u + warpX) * 3.6 + 5.1, (v + warpY) * 2.8 + 1.9);
      const detailEdge = fbm2(u * 12.0, v * 10.0) * 0.08;

      // Deep wet nocturnal tarmac (#101620 base with subtle aggregate pebble sparkle)
      let r = 15 + patch * 13 + grain * 10 + (micro > 0.88 ? 8 : 0);
      let g = 21 + patch * 15 + grain * 11 + (micro > 0.88 ? 10 : 0);
      let b = 30 + patch * 18 + grain * 13 + (micro > 0.88 ? 12 : 0);
      let heightVal = 0.5 + (grain - 0.5) * 0.22 + (patch - 0.5) * 0.14;

      // Fine tar-sealed asphalt cracks
      const crackA = Math.abs(fbm2(u * 10.0 + 2.4, v * 9.0 + 5.1) - 0.5);
      const crackB = Math.abs(fbm2(u * 16.0 + 9.2, v * 14.0 + 0.7) - 0.5);
      if (crackA < 0.011 || crackB < 0.007) {
        r *= 0.52;
        g *= 0.55;
        b *= 0.60;
        heightVal -= 0.28;
      }

      // Subtle weathered & broken pale asphalt lane line (thin, worn, rain-faded — NOT boxy brown blocks!)
      const isLineBand = v > 0.745 && v < 0.762;
      const dashCycle = (x + Math.floor(patch * 14)) % 96;
      if (isLineBand && dashCycle < 36) {
        const wear = Math.max(0, (patch - 0.32) * 0.75) * (0.45 + 0.55 * grain);
        r = r * (1 - wear) + 128 * wear;
        g = g * (1 - wear) + 114 * wear;
        b = b * (1 - wear) + 86 * wear;
      }

      // Subtle worn stone curb texture along road edge (v ~ 0.60..0.63)
      if (v > 0.59 && v < 0.625) {
        const stoneSeam = x % 32 === 0;
        r = stoneSeam ? 14 : 32 + grain * 10;
        g = stoneSeam ? 19 : 39 + grain * 12;
        b = stoneSeam ? 26 : 49 + grain * 13;
        heightVal = stoneSeam ? 0.22 : 0.74 + grain * 0.08;
      }

      // Sharp organic wet/dry puddle mask: glassy mirror puddles (0.04) vs rough wet asphalt (0.80)
      const rawPuddle = puddleField + detailEdge;
      // Smoothstep around 0.51..0.58 yields crisp, believable puddles (~42% area)
      const tPud = Math.min(1, Math.max(0, (rawPuddle - 0.495) / 0.075));
      const puddleFactor = tPud * tPud * (3 - 2 * tPud);

      const roughness = 0.80 - puddleFactor * 0.75; // 0.80 rough wet asphalt -> 0.05 mirror puddle
      if (puddleFactor > 0.25) {
        const darken = 1.0 - puddleFactor * 0.34;
        r *= darken;
        g *= darken * 1.03;
        b *= darken * 1.08;
        heightVal = heightVal * (1 - puddleFactor) + 0.48 * puddleFactor;
      }

      const o = (y * w + x) * 4;
      aImg.data[o + 0] = Math.min(255, Math.max(0, Math.round(r)));
      aImg.data[o + 1] = Math.min(255, Math.max(0, Math.round(g)));
      aImg.data[o + 2] = Math.min(255, Math.max(0, Math.round(b)));
      aImg.data[o + 3] = 255;

      rImg.data[o + 0] = Math.round(Math.min(1, Math.max(0, roughness)) * 255);
      rImg.data[o + 1] = Math.round(Math.min(1, Math.max(0, puddleFactor)) * 255);
      rImg.data[o + 2] = 0;
      rImg.data[o + 3] = 255;

      heights[y * w + x] = heightVal;
    }
  }

  aCtx.putImageData(aImg, 0, 0);
  rCtx.putImageData(rImg, 0, 0);
  const nCan = buildNormalCanvasFromHeight(w, h, heights, 3.2);

  return {
    albedo: toNearestTex(aCan, true, 5, 2),
    normal: toNearestTex(nCan, false, 5, 2),
    roughness: toNearestTex(rCan, false, 5, 2),
  };
}

/**
 * True 3D SYNTH-BAR Interior Back Wall: warm tungsten wood slats, glowing backlit bottle shelves,
 * retro pixel menu lightbox ("RAMEN // SYNTH // 24H") — visible with true parallax through 3D rain window!
 */
export function createSynthBarInteriorTextures(): PixelPbrSet {
  const w = 256;
  const h = 128;
  const aCan = document.createElement('canvas');
  const rCan = document.createElement('canvas');
  const eCan = document.createElement('canvas');
  aCan.width = rCan.width = eCan.width = w;
  aCan.height = rCan.height = eCan.height = h;

  const aCtx = aCan.getContext('2d')!;
  const rCtx = rCan.getContext('2d')!;
  const eCtx = eCan.getContext('2d')!;
  const heights = new Float32Array(w * h);

  // Cozy warm amber tungsten interior wall gradient
  const wallGrad = aCtx.createLinearGradient(0, 0, 0, h);
  wallGrad.addColorStop(0.0, '#4e2b18');
  wallGrad.addColorStop(0.45, '#7a421e');
  wallGrad.addColorStop(0.85, '#3b1e12');
  wallGrad.addColorStop(1.0, '#22120b');
  aCtx.fillStyle = wallGrad;
  aCtx.fillRect(0, 0, w, h);

  // Warm ambient interior glow in emission map so the recessed room radiates warm tungsten light!
  const emGrad = eCtx.createLinearGradient(0, 0, 0, h);
  emGrad.addColorStop(0.0, '#3e1e08');
  emGrad.addColorStop(0.45, '#8a4414');
  emGrad.addColorStop(0.82, '#421d08');
  emGrad.addColorStop(1.0, '#180a04');
  eCtx.fillStyle = emGrad;
  eCtx.fillRect(0, 0, w, h);

  rCtx.fillStyle = '#909090';
  rCtx.fillRect(0, 0, w, h);

  // Vertical wood slat paneling
  for (let x = 0; x < w; x += 6) {
    aCtx.fillStyle = 'rgba(24, 12, 8, 0.35)';
    aCtx.fillRect(x, 0, 1, h);
    for (let y = 0; y < h; y++) {
      heights[y * w + x] = 0.28;
    }
  }

  // Three illuminated backlit liquor bottle shelves on left/center (x = 14..148)
  const shelfYs = [36, 58, 80];
  const bottleColors = ['#ffaa38', '#ff5436', '#42e8c8', '#ffd266', '#e85284', '#ff8c28'];
  for (let si = 0; si < shelfYs.length; si++) {
    const sy = shelfYs[si];
    // Warm backlit shelf strip
    aCtx.fillStyle = '#ffb84d';
    aCtx.fillRect(14, sy - 16, 134, 15);
    eCtx.fillStyle = '#e88a24';
    eCtx.fillRect(14, sy - 16, 134, 15);
    // Dark wood shelf plank
    aCtx.fillStyle = '#24140d';
    aCtx.fillRect(12, sy, 138, 4);
    eCtx.fillStyle = '#120804';
    eCtx.fillRect(12, sy, 138, 4);

    // Silhouetted glowing glass bottles
    for (let bx = 18; bx < 142; bx += 7) {
      const rnd = hash2(bx, sy + si * 13);
      if (rnd < 0.22) continue;
      const bh = 8 + Math.floor(rnd * 6);
      const col = bottleColors[Math.floor(rnd * bottleColors.length) % bottleColors.length];
      aCtx.fillStyle = col;
      aCtx.fillRect(bx, sy - bh, 4, bh);
      aCtx.fillRect(bx + 1, sy - bh - 3, 2, 3);
      eCtx.fillStyle = col;
      eCtx.fillRect(bx + 1, sy - bh + 2, 2, Math.max(2, bh - 4));
    }
  }

  // Glowing retro diner menu lightbox on right side of interior wall (x = 162..242, y = 20..76)
  aCtx.fillStyle = '#1a1210';
  aCtx.fillRect(160, 18, 84, 60);
  aCtx.fillStyle = '#ffcb6b';
  aCtx.fillRect(164, 22, 76, 52);
  eCtx.fillStyle = '#ffaa38';
  eCtx.fillRect(164, 22, 76, 52);

  drawPixelText(aCtx, 'SYNTH', 172, 28, 1, '#30140a');
  drawPixelText(aCtx, 'NOODLE', 172, 42, 1, '#30140a');
  drawPixelText(aCtx, 'OPEN 24H', 172, 56, 1, '#7a2010');
  drawPixelText(eCtx, 'SYNTH', 172, 28, 1, '#4a1c08');
  drawPixelText(eCtx, 'NOODLE', 172, 42, 1, '#4a1c08');

  // Subtle glowing warm mirror reflection band along lower wall
  aCtx.fillStyle = '#2c1810';
  aCtx.fillRect(0, 90, w, 38);

  const nCan = buildNormalCanvasFromHeight(w, h, heights, 2.0);
  return {
    albedo: toNearestTex(aCan, true),
    normal: toNearestTex(nCan, false),
    roughness: toNearestTex(rCan, false),
    emission: toNearestTex(eCan, true),
  };
}

/**
 * Weathered Upper Building Facade & 2nd-Story Apartment Windows (dark industrial concrete + warm lit blinds)
 */
export function createUpperStoryTextures(seed: number): PixelPbrSet {
  const w = 192;
  const h = 128;
  const aCan = document.createElement('canvas');
  const rCan = document.createElement('canvas');
  const eCan = document.createElement('canvas');
  aCan.width = rCan.width = eCan.width = w;
  aCan.height = rCan.height = eCan.height = h;

  const aCtx = aCan.getContext('2d')!;
  const rCtx = rCan.getContext('2d')!;
  const eCtx = eCan.getContext('2d')!;
  const heights = new Float32Array(w * h);

  aCtx.fillStyle = '#18202c';
  aCtx.fillRect(0, 0, w, h);
  rCtx.fillStyle = '#bcbcbc';
  rCtx.fillRect(0, 0, w, h);
  eCtx.fillStyle = '#000000';
  eCtx.fillRect(0, 0, w, h);

  // Concrete panels + rain grime vertical drips
  for (let y = 0; y < h; y++) {
    for (let x = 0; x < w; x++) {
      const n = hash2(x + seed * 13, y + seed * 7);
      const streak = fbm2(x * 0.09 + seed, y * 0.02);
      const seam = x % 32 === 0 || y % 28 === 0;
      heights[y * w + x] = seam ? 0.22 : 0.56 + (n - 0.5) * 0.1;
      if (seam) {
        aCtx.fillStyle = '#0e141d';
        aCtx.fillRect(x, y, 1, 1);
      } else if (streak < 0.36) {
        aCtx.fillStyle = '#121822';
        aCtx.fillRect(x, y, 1, 1);
      } else if (n > 0.78) {
        aCtx.fillStyle = '#222d3d';
        aCtx.fillRect(x, y, 1, 1);
      }
    }
  }

  // Corrugated steel cornice along top edge
  aCtx.fillStyle = '#262428';
  aCtx.fillRect(0, 0, w, 12);
  aCtx.fillStyle = '#11161f';
  aCtx.fillRect(0, 12, w, 3);

  // Recessed 2nd-story apartment windows with partial warm/cool Venetian blinds
  for (let i = 0; i < 4; i++) {
    const wx = 16 + i * 44;
    const wy = 34;
    const ww = 28;
    const wh = 48;
    const litRnd = hash2(i * 19 + seed, seed * 7);
    aCtx.fillStyle = '#0c1118';
    aCtx.fillRect(wx - 2, wy - 2, ww + 4, wh + 4);

    if (litRnd > 0.42) {
      const isWarm = litRnd > 0.58;
      const baseCol = isWarm ? '#d47c2a' : '#2a7f8a';
      const emCol = isWarm ? '#a85a18' : '#185e68';
      aCtx.fillStyle = baseCol;
      aCtx.fillRect(wx, wy, ww, wh);
      eCtx.fillStyle = emCol;
      eCtx.fillRect(wx, wy, ww, wh);
      // Venetian blinds slats across top half
      aCtx.fillStyle = '#151b24';
      eCtx.fillStyle = '#000000';
      for (let by = wy; by < wy + 24; by += 4) {
        aCtx.fillRect(wx, by, ww, 2);
        eCtx.fillRect(wx, by, ww, 2);
      }
      // Subtle silhouette of apartment curtain/plant
      aCtx.fillStyle = '#1c1414';
      aCtx.fillRect(wx + ww - 8, wy + 24, 8, wh - 24);
      eCtx.fillStyle = '#0c0806';
      eCtx.fillRect(wx + ww - 8, wy + 24, 8, wh - 24);
    } else {
      aCtx.fillStyle = '#121b28';
      aCtx.fillRect(wx, wy, ww, wh);
      rCtx.fillStyle = '#202020';
      rCtx.fillRect(wx, wy, ww, wh);
    }
    // Window mullion & sill
    aCtx.fillStyle = '#19222e';
    aCtx.fillRect(wx + ww / 2 - 1, wy, 2, wh);
    aCtx.fillRect(wx - 4, wy + wh + 1, ww + 8, 4);
  }

  const nCan = buildNormalCanvasFromHeight(w, h, heights, 2.5);
  return {
    albedo: toNearestTex(aCan, true),
    normal: toNearestTex(nCan, false),
    roughness: toNearestTex(rCan, false),
    emission: toNearestTex(eCan, true),
  };
}

/**
 * Damp Brick-and-Concrete Side Alley Wall (for the deep backlit canyon at x = +1.7 .. +3.9, z = -1.8 .. -11.5)
 */
export function createAlleyWallTextures(): PixelPbrSet {
  const w = 256;
  const h = 128;
  const aCan = document.createElement('canvas');
  const rCan = document.createElement('canvas');
  const eCan = document.createElement('canvas');
  aCan.width = rCan.width = eCan.width = w;
  aCan.height = rCan.height = eCan.height = h;

  const aCtx = aCan.getContext('2d')!;
  const rCtx = rCan.getContext('2d')!;
  const eCtx = eCan.getContext('2d')!;
  const heights = new Float32Array(w * h);

  aCtx.fillStyle = '#19222e';
  aCtx.fillRect(0, 0, w, h);
  rCtx.fillStyle = '#686868'; // wet glossy brick!
  rCtx.fillRect(0, 0, w, h);
  eCtx.fillStyle = '#000000';
  eCtx.fillRect(0, 0, w, h);

  for (let y = 0; y < h; y++) {
    const row = Math.floor(y / 8);
    const xOff = (row & 1) * 10;
    for (let x = 0; x < w; x++) {
      const mortar = y % 8 === 0 || (x + xOff) % 20 === 0;
      const n = hash2(x, y);
      const damp = fbm2(x * 0.06, y * 0.04);
      heights[y * w + x] = mortar ? 0.18 : 0.65 + (n - 0.5) * 0.14;
      if (mortar) {
        aCtx.fillStyle = '#0e141d';
        aCtx.fillRect(x, y, 1, 1);
      } else if (damp < 0.44) {
        aCtx.fillStyle = '#141d29';
        aCtx.fillRect(x, y, 1, 1);
      } else if (n > 0.72) {
        aCtx.fillStyle = '#253142';
        aCtx.fillRect(x, y, 1, 1);
      }
    }
  }

  // Horizontal rusty conduit pipes + small security intercom red LED + grated service doors
  aCtx.fillStyle = '#2e2624';
  aCtx.fillRect(0, 22, w, 4);
  aCtx.fillRect(0, 30, w, 3);
  aCtx.fillStyle = '#0d131b';
  aCtx.fillRect(72, 66, 36, 62);
  aCtx.fillRect(178, 72, 32, 56);
  // Subtle green/red alley security status LEDs
  aCtx.fillStyle = '#ff3858';
  aCtx.fillRect(112, 84, 3, 3);
  eCtx.fillStyle = '#ff2848';
  eCtx.fillRect(112, 84, 3, 3);
  aCtx.fillStyle = '#32e6e2';
  aCtx.fillRect(172, 88, 3, 3);
  eCtx.fillStyle = '#28d8d4';
  eCtx.fillRect(172, 88, 3, 3);

  const nCan = buildNormalCanvasFromHeight(w, h, heights, 3.0);
  return {
    albedo: toNearestTex(aCan, true, 2, 1),
    normal: toNearestTex(nCan, false, 2, 1),
    roughness: toNearestTex(rCan, false, 2, 1),
    emission: toNearestTex(eCan, true, 2, 1),
  };
}

/**
 * Vertical Glowing Pixel-Kanji Neon Sign ("夜 城 09") hung deep inside the backlit side alley!
 */
export function createAlleyNeonSignTexture(): {
  albedo: THREE.CanvasTexture;
  emission: THREE.CanvasTexture;
} {
  const w = 48;
  const h = 144;
  const aCan = document.createElement('canvas');
  const eCan = document.createElement('canvas');
  aCan.width = eCan.width = w;
  aCan.height = eCan.height = h;
  const aCtx = aCan.getContext('2d')!;
  const eCtx = eCan.getContext('2d')!;

  aCtx.fillStyle = '#0e1520';
  aCtx.fillRect(0, 0, w, h);
  eCtx.fillStyle = '#000000';
  eCtx.fillRect(0, 0, w, h);

  // Double neon tube border (electric cyan outer, warm magenta corner accents)
  aCtx.strokeStyle = '#3ef5f0';
  aCtx.lineWidth = 2;
  aCtx.strokeRect(3, 3, w - 6, h - 6);
  eCtx.strokeStyle = '#28e4e0';
  eCtx.lineWidth = 2;
  eCtx.strokeRect(3, 3, w - 6, h - 6);

  // Vertical Kanji: 夜 (y=14), 城 (y=54), 09 (y=102)
  drawPixelCjk(aCtx, '夜', 10, 14, 3, '#ff5ca8');
  drawPixelCjk(eCtx, '夜', 10, 14, 3, '#ff3490');

  drawPixelCjk(aCtx, '城', 10, 54, 3, '#ff5ca8');
  drawPixelCjk(eCtx, '城', 10, 54, 3, '#ff3490');

  // Horizontal divider bar
  aCtx.fillStyle = '#3ef5f0';
  aCtx.fillRect(10, 92, w - 20, 2);
  eCtx.fillStyle = '#2ce8e4';
  eCtx.fillRect(10, 92, w - 20, 2);

  drawPixelText(aCtx, '09', 12, 104, 2, '#62faf5');
  drawPixelText(eCtx, '09', 12, 104, 2, '#34ebe6');

  return {
    albedo: toNearestTex(aCan, true),
    emission: toNearestTex(eCan, true),
  };
}

/**
 * Protruding horizontal "SYNTH-BAR" neon sign panel mounted on 3D steel brackets
 */
export function createSynthBarSignTexture(): {
  albedo: THREE.CanvasTexture;
  emission: THREE.CanvasTexture;
} {
  const w = 160;
  const h = 40;
  const aCan = document.createElement('canvas');
  const eCan = document.createElement('canvas');
  aCan.width = eCan.width = w;
  aCan.height = eCan.height = h;
  const aCtx = aCan.getContext('2d')!;
  const eCtx = eCan.getContext('2d')!;

  aCtx.fillStyle = '#0e141e';
  aCtx.fillRect(0, 0, w, h);
  eCtx.fillStyle = '#000000';
  eCtx.fillRect(0, 0, w, h);

  // Crisp cyan neon border tube
  aCtx.strokeStyle = '#40f6f0';
  aCtx.lineWidth = 2;
  aCtx.strokeRect(3, 3, w - 6, h - 6);
  eCtx.strokeStyle = '#28e6e0';
  eCtx.lineWidth = 2;
  eCtx.strokeRect(3, 3, w - 6, h - 6);

  // Coral-magenta glowing neon lettering
  drawPixelText(aCtx, 'SYNTH-BAR', 26, 13, 2, '#ff68a8');
  drawPixelText(eCtx, 'SYNTH-BAR', 26, 13, 2, '#ff3a8e');

  return {
    albedo: toNearestTex(aCan, true),
    emission: toNearestTex(eCan, true),
  };
}

/**
 * Vertical "24H / 酒" projecting blade neon sign mounted on building corner
 */
export function createVerticalBladeSignTexture(): {
  albedo: THREE.CanvasTexture;
  emission: THREE.CanvasTexture;
} {
  const w = 36;
  const h = 96;
  const aCan = document.createElement('canvas');
  const eCan = document.createElement('canvas');
  aCan.width = eCan.width = w;
  aCan.height = eCan.height = h;
  const aCtx = aCan.getContext('2d')!;
  const eCtx = eCan.getContext('2d')!;

  aCtx.fillStyle = '#111824';
  aCtx.fillRect(0, 0, w, h);
  eCtx.fillStyle = '#000000';
  eCtx.fillRect(0, 0, w, h);

  aCtx.strokeStyle = '#f5a838';
  aCtx.lineWidth = 2;
  aCtx.strokeRect(2, 2, w - 4, h - 4);
  eCtx.strokeStyle = '#ea9220';
  eCtx.lineWidth = 2;
  eCtx.strokeRect(2, 2, w - 4, h - 4);

  drawPixelCjk(aCtx, '酒', 9, 12, 2, '#62faf5');
  drawPixelCjk(eCtx, '酒', 9, 12, 2, '#34ebe6');

  drawPixelCjk(aCtx, '光', 9, 38, 2, '#62faf5');
  drawPixelCjk(eCtx, '光', 9, 38, 2, '#34ebe6');

  drawPixelText(aCtx, '24H', 9, 68, 1, '#ffbe54');
  drawPixelText(eCtx, '24H', 9, 68, 1, '#f4a236');

  return {
    albedo: toNearestTex(aCan, true),
    emission: toNearestTex(eCan, true),
  };
}

/**
 * Facade A: Left Station Building ("SECTOR 09") — weathered brutalist concrete + departure board
 */
export function createSector09StationTextures(): PixelPbrSet {
  const w = 256;
  const h = 192;
  const aCan = document.createElement('canvas');
  const rCan = document.createElement('canvas');
  const eCan = document.createElement('canvas');
  aCan.width = rCan.width = eCan.width = w;
  aCan.height = rCan.height = eCan.height = h;

  const aCtx = aCan.getContext('2d')!;
  const rCtx = rCan.getContext('2d')!;
  const eCtx = eCan.getContext('2d')!;
  const heights = new Float32Array(w * h);

  aCtx.fillStyle = '#1c2430';
  aCtx.fillRect(0, 0, w, h);
  rCtx.fillStyle = '#c4c4c4';
  rCtx.fillRect(0, 0, w, h);
  eCtx.fillStyle = '#000000';
  eCtx.fillRect(0, 0, w, h);

  for (let y = 0; y < h; y++) {
    for (let x = 0; x < w; x++) {
      const rib = (x % 8) < 2;
      const n = hash2(x, y);
      heights[y * w + x] = rib ? 0.72 : 0.42 + (n - 0.5) * 0.12;
      if (rib) {
        aCtx.fillStyle = '#253040';
        aCtx.fillRect(x, y, 1, 1);
      } else if (n > 0.78) {
        aCtx.fillStyle = '#151c26';
        aCtx.fillRect(x, y, 1, 1);
      }
    }
  }

  for (const cx of [6, 118, 234]) {
    aCtx.fillStyle = '#242c38';
    aCtx.fillRect(cx, 0, 16, h);
    aCtx.fillStyle = '#131922';
    aCtx.fillRect(cx + 14, 0, 2, h);
    aCtx.fillStyle = '#364252';
    aCtx.fillRect(cx, 0, 2, h);
  }

  // Station Banner Sign: "SECTOR 09"
  aCtx.fillStyle = '#0e141e';
  aCtx.fillRect(28, 22, 200, 34);
  aCtx.fillStyle = '#e5982e';
  aCtx.fillRect(28, 22, 200, 2);
  aCtx.fillRect(28, 54, 200, 2);
  eCtx.fillStyle = '#c4781c';
  eCtx.fillRect(28, 22, 200, 2);

  drawPixelText(aCtx, 'SECTOR 09', 48, 32, 2, '#5cf2ee');
  drawPixelText(eCtx, 'SECTOR 09', 48, 32, 2, '#28dad4');

  // Departure display board
  aCtx.fillStyle = '#0c1118';
  aCtx.fillRect(34, 70, 76, 40);
  rCtx.fillStyle = '#262626';
  rCtx.fillRect(34, 70, 76, 40);
  drawPixelText(aCtx, 'LINE A  02M', 40, 78, 1, '#f4a83a');
  drawPixelText(eCtx, 'LINE A  02M', 40, 78, 1, '#dc8a20');
  drawPixelText(aCtx, 'LOOP 4  07M', 40, 92, 1, '#4ae0dc');
  drawPixelText(eCtx, 'LOOP 4  07M', 40, 92, 1, '#24c4c0');

  // Recessed cool fluorescent transit archway
  aCtx.fillStyle = '#101620';
  aCtx.fillRect(142, 76, 84, 114);
  const corrGrad = aCtx.createLinearGradient(0, 78, 0, 188);
  corrGrad.addColorStop(0, '#447a88');
  corrGrad.addColorStop(0.35, '#1e3642');
  corrGrad.addColorStop(1, '#101822');
  aCtx.fillStyle = corrGrad;
  aCtx.fillRect(146, 80, 76, 108);
  aCtx.fillStyle = '#c6f8ff';
  aCtx.fillRect(156, 84, 56, 4);
  eCtx.fillStyle = '#78ecea';
  eCtx.fillRect(156, 84, 56, 4);
  eCtx.fillStyle = '#163c44';
  eCtx.fillRect(146, 88, 76, 36);

  const nCan = buildNormalCanvasFromHeight(w, h, heights, 2.6);
  return {
    albedo: toNearestTex(aCan, true),
    normal: toNearestTex(nCan, false),
    roughness: toNearestTex(rCan, false),
    emission: toNearestTex(eCan, true),
  };
}

/**
 * Facade C: Right Building ("DATA HUB // 09") + Recessed CRT Terminal + Masonry + Conduit
 */
export function createTerminalWallTextures(): PixelPbrSet {
  const w = 256;
  const h = 192;
  const aCan = document.createElement('canvas');
  const rCan = document.createElement('canvas');
  const eCan = document.createElement('canvas');
  aCan.width = rCan.width = eCan.width = w;
  aCan.height = rCan.height = eCan.height = h;

  const aCtx = aCan.getContext('2d')!;
  const rCtx = rCan.getContext('2d')!;
  const eCtx = eCan.getContext('2d')!;
  const heights = new Float32Array(w * h);

  aCtx.fillStyle = '#1c2430';
  aCtx.fillRect(0, 0, w, h);
  rCtx.fillStyle = '#b4b4b4';
  rCtx.fillRect(0, 0, w, h);
  eCtx.fillStyle = '#000000';
  eCtx.fillRect(0, 0, w, h);

  for (let y = 0; y < h; y++) {
    const row = Math.floor(y / 10);
    const xOff = (row & 1) * 14;
    for (let x = 0; x < w; x++) {
      const mortar = y % 10 === 0 || (x + xOff) % 28 === 0;
      const n = hash2(x, y);
      heights[y * w + x] = mortar ? 0.2 : 0.62 + (n - 0.5) * 0.12;
      if (mortar) {
        aCtx.fillStyle = '#111822';
        aCtx.fillRect(x, y, 1, 1);
      } else if (n > 0.72) {
        aCtx.fillStyle = '#283342';
        aCtx.fillRect(x, y, 1, 1);
      }
    }
  }

  // Upper illuminated "DATA HUB / 09" header fascia
  aCtx.fillStyle = '#101620';
  aCtx.fillRect(28, 22, 132, 26);
  aCtx.strokeStyle = '#32e6e2';
  aCtx.lineWidth = 1;
  aCtx.strokeRect(30, 24, 128, 22);
  eCtx.strokeStyle = '#20ccc8';
  eCtx.strokeRect(30, 24, 128, 22);
  drawPixelText(aCtx, 'DATA HUB 09', 38, 31, 1, '#f4b044');
  drawPixelText(eCtx, 'DATA HUB 09', 38, 31, 1, '#e69422');

  // CRT Data Terminal Alcove (x = 34..104, y = 74..184)
  aCtx.fillStyle = '#0e141d';
  aCtx.fillRect(32, 72, 74, 114);
  aCtx.fillStyle = '#283444';
  aCtx.fillRect(38, 78, 62, 102);
  aCtx.fillStyle = '#2ce8e4';
  aCtx.fillRect(44, 88, 50, 36);
  eCtx.fillStyle = '#20d6d2';
  eCtx.fillRect(44, 88, 50, 36);
  rCtx.fillStyle = '#161616';
  rCtx.fillRect(44, 88, 50, 36);
  for (let y = 90; y < 122; y += 3) {
    aCtx.fillStyle = '#117478';
    aCtx.fillRect(46, y, 46, 1);
    eCtx.fillStyle = '#0d5e62';
    eCtx.fillRect(46, y, 46, 1);
  }
  drawPixelText(aCtx, 'SYS 09', 50, 98, 1, '#ecffff');
  drawPixelText(eCtx, 'SYS 09', 50, 98, 1, '#c8ffff');
  aCtx.fillStyle = '#f4a236';
  eCtx.fillStyle = '#f4a236';
  aCtx.fillRect(46, 134, 8, 4);
  eCtx.fillRect(46, 134, 8, 4);
  aCtx.fillStyle = '#ff4274';
  eCtx.fillStyle = '#ff4274';
  aCtx.fillRect(58, 134, 8, 4);
  eCtx.fillRect(58, 134, 8, 4);

  // Heavy ventilation duct louvers on right
  aCtx.fillStyle = '#121822';
  aCtx.fillRect(142, 56, 84, 72);
  for (let y = 62; y < 122; y += 6) {
    aCtx.fillStyle = '#273240';
    aCtx.fillRect(148, y, 72, 2);
  }

  const nCan = buildNormalCanvasFromHeight(w, h, heights, 2.8);
  return {
    albedo: toNearestTex(aCan, true),
    normal: toNearestTex(nCan, false),
    roughness: toNearestTex(rCan, false),
    emission: toNearestTex(eCan, true),
  };
}

/**
 * Cyber Vending Machine Bank texture (glowing cyan/magenta/amber drink rows & touch display)
 */
export function createVendingMachineTexture(variant: number): {
  albedo: THREE.CanvasTexture;
  emission: THREE.CanvasTexture;
} {
  const w = 48;
  const h = 84;
  const aCan = document.createElement('canvas');
  const eCan = document.createElement('canvas');
  aCan.width = eCan.width = w;
  aCan.height = eCan.height = h;
  const aCtx = aCan.getContext('2d')!;
  const eCtx = eCan.getContext('2d')!;

  aCtx.fillStyle = variant === 0 ? '#1b2636' : '#261c2c';
  aCtx.fillRect(0, 0, w, h);
  eCtx.fillStyle = '#000000';
  eCtx.fillRect(0, 0, w, h);

  // Glowing top header banner
  const headCol = variant === 0 ? '#3ef0ec' : '#ff5696';
  aCtx.fillStyle = headCol;
  aCtx.fillRect(4, 4, w - 8, 10);
  eCtx.fillStyle = headCol;
  eCtx.fillRect(4, 4, w - 8, 10);

  // Illuminated product display window (3 rows of tiny glowing cans)
  aCtx.fillStyle = '#0d1822';
  aCtx.fillRect(4, 18, w - 8, 38);
  eCtx.fillStyle = variant === 0 ? '#143844' : '#3a1428';
  eCtx.fillRect(4, 18, w - 8, 38);

  const canPalette = ['#42f4ee', '#ff5ca8', '#ffb844', '#a8f8ff', '#ff4866'];
  for (let row = 0; row < 3; row++) {
    const ry = 22 + row * 11;
    for (let col = 0; col < 5; col++) {
      const cx = 7 + col * 7;
      const c = canPalette[(row * 3 + col + variant * 2) % canPalette.length];
      aCtx.fillStyle = c;
      aCtx.fillRect(cx, ry, 5, 7);
      eCtx.fillStyle = c;
      eCtx.fillRect(cx + 1, ry + 1, 3, 5);
    }
  }

  // Dispense slot + glowing keypad
  aCtx.fillStyle = '#0a0f16';
  aCtx.fillRect(6, 62, 24, 14);
  aCtx.fillStyle = '#ffb844';
  aCtx.fillRect(34, 62, 8, 6);
  eCtx.fillStyle = '#f4a236';
  eCtx.fillRect(34, 62, 8, 6);

  return {
    albedo: toNearestTex(aCan, true),
    emission: toNearestTex(eCan, true),
  };
}

/**
 * Monumental Blade Runner / The Last Night Megastructure Facade (128x256):
 * Fine high-density HORIZONTAL micro-window bands, mechanical glowing service floors,
 * vertical concrete ribs & diagonal exoskeleton steel trusses — ZERO chunky polka-dots!
 */
export function createSkyscraperTextures(seed: number): {
  albedo: THREE.CanvasTexture;
  emission: THREE.CanvasTexture;
} {
  const w = 128;
  const h = 256;
  const aCan = document.createElement('canvas');
  const eCan = document.createElement('canvas');
  aCan.width = eCan.width = w;
  aCan.height = eCan.height = h;

  const aCtx = aCan.getContext('2d')!;
  const eCtx = eCan.getContext('2d')!;

  // Deep petrol-indigo brutalist concrete monolith
  const bodyGrad = aCtx.createLinearGradient(0, 0, 0, h);
  bodyGrad.addColorStop(0.0, '#0a1220');
  bodyGrad.addColorStop(0.55, '#0f1a2b');
  bodyGrad.addColorStop(1.0, '#16253a');
  aCtx.fillStyle = bodyGrad;
  aCtx.fillRect(0, 0, w, h);

  eCtx.fillStyle = '#000000';
  eCtx.fillRect(0, 0, w, h);

  // Subtle horizontal concrete floor slab shadow grooves
  for (let y = 0; y < h; y += 6) {
    aCtx.fillStyle = '#080e18';
    aCtx.fillRect(0, y, w, 1);
  }

  // Fine high-density horizontal micro-window light strips (1-2px tall, grouped into coherent office floors!)
  for (let y = 14; y < h - 12; y += 5) {
    const floorSeed = hash2(seed * 23, y);
    // Mechanical service deck band every ~35px (continuous thin cyan/amber strip)
    if ((y + seed * 7) % 35 === 0) {
      const warmDeck = hash2(seed, y * 3) > 0.52;
      const col = warmDeck ? '#c47b2a' : '#268e9a';
      const em = warmDeck ? '#9e5c18' : '#1b7684';
      aCtx.fillStyle = col;
      aCtx.fillRect(6, y, w - 12, 2);
      eCtx.fillStyle = em;
      eCtx.fillRect(6, y, w - 12, 2);
      continue;
    }

    // Active office floor probability (~48% of floors have lit horizontal micro-strips)
    if (floorSeed < 0.44) continue;
    const floorWarm = hash2(seed * 11, y * 2) > 0.46;

    // 2 to 5 slender horizontal window ribbons across the floor
    for (let x = 6; x < w - 10; x += 4) {
      const cellR = hash2(x * 7 + seed * 19, y * 13);
      if (cellR > 0.62) {
        const span = cellR > 0.88 ? 8 : cellR > 0.74 ? 5 : 3;
        const bright = cellR > 0.84;
        const col = floorWarm
          ? bright ? '#f0aa4c' : '#b87630'
          : bright ? '#62e0e8' : '#2b8698';
        const em = floorWarm
          ? bright ? '#d88c30' : '#8a5018'
          : bright ? '#48ccd8' : '#1e6e80';
        aCtx.fillStyle = col;
        aCtx.fillRect(x, y, Math.min(span, w - 6 - x), 1);
        eCtx.fillStyle = em;
        eCtx.fillRect(x, y, Math.min(span, w - 6 - x), 1);
        x += span + 1;
      }
    }
  }

  // Heavy vertical brutalist concrete structural ribs (mask over windows for true architectural depth!)
  const ribSpacing = seed % 2 === 0 ? 16 : 20;
  for (let x = 0; x < w; x += ribSpacing) {
    aCtx.fillStyle = '#0c1524';
    aCtx.fillRect(x, 0, 3, h);
    aCtx.fillStyle = '#172538';
    aCtx.fillRect(x + 3, 0, 1, h);
    eCtx.fillStyle = '#000000';
    eCtx.fillRect(x, 0, 4, h);
  }

  // Giant diagonal exoskeleton X-bracing trusses across megastructure facade!
  aCtx.strokeStyle = '#09111c';
  aCtx.lineWidth = 3;
  eCtx.strokeStyle = '#000000';
  eCtx.lineWidth = 3;
  const bayH = 64;
  for (let by = 16; by < h - bayH; by += bayH) {
    aCtx.beginPath();
    aCtx.moveTo(4, by);
    aCtx.lineTo(w - 4, by + bayH);
    aCtx.moveTo(w - 4, by);
    aCtx.lineTo(4, by + bayH);
    aCtx.stroke();

    eCtx.beginPath();
    eCtx.moveTo(4, by);
    eCtx.lineTo(w - 4, by + bayH);
    eCtx.moveTo(w - 4, by);
    eCtx.lineTo(4, by + bayH);
    eCtx.stroke();
  }

  // Subtle horizontal parapet crown trim
  aCtx.fillStyle = '#1c2c42';
  aCtx.fillRect(0, 0, w, 4);

  return {
    albedo: toNearestTex(aCan, true),
    emission: toNearestTex(eCan, true),
  };
}

/**
 * Giant distant misty holographic skyscraper billboard ("NEXUS // 夜城 // 09" + cyber emblem + scanlines)
 */
export function createHoloBillboardTexture(): THREE.CanvasTexture {
  const w = 160;
  const h = 96;
  const c = document.createElement('canvas');
  c.width = w;
  c.height = h;
  const ctx = c.getContext('2d')!;

  const bg = ctx.createLinearGradient(0, 0, 0, h);
  bg.addColorStop(0, '#072230');
  bg.addColorStop(0.5, '#0b3242');
  bg.addColorStop(1, '#121c34');
  ctx.fillStyle = bg;
  ctx.fillRect(0, 0, w, h);

  // Glowing cyber border
  ctx.strokeStyle = '#40f2ec';
  ctx.lineWidth = 2;
  ctx.strokeRect(3, 3, w - 6, h - 6);

  // Geometric Blade-Runner pyramid / eye totem on left
  ctx.strokeStyle = '#ff5498';
  ctx.lineWidth = 2;
  ctx.beginPath();
  ctx.moveTo(32, 16);
  ctx.lineTo(54, 58);
  ctx.lineTo(10, 58);
  ctx.closePath();
  ctx.stroke();
  ctx.fillStyle = '#4ef8f2';
  ctx.fillRect(28, 36, 8, 8);

  // Crisp glowing typography & vertical Kanji
  drawPixelText(ctx, 'NEXUS', 64, 18, 2, '#58faf4');
  drawPixelCjk(ctx, '夜', 132, 14, 2, '#ff60a4');
  drawPixelCjk(ctx, '城', 132, 40, 2, '#ff60a4');
  drawPixelText(ctx, 'CORP // 09', 64, 42, 1, '#f6b244');
  drawPixelText(ctx, 'FUTURE IS NOW', 16, 72, 1, '#6ce6e8');

  // Horizontal holographic CRT scanlines
  ctx.fillStyle = 'rgba(4, 12, 20, 0.32)';
  for (let y = 0; y < h; y += 3) {
    ctx.fillRect(0, y, w, 1);
  }

  return toNearestTex(c, true);
}
