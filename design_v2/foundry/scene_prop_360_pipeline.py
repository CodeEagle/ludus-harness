#!/usr/bin/env python3
"""
LUDUS-HARNESS v8.4 — Universal 5-Stage 360° Scene / Prop / Vehicle Production & Verification Pipeline
(`foundry/scene_prop_360_pipeline.py`)

100% game-agnostic, genre-agnostic, asset-name-agnostic orchestration CLI and Python module
adhering strictly to AGENTS.md Iron Rule 1 (Zero Game-Specific Hacks).

Codifies the 5-stage 3D prop / architecture / vehicle production SOP driven purely by any
`ludus.prop_spec.v1` (`*.prop.json`) specification:
  Stage 1: Reference Sheet Audit (`audit_reference_sheet`)
           Validates optional `spec.get("reference_sheets", {}).get("turnaround")` (and any
           additional declared reference sheets): file existence, Pillow RGB decoding,
           `width >= 512` & `height >= 256`, 4-column content variance (`>= 3` columns with
           `std > 8.0`), and SHA-256 provenance digest.
  Stage 2: Headless Blender 5.x 3D Geometry Build & GLB Mesh Export
           Builds the exact declarative 3D geometry & Principled BSDF PBR materials from
           `*.prop.json` inside headless Blender 5.x and exports `<out_dir>/<name>.glb`.
  Stage 3: 360° Studio Lookdev Turnaround & Turntable Video Render
           Renders an 8-angle 360° studio turnaround contact sheet (`>= 1600px` wide, 2x4 grid,
           AgX 3-point studio lighting + dark charcoal backdrop) as
           `<out_dir>/<name>_360_turnaround_8view.png`, plus a 72-frame (3s, 24fps) smooth 360°
           orbit H.264 MP4 video (`640x480` via `ffmpeg`) as `<out_dir>/<name>_360_turntable.mp4`.
  Stage 4: Multi-Channel Orthographic PBR Pixel Bake (`run_blender_pbr_bake`)
           Invokes `blender_pixel_prop_renderer.py --spec <spec> --out-dir <out_dir>` to produce
           `<name>_albedo.png`, `<name>_normal.png`, `<name>_emission.png`, `<name>_orm.png`,
           and `<name>_prop.json`.
  Stage 5: Automated Asset & Integrity Verification (`verify_prop_outputs`)
           Verifies GLB binary header (`b"glTF"`) & size (`>= 1024` bytes), 8-view turnaround
           sheet resolution (`width >= 1200`) & non-blank variance, MP4 video integrity
           (`>= 8192` bytes), and PBR map dimensions, albedo coverage (`>= 8%`), normal spatial
           RGB variance (`> 1.5`), and 4-channel RGBA ORM format.

Writes `<out_dir>/<name>_pipeline_manifest.json` summarizing provenance and stage verdicts.

Usage:
  python3 design_v2/foundry/scene_prop_360_pipeline.py \\
    --spec path/to/asset.prop.json \\
    --out-dir path/to/out_dir \\
    [--blender-bin /path/to/blender] \\
    [--verify-only]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import random
import shutil
import struct
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union

import numpy as np

try:
    from PIL import Image, ImageDraw, ImageFont
except ImportError:  # Blender's bundled Python may not include Pillow
    Image = None  # type: ignore[assignment]
    ImageDraw = None  # type: ignore[assignment]
    ImageFont = None  # type: ignore[assignment]

FOUNDRY_DIR = Path(__file__).resolve().parent
if str(FOUNDRY_DIR) not in sys.path:
    sys.path.insert(0, str(FOUNDRY_DIR))

PIPELINE_SCHEMA = "ludus.scene_prop_360_pipeline_manifest.v1"

# Stage 1 thresholds
MIN_REF_SHEET_WIDTH = 512
MIN_REF_SHEET_HEIGHT = 256
MIN_REF_COLUMN_STD = 8.0
MIN_REF_ACTIVE_COLUMNS = 3

# Stage 3 studio render defaults
SHEET_PANEL_W = 480
SHEET_PANEL_H = 360  # 4 columns x 480 = 1920px wide (>= 1600px)
VIDEO_RES_W = 640
VIDEO_RES_H = 480
VIDEO_FRAMES = 72
VIDEO_FPS = 24

# Stage 5 verification thresholds
MIN_GLB_BYTES = 1024
GLB_MAGIC = b"glTF"
MIN_TURNTABLE_SHEET_WIDTH = 1200
MIN_TURNTABLE_SHEET_STD = 8.0
MIN_TURNTABLE_VIDEO_BYTES = 8192
MIN_ALBEDO_COVERAGE = 0.08
MIN_NORMAL_RGB_VARIANCE = 1.5

# Hard-surface precision foundry constants (v8.6)
HARD_SURFACE_BEVEL_MIN_M = 0.010
HARD_SURFACE_BEVEL_MAX_M = 0.032
HARD_SURFACE_BEVEL_DIM_RATIO = 0.18
HARD_SURFACE_CREASE_ANGLE_DEG = 38.0

COMPOUND_HARD_SURFACE_SHAPES: Tuple[str, ...] = (
    "hvac_unit",
    "louver_vent",
    "corrugated_panel",
    "i_beam",
    "truss_span",
    "window_curtain_grid",
    "flanged_pipe",
    "ladder_cage",
)

STRICT_CRAFT_GATE_ID = "SCENE-HARD-SURFACE-CRAFT-01"
MIN_STRICT_GLB_VERTICES = 1600
MIN_STRICT_GLB_FACES = 1200


def resolve_hard_surface_bevel(
    part: Dict[str, Any],
    world_dims: Tuple[float, float, float],
    *,
    default_bevel: float = 0.016,
    default_segments: int = 1,
) -> Tuple[float, int]:
    """
    Resolve world-space bevel width (meters) and segment count after scale baking.
    Unless `"organic": true`, clamps bevels to crisp architectural chamfers
    `0.010m..0.032m` safely capped at `<= 0.18 * min(world_dims)` with `segments` in `1..2`.
    """
    raw_bev = float(part.get("bevel", default_bevel))
    if raw_bev <= 1e-5:
        return 0.0, 1
    dims = [abs(float(d)) for d in world_dims]
    min_dim = min(dims) if dims else 1.0
    if min_dim <= 1e-4:
        return 0.0, 1
    is_organic = bool(part.get("organic", False))
    if is_organic:
        eff_bev = min(raw_bev, 0.42 * min_dim)
        eff_seg = max(1, min(6, int(part.get("bevel_segments", default_segments))))
        return eff_bev, eff_seg
    clamped = max(HARD_SURFACE_BEVEL_MIN_M, min(HARD_SURFACE_BEVEL_MAX_M, raw_bev))
    eff_bev = min(clamped, HARD_SURFACE_BEVEL_DIM_RATIO * min_dim)
    if eff_bev <= 1e-5:
        return 0.0, 1
    eff_seg = max(1, min(2, int(part.get("bevel_segments", default_segments))))
    return eff_bev, eff_seg


def expand_part_array(part: Dict[str, Any]) -> List[Dict[str, Any]]:
    """
    Expand optional `"array": {"count": N, "offset": [dx, dy, dz], "rot_step": [rx, ry, rz]}`
    repeater on any declarative part spec. Optional `"centered": true` centers around `loc`.
    """
    arr = part.get("array")
    if not isinstance(arr, dict):
        return [part]
    count = max(1, int(arr.get("count", 1)))
    if count <= 1:
        cleaned = dict(part)
        cleaned.pop("array", None)
        return [cleaned]

    raw_off = arr.get("offset") or [0.0, 0.0, 0.0]
    offset = [float(raw_off[i]) if i < len(raw_off) else 0.0 for i in range(3)]
    raw_rot = arr.get("rot_step") or [0.0, 0.0, 0.0]
    rot_step = [float(raw_rot[i]) if i < len(raw_rot) else 0.0 for i in range(3)]
    centered = bool(arr.get("centered", False))

    base_id = str(part.get("id") or "part")
    raw_loc = part.get("loc") or [0.0, 0.0, 0.0]
    base_loc = [float(raw_loc[i]) if i < len(raw_loc) else 0.0 for i in range(3)]
    raw_brot = part.get("rot_deg") or [0.0, 0.0, 0.0]
    base_rot = [float(raw_brot[i]) if i < len(raw_brot) else 0.0 for i in range(3)]

    expanded: List[Dict[str, Any]] = []
    for idx in range(count):
        step_k = (float(idx) - 0.5 * float(count - 1)) if centered else float(idx)
        clone = dict(part)
        clone.pop("array", None)
        clone["id"] = f"{base_id}_arr_{idx}"
        clone["loc"] = [round(base_loc[k] + offset[k] * step_k, 6) for k in range(3)]
        clone["rot_deg"] = [round(base_rot[k] + rot_step[k] * step_k, 6) for k in range(3)]
        expanded.append(clone)
    return expanded


def inspect_glb_geometry(glb_path: Path) -> Dict[str, Any]:
    """
    Pure-Python binary glTF 2.0 (`.glb`) geometry inspector.
    Parses the JSON chunk to extract total vertex count, triangle/face count, mesh count,
    normal attribute coverage, and aggregated world-space bounds without requiring Blender.
    """
    out: Dict[str, Any] = {
        "parsed_ok": False,
        "vertices": 0,
        "faces": 0,
        "mesh_count": 0,
        "primitive_count": 0,
        "has_normals": False,
        "bounds_valid": False,
        "bbox_min": None,
        "bbox_max": None,
        "extents": [0.0, 0.0, 0.0],
        "error": None,
    }
    try:
        data = glb_path.read_bytes()
    except Exception as exc:
        out["error"] = f"read_failed:{exc}"
        return out

    if len(data) < 20:
        out["error"] = "file_too_short_for_glb_header"
        return out

    magic, version, total_len = struct.unpack_from("<4sII", data, 0)
    if magic != GLB_MAGIC:
        out["error"] = f"invalid_magic:{magic!r}"
        return out
    if version != 2:
        out["error"] = f"unsupported_glb_version:{version}"
        return out

    json_chunk: Optional[bytes] = None
    offset = 12
    limit = min(len(data), total_len) if total_len >= 12 else len(data)
    while offset + 8 <= limit:
        chunk_len, chunk_type = struct.unpack_from("<I4s", data, offset)
        offset += 8
        if offset + chunk_len > len(data):
            out["error"] = "truncated_glb_chunk"
            return out
        if chunk_type == b"JSON":
            json_chunk = data[offset : offset + chunk_len]
            break
        offset += chunk_len

    if json_chunk is None:
        out["error"] = "missing_json_chunk"
        return out

    try:
        gltf = json.loads(json_chunk.decode("utf-8").rstrip("\x00 "))
    except Exception as exc:
        out["error"] = f"invalid_json_chunk:{exc}"
        return out

    meshes = gltf.get("meshes") or []
    accessors = gltf.get("accessors") or []
    nodes = gltf.get("nodes") or []
    if not isinstance(meshes, list) or not isinstance(accessors, list):
        out["error"] = "malformed_gltf_tables"
        return out

    # Build parent map so node world translations/scales are respected for bounds
    parent_map: Dict[int, int] = {}
    for ni, nd in enumerate(nodes):
        if isinstance(nd, dict):
            for ch in (nd.get("children") or []):
                if isinstance(ch, int):
                    parent_map[ch] = ni

    def _node_approx_translation_scale(ni: int) -> Tuple[List[float], List[float]]:
        tx, ty, tz = 0.0, 0.0, 0.0
        sx, sy, sz = 1.0, 1.0, 1.0
        cur: Optional[int] = ni
        seen = set()
        while cur is not None and 0 <= cur < len(nodes) and cur not in seen:
            seen.add(cur)
            nd = nodes[cur]
            if isinstance(nd, dict):
                mat = nd.get("matrix")
                if isinstance(mat, list) and len(mat) == 16:
                    # Column-major 4x4: translation at 12,13,14; column lengths give scale
                    csx = math.sqrt(mat[0] ** 2 + mat[1] ** 2 + mat[2] ** 2) or 1.0
                    csy = math.sqrt(mat[4] ** 2 + mat[5] ** 2 + mat[6] ** 2) or 1.0
                    csz = math.sqrt(mat[8] ** 2 + mat[9] ** 2 + mat[10] ** 2) or 1.0
                    tx = tx * csx + float(mat[12])
                    ty = ty * csy + float(mat[13])
                    tz = tz * csz + float(mat[14])
                    sx *= csx
                    sy *= csy
                    sz *= csz
                else:
                    ns = nd.get("scale")
                    if isinstance(ns, list) and len(ns) == 3:
                        csx, csy, csz = abs(float(ns[0])), abs(float(ns[1])), abs(float(ns[2]))
                        tx *= csx
                        ty *= csy
                        tz *= csz
                        sx *= csx
                        sy *= csy
                        sz *= csz
                    nt = nd.get("translation")
                    if isinstance(nt, list) and len(nt) == 3:
                        tx += float(nt[0])
                        ty += float(nt[1])
                        tz += float(nt[2])
            cur = parent_map.get(cur)
        return [tx, ty, tz], [sx, sy, sz]

    mesh_refs: List[Tuple[int, Optional[int]]] = []
    for ni, nd in enumerate(nodes):
        if isinstance(nd, dict) and isinstance(nd.get("mesh"), int):
            mesh_refs.append((int(nd["mesh"]), ni))
    if not mesh_refs:
        mesh_refs = [(mi, None) for mi in range(len(meshes))]

    total_verts = 0
    total_faces = 0
    prim_count = 0
    prims_with_normals = 0
    bmin = [float("inf"), float("inf"), float("inf")]
    bmax = [float("-inf"), float("-inf"), float("-inf")]
    any_valid_bound = False

    for mi, ni in mesh_refs:
        if not (0 <= mi < len(meshes)):
            continue
        mesh = meshes[mi]
        if not isinstance(mesh, dict):
            continue
        t_vec, s_vec = _node_approx_translation_scale(ni) if ni is not None else ([0.0, 0.0, 0.0], [1.0, 1.0, 1.0])
        for prim in (mesh.get("primitives") or []):
            if not isinstance(prim, dict):
                continue
            attrs = prim.get("attributes") or {}
            pos_idx = attrs.get("POSITION")
            if not isinstance(pos_idx, int) or not (0 <= pos_idx < len(accessors)):
                continue
            pos_acc = accessors[pos_idx]
            v_cnt = int(pos_acc.get("count", 0))
            if v_cnt <= 0:
                continue
            prim_count += 1
            total_verts += v_cnt
            if "NORMAL" in attrs:
                prims_with_normals += 1

            mode = int(prim.get("mode", 4))
            idx_acc_i = prim.get("indices")
            if isinstance(idx_acc_i, int) and 0 <= idx_acc_i < len(accessors):
                idx_cnt = int(accessors[idx_acc_i].get("count", 0))
            else:
                idx_cnt = v_cnt
            if mode == 4:
                total_faces += idx_cnt // 3
            elif mode in (5, 6):
                total_faces += max(0, idx_cnt - 2)

            pmin = pos_acc.get("min")
            pmax = pos_acc.get("max")
            if (
                isinstance(pmin, list)
                and isinstance(pmax, list)
                and len(pmin) == 3
                and len(pmax) == 3
                and all(math.isfinite(float(x)) for x in pmin + pmax)
            ):
                any_valid_bound = True
                for k in range(3):
                    lo = float(pmin[k]) * s_vec[k] + t_vec[k]
                    hi = float(pmax[k]) * s_vec[k] + t_vec[k]
                    if lo > hi:
                        lo, hi = hi, lo
                    bmin[k] = min(bmin[k], lo)
                    bmax[k] = max(bmax[k], hi)

    extents = [0.0, 0.0, 0.0]
    bounds_valid = False
    if any_valid_bound and all(math.isfinite(x) for x in bmin + bmax):
        extents = [round(max(0.0, bmax[k] - bmin[k]), 5) for k in range(3)]
        non_flat_axes = sum(1 for e in extents if e > 1e-4)
        bounds_valid = (max(extents) > 1e-3) and (non_flat_axes >= 2)

    out.update({
        "parsed_ok": True,
        "vertices": int(total_verts),
        "faces": int(total_faces),
        "mesh_count": len(mesh_refs),
        "primitive_count": int(prim_count),
        "has_normals": prim_count > 0 and prims_with_normals == prim_count,
        "bounds_valid": bool(bounds_valid),
        "bbox_min": [round(x, 5) for x in bmin] if any_valid_bound else None,
        "bbox_max": [round(x, 5) for x in bmax] if any_valid_bound else None,
        "extents": extents,
    })
    return out


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _resolve_prop_id(spec: Dict[str, Any], spec_path: Optional[Path] = None) -> str:
    raw = str(spec.get("name") or "").strip()
    if raw:
        return raw
    if spec_path is not None:
        return spec_path.stem.split(".")[0]
    return "prop"


def _find_blender_executable(blender_bin: Optional[str] = None) -> str:
    if blender_bin:
        cand = Path(blender_bin)
        if cand.is_file():
            return str(cand)
        resolved = shutil.which(blender_bin)
        if resolved:
            return resolved
        raise FileNotFoundError(f"Specified Blender executable not found: {blender_bin}")
    env_bin = os.environ.get("BLENDER_BIN")
    if env_bin and Path(env_bin).is_file():
        return env_bin
    on_path = shutil.which("blender")
    if on_path:
        return on_path
    for path_cand in (
        "/opt/homebrew/bin/blender",
        "/usr/local/bin/blender",
        "/Applications/Blender.app/Contents/MacOS/Blender",
    ):
        try:
            if Path(path_cand).is_file():
                return path_cand
        except OSError:
            continue
    raise FileNotFoundError("Blender executable not found on PATH or standard install locations.")


def _find_ffmpeg_executable() -> str:
    found = shutil.which("ffmpeg")
    if found:
        return found
    for cand in ("/opt/homebrew/bin/ffmpeg", "/usr/local/bin/ffmpeg", "/usr/bin/ffmpeg"):
        if Path(cand).is_file():
            return cand
    raise FileNotFoundError("ffmpeg executable not found on PATH or standard install locations.")


def _srgb_to_linear_channel(v: float) -> float:
    if v <= 0.04045:
        return v / 12.92
    return ((v + 0.055) / 1.055) ** 2.4


def _hex_to_rgb_u8(hex_str: str) -> Tuple[int, int, int]:
    h = hex_str.lstrip("#").strip()
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


def _hex_to_linear_rgba(hex_str: str) -> Tuple[float, float, float, float]:
    r, g, b = _hex_to_rgb_u8(hex_str)
    return (
        _srgb_to_linear_channel(r / 255.0),
        _srgb_to_linear_channel(g / 255.0),
        _srgb_to_linear_channel(b / 255.0),
        1.0,
    )


def _hash_noise_3d(x: float, y: float, z: float, seed: int) -> float:
    n = math.sin(x * 12.9898 + y * 78.233 + z * 37.719 + seed * 19.13) * 43758.5453
    f1 = (n - math.floor(n)) * 2.0 - 1.0
    n2 = math.cos(x * 23.1407 - y * 41.317 + z * 63.821 + seed * 7.31) * 19381.2317
    f2 = (n2 - math.floor(n2)) * 2.0 - 1.0
    return 0.65 * f1 + 0.35 * f2


# ---------------------------------------------------------------------------
# Stage 1: Reference Sheet Audit
# ---------------------------------------------------------------------------
def audit_reference_sheet(spec: Dict[str, Any], spec_dir: Union[Path, str]) -> Dict[str, Any]:
    """
    Validate optional `spec.get("reference_sheets", {}).get("turnaround")` (and any additional
    reference sheet entries declared in `spec["reference_sheets"]`).

    For each declared image path (resolved relative to `spec_dir`):
      - verifies file exists and opens cleanly via Pillow RGB;
      - checks `width >= 512` and `height >= 256`;
      - checks horizontal content distribution across 4 vertical columns (at least 3 columns
        have `std > 8.0`);
      - computes SHA-256 provenance digest.

    If `reference_sheets` is absent or empty, returns `status="skipped_optional", passed=True`.
    """
    if Image is None:
        raise RuntimeError("Pillow (PIL) is required for audit_reference_sheet.")

    raw_refs = spec.get("reference_sheets")
    if not isinstance(raw_refs, dict) or len(raw_refs) == 0:
        return {
            "stage": "reference_sheet",
            "status": "skipped_optional",
            "passed": True,
            "violations": [],
            "sheets": {},
            "turnaround": None,
        }

    base_dir = Path(spec_dir)
    violations: List[str] = []
    sheets_report: Dict[str, Any] = {}

    for sheet_key, rel_value in raw_refs.items():
        key = str(sheet_key)
        if not isinstance(rel_value, str) or not rel_value.strip():
            violations.append(f"REF_SHEET_INVALID_PATH:{key}:{rel_value!r}")
            sheets_report[key] = {"path": str(rel_value), "exists": False, "passed": False}
            continue

        rel_path = Path(rel_value)
        full_path = rel_path if rel_path.is_absolute() else (base_dir / rel_path)
        if not full_path.is_file():
            violations.append(f"REF_SHEET_MISSING:{key}:{rel_value}")
            sheets_report[key] = {"path": rel_value, "exists": False, "passed": False}
            continue

        try:
            with Image.open(full_path) as im:
                rgb = np.asarray(im.convert("RGB"), dtype=np.float32)
        except Exception as exc:
            violations.append(f"REF_SHEET_UNREADABLE:{key}:{exc}")
            sheets_report[key] = {"path": rel_value, "exists": True, "passed": False, "error": str(exc)}
            continue

        h, w = int(rgb.shape[0]), int(rgb.shape[1])
        sheet_violations: List[str] = []
        if w < MIN_REF_SHEET_WIDTH or h < MIN_REF_SHEET_HEIGHT:
            sheet_violations.append(
                f"REF_SHEET_TOO_SMALL:{key}:{w}x{h} < {MIN_REF_SHEET_WIDTH}x{MIN_REF_SHEET_HEIGHT}"
            )

        col_stds: List[float] = []
        active_cols = 0
        for ci in range(4):
            x0 = (w * ci) // 4
            x1 = max(x0 + 1, (w * (ci + 1)) // 4)
            c_std = float(np.std(rgb[:, x0:x1, :]))
            col_stds.append(round(c_std, 3))
            if c_std > MIN_REF_COLUMN_STD:
                active_cols += 1

        if active_cols < MIN_REF_ACTIVE_COLUMNS:
            sheet_violations.append(
                f"REF_SHEET_LOW_COLUMN_CONTENT:{key}:active_cols={active_cols} < {MIN_REF_ACTIVE_COLUMNS} (stds={col_stds})"
            )

        violations.extend(sheet_violations)
        sheets_report[key] = {
            "path": rel_value,
            "exists": True,
            "width": w,
            "height": h,
            "column_stds": col_stds,
            "active_columns": active_cols,
            "sha256": _sha256_file(full_path),
            "passed": len(sheet_violations) == 0,
        }

    return {
        "stage": "reference_sheet",
        "status": "passed" if len(violations) == 0 else "failed",
        "passed": len(violations) == 0,
        "violations": violations,
        "sheets": sheets_report,
        "turnaround": sheets_report.get("turnaround"),
    }


# ---------------------------------------------------------------------------
# Stages 2 & 3 (Blender 5.x Worker): Declarative 3D Build, GLB Export & Studio 360° Renders
# ---------------------------------------------------------------------------
def _ensure_node_tree(mat_or_world: Any) -> Any:
    if getattr(mat_or_world, "node_tree", None) is None and hasattr(mat_or_world, "use_nodes"):
        mat_or_world.use_nodes = True
    return mat_or_world.node_tree


def _build_pattern_color_socket_blender(
    nt: Any,
    mdef: Dict[str, Any],
    base_col: Tuple[float, float, float, float],
) -> Any:
    """Build procedural object-space pattern color socket matching `blender_pixel_prop_renderer.py`."""
    pat = mdef.get("pattern")
    if not isinstance(pat, dict):
        return None

    ptype = str(pat.get("type") or "gradient_z").lower()
    col2 = _hex_to_linear_rgba(str(pat.get("color2") or mdef.get("color") or "#8090A0"))
    col3 = _hex_to_linear_rgba(str(pat.get("color3") or pat.get("color2") or mdef.get("color") or "#8090A0"))

    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    coord_space = str(pat.get("coord") or "generated").lower()
    if coord_space == "object":
        nt.links.new(tc.outputs["Object"], sep.inputs["Vector"])
    else:
        nt.links.new(tc.outputs["Generated"], sep.inputs["Vector"])

    ramp = nt.nodes.new("ShaderNodeValToRGB")
    interp = str(pat.get("interpolation") or "CONSTANT").upper()
    ramp.color_ramp.interpolation = "LINEAR" if interp == "LINEAR" else "CONSTANT"
    e0 = ramp.color_ramp.elements[0]
    e0.position = 0.0
    e0.color = base_col
    e1 = ramp.color_ramp.elements[1]
    e1.position = float(pat.get("split", 0.50))
    e1.color = col2
    if "color3" in pat:
        e2 = ramp.color_ramp.elements.new(float(pat.get("split2", 0.78)))
        e2.color = col3

    if ptype == "gradient_z":
        nt.links.new(sep.outputs["Z"], ramp.inputs["Fac"])
        return ramp.outputs["Color"]
    if ptype == "gradient_x":
        nt.links.new(sep.outputs["X"], ramp.inputs["Fac"])
        return ramp.outputs["Color"]
    if ptype == "gradient_y":
        nt.links.new(sep.outputs["Y"], ramp.inputs["Fac"])
        return ramp.outputs["Color"]

    if ptype in {"bands_z", "stripes_z", "stripes_x", "bands_x"}:
        axis_out = sep.outputs["X"] if ptype.endswith("_x") else sep.outputs["Z"]
        mul = nt.nodes.new("ShaderNodeMath")
        mul.operation = "MULTIPLY"
        mul.inputs[1].default_value = float(pat.get("scale", 5.0))
        frac = nt.nodes.new("ShaderNodeMath")
        frac.operation = "FRACT"
        nt.links.new(axis_out, mul.inputs[0])
        nt.links.new(mul.outputs["Value"], frac.inputs[0])
        nt.links.new(frac.outputs["Value"], ramp.inputs["Fac"])
        return ramp.outputs["Color"]

    if ptype in {"checker", "weave"}:
        axis = str(pat.get("axis") or "xz").lower()
        a_key = axis[0].upper() if len(axis) >= 2 and axis[0] in "xyz" else "X"
        b_key = axis[1].upper() if len(axis) >= 2 and axis[1] in "xyz" else "Z"
        sx = float(pat.get("scale_x", pat.get("scale", 6.0)))
        sz = float(pat.get("scale_z", pat.get("scale", 2.0 if ptype == "checker" else 6.0)))
        mx = nt.nodes.new("ShaderNodeMath")
        mx.operation = "MULTIPLY"
        mx.inputs[1].default_value = sx
        mz = nt.nodes.new("ShaderNodeMath")
        mz.operation = "MULTIPLY"
        mz.inputs[1].default_value = sz
        fx = nt.nodes.new("ShaderNodeMath")
        fx.operation = "FLOOR"
        fz = nt.nodes.new("ShaderNodeMath")
        fz.operation = "FLOOR"
        add = nt.nodes.new("ShaderNodeMath")
        add.operation = "ADD"
        mod = nt.nodes.new("ShaderNodeMath")
        mod.operation = "MODULO"
        mod.inputs[1].default_value = 2.0
        nt.links.new(sep.outputs[a_key], mx.inputs[0])
        nt.links.new(sep.outputs[b_key], mz.inputs[0])
        nt.links.new(mx.outputs["Value"], fx.inputs[0])
        nt.links.new(mz.outputs["Value"], fz.inputs[0])
        nt.links.new(fx.outputs["Value"], add.inputs[0])
        nt.links.new(fz.outputs["Value"], add.inputs[1])
        nt.links.new(add.outputs["Value"], mod.inputs[0])
        e1.position = 0.5
        nt.links.new(mod.outputs["Value"], ramp.inputs["Fac"])
        return ramp.outputs["Color"]

    if ptype == "brick":
        brick = nt.nodes.new("ShaderNodeTexBrick")
        brick.offset = float(pat.get("offset", 0.5))
        brick.inputs["Color1"].default_value = base_col
        brick.inputs["Color2"].default_value = col3 if "color3" in pat else base_col
        brick.inputs["Mortar"].default_value = col2
        brick.inputs["Scale"].default_value = float(pat.get("scale", 5.0))
        brick.inputs["Mortar Size"].default_value = float(pat.get("mortar_width", 0.035))
        brick.inputs["Mortar Smooth"].default_value = 0.0
        brick.inputs["Brick Width"].default_value = float(pat.get("brick_width", 0.55))
        brick.inputs["Row Height"].default_value = float(pat.get("row_height", 0.25))
        comb = nt.nodes.new("ShaderNodeCombineXYZ")
        nt.links.new(sep.outputs["X"], comb.inputs["X"])
        nt.links.new(sep.outputs["Z"], comb.inputs["Y"])
        nt.links.new(sep.outputs["Y"], comb.inputs["Z"])
        nt.links.new(comb.outputs["Vector"], brick.inputs["Vector"])
        return brick.outputs["Color"]

    if ptype in {"foliage_leaf", "weathering", "grime", "wood"}:
        noise = nt.nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = float(pat.get("scale", 5.5 if ptype == "foliage_leaf" else 7.0))
        noise.inputs["Detail"].default_value = float(pat.get("detail", 3.0))
        noise.inputs["Roughness"].default_value = float(pat.get("noise_roughness", 0.55))
        if ptype == "wood":
            mapping = nt.nodes.new("ShaderNodeMapping")
            mapping.inputs["Scale"].default_value = (1.0, 2.0, float(pat.get("grain_stretch", 8.0)))
            nt.links.new(tc.outputs["Generated"], mapping.inputs["Vector"])
            nt.links.new(mapping.outputs["Vector"], noise.inputs["Vector"])
            nt.links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
            return ramp.outputs["Color"]

        nt.links.new(tc.outputs["Generated"], noise.inputs["Vector"])
        z_mix = float(pat.get("z_mix", 0.55 if ptype == "foliage_leaf" else 0.45))
        mul_z = nt.nodes.new("ShaderNodeMath")
        mul_z.operation = "MULTIPLY"
        mul_z.inputs[1].default_value = z_mix
        mul_n = nt.nodes.new("ShaderNodeMath")
        mul_n.operation = "MULTIPLY"
        mul_n.inputs[1].default_value = 1.0 - z_mix
        add = nt.nodes.new("ShaderNodeMath")
        add.operation = "ADD"
        add.use_clamp = True
        nt.links.new(sep.outputs["Z"], mul_z.inputs[0])
        nt.links.new(noise.outputs["Fac"], mul_n.inputs[0])
        nt.links.new(mul_z.outputs["Value"], add.inputs[0])
        nt.links.new(mul_n.outputs["Value"], add.inputs[1])
        nt.links.new(add.outputs["Value"], ramp.inputs["Fac"])
        return ramp.outputs["Color"]

    if ptype == "glass_sheen":
        angle_rad = math.radians(float(pat.get("angle_deg", 35.0)))
        band_pos = float(pat.get("band_pos", 0.62))
        band_w = float(pat.get("band_width", 0.14))
        mx = nt.nodes.new("ShaderNodeMath")
        mx.operation = "MULTIPLY"
        mx.inputs[1].default_value = math.cos(angle_rad)
        mz = nt.nodes.new("ShaderNodeMath")
        mz.operation = "MULTIPLY"
        mz.inputs[1].default_value = math.sin(angle_rad)
        add = nt.nodes.new("ShaderNodeMath")
        add.operation = "ADD"
        sub = nt.nodes.new("ShaderNodeMath")
        sub.operation = "SUBTRACT"
        sub.inputs[1].default_value = band_pos
        absv = nt.nodes.new("ShaderNodeMath")
        absv.operation = "ABSOLUTE"
        lt = nt.nodes.new("ShaderNodeMath")
        lt.operation = "LESS_THAN"
        lt.inputs[1].default_value = band_w * 0.5
        nt.links.new(sep.outputs["X"], mx.inputs[0])
        nt.links.new(sep.outputs["Z"], mz.inputs[0])
        nt.links.new(mx.outputs["Value"], add.inputs[0])
        nt.links.new(mz.outputs["Value"], add.inputs[1])
        nt.links.new(add.outputs["Value"], sub.inputs[0])
        nt.links.new(sub.outputs["Value"], absv.inputs[0])
        nt.links.new(absv.outputs["Value"], lt.inputs[0])
        e1.position = 0.5
        nt.links.new(lt.outputs["Value"], ramp.inputs["Fac"])
        return ramp.outputs["Color"]

    nt.links.new(sep.outputs["Z"], ramp.inputs["Fac"])
    return ramp.outputs["Color"]


def _make_principled_material(mat_name: str, mdef: Dict[str, Any], *, enable_pattern: bool) -> Any:
    """Create a Blender 5.x Principled BSDF material for glTF export or Cycles studio lookdev."""
    import bpy

    mat = bpy.data.materials.new(mat_name)
    nt = _ensure_node_tree(mat)
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")

    base_col = _hex_to_linear_rgba(str(mdef.get("color") or "#607080"))
    metallic = max(0.0, min(1.0, float(mdef.get("metallic", 0.0))))
    roughness = max(0.05, min(1.0, float(mdef.get("roughness", 0.72))))
    emi_strength = float(mdef.get("emission_strength", 0.0))
    emi_hex = mdef.get("emission_color")

    bsdf.inputs["Base Color"].default_value = base_col
    if "Metallic" in bsdf.inputs:
        bsdf.inputs["Metallic"].default_value = metallic
    if "Roughness" in bsdf.inputs:
        bsdf.inputs["Roughness"].default_value = roughness

    if enable_pattern:
        pat_sock = _build_pattern_color_socket_blender(nt, mdef, base_col)
        if pat_sock is not None:
            nt.links.new(pat_sock, bsdf.inputs["Base Color"])

    if emi_strength > 0.0 or emi_hex:
        eff_strength = emi_strength if emi_strength > 0.0 else 1.0
        eff_col = _hex_to_linear_rgba(str(emi_hex or mdef.get("color") or "#FFCC66"))
        if "Emission Color" in bsdf.inputs:
            bsdf.inputs["Emission Color"].default_value = eff_col
        elif "Emission" in bsdf.inputs:
            bsdf.inputs["Emission"].default_value = eff_col
        if "Emission Strength" in bsdf.inputs:
            bsdf.inputs["Emission Strength"].default_value = min(6.0, max(0.1, eff_strength))
    elif enable_pattern and mdef.get("micro_bump", True) is not False:
        # Procedural PBR micro-bump + subtle roughness weathering breakup on non-emissive surfaces
        # (skip glossy clear/tinted glass so glass panes stay crisp and mirror-clean)
        is_glossy_glass = (roughness <= 0.14 and metallic < 0.20)
        if not is_glossy_glass:
            tc_micro = nt.nodes.new("ShaderNodeTexCoord")

            # 1. Fine surface micro-bump (world-meter Object coordinates since scale is baked)
            bump_strength = float(
                mdef.get("bump_strength", 0.055 if metallic >= 0.45 else 0.115)
            )
            bump_scale = float(
                mdef.get("bump_scale", 22.0 if metallic >= 0.45 else 14.0)
            )
            if bump_strength > 1e-4 and "Normal" in bsdf.inputs:
                n_bump = nt.nodes.new("ShaderNodeTexNoise")
                n_bump.inputs["Scale"].default_value = bump_scale
                n_bump.inputs["Detail"].default_value = float(mdef.get("bump_detail", 6.0))
                n_bump.inputs["Roughness"].default_value = 0.62
                bump = nt.nodes.new("ShaderNodeBump")
                bump.inputs["Strength"].default_value = max(0.0, min(0.5, bump_strength))
                bump.inputs["Distance"].default_value = float(mdef.get("bump_distance", 0.004))
                nt.links.new(tc_micro.outputs["Object"], n_bump.inputs["Vector"])
                nt.links.new(n_bump.outputs["Fac"], bump.inputs["Height"])
                nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

            # 2. Macro roughness weathering breakup so architectural walls & metal catch varied specular
            rough_var = float(
                mdef.get("roughness_variation", 0.075 if metallic >= 0.45 else 0.095)
            )
            if rough_var > 1e-4 and "Roughness" in bsdf.inputs:
                n_rough = nt.nodes.new("ShaderNodeTexNoise")
                n_rough.inputs["Scale"].default_value = float(mdef.get("roughness_scale", 3.4))
                n_rough.inputs["Detail"].default_value = 4.0
                n_rough.inputs["Roughness"].default_value = 0.58
                mr_rough = nt.nodes.new("ShaderNodeMapRange")
                mr_rough.clamp = True
                mr_rough.inputs["From Min"].default_value = 0.24
                mr_rough.inputs["From Max"].default_value = 0.76
                mr_rough.inputs["To Min"].default_value = max(0.05, roughness - rough_var)
                mr_rough.inputs["To Max"].default_value = min(0.98, roughness + rough_var)
                nt.links.new(tc_micro.outputs["Object"], n_rough.inputs["Vector"])
                nt.links.new(n_rough.outputs["Fac"], mr_rough.inputs["Value"])
                nt.links.new(mr_rough.outputs["Result"], bsdf.inputs["Roughness"])

    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def _build_declarative_prop_in_blender(spec: Dict[str, Any]) -> Dict[str, Any]:
    """
    Build all hierarchical groups and declarative 3D meshes from a `ludus.prop_spec.v1` dict
    inside the active Blender 5.x scene, assigning glTF-clean Principled BSDF materials first
    and preparing Cycles studio Principled BSDF materials for lookdev switching.
    """
    import bpy
    import bmesh
    from mathutils import Matrix, Vector

    if not isinstance(spec, dict) or not spec.get("parts"):
        raise ValueError("Invalid declarative prop spec: requires non-empty 'parts'.")

    glb_materials: Dict[str, Any] = {}
    studio_materials: Dict[str, Any] = {}
    for mid, raw_mdef in (spec.get("materials") or {}).items():
        mdef = {"color": raw_mdef} if isinstance(raw_mdef, str) else dict(raw_mdef)
        glb_materials[mid] = _make_principled_material(f"Mat_{mid}", mdef, enable_pattern=False)
        studio_materials[mid] = _make_principled_material(f"Mat_Studio_{mid}", mdef, enable_pattern=True)

    fallback_glb = _make_principled_material("Mat_Fallback", {"color": "#708090"}, enable_pattern=False)
    fallback_studio = _make_principled_material("Mat_Studio_Fallback", {"color": "#708090"}, enable_pattern=False)

    groups_map: Dict[str, Any] = {}
    for gdef in (spec.get("groups") or []):
        gid = str(gdef["id"])
        empty = bpy.data.objects.new(f"Group_{gid}", None)
        bpy.context.collection.objects.link(empty)
        parent_gid = gdef.get("parent")
        if parent_gid and str(parent_gid) in groups_map:
            empty.parent = groups_map[str(parent_gid)]
        empty.location = tuple(float(v) for v in (gdef.get("loc") or [0.0, 0.0, 0.0]))
        empty.rotation_euler = tuple(math.radians(float(a)) for a in (gdef.get("rot_deg") or [0.0, 0.0, 0.0]))
        empty.scale = tuple(float(v) for v in (gdef.get("scale") or [1.0, 1.0, 1.0]))
        groups_map[gid] = empty

    def _apply_bevel(bm: Any, offset: float, segments: int) -> None:
        if offset > 1e-5 and len(bm.edges) > 0:
            bmesh.ops.bevel(
                bm,
                geom=bm.edges[:],
                offset=offset,
                segments=max(1, segments),
                profile=0.5,
                affect="EDGES",
                clamp_overlap=True,
            )

    def _bake_scale_into_bmesh(bm: Any, scale: Tuple[float, float, float]) -> Tuple[float, float, float]:
        sx, sy, sz = float(scale[0]), float(scale[1]), float(scale[2])
        if abs(sx) < 1e-5:
            sx = 1e-5
        if abs(sy) < 1e-5:
            sy = 1e-5
        if abs(sz) < 1e-5:
            sz = 1e-5
        if abs(sx - 1.0) > 1e-6 or abs(sy - 1.0) > 1e-6 or abs(sz - 1.0) > 1e-6:
            for v in bm.verts:
                v.co.x *= sx
                v.co.y *= sy
                v.co.z *= sz
            bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
        return _bmesh_extents(bm, fallback=(abs(sx), abs(sy), abs(sz)))

    def _bmesh_extents(bm: Any, fallback: Tuple[float, float, float] = (1.0, 1.0, 1.0)) -> Tuple[float, float, float]:
        if len(bm.verts) == 0:
            return fallback
        xs = [v.co.x for v in bm.verts]
        ys = [v.co.y for v in bm.verts]
        zs = [v.co.z for v in bm.verts]
        return (
            max(1e-4, max(xs) - min(xs)),
            max(1e-4, max(ys) - min(ys)),
            max(1e-4, max(zs) - min(zs)),
        )

    def _merge_sub_bm(dst_bm: Any, src_bm: Any, mat_idx: int = 0) -> None:
        vert_map: Dict[Any, Any] = {}
        for v in src_bm.verts:
            vert_map[v] = dst_bm.verts.new(v.co)
        for f in src_bm.faces:
            try:
                nf = dst_bm.faces.new([vert_map[v] for v in f.verts])
                nf.material_index = mat_idx
                nf.smooth = f.smooth
            except ValueError:
                pass
        src_bm.free()

    def _bm_add_box(
        dst_bm: Any,
        center: Tuple[float, float, float],
        size: Tuple[float, float, float],
        *,
        rot_euler: Tuple[float, float, float] = (0.0, 0.0, 0.0),
        bevel: float = 0.0,
        bevel_seg: int = 1,
        mat_idx: int = 0,
    ) -> None:
        sx, sy, sz = abs(float(size[0])), abs(float(size[1])), abs(float(size[2]))
        if sx < 1e-4 or sy < 1e-4 or sz < 1e-4:
            return
        sub = bmesh.new()
        bmesh.ops.create_cube(sub, size=1.0)
        for v in sub.verts:
            v.co.x *= sx
            v.co.y *= sy
            v.co.z *= sz
        if bevel > 1e-5:
            safe_b = min(bevel, HARD_SURFACE_BEVEL_DIM_RATIO * min(sx, sy, sz))
            if safe_b > 1e-4:
                _apply_bevel(sub, safe_b, max(1, min(2, bevel_seg)))
        if any(abs(a) > 1e-6 for a in rot_euler):
            rot_m = (
                Matrix.Rotation(rot_euler[2], 3, "Z")
                @ Matrix.Rotation(rot_euler[1], 3, "Y")
                @ Matrix.Rotation(rot_euler[0], 3, "X")
            )
            bmesh.ops.rotate(sub, cent=(0.0, 0.0, 0.0), matrix=rot_m, verts=sub.verts)
        bmesh.ops.translate(sub, vec=center, verts=sub.verts)
        bmesh.ops.recalc_face_normals(sub, faces=sub.faces[:])
        _merge_sub_bm(dst_bm, sub, mat_idx=mat_idx)

    def _bm_add_cylinder(
        dst_bm: Any,
        center: Tuple[float, float, float],
        radius: float,
        depth: float,
        *,
        segments: int = 14,
        axis: str = "z",
        bevel: float = 0.0,
        bevel_seg: int = 1,
        rot_euler: Tuple[float, float, float] = (0.0, 0.0, 0.0),
        mat_idx: int = 0,
    ) -> None:
        r = abs(float(radius))
        d = abs(float(depth))
        if r < 1e-4 or d < 1e-4:
            return
        sub = bmesh.new()
        bmesh.ops.create_cone(
            sub,
            cap_ends=True,
            cap_tris=False,
            segments=max(6, int(segments)),
            radius1=r,
            radius2=r,
            depth=d,
        )
        if bevel > 1e-5:
            safe_b = min(bevel, HARD_SURFACE_BEVEL_DIM_RATIO * min(2.0 * r, d))
            if safe_b > 1e-4:
                _apply_bevel(sub, safe_b, max(1, min(2, bevel_seg)))
        ax = axis.lower()
        if ax == "x":
            bmesh.ops.rotate(sub, cent=(0.0, 0.0, 0.0), matrix=Matrix.Rotation(math.pi / 2.0, 3, "Y"), verts=sub.verts)
        elif ax == "y":
            bmesh.ops.rotate(sub, cent=(0.0, 0.0, 0.0), matrix=Matrix.Rotation(math.pi / 2.0, 3, "X"), verts=sub.verts)
        if any(abs(a) > 1e-6 for a in rot_euler):
            rot_m = (
                Matrix.Rotation(rot_euler[2], 3, "Z")
                @ Matrix.Rotation(rot_euler[1], 3, "Y")
                @ Matrix.Rotation(rot_euler[0], 3, "X")
            )
            bmesh.ops.rotate(sub, cent=(0.0, 0.0, 0.0), matrix=rot_m, verts=sub.verts)
        bmesh.ops.translate(sub, vec=center, verts=sub.verts)
        bmesh.ops.recalc_face_normals(sub, faces=sub.faces[:])
        _merge_sub_bm(dst_bm, sub, mat_idx=mat_idx)

    def _bm_add_hollow_ring_y(
        dst_bm: Any,
        center: Tuple[float, float, float],
        r_out: float,
        r_in: float,
        depth: float,
        *,
        segments: int = 16,
        mat_idx: int = 0,
    ) -> None:
        if r_out <= r_in + 1e-4 or depth < 1e-4:
            return
        sub = bmesh.new()
        hy = depth * 0.5
        n = max(8, int(segments))
        fo, fi, bo, bi = [], [], [], []
        for i in range(n):
            a = math.tau * (float(i) / float(n))
            ca, sa = math.cos(a), math.sin(a)
            fo.append(sub.verts.new((ca * r_out, -hy, sa * r_out)))
            fi.append(sub.verts.new((ca * r_in, -hy, sa * r_in)))
            bo.append(sub.verts.new((ca * r_out, hy, sa * r_out)))
            bi.append(sub.verts.new((ca * r_in, hy, sa * r_in)))
        for i in range(n):
            j = (i + 1) % n
            sub.faces.new((fo[i], fo[j], fi[j], fi[i]))
            sub.faces.new((bi[i], bi[j], bo[j], bo[i]))
            sub.faces.new((fo[i], bo[i], bo[j], fo[j]))
            sub.faces.new((fi[j], bi[j], bi[i], fi[i]))
        bmesh.ops.translate(sub, vec=center, verts=sub.verts)
        bmesh.ops.recalc_face_normals(sub, faces=sub.faces[:])
        _merge_sub_bm(dst_bm, sub, mat_idx=mat_idx)

    def _permute_bm_axes(bm: Any, axis: str, canonical: str = "x") -> None:
        ax = axis.lower()
        if ax == canonical:
            return
        if canonical == "x":
            if ax == "y":
                for v in bm.verts:
                    v.co.x, v.co.y = v.co.y, v.co.x
            elif ax == "z":
                for v in bm.verts:
                    v.co.x, v.co.y, v.co.z = v.co.y, v.co.z, v.co.x
        elif canonical == "z":
            if ax == "x":
                for v in bm.verts:
                    v.co.x, v.co.y, v.co.z = v.co.z, v.co.x, v.co.y
            elif ax == "y":
                for v in bm.verts:
                    v.co.x, v.co.y, v.co.z = v.co.x, v.co.z, v.co.y
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])

    def _build_compound_mesh_into_bm(
        bm: Any,
        shape: str,
        part: Dict[str, Any],
        scale: Tuple[float, float, float],
        sec_idx: int,
    ) -> None:
        sx = max(0.02, abs(float(scale[0])))
        sy = max(0.02, abs(float(scale[1])))
        sz = max(0.02, abs(float(scale[2])))
        bev_w, bev_seg = resolve_hard_surface_bevel(part, (sx, sy, sz), default_bevel=0.012, default_segments=1)

        if shape == "hvac_unit":
            rail_h = min(0.09 * sz, 0.08)
            rail_w = max(0.025, min(0.11 * sx, 0.09))
            for side in (-1.0, 1.0):
                _bm_add_box(
                    bm,
                    (side * (sx * 0.5 - rail_w * 0.95), 0.0, -sz * 0.5 + rail_h * 0.5),
                    (rail_w, sy * 0.96, rail_h),
                    bevel=bev_w * 0.6,
                    bevel_seg=1,
                    mat_idx=sec_idx,
                )
            z_bot = -sz * 0.5 + rail_h
            z_top = sz * 0.5
            cab_h = max(0.05, z_top - z_bot)
            cab_cz = 0.5 * (z_bot + z_top)
            cab_w = sx * 0.98
            cap_h = max(0.014, min(0.036, cab_h * 0.06))
            recess_d = max(0.04, min(sy * 0.26, 0.16))
            wall_t = max(0.022, min(0.065, min(cab_w, cab_h) * 0.075))

            # Rear cabinet housing + top overhang drip cap
            rear_d = max(0.04, sy - recess_d)
            _bm_add_box(
                bm,
                (0.0, recess_d * 0.5, cab_cz),
                (cab_w, rear_d, cab_h - cap_h * 0.5),
                bevel=bev_w,
                bevel_seg=bev_seg,
                mat_idx=0,
            )
            _bm_add_box(
                bm,
                (0.0, 0.0, z_top - cap_h * 0.5),
                (sx, sy, cap_h),
                bevel=bev_w * 0.7,
                bevel_seg=1,
                mat_idx=0,
            )
            # Side service access panels
            for side in (-1.0, 1.0):
                _bm_add_box(
                    bm,
                    (side * (cab_w * 0.5 + 0.005), recess_d * 0.35, cab_cz),
                    (0.012, rear_d * 0.68, cab_h * 0.62),
                    bevel=0.0,
                    mat_idx=sec_idx,
                )
            # Front 4-sided recessed perimeter frame
            fy = -sy * 0.5 + recess_d * 0.5
            _bm_add_box(bm, (0.0, fy, z_top - cap_h - wall_t * 0.5), (cab_w, recess_d, wall_t), bevel=bev_w * 0.6, mat_idx=0)
            _bm_add_box(bm, (0.0, fy, z_bot + wall_t * 0.5), (cab_w, recess_d, wall_t), bevel=bev_w * 0.6, mat_idx=0)
            inner_h = max(0.04, cab_h - cap_h - 2.0 * wall_t)
            inner_cz = z_bot + wall_t + inner_h * 0.5
            for side in (-1.0, 1.0):
                _bm_add_box(
                    bm,
                    (side * (cab_w * 0.5 - wall_t * 0.5), fy, inner_cz),
                    (wall_t, recess_d, inner_h),
                    bevel=bev_w * 0.6,
                    mat_idx=0,
                )

            open_w = max(0.04, cab_w - 2.0 * wall_t)
            n_fans = max(1, min(4, int(part.get("fans") or (2 if open_w > inner_h * 1.45 else 1))))
            bay_w = open_w / float(n_fans)
            fan_r = max(0.03, 0.44 * min(bay_w, inner_h))
            n_blades = max(3, min(8, int(part.get("blades", 5))))
            n_bars = max(3, min(9, int(part.get("grille_bars", 5))))

            for fi in range(n_fans):
                fx = -open_w * 0.5 + (float(fi) + 0.5) * bay_w
                # Recessed circular shroud ring
                _bm_add_hollow_ring_y(
                    bm,
                    (fx, fy, inner_cz),
                    r_out=fan_r,
                    r_in=fan_r * 0.87,
                    depth=recess_d * 0.88,
                    segments=16,
                    mat_idx=sec_idx,
                )
                # Central fan hub
                _bm_add_cylinder(
                    bm,
                    (fx, fy + recess_d * 0.14, inner_cz),
                    radius=fan_r * 0.23,
                    depth=recess_d * 0.45,
                    segments=12,
                    axis="y",
                    mat_idx=sec_idx,
                )
                # Pitched fan blades
                blade_len = fan_r * 0.64
                blade_w = max(0.012, fan_r * 0.24)
                blade_t = max(0.006, fan_r * 0.045)
                blade_y = fy + recess_d * 0.16
                for bi in range(n_blades):
                    ang = math.tau * (float(bi) / float(n_blades))
                    r_mid = fan_r * 0.50
                    bx = fx + math.cos(ang) * r_mid
                    bz = inner_cz + math.sin(ang) * r_mid
                    sub = bmesh.new()
                    bmesh.ops.create_cube(sub, size=1.0)
                    for v in sub.verts:
                        v.co.x *= blade_len
                        v.co.y *= blade_t
                        v.co.z *= blade_w
                    # Pitch around radial X axis, then orbit around Y axis
                    rot_m = Matrix.Rotation(-ang, 3, "Y") @ Matrix.Rotation(math.radians(28.0), 3, "X")
                    bmesh.ops.rotate(sub, cent=(0.0, 0.0, 0.0), matrix=rot_m, verts=sub.verts)
                    bmesh.ops.translate(sub, vec=(bx, blade_y, bz), verts=sub.verts)
                    bmesh.ops.recalc_face_normals(sub, faces=sub.faces[:])
                    _merge_sub_bm(bm, sub, mat_idx=sec_idx)

                # Protective exhaust grille bars at front face
                bar_t = max(0.006, min(0.014, fan_r * 0.045))
                grille_y = -sy * 0.5 + bar_t * 1.1
                for gi in range(n_bars):
                    frac = (float(gi) + 0.5) / float(n_bars)
                    gz = inner_cz - inner_h * 0.44 + frac * (inner_h * 0.88)
                    _bm_add_box(bm, (fx, grille_y, gz), (bay_w * 0.92, bar_t, bar_t), mat_idx=sec_idx)
                for vx_off in (-bay_w * 0.24, 0.0, bay_w * 0.24):
                    _bm_add_box(bm, (fx + vx_off, grille_y + bar_t * 0.6, inner_cz), (bar_t, bar_t, inner_h * 0.90), mat_idx=sec_idx)
                if fi < n_fans - 1:
                    div_x = -open_w * 0.5 + float(fi + 1) * bay_w
                    _bm_add_box(bm, (div_x, fy, inner_cz), (wall_t * 0.8, recess_d * 0.92, inner_h), mat_idx=0)

        elif shape == "louver_vent":
            fw = float(part.get("frame_width") or max(0.022, min(0.068, 0.11 * min(sx, sz))))
            fw = min(fw, 0.28 * min(sx, sz))
            inner_w = max(0.02, sx - 2.0 * fw)
            inner_h = max(0.02, sz - 2.0 * fw)
            # Outer perimeter frame
            _bm_add_box(bm, (0.0, 0.0, sz * 0.5 - fw * 0.5), (sx, sy, fw), bevel=bev_w * 0.6, mat_idx=0)
            _bm_add_box(bm, (0.0, 0.0, -sz * 0.5 + fw * 0.5), (sx, sy, fw), bevel=bev_w * 0.6, mat_idx=0)
            for side in (-1.0, 1.0):
                _bm_add_box(bm, (side * (sx * 0.5 - fw * 0.5), 0.0, 0.0), (fw, sy, inner_h), bevel=bev_w * 0.6, mat_idx=0)
            # Recessed solid backing baffle
            back_t = max(0.008, sy * 0.18)
            _bm_add_box(bm, (0.0, sy * 0.5 - back_t * 0.5, 0.0), (inner_w + fw * 0.4, back_t, inner_h + fw * 0.4), mat_idx=sec_idx)
            # Angled louver slats
            n_slats = max(3, min(18, int(part.get("slats") or round(inner_h / max(0.045, min(0.09, sy * 0.72))))))
            slat_ang = math.radians(float(part.get("slat_angle_deg", 32.0)))
            slat_d = max(0.015, (sy - back_t) * 0.86)
            slat_t = max(0.007, min(0.020, inner_h / (float(n_slats) * 3.0)))
            slat_y = -back_t * 0.5
            for si in range(n_slats):
                frac = (float(si) + 0.5) / float(n_slats)
                sz_p = -inner_h * 0.5 + frac * inner_h
                _bm_add_box(
                    bm,
                    (0.0, slat_y, sz_p),
                    (inner_w - 0.004, slat_d, slat_t),
                    rot_euler=(slat_ang, 0.0, 0.0),
                    bevel=0.0,
                    mat_idx=sec_idx,
                )
            if sx > 0.85 or bool(part.get("center_divider", False)):
                _bm_add_box(bm, (0.0, sy * 0.12, 0.0), (fw * 0.6, sy * 0.55, inner_h), mat_idx=0)

        elif shape == "corrugated_panel":
            orient = str(part.get("orientation") or "vertical").lower()
            has_frame = bool(part.get("frame", True))
            fw = min(0.045, 0.08 * min(sx, sz)) if has_frame else 0.0
            inner_x = max(0.04, sx - 2.0 * fw)
            inner_z = max(0.04, sz - 2.0 * fw)
            span_u = inner_x if orient == "vertical" else inner_z
            span_v = inner_z if orient == "vertical" else inner_x
            n_ribs = max(3, min(32, int(part.get("ribs") or round(span_u / 0.14))))
            sheet_t = max(0.008, min(0.024, sy * 0.28))
            half_amp = max(0.004, (sy - sheet_t) * 0.42)

            # Build closed trapezoidal corrugated ribbon profile
            prof_u: List[float] = []
            prof_y: List[float] = []
            rib_w = span_u / float(n_ribs)
            u0 = -span_u * 0.5
            for ri in range(n_ribs):
                base_u = u0 + float(ri) * rib_w
                prof_u.extend([
                    base_u + rib_w * 0.00,
                    base_u + rib_w * 0.18,
                    base_u + rib_w * 0.50,
                    base_u + rib_w * 0.68,
                ])
                prof_y.extend([half_amp, -half_amp, -half_amp, half_amp])
            prof_u.append(u0 + span_u)
            prof_y.append(half_amp)

            sub = bmesh.new()
            hv = span_v * 0.5
            ht = sheet_t * 0.5
            front_a, front_b, back_a, back_b = [], [], [], []
            for pu, py in zip(prof_u, prof_y):
                if orient == "vertical":
                    front_a.append(sub.verts.new((pu, py - ht, -hv)))
                    front_b.append(sub.verts.new((pu, py - ht, hv)))
                    back_a.append(sub.verts.new((pu, py + ht, -hv)))
                    back_b.append(sub.verts.new((pu, py + ht, hv)))
                else:
                    front_a.append(sub.verts.new((-hv, py - ht, pu)))
                    front_b.append(sub.verts.new((hv, py - ht, pu)))
                    back_a.append(sub.verts.new((-hv, py + ht, pu)))
                    back_b.append(sub.verts.new((hv, py + ht, pu)))

            n_p = len(prof_u)
            for i in range(n_p - 1):
                sub.faces.new((front_a[i], front_a[i + 1], front_b[i + 1], front_b[i]))
                sub.faces.new((back_a[i + 1], back_a[i], back_b[i], back_b[i + 1]))
                sub.faces.new((front_a[i + 1], front_a[i], back_a[i], back_a[i + 1]))
                sub.faces.new((front_b[i], front_b[i + 1], back_b[i + 1], back_b[i]))
            # Cap left/right edges of corrugated sheet
            sub.faces.new((front_a[0], front_b[0], back_b[0], back_a[0]))
            sub.faces.new((front_b[-1], front_a[-1], back_a[-1], back_b[-1]))
            bmesh.ops.recalc_face_normals(sub, faces=sub.faces[:])
            _merge_sub_bm(bm, sub, mat_idx=0)

            if has_frame and fw > 1e-4:
                _bm_add_box(bm, (0.0, 0.0, sz * 0.5 - fw * 0.5), (sx, sy, fw), bevel=bev_w * 0.5, mat_idx=sec_idx)
                _bm_add_box(bm, (0.0, 0.0, -sz * 0.5 + fw * 0.5), (sx, sy, fw), bevel=bev_w * 0.5, mat_idx=sec_idx)
                for side in (-1.0, 1.0):
                    _bm_add_box(bm, (side * (sx * 0.5 - fw * 0.5), 0.0, 0.0), (fw, sy, inner_z), bevel=bev_w * 0.5, mat_idx=sec_idx)

        elif shape == "i_beam":
            axis = str(part.get("axis") or "x").lower()
            if axis == "y":
                L, W, H = sy, sx, sz
            elif axis == "z":
                L, W, H = sz, sx, sy
            else:
                L, W, H = sx, sy, sz
            flange_t = max(0.012, min(0.30 * H, float(part.get("flange_ratio", 0.16)) * H))
            web_t = max(0.012, min(0.35 * W, float(part.get("web_ratio", 0.16)) * W))
            bolted = bool(part.get("bolted_ends", True))
            end_t = max(0.014, min(0.042, 0.04 * L)) if bolted else 0.0
            core_L = max(0.03, L - 2.0 * end_t)
            web_h = max(0.02, H - 2.0 * flange_t)

            # Top flange, bottom flange, central web
            _bm_add_box(bm, (0.0, 0.0, H * 0.5 - flange_t * 0.5), (core_L, W, flange_t), bevel=bev_w * 0.6, mat_idx=0)
            _bm_add_box(bm, (0.0, 0.0, -H * 0.5 + flange_t * 0.5), (core_L, W, flange_t), bevel=bev_w * 0.6, mat_idx=0)
            _bm_add_box(bm, (0.0, 0.0, 0.0), (core_L, web_t, web_h), bevel=0.0, mat_idx=0)

            # Stiffener gussets on both sides of web
            n_gussets = max(2, min(10, int(part.get("gussets", 2))))
            gus_t = max(0.010, min(0.028, web_t * 0.85))
            gus_w = max(0.010, (W - web_t) * 0.46)
            for gi in range(n_gussets):
                if n_gussets == 2:
                    gx = (-0.5 + float(gi)) * (core_L - gus_t * 2.5)
                else:
                    gx = -core_L * 0.44 + (float(gi) / float(n_gussets - 1)) * (core_L * 0.88)
                for side in (-1.0, 1.0):
                    _bm_add_box(
                        bm,
                        (gx, side * (web_t * 0.5 + gus_w * 0.5), 0.0),
                        (gus_t, gus_w, web_h),
                        mat_idx=sec_idx,
                    )
            if bolted and end_t > 1e-4:
                for side in (-1.0, 1.0):
                    _bm_add_box(bm, (side * (L * 0.5 - end_t * 0.5), 0.0, 0.0), (end_t, W, H), bevel=bev_w * 0.5, mat_idx=sec_idx)
            _permute_bm_axes(bm, axis, canonical="x")

        elif shape == "truss_span":
            axis = str(part.get("axis") or "x").lower()
            if axis == "y":
                L, W, H = sy, sx, sz
            elif axis == "z":
                L, W, H = sz, sx, sy
            else:
                L, W, H = sx, sy, sz
            chord_t = float(part.get("chord_thickness") or max(0.020, min(0.075, 0.14 * min(W, H))))
            chord_t = min(chord_t, 0.32 * min(W, H))
            strut_t = float(part.get("strut_thickness") or (chord_t * 0.72))
            is_box = bool(part.get("double_sided", W >= chord_t * 2.2))
            bays = max(2, min(16, int(part.get("bays") or round(L / max(0.22, H * 1.05)))))

            y_offs = [-W * 0.5 + chord_t * 0.5, W * 0.5 - chord_t * 0.5] if is_box else [0.0]
            z_offs = [-H * 0.5 + chord_t * 0.5, H * 0.5 - chord_t * 0.5]

            # Longitudinal chords
            for yo in y_offs:
                for zo in z_offs:
                    _bm_add_box(bm, (0.0, yo, zo), (L, chord_t, chord_t), bevel=bev_w * 0.5, mat_idx=0)

            span_eff = max(0.04, L - chord_t)
            x_stations = [-span_eff * 0.5 + span_eff * (float(bi) / float(bays)) for bi in range(bays + 1)]
            vert_h = max(0.02, H - 2.0 * chord_t)
            cross_w = max(0.02, W - 2.0 * chord_t)

            # Vertical uprights + transverse ties
            for xp in x_stations:
                for yo in y_offs:
                    _bm_add_box(bm, (xp, yo, 0.0), (strut_t, strut_t, vert_h), mat_idx=sec_idx)
                if is_box:
                    for zo in z_offs:
                        _bm_add_box(bm, (xp, 0.0, zo), (strut_t, cross_w, strut_t), mat_idx=sec_idx)

            # Zigzag Warren diagonal cross-bracing struts
            z_lo, z_hi = z_offs[0], z_offs[1]
            for bi in range(bays):
                x0, x1 = x_stations[bi], x_stations[bi + 1]
                za, zb = (z_lo, z_hi) if (bi % 2 == 0) else (z_hi, z_lo)
                dx = x1 - x0
                dz = zb - za
                diag_len = math.hypot(dx, dz)
                pitch = math.atan2(dz, dx)
                mx = 0.5 * (x0 + x1)
                mz = 0.5 * (za + zb)
                for yo in y_offs:
                    _bm_add_box(
                        bm,
                        (mx, yo, mz),
                        (diag_len, strut_t * 0.88, strut_t * 0.88),
                        rot_euler=(0.0, -pitch, 0.0),
                        mat_idx=sec_idx,
                    )
            _permute_bm_axes(bm, axis, canonical="x")

        elif shape == "window_curtain_grid":
            cols = max(1, min(10, int(part.get("cols") or max(2, round(sx / 0.58)))))
            rows = max(1, min(8, int(part.get("rows") or max(1, round(sz / 0.65)))))
            fw = float(part.get("frame_width") or max(0.028, min(0.085, 0.065 * min(sx, sz))))
            fw = min(fw, 0.22 * min(sx, sz))
            mw = float(part.get("mullion_width") or (fw * 0.62))
            sill_h = min(fw * 0.90, 0.060)
            sill_proj = min(0.045, sy * 0.24)
            fd = max(0.02, sy - sill_proj)
            fy = sill_proj * 0.5

            # Perimeter outer frame + projecting rain sill
            _bm_add_box(bm, (0.0, fy, sz * 0.5 - fw * 0.5), (sx, fd, fw), bevel=bev_w * 0.6, mat_idx=0)
            _bm_add_box(bm, (0.0, 0.0, -sz * 0.5 + sill_h * 0.5), (sx, sy, sill_h), bevel=bev_w * 0.6, mat_idx=0)
            inner_h = max(0.02, sz - fw - sill_h)
            inner_cz = -sz * 0.5 + sill_h + inner_h * 0.5
            for side in (-1.0, 1.0):
                _bm_add_box(bm, (side * (sx * 0.5 - fw * 0.5), fy, inner_cz), (fw, fd, inner_h), bevel=bev_w * 0.6, mat_idx=0)

            # Recessed glazing pane (uses secondary/glass material slot when specified)
            glass_t = max(0.008, fd * 0.14)
            _bm_add_box(
                bm,
                (0.0, fy + fd * 0.24, inner_cz),
                (max(0.02, sx - 1.6 * fw), glass_t, inner_h + 0.15 * fw),
                mat_idx=sec_idx,
            )

            # Vertical & horizontal mullions proud of the recessed glass
            inner_w = max(0.02, sx - 2.0 * fw)
            mul_d = max(0.015, fd * 0.56)
            mul_y = fy - fd * 0.12
            for ci in range(1, cols):
                mx = -inner_w * 0.5 + inner_w * (float(ci) / float(cols))
                _bm_add_box(bm, (mx, mul_y, inner_cz), (mw, mul_d, inner_h), bevel=bev_w * 0.35, mat_idx=0)
            for ri in range(1, rows):
                mz = (-sz * 0.5 + sill_h) + inner_h * (float(ri) / float(rows))
                _bm_add_box(bm, (0.0, mul_y, mz), (inner_w, mul_d, mw), bevel=bev_w * 0.35, mat_idx=0)

        elif shape == "flanged_pipe":
            axis = str(part.get("axis") or "z").lower()
            if axis == "x":
                L, W, H = sx, sy, sz
            elif axis == "y":
                L, W, H = sy, sx, sz
            else:
                L, W, H = sz, sx, sy
            cross_min = min(W, H)
            pipe_r = float(part.get("pipe_radius") or (cross_min * 0.30))
            pipe_r = max(0.012, min(cross_min * 0.42, pipe_r))
            flange_r = min(cross_min * 0.49, pipe_r * 1.48)
            flange_t = max(0.018, min(0.055, pipe_r * 0.48))
            segs = max(8, min(20, int(part.get("segments", 14))))
            flange_count = max(2, min(10, int(part.get("flange_count") or (int(round(L / 0.85)) + 1))))
            bolts = max(0, min(10, int(part.get("bolts_per_flange", 6))))
            brackets = max(0, min(6, int(part.get("brackets", 2))))

            # Main cylindrical pipe along canonical Z
            _bm_add_cylinder(bm, (0.0, 0.0, 0.0), pipe_r, L, segments=segs, axis="z", mat_idx=0)

            # Bolted collar flanges
            z_span = max(0.02, L - flange_t * 1.6)
            bolt_ring_r = 0.5 * (pipe_r + flange_r)
            bolt_r = max(0.004, min(0.014, (flange_r - pipe_r) * 0.25))
            for fi in range(flange_count):
                fz = -z_span * 0.5 + z_span * (float(fi) / float(max(1, flange_count - 1)))
                _bm_add_cylinder(
                    bm,
                    (0.0, 0.0, fz),
                    flange_r,
                    flange_t,
                    segments=segs,
                    axis="z",
                    bevel=bev_w * 0.4,
                    mat_idx=sec_idx,
                )
                for bi in range(bolts):
                    ang = math.tau * (float(bi) / float(bolts))
                    _bm_add_cylinder(
                        bm,
                        (math.cos(ang) * bolt_ring_r, math.sin(ang) * bolt_ring_r, fz),
                        bolt_r,
                        flange_t * 1.42,
                        segments=6,
                        axis="z",
                        mat_idx=sec_idx,
                    )

            # Wall-mount saddle brackets
            if brackets > 0:
                neck_len = max(0.015, H * 0.48 - pipe_r)
                plate_t = max(0.012, flange_t * 0.45)
                for bi in range(brackets):
                    bz = -L * 0.34 + (float(bi) / float(max(1, brackets - 1))) * (L * 0.68) if brackets > 1 else 0.0
                    _bm_add_cylinder(bm, (0.0, 0.0, bz), pipe_r * 1.18, flange_t * 0.85, segments=segs, axis="z", mat_idx=sec_idx)
                    _bm_add_box(bm, (0.0, pipe_r + neck_len * 0.5, bz), (pipe_r * 0.75, neck_len, flange_t * 0.75), mat_idx=sec_idx)
                    _bm_add_box(bm, (0.0, H * 0.48 - plate_t * 0.5, bz), (flange_r * 1.65, plate_t, flange_t * 1.9), mat_idx=sec_idx)
            _permute_bm_axes(bm, axis, canonical="z")

        elif shape == "ladder_cage":
            lad_w = min(sx * 0.72, 0.56)
            rail_t = max(0.020, min(0.046, lad_w * 0.09))
            rail_d = rail_t * 1.35
            y_lad = sy * 0.34
            # Twin side rails
            for side in (-1.0, 1.0):
                rx_pos = side * (lad_w * 0.5 - rail_t * 0.5)
                _bm_add_box(bm, (rx_pos, y_lad, 0.0), (rail_t, rail_d, sz), bevel=bev_w * 0.4, mat_idx=0)
                # Wall standoff anchors
                stand_len = max(0.015, sy * 0.5 - y_lad)
                for zf in (-0.42, 0.0, 0.42):
                    _bm_add_box(bm, (rx_pos, y_lad + stand_len * 0.5, zf * sz), (rail_t * 0.9, stand_len, rail_t * 1.4), mat_idx=0)

            # Horizontal rungs
            n_rungs = max(3, min(20, int(part.get("rungs") or round(sz / 0.28))))
            rung_r = max(0.008, rail_t * 0.36)
            z_r0 = -sz * 0.5 + min(0.16, sz * 0.10)
            z_r1 = sz * 0.5 - min(0.16, sz * 0.10)
            for ri in range(n_rungs):
                rz = z_r0 + (z_r1 - z_r0) * (float(ri) / float(max(1, n_rungs - 1)))
                _bm_add_cylinder(bm, (0.0, y_lad, rz), rung_r, max(0.05, lad_w - rail_t), segments=8, axis="x", mat_idx=sec_idx)

            # Safety cage hoops & vertical straps arching toward -Y
            cage_start = max(0.0, min(0.75, float(part.get("cage_start_ratio", 0.26))))
            z_c0 = -sz * 0.5 + sz * cage_start
            z_c1 = sz * 0.5 - 0.03
            if z_c1 > z_c0 + 0.08:
                n_hoops = max(2, min(10, int(part.get("cage_hoops") or max(2, round((z_c1 - z_c0) / 0.52) + 1))))
                hoop_h = max(0.022, min(0.044, sz * 0.017))
                hoop_t = max(0.009, rail_t * 0.32)
                rx_c = sx * 0.48
                ry_c = max(0.08, y_lad + sy * 0.48)
                arc_segs = 10
                hoop_zs = [z_c0 + (z_c1 - z_c0) * (float(hi) / float(max(1, n_hoops - 1))) for hi in range(n_hoops)]
                for hz in hoop_zs:
                    pts_arc = []
                    for ai in range(arc_segs + 1):
                        ang = -math.pi * (float(ai) / float(arc_segs))
                        pts_arc.append((math.cos(ang) * rx_c, y_lad + math.sin(ang) * ry_c))
                    for ai in range(arc_segs):
                        p0, p1 = pts_arc[ai], pts_arc[ai + 1]
                        dx, dy = p1[0] - p0[0], p1[1] - p0[1]
                        seg_len = math.hypot(dx, dy) + hoop_t * 0.4
                        yaw = math.atan2(dy, dx)
                        _bm_add_box(
                            bm,
                            (0.5 * (p0[0] + p1[0]), 0.5 * (p0[1] + p1[1]), hz),
                            (seg_len, hoop_t, hoop_h),
                            rot_euler=(0.0, 0.0, yaw),
                            mat_idx=sec_idx,
                        )
                    # Connect hoop ends back into ladder rails
                    for side in (-1.0, 1.0):
                        end_x = side * rx_c
                        rail_x = side * (lad_w * 0.5)
                        conn_w = abs(end_x - rail_x) + rail_t * 0.5
                        _bm_add_box(bm, (0.5 * (end_x + rail_x), y_lad, hz), (conn_w, hoop_t, hoop_h), mat_idx=sec_idx)

                # Vertical safety cage straps welding all hoops together
                n_straps = max(1, min(7, int(part.get("cage_straps", 3))))
                cage_h = z_c1 - z_c0 + hoop_h
                cage_cz = 0.5 * (z_c0 + z_c1)
                for si in range(n_straps):
                    ang = -math.pi * (float(si + 1) / float(n_straps + 1))
                    sx_p = math.cos(ang) * rx_c
                    sy_p = y_lad + math.sin(ang) * ry_c
                    _bm_add_box(
                        bm,
                        (sx_p, sy_p, cage_cz),
                        (hoop_h * 0.85, hoop_t * 1.1, cage_h),
                        rot_euler=(0.0, 0.0, ang + math.pi * 0.5),
                        mat_idx=sec_idx,
                    )

    def _resolve_secondary_mat_key(part: Dict[str, Any]) -> Optional[str]:
        for key in (
            "secondary_material",
            "glass_material",
            "slat_material",
            "fan_material",
            "grille_material",
            "frame_material",
            "gusset_material",
            "strut_material",
            "flange_material",
            "rung_material",
        ):
            val = part.get(key)
            if isinstance(val, str) and val.strip():
                return val.strip()
        return None

    def _build_primitive_mesh(
        part: Dict[str, Any],
        mesh_name: str,
        scale: Tuple[float, float, float] = (1.0, 1.0, 1.0),
        sec_idx: int = 0,
    ) -> Any:
        shape = str(part.get("shape") or "box").lower()
        me = bpy.data.meshes.new(mesh_name)
        bm = bmesh.new()

        if shape in COMPOUND_HARD_SURFACE_SHAPES:
            _build_compound_mesh_into_bm(bm, shape, part, scale, sec_idx=sec_idx)

        elif shape in {"box", "bevel_box", "wedge"}:
            bmesh.ops.create_cube(bm, size=1.0)
            taper_top = float(part.get("taper_top", 0.55 if shape == "wedge" else 1.0))
            taper_x = float(part.get("taper_x", taper_top))
            taper_y = float(part.get("taper_y", taper_top if shape != "wedge" else 1.0))
            taper_bot_x = float(part.get("taper_bot_x", 1.0))
            taper_bot_y = float(part.get("taper_bot_y", 1.0))
            shear_x = float(part.get("shear_x", 0.25 if shape == "wedge" else 0.0))
            shear_y = float(part.get("shear_y", 0.0))
            for v in bm.verts:
                if v.co.z > 0.0:
                    v.co.x = v.co.x * taper_x + shear_x
                    v.co.y = v.co.y * taper_y + shear_y
                else:
                    v.co.x *= taper_bot_x
                    v.co.y *= taper_bot_y

            # Bake non-uniform (sx, sy, sz) into bmesh vertices BEFORE beveling
            world_dims = _bake_scale_into_bmesh(bm, scale)
            default_bev = 0.024 if shape == "bevel_box" else (0.020 if shape == "wedge" else 0.016)
            default_seg = 2 if shape == "bevel_box" else 1
            bevel, bevel_seg = resolve_hard_surface_bevel(
                part,
                world_dims,
                default_bevel=default_bev,
                default_segments=default_seg,
            )
            _apply_bevel(bm, bevel, bevel_seg)

            dome_z = float(part.get("dome_z", 0.0))
            if abs(dome_z) > 1e-4:
                hx = max(1e-4, abs(float(scale[0])) * 0.5)
                hy = max(1e-4, abs(float(scale[1])) * 0.5)
                sz_abs = abs(float(scale[2]))
                for v in bm.verts:
                    if v.co.z > 0.0:
                        r2 = min(1.0, (v.co.x / hx) ** 2 + (v.co.y / hy) ** 2)
                        v.co.z += dome_z * sz_abs * max(0.0, 1.0 - r2 * 0.65)

        elif shape == "cylinder":
            r_base = float(part.get("radius", 0.5))
            r1 = float(part.get("radius_bot", r_base))
            r2 = float(part.get("radius_top", r_base))
            depth = float(part.get("depth", 1.0))
            segs = max(6, int(part.get("segments", 18)))
            bmesh.ops.create_cone(
                bm,
                cap_ends=True,
                cap_tris=False,
                segments=segs,
                radius1=r1,
                radius2=r2,
                depth=depth,
            )
            axis = str(part.get("axis") or "z").lower()
            if axis == "x":
                bmesh.ops.rotate(bm, cent=(0, 0, 0), matrix=Matrix.Rotation(math.pi / 2.0, 3, "Y"), verts=bm.verts)
            elif axis == "y":
                bmesh.ops.rotate(bm, cent=(0, 0, 0), matrix=Matrix.Rotation(math.pi / 2.0, 3, "X"), verts=bm.verts)
            world_dims = _bake_scale_into_bmesh(bm, scale)
            bevel, bevel_seg = resolve_hard_surface_bevel(part, world_dims, default_bevel=0.014, default_segments=1)
            _apply_bevel(bm, bevel, bevel_seg)

        elif shape == "cone":
            r1 = float(part.get("radius1", part.get("radius_bot", 0.5)))
            r2 = float(part.get("radius2", part.get("radius_top", 0.0)))
            depth = float(part.get("depth", 1.0))
            segs = max(6, int(part.get("segments", 16)))
            bmesh.ops.create_cone(
                bm,
                cap_ends=True,
                cap_tris=False,
                segments=segs,
                radius1=r1,
                radius2=r2,
                depth=depth,
            )
            world_dims = _bake_scale_into_bmesh(bm, scale)
            if float(part.get("bevel", 0.0)) > 0.0:
                bevel, bevel_seg = resolve_hard_surface_bevel(part, world_dims, default_bevel=0.0, default_segments=1)
                _apply_bevel(bm, bevel, bevel_seg)

        elif shape == "capsule":
            radius = float(part.get("radius", 0.25))
            length = float(part.get("length", 1.0))
            taper_bot = float(part.get("taper_bot", 1.0))
            segs = max(8, int(part.get("segments", 16)))
            bmesh.ops.create_uvsphere(bm, u_segments=segs, v_segments=max(8, segs // 2), radius=radius)
            half_cyl = max(0.0, (length - 2.0 * radius) * 0.5)
            for v in bm.verts:
                if v.co.z >= 0.0:
                    v.co.z += half_cyl
                else:
                    v.co.z -= half_cyl
                    v.co.x *= taper_bot
                    v.co.y *= taper_bot
            axis = str(part.get("axis") or "z").lower()
            if axis == "x":
                bmesh.ops.rotate(bm, cent=(0, 0, 0), matrix=Matrix.Rotation(math.pi / 2.0, 3, "Y"), verts=bm.verts)
            elif axis == "y":
                bmesh.ops.rotate(bm, cent=(0, 0, 0), matrix=Matrix.Rotation(math.pi / 2.0, 3, "X"), verts=bm.verts)
            _bake_scale_into_bmesh(bm, scale)

        elif shape in {"sphere", "ellipsoid"}:
            u_seg = max(8, int(part.get("u_segments", 20)))
            v_seg = max(6, int(part.get("v_segments", 14)))
            rad = float(part.get("radius", 0.5))
            bmesh.ops.create_uvsphere(bm, u_segments=u_seg, v_segments=v_seg, radius=rad)
            radii = part.get("radii")
            if isinstance(radii, (list, tuple)) and len(radii) == 3:
                rx, ry, rz = float(radii[0]), float(radii[1]), float(radii[2])
                for v in bm.verts:
                    v.co.x *= rx / max(1e-4, rad)
                    v.co.y *= ry / max(1e-4, rad)
                    v.co.z *= rz / max(1e-4, rad)
            flat_bot = float(part.get("flatten_bottom", 0.0))
            flat_top = float(part.get("flatten_top", 0.0))
            pinch_x = float(part.get("pinch_x", 0.0))
            arch_z = float(part.get("arch_z", 0.0))
            noise_amp = float(part.get("noise_amp", 0.0))
            noise_freq = float(part.get("noise_freq", 3.0))
            noise_seed = int(part.get("noise_seed", 17))
            for v in bm.verts:
                if flat_bot > 0.0 and v.co.z < 0.0:
                    v.co.z *= (1.0 - max(0.0, min(0.95, flat_bot)))
                if flat_top > 0.0 and v.co.z > 0.0:
                    v.co.z *= (1.0 - max(0.0, min(0.95, flat_top)))
                if abs(pinch_x) > 1e-4:
                    t = max(0.0, min(1.0, (v.co.x / max(1e-4, rad)) * (1.0 if pinch_x > 0 else -1.0)))
                    s = 1.0 - abs(pinch_x) * 0.55 * t
                    v.co.y *= s
                    v.co.z *= s
                if abs(arch_z) > 1e-4:
                    xn = v.co.x / max(1e-4, rad)
                    v.co.z += arch_z * (1.0 - xn * xn)
                if noise_amp > 1e-5:
                    d = _hash_noise_3d(v.co.x * noise_freq, v.co.y * noise_freq, v.co.z * noise_freq, noise_seed)
                    v.co += v.co.normalized() * (d * noise_amp)
            _bake_scale_into_bmesh(bm, scale)

        elif shape == "torus":
            r_maj = float(part.get("major_radius", 0.42))
            r_min = float(part.get("minor_radius", 0.10))
            maj_seg = max(8, int(part.get("major_segments", 24)))
            min_seg = max(6, int(part.get("minor_segments", 12)))
            arc_deg = float(part.get("arc_deg", 360.0))
            closed = arc_deg >= 359.5
            n_rings = maj_seg if closed else maj_seg + 1
            rings: List[List[Any]] = []
            for i in range(n_rings):
                theta = math.radians(arc_deg) * (float(i) / float(maj_seg))
                ct, st = math.cos(theta), math.sin(theta)
                ring: List[Any] = []
                for j in range(min_seg):
                    phi = math.tau * (float(j) / float(min_seg))
                    cp, sp = math.cos(phi), math.sin(phi)
                    rr = r_maj + r_min * cp
                    ring.append(bm.verts.new((rr * ct, r_min * sp, rr * st)))
                rings.append(ring)
            ring_pairs = n_rings if closed else n_rings - 1
            for i in range(ring_pairs):
                r0 = rings[i]
                r1 = rings[(i + 1) % n_rings]
                for j in range(min_seg):
                    j2 = (j + 1) % min_seg
                    bm.faces.new((r0[j], r1[j], r1[j2], r0[j2]))
            if not closed:
                bm.faces.new(list(reversed(rings[0])))
                bm.faces.new(rings[-1])
            _bake_scale_into_bmesh(bm, scale)

        elif shape == "arch":
            r_mid = float(part.get("radius", 0.5))
            thick = float(part.get("thickness", 0.14))
            depth = float(part.get("depth", 0.35))
            arc_deg = max(15.0, min(360.0, float(part.get("arc_deg", 180.0))))
            segs = max(6, int(part.get("segments", 16)))
            r_in = max(0.02, r_mid - thick * 0.5)
            r_out = r_mid + thick * 0.5
            start_a = math.radians(90.0 - arc_deg * 0.5)
            pts_2d: List[Tuple[float, float]] = []
            for i in range(segs + 1):
                a = start_a + math.radians(arc_deg) * (float(i) / float(segs))
                pts_2d.append((math.cos(a) * r_out, math.sin(a) * r_out))
            for i in range(segs, -1, -1):
                a = start_a + math.radians(arc_deg) * (float(i) / float(segs))
                pts_2d.append((math.cos(a) * r_in, math.sin(a) * r_in))
            hy = depth * 0.5
            front_v = [bm.verts.new((px, -hy, pz)) for (px, pz) in pts_2d]
            back_v = [bm.verts.new((px, hy, pz)) for (px, pz) in pts_2d]
            n_p = len(pts_2d)
            for i in range(segs):
                i_out0, i_out1 = i, i + 1
                i_in0, i_in1 = n_p - 1 - i, n_p - 2 - i
                bm.faces.new((front_v[i_out0], front_v[i_out1], front_v[i_in1], front_v[i_in0]))
                bm.faces.new((back_v[i_in0], back_v[i_in1], back_v[i_out1], back_v[i_out0]))
                bm.faces.new((front_v[i_out0], back_v[i_out0], back_v[i_out1], front_v[i_out1]))
                bm.faces.new((front_v[i_in1], back_v[i_in1], back_v[i_in0], front_v[i_in0]))
            bm.faces.new((front_v[0], front_v[n_p - 1], back_v[n_p - 1], back_v[0]))
            bm.faces.new((front_v[segs], back_v[segs], back_v[segs + 1], front_v[segs + 1]))
            bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
            world_dims = _bake_scale_into_bmesh(bm, scale)
            bevel, bevel_seg = resolve_hard_surface_bevel(part, world_dims, default_bevel=0.014, default_segments=1)
            _apply_bevel(bm, bevel, bevel_seg)

        elif shape == "prism":
            profile = part.get("profile")
            depth = float(part.get("depth", 1.0))
            plane = str(part.get("plane") or "xz").lower()
            taper_back = float(part.get("taper_back", 1.0))
            if isinstance(profile, list) and len(profile) >= 3:
                pts = [(float(p[0]), float(p[1])) for p in profile]
            else:
                sides = max(3, int(part.get("sides", 3)))
                rad = float(part.get("radius", 0.5))
                pts = [
                    (
                        math.cos(math.tau * i / sides + math.pi / 2.0) * rad,
                        math.sin(math.tau * i / sides + math.pi / 2.0) * rad,
                    )
                    for i in range(sides)
                ]
            h_d = depth * 0.5
            if plane == "xy":
                f_verts = [bm.verts.new((u, v, -h_d)) for (u, v) in pts]
                b_verts = [bm.verts.new((u * taper_back, v * taper_back, h_d)) for (u, v) in pts]
            else:
                f_verts = [bm.verts.new((u, -h_d, v)) for (u, v) in pts]
                b_verts = [bm.verts.new((u * taper_back, h_d, v * taper_back)) for (u, v) in pts]
            bm.faces.new(f_verts)
            bm.faces.new(list(reversed(b_verts)))
            n_p = len(pts)
            for i in range(n_p):
                j = (i + 1) % n_p
                bm.faces.new((f_verts[i], f_verts[j], b_verts[j], b_verts[i]))
            bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
            world_dims = _bake_scale_into_bmesh(bm, scale)
            bevel, bevel_seg = resolve_hard_surface_bevel(part, world_dims, default_bevel=0.014, default_segments=1)
            _apply_bevel(bm, bevel, bevel_seg)

        elif shape == "tube":
            raw_pts = part.get("points") or [[0.0, 0.0, 0.0], [0.0, 0.0, 1.0]]
            pts_vec = [Vector((float(p[0]), float(p[1]), float(p[2]))) for p in raw_pts]
            sag = float(part.get("sag", 0.0))
            subdiv = int(part.get("subdivisions", 10 if abs(sag) > 1e-4 else 0))
            if len(pts_vec) == 2 and (subdiv > 1 or abs(sag) > 1e-4):
                n_s = max(2, subdiv)
                p0, p1 = pts_vec[0], pts_vec[1]
                pts_vec = []
                for i in range(n_s + 1):
                    t = float(i) / float(n_s)
                    p = p0.lerp(p1, t)
                    p.z -= math.sin(t * math.pi) * sag
                    pts_vec.append(p)
            r0 = float(part.get("radius", 0.04))
            r1 = float(part.get("radius_end", r0))
            segs = max(5, int(part.get("segments", 10)))
            rings = []
            n_pts = len(pts_vec)
            for i, p in enumerate(pts_vec):
                if i == 0:
                    tang = (pts_vec[1] - pts_vec[0]).normalized()
                elif i == n_pts - 1:
                    tang = (pts_vec[-1] - pts_vec[-2]).normalized()
                else:
                    tang = (pts_vec[i + 1] - pts_vec[i - 1]).normalized()
                if tang.length < 1e-6:
                    tang = Vector((0.0, 0.0, 1.0))
                up_ref = (
                    Vector((0.0, 1.0, 0.0))
                    if abs(tang.dot(Vector((0.0, 1.0, 0.0)))) < 0.92
                    else Vector((1.0, 0.0, 0.0))
                )
                binorm = tang.cross(up_ref).normalized()
                norm = binorm.cross(tang).normalized()
                t = float(i) / float(max(1, n_pts - 1))
                rad = r0 + (r1 - r0) * t
                ring = []
                for j in range(segs):
                    ang = math.tau * (float(j) / float(segs))
                    offset = (binorm * math.cos(ang) + norm * math.sin(ang)) * rad
                    ring.append(bm.verts.new(p + offset))
                rings.append(ring)
            for i in range(len(rings) - 1):
                ra, rb = rings[i], rings[i + 1]
                for j in range(segs):
                    j2 = (j + 1) % segs
                    bm.faces.new((ra[j], rb[j], rb[j2], ra[j2]))
            if bool(part.get("cap_ends", True)) and len(rings) >= 2:
                bm.faces.new(list(reversed(rings[0])))
                bm.faces.new(rings[-1])
            bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
            _bake_scale_into_bmesh(bm, scale)

        else:
            bmesh.ops.create_cube(bm, size=1.0)
            _bake_scale_into_bmesh(bm, scale)

        smooth = bool(part.get("smooth", True))
        for f in bm.faces:
            f.smooth = smooth
        bm.to_mesh(me)
        bm.free()
        return me

    mesh_records: List[Dict[str, Any]] = []

    def _register_obj(
        obj_name: str,
        mesh_data: Any,
        loc: Tuple[float, float, float],
        rot_deg: Tuple[float, float, float],
        scale: Tuple[float, float, float],
        parent_gid: Optional[str],
        mat_key: str,
        *,
        secondary_mat_key: Optional[str] = None,
        is_organic: bool = False,
        smooth: bool = True,
        crease_angle_deg: float = HARD_SURFACE_CREASE_ANGLE_DEG,
    ) -> None:
        obj = bpy.data.objects.new(obj_name, mesh_data)
        bpy.context.collection.objects.link(obj)
        if parent_gid and parent_gid in groups_map:
            obj.parent = groups_map[parent_gid]
        obj.location = loc
        obj.rotation_euler = tuple(math.radians(a) for a in rot_deg)
        obj.scale = scale

        g_mats = [glb_materials.get(mat_key, fallback_glb)]
        s_mats = [studio_materials.get(mat_key, fallback_studio)]
        if secondary_mat_key and secondary_mat_key in glb_materials:
            g_mats.append(glb_materials[secondary_mat_key])
            s_mats.append(studio_materials[secondary_mat_key])
        for gm in g_mats:
            obj.data.materials.append(gm)

        if smooth and not is_organic:
            mod_es = obj.modifiers.new("HardSurfaceEdgeSplit", "EDGE_SPLIT")
            mod_es.use_edge_angle = True
            mod_es.split_angle = math.radians(float(crease_angle_deg))
            mod_es.use_edge_sharp = True
            mod_wn = obj.modifiers.new("HardSurfaceWeightedNormal", "WEIGHTED_NORMAL")
            mod_wn.weight = 50
            mod_wn.keep_sharp = True

        mesh_records.append({"obj": obj, "glb_mats": g_mats, "studio_mats": s_mats})

    def _expand_foliage_cluster(part: Dict[str, Any]) -> None:
        pid = str(part["id"])
        parent_gid = str(part["group"]) if part.get("group") else None
        rng = random.Random(int(part.get("seed", 101)))
        count = max(6, int(part.get("count", 42)))
        bounds = [float(v) for v in (part.get("bounds") or [0.85, 0.32, 0.65])]
        rx, ry, rz = bounds[0], bounds[1], bounds[2]
        base_loc = [float(v) for v in (part.get("loc") or [0.0, 0.0, rz])]
        shape_mode = str(part.get("shape_mode") or "canopy").lower()
        leaf_size = part.get("leaf_size") or [0.11, 0.22]
        l_min, l_max = float(leaf_size[0]), float(leaf_size[1])
        aspect = [float(v) for v in (part.get("leaf_aspect") or [1.28, 0.72, 0.85])]
        droop_deg = float(part.get("droop_deg", 20.0))
        tier_mats = [str(m) for m in (part.get("tier_materials") or [str(part.get("material"))])]
        light_bias = [float(v) for v in (part.get("light_bias") or [0.22, -0.35, 0.88])]
        lb_len = math.sqrt(sum(v * v for v in light_bias)) + 1e-6
        lb = [v / lb_len for v in light_bias]

        stem_count = int(part.get("stems", 0))
        stem_mat_id = str(part.get("stem_material") or tier_mats[0])
        for s_i in range(stem_count):
            t_x = (float(s_i) / float(max(1, stem_count - 1)) - 0.5) * 1.4 if stem_count > 1 else 0.0
            p_start = [
                base_loc[0] + t_x * rx * 0.4,
                base_loc[1] + ry * 0.25,
                base_loc[2] + (rz * 0.85 if shape_mode == "drape" else -rz * 0.85),
            ]
            p_mid = [
                base_loc[0] + t_x * rx * 0.75 + rng.uniform(-0.08, 0.08),
                base_loc[1] + ry * 0.05,
                base_loc[2] + rng.uniform(-0.15, 0.15) * rz,
            ]
            p_end = [
                base_loc[0] + t_x * rx * 0.92 + rng.uniform(-0.1, 0.1),
                base_loc[1] - ry * 0.12,
                base_loc[2] + (-rz * 0.92 if shape_mode == "drape" else rz * 0.55),
            ]
            stem_me = _build_primitive_mesh(
                {"shape": "tube", "points": [p_start, p_mid, p_end], "radius": 0.028, "radius_end": 0.012, "segments": 7, "organic": True},
                f"{pid}_stem_{s_i}_Mesh",
                scale=(1.0, 1.0, 1.0),
            )
            _register_obj(
                f"{pid}_stem_{s_i}",
                stem_me,
                (0.0, 0.0, 0.0),
                (0.0, 0.0, 0.0),
                (1.0, 1.0, 1.0),
                parent_gid,
                stem_mat_id,
                is_organic=True,
            )

        pods_meta: List[Tuple[float, float, float, float, float]] = []
        for i in range(count):
            if shape_mode == "drape":
                u = rng.uniform(-1.0, 1.0)
                tendril_wave = 0.55 + 0.45 * math.cos(u * math.pi * 2.5 + float(part.get("seed", 101)) * 0.3)
                v = max(-1.0, min(1.0, 1.0 - (rng.random() ** 1.35) * (0.95 + 0.95 * tendril_wave)))
                lx = u * rx * (0.65 + 0.35 * max(0.0, (v + 1.0) * 0.5))
                lz = v * rz
                ly = rng.uniform(-0.85, 0.65) * ry * (0.55 + 0.45 * max(0.0, (v + 1.0) * 0.5))
            elif shape_mode == "creeping":
                u = rng.uniform(-1.0, 1.0)
                v = 1.0 - (rng.random() ** 1.5) * 1.95
                lx = u * rx
                lz = v * rz
                ly = -abs(rng.uniform(0.0, 0.85)) * ry + (0.25 * ry if v > 0.2 else -0.15 * ry)
            elif shape_mode == "bush":
                ang = rng.uniform(0.0, math.tau)
                rad_f = rng.random() ** 0.55
                lx = math.cos(ang) * rad_f * rx
                ly = math.sin(ang) * rad_f * ry
                dome_h = math.sqrt(max(0.05, 1.0 - rad_f * rad_f * 0.72))
                lz = (rng.uniform(-0.85, 1.0) * dome_h) * rz
            else:
                lobe_idx = i % 4
                lobe_centers = [(-0.48, -0.05, -0.08), (0.0, -0.12, 0.26), (0.50, -0.04, 0.04), (0.12, 0.15, -0.28)]
                lcx, lcy, lcz = lobe_centers[lobe_idx]
                ang = rng.uniform(0.0, math.tau)
                elev = rng.uniform(-0.85, 0.95)
                rad_f = (rng.random() ** 0.58) * 0.62
                lx = (lcx + math.cos(ang) * rad_f) * rx
                ly = (lcy + math.sin(ang) * rad_f * 0.9) * ry
                lz = (lcz + elev * 0.56) * rz

            nx = lx / max(0.05, rx)
            ny = ly / max(0.05, ry)
            nz = lz / max(0.05, rz)
            radial = min(1.0, math.sqrt(nx * nx + ny * ny * 0.6 + nz * nz))
            dir_score = nx * lb[0] + ny * lb[1] + nz * lb[2]
            exposure = max(0.0, min(1.0, 0.44 + 0.36 * dir_score + 0.22 * radial + rng.uniform(-0.12, 0.12)))
            pods_meta.append((lx, ly, lz, exposure, rng.uniform(l_min, l_max)))

        n_tiers = len(tier_mats)
        for idx_p, (lx, ly, lz, exposure, p_rad) in enumerate(pods_meta):
            t_idx = min(n_tiers - 1, max(0, int(exposure * n_tiers)))
            size_boost = 1.22 if t_idx == 0 else (1.06 if t_idx == 1 else 0.92)
            pr = p_rad * size_boost
            leaf_pinch = float(part.get("leaf_pinch", 0.58))
            pod_scale = (pr * 2.0 * aspect[0], pr * 2.0 * aspect[1], pr * 2.0 * aspect[2])
            pod_me = _build_primitive_mesh(
                {
                    "shape": "ellipsoid",
                    "radius": 0.5,
                    "u_segments": 10,
                    "v_segments": 8,
                    "pinch_x": rng.choice([-leaf_pinch, leaf_pinch]),
                    "flatten_bottom": 0.24,
                    "noise_amp": 0.055,
                    "noise_freq": 4.6,
                    "noise_seed": int(part.get("seed", 101)) + idx_p * 13,
                    "organic": True,
                },
                f"{pid}_leaf_{idx_p}_Mesh",
                scale=pod_scale,
            )
            rot_y = (lx / max(0.05, rx)) * droop_deg + rng.uniform(-16.0, 16.0)
            rot_x = rng.uniform(-18.0, 18.0) - (12.0 if shape_mode in {"drape", "creeping"} else 0.0)
            rot_z = rng.uniform(-24.0, 24.0)
            mat_id = tier_mats[t_idx]
            _register_obj(
                f"{pid}_leaf_{idx_p}",
                pod_me,
                (base_loc[0] + lx, base_loc[1] + ly, base_loc[2] + lz),
                (rot_x, rot_y, rot_z),
                (1.0, 1.0, 1.0),
                parent_gid,
                mat_id,
                is_organic=True,
            )

    def _expand_scatter(part: Dict[str, Any]) -> None:
        pid = str(part["id"])
        parent_gid = str(part["group"]) if part.get("group") else None
        rng = random.Random(int(part.get("seed", 404)))
        count = max(1, int(part.get("count", 24)))
        bounds = [float(v) for v in (part.get("bounds") or [1.2, 0.35, 0.12])]
        rx, ry, rz = bounds[0], bounds[1], bounds[2]
        base_loc = [float(v) for v in (part.get("loc") or [0.0, 0.0, 0.04])]
        ground_z = part.get("ground_z")
        items = part.get("items")
        default_mat = str(part.get("material") or (next(iter(glb_materials.keys())) if glb_materials else "fallback"))
        if not isinstance(items, list) or not items:
            items = [{
                "shape": "ellipsoid",
                "material": default_mat,
                "scale_min": [0.06, 0.04, 0.03],
                "scale_max": [0.16, 0.10, 0.07],
                "flatten_bottom": 0.65,
                "noise_amp": 0.06,
            }]
        weights = [max(0.01, float(it.get("weight", 1.0))) for it in items]
        total_w = sum(weights)

        for idx_s in range(count):
            pick = rng.random() * total_w
            acc = 0.0
            chosen = items[-1]
            for it, wt in zip(items, weights):
                acc += wt
                if pick <= acc:
                    chosen = it
                    break

            lx = base_loc[0] + rng.uniform(-rx, rx)
            ly = base_loc[1] + rng.uniform(-ry, ry)
            s_min = [float(v) for v in (chosen.get("scale_min") or [0.05, 0.04, 0.03])]
            s_max = [float(v) for v in (chosen.get("scale_max") or [0.14, 0.09, 0.06])]
            sx = rng.uniform(s_min[0], s_max[0])
            sy = rng.uniform(s_min[1], s_max[1])
            sz = rng.uniform(s_min[2], s_max[2])
            if ground_z is not None:
                lz = float(ground_z) + sz * float(chosen.get("z_lift", 0.35)) + rng.uniform(0.0, max(0.0, rz))
            else:
                lz = base_loc[2] + rng.uniform(-rz, rz)

            rot_min = [float(v) for v in (chosen.get("rot_min") or [-12.0, -25.0, -35.0])]
            rot_max = [float(v) for v in (chosen.get("rot_max") or [12.0, 25.0, 35.0])]
            rot_deg = (
                rng.uniform(rot_min[0], rot_max[0]),
                rng.uniform(rot_min[1], rot_max[1]),
                rng.uniform(rot_min[2], rot_max[2]),
            )

            sub_spec = dict(chosen)
            sub_spec.setdefault("shape", "ellipsoid")
            if "noise_seed" not in sub_spec:
                sub_spec["noise_seed"] = int(part.get("seed", 404)) + idx_s * 17
            sec_key = _resolve_secondary_mat_key(sub_spec)
            sec_idx = 1 if (sec_key and sec_key in glb_materials) else 0
            me = _build_primitive_mesh(sub_spec, f"{pid}_sc_{idx_s}_Mesh", scale=(sx, sy, sz), sec_idx=sec_idx)
            mat_key = str(chosen.get("material") or default_mat)
            _register_obj(
                f"{pid}_sc_{idx_s}",
                me,
                (lx, ly, lz),
                rot_deg,
                (1.0, 1.0, 1.0),
                parent_gid,
                mat_key,
                secondary_mat_key=sec_key if sec_idx == 1 else None,
                is_organic=bool(sub_spec.get("organic", sub_spec["shape"] in {"ellipsoid", "sphere"})),
                smooth=bool(sub_spec.get("smooth", True)),
                crease_angle_deg=float(sub_spec.get("crease_angle_deg", HARD_SURFACE_CREASE_ANGLE_DEG)),
            )

    for raw_part in spec["parts"]:
        for part in expand_part_array(raw_part):
            shape = str(part.get("shape") or "box").lower()
            if shape == "foliage_cluster":
                _expand_foliage_cluster(part)
                continue
            if shape == "scatter":
                _expand_scatter(part)
                continue

            pid = str(part["id"])
            parent_gid = str(part["group"]) if part.get("group") else None
            loc = tuple(float(v) for v in (part.get("loc") or [0.0, 0.0, 0.0]))
            rot_deg = tuple(float(a) for a in (part.get("rot_deg") or [0.0, 0.0, 0.0]))
            scale = tuple(float(v) for v in (part.get("scale") or [1.0, 1.0, 1.0]))
            mat_key = str(part.get("material") or "")
            sec_key = _resolve_secondary_mat_key(part)
            sec_idx = 1 if (sec_key and sec_key in glb_materials) else 0
            me = _build_primitive_mesh(part, f"{pid}_Mesh", scale=scale, sec_idx=sec_idx)
            _register_obj(
                pid,
                me,
                loc,
                rot_deg,
                (1.0, 1.0, 1.0),
                parent_gid,
                mat_key,
                secondary_mat_key=sec_key if sec_idx == 1 else None,
                is_organic=bool(part.get("organic", False)),
                smooth=bool(part.get("smooth", True)),
                crease_angle_deg=float(part.get("crease_angle_deg", HARD_SURFACE_CREASE_ANGLE_DEG)),
            )

    bpy.context.view_layer.update()

    # Compute exact world-space bounding box across all prop meshes
    min_co = Vector((1e9, 1e9, 1e9))
    max_co = Vector((-1e9, -1e9, -1e9))
    for rec in mesh_records:
        obj = rec["obj"]
        mw = obj.matrix_world
        for corner in obj.bound_box:
            wc = mw @ Vector(corner)
            min_co.x = min(min_co.x, wc.x)
            min_co.y = min(min_co.y, wc.y)
            min_co.z = min(min_co.z, wc.z)
            max_co.x = max(max_co.x, wc.x)
            max_co.y = max(max_co.y, wc.y)
            max_co.z = max(max_co.z, wc.z)

    if min_co.x > max_co.x:
        min_co = Vector((-0.5, -0.5, 0.0))
        max_co = Vector((0.5, 0.5, 1.0))

    center = (min_co + max_co) * 0.5
    extents = max_co - min_co
    radius = max(0.25, 0.5 * extents.length)

    return {
        "mesh_records": mesh_records,
        "bbox_min": (float(min_co.x), float(min_co.y), float(min_co.z)),
        "bbox_max": (float(max_co.x), float(max_co.y), float(max_co.z)),
        "center": (float(center.x), float(center.y), float(center.z)),
        "extents": (float(extents.x), float(extents.y), float(extents.z)),
        "radius": float(radius),
    }


def _setup_prop_studio_lookdev(
    center: Tuple[float, float, float],
    extents: Tuple[float, float, float],
    bbox_min: Tuple[float, float, float],
    radius: float,
    *,
    res_x: int,
    res_y: int,
    samples: int,
) -> Tuple[Any, Any]:
    """Configure AgX Cycles CPU 3-point commercial studio lighting & dark charcoal backdrop."""
    import bpy
    from mathutils import Vector

    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = samples
    sc.cycles.use_adaptive_sampling = True
    sc.cycles.adaptive_threshold = 0.04
    sc.cycles.use_denoising = True
    sc.cycles.max_bounces = 3 if samples >= 10 else 2
    sc.cycles.diffuse_bounces = 1
    sc.cycles.glossy_bounces = 2
    sc.cycles.transparent_max_bounces = 1
    sc.render.use_persistent_data = True
    sc.render.film_transparent = False
    sc.render.resolution_x = res_x
    sc.render.resolution_y = res_y
    sc.render.resolution_percentage = 100
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGB"
    sc.render.image_settings.color_depth = "8"
    sc.render.image_settings.compression = 15

    sc.view_settings.view_transform = "AgX"
    try:
        sc.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        pass
    sc.view_settings.exposure = 0.15

    # Dark charcoal backdrop world
    world = bpy.data.worlds.new("PropStudioWorld")
    sc.world = world
    nt = _ensure_node_tree(world)
    nt.nodes.clear()
    w_out = nt.nodes.new("ShaderNodeOutputWorld")
    w_bg = nt.nodes.new("ShaderNodeBackground")
    w_bg.inputs["Color"].default_value = (0.032, 0.036, 0.044, 1.0)
    w_bg.inputs["Strength"].default_value = 0.65
    nt.links.new(w_bg.outputs["Background"], w_out.inputs["Surface"])

    # Dark wet-slate reflective studio floor plinth sitting flush under the prop's lowest Z
    floor_radius = max(3.5, radius * 3.8)
    floor_depth = max(0.04, radius * 0.03)
    floor_z = bbox_min[2] - floor_depth * 0.5 - 0.002
    bpy.ops.mesh.primitive_cylinder_add(
        vertices=64,
        radius=floor_radius,
        depth=floor_depth,
        location=(center[0], center[1], floor_z),
    )
    floor = bpy.context.active_object
    floor.name = "StudioFloor"
    fmat = bpy.data.materials.new("StudioFloorMat")
    fnt = _ensure_node_tree(fmat)
    fnt.nodes.clear()
    fo = fnt.nodes.new("ShaderNodeOutputMaterial")
    fbsdf = fnt.nodes.new("ShaderNodeBsdfPrincipled")
    fbsdf.inputs["Base Color"].default_value = (0.018, 0.022, 0.028, 1.0)
    if "Metallic" in fbsdf.inputs:
        fbsdf.inputs["Metallic"].default_value = 0.15
    if "Roughness" in fbsdf.inputs:
        fbsdf.inputs["Roughness"].default_value = 0.28
    # Subtle wet-slate roughness variation & micro-grain bump for crisp contact shadows and neon bounce
    ftc = fnt.nodes.new("ShaderNodeTexCoord")
    fn_r = fnt.nodes.new("ShaderNodeTexNoise")
    fn_r.inputs["Scale"].default_value = 2.6
    fn_r.inputs["Detail"].default_value = 5.0
    fn_r.inputs["Roughness"].default_value = 0.55
    fmr = fnt.nodes.new("ShaderNodeMapRange")
    fmr.clamp = True
    fmr.inputs["From Min"].default_value = 0.25
    fmr.inputs["From Max"].default_value = 0.75
    fmr.inputs["To Min"].default_value = 0.22
    fmr.inputs["To Max"].default_value = 0.34
    fnt.links.new(ftc.outputs["Object"], fn_r.inputs["Vector"])
    fnt.links.new(fn_r.outputs["Fac"], fmr.inputs["Value"])
    if "Roughness" in fbsdf.inputs:
        fnt.links.new(fmr.outputs["Result"], fbsdf.inputs["Roughness"])
    fn_b = fnt.nodes.new("ShaderNodeTexNoise")
    fn_b.inputs["Scale"].default_value = 18.0
    fn_b.inputs["Detail"].default_value = 6.0
    fbump = fnt.nodes.new("ShaderNodeBump")
    fbump.inputs["Strength"].default_value = 0.035
    fbump.inputs["Distance"].default_value = 0.002
    fnt.links.new(ftc.outputs["Object"], fn_b.inputs["Vector"])
    fnt.links.new(fn_b.outputs["Fac"], fbump.inputs["Height"])
    if "Normal" in fbsdf.inputs:
        fnt.links.new(fbump.outputs["Normal"], fbsdf.inputs["Normal"])
    fnt.links.new(fbsdf.outputs["BSDF"], fo.inputs["Surface"])
    floor.data.materials.append(fmat)

    cx, cy, cz = center
    light_scale = max(1.0, radius / 1.4)
    energy_scale = light_scale * light_scale

    def add_area_light(
        name: str,
        rel_loc: Tuple[float, float, float],
        energy_base: float,
        size_base: float,
        col: Tuple[float, float, float],
    ) -> Any:
        ldata = bpy.data.lights.new(name, type="AREA")
        ldata.energy = energy_base * energy_scale
        ldata.size = size_base * light_scale
        ldata.color = col
        lobj = bpy.data.objects.new(name, ldata)
        bpy.context.collection.objects.link(lobj)
        loc = (cx + rel_loc[0] * light_scale, cy + rel_loc[1] * light_scale, cz + rel_loc[2] * light_scale)
        lobj.location = loc
        direction = Vector(center) - Vector(loc)
        lobj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
        return lobj

    # 3-Point Commercial Studio Lighting scaled cleanly to asset bounding sphere
    add_area_light("StudioKeyLight", (2.4, -2.8, 2.4), 380.0, 2.2, (1.0, 0.95, 0.90))
    add_area_light("StudioFillLight", (-2.6, -2.1, 1.5), 185.0, 2.8, (0.84, 0.92, 1.0))
    add_area_light("StudioRimLight", (0.2, 3.0, 2.2), 340.0, 1.8, (0.88, 0.95, 1.0))

    cam_data = bpy.data.cameras.new("StudioCam")
    cam_data.lens = 50.0
    cam_data.sensor_fit = "VERTICAL"
    cam_data.sensor_height = 24.0
    cam_data.clip_start = max(0.05, radius * 0.01)
    cam_data.clip_end = max(120.0, radius * 40.0)
    cam_obj = bpy.data.objects.new("StudioCam", cam_data)
    bpy.context.collection.objects.link(cam_obj)
    sc.camera = cam_obj
    return sc, cam_obj


def _compute_orbit_distance(
    extents: Tuple[float, float, float],
    radius: float,
    *,
    lens_mm: float = 50.0,
    sensor_h_mm: float = 24.0,
    aspect: float = 4.0 / 3.0,
    elev_deg: float = 16.0,
) -> float:
    """Compute guaranteed zero-clipping perspective orbit distance from asset world bounds."""
    fov_y = 2.0 * math.atan((sensor_h_mm * 0.5) / max(1.0, lens_mm))
    fov_x = 2.0 * math.atan(((sensor_h_mm * aspect) * 0.5) / max(1.0, lens_mm))
    elev_rad = math.radians(elev_deg)

    max_horiz_r = 0.5 * math.hypot(extents[0], extents[1])
    half_z = 0.5 * extents[2]

    dist_x = (max_horiz_r * 1.18) / max(1e-4, math.tan(fov_x * 0.5))
    dist_y = ((half_z * math.cos(elev_rad) + max_horiz_r * math.sin(elev_rad)) * 1.32) / max(
        1e-4, math.tan(fov_y * 0.5)
    )
    return max(dist_x, dist_y, radius * 2.0) + max_horiz_r * 0.30


def _aim_camera(cam_obj: Any, loc: Tuple[float, float, float], target: Tuple[float, float, float]) -> None:
    from mathutils import Vector

    cam_obj.location = loc
    direction = Vector(target) - Vector(loc)
    cam_obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()


def _blender_worker_export_and_render(
    spec_path: Path,
    out_glb: Path,
    work_dir: Path,
    *,
    samples_sheet: int = 12,
    samples_video: int = 6,
) -> Dict[str, Any]:
    """
    Execute inside headless Blender 5.x:
      1. Build exact declarative 3D geometry & Principled BSDF materials from `*.prop.json`.
      2. Export clean asset-only binary glTF 2.0 (`<name>.glb`).
      3. Switch to rich procedural Principled BSDF studio materials, set up AgX 3-point
         charcoal studio lookdev, and render:
           - 8 turnaround angles (0°..315° in 45° steps) at 480x360
           - 72 smooth 360° orbit frames (0°..355° in 5° steps) at 640x480
    """
    import bpy

    t0 = time.monotonic()
    spec = json.loads(spec_path.read_text(encoding="utf-8"))

    bpy.ops.wm.read_factory_settings(use_empty=True)
    built = _build_declarative_prop_in_blender(spec)
    mesh_records = built["mesh_records"]
    center = built["center"]
    extents = built["extents"]
    bbox_min = built["bbox_min"]
    radius = built["radius"]

    # Stage 2: Export pure 3D prop GLB with evaluated hard-surface EdgeSplit/WeightedNormal modifiers
    out_glb.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.export_scene.gltf(
        filepath=str(out_glb),
        export_format="GLB",
        export_apply=True,
        export_normals=True,
    )

    # Switch to procedural studio Principled BSDF materials (including optional multi-material slots)
    for rec in mesh_records:
        obj = rec["obj"]
        for slot_i, s_mat in enumerate(rec["studio_mats"]):
            if slot_i < len(obj.data.materials):
                obj.data.materials[slot_i] = s_mat
            else:
                obj.data.materials.append(s_mat)

    elev_deg = 16.0
    elev_rad = math.radians(elev_deg)
    orbit_dist = _compute_orbit_distance(
        extents,
        radius,
        lens_mm=50.0,
        sensor_h_mm=24.0,
        aspect=float(SHEET_PANEL_W) / float(SHEET_PANEL_H),
        elev_deg=elev_deg,
    )
    horiz_dist = orbit_dist * math.cos(elev_rad)
    vert_off = orbit_dist * math.sin(elev_rad)

    # Stage 3A: 8-angle turnaround panels (480x360 -> 2x4 grid = 1920px wide)
    sc, cam = _setup_prop_studio_lookdev(
        center,
        extents,
        bbox_min,
        radius,
        res_x=SHEET_PANEL_W,
        res_y=SHEET_PANEL_H,
        samples=samples_sheet,
    )

    sheet_dir = work_dir / "sheet"
    sheet_dir.mkdir(parents=True, exist_ok=True)
    sheet_views: List[Dict[str, Any]] = []
    angle_tags = {
        0: "0° FRONT",
        45: "45°",
        90: "90° RIGHT",
        135: "135°",
        180: "180° BACK",
        225: "225°",
        270: "270° LEFT",
        315: "315°",
    }
    for idx, deg in enumerate(range(0, 360, 45)):
        rad = math.radians(float(deg))
        cam_loc = (
            center[0] + math.sin(rad) * horiz_dist,
            center[1] - math.cos(rad) * horiz_dist,
            center[2] + vert_off,
        )
        _aim_camera(cam, cam_loc, center)
        out_p = sheet_dir / f"view_{idx:02d}_{deg:03d}deg.png"
        sc.render.filepath = str(out_p)
        bpy.ops.render.render(write_still=True)
        sheet_views.append({"path": str(out_p), "deg": deg, "label": angle_tags.get(deg, f"{deg}°")})

    # Stage 3B: 72-frame (3s, 24fps) smooth 360° orbit video frames (640x480)
    sc.render.resolution_x = VIDEO_RES_W
    sc.render.resolution_y = VIDEO_RES_H
    sc.cycles.samples = samples_video
    sc.cycles.max_bounces = 1

    vid_dir = work_dir / "video"
    vid_dir.mkdir(parents=True, exist_ok=True)
    video_frames: List[str] = []
    for fi in range(VIDEO_FRAMES):
        deg = (float(fi) / float(VIDEO_FRAMES)) * 360.0
        rad = math.radians(deg)
        cam_loc = (
            center[0] + math.sin(rad) * horiz_dist,
            center[1] - math.cos(rad) * horiz_dist,
            center[2] + vert_off,
        )
        _aim_camera(cam, cam_loc, center)
        out_p = vid_dir / f"raw_{fi:04d}.png"
        sc.render.filepath = str(out_p)
        bpy.ops.render.render(write_still=True)
        video_frames.append(str(out_p))

    meta = {
        "glb_path": str(out_glb),
        "mesh_count": len(mesh_records),
        "bbox_min": list(bbox_min),
        "bbox_max": list(built["bbox_max"]),
        "center": list(center),
        "extents": list(extents),
        "orbit_dist": round(orbit_dist, 4),
        "sheet_views": sheet_views,
        "video_frames": video_frames,
        "render_seconds": round(time.monotonic() - t0, 2),
    }
    (work_dir / "render_meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    return meta


def _assemble_prop_turnaround_and_video(
    prop_id: str,
    meta: Dict[str, Any],
    out_sheet: Path,
    out_video: Path,
    work_dir: Path,
) -> Dict[str, Any]:
    """Assemble 2x4 8-view studio contact sheet PNG (`>= 1600px` wide) & H.264 360° MP4."""
    if Image is None or ImageDraw is None or ImageFont is None:
        raise RuntimeError("Pillow (PIL) is required to assemble turnaround sheet and video.")

    font = ImageFont.load_default()
    res: Dict[str, Any] = {"render_seconds": meta.get("render_seconds", 0.0)}

    # Assemble 2x4 contact sheet (4 * 480 = 1920px wide)
    views = meta.get("sheet_views") or []
    if len(views) == 8:
        cols, rows = 4, 2
        header_h = 44
        sheet_w = cols * SHEET_PANEL_W
        sheet_h = header_h + rows * SHEET_PANEL_H
        canvas = Image.new("RGB", (sheet_w, sheet_h), (20, 24, 32))
        draw = ImageDraw.Draw(canvas)

        draw.rectangle([0, 0, sheet_w, header_h], fill=(16, 20, 28))
        header_text = f"360° STUDIO TURNAROUND  |  {prop_id.upper()}  |  8 VIEWS (0° - 315°, AgX 3-POINT)"
        draw.text((18, 15), header_text, fill=(232, 238, 248), font=font)

        for idx, item in enumerate(views):
            r = idx // cols
            c = idx % cols
            x = c * SHEET_PANEL_W
            y = header_h + r * SHEET_PANEL_H
            with Image.open(item["path"]) as im:
                panel = im.convert("RGB")
                if panel.size != (SHEET_PANEL_W, SHEET_PANEL_H):
                    panel = panel.resize((SHEET_PANEL_W, SHEET_PANEL_H), Image.Resampling.LANCZOS)
                canvas.paste(panel, (x, y))
            # Subtle panel border and angle label pill
            draw.rectangle([x, y, x + SHEET_PANEL_W - 1, y + SHEET_PANEL_H - 1], outline=(38, 44, 56))
            lbl = str(item.get("label") or f"{idx * 45}°")
            badge_w = max(56, len(lbl) * 7 + 16)
            draw.rectangle([x + 8, y + 8, x + 8 + badge_w, y + 28], fill=(14, 18, 26))
            draw.text((x + 15, y + 12), lbl, fill=(236, 242, 250), font=font)

        out_sheet.parent.mkdir(parents=True, exist_ok=True)
        canvas.save(out_sheet)
        res["sheet_path"] = str(out_sheet)
        res["sheet_size"] = [canvas.width, canvas.height]

    # Assemble 72-frame H.264 MP4 video (640x480 @ 24fps)
    raw_frames = meta.get("video_frames") or []
    if len(raw_frames) > 0:
        seq_dir = work_dir / "mp4_frames"
        seq_dir.mkdir(parents=True, exist_ok=True)
        for fi, fpath in enumerate(raw_frames):
            deg = int(round((float(fi) / float(len(raw_frames))) * 360.0)) % 360
            with Image.open(fpath) as im:
                frame = im.convert("RGB")
                if frame.size != (VIDEO_RES_W, VIDEO_RES_H):
                    frame = frame.resize((VIDEO_RES_W, VIDEO_RES_H), Image.Resampling.LANCZOS)
                draw = ImageDraw.Draw(frame)
                draw.rectangle([0, 0, VIDEO_RES_W, 30], fill=(14, 18, 26))
                draw.text(
                    (14, 9),
                    f"{prop_id.upper()}  |  360° STUDIO TURNTABLE  |  {deg:03d}°",
                    fill=(232, 238, 248),
                    font=font,
                )
                frame.save(seq_dir / f"frame_{fi:04d}.png")

        out_video.parent.mkdir(parents=True, exist_ok=True)
        ffmpeg = _find_ffmpeg_executable()
        cmd = [
            ffmpeg,
            "-y",
            "-framerate",
            str(VIDEO_FPS),
            "-i",
            str(seq_dir / "frame_%04d.png"),
            "-c:v",
            "libx264",
            "-preset",
            "fast",
            "-crf",
            "20",
            "-pix_fmt",
            "yuv420p",
            "-movflags",
            "+faststart",
            str(out_video),
        ]
        subprocess.run(cmd, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        res["video_path"] = str(out_video)
        res["video_frames"] = len(raw_frames)
        res["video_bytes"] = int(out_video.stat().st_size)

    return res


def run_blender_3d_glb_and_turntable(
    spec_path: Union[Path, str],
    out_dir: Union[Path, str],
    *,
    blender_bin: Optional[str] = None,
    samples_sheet: int = 12,
    samples_video: int = 6,
) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    """
    Stages 2 & 3 orchestrator: invokes headless Blender 5.x as a subprocess to build the 3D
    prop, export `<out_dir>/<name>.glb`, and render the 8-view studio turnaround PNG and
    72-frame 360° H.264 MP4 video.
    """
    sp = Path(spec_path).resolve()
    od = Path(out_dir).resolve()
    od.mkdir(parents=True, exist_ok=True)
    spec = json.loads(sp.read_text(encoding="utf-8"))
    prop_id = _resolve_prop_id(spec, sp)

    out_glb = od / f"{prop_id}.glb"
    out_sheet = od / f"{prop_id}_360_turnaround_8view.png"
    out_video = od / f"{prop_id}_360_turntable.mp4"

    blender_exec = _find_blender_executable(blender_bin)
    glb_violations: List[str] = []
    tt_violations: List[str] = []

    with tempfile.TemporaryDirectory(prefix="ludus_prop360_") as td:
        work_dir = Path(td)
        cmd = [
            blender_exec,
            "--background",
            "--python",
            str(Path(__file__).resolve()),
            "--",
            "--blender-worker",
            "--spec",
            str(sp),
            "--out-glb",
            str(out_glb),
            "--work-dir",
            str(work_dir),
            "--samples-sheet",
            str(samples_sheet),
            "--samples-video",
            str(samples_video),
        ]
        proc = subprocess.run(cmd, check=False, capture_output=True, text=True)
        if proc.returncode != 0:
            err_tail = (proc.stderr or proc.stdout or "")[-800:]
            glb_violations.append(f"BLENDER_3D_WORKER_NONZERO_EXIT:rc={proc.returncode}")
            tt_violations.append(f"BLENDER_3D_WORKER_NONZERO_EXIT:rc={proc.returncode}")
            return (
                {
                    "stage": "glb_export",
                    "passed": False,
                    "returncode": int(proc.returncode),
                    "glb_file": out_glb.name,
                    "violations": glb_violations,
                    "stderr_tail": err_tail,
                },
                {
                    "stage": "turntable_render",
                    "passed": False,
                    "returncode": int(proc.returncode),
                    "sheet_file": out_sheet.name,
                    "video_file": out_video.name,
                    "violations": tt_violations,
                    "stderr_tail": err_tail,
                },
            )

        meta_path = work_dir / "render_meta.json"
        if not meta_path.is_file():
            glb_violations.append("BLENDER_3D_WORKER_META_MISSING")
            tt_violations.append("BLENDER_3D_WORKER_META_MISSING")
            meta: Dict[str, Any] = {}
        else:
            meta = json.loads(meta_path.read_text(encoding="utf-8"))

        if not out_glb.is_file():
            glb_violations.append(f"GLB_EXPORT_MISSING:{out_glb.name}")

        assembly: Dict[str, Any] = {}
        if meta:
            try:
                assembly = _assemble_prop_turnaround_and_video(prop_id, meta, out_sheet, out_video, work_dir)
            except Exception as exc:
                tt_violations.append(f"TURNTABLE_ASSEMBLY_FAILED:{exc}")

        if not out_sheet.is_file():
            tt_violations.append(f"TURNTABLE_SHEET_MISSING:{out_sheet.name}")
        if not out_video.is_file():
            tt_violations.append(f"TURNTABLE_VIDEO_MISSING:{out_video.name}")

    glb_geom_summary = inspect_glb_geometry(out_glb) if out_glb.is_file() else {}
    glb_stage = {
        "stage": "glb_export",
        "passed": len(glb_violations) == 0,
        "returncode": int(proc.returncode),
        "prop_id": prop_id,
        "glb_file": out_glb.name,
        "glb_bytes": int(out_glb.stat().st_size) if out_glb.is_file() else 0,
        "glb_vertices": int(glb_geom_summary.get("vertices", 0)),
        "glb_faces": int(glb_geom_summary.get("faces", 0)),
        "mesh_count": int(meta.get("mesh_count", 0)) if meta else 0,
        "violations": glb_violations,
    }
    tt_stage = {
        "stage": "turntable_render",
        "passed": len(tt_violations) == 0,
        "returncode": int(proc.returncode),
        "prop_id": prop_id,
        "sheet_file": out_sheet.name,
        "sheet_size": assembly.get("sheet_size"),
        "video_file": out_video.name,
        "video_frames": assembly.get("video_frames", 0),
        "video_bytes": int(out_video.stat().st_size) if out_video.is_file() else 0,
        "render_seconds": meta.get("render_seconds", 0.0) if meta else 0.0,
        "violations": tt_violations,
    }
    return glb_stage, tt_stage


# ---------------------------------------------------------------------------
# Stage 4: Multi-Channel Orthographic PBR Pixel Bake
# ---------------------------------------------------------------------------
def run_blender_pbr_bake(
    spec_path: Union[Path, str],
    out_dir: Union[Path, str],
    *,
    blender_bin: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Invoke `blender_pixel_prop_renderer.py --spec <spec> --out-dir <out_dir>` via headless
    Blender 5.x to produce `<name>_albedo.png`, `<name>_normal.png`, `<name>_emission.png`,
    `<name>_orm.png`, and `<name>_prop.json`.
    """
    sp = Path(spec_path).resolve()
    od = Path(out_dir).resolve()
    od.mkdir(parents=True, exist_ok=True)
    spec = json.loads(sp.read_text(encoding="utf-8"))
    prop_id = _resolve_prop_id(spec, sp)

    blender_exec = _find_blender_executable(blender_bin)
    renderer_script = FOUNDRY_DIR / "blender_pixel_prop_renderer.py"
    cmd = [
        blender_exec,
        "--background",
        "--python",
        str(renderer_script),
        "--",
        "--spec",
        str(sp),
        "--out-dir",
        str(od),
    ]

    proc = subprocess.run(cmd, check=False, capture_output=True, text=True)
    violations: List[str] = []
    if proc.returncode != 0:
        violations.append(f"PBR_BAKE_NONZERO_EXIT:rc={proc.returncode}")

    expected_files = {
        "albedo": od / f"{prop_id}_albedo.png",
        "normal": od / f"{prop_id}_normal.png",
        "emission": od / f"{prop_id}_emission.png",
        "orm": od / f"{prop_id}_orm.png",
        "prop_json": od / f"{prop_id}_prop.json",
    }
    for key, fpath in expected_files.items():
        if not fpath.is_file():
            violations.append(f"PBR_BAKE_OUTPUT_MISSING:{key}:{fpath.name}")

    return {
        "stage": "pbr_bake",
        "passed": len(violations) == 0,
        "returncode": int(proc.returncode),
        "prop_id": prop_id,
        "files": {k: v.name for k, v in expected_files.items()},
        "violations": violations,
        "stderr_tail": (proc.stderr or "")[-800:] if proc.returncode != 0 else "",
    }


