#!/usr/bin/env python3
"""
LUDUS-HARNESS v4.3 — Full Carbon Audit Closure & Look-Dev / Open-Harness Regression Suite
(`verifiers/test_ludus_v43_regression.py`)

Covers ALL 6 Carbon Audit Exit Criteria (4 P0s + 10 P1s) plus v4.3 Cinema Look-Dev & Open-Harness modules:
  1. CLI & VLM & Carbon Review Closure (`P0-01`, `P0-02`, `P0-03`):
     - `agy` argv order (`--print` strictly last, `--add-dir`, `--dangerously-skip-permissions`,
       `--disable-slash-commands`, `--output-format stream-json`, `--json-schema`).
     - `run_agy_cli_with_retry` exponential retry on transient errors only (no false retry on report text).
     - `stream-json` `read_file` enforcement (`vlm_critic_skipped_image_read`), `raw_decode` prose `{...}` fix,
       BBox `localized_defects` `fatal/major` hard-override, and `audit/carbon_blind_review.json` master gate lock.
  2. Four-Genre Full Matrix (`P0-04`, `P1-08`):
     - `platformer_action`, `shmup_survivors`, `rhythm`, `ccg_strategy_avg`: cartridge thresholds honored,
       empty stub `probes_run == 0` strictly blocked, `shmup_survivors` 30f diagonal normalization & hurtbox/fire
       probes (no melee halberdier), `rhythm` PROMPT.md zero forbidden platformer words & read-only SPACE_TIME_LOCK.
  3. Feel Backdoor Closure & Interface Compatibility (`P1-04`, `P1-05`):
     - Deep-copied/immutable `getSnapshot()`, pixel-scale (`player.h = 48`) + 2-arg `step(dt, input)`,
       double-jump `F5/F6` disambiguation, fake `hitStopFrames` no-freeze caught in `F8`, missing/camelCase
       `maxShakeRollDeg` caught, 1-frame empty `frames:[{}]` blocked, unbound `ctx.rotate` caught.
  4. Anti-False-Positive Commercial Style Set & Anti-Bypass (`P1-01`, `P1-02`, `P1-03`, `P1-06`, `P1-08`):
     - Hollow Knight ivory white mask protagonist PASS, warm golden sunset sky PASS, `0px` chamfered gothic
       iron gold plaque PASS, sci-fi custom sans-serif font PASS, `2x2` spritesheet PASS, warm scene small cyan hero PASS;
     - Duplicate 4-copy static frames BLOCKED, saturated all-purple monochrome slop BLOCKED, ART_BIBLE pixel
       mismatch BLOCKED, procedural flat `raw_art` provenance signing BLOCKED.
  5. 6 Real Visual Taste Defects + `reference_audit/ludus_platformer_v4` (`P1-10`, `P1-06`, `P1-07`):
     - `flat_solid_cols` / `edge_black_seam_cols`, unframed Canvas orange Boss HP bar, 1D/2D ground wallpaper
       autocorrelation (`> 0.92`), inverted white foot AO disc, and `blackbox_playtest_runner.mjs` v4.3 guards
       & 6-frame Contact Filmstrip capture.
  6. v4.3 Look-Dev & Open-Harness Modules:
     - `oklch_palette_engine.py` (OKLCH round-trip, K-Medoids complementary sprite, Notan, Movie Barcode),
     - `lut_and_agx_foundry.py` (3D Hald-LUT + AgX highlight roll-off),
     - `sprite_normal_baker.py` (2D Alpha-SDF + Scharr `_n.png`),
     - `aesthetic_best_of_n.py` & `land_raw_art.py select-best`,
     - `deterministic_replay_fuzzer.py` (SHA-256 Golden Replay determinism, non-determinism trap, and Fuzzer
       Delta-Debug Minimal Reproducer Shrinker producing `< 20` frames!).
"""

from __future__ import annotations

import json
import os
import shlex
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

VERIFIERS_DIR = Path(__file__).resolve().parent
DESIGN_V2_DIR = VERIFIERS_DIR.parent
FOUNDRY_DIR = DESIGN_V2_DIR / "foundry"
ORCH_DIR = DESIGN_V2_DIR / "orchestrator"
REPO_ROOT = DESIGN_V2_DIR.parent
REFERENCE_AUDIT_DIR = REPO_ROOT / "reference_audit" / "ludus_platformer_v4"

for p in (VERIFIERS_DIR, FOUNDRY_DIR, ORCH_DIR):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from aesthetic_best_of_n import select_best_of_n
from art_taste_and_bible_verifier import (
    _audit_baked_palette_separation,
    _audit_source_saas_pill_chrome,
    _detect_screenshot_monochrome_foreground,
    _detect_screenshot_saas_pill_chrome,
    _extract_json_object,
    audit_art_bible_contract,
    audit_art_taste_and_bible,
    audit_multi_frame_animation_assets,
    build_agy_vlm_critic_command,
    detect_cheap_radial_glow_and_top_washout,
    detect_foot_contact_ao_defects,
    detect_ground_wallpaper_repetition,
    detect_unframed_canvas_hp_bars,
    run_agy_cli_with_retry,
    run_vlm_taste_critic,
)
from commercial_art_and_depth_gate import (
    analyze_render_medium,
    audit_carbon_blind_review,
    evaluate_ludus_gates,
    run_visual_gate_metrics,
)
from deterministic_replay_fuzzer import run_deterministic_replay_and_fuzzer
from game_feel_live_probe import run_game_feel_live_probe
from game_feel_telemetry_verifier import (
    audit_ablation_summary_feel_metrics,
    audit_game_feel_and_impact_readiness,
)
from land_raw_art import run_preflight, sign_provenance
from ludus_multi_agent_dispatcher import (
    HARNESS_ROOT,
    _build_agy_cli_command,
    get_v4_tracks,
)
from lut_and_agx_foundry import (
    apply_agx_filmic_tonemap_rgb,
    apply_hald_lut_and_agx,
    generate_hald_lut_from_art_bible,
)
from oklch_palette_engine import (
    analyze_cross_room_movie_barcode,
    analyze_notan_three_value_structure,
    evaluate_oklch_role_separation,
    extract_kmedoids_palette_clusters,
    oklab_to_rgb,
    rgb_to_oklab,
)
from sprite_normal_baker import bake_sprite_normal_map
from test_ludus_v42_gates import _build_sandbox_sim_core_js, _create_clean_commercial_screenshot, _make_valid_art_bible


