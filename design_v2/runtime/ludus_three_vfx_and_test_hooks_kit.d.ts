export declare const KIT_VERSION: string;
export declare const CANONICAL_UI_STATES: readonly string[];
export declare const TOPOLOGY_ARCHETYPES: readonly string[];

export interface SeededRng {
  setSeed(seed: number): number;
  getSeed(): number;
  nextFloat(): number;
  range(minVal: number, maxVal: number): number;
  intRange(minInt: number, maxInt: number): number;
  jitter(amplitude: number): number;
}

export interface FiveBeatEvaluation {
  timeSec: number;
  normalizedTime: number;
  beat: 'idle' | 'anticipation' | 'telegraph' | 'hold_impact_climax' | 'sustained_payload' | 'cooling_aftermath';
  beatIndex: number;
  beatProgress: number;
  inStillnessHoldDip: boolean;
  inImpactPunch: boolean;
  energy: number;
  scaleMultiplier: number;
  erosion: number;
  coreHdrBoost: number;
  shockwaveRadiusNorm: number;
  impactPostIntensity: number;
  reducedMotion: boolean;
  complete: boolean;
}

export interface FiveBeatVfxTimeline {
  readonly totalDurationSec: number;
  readonly holdDipMs: number;
  readonly punchFrames: number;
  evaluateAt(timeSec: number): FiveBeatEvaluation;
  setReducedMotion(on: boolean): boolean;
  isReducedMotion(): boolean;
  reset(): FiveBeatEvaluation;
  dispose(): void;
  isDisposed(): boolean;
}

export declare function createSeededRng(initialSeed?: number): SeededRng;
export declare function createFiveBeatVfxTimeline(opts?: {
  anticipationSec?: number;
  telegraphSec?: number;
  holdDipMs?: number;
  punchFrames?: number;
  sustainedPayloadSec?: number;
  coolingAftermathSec?: number;
  reducedMotion?: boolean;
}): FiveBeatVfxTimeline;
export declare function createVfxTopologyGeometry(THREE: any, archetype: string, opts?: Record<string, any>): any;
export declare function createProceduralVfxTexturePack(THREE: any, opts?: { isMobile?: boolean; size?: number; seed?: number }): any;
export declare function createTwoPassVfxStage(THREE: any, opts?: { isMobile?: boolean; maxPointLights?: number }): any;
export declare function installThreeGameTestHooks(targetWindow?: any, callbacks?: Record<string, any>): any;
export declare function createThreeGameDiagnostics(targetWindow?: any, opts?: Record<string, any>): any;
