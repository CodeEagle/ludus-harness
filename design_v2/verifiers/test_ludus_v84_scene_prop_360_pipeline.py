#!/usr/bin/env python3
"""
Regression & Anti-Goodhart test suite for LUDUS-HARNESS v8.4:
  `foundry/scene_prop_360_pipeline.py` (Universal 5-stage 360° scene/prop/vehicle pipeline)
"""
from __future__ import annotations

import json
import struct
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

import blender_pixel_prop_renderer as prop_renderer
import scene_prop_360_pipeline as p360


def _write_synthetic_glb(
    path: Path,
    *,
    vertices: int,
    faces: int,
    bbox_min: list[float] | None = None,
    bbox_max: list[float] | None = None,
    include_normals: bool = True,
) -> None:
    """Write a minimal valid binary glTF 2.0 (.glb) container with exact accessor counts & bounds."""
    bmin = bbox_min if bbox_min is not None else [-1.2, -0.8, 0.0]
    bmax = bbox_max if bbox_max is not None else [1.2, 0.8, 2.6]
    attrs = {"POSITION": 0}
    accessors: list[dict] = [
        {"componentType": 5126, "count": int(vertices), "type": "VEC3", "min": bmin, "max": bmax},
    ]
    if include_normals:
        attrs["NORMAL"] = len(accessors)
        accessors.append({"componentType": 5126, "count": int(vertices), "type": "VEC3"})
    idx_acc = len(accessors)
    accessors.append({"componentType": 5125, "count": int(faces) * 3, "type": "SCALAR"})

    gltf = {
        "asset": {"version": "2.0"},
        "scenes": [{"nodes": [0]}],
        "nodes": [{"mesh": 0, "name": "TestHardSurfaceMesh"}],
        "meshes": [{"name": "TestMesh", "primitives": [{"attributes": attrs, "indices": idx_acc, "mode": 4}]}],
        "accessors": accessors,
    }
    json_bytes = json.dumps(gltf, separators=(",", ":")).encode("utf-8")
    while len(json_bytes) % 4 != 0:
        json_bytes += b" "
    bin_bytes = b"\x00" * 1024
    total_len = 12 + 8 + len(json_bytes) + 8 + len(bin_bytes)
    header = struct.pack("<4sII", b"glTF", 2, total_len)
    j_chunk = struct.pack("<I4s", len(json_bytes), b"JSON") + json_bytes
    b_chunk = struct.pack("<I4s", len(bin_bytes), b"BIN\x00") + bin_bytes
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(header + j_chunk + b_chunk)


def _save_textured_rgb_png(
    path: Path,
    width: int,
    height: int,
    *,
    seed: int = 11,
    blank_cols: int = 0,
) -> None:
    rng = np.random.default_rng(seed)
    arr = rng.integers(30, 225, size=(height, width, 3), dtype=np.uint8)
    if blank_cols > 0:
        col_w = width // 4
        arr[:, : min(width, col_w * blank_cols), :] = 128
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(arr, mode="RGB").save(path)


