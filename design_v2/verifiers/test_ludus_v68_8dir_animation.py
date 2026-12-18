#!/usr/bin/env python3
"""Regression tests for LUDUS-HARNESS v6.8 8-Direction SpriteFrames Foundry & WebGL2 <=4096 Atlas Gate."""
from __future__ import annotations

import json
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
from hd2d_spriteframes_foundry import DIR8_ORDER, build_spriteframes_bundle


def _make_synthetic_dir5_sheet(path: Path, cell_w: int = 80, cell_h: int = 96, cols: int = 4) -> None:
    """Create a synthetic 5-row (S,SW,W,NW,N) x 4-col magenta sprite sheet with distinct silhouettes per row."""
    rows = 5
    arr = np.zeros((rows * cell_h, cols * cell_w, 4), dtype=np.uint8)
    arr[..., 0] = 255
    arr[..., 1] = 0
    arr[..., 2] = 255
    arr[..., 3] = 255

    row_colors = [
        (220, 60, 60),
        (60, 200, 100),
        (70, 120, 230),
        (220, 180, 50),
        (160, 80, 210),
    ]
    for r in range(rows):
        col_rgb = row_colors[r]
        for c in range(cols):
            y0 = r * cell_h + 14
            x0 = c * cell_w + 22
            # Body block
            arr[y0 : y0 + 52, x0 : x0 + 36, :3] = col_rgb
            # Stride-alternating boots
            shift = (-4 if c % 2 == 0 else 4)
            arr[y0 + 52 : y0 + 70, x0 + 6 + shift : x0 + 16 + shift, :3] = (40, 35, 35)
            arr[y0 + 52 : y0 + 70, x0 + 20 - shift : x0 + 30 - shift, :3] = (40, 35, 35)
    Image.fromarray(arr, "RGBA").save(path)


def _make_base_sprite(path: Path, w: int = 64, h: int = 96) -> None:
    arr = np.zeros((h, w, 4), dtype=np.uint8)
    arr[12:76, 16:48, :] = (200, 90, 90, 255)
    arr[76:92, 20:30, :] = (40, 40, 40, 255)
    arr[76:92, 34:44, :] = (40, 40, 40, 255)
    Image.fromarray(arr, "RGBA").save(path)


class TestLudusV68EightDirAnimation(unittest.TestCase):
    def test_dir5_sheet_expands_to_all_8_directions_and_stays_under_4096(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            base_png = root / "hero.png"
            dir5_png = root / "hero_dir5.png"
            out_dir = root / "out"
            _make_base_sprite(base_png, 64, 96)
            _make_synthetic_dir5_sheet(dir5_png, 80, 96, cols=4)

            res = build_spriteframes_bundle(
                input_path=base_png,
                actor_name="test_hero",
                out_dir=out_dir,
                res_prefix="res://assets/sprites/animated",
                dir5_sheet=dir5_png,
                dir_cols=4,
            )
            self.assertTrue(res["ok"])
            self.assertTrue(res["directional_8way"])
            self.assertLessEqual(res["sheet_size"][0], 4096)
            self.assertLessEqual(res["sheet_size"][1], 4096)
            for d in DIR8_ORDER:
                self.assertIn(f"idle_{d}", res["animations"])
                self.assertIn(f"walk_{d}", res["animations"])

            tres = Path(res["tres_path"]).read_text(encoding="utf-8")
            self.assertIn('&"walk_nw"', tres)
            self.assertIn('&"walk_se"', tres)
            self.assertIn('&"idle_n"', tres)

    def test_webgl2_oversized_atlas_gate_blocks_sheet_over_4096(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            gp = root / "godot_project"
            (gp / "assets" / "sprites" / "animated").mkdir(parents=True)
            (gp / "scripts").mkdir(parents=True)
            (gp / "project.godot").write_text("config_version=5\n", encoding="utf-8")
            (gp / "assets" / "sprites" / "animated" / "giant_anim_meta.json").write_text(
                json.dumps({"directional_8way": True, "sheet_width": 2048, "sheet_height": 8192}),
                encoding="utf-8",
            )
            rep = audit_hd2d_godot_project(root, enforce_strict=False, enforce_commercial=False)
            self.assertFalse(rep["hd2d_godot_ok"])
            self.assertTrue(any("HD2D_ATLAS_EXCEEDS_WEBGL2_4096" in i for i in rep["issues"]))


if __name__ == "__main__":
    unittest.main()
