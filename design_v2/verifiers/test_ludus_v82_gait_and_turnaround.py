#!/usr/bin/env python3
"""
LUDUS-HARNESS v8.2 — Regression & Anti-Goodhart Tests for
G-6 (`ANATOMICAL-GAIT-SANITY-01`, `evaluate_anatomical_gait_sanity`) and
automatic suite/CLI wiring in `character_craft_and_raster_gate.py`.
"""
from __future__ import annotations

import contextlib
import copy
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any, Dict

import numpy as np
from PIL import Image

VERIFIERS_DIR = Path(__file__).resolve().parent
if str(VERIFIERS_DIR) not in sys.path:
    sys.path.insert(0, str(VERIFIERS_DIR))

from character_craft_and_raster_gate import (
    DEFAULT_G6_THRESHOLDS,
    SUBGATE_G6_GAIT_SANITY,
    evaluate_anatomical_gait_sanity,
    evaluate_character_atlas_suite,
    evaluate_character_craft_and_raster_suite,
    main as gate_cli_main,
)
from test_ludus_v81_character_craft_and_motion import _make_clean_humanoid_cell


def _make_healthy_gait_atlas_meta() -> Dict[str, Any]:
    """
    Synthesize a healthy, biomechanically valid human atlas manifest covering
    idle, walk, run, jump, shoot, and multi-stage melee combos.
    """
    return {
        "outfit_id": "baseline_v82",
        "outline_mode": "inward_selout",
        "cell_w": 96,
        "cell_h": 128,
        "foot_baseline_px": 123.0,
        "texel_density_tpm": 48,
        # Head: 14x14 (aspect=1.00 <= 1.22), top=39, foot_baseline=123 -> body_h=84 -> head/body=0.1667
        "focal_bbox_px": [41, 39, 14, 14],
        "animations": {
            "idle": {
                "loop": True,
                "frames": [
                    {
                        "index": 0,
                        "rect": [0, 0, 96, 128],
                        "duration_frames": 8,
                        "focal_bbox_px": [41, 39, 14, 14],
                        "joint_angles": {
                            "knee_l_deg": 4.0,
                            "knee_r_deg": 7.0,
                            "elbow_l_deg": 18.0,
                            "elbow_r_deg": 20.0,
                            "shoulder_raise_l_deg": 10.0,
                            "shoulder_raise_r_deg": 12.0,
                        },
                    },
                    {
                        "index": 1,
                        "rect": [96, 0, 96, 128],
                        "duration_frames": 8,
                        "joint_angles": {
                            "knee_l_deg": 6.0,
                            "knee_r_deg": 9.0,
                            "elbow_l_deg": 20.0,
                            "elbow_r_deg": 22.0,
                            "shoulder_raise_l_deg": 12.0,
                            "shoulder_raise_r_deg": 14.0,
                        },
                    },
                ],
            },
            "walk": {
                "loop": True,
                "ref_speed_mps": 1.8,
                "frames": [
                    {
                        "index": 0,
                        "duration_frames": 4,
                        "joint_angles": {
                            "knee_l_deg": 5.0,
                            "knee_r_deg": 28.0,
                            "elbow_l_deg": 25.0,
                            "elbow_r_deg": 32.0,
                        },
                    },
                    {
                        "index": 1,
                        "duration_frames": 4,
                        "joint_angles": {
                            "knee_l_deg": 14.0,
                            "knee_r_deg": 62.0,
                            "elbow_l_deg": 28.0,
                            "elbow_r_deg": 35.0,
                        },
                    },
                    {
                        "index": 2,
                        "duration_frames": 4,
                        "joint_angles": {
                            "knee_l_deg": 26.0,
                            "knee_r_deg": 6.0,
                            "elbow_l_deg": 34.0,
                            "elbow_r_deg": 24.0,
                        },
                    },
                    {
                        "index": 3,
                        "duration_frames": 4,
                        "joint_angles": {
                            "knee_l_deg": 58.0,
                            "knee_r_deg": 15.0,
                            "elbow_l_deg": 30.0,
                            "elbow_r_deg": 26.0,
                        },
                    },
                ],
            },
            "run": {
                "loop": True,
                "ref_speed_mps": 6.2,
                "frames": [
                    {
                        "index": 0,
                        "duration_frames": 3,
                        "joint_angles": {
                            "knee_l_deg": 18.0,
                            "knee_r_deg": 95.0,
                            "elbow_l_deg": 82.0,
                            "elbow_r_deg": 88.0,
                        },
                    },
                    {
                        "index": 1,
                        "duration_frames": 3,
                        "joint_angles": {
                            "knee_l_deg": 42.0,
                            "knee_r_deg": 34.0,
                            "elbow_l_deg": 85.0,
                            "elbow_r_deg": 85.0,
                        },
                    },
                    {
                        "index": 2,
                        "duration_frames": 3,
                        "joint_angles": {
                            "knee_l_deg": 92.0,
                            "knee_r_deg": 16.0,
                            "elbow_l_deg": 88.0,
                            "elbow_r_deg": 82.0,
                        },
                    },
                ],
            },
            "jump": {
                "loop": False,
                "frames": [
                    {
                        "index": 0,
                        "phase": "takeoff",
                        "duration_frames": 3,
                        "joint_angles": {
                            "knee_l_deg": 44.0,
                            "knee_r_deg": 36.0,
                            "shoulder_raise_l_deg": 54.0,
                            "shoulder_raise_r_deg": 62.0,
                        },
                    },
                    {
                        "index": 1,
                        "phase": "apex",
                        "duration_frames": 4,
                        "joint_angles": {
                            "knee_l_deg": 86.0,
                            "knee_r_deg": 64.0,
                            "shoulder_raise_l_deg": 72.0,
                            "shoulder_raise_r_deg": 78.0,
                        },
                    },
                ],
            },
            "shoot": {
                "loop": False,
                "frames": [
                    {
                        "index": 0,
                        "phase": "draw",
                        "duration_frames": 2,
                        "joint_angles": {
                            "elbow_r_deg": 55.0,
                            "shoulder_raise_r_deg": 40.0,
                            "aim_pitch_deg": -28.0,
                        },
                    },
                    {
                        "index": 1,
                        "phase": "aim",
                        "duration_frames": 3,
                        "joint_angles": {
                            "elbow_r_deg": 18.0,
                            "shoulder_raise_r_deg": 88.0,
                            "aim_pitch_deg": 4.0,
                        },
                    },
                    {
                        "index": 2,
                        "phase": "fire",
                        "duration_frames": 3,
                        "joint_angles": {
                            "elbow_r_deg": 22.0,
                            "shoulder_raise_r_deg": 92.0,
                            "aim_pitch_deg": 7.0,
                        },
                    },
                    {
                        "index": 3,
                        "phase": "recoil",
                        "duration_frames": 3,
                        "joint_angles": {
                            "elbow_r_deg": 28.0,
                            "shoulder_raise_r_deg": 98.0,
                            "aim_pitch_deg": 14.0,
                        },
                    },
                ],
            },
            "combo1": {
                "loop": False,
                "contact_frame": 1,
                "startup_ticks": 3,
                "frames": [
                    {
                        "index": 0,
                        "phase": "anticipation",
                        "duration_frames": 3,
                        "joint_angles": {
                            "elbow_l_deg": 90.0,
                            "elbow_r_deg": 84.0,
                            "shoulder_raise_l_deg": 35.0,
                            "shoulder_raise_r_deg": 42.0,
                        },
                    },
                    {
                        "index": 1,
                        "phase": "contact",
                        "hold": True,
                        "duration_frames": 4,
                        "joint_angles": {
                            "elbow_l_deg": 88.0,
                            "elbow_r_deg": 35.0,
                            "shoulder_raise_l_deg": 32.0,
                            "shoulder_raise_r_deg": 84.0,
                        },
                    },
                    {
                        "index": 2,
                        "phase": "recovery",
                        "duration_frames": 4,
                        "joint_angles": {
                            "elbow_l_deg": 75.0,
                            "elbow_r_deg": 52.0,
                            "shoulder_raise_l_deg": 28.0,
                            "shoulder_raise_r_deg": 54.0,
                        },
                    },
                ],
            },
        },
    }


