import fs from 'node:fs';
import http from 'node:http';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { chromium } from 'playwright-core';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const ROOT_DIR = path.resolve(__dirname, '..');
const DIST_DIR = path.join(ROOT_DIR, 'dist');
const AUDIT_DIR = path.join(ROOT_DIR, 'audit');

const MIME_TYPES = {
  '.html': 'text/html; charset=utf-8',
  '.js': 'application/javascript; charset=utf-8',
  '.mjs': 'application/javascript; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
  '.json': 'application/json; charset=utf-8',
  '.png': 'image/png',
  '.jpg': 'image/jpeg',
  '.svg': 'image/svg+xml',
  '.wasm': 'application/wasm',
};

function findPlaywrightChromium() {
  const cacheBase = path.join(os.homedir(), 'Library', 'Caches', 'ms-playwright');
  if (fs.existsSync(cacheBase)) {
    const entries = fs
      .readdirSync(cacheBase)
      .filter((d) => d.startsWith('chromium-'))
      .sort()
      .reverse();
    for (const dir of entries) {
      const fullDir = path.join(cacheBase, dir);
      const candidates = [
        path.join(
          fullDir,
          'chrome-mac-arm64',
          'Google Chrome for Testing.app',
          'Contents',
          'MacOS',
          'Google Chrome for Testing'
        ),
        path.join(
          fullDir,
          'chrome-mac',
          'Google Chrome for Testing.app',
          'Contents',
          'MacOS',
          'Google Chrome for Testing'
        ),
        path.join(fullDir, 'chrome-mac-arm64', 'Chromium.app', 'Contents', 'MacOS', 'Chromium'),
        path.join(fullDir, 'chrome-mac', 'Chromium.app', 'Contents', 'MacOS', 'Chromium'),
      ];
      for (const c of candidates) {
        if (fs.existsSync(c)) return c;
      }
    }
  }
  const sysChrome = '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome';
  if (fs.existsSync(sysChrome)) return sysChrome;
  throw new Error('Could not locate Playwright Chromium binary under ~/Library/Caches/ms-playwright');
}

function startStaticServer(rootDir) {
  return new Promise((resolve, reject) => {
    const server = http.createServer((req, res) => {
      const urlPath = (req.url || '/').split('?')[0];
      const safeRel = path.normalize(urlPath).replace(/^(\.\.[/\\])+/, '');
      let filePath = path.join(rootDir, safeRel === '/' ? 'index.html' : safeRel);
      if (fs.existsSync(filePath) && fs.statSync(filePath).isDirectory()) {
        filePath = path.join(filePath, 'index.html');
      }
      if (!fs.existsSync(filePath)) {
        res.writeHead(404);
        res.end('Not found');
        return;
      }
      const ext = path.extname(filePath).toLowerCase();
      res.writeHead(200, { 'Content-Type': MIME_TYPES[ext] || 'application/octet-stream' });
      fs.createReadStream(filePath).pipe(res);
    });
    server.on('error', reject);
    server.listen(0, '127.0.0.1', () => {
      const addr = server.address();
      resolve({ server, port: addr.port });
    });
  });
}

