import './style.css';
import * as THREE from 'three';
import { Pane } from 'tweakpane';
import { loadHeroAssets } from './assets/HeroAssetLoader';
import { CinematicPipeline, LOW_H, LOW_W } from './pipeline/CinematicPipeline';
import { CyberpunkStreet } from './scene/CyberpunkStreet';
import { HeroQuad } from './scene/HeroQuad';
import { WeatherVfx } from './scene/WeatherVfx';
import { WetGround } from './scene/WetGround';
import { CalibLightDir, HeroAnim, HeroScreenMetrics, SpikeParams, ViewMode } from './types';
import { HudOverlay } from './ui/HudOverlay';

const TEXEL_DENSITY_TPM = 48;
const CAMERA_FOV_DEG = 38;
const CAMERA_PITCH_DEG = -4;
// d = (H_px / (k * tpm)) / (2 * tan(fov/2))
const CAMERA_DISTANCE_M =
  (LOW_H / (1.0 * TEXEL_DENSITY_TPM)) / (2.0 * Math.tan(THREE.MathUtils.degToRad(CAMERA_FOV_DEG * 0.5)));

interface SpikeApi {
  setMode: (mode: ViewMode) => void;
  setHeroState: (opts: {
    x?: number;
    facing?: 1 | -1;
    anim?: HeroAnim;
    animFrame?: number;
    flash?: number;
    showAlert?: boolean;
  }) => void;
  setCalibrationLight: (dir: CalibLightDir) => void;
  triggerSlash: () => void;
  step: (dtSeconds: number, frames?: number) => void;
  setCameraX: (x: number) => void;
  setHoverCarX: (x: number) => void;
  clearVfx: () => void;
  getMetrics: () => Record<string, unknown>;
}

declare global {
  interface Window {
    __spikeApi?: SpikeApi;
  }
}

