#!/usr/bin/env python3
"""
LUDUS-HARNESS v4.3 — Deterministic Golden Replay SHA-256 Verifier, Adversarial Fuzzer
& Delta-Debug Minimal Reproducer Shrinker (`verifiers/deterministic_replay_fuzzer.py`)

Inspired by `HakonHesselberg/ai-game-template` Golden Replay Contract:
1. Golden Replay Determinism Check:
   Executes the exact same seeded input sequence TWICE against `sim_core.js` (or `LudusSimCore`
   embedded in `dist/index.html`) in isolated fresh simulations, hashing canonical per-frame state
   snapshots (`state_sha256`) and asserting 100% bit-identical frame hashes across both runs
   (catches `Math.random()`, `Date.now()`, `performance.now()`, or leaked global state bugs).
2. Adversarial Fuzzing (Crash / NaN / Abyss Soft-Lock / OOB Invariant Check):
   Runs randomized + boundary-stress action sequences (jump/dash/slash/parry/wall-slam/cliff-drop
   permutations) checking per-frame finite numbers, abyss bounds, coordinate bounds, and runtime exceptions.
3. Delta-Debug Minimal Reproducer Shrinker:
   When any invariant violation or crash is triggered on an N-frame fuzz trace, automatically
   applies binary-search delta debugging (chunk deletion + prefix trimming + input-key stripping)
   to reduce the failure into a `< 20`-frame minimal reproducer JSON (`minimal_reproducer`)
   and re-verifies that the shrunk trace deterministically reproduces the exact defect!
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, Optional

NODE_REPLAY_FUZZER_SCRIPT = r"""
const fs = require('node:fs');
const vm = require('node:vm');
const crypto = require('node:crypto');
const path = require('node:path');
const { pathToFileURL } = require('node:url');

const simPath = process.env.LUDUS_SIM_JS || '';
const htmlPath = process.env.LUDUS_HTML_PATH || '';
const seed = Number(process.env.LUDUS_REPLAY_SEED || 1337);
const replayFrames = Number(process.env.LUDUS_REPLAY_FRAMES || 180);
const fuzzEpisodes = Number(process.env.LUDUS_FUZZ_EPISODES || 8);
const fuzzFramesPerEpisode = Number(process.env.LUDUS_FUZZ_FRAMES || 160);
const maxShrinkLen = Number(process.env.LUDUS_MAX_SHRINK_FRAMES || 19);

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

function mulberry32(a) {
  let t = a >>> 0;
  return function () {
    t = (t + 0x6D2B79F5) >>> 0;
    let r = Math.imul(t ^ (t >>> 15), 1 | t);
    r = (r + Math.imul(r ^ (r >>> 7), 61 | r)) ^ r;
    return ((r ^ (r >>> 14)) >>> 0) / 4294967296;
  };
}

function stepAdaptive(sim, inp) {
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
    dashPressed: Boolean(inp.dashPressed),
    dash: Boolean(inp.dashPressed),
    parryPressed: Boolean(inp.parryPressed),
    parry: Boolean(inp.parryPressed),
  }, inp);
  if (typeof sim.step === 'function' && sim.step.length >= 2) {
    return sim.step(1 / 60, normalized);
  }
  return sim.step(normalized);
}

function canonicalize(val, depth = 0) {
  if (depth > 5 || val === null || val === undefined) return val;
  if (typeof val === 'number') {
    if (!Number.isFinite(val)) return String(val);
    return Number(val.toFixed(6));
  }
  if (typeof val !== 'object') return val;
  if (Array.isArray(val)) {
    return val.slice(0, 64).map(x => canonicalize(x, depth + 1));
  }
  const out = {};
  for (const k of Object.keys(val).sort()) {
    if (k === 'room' || k === 'platforms' || k === 'walls' || k === 'timestamp' || k === 'wallClockMs') continue;
    out[k] = canonicalize(val[k], depth + 1);
  }
  return out;
}

