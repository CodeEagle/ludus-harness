#!/usr/bin/env python3
"""
LUDUS-HARNESS v8.15 — Cross-Platform Portability & Previously Zero-Coverage Module Test Suite
(`verifiers/test_ludus_v815_portability_and_zero_cov.py`)

Covers:
  1. `fighting_2d_feel_probe.py` (`FG-V54-01`): full FG1-FG6 green pass + negative defect injections
     (slow LP startup, throw blocked by guard, missing corner pushback transfer) & missing file guard.
  2. `runtime/agx_tonemap_canvas_webgl.js` & `runtime/sprite_normal_rim_shader.js`: Node VM execution,
     highlight shoulder capping, Canvas2D mock calls, and WebGL2 `#version 300 es` shaders.
  3. `pairwise_visual_arena.py`: missing-screenshots guard, mocked `run_agy_cli_with_retry` pass
     when all A+B images are inspected via `read_file`, and strict block when any `read_file` is skipped.
  4. `foundry/blender_hd2d_cavern_foundry.py`: AST validation & mocked `bpy`/`bmesh`/`mathutils`
     import + `_parse_out_dir()` CLI argument parsing.
  5. `ludus_v4_gate.py` & `commercial_art_and_depth_gate.py`: CLI `--help` smoke test and isolated
     temp `--work-dir` default (no shared `/tmp/ludus_v42_gate`).
  6. `foundry/godot_headless_builder.py`: `resolve_godot_bin`, `GODOT_BIN`, `GODOT_WEB_TEMPLATE_ZIP`,
     Windows `APPDATA` template lookup, `_infer_template_godot_version`, and PCK v4 version propagation.
"""
from __future__ import annotations

import ast
import importlib.util
import json
import os
import struct
import subprocess
import sys
import tempfile
import types
import unittest
import zipfile
from pathlib import Path
from unittest import mock

from PIL import Image

VERIFIERS_DIR = Path(__file__).resolve().parent
DESIGN_V2_DIR = VERIFIERS_DIR.parent
FOUNDRY_DIR = DESIGN_V2_DIR / "foundry"
RUNTIME_DIR = DESIGN_V2_DIR / "runtime"

for _p in (VERIFIERS_DIR, FOUNDRY_DIR):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import commercial_art_and_depth_gate
import fighting_2d_feel_probe
import godot_headless_builder
import pairwise_visual_arena


