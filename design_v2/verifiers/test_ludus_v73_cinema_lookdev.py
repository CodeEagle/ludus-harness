#!/usr/bin/env python3
"""
LUDUS-HARNESS v7.3 Regression & Goodhart Anti-Cheat Tests
for `cinema_lookdev_gate.py` (`LOOKDEV-PHOTOMETRIC-V73-01`).
"""
from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
from PIL import Image

VERIFIERS_DIR = Path(__file__).resolve().parent
if str(VERIFIERS_DIR) not in sys.path:
    sys.path.insert(0, str(VERIFIERS_DIR))

from cinema_lookdev_gate import evaluate_cinema_lookdev, evaluate_cinema_lookdev_batch


def _save_rgb(arr: np.ndarray, path: Path) -> Path:
    Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), mode="RGB").save(path)
    return path


def _make_cinema_scene(h: int = 240, w: int = 420) -> np.ndarray:
    """Synthetic rich noir-cinema frame: deep teal shadows, multi-pixel architecture, warm amber practicals."""
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    # Deep atmospheric midnight-teal backdrop with coherent multi-pixel architectural panels
    brick = ((np.floor(xx / 18.0).astype(int) % 2) * 14.0) + ((np.floor(yy / 14.0).astype(int) % 2) * 10.0)
    r = 12.0 + brick * 0.55
    g = 24.0 + brick * 0.85
    b = 32.0 + brick * 1.05

    # Warm amber practical light pools & crisp window grids (high dynamic range, multi-scale textured highlights!)
    for cx, cy, rad in [(w * 0.28, h * 0.42, 72.0), (w * 0.74, h * 0.55, 84.0)]:
        d2 = ((xx - cx) ** 2 + (yy - cy) ** 2) / (rad * rad)
        glow = np.exp(-d2 * 0.85)
        detail = 0.58 + 0.42 * (((np.floor(xx / 6.0).astype(int) % 2) == 0).astype(np.float32))
        r += glow * 238.0 * detail
        g += glow * 162.0 * detail
        b += glow * 46.0 * detail

    # Crisp pinpoint neon windows/accents giving rich high-end dynamic range
    for wy in range(22, 118, 22):
        for wx in range(135, 295, 26):
            r[wy : wy + 8, wx : wx + 12] = 242
            g[wy : wy + 8, wx : wx + 12] = 192
            b[wy : wy + 8, wx : wx + 12] = 88
    return np.stack([r, g, b], axis=-1)


