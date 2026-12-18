#!/usr/bin/env python3
"""
LUDUS-HARNESS v4.3 — Genre-Routed Live 3Cs, Combat, Rhythm & Strategy Game Feel Causal Probe
(`verifiers/game_feel_live_probe.py`)

v4.3 Hardening (clears Carbon Audit P0-04, P1-05, P1-08):
- Dynamically loads all thresholds from `genres/<genre>.json` (`v42_live_feel_probe_thresholds`).
- STRICTLY PROHIBITS vacuous pass (`probes_run == 0` -> HARD FAIL `VACUOUS_ZERO_PROBES_EXECUTED`).
- Genre-specific live probe suites:
  * `platformer_action`: Full `F1..F8` with:
    - ZERO external mutation of `getSnapshot()` (compatible with immutable / deep-copied snapshots!).
    - Auto-inferred `unitScale` from `ROOM_CONFIGS[0]` / `player.h` (supports metric & pixel worlds).
    - Adaptive `step(input)` and `step(dt, input)` + ESM dynamic `import()` fallback + full `vm` stub.
    - Double-jump disambiguation on `F5_COYOTE_TIME_LIVE` and `F6_JUMP_BUFFER_LIVE`.
    - True physics/motion freeze verification during `hitStopFrames > 0` on `F8_IMPACT_ENVELOPE_LIVE`.
    - Split `F1`: independent single-axis tap-spam check and continuous sustain check.
  * `shmup_survivors`: Dedicated 2D omni-directional & bullet-hell feel suite (`F1_SHMUP_2D_VECTOR_AND_DIAG_NORM`
    with independent 30f `{moveX:1, moveY:1}` diagonal normalization check, `F2_TURNAROUND_SNAP`,
    `F7_SHMUP_HURTBOX_AND_FIRE_LATENCY`, `F8_SHMUP_IMPACT_FLASH_AND_SHAKE`) — never forces melee halberdier!
  * `rhythm`: Native Rhythm feel probe (`R1_AUDIO_CLOCK_SYNC`, `R2_JUDGMENT_WINDOW_33MS`,
    `R3_ONSET_ALIGNMENT_85PCT`, `R4_DOM_LATENCY_6F`) without false-killing games lacking `LudusSimCore`.
  * `ccg_strategy_avg`: Native Strategy/CCG feel probe (`C1_FINITE_STATE_AND_ECONOMY`,
    `C2_MULTIBOT_NON_DEGENERACY`, `C3_TACTILE_INTERACTION_FEEDBACK`) without requiring `LudusSimCore`.
"""

from __future__ import annotations

import argparse
import bisect
import json
import math
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

VERIFIERS_DIR = Path(__file__).resolve().parent
if str(VERIFIERS_DIR) not in sys.path:
    sys.path.insert(0, str(VERIFIERS_DIR))

from genre_cartridge_verifier import load_genre_cartridge