def _write_sandbox_fighting_sim(
    out_path: Path,
    *,
    lp_startup: int = 3,
    throw_beats_block: bool = True,
    corner_pushback_transfer: bool = True,
) -> Path:
    """Writes a compact deterministic fighting `sim_core.js` satisfying FG1-FG6 (with injectable defects)."""
    js = f"""
'use strict';

const STAGE_W = 1280;
const STAGE_H = 720;
const GROUND_Y = 580;
const MIN_X = 90;
const MAX_X = 1170;
const THROW_BEATS_BLOCK = {str(throw_beats_block).lower()};
const CORNER_PUSHBACK_TRANSFER = {str(corner_pushback_transfer).lower()};

const MOVES = {{
  LP:     {{ name: 'LP',     startup: {int(lp_startup)}, active: 3, recovery: 6,  damage: 45,  height: 'mid',   range: 135, pushback: 18, hitstun: 14, cancelable: true }},
  HP:     {{ name: 'HP',     startup: 6, active: 4, recovery: 12, damage: 110, height: 'mid',   range: 175, pushback: 44, hitstun: 18, cancelable: false }},
  LOW_HP: {{ name: 'LOW_HP', startup: 6, active: 4, recovery: 12, damage: 95,  height: 'low',   range: 170, pushback: 36, hitstun: 16, cancelable: false }},
  THROW:  {{ name: 'THROW',  startup: 4, active: 2, recovery: 14, damage: 120, height: 'throw', range: 115, pushback: 30, hitstun: 20, isThrow: true, cancelable: false }},
  UPPER:  {{ name: 'UPPER',  startup: 3, active: 5, recovery: 14, damage: 130, height: 'mid',   range: 145, pushback: 40, hitstun: 22, cancelable: false }},
}};

function clamp(v, lo, hi) {{
  return Math.max(lo, Math.min(hi, v));
}}

function getHurtbox(f) {{
  return {{ x: f.x - 32, y: f.y - 140, w: 64, h: 140 }};
}}

function getActiveHitbox(f) {{
  if (!f.move) return null;
  if (f.moveFrame >= f.move.startup && f.moveFrame < f.move.startup + f.move.active) {{
    return {{
      x: f.facing > 0 ? f.x : f.x - f.move.range,
      y: f.y - 120,
      w: f.move.range,
      h: 90,
    }};
  }}
  return null;
}}

function overlaps(a, b) {{
  if (!a || !b) return false;
  return a.x < b.x + b.w && a.x + a.w > b.x && a.y < b.y + b.h && a.y + a.h > b.y;
}}

function makeFighter(id, x, facing) {{
  return {{
    id,
    x,
    y: GROUND_Y,
    facing,
    hp: 1000,
    move: null,
    moveFrame: 0,
    moveHit: false,
    hitstun: 0,
    invulnFrames: 0,
    canCancel: false,
    combo: 0,
    blockHoldFrames: 0,
    throwPressFrame: -99,
    motionStage: 0,
    motionTimer: 0,
  }};
}}

function createMatch(opts = {{}}) {{
  const state = {{
    seed: opts.seed || 1,
    aiEnabled: Boolean(opts.aiEnabled),
    frame: 0,
    phase: 'fighting',
    winnerId: null,
    p1: makeFighter('p1', 340, 1),
    p2: makeFighter('p2', 940, -1),
  }};

  function step(p1Raw, p2Raw) {{
    const events = [];
    if (state.phase === 'match_over') return events;
    state.frame += 1;

    const p1 = state.p1;
    const p2 = state.p2;
    const p1Inp = p1Raw || {{}};
    let p2Inp = p2Raw;
    if (state.aiEnabled && p2Inp === undefined) {{
      const dx = p2.x - p1.x;
      if (Math.abs(dx) > 130) {{
        p2Inp = {{ mx: dx > 0 ? -1 : 1 }};
      }} else if (!p2.move) {{
        p2Inp = {{ hp: true }};
      }} else {{
        p2Inp = {{}};
      }}
    }}
    p2Inp = p2Inp || {{}};

    if (!p1.move) p1.facing = p2.x >= p1.x ? 1 : -1;
    if (!p2.move) p2.facing = p1.x >= p2.x ? 1 : -1;

    const pairs = [
      [p1, p2, p1Inp],
      [p2, p1, p2Inp],
    ];

    for (const [f, opp, inp] of pairs) {{
      if (inp.throwBtn) f.throwPressFrame = state.frame;
      const holdingBack = inp.mx === -f.facing;
      f.blockHoldFrames = holdingBack ? f.blockHoldFrames + 1 : 0;

      if (f.motionTimer > 0) {{
        f.motionTimer -= 1;
        if (f.motionTimer === 0) f.motionStage = 0;
      }}
      let spawnedProj = false;
      if (inp.down && !inp.mx) {{
        f.motionStage = 1;
        f.motionTimer = 12;
      }} else if (inp.down && inp.mx === f.facing && f.motionStage >= 1) {{
        f.motionStage = 2;
        f.motionTimer = 12;
      }} else if (!inp.down && inp.mx === f.facing && inp.lp && f.motionStage === 2) {{
        f.motionStage = 0;
        f.motionTimer = 0;
        events.push({{ type: 'projectile_spawn', owner: f.id }});
        spawnedProj = true;
      }}

      let dashedThisFrame = false;
      if (inp.dash && inp.mx === -f.facing && !f.move && f.hitstun === 0) {{
        f.x = clamp(f.x + inp.mx * 32, MIN_X, MAX_X);
        f.invulnFrames = 8;
        dashedThisFrame = true;
      }}
      if (!dashedThisFrame && f.invulnFrames > 0) {{
        f.invulnFrames -= 1;
      }}

      if (f.hitstun > 0) {{
        f.hitstun -= 1;
        if (f.hitstun === 0) opp.combo = 0;
      }}

      if (!spawnedProj && !dashedThisFrame) {{
        if (f.move && f.canCancel && inp.upper) {{
          f.move = MOVES.UPPER;
          f.moveFrame = 0;
          f.moveHit = false;
          f.canCancel = false;
        }} else if (!f.move && f.hitstun === 0) {{
          if (inp.throwBtn) {{
            f.move = MOVES.THROW;
            f.moveFrame = 0;
            f.moveHit = false;
            f.canCancel = false;
          }} else if (inp.upper) {{
            f.move = MOVES.UPPER;
            f.moveFrame = 0;
            f.moveHit = false;
            f.canCancel = false;
          }} else if (inp.down && inp.hp) {{
            f.move = MOVES.LOW_HP;
            f.moveFrame = 0;
            f.moveHit = false;
            f.canCancel = false;
          }} else if (inp.hp) {{
            f.move = MOVES.HP;
            f.moveFrame = 0;
            f.moveHit = false;
            f.canCancel = false;
          }} else if (inp.lp) {{
            f.move = MOVES.LP;
            f.moveFrame = 0;
            f.moveHit = false;
            f.canCancel = false;
          }} else if (inp.mx) {{
            f.x = clamp(f.x + inp.mx * 3, MIN_X, MAX_X);
          }}
        }}
      }}
    }}

    const combatPairs = [
      [p1, p2, p2Inp],
      [p2, p1, p1Inp],
    ];
    for (const [atk, def, defInp] of combatPairs) {{
      if (!atk.move) continue;
      atk.moveFrame += 1;
      const hb = getActiveHitbox(atk);
      if (hb && !atk.moveHit && def.invulnFrames === 0 && overlaps(hb, getHurtbox(def))) {{
        atk.moveHit = true;
        if (atk.move.isThrow) {{
          if (Math.abs(state.frame - def.throwPressFrame) <= 6) {{
            events.push({{ type: 'throw_tech', attacker: atk.id }});
          }} else if (!THROW_BEATS_BLOCK && def.blockHoldFrames > 0) {{
            events.push({{ type: 'hit_blocked', attacker: atk.id, isThrow: true }});
          }} else {{
            const prevStun = def.hitstun;
            def.hp = Math.max(0, def.hp - atk.move.damage);
            def.hitstun = atk.move.hitstun;
            atk.combo = prevStun > 0 ? atk.combo + 1 : 1;
            events.push({{ type: 'hit_confirm', attacker: atk.id, isThrow: true, combo: atk.combo }});
          }}
        }} else {{
          const holdingBack = defInp.mx === -def.facing;
          const crouching = Boolean(defInp.down);
          const blocked = holdingBack && (atk.move.height !== 'low' || crouching);
          if (blocked) {{
            if (def.blockHoldFrames > 0 && def.blockHoldFrames <= 3) {{
              events.push({{ type: 'hit_parried', attacker: atk.id }});
            }} else {{
              events.push({{ type: 'hit_blocked', attacker: atk.id }});
            }}
            const desiredDefX = def.x + atk.facing * atk.move.pushback;
            const clampedDefX = clamp(desiredDefX, MIN_X, MAX_X);
            const overflow = Math.abs(desiredDefX - clampedDefX);
            def.x = clampedDefX;
            if (CORNER_PUSHBACK_TRANSFER && overflow > 0) {{
              atk.x = clamp(atk.x - atk.facing * overflow, MIN_X, MAX_X);
            }}
          }} else {{
            const prevStun = def.hitstun;
            def.hp = Math.max(0, def.hp - atk.move.damage);
            def.hitstun = atk.move.hitstun;
            atk.combo = prevStun > 0 ? atk.combo + 1 : 1;
            if (atk.move.cancelable) atk.canCancel = true;
            events.push({{ type: 'hit_confirm', attacker: atk.id, isThrow: false, combo: atk.combo }});
          }}
        }}
      }}
      const totalFrames = atk.move.startup + atk.move.active + atk.move.recovery;
      if (atk.moveFrame >= totalFrames) {{
        atk.move = null;
        atk.moveFrame = 0;
        atk.moveHit = false;
        atk.canCancel = false;
      }}
    }}

    if (p1.hp <= 0) {{
      state.phase = 'match_over';
      state.winnerId = 'p2';
    }} else if (p2.hp <= 0) {{
      state.phase = 'match_over';
      state.winnerId = 'p1';
    }}
    return events;
  }}

  return {{
    step,
    getState: () => state,
  }};
}}

module.exports = {{
  STAGE_W,
  STAGE_H,
  GROUND_Y,
  MOVES,
  createMatch,
  getHurtbox,
  getActiveHitbox,
}};
"""
    out_path.write_text(js, encoding="utf-8")
    return out_path