function hashSnapshot(sn) {
  const payload = JSON.stringify(canonicalize(sn));
  return crypto.createHash('sha256').update(payload).digest('hex');
}

function scanInvariants(sn, frameIdx) {
  if (!sn || typeof sn !== 'object') return `null_snapshot_at_frame_${frameIdx}`;
  const stack = [[sn, 'state', 0]];
  while (stack.length > 0) {
    const [obj, pref, depth] = stack.pop();
    if (!obj || typeof obj !== 'object' || depth > 5) continue;
    if (Array.isArray(obj)) {
      for (let i = 0; i < Math.min(obj.length, 40); i++) {
        const v = obj[i];
        if (typeof v === 'number' && !Number.isFinite(v)) {
          return `non_finite_number:${pref}[${i}]=${String(v)}@f${frameIdx}`;
        }
        if (v && typeof v === 'object') stack.push([v, `${pref}[${i}]`, depth + 1]);
      }
    } else {
      for (const k of Object.keys(obj)) {
        if (k === 'room') continue;
        const v = obj[k];
        if (typeof v === 'number' && !Number.isFinite(v)) {
          return `non_finite_number:${pref}.${k}=${String(v)}@f${frameIdx}`;
        }
        if (v && typeof v === 'object') stack.push([v, `${pref}.${k}`, depth + 1]);
      }
    }
  }
  const p = sn.player;
  if (p && typeof p === 'object') {
    const roomH = (sn.room && sn.room.height) ? sn.room.height : 24;
    const roomW = (sn.room && sn.room.width) ? sn.room.width : 44;
    const scale = Math.max(1.0, (p.h || 1.65) / 1.65);
    if (sn.status === 'playing' && typeof p.y === 'number' && p.y > roomH + 12.0 * scale) {
      return `abyss_softlock:player.y=${p.y.toFixed(2)}>${(roomH + 12.0 * scale).toFixed(1)}@f${frameIdx}`;
    }
    if (typeof p.x === 'number' && Math.abs(p.x) > Math.max(500, roomW * 8)) {
      return `oob_position_explosion:player.x=${p.x.toFixed(2)}@f${frameIdx}`;
    }
    if ((typeof p.vx === 'number' && Math.abs(p.vx) > 500 * scale) || (typeof p.vy === 'number' && Math.abs(p.vy) > 500 * scale)) {
      return `velocity_explosion:vx=${p.vx},vy=${p.vy}@f${frameIdx}`;
    }
  }
  return null;
}

function generateFuzzTrace(rng, len, mode) {
  const trace = [];
  for (let i = 0; i < len; i++) {
    if (mode === 'wall_mash') {
      trace.push({
        moveX: i % 14 < 7 ? -1 : 1,
        jumpPressed: i % 3 === 0,
        jumpHeld: i % 3 !== 2,
        dashPressed: i % 5 === 0,
        attackPressed: i % 4 === 0,
        parryPressed: i % 9 === 0,
      });
    } else if (mode === 'combat_chaos') {
      trace.push({
        moveX: rng() < 0.35 ? -1 : (rng() < 0.7 ? 1 : 0),
        moveY: rng() < 0.25 ? 1 : (rng() < 0.5 ? -1 : 0),
        jumpPressed: rng() < 0.22,
        jumpHeld: rng() < 0.45,
        attackPressed: rng() < 0.35,
        dashPressed: rng() < 0.20,
        parryPressed: rng() < 0.18,
      });
    } else {
      trace.push({
        moveX: rng() < 0.2 ? -1 : (rng() < 0.75 ? 1 : 0),
        moveY: rng() < 0.15 ? 1 : 0,
        jumpPressed: rng() < 0.18,
        jumpHeld: rng() < 0.40,
        attackPressed: rng() < 0.18,
        dashPressed: rng() < 0.12,
        parryPressed: rng() < 0.10,
      });
    }
  }
  return trace;
}

