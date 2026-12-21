#!/usr/bin/env python3
"""
LUDUS-HARNESS v7.5 — Regression & Anti-Goodhart Tests for `ANIM-BIOMECHANICS-01`
(`verifiers/test_ludus_v75_anim_biomechanics.py`)

Verifies both:
  1. Positive case: Real articulated character specs pass all 4 first-principles biomechanics checks.
  2. Negative Goodhart probes (game-agnostic synthetic rigs):
     - Inverted run COM bob (squash higher than flight) -> HARD BLOCKED
     - Flat gliding run COM (zero vertical bounce) -> HARD BLOCKED
     - Missing ankle / 2-segment rigid leg mannequin -> HARD BLOCKED
     - Single-board rigid secondary cloth -> HARD BLOCKED
     - Zero-anticipation flat stick poke -> HARD BLOCKED
"""
from __future__ import annotations

import copy
import json
import sys
import unittest
from pathlib import Path

VERIFIERS_DIR = Path(__file__).resolve().parent
REPO_ROOT = VERIFIERS_DIR.parent.parent
if str(VERIFIERS_DIR) not in sys.path:
    sys.path.insert(0, str(VERIFIERS_DIR))

import anim_biomechanics_gate as bio_gate  # noqa: E402


def _make_synthetic_rig() -> dict:
    """Create a minimal 100% generic synthetic quadruped/biped-agnostic rig with arbitrary pivot names."""
    return {
        "schema": "ludus.character_spec.v1",
        "name": "generic_runner",
        "pivots": [
            {"id": "root", "parent": None, "loc": [0.0, 0.0, 0.0]},
            {"id": "pelvis", "parent": "root", "loc": [0.0, 0.0, 0.92]},
            {"id": "spine", "parent": "pelvis", "loc": [0.0, 0.0, 0.35]},
            {"id": "head", "parent": "spine", "loc": [0.0, 0.0, 0.38]},
            # Arm chain
            {"id": "arm_a", "parent": "spine", "loc": [0.0, 0.16, 0.28]},
            {"id": "fore_a", "parent": "arm_a", "loc": [0.0, 0.0, -0.32]},
            # Two 3-segment lower limbs (arbitrary generic IDs!)
            {"id": "leg_l1", "parent": "pelvis", "loc": [0.0, 0.10, -0.02]},
            {"id": "leg_l2", "parent": "leg_l1", "loc": [0.0, 0.0, -0.44]},
            {"id": "leg_l3", "parent": "leg_l2", "loc": [0.0, 0.0, -0.42]},
            {"id": "leg_r1", "parent": "pelvis", "loc": [0.0, -0.10, -0.02]},
            {"id": "leg_r2", "parent": "leg_r1", "loc": [0.0, 0.0, -0.44]},
            {"id": "leg_r3", "parent": "leg_r2", "loc": [0.0, 0.0, -0.42]},
            # 2-segment articulated secondary tail/cape
            {"id": "cape_seg1", "parent": "spine", "loc": [-0.14, 0.0, 0.22]},
            {"id": "cape_seg2", "parent": "cape_seg1", "loc": [0.0, 0.0, -0.35]},
        ],
        "animations": [
            {
                "name": "sprint",
                "fps": 14,
                "loop": True,
                "role": "locomotion",
                "secondary_overrides": {
                    "cape_seg1": {"bias_deg": 18.0},
                    "cape_seg2": {"bias_deg": 24.0},
                },
                "frames": [
                    {"phase": "contact_1", "duration_frames": 3, "pose": {"root.loc_z": -0.04, "leg_l1.rot_y": -35, "leg_l2.rot_y": 15, "leg_l3.rot_y": 20, "leg_r1.rot_y": 30, "leg_r2.rot_y": 50, "leg_r3.rot_y": -25}},
                    {"phase": "down_1",    "duration_frames": 2, "pose": {"root.loc_z": -0.11, "leg_l1.rot_y": -48, "leg_l2.rot_y": 65, "leg_l3.rot_y": -15, "leg_r1.rot_y": 12, "leg_r2.rot_y": 78, "leg_r3.rot_y": -10}},
                    {"phase": "squash_1",  "duration_frames": 2, "pose": {"root.loc_z": -0.13, "leg_l1.rot_y": -42, "leg_l2.rot_y": 74, "leg_l3.rot_y": -32, "leg_r1.rot_y": -6, "leg_r2.rot_y": 90, "leg_r3.rot_y": -5}},
                    {"phase": "passing_1", "duration_frames": 3, "pose": {"root.loc_z": -0.01, "leg_l1.rot_y": -4,  "leg_l2.rot_y": 22, "leg_l3.rot_y": -18, "leg_r1.rot_y": -32, "leg_r2.rot_y": 88, "leg_r3.rot_y": 10}},
                    {"phase": "drive_1",   "duration_frames": 2, "pose": {"root.loc_z":  0.01, "leg_l1.rot_y": 26,  "leg_l2.rot_y": 10, "leg_l3.rot_y": -36, "leg_r1.rot_y": -46, "leg_r2.rot_y": 62, "leg_r3.rot_y": 15}},
                    {"phase": "flight_1",  "duration_frames": 2, "pose": {"root.loc_z":  0.06, "leg_l1.rot_y": 42,  "leg_l2.rot_y": 36, "leg_l3.rot_y": -22, "leg_r1.rot_y": -48, "leg_r2.rot_y": 30, "leg_r3.rot_y": 18}},
                ],
            },
            {
                "name": "strike",
                "fps": 14,
                "loop": False,
                "role": "attack",
                "frames": [
                    {"phase": "coil",    "duration_frames": 2, "pose": {"spine.rot_z": 18, "arm_a.rot_y": 88, "fore_a.rot_y": -68}},
                    {"phase": "peak",    "duration_frames": 2, "pose": {"spine.rot_z": 28, "arm_a.rot_y": 120, "fore_a.rot_y": -80}},
                    {"phase": "snap",    "duration_frames": 2, "pose": {"spine.rot_z": -14, "arm_a.rot_y": -105, "fore_a.rot_y": -8}},
                    {"phase": "impact",  "duration_frames": 5, "hold": True, "pose": {"spine.rot_z": -20, "arm_a.rot_y": -64, "fore_a.rot_y": -10}},
                    {"phase": "recover", "duration_frames": 4, "pose": {"spine.rot_z": 0, "arm_a.rot_y": 12, "fore_a.rot_y": -26}},
                ],
            },
        ],
    }