class TestFighting2DFeelProbe(unittest.TestCase):
    def test_sandbox_sim_passes_all_six_probes(self) -> None:
        with tempfile.TemporaryDirectory(prefix="ludus_fg_pass_") as td:
            sim_js = _write_sandbox_fighting_sim(Path(td) / "sim_core.js")
            res = fighting_2d_feel_probe.run_fighting_2d_feel_probe(sim_js)
            self.assertTrue(res["fighting_feel_ok"], f"Expected all 6 probes to pass: {res}")
            expected_probes = {
                "FG1_LIGHT_STARTUP_AND_NO_WHIFF_HITSTOP",
                "FG2_RPS_TRIANGULARITY_AND_HIGH_LOW",
                "FG3_SPECIAL_CANCEL_TRUE_COMBO",
                "FG4_CORNER_PUSHBACK_TRANSFER",
                "FG5_PARRY_THROW_TECH_AND_MOTION_INPUT",
                "FG6_IDLE_LOSES_SOLVABILITY",
            }
            self.assertEqual(set(res["probes"].keys()), expected_probes)
            for pid in expected_probes:
                self.assertTrue(res["probes"][pid]["ok"], f"Probe {pid} failed: {res['probes'][pid]}")

    def test_defect_slow_lp_startup_fails_fg1(self) -> None:
        with tempfile.TemporaryDirectory(prefix="ludus_fg_fg1_") as td:
            sim_js = _write_sandbox_fighting_sim(Path(td) / "sim_core.js", lp_startup=8)
            res = fighting_2d_feel_probe.run_fighting_2d_feel_probe(sim_js)
            self.assertFalse(res["fighting_feel_ok"])
            self.assertFalse(res["probes"]["FG1_LIGHT_STARTUP_AND_NO_WHIFF_HITSTOP"]["ok"])

    def test_defect_throw_blocked_fails_fg2(self) -> None:
        with tempfile.TemporaryDirectory(prefix="ludus_fg_fg2_") as td:
            sim_js = _write_sandbox_fighting_sim(Path(td) / "sim_core.js", throw_beats_block=False)
            res = fighting_2d_feel_probe.run_fighting_2d_feel_probe(sim_js)
            self.assertFalse(res["fighting_feel_ok"])
            self.assertFalse(res["probes"]["FG2_RPS_TRIANGULARITY_AND_HIGH_LOW"]["ok"])

    def test_defect_no_corner_pushback_transfer_fails_fg4(self) -> None:
        with tempfile.TemporaryDirectory(prefix="ludus_fg_fg4_") as td:
            sim_js = _write_sandbox_fighting_sim(Path(td) / "sim_core.js", corner_pushback_transfer=False)
            res = fighting_2d_feel_probe.run_fighting_2d_feel_probe(sim_js)
            self.assertFalse(res["fighting_feel_ok"])
            self.assertFalse(res["probes"]["FG4_CORNER_PUSHBACK_TRANSFER"]["ok"])

    def test_missing_sim_file_returns_failure(self) -> None:
        res = fighting_2d_feel_probe.run_fighting_2d_feel_probe(Path("/nonexistent/sim_core.js"))
        self.assertFalse(res["fighting_feel_ok"])
        self.assertTrue(any("MISSING_SIM_CORE" in iss for iss in res["issues"]))


