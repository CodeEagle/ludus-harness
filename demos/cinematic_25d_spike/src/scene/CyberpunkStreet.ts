import * as THREE from 'three';
import {
  createAlleyNeonSignTexture,
  createAlleyWallTextures,
  createHoloBillboardTexture,
  createSector09StationTextures,
  createSkyscraperTextures,
  createSynthBarInteriorTextures,
  createSynthBarSignTexture,
  createTerminalWallTextures,
  createUpperStoryTextures,
  createVendingMachineTexture,
  createVerticalBladeSignTexture,
} from '../assets/ProceduralStreetTextures';
import { DynamicLight, SpotlightDef } from '../types';
import { MAX_DYNAMIC_LIGHTS } from './HeroQuad';

/**
 * Custom GLSL3 Pixel-PBR shader for all 3D street architecture, props, megastructures & foreground framing.
 * Supports:
 *  - Mode 0: Full 3D PBR lighting from up to 8 dynamic lights + emission + depth atmospheric fog
 *  - Mode 1: Raw unlit albedo + emission (for Mode 4 split screen left half)
 *  - Mode 2: Strict 3-plane readability mask (FG / Playable / BG)
 */
const ARCH_VS = /* glsl */ `
  out vec2 vUv;
  out vec3 vWorldPos;
  out vec3 vWorldNormal;

  void main() {
    vUv = uv;
    vec4 wp = modelMatrix * vec4(position, 1.0);
    vWorldPos = wp.xyz;
    vWorldNormal = normalize(mat3(modelMatrix) * normal);
    gl_Position = projectionMatrix * viewMatrix * wp;
  }
`;

const ARCH_FS = /* glsl */ `
  precision highp float;

  in vec2 vUv;
  in vec3 vWorldPos;
  in vec3 vWorldNormal;

  uniform sampler2D uAlbedoMap;
  uniform sampler2D uNormalMap;
  uniform sampler2D uEmissionMap;
  uniform float uHasAlbedoMap;
  uniform float uHasNormalMap;
  uniform float uHasEmissionMap;

  uniform vec3 uBaseColor;
  uniform vec3 uEmissiveColor;
  uniform float uEmissiveIntensity;
  uniform float uRoughness;
  uniform float uOpacity;
  uniform float uPlaneId;       // 0 = BG, 1 = Playable, 2 = FG
  uniform int uRenderPassMode;  // 0=lit, 1=rawUnlit, 2=planeMask

  uniform vec3 uCamPos;
  uniform vec3 uFogColor;
  uniform float uFogDensity;

  uniform int uLightCount;
  uniform vec4 uLightPosRad[${MAX_DYNAMIC_LIGHTS}];
  uniform vec4 uLightColInt[${MAX_DYNAMIC_LIGHTS}];
  uniform vec4 uLightDirCone[${MAX_DYNAMIC_LIGHTS}];
  uniform float uLightInnerCos[${MAX_DYNAMIC_LIGHTS}];

  out vec4 fragColor;

  void main() {
    if (uRenderPassMode == 2) {
      if (uOpacity < 0.5) discard;
      if (uPlaneId > 1.5) {
        fragColor = vec4(0.85, 0.29, 0.39, 1.0); // Foreground Crimson
      } else if (uPlaneId > 0.5) {
        fragColor = vec4(0.16, 0.48, 0.46, 1.0); // Playable Midground Teal
      } else {
        fragColor = vec4(0.12, 0.23, 0.37, 1.0); // Far Background Indigo
      }
      return;
    }

    vec3 albedo = uBaseColor;
    if (uHasAlbedoMap > 0.5) {
      albedo *= texture(uAlbedoMap, vUv).rgb;
    }

    vec3 emission = uEmissiveColor * uEmissiveIntensity;
    if (uHasEmissionMap > 0.5) {
      emission += texture(uEmissionMap, vUv).rgb * uEmissiveIntensity;
    }

    // Mode 4 Left: Raw unlit pixel albedo
    if (uRenderPassMode == 1) {
      fragColor = vec4(albedo + emission * 0.52, uOpacity);
      return;
    }

    vec3 N = normalize(vWorldNormal);
    if (uHasNormalMap > 0.5) {
      vec3 nMap = texture(uNormalMap, vUv).rgb * 2.0 - 1.0;
      vec3 up = abs(N.y) < 0.99 ? vec3(0.0, 1.0, 0.0) : vec3(1.0, 0.0, 0.0);
      vec3 T = normalize(cross(up, N));
      vec3 B = cross(N, T);
      N = normalize(T * nMap.x + B * nMap.y + N * max(0.25, nMap.z));
    }

    vec3 V = normalize(uCamPos - vWorldPos);

    // Deep chiaroscuro petrol-indigo ambient (dark shadow floor makes warm/cyan neon pop like cinema!)
    vec3 ambient = mix(vec3(0.028, 0.045, 0.075), vec3(0.055, 0.092, 0.145), N.y * 0.5 + 0.5);
    if (uPlaneId > 1.5) {
      ambient *= 0.48;
    }

    vec3 diffAccum = vec3(0.0);
    vec3 specAccum = vec3(0.0);
    float specPow = mix(14.0, 88.0, 1.0 - uRoughness);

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
      float atten = (dNorm * dNorm) / (1.0 + 0.16 * dist * dist);

      float outerCos = uLightDirCone[i].w;
      if (outerCos > -0.95) {
        vec3 sDir = normalize(uLightDirCone[i].xyz);
        float cosAng = dot(-L, sDir);
        float spot = smoothstep(outerCos, max(outerCos + 0.02, uLightInnerCos[i]), cosAng);
        atten *= spot;
      }

      float ndl = max(dot(N, L), 0.0);
      diffAccum += lCol * lInt * atten * ndl;

      vec3 H = normalize(L + V);
      float spec = pow(max(dot(N, H), 0.0), specPow) * (1.0 - uRoughness) * 0.65;
      specAccum += lCol * lInt * atten * spec;
    }

    vec3 lit = albedo * (ambient + diffAccum) + specAccum + emission;

    // Atmospheric petrol-indigo depth fog (starts gently behind recessed storefronts z < -4.5)
    float depthBehindPlayable = max(0.0, -4.2 - vWorldPos.z);
    float fogFactor = 1.0 - exp(-depthBehindPlayable * uFogDensity);
    lit = mix(lit, uFogColor, clamp(fogFactor, 0.0, 0.72));

    fragColor = vec4(lit, uOpacity);
  }
`;

// Soft additive atmospheric sky searchlight beam shader
const SEARCHLIGHT_VS = /* glsl */ `
  out vec2 vUv;
  void main() {
    vUv = uv;
    gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
  }
`;

const SEARCHLIGHT_FS = /* glsl */ `
  precision highp float;
  in vec2 vUv;
  uniform vec3 uColor;
  uniform float uIntensity;
  uniform int uRenderPassMode;
  out vec4 fragColor;

  void main() {
    if (uRenderPassMode != 0) discard;
    // Soft feathered cone cross-section (horizontal fade at edges, smooth vertical dissipation upward)
    float edge = sin(vUv.x * 3.14159);
    float beamCore = pow(max(edge, 0.0), 2.2);
    float vertFade = smoothstep(0.0, 0.14, vUv.y) * pow(1.0 - vUv.y, 1.35);
    float alpha = beamCore * vertFade * uIntensity;
    fragColor = vec4(uColor * alpha, alpha);
  }
`;

interface UmbrellaWalker {
  group: THREE.Group;
  legL: THREE.Object3D;
  legR: THREE.Object3D;
  minX: number;
  maxX: number;
  speed: number;
  dir: number;
  phase: number;
  baseY: number;
}

interface FlyingSpinner {
  group: THREE.Group;
  speed: number;
  dir: number;
  minX: number;
  maxX: number;
  baseY: number;
  bobPhase: number;
}

export class CyberpunkStreet {
  public readonly group = new THREE.Group();
  public readonly foregroundGroup = new THREE.Group();
  public readonly midgroundGroup = new THREE.Group();
  public readonly backgroundGroup = new THREE.Group();

  private readonly archMaterials: THREE.ShaderMaterial[] = [];
  private readonly searchlightMaterials: THREE.ShaderMaterial[] = [];
  private readonly searchlightPivots: Array<{ pivot: THREE.Group; baseRot: number; amp: number; freq: number; phase: number }> = [];
  private readonly aviationBeacons: Array<{ mat: THREE.ShaderMaterial; phase: number; speed: number }> = [];
  private readonly flickeringScreens: Array<{ mat: THREE.ShaderMaterial; baseInt: number; phase: number }> = [];
  private readonly rotatingFans: THREE.Object3D[] = [];
  private readonly interiorPatrons: Array<{ group: THREE.Group; phase: number }> = [];
  private readonly umbrellaWalkers: UmbrellaWalker[] = [];
  private readonly flyingSpinners: FlyingSpinner[] = [];
  private readonly hoverCarGroup = new THREE.Group();
  private readonly streetLampBulbs: THREE.ShaderMaterial[] = [];

  private readonly lightPosRad: THREE.Vector4[] = [];
  private readonly lightColInt: THREE.Vector4[] = [];
  private readonly lightDirCone: THREE.Vector4[] = [];
  private readonly lightInnerCos: number[] = [];

  public readonly dynamicLights: DynamicLight[] = [];
  public readonly spotlights: SpotlightDef[] = [];
  public readonly steamVentPositions: THREE.Vector3[] = [];
  public hoverCarX = -14;

  private readonly dummyWhiteTex: THREE.DataTexture;

  constructor() {
    this.dummyWhiteTex = new THREE.DataTexture(new Uint8Array([255, 255, 255, 255]), 1, 1);
    this.dummyWhiteTex.needsUpdate = true;

    for (let i = 0; i < MAX_DYNAMIC_LIGHTS; i++) {
      this.lightPosRad.push(new THREE.Vector4(0, 0, 0, 1));
      this.lightColInt.push(new THREE.Vector4(0, 0, 0, 0));
      this.lightDirCone.push(new THREE.Vector4(0, -1, 0, -1));
      this.lightInnerCos.push(-1);
    }

    this.group.add(this.backgroundGroup);
    this.group.add(this.midgroundGroup);
    this.group.add(this.foregroundGroup);

    this.buildSkyAndSearchlights();
    this.buildFarMegastructures();
    this.buildFlyingTraffic();
    this.buildTrue3DSynthBar();
    this.buildDeepBacklitAlley();
    this.buildFlankingArchitectureAndUpperStories();
    this.buildParkedCyberCoupe();
    this.buildStreetPropsAndVending();
    this.buildStreetlamps();
    this.buildArticulatedMonorail();
    this.buildUmbrellaPedestrians();
    this.buildForegroundSilhouettes();
    this.initLights();
  }

