#!/usr/bin/env python3
"""
Regression & Anti-Goodhart test suite for LUDUS-HARNESS v7.9
(`viewport_adaptation_gate.py`: `PORTRAIT-VIEWPORT-ADAPTATION-01`).
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

import numpy as np

VERIFIERS_DIR = Path(__file__).resolve().parent
if str(VERIFIERS_DIR) not in sys.path:
    sys.path.insert(0, str(VERIFIERS_DIR))

from viewport_adaptation_gate import evaluate_portrait_viewport_adaptation


class TestLudusV79ViewportAdaptation(unittest.TestCase):
    def test_native_tall_portrait_with_cyber_deck_passes(self) -> None:
        # 390x844 portrait phone: 390x636 active stage + 208px styled touch deck
        img = np.zeros((844, 390, 3), dtype=np.uint8)
        # Active 3D portrait stage with rich gradient/texture
        rng = np.random.default_rng(7)
        img[:636, :, :] = rng.integers(30, 180, size=(636, 390, 3), dtype=np.uint8)
        # Styled tactile bottom deck (non-black cyber-glass with UI buttons)
        img[636:, :, :] = [14, 24, 36]
        img[636:638, :, :] = [76, 220, 230]
        img[700:790, 20:160, :] = [40, 80, 96]
        img[700:790, 220:370, :] = [40, 80, 96]
        res = evaluate_portrait_viewport_adaptation(
            img,
            {
                "viewport_w": 390,
                "viewport_h": 844,
                "stage_css_w": 390,
                "stage_css_h": 636,
                "canvas_w": 975,
                "canvas_h": 1590,
                "min_ui_font_css_px": 10.5,
                "min_touch_target_css_px": 40.0,
                "camera_hor_span_m": 9.1,
            },
            phase="playing",
        )
        self.assertTrue(res["passed"], f"Expected native portrait layout to pass, got {res}")

    def test_postage_stamp_16x9_slit_and_black_void_rejected(self) -> None:
        # Reproduces the exact broken old mobile_portrait.png: 390x219 slit + 500px dead black void + 3.3px text!
        img = np.full((844, 390, 3), [5, 9, 17], dtype=np.uint8)
        rng = np.random.default_rng(3)
        img[60:279, :, :] = rng.integers(30, 160, size=(219, 390, 3), dtype=np.uint8)
        res = evaluate_portrait_viewport_adaptation(
            img,
            {
                "viewport_w": 390,
                "viewport_h": 844,
                "stage_css_w": 390,
                "stage_css_h": 219,
                "canvas_w": 390,
                "canvas_h": 219,
                "min_ui_font_css_px": 3.3,
                "min_touch_target_css_px": 8.0,
            },
            phase="playing",
        )
        self.assertFalse(res["passed"])
        joined = " ".join(res["violations"])
        self.assertIn("PORTRAIT_POSTAGE_STAMP_SLIT", joined)
        self.assertIn("PORTRAIT_EXCESSIVE_DEAD_VOID", joined)
        self.assertIn("PORTRAIT_ILLEGIBLE_SHRUNK_HUD", joined)
        self.assertIn("PORTRAIT_UNTAPPABLE_CONTROL", joined)
        self.assertIn("PORTRAIT_SUB_HD_BACKING", joined)

    def test_tunnel_vision_portrait_camera_rejected(self) -> None:
        res = evaluate_portrait_viewport_adaptation(
            None,
            {
                "viewport_w": 390,
                "viewport_h": 844,
                "stage_css_w": 390,
                "stage_css_h": 844,
                "canvas_w": 975,
                "canvas_h": 2110,
                "min_ui_font_css_px": 12.0,
                "min_touch_target_css_px": 44.0,
                "camera_hor_span_m": 3.4,
            },
            phase="title",
        )
        self.assertFalse(res["passed"])
        self.assertTrue(any("PORTRAIT_TUNNEL_VISION_CAMERA" in v for v in res["violations"]))


if __name__ == "__main__":
    unittest.main()