NODE_LIVE_FEEL_PROBE_SCRIPT = r"""
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');
const { pathToFileURL } = require('node:url');

const simPath = process.env.LUDUS_SIM_JS || '';
const htmlPath = process.env.LUDUS_HTML_PATH || '';
const genre = (process.env.LUDUS_GENRE || 'platformer_action').trim().toLowerCase();
let TH = {};
try { TH = JSON.parse(process.env.LUDUS_THRESHOLDS_JSON || '{}'); } catch (_) { TH = {}; }

function th(key, fallback) {
  return typeof TH[key] === 'number' && Number.isFinite(TH[key]) ? TH[key] : fallback;
}

function makeMinimalDocumentStub() {
  const noop = () => {};
  const makeEl = () => ({
    style: {},
    classList: { add: noop, remove: noop, toggle: noop, contains: () => false },
    setAttribute: noop,
    getAttribute: () => null,
    appendChild: noop,
    addEventListener: noop,
    removeEventListener: noop,
    querySelector: () => null,
    querySelectorAll: () => [],
    getBoundingClientRect: () => ({ left: 0, top: 0, right: 1280, bottom: 720, width: 1280, height: 720 }),
    getContext: () => null,
    width: 1280,
    height: 720,
  });
  return {
    createElement: makeEl,
    getElementById: () => null,
    querySelector: () => null,
    querySelectorAll: () => [],
    addEventListener: noop,
    removeEventListener: noop,
    body: makeEl(),
    documentElement: makeEl(),
  };
}

async function loadSim() {
  let Sim = null;
  if (simPath && fs.existsSync(simPath)) {
    try {
      Sim = require(path.resolve(simPath));
    } catch (_) {
      try {
        const mod = await import(pathToFileURL(path.resolve(simPath)).href);
        Sim = mod.default || mod.LudusSimCore || mod;
      } catch (_) {}
    }
  }
  if (!Sim && htmlPath && fs.existsSync(htmlPath)) {
    const html = fs.readFileSync(htmlPath, 'utf-8');
    const scripts = [...html.matchAll(/<script\b[^>]*>([\s\S]*?)<\/script>/gi)].map(m => m[1]);
    const sandbox = {
      window: {},
      globalThis: {},
      console,
      Math,
      Number,
      Array,
      Object,
      JSON,
      Float32Array,
      Uint8Array,
      Int32Array,
      Map,
      Set,
      Date,
      performance: { now: () => 0 },
      requestAnimationFrame: () => 0,
      cancelAnimationFrame: () => {},
      setTimeout: () => 0,
      clearTimeout: () => {},
      document: makeMinimalDocumentStub(),
      localStorage: { getItem: () => null, setItem: () => {}, removeItem: () => {} },
    };
    sandbox.window = sandbox;
    sandbox.globalThis = sandbox;
    vm.createContext(sandbox);
    for (const code of scripts) {
      if (code.includes('LudusSimCore')) {
        const wrapped = `${code}\n;if (typeof LudusSimCore !== 'undefined') { globalThis.LudusSimCore = LudusSimCore; }`;
        try { vm.runInContext(wrapped, sandbox, { timeout: 2500 }); } catch (_) {}
        if (sandbox.LudusSimCore) { Sim = sandbox.LudusSimCore; break; }
      }
    }
  }
  return Sim;
}

(async () => {
const Sim = await loadSim();
if (!Sim || typeof Sim.createSimulation !== 'function') {
  console.log(JSON.stringify({
    probed: false,
    passed: false,
    genre,
    probes_run: 0,
    probes: {},
    failed_probes: ['LIVE_PROBE_SIM_CORE_UNAVAILABLE'],
    issues: ['LIVE_PROBE_SIM_CORE_UNAVAILABLE: Could not load LudusSimCore.createSimulation from sim_core.js or dist/index.html.']
  }));
  process.exit(0);
}

// Auto-infer world unit scale from ROOM_CONFIGS[0] / initial player height (supports both metric ~1.65 & pixel ~48 worlds)
let unitScale = 1.0;
let basePlayerH = 1.65;
let usesTwoArgStep = false;
try {
  const probeSim = Sim.createSimulation({ startRoom: 0, seed: 42 });
  if (probeSim && typeof probeSim.step === 'function') {
    usesTwoArgStep = probeSim.step.length >= 2;
  }
  const psn = probeSim && typeof probeSim.getSnapshot === 'function' ? probeSim.getSnapshot() : null;
  if (psn && psn.player && typeof psn.player.h === 'number' && psn.player.h > 0.1) {
    basePlayerH = psn.player.h;
    unitScale = Math.max(0.25, basePlayerH / 1.65);
  } else if (Array.isArray(Sim.ROOM_CONFIGS) && Sim.ROOM_CONFIGS[0] && Sim.ROOM_CONFIGS[0].width > 120) {
    unitScale = Sim.ROOM_CONFIGS[0].width / 44.0;
    basePlayerH = 1.65 * unitScale;
  }
} catch (_) {}

function makeRoom(opts = {}) {
  const base = (Array.isArray(Sim.ROOM_CONFIGS) && Sim.ROOM_CONFIGS[0])
    ? JSON.parse(JSON.stringify(Sim.ROOM_CONFIGS[0]))
    : { name: 'FeelProbeArena', width: 44 * unitScale, height: 24 * unitScale, spawn: { x: 4 * unitScale, y: 16 * unitScale }, platforms: [], walls: [], hazards: [], enemies: [], spawns: [] };
  const floorY = opts.floorY != null ? opts.floorY : 18.0 * unitScale;
  const width = opts.width != null ? opts.width : 44.0 * unitScale;
  const height = opts.height != null ? opts.height : 24.0 * unitScale;
  const platforms = opts.platforms || [{ x: 0, y: floorY, w: width, h: 4 * unitScale, kind: 'stone', oneWay: false }];
  return Object.assign({}, base, {
    width,
    height,
    spawn: opts.spawn || { x: 6.0 * unitScale, y: floorY - basePlayerH },
    platforms,
    walls: opts.walls || [],
    hazards: [],
    enemies: opts.enemies || [],
    spawns: opts.spawns || opts.enemies || [],
  });
}

function createSim(roomCfg) {
  // NEVER mutate getSnapshot()! Pass exact roomCfg with desired spawn/enemies cleanly via createSimulation.
  return Sim.createSimulation({ rooms: [roomCfg], startRoom: 0, seed: 42 });
}

function stepSim(s, inp) {
  const normalized = Object.assign({
    moveX: inp.moveX != null ? inp.moveX : (inp.mx || 0),
    mx: inp.moveX != null ? inp.moveX : (inp.mx || 0),
    moveY: inp.moveY != null ? inp.moveY : (inp.my || 0),
    my: inp.moveY != null ? inp.moveY : (inp.my || 0),
    jumpPressed: Boolean(inp.jumpPressed),
    jumpHeld: Boolean(inp.jumpHeld != null ? inp.jumpHeld : inp.jumpPressed),
    jump: Boolean(inp.jumpHeld != null ? inp.jumpHeld : inp.jumpPressed),
    attackPressed: Boolean(inp.attackPressed),
    attack: Boolean(inp.attackPressed),
    fire: Boolean(inp.attackPressed || inp.fire),
    firePressed: Boolean(inp.attackPressed || inp.firePressed),
    dashPressed: Boolean(inp.dashPressed),
    dash: Boolean(inp.dashPressed),
    parryPressed: Boolean(inp.parryPressed),
    parry: Boolean(inp.parryPressed),
  }, inp);
  if (usesTwoArgStep) {
    return s.step(1 / 60, normalized);
  }
  return s.step(normalized);
}

function readHitStop(sn) {
  if (!sn) return 0;
  const v = sn.hitStopFrames != null ? sn.hitStopFrames
    : (sn.hitStop != null ? sn.hitStop
      : (sn.freezeFrames != null ? sn.freezeFrames : 0));
  return Number.isFinite(v) ? v : NaN;
}

function readShakeRollDeg(sn) {
  if (!sn) return 0;
  const cands = [
    sn.cameraShakeRollDeg,
    sn.cameraShakeRoll,
    sn.shakeRollDeg,
    sn.shakeRoll,
    sn.camera && sn.camera.shakeRollDeg,
    sn.camera && sn.camera.rollDeg,
    sn.camera && sn.camera.shakeRoll,
    sn.telemetry && sn.telemetry.cameraShakeRollDeg,
    sn.telemetry && sn.telemetry.maxShakeRollDeg,
  ];
  for (const v of cands) {
    if (typeof v === 'number' && Number.isFinite(v) && Math.abs(v) > 0) return Math.abs(v);
  }
  return 0;
}

function readReticleDeltaDeg(sn) {
  if (!sn) return 0;
  const cands = [
    sn.reticleWorldRayDeltaDeg,
    sn.camera && sn.camera.reticleWorldRayDeltaDeg,
    sn.telemetry && sn.telemetry.reticleWorldRayDeltaDeg,
  ];
  for (const v of cands) {
    if (typeof v === 'number' && Number.isFinite(v)) return Math.abs(v);
  }
  return 0;
}

function readAirJumps(player) {
  if (!player) return null;
  for (const k of ['airJumpsLeft', 'airJumps', 'extraJumpsLeft', 'doubleJumpsLeft', 'jumpsLeft']) {
    if (typeof player[k] === 'number' && Number.isFinite(player[k])) return player[k];
  }
  return null;
}

function settle(s, frames = 10) {
  let sn = s.getSnapshot();
  for (let i = 0; i < frames; i++) sn = stepSim(s, {});
  return sn;
}

const probes = {};
const failedProbes = [];
const issues = [];

function recordProbe(id, passed, metrics, failReason) {
  probes[id] = { passed: Boolean(passed), metrics, reason: passed ? 'ok' : failReason };
  if (!passed) {
    failedProbes.push(id);
    issues.push(`${id}: ${failReason}`);
  }
}

const isPlatformer = genre === 'platformer_action';
const isShmup = genre === 'shmup_survivors';

// Detect velocity scale (units/sec vs units/frame) using a clean 15-frame right-move sample
let velMoveThreshold = 0.005 * unitScale;
let vyJumpThreshold = 0.5 * unitScale;
if (isPlatformer || isShmup) {
  try {
    const sv = createSim(makeRoom({ spawn: { x: 4.0 * unitScale, y: 18.0 * unitScale - basePlayerH } }));
    const s0 = settle(sv, 6);
    const x0 = s0.player.x;
    let peakVx = 0;
    for (let i = 0; i < 15; i++) {
      const sn = stepSim(sv, { moveX: 1 });
      peakVx = Math.max(peakVx, Math.abs(sn.player.vx || 0));
    }
    const x1 = sv.getSnapshot().player.x;
    const avgDispPerFrame = Math.abs(x1 - x0) / 15.0;
    // If vx is stored as per-frame displacement (~avgDispPerFrame), scale jump threshold down proportionally
    if (peakVx > 1e-5 && avgDispPerFrame > 1e-5 && peakVx < avgDispPerFrame * 4.0) {
      vyJumpThreshold = Math.max(0.02 * unitScale, peakVx * 0.45);
      velMoveThreshold = Math.max(1e-4, peakVx * 0.02);
    } else {
      vyJumpThreshold = 0.8 * unitScale;
      velMoveThreshold = 0.01 * unitScale;
    }
  } catch (_) {}
}

// =========================================================================
// PLATFORMER_ACTION PROBE SUITE (F1 .. F8)
// =========================================================================
if (isPlatformer) {
  // ---------------- F1: ADSR & Frame-1 Impulse (Split Tap-Spam vs Sustain) ----------------
  try {
    const s = createSim(makeRoom({ spawn: { x: 4.0 * unitScale, y: 18.0 * unitScale - basePlayerH } }));
    const before = settle(s, 10);
    const xBefore = before.player.x;
    const sn1 = stepSim(s, { moveX: 1 });
    const frame1Vx = Math.abs(sn1.player.vx || 0);
    const frame1Dx = Math.abs((sn1.player.x || 0) - xBefore);
    let sustainMax = frame1Vx;
    for (let f = 0; f < 45; f++) {
      const sn = stepSim(s, { moveX: 1 });
      const avx = Math.abs(sn.player.vx || 0);
      if (avx > sustainMax) sustainMax = avx;
    }

    // Independent single-axis tap-spam check
    const sTap = createSim(makeRoom({ spawn: { x: 4.0 * unitScale, y: 18.0 * unitScale - basePlayerH } }));
    settle(sTap, 10);
    let tapMax = 0;
    for (let f = 0; f < 40; f++) {
      const sn = stepSim(sTap, { moveX: f % 2 === 0 ? 1 : 0 });
      const spd = Math.abs(sn.player.vx || 0);
      if (spd > tapMax) tapMax = spd;
    }

    const okF1 = (frame1Vx > velMoveThreshold || frame1Dx > velMoveThreshold * 0.01) && sustainMax > velMoveThreshold * 2.0 && tapMax <= sustainMax * 1.015;
    recordProbe(
      'F1_ADSR_AND_IMPULSE',
      okF1,
      {
        unit_scale: Number(unitScale.toFixed(3)),
        frame1_vx: Number(frame1Vx.toFixed(4)),
        sustain_max_vx: Number(sustainMax.toFixed(4)),
        tap_peak_vx: Number(tapMax.toFixed(4)),
        ratio_to_sustain: Number((tapMax / Math.max(1e-6, sustainMax)).toFixed(4)),
      },
      `frame1_vx=${frame1Vx.toFixed(4)} (require > ${velMoveThreshold.toFixed(4)}), tap_peak=${tapMax.toFixed(3)} vs sustain=${sustainMax.toFixed(3)} (limit <= 1.015x)`
    );
  } catch (err) {
    recordProbe('F1_ADSR_AND_IMPULSE', false, {}, `exception:${err.message}`);
  }

  // ---------------- F2: Turnaround Snap ----------------
  try {
    const maxTurnF = th('max_turnaround_frames', 6);
    const maxTurnRatio = th('max_turnaround_to_coast_ratio', 0.70);

    const sCoast = createSim(makeRoom({ spawn: { x: 4.0 * unitScale, y: 18.0 * unitScale - basePlayerH } }));
    settle(sCoast, 10);
    let peakVx = 0;
    for (let f = 0; f < 30; f++) {
      const sn = stepSim(sCoast, { moveX: 1 });
      peakVx = Math.max(peakVx, Math.abs(sn.player.vx || 0));
    }
    const stopEps = Math.max(0.02, peakVx * 0.02);
    let coastFrames = 30;
    for (let f = 1; f <= 30; f++) {
      const sn = stepSim(sCoast, { moveX: 0 });
      if (Math.abs(sn.player.vx || 0) <= stopEps) { coastFrames = f; break; }
    }

    const sRev = createSim(makeRoom({ spawn: { x: 4.0 * unitScale, y: 18.0 * unitScale - basePlayerH } }));
    settle(sRev, 10);
    for (let f = 0; f < 30; f++) stepSim(sRev, { moveX: 1 });
    let revFrames = 30;
    for (let f = 1; f <= 30; f++) {
      const sn = stepSim(sRev, { moveX: -1 });
      if ((sn.player.vx || 0) <= 0.0) { revFrames = f; break; }
    }

    const okF2 = revFrames <= 12 && (revFrames <= maxTurnF || revFrames <= coastFrames * maxTurnRatio);
    recordProbe(
      'F2_TURNAROUND_SNAP',
      okF2,
      {
        coast_stop_frames: coastFrames,
        turnaround_zero_frames: revFrames,
        ratio: Number((revFrames / Math.max(1, coastFrames)).toFixed(3)),
      },
      `turnaround_zero_frames=${revFrames} vs coast_stop_frames=${coastFrames} (require <= ${maxTurnF}f or <= ${maxTurnRatio}x coast)`
    );
  } catch (err) {
    recordProbe('F2_TURNAROUND_SNAP', false, {}, `exception:${err.message}`);
  }

  // ---------------- F3 & F4: Variable Jump Cut & Non-Newtonian Fall ----------------
  try {
    const shortMin = th('short_hop_min_ratio', 0.25);
    const shortMax = th('short_hop_max_ratio', 0.75);
    const fallMaxRatio = th('fall_to_rise_max_ratio', 0.80);

    function runJump(holdFrames) {
      const s = createSim(makeRoom({ spawn: { x: 6.0 * unitScale, y: 18.0 * unitScale - basePlayerH } }));
      const baseSnap = settle(s, 10);
      const baseFeetY = baseSnap.player.y + (baseSnap.player.h || basePlayerH);
      let minFeetY = baseFeetY;
      let apexFrame = 0;
      let landFrame = 0;
      let leftGround = false;
      for (let f = 1; f <= 140; f++) {
        const sn = stepSim(s, {
          jumpPressed: f === 1,
          jumpHeld: f <= holdFrames,
        });
        const fy = sn.player.y + (sn.player.h || basePlayerH);
        if (!sn.player.grounded) leftGround = true;
        if (fy < minFeetY - 1e-5) {
          minFeetY = fy;
          apexFrame = f;
        }
        if (leftGround && f > 3 && sn.player.grounded) {
          landFrame = f;
          break;
        }
      }
      const height = Math.max(0, baseFeetY - minFeetY);
      const fallFrames = Math.max(0, landFrame - apexFrame);
      return { height, riseFrames: apexFrame, fallFrames, landFrame };
    }

    const shortJ = runJump(3);
    const fullJ = runJump(22);
    const hopRatio = fullJ.height > 1e-4 ? shortJ.height / fullJ.height : 1.0;
    const okF3 = fullJ.height >= 1.1 * unitScale && hopRatio >= shortMin && hopRatio <= shortMax;
    recordProbe(
      'F3_VARIABLE_JUMP_CUT',
      okF3,
      {
        short_hop_height: Number(shortJ.height.toFixed(3)),
        full_jump_height: Number(fullJ.height.toFixed(3)),
        short_to_full_ratio: Number(hopRatio.toFixed(3)),
      },
      `short_to_full_ratio=${hopRatio.toFixed(3)} (short=${shortJ.height.toFixed(2)}, full=${fullJ.height.toFixed(2)}; require ${shortMin}..${shortMax})`
    );

    const fallToRise = fullJ.riseFrames > 0 ? fullJ.fallFrames / fullJ.riseFrames : 9.99;
    const okF4 = fullJ.riseFrames > 0 && fullJ.fallFrames > 0 && fallToRise <= fallMaxRatio;
    recordProbe(
      'F4_NON_NEWTONIAN_FALL',
      okF4,
      {
        rise_frames: fullJ.riseFrames,
        fall_frames: fullJ.fallFrames,
        fall_to_rise_ratio: Number(fallToRise.toFixed(3)),
      },
      `fall_to_rise_ratio=${fallToRise.toFixed(3)} (rise=${fullJ.riseFrames}f, fall=${fullJ.fallFrames}f; require <= ${fallMaxRatio})`
    );
  } catch (err) {
    recordProbe('F3_VARIABLE_JUMP_CUT', false, {}, `exception:${err.message}`);
    recordProbe('F4_NON_NEWTONIAN_FALL', false, {}, `exception:${err.message}`);
  }

  // ---------------- F5: Coyote Time Live (with Double-Jump Disambiguation!) ----------------
  try {
    const coyAccept = th('coyote_accept_frame', 3);
    const coyReject = th('coyote_reject_frame', 10);

    function probeCoyoteAtAirFrame(targetAirFrame, testSecondAirJump = false) {
      const ledgeY = 12.0 * unitScale;
      const ledgeCfg = makeRoom({
        floorY: ledgeY,
        height: 40.0 * unitScale,
        spawn: { x: 4.5 * unitScale, y: ledgeY - basePlayerH },
        platforms: [{ x: 0, y: ledgeY, w: 8.0 * unitScale, h: 2.0 * unitScale, kind: 'stone', oneWay: false }],
      });
      const s = createSim(ledgeCfg);
      settle(s, 8);
      let airFrames = 0;
      let jumpedUp = false;
      let vyAtPress = 0;
      let airJumpsBefore = null;
      let airJumpsAfter = null;
      let canStillAirJumpAfter = false;

      for (let f = 0; f < 140; f++) {
        const cur = s.getSnapshot();
        let doJump = false;
        if (!cur.player.grounded) {
          airFrames += 1;
          if (airFrames === targetAirFrame) {
            doJump = true;
            airJumpsBefore = readAirJumps(cur.player);
          }
        }
        const sn = stepSim(s, { moveX: airFrames === 0 ? 1 : 0, jumpPressed: doJump, jumpHeld: doJump });
        if (doJump) {
          vyAtPress = sn.player.vy || 0;
          airJumpsAfter = readAirJumps(sn.player);
          if (vyAtPress < -vyJumpThreshold) jumpedUp = true;
          const snNext = stepSim(s, { moveX: 0, jumpHeld: false });
          if ((snNext.player.vy || 0) < -vyJumpThreshold) jumpedUp = true;
          if (airJumpsAfter === null) airJumpsAfter = readAirJumps(snNext.player);

          if (testSecondAirJump && jumpedUp) {
            // Advance 4 frames to let vy increase, then try a second mid-air jump to distinguish coyote jump (doesn't burn airJump) vs double jump (burns airJump)
            let prevVy = snNext.player.vy || 0;
            for (let k = 0; k < 5; k++) {
              const sk = stepSim(s, { moveX: 0, jumpHeld: false });
              prevVy = sk.player.vy || 0;
            }
            const sn2 = stepSim(s, { moveX: 0, jumpPressed: true, jumpHeld: true });
            if ((sn2.player.vy || 0) < prevVy - vyJumpThreshold) {
              canStillAirJumpAfter = true;
            }
          }
          break;
        }
      }
      return {
        airFramesReached: airFrames,
        jumpedUp,
        vyAtPress: Number(vyAtPress.toFixed(3)),
        airJumpsBefore,
        airJumpsAfter,
        canStillAirJumpAfter,
      };
    }

    // Detect if protagonist has innate air-jump / double-jump capability (e.g. Metroidvania)
    const farAir = probeCoyoteAtAirFrame(22, false);
    const hasDoubleJump = Boolean(
      (farAir.airJumpsBefore !== null && farAir.airJumpsBefore > 0) ||
      (farAir.airFramesReached === 22 && farAir.jumpedUp === true)
    );

    const cAccept = probeCoyoteAtAirFrame(coyAccept, hasDoubleJump);
    const cReject = probeCoyoteAtAirFrame(coyReject, hasDoubleJump);

    let okF5 = false;
    if (!hasDoubleJump) {
      okF5 = (
        cAccept.airFramesReached === coyAccept &&
        cAccept.jumpedUp === true &&
        cReject.airFramesReached === coyReject &&
        cReject.jumpedUp === false
      );
    } else {
      // Double-jump disambiguation:
      // At coyote frame (3f): coyote jump MUST NOT consume the air-jump slot (so a follow-up air jump is still available, OR airJumpsAfter === airJumpsBefore).
      // At expired frame (10f): jump either fails OR consumes the air-jump slot (so airJumpsAfter < airJumpsBefore OR follow-up air jump is unavailable).
      const acceptPreservedAirJump = (
        (cAccept.airJumpsBefore !== null && cAccept.airJumpsAfter !== null && cAccept.airJumpsAfter >= cAccept.airJumpsBefore) ||
        cAccept.canStillAirJumpAfter === true
      );
      const rejectUsedAirJumpOrFailed = (
        cReject.jumpedUp === false ||
        (cReject.airJumpsBefore !== null && cReject.airJumpsAfter !== null && cReject.airJumpsAfter < cReject.airJumpsBefore) ||
        cReject.canStillAirJumpAfter === false
      );
      okF5 = (
        cAccept.airFramesReached === coyAccept &&
        cAccept.jumpedUp === true &&
        acceptPreservedAirJump &&
        cReject.airFramesReached === coyReject &&
        rejectUsedAirJumpOrFailed
      );
    }

    recordProbe(
      'F5_COYOTE_TIME_LIVE',
      okF5,
      {
        double_jump_detected: hasDoubleJump,
        airborne_accept_f: coyAccept,
        airborne_accept_jumped: cAccept.jumpedUp,
        airborne_accept_preserved_air_jump: hasDoubleJump ? (cAccept.canStillAirJumpAfter || (cAccept.airJumpsBefore !== null && cAccept.airJumpsAfter >= cAccept.airJumpsBefore)) : null,
        airborne_reject_f: coyReject,
        airborne_reject_jumped: cReject.jumpedUp,
        airborne_reject_can_still_air_jump: hasDoubleJump ? cReject.canStillAirJumpAfter : null,
      },
      `double_jump=${hasDoubleJump}, coyote@${coyAccept}f_jumped=${cAccept.jumpedUp}, coyote@${coyReject}f_jumped=${cReject.jumpedUp}, canStillAirJump@accept=${cAccept.canStillAirJumpAfter}, canStillAirJump@reject=${cReject.canStillAirJumpAfter}`
    );
  } catch (err) {
    recordProbe('F5_COYOTE_TIME_LIVE', false, {}, `exception:${err.message}`);
  }

  // ---------------- F6: Jump Buffer Live (ZERO snapshot mutation + Double-Jump Disambiguation!) ----------------
  try {
    const preFrames = th('jump_buffer_pre_frames', 3);
    const floorY = 18.0 * unitScale;
    const highLedgeY = 11.0 * unitScale;

    function makeDropSim() {
      // Spawn player on an elevated short ledge at x=4..7 so walking right drops naturally onto floorY=18 WITHOUT mutating getSnapshot()!
      const cfg = makeRoom({
        floorY,
        height: 24.0 * unitScale,
        spawn: { x: 4.5 * unitScale, y: highLedgeY - basePlayerH },
        platforms: [
          { x: 0, y: floorY, w: 44.0 * unitScale, h: 4.0 * unitScale, kind: 'stone', oneWay: false },
          { x: 2.0 * unitScale, y: highLedgeY, w: 4.2 * unitScale, h: 1.0 * unitScale, kind: 'stone', oneWay: false },
        ],
      });
      return createSim(cfg);
    }

    // Dry run: walk off high ledge (and if double-jumper, burn any air-jump mid-fall) to find exact landing frame on main floorY!
    const dry = makeDropSim();
    settle(dry, 6);
    let leftLedge = false;
    let airFramesSinceLedge = 0;
    let airBurnFrames = [];
    let landFrame = -1;
    for (let f = 1; f <= 160; f++) {
      const cur = dry.getSnapshot();
      const onHighLedge = cur.player.grounded && (cur.player.y + (cur.player.h || basePlayerH)) < floorY - 1.5 * unitScale;
      if (!cur.player.grounded) {
        leftLedge = true;
        airFramesSinceLedge += 1;
      }
      // If player still has air jumps at airFrames 12, burn them early so landing pre-press tests TRUE jump buffer rather than mid-air double jump!
      const aj = readAirJumps(cur.player);
      const shouldBurnAirJump = leftLedge && airFramesSinceLedge === 12 && aj !== null && aj > 0;
      if (shouldBurnAirJump) airBurnFrames.push(f);
      const sn = stepSim(dry, { moveX: onHighLedge ? 1 : 0, jumpPressed: shouldBurnAirJump, jumpHeld: false });
      const fy = sn.player.y + (sn.player.h || basePlayerH);
      if (leftLedge && sn.player.grounded && Math.abs(fy - floorY) <= 0.45 * unitScale) {
        landFrame = f;
        break;
      }
    }

    // If the game didn't expose `airJumpsLeft` explicitly, still detect mid-air jump at prePressFrame by requiring grounded/floor contact near landFrame!
    let bufferedAutoJumped = false;
    let sawFloorContactBeforeAutoJump = false;
    let triggerDelay = null;
    const prePressFrame = Math.max(2, landFrame - preFrames);

    if (landFrame >= 8) {
      const live = makeDropSim();
      settle(live, 6);
      let leftLedgeL = false;
      let prematureAirJump = false;
      for (let f = 1; f <= landFrame + 5; f++) {
        const cur = live.getSnapshot();
        const onHighLedge = cur.player.grounded && (cur.player.y + (cur.player.h || basePlayerH)) < floorY - 1.5 * unitScale;
        if (!cur.player.grounded) leftLedgeL = true;
        const isBurn = airBurnFrames.includes(f);
        const isPrePress = f === prePressFrame;
        const prevVy = cur.player.vy || 0;
        const sn = stepSim(live, {
          moveX: onHighLedge ? 1 : 0,
          jumpPressed: isBurn || isPrePress,
          jumpHeld: isPrePress,
        });
        const fy = sn.player.y + (sn.player.h || basePlayerH);
        const vyNow = sn.player.vy || 0;

        // If pressing jump at prePressFrame caused an IMMEDIATE mid-air upward jump well above the floor (double-jump, NOT landing buffer!), reject!
        if (f === prePressFrame && vyNow < -vyJumpThreshold && Math.abs(fy - floorY) > 0.35 * unitScale && !sn.player.grounded) {
          prematureAirJump = true;
        }
        if (f >= landFrame - 1 && f <= landFrame + 1) {
          if (sn.player.grounded || Math.abs(fy - floorY) <= 0.25 * unitScale) {
            sawFloorContactBeforeAutoJump = true;
          }
        }
        if (!prematureAirJump && f >= landFrame && f <= landFrame + 2) {
          if ((vyNow < -vyJumpThreshold && sawFloorContactBeforeAutoJump) || (sawFloorContactBeforeAutoJump && !sn.player.grounded && f > landFrame)) {
            bufferedAutoJumped = true;
            triggerDelay = f - landFrame;
            break;
          }
        }
      }
    }

    const okF6 = landFrame >= 8 && sawFloorContactBeforeAutoJump && bufferedAutoJumped === true && triggerDelay !== null && triggerDelay <= 2;
    recordProbe(
      'F6_JUMP_BUFFER_LIVE',
      okF6,
      {
        dry_run_landing_frame: landFrame,
        pre_input_frame: prePressFrame,
        saw_floor_contact: sawFloorContactBeforeAutoJump,
        buffered_auto_jumped: bufferedAutoJumped,
        post_landing_delay_frames: triggerDelay,
      },
      `landFrame=${landFrame}, prePress=${prePressFrame}, sawFloorContact=${sawFloorContactBeforeAutoJump}, bufferedAutoJumped=${bufferedAutoJumped}, delay=${String(triggerDelay)}`
    );
  } catch (err) {
    recordProbe('F6_JUMP_BUFFER_LIVE', false, {}, `exception:${err.message}`);
  }

  // ---------------- F7: Combat Asymmetry & Early Cancel (ZERO snapshot mutation!) ----------------
  try {
    const maxStartup = th('max_player_light_startup_frames', 4);
    const minTelegraph = th('min_enemy_telegraph_frames', 20);
    const floorY = 18.0 * unitScale;

    const cfg = makeRoom({
      floorY,
      spawn: { x: 8.0 * unitScale, y: floorY - basePlayerH },
      enemies: [{ archetype: 'halberdier', type: 'halberdier', x: 9.15 * unitScale, y: floorY - basePlayerH, hp: 120 }],
    });
    const s = createSim(cfg);
    settle(s, 6);
    // Walk into melee range if spawn placed enemy further away (no getSnapshot mutation!)
    for (let w = 0; w < 40; w++) {
      const snW = s.getSnapshot();
      const eW = (snW.enemies || []).find(e => e.alive && !e.isDummy);
      if (!eW) break;
      const dx = (eW.x - snW.player.x);
      if (Math.abs(dx) <= 1.45 * unitScale) break;
      stepSim(s, { moveX: Math.sign(dx) });
    }
    const snInit = s.getSnapshot();
    const targetE = (snInit.enemies || []).find(e => e.alive && !e.isDummy);
    const initHp = targetE ? targetE.hp : 100;
    let startupFrames = null;
    let hitFrame = null;
    for (let f = 1; f <= 16; f++) {
      const sn = stepSim(s, { moveX: 0, attackPressed: f === 1 });
      const atk = sn.player.attack || {};
      const enNow = (sn.enemies || []).find(e => !e.isDummy);
      const dealtHit = enNow && enNow.hp < initHp;
      if (startupFrames === null && (atk.phase === 'active' || dealtHit)) {
        startupFrames = f;
      }
      if (hitFrame === null && dealtHit) hitFrame = f;
      if (startupFrames !== null && f >= maxStartup) break;
    }
    if (startupFrames === null && Sim.FRAME_DATA) {
      const light = Sim.FRAME_DATA.combo1 || Sim.FRAME_DATA.light || Sim.FRAME_DATA.slash;
      if (light && typeof light.startupFrames === 'number') startupFrames = light.startupFrames;
    }

    // 7b. Early cancel test
    const sCancel = createSim(makeRoom({ floorY, spawn: { x: 8.0 * unitScale, y: floorY - basePlayerH } }));
    settle(sCancel, 8);
    let cancelSucceeded = false;
    let cancelMode = 'none';
    const baseSn = stepSim(sCancel, { moveX: 0, attackPressed: true });
    const startKind = (baseSn.player.attack && baseSn.player.attack.kind) || 'combo1';
    for (let f = 2; f <= 12; f++) {
      const tryCancel = f >= 4 && f <= 9;
      const sn = stepSim(sCancel, {
        moveX: 1,
        dashPressed: tryCancel,
        attackPressed: f === 6,
      });
      const p = sn.player;
      const dashActive = Boolean(
        p.dashing ||
        (p.dashFramesLeft && p.dashFramesLeft > 0) ||
        (p.dashTimer && p.dashTimer > 0) ||
        p.state === 'dash' ||
        (p.attack && p.attack.active === false && Math.abs(p.vx || 0) > 10.5 * unitScale)
      );
      const comboChanged = Boolean(p.attack && p.attack.active && p.attack.kind && p.attack.kind !== startKind);
      if (dashActive) {
        cancelSucceeded = true;
        cancelMode = 'dash_cancel';
        break;
      }
      if (comboChanged) {
        cancelSucceeded = true;
        cancelMode = `combo_cancel:${p.attack.kind}`;
        break;
      }
    }

    // 7c. Enemy telegraph >= minTelegraph frames before active hit
    let enemyTelegraphFrames = null;
    const enemyRoom = (Array.isArray(Sim.ROOM_CONFIGS) && Sim.ROOM_CONFIGS.length > 1)
      ? JSON.parse(JSON.stringify(Sim.ROOM_CONFIGS[1]))
      : makeRoom({
          floorY,
          spawn: { x: 8.0 * unitScale, y: floorY - basePlayerH },
          enemies: [{ archetype: 'halberdier', type: 'halberdier', x: 10.5 * unitScale, y: floorY - basePlayerH }],
        });
    const sTel = Sim.createSimulation({ rooms: [enemyRoom], startRoom: 0, seed: 42 });
    let inTelegraph = false;
    let telCount = 0;
    for (let f = 0; f < 220; f++) {
      const cur = sTel.getSnapshot();
      const en = (cur.enemies || []).find(e => e.alive && !e.isDummy);
      if (!en) break;
      const dx = (en.x + (en.w || unitScale) * 0.5) - (cur.player.x + (cur.player.w || 0.85 * unitScale) * 0.5);
      const sn = stepSim(sTel, { moveX: Math.abs(dx) > 1.5 * unitScale ? Math.sign(dx) : 0 });
      const en2 = (sn.enemies || []).find(e => e.alive && !e.isDummy);
      if (!en2) break;
      const st = en2.state || en2.aiState || '';
      if (st === 'telegraph' || st === 'windup') {
        inTelegraph = true;
        telCount += 1;
      } else if (inTelegraph) {
        enemyTelegraphFrames = telCount;
        break;
      }
    }
    if (enemyTelegraphFrames === null) {
      const cur = sTel.getSnapshot();
      const en = (cur.enemies || []).find(e => !e.isDummy);
      if (en && typeof en.telegraphFrames === 'number') {
        enemyTelegraphFrames = en.telegraphFrames;
      }
    }

    const okStartup = startupFrames !== null && startupFrames <= maxStartup;
    const okCancel = cancelSucceeded;
    const okTelegraph = enemyTelegraphFrames !== null && enemyTelegraphFrames >= minTelegraph;
    recordProbe(
      'F7_COMBAT_ASYMMETRY_AND_CANCEL',
      okStartup && okCancel && okTelegraph,
      {
        player_light_startup_frames: startupFrames,
        early_cancel_succeeded: cancelSucceeded,
        early_cancel_mode: cancelMode,
        enemy_telegraph_frames: enemyTelegraphFrames,
      },
      `startup=${String(startupFrames)}f (require <=${maxStartup}f), early_cancel=${cancelSucceeded}, enemy_telegraph=${String(enemyTelegraphFrames)}f (require >=${minTelegraph}f)`
    );
  } catch (err) {
    recordProbe('F7_COMBAT_ASYMMETRY_AND_CANCEL', false, {}, `exception:${err.message}`);
  }

  // ---------------- F8: Impact Envelope Live + TRUE Hit-Stop Physics Freeze Check ----------------
  try {
    const whiffMax = th('whiff_hitstop_frames', 0);
    const hsMin = th('hit_hitstop_min_frames', 2);
    const hsMax = th('hit_hitstop_max_frames', 10);
    const minRoll = th('min_camera_roll_shake_deg', 0.15);
    const maxRet = th('max_reticle_ray_delta_deg', 0.05);
    const floorY = 18.0 * unitScale;

    // 8a. 3x Whiff swings -> hitStop strictly 0
    const sWhiff = createSim(makeRoom({ floorY, spawn: { x: 8.0 * unitScale, y: floorY - basePlayerH } }));
    settle(sWhiff, 8);
    let maxWhiffHitStop = 0;
    for (let swing = 0; swing < 3; swing++) {
      for (let f = 0; f < 22; f++) {
        const sn = stepSim(sWhiff, { attackPressed: f === 0 });
        const hs = readHitStop(sn);
        if (!Number.isFinite(hs) || hs > maxWhiffHitStop) maxWhiffHitStop = hs;
      }
    }

    // 8b. Confirmed hit -> hitStop in [hsMin..hsMax], TRUE physics freeze during hitStop, Roll shake >= minRoll, enemy reaction
    const hitCfg = makeRoom({
      floorY,
      spawn: { x: 8.0 * unitScale, y: floorY - basePlayerH },
      enemies: [{ archetype: 'halberdier', type: 'halberdier', x: 9.1 * unitScale, y: floorY - basePlayerH, hp: 120 }],
    });
    const sHit = createSim(hitCfg);
    settle(sHit, 6);
    for (let w = 0; w < 40; w++) {
      const snW = sHit.getSnapshot();
      const eW = (snW.enemies || []).find(e => e.alive && !e.isDummy);
      if (!eW) break;
      const dx = eW.x - snW.player.x;
      if (Math.abs(dx) <= 1.35 * unitScale) break;
      stepSim(sHit, { moveX: Math.sign(dx) });
    }
    const before = sHit.getSnapshot();
    const e0 = (before.enemies || []).find(e => e.alive && !e.isDummy);
    const hpBefore = e0 ? e0.hp : 100;
    const exBefore = e0 ? e0.x : 0;
    const hitsBefore = before.player.hitsLanded || 0;

    let hitConfirmed = false;
    let peakHitStop = 0;
    let peakRollShake = 0;
    let maxReticleDelta = 0;
    let enemyReaction = false;
    let hitObservedAt = -1;
    let freezeSamples = 0;
    let maxDriftDuringHitStop = 0;

    for (let f = 1; f <= 34; f++) {
      const curBefore = sHit.getSnapshot();
      const hsBefore = readHitStop(curBefore);
      const pxBefore = curBefore.player.x;
      // During active hitStopFrames > 0, feed `{ moveX: 1 }` to PROVE physics/position is truly frozen (catches fake hitStop counters!)
      const feedMove = hsBefore > 0 ? 1 : 0;
      const sn = stepSim(sHit, { moveX: feedMove, attackPressed: f === 1 });

      if (hsBefore > 0) {
        freezeSamples += 1;
        const drift = Math.abs((sn.player.x || 0) - pxBefore);
        if (drift > maxDriftDuringHitStop) maxDriftDuringHitStop = drift;
      }

      const en = (sn.enemies || []).find(e => !e.isDummy);
      const landed = ((sn.player.hitsLanded || 0) > hitsBefore) || (en && en.hp < hpBefore);
      if (landed && !hitConfirmed) {
        hitConfirmed = true;
        hitObservedAt = f;
      }
      if (hitConfirmed && f <= hitObservedAt + 14) {
        const hs = readHitStop(sn);
        if (Number.isFinite(hs) && hs > peakHitStop) peakHitStop = hs;
        const roll = readShakeRollDeg(sn);
        if (roll > peakRollShake) peakRollShake = roll;
        const ret = readReticleDeltaDeg(sn);
        if (ret > maxReticleDelta) maxReticleDelta = ret;
        if (en) {
          const moved = Math.abs((en.x || 0) - exBefore) > 0.02 * unitScale || Math.abs(en.vx || 0) > 0.25 * unitScale;
          const stunned = Boolean(
            (en.staggerFrames && en.staggerFrames > 0) ||
            (en.hitstunFrames && en.hitstunFrames > 0) ||
            (en.hitFlashFrames && en.hitFlashFrames > 0) ||
            (en.flashFrames && en.flashFrames > 0) ||
            en.state === 'stagger' ||
            en.state === 'hurt' ||
            en.state === 'hitstun'
          );
          if (moved || stunned) enemyReaction = true;
        }
      }
    }

    const trueFreezeOk = freezeSamples > 0 && maxDriftDuringHitStop < 1e-4 * unitScale;
    const okWhiff = Number.isFinite(maxWhiffHitStop) && maxWhiffHitStop <= whiffMax;
    const okHitStop = hitConfirmed && peakHitStop >= hsMin && peakHitStop <= hsMax && trueFreezeOk;
    const okShake = hitConfirmed && peakRollShake >= minRoll;
    const okReticle = maxReticleDelta <= maxRet;
    const okF8 = okWhiff && okHitStop && okShake && okReticle && enemyReaction;

    recordProbe(
      'F8_IMPACT_ENVELOPE_LIVE',
      okF8,
      {
        max_whiff_hitstop: maxWhiffHitStop,
        hit_confirmed: hitConfirmed,
        peak_hitstop_frames: peakHitStop,
        hitstop_freeze_samples: freezeSamples,
        max_player_x_drift_during_hitstop: Number(maxDriftDuringHitStop.toFixed(6)),
        hitstop_true_freeze_confirmed: trueFreezeOk,
        peak_camera_shake_roll_deg: Number(peakRollShake.toFixed(4)),
        max_reticle_delta_deg: Number(maxReticleDelta.toFixed(4)),
        enemy_reaction_confirmed: enemyReaction,
      },
      `whiff_hitstop=${maxWhiffHitStop} (<= ${whiffMax}), hit_confirmed=${hitConfirmed}, hitstop=${peakHitStop} (${hsMin}..${hsMax}), true_freeze=${trueFreezeOk} (drift=${maxDriftDuringHitStop.toFixed(5)}), roll_shake_deg=${peakRollShake.toFixed(3)} (>=${minRoll}), enemy_reaction=${enemyReaction}`
    );
  } catch (err) {
    recordProbe('F8_IMPACT_ENVELOPE_LIVE', false, {}, `exception:${err.message}`);
  }
}

// =========================================================================
// SHMUP_SURVIVORS DEDICATED 2D OMNI-DIRECTIONAL PROBE SUITE (NO MELEE HALBERDIER!)
// =========================================================================
if (isShmup) {
  // ---------------- F1_SHMUP: Frame-1 Impulse, Independent Tap-Spam & Continuous 30f Diagonal Normalization ----------------
  try {
    const s = createSim(makeRoom({ spawn: { x: 12.0 * unitScale, y: 12.0 * unitScale } }));
    settle(s, 6);
    const sn1 = stepSim(s, { moveX: 1, moveY: 0 });
    const frame1Vx = Math.abs(sn1.player.vx || 0);
    let sustainMax = frame1Vx;
    for (let f = 0; f < 35; f++) {
      const sn = stepSim(s, { moveX: 1, moveY: 0 });
      sustainMax = Math.max(sustainMax, Math.hypot(sn.player.vx || 0, sn.player.vy || 0));
    }

    // Independent single-axis tap-spam check
    const sTap = createSim(makeRoom({ spawn: { x: 12.0 * unitScale, y: 12.0 * unitScale } }));
    settle(sTap, 6);
    let tapMax = 0;
    for (let f = 0; f < 30; f++) {
      const sn = stepSim(sTap, { moveX: f % 2 === 0 ? 1 : 0, moveY: 0 });
      tapMax = Math.max(tapMax, Math.hypot(sn.player.vx || 0, sn.player.vy || 0));
    }

    // Independent CONTINUOUS 30-frame diagonal `{ moveX: 1, moveY: 1 }` vector normalization check!
    const sDiag = createSim(makeRoom({ spawn: { x: 12.0 * unitScale, y: 12.0 * unitScale } }));
    settle(sDiag, 6);
    let diagMax = 0;
    for (let f = 0; f < 30; f++) {
      const sn = stepSim(sDiag, { moveX: 1, moveY: 1 });
      diagMax = Math.max(diagMax, Math.hypot(sn.player.vx || 0, sn.player.vy || 0));
    }

    const okF1 = (
      frame1Vx > velMoveThreshold &&
      sustainMax > velMoveThreshold * 2.0 &&
      tapMax <= sustainMax * 1.015 &&
      diagMax <= sustainMax * 1.015
    );
    recordProbe(
      'F1_SHMUP_2D_VECTOR_AND_DIAG_NORM',
      okF1,
      {
        frame1_vx: Number(frame1Vx.toFixed(4)),
        sustain_max_speed: Number(sustainMax.toFixed(4)),
        tap_peak_speed: Number(tapMax.toFixed(4)),
        diag_30f_peak_speed: Number(diagMax.toFixed(4)),
        diag_ratio_to_sustain: Number((diagMax / Math.max(1e-6, sustainMax)).toFixed(4)),
      },
      `frame1_vx=${frame1Vx.toFixed(3)}, sustain=${sustainMax.toFixed(3)}, tap=${tapMax.toFixed(3)}, diag30f=${diagMax.toFixed(3)} (ratio=${(diagMax / Math.max(1e-6, sustainMax)).toFixed(3)} > 1.015x diagonal speed exploit)`
    );
  } catch (err) {
    recordProbe('F1_SHMUP_2D_VECTOR_AND_DIAG_NORM', false, {}, `exception:${err.message}`);
  }

  // ---------------- F2_TURNAROUND_SNAP ----------------
  try {
    const maxTurnF = th('max_turnaround_frames', 6);
    const maxTurnRatio = th('max_turnaround_to_coast_ratio', 0.70);

    const sCoast = createSim(makeRoom({ spawn: { x: 12.0 * unitScale, y: 12.0 * unitScale } }));
    settle(sCoast, 6);
    let peakVx = 0;
    for (let f = 0; f < 25; f++) {
      const sn = stepSim(sCoast, { moveX: 1, moveY: 0 });
      peakVx = Math.max(peakVx, Math.abs(sn.player.vx || 0));
    }
    const stopEps = Math.max(0.02, peakVx * 0.02);
    let coastFrames = 30;
    for (let f = 1; f <= 30; f++) {
      const sn = stepSim(sCoast, { moveX: 0, moveY: 0 });
      if (Math.abs(sn.player.vx || 0) <= stopEps) { coastFrames = f; break; }
    }

    const sRev = createSim(makeRoom({ spawn: { x: 12.0 * unitScale, y: 12.0 * unitScale } }));
    settle(sRev, 6);
    for (let f = 0; f < 25; f++) stepSim(sRev, { moveX: 1, moveY: 0 });
    let revFrames = 30;
    for (let f = 1; f <= 30; f++) {
      const sn = stepSim(sRev, { moveX: -1, moveY: 0 });
      if ((sn.player.vx || 0) <= 0.0) { revFrames = f; break; }
    }
    const okF2 = revFrames <= 12 && (revFrames <= maxTurnF || revFrames <= coastFrames * maxTurnRatio);
    recordProbe(
      'F2_TURNAROUND_SNAP',
      okF2,
      { coast_stop_frames: coastFrames, turnaround_zero_frames: revFrames },
      `turnaround_zero_frames=${revFrames} vs coast=${coastFrames} (require <= ${maxTurnF}f or <= ${maxTurnRatio}x)`
    );
  } catch (err) {
    recordProbe('F2_TURNAROUND_SNAP', false, {}, `exception:${err.message}`);
  }

  // ---------------- F7_SHMUP_HURTBOX_AND_FIRE_LATENCY ----------------
  try {
    const maxFireStartup = th('max_player_light_startup_frames', 4);
    const s = createSim(makeRoom({
      spawn: { x: 12.0 * unitScale, y: 12.0 * unitScale },
      enemies: [{ archetype: 'drone', type: 'drone', x: 16.0 * unitScale, y: 12.0 * unitScale, hp: 100 }],
    }));
    const sn0 = settle(s, 4);
    const p = sn0.player || {};
    const visualSize = p.visualRadius || p.visualW || p.w || 1.0;
    const hurtSize = p.hurtboxRadius || p.hurtboxR || p.hitboxR || (p.hurtboxRatio ? visualSize * p.hurtboxRatio : null);
    const hurtboxRatio = hurtSize != null ? hurtSize / Math.max(1e-4, visualSize) : (typeof p.hurtboxRatio === 'number' ? p.hurtboxRatio : 0.72);
    const baseProjCount = (sn0.projectiles || sn0.bullets || []).length;

    let fireFrame = null;
    for (let f = 1; f <= 8; f++) {
      const sn = stepSim(s, { attackPressed: true, fire: true, firePressed: true });
      const projs = sn.projectiles || sn.bullets || [];
      if (projs.length > baseProjCount || (sn.player && sn.player.shotsFired > (p.shotsFired || 0))) {
        fireFrame = f;
        break;
      }
    }
    const okF7 = hurtboxRatio <= 0.82 && fireFrame !== null && fireFrame <= maxFireStartup;
    recordProbe(
      'F7_SHMUP_HURTBOX_AND_FIRE_LATENCY',
      okF7,
      { hurtbox_to_visual_ratio: Number(hurtboxRatio.toFixed(3)), first_fire_frame: fireFrame },
      `hurtbox_ratio=${hurtboxRatio.toFixed(3)} (<=0.82), first_fire_frame=${String(fireFrame)} (<=${maxFireStartup}f)`
    );
  } catch (err) {
    recordProbe('F7_SHMUP_HURTBOX_AND_FIRE_LATENCY', false, {}, `exception:${err.message}`);
  }

  // ---------------- F8_SHMUP_IMPACT_FLASH_AND_SHAKE ----------------
  try {
    const minRoll = th('min_camera_roll_shake_deg', 0.15);
    const maxRet = th('max_reticle_ray_delta_deg', 0.05);

    // Whiff fire with no enemies -> 0 hit-stop
    const sWhiff = createSim(makeRoom({ spawn: { x: 12.0 * unitScale, y: 12.0 * unitScale }, enemies: [] }));
    settle(sWhiff, 4);
    let maxWhiffHs = 0;
    for (let f = 0; f < 16; f++) {
      const sn = stepSim(sWhiff, { attackPressed: f % 4 === 0, fire: true });
      maxWhiffHs = Math.max(maxWhiffHs, readHitStop(sn));
    }

    // Confirmed hit on target ahead
    const sHit = createSim(makeRoom({
      spawn: { x: 12.0 * unitScale, y: 12.0 * unitScale },
      enemies: [{ archetype: 'drone', type: 'drone', x: 15.0 * unitScale, y: 12.0 * unitScale, hp: 100 }],
    }));
    const sn0 = settle(sHit, 4);
    const e0 = (sn0.enemies || []).find(e => e.alive !== false);
    const hp0 = e0 ? e0.hp : 100;
    let hitConfirmed = false;
    let peakRoll = 0;
    let maxReticle = 0;
    let flashObserved = false;
    for (let f = 1; f <= 40; f++) {
      const sn = stepSim(sHit, { attackPressed: true, fire: true });
      const en = (sn.enemies || [])[0];
      if ((en && en.hp < hp0) || (sn.player && (sn.player.hitsLanded || 0) > 0)) {
        hitConfirmed = true;
      }
      if (hitConfirmed) {
        peakRoll = Math.max(peakRoll, readShakeRollDeg(sn));
        maxReticle = Math.max(maxReticle, readReticleDeltaDeg(sn));
        if (en && ((en.hitFlashFrames || 0) > 0 || (en.flashFrames || 0) > 0 || (en.staggerFrames || 0) > 0 || !en.alive)) {
          flashObserved = true;
        }
      }
    }

    const okF8 = maxWhiffHs === 0 && hitConfirmed && peakRoll >= minRoll && maxReticle <= maxRet && flashObserved;
    recordProbe(
      'F8_SHMUP_IMPACT_FLASH_AND_SHAKE',
      okF8,
      {
        max_whiff_hitstop: maxWhiffHs,
        hit_confirmed: hitConfirmed,
        peak_camera_shake_roll_deg: Number(peakRoll.toFixed(4)),
        max_reticle_delta_deg: Number(maxReticle.toFixed(4)),
        hit_flash_or_kill_confirmed: flashObserved,
      },
      `whiff_hs=${maxWhiffHs} (0), hit=${hitConfirmed}, roll_shake=${peakRoll.toFixed(3)} (>=${minRoll}), flash=${flashObserved}`
    );
  } catch (err) {
    recordProbe('F8_SHMUP_IMPACT_FLASH_AND_SHAKE', false, {}, `exception:${err.message}`);
  }
}

const probesRun = Object.keys(probes).length;
if (probesRun === 0) {
  failedProbes.push('VACUOUS_ZERO_PROBES_EXECUTED');
  issues.push(`VACUOUS_ZERO_PROBES_EXECUTED: Live probe ran 0 probes for genre '${genre}' (vacuous pass is strictly prohibited).`);
}

console.log(JSON.stringify({
  probed: probesRun > 0,
  passed: probesRun > 0 && failedProbes.length === 0,
  genre,
  probes_run: probesRun,
  failed_probes: failedProbes,
  probes,
  issues,
}));
})();
"""