  private createArchMaterial(opts: {
    albedoMap?: THREE.Texture;
    normalMap?: THREE.Texture;
    emissionMap?: THREE.Texture;
    baseColor?: string | number;
    emissiveColor?: string | number;
    emissiveIntensity?: number;
    roughness?: number;
    opacity?: number;
    planeId: 0 | 1 | 2;
    side?: THREE.Side;
    transparent?: boolean;
    depthWrite?: boolean;
  }): THREE.ShaderMaterial {
    const mat = new THREE.ShaderMaterial({
      glslVersion: THREE.GLSL3,
      vertexShader: ARCH_VS,
      fragmentShader: ARCH_FS,
      side: opts.side ?? THREE.FrontSide,
      transparent: opts.transparent ?? false,
      depthWrite: opts.depthWrite ?? !(opts.transparent ?? false),
      uniforms: {
        uAlbedoMap: { value: opts.albedoMap ?? this.dummyWhiteTex },
        uNormalMap: { value: opts.normalMap ?? this.dummyWhiteTex },
        uEmissionMap: { value: opts.emissionMap ?? this.dummyWhiteTex },
        uHasAlbedoMap: { value: opts.albedoMap ? 1.0 : 0.0 },
        uHasNormalMap: { value: opts.normalMap ? 1.0 : 0.0 },
        uHasEmissionMap: { value: opts.emissionMap ? 1.0 : 0.0 },
        uBaseColor: { value: new THREE.Color(opts.baseColor ?? '#ffffff') },
        uEmissiveColor: { value: new THREE.Color(opts.emissiveColor ?? '#000000') },
        uEmissiveIntensity: { value: opts.emissiveIntensity ?? 1.8 },
        uRoughness: { value: opts.roughness ?? 0.65 },
        uOpacity: { value: opts.opacity ?? 1.0 },
        uPlaneId: { value: opts.planeId },
        uRenderPassMode: { value: 0 },
        uCamPos: { value: new THREE.Vector3(0, 2.2, 10.9) },
        uFogColor: { value: new THREE.Color('#091321') },
        uFogDensity: { value: 0.048 },
        uLightCount: { value: 0 },
        uLightPosRad: { value: this.lightPosRad },
        uLightColInt: { value: this.lightColInt },
        uLightDirCone: { value: this.lightDirCone },
        uLightInnerCos: { value: this.lightInnerCos },
      },
    });
    this.archMaterials.push(mat);
    return mat;
  }

  private buildSkyAndSearchlights(): void {
    // Deep wet petroleum-indigo nocturnal rain-sky gradient (Blade Runner 2049 / The Last Night palette)
    const skyCanvas = document.createElement('canvas');
    skyCanvas.width = 16;
    skyCanvas.height = 128;
    const ctx = skyCanvas.getContext('2d')!;
    const grad = ctx.createLinearGradient(0, 0, 0, 128);
    grad.addColorStop(0.0, '#050b14');
    grad.addColorStop(0.38, '#0b182a');
    grad.addColorStop(0.72, '#13283d');
    grad.addColorStop(0.90, '#1e364a');
    grad.addColorStop(1.0, '#2c3846');
    ctx.fillStyle = grad;
    ctx.fillRect(0, 0, 16, 128);
    const skyTex = new THREE.CanvasTexture(skyCanvas);
    skyTex.colorSpace = THREE.SRGBColorSpace;
    skyTex.minFilter = THREE.LinearFilter;
    skyTex.magFilter = THREE.LinearFilter;

    const skyMat = this.createArchMaterial({
      albedoMap: skyTex,
      emissionMap: skyTex,
      emissiveIntensity: 1.15,
      baseColor: '#ffffff',
      planeId: 0,
    });
    const skyMesh = new THREE.Mesh(new THREE.PlaneGeometry(120, 48), skyMat);
    skyMesh.position.set(0, 13, -34);
    this.backgroundGroup.add(skyMesh);

    // 2 Giant Slow-Sweeping Diagonal Sky Searchlight Beams clearly visible slicing through the rain sky above rooflines!
    const beamConfigs = [
      { x: -5.4, y: 2.2, z: -24.5, baseRot: -0.36, amp: 0.24, freq: 0.34, phase: 0.4, col: '#58d4f0', intensity: 0.42 },
      { x: 5.8, y: 2.2, z: -25.5, baseRot: 0.38, amp: 0.26, freq: 0.28, phase: 2.6, col: '#70dcf4', intensity: 0.36 },
    ];

    for (const cfg of beamConfigs) {
      const pivot = new THREE.Group();
      pivot.position.set(cfg.x, cfg.y, cfg.z);

      const mat = new THREE.ShaderMaterial({
        glslVersion: THREE.GLSL3,
        vertexShader: SEARCHLIGHT_VS,
        fragmentShader: SEARCHLIGHT_FS,
        transparent: true,
        depthWrite: false,
        blending: THREE.AdditiveBlending,
        side: THREE.DoubleSide,
        uniforms: {
          uColor: { value: new THREE.Color(cfg.col) },
          uIntensity: { value: cfg.intensity },
          uRenderPassMode: { value: 0 },
        },
      });
      this.searchlightMaterials.push(mat);

      // Tapered upward light beam trapezoid
      const geo = new THREE.PlaneGeometry(4.8, 28, 1, 1);
      const posAttr = geo.attributes.position as THREE.BufferAttribute;
      for (let i = 0; i < posAttr.count; i++) {
        const py = posAttr.getY(i);
        if (py < 0) {
          posAttr.setX(i, posAttr.getX(i) * 0.14); // narrow source at bottom
        } else {
          posAttr.setX(i, posAttr.getX(i) * 1.45); // wide atmospheric beam at sky
        }
      }
      geo.translate(0, 14, 0);
      const mesh = new THREE.Mesh(geo, mat);
      pivot.add(mesh);
      pivot.rotation.z = cfg.baseRot;
      this.backgroundGroup.add(pivot);
      this.searchlightPivots.push({ pivot, baseRot: cfg.baseRot, amp: cfg.amp, freq: cfg.freq, phase: cfg.phase });
    }
  }

  private buildFarMegastructures(): void {
    // 14 Stepped Brutalist Pyramid / Spire Megastructures (z = -10.5 .. -25.5) — ZERO polka-dot boxes!
    const towers: Array<{
      x: number;
      z: number;
      w: number;
      h: number;
      d: number;
      seed: number;
      stepped: boolean;
      spire: boolean;
    }> = [
      // Mid-far skyline tier (z = -11 .. -14)
      { x: -16.5, z: -12.5, w: 5.2, h: 16.5, d: 3.6, seed: 1, stepped: true, spire: false },
      { x: -10.2, z: -13.2, w: 4.8, h: 19.5, d: 3.8, seed: 2, stepped: true, spire: true },
      { x: -4.2, z: -12.0, w: 4.4, h: 15.8, d: 3.4, seed: 3, stepped: false, spire: true },
      { x: 0.9, z: -13.6, w: 5.0, h: 20.5, d: 3.8, seed: 4, stepped: true, spire: true },
      { x: 6.4, z: -12.4, w: 4.6, h: 17.2, d: 3.5, seed: 5, stepped: true, spire: false },
      { x: 12.2, z: -13.0, w: 5.4, h: 18.8, d: 3.8, seed: 6, stepped: true, spire: true },
      { x: 18.0, z: -12.2, w: 5.0, h: 15.5, d: 3.5, seed: 7, stepped: false, spire: false },
      // Deep colossal Blade Runner pyramid / monolith tier (z = -19 .. -25)
      { x: -19.5, z: -21.0, w: 8.6, h: 28.0, d: 5.2, seed: 8, stepped: true, spire: true },
      { x: -12.0, z: -23.0, w: 8.2, h: 33.5, d: 5.4, seed: 9, stepped: true, spire: true },
      { x: -5.2, z: -20.5, w: 7.4, h: 26.5, d: 5.0, seed: 10, stepped: true, spire: false },
      { x: 2.2, z: -24.5, w: 9.2, h: 36.0, d: 6.0, seed: 11, stepped: true, spire: true },
      { x: 9.8, z: -21.5, w: 7.8, h: 29.0, d: 5.2, seed: 12, stepped: true, spire: true },
      { x: 16.8, z: -23.5, w: 8.4, h: 31.5, d: 5.4, seed: 13, stepped: true, spire: false },
      { x: 23.0, z: -22.0, w: 7.5, h: 26.0, d: 5.0, seed: 14, stepped: false, spire: true },
    ];

    const spireMetalMat = this.createArchMaterial({ baseColor: '#121c2c', roughness: 0.72, planeId: 0 });

    for (const t of towers) {
      const tex = createSkyscraperTextures(t.seed);
      const mat = this.createArchMaterial({
        albedoMap: tex.albedo,
        emissionMap: tex.emission,
        emissiveIntensity: 1.45,
        roughness: 0.78,
        planeId: 0,
      });

      // Lower monumental base tier
      const baseH = t.stepped ? t.h * 0.62 : t.h;
      const baseMesh = new THREE.Mesh(new THREE.BoxGeometry(t.w, baseH, t.d), mat);
      baseMesh.position.set(t.x, baseH * 0.5 - 1.0, t.z);
      this.backgroundGroup.add(baseMesh);

      let topY = baseH - 1.0;

      // Stepped brutalist ziggurat upper setback tier!
      if (t.stepped) {
        const midH = t.h * 0.26;
        const midMesh = new THREE.Mesh(new THREE.BoxGeometry(t.w * 0.72, midH, t.d * 0.78), mat);
        midMesh.position.set(t.x, topY + midH * 0.5, t.z);
        this.backgroundGroup.add(midMesh);
        topY += midH;

        const crownH = t.h * 0.14;
        const crownMesh = new THREE.Mesh(new THREE.BoxGeometry(t.w * 0.44, crownH, t.d * 0.56), mat);
        crownMesh.position.set(t.x, topY + crownH * 0.5, t.z);
        this.backgroundGroup.add(crownMesh);
        topY += crownH;
      }

      // Needle spire + pulsing red aviation obstacle beacon LED!
      if (t.spire) {
        const spireH = 3.2 + (t.seed % 3) * 1.1;
        const spire = new THREE.Mesh(new THREE.CylinderGeometry(0.04, 0.16, spireH, 6), spireMetalMat);
        spire.position.set(t.x, topY + spireH * 0.5, t.z);
        this.backgroundGroup.add(spire);

        const beaconMat = this.createArchMaterial({
          baseColor: '#ff3454',
          emissiveColor: '#ff2244',
          emissiveIntensity: 4.5,
          planeId: 0,
        });
        const beacon = new THREE.Mesh(new THREE.BoxGeometry(0.24, 0.24, 0.24), beaconMat);
        beacon.position.set(t.x, topY + spireH + 0.08, t.z);
        this.backgroundGroup.add(beacon);
        this.aviationBeacons.push({ mat: beaconMat, phase: t.seed * 1.37, speed: 1.8 + (t.seed % 4) * 0.35 });
      }
    }

    // Elevated background monorail viaduct bridge (z = -7.2, y = 4.18 — gliding visibly right above midground roofline!)
    const viaductMat = this.createArchMaterial({ baseColor: '#172130', roughness: 0.72, planeId: 0 });
    const beam = new THREE.Mesh(new THREE.BoxGeometry(46, 0.52, 1.35), viaductMat);
    beam.position.set(0, 4.18, -7.2);
    this.backgroundGroup.add(beam);

    // Subtle glowing amber transit guide-rail strip
    const stripMat = this.createArchMaterial({
      baseColor: '#f4a236',
      emissiveColor: '#e89020',
      emissiveIntensity: 1.5,
      planeId: 0,
    });
    const strip = new THREE.Mesh(new THREE.BoxGeometry(46, 0.06, 0.09), stripMat);
    strip.position.set(0, 4.44, -6.52);
    this.backgroundGroup.add(strip);

    for (let px = -16; px <= 16; px += 6.4) {
      if (px > 1.0 && px < 4.5) continue;
      const pier = new THREE.Mesh(new THREE.BoxGeometry(0.72, 4.4, 0.95), viaductMat);
      pier.position.set(px, 2.0, -7.2);
      this.backgroundGroup.add(pier);
    }

    // Giant distant holographic megastructure ad screen ("NEXUS // 夜城 // 09") floating cleanly in upper misty skyline!
    const holoTex = createHoloBillboardTexture();
    const holoMat = this.createArchMaterial({
      albedoMap: holoTex,
      emissionMap: holoTex,
      emissiveIntensity: 1.85,
      baseColor: '#a6fffd',
      opacity: 0.90,
      transparent: true,
      planeId: 0,
    });
    const holoSign = new THREE.Mesh(new THREE.PlaneGeometry(6.8, 3.8), holoMat);
    holoSign.position.set(-3.4, 7.35, -15.2);
    this.backgroundGroup.add(holoSign);

    // Secondary distant vertical coral-cyan skyscraper sign visible in upper-right skyline
    const alleySignTex = createAlleyNeonSignTexture();
    const farHoloMat = this.createArchMaterial({
      albedoMap: alleySignTex.albedo,
      emissionMap: alleySignTex.emission,
      emissiveIntensity: 2.0,
      opacity: 0.88,
      transparent: true,
      planeId: 0,
    });
    const farSign = new THREE.Mesh(new THREE.PlaneGeometry(1.75, 4.8), farHoloMat);
    farSign.position.set(5.4, 7.65, -16.5);
    this.backgroundGroup.add(farSign);
  }