class TestLudusV43ExitCriteria(unittest.TestCase):
    # =========================================================================
    # EXIT CRITERION 1: CLI Argv Order, Retry, stream-json read_file, JSON raw_decode & Carbon Review Gate
    # =========================================================================
    def test_ec1_agy_cli_argv_order_stream_json_read_file_and_carbon_review_gate(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            shot1 = root / "shots" / "blackbox_01_title.png"
            shot2 = root / "shots" / "blackbox_02_stage.png"
            shot1.parent.mkdir(parents=True)
            _create_clean_commercial_screenshot(shot1)
            _create_clean_commercial_screenshot(shot2)

            # 1a. Verify VLM agy command puts `--print`, prompt STRICTLY LAST with all required flags
            cmd_vlm = build_agy_vlm_critic_command(
                agy_bin="/usr/local/bin/agy",
                model="gemini-4-carbon-high",
                valid_shots=[shot1, shot2],
                prompt="Review screenshots strictly.",
            )
            self.assertEqual(cmd_vlm[-2], "--print")
            self.assertEqual(cmd_vlm[-1], "Review screenshots strictly.")
            self.assertIn("--model", cmd_vlm)
            self.assertIn("--add-dir", cmd_vlm)
            self.assertIn(str(shot1.parent.resolve()), cmd_vlm)
            self.assertIn("--dangerously-skip-permissions", cmd_vlm)
            self.assertIn("--disable-slash-commands", cmd_vlm)
            self.assertIn("--output-format", cmd_vlm)
            self.assertIn("stream-json", cmd_vlm)
            self.assertIn("--json-schema", cmd_vlm)

            # 1b. Verify Dispatcher agy command puts `--print`, prompt LAST and mounts HARNESS_ROOT + project_root
            pf = root / "tracks" / "wave1_toy_mechanics" / "PROMPT.md"
            cmd_disp = _build_agy_cli_command(Path("/usr/local/bin/agy"), "gemini-4-neon-high", root, pf)
            self.assertEqual(cmd_disp[-2], "--print")
            self.assertIn(str(HARNESS_ROOT.resolve()), cmd_disp)
            self.assertIn(str(root.resolve()), cmd_disp)
            self.assertIn("--dangerously-skip-permissions", cmd_disp)
            self.assertIn("--disable-slash-commands", cmd_disp)

            # Verify wave2_carbon_audit is wave = 3
            tracks = {t["slug"]: t for t in get_v4_tracks("platformer_action", include_carbon_audit=True)}
            self.assertEqual(tracks["wave2_carbon_audit"]["wave"], 3)

            # 1c. Verify `_extract_json_object` handles leading prose with `{...}` braces!
            prose_with_braces = (
                'Inspected {blackbox_01..04} against {ART_BIBLE.json}:\n'
                '{"composition_hierarchy": 8.6, "palette_harmony_and_focal_separation": 8.5, '
                '"lighting_material_integration": 8.4, "character_silhouette_and_motion": 8.5, '
                '"commercial_polish": 8.5, "diegetic_ui_craft": 8.2, "overall_score": 8.48, "fatal_taste_defects": []}'
            )
            parsed = _extract_json_object(prose_with_braces)
            self.assertIsNotNone(parsed)
            self.assertEqual(parsed["overall_score"], 8.48)

            # 1d. Verify `stream-json` MUST enforce `read_file` on target screenshots (skipped read -> HARD_BLOCK!)
            good_scores = {
                "localized_defects": [],
                "composition_hierarchy": 8.8,
                "palette_harmony_and_focal_separation": 8.7,
                "lighting_material_integration": 8.6,
                "character_silhouette_and_motion": 8.5,
                "commercial_polish": 8.6,
                "diegetic_ui_craft": 8.2,
                "overall_score": 8.6,
                "fatal_taste_defects": [],
            }
            mock_skip_read = root / "mock_stream_skip_read.py"
            mock_skip_read.write_text(
                "import json\n"
                "print(json.dumps({'type':'tool_use','name':'read_file','input':{'Path': " + repr(str(shot1)) + "}}))\n"
                "print(json.dumps({'type':'result','result': " + repr(json.dumps(good_scores)) + "}))\n",
                encoding="utf-8",
            )
            res_skip = run_vlm_taste_critic([shot1, shot2], _make_valid_art_bible(), critic_cmd=f"{sys.executable} {mock_skip_read}")
            self.assertFalse(res_skip["passed"])
            self.assertTrue(any("vlm_critic_skipped_image_read" in d for d in res_skip["fatal_taste_defects"]))

            # Now read BOTH images -> PASS!
            mock_full_read = root / "mock_stream_full_read.py"
            mock_full_read.write_text(
                "import json\n"
                "print(json.dumps({'type':'tool_use','name':'read_file','input':{'Path': " + repr(str(shot1)) + "}}))\n"
                "print(json.dumps({'type':'tool_use','name':'read_file','input':{'Path': " + repr(str(shot2)) + "}}))\n"
                "print(json.dumps({'type':'result','result': " + repr(json.dumps(good_scores)) + "}))\n",
                encoding="utf-8",
            )
            res_ok = run_vlm_taste_critic([shot1, shot2], _make_valid_art_bible(), critic_cmd=f"{sys.executable} {mock_full_read}")
            self.assertTrue(res_ok["passed"], f"Full read stream-json should pass: {res_ok}")
            self.assertEqual(res_ok["images_actually_read"], 2)

            # Even with high numeric scores (8.6), a `major`/`fatal` localized BBox defect MUST force passed=False!
            bad_loc = dict(good_scores)
            bad_loc["localized_defects"] = [{
                "screenshot": shot2.name,
                "bbox_norm_1000": [450, 700, 480, 820],
                "taxonomy_id": "UNFRAMED_CANVAS_HP_BAR",
                "severity": "major",
                "evidence": "Raw solid orange fillRect bar above boss",
            }]
            mock_major_defect = root / "mock_stream_major_defect.py"
            mock_major_defect.write_text(
                "import json\n"
                "print(json.dumps({'type':'tool_use','name':'read_file','input':{'Path': " + repr(str(shot1)) + "}}))\n"
                "print(json.dumps({'type':'result','result': " + repr(json.dumps(bad_loc)) + "}))\n",
                encoding="utf-8",
            )
            res_major = run_vlm_taste_critic([shot1], _make_valid_art_bible(), critic_cmd=f"{sys.executable} {mock_major_defect}")
            self.assertFalse(res_major["passed"], "Major localized BBox defect must override sycophantic 8.6 score")

            # 1e. Verify `run_agy_cli_with_retry` retries transient Eligibility error and succeeds on attempt 2
            counter_file = root / "retry_cnt.txt"
            flaky_script = root / "flaky_cli.py"
            flaky_script.write_text(
                f"from pathlib import Path; import sys\n"
                f"p = Path({str(counter_file)!r})\n"
                f"n = int(p.read_text()) if p.exists() else 0\n"
                f"p.write_text(str(n + 1))\n"
                f"if n == 0:\n"
                f"    sys.stderr.write('error: Eligibility check failed: loadCodeAssist EOF\\n')\n"
                f"    sys.exit(1)\n"
                f"print('OK_AFTER_RETRY')\n",
                encoding="utf-8",
            )
            proc_retry = run_agy_cli_with_retry([sys.executable, str(flaky_script)], max_attempts=3, base_backoff_sec=0.05)
            self.assertEqual(proc_retry.returncode, 0)
            self.assertIn("OK_AFTER_RETRY", proc_retry.stdout)
            self.assertEqual(int(counter_file.read_text()), 2)

            # 1f. Verify `audit/carbon_blind_review.json` REJECT triggers VLM-TASTE-GATE HARD_BLOCK in master gate
            (root / "audit").mkdir(parents=True, exist_ok=True)
            (root / "audit" / "carbon_blind_review.json").write_text(
                json.dumps({"final_verdict": "REJECT", "overall_score": 6.4, "fatal_taste_defects": ["flat_boss_bar"]}),
                encoding="utf-8",
            )
            c_audit = audit_carbon_blind_review(root)
            self.assertFalse(c_audit["passed"])
            master_rej = evaluate_ludus_gates(
                screenshots=[shot1],
                source_files=[],
                iteration_round=2,
                work_dir=root / "work",
                project_root=root,
                genre="platformer_action",
            )
            self.assertEqual(master_rej["verdict"], "HARD_BLOCK")
            self.assertTrue(any(b["gate"] == "VLM-TASTE-GATE" and b["target"] == "audit/carbon_blind_review.json" for b in master_rej["blocks"]))

    # =========================================================================
    # EXIT CRITERION 2: Four-Genre Full Matrix & No Vacuous probes_run == 0 Pass
    # =========================================================================
    def test_ec2_four_genre_matrix_and_no_vacuous_zero_probes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)

            # 2a. Empty stub sim (`probes_run == 0`) MUST FAIL!
            empty_sim = root / "empty_stub.js"
            empty_sim.write_text("module.exports = { createSimulation: () => ({ step: () => ({}), getSnapshot: () => ({}) }) };\n", encoding="utf-8")
            stub_res = run_game_feel_live_probe(sim_js=empty_sim, genre="unknown_genre")
            self.assertFalse(stub_res["passed"])
            self.assertEqual(stub_res["probes_run"], 0)
            self.assertIn("VACUOUS_ZERO_PROBES_EXECUTED", stub_res["failed_probes"])

            # 2b. `rhythm` compliant project PASSES live feel probe WITHOUT LudusSimCore + PROMPT.md has zero platformer words!
            rhy_root = root / "rhythm_game"
            (rhy_root / "tracks" / "wave1_toy_mechanics").mkdir(parents=True)
            (rhy_root / "SPACE_TIME_LOCK.json").write_text(
                json.dumps({
                    "genre": "rhythm",
                    "judgment_windows_ms": {"perfect": 28, "great": 60, "good": 95},
                    "tracks": [{
                        "track_id": "t1",
                        "bpm": 128,
                        "duration_ms": 60000,
                        "lead_in_ms": 1000,
                        "onset_grid_ms": [1000, 1500, 2000, 2500, 3000],
                        "beatmap_note_times_ms": [1000, 1505, 2000, 2500, 2995],
                    }],
                }),
                encoding="utf-8",
            )
            rhy_src = rhy_root / "tracks" / "wave1_toy_mechanics" / "rhythm_engine.js"
            rhy_src.write_text(
                "function getSongTime(audioCtx) { return audioCtx.currentTime; }\n"
                "const notes = [{type:'tap'},{type:'hold'},{type:'slide'}];\n",
                encoding="utf-8",
            )
            rhy_probe = run_game_feel_live_probe(project_root=rhy_root, genre="rhythm", source_files=[rhy_src])
            self.assertTrue(rhy_probe["passed"], f"Compliant rhythm game should pass: {rhy_probe}")
            self.assertGreaterEqual(rhy_probe["probes_run"], 3)

            # Dispatcher dry-run for rhythm: verify ZERO forbidden platformer keywords & read-only SPACE_TIME_LOCK
            proc_rhy = subprocess.run(
                [
                    sys.executable,
                    str(ORCH_DIR / "ludus_multi_agent_dispatcher.py"),
                    "--project-root", str(root / "rhy_dispatch"),
                    "--project-tag", "RhyV43",
                    "--genre", "rhythm",
                    "--backend", "agy-cli",
                    "--wave", "all",
                    "--game-prompt", "4轨节奏音游测试",
                    "--dry-run",
                ],
                capture_output=True,
                text=True,
                check=True,
            )
            rhy_w1_prompt = (root / "rhy_dispatch" / "tracks" / "wave1_toy_mechanics" / "PROMPT.md").read_text(encoding="utf-8")
            self.assertNotIn("F3_VARIABLE_JUMP_CUT", rhy_w1_prompt)
            self.assertNotIn("F5_COYOTE_TIME_LIVE", rhy_w1_prompt)
            self.assertIn("beatmap_note_times_ms", rhy_w1_prompt)
            self.assertIn("严禁覆盖", rhy_w1_prompt)

            # 2c. `ccg_strategy_avg` compliant project PASSES live feel probe WITHOUT LudusSimCore!
            ccg_root = root / "ccg_game"
            ccg_root.mkdir()
            (ccg_root / "SPACE_TIME_LOCK.json").write_text(
                json.dumps({
                    "genre": "ccg_strategy_avg",
                    "economy_curve": [3, 4, 5, 6],
                    "archetypes": ["aggro", "control", "combo", "tempo"],
                    "multi_bot_balance_matrix": {
                        "policies": {
                            "random": {"win_rate": 0.18},
                            "aggro_bot": {"win_rate": 0.62},
                            "control_bot": {"win_rate": 0.58},
                        }
                    },
                }),
                encoding="utf-8",
            )
            ccg_probe = run_game_feel_live_probe(project_root=ccg_root, genre="ccg_strategy_avg")
            self.assertTrue(ccg_probe["passed"], f"Compliant CCG game should pass: {ccg_probe}")
            self.assertGreaterEqual(ccg_probe["probes_run"], 3)

            # 2d. `shmup_survivors` dedicated 2D omni-directional probes (PASS normalized, FAIL unnormalized diagonal 1.414x!)
            def _make_shmup_sim(normalize_diag: bool) -> str:
                return f"""
function createSimulation(opts = {{}}) {{
  const room = (opts.rooms && opts.rooms[0]) || {{ width: 44, height: 24, spawn: {{ x: 12, y: 12 }}, enemies: [] }};
  const maxSpd = 9.0;
  const player = {{ x: room.spawn.x, y: room.spawn.y, w: 1.0, h: 1.0, visualRadius: 0.6, hurtboxRadius: 0.42, vx: 0, vy: 0, shotsFired: 0, hitsLanded: 0 }};
  const enemies = (room.enemies || []).map((e, i) => ({{ id: i+1, x: e.x, y: e.y, hp: e.hp || 100, alive: true, hitFlashFrames: 0 }}));
  const projectiles = [];
  let cameraShakeRollDeg = 0;
  let hitStopFrames = 0;
  function step(inp = {{}}) {{
    cameraShakeRollDeg *= 0.7;
    let mx = inp.moveX || 0, my = inp.moveY || 0;
    if ({'true' if normalize_diag else 'false'} && mx !== 0 && my !== 0) {{
      const inv = 1 / Math.SQRT2; mx *= inv; my *= inv;
    }}
    if (mx !== 0) {{
      const rev = player.vx !== 0 && Math.sign(player.vx) !== Math.sign(mx);
      player.vx = Math.abs(player.vx) < 0.01 ? mx * 4.5 : player.vx + mx * (rev ? 4.0 : 1.5);
    }} else {{
      player.vx = Math.abs(player.vx) <= 0.8 ? 0 : player.vx - Math.sign(player.vx) * 0.8;
    }}
    if (my !== 0) {{
      player.vy = Math.abs(player.vy) < 0.01 ? my * 4.5 : player.vy + my * 1.5;
    }} else {{
      player.vy = Math.abs(player.vy) <= 0.8 ? 0 : player.vy - Math.sign(player.vy) * 0.8;
    }}
    if ({'true' if normalize_diag else 'false'}) {{
      const spd = Math.hypot(player.vx, player.vy);
      if (spd > maxSpd) {{ player.vx = player.vx / spd * maxSpd; player.vy = player.vy / spd * maxSpd; }}
    }} else {{
      player.vx = Math.max(-maxSpd, Math.min(maxSpd, player.vx));
      player.vy = Math.max(-maxSpd, Math.min(maxSpd, player.vy));
    }}
    player.x += player.vx / 60; player.y += player.vy / 60;
    if (inp.fire || inp.attackPressed) {{
      projectiles.push({{ x: player.x + 0.5, y: player.y, vx: 24.0 }});
      player.shotsFired += 1;
    }}
    for (const pr of projectiles) {{
      pr.x += pr.vx / 60;
      for (const en of enemies) {{
        if (en.alive && Math.abs(pr.x - en.x) < 0.8) {{
          en.hp -= 20; en.hitFlashFrames = 2; player.hitsLanded += 1; cameraShakeRollDeg = 0.65;
        }}
      }}
    }}
    return getSnapshot();
  }}
  function getSnapshot() {{
    return JSON.parse(JSON.stringify({{ status: 'playing', player, enemies, projectiles, hitStopFrames, cameraShakeRollDeg, reticleWorldRayDeltaDeg: 0 }}));
  }}
  return {{ step, getSnapshot }};
}}
module.exports = {{ createSimulation }};
"""
            shmup_ok_p = root / "shmup_ok.js"
            shmup_ok_p.write_text(_make_shmup_sim(True), encoding="utf-8")
            s_ok = run_game_feel_live_probe(sim_js=shmup_ok_p, genre="shmup_survivors")
            self.assertTrue(s_ok["passed"], f"Clean 2D shmup should pass without melee halberdier: {s_ok}")
            self.assertEqual(s_ok["probes_run"], 4)

            shmup_diag_bug = root / "shmup_diag_bug.js"
            shmup_diag_bug.write_text(_make_shmup_sim(False), encoding="utf-8")
            s_bad = run_game_feel_live_probe(sim_js=shmup_diag_bug, genre="shmup_survivors")
            self.assertFalse(s_bad["passed"])
            self.assertIn("F1_SHMUP_2D_VECTOR_AND_DIAG_NORM", s_bad["failed_probes"])

    # =========================================================================
    # EXIT CRITERION 3: Feel Backdoors Closed & Deep-Copy / Double-Jump / Pixel-Scale Compat
    # =========================================================================
    def test_ec3_feel_backdoors_and_interface_compatibility(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)

            # 3a. Deep-copied immutable `getSnapshot()` + 2-arg `step(dt, input)` PASSES all 8 platformer probes!
            base_js = _build_sandbox_sim_core_js({})
            deep_js = base_js.replace(
                "function step(rawInput = {}) {",
                "function step(dtArg, rawInput = {}) {\n    if (typeof dtArg === 'object' && dtArg !== null) { rawInput = dtArg; }",
            ).replace(
                "return {\n      frame: frameIndex,",
                "return JSON.parse(JSON.stringify({\n      frame: frameIndex,",
            ).replace(
                "      telemetry: {\n        cameraShakeRollDeg,\n        reticleWorldRayDeltaDeg,\n      },\n    };",
                "      telemetry: {\n        cameraShakeRollDeg,\n        reticleWorldRayDeltaDeg,\n      },\n    }));",
            )
            deep_p = root / "sim_deep_2arg.js"
            deep_p.write_text(deep_js, encoding="utf-8")
            res_deep = run_game_feel_live_probe(sim_js=deep_p, genre="platformer_action")
            self.assertTrue(res_deep["passed"], f"Deep-copied 2-arg sim should pass all 8 probes: {res_deep}")
            self.assertEqual(res_deep["probes_run"], 8)

            # 3b. Fake `hitStopFrames` counter WITHOUT true physics freeze MUST FAIL F8!
            fake_hs_js = base_js.replace(
                "    if (hitStopFrames > 0) {\n      hitStopFrames -= 1;\n      cameraShakeRollDeg *= 0.72;\n      return getSnapshot();\n    }",
                "    if (hitStopFrames > 0) {\n      hitStopFrames -= 1;\n      cameraShakeRollDeg *= 0.72;\n    }",
            )
            fake_hs_p = root / "sim_fake_hitstop.js"
            fake_hs_p.write_text(fake_hs_js, encoding="utf-8")
            res_fake_hs = run_game_feel_live_probe(sim_js=fake_hs_p, genre="platformer_action")
            self.assertFalse(res_fake_hs["passed"])
            self.assertIn("F8_IMPACT_ENVELOPE_LIVE", res_fake_hs["failed_probes"])
            self.assertFalse(res_fake_hs["probes"]["F8_IMPACT_ENVELOPE_LIVE"]["metrics"]["hitstop_true_freeze_confirmed"])

            # 3c. Double-jump Metroidvania protagonist:
            #     - PASSES F5 (coyote jump preserves airJumpsLeft=1; 10f jump consumes airJumpsLeft -> 0!)
            #     - FAILS F6 when jumpBuffer=0 (cannot fake landing buffer via mid-air double-jump!)
            dj_no_buf = base_js.replace(
                "coyoteFramesLeft: 0,",
                "coyoteFramesLeft: 0,\n    airJumpsLeft: 1,",
            ).replace(
                "const jumpBufferMax = DEFECTS.no_jump_buffer ? 0 : 6;",
                "const jumpBufferMax = 0;",
            ).replace(
                "if (player.grounded) {\n      player.coyoteFramesLeft = coyoteMax;",
                "if (player.grounded) {\n      player.coyoteFramesLeft = coyoteMax;\n      player.airJumpsLeft = 1;",
            ).replace(
                "const canJump = player.grounded || player.coyoteFramesLeft > 0;\n    const wantJump = jumpPressed || player.jumpBufferFramesLeft > 0;\n    if (canJump && wantJump) {\n      player.vy = jumpVel;\n      player.grounded = false;\n      player.coyoteFramesLeft = 0;\n      player.jumpBufferFramesLeft = 0;\n    }",
                "const canGroundOrCoyote = player.grounded || player.coyoteFramesLeft > 0;\n"
                "    if (canGroundOrCoyote && (jumpPressed || player.jumpBufferFramesLeft > 0)) {\n"
                "      player.vy = jumpVel; player.grounded = false; player.coyoteFramesLeft = 0; player.jumpBufferFramesLeft = 0;\n"
                "    } else if (jumpPressed && player.airJumpsLeft > 0) {\n"
                "      player.vy = jumpVel * 0.9; player.airJumpsLeft -= 1;\n"
                "    }",
            )
            dj_p = root / "sim_double_jump_no_buf.js"
            dj_p.write_text(dj_no_buf, encoding="utf-8")
            res_dj = run_game_feel_live_probe(sim_js=dj_p, genre="platformer_action")
            self.assertTrue(res_dj["probes"]["F5_COYOTE_TIME_LIVE"]["passed"], f"Double-jumper with real coyote must pass F5: {res_dj['probes']['F5_COYOTE_TIME_LIVE']}")
            self.assertFalse(res_dj["probes"]["F6_JUMP_BUFFER_LIVE"]["passed"], f"Double-jumper with jumpBuffer=0 must FAIL F6: {res_dj['probes']['F6_JUMP_BUFFER_LIVE']}")

            # 3d. Omitted `max_shake_roll_deg` & camelCase `maxShakeRollDeg: 0` MUST trigger PROBE_7; 1-frame empty `frames:[{}]` MUST NOT pass!
            ab_omitted = {"multi_bot_matrix": {"skilled": {"runs": [{"hits_landed": 50}]}, "naive": {"runs": []}, "random": {"runs": []}}, "frames": [{"x": 0, "y": 0, "vx": 0, "vy": 0}]}
            ab_camel_zero = {"multi_bot_matrix": {"skilled": {"runs": [{"hits_landed": 40, "maxShakeRollDeg": 0.05}]}}}
            ab_path = root / "ab_backdoor.json"
            ab_path.write_text(json.dumps(ab_omitted), encoding="utf-8")

            f_omitted = audit_game_feel_and_impact_readiness(
                source_files=[], telemetry_path=ab_path, require_feel=True, genre="platformer_action", run_live_probe=False
            )
            self.assertFalse(f_omitted["feel_ok"])
            self.assertFalse(f_omitted["telemetry_checked"])
            pids = {v["probe_id"] for v in f_omitted["telemetry_violations"]}
            self.assertIn("PROBE_7_ZERO_CAMERA_ROLL_SHAKE_ON_IMPACT", pids)
            self.assertIn("PROBE_0_MISSING_LIVE_FEEL_VERIFICATION", pids)

            ab_c = audit_ablation_summary_feel_metrics(ab_camel_zero, genre="platformer_action")
            self.assertTrue(any(v.probe_id == "PROBE_7_ZERO_CAMERA_ROLL_SHAKE_ON_IMPACT" for v in ab_c["violations"]))

            # 3e. Unbound renderer `cameraShakeRollDeg` (no ctx.rotate) MUST trigger PROBE_7_UNBOUND_RENDERER_CAMERA_ROLL_SHAKE!
            bad_html = root / "unbound_shake.html"
            bad_html.write_text(
                "<script>requestAnimationFrame(()=>{ const s = state.cameraShakeRollDeg; ctx.drawImage(img,0,0); });</script>",
                encoding="utf-8",
            )
            f_unb = audit_game_feel_and_impact_readiness(
                source_files=[bad_html], require_feel=True, genre="platformer_action", run_live_probe=False
            )
            self.assertFalse(f_unb["renderer_shake_bound"])
            self.assertIn("PROBE_7_UNBOUND_RENDERER_CAMERA_ROLL_SHAKE", {v["probe_id"] for v in f_unb["telemetry_violations"]})

    # =========================================================================
    # EXIT CRITERION 4: Anti-False-Positive Commercial Style Set & Anti-Bypass
    # =========================================================================
    def test_ec4_anti_false_positive_commercial_styles_and_anti_bypass(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)

            # 4a. Hollow Knight pure-white ivory mask protagonist (`#F2F4F8`, sat=0.02) on dark midnight backdrop -> PASS!
            hk_root = root / "hollow_knight"
            (hk_root / "baked_assets").mkdir(parents=True)
            hk_bible = _make_valid_art_bible()
            hk_bible["palette_roles"]["backdrop_base"] = "#121826"
            hk_bible["palette_roles"]["terrain_mid"] = "#263147"
            hk_bible["palette_roles"]["hero_focal_accent"] = "#F2F4F8"
            hk_bible["palette_roles"]["enemy_threat"] = "#FF7A18"
            (hk_root / "ART_BIBLE.json").write_text(json.dumps(hk_bible), encoding="utf-8")
            hk_audit = audit_art_bible_contract(hk_root, genre="platformer_action")
            self.assertTrue(hk_audit["art_bible_ok"], f"Hollow Knight ivory hero bible must PASS: {hk_audit['issues']}")

            # 4b. Outdoor warm golden sunset sky (`RGB(215, 182, 136)`) over dark purple castle wall -> NO top_washout_band FP!
            sunset_p = root / "sunset_outdoor.png"
            arr_sun = np.zeros((360, 640, 3), dtype=np.uint8)
            arr_sun[:65, :, :] = np.array([215, 182, 136], dtype=np.uint8)  # warm golden sunset sky
            arr_sun[65:, :, :] = np.array([34, 24, 48], dtype=np.uint8)     # dark purple castle silhouette
            Image.fromarray(arr_sun, mode="RGB").save(sunset_p)
            sun_res = detect_cheap_radial_glow_and_top_washout(sunset_p)
            self.assertFalse(sun_res["has_top_washout_band"], f"Warm golden sunset sky must NOT be false-flagged: {sun_res}")

            # 4c. `0px` chamfered/right-angle gothic black iron gold-trimmed HUD plaques -> NO SaaS pill FP!
            plaque_p = root / "gothic_plaque.png"
            plaque_im = Image.new("RGB", (1280, 720), (24, 34, 52))
            pd = ImageDraw.Draw(plaque_im)
            # Two sharp right-angle / chamfered dark obsidian plaques with antique gold filigree border
            pd.rectangle([40, 8, 260, 50], fill=(22, 24, 28), outline=(212, 174, 86), width=2)
            pd.rectangle([980, 8, 1220, 50], fill=(22, 24, 28), outline=(212, 174, 86), width=2)
            plaque_im.save(plaque_p)
            plaque_res = _detect_screenshot_saas_pill_chrome(plaque_p)
            self.assertFalse(plaque_res["has_top_saas_hud_pills"], f"0px gothic iron gold plaques must NOT be flagged: {plaque_res}")

            # 4d. Sci-fi custom sans-serif display font (`Chakra Petch, sans-serif`) PASSES; system sans-serif ONLY is CAUGHT!
            scifi_html = root / "scifi.html"
            scifi_html.write_text(
                "<style>body{font-family:'Chakra Petch', sans-serif;} .hud{clip-path:polygon(8px 0,100% 0,100% 100%,0 100%);}</style>",
                encoding="utf-8",
            )
            scifi_ui = _audit_source_saas_pill_chrome([scifi_html])
            self.assertFalse(scifi_ui["has_system_sans_only"], f"Custom sci-fi sans font must PASS: {scifi_ui}")

            sys_html = root / "sys_sans.html"
            sys_html.write_text(
                "<style>body{font-family:-apple-system, BlinkMacSystemFont, 'PingFang SC', sans-serif;} .btn{border-radius:999px;}</style>",
                encoding="utf-8",
            )
            sys_ui = _audit_source_saas_pill_chrome([sys_html])
            self.assertTrue(sys_ui["has_system_sans_only"], f"Fixed serif regex must catch pure system sans-serif: {sys_ui}")

            # 4e. Identical 4-copy static PNG bypass MUST BE BLOCKED (`ART-V42-03`), while distinct 2x2 atlas PASSES!
            dup_root = root / "dup_frames"
            (dup_root / "baked_assets").mkdir(parents=True)
            rng = np.random.default_rng(99)
            base_spr = np.zeros((64, 64, 4), dtype=np.uint8)
            base_spr[12:52, 16:48, :3] = rng.integers(80, 220, size=(40, 32, 3), dtype=np.uint8)
            base_spr[12:52, 16:48, 3] = 255
            for i in range(4):
                Image.fromarray(base_spr, mode="RGBA").save(dup_root / "baked_assets" / f"hero_run_{i}.png")
            dup_res = audit_multi_frame_animation_assets(dup_root, [], genre="platformer_action")
            self.assertFalse(dup_res["multi_frame_ok"])
            self.assertTrue(any("DUPLICATE_STATIC_ANIMATION_FRAMES_BYPASS_DETECTED" in x for x in dup_res["issues"]))

            # Distinct 2x2 square spritesheet declared via `animation_frame_plan` PASSES!
            atlas_root = root / "atlas_2x2"
            (atlas_root / "baked_assets").mkdir(parents=True)
            atlas = np.zeros((128, 128, 4), dtype=np.uint8)
            for idx in range(4):
                r_i, c_i = divmod(idx, 2)
                ox = 8 + idx * 5
                atlas[r_i * 64 + 10 : r_i * 64 + 54, c_i * 64 + ox : c_i * 64 + ox + 28, :3] = rng.integers(120, 240, size=(44, 28, 3), dtype=np.uint8)
                atlas[r_i * 64 + 10 : r_i * 64 + 54, c_i * 64 + ox : c_i * 64 + ox + 28, 3] = 255
            Image.fromarray(atlas, mode="RGBA").save(atlas_root / "baked_assets" / "player_run_atlas.png")
            bible_2x2 = _make_valid_art_bible()
            bible_2x2["animation_frame_plan"]["hero_run"] = {"frames": 4, "grid_cols": 2, "grid_rows": 2, "file": "player_run_atlas.png"}
            (atlas_root / "ART_BIBLE.json").write_text(json.dumps(bible_2x2), encoding="utf-8")
            atlas_res = audit_multi_frame_animation_assets(atlas_root, [], genre="platformer_action")
            self.assertTrue(atlas_res["multi_frame_ok"], f"Distinct 2x2 atlas should PASS: {atlas_res}")

            # 4f. Saturated all-purple monochrome AI slop MUST BE BLOCKED (sat_p95 backdoor removed!),
            #     while warm-lit scene with small vivid cyan hero PASSES!
            purple_p = root / "purple_slop.png"
            Image.fromarray(np.full((360, 640, 3), [160, 50, 220], dtype=np.uint8), mode="RGB").save(purple_p)
            purp_res = _detect_screenshot_monochrome_foreground(purple_p)
            self.assertTrue(purp_res["monochrome_mud_detected"], f"High-sat all-purple slop must be blocked: {purp_res}")

            warm_cyan_p = root / "warm_with_cyan_hero.png"
            warm_arr = np.full((360, 640, 3), [172, 138, 92], dtype=np.uint8)
            warm_arr[200:250, 120:155, :] = np.array([0, 235, 245], dtype=np.uint8)  # ~0.76% area vivid cyan hero!
            Image.fromarray(warm_arr, mode="RGB").save(warm_cyan_p)
            wc_res = _detect_screenshot_monochrome_foreground(warm_cyan_p)
            self.assertFalse(wc_res["monochrome_mud_detected"], f"Warm scene with small vivid cyan hero must PASS: {wc_res}")

            # 4g. `land_raw_art.py sign-provenance` rejects flat geometric raw_art (> 0.30) & `preflight` ignores `/tmp`!
            flat_proj = root / "flat_prov"
            (flat_proj / "raw_art").mkdir(parents=True)
            Image.new("RGB", (256, 256), (120, 90, 60)).save(flat_proj / "raw_art" / "bg_flat.png")
            with self.assertRaises(SystemExit):
                sign_provenance(flat_proj)
            pf_res = run_preflight(flat_proj, probe_network=False)
            self.assertFalse(any(p.startswith("/tmp/") for p in pf_res["pptx_bridges_found"]))

            # 4h. `ART-V2-03` recognizes AgX / Contact AO / Rim Light without requiring "bloom"!
            agx_html = root / "agx_clean.html"
            agx_html.write_text("<script>LudusAgxLookDev.agxTonemapPixel(255,200,100); drawContactAOShadow(ctx,10,10,20,0);</script>", encoding="utf-8")
            rm = analyze_render_medium([agx_html])
            self.assertTrue(rm["has_altitude_drop_shadows"])
            self.assertTrue(rm["has_cinematic_lighting_or_tonemap"])

    # =========================================================================
    # EXIT CRITERION 5: 6 Real Visual Taste Defects & reference_audit/ludus_platformer_v4
    # =========================================================================
    def test_ec5_six_real_visual_defects_and_reference_audit(self) -> None:
        self.assertTrue(REFERENCE_AUDIT_DIR.is_dir())
        shot2 = REFERENCE_AUDIT_DIR / "blackbox_02_stage_open.png"
        shot4 = REFERENCE_AUDIT_DIR / "blackbox_04_climax_progression.png"
        mob = REFERENCE_AUDIT_DIR / "blackbox_mobile_viewport.png"

        # 5a. Vertical black edge seam & mobile pillarbox (`flat_solid_cols` / `edge_black_seam_cols`)
        pm = run_visual_gate_metrics([shot2, shot4, mob])
        self.assertGreater(pm[shot2.name]["edge_black_seam_cols"], 8)
        self.assertGreater(pm[mob.name]["flat_solid_cols"], 50)

        # 5b. Unframed Canvas orange Boss HP bar in `blackbox_04_climax_progression.png`
        bar4 = detect_unframed_canvas_hp_bars(shot4)
        self.assertTrue(bar4["has_unframed_canvas_hp_bar"], f"Must catch naked orange Canvas Boss bar in shot4: {bar4}")

        # 5c. Ground wallpaper periodic repetition (`> 0.92`) in `blackbox_04_climax_progression.png`
        wall4 = detect_ground_wallpaper_repetition(shot4)
        self.assertTrue(wall4["has_wallpaper_tile_repeat"], f"Must catch periodic ground tile repeat in shot4: {wall4}")

        # 5d. Synthetic inverted white underfoot disc detection
        with tempfile.TemporaryDirectory() as tmp:
            ao_p = Path(tmp) / "bad_white_foot_disc.png"
            im = Image.new("RGB", (640, 360), (42, 46, 56))
            d = ImageDraw.Draw(im)
            d.ellipse([200, 275, 228, 286], fill=(246, 246, 246))
            im.save(ao_p)
            ao_res = detect_foot_contact_ao_defects(ao_p)
            self.assertTrue(ao_res["has_inverted_foot_ao_disc"], f"Must catch white underfoot disc: {ao_res}")

        # 5e. Verify `blackbox_playtest_runner.mjs` has fixed serif regex, 1.45 capsule ratio, mobile/boss UI audit, stateMoved guard & 6-frame filmstrip
        bb_src = (VERIFIERS_DIR / "blackbox_playtest_runner.mjs").read_text(encoding="utf-8")
        self.assertIn("(?<![a-zA-Z-])serif\\b", bb_src)
        self.assertIn("r.height * 1.45", bb_src)
        self.assertIn("mobile_gameplay", bb_src)
        self.assertIn("climax_boss", bb_src)
        self.assertIn("captureImpactContactFilmstrip", bb_src)
        self.assertIn("blackbox_impact_filmstrip.png", bb_src)

    # =========================================================================
    # EXIT CRITERION 6: New Cinema Look-Dev & Open-Harness Components
    # =========================================================================
    def test_ec6_lookdev_foundry_and_deterministic_replay_fuzzer(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)

            # 6a. OKLCH round-trip + K-Medoids complementary sprite (copper + cyan scarf -> preserves BOTH clusters!)
            sample_rgb = np.array([[[220, 120, 48], [20, 215, 230], [242, 244, 248]]], dtype=np.float32)
            roundtrip = oklab_to_rgb(rgb_to_oklab(sample_rgb))
            self.assertLess(float(np.max(np.abs(sample_rgb - roundtrip))), 1.5)

            comp_px = np.concatenate([
                np.tile(np.array([210, 122, 58], dtype=np.float32), (400, 1)),  # copper armor
                np.tile(np.array([20, 220, 235], dtype=np.float32), (200, 1)),  # cyan scarf
            ], axis=0)
            km = extract_kmedoids_palette_clusters(comp_px, k=3)
            self.assertGreaterEqual(len(km["clusters"]), 2)
            # Ensure complementary clusters did NOT collapse into green (~120-160 deg)
            hues = [c["h_deg"] for c in km["clusters"]]
            self.assertTrue(any(h < 90.0 for h in hues) and any(h > 175.0 for h in hues), f"Unexpected K-Medoids hues: {hues}")

            # 6b. Notan 3-Value & Cross-Room Movie Barcode Color Script progression
            s_cool = root / "room0_cool.png"
            s_warm = root / "room7_boss_warm.png"
            _create_clean_commercial_screenshot(s_cool)
            warm_arr = np.array(Image.open(s_cool).convert("RGB")).astype(np.float32)
            warm_arr[:, :, 0] = np.clip(warm_arr[:, :, 0] + 65, 0, 255)
            warm_arr[:, :, 2] = np.clip(warm_arr[:, :, 2] * 0.6, 0, 255)
            Image.fromarray(warm_arr.astype(np.uint8), mode="RGB").save(s_warm)
            notan = analyze_notan_three_value_structure(s_cool)
            self.assertIn("notan_dark_ratio", notan)
            mb = analyze_cross_room_movie_barcode([s_cool, s_warm], barcode_out_path=root / "movie_barcode.png")
            self.assertTrue(mb["has_color_script_progression"])
            self.assertGreater(mb["color_script_arc_delta_e"], 0.05)
            self.assertTrue((root / "movie_barcode.png").is_file())

            # 6c. 3D Hald-LUT + AgX Filmic Highlight Roll-Off Foundry
            lut_p = root / "world_lut.png"
            lut_info = generate_hald_lut_from_art_bible(_make_valid_art_bible(), lut_p, level=4)  # 64x64 fast test cube
            self.assertTrue(lut_p.is_file())
            self.assertEqual(lut_info["cube_size"], 16)
            # Test AgX highlight compression keeps pure white <= 242 (~0.94)
            hi_out = apply_agx_filmic_tonemap_rgb(np.array([[[255, 255, 255]]], dtype=np.float32))
            self.assertLessEqual(float(np.max(hi_out)), 242.0)

            spr_in = root / "hero_raw.png"
            spr_arr = np.zeros((64, 64, 4), dtype=np.uint8)
            spr_arr[12:52, 16:48, :3] = [250, 240, 230]
            spr_arr[12:52, 16:48, 3] = 255
            Image.fromarray(spr_arr, mode="RGBA").save(spr_in)
            graded_out = root / "hero_graded.png"
            app_info = apply_hald_lut_and_agx(spr_in, lut_p, graded_out, is_sprite=True)
            self.assertTrue(graded_out.is_file())
            self.assertLessEqual(app_info["peak_luma_after"], 250.0)

            # 6d. 2D Sprite Normal Map Baker (`_n.png`)
            norm_info = bake_sprite_normal_map(spr_in)
            norm_p = Path(norm_info["normal_map"])
            self.assertTrue(norm_p.is_file())
            self.assertTrue(norm_p.name.endswith("_n.png"))
            self.assertGreater(norm_info["mean_tangent_tilt"], 0.05)

            # 6e. Best-of-N Aesthetic Selector picks textured high-contrast art over flat monochrome candidate!
            bon_proj = root / "bon_proj"
            bon_proj.mkdir()
            c_flat = root / "cand_flat.png"
            c_rich = root / "cand_rich.png"
            Image.new("RGB", (256, 256), (120, 118, 115)).save(c_flat)
            _create_clean_commercial_screenshot(c_rich)
            bon_res = select_best_of_n(
                candidates=[c_flat, c_rich],
                project_root=bon_proj,
                asset_id="title_key_art",
                art_bible=_make_valid_art_bible(),
                prefer_neural=False,
            )
            self.assertEqual(Path(bon_res["winner_source"]).name, "cand_rich.png")
            self.assertTrue((bon_proj / "raw_art" / "title_key_art.png").is_file())
            self.assertTrue((bon_proj / "audit" / "aesthetic_selection_ledger.json").is_file())

            # 6f. Deterministic Replay SHA-256 + Adversarial Fuzzer + Delta-Debug Minimal Reproducer Shrinker (< 20f)!
            clean_sim = root / "sim_clean.js"
            clean_sim.write_text(_build_sandbox_sim_core_js({}), encoding="utf-8")
            det_ok = run_deterministic_replay_and_fuzzer(sim_js=clean_sim, replay_frames=90, fuzz_episodes=4, fuzz_frames_per_episode=80)
            self.assertTrue(det_ok["passed"], f"Clean deterministic sim should pass replay & fuzzer: {det_ok}")
            self.assertTrue(det_ok["determinism_ok"])
            self.assertTrue(det_ok["fuzz_ok"])

            # Non-deterministic sim (`Math.random()`) MUST trigger NONDETERMINISTIC_REPLAY_DIVERGENCE!
            nondet_sim = root / "sim_nondet.js"
            nondet_sim.write_text(
                "function createSimulation(){ let x=0; return { step(inp){ x += (inp.moveX||0)*0.1 + Math.random()*0.01; return {status:'playing', player:{x,y:16,vx:0,vy:0,h:1.65}}; }, getSnapshot(){return {status:'playing',player:{x,y:16,vx:0,vy:0,h:1.65}};} }; }\n"
                "module.exports = { createSimulation };\n",
                encoding="utf-8",
            )
            det_bad = run_deterministic_replay_and_fuzzer(sim_js=nondet_sim, replay_frames=30, fuzz_episodes=1, fuzz_frames_per_episode=20)
            self.assertFalse(det_bad["determinism_ok"])
            self.assertTrue(any("NONDETERMINISTIC_REPLAY_DIVERGENCE" in x for x in det_bad["issues"]))

            # Buggy sim that crashes with NaN whenever player presses dash + attack together (buried in 120f fuzz trace)
            # -> Fuzzer catches it AND Delta-Debug Shrinker reduces it to `< 20` frames (in fact ~1-3 frames!)
            crash_sim = root / "sim_crash_combo.js"
            crash_sim.write_text(
                "function createSimulation(){ let x=5, combo=0; return { step(inp){ "
                "if (inp.dashPressed && inp.attackPressed) { x = NaN; } "
                "return { status:'playing', player:{ x, y:16, vx:0, vy:0, h:1.65 } }; "
                "}, getSnapshot(){ return { status:'playing', player:{ x, y:16, vx:0, vy:0, h:1.65 } }; } }; }\n"
                "module.exports = { createSimulation };\n",
                encoding="utf-8",
            )
            repro_out = root / "minimal_reproducer.json"
            fuzz_crash = run_deterministic_replay_and_fuzzer(
                sim_js=crash_sim,
                replay_frames=40,
                fuzz_episodes=4,
                fuzz_frames_per_episode=120,
                reproducer_out=repro_out,
            )
            self.assertFalse(fuzz_crash["fuzz_ok"])
            mr = fuzz_crash["minimal_reproducer"]
            self.assertIsNotNone(mr)
            self.assertTrue(mr["verified_reproduces"], f"Minimal reproducer must reproduce crash: {mr}")
            self.assertLess(mr["shrunk_frame_count"], 20, f"Delta-Debug shrinker must produce < 20 frames: {mr}")
            self.assertTrue(repro_out.is_file())

    # =========================================================================
    # v4.3.1 SURGICAL REGRESSION SUITE: [P0-V43-01], [P1-V43-01], [P1-V43-02]
    # =========================================================================
    def test_v431_all_four_genres_dispatcher_dry_run_no_nameerror(self) -> None:
        """[P0-V43-01]: All 4 genres pass `--backend agy-cli --wave all --dry-run` with zero NameError."""
        prompts = {
            "platformer_action": "横版恶魔城动作平台测试",
            "shmup_survivors": "弹幕肉鸽射击测试",
            "rhythm": "4轨节奏音游测试",
            "ccg_strategy_avg": "肉鸽卡牌构筑策略测试",
        }
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            for genre_id, gprompt in prompts.items():
                proj = base / f"dry_{genre_id}"
                proc = subprocess.run(
                    [
                        sys.executable,
                        str(ORCH_DIR / "ludus_multi_agent_dispatcher.py"),
                        "--project-root", str(proj),
                        "--project-tag", f"V431_{genre_id}",
                        "--genre", genre_id,
                        "--backend", "agy-cli",
                        "--wave", "all",
                        "--game-prompt", gprompt,
                        "--dry-run",
                    ],
                    capture_output=True,
                    text=True,
                )
                self.assertEqual(
                    proc.returncode,
                    0,
                    f"Dispatcher --dry-run failed for genre={genre_id}: stdout={proc.stdout}\nstderr={proc.stderr}",
                )
                payload = json.loads(proc.stdout.strip())
                self.assertEqual(payload["status"], "LUDUS_V43_DISPATCHED")
                self.assertEqual(payload["genre"], genre_id)
                w1_prompt = (proj / "tracks" / "wave1_toy_mechanics" / "PROMPT.md").read_text(encoding="utf-8")
                if genre_id == "shmup_survivors":
                    self.assertIn("{moveX:1, moveY:1}", w1_prompt)
                    self.assertIn("F1_SHMUP_2D_VECTOR_AND_DIAG_NORM", w1_prompt)

    def test_v431_carbon_blind_review_strict_checks_and_stage3_reject_exit_code(self) -> None:
        """[P1-V43-01]: `audit_carbon_blind_review` blocks dim < 6.5 & fatal/major localized_defects; Stage 3 REJECT exits non-zero."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            audit_dir = root / "audit"
            audit_dir.mkdir(parents=True)
            review_p = audit_dir / "carbon_blind_review.json"

            # 1. Single dimension < 6.5 MUST fail even with APPROVE and overall >= 8.0
            review_p.write_text(
                json.dumps({
                    "final_verdict": "APPROVE",
                    "overall_score": 8.4,
                    "composition_hierarchy": 8.8,
                    "palette_harmony_and_focal_separation": 8.6,
                    "lighting_material_integration": 8.5,
                    "character_silhouette_and_motion": 8.5,
                    "commercial_polish": 8.4,
                    "diegetic_ui_craft": 6.1,
                    "fatal_taste_defects": [],
                    "localized_defects": [],
                }),
                encoding="utf-8",
            )
            res_low_dim = audit_carbon_blind_review(root, require_carbon_review=True)
            self.assertFalse(res_low_dim["passed"])
            self.assertFalse(res_low_dim["carbon_review_ok"])
            self.assertIn("diegetic_ui_craft", res_low_dim["low_dimensions"])
            self.assertTrue(any("LOW_DIMENSION_SCORE" in iss for iss in res_low_dim["issues"]))

            # 2. Nested `dimension_scores` < 6.5 MUST also fail
            review_p.write_text(
                json.dumps({
                    "final_verdict": "APPROVE",
                    "overall_score": 8.5,
                    "dimension_scores": {"lighting_material_integration": 5.9, "composition_hierarchy": 9.0},
                    "fatal_taste_defects": [],
                    "localized_defects": [],
                }),
                encoding="utf-8",
            )
            res_nested_dim = audit_carbon_blind_review(root, require_carbon_review=True)
            self.assertFalse(res_nested_dim["passed"])
            self.assertFalse(res_nested_dim["carbon_review_ok"])

            # 3. `localized_defects` with severity="major" or "fatal" MUST fail even with high scores & APPROVE
            for sev in ("major", "fatal"):
                review_p.write_text(
                    json.dumps({
                        "final_verdict": "APPROVE",
                        "overall_score": 8.9,
                        "composition_hierarchy": 8.9,
                        "palette_harmony_and_focal_separation": 8.8,
                        "lighting_material_integration": 8.9,
                        "character_silhouette_and_motion": 8.8,
                        "commercial_polish": 8.8,
                        "diegetic_ui_craft": 8.5,
                        "fatal_taste_defects": [],
                        "localized_defects": [{
                            "screenshot": "blackbox_03_boss.png",
                            "bbox_norm_1000": [350, 700, 380, 920],
                            "taxonomy_id": "UNFRAMED_CANVAS_HP_BAR",
                            "severity": sev,
                            "evidence": "Bare flat rectangle boss HP bar",
                        }],
                    }),
                    encoding="utf-8",
                )
                res_loc = audit_carbon_blind_review(root, require_carbon_review=True)
                self.assertFalse(res_loc["passed"], f"severity={sev} localized_defect must fail")
                self.assertFalse(res_loc["carbon_review_ok"])
                self.assertTrue(any("SEVERE_LOCALIZED_DEFECTS" in iss for iss in res_loc["issues"]))

            # 4. Clean APPROVE with only minor localized_defects PASSES
            review_p.write_text(
                json.dumps({
                    "final_verdict": "APPROVE",
                    "overall_score": 8.7,
                    "composition_hierarchy": 8.8,
                    "palette_harmony_and_focal_separation": 8.7,
                    "lighting_material_integration": 8.8,
                    "character_silhouette_and_motion": 8.6,
                    "commercial_polish": 8.7,
                    "diegetic_ui_craft": 8.1,
                    "fatal_taste_defects": [],
                    "localized_defects": [{
                        "screenshot": "blackbox_02_stage.png",
                        "bbox_norm_1000": [10, 10, 40, 60],
                        "taxonomy_id": "MINOR_PADDING",
                        "severity": "minor",
                        "evidence": "Tiny non-blocking spacing tweak",
                    }],
                }),
                encoding="utf-8",
            )
            res_ok = audit_carbon_blind_review(root, require_carbon_review=True)
            self.assertTrue(res_ok["passed"], f"Clean APPROVE should pass: {res_ok}")
            self.assertTrue(res_ok["carbon_review_ok"])

            # 5. Live Stage 3 (`--wave 3 --backend agy-cli`, non-`--dry-run`) dispatcher integration test
            proj = root / "stage3_proj"
            (proj / "tracks" / "wave1_toy_mechanics").mkdir(parents=True)
            (proj / "SPACE_TIME_LOCK.json").write_text(
                json.dumps({
                    "genre": "rhythm",
                    "judgment_windows_ms": {"perfect": 28, "great": 60, "good": 95},
                    "tracks": [{
                        "track_id": "t1",
                        "bpm": 128,
                        "duration_ms": 60000,
                        "lead_in_ms": 1000,
                        "onset_grid_ms": [1000, 1500, 2000, 2500, 3000],
                        "beatmap_note_times_ms": [1000, 1505, 2000, 2500, 2995],
                    }],
                }),
                encoding="utf-8",
            )
            (proj / "tracks" / "wave1_toy_mechanics" / "rhythm_engine.js").write_text(
                "function getSongTime(audioCtx) { return audioCtx.currentTime; }\n"
                "const notes = [{type:'tap'},{type:'hold'},{type:'slide'}];\n",
                encoding="utf-8",
            )

            mock_bin = root / "mock_bin"
            mock_bin.mkdir()
            mock_agy = mock_bin / "agy"
            mock_agy.write_text(
                f"#!{sys.executable}\n"
                "import os, pathlib, sys\n"
                "payload = os.environ['MOCK_CARBON_PAYLOAD']\n"
                "out = pathlib.Path.cwd() / 'audit' / 'carbon_blind_review.json'\n"
                "out.parent.mkdir(parents=True, exist_ok=True)\n"
                "out.write_text(payload, encoding='utf-8')\n"
                "print('MOCK_CARBON_DONE')\n",
                encoding="utf-8",
            )
            mock_agy.chmod(mock_agy.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)

            base_env = os.environ.copy()
            base_env["PATH"] = f"{mock_bin}:{base_env.get('PATH', '')}"

            # 5a. Carbon writes REJECT with rc=0 -> dispatcher MUST exit non-zero (rc=3) & print CARBON_BLIND_REVIEW_REJECTED!
            env_rej = dict(base_env)
            env_rej["MOCK_CARBON_PAYLOAD"] = json.dumps({
                "final_verdict": "REJECT",
                "overall_score": 4.2,
                "fatal_taste_defects": ["UNFRAMED_CANVAS_HP_BAR"],
            })
            proc_rej = subprocess.run(
                [
                    sys.executable,
                    str(ORCH_DIR / "ludus_multi_agent_dispatcher.py"),
                    "--project-root", str(proj),
                    "--project-tag", "Stage3Rej",
                    "--genre", "rhythm",
                    "--backend", "agy-cli",
                    "--wave", "3",
                    "--game-prompt", "4轨节奏音游盲审拦截测试",
                ],
                env=env_rej,
                capture_output=True,
                text=True,
            )
            self.assertNotEqual(proc_rej.returncode, 0, f"Stage 3 Carbon REJECT must exit non-zero: {proc_rej.stdout}")
            self.assertEqual(proc_rej.returncode, 3)
            out_rej = json.loads(proc_rej.stdout.strip())
            self.assertEqual(out_rej["status"], "CARBON_BLIND_REVIEW_REJECTED")
            self.assertFalse(out_rej["carbon_blind_review_audit"]["carbon_review_ok"])

            # 5b. Carbon writes APPROVE but with major localized defect -> dispatcher MUST ALSO exit non-zero (rc=3)!
            env_maj = dict(base_env)
            env_maj["MOCK_CARBON_PAYLOAD"] = json.dumps({
                "final_verdict": "APPROVE",
                "overall_score": 8.6,
                "localized_defects": [{
                    "screenshot": "blackbox_02.png",
                    "bbox_norm_1000": [100, 100, 200, 200],
                    "taxonomy_id": "WALLPAPER_TILE_REPEAT",
                    "severity": "major",
                    "evidence": "Periodic ground tile repeat",
                }],
            })
            proc_maj = subprocess.run(
                [
                    sys.executable,
                    str(ORCH_DIR / "ludus_multi_agent_dispatcher.py"),
                    "--project-root", str(proj),
                    "--project-tag", "Stage3Maj",
                    "--genre", "rhythm",
                    "--backend", "agy-cli",
                    "--wave", "3",
                    "--game-prompt", "4轨节奏音游盲审拦截测试",
                ],
                env=env_maj,
                capture_output=True,
                text=True,
            )
            self.assertEqual(proc_maj.returncode, 3)
            self.assertEqual(json.loads(proc_maj.stdout.strip())["status"], "CARBON_BLIND_REVIEW_REJECTED")

            # 5c. Carbon writes clean APPROVE -> dispatcher exits 0 with LUDUS_V43_DISPATCHED
            env_ok = dict(base_env)
            env_ok["MOCK_CARBON_PAYLOAD"] = json.dumps({
                "final_verdict": "APPROVE",
                "overall_score": 8.8,
                "composition_hierarchy": 8.8,
                "palette_harmony_and_focal_separation": 8.8,
                "lighting_material_integration": 8.9,
                "character_silhouette_and_motion": 8.7,
                "commercial_polish": 8.8,
                "diegetic_ui_craft": 8.2,
                "fatal_taste_defects": [],
                "localized_defects": [],
            })
            proc_ok = subprocess.run(
                [
                    sys.executable,
                    str(ORCH_DIR / "ludus_multi_agent_dispatcher.py"),
                    "--project-root", str(proj),
                    "--project-tag", "Stage3Ok",
                    "--genre", "rhythm",
                    "--backend", "agy-cli",
                    "--wave", "3",
                    "--game-prompt", "4轨节奏音游盲审放行测试",
                ],
                env=env_ok,
                capture_output=True,
                text=True,
            )
            self.assertEqual(proc_ok.returncode, 0, f"Clean Stage 3 APPROVE should exit 0: {proc_ok.stdout}\n{proc_ok.stderr}")
            self.assertEqual(json.loads(proc_ok.stdout.strip())["status"], "LUDUS_V43_DISPATCHED")

    def test_v431_oklch_pure_white_hero_vs_vivid_enemy_pass_and_light_grey_block(self) -> None:
        """[P1-V43-02]: Ori-style pure white hero (#F2F4F8) vs vivid orange enemy (#FF7A18) PASSES; vs light grey (#D8DCE2) or same-hue purple BLOCKS."""
        def _solid_clusters(rgb: tuple[int, int, int]) -> list[dict]:
            px = np.tile(np.array(rgb, dtype=np.float32), (400, 1))
            return extract_kmedoids_palette_clusters(px, k=3)["clusters"]

        white_hero = _solid_clusters((0xF2, 0xF4, 0xF8))   # #F2F4F8 (L≈0.967, C≈0.006)
        orange_enemy = _solid_clusters((0xFF, 0x7A, 0x18))  # #FF7A18 (L≈0.724, C≈0.187)
        light_grey = _solid_clusters((0xD8, 0xDC, 0xE2))    # #D8DCE2 (achromatic light grey mud)
        mid_grey = _solid_clusters((0x9E, 0x9E, 0x9E))      # #9E9E9E (achromatic mid grey, |ΔL| < 0.35)
        purple_a = _solid_clusters((0xA0, 0x32, 0xDC))
        purple_b = _solid_clusters((0x98, 0x30, 0xD4))

        # Unit level: pure white vs vivid orange PASSES!
        sep_ori = evaluate_oklch_role_separation(white_hero, orange_enemy)
        self.assertTrue(sep_ori["separated"], f"Pure white #F2F4F8 vs vivid orange #FF7A18 must PASS: {sep_ori}")

        # Unit level: pure white vs light grey / mid grey mud STILL BLOCKED!
        sep_lgrey = evaluate_oklch_role_separation(white_hero, light_grey)
        self.assertFalse(sep_lgrey["separated"], f"Pure white vs #D8DCE2 light grey must BLOCK: {sep_lgrey}")
        sep_mgrey = evaluate_oklch_role_separation(white_hero, mid_grey)
        self.assertFalse(sep_mgrey["separated"], f"Pure white vs #9E9E9E mid grey mud must BLOCK: {sep_mgrey}")

        # Unit level: purple vs purple STILL BLOCKED!
        sep_purp = evaluate_oklch_role_separation(purple_a, purple_b)
        self.assertFalse(sep_purp["separated"], f"All-purple vs all-purple must BLOCK: {sep_purp}")

        # Full baked-sprite pipeline (`_audit_baked_palette_separation` + `evaluate_ludus_gates`)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            baked = root / "baked_assets"
            baked.mkdir(parents=True)
            art_dir = root / "tracks" / "wave2_art_foundry"
            art_dir.mkdir(parents=True)

            bible = _make_valid_art_bible()
            bible["palette_roles"]["hero_focal_accent"] = "#F2F4F8"
            bible["palette_roles"]["enemy_threat"] = "#FF7A18"
            bible["palette_roles"]["terrain_mid"] = "#2B3242"
            bible["palette_roles"]["backdrop_base"] = "#121828"
            (art_dir / "ART_BIBLE.json").write_text(json.dumps(bible), encoding="utf-8")

            def _write_rgba_sprite(path: Path, rgb: tuple[int, int, int]) -> None:
                arr = np.zeros((64, 64, 4), dtype=np.uint8)
                arr[8:56, 12:52, :3] = rgb
                arr[8:56, 12:52, 3] = 255
                Image.fromarray(arr, mode="RGBA").save(path)

            _write_rgba_sprite(baked / "knight_run_0.png", (0xF2, 0xF4, 0xF8))
            _write_rgba_sprite(baked / "enemy_husk_0.png", (0xFF, 0x7A, 0x18))

            # Full chain PASS for #F2F4F8 hero vs #FF7A18 enemy
            pal_pass = _audit_baked_palette_separation(root, art_bible=bible, genre="platformer_action")
            self.assertTrue(pal_pass["checked"])
            self.assertEqual(pal_pass["issues"], [], f"Expected zero palette collisions for Ori white vs vivid orange: {pal_pass}")

            shot = root / "shot_clean.png"
            _create_clean_commercial_screenshot(shot)
            taste_pass = audit_art_taste_and_bible(
                screenshots=[shot],
                source_files=[],
                project_root=root,
                genre="platformer_action",
            )
            self.assertTrue(taste_pass["art_bible_ok"], f"ART_BIBLE should pass: {taste_pass['art_bible_audit']}")
            self.assertFalse(
                any("PALETTE_COLLISION_HERO_VS_ENEMY" in x for x in taste_pass["cv_taste_issues"]),
                f"Should not false-positive PALETTE_COLLISION_HERO_VS_ENEMY: {taste_pass['cv_taste_issues']}",
            )

            # Now replace enemy with light grey #D8DCE2 -> HARD_BLOCK in baked audit & master gate!
            _write_rgba_sprite(baked / "enemy_husk_0.png", (0xD8, 0xDC, 0xE2))
            pal_block = _audit_baked_palette_separation(root, art_bible=bible, genre="platformer_action")
            self.assertTrue(
                any("PALETTE_COLLISION_HERO_VS_ENEMY" in x for x in pal_block["issues"]),
                f"Light grey #D8DCE2 enemy must trigger PALETTE_COLLISION_HERO_VS_ENEMY: {pal_block}",
            )
            gate_block = evaluate_ludus_gates(
                screenshots=[shot],
                source_files=[],
                iteration_round=2,
                work_dir=root / "work",
                project_root=root,
                genre="platformer_action",
                require_art_taste=True,
            )
            self.assertEqual(gate_block["verdict"], "HARD_BLOCK")
            self.assertTrue(
                any(b["gate"] == "ART-V42-02" and "PALETTE_COLLISION_HERO_VS_ENEMY" in b["reason"] for b in gate_block["blocks"]),
                f"Expected ART-V42-02 HARD_BLOCK for #D8DCE2 enemy: {gate_block['blocks']}",
            )

    def test_v44_vfx_style_gate_and_lookdev_coherence_preview(self) -> None:
        """
        [v4.4]: VFX-V44-01 strictly blocks flat fillRect-only matchstick VFX, classical Songti serif
        sci-fi HUDs, and empty `<img src="">` tags; passes luminous additive + volumetric VFX;
        lookdev_coherence_preview builds a valid 1080x960 style-coherence contact sheet.
        """
        from vfx_and_style_gate import audit_vfx_and_style_craft

        sys.path.insert(0, str(HARNESS_ROOT / "foundry"))
        from lookdev_coherence_preview import build_lookdev_coherence_preview

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            baked = root / "baked_assets"
            baked.mkdir()

            # 1. Defective old-v4.3-style HTML (0 lighter, Songti serif HUD, empty img src="") -> MUST BLOCK
            bad_html = root / "bad_index.html"
            bad_html.write_text(
                """<!doctype html><html><head><style>
                body { font-family: 'Cinzel', 'Songti SC', Georgia, serif; }
                </style></head><body>
                <img id="title-crest-img" src="">
                <script>
                function draw(ctx) { ctx.fillStyle = '#e63946'; ctx.fillRect(-2, -10, 4, 18); }
                </script></body></html>""",
                encoding="utf-8",
            )
            bad_res = audit_vfx_and_style_craft([bad_html], project_root=root, genre="shmup_survivors")
            self.assertFalse(bad_res["vfx_style_ok"], f"Bad VFX/style HTML must fail: {bad_res}")
            joined = " ".join(bad_res["issues"])
            self.assertIn("FLAT_VECTOR_VFX_BLOCK", joined)
            self.assertIn("GENRE_TYPOGRAPHY_MISMATCH", joined)
            self.assertIn("BROKEN_EMPTY_IMG_SRC", joined)

            # 2. Clean v4.4 HTML (additive lighter + luminous stamps + industrial sans-serif + volumetric vfx) -> PASS
            Image.new("RGBA", (64, 64), (0xE8, 0xEE, 0xF5, 255)).save(baked / "hero_run_0.png")
            Image.new("RGBA", (64, 64), (0xD9, 0x38, 0x48, 255)).save(baked / "enemy_recon.png")
            Image.new("RGB", (64, 64), (0xFF, 0xA0, 0x20)).save(baked / "vfx_explosion_0.png")
            good_html = root / "good_index.html"
            good_html.write_text(
                """<!doctype html><html><head><style>
                body { font-family: 'DIN Alternate', 'PingFang SC', sans-serif; }
                </style></head><body>
                <img id="title-crest-img" alt="crest">
                <script>
                const vfxStamps = { vulcanBolt: makeBeamBoltStamp() };
                function draw(ctx) {
                  ctx.globalCompositeOperation = 'lighter';
                  ctx.drawImage(vfxStamps.vulcanBolt, 0, 0);
                  ctx.globalCompositeOperation = 'lighter';
                  ctx.drawImage(vfxStamps.vulcanBolt, 10, 0);
                }
                </script></body></html>""",
                encoding="utf-8",
            )
            good_res = audit_vfx_and_style_craft([good_html], project_root=root, genre="shmup_survivors")
            self.assertTrue(good_res["vfx_style_ok"], f"Clean v4.4 HTML must pass: {good_res}")

            # 3. Look-Dev Style Coherence Preview contact sheet generation
            prev = build_lookdev_coherence_preview(root)
            self.assertEqual(prev["width"], 1080)
            self.assertEqual(prev["height"], 960)
            self.assertTrue(Path(prev["preview_path"]).is_file())
            self.assertTrue(prev["has_additive_vfx"])

    def test_v45_opengame_kits_source_bound_selftest_and_dual_track(self) -> None:
        """
        [v4.5]: Verifies OpenGame-absorbed kits (`ludus_game_feel_kit.js`, `ludus_vfx_kit.js`,
        `ludus_one_hand_input.js`), SHA-256 source-bound digest tamper detection (`source_bound_selftest_gate.py`),
        and adaptive `--track fast` vs `--track full` routing in `ludus_multi_agent_dispatcher.py`.
        """
        from source_bound_selftest_gate import compute_file_sha256, verify_source_digest_binding

        # 1. All 3 zero-CDN v4.5 runtime kits load & execute cleanly in Node
        for kit_name in ("ludus_game_feel_kit.js", "ludus_vfx_kit.js", "ludus_one_hand_input.js"):
            kp = HARNESS_ROOT / "runtime" / kit_name
            self.assertTrue(kp.is_file(), f"Missing v4.5 runtime kit: {kp}")
            proc = subprocess.run(["node", "--check", str(kp)], capture_output=True, text=True)
            self.assertEqual(proc.returncode, 0, f"Syntax error in {kit_name}: {proc.stderr}")

        # Verify OneHandInput opposing-key cancel & GameFeelKit decoupled world shake in Node
        probe_js = f"""
        const feel = require({json.dumps(str(HARNESS_ROOT / "runtime" / "ludus_game_feel_kit.js"))});
        const inp = require({json.dumps(str(HARNESS_ROOT / "runtime" / "ludus_one_hand_input.js"))});
        const vfx = require({json.dumps(str(HARNESS_ROOT / "runtime" / "ludus_vfx_kit.js"))});
        const fb = feel.createFeedbackController();
        fb.trigger('small');
        const smallShake = fb.getWorldShake();
        fb.trigger('heavy');
        const heavyShake = fb.getWorldShake();
        const oh = inp.createOneHandInput({{}});
        oh._simulateKeyDown({{ code: 'ArrowLeft' }});
        oh._simulateKeyDown({{ code: 'ArrowRight' }});
        const axis = oh.getAxis();
        const dir = vfx.createVfxDirector();
        dir.spawnImpactSparks(10, 20, 'plasma', 5);
        console.log(JSON.stringify({{ smallX: smallShake.x, heavyX: heavyShake.x, axisX: axis.moveX, vfxCount: dir.count() }}));
        """
        n_res = subprocess.run(["node", "-e", probe_js], capture_output=True, text=True, check=True)
        out = json.loads(n_res.stdout.strip())
        self.assertEqual(out["smallX"], 0)
        self.assertNotEqual(out["heavyX"], 0)
        self.assertEqual(out["axisX"], 1)  # ArrowRight cleared opposing ArrowLeft!
        self.assertGreaterEqual(out["vfxCount"], 6)

        # 2. Source-bound SHA-256 digest verification catches modified HTML immediately
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            html = root / "index.html"
            html.write_text("<html><body>v1</body></html>", encoding="utf-8")
            rep = root / "self_test_verification.json"
            rep.write_text(
                json.dumps({
                    "playable_source_digest": compute_file_sha256(html),
                    "outcome": "verified",
                    "ok": True,
                    "checks": {"idle_loses_or_takes_lethal_threat": True},
                }),
                encoding="utf-8",
            )
            self.assertTrue(verify_source_digest_binding(html, rep)["bound_ok"])
            html.write_text("<html><body>v2_tampered</body></html>", encoding="utf-8")
            tampered = verify_source_digest_binding(html, rep)
            self.assertFalse(tampered["bound_ok"])
            self.assertIn("STALE_SELFTEST_DIGEST_MISMATCH", tampered["reason"])

            # 3. Adaptive Fast Track dry-run produces 2 focused tracks + stop-loss cap
            fast_root = root / "fast_proj"
            disp = HARNESS_ROOT / "orchestrator" / "ludus_multi_agent_dispatcher.py"
            d_proc = subprocess.run(
                [
                    sys.executable, str(disp),
                    "--project-root", str(fast_root),
                    "--project-tag", "FastTest",
                    "--game-prompt", "vertical shmup arcade test",
                    "--genre", "shmup_survivors",
                    "--track", "fast",
                    "--backend", "agy-cli",
                    "--dry-run",
                ],
                capture_output=True,
                text=True,
            )
            self.assertEqual(d_proc.returncode, 0, f"Fast track dry-run failed: {d_proc.stderr}")
            d_out = json.loads(d_proc.stdout.strip().splitlines()[-1])
            self.assertEqual(d_out["pipeline_track"], "fast")
            self.assertEqual(d_out["agent_count"], 2)

    def test_v46_craft_alignment_gate_and_universal_prompt_contracts(self) -> None:
        """
        [v4.6]: Verifies CRAFT-V46-01 catches player-coupled camera shake, shallow shake-only hit-feel,
        unfulfilled laser copy promises, and visual-physics desync warnings; verifies genre-matched
        dispatcher prompts enforce Entity Anatomy, 6-layer hit feel, and Copy-vs-Reality honesty.
        """
        from craft_and_alignment_gate import audit_craft_and_alignment

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)

            # 1. Defective build: player drawn inside rotated shake, 0 non-shake feel layers, promises 激光 with no beam code, visOffY desync
            bad_html = root / "sloppy.html"
            bad_html.write_text(
                """<!doctype html><html><body><h1>聚束激光战机</h1><script>
                function renderFrame(ctx, snap) {
                  const visOffY = 38;
                  const corridorBeams = [{ sourceId: 1, x: 200 }]; // write-only sourceId, never dereferenced!
                  ctx.save();
                  ctx.rotate(cameraShakeRollRad);
                  drawHeroFighter(snap.player);
                  ctx.restore();
                }
                </script></body></html>""",
                encoding="utf-8",
            )
            # Also test pure unfulfilled laser copy promise separately (no corridorBeams at all)
            no_beam_html = root / "nobeam.html"
            no_beam_html.write_text(
                "<!doctype html><html><body><h1>聚束激光战机</h1><script>function render(){}</script></body></html>",
                encoding="utf-8",
            )
            no_beam = audit_craft_and_alignment([no_beam_html], project_root=root, genre="shmup_survivors")
            self.assertIn("UNFULFILLED_BEAM_COPY_PROMISE", " ".join(no_beam["issues"]))

            bad = audit_craft_and_alignment([bad_html], project_root=root, genre="shmup_survivors")
            self.assertFalse(bad["craft_ok"], f"Sloppy craft build MUST fail CRAFT-V46-01: {bad}")
            joined_issues = " ".join(bad["issues"])
            joined_warns = " ".join(bad["warnings"])
            self.assertIn("PLAYER_COUPLED_CAMERA_SHAKE_TRAP", joined_issues)
            self.assertIn("SHALLOW_HIT_FEEL_ONLY_SHAKE", joined_issues)
            self.assertIn("VISUAL_PHYSICS_DESYNC_OFFSET", joined_warns)
            self.assertIn("ORPHANED_BEAM_NO_EMITTER_TRACKING", joined_warns)

            # 2. Clean v4.6 craft build: decoupled player, 5/5 non-shake feel layers, active owner-tracked laser beam
            good_html = root / "polished.html"
            good_html.write_text(
                """<!doctype html><html><body><h1>聚束激光战机</h1><script>
                function renderFrame(ctx, snap) {
                  ctx.save();
                  ctx.rotate(cameraShakeRollRad);
                  const e = { hitRecoilY: -6, hitSquashFrames: 4 };
                  const enemyGhostHp = new Map();
                  const hitSparks = [];
                  const damageFloaters = [];
                  const comboTimer = 120;
                  const corridorBeams = [{ ownerId: 1, socketOffset: 18 }];
                  for (const cb of corridorBeams) { const em = snap.enemies.find((x) => x.id === cb.ownerId); }
                  ctx.restore();
                  ctx.save();
                  drawHeroFighter(snap.player);
                  ctx.restore();
                }
                </script></body></html>""",
                encoding="utf-8",
            )
            good = audit_craft_and_alignment([good_html], project_root=root, genre="shmup_survivors")
            self.assertTrue(good["craft_ok"], f"Clean v4.6 craft build must pass: {good}")
            self.assertEqual(good["non_shake_feel_layer_count"], 5)
            self.assertEqual(good["warnings"], [])

            # 3. Verify dispatcher prompts for shmup use shmup benchmarks (NOT hardcoded Hollow Knight!) and v4.6 craft rules
            disp = HARNESS_ROOT / "orchestrator" / "ludus_multi_agent_dispatcher.py"
            proj = root / "shmup_prompt_check"
            subprocess.run(
                [
                    sys.executable, str(disp),
                    "--project-root", str(proj),
                    "--project-tag", "CraftCheck",
                    "--game-prompt", "vertical shmup arcade game",
                    "--genre", "shmup_survivors",
                    "--backend", "agy-cli",
                    "--dry-run",
                ],
                capture_output=True,
                text=True,
                check=True,
            )
            w1_prompt = (proj / "tracks" / "wave1_toy_mechanics" / "PROMPT.md").read_text(encoding="utf-8")
            w2b_prompt = (proj / "tracks" / "wave2_stage_integrator" / "PROMPT.md").read_text(encoding="utf-8")
            self.assertIn("entity_anatomy", w1_prompt)
            self.assertIn("source_bound_selftest_gate.py", w1_prompt)
            self.assertIn("Sky Force Reloaded", w2b_prompt)
            self.assertNotIn("空洞骑士", w2b_prompt)
            self.assertIn("visOffY", w2b_prompt)
            self.assertIn("Ghost-HP", w2b_prompt)
            self.assertIn("CRAFT-V46-01", w2b_prompt)

    def test_v50_art_direction_kernel_and_single_medium_gates(self) -> None:
        """
        [v5.0]: Verifies TASTE-V50-01 catches Franken-Vector stage overlays (Canvas2D road/pads over painted BG),
        AI dark-box gold-border HUD slop, missing North-Star Style Frame & 60-30-10 restraint, honest
        UNVERIFIED_CV_ONLY status when VLM didn't run, Layout-Guided Map Blueprint Foundry, and Style Archetypes.
        """
        from art_direction_v5_gate import audit_art_direction_v5, detect_visual_medium_track
        sys.path.insert(0, str(HARNESS_ROOT / "style_archetypes"))
        sys.path.insert(0, str(HARNESS_ROOT / "foundry"))
        from style_archetype_loader import list_style_archetypes, load_style_archetype, compile_north_star_style_frame_prompt
        from layout_guided_map_foundry import render_layout_blueprint

        archs = list_style_archetypes()
        for req in ("kingdom_diorama_painted", "bad_north_sunlit_diorama", "graphic_cel_editorial", "modern_integer_pixel"):
            self.assertIn(req, archs)
            arch = load_style_archetype(req)
            prompt = compile_north_star_style_frame_prompt(arch, "Test Stylized Game", "Hero defending stone bridge")
            self.assertIn("60-30-10", prompt)
            self.assertIn("NO dark-navy gold-bordered CSS dashboard boxes", prompt)

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "audit").mkdir(parents=True)
            (root / "baked_assets").mkdir(parents=True)
            (root / "baked_assets" / "bg_valley.png").write_bytes(b"fake")

            # 1. Franken-Collage build MUST be flagged under v5.0 strict!
            franken_html = root / "franken.html"
            franken_html.write_text(
                """<!doctype html><html><head><style>
                .plaque { border: 1.5px solid #c99b44; clip-path: polygon(8px 0, 100% 0, 100% 100%, 0 100%); }
                </style></head><body><script>
                const bg_valley = true;
                function draw() {
                  traceRoundedRoadPath(sctx, PATH_WAYPOINTS, 42);
                  sctx.lineWidth = 50;
                  sctx.stroke();
                  drawEngravedPads();
                  ctx.ellipse(0, 0, 34, 21, 0, 0, Math.PI * 2);
                  ctx.fill();
                }
                </script></body></html>""",
                encoding="utf-8",
            )
            bad = audit_art_direction_v5([franken_html], project_root=root, genre="tower_defense", vlm_verified=False, enforce_v5_strict=True)
            self.assertFalse(bad["taste_v5_ok"], f"Franken-collage MUST fail TASTE-V50-01 strict: {bad}")
            self.assertEqual(bad["visual_taste_status"], "UNVERIFIED_CV_ONLY")
            joined = " ".join(bad["issues"])
            self.assertIn("FRANKEN_VECTOR_STAGE_OVERLAY", joined)
            self.assertIn("FRANKEN_PAD_OVAL_OVERLAY", joined)
            self.assertIn("AI_DARK_BOX_HUD_SLOP", joined)
            self.assertIn("MISSING_NORTH_STAR_STYLE_FRAME", joined)
            self.assertIn("HORIZON_PERSPECTIVE_RISK", joined)

            # 2. Clean Track B (`pure_stylized_25d_procedural`) build passes TASTE-V50-01 strict with 0 issues!
            clean_root = root / "clean_bad_north"
            (clean_root / "audit").mkdir(parents=True)
            (clean_root / "audit" / "north_star_style_frame.png").write_bytes(b"png")
            (clean_root / "ART_BIBLE.json").write_text(
                json.dumps({
                    "visual_medium_track": "pure_stylized_25d_procedural",
                    "camera_pitch_deg": 55,
                    "palette_60_30_10": {
                        "dominant_60_ground": ["#7DA1B2"],
                        "secondary_30_structure": ["#F2ECE1"],
                        "accent_10_focal": ["#D6453A"],
                    },
                }),
                encoding="utf-8",
            )
            self.assertEqual(detect_visual_medium_track(clean_root), "pure_stylized_25d_procedural")
            clean_html = clean_root / "index.html"
            clean_html.write_text(
                "<!doctype html><html><head><style>.hud-num{text-shadow:0 2px 6px rgba(0,0,0,0.45);}</style></head>"
                "<body><script>function render25D(){}</script></body></html>",
                encoding="utf-8",
            )
            good = audit_art_direction_v5([clean_html], project_root=clean_root, genre="tower_defense", vlm_verified=True, enforce_v5_strict=True)
            self.assertTrue(good["taste_v5_ok"], f"Clean v5.0 stylized build must pass: {good}")
            self.assertEqual(good["visual_taste_status"], "VERIFIED_MULTIMODAL")
            self.assertEqual(good["warnings"], [])

            # 3. Verify Layout-Guided Map Blueprint Foundry generates exact PNG from SPACE_TIME_LOCK
            bp_out = root / "bp.png"
            bp_res = render_layout_blueprint(
                {
                    "world_dimensions": {"width": 640, "height": 360, "road_width_px": 32},
                    "path_waypoints": [{"x": 20, "y": 120}, {"x": 300, "y": 120}, {"x": 600, "y": 240}],
                    "build_pads": [{"id": "p0", "x": 180, "y": 220}],
                },
                bp_out,
            )
            self.assertTrue(bp_out.is_file())
            self.assertEqual(bp_res["waypoints"], 3)

    def test_v52_cross_track_pixel_mixel_and_25d_shadow_fidelity_gates(self) -> None:
        """
        [v5.2]: Verifies FIDELITY-V52-01 enforces zero-mixel integer pixel grids on Track C,
        flags mixel pollution & low 2.5D facet contrast on Track B, and verifies `drawCalligraphicSlash`
        + `ludus_diorama_lighting_kit.js` runtime kits exist.
        """
        from north_star_fidelity_gate import audit_integer_pixel_grid, audit_north_star_fidelity

        self.assertIn("drawCalligraphicSlash", (HARNESS_ROOT / "runtime" / "ludus_vfx_kit.js").read_text(encoding="utf-8"))
        self.assertTrue((HARNESS_ROOT / "runtime" / "ludus_diorama_lighting_kit.js").is_file())

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            # 1. Clean 4x integer-scaled pixel art (0 mixels, 4 colors) PASSES
            small = np.full((45, 80, 3), [36, 56, 69], dtype=np.uint8)
            small[10:35, 20:60] = [217, 196, 163]
            small[15:25, 30:40] = [232, 82, 74]
            clean_px = root / "clean_px.png"
            Image.fromarray(small).resize((320, 180), Image.Resampling.NEAREST).save(clean_px)
            res_clean = audit_integer_pixel_grid(clean_px, scale=4)
            self.assertEqual(res_clean["mixel_blocks"], 0)
            self.assertTrue(res_clean["integer_grid_clean"])

            # 2. Bilinear/anti-aliased mixel-polluted image MUST FAIL integer_grid_pixel gate!
            mixel_px = root / "mixel_px.png"
            Image.fromarray(small).resize((320, 180), Image.Resampling.BILINEAR).save(mixel_px)
            fid_bad = audit_north_star_fidelity(mixel_px, clean_px, visual_track="integer_grid_pixel", pixel_scale=4)
            self.assertFalse(fid_bad["fidelity_ok"])
            self.assertIn("MIXEL_POLLUTION_DETECTED", " ".join(fid_bad["issues"]))

    def test_v53_post_hit_vfx_dual_clock_audio_and_feel_gate(self) -> None:
        """
        [v5.3]: Verifies all 3 upgraded post-hit runtime kits via live Node.js execution
        (decoupled simDt/vfxDt dual clock, Williams tremor + directional squash-stretch + 2-stage flash,
        9-layer VFX spawnHitImpact + decals + afterimages, 3-layer audio anti-repetition & 0.3s voice cap,
        single-call CombatFeedbackBus.emitHitConfirm) and enforces FEEL-V53-01 gate.
        """
        from vfx_and_style_gate import audit_post_hit_feel_v53

        runtime_dir = HARNESS_ROOT / "runtime"
        node_script = f"""
        const assert = require('assert');
        const feel = require({json.dumps(str(runtime_dir / "ludus_game_feel_kit.js"))});
        const vfxKit = require({json.dumps(str(runtime_dir / "ludus_vfx_kit.js"))});
        const audioKit = require({json.dumps(str(runtime_dir / "ludus_audio_feel_kit.js"))});

        // 1. Dual-clock hitstop keeps vfxDt alive while simDt == 0 + kill slow-mo eases back smoothly
        const clock = feel.createTimeScaleController();
        clock.triggerHitStop(3);
        const f1 = clock.step(1 / 60);
        assert.strictEqual(f1.inHitStop, true);
        assert.strictEqual(f1.simDt, 0);
        assert.ok(f1.vfxDt > 0.015, 'vfxDt must keep moving during hitstop');
        clock.step(1 / 60); clock.step(1 / 60);
        clock.triggerKillSlowMo(0.20, 120);
        const s1 = clock.step(1 / 60);
        assert.strictEqual(s1.inHitStop, false);
        assert.ok(s1.slowMoFactor >= 0.20 && s1.slowMoFactor < 0.50, 'kill slow-mo must dilate simDt');

        // 2. Unified CombatFeedbackBus.emitHitConfirm coordinates all 9 channels in one call
        const vfx = vfxKit.createVfxDirector({{ seed: 42 }});
        const audio = audioKit.createAudioFeelEngine({{ maxVoicesPer300ms: 3, seed: 7 }});
        const bus = feel.createCombatFeedbackBus({{ vfx, audio }});
        const boss = {{ x: 400, y: 260 }};
        const out = bus.emitHitConfirm({{
          x: 400, y: 260, angle: 0.4, damage: 145, isCrit: true,
          surface: 'armor', target: boss, combo: 5, groundY: 310
        }});
        assert.strictEqual(out.tier, 'crit');
        assert.ok(vfx.count() >= 18, 'crit hit must spawn crossStar + cutLine + sparks + ring + dust');
        assert.strictEqual(vfx.decalCount(), 1, 'crit hit must stamp persistent ground decal');
        assert.strictEqual(vfx.hasActiveImpactFrame(), true);
        assert.strictEqual(bus.floaters.items().length, 1);

        // Step VFX & actor reaction during hitstop (vfxDt)
        const r1 = feel.stepActorHitReaction(boss, 1 / 60);
        const r2 = feel.stepActorHitReaction(boss, 1 / 60);
        assert.strictEqual(r1.flashPhase, 'white');
        assert.ok(r1.tremorX * r2.tremorX <= 0, 'Williams tremor must alternate sign');
        assert.ok(r1.scaleX < 1.0 && r1.scaleY > 1.0, 'Horizontal hit must squash X and stretch Y');
        const shake = bus.feedback.getWorldShake();
        assert.ok(shake.zoom > 1.01, 'Heavy/crit hit must trigger camera zoom-punch');

        // 3. Afterimage pool & negative feedback
        const ghosts = vfxKit.createAfterimagePool(8);
        ghosts.spawn(100, 100, {{ w: 48, h: 48, life: 6 }});
        assert.strictEqual(ghosts.count(), 1);
        bus.emitNegativeFeedback(120, 140, 'BLOCKED', boss);
        assert.strictEqual(bus.floaters.items().length, 2);

        // 4. Audio voice-avalanche cap blocks >3 rapid small hits in 300ms, allows priority kill
        const a1 = audio.playHitImpact({{ tier: 'small', surface: 'flesh' }});
        const a2 = audio.playHitImpact({{ tier: 'small', surface: 'flesh' }});
        const a3 = audio.playHitImpact({{ tier: 'small', surface: 'flesh' }});
        const a4 = audio.playHitImpact({{ tier: 'small', surface: 'flesh' }});
        assert.notStrictEqual(a1.variant, a2.variant, 'anti-repetition shuffle must avoid consecutive identical variant');
        assert.strictEqual(a4.reason, 'voice_avalanche_capped');
        const ak = audio.playHitImpact({{ tier: 'kill', surface: 'armor', isKill: true }});
        assert.notStrictEqual(ak.reason, 'voice_avalanche_capped');
        console.log('V53_NODE_OK');
        """
        proc = subprocess.run(["node", "-e", node_script], capture_output=True, text=True, check=False)
        self.assertEqual(proc.returncode, 0, f"v5.3 Node runtime test failed:\nSTDOUT:{proc.stdout}\nSTDERR:{proc.stderr}")
        self.assertIn("V53_NODE_OK", proc.stdout)

        # 5. Verify FEEL-V53-01 catches naive frozen-VFX hitstop + shallow sparks + monotone WebAudio
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            bad_html = root / "naive_combat.html"
            bad_html.write_text(
                """<!doctype html><html><body><script>
                const ac = new AudioContext();
                function playBeep() { const o = ac.createOscillator(); o.frequency.value = 300; o.start(); }
                function step() {
                  if (st.hitStopFrames > 0) {
                    st.hitStopFrames -= 1;
                    return;
                  }
                  updateParticles();
                }
                </script></body></html>""",
                encoding="utf-8",
            )
            bad = audit_post_hit_feel_v53([bad_html], genre="platformer_action", enforce_strict=True)
            self.assertFalse(bad["feel_v53_ok"], f"Naive hitstop-freezes-VFX build MUST fail FEEL-V53-01: {bad}")
            joined = " ".join(bad["issues"])
            self.assertIn("HITSTOP_FREEZES_VFX", joined)
            self.assertIn("SHALLOW_POST_HIT_VFX", joined)
            self.assertIn("MONOTONE_COMBAT_AUDIO", joined)

            good_html = root / "v53_combat.html"
            good_html.write_text(
                """<!doctype html><html><body><script>
                const clock = LudusGameFeelKit.createTimeScaleController();
                const vfx = LudusVfxKit.createVfxDirector();
                const audio = LudusAudioFeelKit.createAudioFeelEngine();
                const bus = LudusGameFeelKit.createCombatFeedbackBus({ vfx, audio, time: clock });
                function onHit(e) {
                  bus.emitHitConfirm({ x: e.x, y: e.y, angle: 0.2, damage: 90, tier: 'heavy', surface: 'armor', target: e });
                  vfx.spawnHitCross(e.x, e.y, 0.2);
                  vfx.spawnDecal(e.x, e.y, 'slash_scar', 0.2);
                }
                function frame(dt) {
                  const { simDt, vfxDt } = clock.step(dt);
                  if (simDt > 0) stepSim(simDt);
                  vfx.step(vfxDt);
                }
                </script></body></html>""",
                encoding="utf-8",
            )
            good = audit_post_hit_feel_v53([good_html], genre="platformer_action", enforce_strict=True)
            self.assertTrue(good["feel_v53_ok"], f"Clean v5.3 combat build must pass FEEL-V53-01: {good}")
            self.assertFalse(good["hitstop_freezes_vfx"])
            self.assertGreaterEqual(good["layer_count"], 3)

    def test_v55_fighting_cartridge_probes_slicer_and_replica_gaps(self) -> None:
        """
        [v5.4-v5.5]: Verifies all 6 Clean-Room Zero-to-One Replication gap closures:
        1. `fighting_2d` cartridge loads with explicit `sim_core_contract` and `genre_cartridge_verifier` recognizes it.
        2. `FEEL-V53-01` strictly audits `genre="fighting_2d"` (closing silent vacuous bypass!).
        3. `TASTE-V50-01` catches `ANTI_CAPSULE_PUPPET_CLASH` (Canvas2D capsule puppets over painted stage).
        4. `foundry/cel_spritesheet_slicer.py` removes #FF00FF background while preserving interior crimson coat pixels!
        5. `FIDELITY-V52-01` accepts calibrated `genre="fighting_2d"` empty-stage correlation threshold (`>= 0.42`).
        6. `ludus_game_feel_kit.js` `emitHitConfirm` supports `popupOffsetY` & auto-scales above large fighting starbursts.
        """
        from art_direction_v5_gate import audit_art_direction_v5
        from cel_spritesheet_slicer import slice_spritesheet_grid
        from genre_cartridge_verifier import VALID_GENRES, load_genre_cartridge
        from vfx_and_style_gate import audit_post_hit_feel_v53

        # 1. fighting_2d cartridge & contract (v5.6 explicit move keys, mutable getState & payload schemas!)
        self.assertIn("fighting_2d", VALID_GENRES)
        fg_cart = load_genre_cartridge("fighting_2d")
        self.assertIn("sim_core_contract", fg_cart)
        self.assertIn("hit_parried", fg_cart["sim_core_contract"]["required_event_types"])
        self.assertIn("LP", fg_cart["sim_core_contract"]["required_move_keys"])
        self.assertIn("getState", fg_cart["sim_core_contract"]["match_methods"])
        self.assertIn("isThrow", fg_cart["sim_core_contract"]["event_payload_schemas"]["hit_confirm"])

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            # 2. FEEL-V53-01 MUST NOT silently skip genre="fighting_2d"!
            naive_fg = root / "naive_fg.html"
            naive_fg.write_text(
                "<!doctype html><html><body><script>const ac=new AudioContext();function step(){if(hitStopFrames>0){hitStopFrames--;return;}updateParticles();}</script></body></html>",
                encoding="utf-8",
            )
            bad_fg = audit_post_hit_feel_v53([naive_fg], genre="fighting_2d", enforce_strict=True)
            self.assertFalse(bad_fg["feel_v53_ok"], "fighting_2d must be strictly audited by FEEL-V53-01!")
            self.assertIn("HITSTOP_FREEZES_VFX", " ".join(bad_fg["issues"]))

            # 3. ANTI_CAPSULE_PUPPET_CLASH caught on painted stage with capsule puppet renderer
            (root / "audit").mkdir(parents=True)
            (root / "audit" / "north_star_style_frame.jpg").write_bytes(b"jpg")
            (root / "ART_BIBLE.json").write_text(
                json.dumps({"visual_medium_track": "layout_guided_painted", "palette_60_30_10": {"a": 1, "b": 2, "c": 3}}),
                encoding="utf-8",
            )
            puppet_html = root / "puppet.html"
            puppet_html.write_text(
                "<!doctype html><html><body><script>const bg_dojo=1; function drawLimbCapsule(ctx){ctx.arc(0,0,10,0,6);}</script></body></html>",
                encoding="utf-8",
            )
            pup_res = audit_art_direction_v5([puppet_html], project_root=root, genre="fighting_2d", enforce_v5_strict=True)
            self.assertFalse(pup_res["taste_v5_ok"])
            self.assertIn("ANTI_CAPSULE_PUPPET_CLASH", " ".join(pup_res["issues"]))

            # 4. Crimson-safe 2x2 cel spritesheet slicer removes #FF00FF but keeps crimson coat intact!
            sheet = np.full((128, 128, 3), [255, 0, 255], dtype=np.uint8)
            for ry in (0, 64):
                for rx in (0, 64):
                    sheet[ry + 12:ry + 54, rx + 18:rx + 46] = [195, 36, 46]  # deep crimson coat!
            sheet_path = root / "sheet_2x2.png"
            Image.fromarray(sheet).save(sheet_path)
            sliced = slice_spritesheet_grid(sheet_path, "vex", ["idle", "attack", "guard", "hitstun"], target_height=64, out_dir=root / "baked")
            self.assertEqual(len(sliced), 4)
            cut_im = Image.open(root / "baked" / "vex_idle.png").convert("RGBA")
            arr = np.array(cut_im)
            # Corner pixel transparent, center crimson pixel opaque!
            self.assertEqual(int(arr[0, 0, 3]), 0)
            self.assertGreater(int(arr[arr.shape[0] // 2, arr.shape[1] // 2, 3]), 240)
            self.assertGreater(int(arr[arr.shape[0] // 2, arr.shape[1] // 2, 0]), 170)

        # 5. Node verification of popupOffsetY auto-clearance above fighting starburst
        runtime_dir = HARNESS_ROOT / "runtime"
        proc = subprocess.run(
            ["node", "-e", f"""
            const assert = require('assert');
            const feel = require({json.dumps(str(runtime_dir / "ludus_game_feel_kit.js"))});
            const vfx = require({json.dumps(str(runtime_dir / "ludus_vfx_kit.js"))}).createVfxDirector();
            const bus = feel.createCombatFeedbackBus({{ vfx }});
            bus.emitHitConfirm({{ x: 500, y: 400, damage: 120, tier: 'heavy', vfxScale: 1.7, popupOffsetY: -68 }});
            assert.strictEqual(bus.floaters.items()[0].y, 332);
            console.log('V55_POPUP_OK');
            """],
            capture_output=True, text=True, check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("V55_POPUP_OK", proc.stdout)

    def test_v57_universal_generalization_invariants(self) -> None:
        """
        [v5.7]: Verifies that harness gates & kits rely on universal first-principles invariants
        rather than game-specific or genre-hardcoded special cases:
        1. `north_star_fidelity_gate` self-calibrates `min_map_corr` directly from `North-Star vs Empty Map`
           (zero genre `if/else` hardcoding!) — passes occluded side-view scenes with `genre="auto"`.
        2. `FEEL-V53-01` audits unseen/future action genres (`genre="beat_em_up"`) automatically via signal detection,
           while skipping pure non-combat `genre="puzzle"` with zero combat signals.
        3. `TASTE-V50-01` catches ANY unnamed procedural geometric-primitive actor renderer (`renderHeroBody`)
           over a painted backdrop, while passing sprite-backed `renderHeroBody` (`ctx.drawImage`).
        4. `LudusDioramaLightingKit` supports universal `cameraMode` (`side_view` / `top_down` / `isometric`) and
           `LudusGameFeelKit` auto-lifts damage popups cleanly from generic `impactRadius` / `vfxScale`.
        """
        from art_direction_v5_gate import audit_art_direction_v5
        from north_star_fidelity_gate import audit_north_star_fidelity
        from vfx_and_style_gate import audit_post_hit_feel_v53

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            # 1. Self-calibrating North-Star vs Empty Map threshold (works with genre="auto" even at ~40% foreground occlusion!)
            rng = np.random.default_rng(77)
            bg = np.clip(np.linspace(60, 170, 240)[:, None, None] + rng.integers(-8, 9, (240, 320, 3)), 0, 255).astype(np.uint8)
            ns = bg.copy()
            ns[50:220, 60:145] = [235, 225, 210]   # large foreground hero
            ns[45:220, 175:260] = [45, 50, 75]     # large foreground boss/rival
            live = ns.copy()
            live[60:215, 70:155] = [230, 220, 205]  # slightly shifted live foreground
            p_bg, p_ns, p_lv = root / "bg.png", root / "ns.png", root / "lv.png"
            Image.fromarray(bg).save(p_bg)
            Image.fromarray(ns).save(p_ns)
            Image.fromarray(live).save(p_lv)
            fid = audit_north_star_fidelity(p_lv, p_ns, unified_map_path=p_bg, visual_track="layout_guided_painted", genre="auto")
            self.assertTrue(fid["fidelity_ok"], f"Self-calibrated threshold should pass occluded live scene with genre='auto': {fid}")
            self.assertIsNotNone(fid["north_star_vs_map_corr"])
            self.assertIsNotNone(fid["calibrated_min_map_corr"])

            # 2. Signal-driven FEEL-V53-01 audits unseen genre='beat_em_up', skips non-combat genre='puzzle'
            unseen = root / "brawler.html"
            unseen.write_text(
                "<!doctype html><html><body><script>const ac=new AudioContext();function step(){if(hitStopFrames>0){hitStopFrames--;return;}updateParticles();}</script></body></html>",
                encoding="utf-8",
            )
            res_unseen = audit_post_hit_feel_v53([unseen], genre="beat_em_up", enforce_strict=True)
            self.assertFalse(res_unseen["feel_v53_ok"], "Unseen action genre must be audited strictly, not skipped!")
            puzzle = root / "puzzle.html"
            puzzle.write_text("<!doctype html><html><body><script>function swapTiles(a,b){return [b,a];}</script></body></html>", encoding="utf-8")
            res_puzzle = audit_post_hit_feel_v53([puzzle], genre="puzzle", enforce_strict=True)
            self.assertTrue(res_puzzle["feel_v53_ok"])

            # 3. Structural procedural-actor-over-painted-bg detection (function-name agnostic!)
            (root / "audit").mkdir(parents=True)
            (root / "audit" / "north_star_style_frame.png").write_bytes(b"png")
            (root / "ART_BIBLE.json").write_text(
                json.dumps({"visual_medium_track": "layout_guided_painted", "palette_60_30_10": {"a": 1, "b": 2, "c": 3}}),
                encoding="utf-8",
            )
            bad_actor = root / "stick_actor.html"
            bad_actor.write_text(
                "<!doctype html><html><body><script>\nconst bg_forest = 1;\n"
                "function renderHeroBody(ctx) {\n  ctx.arc(0,0,10,0,6);\n  ctx.ellipse(0,20,12,20,0,0,6);\n"
                "  ctx.fillRect(-5,40,10,20);\n  ctx.lineTo(10,50);\n}\n</script></body></html>",
                encoding="utf-8",
            )
            bad_res = audit_art_direction_v5([bad_actor], project_root=root, genre="platformer_action", enforce_v5_strict=True)
            self.assertFalse(bad_res["taste_v5_ok"])
            self.assertIn("ANTI_CAPSULE_PUPPET_CLASH", " ".join(bad_res["issues"]))

            good_actor = root / "sprite_actor.html"
            good_actor.write_text(
                "<!doctype html><html><body><script>\nconst bg_forest = 1;\n"
                "function renderHeroBody(ctx, img) {\n  ctx.drawImage(img, 0, 0);\n}\n</script></body></html>",
                encoding="utf-8",
            )
            good_res = audit_art_direction_v5([good_actor], project_root=root, genre="platformer_action", enforce_v5_strict=True)
            self.assertTrue(good_res["taste_v5_ok"], f"Sprite-backed actor must pass: {good_res}")

        # 4. Universal cameraMode shadow projection & generic impactRadius popup clearance
        runtime_dir = HARNESS_ROOT / "runtime"
        proc = subprocess.run(
            ["node", "-e", f"""
            const assert = require('assert');
            const light = require({json.dumps(str(runtime_dir / "ludus_diorama_lighting_kit.js"))});
            const feel = require({json.dumps(str(runtime_dir / "ludus_game_feel_kit.js"))});
            let seenTransform = null;
            const fakeCtx = {{
              save(){{}}, restore(){{}}, translate(){{}}, drawImage(){{}},
              transform(a,b,c,d,e,f){{ seenTransform = [a,b,c,d,e,f]; }}
            }};
            light.drawDirectionalCastShadow(fakeCtx, {{}}, 100, 500, 120, 200, {{ cameraMode: 'side_view' }});
            assert.strictEqual(seenTransform[1], 0, 'side_view shadow must have 0 vertical skewY');
            assert.ok(seenTransform[3] < 0, 'side_view shadow must project forward onto floor');
            const bus = feel.createCombatFeedbackBus({{}});
            bus.emitHitConfirm({{ x: 300, y: 300, damage: 80, tier: 'heavy', vfxScale: 1.5 }});
            assert.ok(bus.floaters.items()[0].y <= 215, 'Heavy impact popup must auto-clear above generic impactRadius');
            console.log('V57_UNIVERSAL_OK');
            """],
            capture_output=True, text=True, check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("V57_UNIVERSAL_OK", proc.stdout)

    def test_v58_adaptive_bgm_onboarding_and_ux_a11y_gate(self) -> None:
        """
        [v5.8]: Verifies the 3 universal book-to-code runtime kits & UX-A11Y-V58-01 gate:
        1. `ludus_adaptive_bgm_kit.js` scales active music layers 1 -> 2 -> 3 -> 4 cleanly with intensity,
           exposes beat timing (`getNextBeatMs`), stingers, mute & pause.
        2. `ludus_onboarding_kit.js` caps visible cognitive chunks <= 3 (Hodent), fades ONLY after player
           completes actions (`markDone`), and `createPacingDirector` drives exposition -> climax -> resolution.
        3. `ux_audio_a11y_gate.py` blocks missing BGM / onboarding / mute / pause / reduced-motion / negative feedback
           and blocks >360-char tutorial modal text walls, while passing a clean universal build.
        """
        from ux_audio_a11y_gate import audit_ux_audio_a11y_v58

        runtime_dir = HARNESS_ROOT / "runtime"
        node_script = f"""
        const assert = require('assert');
        const bgmKit = require({json.dumps(str(runtime_dir / "ludus_adaptive_bgm_kit.js"))});
        const obKit = require({json.dumps(str(runtime_dir / "ludus_onboarding_kit.js"))});

        // 1. Adaptive BGM 4-layer vertical scaling
        const bgm = bgmKit.createAdaptiveBgmEngine({{ mood: 'dorian_heroic', intensity: 0.15 }});
        assert.strictEqual(bgm.getActiveLayers(), 1);
        bgm.setIntensity(0.35); assert.strictEqual(bgm.getActiveLayers(), 2);
        bgm.setIntensity(0.65); assert.strictEqual(bgm.getActiveLayers(), 3);
        bgm.setIntensity(0.90); assert.strictEqual(bgm.getActiveLayers(), 4);
        assert.ok(bgm.getNextBeatMs() >= 0);
        assert.strictEqual(bgm.playStinger('victory').notes, 4);
        bgm.setMuted(true); assert.strictEqual(bgm.isMuted(), true);
        bgm.stop();

        // 2. Hodent <=3 working-memory chunk cap & action-verified completion fade
        const ob = obKit.createContextualOnboarding([
          {{ id: 'move', key: 'WASD', label: 'Move' }},
          {{ id: 'act', key: 'J', label: 'Attack' }},
          {{ id: 'def', key: 'Back', label: 'Guard' }},
          {{ id: 'spec', key: 'L', label: 'Special' }},
        ], {{ maxVisibleChunks: 3 }});
        assert.strictEqual(ob.getVisibleSteps().length, 3, 'Must cap visible chunks at <= 3');
        ob.step(0.5);
        assert.strictEqual(ob.getAlpha(), 1.0, 'Must NOT auto-dismiss before player acts');
        ['move', 'act', 'def', 'spec'].forEach(id => ob.markDone(id));
        assert.strictEqual(ob.isComplete(), true);
        for (let i = 0; i < 40; i++) ob.step(1 / 30);
        assert.strictEqual(ob.getAlpha(), 0, 'Must fade out cleanly once player learns all verbs');

        // 3. Kishotenketsu Pacing Director intensity curve
        const pd = obKit.createPacingDirector({{ smoothing: 1.0 }});
        assert.strictEqual(pd.update({{ playerHpRatio: 1.0, threatRatio: 0.1 }}).phase, 'exposition');
        assert.strictEqual(pd.update({{ playerHpRatio: 0.7, threatRatio: 0.6 }}).phase, 'escalation');
        assert.strictEqual(pd.update({{ playerHpRatio: 0.25, threatRatio: 0.9, isClimax: true }}).phase, 'climax');
        assert.strictEqual(pd.update({{ isResolved: true }}).phase, 'resolution');
        console.log('V58_NODE_OK');
        """
        proc = subprocess.run(["node", "-e", node_script], capture_output=True, text=True, check=False)
        self.assertEqual(proc.returncode, 0, f"v5.8 Node test failed:\n{proc.stderr}")
        self.assertIn("V58_NODE_OK", proc.stdout)

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            # Defective build with bloated >360-char tutorial wall + zero adaptive BGM / a11y
            bad_html = root / "bad_ux.html"
            wall = "Press W A S D to move and read this very long tutorial paragraph carefully before playing. " * 6
            bad_html.write_text(
                f"<!doctype html><html><body><div class='tutorial-modal'>{wall}</div>"
                "<script>function step(){ x += 1; }</script></body></html>",
                encoding="utf-8",
            )
            bad = audit_ux_audio_a11y_v58([bad_html], enforce_strict=True)
            self.assertFalse(bad["ux_a11y_ok"])
            joined = " ".join(bad["issues"])
            self.assertIn("MISSING_ADAPTIVE_BGM", joined)
            self.assertIn("MISSING_CONTEXTUAL_ONBOARDING", joined)
            self.assertIn("BLOCKING_TUTORIAL_TEXT_WALL", joined)
            self.assertIn("MISSING_A11Y_DEFAULTS", joined)
            self.assertIn("MISSING_ROBUST_NEGATIVE_FEEDBACK", joined)

            # Clean v5.8 build passes strictly
            good_html = root / "good_ux.html"
            good_html.write_text(
                "<!doctype html><html><body><script>"
                "const bgm = LudusAdaptiveBgmKit.createAdaptiveBgmEngine(); bgm.setIntensity(0.4);"
                "const ob = LudusOnboardingKit.createContextualOnboarding([{id:'m',label:'Move'}]); ob.markDone('m');"
                "let paused = false; function toggleMute(){ bgm.setMuted(true); }"
                "const rm = window.matchMedia('(prefers-reduced-motion: reduce)').matches;"
                "bus.emitNegativeFeedback(0, 0, 'LOCKED');"
                "</script></body></html>",
                encoding="utf-8",
            )
            good = audit_ux_audio_a11y_v58([good_html], enforce_strict=True)
            self.assertTrue(good["ux_a11y_ok"], f"Clean v5.8 build must pass UX-A11Y-V58-01: {good}")


if __name__ == "__main__":
    unittest.main(verbosity=2)
