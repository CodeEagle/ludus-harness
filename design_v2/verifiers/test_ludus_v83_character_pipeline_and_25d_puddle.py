#!/usr/bin/env python3
"""
Regression & Anti-Goodhart test suite for LUDUS-HARNESS v8.3:
  1. `foundry/character_360_pipeline.py` (5-stage 360° character pipeline & manifest)
  2. `verifiers/planar_puddle_reflection_gate.py` (`PLANAR-PUDDLE-REFLECTION-01`)
  3. `verifiers/viewport_adaptation_gate.py` (`ALWAYS-LANDSCAPE-DPAD-01` extension)
"""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np
from PIL import Image

VERIFIERS_DIR = Path(__file__).resolve().parent
FOUNDRY_DIR = VERIFIERS_DIR.parent / "foundry"
for _p in (VERIFIERS_DIR, FOUNDRY_DIR):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import character_360_pipeline as c360
from planar_puddle_reflection_gate import (
    GATE_ID as PUDDLE_GATE_ID,
    evaluate_planar_puddle_reflection,
)
from viewport_adaptation_gate import (
    ALWAYS_LANDSCAPE_GATE_ID,
    evaluate_always_landscape_dpad_adaptation,
    evaluate_portrait_viewport_adaptation,
)


def _save_textured_png(path: Path, width: int, height: int, *, seed: int = 11, blank_cols: int = 0) -> None:
    rng = np.random.default_rng(seed)
    arr = rng.integers(30, 225, size=(height, width, 3), dtype=np.uint8)
    if blank_cols > 0:
        col_w = width // 4
        arr[:, : min(width, col_w * blank_cols), :] = 128
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(arr, mode="RGB").save(path)