  private buildFlyingTraffic(): void {
    // 22 distant flying Blade Runner spinner lights + faint light trails cruising across 3 deep parallax lanes!
    const headWhiteMat = this.createArchMaterial({
      baseColor: '#e8faff',
      emissiveColor: '#c4f2ff',
      emissiveIntensity: 4.2,
      planeId: 0,
    });
    const headAmberMat = this.createArchMaterial({
      baseColor: '#ffd480',
      emissiveColor: '#ffa834',
      emissiveIntensity: 3.8,
      planeId: 0,
    });
    const tailRedMat = this.createArchMaterial({
      baseColor: '#ff4260',
      emissiveColor: '#ff2244',
      emissiveIntensity: 4.0,
      planeId: 0,
    });
    const trailWhiteMat = this.createArchMaterial({
      baseColor: '#88d8f0',
      emissiveColor: '#4cb8e0',
      emissiveIntensity: 1.4,
      opacity: 0.35,
      transparent: true,
      planeId: 0,
    });
    const trailRedMat = this.createArchMaterial({
      baseColor: '#ff3450',
      emissiveColor: '#e0203c',
      emissiveIntensity: 1.4,
      opacity: 0.35,
      transparent: true,
      planeId: 0,
    });

    const lanes = [
      { z: -11.4, yMin: 5.8, yMax: 8.4, count: 6, speedMin: 2.8, speedMax: 4.8 },
      { z: -16.2, yMin: 6.2, yMax: 10.6, count: 8, speedMin: 2.2, speedMax: 4.0 },
      { z: -20.8, yMin: 6.8, yMax: 12.4, count: 8, speedMin: 1.6, speedMax: 3.2 },
    ];

    let idx = 0;
    for (const lane of lanes) {
      for (let i = 0; i < lane.count; i++) {
        idx++;
        const dir = i % 2 === 0 ? 1 : -1;
        const g = new THREE.Group();
        const isHead = dir > 0;
        const dotMat = isHead ? (idx % 3 === 0 ? headAmberMat : headWhiteMat) : tailRedMat;
        const trMat = isHead ? trailWhiteMat : trailRedMat;

        const core = new THREE.Mesh(new THREE.BoxGeometry(0.24, 0.09, 0.09), dotMat);
        g.add(core);
        const trail = new THREE.Mesh(new THREE.BoxGeometry(1.15, 0.04, 0.04), trMat);
        trail.position.x = -dir * 0.65;
        g.add(trail);

        const frac = (i + 0.35) / lane.count;
        const startX = -18 + frac * 36;
        const baseY = lane.yMin + ((idx * 37) % 100) / 100 * (lane.yMax - lane.yMin);
        g.position.set(startX, baseY, lane.z);
        this.backgroundGroup.add(g);

        this.flyingSpinners.push({
          group: g,
          speed: lane.speedMin + ((idx * 19) % 100) / 100 * (lane.speedMax - lane.speedMin),
          dir,
          minX: -22,
          maxX: 22,
          baseY,
          bobPhase: idx * 1.1,
        });
      }
    }
  }

