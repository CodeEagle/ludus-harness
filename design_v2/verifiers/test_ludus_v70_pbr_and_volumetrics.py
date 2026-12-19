#!/usr/bin/env python3
"""Regression tests for LUDUS-HARNESS v7.0 Octopath Pixel PBR Foundry & Volumetric Telemetry."""
from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
from PIL import Image

VERIFIER_DIR = Path(__file__).resolve().parent
FOUNDRY_DIR = VERIFIER_DIR.parent / "foundry"
for p in (str(VERIFIER_DIR), str(FOUNDRY_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

from hd2d_godot_gate import audit_hd2d_godot_project
from hd2d_pbr_pixel_foundry import build_pbr_pixel_set


def _make_cobble_fixture(path: Path, size: int = 128) -> None:
    arr = np.full((size, size, 3), (78, 86, 98), dtype=np.uint8)
    arr[::16, :, :] = (24, 28, 36)
    arr[:, ::24, :] = (24, 28, 36)
    arr[1::16, :, :] = (118, 126, 138)
    Image.fromarray(arr, "RGB").save(path)


class TestLudusV70OctopathPBR(unittest.TestCase):
    def test_pbr_pixel_foundry_generates_albedo_normal_wet_roughness_and_ao(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src = root / "cobble.png"
            out = root / "pbr"
            _make_cobble_fixture(src, 128)

            res = build_pbr_pixel_set(
                input_path=src,
                out_dir=out,
                name="px_stone_flag",
                target_size=128,
                palette_colors=32,
                normal_strength=2.6,
                base_roughness=0.88,
                wetness=0.75,
                seed=42,
            )
            self.assertTrue(res["ok"])
            for key in ("albedo", "normal", "roughness", "ao"):
                p = Path(res[key])
                self.assertTrue(p.is_file(), f"missing {key}")
                with Image.open(p) as im:
                    self.assertEqual(im.size, (128, 128))

            # Selective puddle wetness must produce glossy puddle pockets (<0.50) AND dry matte stone (>0.78)
            r_min, r_max = res["roughness_range"]
            self.assertLess(r_min, 0.50)
            self.assertGreater(r_max, 0.78)

            # Normal map must have real non-flat X/Y slope variation around 128
            with Image.open(res["normal"]) as normal_im:
                narr = np.asarray(normal_im, dtype=np.int32)
            self.assertGreater(int(narr[..., 0].max() - narr[..., 0].min()), 40)
            self.assertGreater(int(narr[..., 1].max() - narr[..., 1].min()), 40)

    def test_v70_pbr_and_volumetric_telemetry_detected_in_godot_gate(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            gp = root / "godot_project"
            (gp / "assets" / "textures" / "hd2d").mkdir(parents=True)
            (gp / "shaders").mkdir(parents=True)
            (gp / "scripts").mkdir(parents=True)
            (gp / "project.godot").write_text("config_version=5\n", encoding="utf-8")
            (gp / "assets" / "textures" / "hd2d" / "px_stone_flag_normal.png").write_bytes(b"\x89PNG\r\n\x1a\n")
            (gp / "assets" / "textures" / "hd2d" / "px_stone_flag_roughness.png").write_bytes(b"\x89PNG\r\n\x1a\n")
            (gp / "shaders" / "volumetric_light_beam.gdshader").write_text("shader_type spatial;\n", encoding="utf-8")
            (gp / "scripts" / "helpers.gd").write_text(
                "func f():\n\tenv.ssao_enabled = true\n\tenv.volumetric_fog_enabled = true\n\tspawn_horizon_backdrop()\n",
                encoding="utf-8",
            )
            rep = audit_hd2d_godot_project(root, enforce_strict=False, enforce_commercial=False)
            self.assertTrue(rep["has_pbr_pixel_normals"])
            self.assertTrue(rep["has_volumetric_lighting"])
            self.assertTrue(rep["has_horizon_backdrop"])


if __name__ == "__main__":
    unittest.main()