function executeTrace(Sim, trace, simSeed) {
  let sim;
  try {
    sim = Sim.createSimulation({ startRoom: 0, seed: simSeed });
  } catch (err) {
    return { ok: false, failure: `createSimulation_exception:${err.message}`, failFrame: 0, hashes: [] };
  }
  const hashes = [];
  for (let i = 0; i < trace.length; i++) {
    let sn;
    try {
      sn = stepAdaptive(sim, trace[i]);
    } catch (err) {
      return { ok: false, failure: `step_exception:${err.message}@f${i}`, failFrame: i, hashes };
    }
    const viol = scanInvariants(sn, i);
    if (viol) {
      return { ok: false, failure: viol, failFrame: i, hashes };
    }
    hashes.push(hashSnapshot(sn));
  }
  return { ok: true, failure: null, failFrame: -1, hashes };
}

function failureSignature(failureStr) {
  if (!failureStr) return '';
  return String(failureStr).split('@f')[0];
}

function deltaDebugShrink(Sim, failingTrace, simSeed, targetSig) {
  // 1. Prefix binary trim to earliest failing prefix
  let lo = 1;
  let hi = failingTrace.length;
  let best = failingTrace.slice();
  while (lo <= hi) {
    const mid = (lo + hi) >> 1;
    const cand = failingTrace.slice(0, mid);
    const res = executeTrace(Sim, cand, simSeed);
    if (!res.ok && failureSignature(res.failure) === targetSig) {
      best = cand;
      hi = mid - 1;
    } else {
      lo = mid + 1;
    }
  }

  // 2. Classic ddmin chunk removal until no smaller subset reproduces the failure
  let n = 2;
  let budget = 180;
  while (best.length >= 2 && budget > 0) {
    const chunkSize = Math.max(1, Math.floor(best.length / n));
    let reduced = false;
    for (let i = 0; i < best.length && budget > 0; i += chunkSize) {
      const cand = best.slice(0, i).concat(best.slice(i + chunkSize));
      if (cand.length === 0) continue;
      budget -= 1;
      const res = executeTrace(Sim, cand, simSeed);
      if (!res.ok && failureSignature(res.failure) === targetSig) {
        best = cand;
        n = Math.max(2, n - 1);
        reduced = true;
        break;
      }
    }
    if (!reduced) {
      if (n >= best.length) break;
      n = Math.min(best.length, n * 2);
    }
  }

  // 3. Simplify individual frame input keys (strip non-essential buttons)
  for (let i = 0; i < best.length && budget > 0; i++) {
    const frame = Object.assign({}, best[i]);
    for (const key of ['parryPressed', 'dashPressed', 'attackPressed', 'jumpPressed', 'jumpHeld', 'moveY', 'moveX']) {
      if (!frame[key]) continue;
      const saved = frame[key];
      frame[key] = typeof saved === 'boolean' ? false : 0;
      const cand = best.slice();
      cand[i] = frame;
      budget -= 1;
      const res = executeTrace(Sim, cand, simSeed);
      if (!res.ok && failureSignature(res.failure) === targetSig) {
        best = cand;
      } else {
        frame[key] = saved;
      }
    }
  }

  // Compact each frame object to only active keys
  const compact = best.map((f, idx) => {
    const c = { f: idx };
    for (const [k, v] of Object.entries(f)) {
      if (v) c[k] = v;
    }
    return c;
  });

  const verify = executeTrace(Sim, best, simSeed);
  return {
    shrunk_frame_count: best.length,
    within_target_limit: best.length < maxShrinkLen + 1,
    verified_reproduces: !verify.ok && failureSignature(verify.failure) === targetSig,
    verified_failure: verify.failure,
    minimal_trace: compact,
  };
}