  private buildTrue3DSynthBar(): void {
    // TRUE 3D RECESSED LATE-NIGHT SYNTH-BAR DINER (x = -3.8 .. +1.6, interior z = -1.85 .. -4.35)!
    // Real camera parallax through glass mullions into warm tungsten interior with bar, stools, lamps & patrons!
    const steelMat = this.createArchMaterial({ baseColor: '#1d2530', roughness: 0.52, planeId: 1 });
    const rustMat = this.createArchMaterial({ baseColor: '#3a2a24', roughness: 0.72, planeId: 1 });
    const warmWallMat = this.createArchMaterial({
      baseColor: '#56311d',
      emissiveColor: '#52260c',
      emissiveIntensity: 0.65,
      roughness: 0.78,
      planeId: 1,
    });
    const darkWoodMat = this.createArchMaterial({ baseColor: '#2a1812', roughness: 0.45, planeId: 1 });
    const barTopMat = this.createArchMaterial({
      baseColor: '#5c331e',
      emissiveColor: '#361909',
      emissiveIntensity: 0.35,
      roughness: 0.28,
      planeId: 1,
    });
    const silhouetteMat = this.createArchMaterial({ baseColor: '#141116', roughness: 0.85, planeId: 1 });

    // 1. Interior back wall (z = -4.30) with backlit liquor bottles & retro menu lightbox
    const interiorTex = createSynthBarInteriorTextures();
    const backWallMat = this.createArchMaterial({
      albedoMap: interiorTex.albedo,
      normalMap: interiorTex.normal,
      emissionMap: interiorTex.emission,
      emissiveIntensity: 1.55,
      roughness: 0.62,
      planeId: 1,
    });
    const backWall = new THREE.Mesh(new THREE.PlaneGeometry(5.4, 2.55), backWallMat);
    backWall.position.set(-1.1, 1.38, -4.30);
    this.midgroundGroup.add(backWall);

    // 2. Interior side walls, warm ceiling & interior floor
    const leftInWall = new THREE.Mesh(new THREE.PlaneGeometry(2.5, 2.6), warmWallMat);
    leftInWall.rotation.y = Math.PI * 0.5;
    leftInWall.position.set(-3.76, 1.38, -3.08);
    this.midgroundGroup.add(leftInWall);

    const rightInWall = new THREE.Mesh(new THREE.PlaneGeometry(2.5, 2.6), warmWallMat);
    rightInWall.rotation.y = -Math.PI * 0.5;
    rightInWall.position.set(1.56, 1.38, -3.08);
    this.midgroundGroup.add(rightInWall);

    const inCeiling = new THREE.Mesh(new THREE.PlaneGeometry(5.4, 2.55), darkWoodMat);
    inCeiling.rotation.x = Math.PI * 0.5;
    inCeiling.position.set(-1.1, 2.62, -3.08);
    this.midgroundGroup.add(inCeiling);

    const inFloor = new THREE.Mesh(new THREE.PlaneGeometry(5.4, 2.55), darkWoodMat);
    inFloor.rotation.x = -Math.PI * 0.5;
    inFloor.position.set(-1.1, 0.14, -3.08);
    this.midgroundGroup.add(inFloor);

    // 3. 3D Bar Counter (z = -3.30) + glossy top + 4 slender 3D stools (z = -2.72)
    const counterBase = new THREE.Mesh(new THREE.BoxGeometry(4.85, 0.96, 0.52), darkWoodMat);
    counterBase.position.set(-1.1, 0.62, -3.32);
    this.midgroundGroup.add(counterBase);
    const counterTop = new THREE.Mesh(new THREE.BoxGeometry(4.95, 0.08, 0.66), barTopMat);
    counterTop.position.set(-1.1, 1.12, -3.28);
    this.midgroundGroup.add(counterTop);

    for (const sx of [-2.95, -2.05, -0.75, 0.35]) {
      const leg = new THREE.Mesh(new THREE.CylinderGeometry(0.03, 0.04, 0.68, 6), steelMat);
      leg.position.set(sx, 0.48, -2.72);
      this.midgroundGroup.add(leg);
      const seat = new THREE.Mesh(new THREE.CylinderGeometry(0.16, 0.15, 0.07, 8), rustMat);
      seat.position.set(sx, 0.84, -2.72);
      this.midgroundGroup.add(seat);
    }

    // 4. Three 3D Hanging Warm Amber Tungsten Pendant Lamps inside diner (z = -2.92)
    const bulbWarmMat = this.createArchMaterial({
      baseColor: '#ffe8a8',
      emissiveColor: '#ffaa38',
      emissiveIntensity: 3.4,
      planeId: 1,
    });
    for (const lx of [-2.55, -1.05, 0.42]) {
      const cord = new THREE.Mesh(new THREE.CylinderGeometry(0.015, 0.015, 0.55, 5), steelMat);
      cord.position.set(lx, 2.34, -2.92);
      this.midgroundGroup.add(cord);
      const shade = new THREE.Mesh(new THREE.ConeGeometry(0.22, 0.16, 8), steelMat);
      shade.position.set(lx, 2.04, -2.92);
      this.midgroundGroup.add(shade);
      const bulb = new THREE.Mesh(new THREE.SphereGeometry(0.075, 8, 8), bulbWarmMat);
      bulb.position.set(lx, 1.94, -2.92);
      this.midgroundGroup.add(bulb);
    }

    // 5. Silhouetted 3D Pixel Patrons (2 seated at counter) + 1 Bartender behind bar!
    const buildSeatedPatron = (x: number, z: number, hasHat: boolean, phase: number) => {
      const g = new THREE.Group();
      const torso = new THREE.Mesh(new THREE.BoxGeometry(0.30, 0.46, 0.20), silhouetteMat);
      torso.position.set(0, 1.12, 0);
      g.add(torso);
      const head = new THREE.Mesh(new THREE.BoxGeometry(0.18, 0.21, 0.18), silhouetteMat);
      head.position.set(0.01, 1.48, 0);
      g.add(head);
      if (hasHat) {
        const brim = new THREE.Mesh(new THREE.BoxGeometry(0.28, 0.035, 0.24), silhouetteMat);
        brim.position.set(0.01, 1.58, 0);
        g.add(brim);
      }
      g.position.set(x, 0, z);
      this.midgroundGroup.add(g);
      this.interiorPatrons.push({ group: g, phase });
    };
    buildSeatedPatron(-2.05, -2.78, true, 0.5);
    buildSeatedPatron(-0.75, -2.78, false, 2.4);

    // Bartender behind counter (z = -3.72)
    const bartender = new THREE.Group();
    const btTorso = new THREE.Mesh(new THREE.BoxGeometry(0.32, 0.56, 0.20), silhouetteMat);
    btTorso.position.set(0, 1.24, 0);
    bartender.add(btTorso);
    const btHead = new THREE.Mesh(new THREE.BoxGeometry(0.18, 0.20, 0.18), silhouetteMat);
    btHead.position.set(0, 1.62, 0);
    bartender.add(btHead);
    bartender.position.set(0.28, 0, -3.72);
    this.midgroundGroup.add(bartender);
    this.interiorPatrons.push({ group: bartender, phase: 4.1 });

    // 6. Front Window Frame, Slim Steel Mullions, Half-Pulled Venetian Blinds & Subtle Translucent Rain Glass!
    // Lower brick/steel dado wall beneath window (y = 0 .. 0.64)
    const dado = new THREE.Mesh(new THREE.BoxGeometry(5.45, 0.64, 0.22), steelMat);
    dado.position.set(-1.1, 0.32, -1.85);
    this.midgroundGroup.add(dado);

    // Left & right structural framing columns at x = -3.78 and x = +1.58
    const colL = new THREE.Mesh(new THREE.BoxGeometry(0.26, 4.35, 0.36), steelMat);
    colL.position.set(-3.78, 2.18, -1.85);
    this.midgroundGroup.add(colL);
    const colR = new THREE.Mesh(new THREE.BoxGeometry(0.26, 4.35, 0.36), steelMat);
    colR.position.set(1.58, 2.18, -1.85);
    this.midgroundGroup.add(colR);

    // Slim vertical steel window mullions + horizontal transom bar
    for (const mx of [-2.02, -0.22]) {
      const mullion = new THREE.Mesh(new THREE.BoxGeometry(0.075, 1.98, 0.14), steelMat);
      mullion.position.set(mx, 1.62, -1.85);
      this.midgroundGroup.add(mullion);
    }
    const transom = new THREE.Mesh(new THREE.BoxGeometry(5.2, 0.065, 0.12), steelMat);
    transom.position.set(-1.1, 2.08, -1.85);
    this.midgroundGroup.add(transom);

    // Half-pulled horizontal Venetian blinds across the top of the diner window (y = 2.16 .. 2.54)
    const blindMat = this.createArchMaterial({ baseColor: '#2a221f', roughness: 0.65, planeId: 1 });
    for (let by = 2.16; by <= 2.54; by += 0.085) {
      const slat = new THREE.Mesh(new THREE.BoxGeometry(5.12, 0.036, 0.06), blindMat);
      slat.position.set(-1.1, by, -1.94);
      slat.rotation.x = 0.35;
      this.midgroundGroup.add(slat);
    }

    // Subtle glossy translucent window glass pane (catches cool/warm street specular!)
    const glassMat = this.createArchMaterial({
      baseColor: '#7cb8cc',
      roughness: 0.08,
      opacity: 0.10,
      transparent: true,
      depthWrite: false,
      planeId: 1,
    });
    const glass = new THREE.Mesh(new THREE.PlaneGeometry(5.18, 1.94), glassMat);
    glass.position.set(-1.1, 1.61, -1.84);
    this.midgroundGroup.add(glass);

    // Sloped corrugated wet rain awning over SYNTH-BAR
    const awning = new THREE.Mesh(new THREE.BoxGeometry(5.55, 0.14, 0.96), rustMat);
    awning.position.set(-1.1, 2.66, -1.42);
    awning.rotation.x = 0.22;
    this.midgroundGroup.add(awning);

    // Upper facade band above the recessed window (y = 2.65 .. 4.08 — low enough to frame the majestic skyline & monorail!)
    const upperBandMat = this.createArchMaterial({
      baseColor: '#19222e',
      roughness: 0.68,
      planeId: 1,
    });
    const upperBand = new THREE.Mesh(new THREE.BoxGeometry(5.52, 1.44, 2.55), upperBandMat);
    upperBand.position.set(-1.1, 3.36, -3.10);
    this.midgroundGroup.add(upperBand);

    // Protruding 3D "SYNTH-BAR" Neon Sign mounted on iron standoff brackets!
    const barSignTex = createSynthBarSignTexture();
    const barSignMat = this.createArchMaterial({
      albedoMap: barSignTex.albedo,
      emissionMap: barSignTex.emission,
      emissiveIntensity: 2.55,
      roughness: 0.35,
      planeId: 1,
    });
    const barSignBox = new THREE.Mesh(new THREE.BoxGeometry(3.55, 0.84, 0.16), steelMat);
    barSignBox.position.set(-1.1, 3.26, -1.52);
    this.midgroundGroup.add(barSignBox);
    const barSignFace = new THREE.Mesh(new THREE.PlaneGeometry(3.48, 0.78), barSignMat);
    barSignFace.position.set(-1.1, 3.26, -1.43);
    this.midgroundGroup.add(barSignFace);

    // Iron standoff brackets holding the SYNTH-BAR sign out from the wall
    for (const bx of [-2.45, 0.25]) {
      const bracket = new THREE.Mesh(new THREE.BoxGeometry(0.08, 0.08, 0.42), steelMat);
      bracket.position.set(bx, 3.26, -1.72);
      this.midgroundGroup.add(bracket);
    }

    // Crisp rooftop parapet cornice + wrought-iron balcony railing + humming AC unit & roof antenna (leaves sky OPEN!)
    const cornice = new THREE.Mesh(new THREE.BoxGeometry(5.68, 0.14, 0.36), rustMat);
    cornice.position.set(-1.1, 4.10, -1.86);
    this.midgroundGroup.add(cornice);

    const balcRail = new THREE.Mesh(new THREE.BoxGeometry(3.4, 0.045, 0.045), steelMat);
    balcRail.position.set(-1.55, 4.62, -1.94);
    this.midgroundGroup.add(balcRail);
    for (let px = -3.2; px <= 0.15; px += 0.42) {
      const post = new THREE.Mesh(new THREE.BoxGeometry(0.032, 0.50, 0.032), steelMat);
      post.position.set(px, 4.37, -1.94);
      this.midgroundGroup.add(post);
    }

    // Exterior AC unit box + subtle glowing red-amber status LED perched on Synth-Bar roof edge
    const acBox = new THREE.Mesh(new THREE.BoxGeometry(0.68, 0.46, 0.38), steelMat);
    acBox.position.set(0.75, 4.34, -2.12);
    this.midgroundGroup.add(acBox);
    const ledMat = this.createArchMaterial({
      baseColor: '#ff5238',
      emissiveColor: '#ff3420',
      emissiveIntensity: 3.0,
      planeId: 1,
    });
    const acLed = new THREE.Mesh(new THREE.BoxGeometry(0.05, 0.05, 0.05), ledMat);
    acLed.position.set(0.98, 4.44, -1.92);
    this.midgroundGroup.add(acLed);

    // Rooftop comms antenna silhouette on Synth-Bar corner
    const roofMast = new THREE.Mesh(new THREE.CylinderGeometry(0.02, 0.035, 1.35, 5), steelMat);
    roofMast.position.set(-3.45, 4.78, -2.25);
    this.midgroundGroup.add(roofMast);

    // Vertical protruding "24H / 酒光" corner blade neon sign (nudged cleanly left of alley so ZERO overlap with 夜城09!)
    const bladeTex = createVerticalBladeSignTexture();
    const bladeMat = this.createArchMaterial({
      albedoMap: bladeTex.albedo,
      emissionMap: bladeTex.emission,
      emissiveIntensity: 2.55,
      roughness: 0.3,
      planeId: 1,
    });
    const bladeBox = new THREE.Mesh(new THREE.BoxGeometry(0.42, 1.28, 0.14), steelMat);
    bladeBox.position.set(1.36, 3.55, -1.32);
    this.midgroundGroup.add(bladeBox);
    const bladeFront = new THREE.Mesh(new THREE.PlaneGeometry(0.38, 1.22), bladeMat);
    bladeFront.position.set(1.36, 3.55, -1.24);
    this.midgroundGroup.add(bladeFront);
    const bladeBracket = new THREE.Mesh(new THREE.BoxGeometry(0.08, 0.08, 0.55), steelMat);
    bladeBracket.position.set(1.36, 3.85, -1.62);
    this.midgroundGroup.add(bladeBracket);
  }

