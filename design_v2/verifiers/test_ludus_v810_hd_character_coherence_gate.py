#!/usr/bin/env python3
"""
LUDUS-HARNESS v8.10 — Regression & Anti-Goodhart Tests for:
  1. Physical world-meter TPM scaling in `character_craft_and_raster_gate.py`:
     - G-1 (`max_focal_emissive_px` scaled by `tpm_scale**2`)
     - G-3 (`max_ground_penetration_px` & `max_contact_hover_px` scaled by `tpm_scale`)
     - G-5 (`native_1to1_texel_mode` for 1:1 Native-HD 96 TPM `texel_id` renders)
  2. Physical registration scaling in `actor_wardrobe_gate.py`:
     - `ACTOR-WARDROBE-SWITCH-01` (`max_foot_baseline_drift_px` scaled by `tpm_scale`)
  3. Actor-HD Texel-Coherence extension in `viewport_adaptation_gate.py`:
     - `NATIVE-HD-GPU-EFFICIENCY-01 --require-actor-hd` (`min_actor_texel_density_tpm >= 80`,
       `max_actor_screen_magnification <= 1.45`).
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any, Dict

import numpy as np

VERIFIERS_DIR = Path(__file__).resolve().parent
if str(VERIFIERS_DIR) not in sys.path:
    sys.path.insert(0, str(VERIFIERS_DIR))

from actor_wardrobe_gate import evaluate_actor_wardrobe_variants
from character_craft_and_raster_gate import (
    evaluate_focal_dominance,
    evaluate_ground_contact_and_stride,
    evaluate_runtime_raster_integrity,
)
from viewport_adaptation_gate import (
    NATIVE_HD_GPU_GATE_ID,
    evaluate_native_hd_gpu_efficiency,
)


def _make_synthetic_humanoid_cell(
    width: int = 192,
    height: int = 256,
    *,
    foot_y: int = 240,
    coat_pad_x: int = 0,
    torso_rgb: tuple[int, int, int] = (72, 96, 128),
) -> np.ndarray:
    """Build a crisp RGBA character silhouette with high-contrast face/hair focal region."""
    rgba = np.zeros((height, width, 4), dtype=np.uint8)
    cx = width // 2
    head_top = foot_y - 170
    head_bot = head_top + 32
    # Dark hair cap + bright lit face + dark visor strip -> strong focal dominance
    rgba[head_top : head_top + 12, cx - 14 : cx + 14] = (24, 28, 36, 255)
    rgba[head_top + 12 : head_bot, cx - 12 : cx + 12] = (224, 184, 152, 255)
    rgba[head_top + 16 : head_top + 20, cx - 10 : cx + 10] = (18, 22, 30, 255)
    # Torso / jacket with bright shoulder/arm highlight for rich OKLab L dynamic span (>= 0.35)
    rgba[head_bot : head_bot + 64, cx - 22 - coat_pad_x : cx + 22 + coat_pad_x] = (*torso_rgb, 255)
    rgba[head_bot + 4 : head_bot + 48, cx + 10 : cx + 22 + coat_pad_x] = (212, 220, 232, 255)
    # Dark denim legs & charcoal boots down to foot_y
    rgba[head_bot + 64 : foot_y - 24, cx - 18 : cx - 3] = (46, 54, 68, 255)
    rgba[head_bot + 64 : foot_y - 24, cx + 3 : cx + 18] = (46, 54, 68, 255)
    rgba[foot_y - 24 : foot_y + 1, cx - 18 : cx - 3] = (22, 26, 34, 255)
    rgba[foot_y - 24 : foot_y + 1, cx + 3 : cx + 18] = (22, 26, 34, 255)
    return rgba


def _make_loco_meta(
    *,
    tpm: float = 96.0,
    foot_baseline_px: float = 240.0,
    pen_px: float = 1.8,
    hover_px: float = 2.6,
) -> Dict[str, Any]:
    ref_speed = 3.0  # m/s
    dur = 6
    dx_per_step = -(ref_speed * tpm / 60.0) * dur
    x0 = 120.0
    return {
        "texel_density_tpm": tpm,
        "foot_baseline_px": foot_baseline_px,
        "animations": {
            "walk": {
                "role": "locomotion",
                "loop": True,
                "ref_speed_mps": ref_speed,
                "contacts": {"foot_l": [0, 1], "foot_r": [2, 3]},
                "frames": [
                    {
                        "duration_frames": dur,
                        "foot_l_px": [x0, foot_baseline_px + pen_px],
                        "foot_r_px": [x0 - 20.0, foot_baseline_px - 20.0],
                    },
                    {
                        "duration_frames": dur,
                        "foot_l_px": [x0 + dx_per_step, foot_baseline_px - hover_px],
                        "foot_r_px": [x0 - 5.0, foot_baseline_px - 18.0],
                    },
                    {
                        "duration_frames": dur,
                        "foot_l_px": [x0 - 15.0, foot_baseline_px - 18.0],
                        "foot_r_px": [x0, foot_baseline_px],
                    },
                    {
                        "duration_frames": dur,
                        "foot_l_px": [x0 - 5.0, foot_baseline_px - 15.0],
                        "foot_r_px": [x0 + dx_per_step, foot_baseline_px],
                    },
                ],
            }
        },
    }


def _make_native_hd_telemetry(*, with_actor_hd: bool = True, tpm: float = 96.0, frustum_h: float = 7.5) -> Dict[str, Any]:
    tel: Dict[str, Any] = {
        "scene_width": 1280,
        "scene_height": 720,
        "main_pass_draw_calls": 96,
        "shadow_pass_draw_calls": 110,
        "continuous_cpu_vbo_uploads": 0,
        "backdrop_filter_overlays": 0,
        "canvas2d_shadow_blur_calls": 0,
    }
    if with_actor_hd:
        tel["actor_texel_density_tpm"] = tpm
        tel["playable_frustum_height_m"] = frustum_h
    return tel


class TestV810HdCharacterCoherenceGate(unittest.TestCase):
    # ---- 1. G-1: Physical area scaling of max_focal_emissive_px by tpm_scale**2 ----
    def test_g1_focal_emissive_scales_by_tpm_squared(self) -> None:
        cell = _make_synthetic_humanoid_cell(192, 256, foot_y=240)
        emi = np.zeros_like(cell)
        # Place 12 emissive pixels inside the focal region (cx-14..cx+14, head_top..head_top+32)
        emi[86:89, 94:98] = (255, 190, 60, 255)  # 3x4 = 12 px

        # At 48 TPM: 12 > 4 -> MUST FAIL
        res_48 = evaluate_focal_dominance(
            cell, emission=emi, atlas_meta={"texel_density_tpm": 48, "focal_archetype": "humanoid_face"}
        )
        self.assertFalse(res_48["passed"])
        self.assertIn("FOCAL_EXCESSIVE_EMISSIVE_PX", " ".join(res_48["violations"]))

        # At 96 TPM (tpm_scale=2.0 -> max_focal_emissive_px=16): 12 <= 16 -> MUST PASS
        res_96 = evaluate_focal_dominance(
            cell, emission=emi, atlas_meta={"texel_density_tpm": 96, "focal_archetype": "humanoid_face"}
        )
        self.assertTrue(res_96["passed"], f"Expected 96 TPM 12px emissive to pass (cap=16): {res_96}")
        self.assertAlmostEqual(res_96["metrics"]["tpm_scale"], 2.0, places=3)

        # At 96 TPM with 20 emissive pixels: 20 > 16 -> MUST FAIL
        emi_big = np.zeros_like(cell)
        emi_big[86:90, 94:99] = (255, 190, 60, 255)  # 4x5 = 20 px
        res_96_fail = evaluate_focal_dominance(
            cell, emission=emi_big, atlas_meta={"texel_density_tpm": 96, "focal_archetype": "humanoid_face"}
        )
        self.assertFalse(res_96_fail["passed"])
        self.assertIn("FOCAL_EXCESSIVE_EMISSIVE_PX", " ".join(res_96_fail["violations"]))

        # Explicit caller threshold override is respected (not rescaled)
        res_override = evaluate_focal_dominance(
            cell,
            emission=emi,
            atlas_meta={"texel_density_tpm": 96, "focal_archetype": "humanoid_face"},
            thresholds={"max_focal_emissive_px": 4.0},
        )
        self.assertFalse(res_override["passed"])
        self.assertIn("FOCAL_EXCESSIVE_EMISSIVE_PX", " ".join(res_override["violations"]))

    # ---- 2. G-3: Linear physical scaling of penetration/hover bounds by tpm_scale ----
    def test_g3_ground_contact_scales_linearly_by_tpm(self) -> None:
        # 1.8px penetration & 2.6px hover: fails 48 TPM (1.0 / 1.5), passes 96 TPM (2.0 / 3.0)
        res_48 = evaluate_ground_contact_and_stride(_make_loco_meta(tpm=48.0, pen_px=1.8, hover_px=2.6))
        self.assertFalse(res_48["passed"])
        joined_48 = " ".join(res_48["violations"])
        self.assertIn("GROUND_PENETRATION", joined_48)
        self.assertIn("GROUND_CONTACT_HOVER", joined_48)

        res_96 = evaluate_ground_contact_and_stride(_make_loco_meta(tpm=96.0, pen_px=1.8, hover_px=2.6))
        self.assertTrue(res_96["passed"], f"Expected 96 TPM 1.8px pen / 2.6px hover to pass: {res_96}")
        self.assertAlmostEqual(res_96["metrics"]["tpm_scale"], 2.0, places=3)

        # 2.5px penetration & 3.5px hover at 96 TPM (> 2.0 / > 3.0) -> MUST FAIL
        res_96_fail = evaluate_ground_contact_and_stride(_make_loco_meta(tpm=96.0, pen_px=2.5, hover_px=3.5))
        self.assertFalse(res_96_fail["passed"])
        joined_96 = " ".join(res_96_fail["violations"])
        self.assertIn("GROUND_PENETRATION", joined_96)
        self.assertIn("GROUND_CONTACT_HOVER", joined_96)

    # ---- 3. G-5: 1:1 Native-HD 96 TPM texel_id pass (area==1 blocks) passes cleanly ----
    def test_g5_native_1to1_texel_mode_passes_clean_and_catches_distortion(self) -> None:
        # Build a clean 1:1 texel_id image where every foreground pixel encodes unique (tx, ty) RGB
        img = np.zeros((40, 40, 4), dtype=np.uint8)
        for y in range(6, 34):
            for x in range(10, 30):
                img[y, x] = (x * 7 % 240 + 10, y * 7 % 240 + 10, 128, 255)
        res_clean = evaluate_runtime_raster_integrity(img)
        self.assertTrue(res_clean["passed"], f"Expected clean 1:1 Native-HD texel_id pass to succeed: {res_clean}")
        self.assertTrue(res_clean["metrics"]["native_1to1_texel_mode"])
        self.assertGreater(res_clean["metrics"]["interior_block_count"], 100)

        # Inject L-shaped non-axis-aligned distortion (area=3 inside 2x2 bbox -> rect_fill=0.75 < 0.92)
        distorted = img.copy()
        for by in range(8, 30, 3):
            for bx in range(12, 27, 3):
                col = (200, (by * 5) % 200 + 20, (bx * 5) % 200 + 20, 255)
                distorted[by, bx] = col
                distorted[by, bx + 1] = col
                distorted[by + 1, bx] = col
        res_bad = evaluate_runtime_raster_integrity(distorted)
        self.assertFalse(res_bad["passed"])
        self.assertIn("RASTER_NON_AXIS_ALIGNED_TEXELS", " ".join(res_bad["violations"]))

    # ---- 4. Wardrobe Gate: Physical foot baseline drift scaling at 96 TPM ----
    def test_wardrobe_foot_baseline_drift_scales_by_tpm(self) -> None:
        v_a = _make_synthetic_humanoid_cell(192, 256, foot_y=240, coat_pad_x=0, torso_rgb=(72, 96, 128))
        v_b = _make_synthetic_humanoid_cell(192, 256, foot_y=237, coat_pad_x=14, torso_rgb=(176, 84, 62))
        # Drift = 3px: fails at 48 TPM (cap=2.0), passes at 96 TPM (cap=4.0)
        res_48 = evaluate_actor_wardrobe_variants(
            [
                {"id": "a", "albedo": v_a, "atlas_meta": {"texel_density_tpm": 48}},
                {"id": "b", "albedo": v_b, "atlas_meta": {"texel_density_tpm": 48}},
            ]
        )
        self.assertFalse(res_48["passed"])
        self.assertIn("WARDROBE_BASELINE_DRIFT", " ".join(res_48["violations"]))

        res_96 = evaluate_actor_wardrobe_variants(
            [
                {"id": "a", "albedo": v_a, "atlas_meta": {"texel_density_tpm": 96}},
                {"id": "b", "albedo": v_b, "atlas_meta": {"texel_density_tpm": 96}},
            ]
        )
        self.assertTrue(res_96["passed"], f"Expected 3px foot drift at 96 TPM (cap=4.0px) to pass: {res_96}")
        self.assertAlmostEqual(res_96["metrics"]["effective_max_foot_baseline_drift_px"], 4.0, places=2)

        # Drift = 6px at 96 TPM (> 4.0) -> MUST FAIL
        v_c = _make_synthetic_humanoid_cell(192, 256, foot_y=234, coat_pad_x=14, torso_rgb=(176, 84, 62))
        res_96_fail = evaluate_actor_wardrobe_variants(
            [
                {"id": "a", "albedo": v_a, "atlas_meta": {"texel_density_tpm": 96}},
                {"id": "c", "albedo": v_c, "atlas_meta": {"texel_density_tpm": 96}},
            ]
        )
        self.assertFalse(res_96_fail["passed"])
        self.assertIn("WARDROBE_BASELINE_DRIFT", " ".join(res_96_fail["violations"]))

    # ---- 5. NATIVE-HD-GPU-EFFICIENCY-01 --require-actor-hd: 96 TPM passes, 48 TPM fails, missing fails ----
    def test_native_hd_actor_coherence_gate_api_and_cli(self) -> None:
        # 96 TPM in 1280x720 (frustum_h=7.5m -> 96 px/m -> mag=1.0x <= 1.45) -> PASS
        res_96 = evaluate_native_hd_gpu_efficiency(
            _make_native_hd_telemetry(with_actor_hd=True, tpm=96.0, frustum_h=7.5),
            require_actor_hd=True,
        )
        self.assertEqual(res_96["gate"], NATIVE_HD_GPU_GATE_ID)
        self.assertTrue(res_96["passed"], f"Expected 96 TPM actor coherence to pass: {res_96}")
        self.assertTrue(res_96["metrics"]["actor_hd_audited"])
        self.assertAlmostEqual(res_96["metrics"]["actor_screen_magnification"], 1.0, places=4)

        # 48 TPM in 1280x720 (frustum_h=7.5m -> mag=2.0x > 1.45) -> MUST FAIL BOTH codes
        res_48 = evaluate_native_hd_gpu_efficiency(
            _make_native_hd_telemetry(with_actor_hd=True, tpm=48.0, frustum_h=7.5),
            require_actor_hd=True,
        )
        self.assertFalse(res_48["passed"])
        joined_48 = " ".join(res_48["violations"])
        self.assertIn("LOW_RES_ACTOR_TEXEL_DENSITY", joined_48)
        self.assertIn("BLURRY_ACTOR_TEXEL_MAGNIFICATION", joined_48)
        self.assertAlmostEqual(res_48["metrics"]["actor_screen_magnification"], 2.0, places=4)

        # Missing actor HD keys when require_actor_hd=True -> MUST FAIL
        res_missing = evaluate_native_hd_gpu_efficiency(
            _make_native_hd_telemetry(with_actor_hd=False),
            require_actor_hd=True,
        )
        self.assertFalse(res_missing["passed"])
        self.assertIn("MISSING_ACTOR_HD_METRICS", " ".join(res_missing["violations"]))

        # Backward compatibility: require_actor_hd=False with omitted keys -> MUST PASS
        res_legacy = evaluate_native_hd_gpu_efficiency(
            _make_native_hd_telemetry(with_actor_hd=False),
            require_actor_hd=False,
        )
        self.assertTrue(res_legacy["passed"])
        self.assertFalse(res_legacy["metrics"]["actor_hd_audited"])

        # CLI subprocess end-to-end (--mode native-hd-gpu --require-actor-hd)
        gate_script = VERIFIERS_DIR / "viewport_adaptation_gate.py"
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            pass_p = root / "actor96.json"
            fail_p = root / "actor48.json"
            miss_p = root / "missing.json"
            pass_p.write_text(json.dumps(_make_native_hd_telemetry(with_actor_hd=True, tpm=96.0)), encoding="utf-8")
            fail_p.write_text(json.dumps(_make_native_hd_telemetry(with_actor_hd=True, tpm=48.0)), encoding="utf-8")
            miss_p.write_text(json.dumps(_make_native_hd_telemetry(with_actor_hd=False)), encoding="utf-8")

            p_ok = subprocess.run(
                [sys.executable, str(gate_script), "--mode", "native-hd-gpu", "--require-actor-hd", "--telemetry-json", str(pass_p)],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(p_ok.returncode, 0, p_ok.stderr)
            self.assertTrue(json.loads(p_ok.stdout)["passed"])

            p_bad = subprocess.run(
                [sys.executable, str(gate_script), "--mode", "native-hd-gpu", "--require-actor-hd", "--telemetry-json", str(fail_p)],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(p_bad.returncode, 1)
            bad_rep = json.loads(p_bad.stdout)
            self.assertIn("LOW_RES_ACTOR_TEXEL_DENSITY", " ".join(bad_rep["violations"]))
            self.assertIn("BLURRY_ACTOR_TEXEL_MAGNIFICATION", " ".join(bad_rep["violations"]))

            p_miss = subprocess.run(
                [sys.executable, str(gate_script), "--mode", "native-hd-gpu", "--require-actor-hd", "--telemetry-json", str(miss_p)],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(p_miss.returncode, 1)
            self.assertIn("MISSING_ACTOR_HD_METRICS", " ".join(json.loads(p_miss.stdout)["violations"]))

    # ---- 6. v8.11 Combined Full-HD 1920x1080 + --require-actor-hd + --require-3d-actors ----
    def test_v811_full_hd_retina_and_3d_actor_coherence(self) -> None:
        tel_fhd_3d = _make_native_hd_telemetry(with_actor_hd=True, tpm=256.0, frustum_h=7.5)
        tel_fhd_3d["scene_width"] = 1920
        tel_fhd_3d["scene_height"] = 1080  # 2,073,600 px <= 2,350,000
        tel_fhd_3d["main_pass_draw_calls"] = 128
        tel_fhd_3d["shadow_pass_draw_calls"] = 148
        tel_fhd_3d["actor_render_mode"] = "realtime_3d_glb"
        tel_fhd_3d["actor_mesh_triangles"] = 2800

        res_ok = evaluate_native_hd_gpu_efficiency(
            tel_fhd_3d, require_actor_hd=True, require_3d_actors=True
        )
        self.assertTrue(res_ok["passed"], f"Expected Full-HD + 3D GLB actor to pass: {res_ok}")
        self.assertTrue(res_ok["metrics"]["actors_3d_audited"])
        self.assertEqual(res_ok["metrics"]["scene_pixels"], 2_073_600)

        # Unthrottled 4K (3840x2160) must still fail overdraw budget
        tel_4k = dict(tel_fhd_3d)
        tel_4k["scene_width"] = 3840
        tel_4k["scene_height"] = 2160
        res_4k = evaluate_native_hd_gpu_efficiency(
            tel_4k, require_actor_hd=True, require_3d_actors=True
        )
        self.assertFalse(res_4k["passed"])
        self.assertIn("UNBOUNDED_OVERDRAW_PIXELS", " ".join(res_4k["violations"]))

        # Sprite fallback fails when require_3d_actors=True, passes when require_3d_actors=False
        tel_sprite = dict(tel_fhd_3d)
        tel_sprite["actor_render_mode"] = "pixel_sprite"
        res_sprite_fail = evaluate_native_hd_gpu_efficiency(
            tel_sprite, require_actor_hd=True, require_3d_actors=True
        )
        self.assertFalse(res_sprite_fail["passed"])
        self.assertIn("NON_3D_SPRITE_ACTOR_FALLBACK", " ".join(res_sprite_fail["violations"]))

        res_sprite_compat = evaluate_native_hd_gpu_efficiency(
            tel_sprite, require_actor_hd=True, require_3d_actors=False
        )
        self.assertTrue(res_sprite_compat["passed"])

        # Degenerate 3D mesh (< 500 tris) fails
        tel_degen = dict(tel_fhd_3d)
        tel_degen["actor_mesh_triangles"] = 120
        res_degen = evaluate_native_hd_gpu_efficiency(
            tel_degen, require_actor_hd=True, require_3d_actors=True
        )
        self.assertFalse(res_degen["passed"])
        self.assertIn("DEGENERATE_3D_ACTOR_GEOMETRY", " ".join(res_degen["violations"]))


if __name__ == "__main__":
    unittest.main()