class TestRuntimeLookDevJSKits(unittest.TestCase):
    def test_agx_tonemap_and_sprite_normal_rim_shader_in_node_vm(self) -> None:
        agx_path = RUNTIME_DIR / "agx_tonemap_canvas_webgl.js"
        rim_path = RUNTIME_DIR / "sprite_normal_rim_shader.js"
        self.assertTrue(agx_path.is_file())
        self.assertTrue(rim_path.is_file())

        node_script = f"""
        const fs = require('node:fs');
        const vm = require('node:vm');

        const sandbox = {{ Math, console }};
        sandbox.globalThis = sandbox;
        sandbox.window = sandbox;
        vm.createContext(sandbox);

        vm.runInContext(fs.readFileSync({json.dumps(str(agx_path))}, 'utf8'), sandbox);
        vm.runInContext(fs.readFileSync({json.dumps(str(rim_path))}, 'utf8'), sandbox);

        const agx = sandbox.LudusAgxLookDev;
        const rim = sandbox.LudusSpriteRimLighting || sandbox.LudusSpriteRimLookDev;
        if (!agx) throw new Error('LudusAgxLookDev not attached to sandbox');
        if (!rim) throw new Error('LudusSpriteRimLighting not attached to sandbox');

        const whiteMapped = agx.agxTonemapPixel(255, 255, 255);

        const calls = [];
        const makeGrad = () => ({{
          stops: [],
          addColorStop(pos, col) {{ this.stops.push([pos, col]); }},
        }});
        const mockCtx = {{
          fillStyle: null,
          globalCompositeOperation: 'source-over',
          save() {{ calls.push('save'); }},
          restore() {{ calls.push('restore'); }},
          createRadialGradient() {{ calls.push('createRadialGradient'); return makeGrad(); }},
          createLinearGradient() {{ calls.push('createLinearGradient'); return makeGrad(); }},
          fillRect(x, y, w, h) {{ calls.push('fillRect:' + w + 'x' + h); }},
          beginPath() {{ calls.push('beginPath'); }},
          ellipse() {{ calls.push('ellipse'); }},
          fill() {{ calls.push('fill'); }},
        }};

        agx.applySubtleAtmosphericGrade(mockCtx, 640, 360);
        const agxCallCount = calls.length;
        rim.drawContactAOShadow(mockCtx, 120, 240, 48, 0);

        console.log(JSON.stringify({{
          whiteMapped,
          agxShaderHas300: String(agx.AGX_WEBGL2_FRAGMENT_SHADER || '').includes('#version 300 es'),
          rimShaderHas300: String(rim.SPRITE_RIM_WEBGL2_FRAGMENT_SHADER || '').includes('#version 300 es'),
          agxCalls: calls.slice(0, agxCallCount),
          rimCalls: calls.slice(agxCallCount),
        }}));
        """
        proc = subprocess.run(["node", "-e", node_script], capture_output=True, text=True, check=False)
        self.assertEqual(proc.returncode, 0, f"Node execution failed: {proc.stderr}")
        data = json.loads(proc.stdout.strip().splitlines()[-1])

        self.assertEqual(len(data["whiteMapped"]), 3)
        for ch in data["whiteMapped"]:
            self.assertIsInstance(ch, (int, float))
            self.assertGreaterEqual(ch, 0)
            self.assertLessEqual(ch, 245)
        self.assertTrue(data["agxShaderHas300"])
        self.assertTrue(data["rimShaderHas300"])
        self.assertIn("createRadialGradient", data["agxCalls"])
        self.assertIn("createLinearGradient", data["agxCalls"])
        self.assertIn("fillRect:640x360", data["agxCalls"])
        self.assertIn("ellipse", data["rimCalls"])
        self.assertIn("fill", data["rimCalls"])