  private buildDeepBacklitAlley(): void {
    // DEEP BACKLIT CYBERPUNK SIDE ALLEY CANYON (x = +1.70 .. +3.95, z = -1.80 .. -11.80)!
    // Damp brick receding side walls + overhead crisscrossing pipes/cables + vertical "夜 城 09" Kanji neon!
    const alleyTex = createAlleyWallTextures();
    const alleyWallMat = this.createArchMaterial({
      albedoMap: alleyTex.albedo,
      normalMap: alleyTex.normal,
      emissionMap: alleyTex.emission,
      emissiveIntensity: 1.8,
      roughness: 0.44, // damp glistening brick!
      planeId: 1,
    });
    const pipeMat = this.createArchMaterial({ baseColor: '#171f2b', roughness: 0.55, planeId: 1 });

    // Left receding brick alley wall (x = +1.68, z = -1.8 .. -11.8, roofline at 4.1m!)
    const leftAlleyWall = new THREE.Mesh(new THREE.PlaneGeometry(10.0, 4.15), alleyWallMat);
    leftAlleyWall.rotation.y = Math.PI * 0.5;
    leftAlleyWall.position.set(1.68, 2.08, -6.8);
    this.midgroundGroup.add(leftAlleyWall);

    // Right receding brick alley wall (x = +3.96, z = -1.8 .. -11.8, roofline at 4.25m!)
    const rightAlleyWall = new THREE.Mesh(new THREE.PlaneGeometry(10.0, 4.25), alleyWallMat);
    rightAlleyWall.rotation.y = -Math.PI * 0.5;
    rightAlleyWall.position.set(3.96, 2.12, -6.8);
    this.midgroundGroup.add(rightAlleyWall);

    // Crisscrossing overhead dark steel steam pipes above the alley sign (ZERO clipping on 夜城09!)
    const crossPipes: Array<{ y: number; z: number; r: number; rotZ: number }> = [
      { y: 4.12, z: -2.6, r: 0.065, rotZ: 0.03 },
      { y: 4.38, z: -3.7, r: 0.055, rotZ: -0.05 },
      { y: 3.95, z: -6.4, r: 0.065, rotZ: 0.04 },
      { y: 4.25, z: -8.0, r: 0.07, rotZ: -0.04 },
    ];
    for (const cp of crossPipes) {
      const pipe = new THREE.Mesh(new THREE.CylinderGeometry(cp.r, cp.r, 2.38, 7), pipeMat);
      pipe.rotation.z = Math.PI * 0.5 + cp.rotZ;
      pipe.position.set(2.82, cp.y, cp.z);
      this.midgroundGroup.add(pipe);
    }

    // Hanging overhead alley cables
    for (let i = 0; i < 3; i++) {
      const cz = -2.4 - i * 1.45;
      const pts: THREE.Vector3[] = [];
      for (let k = 0; k <= 8; k++) {
        const t = k / 8;
        const x = 1.7 + 2.26 * t;
        const sag = Math.sin(t * Math.PI) * (0.22 + i * 0.05);
        pts.push(new THREE.Vector3(x, 4.15 - sag, cz));
      }
      const curve = new THREE.CatmullRomCurve3(pts);
      const cable = new THREE.Mesh(new THREE.TubeGeometry(curve, 10, 0.016, 4, false), pipeMat);
      this.midgroundGroup.add(cable);
    }

    // Iconic Vertical Pixel-Kanji Neon Sign ("夜 城 09") cleanly framed & 100% unobstructed inside the canyon!
    const neonTex = createAlleyNeonSignTexture();
    const neonMat = this.createArchMaterial({
      albedoMap: neonTex.albedo,
      emissionMap: neonTex.emission,
      emissiveIntensity: 3.1,
      roughness: 0.25,
      planeId: 1,
    });
    const signFrame = new THREE.Mesh(new THREE.BoxGeometry(0.84, 2.28, 0.12), pipeMat);
    signFrame.position.set(2.86, 2.66, -5.52);
    this.midgroundGroup.add(signFrame);
    const signFace = new THREE.Mesh(new THREE.PlaneGeometry(0.78, 2.20), neonMat);
    signFace.position.set(2.86, 2.66, -5.45);
    this.midgroundGroup.add(signFace);

    // Supporting steel horizontal mount struts from both alley walls to the hanging neon sign
    for (const sy of [3.45, 1.92]) {
      const strut = new THREE.Mesh(new THREE.BoxGeometry(2.26, 0.045, 0.045), pipeMat);
      strut.position.set(2.82, sy, -5.54);
      this.midgroundGroup.add(strut);
    }

    // Glowing cold cyan backlit mist screen deep at the back of the alley (z = -10.8) to silhouette walkers!
    const mistGlowMat = this.createArchMaterial({
      baseColor: '#22c8d8',
      emissiveColor: '#18b8d0',
      emissiveIntensity: 1.65,
      opacity: 0.55,
      transparent: true,
      depthWrite: false,
      planeId: 0,
    });
    const alleyGlowBack = new THREE.Mesh(new THREE.PlaneGeometry(2.4, 4.6), mistGlowMat);
    alleyGlowBack.position.set(2.82, 2.2, -10.8);
    this.midgroundGroup.add(alleyGlowBack);

    // Alley steam vent right near the backlit mouth
    this.steamVentPositions.push(new THREE.Vector3(2.85, 0.28, -3.4));
  }

  private buildFlankingArchitectureAndUpperStories(): void {
    const stationTex = createSector09StationTextures();
    const termTex = createTerminalWallTextures();
    const upperTex2 = createUpperStoryTextures(2);
    const upperTex3 = createUpperStoryTextures(3);

    const steelMat = this.createArchMaterial({ baseColor: '#1e2632', roughness: 0.55, planeId: 1 });
    const rustMat = this.createArchMaterial({ baseColor: '#3a2a24', roughness: 0.72, planeId: 1 });
    const curbMat = this.createArchMaterial({ baseColor: '#222b36', roughness: 0.74, planeId: 1 });

    // Left Building: SECTOR 09 Station (x = -10.2 .. -3.8, roofline at 3.85m so skyline + water tank silhouette shine!)
    const stationMat = this.createArchMaterial({
      albedoMap: stationTex.albedo,
      normalMap: stationTex.normal,
      emissionMap: stationTex.emission,
      emissiveIntensity: 1.95,
      roughness: 0.64,
      planeId: 1,
    });
    const leftBldg = new THREE.Mesh(new THREE.BoxGeometry(6.4, 3.88, 2.4), stationMat);
    leftBldg.position.set(-7.0, 1.94, -3.35);
    this.midgroundGroup.add(leftBldg);

    // Left rooftop water tank silhouette + stepped far-left 2nd story (strictly x < -6.6 so center sky stays wide open!)
    const leftUpperMat = this.createArchMaterial({
      albedoMap: upperTex2.albedo,
      normalMap: upperTex2.normal,
      emissionMap: upperTex2.emission,
      emissiveIntensity: 1.35,
      roughness: 0.7,
      planeId: 1,
    });
    const leftUpper = new THREE.Mesh(new THREE.BoxGeometry(3.4, 1.85, 2.1), leftUpperMat);
    leftUpper.position.set(-8.6, 4.80, -3.65);
    this.midgroundGroup.add(leftUpper);

    // Iconic rooftop wooden/steel water tower silhouette perched on left building roof (y = 3.9 .. 5.2)!
    for (const lx of [-5.55, -5.05]) {
      const leg = new THREE.Mesh(new THREE.CylinderGeometry(0.04, 0.05, 0.55, 6), steelMat);
      leg.position.set(lx, 4.15, -3.25);
      this.midgroundGroup.add(leg);
    }
    const tankBody = new THREE.Mesh(new THREE.CylinderGeometry(0.46, 0.48, 0.78, 10), rustMat);
    tankBody.position.set(-5.30, 4.78, -3.25);
    this.midgroundGroup.add(tankBody);
    const tankCap = new THREE.Mesh(new THREE.ConeGeometry(0.52, 0.28, 10), steelMat);
    tankCap.position.set(-5.30, 5.30, -3.25);
    this.midgroundGroup.add(tankCap);

    // Far-left flanking wing (x = -16.5 .. -10.2)
    const farLeft = new THREE.Mesh(new THREE.BoxGeometry(6.4, 4.6, 2.2), leftUpperMat);
    farLeft.position.set(-13.4, 2.3, -3.4);
    this.midgroundGroup.add(farLeft);

    // Right Building (east of deep alley!): DATA HUB // 09 (x = +3.96 .. +10.36, roofline at 4.18m!)
    const termMat = this.createArchMaterial({
      albedoMap: termTex.albedo,
      normalMap: termTex.normal,
      emissionMap: termTex.emission,
      emissiveIntensity: 2.05,
      roughness: 0.62,
      planeId: 1,
    });
    const rightBldg = new THREE.Mesh(new THREE.BoxGeometry(6.4, 4.18, 2.4), termMat);
    rightBldg.position.set(7.16, 2.09, -3.25);
    this.midgroundGroup.add(rightBldg);

    // Asymmetric far-right 2nd-story penthouse (x > +6.8 so central-right megastructures & searchlight shine cleanly!)
    const rightUpperMat = this.createArchMaterial({
      albedoMap: upperTex3.albedo,
      normalMap: upperTex3.normal,
      emissionMap: upperTex3.emission,
      emissiveIntensity: 1.35,
      roughness: 0.68,
      planeId: 1,
    });
    const rightUpper = new THREE.Mesh(new THREE.BoxGeometry(3.5, 1.95, 2.1), rightUpperMat);
    rightUpper.position.set(8.6, 5.12, -3.55);
    this.midgroundGroup.add(rightUpper);

    // Rooftop iron fire-escape railing + comms antenna & dish silhouette perched at y = 4.2..5.4
    const feDeck1 = new THREE.Mesh(new THREE.BoxGeometry(2.1, 0.08, 0.56), steelMat);
    feDeck1.position.set(5.2, 4.22, -2.06);
    this.midgroundGroup.add(feDeck1);
    const feRail1 = new THREE.Mesh(new THREE.BoxGeometry(2.1, 0.04, 0.04), steelMat);
    feRail1.position.set(5.2, 4.74, -1.82);
    this.midgroundGroup.add(feRail1);
    for (let px = 4.25; px <= 6.2; px += 0.48) {
      const p = new THREE.Mesh(new THREE.BoxGeometry(0.032, 0.52, 0.032), steelMat);
      p.position.set(px, 4.48, -1.82);
      this.midgroundGroup.add(p);
    }

    const mast = new THREE.Mesh(new THREE.CylinderGeometry(0.025, 0.045, 1.45, 6), steelMat);
    mast.position.set(4.55, 4.92, -2.65);
    this.midgroundGroup.add(mast);

    // Far-right flanking wing
    const farRight = new THREE.Mesh(new THREE.BoxGeometry(6.4, 4.5, 2.2), stationMat);
    farRight.position.set(13.5, 2.25, -3.35);
    this.midgroundGroup.add(farRight);

    // Segmented sidewalk curbs (leaving open flush asphalt entrance into the deep backlit alley x = +1.7..+3.95!)
    const curbLeft = new THREE.Mesh(new THREE.BoxGeometry(11.8, 0.13, 0.85), curbMat);
    curbLeft.position.set(-4.2, 0.065, -1.52);
    this.midgroundGroup.add(curbLeft);

    const curbRight = new THREE.Mesh(new THREE.BoxGeometry(10.5, 0.13, 0.85), curbMat);
    curbRight.position.set(9.2, 0.065, -1.52);
    this.midgroundGroup.add(curbRight);

    // Rotating industrial exhaust fans mounted on facades
    const fanPositions = [
      new THREE.Vector3(8.55, 2.78, -1.96),
      new THREE.Vector3(-4.45, 3.62, -2.06),
    ];
    for (const pos of fanPositions) {
      const fanHousing = new THREE.Mesh(new THREE.BoxGeometry(0.88, 0.88, 0.22), steelMat);
      fanHousing.position.copy(pos);
      this.midgroundGroup.add(fanHousing);
      const rotor = new THREE.Group();
      rotor.position.set(pos.x, pos.y, pos.z + 0.13);
      for (let b = 0; b < 4; b++) {
        const blade = new THREE.Mesh(new THREE.BoxGeometry(0.68, 0.12, 0.04), rustMat);
        blade.rotation.z = (b * Math.PI) / 4;
        rotor.add(blade);
      }
      this.rotatingFans.push(rotor);
      this.midgroundGroup.add(rotor);
    }
  }

