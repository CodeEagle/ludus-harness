import * as THREE from 'three';
import { AnimClipDef, HeroAnim, HeroAtlasMetadata, HeroLoadedAssets } from '../types';
import { createProceduralHeroAtlas } from './ProceduralHeroAtlas';

function loadImage(url: string): Promise<HTMLImageElement> {
  return new Promise((resolve, reject) => {
    const img = new Image();
    img.crossOrigin = 'anonymous';
    img.onload = () => resolve(img);
    img.onerror = (err) => reject(err);
    img.src = url;
  });
}

function textureFromImage(img: HTMLImageElement, isColor: boolean): THREE.Texture {
  const tex = new THREE.Texture(img);
  tex.minFilter = THREE.NearestFilter;
  tex.magFilter = THREE.NearestFilter;
  tex.generateMipmaps = false;
  tex.wrapS = THREE.ClampToEdgeWrapping;
  tex.wrapT = THREE.ClampToEdgeWrapping;
  tex.colorSpace = isColor ? THREE.SRGBColorSpace : THREE.NoColorSpace;
  tex.needsUpdate = true;
  return tex;
}

function parseClip(
  raw: Record<string, unknown> | undefined,
  fallback: AnimClipDef
): AnimClipDef {
  if (!raw) return fallback;
  const row = Number(raw.row ?? raw.rowIndex ?? fallback.row);
  const startCol = Number(raw.startCol ?? raw.start_col ?? raw.col ?? 0);
  const frameCount = Number(raw.frameCount ?? raw.frame_count ?? raw.frames ?? raw.count ?? fallback.frameCount);
  const fps = Number(raw.fps ?? fallback.fps);
  const loop = raw.loop !== undefined ? Boolean(raw.loop) : fallback.loop;
  return {
    row: Number.isFinite(row) ? row : fallback.row,
    startCol: Number.isFinite(startCol) ? startCol : fallback.startCol,
    frameCount: Number.isFinite(frameCount) && frameCount > 0 ? frameCount : fallback.frameCount,
    fps: Number.isFinite(fps) && fps > 0 ? fps : fallback.fps,
    loop,
  };
}

/**
 * Attempts to dynamically load Blender-baked multi-channel sprite sheets from `/assets/hero_*`.
 * Gracefully falls back to the built-in 3D-rasterized procedural pixel atlas when Track A
 * outputs are not yet present.
 */
export async function loadHeroAssets(): Promise<HeroLoadedAssets> {
  const basePath = './assets';
  try {
    const resp = await fetch(`${basePath}/hero_atlas.json`, { cache: 'no-store' });
    if (!resp.ok) {
      throw new Error(`hero_atlas.json HTTP ${resp.status}`);
    }
    const json = (await resp.json()) as Record<string, unknown>;

    const [albedoImg, normalImg, emissionImg] = await Promise.all([
      loadImage(`${basePath}/hero_albedo.png`),
      loadImage(`${basePath}/hero_normal.png`),
      loadImage(`${basePath}/hero_emission.png`),
    ]);

    const frameWidth = Number(json.cell_w ?? json.frame_width ?? json.frameWidth ?? json.cell_width ?? 96);
    const frameHeight = Number(json.cell_h ?? json.frame_height ?? json.frameHeight ?? json.cell_height ?? 96);
    const cols = Number(json.cols ?? json.columns ?? Math.max(1, Math.round(albedoImg.width / frameWidth)));
    const rows = Number(json.rows ?? Math.max(1, Math.round(albedoImg.height / frameHeight)));

    const rawConv = String(json.normal_convention ?? json.normalConvention ?? 'opengl').toLowerCase();
    const normalConvention: 'opengl' | 'directx' = rawConv.includes('directx') || rawConv === 'dx' ? 'directx' : 'opengl';

    const tpm = Number(json.texel_density_tpm ?? json.texelDensityTpm ?? 48);
    const worldHeightM = Number(json.world_height_m ?? json.worldHeightM ?? frameHeight / tpm);

    const animRoot = (json.animations ?? json.clips ?? json.states ?? {}) as Record<string, Record<string, unknown>>;
    const clips: Record<HeroAnim, AnimClipDef> = {
      idle: parseClip(animRoot.idle, { row: 0, startCol: 0, frameCount: Math.min(6, cols), fps: 8, loop: true }),
      run: parseClip(animRoot.run ?? animRoot.walk, { row: Math.min(1, rows - 1), startCol: 0, frameCount: Math.min(8, cols), fps: 12, loop: true }),
      slash: parseClip(animRoot.slash ?? animRoot.attack, { row: Math.min(2, rows - 1), startCol: 0, frameCount: Math.min(6, cols), fps: 16, loop: false }),
    };

    const meta: HeroAtlasMetadata = {
      frameWidth,
      frameHeight,
      cols,
      rows,
      normalConvention,
      worldHeightM,
      texelDensityTpm: tpm,
      clips,
    };

    return {
      albedo: textureFromImage(albedoImg, true),
      normal: textureFromImage(normalImg, false),
      emission: textureFromImage(emissionImg, true),
      meta,
      source: 'blender_atlas',
    };
  } catch {
    return createProceduralHeroAtlas();
  }
}