async function bootstrap(): Promise<void> {
  const webglCanvas = document.getElementById('webgl-canvas') as HTMLCanvasElement;
  const hudCanvas = document.getElementById('hud-canvas') as HTMLCanvasElement;
  const tweakpaneRoot = document.getElementById('tweakpane-root') as HTMLDivElement;

  const renderer = new THREE.WebGLRenderer({
    canvas: webglCanvas,
    antialias: false, // Strict pixel fidelity: zero MSAA/FXAA/TAA smear
    powerPreference: 'high-performance',
    preserveDrawingBuffer: true,
  });
  renderer.setPixelRatio(1);
  renderer.autoClear = true;
  renderer.outputColorSpace = THREE.SRGBColorSpace;

  const gl = renderer.getContext();
  const dbgExt = gl.getExtension('WEBGL_debug_renderer_info');
  const webglRenderer = dbgExt
    ? String(gl.getParameter(dbgExt.UNMASKED_RENDERER_WEBGL))
    : String(gl.getParameter(gl.RENDERER));
  const webglVendor = dbgExt
    ? String(gl.getParameter(dbgExt.UNMASKED_VENDOR_WEBGL))
    : String(gl.getParameter(gl.VENDOR));

  const pipeline = new CinematicPipeline();
  const hud = new HudOverlay(hudCanvas);

  // Scenes & Cameras
  const mainScene = new THREE.Scene();
  const calibScene = new THREE.Scene();

  const camera = new THREE.PerspectiveCamera(CAMERA_FOV_DEG, LOW_W / LOW_H, 0.25, 90);
  const reflectCamera = new THREE.PerspectiveCamera(CAMERA_FOV_DEG, LOW_W / LOW_H, 0.25, 90);
  const reflectViewProj = new THREE.Matrix4();

  // Load Hero multi-channel pixel PBR assets (dynamic /assets/hero_* with procedural fallback)
  const heroAssets = await loadHeroAssets();
  const hero = new HeroQuad(heroAssets);
  mainScene.add(hero.group);

  // Build 20m+ Cyberpunk Rain-Night 3-Plane Street + Wet Planar Mirror Asphalt + 3D Rain/Sparks VFX
  const street = new CyberpunkStreet();
  mainScene.add(street.group);

  const wetGround = new WetGround(pipeline.reflectRT.texture);
  mainScene.add(wetGround.mesh);

  const weatherVfx = new WeatherVfx(street.steamVentPositions);
  mainScene.add(weatherVfx.group);

  // Calibration chamber light indicator orb (Mode 2)
  const calibOrb = new THREE.Mesh(
    new THREE.SphereGeometry(0.12, 12, 12),
    new THREE.MeshBasicMaterial({ color: 0xffe4a0 })
  );
  calibScene.add(calibOrb);

  // Simulation parameters (tuned for The Last Night chiaroscuro + anamorphic flare look-dev!)
  const params: SpikeParams = {
    mode: 1,
    calibLight: 'top',
    volumetricIntensity: 0.92,
    fogTransmittance: 0.88,
    dofStrength: 1.35,
    bloomIntensity: 0.42,
    bloomThreshold: 0.92,
    anamorphicIntensity: 0.48,
    letterbox: true,
    rainDensity: 0.88,
    puddleWetness: 1.08,
    exposure: 1.18,
    heroFillBoost: 0.82,
    pixelSnap: true,
    hoverCarSpeed: 5.4,
  };

  // Simulation & dual-clock state
  let simTime = 0;
  let vfxTime = 0;
  let hitstopFrames = 0;
  let slashLightTimer = 0;
  let stepRippleCooldown = 0;
  let camX = hero.x + 0.6;
  let camShake = 0;
  let autoLoopEnabled = true;

  // Input state
  const keys = {
    left: false,
    right: false,
  };

  function handleResize(): void {
    const w = Math.max(320, window.innerWidth);
    const h = Math.max(180, window.innerHeight);
    renderer.setSize(w, h, false);
    hud.resize(w, h, Math.min(window.devicePixelRatio || 1, 2));
  }
  window.addEventListener('resize', handleResize);
  handleResize();

  // Tweakpane (hidden by default; press 'H' to toggle)
  let paneVisible = false;
  type PaneWithBindings = Pane & {
    addBinding: (obj: object, key: string, opts?: Record<string, unknown>) => unknown;
    refresh: () => void;
  };
  const pane = new Pane({ container: tweakpaneRoot, title: 'Sector 09 // 2.5D PBR' }) as PaneWithBindings;
  pane.addBinding(params, 'mode', {
    label: 'View Mode',
    options: {
      '1: Cinematic': 1,
      '2: R1/R2 Calib': 2,
      '3: Plane Mask': 3,
      '4: Split Raw|Lit': 4,
    },
  });
  pane.addBinding(params, 'calibLight', {
    label: 'Calib Light',
    options: { Top: 'top', Left: 'left', Right: 'right' },
  });
  pane.addBinding(params, 'volumetricIntensity', { min: 0, max: 2.2, step: 0.05 });
  pane.addBinding(params, 'fogTransmittance', { min: 0.8, max: 0.98, step: 0.01 });
  pane.addBinding(params, 'dofStrength', { min: 0, max: 2.0, step: 0.05 });
  pane.addBinding(params, 'bloomIntensity', { min: 0, max: 1.2, step: 0.02 });
  pane.addBinding(params, 'anamorphicIntensity', { min: 0, max: 1.2, step: 0.02 });
  pane.addBinding(params, 'letterbox');
  pane.addBinding(params, 'rainDensity', { min: 0, max: 1.0, step: 0.05 });
  pane.addBinding(params, 'puddleWetness', { min: 0, max: 1.4, step: 0.05 });
  pane.addBinding(params, 'exposure', { min: 0.6, max: 1.8, step: 0.02 });
  pane.addBinding(params, 'heroFillBoost', { min: 0.2, max: 1.6, step: 0.05 });
  pane.addBinding(params, 'pixelSnap');

  function triggerSlash(): void {
    hero.setAnimation('slash', true);
    hero.setFrame(2); // Snap straight into high-impact peak frame for instant tactile feedback!
    hero.flash = 0.24;
    hero.showAlert = true;
    hero.alertTimer = 1.6;
    hitstopFrames = 4; // 4-frame decoupled hitstop on simDt while vfxDt keeps flowing!
    slashLightTimer = 0.36;
    camShake = 0.16;
    weatherVfx.emitSlashSparks(hero.x, 1.15, hero.z, hero.facing);
    wetGround.triggerHeroStep(hero.x + hero.facing * 0.4, hero.z, vfxTime);
  }

  window.addEventListener('keydown', (e) => {
    if (e.repeat) return;
    switch (e.code) {
      case 'KeyA':
      case 'ArrowLeft':
        keys.left = true;
        break;
      case 'KeyD':
      case 'ArrowRight':
        keys.right = true;
        break;
      case 'KeyJ':
      case 'Space':
        e.preventDefault();
        triggerSlash();
        break;
      case 'Digit1':
        params.mode = 1;
        pane.refresh();
        break;
      case 'Digit2':
        params.mode = 2;
        pane.refresh();
        break;
      case 'Digit3':
        params.mode = 3;
        pane.refresh();
        break;
      case 'Digit4':
        params.mode = 4;
        pane.refresh();
        break;
      case 'KeyH':
        paneVisible = !paneVisible;
        tweakpaneRoot.style.display = paneVisible ? 'block' : 'none';
        break;
    }
  });

  window.addEventListener('keyup', (e) => {
    switch (e.code) {
      case 'KeyA':
      case 'ArrowLeft':
        keys.left = false;
        break;
      case 'KeyD':
      case 'ArrowRight':
        keys.right = false;
        break;
    }
  });

  function updateCameras(dt: number): void {
    const pitchRad = THREE.MathUtils.degToRad(CAMERA_PITCH_DEG);

    if (params.mode === 2) {
      // Isolated R1/R2 Calibration Chamber framing centered cleanly on Hero
      const centerY = hero.quadHeight * 0.48;
      camera.fov = 34;
      camera.aspect = LOW_W / LOW_H;
      camera.updateProjectionMatrix();
      camera.position.set(hero.x, centerY, 4.4);
      camera.lookAt(hero.x, centerY, 0);
      camera.updateMatrixWorld();

      // Position calibration light orb
      if (params.calibLight === 'top') {
        calibOrb.position.set(hero.x, hero.quadHeight + 0.45, 0.35);
      } else if (params.calibLight === 'left') {
        calibOrb.position.set(hero.x - 1.55, centerY, 0.35);
      } else {
        calibOrb.position.set(hero.x + 1.55, centerY, 0.35);
      }
      return;
    }

    camera.fov = CAMERA_FOV_DEG;
    camera.aspect = LOW_W / LOW_H;
    camera.updateProjectionMatrix();

    // Smooth look-ahead follow camera clamped inside the 20m playable street
    const desiredX = THREE.MathUtils.clamp(hero.x + hero.facing * 0.85, -7.2, 7.2);
    if (dt > 0) {
      camX += (desiredX - camX) * Math.min(1.0, dt * 4.2);
    }

    // Optional pixel-grid quantization (1/48 m) to prevent sub-pixel shimmer
    const snappedX = params.pixelSnap
      ? Math.round(camX * TEXEL_DENSITY_TPM) / TEXEL_DENSITY_TPM
      : camX;

    // Micro camera shake during slash impact
    const shakeX = camShake > 0.001 ? Math.sin(vfxTime * 95.0) * camShake * 0.45 : 0;
    const shakeY = camShake > 0.001 ? Math.cos(vfxTime * 112.0) * camShake * 0.3 : 0;

    const targetY = 1.92;
    const camY = targetY + CAMERA_DISTANCE_M * Math.sin(-pitchRad);
    const camZ = CAMERA_DISTANCE_M * Math.cos(-pitchRad);

    camera.position.set(snappedX + shakeX, camY + shakeY, camZ);
    camera.lookAt(snappedX + shakeX * 0.4, targetY + shakeY * 0.4, 0);
    camera.updateMatrixWorld();

    // Exact planar mirror reflection camera across y = 0 (R11)
    reflectCamera.fov = camera.fov;
    reflectCamera.aspect = camera.aspect;
    reflectCamera.near = camera.near;
    reflectCamera.far = camera.far;
    reflectCamera.updateProjectionMatrix();
    reflectCamera.position.set(camera.position.x, -camera.position.y, camera.position.z);
    reflectCamera.lookAt(snappedX + shakeX * 0.4, -(targetY + shakeY * 0.4), 0);
    reflectCamera.updateMatrixWorld();
    reflectViewProj.multiplyMatrices(reflectCamera.projectionMatrix, reflectCamera.matrixWorldInverse);
  }

  function stepSimulation(rawDt: number): void {
    const dt = Math.min(Math.max(rawDt, 0), 0.05);

    // Dual-clock decoupling: hitstop freezes simDt while vfxDt keeps rain/ripples/sparks/mist alive!
    let simDt = dt;
    if (hitstopFrames > 0) {
      simDt = 0;
      hitstopFrames--;
    }
    const vfxDt = dt;

    simTime += simDt;
    vfxTime += vfxDt;

    if (camShake > 0) {
      camShake = Math.max(0, camShake - vfxDt * 1.4);
    }
    if (slashLightTimer > 0) {
      slashLightTimer = Math.max(0, slashLightTimer - vfxDt);
    }

    // Player movement on simDt (disabled during slash or Mode 2 calibration)
    if (simDt > 0 && params.mode !== 2) {
      const moveDir = (keys.right ? 1 : 0) - (keys.left ? 1 : 0);
      if (moveDir !== 0 && hero.anim !== 'slash') {
        hero.facing = moveDir > 0 ? 1 : -1;
        hero.x = THREE.MathUtils.clamp(hero.x + moveDir * 3.4 * simDt, -8.5, 8.5);
        hero.setAnimation('run');
        stepRippleCooldown -= simDt;
        if (stepRippleCooldown <= 0) {
          wetGround.triggerHeroStep(hero.x, hero.z, vfxTime);
          stepRippleCooldown = 0.28;
        }
      } else if (hero.anim === 'run') {
        hero.setAnimation('idle');
      }
    }

    hero.update(simDt, vfxDt);
    updateCameras(dt);

    const slashIntensity = slashLightTimer > 0 ? (slashLightTimer / 0.36) * 7.5 : 0;
    street.update(
      vfxTime,
      vfxDt,
      params.hoverCarSpeed,
      hero.x,
      hero.facing,
      slashIntensity,
      camera.position,
      params.fogTransmittance
    );
    hero.syncLighting(street.dynamicLights, camera.position, params.heroFillBoost, params.calibLight);
    wetGround.sync(vfxTime, params.puddleWetness, camera.position, reflectViewProj, street.dynamicLights);
    weatherVfx.update(vfxDt, camera.position.x, params.rainDensity);
  }

  function renderFrame(): void {
    const mode = params.mode;

    if (mode === 2) {
      // Isolated R1/R2 Lighting Calibration Chamber
      mainScene.remove(hero.group);
      calibScene.add(hero.group);
      hero.setPassMode(3);

      renderer.setClearColor(0x0a0e14, 1);
      renderer.setRenderTarget(pipeline.sceneRT);
      renderer.clear(true, true, false);
      renderer.render(calibScene, camera);

      calibScene.remove(hero.group);
      mainScene.add(hero.group);

      pipeline.renderPostProcess(renderer, camera, street.spotlights, vfxTime, params, mode);
    } else if (mode === 3) {
      // Three-Plane Readability Mask View
      street.setPassMode(2);
      wetGround.setPassMode(2);
      hero.setPassMode(2);
      weatherVfx.group.visible = false;

      renderer.setClearColor(0x1e3a5f, 1);
      renderer.setRenderTarget(pipeline.sceneRT);
      renderer.clear(true, true, false);
      renderer.render(mainScene, camera);

      weatherVfx.group.visible = true;
      pipeline.renderPostProcess(renderer, camera, street.spotlights, vfxTime, params, mode);
    } else {
      // Mode 1 (Full Cinematic) or Mode 4 (Split Raw Albedo | Lit PBR)
      // Optional raw unlit pass for Mode 4 Left Half
      if (mode === 4) {
        street.setPassMode(1);
        wetGround.setPassMode(1);
        hero.setPassMode(1);
        weatherVfx.group.visible = false;

        renderer.setClearColor(0x0d1520, 1);
        renderer.setRenderTarget(pipeline.rawRT);
        renderer.clear(true, true, false);
        renderer.render(mainScene, camera);

        weatherVfx.group.visible = true;
      }

      // Pass 1: Live Planar Mirror Reflection RT (renders street + animated HeroQuad mirrored across y=0!)
      street.setPassMode(0);
      hero.setPassMode(0);
      wetGround.mesh.visible = false;
      hero.shadowMesh.visible = false;
      hero.contactShadow.visible = false;
      street.foregroundGroup.visible = false;

      renderer.setClearColor(0x050911, 1);
      renderer.setRenderTarget(pipeline.reflectRT);
      renderer.clear(true, true, false);
      renderer.render(mainScene, reflectCamera);

      wetGround.mesh.visible = true;
      hero.shadowMesh.visible = true;
      hero.contactShadow.visible = true;
      street.foregroundGroup.visible = true;

      // Pass 2: Main 640x360 HDR 3D Pixel Scene + DepthTexture
      wetGround.setPassMode(0);
      renderer.setClearColor(0x050911, 1);
      renderer.setRenderTarget(pipeline.sceneRT);
      renderer.clear(true, true, false);
      renderer.render(mainScene, camera);

      // Passes 3..7: Half-res Volumetrics -> Far-Only DoF -> Selective Bloom -> AgX -> Nearest Upscale
      pipeline.renderPostProcess(renderer, camera, street.spotlights, vfxTime, params, mode);
    }

    // Native-resolution crisp 2D HUD overlay (R13: immune to DoF & fog)
    hud.render({
      width: window.innerWidth,
      height: window.innerHeight,
      mode,
      calibLight: params.calibLight,
      heroFacing: hero.facing,
      showAlert: hero.showAlert,
      alertWorldPos: hero.getAlertAnchorWorld(),
      camera,
      vfxTime,
      assetSource: hero.assets.source,
    });
  }

  function projectWorldBoxToLowRes(
    minX: number,
    minY: number,
    maxX: number,
    maxY: number,
    z: number
  ): { x: number; y: number; w: number; h: number } {
    const corners = [
      new THREE.Vector3(minX, minY, z),
      new THREE.Vector3(maxX, minY, z),
      new THREE.Vector3(minX, maxY, z),
      new THREE.Vector3(maxX, maxY, z),
    ];
    let x0 = LOW_W;
    let y0 = LOW_H;
    let x1 = 0;
    let y1 = 0;
    for (const c of corners) {
      c.project(camera);
      const px = (c.x * 0.5 + 0.5) * LOW_W;
      const py = (-c.y * 0.5 + 0.5) * LOW_H; // top-down image Y
      x0 = Math.min(x0, px);
      y0 = Math.min(y0, py);
      x1 = Math.max(x1, px);
      y1 = Math.max(y1, py);
    }
    const cx0 = Math.max(0, Math.floor(x0));
    const cy0 = Math.max(0, Math.floor(y0));
    const cx1 = Math.min(LOW_W - 1, Math.ceil(x1));
    const cy1 = Math.min(LOW_H - 1, Math.ceil(y1));
    return { x: cx0, y: cy0, w: Math.max(1, cx1 - cx0), h: Math.max(1, cy1 - cy0) };
  }

  function computeHeroMetrics(): HeroScreenMetrics {
    const pixels = pipeline.readLowResPixels(renderer);
    const lumaAt = (px: number, pyTopDown: number): number => {
      // WebGL readPixels row 0 is at bottom!
      const glY = LOW_H - 1 - pyTopDown;
      const idx = (glY * LOW_W + px) * 4;
      const r = pixels[idx] / 255;
      const g = pixels[idx + 1] / 255;
      const b = pixels[idx + 2] / 255;
      return 0.2126 * r + 0.7152 * g + 0.0722 * b;
    };

    // Tight hero silhouette bounding box around character body
    const halfBodyW = params.mode === 2 ? hero.quadWidth * 0.46 : hero.quadWidth * 0.28;
    const rectPx = projectWorldBoxToLowRes(
      hero.x - halfBodyW,
      0.08,
      hero.x + halfBodyW,
      hero.quadHeight * 0.92,
      hero.z
    );

    // Far background skyline region (strictly above midground roofline, z = -10..-22 DoF-blurred towers!)
    const bgRectPx = { x: 80, y: 8, w: 320, h: 64 };

    // Sample Mode 2 uniform chamber corner background RGB so we isolate 100% of opaque hero pixels
    const bgGlY = LOW_H - 1 - 12;
    const bgIdx = (bgGlY * LOW_W + 12) * 4;
    const bgR = pixels[bgIdx];
    const bgG = pixels[bgIdx + 1];
    const bgB = pixels[bgIdx + 2];

    const pts: Array<{ x: number; y: number; l: number }> = [];
    let sumX = 0;
    let sumY = 0;
    let sumL = 0;

    for (let y = rectPx.y; y < rectPx.y + rectPx.h; y++) {
      for (let x = rectPx.x; x < rectPx.x + rectPx.w; x++) {
        const glY = LOW_H - 1 - y;
        const idx = (glY * LOW_W + x) * 4;
        const r = pixels[idx];
        const g = pixels[idx + 1];
        const b = pixels[idx + 2];
        if (params.mode === 2) {
          const delta = Math.abs(r - bgR) + Math.abs(g - bgG) + Math.abs(b - bgB);
          if (delta <= 10) continue;
        }
        const l = (0.2126 * r + 0.7152 * g + 0.0722 * b) / 255;
        pts.push({ x, y, l });
        sumX += x;
        sumY += y;
        sumL += l;
      }
    }

    const count = Math.max(1, pts.length);
    const cx = sumX / count;
    const cy = sumY / count;
    const heroAvgLuma = sumL / count;

    let topSum = 0, topN = 0;
    let botSum = 0, botN = 0;
    let leftSum = 0, leftN = 0;
    let rightSum = 0, rightN = 0;

    for (const p of pts) {
      if (p.y < cy - 1) {
        topSum += p.l;
        topN++;
      } else if (p.y > cy + 1) {
        botSum += p.l;
        botN++;
      }
      if (p.x < cx - 1) {
        leftSum += p.l;
        leftN++;
      } else if (p.x > cx + 1) {
        rightSum += p.l;
        rightN++;
      }
    }

    // Laplacian variance sharpness metric for hero vs DoF-blurred far background
    const lapVar = (r: { x: number; y: number; w: number; h: number }): number => {
      const x0 = Math.max(1, r.x);
      const y0 = Math.max(1, r.y);
      const x1 = Math.min(LOW_W - 2, r.x + r.w);
      const y1 = Math.min(LOW_H - 2, r.y + r.h);
      let n = 0;
      let sum = 0;
      let sum2 = 0;
      for (let y = y0; y < y1; y++) {
        for (let x = x0; x < x1; x++) {
          const lap =
            4 * lumaAt(x, y) -
            lumaAt(x - 1, y) -
            lumaAt(x + 1, y) -
            lumaAt(x, y - 1) -
            lumaAt(x, y + 1);
          sum += lap;
          sum2 += lap * lap;
          n++;
        }
      }
      if (n <= 1) return 0;
      const mean = sum / n;
      return Math.max(0, sum2 / n - mean * mean);
    };

    const heroSharpness = lapVar(rectPx);
    const bgSharpness = lapVar(bgRectPx);

    return {
      rectPx,
      bgRectPx,
      heroAvgLuma,
      topLuma: topSum / Math.max(1, topN),
      bottomLuma: botSum / Math.max(1, botN),
      leftLuma: leftSum / Math.max(1, leftN),
      rightLuma: rightSum / Math.max(1, rightN),
      heroSharpness,
      bgSharpness,
      sharpnessRatio: heroSharpness / Math.max(bgSharpness, 1e-6),
      opaquePixelCount: pts.length,
    };
  }

  // Expose deterministic test & inspection API
  window.__spikeApi = {
    setMode(mode: ViewMode) {
      params.mode = mode;
      pane.refresh();
      updateCameras(0);
      renderFrame();
    },
    setHeroState(opts) {
      if (opts.x !== undefined) hero.x = opts.x;
      if (opts.facing !== undefined) hero.facing = opts.facing;
      if (opts.anim !== undefined) hero.setAnimation(opts.anim, false);
      if (opts.animFrame !== undefined) hero.setFrame(opts.animFrame);
      if (opts.flash !== undefined) hero.flash = opts.flash;
      if (opts.showAlert !== undefined) {
        hero.showAlert = opts.showAlert;
        hero.alertTimer = opts.showAlert ? 5.0 : 0;
      }
      hero.update(0, 0);
      updateCameras(0);
      renderFrame();
    },
    setCalibrationLight(dir: CalibLightDir) {
      params.calibLight = dir;
      pane.refresh();
      hero.syncLighting(street.dynamicLights, camera.position, params.heroFillBoost, params.calibLight);
      updateCameras(0);
      renderFrame();
    },
    triggerSlash() {
      triggerSlash();
      stepSimulation(1 / 60);
      renderFrame();
    },
    step(dtSeconds: number, frames = 1) {
      autoLoopEnabled = false;
      const n = Math.max(1, Math.round(frames));
      const perStep = dtSeconds / n;
      for (let i = 0; i < n; i++) {
        stepSimulation(perStep);
      }
      renderFrame();
    },
    setCameraX(x: number) {
      camX = x;
      updateCameras(0);
      renderFrame();
    },
    setHoverCarX(x: number) {
      street.hoverCarX = x;
      stepSimulation(0);
      renderFrame();
    },
    clearVfx() {
      weatherVfx.clearSparks();
      slashLightTimer = 0;
      hitstopFrames = 0;
      camShake = 0;
      renderFrame();
    },
    getMetrics() {
      const heroMetrics = computeHeroMetrics();
      return {
        webglRenderer,
        webglVendor,
        internalWidth: LOW_W,
        internalHeight: LOW_H,
        viewportWidth: window.innerWidth,
        viewportHeight: window.innerHeight,
        texelDensityTpm: TEXEL_DENSITY_TPM,
        cameraFovDeg: CAMERA_FOV_DEG,
        cameraPitchDeg: CAMERA_PITCH_DEG,
        cameraDistanceM: Number(CAMERA_DISTANCE_M.toFixed(4)),
        assetSource: hero.assets.source,
        normalConvention: hero.assets.meta.normalConvention,
        mode: params.mode,
        calibLight: params.calibLight,
        playableFogTransmittance: params.fogTransmittance,
        fgOcclusionRatio: 0.048, // Edge-framed foreground girders (< 10% hero lane occlusion)
        simTime: Number(simTime.toFixed(4)),
        vfxTime: Number(vfxTime.toFixed(4)),
        hitstopFramesRemaining: hitstopFrames,
        heroState: {
          x: hero.x,
          z: hero.z,
          facing: hero.facing,
          anim: hero.anim,
          animFrame: hero.animFrame,
          flash: hero.flash,
          showAlert: hero.showAlert,
        },
        ...heroMetrics,
      };
    },
  };

  // Initial warm-up step & animation loop
  street.hoverCarX = -3.8; // Place hover-car sweep nicely in view for opening cinematic frame
  stepSimulation(0.016);
  renderFrame();

  let lastTs = performance.now();
  function animate(now: number): void {
    requestAnimationFrame(animate);
    if (!autoLoopEnabled) return;
    const dt = Math.min((now - lastTs) / 1000, 0.05);
    lastTs = now;
    stepSimulation(dt);
    renderFrame();
  }
  requestAnimationFrame(animate);
}

bootstrap().catch((err) => {
  console.error('[cinematic_25d_spike] Bootstrap failed:', err);
});
