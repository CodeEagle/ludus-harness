#!/usr/bin/env python3
"""
LUDUS-HARNESS v8.15 — Regression Suite for 7-Genre Orchestrator (Fighting + Track-D HD-2D)
& Track-D Godot Commercial Triangulation Alignment
(`verifiers/test_ludus_v815_orchestrator_and_triangulation.py`)
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
from PIL import Image

VERIFIERS_DIR = Path(__file__).resolve().parent
DESIGN_V2_DIR = VERIFIERS_DIR.parent
ORCH_DIR = DESIGN_V2_DIR / "orchestrator"
DISPATCHER_PY = ORCH_DIR / "ludus_multi_agent_dispatcher.py"
TRIANGULATION_PY = VERIFIERS_DIR / "ludus_v6_triangulation_audit.py"

for p in (str(VERIFIERS_DIR), str(ORCH_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

from ludus_multi_agent_dispatcher import (
    infer_genre_from_prompt,
    verify_wave1_completion,
)
from ludus_v6_triangulation_audit import run_v6_triangulation_audit


class TestLudusV815OrchestratorAndTriangulation(unittest.TestCase):
    def test_infer_genre_from_prompt_all_seven_genres(self) -> None:
        cases = [
            ("做一个八方旅人风格的 HD-2D 回合制 RPG，带 Break & Boost", "jrpg_hd2d"),
            ("Octopath-like Godot 4 RPG with 3D pixel diorama", "jrpg_hd2d"),
            ("写一款街霸与拳皇风格的 2D 格斗游戏，支持搓招和立回", "fighting_2d"),
            ("Street Fighter / Guilty Gear 1v1 duel fighting game", "fighting_2d"),
            ("做一个浮世绘百鬼夜行塔防游戏，多防御塔升级", "tower_defense"),
            ("东方风弹幕射击割草幸存者游戏", "shmup_survivors"),
            ("高燃 BPM 音乐节奏音游，带原生谱面", "rhythm"),
            ("肉鸽卡牌构筑策略游戏 deckbuilder", "ccg_strategy_avg"),
            ("横版像素动作恶魔城冒险", "platformer_action"),
        ]
        for prompt, expected in cases:
            with self.subTest(prompt=prompt):
                self.assertEqual(infer_genre_from_prompt(prompt), expected)

    def test_dispatcher_dry_run_fighting_2d_and_jrpg_hd2d(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            # 1. fighting_2d dry-run
            fg_proj = Path(td) / "fg_demo"
            proc_fg = subprocess.run(
                [
                    sys.executable,
                    str(DISPATCHER_PY),
                    "--project-root",
                    str(fg_proj),
                    "--project-tag",
                    "FightV815",
                    "--genre",
                    "fighting_2d",
                    "--backend",
                    "agy-cli",
                    "--wave",
                    "all",
                    "--game-prompt",
                    "街霸风 2D 格斗游戏",
                    "--dry-run",
                ],
                capture_output=True,
                text=True,
                check=True,
            )
            fg_out = json.loads(proc_fg.stdout.strip().splitlines()[-1])
            self.assertEqual(fg_out["status"], "LUDUS_V43_DISPATCHED")
            self.assertEqual(fg_out["harness_version"], "8.15")
            self.assertEqual(fg_out["genre"], "fighting_2d")

            fg_manifest = json.loads((fg_proj / "orchestration_manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(fg_manifest["schema"], "ludus.multi_agent_orchestration.v4.5")
            self.assertEqual(fg_manifest["harness_version"], "8.15")
            self.assertEqual(fg_manifest["genre"], "fighting_2d")

            fg_w1 = (fg_proj / "tracks" / "wave1_toy_mechanics" / "PROMPT.md").read_text(encoding="utf-8")
            self.assertIn("fighting_2d_feel_probe.py", fg_w1)
            self.assertIn("MOVES", fg_w1)
            self.assertIn("createMatch", fg_w1)
            self.assertNotIn("F3_VARIABLE_JUMP_CUT", fg_w1)

            # 2. jrpg_hd2d Track-D dry-run
            hd_proj = Path(td) / "hd2d_demo"
            proc_hd = subprocess.run(
                [
                    sys.executable,
                    str(DISPATCHER_PY),
                    "--project-root",
                    str(hd_proj),
                    "--project-tag",
                    "HD2DV815",
                    "--genre",
                    "jrpg_hd2d",
                    "--backend",
                    "agy-cli",
                    "--wave",
                    "all",
                    "--game-prompt",
                    "八方旅人风 Godot 4 HD-2D JRPG",
                    "--dry-run",
                ],
                capture_output=True,
                text=True,
                check=True,
            )
            hd_out = json.loads(proc_hd.stdout.strip().splitlines()[-1])
            self.assertEqual(hd_out["status"], "LUDUS_V43_DISPATCHED")
            self.assertEqual(hd_out["harness_version"], "8.15")
            self.assertEqual(hd_out["genre"], "jrpg_hd2d")

            hd_manifest = json.loads((hd_proj / "orchestration_manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(hd_manifest["schema"], "ludus.multi_agent_orchestration.v4.5")
            self.assertEqual(hd_manifest["genre"], "jrpg_hd2d")
            slugs = [a["track"] for a in hd_manifest["agents"]]
            self.assertEqual(
                slugs,
                [
                    "wave1_toy_mechanics",
                    "wave1_audio_clock",
                    "wave2_art_foundry",
                    "wave2_stage_integrator",
                    "wave2_carbon_audit",
                ],
            )

            hd_w1 = (hd_proj / "tracks" / "wave1_toy_mechanics" / "PROMPT.md").read_text(encoding="utf-8")
            hd_w2_art = (hd_proj / "tracks" / "wave2_art_foundry" / "PROMPT.md").read_text(encoding="utf-8")
            hd_w2_stage = (hd_proj / "tracks" / "wave2_stage_integrator" / "PROMPT.md").read_text(encoding="utf-8")
            for prompt_txt in (hd_w1, hd_w2_art, hd_w2_stage):
                self.assertNotIn("F3_VARIABLE_JUMP_CUT", prompt_txt)
                self.assertNotIn("ludus_diorama_lighting_kit.js", prompt_txt)

            self.assertIn("blender_hd2d_asset_foundry.py", hd_w2_art)
            self.assertIn("hd2d_pbr_pixel_foundry.py", hd_w2_art)
            self.assertIn("hd2d_spriteframes_foundry.py", hd_w2_art)
            self.assertIn("sync-godot-kits", hd_w2_stage)
            self.assertIn("godot_headless_builder.py", hd_w2_stage)
            self.assertIn("hd2d_godot_gate.py", hd_w2_stage)
            self.assertIn("--strict --commercial", hd_w2_stage)
            self.assertIn("hd2d_visual_parity_loop.py", hd_w2_stage)
            self.assertIn("ludus_v6_triangulation_audit.py", hd_w2_stage)

    def test_verify_wave1_completion_jrpg_hd2d_and_fighting_2d(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)

            # 1. jrpg_hd2d fails when SPACE_TIME_LOCK.json and docs/ are missing
            res_missing = verify_wave1_completion(root, "jrpg_hd2d")
            self.assertFalse(res_missing["wave1_verified"])
            self.assertFalse(res_missing["docs_check"]["docs_ok"])
            self.assertEqual(len(res_missing["docs_check"]["missing_docs"]), 4)

            # 2. Populate valid SPACE_TIME_LOCK.json + docs/ 4-pack -> passes WITHOUT any sim_core.js!
            (root / "docs").mkdir(parents=True)
            for doc_name in ("PROJECT_SPEC.md", "ASSET_MANIFEST.md", "MILESTONES.md", "PROGRESS_LOG.md"):
                (root / "docs" / doc_name).write_text(f"# {doc_name}\n", encoding="utf-8")

            valid_lock = {
                "genre": "jrpg_hd2d",
                "party_roster": [{"id": "hero", "role": "swordsman"}, {"id": "mage", "role": "scholar"}],
                "weakness_taxonomy": {"physical": ["sword", "lance"], "elemental": ["fire", "ice", "lightning"]},
                "bp_boost_multipliers": {"0": 1.0, "1": 1.65, "2": 2.35, "3": 3.1},
                "cost_curve": {
                    "mode": "pvp_identity",
                    "anchor_weights": {"hp": 1.0, "dps": 5.0},
                    "items": [
                        {"id": "scout", "cost": 100, "benefits": {"hp": 50, "dps": 10}},
                        {"id": "knight", "cost": 200, "benefits": {"hp": 110, "dps": 18}},
                        {"id": "champion", "cost": 300, "benefits": {"hp": 160, "dps": 28}},
                    ],
                },
                "payoff_matrix": {
                    "labels": ["Break", "Guard", "Boost"],
                    "matrix": [[0, 1, -1], [-1, 0, 1], [1, -1, 0]],
                },
                "level_topology": {
                    "avatar_unit": 32,
                    "viewport_w": 1280,
                    "max_jump_dist": 180,
                    "rooms": [
                        {"id": "town", "width": 160, "kind": "start", "hazard_density": 0.05},
                        {"id": "gate", "width": 72, "kind": "threshold", "hazard_density": 0.15},
                        {"id": "sanctum", "width": 480, "kind": "combat", "hazard_density": 0.65, "refuge_ratio": 0.30},
                        {"id": "shrine", "width": 200, "kind": "vault", "hazard_density": 0.25, "reward_tag": "relic"},
                    ],
                    "edges": [["town", "gate"], ["gate", "sanctum"], ["sanctum", "shrine"], ["town", "sanctum"]],
                    "visual_sightlines": [["town", "sanctum"]],
                    "gaps": [90, 120],
                },
                "scene_manifest": {"scenes": ["town_plaza.tscn", "ancient_sanctum.tscn"]},
            }
            (root / "SPACE_TIME_LOCK.json").write_text(json.dumps(valid_lock, indent=2), encoding="utf-8")

            res_ok = verify_wave1_completion(root, "jrpg_hd2d")
            self.assertTrue(res_ok["wave1_verified"], res_ok)
            self.assertTrue(res_ok["docs_check"]["docs_ok"])
            self.assertTrue(res_ok["balance_and_level"]["cost_curve"]["transitive_ok"])
            self.assertTrue(res_ok["balance_and_level"]["payoff_matrix"]["intransitive_ok"])
            self.assertTrue(res_ok["balance_and_level"]["level_topology"]["level_arch_ok"])

            # 3. fighting_2d invokes fighting_2d_feel_probe and fails cleanly when sim_core.js is absent
            fg_root = Path(td) / "fg_missing"
            fg_root.mkdir()
            (fg_root / "SPACE_TIME_LOCK.json").write_text(json.dumps({"genre": "fighting_2d"}), encoding="utf-8")
            fg_res = verify_wave1_completion(fg_root, "fighting_2d")
            self.assertFalse(fg_res["wave1_verified"])
            self.assertFalse(fg_res["live_feel_probe"]["fighting_feel_ok"])
            self.assertTrue(any("MISSING_SIM_CORE" in i for i in fg_res["live_feel_probe"]["issues"]))

    def test_v6_triangulation_audit_godot_commercial_alignment(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            gdir = root / "godot_project"
            (gdir / "scripts").mkdir(parents=True)
            (root / "audit").mkdir(parents=True)

            # Minimal pure-Godot project (NO dist/index.html, NO tracks/*.js!)
            # Deliberately lacks adaptive BGM, 3D combat juice, title flow, and has unsafe disk load + air-wall clamps.
            (gdir / "project.godot").write_text(
                "config_version=5\n[rendering]\ntextures/canvas_textures/default_texture_filter=0\n",
                encoding="utf-8",
            )
            (gdir / "scripts" / "player.gd").write_text(
                """
                extends Node3D
                var pitch_degrees := -29.0
                var fov := 24.0
                func _physics_process(delta):
                    var d = Input.get_vector("ui_left", "ui_right", "ui_up", "ui_down")
                    position.x = clampf(position.x + d.x, -5.0, 5.0)
                    position.z = clampf(position.z + d.y, -5.0, 5.0)
                    var bad_img = Image.load_from_file("res://assets/floor.png")
                """,
                encoding="utf-8",
            )

            # Add North-Star and live screenshot to exercise Pillar 1 hd2d_visual_parity_loop wiring
            ns_arr = np.full((180, 320, 3), [190, 170, 140], dtype=np.uint8)
            ns_arr[:45, :] = [95, 120, 165]
            Image.fromarray(ns_arr, "RGB").save(root / "audit" / "north_star_style_frame.png")

            live_arr = np.full((180, 320, 3), [25, 25, 30], dtype=np.uint8)
            Image.fromarray(live_arr, "RGB").save(root / "audit" / "live_overworld.png")

            report = run_v6_triangulation_audit(
                root,
                genre="jrpg_hd2d",
                round_num=1,
                enforce_strict=True,
                enforce_commercial=True,
            )
            self.assertEqual(report["pillars_total"], 7)
            self.assertFalse(report["overall_ok"])

            by_num = {int(p["pillar"].split(".", 1)[0]): p for p in report["pillars"]}

            # Pillar 1 surfaces hd2d_visual_parity_loop score and gap
            self.assertIn("hd2d_parity", by_num[1]["metrics"])
            self.assertFalse(by_num[1]["metrics"]["hd2d_parity"]["parity_ok"])
            self.assertTrue(any("HD2D_VISUAL_PARITY_GAP" in i for i in by_num[1]["issues"]))

            # Pillar 3 surfaces Godot feel/audio/VFX issues (NOT empty-JS vacuous pass!)
            self.assertEqual(by_num[3]["metrics"]["engine"], "godot_4")
            self.assertEqual(by_num[3]["status"], "FAIL")
            self.assertTrue(any("HD2D_JUICE_MISSING_3D_COMBAT_FEEDBACK" in i for i in by_num[3]["issues"]))
            self.assertTrue(any("HD2D_AUDIO_MISSING_ADAPTIVE_BGM" in i for i in by_num[3]["issues"]))

            # Pillar 4 surfaces Godot UX/title issues (NOT empty-JS vacuous pass!)
            self.assertEqual(by_num[4]["metrics"]["engine"], "godot_4")
            self.assertEqual(by_num[4]["status"], "FAIL")
            self.assertTrue(any("HD2D_JUICE_MISSING_TITLE_FLOW" in i for i in by_num[4]["issues"]))

            # Pillar 5 surfaces Godot physics boundary & export IO issues (NOT empty-JS vacuous pass!)
            self.assertEqual(by_num[5]["metrics"]["engine"], "godot_4")
            self.assertEqual(by_num[5]["status"], "FAIL")
            self.assertTrue(by_num[5]["metrics"]["unsafe_export_io_detected"])
            self.assertFalse(by_num[5]["metrics"]["has_zero_invisible_walls_physics"])
            self.assertTrue(any("HD2D_EXPORT_IO_UNSAFE_DISK_LOAD" in i for i in by_num[5]["issues"]))
            self.assertTrue(any("HD2D_ENV_BOUNDARY_PHYSICS_VIOLATION" in i for i in by_num[5]["issues"]))

            # Pillar 7 propagates enforce_commercial=True so commercial checks become hard issues!
            self.assertTrue(by_num[7]["metrics"]["enforce_commercial"])
            self.assertTrue(any("HD2D_AUDIO_MISSING_ADAPTIVE_BGM" in i for i in by_num[7]["issues"]))
            self.assertTrue(any("HD2D_JUICE_MISSING_3D_COMBAT_FEEDBACK" in i for i in by_num[7]["issues"]))

            # Verify CLI accepts --commercial and returns non-zero on commercial failures
            proc = subprocess.run(
                [
                    sys.executable,
                    str(TRIANGULATION_PY),
                    "--project-root",
                    str(root),
                    "--genre",
                    "jrpg_hd2d",
                    "--strict",
                    "--commercial",
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc.returncode, 1)
            cli_out = json.loads(proc.stdout)
            self.assertFalse(cli_out["overall_ok"])
            self.assertEqual(cli_out["pillars_total"], 7)


if __name__ == "__main__":
    unittest.main(verbosity=2)
