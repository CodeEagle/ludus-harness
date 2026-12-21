#!/usr/bin/env node
/**
 * LUDUS-HARNESS v4.2 — Ring 2 Isolated Black-Box Browser Playtest, Pure DOM Latency, UI Taste & Signal Probe
 * (`verifiers/blackbox_playtest_runner.mjs`)
 *
 * v4.2 Anti-Cheat & Art-Taste Upgrades:
 *  - REMOVES `window.arcade.step()` cheating from `probeInputToPixelLatency`: latency is now measured
 *    strictly through genuine DOM keyboard events (`KeyD`/`ArrowRight`, `Space`, `KeyJ`) flowing
 *    through the real `requestAnimationFrame` main loop (`usedArcadeStepCheat: false`).
 *  - Adds `auditUiChromeTaste(page)` inspecting Title and Gameplay DOM chrome for generic SaaS CSS
 *    pills (`border-radius`), default OS sans-serif typography, flat un-ornamented dark cards, and
 *    plain 1-color boss/HP bars, emitting `ui_chrome_audit` for `ART-V42-02`.
 *  - Eliminates machine-specific hardcoded paths; resolves Playwright & Chromium dynamically via
 *    `os.homedir()`, `~/Library/Caches/ms-playwright`, `~/.cache/ms-playwright`, and local `node_modules`.
 */

import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { createRequire } from 'node:module';

const require = createRequire(import.meta.url);

function loadPlaywright() {
  const home = process.env.HOME || os.homedir() || '';
  const candidates = [];
  if (process.env.PLAYWRIGHT_MODULE_PATH) candidates.push(process.env.PLAYWRIGHT_MODULE_PATH);
  if (process.env.PLAYWRIGHT_PATH) candidates.push(process.env.PLAYWRIGHT_PATH);
  candidates.push(
    'playwright',
    path.join(process.cwd(), 'node_modules', 'playwright'),
    path.join(home, 'node_modules', 'playwright'),
    '/opt/homebrew/lib/node_modules/playwright',
    '/usr/local/lib/node_modules/playwright',
    '/usr/lib/node_modules/playwright',
  );
  const bunCache = path.join(home, '.bun', 'install', 'cache', 'playwright');
  try {
    if (home && fs.existsSync(bunCache)) {
      for (const ver of fs.readdirSync(bunCache).sort().reverse()) {
        candidates.push(path.join(bunCache, ver));
      }
    }
  } catch (_) {}
  for (const c of candidates) {
    try {
      return require(c);
    } catch (_) {}
  }
  throw new Error('Playwright module not found. Install playwright locally or set PLAYWRIGHT_MODULE_PATH/PLAYWRIGHT_PATH/NODE_PATH.');
}

function findFullChromiumExecutable() {
  const envFull = process.env.PLAYWRIGHT_FULL_CHROMIUM_EXECUTABLE_PATH;
  if (envFull && fs.existsSync(envFull)) {
    return envFull;
  }
  const envCustom = process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH;
  if (envCustom && fs.existsSync(envCustom) && !/headless[_-]shell/i.test(path.basename(envCustom))) {
    return envCustom;
  }
  const home = process.env.HOME || os.homedir() || '';
  const roots = [
    path.join(home, 'Library', 'Caches', 'ms-playwright'),
    path.join(home, '.cache', 'ms-playwright'),
  ];
  for (const root of roots) {
    try {
      if (!root || !fs.existsSync(root)) continue;
      const entries = fs.readdirSync(root).sort().reverse();
      for (const e of entries) {
        if (!e.startsWith('chromium-')) continue;
        const subCandidates = [
          path.join(root, e, 'chrome-mac-arm64', 'Google Chrome for Testing.app', 'Contents', 'MacOS', 'Google Chrome for Testing'),
          path.join(root, e, 'chrome-mac-x64', 'Google Chrome for Testing.app', 'Contents', 'MacOS', 'Google Chrome for Testing'),
          path.join(root, e, 'chrome-mac', 'Google Chrome for Testing.app', 'Contents', 'MacOS', 'Google Chrome for Testing'),
          path.join(root, e, 'chrome-mac-arm64', 'Chromium.app', 'Contents', 'MacOS', 'Chromium'),
          path.join(root, e, 'chrome-mac-x64', 'Chromium.app', 'Contents', 'MacOS', 'Chromium'),
          path.join(root, e, 'chrome-mac', 'Chromium.app', 'Contents', 'MacOS', 'Chromium'),
          path.join(root, e, 'chrome-linux', 'chrome'),
        ];
        for (const p of subCandidates) {
          if (fs.existsSync(p)) return p;
        }
      }
    } catch (_) {}
  }
  return undefined;
}

function findChromiumExecutable() {
  if (process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH && fs.existsSync(process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH)) {
    return process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH;
  }
  const home = process.env.HOME || os.homedir() || '';
  const roots = [
    path.join(home, 'Library', 'Caches', 'ms-playwright'),
    path.join(home, '.cache', 'ms-playwright'),
  ];
  for (const root of roots) {
    try {
      if (!root || !fs.existsSync(root)) continue;
      const entries = fs.readdirSync(root).sort().reverse();
      for (const e of entries) {
        if (e.startsWith('chromium_headless_shell-')) {
          const subCandidates = [
            path.join(root, e, 'chrome-headless-shell-mac-arm64', 'chrome-headless-shell'),
            path.join(root, e, 'chrome-headless-shell-mac-x64', 'chrome-headless-shell'),
            path.join(root, e, 'chrome-linux', 'headless_shell'),
          ];
          for (const p of subCandidates) {
            if (fs.existsSync(p)) return p;
          }
        }
        if (e.startsWith('chromium-')) {
          const subCandidates = [
            path.join(root, e, 'chrome-mac-arm64', 'Google Chrome for Testing.app', 'Contents', 'MacOS', 'Google Chrome for Testing'),
            path.join(root, e, 'chrome-mac-x64', 'Google Chrome for Testing.app', 'Contents', 'MacOS', 'Google Chrome for Testing'),
            path.join(root, e, 'chrome-mac', 'Chromium.app', 'Contents', 'MacOS', 'Chromium'),
            path.join(root, e, 'chrome-linux', 'chrome'),
          ];
          for (const p of subCandidates) {
            if (fs.existsSync(p)) return p;
          }
        }
      }
    } catch (_) {}
  }
  return undefined;
}

function parseArgs(argv) {
  const opts = {
    html: '',
    outDir: path.join(os.tmpdir(), 'ludus_v42_blackbox'),
    format: 'landscape',
    minShots: 4,
    jsonOut: '',
  };
  for (let i = 2; i < argv.length; i++) {
    const a = argv[i];
    if (a === '--html' && argv[i + 1]) opts.html = argv[++i];
    else if (a === '--out-dir' && argv[i + 1]) opts.outDir = argv[++i];
    else if (a === '--format' && argv[i + 1]) opts.format = argv[++i];
    else if (a === '--min-shots' && argv[i + 1]) opts.minShots = Number(argv[++i]) || 4;
    else if (a === '--json-out' && argv[i + 1]) opts.jsonOut = argv[++i];
  }
  return opts;
}