  private buildParkedCyberCoupe(): void {
    // Iconic 1980s Wedge Retro-Futuristic Cyber-Coupe / DeLorean Spinner parked curbside at x = -4.95, z = -0.82!
    // Faces LEFT (-X) so its sculpted louvered rear deck & full-width glowing CRIMSON LED taillight bar
    // face right (+X) toward the center of the frame, painting rich red light onto the wet puddle!
    const car = new THREE.Group();
    const hullMat = this.createArchMaterial({ baseColor: '#2a384a', roughness: 0.22, planeId: 1 });
    const darkTrimMat = this.createArchMaterial({ baseColor: '#131b26', roughness: 0.58, planeId: 1 });
    const glassMat = this.createArchMaterial({
      baseColor: '#2c546e',
      emissiveColor: '#1e5870',
      emissiveIntensity: 0.72,
      roughness: 0.10,
      planeId: 1,
    });
    const tailRedMat = this.createArchMaterial({
      baseColor: '#ff3652',
      emissiveColor: '#ff1e3e',
      emissiveIntensity: 4.8,
      planeId: 1,
    });
    const markerAmberMat = this.createArchMaterial({
      baseColor: '#ffbe48',
      emissiveColor: '#f49a24',
      emissiveIntensity: 3.2,
      planeId: 1,
    });
    const headDimMat = this.createArchMaterial({
      baseColor: '#d2f4ff',
      emissiveColor: '#90e2ff',
      emissiveIntensity: 2.2,
      planeId: 1,
    });

    // Lower chassis body (2.95m long, sleek low-slung 0.44m beltline)
    const lowerBody = new THREE.Mesh(new THREE.BoxGeometry(2.95, 0.42, 1.18), hullMat);
    lowerBody.position.set(0, 0.46, 0);
    car.add(lowerBody);

    // Lower front air-dam / side skirts
    const skirt = new THREE.Mesh(new THREE.BoxGeometry(2.85, 0.12, 1.22), darkTrimMat);
    skirt.position.set(0, 0.22, 0);
    car.add(skirt);

    // Wedge sloped front nose (-X)
    const nose = new THREE.Mesh(new THREE.BoxGeometry(0.95, 0.28, 1.14), hullMat);
    nose.position.set(-1.12, 0.50, 0);
    nose.rotation.z = 0.18;
    car.add(nose);

    // Tapered angular DeLorean / Spinner greenhouse cabin
    const cabin = new THREE.Mesh(new THREE.BoxGeometry(1.42, 0.36, 0.98), glassMat);
    cabin.position.set(0.18, 0.82, 0);
    car.add(cabin);
    const roof = new THREE.Mesh(new THREE.BoxGeometry(1.02, 0.06, 0.96), hullMat);
    roof.position.set(0.14, 1.01, 0);
    car.add(roof);

    // Sloped rear fastback deck with iconic 1980s horizontal dark louvers (+X rear!)
    const rearDeck = new THREE.Mesh(new THREE.BoxGeometry(0.86, 0.28, 1.04), hullMat);
    rearDeck.position.set(1.02, 0.78, 0);
    rearDeck.rotation.z = -0.32;
    car.add(rearDeck);
    for (let li = 0; li < 4; li++) {
      const louver = new THREE.Mesh(new THREE.BoxGeometry(0.14, 0.04, 0.96), darkTrimMat);
      louver.position.set(0.76 + li * 0.16, 0.90 - li * 0.055, 0);
      car.add(louver);
    }

    // Iconic Full-Width Glowing Crimson LED Taillight Bar on +X rear (+ subtle wrap-around side edge!)
    const tailHousing = new THREE.Mesh(new THREE.BoxGeometry(0.08, 0.18, 1.16), darkTrimMat);
    tailHousing.position.set(1.48, 0.56, 0);
    car.add(tailHousing);
    const tailBar = new THREE.Mesh(new THREE.BoxGeometry(0.10, 0.10, 1.12), tailRedMat);
    tailBar.position.set(1.50, 0.57, 0);
    car.add(tailBar);
    // Side-facing crimson wrap-around taillight glow visible directly to camera!
    const tailSide = new THREE.Mesh(new THREE.BoxGeometry(0.28, 0.09, 0.06), tailRedMat);
    tailSide.position.set(1.36, 0.57, 0.58);
    car.add(tailSide);

    // Soft glowing amber side marker light near front fender
    const marker = new THREE.Mesh(new THREE.BoxGeometry(0.16, 0.055, 0.05), markerAmberMat);
    marker.position.set(-1.18, 0.42, 0.59);
    car.add(marker);

    // Subtle recessed cool-white slit headlights on -X front
    const headSlit = new THREE.Mesh(new THREE.BoxGeometry(0.08, 0.07, 1.02), headDimMat);
    headSlit.position.set(-1.52, 0.46, 0);
    car.add(headSlit);

    // Four dark tires grounded flush on y = 0 + metallic turbine rims
    const rimMat = this.createArchMaterial({ baseColor: '#425264', roughness: 0.35, planeId: 1 });
    for (const wx of [-0.94, 0.92]) {
      for (const wz of [-0.52, 0.52]) {
        const tire = new THREE.Mesh(new THREE.CylinderGeometry(0.25, 0.25, 0.18, 12), darkTrimMat);
        tire.rotation.x = Math.PI * 0.5;
        tire.position.set(wx, 0.25, wz);
        car.add(tire);
        const rim = new THREE.Mesh(new THREE.CylinderGeometry(0.14, 0.14, 0.19, 8), rimMat);
        rim.rotation.x = Math.PI * 0.5;
        rim.position.set(wx, 0.25, wz);
        car.add(rim);
      }
    }

    // Position parked along left curb, slightly angled 6° so both rear crimson bar & side silhouette shine!
    car.position.set(-5.05, 0.0, -0.82);
    car.rotation.y = -0.10;
    this.midgroundGroup.add(car);

    // Warm subtle tailpipe exhaust steam rising behind the parked cyber-coupe!
    this.steamVentPositions.push(new THREE.Vector3(-3.55, 0.24, -0.78));
  }

  private buildStreetPropsAndVending(): void {
    const steelMat = this.createArchMaterial({ baseColor: '#1f2834', roughness: 0.58, planeId: 1 });
    const rustMat = this.createArchMaterial({ baseColor: '#3c2c24', roughness: 0.72, planeId: 1 });

    // 1. Cyber Vending Machine Bank tucked right beside DATA HUB (x = +4.48 & +5.22, z = -1.62)
    for (let vi = 0; vi < 2; vi++) {
      const vTex = createVendingMachineTexture(vi);
      const vMat = this.createArchMaterial({
        albedoMap: vTex.albedo,
        emissionMap: vTex.emission,
        emissiveIntensity: 2.1,
        roughness: 0.35,
        planeId: 1,
      });
      this.flickeringScreens.push({ mat: vMat, baseInt: 2.1, phase: vi * 2.7 + 0.5 });

      const vx = 4.46 + vi * 0.74;
      const body = new THREE.Mesh(new THREE.BoxGeometry(0.66, 1.54, 0.52), steelMat);
      body.position.set(vx, 0.84, -1.72);
      this.midgroundGroup.add(body);
      const face = new THREE.Mesh(new THREE.PlaneGeometry(0.62, 1.48), vMat);
      face.position.set(vx, 0.84, -1.45);
      this.midgroundGroup.add(face);
    }

    // 2. Dark weathered metal dumpster tucked on right sidewalk (x = 7.95, z = -1.55)
    const dumpBody = new THREE.Mesh(new THREE.BoxGeometry(1.18, 0.82, 0.68), steelMat);
    dumpBody.position.set(7.95, 0.48, -1.56);
    this.midgroundGroup.add(dumpBody);
    const dumpLid = new THREE.Mesh(new THREE.BoxGeometry(1.22, 0.12, 0.72), rustMat);
    dumpLid.position.set(7.95, 0.92, -1.56);
    dumpLid.rotation.x = 0.08;
    this.midgroundGroup.add(dumpLid);

    // 3. Low wet roadside bollards with subtle glowing amber warning LEDs
    const ledAmberMat = this.createArchMaterial({
      baseColor: '#ffba44',
      emissiveColor: '#f49a24',
      emissiveIntensity: 2.8,
      planeId: 1,
    });
    for (const bx of [-3.35, 1.52, 4.08]) {
      const post = new THREE.Mesh(new THREE.CylinderGeometry(0.055, 0.065, 0.62, 8), steelMat);
      post.position.set(bx, 0.31, -1.24);
      this.midgroundGroup.add(post);
      const band = new THREE.Mesh(new THREE.CylinderGeometry(0.06, 0.06, 0.06, 8), ledAmberMat);
      band.position.set(bx, 0.52, -1.24);
      this.midgroundGroup.add(band);
    }

    // 4. Vertical industrial steam pipes + ground manhole steam vents
    for (const px of [-3.82, 3.98, 9.2]) {
      const pipe = new THREE.Mesh(new THREE.CylinderGeometry(0.09, 0.09, 4.4, 8), rustMat);
      pipe.position.set(px, 2.2, -1.78);
      this.midgroundGroup.add(pipe);
    }
    this.steamVentPositions.push(new THREE.Vector3(-2.85, 0.18, -1.22));
    this.steamVentPositions.push(new THREE.Vector3(6.25, 0.18, -1.35));

    // 5. Overhead sagging wet street power cables spanning poles
    const cableMat = this.createArchMaterial({ baseColor: '#101620', roughness: 0.85, planeId: 1 });
    for (let seg = 0; seg < 2; seg++) {
      const xStart = seg === 0 ? -5.8 : 0.4;
      const xEnd = seg === 0 ? 0.4 : 6.4;
      const pts: THREE.Vector3[] = [];
      for (let i = 0; i <= 10; i++) {
        const t = i / 10;
        const x = xStart + (xEnd - xStart) * t;
        const sag = Math.sin(t * Math.PI) * 0.44;
        pts.push(new THREE.Vector3(x, 4.52 - sag, -1.12));
      }
      const curve = new THREE.CatmullRomCurve3(pts);
      const tube = new THREE.Mesh(new THREE.TubeGeometry(curve, 12, 0.02, 5, false), cableMat);
      this.midgroundGroup.add(tube);
    }
  }

