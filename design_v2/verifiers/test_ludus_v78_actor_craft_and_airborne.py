#!/usr/bin/env python3
"""
Regression & Anti-Goodhart test suite for LUDUS-HARNESS v7.8
(`actor_craft_and_airborne_gate.py`: `ACTOR-LAYER-SEPARATION-01` & `AIRBORNE-ARC-PHASE-01`).
"""
from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

import numpy as np

VERIFIERS_DIR = Path(__file__).resolve().parent
REPO_ROOT = VERIFIERS_DIR.parent.parent
if str(VERIFIERS_DIR) not in sys.path:
    sys.path.insert(0, str(VERIFIERS_DIR))

from actor_craft_and_airborne_gate import (
    evaluate_actor_layer_separation,
    evaluate_airborne_arc_phase,
)


def _make_layered_actor_rgba() -> np.ndarray:
    """Synthetic well-layered actor sprite: sunlit head, ivory shirt + warm camel coat, dark indigo legs."""
    img = np.zeros((96, 64, 4), dtype=np.uint8)
    # Head (upper band)
    img[12:28, 24:40] = [222, 174, 140, 255]
    # Torso: camel coat flanking bright ivory shirt
    img[28:58, 18:46] = [156, 120, 82, 255]
    img[30:54, 27:37] = [238, 232, 218, 255]
    # Belt
    img[55:59, 19:45] = [110, 62, 34, 255]
    # Dark indigo trousers (lower band)
    img[59:88, 20:44] = [44, 60, 84, 255]
    return img


def _make_monochrome_blob_rgba() -> np.ndarray:
    """Anti-Goodhart negative: dark muddy monochrome blob with unreadable clothing layers."""
    img = np.zeros((96, 64, 4), dtype=np.uint8)
    img[12:88, 20:44] = [28, 32, 36, 255]
    return img


def _make_wireframe_crushed_rgba() -> np.ndarray:
    """Anti-Goodhart negative: pitch-black interior with bright 1px outer rim streaks."""
    img = np.zeros((96, 64, 4), dtype=np.uint8)
    img[12:88, 20:44] = [10, 12, 14, 255]
    # Bright 1px silhouette rim
    img[12, 20:44] = [245, 220, 140, 255]
    img[87, 20:44] = [245, 220, 140, 255]
    img[12:88, 20] = [245, 220, 140, 255]
    img[12:88, 43] = [245, 220, 140, 255]
    return img


def _make_valid_airborne_spec() -> dict:
    return {
        "name": "generic_actor",
        "animations": [
            {
                "name": "jump",
                "loop": False,
                "role": "airborne",
                "frames": [
                    {"phase": "launch", "duration_frames": 2, "pose": {"root.loc_z": 0.02, "hip_f.rot_y": -60.0, "knee_f.rot_y": 80.0, "hip_b.rot_y": 30.0, "knee_b.rot_y": 10.0, "sh_f.rot_y": -48.0, "head.rot_y": -12.0}},
                    {"phase": "climb", "duration_frames": 3, "pose": {"root.loc_z": 0.03, "hip_f.rot_y": -64.0, "knee_f.rot_y": 82.0, "hip_b.rot_y": 32.0, "knee_b.rot_y": 24.0, "sh_f.rot_y": -26.0, "head.rot_y": -8.0}},
                    {"phase": "float", "duration_frames": 3, "pose": {"root.loc_z": 0.04, "hip_f.rot_y": -50.0, "knee_f.rot_y": 64.0, "hip_b.rot_y": 20.0, "knee_b.rot_y": 44.0, "sh_f.rot_y": -14.0, "head.rot_y": -2.0}},
                    {"phase": "crest", "duration_frames": 3, "pose": {"root.loc_z": 0.05, "hip_f.rot_y": -34.0, "knee_f.rot_y": 42.0, "hip_b.rot_y": 18.0, "knee_b.rot_y": 54.0, "sh_f.rot_y": -18.0, "head.rot_y": 8.0}},
                ],
            },
            {
                "name": "fall",
                "loop": True,
                "role": "air",
                "frames": [
                    {"phase": "fall_0", "duration_frames": 4, "pose": {"root.loc_z": 0.05, "hip_f.rot_y": -24.0, "knee_f.rot_y": 26.0, "hip_b.rot_y": 20.0, "knee_b.rot_y": 66.0, "sh_f.rot_y": -20.0, "head.rot_y": 14.0}},
                    {"phase": "fall_1", "duration_frames": 4, "pose": {"root.loc_z": 0.06, "hip_f.rot_y": -28.0, "knee_f.rot_y": 30.0, "hip_b.rot_y": 24.0, "knee_b.rot_y": 72.0, "sh_f.rot_y": -14.0, "head.rot_y": 15.0}},
                ],
            },
            {
                "name": "land",
                "loop": False,
                "role": "land",
                "frames": [
                    {"phase": "touch", "duration_frames": 2, "pose": {"root.loc_z": -0.06}},
                    {"phase": "absorb", "duration_frames": 3, "pose": {"root.loc_z": -0.16}},
                    {"phase": "rise", "duration_frames": 3, "pose": {"root.loc_z": -0.03}},
                ],
            },
        ],
    }