class TestLudusV82GaitAndTurnaround(unittest.TestCase):
    # ---- 1. Positive: healthy human gait & combat telemetry ----
    def test_healthy_human_gait_and_combat_telemetry_passes(self) -> None:
        meta = _make_healthy_gait_atlas_meta()
        alb, _, _ = _make_clean_humanoid_cell()
        res = evaluate_anatomical_gait_sanity(meta, albedo_atlas=alb)
        self.assertEqual(res["gate"], SUBGATE_G6_GAIT_SANITY)
        self.assertTrue(res["passed"], f"Expected healthy human gait telemetry to pass G-6: {res}")
        self.assertEqual(res["violations"], [])
        self.assertLessEqual(res["metrics"]["idle_head_aspect_wh"], DEFAULT_G6_THRESHOLDS["max_idle_head_aspect_wh"])
        self.assertGreaterEqual(
            res["metrics"]["idle_head_to_body_height_ratio"],
            DEFAULT_G6_THRESHOLDS["min_head_to_body_height_ratio"],
        )
        self.assertLessEqual(
            res["metrics"]["idle_head_to_body_height_ratio"],
            DEFAULT_G6_THRESHOLDS["max_head_to_body_height_ratio"],
        )
        self.assertEqual(res["metrics"]["clips"]["walk"]["min_knee_deg"], 5.0)
        self.assertEqual(res["metrics"]["clips"]["walk"]["max_knee_deg"], 62.0)
        self.assertEqual(res["metrics"]["clips"]["run"]["max_knee_deg"], 95.0)
        self.assertEqual(res["metrics"]["clips"]["jump"]["max_shoulder_raise_deg"], 78.0)
        self.assertEqual(res["metrics"]["clips"]["shoot"]["max_abs_aim_pitch_deg"], 7.0)

    # ---- 2. Negative: comical HURRAY overhead jump arms ----
    def test_blocks_comical_overhead_hurray_jump_arms(self) -> None:
        meta = _make_healthy_gait_atlas_meta()
        meta["animations"]["jump"]["frames"][1]["joint_angles"]["shoulder_raise_r_deg"] = 145.0
        meta["animations"]["jump"]["frames"][1]["joint_angles"]["shoulder_raise_l_deg"] = 142.0
        res = evaluate_anatomical_gait_sanity(meta)
        self.assertFalse(res["passed"])
        self.assertTrue(
            any("GAIT_OVERHEAD_JUMP_ARMS" in v for v in res["violations"]),
            f"Expected GAIT_OVERHEAD_JUMP_ARMS, got: {res}",
        )

    # ---- 3. Negative: sky-shooting non-horizontal aim ----
    def test_blocks_sky_shooting_non_horizontal_aim(self) -> None:
        meta = _make_healthy_gait_atlas_meta()
        meta["animations"]["shoot"]["frames"][1]["joint_angles"]["aim_pitch_deg"] = 34.0
        meta["animations"]["shoot"]["frames"][2]["joint_angles"]["aim_pitch_deg"] = 34.0
        res = evaluate_anatomical_gait_sanity(meta)
        self.assertFalse(res["passed"])
        self.assertTrue(
            any("GAIT_NON_HORIZONTAL_SHOOT_AIM" in v for v in res["violations"]),
            f"Expected GAIT_NON_HORIZONTAL_SHOOT_AIM, got: {res}",
        )

    # ---- 4. Negative: stiff-kneed penguin walk ----
    def test_blocks_stiff_kneed_penguin_walk(self) -> None:
        meta = _make_healthy_gait_atlas_meta()
        meta["animations"]["walk"]["frames"] = [
            {"index": 0, "duration_frames": 4, "joint_angles": {"knee_l_deg": 12.0, "knee_r_deg": 18.0}},
            {"index": 1, "duration_frames": 4, "joint_angles": {"knee_l_deg": 24.0, "knee_r_deg": 14.0}},
            {"index": 2, "duration_frames": 4, "joint_angles": {"knee_l_deg": 16.0, "knee_r_deg": 22.0}},
        ]
        res = evaluate_anatomical_gait_sanity(meta)
        self.assertFalse(res["passed"])
        self.assertTrue(
            any("GAIT_STIFF_WALK_KNEES" in v for v in res["violations"]),
            f"Expected GAIT_STIFF_WALK_KNEES, got: {res}",
        )
        self.assertAlmostEqual(res["metrics"]["clips"]["walk"]["knee_excursion_deg"], 12.0, places=2)

    # ---- 5. Negative: hanging-shin / straight-arm run ----
    def test_blocks_flat_recovery_and_straight_arm_run(self) -> None:
        meta = _make_healthy_gait_atlas_meta()
        meta["animations"]["run"]["frames"] = [
            {
                "index": 0,
                "duration_frames": 3,
                "joint_angles": {"knee_l_deg": 20.0, "knee_r_deg": 45.0, "elbow_l_deg": 15.0, "elbow_r_deg": 15.0},
            },
            {
                "index": 1,
                "duration_frames": 3,
                "joint_angles": {"knee_l_deg": 44.0, "knee_r_deg": 18.0, "elbow_l_deg": 14.0, "elbow_r_deg": 16.0},
            },
        ]
        res = evaluate_anatomical_gait_sanity(meta)
        self.assertFalse(res["passed"])
        joined = " ".join(res["violations"])
        self.assertIn("GAIT_FLAT_RUN_RECOVERY", joined)
        self.assertIn("GAIT_STRAIGHT_RUN_ELBOWS", joined)

    # ---- 6. Negative: banana-legged idle ----
    def test_blocks_banana_legged_bent_idle_knees(self) -> None:
        meta = _make_healthy_gait_atlas_meta()
        meta["animations"]["idle"]["frames"][0]["joint_angles"]["knee_l_deg"] = 32.0
        meta["animations"]["idle"]["frames"][0]["joint_angles"]["knee_r_deg"] = 30.0
        res = evaluate_anatomical_gait_sanity(meta)
        self.assertFalse(res["passed"])
        self.assertTrue(
            any("GAIT_BENT_IDLE_KNEES" in v for v in res["violations"]),
            f"Expected GAIT_BENT_IDLE_KNEES, got: {res}",
        )

    # ---- 7. Negative: caveman-snout / oversized-goggles distorted head aspect ----
    def test_blocks_distorted_wide_head_aspect_ratio(self) -> None:
        meta = _make_healthy_gait_atlas_meta()
        # 29 / 20 = 1.45 > 1.22 (while keeping head-to-body ratio reasonable if body_height_px=130)
        meta["focal_bbox_px"] = [34, 39, 29, 20]
        meta["animations"]["idle"]["frames"][0]["focal_bbox_px"] = [34, 39, 29, 20]
        meta["body_height_px"] = 130.0
        res = evaluate_anatomical_gait_sanity(meta)
        self.assertFalse(res["passed"])
        self.assertTrue(
            any("GAIT_DISTORTED_HEAD_ASPECT" in v for v in res["violations"]),
            f"Expected GAIT_DISTORTED_HEAD_ASPECT, got: {res}",
        )
        self.assertAlmostEqual(res["metrics"]["idle_head_aspect_wh"], 1.45, places=3)

    # ---- 8. Negative: head-to-body height proportion bounds ----
    def test_blocks_bobblehead_and_pinhead_proportions(self) -> None:
        meta_big = _make_healthy_gait_atlas_meta()
        # 24 / 84 = 0.2857 > 0.19
        meta_big["focal_bbox_px"] = [38, 39, 24, 24]
        meta_big["animations"]["idle"]["frames"][0]["focal_bbox_px"] = [38, 39, 24, 24]
        res_big = evaluate_anatomical_gait_sanity(meta_big)
        self.assertFalse(res_big["passed"])
        self.assertTrue(any("GAIT_HEAD_PROPORTION_OUT_OF_RANGE" in v for v in res_big["violations"]), res_big)

        meta_small = _make_healthy_gait_atlas_meta()
        # 7 / 84 = 0.0833 < 0.10
        meta_small["focal_bbox_px"] = [44, 39, 7, 7]
        meta_small["animations"]["idle"]["frames"][0]["focal_bbox_px"] = [44, 39, 7, 7]
        res_small = evaluate_anatomical_gait_sanity(meta_small)
        self.assertFalse(res_small["passed"])
        self.assertTrue(any("GAIT_HEAD_PROPORTION_OUT_OF_RANGE" in v for v in res_small["violations"]), res_small)

    # ---- 9. Negative: locked melee contact elbow & overhead melee flail ----
    def test_blocks_locked_melee_elbow_and_overhead_melee_shoulder(self) -> None:
        meta = _make_healthy_gait_atlas_meta()
        meta["animations"]["combo1"]["frames"][1]["joint_angles"]["elbow_r_deg"] = 4.0
        meta["animations"]["combo1"]["frames"][1]["joint_angles"]["shoulder_raise_r_deg"] = 132.0
        res = evaluate_anatomical_gait_sanity(meta)
        self.assertFalse(res["passed"])
        joined = " ".join(res["violations"])
        self.assertIn("GAIT_LOCKED_MELEE_ELBOW", joined)
        self.assertIn("GAIT_OVERHEAD_MELEE_SHOULDER", joined)

    # ---- 10. Negative: bent walk stance knee & excessive walk swing knee ----
    def test_blocks_bent_walk_stance_and_excessive_walk_flex(self) -> None:
        meta = _make_healthy_gait_atlas_meta()
        meta["animations"]["walk"]["frames"] = [
            {"index": 0, "duration_frames": 4, "joint_angles": {"knee_l_deg": 28.0, "knee_r_deg": 96.0}},
            {"index": 1, "duration_frames": 4, "joint_angles": {"knee_l_deg": 94.0, "knee_r_deg": 30.0}},
        ]
        res = evaluate_anatomical_gait_sanity(meta)
        self.assertFalse(res["passed"])
        joined = " ".join(res["violations"])
        self.assertIn("GAIT_BENT_WALK_STANCE_KNEE", joined)
        self.assertIn("GAIT_EXCESSIVE_WALK_KNEE_FLEX", joined)

    # ---- 11. Suite auto-wiring, backward compatibility & CLI --require-gait-sanity ----
    def test_suite_and_cli_auto_wire_g6_and_preserve_v81_compat(self) -> None:
        # Build a minimal valid atlas on disk that passes G-1..G-4
        cell_alb, cell_emi, cell_orm = _make_clean_humanoid_cell()
        cw, ch = 96, 128
        # 5 rows x 3 cols: idle, run, jump, fall, combo1
        atlas_alb = np.zeros((ch * 5, cw * 3, 4), dtype=np.uint8)
        atlas_emi = np.zeros((ch * 5, cw * 3, 4), dtype=np.uint8)
        atlas_orm = np.zeros((ch * 5, cw * 3, 4), dtype=np.uint8)

        # Row 0: idle (clean humanoid cell)
        atlas_alb[0:ch, 0:cw] = cell_alb
        atlas_emi[0:ch, 0:cw] = cell_emi
        atlas_orm[0:ch, 0:cw] = cell_orm

        # Row 1: run (slight stride variations)
        for c, dx in enumerate((-2, 0, 2)):
            atlas_alb[ch : 2 * ch, c * cw : (c + 1) * cw] = np.roll(cell_alb, dx, axis=1)

        # Row 2: jump (shifted upward significantly so airborne != run)
        for c, dy in enumerate((-8, -24, -30)):
            atlas_alb[2 * ch : 3 * ch, c * cw : (c + 1) * cw] = np.roll(cell_alb, dy, axis=0)

        # Row 3: fall (splayed wider arms + mid-air)
        fall_cell = np.roll(cell_alb, -18, axis=0)
        fall_cell[36:56, 18:78] = [120, 130, 145, 255]
        for c in range(3):
            atlas_alb[3 * ch : 4 * ch, c * cw : (c + 1) * cw] = fall_cell

        # Row 4: combo1
        atlas_alb[4 * ch : 5 * ch, 0:cw] = cell_alb
        slash_cell = cell_alb.copy()
        slash_cell[52:70, 56:88] = [190, 200, 215, 255]
        atlas_alb[4 * ch : 5 * ch, cw : 2 * cw] = slash_cell
        atlas_alb[4 * ch : 5 * ch, 2 * cw : 3 * cw] = cell_alb

        base_meta: Dict[str, Any] = {
            "outfit_id": "suite_test_v82",
            "outline_mode": "inward_selout",
            "cell_w": cw,
            "cell_h": ch,
            "foot_baseline_px": 123.0,
            "texel_density_tpm": 48,
            "focal_bbox_px": [41, 39, 14, 14],
            "files": {
                "albedo": "hero_albedo.png",
                "emission": "hero_emission.png",
                "orm": "hero_orm.png",
            },
            "animations": {
                "idle": {
                    "loop": True,
                    "frames": [{"index": 0, "rect": [0, 0, cw, ch], "duration_frames": 6}],
                },
                "run": {
                    "loop": True,
                    "ref_speed_mps": 6.2,
                    "contacts": {"foot_l": [0, 1], "foot_r": [1, 2]},
                    "frames": [
                        {"index": 0, "rect": [0, ch, cw, ch], "duration_frames": 2, "foot_l_px": [58.0, 123.0], "foot_r_px": [34.0, 114.0]},
                        {"index": 1, "rect": [cw, ch, cw, ch], "duration_frames": 2, "foot_l_px": [48.1, 123.0], "foot_r_px": [58.0, 123.0]},
                        {"index": 2, "rect": [2 * cw, ch, cw, ch], "duration_frames": 2, "foot_l_px": [36.0, 114.0], "foot_r_px": [48.1, 123.0]},
                    ],
                },
                "jump": {
                    "loop": False,
                    "frames": [
                        {"index": 0, "rect": [0, 2 * ch, cw, ch], "duration_frames": 2},
                        {"index": 1, "rect": [cw, 2 * ch, cw, ch], "duration_frames": 3},
                        {"index": 2, "rect": [2 * cw, 2 * ch, cw, ch], "duration_frames": 3},
                    ],
                },
                "fall": {
                    "loop": False,
                    "frames": [
                        {"index": 0, "rect": [0, 3 * ch, cw, ch], "duration_frames": 3},
                        {"index": 1, "rect": [cw, 3 * ch, cw, ch], "duration_frames": 3},
                        {"index": 2, "rect": [2 * cw, 3 * ch, cw, ch], "duration_frames": 3},
                    ],
                },
                "combo1": {
                    "loop": False,
                    "contact_frame": 1,
                    "startup_ticks": 3,
                    "frames": [
                        {"index": 0, "rect": [0, 4 * ch, cw, ch], "duration_frames": 3},
                        {"index": 1, "rect": [cw, 4 * ch, cw, ch], "duration_frames": 4, "hold": True},
                        {"index": 2, "rect": [2 * cw, 4 * ch, cw, ch], "duration_frames": 4},
                    ],
                },
            },
        }

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            Image.fromarray(atlas_alb, mode="RGBA").save(root / "hero_albedo.png")
            Image.fromarray(atlas_emi, mode="RGBA").save(root / "hero_emission.png")
            Image.fromarray(atlas_orm, mode="RGBA").save(root / "hero_orm.png")

            # A. Legacy v8.1 atlas (no joint_angles): G-6 skipped by default, passes suite
            legacy_json = root / "legacy_atlas.json"
            legacy_json.write_text(json.dumps(base_meta), encoding="utf-8")
            res_legacy = evaluate_character_atlas_suite(legacy_json)
            self.assertTrue(res_legacy["passed"], f"Expected v8.1 compat pass: {res_legacy}")
            self.assertNotIn(SUBGATE_G6_GAIT_SANITY, res_legacy["subgates"])

            # B. Legacy v8.1 atlas with require_gait_sanity=True -> fails missing joint_angles
            res_req = evaluate_character_craft_and_raster_suite(legacy_json, require_gait_sanity=True)
            self.assertFalse(res_req["passed"])
            self.assertIn(SUBGATE_G6_GAIT_SANITY, res_req["subgates"])
            self.assertTrue(
                any("GAIT_MISSING_JOINT_ANGLES_TELEMETRY" in v for v in res_req["violations"]),
                res_req,
            )
            buf_req = io.StringIO()
            with contextlib.redirect_stdout(buf_req):
                rc_req = gate_cli_main(["--atlas-json", str(legacy_json), "--require-gait-sanity"])
            self.assertEqual(rc_req, 1)
            self.assertFalse(json.loads(buf_req.getvalue())["passed"])

            # C. v8.2 atlas with healthy joint_angles -> G-6 auto-runs and passes
            v82_meta = copy.deepcopy(base_meta)
            v82_meta["animations"]["idle"]["frames"][0]["joint_angles"] = {"knee_l_deg": 5.0, "knee_r_deg": 7.0}
            v82_meta["animations"]["run"]["frames"][0]["joint_angles"] = {
                "knee_l_deg": 18.0, "knee_r_deg": 94.0, "elbow_l_deg": 84.0, "elbow_r_deg": 86.0
            }
            v82_meta["animations"]["jump"]["frames"][1]["joint_angles"] = {
                "shoulder_raise_l_deg": 70.0, "shoulder_raise_r_deg": 78.0
            }
            v82_meta["animations"]["combo1"]["frames"][1]["joint_angles"] = {
                "elbow_l_deg": 90.0, "elbow_r_deg": 35.0, "shoulder_raise_l_deg": 30.0, "shoulder_raise_r_deg": 84.0
            }
            v82_json = root / "v82_healthy_atlas.json"
            v82_json.write_text(json.dumps(v82_meta), encoding="utf-8")
            res_v82 = evaluate_character_atlas_suite(v82_json)
            self.assertTrue(res_v82["passed"], f"Expected v8.2 healthy atlas to pass suite with G-6: {res_v82}")
            self.assertIn(SUBGATE_G6_GAIT_SANITY, res_v82["subgates"])
            self.assertTrue(res_v82["subgates"][SUBGATE_G6_GAIT_SANITY]["passed"])
            buf_ok = io.StringIO()
            with contextlib.redirect_stdout(buf_ok):
                rc_ok = gate_cli_main(["--atlas-json", str(v82_json)])
            self.assertEqual(rc_ok, 0)
            self.assertTrue(json.loads(buf_ok.getvalue())["passed"])

            # D. v8.2 atlas with broken overhead jump arms -> G-6 auto-runs and blocks suite
            bad_meta = copy.deepcopy(v82_meta)
            bad_meta["animations"]["jump"]["frames"][1]["joint_angles"]["shoulder_raise_r_deg"] = 148.0
            bad_json = root / "v82_bad_atlas.json"
            bad_json.write_text(json.dumps(bad_meta), encoding="utf-8")
            res_bad = evaluate_character_atlas_suite(bad_json)
            self.assertFalse(res_bad["passed"])
            self.assertIn(SUBGATE_G6_GAIT_SANITY, res_bad["subgates"])
            self.assertTrue(any("GAIT_OVERHEAD_JUMP_ARMS" in v for v in res_bad["violations"]), res_bad)
            buf_bad = io.StringIO()
            with contextlib.redirect_stdout(buf_bad):
                rc_bad = gate_cli_main(["--atlas-json", str(bad_json)])
            self.assertEqual(rc_bad, 1)
            self.assertFalse(json.loads(buf_bad.getvalue())["passed"])


if __name__ == "__main__":
    unittest.main()