  private buildStreetlamps(): void {
    const poleMat = this.createArchMaterial({ baseColor: '#1e2734', roughness: 0.55, planeId: 1 });
    const lampXs = [-5.8, 0.4, 6.4];

    for (const lx of lampXs) {
      const pole = new THREE.Mesh(new THREE.CylinderGeometry(0.055, 0.085, 4.65, 8), poleMat);
      pole.position.set(lx, 2.32, -1.34);
      this.midgroundGroup.add(pole);

      const arm = new THREE.Mesh(new THREE.BoxGeometry(0.08, 0.075, 1.05), poleMat);
      arm.position.set(lx, 4.58, -0.82);
      this.midgroundGroup.add(arm);

      const hood = new THREE.Mesh(new THREE.BoxGeometry(0.42, 0.12, 0.28), poleMat);
      hood.position.set(lx, 4.54, -0.34);
      this.midgroundGroup.add(hood);

      const bulbMat = this.createArchMaterial({
        baseColor: '#ffe6ad',
        emissiveColor: '#ffaa38',
        emissiveIntensity: 4.2,
        planeId: 1,
      });
      this.streetLampBulbs.push(bulbMat);
      const bulb = new THREE.Mesh(new THREE.BoxGeometry(0.32, 0.07, 0.18), bulbMat);
      bulb.position.set(lx, 4.46, -0.34);
      this.midgroundGroup.add(bulb);
    }
  }

  private buildArticulatedMonorail(): void {
    // 3-Car Streamlined Elevated Cyberpunk Monorail Train gliding across viaduct (z = -6.55, y = 3.92)!
    const bodyMat = this.createArchMaterial({ baseColor: '#161f2c', roughness: 0.38, planeId: 0 });
    const trimMat = this.createArchMaterial({ baseColor: '#0e151f', roughness: 0.65, planeId: 0 });
    const windowMat = this.createArchMaterial({
      baseColor: '#9cf6ff',
      emissiveColor: '#4ce6f2',
      emissiveIntensity: 2.35,
      planeId: 0,
    });
    const headMat = this.createArchMaterial({
      baseColor: '#f2fcff',
      emissiveColor: '#d4f6ff',
      emissiveIntensity: 5.5,
      planeId: 0,
    });
    const tailMat = this.createArchMaterial({
      baseColor: '#ff3c56',
      emissiveColor: '#ff1e3e',
      emissiveIntensity: 4.8,
      planeId: 0,
    });

    const carOffsets = [-3.15, 0.0, 3.15];
    for (let ci = 0; ci < carOffsets.length; ci++) {
      const cx = carOffsets[ci];
      const hull = new THREE.Mesh(new THREE.BoxGeometry(2.92, 0.64, 0.92), bodyMat);
      hull.position.set(cx, 0, 0);
      this.hoverCarGroup.add(hull);

      // Continuous segmented cyan-white illuminated passenger windows
      for (let wi = -1.0; wi <= 1.01; wi += 0.5) {
        const win = new THREE.Mesh(new THREE.BoxGeometry(0.38, 0.20, 0.95), windowMat);
        win.position.set(cx + wi, 0.10, 0);
        this.hoverCarGroup.add(win);
      }

      // Articulated bellows coupler between cars
      if (ci < carOffsets.length - 1) {
        const coupler = new THREE.Mesh(new THREE.BoxGeometry(0.28, 0.52, 0.78), trimMat);
        coupler.position.set(cx + 1.57, -0.02, 0);
        this.hoverCarGroup.add(coupler);
      }
    }

    // Sloped aerodynamic nose on lead car (+X) + blazing dual headlights
    const nose = new THREE.Mesh(new THREE.BoxGeometry(0.42, 0.52, 0.88), bodyMat);
    nose.position.set(4.72, -0.04, 0);
    nose.rotation.z = -0.22;
    this.hoverCarGroup.add(nose);

    const headL = new THREE.Mesh(new THREE.BoxGeometry(0.14, 0.14, 0.22), headMat);
    headL.position.set(4.94, -0.10, 0.24);
    const headR = new THREE.Mesh(new THREE.BoxGeometry(0.14, 0.14, 0.22), headMat);
    headR.position.set(4.94, -0.10, -0.24);
    this.hoverCarGroup.add(headL, headR);

    // Glowing crimson tail bar on rear car (-X)
    const tail = new THREE.Mesh(new THREE.BoxGeometry(0.14, 0.16, 0.78), tailMat);
    tail.position.set(-4.64, -0.04, 0);
    this.hoverCarGroup.add(tail);

    this.hoverCarGroup.position.set(this.hoverCarX, 4.74, -6.82);
    this.backgroundGroup.add(this.hoverCarGroup);
  }

  private buildUmbrellaPedestrians(): void {
    // 3 Animated Dark Silhouette Pedestrians holding softly glowing translucent rain umbrellas!
    // One strolling across the deep backlit side-alley (z = -4.6), two walking along the elevated far walkway!
    const silMat = this.createArchMaterial({ baseColor: '#0e141e', roughness: 0.85, planeId: 1 });
    const umbCyanMat = this.createArchMaterial({
      baseColor: '#72edf2',
      emissiveColor: '#36ccd8',
      emissiveIntensity: 1.05,
      opacity: 0.78,
      transparent: true,
      side: THREE.DoubleSide,
      planeId: 1,
    });
    const umbWarmMat = this.createArchMaterial({
      baseColor: '#ffe0a8',
      emissiveColor: '#e0963c',
      emissiveIntensity: 0.95,
      opacity: 0.78,
      transparent: true,
      side: THREE.DoubleSide,
      planeId: 1,
    });

    const configs = [
      // Alley walker crossing directly in front of the glowing "夜 城 09" alley neon!
      { x: 2.55, y: 0.0, z: -4.45, minX: 1.95, maxX: 3.65, speed: 0.62, dir: 1, warm: false, scale: 0.94 },
      // Second deep alley pedestrian further back
      { x: 3.35, y: 0.0, z: -7.1, minX: 2.0, maxX: 3.6, speed: 0.48, dir: -1, warm: true, scale: 0.90 },
      // Far elevated viaduct commuter silhouette
      { x: -1.8, y: 4.46, z: -6.42, minX: -7.5, maxX: 7.5, speed: 0.85, dir: 1, warm: false, scale: 0.78 },
    ];

    for (let i = 0; i < configs.length; i++) {
      const cfg = configs[i];
      const g = new THREE.Group();

      // Coat torso + head
      const body = new THREE.Mesh(new THREE.BoxGeometry(0.24, 0.74, 0.18), silMat);
      body.position.set(0, 0.92, 0);
      g.add(body);
      const head = new THREE.Mesh(new THREE.BoxGeometry(0.16, 0.18, 0.16), silMat);
      head.position.set(0, 1.40, 0);
      g.add(head);

      // Animated legs
      const legL = new THREE.Group();
      legL.position.set(0, 0.56, 0.04);
      const legLM = new THREE.Mesh(new THREE.BoxGeometry(0.09, 0.56, 0.09), silMat);
      legLM.position.y = -0.28;
      legL.add(legLM);
      g.add(legL);

      const legR = new THREE.Group();
      legR.position.set(0, 0.56, -0.04);
      const legRM = new THREE.Mesh(new THREE.BoxGeometry(0.09, 0.56, 0.09), silMat);
      legRM.position.y = -0.28;
      legR.add(legRM);
      g.add(legR);

      // Umbrella handle + translucent softly-lit dome canopy
      const pole = new THREE.Mesh(new THREE.CylinderGeometry(0.015, 0.015, 0.72, 5), silMat);
      pole.position.set(0.06, 1.46, 0.05);
      g.add(pole);

      const dome = new THREE.Mesh(
        new THREE.ConeGeometry(0.46, 0.22, 8, 1, true),
        cfg.warm ? umbWarmMat : umbCyanMat
      );
      dome.position.set(0.06, 1.78, 0.05);
      g.add(dome);

      g.scale.setScalar(cfg.scale);
      g.position.set(cfg.x, cfg.y, cfg.z);
      this.midgroundGroup.add(g);

      this.umbrellaWalkers.push({
        group: g,
        legL,
        legR,
        minX: cfg.minX,
        maxX: cfg.maxX,
        speed: cfg.speed,
        dir: cfg.dir,
        phase: i * 2.1,
        baseY: cfg.y,
      });
    }
  }

  private buildForegroundSilhouettes(): void {
    // Edge-framed dark foreground steel girders (z = +2.85 .. +3.25) — gently softened by near-DoF!
    // Placed strictly at outer left/right edges so playable hero lane occlusion stays < 6% (< 10% gate).
    const fgMat = this.createArchMaterial({
      baseColor: '#0c121b',
      roughness: 0.78,
      planeId: 2,
    });

    const leftBeam = new THREE.Mesh(new THREE.BoxGeometry(0.44, 6.4, 0.42), fgMat);
    leftBeam.position.set(-6.35, 2.6, 3.05);
    this.foregroundGroup.add(leftBeam);

    const rightBeam = new THREE.Mesh(new THREE.BoxGeometry(0.42, 6.4, 0.42), fgMat);
    rightBeam.position.set(6.65, 2.6, 3.12);
    this.foregroundGroup.add(rightBeam);

    const topTruss = new THREE.Mesh(new THREE.BoxGeometry(18.0, 0.30, 0.36), fgMat);
    topTruss.position.set(0.2, 5.35, 3.0);
    this.foregroundGroup.add(topTruss);

    // Subtle roadside bollard on extreme bottom-right edge
    const bollard = new THREE.Mesh(new THREE.CylinderGeometry(0.10, 0.13, 0.68, 8), fgMat);
    bollard.position.set(5.15, 0.34, 2.95);
    this.foregroundGroup.add(bollard);

    const reflBandMat = this.createArchMaterial({
      baseColor: '#f4a236',
      emissiveColor: '#d4821e',
      emissiveIntensity: 1.0,
      planeId: 2,
    });
    const band = new THREE.Mesh(new THREE.CylinderGeometry(0.11, 0.11, 0.09, 8), reflBandMat);
    band.position.set(5.15, 0.54, 2.95);
    this.foregroundGroup.add(band);
  }