function discoverScenePresetsFromHtml(htmlText) {
  const found = [];
  const seen = new Set();
  const re = /scene\s*===\s*['"]([a-zA-Z0-9_-]+)['"]/g;
  let m;
  while ((m = re.exec(htmlText)) !== null) {
    if (!seen.has(m[1])) {
      seen.add(m[1]);
      found.push(m[1]);
    }
  }
  return found;
}

const WEBAUDIO_BLACKBOX_SPY_INIT = `
(() => {
  const stats = {
    contextsCreated: 0,
    bufferTriggers: 0,
    oscTriggers: 0,
    maxBufferPeak: 0,
    minShortSfxLeadingSilenceMs: null,
    maxShortSfxLeadingSilenceMs: 0,
    playbackRatesObserved: [],
    detunesObserved: [],
    oscFreqsObserved: [],
  };
  window.__ludusBlackboxAudioSpy = stats;

  const OrigAC = window.AudioContext || window.webkitAudioContext;
  if (!OrigAC) return;

  const proto = OrigAC.prototype;
  const origCreateBS = proto.createBufferSource;
  if (typeof origCreateBS === 'function') {
    proto.createBufferSource = function (...args) {
      const node = origCreateBS.apply(this, args);
      const origStart = node.start.bind(node);
      node.start = function (...sArgs) {
        stats.bufferTriggers += 1;
        try {
          if (node.playbackRate && typeof node.playbackRate.value === 'number') {
            stats.playbackRatesObserved.push(Number(node.playbackRate.value.toFixed(4)));
          }
          if (node.detune && typeof node.detune.value === 'number') {
            stats.detunesObserved.push(Number(node.detune.value.toFixed(2)));
          }
          const buf = node.buffer;
          if (buf && buf.length > 0 && typeof buf.getChannelData === 'function') {
            const ch0 = buf.getChannelData(0);
            const sr = buf.sampleRate || 44100;
            const scanLen = Math.min(ch0.length, sr * 2);
            let peak = 0;
            let firstNonSilent = -1;
            for (let i = 0; i < scanLen; i++) {
              const a = Math.abs(ch0[i]);
              if (a > peak) peak = a;
              if (firstNonSilent < 0 && a > 0.008) firstNonSilent = i;
            }
            if (peak > stats.maxBufferPeak) stats.maxBufferPeak = Number(peak.toFixed(4));
            if (buf.duration <= 0.65 && firstNonSilent >= 0) {
              const leadMs = Number(((firstNonSilent / sr) * 1000).toFixed(3));
              if (stats.minShortSfxLeadingSilenceMs === null || leadMs < stats.minShortSfxLeadingSilenceMs) {
                stats.minShortSfxLeadingSilenceMs = leadMs;
              }
              if (leadMs > stats.maxShortSfxLeadingSilenceMs) {
                stats.maxShortSfxLeadingSilenceMs = leadMs;
              }
            }
          }
        } catch (_) {}
        return origStart(...sArgs);
      };
      return node;
    };
  }

  const origCreateOsc = proto.createOscillator;
  if (typeof origCreateOsc === 'function') {
    proto.createOscillator = function (...args) {
      const osc = origCreateOsc.apply(this, args);
      const origStart = osc.start.bind(osc);
      osc.start = function (...sArgs) {
        stats.oscTriggers += 1;
        try {
          if (osc.frequency && typeof osc.frequency.value === 'number') {
            stats.oscFreqsObserved.push(Number(osc.frequency.value.toFixed(2)));
          }
        } catch (_) {}
        return origStart(...sArgs);
      };
      return osc;
    };
  }
})();
`;

async function launchBrowserSeatbeltSafe(chromium) {
  const fullExecutablePath = findFullChromiumExecutable();
  const fallbackExecutablePath = findChromiumExecutable() || fullExecutablePath;
  const attempts = [];

  if (fullExecutablePath) {
    attempts.push({
      mode: 'hardware_gpu_headless',
      executablePath: fullExecutablePath,
      args: [
        '--host-resolver-rules=MAP * ~NOTFOUND',
        '--use-gl=angle',
        '--enable-webgl',
        '--ignore-gpu-blocklist',
      ],
    });
  }

  attempts.push(
    {
      mode: 'multi_process_swiftshader',
      executablePath: fallbackExecutablePath,
      args: [
        '--host-resolver-rules=MAP * ~NOTFOUND',
        '--use-gl=angle',
        '--use-angle=swiftshader',
        '--enable-unsafe-swiftshader',
        '--enable-webgl',
        '--ignore-gpu-blocklist',
      ],
    },
    {
      mode: 'seatbelt_single_process',
      executablePath: fallbackExecutablePath,
      args: [
        '--single-process',
        '--disable-gpu',
        '--no-zygote',
        '--no-sandbox',
        '--host-resolver-rules=MAP * ~NOTFOUND',
      ],
    }
  );

  let lastErr = null;
  for (const att of attempts) {
    try {
      const browser = await chromium.launch({
        headless: true,
        executablePath: att.executablePath,
        args: att.args,
      });
      return { browser, launchMode: att.mode, executablePath: att.executablePath || 'default' };
    } catch (err) {
      lastErr = err;
    }
  }
  throw lastErr || new Error('Failed to launch headless Chromium');
}

async function probeGpuInfo(page) {
  return await page.evaluate(() => {
    const info = {
      webglRenderer: null,
      webglVendor: null,
      hasWebGPU: typeof navigator !== 'undefined' && Boolean(navigator.gpu),
    };
    try {
      const c = document.createElement('canvas');
      c.width = 1;
      c.height = 1;
      const gl = c.getContext('webgl2') || c.getContext('webgl') || c.getContext('experimental-webgl');
      if (gl) {
        const dbg = gl.getExtension('WEBGL_debug_renderer_info');
        info.webglRenderer = dbg
          ? String(gl.getParameter(dbg.UNMASKED_RENDERER_WEBGL) || '')
          : String(gl.getParameter(gl.RENDERER) || '');
        info.webglVendor = dbg
          ? String(gl.getParameter(dbg.UNMASKED_VENDOR_WEBGL) || '')
          : String(gl.getParameter(gl.VENDOR) || '');
        const lose = gl.getExtension('WEBGL_lose_context');
        if (lose && typeof lose.loseContext === 'function') lose.loseContext();
      }
    } catch (_) {}
    return info;
  });
}

async function measureLayoutAndCognitiveHud(page) {
  return await page.evaluate(() => {
    const el = document.documentElement;
    const body = document.body;
    const clipped = (node) => node && ['hidden', 'clip'].includes(getComputedStyle(node).overflowX);
    const overflowPx =
      body && !clipped(el) && !clipped(body) ? Math.max(0, el.scrollWidth - window.innerWidth) : 0;

    const visibleText = body ? (body.innerText || '').trim() : '';
    const cjkChars = (visibleText.match(/[\u4e00-\u9fff]/g) || []).length;
    const latinWords = (visibleText.replace(/[\u4e00-\u9fff]/g, ' ').trim().split(/\s+/).filter(Boolean)).length;
    const effectiveWordUnits = latinWords + Math.round(cjkChars * 0.65);

    let hudClusters = 0;
    const hudCandidates = document.querySelectorAll(
      '[id*="hud"] > *, .hud-bar > *, .top-bar > *, header > *, .stat-chip, .resource-pill, .hud-cluster'
    );
    for (const node of hudCandidates) {
      const st = getComputedStyle(node);
      if (st.display === 'none' || st.visibility === 'hidden' || Number(st.opacity) < 0.05) continue;
      const r = node.getBoundingClientRect();
      if (r.width >= 20 && r.height >= 12 && r.bottom > 0 && r.top < window.innerHeight) {
        hudClusters += 1;
      }
    }

    // v4.1: Check title-screen ungrounded pose & un-backed key-hint text collision over bright canvas pixels
    let titleGroundedIssue = null;
    let titleTextContrastIssue = null;
    const titleOverlay = document.querySelector('#title-overlay, .title-overlay, #start-screen');
    if (titleOverlay && getComputedStyle(titleOverlay).display !== 'none') {
      if (window.arcade && typeof window.arcade.getState === 'function') {
        try {
          const st = window.arcade.getState();
          if (st && st.player && st.player.grounded === false && Math.abs(st.player.vy || 0) < 0.01) {
            titleGroundedIssue = 'title_screen_player_frozen_ungrounded_in_air_pose';
          }
        } catch (_) {}
      }
      const keyHint = titleOverlay.querySelector('.title-keys, .key-hints, .controls-hint');
      const canvas = document.querySelector('canvas');
      if (keyHint && canvas) {
        const khStyle = getComputedStyle(keyHint);
        const bgMatch = (khStyle.backgroundColor || '').match(/rgba?\(([^)]+)\)/);
        let ownBgAlpha = 1;
        if (bgMatch) {
          const parts = bgMatch[1].split(',').map((x) => Number(x.trim()));
          ownBgAlpha = parts.length >= 4 ? parts[3] : 1;
        } else if (khStyle.backgroundColor === 'transparent') {
          ownBgAlpha = 0;
        }
        if (ownBgAlpha < 0.35) {
          const kr = keyHint.getBoundingClientRect();
          const cr = canvas.getBoundingClientRect();
          if (kr.width > 20 && kr.height > 8 && cr.width > 0 && cr.height > 0) {
            try {
              const sx = Math.max(0, Math.floor(((kr.left - cr.left) / cr.width) * canvas.width));
              const sy = Math.max(0, Math.floor(((kr.top - cr.top) / cr.height) * canvas.height));
              const sw = Math.min(canvas.width - sx, Math.max(1, Math.floor((kr.width / cr.width) * canvas.width)));
              const sh = Math.min(canvas.height - sy, Math.max(1, Math.floor((kr.height / cr.height) * canvas.height)));
              const ctx2d = canvas.getContext('2d');
              if (ctx2d && sw > 4 && sh > 4) {
                const data = ctx2d.getImageData(sx, sy, sw, sh).data;
                let brightCount = 0;
                const totalPx = sw * sh;
                for (let i = 0; i < data.length; i += 4) {
                  const lum = 0.2126 * data[i] + 0.7152 * data[i + 1] + 0.0722 * data[i + 2];
                  if (lum > 125) brightCount++;
                }
                if (brightCount / totalPx > 0.14) {
                  titleTextContrastIssue = `title_key_hint_overlaps_bright_stage_props_without_scrim(bright_ratio=${(brightCount / totalPx).toFixed(2)})`;
                }
              }
            } catch (_) {}
          }
        }
      }
    }

    const canvases = Array.from(document.querySelectorAll('canvas'));
    const hasActiveCanvas = canvases.some((c) => c.width >= 100 && c.height >= 100);
    const empty = !body || (!visibleText && !hasActiveCanvas);

    return {
      empty,
      overflowPx: Math.round(overflowPx),
      hasActiveCanvas,
      visibleEffectiveWords: effectiveWordUnits,
      visibleHudClusterCount: hudClusters,
      titleGroundedIssue,
      titleTextContrastIssue,
    };
  });
}

