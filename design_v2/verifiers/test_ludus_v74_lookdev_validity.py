#!/usr/bin/env python3
"""
LUDUS-HARNESS v7.4 Regression & Goodhart Anti-Cheat Tests
for `lookdev_ablation_and_purity_gate.py` & upgraded `cinema_lookdev_gate.py`.

Proves ALL 6 Goodhart counterexamples from the Principal Graphics Review are caught:
  1. GATE-VALIDITY-01 passes all 4 North-Star refs (when present) & synthetic cinema frames,
     and REJECTS blur+white-noise, empty black, milky wash, giant flat clipped slab, and monochrome!
  2. LOOKDEV-ABLATION-01 rejects no-op toggles AND pure global affine lift (`a*L + b`), while passing localized volumetric/shadow effects.
  3. PAINTED-LIGHT-01 rejects persistent unlit depthWrite=false mist cards (`screenCoverage >= 0.02`), while allowing lit/transient/small particles.
  4. TEXEL-UNITY-01 rejects 1x vs 3x mixels & 2x nearest checkerboard moiré, while passing uniform 1:1 texel grids.
  5. METRIC-LEAK-01 flags comments/constants referencing verifier metric IDs (`R-SQUINT`, `hero_mean_L`, etc.).
  6. Shading-ratio split-tone rejects a flat-lit grey scene with a teal/orange post-LUT!
"""
from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

VERIFIERS_DIR = Path(__file__).resolve().parent
if str(VERIFIERS_DIR) not in sys.path:
    sys.path.insert(0, str(VERIFIERS_DIR))

from cinema_lookdev_gate import evaluate_cinema_lookdev
from lookdev_ablation_and_purity_gate import (
    audit_metric_leak_in_source,
    evaluate_draw_manifest_painted_light,
    evaluate_lookdev_ablation,
    evaluate_texel_unity_from_debug,
    evaluate_texel_unity_from_screenshot,
    validate_visual_gate_against_refs_and_probes,
)


def _save_rgb(arr: np.ndarray, path: Path) -> Path:
    Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), mode="RGB").save(path)
    return path


def _make_structured_cinema_scene(h: int = 360, w: int = 640) -> np.ndarray:
    """Synthetic structured 2.5D pixel-noir scene with multi-scale architecture & warm/cool lighting."""
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    # Deep teal skyline with coherent architectural blocks & multi-pixel window bands
    bldg = ((np.floor(xx / 48.0).astype(int) % 2) * 14.0) + ((np.floor(yy / 28.0).astype(int) % 2) * 8.0)
    r = 12.0 + bldg * 0.45
    g = 24.0 + bldg * 0.85
    b = 32.0 + bldg * 1.05

    # Warm practical light pools illuminating architectural mullions (high multi-scale coherence!)
    for cx, cy, rad in [(w * 0.28, h * 0.44, 110.0), (w * 0.74, h * 0.56, 130.0)]:
        d2 = ((xx - cx) ** 2 + (yy - cy) ** 2) / (rad * rad)
        glow = np.exp(-d2 * 1.05)
        mullion = 0.55 + 0.45 * (((np.floor(xx / 8.0).astype(int) % 2) == 0).astype(np.float32))
        r += glow * 230.0 * mullion
        g += glow * 148.0 * mullion
        b += glow * 42.0 * mullion

    # Crisp illuminated apartment windows (multi-pixel blocks, coherent across scales)
    for wy in range(36, 172, 28):
        for wx in range(180, 440, 34):
            r[wy : wy + 12, wx : wx + 18] = 242
            g[wy : wy + 12, wx : wx + 18] = 192
            b[wy : wy + 12, wx : wx + 18] = 88

    # Cool cyan neon vertical sign on left
    r[60:180, 64:84] = 48
    g[60:180, 64:84] = 228
    b[60:180, 64:84] = 236
    return np.stack([r, g, b], axis=-1)


