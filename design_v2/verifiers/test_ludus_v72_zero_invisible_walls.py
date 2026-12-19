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

    def test_v78_side_walk_stride_repair_and_wayfinding_gate(self) -> None:
        """Verifies HD2D-LOCO-STRIDE-01 & HD2D-WAYFIND-01 catch frozen side walks and missing path contrast, and pass after repair."""
        import json as _json
        import numpy as _np
        from PIL import Image as _Image

        sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "foundry"))
        from hd2d_spriteframes_foundry import enhance_frozen_side_walk_stride, measure_stride_span_ratio

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            gp = root / "godot_project"
            (gp / "scripts").mkdir(parents=True)
            anim_dir = gp / "assets" / "sprites" / "animated"
            anim_dir.mkdir(parents=True)
            (gp / "project.godot").write_text("config_version=5\n", encoding="utf-8")
            (gp / "scripts" / "world.gd").write_text(
                "extends Node3D\nfunc _physics_process(_d):\n\tvar v = Input.get_vector('move_left','move_right','move_up','move_down')\n",
                encoding="utf-8",
            )

            # Synthesize a 4-frame frozen side-walk sprite (identical wide boots on all 4 frames -> span_ratio = 1.0)
            cw, ch = 96, 120
            frame = _np.zeros((ch, cw, 4), dtype=_np.uint8)
            frame[16:92, 32:64] = (220, 225, 235, 255)   # Torso & robe
            frame[92:114, 24:40] = (55, 58, 72, 255)     # Back boot
            frame[92:114, 56:72] = (70, 74, 88, 255)     # Front boot
            frozen_frames = [frame.copy() for _ in range(4)]
            sheet = _np.concatenate(frozen_frames, axis=1)
            _Image.fromarray(sheet, "RGBA").save(anim_dir / "hero_anim_sheet.png")
            regs = [{"x": i * cw, "y": 0, "w": cw, "h": ch} for i in range(4)]
            (anim_dir / "hero_anim_meta.json").write_text(
                _json.dumps({"animations": {"walk_e": {"regions": regs}}}), encoding="utf-8"
            )

            bad = audit_hd2d_godot_project(root, enforce_strict=False, enforce_commercial=False)
            self.assertFalse(bad["has_walkable_path_affordance"])
            self.assertFalse(bad["has_side_walk_stride_alternation"])
            warn_str = "\n".join(bad["warnings"])
            self.assertIn("HD2D_WAYFIND_LOW_CONTRAST", warn_str)
            self.assertIn("HD2D_LOCO_FROZEN_SIDE_WALK", warn_str)

            # Repair using universal v7.8 4-phase stride synthesizer + add walkable path affordance
            repaired = enhance_frozen_side_walk_stride(frozen_frames, facing_sign=1, ground_y=113)
            ratio_after, _ = measure_stride_span_ratio(repaired)
            self.assertLessEqual(ratio_after, 0.72)
            _Image.fromarray(_np.concatenate(repaired, axis=1), "RGBA").save(anim_dir / "hero_anim_sheet.png")
            (gp / "scripts" / "world.gd").write_text(
                "extends Node3D\nfunc _build_walkable_path_affordances():\n\tvar deck = 'WalkableRoad_Main'\n"
                "func _physics_process(_d):\n\tvar v = Input.get_vector('move_left','move_right','move_up','move_down')\n",
                encoding="utf-8",
            )
            good = audit_hd2d_godot_project(root, enforce_strict=False, enforce_commercial=False)
            self.assertTrue(good["has_walkable_path_affordance"])
            self.assertTrue(good["has_side_walk_stride_alternation"])
            self.assertFalse(any("HD2D_LOCO_FROZEN_SIDE_WALK" in w for w in good["warnings"]))

    def test_v79_blind_replica_fixes_typed_exports_comment_ignore_despill_and_web_prep(self) -> None:
        """Verifies all v7.9 blind-replica fixes: typed @export cam, # SphereMesh comments, .ttc font, web prep & PBR presets."""
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "foundry"))
        from godot_web_and_import_prep import ensure_web_export_preset, fix_env_texture_imports, patch_web_html
        from hd2d_pbr_pixel_foundry import build_anti_aliased_preset

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            gp = root / "godot_project"
            (gp / "scripts").mkdir(parents=True)
            (gp / "assets" / "fonts").mkdir(parents=True)
            (gp / "assets" / "textures" / "hd2d").mkdir(parents=True)
            (root / "dist" / "web").mkdir(parents=True)

            # 1. Verify godot_web_and_import_prep fixes mipmaps, creates Web preset & patches HTML with DPR cap
            (gp / "assets" / "textures" / "hd2d" / "px_stone.png.import").write_text(
                "[params]\nmipmaps/generate=false\n", encoding="utf-8"
            )
            imp_res = fix_env_texture_imports(gp)
            self.assertEqual(imp_res["updated"], 1)
            self.assertTrue(ensure_web_export_preset(gp))
            html_p = root / "dist" / "web" / "index.html"
            html_p.write_text('<html><head><meta name="viewport" content="width=device-width"></head><body></body></html>', encoding="utf-8")
            self.assertTrue(patch_web_html(html_p))
            self.assertIn("devicePixelRatio", html_p.read_text(encoding="utf-8"))

            # 2. Verify typed @export camera vars, `# ZERO SphereMesh` comments & `.ttc` CJK fonts pass cleanly
            (gp / "assets" / "fonts" / "ui.ttc").write_bytes(b"ttcf")
            (gp / "project.godot").write_text(
                'config_version=5\n[gui]\ntheme/custom_font="res://assets/fonts/ui.ttc"\n'
                '[display]\nwindow/dpi/allow_hidpi.web=true\n'
                '[rendering]\ntextures/default_filters/anisotropic_filtering_level=3\n',
                encoding="utf-8",
            )
            (gp / "scripts" / "cam.gd").write_text(
                "extends Node3D\n# Bowl-card tree canopy (ZERO SphereMesh!)\n"
                "@export var pitch_degrees: float = -24.0\n@export var default_fov: float = 25.0\n"
                "func _ready():\n\tvar c = '中文界面'\n",
                encoding="utf-8",
            )
            res = audit_hd2d_godot_project(root, enforce_strict=False, enforce_commercial=False)
            self.assertFalse(res["clay_sphere_tree_detected"])
            self.assertEqual(res["camera_pitch_deg"], [-24.0])
            self.assertEqual(res["camera_fov_deg"], [25.0])
            self.assertTrue(res["has_bundled_cjk_font"])
            self.assertEqual(res["env_tex_imports_missing_mips"], [])

            # 3. Verify built-in v7.9 anti-aliased PBR preset generator produces all 4 maps cleanly
            p_res = build_anti_aliased_preset(gp / "assets" / "textures" / "hd2d", "sanctum_floor", size=64)
            self.assertTrue(Path(p_res["albedo"]).is_file())
            self.assertTrue(Path(p_res["normal"]).is_file())
            self.assertTrue(Path(p_res["roughness"]).is_file())
            self.assertTrue(Path(p_res["ao"]).is_file())

    def test_v80_particle_craft_gate_and_hurt_vfx_kit(self) -> None:
        """Verifies HD2D-PARTICLE-CRAFT-01 catches raw square ambient cubes & missing hurt stack, and passes once v8.0 kit is wired."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            gp = root / "godot_project"
            (gp / "scripts").mkdir(parents=True)
            (gp / "shaders").mkdir(parents=True)
            (gp / "project.godot").write_text("config_version=5\n", encoding="utf-8")

            # Bad project: combat with raw BoxMesh ambient embers and no SDF particle shader / hurt kit
            (gp / "scripts" / "battle.gd").write_text(
                "extends Node3D\n"
                "func spawn_damage_number():\n"
                "\tvar lbl = Label3D.new()\n"
                "\tvar p = CPUParticles3D.new()\n"
                "\tvar ember_mesh := BoxMesh.new()\n"
                "\tember_mesh.size = Vector3(0.06, 0.06, 0.06)\n",
                encoding="utf-8",
            )
            bad = audit_hd2d_godot_project(root, enforce_strict=False, enforce_commercial=False)
            self.assertTrue(bad["raw_cube_ambient_particles"])
            self.assertFalse(bad["has_sdf_particle_shader"])
            self.assertFalse(bad["has_layered_hurt_particles"])
            warn_str = "\n".join(bad["warnings"])
            self.assertIn("HD2D_PARTICLE_RAW_SQUARE_BAN", warn_str)
            self.assertIn("HD2D_PARTICLE_MISSING_HURT_STACK", warn_str)

            # Good project: wire v8.0 hd2d_vfx_particle.gdshader + HD2DParticleVFXKit
            harness_rt = Path(__file__).resolve().parent.parent / "runtime" / "godot"
            (gp / "shaders" / "hd2d_vfx_particle.gdshader").write_text(
                (harness_rt / "shaders" / "hd2d_vfx_particle.gdshader").read_text(encoding="utf-8"),
                encoding="utf-8",
            )
            (gp / "scripts" / "battle.gd").write_text(
                "extends Node3D\n"
                "var kit := HD2DParticleVFXKit.new()\n"
                "func _ready():\n"
                "\tvar lbl = Label3D.new()\n"
                "\tvar motes = HD2DParticleVFXKit.make_ambient_bokeh_motes('res://shaders/hd2d_vfx_particle.gdshader')\n"
                "\tkit.spawn_hurt_impact(Vector3.ZERO, Vector3(-1, 0.2, 0.1), 'blade', 1.0)\n"
                "\tHD2DParticleVFXKit.apply_hurt_recoil(self, Vector3(-1, 0, 0))\n",
                encoding="utf-8",
            )
            good = audit_hd2d_godot_project(root, enforce_strict=False, enforce_commercial=False)
            self.assertFalse(good["raw_cube_ambient_particles"])
            self.assertTrue(good["has_sdf_particle_shader"])
            self.assertTrue(good["has_layered_hurt_particles"])
            good_warn_str = "\n".join(good["warnings"])
            self.assertNotIn("HD2D_PARTICLE_RAW_SQUARE_BAN", good_warn_str)
            self.assertNotIn("HD2D_PARTICLE_MISSING_HURT_STACK", good_warn_str)


if __name__ == "__main__":
    unittest.main()