async function clickStartOrEnterGameplayIfPresent(page) {
  await page.evaluate(() => {
    const selectors = [
      '#btn-launch-stage',
      '#btn-quick-demo',
      '#btn-enter-sanctuary',
      '#btn-start',
      'button[data-action="start"]',
      '#start-btn',
      '.btn-start',
      'button',
    ];
    const startRegex = /(start|play|launch|demo|battle|enter|踏入|开始|进入|出击|出阵|御守|开战|挑战|演奏|启动)/i;
    for (const sel of selectors) {
      const list = Array.from(document.querySelectorAll(sel));
      for (const btn of list) {
        const st = getComputedStyle(btn);
        if (st.display === 'none' || st.visibility === 'hidden' || Number(st.opacity) < 0.05) continue;
        const r = btn.getBoundingClientRect();
        if (r.width < 16 || r.height < 12) continue;
        const txt = (btn.innerText || btn.textContent || btn.id || '').trim();
        if (sel !== 'button' || startRegex.test(txt)) {
          btn.click();
          return txt;
        }
      }
    }
    return null;
  });
}

async function auditUiChromeTaste(page, phaseLabel) {
  return await page.evaluate((phase) => {
    const systemSansTokens = new Set([
      '-apple-system', 'blinkmacsystemfont', 'system-ui', 'segoe ui', 'arial',
      'helvetica', 'helvetica neue', 'pingfang sc', 'pingfang', 'microsoft yahei',
      'noto sans', 'sans-serif', 'roboto',
    ]);
    // Fixed P1-06 regex: standalone serif NEVER matches "sans-serif"!
    const standaloneSerifRe = /(?<![a-zA-Z-])serif\b/i;
    const loadedCustomFonts = new Set();
    try {
      if (document.fonts && typeof document.fonts.forEach === 'function') {
        document.fonts.forEach((f) => {
          if (f.status === 'loaded' && f.family) {
            loadedCustomFonts.add(f.family.replace(/^['"]|['"]$/g, '').trim().toLowerCase());
          }
        });
      }
    } catch (_) {}

    const hasOrnamentalFrame = (node, maxDepth = 0) => {
      let cur = node;
      for (let d = 0; d <= maxDepth && cur; d++) {
        const cst = getComputedStyle(cur);
        if (/polygon|path/i.test(cst.clipPath || '')) return true;
        if (/url\(/i.test(cst.backgroundImage || '') || /url\(/i.test(cst.borderImageSource || '')) return true;
        if (Boolean(cur.querySelector && cur.querySelector('svg'))) return true;
        if (d > 0 && /gradient\(/i.test(cst.borderImageSource || '')) return true;
        cur = cur.parentElement;
      }
      return false;
    };

    const selectors = [
      'button',
      '[role="button"]',
      '[id*="hud"]',
      '[id*="hud"] > *',
      '.hud-bar > *',
      '.top-bar > *',
      '.stat-chip',
      '.resource-pill',
      '.hud-cluster',
      '.title-keys',
      '.key-hints',
      '.controls-hint',
      '.touch-btn',
      '.virtual-btn',
      '.mobile-controls button',
      '[class*="boss-hp"]',
      '[class*="hp-bar"]',
      '[class*="health-bar"]',
    ];
    const seen = new Set();
    const pillOffenders = [];
    const genericFontOffenders = [];
    const flatBarOffenders = [];
    const plainDarkCardOffenders = [];
    let inspectedCount = 0;

    for (const sel of selectors) {
      let nodes = [];
      try { nodes = Array.from(document.querySelectorAll(sel)); } catch (_) {}
      for (const el of nodes) {
        if (seen.has(el)) continue;
        seen.add(el);
        const st = getComputedStyle(el);
        if (st.display === 'none' || st.visibility === 'hidden' || Number(st.opacity) < 0.08) continue;
        const r = el.getBoundingClientRect();
        if (r.width < 20 || r.height < 6 || r.bottom <= 0 || r.top >= window.innerHeight) continue;
        inspectedCount += 1;

        const tagDesc = `${el.tagName.toLowerCase()}${el.id ? '#' + el.id : ''}${el.className && typeof el.className === 'string' ? '.' + el.className.trim().split(/\s+/).slice(0, 2).join('.') : ''}`;
        const br = parseFloat(st.borderTopLeftRadius || '0') || 0;
        const hasOwnOrnament = hasOrnamentalFrame(el, 0);
        // P1-06: Pill MUST have capsule aspect ratio `width >= height * 1.45` (exempts 1:1 circular badges/orbs!)
        const isCapsuleAspect = r.width >= r.height * 1.45;
        const isPill = isCapsuleAspect && (br >= 16 || (r.height >= 16 && br >= r.height * 0.42));
        if (isPill && !hasOwnOrnament) {
          pillOffenders.push({ element: tagDesc, borderRadiusPx: Number(br.toFixed(1)), width: Math.round(r.width), height: Math.round(r.height) });
        }

        const txt = (el.innerText || '').trim();
        if (txt.length >= 2) {
          const ff = st.fontFamily || '';
          const firstFamily = ff.split(',')[0].replace(/^['"]|['"]$/g, '').trim().toLowerCase();
          const isCustomFirst = Boolean(firstFamily) && !systemSansTokens.has(firstFamily);
          const usesLoadedCustom = loadedCustomFonts.has(firstFamily);
          const usesStandaloneSerif = standaloneSerifRe.test(ff);
          if (!isCustomFirst && !usesLoadedCustom && !usesStandaloneSerif) {
            genericFontOffenders.push({ element: tagDesc, fontFamily: ff.slice(0, 80) });
          }
        }

        const hasBackdropBlur = st.backdropFilter && st.backdropFilter !== 'none';
        const bgCol = st.backgroundColor || '';
        const isDarkFlatBg = /rgba?\(\s*[0-4]?\d\s*,\s*[0-4]?\d\s*,\s*[0-5]?\d/i.test(bgCol);
        if (isDarkFlatBg && (hasBackdropBlur || isPill) && !hasOwnOrnament && r.width >= 70) {
          plainDarkCardOffenders.push({ element: tagDesc, backgroundColor: bgCol, backdropFilter: st.backdropFilter });
        }

        // P1-06: For inner `.fill` HP bars, check 2 ancestor levels for ornamental frame/SVG/clip-path before flagging!
        if (/hp|health|boss/i.test(tagDesc) && r.width >= 60 && r.height <= 20) {
          const hasAncestorOrnament = hasOrnamentalFrame(el, 2);
          if (!hasAncestorOrnament && st.backgroundImage === 'none') {
            flatBarOffenders.push({ element: tagDesc, width: Math.round(r.width), height: Math.round(r.height) });
          }
        }
      }
    }

    const issues = [];
    if (pillOffenders.length >= 2) {
      issues.push(`${phase}:saas_css_pill_chrome_detected(${pillOffenders.length}_elements:${pillOffenders.slice(0, 3).map(x => x.element).join(',')})`);
    }
    if (plainDarkCardOffenders.length >= 2) {
      issues.push(`${phase}:plain_dark_saas_hud_cards_without_diegetic_ornament(${plainDarkCardOffenders.length}_cards)`);
    }
    if (genericFontOffenders.length >= 2 && pillOffenders.length >= 1) {
      issues.push(`${phase}:generic_system_sans_ui_typography(${genericFontOffenders.length}_elements)`);
    }
    if (flatBarOffenders.length >= 1) {
      issues.push(`${phase}:flat_unornamented_solid_hp_or_boss_bar(${flatBarOffenders.map(x => x.element).join(',')})`);
    }

    return {
      phase,
      inspectedCount,
      saas_pill_count: pillOffenders.length,
      plain_dark_card_count: plainDarkCardOffenders.length,
      generic_sans_count: genericFontOffenders.length,
      flat_bar_count: flatBarOffenders.length,
      pillOffenders: pillOffenders.slice(0, 8),
      genericFontOffenders: genericFontOffenders.slice(0, 6),
      flatBarOffenders: flatBarOffenders.slice(0, 4),
      issues,
      ok: issues.length === 0,
    };
  }, phaseLabel);
}

async function probeInputToPixelLatency(page) {
  const probeSetup = await page.evaluate(async () => {
    // P1-07: Select the LARGEST visible <canvas> (avoids grabbing a static background layer in multi-canvas games!)
    window.__ludusFindMainCanvas = () => {
      const canvases = Array.from(document.querySelectorAll('canvas'));
      let best = null;
      let bestArea = 0;
      for (const c of canvases) {
        if (!c || c.width === 0 || c.height === 0) continue;
        const st = getComputedStyle(c);
        if (st.display === 'none' || st.visibility === 'hidden' || Number(st.opacity) < 0.05) continue;
        const r = c.getBoundingClientRect();
        const area = Math.max(0, r.width) * Math.max(0, r.height);
        if (area > bestArea) {
          bestArea = area;
          best = c;
        }
      }
      return best;
    };

    window.__ludusSampleCanvasLuma = () => {
      const c = window.__ludusFindMainCanvas();
      if (!c || c.width === 0 || c.height === 0) return null;
      let tmp = window.__ludusProbeCanvas;
      if (!tmp) {
        tmp = document.createElement('canvas');
        tmp.width = 96;
        tmp.height = 54;
        window.__ludusProbeCanvas = tmp;
      }
      const tctx = tmp.getContext('2d', { willReadFrequently: true });
      tctx.clearRect(0, 0, 96, 54);
      try {
        tctx.drawImage(c, 0, 0, 96, 54);
        const img = tctx.getImageData(0, 0, 96, 54).data;
        const out = new Float32Array(96 * 54);
        for (let i = 0, j = 0; i < img.length; i += 4, j++) {
          out[j] = 0.2126 * img[i] + 0.7152 * img[i + 1] + 0.0722 * img[i + 2];
        }
        return Array.from(out);
      } catch (_) {
        return null;
      }
    };

    window.__ludusReadGameplaySig = () => {
      if (!window.arcade || typeof window.arcade.getState !== 'function') return null;
      try {
        const st = window.arcade.getState();
        const p = st && st.player ? st.player : null;
        return p ? {
          x: Number(p.x || 0),
          y: Number(p.y || 0),
          vx: Number(p.vx || 0),
          vy: Number(p.vy || 0),
          atkActive: Boolean(p.attack && p.attack.active),
          atkFrame: Number((p.attack && p.attack.frame) || 0),
          state: String(p.state || ''),
          shotsFired: Number(p.shotsFired || 0),
          projCount: Array.isArray(st.projectiles) ? st.projectiles.length : 0,
        } : null;
      } catch (_) {
        return null;
      }
    };

    const nextRaf = () => new Promise((res) => requestAnimationFrame(() => res()));
    await nextRaf();
    const s0 = window.__ludusSampleCanvasLuma();
    return { hasCanvas: Boolean(s0) };
  });

  if (!probeSetup.hasCanvas) {
    return {
      measured: false,
      usedArcadeStepCheat: false,
      firstResponseFrame: null,
      reason: 'no_readable_2d_or_composited_canvas',
    };
  }

  // v4.3 Pure Real DOM Keyboard Event -> requestAnimationFrame Pixel Response (ZERO window.arcade.step calls!)
  async function measureSingleAction(actionName, keys) {
    // P1-07: Sample 4 consecutive idle frames right before keypress for true local ambient baselineDrift
    const snapBefore = await page.evaluate(async () => {
      const nextRaf = () => new Promise((res) => requestAnimationFrame(() => res()));
      const idleFrames = [];
      for (let i = 0; i < 4; i++) {
        await nextRaf();
        const s = window.__ludusSampleCanvasLuma();
        if (s) idleFrames.push(s);
      }
      let localDrift = 0;
      for (let i = 1; i < idleFrames.length; i++) {
        let sum = 0;
        const a = idleFrames[i - 1], b = idleFrames[i];
        for (let j = 0; j < a.length; j++) sum += Math.abs(b[j] - a[j]);
        const mad = sum / a.length;
        if (mad > localDrift) localDrift = mad;
      }
      const base = idleFrames.length > 0 ? idleFrames[idleFrames.length - 1] : window.__ludusSampleCanvasLuma();
      const sigBefore = window.__ludusReadGameplaySig();
      return { base, localDrift, sigBefore };
    });

    for (const k of keys) {
      await page.keyboard.down(k).catch(() => {});
    }

    const res = await page.evaluate(async ({ base, localDrift, sigBefore }) => {
      const driftFloor = Math.max(0.22, localDrift * 1.45);
      const nextRaf = () => new Promise((res) => requestAnimationFrame(() => res()));
      const diffs = [];
      let firstPixelFrame = null;
      let stateChanged = false;

      for (let f = 1; f <= 8; f++) {
        await nextRaf();
        // STRICT v4.3 RULE: NEVER call window.arcade.step() here! Measure real DOM -> rAF -> Canvas latency.
        const cur = window.__ludusSampleCanvasLuma();
        const sigNow = window.__ludusReadGameplaySig();
        if (sigBefore && sigNow) {
          if (
            Math.abs(sigNow.x - sigBefore.x) > 0.005 ||
            Math.abs(sigNow.y - sigBefore.y) > 0.005 ||
            Math.abs(sigNow.vx - sigBefore.vx) > 0.05 ||
            Math.abs(sigNow.vy - sigBefore.vy) > 0.05 ||
            sigNow.atkActive !== sigBefore.atkActive ||
            sigNow.atkFrame !== sigBefore.atkFrame ||
            sigNow.state !== sigBefore.state ||
            sigNow.shotsFired !== sigBefore.shotsFired ||
            sigNow.projCount !== sigBefore.projCount
          ) {
            stateChanged = true;
          }
        }
        if (!cur || !base) continue;
        let sum = 0;
        for (let i = 0; i < cur.length; i++) sum += Math.abs(cur[i] - base[i]);
        const mad = Number((sum / cur.length).toFixed(4));
        diffs.push(mad);
        if (firstPixelFrame === null && mad > driftFloor) {
          // If state API exists, prohibit ambient torch/particle drift from faking a dead key!
          if (!sigBefore || stateChanged) {
            firstPixelFrame = f;
          }
        }
      }
      return {
        firstFrame: firstPixelFrame,
        driftFloor: Number(driftFloor.toFixed(4)),
        localDrift: Number(localDrift.toFixed(4)),
        frameDiffs: diffs,
        stateMoved: sigBefore ? stateChanged : null,
      };
    }, { base: snapBefore.base, localDrift: snapBefore.localDrift, sigBefore: snapBefore.sigBefore });

    for (const k of keys) {
      await page.keyboard.up(k).catch(() => {});
    }
    await page.waitForTimeout(70);

    return {
      action: actionName,
      keys,
      firstResponseFrame: res.firstFrame,
      withinSwink100ms6fLimit: res.firstFrame !== null && res.firstFrame <= 6,
      baselineDriftLuma: res.localDrift,
      thresholdLuma: res.driftFloor,
      frameDiffs: res.frameDiffs,
      stateMoved: res.stateMoved,
    };
  }

  const moveProbe = await measureSingleAction('move', ['KeyD', 'ArrowRight']);
  const jumpProbe = await measureSingleAction('jump', ['Space']);
  const attackProbe = await measureSingleAction('attack', ['KeyJ']);
  const actionProbes = { move: moveProbe, jump: jumpProbe, attack: attackProbe };

  // P1-07: Do NOT let Math.min hide broken jump/attack! Require `move` <= 6f AND at least one primary action (`jump` or `attack`) <= 6f!
  const moveOk = moveProbe.withinSwink100ms6fLimit;
  const primaryActionFrames = [jumpProbe.firstResponseFrame, attackProbe.firstResponseFrame].filter((v) => typeof v === 'number');
  const primaryActionOk = jumpProbe.withinSwink100ms6fLimit || attackProbe.withinSwink100ms6fLimit;
  const coreFrames = [
    moveProbe.firstResponseFrame,
    primaryActionFrames.length > 0 ? Math.min(...primaryActionFrames) : null,
  ].filter((v) => typeof v === 'number');
  const firstResponseFrame = moveProbe.firstResponseFrame;
  const worstCoreResponseFrame = coreFrames.length === 2 ? Math.max(...coreFrames) : null;

  return {
    measured: true,
    usedArcadeStepCheat: false,
    firstResponseFrame,
    worstActionResponseFrame: worstCoreResponseFrame,
    withinSwink100ms6fLimit: Boolean(moveOk && primaryActionOk && worstCoreResponseFrame !== null && worstCoreResponseFrame <= 6),
    baselineDriftLuma: moveProbe.baselineDriftLuma,
    thresholdLuma: moveProbe.thresholdLuma,
    frameDiffs: moveProbe.frameDiffs,
    actions: actionProbes,
  };
}

/**
 * v4.3 Contact Filmstrip Capture (Tessera / VideoGameQA-Bench + Williams C3 / Gilland C4):
 * Triggers a combat attack/impact moment and captures 6 consecutive frames stitched horizontally
 * into `blackbox_impact_filmstrip.png`, measuring impact flash streak (<=3f) & pose dynamics.
 */
async function captureImpactContactFilmstrip(page, outPath) {
  await page.keyboard.down('KeyJ').catch(() => {});
  const stripRes = await page.evaluate(async () => {
    const c = (typeof window.__ludusFindMainCanvas === 'function' ? window.__ludusFindMainCanvas() : document.querySelector('canvas'));
    if (!c || c.width === 0 || c.height === 0) return { captured: false };
    const nextRaf = () => new Promise((res) => requestAnimationFrame(() => res()));
    const fw = 240;
    const fh = 135;
    const frames = 6;
    const strip = document.createElement('canvas');
    strip.width = fw * frames;
    strip.height = fh;
    const sctx = strip.getContext('2d', { willReadFrequently: true });
    if (!sctx) return { captured: false };

    const frameStats = [];
    let prevData = null;
    let flashStreak = 0;
    let maxFlashStreak = 0;
    let movingPairs = 0;

    for (let i = 0; i < frames; i++) {
      if (window.arcade && typeof window.arcade.step === 'function') {
        try { window.arcade.step(1, { mx: 1, my: 0, attack: i === 0 || i === 1 }); } catch (_) {}
      }
      await nextRaf();
      try {
        sctx.drawImage(c, 0, 0, c.width, c.height, i * fw, 0, fw, fh);
        const img = sctx.getImageData(i * fw, 0, fw, fh).data;
        let brightRatio = 0;
        let diffSum = 0;
        const pxCount = fw * fh;
        for (let p = 0; p < img.length; p += 4) {
          const lum = 0.2126 * img[p] + 0.7152 * img[p + 1] + 0.0722 * img[p + 2];
          if (lum > 235) brightRatio += 1;
          if (prevData) {
            diffSum += Math.abs(img[p] - prevData[p]) + Math.abs(img[p + 1] - prevData[p + 1]) + Math.abs(img[p + 2] - prevData[p + 2]);
          }
        }
        const hiFrac = brightRatio / pxCount;
        flashStreak = hiFrac > 0.22 ? flashStreak + 1 : 0;
        if (flashStreak > maxFlashStreak) maxFlashStreak = flashStreak;
        const mad = prevData ? Number((diffSum / (pxCount * 3)).toFixed(3)) : 0;
        if (prevData && mad >= 0.45) movingPairs += 1;
        frameStats.push({ frame: i, bright_gt235_ratio: Number(hiFrac.toFixed(4)), mean_abs_diff_prev: mad });
        prevData = new Uint8ClampedArray(img);
      } catch (_) {
        return { captured: false };
      }
    }
    try {
      const dataUrl = strip.toDataURL('image/png');
      return {
        captured: true,
        frames,
        max_flash_streak_frames: maxFlashStreak,
        moving_adjacent_pairs: movingPairs,
        frame_stats: frameStats,
        dataUrl,
      };
    } catch (_) {
      return { captured: false };
    }
  });
  await page.keyboard.up('KeyJ').catch(() => {});

  if (stripRes && stripRes.captured && stripRes.dataUrl) {
    const b64 = stripRes.dataUrl.replace(/^data:image\/png;base64,/, '');
    fs.writeFileSync(outPath, Buffer.from(b64, 'base64'));
    return {
      captured: true,
      path: outPath,
      frames: stripRes.frames,
      max_flash_streak_frames: stripRes.max_flash_streak_frames,
      moving_adjacent_pairs: stripRes.moving_adjacent_pairs,
      frame_stats: stripRes.frame_stats,
    };
  }
  return { captured: false, path: null };
}

/**
 * Closed-loop black-box playtest controller: NEVER uses `?scene=` URLs or `loadRoom()`!
 * Plays from Room 0 forward via `window.arcade.step(1, input)` (reading `window.arcade.getState()`
 * as a pure black-box sensor) across two milestones (Mid-game & Climax/Boss) while auditing
 * finite state numbers, abyss soft-locks, and real room-to-room traversal.
 */
async function advanceClosedLoopGameplayChunk(page, targetMinRoom, maxFrames) {
  return await page.evaluate(
    ({ targetRoom, budget }) => {
      function scanNonFinite(obj, pathPrefix, out, depth) {
        if (depth > 4 || !obj || typeof obj !== 'object' || out.length >= 5) return;
        if (Array.isArray(obj)) {
          for (let i = 0; i < Math.min(obj.length, 12); i++) {
            const v = obj[i];
            if (typeof v === 'number' && !Number.isFinite(v)) out.push(`${pathPrefix}[${i}]=${String(v)}`);
            else if (v && typeof v === 'object') scanNonFinite(v, `${pathPrefix}[${i}]`, out, depth + 1);
          }
          return;
        }
        for (const k of Object.keys(obj)) {
          if (k === 'telemetry') continue;
          const v = obj[k];
          if (typeof v === 'number' && !Number.isFinite(v)) {
            out.push(`${pathPrefix}.${k}=${String(v)}`);
          } else if (v && typeof v === 'object') {
            scanNonFinite(v, `${pathPrefix}.${k}`, out, depth + 1);
          }
        }
      }

      if (!window.arcade || typeof window.arcade.step !== 'function' || typeof window.arcade.getState !== 'function') {
        return { supported: false };
      }

      const st0 = window.arcade.getState();
      if (st0 && st0.genre === 'tower_defense' && typeof window.arcade.command === 'function') {
        const tdTotalWaves = Math.max(1, Number(st0.totalWaves || 8));
        const tdTargetWave = Math.min(tdTotalWaves, Math.max(2, targetRoom + 1));
        const tdPlan = [
          ['pad_2', 'arrow'], ['pad_4', 'frost'], ['pad_2', 'upgrade'],
          ['pad_0', 'mortar'], ['pad_1', 'thunder'], ['pad_4', 'upgrade'],
          ['pad_6', 'arrow'], ['pad_3', 'thunder'], ['pad_5', 'mortar'],
          ['pad_7', 'frost'], ['pad_8', 'arrow'],
        ];
        let maxWaveReached = Math.max(0, Number(st0.wave || 0) - 1);
        let tdNan = [];
        for (let f = 0; f < budget; f++) {
          const st = window.arcade.getState();
          if (!st) break;
          if (st.status === 'ready') window.arcade.command({ type: 'startGame' });
          if (tdNan.length === 0) scanNonFinite(st, 'state', tdNan, 0);
          if (typeof st.wave === 'number' && st.wave - 1 > maxWaveReached) {
            maxWaveReached = st.wave - 1;
          }
          if (st.status === 'victory' || st.status === 'defeat') break;
          if (st.wave >= tdTargetWave && (st.enemies || []).length >= 2) {
            // Stop right during live combat of the target wave so screenshot captures active action!
            if (st.wave < tdTotalWaves || (st.enemies || []).some((e) => e.isBoss && e.x > 180)) {
              break;
            }
          }
          if (!st.waveActive && st.canCallNextWave) {
            window.arcade.command({ type: 'callNextWave' });
          }
          let acted = false;
          for (let i = 0; i < tdPlan.length; i++) {
            const [pid, act] = tdPlan[i];
            const existing = (st.towers || []).find((t) => t.padId === pid);
            if (act === 'upgrade') {
              if (existing && existing.level < 2 && existing.upgradeCost && st.gold >= existing.upgradeCost) {
                const r = window.arcade.command({ type: 'upgradeTower', padId: pid });
                if (r && r.ok) { acted = true; break; }
              }
            } else if (!existing) {
              const r = window.arcade.command({ type: 'placeTower', padId: pid, kind: act });
              if (r && r.ok) { acted = true; break; }
            }
          }
          if (!acted) {
            for (const t of (st.towers || [])) {
              if (t.upgradeCost && st.gold >= t.upgradeCost) {
                window.arcade.command({ type: 'upgradeTower', padId: t.padId });
                break;
              }
            }
          }
          if (st.thunderReady && (st.enemies || []).length >= 5) {
            const tg = st.enemies[Math.floor(st.enemies.length / 2)];
            window.arcade.command({ type: 'castThunderStrike', x: tg.x, y: tg.y });
          }
          window.arcade.step(6);
        }
        return {
          supported: true,
          totalRooms: tdTotalWaves,
          maxRoomReached: maxWaveReached,
          maxPlayerY: 0,
          deaths: 0,
          nanPaths: tdNan,
        };
      }

      const totalRooms =
        (window.LudusSimCore && Array.isArray(window.LudusSimCore.ROOM_CONFIGS)
          ? window.LudusSimCore.ROOM_CONFIGS.length
          : 8);

      let maxRoomReached = 0;
      let maxPlayerY = 0;
      let nanPaths = [];
      let deaths = 0;
      let jumpHoldLeft = 0;
      let stuckCounter = 0;
      let lastX = 0;
      let lastRoom = -1;
      let climbCommitPlat = null;
      let climbCommitTimer = 0;

      function hasSameLevelFloor(platforms, x, feetY) {
        return platforms.some((s) => x >= s.x + 0.08 && x <= s.x + s.w - 0.08 && Math.abs(s.y - feetY) <= 0.65);
      }

      function hasAnyFloorBelow(platforms, roomH, x, feetY) {
        return platforms.some(
          (s) => x >= s.x + 0.12 && x <= s.x + s.w - 0.12 && s.y >= feetY - 0.5 && s.y <= roomH - 0.5
        );
      }

      function findNextClimbPlatform(platforms, p, targetX, targetFeetY) {
        const pFeet = p.y + (p.h || 1.65);
        const pcx = p.x + (p.w || 0.85) * 0.5;
        let best = null;
        let bestScore = Infinity;
        for (const s of platforms) {
          const dyUp = pFeet - s.y;
          if (dyUp < 0.35 || dyUp > 3.35) continue;
          if (s.y < targetFeetY - 1.2) continue;
          const scx = s.x + s.w * 0.5;
          const score = Math.abs(scx - pcx) * 0.9 + Math.hypot(targetX - scx, targetFeetY - s.y) * 0.65 - dyUp * 0.7;
          if (score < bestScore) {
            bestScore = score;
            best = s;
          }
        }
        return best;
      }

      for (let f = 0; f < budget; f++) {
        const st = window.arcade.getState();
        if (!st) break;
        if (typeof st.roomIndex === 'number' && st.roomIndex > maxRoomReached) {
          maxRoomReached = st.roomIndex;
        }
        if (nanPaths.length === 0) {
          scanNonFinite(st, 'state', nanPaths, 0);
        }

        if (st.status === 'victory') break;
        if (st.status === 'defeat') {
          deaths++;
          if (typeof window.arcade.restart === 'function' && deaths <= 2) {
            window.arcade.restart({ startRoom: 0 });
            continue;
          }
          break;
        }

        const p = st.player;
        if (!p) {
          window.arcade.step(1, { mx: 1, my: 0, dash: f % 90 === 30 });
          continue;
        }
        if (p.y > maxPlayerY) maxPlayerY = p.y;

        if (st.roomIndex !== lastRoom) {
          lastRoom = st.roomIndex;
          jumpHoldLeft = 0;
          stuckCounter = 0;
          climbCommitPlat = null;
          climbCommitTimer = 0;
          lastX = p.x;
        }

        const room = st.room || {};
        const roomW = room.width || 44;
        const roomH = room.height || 24;
        const platforms = room.platforms || [];
        const walls = room.walls || [];
        const hazards = st.hazards || room.hazards || [];
        const enemies = (st.enemies || []).filter((e) => e.alive && !e.isDummy);
        const projs = st.projectiles || [];
        const pcx = p.x + (p.w || 0.85) * 0.5;
        const pcy = p.y + (p.h || 1.65) * 0.5;
        const pFeet = p.y + (p.h || 1.65);

        let mx = 0;
        let my = 0;
        let jump = false;
        let attack = false;
        let parry = false;
        let dash = false;
        let actedInCombat = false;

        const parryReady = !p.attack || !p.attack.active || (p.attack.kind !== 'parry' && p.attack.frame >= 4);
        const incomingProj = projs.find((pr) => {
          if (pr.owner === 'player') return false;
          const dx = pcx - pr.x;
          const dy = pcy - pr.y;
          const approaching = dx * pr.vx > 0;
          const tti = Math.abs(pr.vx) > 0.5 ? Math.abs(dx / pr.vx) : 99;
          return approaching && tti <= 0.16 && Math.abs(dy) <= 1.65;
        });

        if (incomingProj) {
          mx = incomingProj.vx > 0 ? -1 : 1;
          if (parryReady) parry = true;
          else dash = true;
          actedInCombat = true;
        }

        let targetEnemy = null;
        let bestCost = Infinity;
        for (const e of enemies) {
          const ecx = e.x + (e.w || 1) * 0.5;
          const eFeet = e.y + (e.h || 1.6);
          const elevPenalty = Math.max(0, pFeet - eFeet) * 1.6 + Math.max(0, eFeet - pFeet) * 0.6;
          const cost = Math.abs(ecx - pcx) + elevPenalty;
          if (cost < bestCost) {
            bestCost = cost;
            targetEnemy = e;
          }
        }

        if (!actedInCombat && targetEnemy) {
          const e = targetEnemy;
          const ecx = e.x + (e.w || 1) * 0.5;
          const ecy = e.y + (e.h || 1.6) * 0.5;
          const dx = ecx - pcx;
          const dy = ecy - pcy;
          const absDx = Math.abs(dx);
          const absDy = Math.abs(dy);
          const eState = e.state || e.aiState;
          const tLeft = typeof e.telegraphFramesLeft === 'number'
            ? e.telegraphFramesLeft
            : Math.max(0, (e.telegraphFrames || 24) - (e.stateFrame || 0));

          if (eState === 'telegraph' && tLeft <= 5 && absDx <= (e.attackRange || 2.4) + 0.95 && absDy <= 2.2) {
            mx = dx >= 0 ? 1 : -1;
            if (!p.attack || !p.attack.active) parry = true;
            else {
              mx = dx >= 0 ? -1 : 1;
              dash = true;
            }
            actedInCombat = true;
          } else if (!p.grounded && p.vy > -1.5 && absDx <= 0.95 && pFeet <= e.y + 0.65 && e.y - pFeet <= 1.5) {
            mx = dx >= 0 ? 1 : -1;
            my = 1;
            if (!p.attack || !p.attack.active) attack = true;
            actedInCombat = true;
          } else if (absDy <= 1.75 && absDx <= 1.85) {
            mx = absDx > 1.05 ? (dx >= 0 ? 1 : -1) : (absDx < 0.55 ? (dx >= 0 ? -1 : 1) : 0);
            if (!p.attack || !p.attack.active) {
              mx = dx >= 0 ? 1 : -1;
              attack = true;
            } else if ((p.attack.kind === 'combo1' || p.attack.kind === 'combo2') && p.attack.frame >= 5 && !p.attack.queuedCombo) {
              mx = dx >= 0 ? 1 : -1;
              attack = true;
            }
            actedInCombat = true;
          }
        }

        if (!actedInCombat) {
          let goalX = room.exit ? room.exit.x + room.exit.w * 0.5 : (room.exitX || roomW - 2.5);
          let goalFeetY = room.exit ? room.exit.y + room.exit.h : pFeet;
          if (targetEnemy) {
            goalX = targetEnemy.x + (targetEnemy.w || 1) * 0.5;
            goalFeetY = targetEnemy.y + (targetEnemy.h || 1.6);
          }

          let navX = goalX;
          let wantClimbJump = false;

          if (p.grounded && goalFeetY > pFeet + 0.85) {
            const currPlat = platforms.find(
              (s) => (s.oneWay || s.kind !== 'stone') && Math.abs(s.y - pFeet) <= 0.25 && p.x + (p.w || 0.85) > s.x && p.x < s.x + s.w
            );
            if (currPlat) {
              const leftDrop = currPlat.x - 0.85;
              const rightDrop = currPlat.x + currPlat.w + 0.85;
              const leftSafe = leftDrop > 1.3 && hasAnyFloorBelow(platforms, roomH, leftDrop, pFeet + 0.6);
              const rightSafe = rightDrop < roomW - 1.3 && hasAnyFloorBelow(platforms, roomH, rightDrop, pFeet + 0.6);
              if (leftSafe && rightSafe) navX = Math.abs(goalX - leftDrop) <= Math.abs(goalX - rightDrop) ? leftDrop : rightDrop;
              else if (rightSafe) navX = rightDrop;
              else if (leftSafe) navX = leftDrop;
            }
          }

          if (climbCommitTimer > 0) {
            climbCommitTimer--;
            if (p.grounded && climbCommitPlat && Math.abs(pFeet - climbCommitPlat.y) <= 0.25) {
              climbCommitPlat = null;
              climbCommitTimer = 0;
            }
          } else {
            climbCommitPlat = null;
          }

          if (goalFeetY < pFeet - 0.75) {
            const nextPlat = climbCommitPlat || findNextClimbPlatform(platforms, p, goalX, goalFeetY);
            if (nextPlat) {
              climbCommitPlat = nextPlat;
              climbCommitTimer = Math.max(climbCommitTimer, 18);
              navX = nextPlat.x + nextPlat.w * 0.5;
              const horizDistToEdge = pcx < nextPlat.x
                ? nextPlat.x - pcx
                : (pcx > nextPlat.x + nextPlat.w ? pcx - (nextPlat.x + nextPlat.w) : 0);
              if (p.grounded && horizDistToEdge <= 2.5) wantClimbJump = true;
            }
          }

          const rawDx = navX - pcx;
          mx = Math.abs(rawDx) > 0.2 ? (rawDx >= 0 ? 1 : -1) : 0;

          if (!p.grounded && p.vy >= 0) {
            for (const h of hazards) {
              const hr = h.r || 1.35;
              if (Math.abs(pcx - h.x) <= hr + 0.9 && h.y - pFeet >= -0.4 && h.y - pFeet <= hr + 1.2) {
                my = 1;
                if (!p.attack || !p.attack.active) attack = true;
                break;
              }
            }
          }

          if (p.grounded && mx !== 0) {
            const probeX = pcx + mx * 0.85;
            const sameFloorAhead = hasSameLevelFloor(platforms, probeX, pFeet);
            const anyFloorBelowAhead = hasAnyFloorBelow(platforms, roomH, probeX, pFeet);
            const lowWallAhead = walls.some((w) => {
              if (w.x <= 1.0 || w.x >= roomW - 2.0 || w.y <= 1.0) return false;
              const minX = Math.min(p.x, p.x + mx * 0.85);
              const maxX = Math.max(p.x + (p.w || 0.85), p.x + (p.w || 0.85) + mx * 0.85);
              return maxX > w.x && minX < w.x + w.w && w.y < pFeet - 0.08 && w.y + w.h > p.y + 0.08;
            });
            if (lowWallAhead || (!sameFloorAhead && (!anyFloorBelowAhead || goalFeetY <= pFeet + 0.4))) {
              wantClimbJump = true;
            }
          }

          if (mx !== 0 && Math.abs(p.x - lastX) < 0.025 && (!p.attack || !p.attack.active)) {
            stuckCounter++;
            if (stuckCounter >= 12 && p.grounded) {
              wantClimbJump = true;
              stuckCounter = 0;
            }
          } else {
            stuckCounter = 0;
          }
          lastX = p.x;

          if (wantClimbJump && (p.grounded || (p.coyoteFramesLeft || 0) > 0)) {
            jumpHoldLeft = 24;
          }
          if (!p.grounded && p.canAirDash && (p.dashCooldownLeft || 0) <= 0 && mx !== 0) {
            if (!hasAnyFloorBelow(platforms, roomH, pcx, pFeet) && p.vy > 0.6) {
              dash = true;
            }
          }
        }

        if (jumpHoldLeft > 0) {
          jump = true;
          jumpHoldLeft--;
        }

        window.arcade.step(1, { mx, my, jump, attack, parry, dash });

        const after = window.arcade.getState();
        if (after && typeof after.roomIndex === 'number' && after.roomIndex >= targetRoom) {
          if (after.roomIndex > maxRoomReached) maxRoomReached = after.roomIndex;
          for (let k = 0; k < 22; k++) {
            window.arcade.step(1, { mx: 1, my: 0, jump: k >= 4 && k <= 12, attack: k === 16 });
          }
          break;
        }
      }

      const endSnap = window.arcade.getState();
      return {
        supported: true,
        totalRooms,
        maxRoomReached,
        currentRoom: endSnap && typeof endSnap.roomIndex === 'number' ? endSnap.roomIndex : 0,
        status: endSnap ? endSnap.status : 'unknown',
        maxPlayerY: Number(maxPlayerY.toFixed(2)),
        nanPaths,
        deaths,
      };
    },
    { targetRoom: targetMinRoom, budget: maxFrames }
  );
}

async function run() {
  const opts = parseArgs(process.argv);
  if (!opts.html || !fs.existsSync(opts.html)) {
    console.error(JSON.stringify({ ok: false, error: `Missing --html file: ${opts.html}` }));
    process.exit(2);
  }

  fs.mkdirSync(opts.outDir, { recursive: true });
  for (const f of fs.readdirSync(opts.outDir)) {
    if (/^blackbox_\d+.*\.png$/i.test(f)) {
      fs.unlinkSync(path.join(opts.outDir, f));
    }
  }

  const htmlAbs = path.resolve(opts.html);
  const htmlText = fs.readFileSync(htmlAbs, 'utf-8');
  const scenePresets = discoverScenePresetsFromHtml(htmlText);

  const pw = loadPlaywright();
  const { browser, launchMode, executablePath } = await launchBrowserSeatbeltSafe(pw.chromium);

  const desktopVp = opts.format === 'portrait' ? { width: 540, height: 960 } : { width: 1280, height: 720 };
  const mobileVp = opts.format === 'portrait' ? { width: 390, height: 844 } : { width: 844, height: 390 };

  const runtimeErrors = [];
  const cspOrNetworkErrors = [];
  const capturedShots = [];

  const deskCtx = await browser.newContext({
    viewport: desktopVp,
    deviceScaleFactor: 1,
    offline: true,
  });
  await deskCtx.addInitScript(WEBAUDIO_BLACKBOX_SPY_INIT);
  const page = await deskCtx.newPage();

  page.on('pageerror', (e) => runtimeErrors.push(`desktop:pageerror:${(e.message || String(e)).slice(0, 180)}`));
  page.on('console', (msg) => {
    if (msg.type() === 'error') {
      const t = msg.text();
      if (/Content Security Policy|Refused to|blocked by CORS|ERR_INTERNET_DISCONNECTED/i.test(t)) {
        cspOrNetworkErrors.push(`desktop:csp_or_net:${t.slice(0, 180)}`);
      } else {
        runtimeErrors.push(`desktop:console.error:${t.slice(0, 180)}`);
      }
    }
  });

  const baseUrl = 'file://' + htmlAbs;
  await page.goto(baseUrl, { waitUntil: 'load', timeout: 25000 });
  await page.waitForTimeout(380);

  // Shot 1: Un-doctored initial Title / Entry screen (NO ?scene= query!)
  const entryLayout = await measureLayoutAndCognitiveHud(page);
  const titleUiTasteAudit = await auditUiChromeTaste(page, 'title');
  const s1 = path.join(opts.outDir, 'blackbox_01_title_entry.png');
  await page.screenshot({ path: s1 });
  capturedShots.push(s1);

  // Mobile responsive viewport check on title + gameplay
  await page.setViewportSize(mobileVp);
  await page.waitForTimeout(200);
  const mobileLayout = await measureLayoutAndCognitiveHud(page);
  await page.setViewportSize(desktopVp);
  await page.waitForTimeout(160);

  // Click Start into live Room 0 gameplay!
  await clickStartOrEnterGameplayIfPresent(page);
  await page.waitForTimeout(280);
  await clickStartOrEnterGameplayIfPresent(page);
  await page.waitForTimeout(240);

  // Capture Mobile Gameplay HUD + Touch Controls screenshot & UI Taste Audit WHILE mobileVp is active (P1-06)!
  await page.setViewportSize(mobileVp);
  await page.waitForTimeout(160);
  const mobileUiTasteAudit = await auditUiChromeTaste(page, 'mobile_gameplay');
  const mobShot = path.join(opts.outDir, 'blackbox_mobile_viewport.png');
  await page.screenshot({ path: mobShot });
  await page.setViewportSize(desktopVp);
  await page.waitForTimeout(160);

  const gameplayHudLayout = await measureLayoutAndCognitiveHud(page);
  const gameplayUiTasteAudit = await auditUiChromeTaste(page, 'gameplay');
  const inputLatencyProbe = await probeInputToPixelLatency(page);
  for (let r = 0; r < 6; r++) {
    await page.keyboard.press(['KeyD', 'Space', 'KeyJ', 'KeyK'][r % 4]).catch(() => {});
    await page.waitForTimeout(35);
  }

  // Shot 2: Live Room 0 / Stage Open
  const s2 = path.join(opts.outDir, 'blackbox_02_stage_open.png');
  await page.screenshot({ path: s2 });
  capturedShots.push(s2);

  // Closed-loop continuous progression Phase 1 -> reach mid-game (Room >= 2)
  const midProgress = await advanceClosedLoopGameplayChunk(page, 2, 2400);
  await page.waitForTimeout(120);
  const s3 = path.join(opts.outDir, 'blackbox_03_mid_progression.png');
  await page.screenshot({ path: s3 });
  capturedShots.push(s3);

  // Capture 6-Frame Combat Impact Contact Filmstrip (v4.3 Williams/Gilland impact animation audit)
  const filmstripPath = path.join(opts.outDir, 'blackbox_impact_filmstrip.png');
  const impactFilmstripAudit = await captureImpactContactFilmstrip(page, filmstripPath);

  // Closed-loop continuous progression Phase 2 -> reach Boss / Climax (Room >= totalRooms - 1)
  const targetBossRoom = midProgress.supported ? Math.max(3, (midProgress.totalRooms || 8) - 1) : 7;
  const endProgress = await advanceClosedLoopGameplayChunk(page, targetBossRoom, 4200);
  await page.waitForTimeout(120);
  // P1-06: Also audit DOM UI taste during Shot 4 Boss / Climax phase!
  const climaxUiTasteAudit = await auditUiChromeTaste(page, 'climax_boss');
  const s4 = path.join(opts.outDir, 'blackbox_04_climax_progression.png');
  await page.screenshot({ path: s4 });
  capturedShots.push(s4);

  const audioSpy = await page.evaluate(() => window.__ludusBlackboxAudioSpy || null);
  const gpuInfo = await probeGpuInfo(page).catch(() => ({
    webglRenderer: null,
    webglVendor: null,
    hasWebGPU: false,
  }));
  await deskCtx.close().catch(() => {});

  const validShots = capturedShots.filter((sp) => fs.existsSync(sp) && fs.statSync(sp).size > 8192);
  const uniqueByteLengths = new Set(validShots.map((sp) => fs.statSync(sp).size)).size;
  const uniqueRates = audioSpy
    ? new Set([...(audioSpy.playbackRatesObserved || []), ...(audioSpy.detunesObserved || [])]).size
    : 0;

  const issues = [];
  if (validShots.length < opts.minShots) {
    issues.push(`insufficient_live_screenshots:${validShots.length}<${opts.minShots}`);
  }
  if (validShots.length >= 2 && uniqueByteLengths < 2) {
    issues.push('frozen_identical_screenshots_across_stages');
  }
  if (entryLayout.empty) issues.push('desktop_empty_entry_page');
  if (mobileLayout.empty) issues.push('mobile_empty_entry_page');
  if (entryLayout.overflowPx > 8) issues.push(`desktop_horizontal_overflow_${entryLayout.overflowPx}px`);
  if (mobileLayout.overflowPx > 8) issues.push(`mobile_horizontal_overflow_${mobileLayout.overflowPx}px`);
  if (entryLayout.titleGroundedIssue) issues.push(entryLayout.titleGroundedIssue);
  if (entryLayout.titleTextContrastIssue) issues.push(entryLayout.titleTextContrastIssue);
  if (runtimeErrors.length > 0) issues.push(...runtimeErrors.slice(0, 5));
  if (cspOrNetworkErrors.length > 0) issues.push(...cspOrNetworkErrors.slice(0, 5));
  if (inputLatencyProbe.measured && !inputLatencyProbe.withinSwink100ms6fLimit) {
    issues.push(`input_to_pixel_latency_exceeded_6f:${inputLatencyProbe.firstResponseFrame}`);
  }
  if (audioSpy && audioSpy.maxBufferPeak > 1.005) {
    issues.push(`webaudio_buffer_clipping_peak_${audioSpy.maxBufferPeak}`);
  }
  if (gameplayHudLayout.visibleHudClusterCount > 7) {
    issues.push(`hodent_working_memory_hud_overload_${gameplayHudLayout.visibleHudClusterCount}_clusters`);
  }

  // v4.1 Closed-loop continuous progression, abyss & NaN state gates
  const combinedNan = [...(midProgress.nanPaths || []), ...(endProgress.nanPaths || [])];
  if (combinedNan.length > 0) {
    issues.push(`blackbox_nan_state_corruption:${combinedNan[0]}`);
  }
  const peakPlayerY = Math.max(midProgress.maxPlayerY || 0, endProgress.maxPlayerY || 0);
  if (peakPlayerY > 36.0) {
    issues.push(`blackbox_abyss_infinite_fall_softlock:max_player_y=${peakPlayerY}`);
  }
  if (endProgress.supported && typeof endProgress.totalRooms === 'number' && endProgress.totalRooms >= 3) {
    const overallMaxRoom = Math.max(midProgress.maxRoomReached || 0, endProgress.maxRoomReached || 0);
    const minReqRoom = Math.max(2, endProgress.totalRooms - 2);
    if (overallMaxRoom < minReqRoom) {
      issues.push(
        `blackbox_continuous_progression_stalled_without_scene_cheat:max_room=${overallMaxRoom}_of_${endProgress.totalRooms - 1}`
      );
    }
  }

  const allUiAudits = [titleUiTasteAudit, mobileUiTasteAudit, gameplayUiTasteAudit, climaxUiTasteAudit];
  const combinedUiIssues = allUiAudits.flatMap((a) => (a && a.issues) || []);
  const uiChromeAudit = {
    title: titleUiTasteAudit,
    mobile_gameplay: mobileUiTasteAudit,
    gameplay: gameplayUiTasteAudit,
    climax_boss: climaxUiTasteAudit,
    saas_pill_count: allUiAudits.reduce((acc, a) => acc + ((a && a.saas_pill_count) || 0), 0),
    generic_sans_count: allUiAudits.reduce((acc, a) => acc + ((a && a.generic_sans_count) || 0), 0),
    flat_bar_count: allUiAudits.reduce((acc, a) => acc + ((a && a.flat_bar_count) || 0), 0),
    issues: combinedUiIssues,
    ok: combinedUiIssues.length === 0,
  };

  // P1-06: Propagate severe UI taste issues into standalone report.issues
  for (const uiIss of combinedUiIssues) {
    if (/saas_css_pill_chrome|flat_unornamented_solid_hp_or_boss_bar|plain_dark_saas_hud_cards/i.test(uiIss)) {
      issues.push(`ui_chrome_taste:${uiIss}`);
    }
  }
  if (impactFilmstripAudit && impactFilmstripAudit.captured && impactFilmstripAudit.max_flash_streak_frames > 3) {
    issues.push(`impact_filmstrip_flash_exceeded_3f:${impactFilmstripAudit.max_flash_streak_frames}`);
  }

  const report = {
    harness_probe_version: '4.3',
    probed: true,
    ok: issues.length === 0,
    scene_preset_bypass_blocked: true,
    launch_mode: launchMode,
    executable_path: executablePath,
    gpu_info: gpuInfo,
    discovered_scene_presets_ignored: scenePresets,
    captured_screenshots: validShots,
    mobile_screenshot: fs.existsSync(mobShot) ? mobShot : null,
    impact_contact_filmstrip: impactFilmstripAudit,
    screenshot_count: validShots.length,
    distinct_screenshot_sizes: uniqueByteLengths,
    continuous_progression_audit: {
      mid_phase: midProgress,
      climax_phase: endProgress,
    },
    viewports: {
      desktop: { ...desktopVp, ...entryLayout, gameplayHudClusterCount: gameplayHudLayout.visibleHudClusterCount },
      mobile: { ...mobileVp, ...mobileLayout },
    },
    ui_chrome_audit: uiChromeAudit,
    input_to_pixel_latency_probe: inputLatencyProbe,
    webaudio_blackbox_probe: audioSpy
      ? {
          buffer_triggers: audioSpy.bufferTriggers,
          osc_triggers: audioSpy.oscTriggers,
          max_buffer_peak: audioSpy.maxBufferPeak,
          min_short_sfx_leading_silence_ms: audioSpy.minShortSfxLeadingSilenceMs,
          max_short_sfx_leading_silence_ms: audioSpy.maxShortSfxLeadingSilenceMs,
          unique_pitch_or_detune_variations: uniqueRates,
        }
      : null,
    runtime_errors: runtimeErrors,
    csp_or_network_errors: cspOrNetworkErrors,
    issues,
  };

  const outJson = JSON.stringify(report, null, 2);
  if (opts.jsonOut) {
    fs.mkdirSync(path.dirname(path.resolve(opts.jsonOut)), { recursive: true });
    fs.writeFileSync(opts.jsonOut, outJson, 'utf-8');
  }
  console.log(outJson);

  const exitCode = report.ok ? 0 : 1;
  const timer = setTimeout(() => process.exit(exitCode), 250);
  timer.unref();
  await browser.close().catch(() => {});
  process.exit(exitCode);
}

run().catch((err) => {
  console.error(JSON.stringify({ probed: false, ok: false, error: String(err && err.stack ? err.stack : err) }));
  process.exit(2);
});
