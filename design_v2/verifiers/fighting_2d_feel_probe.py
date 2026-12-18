#!/usr/bin/env python3
"""
LUDUS-HARNESS v5.4 — 2D Fighting Game Deterministic Live Frame-Data & RPS Causal Probe
(`verifiers/fighting_2d_feel_probe.py`, Gate ID: `FG-V54-01`)

Distilled from our 13-book corpus (Swink, Cooper, Williams, Sylvester, Anthropy & Clark, Hodent)
and our iterative `v0.1 -> v0.4` Street Fighter / KOF Master Lab:
Runs 6 live headless Node.js causal proofs against any `sim_core.js` exposing `createMatch()` + `MOVES`:
  - FG1: Light Attack Startup <= 4f (Swink <= 66ms) & Whiff triggers ZERO hit_confirm/hitstop (Cooper)
  - FG2: 4-Way RPS Triangularity (Stand Block beats Mid/HP, Throw beats Block, Low beats Stand Block, Crouch Block beats Low)
  - FG3: Special Cancel True Combo (LP on hit cancels into Special for >= 2-hit combo)
  - FG4: Corner Pushback Transfer (cornered defender transfers pushback back to attacker, zero off-stage clip)
  - FG5: Yomi Counterplay (Just-Guard Parry, Throw Tech, Classic 236 Motion Input, Frame-1 Backdash i-frames)
  - FG6: Non-Degenerate Solvability (Idle P1 loses to AI in < 2500 frames)
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict


def run_fighting_2d_feel_probe(sim_js_path: Path) -> Dict[str, Any]:
    sim_path = sim_js_path.resolve()
    if not sim_path.is_file():
        return {"fighting_feel_ok": False, "issues": [f"MISSING_SIM_CORE: {sim_path}"], "probes": {}}

    node_code = f"""
    const Sim = require({json.dumps(str(sim_path))});
    const probes = {{}};
    const issues = [];

    function fail(id, reason) {{
      probes[id] = {{ ok: false, reason }};
      issues.push(id + ': ' + reason);
    }}
    function pass(id, detail) {{
      probes[id] = Object.assign({{ ok: true }}, detail || {{}});
    }}

    const stageW = Number(Sim.STAGE_W || 1280);
    const midX = Math.round(stageW * 0.5);
    const rightCornerX = Math.round(stageW * 0.905);
    const rightBoundMax = Math.round(stageW * 0.93);
    const getLightMove = () => {{
      if (!Sim.MOVES) return null;
      return Sim.MOVES.LP || Sim.MOVES.lp || Sim.MOVES.light || Sim.MOVES.LIGHT || Object.values(Sim.MOVES).find(m => m && m.startup <= 4) || null;
    }};

    // FG1: Light Startup <= 4f & Zero Whiff Hitstop
    try {{
      const m = Sim.createMatch({{ seed: 1, aiEnabled: false, skipIntro: true }});
      let whiffHit = false;
      for (let i = 0; i < 18; i++) {{
        const evs = m.step(i === 0 ? {{ lp: true }} : {{}}, {{}});
        if (evs.some(e => e.type === 'hit_confirm' || e.type === 'hit_blocked')) whiffHit = true;
      }}
      const lm = getLightMove();
      const startup = lm ? lm.startup : 99;
      if (startup <= 4 && !whiffHit) pass('FG1_LIGHT_STARTUP_AND_NO_WHIFF_HITSTOP', {{ startup }});
      else fail('FG1_LIGHT_STARTUP_AND_NO_WHIFF_HITSTOP', `startup=${{startup}}, whiffHit=${{whiffHit}}`);
    }} catch (e) {{ fail('FG1_LIGHT_STARTUP_AND_NO_WHIFF_HITSTOP', String(e)); }}

    // FG2: 4-Way RPS Triangularity
    try {{
      const runCase = (p1x, p2x, p1Inp, p2Inp) => {{
        const m = Sim.createMatch({{ seed: 2, aiEnabled: false, skipIntro: true }});
        m.getState().p1.x = p1x; m.getState().p2.x = p2x;
        const all = [];
        for (let i = 0; i < 24; i++) all.push(...m.step(i === 0 ? p1Inp : {{}}, p2Inp));
        return all;
      }};
      const blockedHP = runCase(540, 670, {{ hp: true }}, {{ mx: 1 }}).some(e => e.type === 'hit_blocked' || e.type === 'hit_parried');
      const throwBeatBlock = runCase(560, 650, {{ throwBtn: true }}, {{ mx: 1 }}).some(e => e.type === 'hit_confirm' && e.isThrow);
      const lowBeatStand = runCase(540, 665, {{ down: true, hp: true }}, {{ mx: 1 }}).some(e => e.type === 'hit_confirm');
      const crouchBlockedLow = runCase(540, 665, {{ down: true, hp: true }}, {{ mx: 1, down: true }}).some(e => e.type === 'hit_blocked' || e.type === 'hit_parried');
      if (blockedHP && throwBeatBlock && lowBeatStand && crouchBlockedLow) {{
        pass('FG2_RPS_TRIANGULARITY_AND_HIGH_LOW', {{ blockedHP, throwBeatBlock, lowBeatStand, crouchBlockedLow }});
      }} else {{
        fail('FG2_RPS_TRIANGULARITY_AND_HIGH_LOW', JSON.stringify({{ blockedHP, throwBeatBlock, lowBeatStand, crouchBlockedLow }}));
      }}
    }} catch (e) {{ fail('FG2_RPS_TRIANGULARITY_AND_HIGH_LOW', String(e)); }}

    // FG3: Special Cancel True Combo (>= 2 hits)
    try {{
      const m = Sim.createMatch({{ seed: 3, aiEnabled: false, skipIntro: true }});
      m.getState().p1.x = 550; m.getState().p2.x = 655;
      let maxCombo = 0;
      for (let i = 0; i < 36; i++) {{
        const inp = i === 0 ? {{ lp: true }} : (i === 5 ? {{ upper: true }} : {{}});
        const evs = m.step(inp, {{}});
        for (const e of evs) if (e.type === 'hit_confirm') maxCombo = Math.max(maxCombo, e.combo || 0);
      }}
      if (maxCombo >= 2) pass('FG3_SPECIAL_CANCEL_TRUE_COMBO', {{ maxCombo }});
      else fail('FG3_SPECIAL_CANCEL_TRUE_COMBO', `maxCombo=${{maxCombo}}`);
    }} catch (e) {{ fail('FG3_SPECIAL_CANCEL_TRUE_COMBO', String(e)); }}

    // FG4: Corner Pushback Transfer (stage-width proportional, never hardcoded to 1280px!)
    try {{
      const m = Sim.createMatch({{ seed: 4, aiEnabled: false, skipIntro: true }});
      m.getState().p2.x = rightCornerX; m.getState().p1.x = rightCornerX - Math.round(stageW * 0.092);
      const startX = m.getState().p1.x;
      for (let i = 0; i < 20; i++) m.step(i === 0 ? {{ hp: true }} : {{}}, {{ mx: 1 }});
      const pushedBack = m.getState().p1.x < startX;
      const inBounds = m.getState().p2.x <= rightBoundMax;
      if (pushedBack && inBounds) pass('FG4_CORNER_PUSHBACK_TRANSFER', {{ deltaP1X: m.getState().p1.x - startX }});
      else fail('FG4_CORNER_PUSHBACK_TRANSFER', `pushedBack=${{pushedBack}}, p2X=${{m.getState().p2.x}}, max=${{rightBoundMax}}`);
    }} catch (e) {{ fail('FG4_CORNER_PUSHBACK_TRANSFER', String(e)); }}

    // FG5: Yomi Counterplay (Parry, Throw Tech, 236 Motion, Frame-1 Backdash)
    try {{
      const mp = Sim.createMatch({{ seed: 5, aiEnabled: false, skipIntro: true }});
      mp.getState().p1.x = 540; mp.getState().p2.x = 670;
      let parried = false;
      for (let i = 0; i < 18; i++) {{
        const evs = mp.step(i === 0 ? {{ hp: true }} : {{}}, i >= 5 ? {{ mx: 1 }} : {{}});
        if (evs.some(e => e.type === 'hit_parried')) parried = true;
      }}
      const mt = Sim.createMatch({{ seed: 6, aiEnabled: false, skipIntro: true }});
      mt.getState().p1.x = 560; mt.getState().p2.x = 650;
      let teched = false;
      for (let i = 0; i < 16; i++) {{
        const evs = mt.step(i === 0 ? {{ throwBtn: true }} : {{}}, i === 2 ? {{ throwBtn: true }} : {{}});
        if (evs.some(e => e.type === 'throw_tech')) teched = true;
      }}
      const mm = Sim.createMatch({{ seed: 7, aiEnabled: false, skipIntro: true }});
      let motionWave = false;
      const seq = [{{ down: true }}, {{ down: true, mx: 1 }}, {{ mx: 1, lp: true }}];
      for (let i = 0; i < 20; i++) {{
        if (mm.step(seq[i] || {{}}, {{}}).some(e => e.type === 'projectile_spawn')) motionWave = true;
      }}
      const md = Sim.createMatch({{ seed: 8, aiEnabled: false, skipIntro: true }});
      const x0 = md.getState().p1.x;
      md.step({{ mx: -1, dash: true }}, {{}});
      const frame1Dash = md.getState().p1.x < x0 && md.getState().p1.invulnFrames >= 4;
      if (parried && teched && motionWave && frame1Dash) {{
        pass('FG5_PARRY_THROW_TECH_AND_MOTION_INPUT', {{ parried, teched, motionWave, frame1Dash }});
      }} else {{
        fail('FG5_PARRY_THROW_TECH_AND_MOTION_INPUT', JSON.stringify({{ parried, teched, motionWave, frame1Dash }}));
      }}
    }} catch (e) {{ fail('FG5_PARRY_THROW_TECH_AND_MOTION_INPUT', String(e)); }}

    // FG6: Idle P1 Loses in < 2500f
    try {{
      const mi = Sim.createMatch({{ seed: 10, aiEnabled: true, aiDifficulty: 'normal', skipIntro: true }});
      for (let i = 0; i < 2500 && mi.getState().phase !== 'match_over'; i++) mi.step({{}});
      const st = mi.getState();
      if (st.phase === 'match_over' && st.winnerId === 'p2') {{
        pass('FG6_IDLE_LOSES_SOLVABILITY', {{ frames: st.frame, winner: st.winnerId }});
      }} else {{
        fail('FG6_IDLE_LOSES_SOLVABILITY', `phase=${{st.phase}}, winner=${{st.winnerId}}, frames=${{st.frame}}`);
      }}
    }} catch (e) {{ fail('FG6_IDLE_LOSES_SOLVABILITY', String(e)); }}

    console.log(JSON.stringify({{ fighting_feel_ok: issues.length === 0, probes, issues }}));
    """

    proc = subprocess.run(["node", "-e", node_code], capture_output=True, text=True, check=False)
    if proc.returncode != 0:
        return {
            "fighting_feel_ok": False,
            "probes": {},
            "issues": [f"NODE_PROBE_CRASH: {proc.stderr.strip() or proc.stdout.strip()}"],
        }
    return json.loads(proc.stdout.strip().splitlines()[-1])


def main() -> int:
    ap = argparse.ArgumentParser(description="LUDUS-HARNESS v5.4 Fighting 2D Live Feel Probe")
    ap.add_argument("--sim-js", required=True, help="Path to fighting sim_core.js")
    args = ap.parse_args()
    res = run_fighting_2d_feel_probe(Path(args.sim_js))
    print(json.dumps(res, indent=2, ensure_ascii=False))
    return 0 if res.get("fighting_feel_ok") else 1


if __name__ == "__main__":
    sys.exit(main())
