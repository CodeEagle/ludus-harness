// LUDUS-HARNESS v8.16 — TypeScript Declarations for `ludus_cinematic_25d_three_kit.js`
import type * as THREE from 'three';

export const LUDUS_CINEMATIC_25D_KIT_VERSION: string;
export const MAX_ACTOR_3D_MATERIALS: number;
export const MAX_DYNAMIC_LIGHTS: number;

export interface DynamicLightData {
  x: number;
  y: number;
  z: number;
  radius?: number;
  r?: number;
  g?: number;
  b?: number;
  intensity?: number;
}

export function normalizeFlagSet(rawFlags: unknown, outSet?: Set<string>): Set<string>;
export function parseLudusActorGlb(gltf: { scene?: THREE.Object3D; userData?: Record<string, unknown> }): Record<string, any> | null;

export interface PixelNoir3DActor {
  group: THREE.Group;
  material: THREE.ShaderMaterial;
  meta: Record<string, any>;
  totalTriangles: number;
  readonly activeOutfitId: string;
  readonly facing: number;
  setFacing(dir: number): void;
  setOutfit(outfitId: string): void;
  setAnimation(clipName: string, timeSec?: number, frameIdx?: number): void;
  setWetness(w: number): void;
  setReflectPass(enabled: boolean, clipY?: number): void;
  triggerFlash(colorHex?: number, duration?: number): void;
  updateLighting(
    params: {
      camPos?: THREE.Vector3;
      ambientSky?: THREE.Color;
      ambientGround?: THREE.Color;
      sunDir?: THREE.Vector3;
      sunColor?: THREE.Color;
      sunIntensity?: number;
      lights?: DynamicLightData[];
    },
    vfxDt?: number
  ): void;
  captureGhostSnapshot(reuseBoneTex?: THREE.DataTexture | null): any;
}

export function createPixelNoir3DActor(
  three: typeof THREE,
  skeletonUtils: { clone(src: THREE.Object3D): THREE.Object3D },
  gltf: { scene: THREE.Object3D; animations?: THREE.AnimationClip[]; userData?: Record<string, unknown> },
  options?: { name?: string; facingYawDeg?: number; outfitId?: string }
): PixelNoir3DActor;

export interface Skinned3DGhostTrail {
  group: THREE.Group;
  readonly activeCount: number;
  spawnFromActor(
    actor: PixelNoir3DActor,
    tintRgb?: [number, number, number],
    maxAge?: number,
    baseOpacity?: number,
    offsetZ?: number
  ): void;
  update(vfxDt: number, camPos?: THREE.Vector3): void;
  clear(): void;
}

export function createSkinned3DGhostTrail(
  three: typeof THREE,
  options?: { maxGhosts?: number }
): Skinned3DGhostTrail;

export interface PlanarWetGround {
  mesh: THREE.Mesh;
  material: THREE.ShaderMaterial;
  reflectRT: THREE.WebGLRenderTarget;
  groundY: number;
  setReflectionsEnabled(flag: boolean): void;
  isReflectionsEnabled(): boolean;
  update(params: {
    time?: number;
    wetness?: number;
    rainIntensity?: number;
    camPos?: THREE.Vector3;
    ambientSky?: THREE.Color;
    lights?: DynamicLightData[];
  }): void;
  renderPlanarReflection(
    renderer: THREE.WebGLRenderer,
    scene: THREE.Scene,
    mainCamera: THREE.PerspectiveCamera,
    setReflectPassCb?: (enabled: boolean, clipY: number) => void
  ): void;
  dispose(): void;
}

export function createPlanarWetGround(
  three: typeof THREE,
  options?: {
    width?: number;
    depth?: number;
    groundY?: number;
    reflectWidth?: number;
    reflectHeight?: number;
    dryColor?: number;
    wetColor?: number;
    centerX?: number;
    centerZ?: number;
  }
): PlanarWetGround;

export interface Cinematic25DPostPipeline {
  sceneRT: THREE.WebGLRenderTarget;
  compositeMat: THREE.ShaderMaterial;
  readonly lastMainPassDrawCalls: number;
  setSize(w: number, h: number): void;
  render(
    scene: THREE.Scene,
    camera: THREE.PerspectiveCamera,
    params?: {
      time?: number;
      exposure?: number;
      bloomIntensity?: number;
      fogDensity?: number;
      fogColor?: THREE.Color;
      lensWetness?: number;
      focusDepth?: number;
      nearDofPlane?: number;
      farDofPlane?: number;
      lightningFlash?: number;
      warmGrade?: number;
    }
  ): void;
  dispose(): void;
}