def _create_valid_prop_bundle(
    out_dir: Path,
    prop_id: str,
    *,
    width_px: int = 128,
    height_px: int = 96,
) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)

    # 1. Valid binary GLB (>= 1024 bytes, starts with b"glTF")
    (out_dir / f"{prop_id}.glb").write_bytes(b"glTF\x02\x00\x00\x00" + b"\x11" * 2048)

    # 2. Valid 8-view turnaround contact sheet (>= 1200px wide, non-blank)
    _save_textured_rgb_png(out_dir / f"{prop_id}_360_turnaround_8view.png", 1920, 764, seed=21)

    # 3. Valid 360° turntable MP4 (>= 8192 bytes)
    (out_dir / f"{prop_id}_360_turntable.mp4").write_bytes(b"\x00\x00\x00\x20ftypisom" + b"\xcd" * 16384)

    # 4. Valid _prop.json & PBR RGBA maps
    prop_meta = {
        "schema": "ludus.prop_asset.v1",
        "name": prop_id,
        "width_px": width_px,
        "height_px": height_px,
        "files": {
            "albedo": f"{prop_id}_albedo.png",
            "normal": f"{prop_id}_normal.png",
            "emission": f"{prop_id}_emission.png",
            "orm": f"{prop_id}_orm.png",
        },
    }
    (out_dir / f"{prop_id}_prop.json").write_text(json.dumps(prop_meta, indent=2), encoding="utf-8")

    rng = np.random.default_rng(33)
    alb = np.zeros((height_px, width_px, 4), dtype=np.uint8)
    # Paint 50% foreground coverage
    y0, y1 = height_px // 4, (height_px * 3) // 4
    x0, x1 = width_px // 8, (width_px * 7) // 8
    alb[y0:y1, x0:x1, :3] = rng.integers(40, 210, size=(y1 - y0, x1 - x0, 3), dtype=np.uint8)
    alb[y0:y1, x0:x1, 3] = 255
    Image.fromarray(alb, mode="RGBA").save(out_dir / f"{prop_id}_albedo.png")

    # Curved normal map over foreground (high spatial RGB variance)
    nrm = np.zeros((height_px, width_px, 4), dtype=np.uint8)
    yy, xx = np.mgrid[y0:y1, x0:x1]
    nx = np.clip(128.0 + ((xx - (x0 + x1) * 0.5) / max(1.0, (x1 - x0) * 0.5)) * 75.0, 20, 235)
    ny = np.clip(128.0 + ((yy - (y0 + y1) * 0.5) / max(1.0, (y1 - y0) * 0.5)) * 75.0, 20, 235)
    nrm[y0:y1, x0:x1, 0] = nx.astype(np.uint8)
    nrm[y0:y1, x0:x1, 1] = ny.astype(np.uint8)
    nrm[y0:y1, x0:x1, 2] = 220
    nrm[y0:y1, x0:x1, 3] = 255
    Image.fromarray(nrm, mode="RGBA").save(out_dir / f"{prop_id}_normal.png")

    emi = np.zeros((height_px, width_px, 4), dtype=np.uint8)
    Image.fromarray(emi, mode="RGBA").save(out_dir / f"{prop_id}_emission.png")

    orm = np.zeros((height_px, width_px, 4), dtype=np.uint8)
    orm[y0:y1, x0:x1] = [230, 180, 40, 255]
    Image.fromarray(orm, mode="RGBA").save(out_dir / f"{prop_id}_orm.png")