  private initLights(): void {
    // 0, 1, 2: Three Sculpted Sodium Vapor Streetlamps (#F4A236) — TIGHT cinematic cones (22° outer, 8° inner)!
    const lampXs = [-5.8, 0.4, 6.4];
    for (const lx of lampXs) {
      this.dynamicLights.push({
        position: new THREE.Vector3(lx, 4.35, -0.34),
        color: new THREE.Color('#f4a236'),
        intensity: 4.4,
        radius: 9.2,
        direction: new THREE.Vector3(0, -0.97, 0.24).normalize(),
        coneCos: Math.cos(THREE.MathUtils.degToRad(46)),
        innerCos: Math.cos(THREE.MathUtils.degToRad(20)),
      });
      this.spotlights.push({
        position: new THREE.Vector3(lx, 4.40, -0.34),
        direction: new THREE.Vector3(0, -0.98, 0.20).normalize(),
        color: new THREE.Color('#f4a236'),
        intensity: 0.62,
        range: 5.8,
        outerCos: Math.cos(THREE.MathUtils.degToRad(22)),
        innerCos: Math.cos(THREE.MathUtils.degToRad(8)),
      });
    }

    // 3: Rich Warm Tungsten Glow spilling from 3D Recessed SYNTH-BAR storefront onto hero & wet asphalt!
    this.dynamicLights.push({
      position: new THREE.Vector3(-1.1, 1.75, -1.55),
      color: new THREE.Color('#ff9632'),
      intensity: 4.8,
      radius: 8.2,
      direction: new THREE.Vector3(0, -0.22, 0.97).normalize(),
      coneCos: -1.0,
      innerCos: -1.0,
    });

    // 4: Dramatic Cold Electric-Cyan / Teal Backlight pouring out of the Deep Side-Alley (x = +2.84)!
    this.dynamicLights.push({
      position: new THREE.Vector3(2.84, 2.35, -2.05),
      color: new THREE.Color('#28ecf0'),
      intensity: 5.2,
      radius: 9.2,
      direction: new THREE.Vector3(0, -0.22, 0.97).normalize(),
      coneCos: -1.0,
      innerCos: -1.0,
    });

    // 5: Parked Cyber-Coupe Full-Width Crimson Taillight Pool painting the left wet puddle red!
    this.dynamicLights.push({
      position: new THREE.Vector3(-3.55, 0.68, -0.68),
      color: new THREE.Color('#ff2244'),
      intensity: 3.4,
      radius: 5.6,
      direction: new THREE.Vector3(0.6, -0.4, 0.7).normalize(),
      coneCos: -1.0,
      innerCos: -1.0,
    });

    // 6: Sweeping Elevated Monorail Cool-White Headlight Beam
    this.dynamicLights.push({
      position: new THREE.Vector3(0.0, 3.85, -5.2),
      color: new THREE.Color('#d2f4ff'),
      intensity: 4.6,
      radius: 14.5,
      direction: new THREE.Vector3(0.42, -0.40, 0.81).normalize(),
      coneCos: Math.cos(THREE.MathUtils.degToRad(46)),
      innerCos: Math.cos(THREE.MathUtils.degToRad(20)),
    });

    // 7: Hero Electric Plasma Blade dynamic flash burst light (activates during slash!)
    this.dynamicLights.push({
      position: new THREE.Vector3(0, 1.25, 0.35),
      color: new THREE.Color('#70f8ff'),
      intensity: 0.0,
      radius: 6.0,
      direction: new THREE.Vector3(0, -1, 0),
      coneCos: -1.0,
      innerCos: -1.0,
    });

    // Volumetric Spotlight 3: Cold Electric-Cyan Volumetric Backlight pouring straight out of the deep alley!
    this.spotlights.push({
      position: new THREE.Vector3(2.84, 2.85, -7.8),
      direction: new THREE.Vector3(0.0, -0.24, 0.97).normalize(),
      color: new THREE.Color('#28ecf2'),
      intensity: 0.92,
      range: 10.8,
      outerCos: Math.cos(THREE.MathUtils.degToRad(30)),
      innerCos: Math.cos(THREE.MathUtils.degToRad(11)),
    });

    // Volumetric Spotlight 4: Subtle warm amber doorway mist spill from SYNTH-BAR onto the rain!
    this.spotlights.push({
      position: new THREE.Vector3(-1.1, 2.35, -2.1),
      direction: new THREE.Vector3(0.0, -0.45, 0.89).normalize(),
      color: new THREE.Color('#ff9c38'),
      intensity: 0.42,
      range: 4.8,
      outerCos: Math.cos(THREE.MathUtils.degToRad(38)),
      innerCos: Math.cos(THREE.MathUtils.degToRad(15)),
    });
  }

  public update(
    vfxTime: number,
    vfxDt: number,
    hoverCarSpeed: number,
    heroX: number,
    heroFacing: 1 | -1,
    slashLightIntensity: number,
    camPos: THREE.Vector3,
    fogTransmittance: number
  ): void {
    // 1. Rotate industrial exhaust fans smoothly (even during hitstop via vfxDt)
    for (let i = 0; i < this.rotatingFans.length; i++) {
      this.rotatingFans[i].rotation.z += vfxDt * (i === 0 ? 4.2 : -3.1);
    }

    // 2. Sweep giant diagonal sky searchlights slowly behind the megastructure skyline
    for (const sl of this.searchlightPivots) {
      sl.pivot.rotation.z = sl.baseRot + Math.sin(vfxTime * sl.freq + sl.phase) * sl.amp;
    }

    // 3. Pulse red aviation obstacle beacons on skyscraper spires
    for (const b of this.aviationBeacons) {
      const pulse = 0.25 + 0.75 * Math.pow(Math.max(0, Math.sin(vfxTime * b.speed + b.phase)), 2.4);
      b.mat.uniforms.uEmissiveIntensity.value = 1.2 + pulse * 4.4;
    }

    // 4. Subtle realistic flicker on cyber vending machine displays
    for (const scr of this.flickeringScreens) {
      const flk = 0.94 + 0.06 * Math.sin(vfxTime * 11.3 + scr.phase) + 0.04 * Math.sin(vfxTime * 31.7 + scr.phase);
      scr.mat.uniforms.uEmissiveIntensity.value = scr.baseInt * flk;
    }

    // 5. Subtle breathing/nodding life on Synth-Bar interior patrons & bartender
    for (const pat of this.interiorPatrons) {
      pat.group.position.y = Math.sin(vfxTime * 1.9 + pat.phase) * 0.015;
    }

    // 6. Animate umbrella silhouette pedestrians smoothly strolling across backlit alley & viaduct
    for (const w of this.umbrellaWalkers) {
      let nx = w.group.position.x + w.dir * w.speed * vfxDt;
      if (nx > w.maxX) {
        nx = w.maxX;
        w.dir = -1;
      } else if (nx < w.minX) {
        nx = w.minX;
        w.dir = 1;
      }
      w.group.position.x = nx;
      const stride = Math.sin(vfxTime * 5.8 + w.phase);
      w.legL.rotation.z = stride * 0.36;
      w.legR.rotation.z = -stride * 0.36;
      w.group.position.y = w.baseY + Math.abs(stride) * 0.025;
    }

    // 7. Animate 22 distant flying spinner lights cruising between megastructures
    for (const sp of this.flyingSpinners) {
      let nx = sp.group.position.x + sp.dir * sp.speed * vfxDt;
      if (nx > sp.maxX) nx = sp.minX;
      if (nx < sp.minX) nx = sp.maxX;
      sp.group.position.x = nx;
      sp.group.position.y = sp.baseY + Math.sin(vfxTime * 1.4 + sp.bobPhase) * 0.08;
    }

    // 8. Gentle sodium streetlamp filament flicker (tight restrained volumetric cones!)
    for (let i = 0; i < 3; i++) {
      const flicker =
        1.0 +
        0.04 * Math.sin(vfxTime * (7.3 + i * 2.1) + i * 1.9) +
        0.02 * Math.sin(vfxTime * 29.0 + i * 4.7);
      this.dynamicLights[i].intensity = 4.6 * flicker;
      this.spotlights[i].intensity = 0.62 * flicker;
      this.streetLampBulbs[i].uniforms.uEmissiveIntensity.value = 4.2 * flicker;
    }

    // 9. Articulated 3-car monorail train gliding visibly above the rooftops along elevated viaduct!
    this.hoverCarX += vfxDt * hoverCarSpeed;
    if (this.hoverCarX > 22) this.hoverCarX = -22;
    this.hoverCarGroup.position.x = this.hoverCarX;
    this.hoverCarGroup.position.y = 4.74 + Math.sin(vfxTime * 2.6) * 0.025;
    this.dynamicLights[6].position.set(this.hoverCarX + 4.8, 4.65, -5.2);

    // 10. Hero electric plasma slash burst light
    this.dynamicLights[7].position.set(heroX + heroFacing * 0.72, 1.25, 0.35);
    this.dynamicLights[7].intensity = slashLightIntensity;

    // Upload dynamic lights to all architectural materials
    const fogDensity = THREE.MathUtils.clamp((1.0 - fogTransmittance) * 0.30, 0.014, 0.08);
    const count = Math.min(this.dynamicLights.length, MAX_DYNAMIC_LIGHTS);
    for (let i = 0; i < count; i++) {
      const l = this.dynamicLights[i];
      this.lightPosRad[i].set(l.position.x, l.position.y, l.position.z, l.radius);
      this.lightColInt[i].set(l.color.r, l.color.g, l.color.b, l.intensity);
      this.lightDirCone[i].set(l.direction.x, l.direction.y, l.direction.z, l.coneCos);
      this.lightInnerCos[i] = l.innerCos;
    }

    for (const mat of this.archMaterials) {
      mat.uniforms.uLightCount.value = count;
      mat.uniforms.uCamPos.value.copy(camPos);
      mat.uniforms.uFogDensity.value = fogDensity;
    }
  }

  public setPassMode(mode: 0 | 1 | 2): void {
    for (const mat of this.archMaterials) {
      mat.uniforms.uRenderPassMode.value = mode;
    }
    for (const slMat of this.searchlightMaterials) {
      slMat.uniforms.uRenderPassMode.value = mode;
    }
  }
}
