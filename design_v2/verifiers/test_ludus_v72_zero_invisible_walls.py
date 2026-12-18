#!/usr/bin/env python3
"""Regression tests for LUDUS-HARNESS v7.2 Zero-Invisible-Walls (`HD2D-ENV-BOUNDARY-01`) & Gate Integrity."""
from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

VERIFIER_DIR = Path(__file__).resolve().parent
if str(VERIFIER_DIR) not in sys.path:
    sys.path.insert(0, str(VERIFIER_DIR))

from hd2d_godot_gate import audit_hd2d_godot_project


class TestLudusV72ZeroInvisibleWalls(unittest.TestCase):
    def test_coordinate_projection_air_wall_is_blocked_while_camera_clamp_is_exempt(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            gp = root / "godot_project"
            (gp / "scripts").mkdir(parents=True)
            (gp / "project.godot").write_text("config_version=5\ntextures/canvas_textures/default_texture_filter=0\n", encoding="utf-8")

            # Camera rig with legitimate framing bounds clamp MUST NOT trigger HD2D_BOUNDARY_COORD_WALL
            (gp / "scripts" / "camera_rig.gd").write_text(
                "extends Node3D\n"
                "var camera := Camera3D.new()\n"
                "func _clamp_framing(aim: Vector3) -> Vector3:\n"
                "\treturn Vector3(clampf(aim.x, -10.0, 10.0), aim.y, clampf(aim.z, -8.0, 8.0))\n",
                encoding="utf-8",
            )
            # Clean physics actor + StaticBody3D world MUST PASS
            (gp / "scripts" / "world.gd").write_text(
                "extends Node3D\n"
                "var body := CharacterBody3D.new()\n"
                "func _build():\n"
                "\tvar wall := StaticBody3D.new()\n"
                "\tadd_child(wall)\n"
                "func _physics_process(delta: float) -> void:\n"
                "\tvar mv := Input.get_vector('a','d','w','s')\n"
                "\tbody.velocity = Vector3(mv.x, -6.0, mv.y)\n"
                "\tbody.move_and_slide()\n",
                encoding="utf-8",
            )
            clean_rep = audit_hd2d_godot_project(root, enforce_strict=False, enforce_commercial=False)
            self.assertTrue(clean_rep["has_zero_invisible_walls_physics"])
            self.assertEqual(clean_rep["coord_wall_files"], [])
            self.assertFalse(any("HD2D_BOUNDARY_COORD_WALL" in x for x in clean_rep["issues"] + clean_rep["warnings"]))

            # Injecting an actor coordinate-projection air-wall MUST trigger HD2D_BOUNDARY_COORD_WALL!
            (gp / "scripts" / "world.gd").write_text(
                "extends Node3D\n"
                "func _clamp_walkable(c: Vector3, prev: Vector3) -> Vector3:\n"
                "\tvar p := Vector3(clampf(c.x, -7.8, 7.6), 0.0, clampf(c.z, -7.25, 5.65))\n"
                "\tif p.x < -4.2 and p.z < -2.6:\n"
                "\t\tp.z = -2.6\n"
                "\treturn p\n"
                "func _process(delta: float) -> void:\n"
                "\tvar mv := Input.get_vector('a','d','w','s')\n",
                encoding="utf-8",
            )
            bad_rep = audit_hd2d_godot_project(root, enforce_strict=True, enforce_commercial=True)
            self.assertFalse(bad_rep["has_zero_invisible_walls_physics"])
            self.assertTrue(any("HD2D_BOUNDARY_COORD_WALL" in x for x in bad_rep["issues"]))
            self.assertTrue(any("HD2D_BOUNDARY_NO_PHYSICS_ACTOR" in x for x in bad_rep["issues"]))

    def test_v72_anti_silent_pass_wires_newer_signals_into_warnings_or_issues(self) -> None:
        """Verifies Claude Opus AP-06 fix: v6.6-v7.2 signals never silently pass when missing."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            gp = root / "godot_project"
            gp.mkdir(parents=True)
            (gp / "project.godot").write_text("config_version=5\n", encoding="utf-8")
            rep = audit_hd2d_godot_project(root, enforce_strict=False, enforce_commercial=False)
            all_msgs = "\n".join(rep["issues"] + rep["warnings"])
            for expected_code in (
                "HD2D_STORY_MISSING_ARC",
                "HD2D_CHAR_MISSING_PORTRAITS",
                "HD2D_8DIR_MISSING_LOCOMOTION",
                "HD2D_POV_MISSING_DYNAMIC_PARTY",
                "HD2D_STORYBOARD_MISSING",
                "HD2D_PBR_MISSING_PIXEL_NORMALS",
                "HD2D_ATMO_MISSING_VOLUMETRICS",
                "HD2D_ATMO_MISSING_HORIZON_BACKDROP",
                "HD2D_TRAVERSAL_MISSING_SURFACE_PARITY",
                "HD2D_VFX_MISSING_SHADER_COMBAT",
                "HD2D_MOBILE_TOUCH_MISSING",
                "HD2D_MOBILE_WEB_PERF_MISSING",
            ):
                self.assertIn(expected_code, all_msgs, f"{expected_code} silently passed without warning/issue!")

    def test_v75_web_audio_generator_requires_web_wav_fast_path(self) -> None:
        """Verifies HD2D-WEB-AUDIO-PERF-01 catches raw AudioStreamGenerator without Web AudioStreamWAV fast path."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            gp = root / "godot_project"
            (gp / "scripts").mkdir(parents=True)
            (gp / "project.godot").write_text("config_version=5\n", encoding="utf-8")
            (gp / "scripts" / "bgm.gd").write_text(
                "extends Node\nvar gen := AudioStreamGenerator.new()\n",
                encoding="utf-8",
            )
            bad = audit_hd2d_godot_project(root, enforce_strict=False, enforce_commercial=False)
            self.assertFalse(bad["has_web_wav_fast_path"])
            self.assertTrue(any("HD2D_WEB_AUDIO_GENERATOR_STALL" in w for w in bad["warnings"]))

            (gp / "scripts" / "bgm.gd").write_text(
                "extends Node\nvar gen := AudioStreamGenerator.new()\n"
                "func _ready():\n\tif OS.has_feature('web'):\n\t\tvar wav := AudioStreamWAV.new()\n",
                encoding="utf-8",
            )
            good = audit_hd2d_godot_project(root, enforce_strict=False, enforce_commercial=False)
            self.assertTrue(good["has_web_wav_fast_path"])
            self.assertFalse(any("HD2D_WEB_AUDIO_GENERATOR_STALL" in w for w in good["warnings"]))

    def test_v77_env_texture_aliasing_gate_catches_bare_nearest_and_missing_mips(self) -> None:
        """Verifies HD2D-MAT-01b & HD2D-TEX-AA-01 catch bare 3D NEAREST, mipmaps=false & normal floor bug."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            gp = root / "godot_project"
            (gp / "scripts").mkdir(parents=True)
            (gp / "assets" / "textures" / "hd2d").mkdir(parents=True)
            (gp / "project.godot").write_text("config_version=5\n", encoding="utf-8")
            (gp / "scripts" / "mat.gd").write_text(
                "extends RefCounted\nfunc f():\n\tvar mat := StandardMaterial3D.new()\n"
                "\tmat.texture_filter = BaseMaterial3D.TEXTURE_FILTER_NEAREST\n"
                "\tmat.normal_scale = maxf(1.25, mat.normal_scale)\n",
                encoding="utf-8",
            )
            (gp / "assets" / "textures" / "hd2d" / "px_stone.png.import").write_text(
                "[params]\nmipmaps/generate=false\n", encoding="utf-8"
            )
            bad = audit_hd2d_godot_project(root, enforce_strict=False, enforce_commercial=False)
            self.assertFalse(bad["has_env_tex_aa"])
            warn_str = "\n".join(bad["warnings"])
            self.assertIn("HD2D_ENV_NEAREST_NO_MIPMAP", warn_str)
            self.assertIn("HD2D_TEX_MIPMAP_OFF", warn_str)
            self.assertIn("HD2D_TEX_NO_ANISOTROPY", warn_str)
            self.assertIn("HD2D_PBR_NORMAL_FLOOR_BUG", warn_str)


if __name__ == "__main__":
    unittest.main()