export function createCinematic25DPostPipeline(
  three: typeof THREE,
  renderer: THREE.WebGLRenderer,
  options?: {
    width?: number;
    height?: number;
    exposure?: number;
    bloomIntensity?: number;
    fogDensity?: number;
    fogColor?: number;
    nearDofPlane?: number;
    farDofPlane?: number;
    focusDepth?: number;
  }
): Cinematic25DPostPipeline;

export interface WeatherState {
  presetId: string;
  rainIntensity: number;
  groundWetness: number;
  lensWetness: number;
  actorWetness: number;
  underShelter: boolean;
  lightningFlash: number;
  fogDensity: number;
  fogColor: [number, number, number];
  ambientSky: [number, number, number];
  ambientGround: [number, number, number];
  sunColor: [number, number, number];
  sunIntensity: number;
  exposure: number;
  bloomIntensity: number;
  warmGrade: number;
}
export type CoupledWeatherState = WeatherState;

export function createCoupledWeatherController(customPresets?: Record<string, any>): {
  state: WeatherState;
  presets: Record<string, any>;
  getState(): WeatherState;
  setPreset(id: string, instant?: boolean): void;
  cyclePreset(): string;
  update(dt: number, opts?: { underShelter?: boolean }): WeatherState;
};

export function createCinematic25DCameraRig(
  three: typeof THREE,
  options?: { fovDeg?: number; baseDist?: number; baseHeight?: number; lookHeight?: number; aspect?: number }
): {
  camera: THREE.PerspectiveCamera;
  readonly lastRollDeg: number;
  readonly swivelYawDeg: number;
  addTrauma(amount?: number): void;
  update(dt: number, focus?: { x: number; y: number; z: number; facing?: number; inDepthAlley?: boolean }): void;
};

export interface DpadVector {
  x: number;
  y: number;
  moveX: number;
  moveY: number;
  up: boolean;
  down: boolean;
  left: boolean;
  right: boolean;
}

export function mapScreenDeltaToLandscapeDpad(
  dxScreen: number,
  dyScreen: number,
  autoRotatedLandscape: boolean,
  radiusPx?: number
): DpadVector;

export function createAlwaysLandscapeDpadRig(options?: {
  stageEl?: HTMLElement | null;
  dpadSizePx?: number;
  actionBtnPx?: number;
  minAspect?: number;
  maxAspect?: number;
}): {
  applyLayout(vw: number, vh: number): { autoRotated: boolean; stageW: number; stageH: number; aspect: number };
  mapScreenDelta(dx: number, dy: number): DpadVector;
  probeDpadDirections(): Record<'up' | 'down' | 'left' | 'right' | 'up_right', DpadVector>;
  getViewportTelemetry(vw: number, vh: number, extra?: Record<string, unknown>): Record<string, unknown>;
  readonly autoRotated: boolean;
  readonly stageW: number;
  readonly stageH: number;
};

export function createNativeHdGpuGovernor(options?: {
  maxDesktopDpr?: number;
  maxMobileDpr?: number;
  minShortEdgePx?: number;
  minScenePixels?: number;
  maxScenePixels?: number;
}): {
  resolveDpr(rawDpr?: number, isMobile?: boolean): number;
  resolveSceneResolution(stageW: number, stageH: number, isMobile?: boolean): { width: number; height: number };
};

export function collectRuntimeGpuTelemetry(
  renderer: THREE.WebGLRenderer,
  postPipeline: Cinematic25DPostPipeline,
  actors?: PixelNoir3DActor[],
  extra?: Record<string, unknown>
): Record<string, unknown>;

export function createGpuRainField(
  three: typeof THREE,
  options?: {
    count?: number;
    boundsMin?: [number, number, number];
    boundsSize?: [number, number, number];
    windX?: number;
    color?: number;
    shelters?: Array<{ xMin: number; xMax: number; zMin: number; zMax: number; yMin?: number; yMax?: number }>;
  }
): {
  mesh: THREE.LineSegments;
  material: THREE.ShaderMaterial;
  update(timeSec: number, rainIntensity: number, windX?: number): void;
  dispose(): void;
};

export function createVolumetricLightCone(
  three: typeof THREE,
  options?: { height?: number; radius?: number; color?: number; intensity?: number }
): {
  mesh: THREE.Mesh;
  material: THREE.ShaderMaterial;
  setIntensity(v: number): void;
  dispose(): void;
};

export function createPixelPbrTextureFactory(three: typeof THREE): {
  createRivetedPlate(opts?: Record<string, any>): THREE.CanvasTexture;
  createHazardStripe(opts?: Record<string, any>): THREE.CanvasTexture;
  createWindowFacade(opts?: Record<string, any>): { diffuse: THREE.CanvasTexture; emissive: THREE.CanvasTexture };
};