class TestCharacter360Pipeline(unittest.TestCase):
    def test_audit_reference_sheets_optional_when_absent(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            res = c360.audit_reference_sheets({"name": "unit_actor"}, Path(td))
            self.assertTrue(res["passed"])
            self.assertEqual(res["status"], "skipped_optional")
            self.assertEqual(res["violations"], [])

    def test_audit_reference_sheets_passes_valid_multicolumn_sheets(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            _save_textured_png(root / "ref/turnaround.png", 1024, 512, seed=1)
            _save_textured_png(root / "ref/outfits.png", 768, 384, seed=2)
            spec = {
                "name": "unit_actor",
                "reference_sheets": {
                    "turnaround": "ref/turnaround.png",
                    "outfits": "ref/outfits.png",
                },
            }
            res = c360.audit_reference_sheets(spec, root)
            self.assertTrue(res["passed"], f"Expected valid reference sheets to pass, got {res}")
            self.assertEqual(res["status"], "passed")
            self.assertEqual(len(res["sheets"]["turnaround"]["sha256"]), 64)
            self.assertEqual(res["sheets"]["turnaround"]["active_columns"], 4)

    def test_audit_reference_sheets_rejects_missing_small_and_blank(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            # Too small
            _save_textured_png(root / "ref/small.png", 256, 128, seed=3)
            # 2 blank columns -> only 2 active columns (< 3 required)
            _save_textured_png(root / "ref/half_blank.png", 800, 400, seed=4, blank_cols=2)
            spec = {
                "name": "unit_actor",
                "reference_sheets": {
                    "missing_sheet": "ref/does_not_exist.png",
                    "small_sheet": "ref/small.png",
                    "blank_sheet": "ref/half_blank.png",
                },
            }
            res = c360.audit_reference_sheets(spec, root)
            self.assertFalse(res["passed"])
            joined = " ".join(res["violations"])
            self.assertIn("REF_SHEET_MISSING", joined)
            self.assertIn("REF_SHEET_TOO_SMALL", joined)
            self.assertIn("REF_SHEET_LOW_COLUMN_CONTENT", joined)

    def test_audit_turntable_outputs_pass_and_fail(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            _save_textured_png(root / "actor_x_360_turnaround_8view.png", 1024, 512, seed=9)
            (root / "actor_x_360_turntable.mp4").write_bytes(b"\x00\x00\x00\x20ftypisom" + b"\xab" * 20000)

            ok = c360.audit_turntable_outputs("actor_x", root)
            self.assertTrue(ok["passed"], f"Expected valid turntable outputs to pass, got {ok}")
            self.assertEqual(ok["sheet"]["width"], 1024)
            self.assertGreaterEqual(ok["video"]["size_bytes"], 16384)

            # Negative: narrow blank PNG + tiny MP4
            _save_textured_png(root / "actor_y_360_turnaround_8view.png", 400, 200, seed=10, blank_cols=4)
            (root / "actor_y_360_turntable.mp4").write_bytes(b"tiny")

            bad = c360.audit_turntable_outputs("actor_y", root)
            self.assertFalse(bad["passed"])
            joined = " ".join(bad["violations"])
            self.assertIn("TURNTABLE_SHEET_TOO_NARROW", joined)
            self.assertIn("TURNTABLE_SHEET_BLANK", joined)
            self.assertIn("TURNTABLE_VIDEO_TOO_SMALL", joined)

    def test_run_pipeline_verify_only_writes_manifest(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            spec_dir = root / "chars"
            out_dir = root / "out"
            spec_dir.mkdir()
            out_dir.mkdir()

            _save_textured_png(spec_dir / "ref/turnaround.png", 640, 320, seed=5)
            _save_textured_png(out_dir / "bot_360_turnaround_8view.png", 960, 480, seed=6)
            (out_dir / "bot_360_turntable.mp4").write_bytes(b"\x00" * 24000)
            _save_textured_png(out_dir / "bot_albedo.png", 96, 128, seed=7)

            spec = {
                "name": "bot",
                "mesh_mode": "gltf_humanoid_v3",
                "reference_sheets": {"turnaround": "ref/turnaround.png"},
            }
            spec_path = spec_dir / "bot.character.json"
            spec_path.write_text(json.dumps(spec), encoding="utf-8")

            atlas_meta = {
                "name": "bot",
                "files": {"albedo": "bot_albedo.png"},
                "animations": {},
            }
            (out_dir / "bot_atlas.json").write_text(json.dumps(atlas_meta), encoding="utf-8")

            ok_gate = {"passed": True, "violations": [], "metrics": {}}
            with (
                mock.patch.object(c360, "evaluate_focal_dominance", return_value=ok_gate),
                mock.patch.object(c360, "evaluate_pixel_cluster_integrity", return_value=ok_gate),
                mock.patch.object(c360, "evaluate_ground_contact_and_stride", return_value=ok_gate),
                mock.patch.object(c360, "evaluate_phase_silhouette_sync", return_value=ok_gate),
                mock.patch.object(c360, "evaluate_anatomical_gait_sanity", return_value=ok_gate),
            ):
                report = c360.run_pipeline(
                    spec_path,
                    out_dir,
                    turntable_dir=out_dir,
                    verify_only=True,
                )

            self.assertTrue(report["passed"], f"Expected verify-only pipeline to pass, got {report}")
            manifest_file = out_dir / "bot_pipeline_manifest.json"
            self.assertTrue(manifest_file.is_file())
            saved = json.loads(manifest_file.read_text(encoding="utf-8"))
            self.assertEqual(saved["actor_id"], "bot")
            self.assertTrue(saved["passed"])


class TestPlanarPuddleReflectionGate(unittest.TestCase):
    def test_strong_puddle_mirror_passes(self) -> None:
        h, w = 360, 640
        rng = np.random.default_rng(21)
        base = rng.integers(12, 34, size=(h, w, 3), dtype=np.uint8)
        refl_off = base.copy()
        refl_on = base.copy()

        # Paint a realistic wet puddle reflection patch inside ground_band (0.15..0.85, 0.64..0.90)
        # Ground band pixels: x=[96..544], y=[230..324] -> patch covers ~25% of ROI with bright cyan/magenta reflection
        refl_on[250:300, 180:400, 0] = np.clip(refl_on[250:300, 180:400, 0].astype(np.int32) + 45, 0, 255).astype(np.uint8)
        refl_on[250:300, 180:400, 1] = np.clip(refl_on[250:300, 180:400, 1].astype(np.int32) + 75, 0, 255).astype(np.uint8)
        refl_on[250:300, 180:400, 2] = np.clip(refl_on[250:300, 180:400, 2].astype(np.int32) + 95, 0, 255).astype(np.uint8)

        res = evaluate_planar_puddle_reflection(refl_on, refl_off)
        self.assertEqual(res["gate"], PUDDLE_GATE_ID)
        self.assertTrue(res["passed"], f"Expected strong planar reflection to pass, got {res}")
        self.assertGreaterEqual(res["metrics"]["ground_mean_delta"], 0.012)
        self.assertGreaterEqual(res["metrics"]["puddle_p95_delta"], 0.045)
        self.assertGreaterEqual(res["metrics"]["active_mirror_pixel_ratio"], 0.08)

    def test_identical_placebo_frames_rejected(self) -> None:
        img = np.full((360, 640, 3), [18, 22, 30], dtype=np.uint8)
        res = evaluate_planar_puddle_reflection(img, img.copy())
        self.assertFalse(res["passed"])
        joined = " ".join(res["violations"])
        self.assertIn("PUDDLE_WEAK_GROUND_MEAN_DELTA", joined)
        self.assertIn("PUDDLE_WEAK_P95_MIRROR_DELTA", joined)
        self.assertIn("PUDDLE_INSUFFICIENT_MIRROR_COVERAGE", joined)

    def test_tiny_speckle_not_enough_coverage_rejected(self) -> None:
        refl_off = np.full((360, 640, 3), [20, 20, 24], dtype=np.uint8)
        refl_on = refl_off.copy()
        # Only a tiny 4x4 bright dot inside the ground band (< 0.1% coverage)
        refl_on[270:274, 300:304, :] = [240, 240, 255]
        res = evaluate_planar_puddle_reflection(refl_on, refl_off)
        self.assertFalse(res["passed"])
        self.assertTrue(any("PUDDLE_INSUFFICIENT_MIRROR_COVERAGE" in v for v in res["violations"]))

    def test_dimension_mismatch_rejected(self) -> None:
        a = np.zeros((360, 640, 3), dtype=np.uint8)
        b = np.zeros((720, 1280, 3), dtype=np.uint8)
        res = evaluate_planar_puddle_reflection(a, b)
        self.assertFalse(res["passed"])
        self.assertTrue(any("PUDDLE_DIMENSION_MISMATCH" in v for v in res["violations"]))


class TestAlwaysLandscapeDpadAdaptation(unittest.TestCase):
    def _valid_dpad_probe(self) -> dict:
        return {
            "up": {"moveX": 0.02, "moveY": 0.96},
            "down": {"moveX": -0.04, "moveY": -0.94},
            "left": {"moveX": -0.95, "moveY": 0.03},
            "right": {"moveX": 0.97, "moveY": -0.02},
            "up_right": {"moveX": 0.71, "moveY": 0.70},
        }

    def test_rotated_portrait_phone_passes(self) -> None:
        rng = np.random.default_rng(42)
        shot = rng.integers(32, 180, size=(844, 390, 3), dtype=np.uint8)
        # Small cinema letterbox bars (~12% total)
        shot[:50, :, :] = [6, 8, 12]
        shot[-50:, :, :] = [6, 8, 12]

        res = evaluate_always_landscape_dpad_adaptation(
            shot,
            {
                "viewport_w": 390,
                "viewport_h": 844,
                "stage_css_w": 844,
                "stage_css_h": 390,
                "auto_rotated_landscape": True,
                "dpad_size_css_px": 132.0,
                "action_btn_min_css_px": 54.0,
                "dpad_probe": self._valid_dpad_probe(),
            },
        )
        self.assertEqual(res["gate"], ALWAYS_LANDSCAPE_GATE_ID)
        self.assertTrue(res["passed"], f"Expected rotated portrait landscape stage to pass, got {res}")

    def test_native_landscape_viewport_passes(self) -> None:
        res = evaluate_always_landscape_dpad_adaptation(
            None,
            {
                "viewport_w": 1280,
                "viewport_h": 720,
                "stage_css_w": 1280,
                "stage_css_h": 720,
                "auto_rotated_landscape": False,
                "dpad_size_css_px": 128.0,
                "action_btn_min_css_px": 48.0,
                "dpad_probe": self._valid_dpad_probe(),
            },
        )
        self.assertTrue(res["passed"], f"Expected native 16:9 landscape to pass, got {res}")

    def test_unrotated_portrait_and_swapped_dpad_rejected(self) -> None:
        # 50% dead black void screenshot
        shot = np.full((844, 390, 3), [4, 6, 10], dtype=np.uint8)
        rng = np.random.default_rng(55)
        shot[220:620, :, :] = rng.integers(40, 170, size=(400, 390, 3), dtype=np.uint8)

        # Classic 90-deg uncompensated D-pad bug: 'up' moves right, 'right' moves down!
        broken_probe = {
            "up": {"moveX": 0.95, "moveY": 0.01},
            "down": {"moveX": -0.92, "moveY": 0.02},
            "left": {"moveX": 0.01, "moveY": 0.94},
            "right": {"moveX": 0.03, "moveY": -0.96},
            "up_right": {"moveX": 0.70, "moveY": -0.71},
        }
        res = evaluate_always_landscape_dpad_adaptation(
            shot,
            {
                "viewport_w": 390,
                "viewport_h": 844,
                "stage_css_w": 390,
                "stage_css_h": 340,  # aspect 1.15 (< 1.55) and area coverage ~0.40 (< 0.78)
                "auto_rotated_landscape": False,
                "dpad_size_css_px": 78.0,
                "action_btn_min_css_px": 32.0,
                "dpad_probe": broken_probe,
            },
        )
        self.assertFalse(res["passed"])
        joined = " ".join(res["violations"])
        self.assertIn("LANDSCAPE_PORTRAIT_NOT_ROTATED", joined)
        self.assertIn("LANDSCAPE_STAGE_ASPECT_OUT_OF_RANGE", joined)
        self.assertIn("LANDSCAPE_LOW_AREA_COVERAGE", joined)
        self.assertIn("LANDSCAPE_DPAD_TOO_SMALL", joined)
        self.assertIn("LANDSCAPE_ACTION_BTN_TOO_SMALL", joined)
        self.assertIn("LANDSCAPE_DPAD_AXIS_MISMATCH:up", joined)
        self.assertIn("LANDSCAPE_DPAD_AXIS_MISMATCH:right", joined)
        self.assertIn("LANDSCAPE_DPAD_AXIS_MISMATCH:up_right", joined)
        self.assertIn("LANDSCAPE_EXCESSIVE_DEAD_VOID", joined)

    def test_existing_portrait_api_preserved(self) -> None:
        res = evaluate_portrait_viewport_adaptation(
            None,
            {
                "viewport_w": 390,
                "viewport_h": 844,
                "stage_css_w": 390,
                "stage_css_h": 640,
                "canvas_w": 975,
                "canvas_h": 1600,
                "min_ui_font_css_px": 11.0,
                "min_touch_target_css_px": 42.0,
                "camera_hor_span_m": 9.0,
            },
            phase="playing",
        )
        self.assertTrue(res["passed"])


if __name__ == "__main__":
    unittest.main()