class TestLudusV75AnimBiomechanics(unittest.TestCase):
    def test_generic_articulated_rig_passes(self) -> None:
        rig = _make_synthetic_rig()
        res = bio_gate.audit_character_biomechanics(rig)
        self.assertTrue(res["passed"], f"Expected synthetic healthy rig to pass: {res}")
        self.assertEqual(len(res["metrics"]["lower_limbs"]), 2)
        self.assertGreater(res["metrics"]["locomotion"][0]["apex_minus_squash_m"], 0.15)

    def test_blocks_inverted_run_com_bob(self) -> None:
        rig = _make_synthetic_rig()
        # Invert the COM wave: make squash HIGH (+0.07) and flight LOW (-0.08)!
        for fr in rig["animations"][0]["frames"]:
            if "down" in fr["phase"] or "squash" in fr["phase"]:
                fr["pose"]["root.loc_z"] = 0.07
            elif "flight" in fr["phase"]:
                fr["pose"]["root.loc_z"] = -0.08
        res = bio_gate.audit_character_biomechanics(rig)
        self.assertFalse(res["passed"])
        self.assertTrue(any("BIOMECH_INVERTED_RUN_COM" in v for v in res["violations"]), res["violations"])

    def test_blocks_flat_gliding_run_com(self) -> None:
        rig = _make_synthetic_rig()
        for fr in rig["animations"][0]["frames"]:
            fr["pose"]["root.loc_z"] = 0.0
        res = bio_gate.audit_character_biomechanics(rig)
        self.assertFalse(res["passed"])
        self.assertTrue(any("BIOMECH_FLAT_LOCOMOTION_COM" in v for v in res["violations"]), res["violations"])

    def test_blocks_missing_ankle_2seg_mannequin(self) -> None:
        rig = _make_synthetic_rig()
        # Remove distal ankle pivots leg_l3 and leg_r3
        rig["pivots"] = [p for p in rig["pivots"] if p["id"] not in {"leg_l3", "leg_r3"}]
        res = bio_gate.audit_character_biomechanics(rig)
        self.assertFalse(res["passed"])
        self.assertTrue(any("BIOMECH_MISSING_ANKLE_ARTICULATION" in v for v in res["violations"]), res["violations"])

    def test_blocks_single_plank_rigid_secondary(self) -> None:
        rig = _make_synthetic_rig()
        # Collapse 2-segment cape into a single rigid plank
        rig["pivots"] = [p for p in rig["pivots"] if p["id"] != "cape_seg2"]
        rig["animations"][0]["secondary_overrides"].pop("cape_seg2", None)
        res = bio_gate.audit_character_biomechanics(rig)
        self.assertFalse(res["passed"])
        self.assertTrue(any("BIOMECH_RIGID_SECONDARY_CHAIN" in v for v in res["violations"]), res["violations"])

    def test_blocks_flat_no_anticipation_action(self) -> None:
        rig = _make_synthetic_rig()
        # Monotonic tiny 5-degree poke with zero anticipation reversal
        rig["animations"][1]["frames"] = [
            {"phase": f"f{i}", "duration_frames": 2, "pose": {"arm_a.rot_y": float(i * 5)}}
            for i in range(5)
        ]
        res = bio_gate.audit_character_biomechanics(rig)
        self.assertFalse(res["passed"])
        self.assertTrue(any("BIOMECH_FLAT_ACTION_ARC" in v for v in res["violations"]), res["violations"])

    def test_neon_echo_hero_spec_passes_if_present(self) -> None:
        hero_spec = REPO_ROOT / "games" / "neon_echo_25d" / "characters" / "hero.character.json"
        if not hero_spec.is_file():
            self.skipTest("hero.character.json not present in this checkout")
        spec = json.loads(hero_spec.read_text(encoding="utf-8"))
        res = bio_gate.audit_character_biomechanics(spec)
        self.assertTrue(res["passed"], f"hero.character.json failed biomechanics gate: {res}")


if __name__ == "__main__":
    unittest.main()
