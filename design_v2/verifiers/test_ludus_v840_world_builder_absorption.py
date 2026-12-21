#!/usr/bin/env python3
"""Regression tests for LUDUS-HARNESS v8.40 world-builder absorption capabilities."""
from __future__ import annotations

import json
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
VERIFIERS_DIR = REPO_ROOT / "design_v2" / "verifiers"
FOUNDRY_DIR = REPO_ROOT / "design_v2" / "foundry"
GODOT_KITS_DIR = REPO_ROOT / "design_v2" / "runtime" / "godot"

for p in (str(REPO_ROOT), str(VERIFIERS_DIR), str(FOUNDRY_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

from hd2d_world_clearance_and_stage_gate import (  # noqa: E402
    audit_route_continuity,
    find_glb_wheel_suffix_traps,
    inspect_glb_stage,
    sample_layered_floor_height,
    verify_layout_unchanged,
)
from blender_hd2d_asset_foundry import compute_terrace_overhang_profile  # noqa: E402
from blender_hd2d_clearance_probe import collect_probe_points, map_world_to_blender  # noqa: E402


def _build_minimal_glb(
    *,
    with_texture: bool = False,
    uv_count_override: int | None = None,
    node_name: str = "Prop_BridgeDeck",
    invalid_image_magic: bool = False,
) -> bytes:
    """Synthesize a valid minimal binary glTF 2.0 (.glb) buffer for unit tests."""
    # 4 vertices of a simple quad (POSITION: 4x vec3 float32 = 48 bytes)
    pos_bytes = struct.pack(
        "<12f",
        0.0, 0.0, 0.0,
        1.0, 0.0, 0.0,
        1.0, 0.0, 1.0,
        0.0, 0.0, 1.0,
    )
    uv_cnt = 4 if uv_count_override is None else uv_count_override
    uv_bytes = struct.pack(f"<{uv_cnt * 2}f", *([0.0, 0.0] * uv_cnt))
    bin_parts = [pos_bytes]
    buffer_views = [{"buffer": 0, "byteOffset": 0, "byteLength": len(pos_bytes)}]
    accessors = [{"bufferView": 0, "componentType": 5126, "count": 4, "type": "VEC3"}]
    attrs = {"POSITION": 0}

    offset = len(pos_bytes)
    if with_texture or uv_count_override is not None:
        buffer_views.append({"buffer": 0, "byteOffset": offset, "byteLength": len(uv_bytes)})
        accessors.append({"bufferView": 1, "componentType": 5126, "count": uv_cnt, "type": "VEC2"})
        attrs["TEXCOORD_0"] = 1
        bin_parts.append(uv_bytes)
        offset += len(uv_bytes)

    images = []
    textures = []
    if with_texture:
        img_blob = b"BAD_MAGIC_BYTES!!" if invalid_image_magic else (b"\x89PNG\r\n\x1a\n" + b"\x00" * 16)
        bv_idx = len(buffer_views)
        buffer_views.append({"buffer": 0, "byteOffset": offset, "byteLength": len(img_blob)})
        images.append({"bufferView": bv_idx, "mimeType": "image/png"})
        textures.append({"source": 0})
        bin_parts.append(img_blob)
        offset += len(img_blob)

    bin_data = b"".join(bin_parts)
    while len(bin_data) % 4 != 0:
        bin_data += b"\x00"

    gltf = {
        "asset": {"version": "2.0"},
        "nodes": [{"name": node_name, "mesh": 0}],
        "meshes": [{"name": node_name, "primitives": [{"attributes": attrs, "material": 0}]}],
        "materials": [{"name": "Mat_Test"}],
        "textures": textures,
        "images": images,
        "buffers": [{"byteLength": len(bin_data)}],
        "bufferViews": buffer_views,
        "accessors": accessors,
    }
    json_bytes = json.dumps(gltf, separators=(",", ":")).encode("utf-8")
    while len(json_bytes) % 4 != 0:
        json_bytes += b" "

    total_len = 12 + 8 + len(json_bytes) + 8 + len(bin_data)
    header = struct.pack("<4sII", b"glTF", 2, total_len)
    j_chunk = struct.pack("<I4s", len(json_bytes), b"JSON") + json_bytes
    b_chunk = struct.pack("<I4s", len(bin_data), b"BIN\x00") + bin_data
    return header + j_chunk + b_chunk


class TestLudusV840WorldBuilderAbsorption(unittest.TestCase):
    def _make_over_under_bridge_world(self) -> tuple[dict, list]:
        world = {
            "floors": [
                # Lower street running N-S from z=-6 to z=6 under the bridge at y=0
                {"x": -2.0, "z": -6.0, "X": 2.0, "Z": 6.0, "y": 0.0},
                # West ground approach & sloped ramp up to bridge deck (x=-9..-4)
                {"x": -9.0, "z": -1.5, "X": -6.0, "Z": 1.5, "y": 0.0},
                {"x": -6.0, "z": -1.5, "X": -2.0, "Z": 1.5, "y": 0.0, "end": 2.6, "axis": "x"},
                # Elevated bridge deck overlapping lower street at x=-2..2, z=-1.5..1.5, y=2.6
                {"x": -2.0, "z": -1.5, "X": 2.0, "Z": 1.5, "y": 2.6},
                # East sloped ramp down & east plaza
                {"x": 2.0, "z": -1.5, "X": 6.0, "Z": 1.5, "y": 2.6, "end": 0.0, "axis": "x"},
                {"x": 6.0, "z": -1.5, "X": 9.0, "Z": 1.5, "y": 0.0},
            ],
            "spots": [
                ["underpass_center", 0.0, 0.0, 0.0],
                ["bridge_crest", 0.0, 0.0, 2.6],
            ],
            "barriers": [
                {"x": -2.0, "z": 1.55, "X": 2.0, "Z": 1.85, "y_min": 2.5, "y_max": 3.6},
            ],
        }
        routes = [
            # Route 0: walk UNDER the bridge along lower street (z=-5 -> z=5 at y=0)
            [[0.0, -5.0, 0.0], [0.0, 0.0, 0.0], [0.0, 5.0, 0.0]],
            # Route 1: walk OVER the bridge (x=-8 -> ramp -> deck y=2.6 -> ramp -> x=8)
            [[-8.0, 0.0, 0.0], [-6.0, 0.0, 0.0], [-2.0, 0.0, 2.6], [2.0, 0.0, 2.6], [6.0, 0.0, 0.0], [8.0, 0.0, 0.0]],
            # Route 2: negative guardrail check from bridge deck into parapet barrier
            [[0.0, 0.0, 2.6], [0.0, 1.75, 2.6, False]],
        ]
        return world, routes

    def test_layered_over_under_bridge_continuity_and_discontinuity(self) -> None:
        world, routes = self._make_over_under_bridge_world()
        # Same (0, 0) coordinate resolves to 0.0 from lower street and 2.6 from bridge deck!
        h_low = sample_layered_floor_height(world["floors"], 0.0, 0.0, prev_y=0.0)
        h_high = sample_layered_floor_height(world["floors"], 0.0, 0.0, prev_y=2.6)
        self.assertIsNotNone(h_low)
        self.assertIsNotNone(h_high)
        self.assertAlmostEqual(float(h_low), 0.0, places=3)
        self.assertAlmostEqual(float(h_high), 2.6, places=3)

        res = audit_route_continuity(world, routes, spacing=0.10, max_step=0.36)
        self.assertTrue(res["ok"], f"Expected over/under bridge routes to pass, got: {res}")
        self.assertGreater(res["samples_checked"], 200)
        self.assertEqual(res["spots_checked"], 2)

        # Removing the elevated bridge deck must immediately fail Route 1
        broken_world = json.loads(json.dumps(world))
        broken_world["floors"] = [fl for fl in broken_world["floors"] if fl.get("y") != 2.6 or fl.get("axis")]
        bad_res = audit_route_continuity(broken_world, routes)
        self.assertFalse(bad_res["ok"])
        self.assertTrue(any("ROUTE_STEP_DISCONTINUITY" in iss or "NO_FLOOR_AT_POINT" in iss for iss in bad_res["issues"]))

        # Negative segment across open flat walkable street must fail UNBLOCKED_NEGATIVE_SEGMENT
        bad_neg = [[[0.0, -3.0, 0.0], [0.0, 3.0, 0.0, False]]]
        neg_res = audit_route_continuity(world, bad_neg)
        self.assertFalse(neg_res["ok"])
        self.assertTrue(any("UNBLOCKED_NEGATIVE_SEGMENT" in iss for iss in neg_res["issues"]))

    def test_layout_freeze_detects_floor_or_spot_drift(self) -> None:
        world, _ = self._make_over_under_bridge_world()
        same = json.loads(json.dumps(world))
        self.assertEqual(verify_layout_unchanged(world, same), [])

        shifted = json.loads(json.dumps(world))
        shifted["floors"][3]["y"] = 2.85
        shifted["spots"][1][2] = 0.25
        diffs = verify_layout_unchanged(world, shifted)
        self.assertGreaterEqual(len(diffs), 2)

    def test_binary_glb_stage_clay_textured_uv_and_wheel_trap(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            td = Path(tmp)
            clay_glb = td / "scene_clay.glb"
            clay_glb.write_bytes(_build_minimal_glb(with_texture=False, node_name="Arch_BridgeSpan"))
            clay_res = inspect_glb_stage(clay_glb, stage="clay", required_prefixes={"Arch_": 1})
            self.assertTrue(clay_res["ok"], f"Clay stage should pass: {clay_res}")

            # Clay GLB must fail textured stage
            self.assertFalse(inspect_glb_stage(clay_glb, stage="textured")["ok"])

            tex_glb = td / "scene_tex.glb"
            tex_glb.write_bytes(_build_minimal_glb(with_texture=True, node_name="Arch_BridgeSpan"))
            tex_res = inspect_glb_stage(tex_glb, stage="textured")
            self.assertTrue(tex_res["ok"], f"Textured stage should pass: {tex_res}")
            # Textured GLB must fail clay stage
            self.assertFalse(inspect_glb_stage(tex_glb, stage="clay")["ok"])

            # UV vertex mismatch must fail textured stage
            bad_uv_glb = td / "bad_uv.glb"
            bad_uv_glb.write_bytes(_build_minimal_glb(with_texture=True, uv_count_override=3))
            bad_uv_res = inspect_glb_stage(bad_uv_glb, stage="textured")
            self.assertFalse(bad_uv_res["ok"])
            self.assertTrue(any("GLB_TEXCOORD_MISMATCH" in iss for iss in bad_uv_res["issues"]))

            # Corrupt embedded image header must fail textured stage
            bad_img_glb = td / "bad_img.glb"
            bad_img_glb.write_bytes(_build_minimal_glb(with_texture=True, invalid_image_magic=True))
            self.assertFalse(inspect_glb_stage(bad_img_glb, stage="textured")["ok"])

            # Godot 4 `_Wheel` / `-wheel` auto-VehicleWheel3D suffix trap must be caught!
            wheel_glb = td / "cart_trap.glb"
            wheel_glb.write_bytes(_build_minimal_glb(with_texture=True, node_name="Cart_Left_Wheel"))
            self.assertEqual(find_glb_wheel_suffix_traps(wheel_glb), ["Cart_Left_Wheel"])
            wheel_res = inspect_glb_stage(wheel_glb, stage="textured")
            self.assertFalse(wheel_res["ok"])
            self.assertTrue(any("GLB_GODOT_WHEEL_SUFFIX_TRAP" in iss for iss in wheel_res["issues"]))

    def test_terrace_profile_and_clearance_probe_helpers(self) -> None:
        prof = compute_terrace_overhang_profile(24, seed=42, style="snow_drift_icicle")
        self.assertEqual(len(prof), 24)
        outwards = [p["outward"] for p in prof]
        self.assertGreater(max(outwards) - min(outwards), 0.03)
        self.assertTrue(any(p["accent_len"] > 0.0 for p in prof))
        self.assertTrue(any(p["accent_len"] == 0.0 for p in prof))

        self.assertEqual(map_world_to_blender(3.0, 5.0, 2.0, "godot_xz"), (3.0, -5.0, 2.0))
        world, routes = self._make_over_under_bridge_world()
        pts = collect_probe_points(world, routes, spacing=0.5)
        self.assertGreater(len(pts), 20)

    def test_cli_world_check_and_clearance_probe_help(self) -> None:
        p1 = subprocess.run(
            [sys.executable, "-m", "ludus", "world-check", "--help"],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(p1.returncode, 0, p1.stderr)
        self.assertIn("--freeze-against", p1.stdout)

        p2 = subprocess.run(
            [sys.executable, str(FOUNDRY_DIR / "blender_hd2d_clearance_probe.py"), "--help"],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(p2.returncode, 0, p2.stderr)
        self.assertIn("--coord-mode", p2.stdout)

    def test_clear_interior_occlusion_shader_and_godot_kit_syntax(self) -> None:
        occ_shader = (GODOT_KITS_DIR / "shaders" / "hd2d_occluded_silhouette.gdshader").read_text(encoding="utf-8")
        self.assertRegex(occ_shader, r"fill_color\s*:\s*source_color\s*=\s*vec4\([^)]*,\s*0\.0\s*\)")
        self.assertIn("uniform float strength", occ_shader)
        self.assertIn("if (out_a < 0.02)", occ_shader)

        # Keep exact canonical kit counts invariant intact
        self.assertEqual(len(list(GODOT_KITS_DIR.glob("*.gd"))), 12)
        self.assertEqual(len(list((GODOT_KITS_DIR / "shaders").glob("*.gdshader"))), 19)

        godot_bin = shutil.which("godot") or shutil.which("godot4")
        try:
            if not godot_bin and Path("/Applications/Godot.app/Contents/MacOS/Godot").is_file():
                godot_bin = "/Applications/Godot.app/Contents/MacOS/Godot"
        except OSError:
            pass
        if godot_bin:
            with tempfile.TemporaryDirectory() as tmp:
                td = Path(tmp)
                (td / "project.godot").write_text('config_version=5\n[application]\nconfig/name="KitCheck"\n', encoding="utf-8")
                (td / "scripts").mkdir()
                (td / "shaders").mkdir()
                for gd in GODOT_KITS_DIR.glob("*.gd"):
                    shutil.copy2(gd, td / "scripts" / gd.name)
                for sh in (GODOT_KITS_DIR / "shaders").glob("*.gdshader"):
                    shutil.copy2(sh, td / "shaders" / sh.name)
                for name in ("hd2d_animated_actor.gd", "hd2d_physics_boundary_kit.gd", "hd2d_camera_rig.gd"):
                    proc = subprocess.run(
                        [godot_bin, "--headless", "--path", str(td), "--check-only", "--script", f"res://scripts/{name}"],
                        capture_output=True,
                        text=True,
                        timeout=30,
                        check=False,
                    )
                    self.assertEqual(proc.returncode, 0, f"Godot check failed for {name}:\n{proc.stdout}\n{proc.stderr}")


if __name__ == "__main__":
    unittest.main()