class TestLudusV73CinemaLookdevGate(unittest.TestCase):
    def test_balanced_cinema_scene_passes(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            p = _save_rgb(_make_cinema_scene(), Path(td) / "good.png")
            rep = evaluate_cinema_lookdev(p)
            self.assertTrue(rep["passed"], f"Expected pass, got issues: {rep['issues']}")
            self.assertGreaterEqual(rep["lookdev_score"], 75.0)
            self.assertGreater(rep["metrics"]["dynamic_range_span"], 0.44)
            self.assertGreater(rep["metrics"]["split_tone_chroma_delta"], 0.05)

    def test_goodhart_negative_blown_out_billboard_blob_fails(self) -> None:
        """Giant flat overexposed white billboard must be caught by highlight_blowout check."""
        with tempfile.TemporaryDirectory() as td:
            arr = _make_cinema_scene()
            # Paint a giant clipped flat white-yellow slab (8% of viewport)
            arr[20:95, 120:200, :] = [255, 252, 240]
            p = _save_rgb(arr, Path(td) / "blown.png")
            rep = evaluate_cinema_lookdev(p)
            self.assertFalse(rep["passed"])
            self.assertFalse(rep["checks"]["highlight_blowout_ok"])

    def test_goodhart_negative_milky_washed_out_fog_fails(self) -> None:
        """Washed-out grey-green ambient floor (no deep blacks) must fail shadow_floor & dynamic_range."""
        with tempfile.TemporaryDirectory() as td:
            arr = _make_cinema_scene()
            # Lift entire shadow floor into milky washout
            arr = np.clip(arr * 0.45 + 115.0, 0, 255)
            p = _save_rgb(arr, Path(td) / "milky.png")
            rep = evaluate_cinema_lookdev(p)
            self.assertFalse(rep["passed"])
            self.assertFalse(rep["checks"]["shadow_floor_ok"])

    def test_goodhart_negative_opaque_spraypaint_cone_fails_bright_detail(self) -> None:
        """Giant smooth opaque spray-paint light cones wiping out underlying texture must fail bright_detail_preservation."""
        with tempfile.TemporaryDirectory() as td:
            arr = _make_cinema_scene()
            # Replace top 35% brightest area with completely smooth flat cyan/orange triangles
            arr[10:150, 20:110, :] = [95, 210, 225]
            arr[10:150, 210:300, :] = [228, 128, 62]
            p = _save_rgb(arr, Path(td) / "opaque_cones.png")
            rep = evaluate_cinema_lookdev(p)
            self.assertFalse(rep["passed"])
            self.assertFalse(rep["checks"]["bright_detail_preservation_ok"])

    def test_goodhart_negative_flat_monochrome_lighting_fails_split_tone(self) -> None:
        """Pure greyscale flat lighting with zero warm/cool split must fail split_tone_contrast."""
        with tempfile.TemporaryDirectory() as td:
            arr = _make_cinema_scene()
            gray = np.mean(arr, axis=-1, keepdims=True)
            mono = np.repeat(gray, 3, axis=-1)
            p = _save_rgb(mono, Path(td) / "mono.png")
            rep = evaluate_cinema_lookdev(p)
            self.assertFalse(rep["passed"])
            self.assertFalse(rep["checks"]["split_tone_contrast_ok"])

    def test_bright_haze_wash_allows_structured_backlit_shaft_and_rejects_milky_fog_wash(self) -> None:
        """Coupled guard passes structured backlit shafts while catching uniform bright milky fog wash."""
        with tempfile.TemporaryDirectory() as td:
            tdp = Path(td)
            h, w = 240, 420
            yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)

            # Positive: Structured backlit volumetric shaft preserving mid-scale silhouettes/mullions
            pos = _make_cinema_scene(h, w).astype(np.float32)
            shaft = np.exp(-(((xx - w * 0.50) - 0.35 * (yy - h * 0.25)) ** 2) / (2.0 * 78.0 * 78.0))
            mullion = 0.55 + 0.45 * (((np.floor(xx / 10.0).astype(int) % 2) == 0).astype(np.float32))
            pos[:, :, 0] = np.clip(pos[:, :, 0] + shaft * mullion * 82.0, 0, 250)
            pos[:, :, 1] = np.clip(pos[:, :, 1] + shaft * mullion * 112.0, 0, 250)
            pos[:, :, 2] = np.clip(pos[:, :, 2] + shaft * mullion * 118.0, 0, 250)
            p_pos = _save_rgb(pos, tdp / "backlit_shaft.png")
            r_pos = evaluate_cinema_lookdev(p_pos)
            self.assertTrue(r_pos["checks"]["bright_haze_wash_ok"], f"Structured backlit shaft should pass: {r_pos}")
            self.assertTrue(r_pos["passed"], f"Structured backlit shaft should pass overall: {r_pos}")

            # Negative: Uniform bright milky fog wash (>56% of bright region flat, bright_detail_ratio < 1.02)
            neg = _make_cinema_scene(h, w).astype(np.float32)
            # Replace upper 40% bright zone with smooth milky cool-cyan fog wash (L ~0.72, zero mid-scale detail)
            fog_grad = 162.0 + 18.0 * np.sin(xx[:96, :] * 0.015)
            neg[:96, :, 0] = fog_grad * 0.85
            neg[:96, :, 1] = fog_grad * 0.98
            neg[:96, :, 2] = fog_grad * 1.04
            p_neg = _save_rgb(neg, tdp / "milky_bright_wash.png")
            r_neg = evaluate_cinema_lookdev(p_neg)
            self.assertFalse(r_neg["passed"], f"Uniform bright milky fog wash must fail: {r_neg}")
            self.assertFalse(r_neg["checks"]["bright_haze_wash_ok"], f"Expected bright_haze_wash_ok=False: {r_neg}")
            self.assertTrue(any("washed_bright_haze" in iss for iss in r_neg["issues"]))

    def test_midtone_blur_anti_goodhart(self) -> None:
        """Blurring ONLY midtones in a washed milky bright-haze frame cannot game bright_haze_wash_ok."""
        from PIL import ImageFilter

        with tempfile.TemporaryDirectory() as td:
            tdp = Path(td)
            h, w = 240, 420
            yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)

            arr = _make_cinema_scene(h, w).astype(np.float32)
            # Smoothly blend upper bright milky haze wash (covers y=0..125 smoothly so no hard step cliff)
            fog_alpha = np.clip((138.0 - yy) / 36.0, 0.0, 1.0)[:, :, None]
            fog_val = (176.0 + 8.0 * np.sin(xx * 0.012))[:, :, None]
            fog_col = np.concatenate([fog_val * 0.86, fog_val * 0.98, fog_val * 1.04], axis=-1)
            arr = arr * (1.0 - fog_alpha) + fog_col * fog_alpha

            # Blur ONLY midtone pixels (0.25 <= L < 0.65 roughly -> luma ~ 55..155)
            # so mid_dog shrinks and inflates bright_detail_ratio without adding bright structure!
            im_blur = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), mode="RGB")
            blurred = np.asarray(im_blur.filter(ImageFilter.GaussianBlur(radius=6.0)), dtype=np.float32)
            luma_norm = (0.299 * arr[:, :, 0] + 0.587 * arr[:, :, 1] + 0.114 * arr[:, :, 2]) / 255.0
            mid_mask = ((luma_norm >= 0.20) & (luma_norm < 0.62))[:, :, None]
            gamed = np.where(mid_mask, blurred, arr)

            p_gamed = _save_rgb(gamed, tdp / "midtone_blur_gamed.png")
            rep = evaluate_cinema_lookdev(p_gamed)
            self.assertFalse(rep["passed"], f"Midtone-blur denominator gaming must fail: {rep}")
            self.assertGreaterEqual(rep["metrics"]["bright_detail_ratio"], 1.02)
            self.assertFalse(rep["checks"]["bright_haze_wash_ok"], f"Expected bright_haze_wash_ok=False: {rep}")
            self.assertLess(rep["metrics"]["bright_norm_dog"], 0.011)
            self.assertTrue(any("washed_bright_haze" in iss for iss in rep["issues"]))

    def test_dead_black_void_fails_cinema_lookdev(self) -> None:
        """Frame with 35% flat pitch-black unlit void must fail dead_black_void_ok."""
        with tempfile.TemporaryDirectory() as td:
            arr = _make_cinema_scene()
            w = arr.shape[1]
            # 36% of active viewport replaced with flat pitch-black unlit void (L == 0.0 < 0.04)
            arr[:, : int(round(w * 0.36)), :] = [0, 0, 0]
            p = _save_rgb(arr, Path(td) / "dead_black_void.png")
            rep = evaluate_cinema_lookdev(p)
            self.assertFalse(rep["passed"], f"35%+ dead-black void must fail: {rep}")
            self.assertFalse(rep["checks"]["dead_black_void_ok"])
            self.assertGreater(rep["metrics"]["dead_black_ratio"], 0.25)
            self.assertTrue(any("excessive_dead_black_void" in iss for iss in rep["issues"]))

    def test_batch_aggregation_reports_worst_frame(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            p_good = _save_rgb(_make_cinema_scene(), Path(td) / "good.png")
            bad = _make_cinema_scene()
            bad[20:110, 100:220, :] = [255, 255, 255]
            p_bad = _save_rgb(bad, Path(td) / "bad.png")
            rep = evaluate_cinema_lookdev_batch([p_good, p_bad])
            self.assertFalse(rep["all_passed"])
            self.assertEqual(rep["frame_count"], 2)
            self.assertLess(rep["min_lookdev_score"], rep["mean_lookdev_score"])


if __name__ == "__main__":
    unittest.main()
