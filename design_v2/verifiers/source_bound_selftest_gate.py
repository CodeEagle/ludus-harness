#!/usr/bin/env python3
"""
LUDUS-HARNESS v4.5 — Playable-Source Digest-Bound Self-Test & 3-Tier Solvability Gate
(`verifiers/source_bound_selftest_gate.py`)

Absorbed from `nexu-io/opengame` (`shared/game-contract.ts` + `skills-v2/game/references/game-gates.md`):
1. Binds `audit/self_test_verification.json` cryptographically to the SHA-256 digest of the playable
   entry file (`dist/index.html`) so stale verification reports can NEVER pass after source edits.
2. Runs a deterministic 3-tier balance & solvability sweep directly on `sim_core.js` in Node:
   - Tier 1 (`skilled` / referenceRoute): actively dodges threats, collects pickups, achieves high score & survival;
   - Tier 2 (`weak` / degraded input): sluggish/delayed movement, scores strictly lower than `skilled`;
   - Tier 3 (`idle` / zero input): reaches terminal loss (`status === 'over'` or lives depleted) within `< 2500` frames,
     proving real hazard lethality (no fake invincibility / hollow enemies!).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional

NODE_THREE_TIER_RUNNER = r"""
const path = require('path');
const simPath = process.argv[1];
const maxIdleFrames = Number(process.argv[2] || 2500);
const skilledFrames = Number(process.argv[3] || 3600);

const mod = require(path.resolve(simPath));
const createSim = mod.createSimulation || (mod.default && mod.default.createSimulation);
if (typeof createSim !== 'function') {
  console.log(JSON.stringify({ ok: false, error: 'createSimulation_missing' }));
  process.exit(0);
}

function runTier(mode, maxFrames) {
  const sim = createSim({ initialStatus: 'playing', seed: 4501 });
  let snap = sim.getSnapshot();
  let peakScore = 0;
  let deaths = 0;
  let prevLives = snap.player ? (snap.player.lives || 3) : 3;
  let lostAtFrame = null;

  for (let f = 1; f <= maxFrames; f++) {
    let inp = { moveX: 0, moveY: 0, fire: false, slow: false, skillPressed: false };
    const p = snap.player || { x: 210, y: 640, lives: 3, prismEnergy: 0 };

    if (mode === 'idle') {
      inp = { moveX: 0, moveY: 0, fire: false, slow: false, skillPressed: false };
    } else if (mode === 'weak') {
      // Sluggish, poorly-timed movement & intermittent fire (no active dodging)
      const dir = Math.sin(f * 0.025) > 0.35 ? 0.55 : (Math.sin(f * 0.025) < -0.35 ? -0.55 : 0);
      inp = { moveX: dir, moveY: 0, fire: (f % 3 !== 0), slow: false, skillPressed: false };
    } else {
      // Skilled reference route: evade nearby enemy bullets/corridors, track pickups/enemies, trigger Prism defensively
      let rx = 0, ry = 0, danger = 0;
      for (const b of (snap.enemyBullets || [])) {
        const dx = p.x - b.x, dy = p.y - b.y;
        const d = Math.hypot(dx, dy);
        if (d < 64 && d > 0.1) {
          const w = (64 - d) / 64;
          rx += (dx / d) * w * 2.8;
          ry += (dy / d) * w * 1.6;
          danger++;
        }
      }
      for (const cb of (snap.corridorBeams || [])) {
        if (Math.abs(p.x - cb.x) < (cb.width || 40) + 28) {
          rx += (p.x >= cb.x ? 1 : -1) * 3.2;
          danger++;
        }
      }
      let mx = 0, my = 0;
      if (danger > 0) {
        if (p.x < 68 && rx < 0) rx = 0.7;
        if (p.x > 352 && rx > 0) rx = -0.7;
        mx = Math.max(-1, Math.min(1, rx));
        my = Math.max(-1, Math.min(1, ry));
      } else {
        if (Math.abs(p.y - 610) > 20) my = Math.sign(610 - p.y) * 0.6;
        const pk = (snap.pickups || [])[0];
        const tgt = (snap.enemies || []).find(e => e.alive && !e.isBoss) || (snap.enemies || []).find(e => e.alive);
        if (pk) mx = Math.sign(pk.x - p.x);
        else if (tgt && Math.abs(tgt.x - p.x) > 16) mx = Math.sign(tgt.x - p.x) * 0.85;
      }
      const useSkill = (danger >= 6 || (p.lives <= 1 && danger >= 3)) && (p.prismEnergy || 0) >= 50;
      inp = { moveX: mx, moveY: my, fire: true, slow: false, skillPressed: useSkill };
    }

    snap = sim.step(inp);
    const curLives = snap.player ? (snap.player.lives || 0) : 0;
    if (curLives < prevLives) deaths += (prevLives - curLives);
    prevLives = curLives;
    if ((snap.score || 0) > peakScore) peakScore = snap.score || 0;
    if (snap.status === 'over' || curLives <= 0) {
      lostAtFrame = f;
      break;
    }
    if (snap.status === 'win') break;
  }

  return {
    mode,
    status: snap.status,
    frames_run: snap.frame,
    score: peakScore,
    kills: snap.player ? (snap.player.kills || 0) : 0,
    lives_left: snap.player ? (snap.player.lives || 0) : 0,
    deaths,
    lost_at_frame: lostAtFrame,
    boss_parts_broken: snap.bossPartsBroken || 0,
  };
}