class TestPairwiseVisualArena(unittest.TestCase):
    @staticmethod
    def _make_dummy_png(path: Path, color: tuple[int, int, int]) -> Path:
        Image.new("RGB", (64, 64), color).save(path)
        return path

    @staticmethod
    def _make_b_wins_payload() -> dict:
        return {
            "overall_winner": "B",
            "baseline_a_score_10": 6.8,
            "candidate_b_score_10": 8.9,
            "dimensions": {
                "style_and_material_coherence": {"winner": "B", "evidence": "Unified PBR shading"},
                "vfx_and_lighting_punch": {"winner": "B", "evidence": "Crisp additive glow"},
                "title_lockup_and_composition": {"winner": "B", "evidence": "Balanced focal composition"},
                "hud_genre_authenticity": {"winner": "B", "evidence": "Diegetic metallic frame"},
                "figure_ground_readability": {"winner": "B", "evidence": "Strong hero/bg value separation"},
            },
            "summary": "Build B cleanly outperforms Baseline A across all 5 axes.",
            "targeted_rebake_tickets": [],
        }

    def test_missing_screenshots_guard(self) -> None:
        res = pairwise_visual_arena.run_pairwise_visual_arena([], [])
        self.assertFalse(res["invoked"])
        self.assertFalse(res["passed"])
        self.assertEqual(res["error"], "need_both_baseline_a_and_candidate_b_screenshots")

    def test_stream_json_all_read_passes_and_skipped_read_blocks(self) -> None:
        with tempfile.TemporaryDirectory(prefix="ludus_arena_") as td:
            td_p = Path(td)
            a1 = self._make_dummy_png(td_p / "a1.png", (40, 40, 60))
            b1 = self._make_dummy_png(td_p / "b1.png", (60, 120, 180))
            payload_str = json.dumps(self._make_b_wins_payload())

            full_stream = "\n".join(
                [
                    json.dumps({"type": "tool_use", "name": "read_file", "input": {"Path": str(a1.resolve())}}),
                    json.dumps({"type": "tool_use", "name": "read_file", "input": {"Path": str(b1.resolve())}}),
                    json.dumps({"type": "result", "result": payload_str}),
                ]
            )
            fake_proc_ok = subprocess.CompletedProcess(args=["agy"], returncode=0, stdout=full_stream, stderr="")

            with mock.patch.object(pairwise_visual_arena.shutil, "which", return_value=sys.executable), \
                 mock.patch.object(pairwise_visual_arena, "run_agy_cli_with_retry", return_value=fake_proc_ok):
                res_ok = pairwise_visual_arena.run_pairwise_visual_arena([a1], [b1])
                self.assertTrue(res_ok["invoked"])
                self.assertTrue(res_ok["passed"], f"Expected pass when all shots read: {res_ok}")
                self.assertEqual(res_ok["overall_winner"], "B")
                self.assertEqual(res_ok["images_actually_read"], 2)
                self.assertEqual(res_ok["images_expected"], 2)

            skipped_stream = "\n".join(
                [
                    json.dumps({"type": "tool_use", "name": "read_file", "input": {"Path": str(a1.resolve())}}),
                    json.dumps({"type": "result", "result": payload_str}),
                ]
            )
            fake_proc_skip = subprocess.CompletedProcess(args=["agy"], returncode=0, stdout=skipped_stream, stderr="")

            with mock.patch.object(pairwise_visual_arena.shutil, "which", return_value=sys.executable), \
                 mock.patch.object(pairwise_visual_arena, "run_agy_cli_with_retry", return_value=fake_proc_skip):
                res_blocked = pairwise_visual_arena.run_pairwise_visual_arena([a1], [b1])
                self.assertTrue(res_blocked["invoked"])
                self.assertFalse(res_blocked["passed"])
                self.assertEqual(res_blocked["images_actually_read"], 1)
                self.assertEqual(res_blocked["images_expected"], 2)