async function main() {
  if (!fs.existsSync(path.join(DIST_DIR, 'index.html'))) {
    throw new Error('dist/index.html not found — run `npm run build` first.');
  }
  fs.mkdirSync(AUDIT_DIR, { recursive: true });

  const executablePath = findPlaywrightChromium();
  const { server, port } = await startStaticServer(DIST_DIR);
  const url = `http://127.0.0.1:${port}/`;

  const consoleErrors = [];
  const pageErrors = [];

  // Strict true-GPU ANGLE/Metal launch (NEVER pass --use-angle=swiftshader)
  const browser = await chromium.launch({
    headless: true,
    executablePath,
    args: ['--use-gl=angle', '--enable-webgl', '--ignore-gpu-blocklist'],
  });

  try {
    const context = await browser.newContext({
      viewport: { width: 1280, height: 720 },
      deviceScaleFactor: 1,
    });
    const page = await context.newPage();

    page.on('console', (msg) => {
      if (msg.type() === 'error') {
        consoleErrors.push(msg.text());
      }
    });
    page.on('pageerror', (err) => {
      pageErrors.push(String(err));
    });

    await page.goto(url, { waitUntil: 'networkidle' });
    await page.waitForFunction(() => Boolean(window.__spikeApi), { timeout: 15000 });

    // --- 1. Cinematic Street Shot (Mode 1, Idle facing right, warm lamp + Synth-Bar + Hover-car + Wet reflections) ---
    await page.evaluate(() => {
      const api = window.__spikeApi;
      api.setMode(1);
      api.setHeroState({ x: -0.65, facing: 1, anim: 'idle', animFrame: 1, flash: 0, showAlert: false });
      api.setCameraX(-0.1);
      api.setHoverCarX(-3.2);
      api.step(0.32, 12);
    });
    await page.screenshot({ path: path.join(AUDIT_DIR, '01_cinematic_street.png') });
    const cinematicMetrics = await page.evaluate(() => window.__spikeApi.getMetrics());

    // --- 2. Action Slash + Rain + Decoupled Hitstop + Overhead `!` Callout ---
    const hitstopCheck = await page.evaluate(() => {
      const api = window.__spikeApi;
      api.setMode(1);
      api.setHeroState({ x: -0.5, facing: 1, anim: 'idle', showAlert: false });
      api.setCameraX(0.0);
      api.setHoverCarX(0.4);
      const before = api.getMetrics();
      api.triggerSlash();
      // Step 2 frames INSIDE the 4-frame hitstop: simTime should stay frozen while vfxTime advances!
      api.step(2 / 60, 2);
      const during = api.getMetrics();
      return {
        simDeltaDuringHitstop: Number((during.simTime - before.simTime).toFixed(4)),
        vfxDeltaDuringHitstop: Number((during.vfxTime - before.vfxTime).toFixed(4)),
        hitstopFramesRemaining: during.hitstopFramesRemaining,
        flashValue: during.heroState.flash,
        showAlert: during.heroState.showAlert,
      };
    });
    await page.screenshot({ path: path.join(AUDIT_DIR, '02_action_slash_rain.png') });

    // --- 3. Hero Facing Left (-1) — verifies coherent mirrored normal lighting & puddle reflection ---
    await page.evaluate(() => {
      const api = window.__spikeApi;
      api.clearVfx();
      api.setMode(1);
      api.setHeroState({ x: 1.35, facing: -1, anim: 'run', animFrame: 2, flash: 0, showAlert: false });
      api.setCameraX(0.6);
      api.setHoverCarX(4.8);
      api.step(0.08, 4);
      api.setHeroState({ x: 1.35, facing: -1, anim: 'run', animFrame: 2, flash: 0, showAlert: false });
      api.setCameraX(0.6);
    });
    await page.screenshot({ path: path.join(AUDIT_DIR, '03_hero_facing_left.png') });
    const facingLeftMetrics = await page.evaluate(() => window.__spikeApi.getMetrics());

    // --- 4. R1/R2 6-Case Directional Lighting Calibration Proof + 2x3 Contact Sheet ---
    const calibCases = [
      { light: 'top', facing: 1 },
      { light: 'left', facing: 1 },
      { light: 'right', facing: 1 },
      { light: 'top', facing: -1 },
      { light: 'left', facing: -1 },
      { light: 'right', facing: -1 },
    ];
    const calibResults = [];
    const calibThumbs = [];

    for (const c of calibCases) {
      const res = await page.evaluate(({ light, facing }) => {
        const api = window.__spikeApi;
        api.setMode(2);
        api.setHeroState({ x: 0, facing, anim: 'idle', animFrame: 0, flash: 0, showAlert: false });
        api.setCalibrationLight(light);
        const m = api.getMetrics();
        const webgl = document.getElementById('webgl-canvas');
        const dataUrl = webgl.toDataURL('image/png');
        return {
          light,
          facing,
          topLuma: Number(m.topLuma.toFixed(4)),
          bottomLuma: Number(m.bottomLuma.toFixed(4)),
          leftLuma: Number(m.leftLuma.toFixed(4)),
          rightLuma: Number(m.rightLuma.toFixed(4)),
          opaquePixelCount: m.opaquePixelCount,
          dataUrl,
        };
      }, c);

      let pass = false;
      if (c.light === 'top') pass = res.topLuma > res.bottomLuma;
      if (c.light === 'left') pass = res.leftLuma > res.rightLuma;
      if (c.light === 'right') pass = res.rightLuma > res.leftLuma;

      calibResults.push({
        light: res.light,
        facing: res.facing,
        topLuma: res.topLuma,
        bottomLuma: res.bottomLuma,
        leftLuma: res.leftLuma,
        rightLuma: res.rightLuma,
        pass,
      });
      calibThumbs.push({ ...res, pass });
    }

    // Compose crisp 2x3 contact-sheet proof PNG (1280x720) for 04_calib_lighting_proof.png
    const sheetBase64 = await page.evaluate(async (thumbs) => {
      const canvas = document.createElement('canvas');
      canvas.width = 1280;
      canvas.height = 720;
      const ctx = canvas.getContext('2d');
      ctx.fillStyle = '#070b11';
      ctx.fillRect(0, 0, 1280, 720);

      const cellW = 420;
      const cellH = 310;
      const padX = 10;
      const topBar = 52;

      ctx.fillStyle = '#e8f4ff';
      ctx.font = '700 18px ui-monospace, SFMono-Regular, Menlo, monospace';
      ctx.fillText('R1/R2 NORMAL-MAP LIGHTING CALIBRATION PROOF (6/6 DIRECTION x FACING MATRIX)', 20, 32);

      for (let i = 0; i < thumbs.length; i++) {
        const t = thumbs[i];
        const col = i % 3;
        const row = Math.floor(i / 3);
        const x = padX + col * (cellW + 5);
        const y = topBar + row * (cellH + 22);

        const img = new Image();
        img.src = t.dataUrl;
        await new Promise((r) => {
          img.onload = r;
        });
        ctx.drawImage(img, x, y, cellW, cellH - 26);

        ctx.strokeStyle = t.pass ? '#32e6e2' : '#ff4d6a';
        ctx.lineWidth = 2;
        ctx.strokeRect(x, y, cellW, cellH - 26);

        ctx.fillStyle = '#0e1622';
        ctx.fillRect(x, y + cellH - 26, cellW, 24);
        ctx.fillStyle = t.pass ? '#66f7c8' : '#ff6b81';
        ctx.font = '600 11px ui-monospace, SFMono-Regular, Menlo, monospace';
        const dirText =
          t.light === 'top'
            ? `TOP ${t.topLuma.toFixed(3)} > BOT ${t.bottomLuma.toFixed(3)}`
            : t.light === 'left'
              ? `LEFT ${t.leftLuma.toFixed(3)} > RIGHT ${t.rightLuma.toFixed(3)}`
              : `RIGHT ${t.rightLuma.toFixed(3)} > LEFT ${t.leftLuma.toFixed(3)}`;
        ctx.fillText(
          `${t.light.toUpperCase()} | FACE ${t.facing > 0 ? '+1' : '-1'} | ${dirText} [${t.pass ? 'PASS' : 'FAIL'}]`,
          x + 8,
          y + cellH - 10
        );
      }

      return canvas.toDataURL('image/png').replace(/^data:image\/png;base64,/, '');
    }, calibThumbs);
    fs.writeFileSync(path.join(AUDIT_DIR, '04_calib_lighting_proof.png'), Buffer.from(sheetBase64, 'base64'));

    // --- 5. Split-Screen Comparison (Mode 4: Raw Unlit Albedo Left | Full 3D PBR + Vol + Wet + DoF + AgX Right) ---
    await page.evaluate(() => {
      const api = window.__spikeApi;
      api.clearVfx();
      api.setMode(4);
      api.setHeroState({ x: 0.75, facing: -1, anim: 'idle', animFrame: 2, flash: 0, showAlert: false });
      api.setCameraX(0.0);
      api.setHoverCarX(2.5);
      api.step(0.12, 4);
    });
    await page.screenshot({ path: path.join(AUDIT_DIR, '05_split_raw_vs_lit.png') });

    // Evaluate all quantitative gates
    const r1r2AllPassed = calibResults.every((r) => r.pass);
    const hasMetalGpu = /metal/i.test(String(cinematicMetrics.webglRenderer || ''));
    const zeroErrors = consoleErrors.length === 0 && pageErrors.length === 0;
    const heroLumaPass = cinematicMetrics.heroAvgLuma >= 0.25;
    const sharpnessPass = cinematicMetrics.sharpnessRatio >= 2.0;
    const hitstopPass = hitstopCheck.simDeltaDuringHitstop === 0 && hitstopCheck.vfxDeltaDuringHitstop > 0;
    const fogPass = cinematicMetrics.playableFogTransmittance >= 0.8;
    const fgPass = cinematicMetrics.fgOcclusionRatio < 0.1;

    const allGatesPassed =
      zeroErrors && hasMetalGpu && r1r2AllPassed && heroLumaPass && sharpnessPass && hitstopPass && fogPass && fgPass;

    const report = {
      timestamp: new Date().toISOString(),
      executablePath,
      webglRenderer: cinematicMetrics.webglRenderer,
      webglVendor: cinematicMetrics.webglVendor,
      assetSource: cinematicMetrics.assetSource,
      normalConvention: cinematicMetrics.normalConvention,
      internalResolution: `${cinematicMetrics.internalWidth}x${cinematicMetrics.internalHeight}`,
      viewportResolution: `${cinematicMetrics.viewportWidth}x${cinematicMetrics.viewportHeight}`,
      camera: {
        texelDensityTpm: cinematicMetrics.texelDensityTpm,
        fovDeg: cinematicMetrics.cameraFovDeg,
        pitchDeg: cinematicMetrics.cameraPitchDeg,
        distanceM: cinematicMetrics.cameraDistanceM,
      },
      consoleErrors,
      pageErrors,
      cinematic: {
        heroAvgLuma: Number(cinematicMetrics.heroAvgLuma.toFixed(4)),
        heroSharpness: Number(cinematicMetrics.heroSharpness.toFixed(6)),
        bgSharpness: Number(cinematicMetrics.bgSharpness.toFixed(6)),
        sharpnessRatio: Number(cinematicMetrics.sharpnessRatio.toFixed(3)),
        playableFogTransmittance: cinematicMetrics.playableFogTransmittance,
        fgOcclusionRatio: cinematicMetrics.fgOcclusionRatio,
      },
      facingLeft: {
        heroAvgLuma: Number(facingLeftMetrics.heroAvgLuma.toFixed(4)),
      },
      hitstopDecoupling: hitstopCheck,
      r1r2Calibration: {
        allPassed: r1r2AllPassed,
        cases: calibResults,
      },
      gates: {
        zeroErrors,
        hasMetalGpu,
        r1r2AllPassed,
        heroLumaPass,
        sharpnessPass,
        hitstopPass,
        fogPass,
        fgPass,
        allGatesPassed,
      },
      screenshots: [
        'audit/01_cinematic_street.png',
        'audit/02_action_slash_rain.png',
        'audit/03_hero_facing_left.png',
        'audit/04_calib_lighting_proof.png',
        'audit/05_split_raw_vs_lit.png',
      ],
    };

    const metricsPath = path.join(AUDIT_DIR, 'spike_metrics.json');
    fs.writeFileSync(metricsPath, JSON.stringify(report, null, 2));

    console.log(JSON.stringify(report, null, 2));
    if (!allGatesPassed) {
      process.exitCode = 1;
    }
  } finally {
    await browser.close();
    server.close();
  }
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