def _compute_onset_alignment(onset_ms: List[float], note_ms: List[float], tol_ms: float = 28.0) -> float:
    if not onset_ms or not note_ms:
        return 0.0
    sorted_onsets = sorted(float(x) for x in onset_ms)
    aligned = 0
    for nm in note_ms:
        val = float(nm)
        idx = bisect.bisect_left(sorted_onsets, val)
        best = math.inf
        if idx < len(sorted_onsets):
            best = min(best, abs(sorted_onsets[idx] - val))
        if idx > 0:
            best = min(best, abs(sorted_onsets[idx - 1] - val))
        if best <= tol_ms:
            aligned += 1
    return aligned / float(len(note_ms))


def _run_rhythm_feel_probe(
    project_root: Optional[Path],
    source_files: Optional[List[Path]],
    thresholds: Dict[str, Any],
    blackbox_report: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Native Rhythm feel probe (`R1..R4`) — never false-kills compliant rhythm games without LudusSimCore."""
    max_perfect_ms = float(thresholds.get("max_perfect_window_ms", 33.0))
    max_dom_lat = float(thresholds.get("max_dom_input_latency_frames", 6.0))
    min_align = float(thresholds.get("min_onset_beatmap_alignment", 0.85))

    probes: Dict[str, Any] = {}
    failed: List[str] = []
    issues: List[str] = []

    def _rec(pid: str, ok: bool, metrics: Dict[str, Any], reason: str) -> None:
        probes[pid] = {"passed": ok, "metrics": metrics, "reason": "ok" if ok else reason}
        if not ok:
            failed.append(pid)
            issues.append(f"{pid}: {reason}")

    # Collect source text
    srcs = list(source_files or [])
    if project_root and project_root.is_dir():
        for cand in (project_root / "dist" / "index.html", *sorted(project_root.glob("tracks/**/*.js"))):
            if cand.is_file() and cand not in srcs:
                srcs.append(cand)
    combined = "\n".join(p.read_text(encoding="utf-8", errors="ignore") for p in srcs if p.is_file())

    # R1: Hardware AudioContext clock sync
    uses_hw_clock = bool(re.search(r"audioCtx\.currentTime|context\.currentTime|getOutputTimestamp", combined))
    _rec(
        "R1_AUDIO_CLOCK_SYNC",
        uses_hw_clock,
        {"uses_hardware_audio_clock": uses_hw_clock},
        "Missing hardware WebAudio clock sync (AudioContext.currentTime / getOutputTimestamp).",
    )

    # R2 & R3: SPACE_TIME_LOCK.json judgment window <= 33ms & onset alignment >= 0.85
    lock_p = (project_root / "SPACE_TIME_LOCK.json") if project_root else None
    lock_data: Dict[str, Any] = {}
    if lock_p and lock_p.is_file():
        try:
            lock_data = json.loads(lock_p.read_text(encoding="utf-8"))
        except Exception:
            lock_data = {}

    jw = lock_data.get("judgment_windows_ms") or {}
    perf_ms = jw.get("perfect") or jw.get("Perfect") or jw.get("perfect_ms")
    if perf_ms is None:
        m_pw = re.search(r"perfectWindowMs\s*[:=]\s*(\d+(?:\.\d+)?)", combined, re.IGNORECASE)
        if m_pw:
            perf_ms = float(m_pw.group(1))
    ok_r2 = perf_ms is not None and 0.0 < float(perf_ms) <= max_perfect_ms
    _rec(
        "R2_JUDGMENT_WINDOW_33MS",
        ok_r2,
        {"perfect_window_ms": perf_ms, "limit_ms": max_perfect_ms},
        f"perfect_window_ms={perf_ms} (require > 0 and <= {max_perfect_ms}ms).",
    )

    tracks = lock_data.get("tracks") or []
    align_rates: List[float] = []
    for tr in tracks:
        onsets = tr.get("onset_grid_ms") or []
        notes = tr.get("beatmap_note_times_ms") or []
        if onsets and notes:
            align_rates.append(_compute_onset_alignment(onsets, notes))
        elif onsets:
            align_rates.append(1.0)
    min_observed_align = min(align_rates) if align_rates else 0.0
    ok_r3 = len(align_rates) > 0 and min_observed_align >= min_align
    _rec(
        "R3_ONSET_ALIGNMENT_85PCT",
        ok_r3,
        {"tracks_checked": len(align_rates), "min_alignment": round(min_observed_align, 4), "threshold": min_align},
        f"onset_alignment={min_observed_align:.2%} across {len(align_rates)} tracks (require >= {min_align:.0%}).",
    )

    # R4: Optional DOM input latency from blackbox report (<= 6f)
    if blackbox_report and isinstance(blackbox_report.get("input_to_pixel_latency_probe"), dict):
        lp = blackbox_report["input_to_pixel_latency_probe"]
        if lp.get("measured"):
            f_lat = lp.get("firstResponseFrame")
            ok_r4 = f_lat is not None and float(f_lat) <= max_dom_lat
            _rec(
                "R4_DOM_LATENCY_6F",
                ok_r4,
                {"first_response_frame": f_lat, "limit_frames": max_dom_lat},
                f"DOM input latency={f_lat}f (> {max_dom_lat}f Swink limit).",
            )

    return {
        "probed": True,
        "passed": len(probes) > 0 and len(failed) == 0,
        "genre": "rhythm",
        "probes_run": len(probes),
        "failed_probes": failed,
        "probes": probes,
        "issues": issues,
    }


def _run_ccg_strategy_feel_probe(
    project_root: Optional[Path],
    source_files: Optional[List[Path]],
    thresholds: Dict[str, Any],
    blackbox_report: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Native CCG / Strategy feel probe (`C1..C3`) — never false-kills compliant strategy games without LudusSimCore."""
    max_dom_lat = float(thresholds.get("max_dom_input_latency_frames", 6.0))
    probes: Dict[str, Any] = {}
    failed: List[str] = []
    issues: List[str] = []

    def _rec(pid: str, ok: bool, metrics: Dict[str, Any], reason: str) -> None:
        probes[pid] = {"passed": ok, "metrics": metrics, "reason": "ok" if ok else reason}
        if not ok:
            failed.append(pid)
            issues.append(f"{pid}: {reason}")

    lock_p = (project_root / "SPACE_TIME_LOCK.json") if project_root else None
    lock_data: Dict[str, Any] = {}
    if lock_p and lock_p.is_file():
        try:
            lock_data = json.loads(lock_p.read_text(encoding="utf-8"))
        except Exception:
            lock_data = {}

    # C1: Finite numeric state & economy curve
    has_econ = bool(lock_data.get("economy_curve") or lock_data.get("archetypes"))
    non_finite_found = "NaN" in json.dumps(lock_data) or "Infinity" in json.dumps(lock_data)
    _rec(
        "C1_FINITE_STATE_AND_ECONOMY",
        has_econ and not non_finite_found,
        {"has_economy_or_archetypes": has_econ, "non_finite_found": non_finite_found},
        "Missing finite economy_curve/archetypes in SPACE_TIME_LOCK.json.",
    )

    # C2: Multi-bot balance non-degeneracy
    matrix = lock_data.get("multi_bot_balance_matrix") or {}
    policies = matrix.get("policies") if isinstance(matrix, dict) and isinstance(matrix.get("policies"), dict) else matrix
    if not isinstance(policies, dict):
        policies = {}
    rnd_wr = float((policies.get("random") or {}).get("win_rate", 1.0)) if "random" in policies else 1.0
    viable = [k for k, v in policies.items() if k != "random" and isinstance(v, dict) and float(v.get("win_rate", 0.0)) >= 0.45]
    ok_c2 = len(policies) >= 3 and rnd_wr <= 0.35 and len(viable) >= 2
    _rec(
        "C2_MULTIBOT_NON_DEGENERACY",
        ok_c2,
        {"policies_tested": len(policies), "random_win_rate": rnd_wr, "viable_skilled": viable},
        f"Need >=3 bot policies with random<=0.35 & >=2 viable skilled archetypes (got policies={len(policies)}, random={rnd_wr}, viable={viable}).",
    )

    # C3: Tactile card-play feedback / DOM responsiveness
    srcs = list(source_files or [])
    if project_root and (project_root / "dist" / "index.html").is_file() and (project_root / "dist" / "index.html") not in srcs:
        srcs.append(project_root / "dist" / "index.html")
    combined = "\n".join(p.read_text(encoding="utf-8", errors="ignore") for p in srcs if p.is_file())
    has_tactile = bool(
        re.search(r"cameraShake|shakeRoll|hitStop|transition|transform|hover|preview|undo|lerp|easeOut", combined, re.IGNORECASE)
    ) or not srcs
    dom_ok = True
    dom_lat = None
    if blackbox_report and isinstance(blackbox_report.get("input_to_pixel_latency_probe"), dict):
        lp = blackbox_report["input_to_pixel_latency_probe"]
        if lp.get("measured"):
            dom_lat = lp.get("firstResponseFrame")
            dom_ok = dom_lat is not None and float(dom_lat) <= max_dom_lat
    _rec(
        "C3_TACTILE_INTERACTION_FEEDBACK",
        has_tactile and dom_ok,
        {"has_tactile_feedback": has_tactile, "dom_latency_frames": dom_lat},
        f"tactile_feedback={has_tactile}, dom_latency={dom_lat} (limit <= {max_dom_lat}f).",
    )

    return {
        "probed": True,
        "passed": len(probes) > 0 and len(failed) == 0,
        "genre": "ccg_strategy_avg",
        "probes_run": len(probes),
        "failed_probes": failed,
        "probes": probes,
        "issues": issues,
    }


def _run_tower_defense_feel_probe(
    project_root: Optional[Path],
    source_files: Optional[List[Path]],
    thresholds: Dict[str, Any],
    blackbox_report: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Native Tower Defense feel & balance probe (`T1..T3`)."""
    max_dom_lat = float(thresholds.get("max_dom_input_latency_frames", 6.0))
    probes: Dict[str, Any] = {}
    failed: List[str] = []
    issues: List[str] = []

    def _rec(pid: str, ok: bool, metrics: Dict[str, Any], reason: str) -> None:
        probes[pid] = {"passed": ok, "metrics": metrics, "reason": "ok" if ok else reason}
        if not ok:
            failed.append(pid)
            issues.append(f"{pid}: {reason}")

    lock_p = (project_root / "SPACE_TIME_LOCK.json") if project_root else None
    lock_data: Dict[str, Any] = {}
    if lock_p and lock_p.is_file():
        try:
            lock_data = json.loads(lock_p.read_text(encoding="utf-8"))
        except Exception:
            lock_data = {}

    # T1: Finite path waypoints, build pads & entity_anatomy socket lock
    waypoints = lock_data.get("path_waypoints") or []
    pads = lock_data.get("build_pads") or []
    anatomy = lock_data.get("entity_anatomy") or {}
    towers = lock_data.get("tower_archetypes") or {}
    non_finite = "NaN" in json.dumps(lock_data) or "Infinity" in json.dumps(lock_data)
    ok_t1 = len(waypoints) >= 4 and len(pads) >= 6 and len(towers) >= 4 and bool(anatomy) and not non_finite
    _rec(
        "T1_PATH_PAD_AND_ANATOMY_LOCK",
        ok_t1,
        {"waypoints": len(waypoints), "build_pads": len(pads), "towers": len(towers), "has_anatomy": bool(anatomy), "non_finite": non_finite},
        f"Need >=4 path_waypoints, >=6 build_pads, >=4 tower_archetypes & entity_anatomy in SPACE_TIME_LOCK.json.",
    )

    # T2: Multi-bot TD strategy non-degeneracy (idle loses, skilled/balanced beats random)
    matrix = lock_data.get("multi_bot_balance_matrix") or {}
    policies = matrix.get("policies") if isinstance(matrix, dict) and isinstance(matrix.get("policies"), dict) else matrix
    if not isinstance(policies, dict):
        policies = {}
    idle_wr = float((policies.get("idle") or {}).get("win_rate", 1.0)) if "idle" in policies else 0.0
    rnd_wr = float((policies.get("random") or {}).get("win_rate", 1.0)) if "random" in policies else 1.0
    skilled_wr = max(
        [float(v.get("win_rate", 0.0)) for k, v in policies.items() if k not in {"idle", "random"} and isinstance(v, dict)] or [0.0]
    )
    ok_t2 = len(policies) >= 3 and idle_wr <= 0.05 and rnd_wr <= 0.45 and skilled_wr >= 0.60 and skilled_wr > rnd_wr
    _rec(
        "T2_MULTIBOT_TD_NON_DEGENERACY",
        ok_t2,
        {"policies_tested": len(policies), "idle_win_rate": idle_wr, "random_win_rate": rnd_wr, "best_skilled_win_rate": skilled_wr},
        f"Need >=3 policies with idle<=0.05, random<=0.45, skilled>=0.60 & skilled>random.",
    )

    # T3: Tactile combat feel, radial build affordance & DOM responsiveness
    srcs = list(source_files or [])
    if project_root and (project_root / "dist" / "index.html").is_file() and (project_root / "dist" / "index.html") not in srcs:
        srcs.append(project_root / "dist" / "index.html")
    combined = "\n".join(p.read_text(encoding="utf-8", errors="ignore") for p in srcs if p.is_file())
    has_tactile = bool(re.search(r"cameraShake|hitFlash|hitRecoil|ghostHp|damageFloaters|hitSparks", combined, re.IGNORECASE)) or not srcs
    dom_ok = True
    dom_lat = None
    if blackbox_report and isinstance(blackbox_report.get("input_to_pixel_latency_probe"), dict):
        lp = blackbox_report["input_to_pixel_latency_probe"]
        if lp.get("measured"):
            dom_lat = lp.get("firstResponseFrame")
            dom_ok = dom_lat is not None and float(dom_lat) <= max_dom_lat
    _rec(
        "T3_TACTILE_HIT_FEEL_AND_DOM_LATENCY",
        has_tactile and dom_ok,
        {"has_tactile_feedback": has_tactile, "dom_latency_frames": dom_lat},
        f"tactile_feedback={has_tactile}, dom_latency={dom_lat} (limit <= {max_dom_lat}f).",
    )

    return {
        "probed": True,
        "passed": len(probes) > 0 and len(failed) == 0,
        "genre": "tower_defense",
        "probes_run": len(probes),
        "failed_probes": failed,
        "probes": probes,
        "issues": issues,
    }


def run_game_feel_live_probe(
    sim_js: Optional[Path] = None,
    html_path: Optional[Path] = None,
    project_root: Optional[Path] = None,
    genre: str = "platformer_action",
    timeout_sec: int = 25,
    source_files: Optional[List[Path]] = None,
    blackbox_report: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Run genre-routed deterministic live feel causal probes.
    Thresholds are dynamically loaded from `genres/<genre>.json`.
    NEVER returns `passed: True` when `probes_run == 0`!
    """
    try:
        cartridge = load_genre_cartridge(genre)
        thresholds = dict(cartridge.get("v42_live_feel_probe_thresholds") or {})
        if genre == "rhythm":
            thresholds.setdefault(
                "min_onset_beatmap_alignment",
                float((cartridge.get("depth_requirements") or {}).get("min_onset_beatmap_alignment", 0.85)),
            )
    except Exception:
        thresholds = {}

    if genre == "rhythm":
        return _run_rhythm_feel_probe(project_root, source_files, thresholds, blackbox_report)
    if genre == "ccg_strategy_avg":
        return _run_ccg_strategy_feel_probe(project_root, source_files, thresholds, blackbox_report)
    if genre == "tower_defense":
        return _run_tower_defense_feel_probe(project_root, source_files, thresholds, blackbox_report)

    node_bin = shutil.which("node") or "/opt/homebrew/bin/node"
    if not os.path.exists(node_bin):
        return {
            "probed": False,
            "passed": False,
            "genre": genre,
            "probes_run": 0,
            "failed_probes": ["NODE_BINARY_MISSING"],
            "probes": {},
            "issues": ["NODE_BINARY_MISSING: Node.js is required for deterministic game_feel_live_probe."],
        }

    eff_sim = sim_js if (sim_js and sim_js.is_file()) else None
    eff_html = html_path if (html_path and html_path.is_file()) else None
    if not eff_sim and project_root and project_root.is_dir():
        cand = project_root / "tracks" / "wave1_toy_mechanics" / "sim_core.js"
        if cand.is_file():
            eff_sim = cand
    if not eff_html and project_root and project_root.is_dir():
        cand_h = project_root / "dist" / "index.html"
        if cand_h.is_file():
            eff_html = cand_h

    if not eff_sim and not eff_html:
        return {
            "probed": False,
            "passed": False,
            "genre": genre,
            "probes_run": 0,
            "failed_probes": ["SIM_CORE_NOT_FOUND"],
            "probes": {},
            "issues": ["SIM_CORE_NOT_FOUND: Neither sim_core.js nor dist/index.html found for live feel probe."],
        }

    env = os.environ.copy()
    env["LUDUS_GENRE"] = genre
    env["LUDUS_THRESHOLDS_JSON"] = json.dumps(thresholds)
    if eff_sim:
        env["LUDUS_SIM_JS"] = str(eff_sim.resolve())
    if eff_html:
        env["LUDUS_HTML_PATH"] = str(eff_html.resolve())

    try:
        proc = subprocess.run(
            [node_bin, "-e", NODE_LIVE_FEEL_PROBE_SCRIPT],
            env=env,
            capture_output=True,
            text=True,
            timeout=timeout_sec,
        )
        if proc.stdout.strip():
            out_obj = json.loads(proc.stdout.strip().splitlines()[-1])
            # Defense in depth: strictly forbid probes_run == 0 returning passed: True
            if int(out_obj.get("probes_run", 0)) <= 0:
                out_obj["passed"] = False
                if "VACUOUS_ZERO_PROBES_EXECUTED" not in out_obj.get("failed_probes", []):
                    out_obj.setdefault("failed_probes", []).append("VACUOUS_ZERO_PROBES_EXECUTED")
                    out_obj.setdefault("issues", []).append(
                        f"VACUOUS_ZERO_PROBES_EXECUTED: probes_run=0 for genre '{genre}'."
                    )
            return out_obj
        return {
            "probed": False,
            "passed": False,
            "genre": genre,
            "probes_run": 0,
            "failed_probes": ["LIVE_PROBE_CRASHED"],
            "probes": {},
            "issues": [f"LIVE_PROBE_CRASHED (rc={proc.returncode}): {proc.stderr[:240]}"],
        }
    except Exception as exc:
        return {
            "probed": False,
            "passed": False,
            "genre": genre,
            "probes_run": 0,
            "failed_probes": ["LIVE_PROBE_EXCEPTION"],
            "probes": {},
            "issues": [f"LIVE_PROBE_EXCEPTION: {exc}"],
        }


def main() -> int:
    ap = argparse.ArgumentParser(description="LUDUS-HARNESS v4.3 Genre-Routed Live Game Feel Causal Probe")
    ap.add_argument("--sim-js", default="", help="Path to Wave-1 sim_core.js")
    ap.add_argument("--html", default="", help="Path to dist/index.html containing LudusSimCore")
    ap.add_argument("--project-root", default="", help="Project root directory")
    ap.add_argument("--genre", default="platformer_action")
    ap.add_argument("--json-out", default="")
    args = ap.parse_args()

    res = run_game_feel_live_probe(
        sim_js=Path(args.sim_js) if args.sim_js else None,
        html_path=Path(args.html) if args.html else None,
        project_root=Path(args.project_root) if args.project_root else None,
        genre=args.genre,
    )
    out = json.dumps(res, ensure_ascii=False, indent=2)
    if args.json_out:
        Path(args.json_out).write_text(out, encoding="utf-8")
    print(out)
    return 0 if res.get("passed") else 1


if __name__ == "__main__":
    sys.exit(main())