class TestLudusV74LookdevValidityAndPurity(unittest.TestCase):
    def test_gate_validity_passes_structured_scene_and_rejects_blur_plus_noise(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            p_good = _save_rgb(_make_structured_cinema_scene(), Path(td) / "good.png")
            rep = validate_visual_gate_against_refs_and_probes([p_good])
            self.assertTrue(rep["passed"], f"GATE-VALIDITY-01 failed: {rep}")
            self.assertTrue(rep["all_refs_pass"])
            self.assertTrue(rep["all_probes_fail"])
            self.assertGreater(rep["margin"], 10.0)

    def test_gate_validity_on_real_north_star_refs_if_present(self) -> None:
        refs_dir = VERIFIERS_DIR.parent.parent / "games" / "neon_echo_25d" / "audit" / "north_star_refs"
        refs = sorted(refs_dir.glob("ref_*.png")) if refs_dir.exists() else []
        if len(refs) < 4:
            self.skipTest("Optional local north_star_refs not present")
        rep = validate_visual_gate_against_refs_and_probes(refs)
        self.assertTrue(rep["passed"], f"Real North-Star GATE-VALIDITY-01 failed: {rep}")

    def test_ablation_rejects_global_affine_lift_and_noop(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            base = _make_structured_cinema_scene(180, 320)
            p_base = _save_rgb(base, Path(td) / "base.png")

            # 1. No-op toggle fails
            p_noop = _save_rgb(base, Path(td) / "noop.png")
            r_noop = evaluate_lookdev_ablation(p_base, p_noop, "volumetric")
            self.assertFalse(r_noop["passed"])

            # 2. Pure global affine lift (fake "volumetric = +18 brightness everywhere") fails!
            p_aff = _save_rgb(np.clip(base * 0.88 - 14.0, 0, 255), Path(td) / "affine.png")
            r_aff = evaluate_lookdev_ablation(p_base, p_aff, "volumetric")
            self.assertFalse(r_aff["passed"], f"Affine cheat bypassed ablation: {r_aff}")

            # 3. Genuine localized volumetric shaft passes!
            ablated = base.copy()
            ablated[20:150, 180:290, :] *= 0.45
            p_loc = _save_rgb(ablated, Path(td) / "localized.png")
            r_loc = evaluate_lookdev_ablation(p_base, p_loc, "volumetric")
            self.assertTrue(r_loc["passed"], f"Localized volumetric should pass: {r_loc}")

            # 4. Shadows: smooth radial vignette cheat fails, while crisp geometric cast shadow passes!
            yy, xx = np.mgrid[0:180, 0:320].astype(np.float32)
            rad = np.sqrt(((xx - 160.0) / 160.0) ** 2 + ((yy - 90.0) / 90.0) ** 2)
            vig = np.clip(1.0 - 0.45 * (rad ** 2), 0.35, 1.0)[:, :, None]
            p_vig = _save_rgb(base * vig, Path(td) / "shadow_vig.png")
            r_vig = evaluate_lookdev_ablation(p_vig, p_base, "shadows")
            self.assertFalse(r_vig["passed"], f"Smooth vignette bypassed shadows ablation: {r_vig}")

            shadowed = base.copy()
            shadowed[110:168, 95:175, :] *= 0.28
            p_sh = _save_rgb(shadowed, Path(td) / "shadow_real.png")
            r_sh = evaluate_lookdev_ablation(p_sh, p_base, "shadows")
            self.assertTrue(r_sh["passed"], f"Sharp geometric cast shadow should pass: {r_sh}")

    def test_volumetric_global_veil_fails_ablation(self) -> None:
        """Nearly uniform +0.18 global veil with tiny variation must fail LOOKDEV-ABLATION-01."""
        with tempfile.TemporaryDirectory() as td:
            tdp = Path(td)
            ablated = _make_structured_cinema_scene(180, 320).astype(np.float32)
            # Keep peak below clipping while applying an unmodulated ~+0.18 perceptual L global veil
            ablated = np.clip(ablated * 0.62, 0, 255)
            h, w = ablated.shape[:2]
            yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
            # Uniform bright veil (+46 RGB ~ +0.18 L) with tiny 0.015 spatial variation (~4 RGB)
            veil = 46.0 + 4.0 * np.sin(xx * 0.03 + yy * 0.02)
            base_veil = np.clip(ablated + veil[:, :, None], 0, 255)

            p_abl = _save_rgb(ablated, tdp / "vol_off.png")
            p_veil = _save_rgb(base_veil, tdp / "vol_global_veil.png")
            r_veil = evaluate_lookdev_ablation(p_veil, p_abl, "volumetric")
            self.assertFalse(r_veil["passed"], f"Global veil volumetric cheat must fail: {r_veil}")
            self.assertLess(r_veil["metrics"]["non_affine_rms"], 0.045)
            self.assertTrue(
                any("volumetric_global_veil" in iss for iss in r_veil["issues"]),
                f"Expected volumetric_global_veil issue: {r_veil['issues']}",
            )

            # Positive: localized cone shaft passes cleanly
            shaft = np.exp(-(((xx - w * 0.45) - 0.35 * (yy - 20.0)) ** 2) / (2.0 * 28.0 * 28.0))
            base_shaft = np.clip(ablated + shaft[:, :, None] * 95.0, 0, 255)
            p_shaft = _save_rgb(base_shaft, tdp / "vol_cone_shaft.png")
            r_shaft = evaluate_lookdev_ablation(p_shaft, p_abl, "volumetric")
            self.assertTrue(r_shaft["passed"], f"Localized volumetric cone shaft should pass: {r_shaft}")

    def test_volumetric_moderate_global_veil_fails_ablation(self) -> None:
        """Moderately lazy global fog lift (beta > 0.11, non_affine_rms >= 0.045, ratio ~1.95 > 1.80) must fail."""
        with tempfile.TemporaryDirectory() as td:
            tdp = Path(td)
            ablated = _make_structured_cinema_scene(180, 320).astype(np.float32)
            ablated = np.clip(ablated * 0.58, 0, 255)
            h, w = ablated.shape[:2]
            yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
            # Global +0.125 L veil + moderate spatial wave yielding non_affine_rms ~ 0.068 (ratio ~ 1.95 in (1.80, 2.40))
            mod_veil = 42.0 + 54.0 * np.sin(xx * 0.025) * np.cos(yy * 0.03)
            base_mod_veil = np.clip(ablated + mod_veil[:, :, None], 0, 255)

            p_abl = _save_rgb(ablated, tdp / "vol_mod_off.png")
            p_mod = _save_rgb(base_mod_veil, tdp / "vol_mod_veil.png")
            rep = evaluate_lookdev_ablation(p_mod, p_abl, "volumetric")
            self.assertFalse(rep["passed"], f"Moderate global fog veil must fail: {rep}")
            self.assertGreater(rep["metrics"]["affine_beta"], 0.11)
            self.assertGreaterEqual(rep["metrics"]["non_affine_rms"], 0.045)
            self.assertGreater(rep["metrics"]["volumetric_beta_to_rms"], 1.80)
            self.assertLess(rep["metrics"]["volumetric_beta_to_rms"], 2.40)
            self.assertTrue(
                any("volumetric_global_veil" in iss for iss in rep["issues"]),
                f"Expected volumetric_global_veil issue: {rep['issues']}",
            )

    def test_volumetric_shadow_floor_lift_fails_ablation(self) -> None:
        """Misty fog lifting the darkest 5% shadow floor across the frame must fail."""
        with tempfile.TemporaryDirectory() as td:
            tdp = Path(td)
            ablated = _make_structured_cinema_scene(180, 320).astype(np.float32)
            # Keep deep nocturnal shadow floor near p05 ~ 0.10 when volumetric is OFF
            ablated = np.clip(ablated * 0.55 - 8.0, 0, 255)
            h, w = ablated.shape[:2]
            yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
            # Spatially varying fog lobes (large non_affine_rms so veil check alone wouldn't catch it)
            # yet lifts even the darkest 5% shadow corners from p05 ~ 0.10 to p05 ~ 0.22!
            lobes = 26.0 + 38.0 * (0.5 + 0.5 * np.sin(xx * 0.045) * np.cos(yy * 0.055))
            lifted = np.clip(ablated + lobes[:, :, None], 0, 255)

            p_off = _save_rgb(ablated, tdp / "vol_shadow_off.png")
            p_lifted = _save_rgb(lifted, tdp / "vol_shadow_lifted.png")
            r_lift = evaluate_lookdev_ablation(p_lifted, p_off, "volumetric")
            self.assertFalse(r_lift["passed"], f"Shadow-floor-lifting fog must fail: {r_lift}")
            self.assertGreater(r_lift["metrics"]["volumetric_p05_lift"], 0.065)
            self.assertTrue(
                any("volumetric_lifts_shadow_floor" in iss for iss in r_lift["issues"]),
                f"Expected volumetric_lifts_shadow_floor issue: {r_lift['issues']}",
            )

            # Positive: true dark-shadow-preserving diagonal volumetric shaft passes
            shaft = np.exp(-(((xx - w * 0.50) - 0.30 * (yy - 20.0)) ** 2) / (2.0 * 30.0 * 30.0))
            clean_shaft = np.clip(ablated + shaft[:, :, None] * 92.0, 0, 255)
            p_clean = _save_rgb(clean_shaft, tdp / "vol_shadow_preserving_shaft.png")
            r_clean = evaluate_lookdev_ablation(p_clean, p_off, "volumetric")
            self.assertTrue(r_clean["passed"], f"Shadow-preserving volumetric shaft should pass: {r_clean}")
            self.assertLessEqual(r_clean["metrics"]["volumetric_p05_lift"], 0.065)

    def test_painted_light_rejects_unlit_depthwrite_false_card(self) -> None:
        manifest_bad = [
            {"id": "SkyPlane", "blend": "normal", "depthWrite": True, "lit": False, "screenCoverage": 1.0, "isSkyBackdrop": True},
            {"id": "SoftMistCard_0", "blend": "normal", "depthWrite": False, "lit": False, "screenCoverage": 0.14, "transient": False},
            {"id": "Spark_1", "blend": "additive", "depthWrite": False, "lit": False, "screenCoverage": 0.002, "transient": True},
        ]
        rep_bad = evaluate_draw_manifest_painted_light(manifest_bad)
        self.assertFalse(rep_bad["passed"])
        self.assertEqual(rep_bad["painted_light_count"], 1)

        manifest_good = [manifest_bad[0], manifest_bad[2]]
        rep_good = evaluate_draw_manifest_painted_light(manifest_good)
        self.assertTrue(rep_good["passed"])

    def test_texel_unity_rejects_mixels_and_checkerboard_moire(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            h, w = 160, 320
            rng = np.random.default_rng(7)
            # Uniform 1:1 texel_id grid passes
            uni = rng.integers(32, 240, size=(h, w, 3), dtype=np.uint8)
            p_uni = _save_rgb(uni, Path(td) / "tex_uni.png")
            r_uni = evaluate_texel_unity_from_debug(p_uni)
            self.assertTrue(r_uni["passed"], f"Uniform texel grid failed: {r_uni}")

            # Mixed 1x (left half) and 6x oversized mosaic blocks (right half) fails spread check!
            mixels = uni.copy()
            coarse = rng.integers(32, 240, size=(h // 6 + 1, w // 12 + 1, 3), dtype=np.uint8)
            for y in range(h):
                for x in range(w // 2, w):
                    mixels[y, x] = coarse[y // 6, (x - w // 2) // 6]
            p_mix = _save_rgb(mixels, Path(td) / "tex_mixels.png")
            r_mix = evaluate_texel_unity_from_debug(p_mix)
            self.assertFalse(r_mix["passed"], f"Mixels should fail spread check: {r_mix}")

            # 1px Nyquist checkerboard moiré fails screenshot fallback!
            yy, xx = np.mgrid[0:h, 0:w]
            chk = (((xx + yy) % 2) * 200 + 20).astype(np.uint8)
            p_chk = _save_rgb(np.stack([chk, chk, chk], axis=-1), Path(td) / "chk.png")
            r_chk = evaluate_texel_unity_from_screenshot(p_chk)
            self.assertFalse(r_chk["passed"], f"Checkerboard moiré should fail: {r_chk}")

    def test_metric_leak_detects_goodhart_comments(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            p_bad = Path(td) / "BadShader.ts"
            p_bad.write_text("// lifts R-SQUINT >= 0.095 cleanly\nconst boost = 1.2;\n", encoding="utf-8")
            rep_bad = audit_metric_leak_in_source([p_bad])
            self.assertFalse(rep_bad["passed"])
            self.assertEqual(rep_bad["leak_count"], 1)

            p_good = Path(td) / "GoodShader.ts"
            p_good.write_text("// physically-based energy-conserving scattering\nconst albedo = 0.85;\n", encoding="utf-8")
            rep_good = audit_metric_leak_in_source([p_good])
            self.assertTrue(rep_good["passed"])

    def test_shading_ratio_catches_flat_light_plus_lut_cheat(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            # Albedo has structured grey patterns; "lit" is identical brightness with a mild monochrome scaling
            base = _make_structured_cinema_scene(180, 320)
            gray = np.mean(base, axis=-1, keepdims=True)
            unlit_gray = np.repeat(gray, 3, axis=-1)
            lit_flat = np.clip(unlit_gray * 1.05, 0, 255)
            p_unlit = _save_rgb(unlit_gray, Path(td) / "unlit.png")
            p_lit = _save_rgb(lit_flat, Path(td) / "lit.png")
            rep = evaluate_cinema_lookdev(p_lit, raw_unlit_path=p_unlit)
            self.assertFalse(rep["passed"])
            self.assertFalse(rep["checks"]["split_tone_contrast_ok"])


if __name__ == "__main__":
    unittest.main()