class TestBlenderCavernFoundry(unittest.TestCase):
    def test_ast_and_mocked_bpy_parse_out_dir(self) -> None:
        foundry_path = FOUNDRY_DIR / "blender_hd2d_cavern_foundry.py"
        src = foundry_path.read_text(encoding="utf-8")
        tree = ast.parse(src, filename=str(foundry_path))
        fn_names = {node.name for node in ast.walk(tree) if isinstance(node, ast.FunctionDef)}
        self.assertIn("_parse_out_dir", fn_names)

        fake_bpy = types.ModuleType("bpy")
        fake_bpy.types = types.SimpleNamespace(Image=object, Material=object, Object=object)
        fake_bmesh = types.ModuleType("bmesh")
        fake_mathutils = types.ModuleType("mathutils")
        fake_mathutils.Vector = lambda v: v
        fake_mathutils.noise = types.SimpleNamespace(fractal=lambda *a, **k: 0.0, noise=lambda *a, **k: 0.0)

        with mock.patch.dict(sys.modules, {"bpy": fake_bpy, "bmesh": fake_bmesh, "mathutils": fake_mathutils}):
            spec = importlib.util.spec_from_file_location("blender_hd2d_cavern_foundry_testmod", foundry_path)
            assert spec is not None and spec.loader is not None
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)

            with mock.patch.object(sys, "argv", ["blender", "--background", "--python", "script.py", "--", "--out-dir", "/some/path"]):
                self.assertEqual(mod._parse_out_dir(), Path("/some/path").resolve())

            with mock.patch.object(sys, "argv", ["blender", "--", "/another/dir"]):
                self.assertEqual(mod._parse_out_dir(), Path("/another/dir").resolve())

            with mock.patch.object(sys, "argv", ["blender"]):
                self.assertEqual(mod._parse_out_dir(), Path.cwd())