# ---------------------------------------------------------------------------
# Stage 5: Automated Output Verification
# ---------------------------------------------------------------------------
def verify_prop_outputs(
    spec: Dict[str, Any],
    out_dir: Union[Path, str],
    *,
    strict_craft: bool = False,
    min_glb_vertices: int = MIN_STRICT_GLB_VERTICES,
    min_glb_faces: int = MIN_STRICT_GLB_FACES,
) -> Dict[str, Any]:
    """
    Audit all Stage 2-4 outputs for a declarative prop/architecture/vehicle asset:
      1. `<name>.glb`: exists, `>= 1024` bytes, starts with `b"glTF"`.
         When `strict_craft=True`, also enforces `SCENE-HARD-SURFACE-CRAFT-01`:
         parsed GLB geometry has `vertices >= min_glb_vertices`, `faces >= min_glb_faces`,
         valid non-degenerate 3D bounds, and exported vertex normals.
      2. `<name>_360_turnaround_8view.png`: exists, `width >= 1200`, non-blank (`std > 8.0`).
      3. `<name>_360_turntable.mp4`: exists, `>= 8192` bytes.
      4. PBR maps (`_albedo.png`, `_normal.png`, `_emission.png`, `_orm.png`) + `_prop.json`:
         - all exist and match `_prop.json` exact `width_px` & `height_px`;
         - albedo non-transparent coverage (`alpha >= 128`) `>= 8%`;
         - normal RGB per-channel spatial variance over opaque foreground `> 1.5`;
         - ORM is 4-channel RGBA.
    """
    if Image is None:
        raise RuntimeError("Pillow (PIL) is required for verify_prop_outputs.")

    od = Path(out_dir).resolve()
    prop_id = _resolve_prop_id(spec)
    violations: List[str] = []

    # 1. GLB check
    glb_path = od / f"{prop_id}.glb"
    glb_info: Dict[str, Any] = {"file": glb_path.name, "exists": glb_path.is_file()}
    glb_geom: Dict[str, Any] = {
        "parsed_ok": False,
        "vertices": 0,
        "faces": 0,
        "mesh_count": 0,
        "primitive_count": 0,
        "has_normals": False,
        "bounds_valid": False,
        "bbox_min": None,
        "bbox_max": None,
        "extents": [0.0, 0.0, 0.0],
        "error": "glb_missing",
    }
    if not glb_path.is_file():
        violations.append(f"GLB_MISSING:{glb_path.name}")
    else:
        size_bytes = int(glb_path.stat().st_size)
        with glb_path.open("rb") as fh:
            magic = fh.read(4)
        glb_info.update({
            "size_bytes": size_bytes,
            "magic_ok": magic == GLB_MAGIC,
            "sha256": _sha256_file(glb_path),
        })
        if size_bytes < MIN_GLB_BYTES:
            violations.append(f"GLB_TOO_SMALL:{glb_path.name}:bytes={size_bytes} < {MIN_GLB_BYTES}")
        if magic != GLB_MAGIC:
            violations.append(f"GLB_INVALID_HEADER:{glb_path.name}:magic={magic!r} != {GLB_MAGIC!r}")
        else:
            glb_geom = inspect_glb_geometry(glb_path)
        glb_info["geometry"] = glb_geom

    # 1B. Stage 5 SCENE-HARD-SURFACE-CRAFT-01 Gate (--strict-craft)
    craft_violations: List[str] = []
    if strict_craft:
        if not glb_geom.get("parsed_ok"):
            craft_violations.append(
                f"{STRICT_CRAFT_GATE_ID}:GLB_PARSE_FAILED:{glb_path.name}:{glb_geom.get('error')}"
            )
        else:
            v_cnt = int(glb_geom.get("vertices", 0))
            f_cnt = int(glb_geom.get("faces", 0))
            if v_cnt < int(min_glb_vertices):
                craft_violations.append(
                    f"{STRICT_CRAFT_GATE_ID}:LOW_VERTEX_COUNT:{glb_path.name}:vertices={v_cnt} < {min_glb_vertices}"
                )
            if f_cnt < int(min_glb_faces):
                craft_violations.append(
                    f"{STRICT_CRAFT_GATE_ID}:LOW_FACE_COUNT:{glb_path.name}:faces={f_cnt} < {min_glb_faces}"
                )
            if not bool(glb_geom.get("bounds_valid")):
                craft_violations.append(
                    f"{STRICT_CRAFT_GATE_ID}:DEGENERATE_BOUNDS:{glb_path.name}:extents={glb_geom.get('extents')}"
                )
            if not bool(glb_geom.get("has_normals")):
                craft_violations.append(
                    f"{STRICT_CRAFT_GATE_ID}:MISSING_NORMALS:{glb_path.name}"
                )
        violations.extend(craft_violations)

    craft_gate: Dict[str, Any] = {
        "gate_id": STRICT_CRAFT_GATE_ID,
        "enforced": bool(strict_craft),
        "status": ("passed" if len(craft_violations) == 0 else "failed") if strict_craft else "skipped",
        "passed": (len(craft_violations) == 0) if strict_craft else True,
        "thresholds": {
            "min_glb_vertices": int(min_glb_vertices),
            "min_glb_faces": int(min_glb_faces),
        },
        "metrics": {
            "glb_vertices": int(glb_geom.get("vertices", 0)),
            "glb_faces": int(glb_geom.get("faces", 0)),
            "mesh_count": int(glb_geom.get("mesh_count", 0)),
            "primitive_count": int(glb_geom.get("primitive_count", 0)),
            "bounds_valid": bool(glb_geom.get("bounds_valid", False)),
            "extents": glb_geom.get("extents", [0.0, 0.0, 0.0]),
            "has_normals": bool(glb_geom.get("has_normals", False)),
            "parsed_ok": bool(glb_geom.get("parsed_ok", False)),
        },
        "violations": craft_violations,
    }

    # 2. 8-view turnaround contact sheet PNG check
    sheet_path = od / f"{prop_id}_360_turnaround_8view.png"
    sheet_info: Dict[str, Any] = {"file": sheet_path.name, "exists": sheet_path.is_file()}
    if not sheet_path.is_file():
        violations.append(f"TURNTABLE_SHEET_MISSING:{sheet_path.name}")
    else:
        try:
            with Image.open(sheet_path) as im:
                rgb = np.asarray(im.convert("RGB"), dtype=np.float32)
            sh, sw = int(rgb.shape[0]), int(rgb.shape[1])
            std_val = float(np.std(rgb))
            sheet_info.update({
                "width": sw,
                "height": sh,
                "pixel_std": round(std_val, 3),
                "sha256": _sha256_file(sheet_path),
            })
            if sw < MIN_TURNTABLE_SHEET_WIDTH:
                violations.append(
                    f"TURNTABLE_SHEET_TOO_NARROW:{sheet_path.name}:width={sw} < {MIN_TURNTABLE_SHEET_WIDTH}"
                )
            if std_val <= MIN_TURNTABLE_SHEET_STD:
                violations.append(
                    f"TURNTABLE_SHEET_BLANK:{sheet_path.name}:std={std_val:.3f} <= {MIN_TURNTABLE_SHEET_STD:.1f}"
                )
        except Exception as exc:
            violations.append(f"TURNTABLE_SHEET_UNREADABLE:{sheet_path.name}:{exc}")

    # 3. 360° turntable MP4 video check
    video_path = od / f"{prop_id}_360_turntable.mp4"
    video_info: Dict[str, Any] = {"file": video_path.name, "exists": video_path.is_file()}
    if not video_path.is_file():
        violations.append(f"TURNTABLE_VIDEO_MISSING:{video_path.name}")
    else:
        v_bytes = int(video_path.stat().st_size)
        video_info.update({
            "size_bytes": v_bytes,
            "sha256": _sha256_file(video_path),
        })
        if v_bytes < MIN_TURNTABLE_VIDEO_BYTES:
            violations.append(
                f"TURNTABLE_VIDEO_TOO_SMALL:{video_path.name}:bytes={v_bytes} < {MIN_TURNTABLE_VIDEO_BYTES}"
            )

    # 4. PBR PNGs + _prop.json manifest check
    prop_json_path = od / f"{prop_id}_prop.json"
    pbr_info: Dict[str, Any] = {"prop_json": prop_json_path.name, "exists": prop_json_path.is_file(), "maps": {}}
    expected_w: Optional[int] = None
    expected_h: Optional[int] = None
    if not prop_json_path.is_file():
        violations.append(f"PROP_MANIFEST_MISSING:{prop_json_path.name}")
    else:
        try:
            prop_meta = json.loads(prop_json_path.read_text(encoding="utf-8"))
            expected_w = int(prop_meta["width_px"])
            expected_h = int(prop_meta["height_px"])
            pbr_info["expected_width"] = expected_w
            pbr_info["expected_height"] = expected_h
            pbr_info["prop_json_sha256"] = _sha256_file(prop_json_path)
            if expected_w <= 0 or expected_h <= 0:
                violations.append(f"PROP_MANIFEST_INVALID_DIMS:{expected_w}x{expected_h}")
        except Exception as exc:
            violations.append(f"PROP_MANIFEST_UNREADABLE:{prop_json_path.name}:{exc}")

    albedo_fg_mask: Optional[np.ndarray] = None
    for map_key in ("albedo", "normal", "emission", "orm"):
        mpath = od / f"{prop_id}_{map_key}.png"
        m_entry: Dict[str, Any] = {"file": mpath.name, "exists": mpath.is_file()}
        pbr_info["maps"][map_key] = m_entry
        if not mpath.is_file():
            violations.append(f"PBR_MAP_MISSING:{map_key}:{mpath.name}")
            continue

        try:
            with Image.open(mpath) as im:
                raw_mode = str(im.mode)
                mw, mh = im.size
                raw_arr = np.asarray(im)
                rgba_arr = np.asarray(im.convert("RGBA"))
        except Exception as exc:
            violations.append(f"PBR_MAP_UNREADABLE:{map_key}:{mpath.name}:{exc}")
            continue

        m_entry.update({
            "width": int(mw),
            "height": int(mh),
            "mode": raw_mode,
            "sha256": _sha256_file(mpath),
        })
        if expected_w is not None and expected_h is not None:
            if int(mw) != expected_w or int(mh) != expected_h:
                violations.append(
                    f"PBR_DIM_MISMATCH:{map_key}:{mw}x{mh} != {expected_w}x{expected_h}"
                )

        if map_key == "albedo":
            fg_mask = rgba_arr[:, :, 3] >= 128
            albedo_fg_mask = fg_mask
            coverage = float(np.mean(fg_mask))
            m_entry["opaque_coverage"] = round(coverage, 4)
            if coverage < MIN_ALBEDO_COVERAGE:
                violations.append(
                    f"PBR_ALBEDO_LOW_COVERAGE:{mpath.name}:coverage={coverage:.4f} < {MIN_ALBEDO_COVERAGE:.2f}"
                )

        elif map_key == "normal":
            nrm_fg = rgba_arr[:, :, 3] >= 128
            if not np.any(nrm_fg) and albedo_fg_mask is not None and albedo_fg_mask.shape == nrm_fg.shape:
                nrm_fg = albedo_fg_mask
            if np.any(nrm_fg):
                fg_rgb = rgba_arr[nrm_fg, :3].astype(np.float32)
                # Spatial per-channel variance catches flat (128,128,255) normal maps accurately
                rgb_var = float(np.mean(np.var(fg_rgb, axis=0)))
            else:
                rgb_var = 0.0
            m_entry["normal_rgb_variance"] = round(rgb_var, 4)
            if rgb_var <= MIN_NORMAL_RGB_VARIANCE:
                violations.append(
                    f"PBR_NORMAL_LOW_VARIANCE:{mpath.name}:var={rgb_var:.4f} <= {MIN_NORMAL_RGB_VARIANCE:.1f}"
                )

        elif map_key == "orm":
            is_rgba = raw_mode == "RGBA" and raw_arr.ndim == 3 and int(raw_arr.shape[2]) == 4
            m_entry["is_rgba_4ch"] = is_rgba
            if not is_rgba:
                violations.append(
                    f"PBR_ORM_NOT_RGBA:{mpath.name}:mode={raw_mode},shape={tuple(raw_arr.shape)}"
                )

    return {
        "stage": "prop_verification",
        "status": "passed" if len(violations) == 0 else "failed",
        "passed": len(violations) == 0,
        "strict_craft": bool(strict_craft),
        "violations": violations,
        "glb": glb_info,
        "hard_surface_craft_gate": craft_gate,
        "gates": {STRICT_CRAFT_GATE_ID: craft_gate},
        "turnaround_sheet": sheet_info,
        "turntable_video": video_info,
        "pbr_maps": pbr_info,
    }


