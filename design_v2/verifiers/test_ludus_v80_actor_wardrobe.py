#!/usr/bin/env python3
"""
Regression & Anti-Goodhart test suite for LUDUS-HARNESS v8.0
(`actor_wardrobe_gate.py`: `ACTOR-WARDROBE-SWITCH-01`).
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path
from typing import Tuple

import numpy as np

VERIFIERS_DIR = Path(__file__).resolve().parent
if str(VERIFIERS_DIR) not in sys.path:
    sys.path.insert(0, str(VERIFIERS_DIR))

from actor_wardrobe_gate import evaluate_actor_wardrobe_variants


def _make_actor_sprite(
    upper_rgb: Tuple[int, int, int],
    mid_rgb: Tuple[int, int, int],
    lower_rgb: Tuple[int, int, int],
    *,
    has_coat_tail: bool = False,
    wide_shoulders: bool = False,
    foot_y: int = 114,
    metal_porosity: int = 12,
    cloth_porosity: int = 218,
) -> Tuple[np.ndarray, np.ndarray]:
    """Synthesize a clean 96x128 RGBA actor + ORM test cell."""
    rgba = np.zeros((128, 96, 4), dtype=np.uint8)
    orm = np.zeros((128, 96, 4), dtype=np.uint8)

    # Head & hair
    rgba[foot_y - 88 : foot_y - 68, 38:58] = [upper_rgb[0], upper_rgb[1], upper_rgb[2], 255]
    orm[foot_y - 88 : foot_y - 68, 38:58] = [230, 140, 100, 255]

    # Torso & shoulders
    sx0, sx1 = (28, 68) if wide_shoulders else (34, 62)
    rgba[foot_y - 68 : foot_y - 36, sx0:sx1] = [mid_rgb[0], mid_rgb[1], mid_rgb[2], 255]
    orm[foot_y - 68 : foot_y - 36, sx0:sx1] = [225, 165, cloth_porosity, 255]

    # Cybernetic chrome arm accent on left side
    rgba[foot_y - 64 : foot_y - 34, 58:66] = [224, 234, 244, 255]
    orm[foot_y - 64 : foot_y - 34, 58:66] = [245, 48, metal_porosity, 255]

    # Legs / boots down to exact foot_y
    rgba[foot_y - 36 : foot_y + 1, 36:60] = [lower_rgb[0], lower_rgb[1], lower_rgb[2], 255]
    orm[foot_y - 36 : foot_y + 1, 36:60] = [210, 180, cloth_porosity, 255]

    # Optional flowing coat tail extending silhouette
    if has_coat_tail:
        rgba[foot_y - 42 : foot_y - 8, 22:38] = [mid_rgb[0], mid_rgb[1], mid_rgb[2], 255]
        orm[foot_y - 42 : foot_y - 8, 22:38] = [220, 160, cloth_porosity, 255]

    return rgba, orm


class TestLudusV80ActorWardrobe(unittest.TestCase):
    def test_distinct_multi_outfit_wardrobe_passes(self) -> None:
        a_alb, a_orm = _make_actor_sprite((220, 174, 142), (76, 92, 112), (48, 60, 82))
        b_alb, b_orm = _make_actor_sprite((220, 174, 142), (168, 92, 58), (52, 82, 122), wide_shoulders=True)
        c_alb, c_orm = _make_actor_sprite((220, 174, 142), (192, 206, 220), (54, 44, 68), has_coat_tail=True)

        meta = {"cell_w": 96, "cell_h": 128, "animations": {"idle": {"frame_count": 6}, "run": {"frame_count": 12}}}
        res = evaluate_actor_wardrobe_variants(
            [
                {"id": "vest", "albedo": a_alb, "orm": a_orm, "atlas_meta": meta},
                {"id": "bomber", "albedo": b_alb, "orm": b_orm, "atlas_meta": meta},
                {"id": "duster", "albedo": c_alb, "orm": c_orm, "atlas_meta": meta},
            ]
        )
        self.assertTrue(res["passed"], f"Expected 3 distinct outfits to pass, got {res}")
        self.assertEqual(res["metrics"]["foot_baseline_drift_px"], 0)
        self.assertGreaterEqual(res["metrics"]["max_silhouette_xor_ratio"], 0.05)

    def test_placebo_duplicate_outfit_rejected(self) -> None:
        a_alb, a_orm = _make_actor_sprite((220, 174, 142), (82, 98, 118), (48, 60, 82))
        # Micro-tweak RGB by +2 (placebo skin with identical silhouette)
        b_alb = a_alb.copy()
        b_alb[b_alb[:, :, 3] > 0, :3] = np.clip(b_alb[b_alb[:, :, 3] > 0, :3].astype(np.int32) + 2, 0, 255).astype(np.uint8)
        res = evaluate_actor_wardrobe_variants(
            [
                {"id": "outfit_a", "albedo": a_alb, "orm": a_orm},
                {"id": "outfit_b", "albedo": b_alb, "orm": a_orm},
            ]
        )
        self.assertFalse(res["passed"])
        joined = " ".join(res["violations"])
        self.assertIn("WARDROBE_PLACEBO_DUPLICATE", joined)
        self.assertIn("WARDROBE_NO_SILHOUETTE_VARIETY", joined)

    def test_dark_blob_alternate_outfit_rejected(self) -> None:
        a_alb, a_orm = _make_actor_sprite((220, 174, 142), (88, 102, 120), (48, 60, 82))
        # Unreadable dark blob alternate outfit
        bad_alb, bad_orm = _make_actor_sprite((22, 24, 28), (18, 20, 24), (16, 18, 22), has_coat_tail=True)
        bad_alb[bad_alb[:, :, 3] > 0, :3] = [18, 20, 24]
        res = evaluate_actor_wardrobe_variants(
            [
                {"id": "good", "albedo": a_alb, "orm": a_orm},
                {"id": "dark_blob", "albedo": bad_alb, "orm": bad_orm},
            ]
        )
        self.assertFalse(res["passed"])
        self.assertTrue(any("WARDROBE_VARIANT_LAYER_COLLAPSE:dark_blob" in v for v in res["violations"]))

    def test_foot_baseline_drift_rejected(self) -> None:
        a_alb, a_orm = _make_actor_sprite((220, 174, 142), (76, 92, 112), (48, 60, 82), foot_y=114)
        b_alb, b_orm = _make_actor_sprite((220, 174, 142), (176, 98, 62), (52, 82, 122), has_coat_tail=True, foot_y=106)
        res = evaluate_actor_wardrobe_variants(
            [
                {"id": "grounded", "albedo": a_alb, "orm": a_orm},
                {"id": "floating", "albedo": b_alb, "orm": b_orm},
            ]
        )
        self.assertFalse(res["passed"])
        self.assertTrue(any("WARDROBE_BASELINE_DRIFT" in v for v in res["violations"]))


if __name__ == "__main__":
    unittest.main()