class TestSceneProp360Pipeline(unittest.TestCase):
    def test_audit_reference_sheet_optional_when_absent(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            res = p360.audit_reference_sheet({"name": "unit_prop"}, Path(td))
            self.assertTrue(res["passed"])
            self.assertEqual(res["status"], "skipped_optional")
            self.assertEqual(res["violations"], [])

    def test_audit_reference_sheet_passes_valid_turnaround(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            _save_textured_rgb_png(root / "refs/prop_turnaround.png", 1024, 512, seed=7)
            spec = {
                "name": "unit_prop",
                "reference_sheets": {"turnaround": "refs/prop_turnaround.png"},
            }
            res = p360.audit_reference_sheet(spec, root)
            self.assertTrue(res["passed"], f"Expected valid reference sheet to pass, got {res}")
            self.assertEqual(res["status"], "passed")
            self.assertEqual(res["sheets"]["turnaround"]["active_columns"], 4)
            self.assertEqual(len(res["sheets"]["turnaround"]["sha256"]), 64)

    def test_audit_reference_sheet_rejects_missing_small_blank_and_invalid(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            _save_textured_rgb_png(root / "refs/tiny.png", 320, 180, seed=8)
            _save_textured_rgb_png(root / "refs/half_blank.png", 800, 400, seed=9, blank_cols=2)
            spec = {
                "name": "unit_prop",
                "reference_sheets": {
                    "turnaround": "refs/missing_sheet.png",
                    "small": "refs/tiny.png",
                    "blank": "refs/half_blank.png",
                    "empty_path": "",
                },
            }
            res = p360.audit_reference_sheet(spec, root)
            self.assertFalse(res["passed"])
            joined = " ".join(res["violations"])
            self.assertIn("REF_SHEET_MISSING:turnaround", joined)
            self.assertIn("REF_SHEET_TOO_SMALL:small", joined)
            self.assertIn("REF_SHEET_LOW_COLUMN_CONTENT:blank", joined)
            self.assertIn("REF_SHEET_INVALID_PATH:empty_path", joined)

    def test_verify_prop_outputs_passes_complete_valid_bundle(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            out_dir = Path(td)
            _create_valid_prop_bundle(out_dir, "unit_crate")
            res = p360.verify_prop_outputs({"name": "unit_crate"}, out_dir)
            self.assertTrue(res["passed"], f"Expected valid prop bundle to pass, got {res}")
            self.assertEqual(res["violations"], [])
            self.assertTrue(res["glb"]["magic_ok"])
            self.assertGreaterEqual(res["turnaround_sheet"]["width"], 1200)
            self.assertGreaterEqual(res["turntable_video"]["size_bytes"], 8192)
            self.assertGreaterEqual(res["pbr_maps"]["maps"]["albedo"]["opaque_coverage"], 0.08)
            self.assertGreater(res["pbr_maps"]["maps"]["normal"]["normal_rgb_variance"], 1.5)
            self.assertTrue(res["pbr_maps"]["maps"]["orm"]["is_rgba_4ch"])

    def test_verify_prop_outputs_rejects_bad_glb_sheet_and_mp4(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            out_dir = Path(td)
            _create_valid_prop_bundle(out_dir, "unit_bad_media")
            # Corrupt GLB: wrong header & < 1024 bytes
            (out_dir / "unit_bad_media.glb").write_bytes(b"NOPE" + b"\x00" * 100)
            # Corrupt sheet: narrow (< 1200) and completely flat (blank)
            _save_textured_rgb_png(out_dir / "unit_bad_media_360_turnaround_8view.png", 800, 400, blank_cols=4)
            # Corrupt MP4: tiny (< 8192 bytes)
            (out_dir / "unit_bad_media_360_turntable.mp4").write_bytes(b"short")

            res = p360.verify_prop_outputs({"name": "unit_bad_media"}, out_dir)
            self.assertFalse(res["passed"])
            joined = " ".join(res["violations"])
            self.assertIn("GLB_TOO_SMALL", joined)
            self.assertIn("GLB_INVALID_HEADER", joined)
            self.assertIn("TURNTABLE_SHEET_TOO_NARROW", joined)
            self.assertIn("TURNTABLE_SHEET_BLANK", joined)
            self.assertIn("TURNTABLE_VIDEO_TOO_SMALL", joined)

    def test_verify_prop_outputs_rejects_bad_pbr_maps(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            out_dir = Path(td)
            _create_valid_prop_bundle(out_dir, "unit_bad_pbr", width_px=128, height_px=96)

            # 1. Albedo coverage < 8% (only 4x4 opaque pixels in 128x96 -> ~0.13%)
            sparse_alb = np.zeros((96, 128, 4), dtype=np.uint8)
            sparse_alb[10:14, 10:14] = [200, 120, 80, 255]
            Image.fromarray(sparse_alb, mode="RGBA").save(out_dir / "unit_bad_pbr_albedo.png")

            # 2. Flat normal map (128, 128, 255) -> per-channel spatial variance == 0.0 <= 1.5
            flat_nrm = np.zeros((96, 128, 4), dtype=np.uint8)
            flat_nrm[20:76, 20:108] = [128, 128, 255, 255]
            Image.fromarray(flat_nrm, mode="RGBA").save(out_dir / "unit_bad_pbr_normal.png")

            # 3. Dimension mismatch on emission
            wrong_emi = np.zeros((64, 64, 4), dtype=np.uint8)
            Image.fromarray(wrong_emi, mode="RGBA").save(out_dir / "unit_bad_pbr_emission.png")

            # 4. 3-channel RGB ORM instead of 4-channel RGBA
            rgb_orm = np.full((96, 128, 3), [255, 180, 0], dtype=np.uint8)
            Image.fromarray(rgb_orm, mode="RGB").save(out_dir / "unit_bad_pbr_orm.png")

            res = p360.verify_prop_outputs({"name": "unit_bad_pbr"}, out_dir)
            self.assertFalse(res["passed"])
            joined = " ".join(res["violations"])
            self.assertIn("PBR_ALBEDO_LOW_COVERAGE", joined)
            self.assertIn("PBR_NORMAL_LOW_VARIANCE", joined)
            self.assertIn("PBR_DIM_MISMATCH:emission", joined)
            self.assertIn("PBR_ORM_NOT_RGBA", joined)

    def test_verify_prop_outputs_rejects_empty_directory(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            res = p360.verify_prop_outputs({"name": "missing_prop"}, Path(td))
            self.assertFalse(res["passed"])
            joined = " ".join(res["violations"])
            self.assertIn("GLB_MISSING", joined)
            self.assertIn("TURNTABLE_SHEET_MISSING", joined)
            self.assertIn("TURNTABLE_VIDEO_MISSING", joined)
            self.assertIn("PROP_MANIFEST_MISSING", joined)
            self.assertIn("PBR_MAP_MISSING:albedo", joined)

    def test_run_pipeline_verify_only_and_cli_exit_codes(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            spec_dir = root / "specs"
            out_dir = root / "out"
            spec_dir.mkdir()
            _save_textured_rgb_png(spec_dir / "ref/turnaround.png", 1024, 512, seed=19)
            _create_valid_prop_bundle(out_dir, "unit_vehicle")

            spec = {
                "schema": "ludus.prop_spec.v1",
                "name": "unit_vehicle",
                "reference_sheets": {"turnaround": "ref/turnaround.png"},
                "materials": {"hull": {"color": "#445566"}},
                "parts": [{"id": "body", "shape": "box", "material": "hull"}],
            }
            spec_path = spec_dir / "unit_vehicle.prop.json"
            spec_path.write_text(json.dumps(spec, indent=2), encoding="utf-8")

            rc_ok = p360.main(["--spec", str(spec_path), "--out-dir", str(out_dir), "--verify-only"])
            self.assertEqual(rc_ok, 0)
            manifest_path = out_dir / "unit_vehicle_pipeline_manifest.json"
            self.assertTrue(manifest_path.is_file())
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            self.assertTrue(manifest["passed"])
            self.assertEqual(manifest["violation_count"], 0)
            self.assertIn("reference_sheet", manifest["stages"])
            self.assertIn("prop_verification", manifest["stages"])

            # Break GLB and confirm verify-only CLI returns exit code 1 and records violations
            (out_dir / "unit_vehicle.glb").unlink()
            rc_fail = p360.main(["--spec", str(spec_path), "--out-dir", str(out_dir), "--verify-only"])
            self.assertEqual(rc_fail, 1)
            manifest_fail = json.loads(manifest_path.read_text(encoding="utf-8"))
            self.assertFalse(manifest_fail["passed"])
            self.assertGreaterEqual(manifest_fail["violation_count"], 1)

    def test_run_pipeline_full_5_stages_mocked(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            spec_dir = root / "specs"
            out_dir = root / "out"
            spec_dir.mkdir()
            spec = {
                "schema": "ludus.prop_spec.v1",
                "name": "unit_arch",
                "materials": {"wall": {"color": "#556068"}},
                "parts": [{"id": "base", "shape": "box", "material": "wall"}],
            }
            spec_path = spec_dir / "unit_arch.prop.json"
            spec_path.write_text(json.dumps(spec), encoding="utf-8")

            def _fake_glb_and_tt(sp: Path, od: Path, **kwargs: object) -> tuple[dict, dict]:
                _create_valid_prop_bundle(Path(od), "unit_arch")
                return (
                    {"stage": "glb_export", "passed": True, "violations": []},
                    {"stage": "turntable_render", "passed": True, "violations": []},
                )

            def _fake_pbr(sp: Path, od: Path, **kwargs: object) -> dict:
                return {"stage": "pbr_bake", "passed": True, "violations": []}

            with (
                mock.patch.object(p360, "run_blender_3d_glb_and_turntable", side_effect=_fake_glb_and_tt) as m_3d,
                mock.patch.object(p360, "run_blender_pbr_bake", side_effect=_fake_pbr) as m_pbr,
            ):
                report = p360.run_pipeline(spec_path, out_dir, verify_only=False)

            self.assertTrue(report["passed"], f"Expected mocked 5-stage pipeline to pass, got {report}")
            self.assertEqual(m_3d.call_count, 1)
            self.assertEqual(m_pbr.call_count, 1)
            self.assertEqual(
                set(report["stages"].keys()),
                {"reference_sheet", "glb_export", "turntable_render", "pbr_bake", "prop_verification"},
            )

    def test_v86_world_space_bevel_clamping_and_parity(self) -> None:
        # Giant wall with legacy unit-space bevel=0.16 must clamp to crisp <= 0.032m, segments <= 2
        wall_part = {"shape": "bevel_box", "bevel": 0.16, "bevel_segments": 4}
        bev, seg = p360.resolve_hard_surface_bevel(wall_part, (3.6, 2.4, 3.0))
        self.assertAlmostEqual(bev, 0.032, places=5)
        self.assertEqual(seg, 2)
        self.assertEqual((bev, seg), prop_renderer.resolve_hard_surface_bevel(wall_part, (3.6, 2.4, 3.0)))

        # Thin trim bar (0.04m) must cap safely at <= 0.18 * 0.04 = 0.0072m to avoid inverted faces
        thin_part = {"shape": "box", "bevel": 0.025, "bevel_segments": 2}
        thin_bev, thin_seg = p360.resolve_hard_surface_bevel(thin_part, (2.2, 0.04, 0.12))
        self.assertLessEqual(thin_bev, 0.18 * 0.04 + 1e-6)
        self.assertGreater(thin_bev, 0.005)
        self.assertEqual(thin_seg, 2)
        self.assertEqual((thin_bev, thin_seg), prop_renderer.resolve_hard_surface_bevel(thin_part, (2.2, 0.04, 0.12)))

        # Explicit bevel=0 disables beveling
        zero_bev, _ = p360.resolve_hard_surface_bevel({"shape": "box", "bevel": 0.0}, (2.0, 2.0, 2.0))
        self.assertEqual(zero_bev, 0.0)

        # Organic override allows wider smooth bevel & higher segments
        org_part = {"shape": "bevel_box", "bevel": 0.16, "bevel_segments": 4, "organic": True}
        org_bev, org_seg = p360.resolve_hard_surface_bevel(org_part, (1.0, 1.0, 1.0))
        self.assertAlmostEqual(org_bev, 0.16, places=5)
        self.assertEqual(org_seg, 4)
        self.assertEqual((org_bev, org_seg), prop_renderer.resolve_hard_surface_bevel(org_part, (1.0, 1.0, 1.0)))

    def test_v86_array_repeater_and_compound_shape_registry_parity(self) -> None:
        expected_shapes = (
            "hvac_unit",
            "louver_vent",
            "corrugated_panel",
            "i_beam",
            "truss_span",
            "window_curtain_grid",
            "flanged_pipe",
            "ladder_cage",
        )
        self.assertEqual(p360.COMPOUND_HARD_SURFACE_SHAPES, expected_shapes)
        self.assertEqual(prop_renderer.COMPOUND_HARD_SURFACE_SHAPES, expected_shapes)

        # Array repeater with offset & rot_step
        src = {
            "id": "bay_win",
            "shape": "window_curtain_grid",
            "loc": [-1.0, -0.5, 1.2],
            "rot_deg": [0.0, 0.0, 10.0],
            "scale": [0.9, 0.16, 1.1],
            "material": "frame",
            "array": {"count": 3, "offset": [1.0, 0.0, 0.25], "rot_step": [0.0, 0.0, 15.0]},
        }
        exp_a = p360.expand_part_array(src)
        exp_b = prop_renderer.expand_part_array(src)
        self.assertEqual(exp_a, exp_b)
        self.assertEqual(len(exp_a), 3)
        self.assertEqual([p["id"] for p in exp_a], ["bay_win_arr_0", "bay_win_arr_1", "bay_win_arr_2"])
        self.assertEqual(exp_a[0]["loc"], [-1.0, -0.5, 1.2])
        self.assertEqual(exp_a[2]["loc"], [1.0, -0.5, 1.7])
        self.assertEqual(exp_a[2]["rot_deg"], [0.0, 0.0, 40.0])
        for p in exp_a:
            self.assertNotIn("array", p)

        # Centered array distributes symmetrically around loc
        centered = dict(src, array={"count": 3, "offset": [1.0, 0.0, 0.0], "centered": True})
        exp_c = p360.expand_part_array(centered)
        self.assertEqual([p["loc"][0] for p in exp_c], [-2.0, -1.0, 0.0])

    def test_v86_strict_craft_gate_positive_and_negative(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            spec_dir = root / "specs"
            out_dir = root / "out"
            spec_dir.mkdir()
            _create_valid_prop_bundle(out_dir, "unit_craft_prop")

            spec = {
                "schema": "ludus.prop_spec.v1",
                "name": "unit_craft_prop",
                "materials": {"steel": {"color": "#38424F", "metallic": 0.7, "roughness": 0.35}},
                "parts": [{"id": "hvac", "shape": "hvac_unit", "scale": [1.0, 0.7, 0.8], "material": "steel"}],
            }
            spec_path = spec_dir / "unit_craft_prop.prop.json"
            spec_path.write_text(json.dumps(spec, indent=2), encoding="utf-8")

            # 1. Non-parseable synthetic dummy GLB passes default mode, FAILS --strict-craft
            res_default = p360.verify_prop_outputs(spec, out_dir, strict_craft=False)
            self.assertTrue(res_default["passed"])
            self.assertEqual(res_default["hard_surface_craft_gate"]["status"], "skipped")

            rc_dummy_strict = p360.main(["--spec", str(spec_path), "--out-dir", str(out_dir), "--verify-only", "--strict-craft"])
            self.assertEqual(rc_dummy_strict, 1)

            # 2. Low-poly toy-box GLB (< 1600 verts, < 1200 faces) FAILS SCENE-HARD-SURFACE-CRAFT-01
            _write_synthetic_glb(out_dir / "unit_craft_prop.glb", vertices=640, faces=420)
            res_low = p360.verify_prop_outputs(spec, out_dir, strict_craft=True)
            self.assertFalse(res_low["passed"])
            gate_low = res_low["gates"]["SCENE-HARD-SURFACE-CRAFT-01"]
            self.assertFalse(gate_low["passed"])
            joined_low = " ".join(gate_low["violations"])
            self.assertIn("SCENE-HARD-SURFACE-CRAFT-01:LOW_VERTEX_COUNT", joined_low)
            self.assertIn("SCENE-HARD-SURFACE-CRAFT-01:LOW_FACE_COUNT", joined_low)

            # 3. Degenerate zero-volume bounds + missing normals FAIL SCENE-HARD-SURFACE-CRAFT-01
            _write_synthetic_glb(
                out_dir / "unit_craft_prop.glb",
                vertices=2400,
                faces=1800,
                bbox_min=[0.0, 0.0, 0.0],
                bbox_max=[0.0, 0.0, 0.0],
                include_normals=False,
            )
            res_deg = p360.verify_prop_outputs(spec, out_dir, strict_craft=True)
            self.assertFalse(res_deg["passed"])
            joined_deg = " ".join(res_deg["violations"])
            self.assertIn("SCENE-HARD-SURFACE-CRAFT-01:DEGENERATE_BOUNDS", joined_deg)
            self.assertIn("SCENE-HARD-SURFACE-CRAFT-01:MISSING_NORMALS", joined_deg)

            # 4. High-craft GLB (>= 1600 verts, >= 1200 faces, valid 3D bounds & normals) PASSES --verify-only --strict-craft
            _write_synthetic_glb(out_dir / "unit_craft_prop.glb", vertices=3200, faces=2450)
            rc_pass = p360.main(["--spec", str(spec_path), "--out-dir", str(out_dir), "--verify-only", "--strict-craft"])
            self.assertEqual(rc_pass, 0)
            manifest = json.loads((out_dir / "unit_craft_prop_pipeline_manifest.json").read_text(encoding="utf-8"))
            self.assertTrue(manifest["passed"])
            self.assertTrue(manifest["strict_craft"])
            gate_ok = manifest["stages"]["prop_verification"]["gates"]["SCENE-HARD-SURFACE-CRAFT-01"]
            self.assertTrue(gate_ok["passed"])
            self.assertEqual(gate_ok["metrics"]["glb_vertices"], 3200)
            self.assertEqual(gate_ok["metrics"]["glb_faces"], 2450)
            self.assertTrue(gate_ok["metrics"]["bounds_valid"])
            self.assertTrue(gate_ok["metrics"]["has_normals"])


if __name__ == "__main__":
    unittest.main()