(async () => {
  const Sim = await loadSim();
  if (!Sim || typeof Sim.createSimulation !== 'function') {
    console.log(JSON.stringify({
      probed: false,
      determinism_ok: false,
      fuzz_ok: false,
      passed: false,
      issues: ['REPLAY_FUZZER_SIM_CORE_UNAVAILABLE'],
    }));
    process.exit(0);
  }

  const issues = [];

  // 1. Golden Replay Determinism Verification (2 independent runs -> 100% SHA-256 match)
  const detRng = mulberry32(seed);
  const goldenTrace = generateFuzzTrace(detRng, replayFrames, 'balanced');
  const runA = executeTrace(Sim, goldenTrace, seed);
  const runB = executeTrace(Sim, goldenTrace, seed);

  let firstDivergenceFrame = -1;
  if (runA.hashes.length !== runB.hashes.length) {
    firstDivergenceFrame = Math.min(runA.hashes.length, runB.hashes.length);
  } else {
    for (let i = 0; i < runA.hashes.length; i++) {
      if (runA.hashes[i] !== runB.hashes[i]) {
        firstDivergenceFrame = i;
        break;
      }
    }
  }
  const determinismOk = runA.ok && runB.ok && firstDivergenceFrame === -1 && runA.hashes.length === replayFrames;
  if (!determinismOk) {
    issues.push(
      firstDivergenceFrame >= 0
        ? `NONDETERMINISTIC_REPLAY_DIVERGENCE:frame=${firstDivergenceFrame},hashA=${(runA.hashes[firstDivergenceFrame] || '').slice(0, 12)},hashB=${(runB.hashes[firstDivergenceFrame] || '').slice(0, 12)}`
        : `GOLDEN_REPLAY_EXECUTION_FAILURE:runA=${runA.failure},runB=${runB.failure}`
    );
  }

  // 2. Adversarial Fuzzer + Delta-Debug Minimal Reproducer Shrinker
  const modes = ['balanced', 'wall_mash', 'combat_chaos'];
  const fuzzFailures = [];
  let totalFuzzFramesExecuted = 0;
  let minimalReproducer = null;

  for (let ep = 0; ep < fuzzEpisodes; ep++) {
    const epSeed = seed + 100 + ep * 37;
    const epRng = mulberry32(epSeed);
    const mode = modes[ep % modes.length];
    const trace = generateFuzzTrace(epRng, fuzzFramesPerEpisode, mode);
    const res = executeTrace(Sim, trace, epSeed);
    totalFuzzFramesExecuted += res.ok ? trace.length : (res.failFrame + 1);
    if (!res.ok) {
      const sig = failureSignature(res.failure);
      fuzzFailures.push({
        episode: ep,
        seed: epSeed,
        mode,
        original_trace_len: trace.length,
        fail_frame: res.failFrame,
        failure: res.failure,
      });
      if (!minimalReproducer) {
        minimalReproducer = {
          seed: epSeed,
          mode,
          original_trace_len: trace.length,
          original_fail_frame: res.failFrame,
          failure_signature: sig,
          ...deltaDebugShrink(Sim, trace, epSeed, sig),
        };
      }
      break;
    }
  }

  const fuzzOk = fuzzFailures.length === 0;
  if (!fuzzOk) {
    issues.push(`FUZZER_INVARIANT_VIOLATION:${fuzzFailures[0].failure}`);
  }

  const finalGoldenHash = runA.hashes.length > 0
    ? crypto.createHash('sha256').update(runA.hashes.join('')).digest('hex')
    : null;

  console.log(JSON.stringify({
    probed: true,
    determinism_ok: determinismOk,
    fuzz_ok: fuzzOk,
    passed: determinismOk && fuzzOk,
    seed,
    replay_frames: replayFrames,
    first_divergence_frame: firstDivergenceFrame,
    golden_replay_chain_sha256: finalGoldenHash,
    fuzz_episodes_planned: fuzzEpisodes,
    total_fuzz_frames_executed: totalFuzzFramesExecuted,
    fuzz_failures: fuzzFailures,
    minimal_reproducer: minimalReproducer,
    issues,
  }));
})();
"""


def run_deterministic_replay_and_fuzzer(
    sim_js: Optional[Path] = None,
    html_path: Optional[Path] = None,
    project_root: Optional[Path] = None,
    seed: int = 1337,
    replay_frames: int = 180,
    fuzz_episodes: int = 8,
    fuzz_frames_per_episode: int = 160,
    reproducer_out: Optional[Path] = None,
    timeout_sec: int = 30,
) -> Dict[str, Any]:
    node_bin = shutil.which("node") or "/opt/homebrew/bin/node"
    if not os.path.exists(node_bin):
        return {
            "probed": False,
            "determinism_ok": False,
            "fuzz_ok": False,
            "passed": False,
            "issues": ["NODE_BINARY_MISSING"],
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
            "determinism_ok": False,
            "fuzz_ok": False,
            "passed": False,
            "issues": ["SIM_CORE_NOT_FOUND"],
        }

    env = os.environ.copy()
    if eff_sim:
        env["LUDUS_SIM_JS"] = str(eff_sim.resolve())
    if eff_html:
        env["LUDUS_HTML_PATH"] = str(eff_html.resolve())
    env["LUDUS_REPLAY_SEED"] = str(seed)
    env["LUDUS_REPLAY_FRAMES"] = str(replay_frames)
    env["LUDUS_FUZZ_EPISODES"] = str(fuzz_episodes)
    env["LUDUS_FUZZ_FRAMES"] = str(fuzz_frames_per_episode)

    try:
        proc = subprocess.run(
            [node_bin, "-e", NODE_REPLAY_FUZZER_SCRIPT],
            env=env,
            capture_output=True,
            text=True,
            timeout=timeout_sec,
        )
        if not proc.stdout.strip():
            return {
                "probed": False,
                "determinism_ok": False,
                "fuzz_ok": False,
                "passed": False,
                "issues": [f"REPLAY_FUZZER_CRASHED(rc={proc.returncode}):{proc.stderr[:240]}"],
            }
        res = json.loads(proc.stdout.strip().splitlines()[-1])
        if res.get("minimal_reproducer") and reproducer_out:
            reproducer_out.parent.mkdir(parents=True, exist_ok=True)
            reproducer_out.write_text(json.dumps(res["minimal_reproducer"], ensure_ascii=False, indent=2), encoding="utf-8")
            res["minimal_reproducer_path"] = str(reproducer_out)
        return res
    except Exception as exc:
        return {
            "probed": False,
            "determinism_ok": False,
            "fuzz_ok": False,
            "passed": False,
            "issues": [f"REPLAY_FUZZER_EXCEPTION:{exc}"],
        }


def main() -> int:
    ap = argparse.ArgumentParser(description="LUDUS-HARNESS v4.3 Deterministic Replay SHA-256 & Delta-Debug Fuzzer")
    ap.add_argument("--sim-js", default="")
    ap.add_argument("--html", default="")
    ap.add_argument("--project-root", default="")
    ap.add_argument("--seed", type=int, default=1337)
    ap.add_argument("--replay-frames", type=int, default=180)
    ap.add_argument("--fuzz-episodes", type=int, default=8)
    ap.add_argument("--fuzz-frames", type=int, default=160)
    ap.add_argument("--reproducer-out", default="")
    ap.add_argument("--json-out", default="")
    args = ap.parse_args()

    res = run_deterministic_replay_and_fuzzer(
        sim_js=Path(args.sim_js) if args.sim_js else None,
        html_path=Path(args.html) if args.html else None,
        project_root=Path(args.project_root) if args.project_root else None,
        seed=args.seed,
        replay_frames=args.replay_frames,
        fuzz_episodes=args.fuzz_episodes,
        fuzz_frames_per_episode=args.fuzz_frames,
        reproducer_out=Path(args.reproducer_out) if args.reproducer_out else None,
    )
    out = json.dumps(res, ensure_ascii=False, indent=2)
    if args.json_out:
        Path(args.json_out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.json_out).write_text(out, encoding="utf-8")
    print(out)
    return 0 if res.get("passed") else 1


if __name__ == "__main__":
    raise SystemExit(main())
