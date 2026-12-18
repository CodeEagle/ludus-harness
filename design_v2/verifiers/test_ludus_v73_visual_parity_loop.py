#!/usr/bin/env python3
"""Regression tests for LUDUS-HARNESS v7.3 Reference-Driven Visual Parity Loop (`HD2D-PARITY-LOOP-01`)."""
from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
from PIL import Image

VERIFIER_DIR = Path(__file__).resolve().parent
if str(VERIFIER_DIR) not in sys.path:
    sys.path.insert(0, str(VERIFIER_DIR))

from hd2d_visual_parity_loop import compare_to_reference


def _save_synthetic_frame(path: Path, top_rgb, mid_rgb, bot_rgb, noise: int = 8) -> None:
    rng = np.random.default_rng(7)
    arr = np.zeros((360, 640, 3), dtype=np.uint8)
    arr[:90, :, :] = top_rgb
    arr[90:288, :, :] = mid_rgb
    arr[288:, :, :] = bot_rgb
    jitter = rng.integers(-noise, noise + 1, size=arr.shape)
    arr = np.clip(arr.astype(np.int32) + jitter, 0, 255).astype(np.uint8)
    Image.fromarray(arr, "RGB").save(path)


class TestLudusV73VisualParityLoop(unittest.TestCase):
    def test_matching_render_passes_while_crushed_or_washed_render_fails_with_actionable_gaps(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ref = root / "ref.png"
            good = root / "good.png"
            washed = root / "washed.png"
            sheet = root / "compare.jpg"

            _save_synthetic_frame(ref, (96, 118, 152), (82, 86, 70), (54, 60, 46), noise=18)
            _save_synthetic_frame(good, (98, 116, 148), (80, 84, 72), (56, 58, 48), noise=18)
            _save_synthetic_frame(washed, (230, 234, 240), (210, 214, 218), (195, 198, 204), noise=4)

            pass_res = compare_to_reference(ref, good, mode="overworld", out_sheet=sheet)
            self.assertTrue(pass_res["parity_ok"])
            self.assertGreaterEqual(pass_res["parity_score"], 90.0)
            self.assertTrue(sheet.is_file())

            fail_res = compare_to_reference(ref, washed, mode="overworld")
            self.assertFalse(fail_res["parity_ok"])
            self.assertLess(fail_res["parity_score"], 50.0)
            codes = {g["code"] for g in fail_res["top_gaps"]}
            self.assertIn("EXPOSURE_GAP", codes)
            self.assertIn("TOP_SKY_BACKDROP_GAP", codes)


if __name__ == "__main__":
    unittest.main()
