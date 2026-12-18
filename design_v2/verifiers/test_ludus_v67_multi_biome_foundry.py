#!/usr/bin/env python3
"""Regression tests for LUDUS-HARNESS v6.7 Multi-Biome HD-2D Foundry & Story/Character Gates."""
from __future__ import annotations

import importlib.util
import sys
import tempfile
import unittest
from pathlib import Path

VERIFIER_DIR = Path(__file__).resolve().parent
FOUNDRY_DIR = VERIFIER_DIR.parent / "foundry"
if str(VERIFIER_DIR) not in sys.path:
    sys.path.insert(0, str(VERIFIER_DIR))

from hd2d_godot_gate import audit_hd2d_godot_project


def _load_blender_foundry_module():
    spec = importlib.util.spec_from_file_location(
        "blender_hd2d_asset_foundry",
        FOUNDRY_DIR / "blender_hd2d_asset_foundry.py",
    )
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(mod)
    return mod


class TestLudusV67MultiBiomeFoundry(unittest.TestCase):
    def test_multi_biome_palette_textures_are_distinct_and_valid_png(self) -> None:
        foundry = _load_blender_foundry_module()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            dusk = foundry._gen_pixel_textures(root / "eastern_dusk", "eastern_dusk")
            gothic = foundry._gen_pixel_textures(root / "gothic_nocturne", "gothic_nocturne")

            required = {
                "stone_flag",
                "plaster_timber",
                "roof_slate",
                "wood_beam",
                "bark",
                "lantern_glow",
                "grass",
                "sanctum_floor",
                "leaf_maple",
                "leaf_pine",
            }
            self.assertTrue(required.issubset(set(dusk.keys())))
            self.assertTrue(required.issubset(set(gothic.keys())))

            differing_keys = 0
            for key in required:
                b_dusk = dusk[key].read_bytes()
                b_gothic = gothic[key].read_bytes()
                self.assertTrue(b_dusk.startswith(b"\x89PNG\r\n\x1a\n"))
                self.assertTrue(b_gothic.startswith(b"\x89PNG\r\n\x1a\n"))
                if b_dusk != b_gothic:
                    differing_keys += 1
            self.assertGreaterEqual(differing_keys, 8, "gothic_nocturne must visually diverge from eastern_dusk")

    def test_v66_story_and_portrait_telemetry_detected_in_godot_gate(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            gp = root / "godot_project"
            (gp / "scripts" / "core").mkdir(parents=True)
            (gp / "assets" / "sprites" / "portraits").mkdir(parents=True)
            (gp / "assets" / "models").mkdir(parents=True)
            (gp / "assets" / "fonts").mkdir(parents=True)
            (gp / "shaders").mkdir(parents=True)

            (gp / "project.godot").write_text(
                'config_version=5\n[rendering]\ntextures/canvas_textures/default_texture_filter=0\n'
                '[gui]\ntheme/custom_font="res://assets/fonts/ui_cjk.ttf"\n',
                encoding="utf-8",
            )
            (gp / "assets" / "fonts" / "ui_cjk.ttf").write_bytes(b"FAKEFONT")
            for idx in range(4):
                (gp / "assets" / "sprites" / "portraits" / f"portrait_p{idx}.png").write_bytes(b"\x89PNG\r\n\x1a\n")
            (gp / "scripts" / "core" / "story_director.gd").write_text(
                'class_name StoryDirector\nfunc get_story() -> Dictionary:\n'
                '\treturn {"opening_prologue": [], "ending_epilogue": []}\n',
                encoding="utf-8",
            )
            (gp / "scripts" / "core" / "cinematic_cutscene_ui.gd").write_text(
                'class_name CinematicCutsceneUI\nfunc play_cutscene(_k: String) -> void:\n\tpass\n',
                encoding="utf-8",
            )
            rep = audit_hd2d_godot_project(root, enforce_strict=False, enforce_commercial=False)
            self.assertTrue(rep["has_story_arc"])
            self.assertTrue(rep["has_character_portraits"])
            self.assertEqual(rep["portrait_assets_count"], 4)


if __name__ == "__main__":
    unittest.main()
