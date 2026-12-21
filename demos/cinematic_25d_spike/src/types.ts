import * as THREE from 'three';

export type ViewMode = 1 | 2 | 3 | 4;
export type CalibLightDir = 'top' | 'left' | 'right';
export type HeroAnim = 'idle' | 'run' | 'slash';

export interface DynamicLight {
  position: THREE.Vector3;
  color: THREE.Color;
  intensity: number;
  radius: number;
  /** Optional spotlight direction (normalized). If coneCos <= -0.99, treated as omnidirectional point light. */
  direction: THREE.Vector3;
  coneCos: number;
  innerCos: number;
}

export interface SpotlightDef {
  position: THREE.Vector3;
  direction: THREE.Vector3;
  color: THREE.Color;
  intensity: number;
  range: number;
  outerCos: number;
  innerCos: number;
}

export interface AnimClipDef {
  row: number;
  startCol: number;
  frameCount: number;
  fps: number;
  loop: boolean;
}

export interface HeroAtlasMetadata {
  frameWidth: number;
  frameHeight: number;
  cols: number;
  rows: number;
  normalConvention: 'opengl' | 'directx';
  worldHeightM: number;
  texelDensityTpm: number;
  clips: Record<HeroAnim, AnimClipDef>;
}

export interface HeroLoadedAssets {
  albedo: THREE.Texture;
  normal: THREE.Texture;
  emission: THREE.Texture;
  meta: HeroAtlasMetadata;
  source: 'blender_atlas' | 'procedural_fallback';
}

export interface SpikeParams {
  mode: ViewMode;
  calibLight: CalibLightDir;
  volumetricIntensity: number;
  fogTransmittance: number;
  dofStrength: number;
  bloomIntensity: number;
  bloomThreshold: number;
  anamorphicIntensity: number;
  letterbox: boolean;
  rainDensity: number;
  puddleWetness: number;
  exposure: number;
  heroFillBoost: number;
  pixelSnap: boolean;
  hoverCarSpeed: number;
}

export interface HeroScreenMetrics {
  rectPx: { x: number; y: number; w: number; h: number };
  bgRectPx: { x: number; y: number; w: number; h: number };
  heroAvgLuma: number;
  topLuma: number;
  bottomLuma: number;
  leftLuma: number;
  rightLuma: number;
  heroSharpness: number;
  bgSharpness: number;
  sharpnessRatio: number;
  opaquePixelCount: number;
}