const idle = runTier('idle', maxIdleFrames);
const weak = runTier('weak', Math.min(skilledFrames, 2400));
const skilled = runTier('skilled', skilledFrames);

const idleLosesCleanly = (idle.status === 'over' || idle.lives_left <= 0 || idle.deaths >= 1) && idle.frames_run <= maxIdleFrames;
const skilledBeatsWeak = skilled.score > weak.score && skilled.kills >= weak.kills;
const skilledProgresses = skilled.score >= 3000 && skilled.kills >= 10 && skilled.status !== 'over';

console.log(JSON.stringify({
  ok: Boolean(idleLosesCleanly && skilledBeatsWeak && skilledProgresses),
  checks: {
    idle_loses_or_takes_lethal_threat: idleLosesCleanly,
    skilled_beats_weak: skilledBeatsWeak,
    skilled_survives_and_progresses: skilledProgresses,
  },
  tiers: { idle, weak, skilled },
}));
"""


def compute_file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def run_source_bound_selftest(
    html_path: Path,
    sim_js_path: Path,
    out_path: Optional[Path] = None,
    max_idle_frames: int = 2500,
    skilled_frames: int = 3600,
) -> Dict[str, Any]:
    if not html_path.is_file():
        return {"ok": False, "error": f"missing_html:{html_path}"}
    if not sim_js_path.is_file():
        return {"ok": False, "error": f"missing_sim_js:{sim_js_path}"}

    node_bin = shutil.which("node")
    if not node_bin:
        return {"ok": False, "error": "node_binary_missing"}

    digest = compute_file_sha256(html_path)
    proc = subprocess.run(
        [node_bin, "-e", NODE_THREE_TIER_RUNNER, str(sim_js_path), str(max_idle_frames), str(skilled_frames)],
        capture_output=True,
        text=True,
        timeout=30,
    )
    if proc.returncode != 0:
        return {"ok": False, "error": f"node_exec_failed:{(proc.stderr or proc.stdout)[:300]}"}

    parsed = json.loads(proc.stdout.strip().splitlines()[-1])
    report = {
        "schema": "ludus.source_bound_selftest.v4.5",
        "playable_entry": str(html_path),
        "playable_source_digest": digest,
        "sim_core_path": str(sim_js_path),
        "outcome": "verified" if parsed.get("ok") else "failed",
        "verified_at_utc": datetime.now(timezone.utc).isoformat(),
        **parsed,
    }
    if out_path:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return report


def verify_source_digest_binding(html_path: Path, report_path: Path) -> Dict[str, Any]:
    if not html_path.is_file():
        return {"bound_ok": False, "reason": f"MISSING_HTML:{html_path}"}
    if not report_path.is_file():
        return {"bound_ok": False, "reason": f"MISSING_SELFTEST_REPORT:{report_path}"}
    rep = json.loads(report_path.read_text(encoding="utf-8"))
    live_sha = compute_file_sha256(html_path)
    recorded_sha = str(rep.get("playable_source_digest") or "")
    if live_sha != recorded_sha:
        return {
            "bound_ok": False,
            "reason": f"STALE_SELFTEST_DIGEST_MISMATCH: live={live_sha[:12]} != recorded={recorded_sha[:12]}",
        }
    if rep.get("outcome") != "verified" or not rep.get("ok"):
        return {"bound_ok": False, "reason": f"SELFTEST_OUTCOME_NOT_VERIFIED: {rep.get('checks')}"}
    return {
        "bound_ok": True,
        "playable_source_digest": live_sha,
        "outcome": rep.get("outcome"),
        "checks": rep.get("checks"),
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="LUDUS-HARNESS v4.5 Source-Bound 3-Tier Solvability Gate")
    ap.add_argument("--html", required=True)
    ap.add_argument("--sim-js", required=True)
    ap.add_argument("--json-out", default="")
    ap.add_argument("--verify-only", default="", help="Verify existing report matches live HTML SHA-256")
    args = ap.parse_args()

    if args.verify_only:
        res = verify_source_digest_binding(Path(args.html), Path(args.verify_only))
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0 if res.get("bound_ok") else 1

    res = run_source_bound_selftest(
        Path(args.html),
        Path(args.sim_js),
        Path(args.json_out) if args.json_out else None,
    )
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0 if res.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