# ---------------------------------------------------------------------------
# Full 5-Stage Pipeline Orchestrator
# ---------------------------------------------------------------------------
def run_pipeline(
    spec_path: Union[Path, str],
    out_dir: Union[Path, str],
    *,
    blender_bin: Optional[str] = None,
    verify_only: bool = False,
    strict_craft: bool = False,
    samples_sheet: int = 12,
    samples_video: int = 6,
) -> Dict[str, Any]:
    """
    Orchestrate the full 5-stage 360° scene/prop/vehicle pipeline (or verify-only audit),
    write `<out_dir>/<name>_pipeline_manifest.json`, and return the structured report dict.
    """
    sp = Path(spec_path).resolve()
    od = Path(out_dir).resolve()
    od.mkdir(parents=True, exist_ok=True)
    spec = json.loads(sp.read_text(encoding="utf-8"))
    prop_id = _resolve_prop_id(spec, sp)

    stages: Dict[str, Any] = {}
    all_violations: List[str] = []

    # Stage 1: Reference Sheet Audit
    ref_res = audit_reference_sheet(spec, sp.parent)
    stages["reference_sheet"] = ref_res
    all_violations.extend(ref_res.get("violations") or [])

    # Stages 2, 3, 4: Headless Blender 3D GLB Export, 360° Studio Turntable & PBR Bake
    if not verify_only:
        glb_res, tt_res = run_blender_3d_glb_and_turntable(
            sp,
            od,
            blender_bin=blender_bin,
            samples_sheet=samples_sheet,
            samples_video=samples_video,
        )
        stages["glb_export"] = glb_res
        all_violations.extend(glb_res.get("violations") or [])

        stages["turntable_render"] = tt_res
        all_violations.extend(tt_res.get("violations") or [])

        pbr_res = run_blender_pbr_bake(sp, od, blender_bin=blender_bin)
        stages["pbr_bake"] = pbr_res
        all_violations.extend(pbr_res.get("violations") or [])

    # Stage 5: Automated Output Verification
    verify_res = verify_prop_outputs(spec, od, strict_craft=strict_craft)
    stages["prop_verification"] = verify_res
    all_violations.extend(verify_res.get("violations") or [])

    passed = all(bool(st.get("passed")) for st in stages.values()) and len(all_violations) == 0
    manifest_path = od / f"{prop_id}_pipeline_manifest.json"

    report: Dict[str, Any] = {
        "schema": PIPELINE_SCHEMA,
        "prop_id": prop_id,
        "name": prop_id,
        "spec_name": sp.name,
        "spec_sha256": _sha256_file(sp),
        "verify_only": bool(verify_only),
        "strict_craft": bool(strict_craft),
        "passed": passed,
        "violation_count": len(all_violations),
        "violations": all_violations,
        "manifest_file": manifest_path.name,
        "stages": stages,
    }

    manifest_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return report