class TestLudusV78ActorCraftAndAirborne(unittest.TestCase):
    def test_layered_actor_passes(self) -> None:
        res = evaluate_actor_layer_separation(_make_layered_actor_rgba())
        self.assertTrue(res["passed"], f"Expected layered actor to pass, got {res}")
        self.assertGreaterEqual(res["metrics"]["oklab_l_span"], 0.24)
        self.assertGreaterEqual(res["metrics"]["max_zone_oklab_de"], 0.10)

    def test_monochrome_blob_rejected(self) -> None:
        res = evaluate_actor_layer_separation(_make_monochrome_blob_rgba())
        self.assertFalse(res["passed"])
        joined = " ".join(res["violations"])
        self.assertIn("ACTOR_FLAT_VALUE_BLOB", joined)
        self.assertIn("ACTOR_UNIFORM_BODY_ZONES", joined)

    def test_wireframe_crushed_interior_rejected(self) -> None:
        res = evaluate_actor_layer_separation(_make_wireframe_crushed_rgba())
        self.assertFalse(res["passed"])
        joined = " ".join(res["violations"])
        self.assertIn("ACTOR_CRUSHED_DARK_INTERIOR", joined)

    def test_valid_airborne_spec_and_synced_trace_pass(self) -> None:
        spec = _make_valid_airborne_spec()
        trace = [
            {"vy": 9.2, "clip": "jump", "frameIndex": 0},
            {"vy": 7.6, "clip": "jump", "frameIndex": 0},
            {"vy": 6.1, "clip": "jump", "frameIndex": 1},
            {"vy": 4.4, "clip": "jump", "frameIndex": 2},
            {"vy": 2.4, "clip": "jump", "frameIndex": 2},
            {"vy": 0.9, "clip": "jump", "frameIndex": 3},
            {"vy": -2.0, "clip": "fall", "frameIndex": 0},
        ]
        res = evaluate_airborne_arc_phase(spec, runtime_trace=trace)
        self.assertTrue(res["passed"], f"Expected valid airborne spec/trace to pass, got {res}")

    def test_premature_ascent_freeze_rejected(self) -> None:
        spec = _make_valid_airborne_spec()
        # Simulates the old bug: jump finishes all frames in first 0.20s and freezes on last frame at vy=6.5!
        bad_trace = [
            {"vy": 9.2, "clip": "jump", "frameIndex": 0},
            {"vy": 8.4, "clip": "jump", "frameIndex": 1},
            {"vy": 7.4, "clip": "jump", "frameIndex": 2},
            {"vy": 6.5, "clip": "jump", "frameIndex": 3},
            {"vy": 4.2, "clip": "jump", "frameIndex": 3},
            {"vy": 1.8, "clip": "jump", "frameIndex": 3},
        ]
        res = evaluate_airborne_arc_phase(spec, runtime_trace=bad_trace)
        self.assertFalse(res["passed"])
        self.assertTrue(any("AIRBORNE_PREMATURE_ASCENT_FREEZE" in v for v in res["violations"]))

    def test_identical_jump_fall_and_overcollapsed_landing_rejected(self) -> None:
        spec = _make_valid_airborne_spec()
        # Make fall nearly identical to jump & collapse landing to -0.34m
        spec["animations"][1]["frames"] = [dict(spec["animations"][0]["frames"][2])]
        spec["animations"][2]["frames"][1]["pose"]["root.loc_z"] = -0.34
        res = evaluate_airborne_arc_phase(spec)
        self.assertFalse(res["passed"])
        joined = " ".join(res["violations"])
        self.assertIn("AIRBORNE_IDENTICAL_ASCENT_DESCENT", joined)
        self.assertIn("AIRBORNE_OVERCOLLAPSED_LANDING", joined)

    def test_real_neon_echo_hero_spec_and_sprite_if_present(self) -> None:
        spec_path = REPO_ROOT / "games" / "neon_echo_25d" / "characters" / "hero.character.json"
        sprite_path = REPO_ROOT / "games" / "neon_echo_25d" / "public" / "assets" / "hero_albedo.png"
        atlas_path = REPO_ROOT / "games" / "neon_echo_25d" / "public" / "assets" / "hero_atlas.json"
        if not (spec_path.is_file() and sprite_path.is_file() and atlas_path.is_file()):
            self.skipTest("hero assets not present in repo")
        spec = json.loads(spec_path.read_text(encoding="utf-8"))
        atlas = json.loads(atlas_path.read_text(encoding="utf-8"))
        idle_rect = atlas["animations"]["idle"]["frames"][0]["rect"]
        res_layer = evaluate_actor_layer_separation(sprite_path, cell_rect=idle_rect)
        res_air = evaluate_airborne_arc_phase(spec)
        self.assertTrue(res_layer["passed"], f"Real hero sprite failed layer separation: {res_layer}")
        self.assertTrue(res_air["passed"], f"Real hero spec failed airborne arc: {res_air}")


if __name__ == "__main__":
    unittest.main()