class TestLudusV4GateCLI(unittest.TestCase):
    def test_ludus_v4_gate_help_exits_zero(self) -> None:
        gate_py = VERIFIERS_DIR / "ludus_v4_gate.py"
        proc = subprocess.run(
            [sys.executable, str(gate_py), "--help"],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("usage:", proc.stdout.lower())
        self.assertIn("--work-dir", proc.stdout)

    def test_commercial_gate_work_dir_defaults_empty_for_temp_isolation(self) -> None:
        parser = commercial_art_and_depth_gate.build_arg_parser()
        ns = parser.parse_args([])
        self.assertEqual(ns.work_dir, "")


class TestGodotHeadlessBuilderPortability(unittest.TestCase):
    def test_resolve_godot_bin_explicit_and_env(self) -> None:
        self.assertEqual(godot_headless_builder.resolve_godot_bin("custom/godot"), "custom/godot")
        with mock.patch.dict(os.environ, {"GODOT_BIN": "/env/bin/godot4"}, clear=False):
            self.assertEqual(godot_headless_builder.resolve_godot_bin(None), "/env/bin/godot4")
            self.assertEqual(godot_headless_builder.resolve_godot_bin("auto"), "/env/bin/godot4")

    def test_find_web_template_zip_env_and_appdata(self) -> None:
        with tempfile.TemporaryDirectory(prefix="ludus_tpl_") as td:
            td_p = Path(td)
            env_zip = td_p / "4.3.stable" / "web_nothreads_release.zip"
            env_zip.parent.mkdir(parents=True, exist_ok=True)
            env_zip.write_bytes(b"PK\x05\x06" + b"\x00" * 18)

            with mock.patch.dict(os.environ, {"GODOT_WEB_TEMPLATE_ZIP": str(env_zip)}, clear=False):
                self.assertEqual(godot_headless_builder._find_web_template_zip(), env_zip)

            win_appdata = td_p / "WinAppData"
            win_zip = win_appdata / "Godot" / "export_templates" / "4.4.1.stable" / "web_nothreads_release.zip"
            win_zip.parent.mkdir(parents=True, exist_ok=True)
            win_zip.write_bytes(b"PK\x05\x06" + b"\x00" * 18)

            empty_home = td_p / "EmptyHome"
            empty_home.mkdir()
            with mock.patch.dict(os.environ, {"GODOT_WEB_TEMPLATE_ZIP": "", "APPDATA": str(win_appdata)}, clear=False), \
                 mock.patch.object(Path, "home", return_value=empty_home):
                self.assertEqual(godot_headless_builder._find_web_template_zip(), win_zip)

    def test_infer_template_godot_version(self) -> None:
        self.assertEqual(
            godot_headless_builder._infer_template_godot_version(Path("/tpl/4.3.stable/web_nothreads_release.zip")),
            (4, 3, 0),
        )
        self.assertEqual(
            godot_headless_builder._infer_template_godot_version(Path("/tpl/4.4.1.stable/web_nothreads_release.zip")),
            (4, 4, 1),
        )
        self.assertEqual(
            godot_headless_builder._infer_template_godot_version(Path("/tpl/4.8.rc1/web_nothreads_release.zip")),
            (4, 8, 0),
        )
        self.assertEqual(
            godot_headless_builder._infer_template_godot_version(Path("/tpl/custom_unknown/web.zip")),
            (4, 8, 0),
        )
        self.assertEqual(godot_headless_builder._infer_template_godot_version(None), (4, 8, 0))

    def test_export_web_build_propagates_inferred_version_to_pck_v4(self) -> None:
        with tempfile.TemporaryDirectory(prefix="ludus_webexp_") as td:
            td_p = Path(td)
            godot_dir = td_p / "godot_project"
            godot_dir.mkdir()
            (godot_dir / "project.godot").write_text('[application]\nconfig/name="PortTest"\n', encoding="utf-8")

            tpl_zip = td_p / "4.3.stable" / "web_nothreads_release.zip"
            tpl_zip.parent.mkdir(parents=True, exist_ok=True)
            html_stub = (
                "<!doctype html><html><head><title>$GODOT_PROJECT_NAME</title>$GODOT_HEAD_INCLUDE</head>"
                "<body><canvas id='canvas'></canvas><script src='$GODOT_URL'></script>"
                "<script>const cfg = $GODOT_CONFIG; const th = $GODOT_THREADS_ENABLED;</script>"
                "<div style='background:$GODOT_SPLASH_COLOR' class='$GODOT_SPLASH_CLASSES'>"
                "<img src='$GODOT_SPLASH'/></div></body></html>"
            )
            with zipfile.ZipFile(tpl_zip, "w") as zf:
                zf.writestr("godot.html", html_stub)
                zf.writestr("godot.js", "console.log('godot');")
                zf.writestr("godot.wasm", b"\x00asm\x01\x00\x00\x00")

            dist_web = td_p / "dist_web"
            res = godot_headless_builder.export_web_build(godot_dir, dist_web, template_zip=tpl_zip)
            self.assertGreater(res["pck_bytes"], 112)

            pck_header = (dist_web / "index.pck").read_bytes()[:20]
            magic, fmt_ver, maj, min_v, patch = struct.unpack("<4sIIII", pck_header)
            self.assertEqual(magic, b"GDPC")
            self.assertEqual(fmt_ver, 4)
            self.assertEqual((maj, min_v, patch), (4, 3, 0))


if __name__ == "__main__":
    unittest.main()