def main(argv: Optional[List[str]] = None) -> int:
    raw_argv = argv if argv is not None else (
        sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else sys.argv[1:]
    )
    ap = argparse.ArgumentParser(
        description="LUDUS-HARNESS v8.6 Universal 5-Stage 360° Scene / Prop / Vehicle Modeling Pipeline"
    )
    ap.add_argument("--spec", required=True, help="Path to declarative ludus.prop_spec.v1 (*.prop.json) spec")
    ap.add_argument("--out-dir", default="", help="Output directory for GLB, turnaround PNG/MP4, PBR maps & manifest")
    ap.add_argument("--blender-bin", default=None, help="Optional explicit path to Blender executable")
    ap.add_argument(
        "--verify-only",
        action="store_true",
        help="Skip Blender rendering and audit existing reference sheet, GLB, turnaround, MP4 & PBR outputs",
    )
    ap.add_argument(
        "--strict-craft",
        action="store_true",
        help="Enforce Stage 5 SCENE-HARD-SURFACE-CRAFT-01 GLB geometry complexity & bounds gate",
    )
    ap.add_argument("--samples-sheet", type=int, default=12, help="Cycles samples for 8-view turnaround sheet")
    ap.add_argument("--samples-video", type=int, default=6, help="Cycles samples for 72-frame 360° video")
    # Internal Blender worker flags
    ap.add_argument("--blender-worker", action="store_true", help=argparse.SUPPRESS)
    ap.add_argument("--out-glb", default="", help=argparse.SUPPRESS)
    ap.add_argument("--work-dir", default="", help=argparse.SUPPRESS)
    args = ap.parse_args(raw_argv)

    if args.blender_worker:
        _blender_worker_export_and_render(
            spec_path=Path(args.spec).resolve(),
            out_glb=Path(args.out_glb).resolve(),
            work_dir=Path(args.work_dir).resolve(),
            samples_sheet=args.samples_sheet,
            samples_video=args.samples_video,
        )
        return 0

    if not args.out_dir:
        ap.error("--out-dir is required unless --blender-worker is specified")

    report = run_pipeline(
        spec_path=args.spec,
        out_dir=args.out_dir,
        blender_bin=args.blender_bin,
        verify_only=bool(args.verify_only),
        strict_craft=bool(args.strict_craft),
        samples_sheet=args.samples_sheet,
        samples_video=args.samples_video,
    )
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
