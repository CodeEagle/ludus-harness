#!/usr/bin/env python3
"""
LUDUS-HARNESS v8.40 — Universal Routes-First World Layout, Layout-Freeze & Binary GLB Stage Gate
(`design_v2/verifiers/hd2d_world_clearance_and_stage_gate.py`, Gate ID: `HD2D-ROUTES-STAGE-01`)

Pure-Python stdlib verifier supporting:
  1. Declarative `world.json` (`floors`, `spots`, optional `barriers`) + `routes.json`
     (positive walkable polylines + negative blocked-segment checks) schema validation.
  2. Multi-elevation over/under-bridge continuous floor height resolution (`sample_layered_floor_height`)
     and polyline route continuity auditing (`audit_route_continuity`).
  3. Blockout -> Clay Greybox -> Textured GLB **Layout Freeze** verification (`verify_layout_unchanged`).
  4. Binary glTF 2.0 (`.glb`) stage inspection (`inspect_glb_stage`):
     - `clay` stage: `materials > 0`, `textures == 0`, `images == 0`
     - `textured` stage: `materials > 0`, `textures > 0`, `images > 0`, `TEXCOORD_0` == `POSITION`
       vertex counts, valid PNG/WebP/JPEG embedded image headers
     - Godot 4 `_Wheel` / `-wheel` auto-VehicleWheel3D suffix trap detection
     - Optional caller-supplied `--require-prefix Prefix:MinCount` manifest checks (100% generic).
"""
from __future__ import annotations

import argparse
import json
import math
import re
import struct
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

WHEEL_SUFFIX_RE = re.compile(r"(?:_wheel|-wheel)$", re.IGNORECASE)
_IMAGE_MAGIC_LABELS = (
    (b"\x89PNG\r\n\x1a\n", "image/png"),
    (b"\xff\xd8\xff", "image/jpeg"),
)


def _detect_image_format(blob: bytes) -> Optional[str]:
    for magic, label in _IMAGE_MAGIC_LABELS:
        if blob.startswith(magic):
            return label
    if len(blob) >= 12 and blob[:4] == b"RIFF" and blob[8:12] == b"WEBP":
        return "image/webp"
    return None


def _is_number(val: Any) -> bool:
    return isinstance(val, (int, float)) and not isinstance(val, bool) and math.isfinite(float(val))


def validate_world_and_routes_schema(
    world: Dict[str, Any],
    routes: Optional[List[Any]] = None,
) -> List[str]:
    """Validate declarative `world.json` and optional `routes.json` payloads."""
    errors: List[str] = []
    if not isinstance(world, dict):
        return ["WORLD_SCHEMA_ERROR: world.json root must be a JSON object."]

    floors = world.get("floors")
    if not isinstance(floors, list) or len(floors) == 0:
        errors.append("WORLD_SCHEMA_ERROR: `floors` must be a non-empty list of floor/ramp records.")
    else:
        for idx, fl in enumerate(floors):
            if not isinstance(fl, dict):
                errors.append(f"WORLD_FLOOR_{idx}: floor entry must be an object.")
                continue
            for key in ("x", "z", "X", "Z", "y"):
                if key not in fl or not _is_number(fl[key]):
                    errors.append(f"WORLD_FLOOR_{idx}: missing or non-numeric `{key}`.")
            if all(k in fl and _is_number(fl[k]) for k in ("x", "z", "X", "Z")):
                if float(fl["x"]) > float(fl["X"]):
                    errors.append(f"WORLD_FLOOR_{idx}: x ({fl['x']}) > X ({fl['X']}).")
                if float(fl["z"]) > float(fl["Z"]):
                    errors.append(f"WORLD_FLOOR_{idx}: z ({fl['z']}) > Z ({fl['Z']}).")
            axis = str(fl.get("axis", "") or "").lower()
            if axis not in ("", "x", "z"):
                errors.append(f"WORLD_FLOOR_{idx}: invalid slope axis `{axis}` (expected '', 'x', or 'z').")
            if axis in ("x", "z") and ("end" not in fl or not _is_number(fl["end"])):
                errors.append(f"WORLD_FLOOR_{idx}: sloped floor with axis='{axis}' requires numeric `end`.")

    spots = world.get("spots", [])
    if spots is not None:
        if not isinstance(spots, list):
            errors.append("WORLD_SCHEMA_ERROR: `spots` must be a list of [name, x, z, y].")
        else:
            for idx, sp in enumerate(spots):
                if (
                    not isinstance(sp, (list, tuple))
                    or len(sp) < 4
                    or not isinstance(sp[0], str)
                    or not all(_is_number(v) for v in sp[1:4])
                ):
                    errors.append(f"WORLD_SPOT_{idx}: expected [name:str, x:num, z:num, y:num].")

    barriers = world.get("barriers", [])
    if barriers is not None:
        if not isinstance(barriers, list):
            errors.append("WORLD_SCHEMA_ERROR: `barriers` must be a list of {x, z, X, Z, y_min?, y_max?}.")
        else:
            for idx, br in enumerate(barriers):
                if not isinstance(br, dict) or not all(k in br and _is_number(br[k]) for k in ("x", "z", "X", "Z")):
                    errors.append(f"WORLD_BARRIER_{idx}: requires numeric x, z, X, Z bounds.")

    if routes is not None:
        if not isinstance(routes, list) or len(routes) == 0:
            errors.append("ROUTES_SCHEMA_ERROR: routes.json must be a non-empty list of polylines.")
        else:
            for r_idx, poly in enumerate(routes):
                if not isinstance(poly, list) or len(poly) < 2:
                    errors.append(f"ROUTE_{r_idx}: polyline must contain at least 2 waypoints.")
                    continue
                for p_idx, pt in enumerate(poly):
                    if not isinstance(pt, (list, tuple)) or len(pt) < 3 or not all(_is_number(v) for v in pt[:3]):
                        errors.append(f"ROUTE_{r_idx}_PT_{p_idx}: waypoint must be [x, z, y] or [x, z, y, bool].")
                    elif len(pt) >= 4 and not isinstance(pt[3], bool):
                        errors.append(f"ROUTE_{r_idx}_PT_{p_idx}: 4th element must be boolean walkable flag.")

    return errors


def _eval_floor_at(fl: Dict[str, Any], x: float, z: float, eps: float = 1e-4) -> Optional[Tuple[float, bool]]:
    x0, z0, x1, z1 = float(fl["x"]), float(fl["z"]), float(fl["X"]), float(fl["Z"])
    if x < x0 - eps or x > x1 + eps or z < z0 - eps or z > z1 + eps:
        return None
    y0 = float(fl["y"])
    axis = str(fl.get("axis", "") or "").lower()
    if axis == "x":
        span = max(1e-6, x1 - x0)
        t = max(0.0, min(1.0, (x - x0) / span))
        return (y0 + (float(fl["end"]) - y0) * t, True)
    if axis == "z":
        span = max(1e-6, z1 - z0)
        t = max(0.0, min(1.0, (z - z0) / span))
        return (y0 + (float(fl["end"]) - y0) * t, True)
    return (y0, False)


def sample_layered_floor_height(
    floors: Sequence[Dict[str, Any]],
    x: float,
    z: float,
    prev_y: Optional[float] = None,
    step_limit: float = 0.36,
) -> Optional[float]:
    """
    Resolve continuous floor height at `(x, z)` when multiple surfaces overlap vertically
    (e.g., an elevated bridge deck passing over a ground-level street underpass).

    When `prev_y` is provided:
      1. Consider candidates within `step_limit` of `prev_y`.
      2. Prioritize sloped ramps (`axis != ""`) within `step_limit` at slab/ramp junctions so
         walking onto stairs/ramps transitions cleanly instead of sticking to the flat slab.
      3. Otherwise return the closest candidate within `step_limit`.
      4. If no candidate is within `step_limit`, return `None` (caller treats as discontinuity).
    When `prev_y` is `None`, return the lowest valid candidate (or ramp if only ramps cover `(x, z)`).
    """
    candidates: List[Tuple[float, bool]] = []
    for fl in floors:
        hit = _eval_floor_at(fl, x, z)
        if hit is not None:
            candidates.append(hit)
    if not candidates:
        return None

    if prev_y is None:
        # Without prior elevation context, return lowest covering surface deterministically.
        candidates.sort(key=lambda item: item[0])
        return candidates[0][0]

    within = [(y, is_ramp, abs(y - prev_y)) for (y, is_ramp) in candidates if abs(y - prev_y) <= step_limit + 1e-6]
    if not within:
        return None

    ramps = [item for item in within if item[1]]
    if ramps:
        ramps.sort(key=lambda item: item[2])
        return ramps[0][0]
    within.sort(key=lambda item: item[2])
    return within[0][0]


def _point_hits_barrier(barriers: Sequence[Dict[str, Any]], x: float, z: float, y: float) -> bool:
    for br in barriers:
        x0, z0, x1, z1 = float(br["x"]), float(br["z"]), float(br["X"]), float(br["Z"])
        if x0 <= x <= x1 and z0 <= z <= z1:
            y_min = float(br.get("y_min", -1e6))
            y_max = float(br.get("y_max", 1e6))
            if y_min <= y <= y_max:
                return True
    return False


def audit_route_continuity(
    world: Dict[str, Any],
    routes: List[List[Sequence[Any]]],
    spacing: float = 0.10,
    max_step: float = 0.36,
    max_route_drift: float = 0.45,
) -> Dict[str, Any]:
    """
    Sample positive & negative polylines in `routes.json` and named `spots` against `world.json`.
    Catches missing ground/bridge decks, vertical cliff discontinuities, elevation drift, and
    unblocked negative (guardrail/parapet) segments.
    """
    schema_errors = validate_world_and_routes_schema(world, routes)
    if schema_errors:
        return {
            "ok": False,
            "samples_checked": 0,
            "spots_checked": 0,
            "issues": schema_errors,
        }

    floors = world.get("floors", [])
    spots = world.get("spots", []) or []
    barriers = world.get("barriers", []) or []
    issues: List[str] = []
    samples_checked = 0
    step_sz = max(0.02, float(spacing))

    for r_idx, poly in enumerate(routes):
        start_x, start_z, start_y = float(poly[0][0]), float(poly[0][1]), float(poly[0][2])
        cur_y = sample_layered_floor_height(floors, start_x, start_z, prev_y=start_y, step_limit=max_route_drift)
        if cur_y is None:
            issues.append(
                f"NO_FLOOR_AT_POINT: route[{r_idx}] start ({start_x:.2f}, {start_z:.2f}, y={start_y:.2f}) has no supporting floor."
            )
            cur_y = start_y

        for seg_idx in range(len(poly) - 1):
            p0 = poly[seg_idx]
            p1 = poly[seg_idx + 1]
            x0, z0, y0 = float(p0[0]), float(p0[1]), float(p0[2])
            x1, z1, y1 = float(p1[0]), float(p1[1]), float(p1[2])
            expect_blocked = (len(p1) >= 4 and p1[3] is False)
            seg_len = math.hypot(x1 - x0, z1 - z0)
            steps = max(1, int(math.ceil(seg_len / step_sz)))

            if expect_blocked:
                blocked_found = False
                probe_y = cur_y
                for s in range(1, steps + 1):
                    t = s / float(steps)
                    sx = x0 + (x1 - x0) * t
                    sz = z0 + (z1 - z0) * t
                    exp_y = y0 + (y1 - y0) * t
                    samples_checked += 1
                    if _point_hits_barrier(barriers, sx, sz, exp_y):
                        blocked_found = True
                        break
                    ny = sample_layered_floor_height(floors, sx, sz, prev_y=probe_y, step_limit=max_step)
                    if ny is None:
                        blocked_found = True
                        break
                    probe_y = ny
                if not blocked_found:
                    issues.append(
                        f"UNBLOCKED_NEGATIVE_SEGMENT: route[{r_idx}] seg[{seg_idx}] ({x0:.2f},{z0:.2f})->({x1:.2f},{z1:.2f}) "
                        f"marked blocked (false) but has continuous flat walkable floor and no barrier."
                    )
                continue

            for s in range(1, steps + 1):
                t = s / float(steps)
                sx = x0 + (x1 - x0) * t
                sz = z0 + (z1 - z0) * t
                exp_y = y0 + (y1 - y0) * t
                samples_checked += 1
                if _point_hits_barrier(barriers, sx, sz, exp_y):
                    issues.append(
                        f"ROUTE_BLOCKED_BY_BARRIER: route[{r_idx}] seg[{seg_idx}] hits barrier at ({sx:.2f}, {sz:.2f}, y={exp_y:.2f})."
                    )
                    break
                ny = sample_layered_floor_height(floors, sx, sz, prev_y=cur_y, step_limit=max_step)
                if ny is None:
                    # Distinguish completely missing floor vs abrupt vertical cliff (> max_step).
                    any_y = sample_layered_floor_height(floors, sx, sz, prev_y=None)
                    if any_y is None:
                        issues.append(
                            f"NO_FLOOR_AT_POINT: route[{r_idx}] seg[{seg_idx}] missing floor at ({sx:.2f}, {sz:.2f}, expected_y={exp_y:.2f})."
                        )
                    else:
                        issues.append(
                            f"ROUTE_STEP_DISCONTINUITY: route[{r_idx}] seg[{seg_idx}] vertical jump at ({sx:.2f}, {sz:.2f}) "
                            f"from y={cur_y:.2f} (nearest={any_y:.2f}, limit={max_step:.2f})."
                        )
                    cur_y = exp_y
                    break
                if abs(ny - exp_y) > max_route_drift:
                    issues.append(
                        f"ROUTE_ELEVATION_DRIFT: route[{r_idx}] seg[{seg_idx}] at ({sx:.2f}, {sz:.2f}) "
                        f"floor y={ny:.2f} drifts from authored route y={exp_y:.2f} (> {max_route_drift:.2f}m)."
                    )
                    cur_y = ny
                    break
                cur_y = ny

    spots_checked = 0
    for sp in spots:
        name, sx, sz, sy = str(sp[0]), float(sp[1]), float(sp[2]), float(sp[3])
        spots_checked += 1
        hy = sample_layered_floor_height(floors, sx, sz, prev_y=sy, step_limit=max_route_drift)
        if hy is None:
            issues.append(
                f"SPOT_NO_FLOOR: spot '{name}' at ({sx:.2f}, {sz:.2f}, y={sy:.2f}) lacks supporting floor within {max_route_drift:.2f}m."
            )

    return {
        "ok": len(issues) == 0,
        "samples_checked": samples_checked,
        "spots_checked": spots_checked,
        "issues": issues,
    }


def verify_layout_unchanged(
    reference_world: Dict[str, Any],
    candidate_world: Dict[str, Any],
    tol: float = 1e-4,
) -> List[str]:
    """Enforce Layout Freeze across Blockout -> Clay -> Textured stages."""
    diffs: List[str] = []
    ref_floors = reference_world.get("floors", []) or []
    cand_floors = candidate_world.get("floors", []) or []
    if len(ref_floors) != len(cand_floors):
        diffs.append(f"LAYOUT_FREEZE_FLOOR_COUNT: baseline has {len(ref_floors)} floors, candidate has {len(cand_floors)}.")
    else:
        for idx, (rf, cf) in enumerate(zip(ref_floors, cand_floors)):
            for key in ("x", "z", "X", "Z", "y"):
                rv, cv = float(rf.get(key, 0.0)), float(cf.get(key, 0.0))
                if abs(rv - cv) > tol:
                    diffs.append(f"LAYOUT_FREEZE_FLOOR_{idx}_{key}: baseline={rv:.4f} vs candidate={cv:.4f}.")
            ra = str(rf.get("axis", "") or "").lower()
            ca = str(cf.get("axis", "") or "").lower()
            if ra != ca:
                diffs.append(f"LAYOUT_FREEZE_FLOOR_{idx}_axis: baseline='{ra}' vs candidate='{ca}'.")
            if ra in ("x", "z"):
                re_v, ce_v = float(rf.get("end", 0.0)), float(cf.get("end", 0.0))
                if abs(re_v - ce_v) > tol:
                    diffs.append(f"LAYOUT_FREEZE_FLOOR_{idx}_end: baseline={re_v:.4f} vs candidate={ce_v:.4f}.")

    ref_spots = reference_world.get("spots", []) or []
    cand_spots = candidate_world.get("spots", []) or []
    if len(ref_spots) != len(cand_spots):
        diffs.append(f"LAYOUT_FREEZE_SPOT_COUNT: baseline has {len(ref_spots)} spots, candidate has {len(cand_spots)}.")
    else:
        for idx, (rs, cs) in enumerate(zip(ref_spots, cand_spots)):
            if str(rs[0]) != str(cs[0]):
                diffs.append(f"LAYOUT_FREEZE_SPOT_{idx}_name: baseline='{rs[0]}' vs candidate='{cs[0]}'.")
            for ax_i, ax_n in enumerate(("x", "z", "y"), start=1):
                if abs(float(rs[ax_i]) - float(cs[ax_i])) > tol:
                    diffs.append(
                        f"LAYOUT_FREEZE_SPOT_{idx}_{ax_n}: baseline={float(rs[ax_i]):.4f} vs candidate={float(cs[ax_i]):.4f}."
                    )
    return diffs


def parse_glb_chunks(glb_path: Path) -> Tuple[Dict[str, Any], bytes]:
    """Parse a binary glTF 2.0 `.glb` file into `(json_dict, bin_bytes)` without external deps."""
    raw = glb_path.read_bytes()
    if len(raw) < 20:
        raise ValueError(f"GLB_TOO_SMALL: {glb_path} is {len(raw)} bytes (< 20).")
    magic, version, total_len = struct.unpack_from("<4sII", raw, 0)
    if magic != b"glTF" or version != 2:
        raise ValueError(f"GLB_INVALID_HEADER: magic={magic!r}, version={version} (expected glTF v2).")
    if total_len > len(raw):
        raise ValueError(f"GLB_TRUNCATED: header declares {total_len} bytes, file has {len(raw)} bytes.")

    offset = 12
    gltf_json: Optional[Dict[str, Any]] = None
    bin_chunk = b""
    while offset + 8 <= total_len:
        chunk_len, chunk_type = struct.unpack_from("<I4s", raw, offset)
        offset += 8
        chunk_data = raw[offset : offset + chunk_len]
        offset += chunk_len
        if chunk_type == b"JSON":
            gltf_json = json.loads(chunk_data.decode("utf-8"))
        elif chunk_type == b"BIN\x00":
            bin_chunk = chunk_data

    if gltf_json is None:
        raise ValueError(f"GLB_MISSING_JSON_CHUNK: {glb_path} contains no JSON chunk.")
    return gltf_json, bin_chunk


def find_glb_wheel_suffix_traps(glb_path: Path) -> List[str]:
    """
    Return any node or mesh names in `glb_path` ending with `_Wheel` / `-wheel`.
    Godot 4's glTF importer automatically converts such nodes into `VehicleWheel3D` nodes,
    causing static cart/watermill wheels to detach or drift under physics.
    """
    try:
        gltf_json, _ = parse_glb_chunks(glb_path)
    except Exception:
        return []
    hits: List[str] = []
    seen = set()
    for section in ("nodes", "meshes"):
        for entry in gltf_json.get(section, []) or []:
            name = str(entry.get("name", "") or "")
            if name and WHEEL_SUFFIX_RE.search(name) and name not in seen:
                seen.add(name)
                hits.append(name)
    return hits


def inspect_glb_stage(
    glb_path: Path,
    stage: str = "textured",
    min_primitives: int = 1,
    min_vertices: int = 4,
    required_prefixes: Optional[Dict[str, int]] = None,
) -> Dict[str, Any]:
    """
    Validate a binary `.glb` against either `clay` (untextured greybox) or `textured` production stage,
    including UV-vs-POSITION vertex parity, embedded image header validation, and `_Wheel` trap detection.
    """
    issues: List[str] = []
    if not glb_path.is_file():
        return {"ok": False, "glb_path": str(glb_path), "stage": stage, "issues": [f"GLB_NOT_FOUND: {glb_path}"]}

    try:
        gltf, bin_chunk = parse_glb_chunks(glb_path)
    except Exception as exc:
        return {"ok": False, "glb_path": str(glb_path), "stage": stage, "issues": [str(exc)]}

    meshes = gltf.get("meshes", []) or []
    nodes = gltf.get("nodes", []) or []
    materials = gltf.get("materials", []) or []
    textures = gltf.get("textures", []) or []
    images = gltf.get("images", []) or []
    accessors = gltf.get("accessors", []) or []
    buffer_views = gltf.get("bufferViews", []) or []

    prim_count = 0
    total_vertices = 0
    uv_mismatch_primitives: List[str] = []
    missing_uv_primitives: List[str] = []

    for m_idx, mesh in enumerate(meshes):
        m_name = str(mesh.get("name", f"mesh_{m_idx}"))
        for p_idx, prim in enumerate(mesh.get("primitives", []) or []):
            prim_count += 1
            attrs = prim.get("attributes", {}) or {}
            pos_idx = attrs.get("POSITION")
            pos_cnt = int(accessors[pos_idx].get("count", 0)) if isinstance(pos_idx, int) and pos_idx < len(accessors) else 0
            total_vertices += pos_cnt
            uv_keys = [k for k in attrs.keys() if k.startswith("TEXCOORD_")]
            if stage == "textured":
                if not uv_keys:
                    missing_uv_primitives.append(f"{m_name}[{p_idx}]")
                else:
                    for uk in uv_keys:
                        u_idx = attrs[uk]
                        u_cnt = int(accessors[u_idx].get("count", 0)) if isinstance(u_idx, int) and u_idx < len(accessors) else -1
                        if u_cnt != pos_cnt:
                            uv_mismatch_primitives.append(f"{m_name}[{p_idx}]:{uk}({u_cnt}!={pos_cnt})")

    wheel_suffix_nodes = find_glb_wheel_suffix_traps(glb_path)
    if wheel_suffix_nodes:
        issues.append(
            "GLB_GODOT_WHEEL_SUFFIX_TRAP: node/mesh names ending in `_Wheel`/`-wheel` ("
            + ", ".join(wheel_suffix_nodes[:8])
            + ") are auto-converted to `VehicleWheel3D` by Godot 4; rename suffix (e.g. `_WheelRim`)."
        )

    if prim_count < min_primitives:
        issues.append(f"GLB_LOW_PRIMITIVES: {prim_count} primitives < minimum {min_primitives}.")
    if total_vertices < min_vertices:
        issues.append(f"GLB_LOW_VERTICES: {total_vertices} vertices < minimum {min_vertices}.")
    if len(materials) == 0:
        issues.append("GLB_NO_MATERIALS: expected >= 1 material in GLB.")

    invalid_images: List[str] = []
    if stage == "clay":
        if len(textures) != 0 or len(images) != 0:
            issues.append(
                f"GLB_CLAY_STAGE_HAS_TEXTURES: clay greybox stage must be untextured (found textures={len(textures)}, images={len(images)})."
            )
    elif stage == "textured":
        if len(textures) == 0 or len(images) == 0:
            issues.append(
                f"GLB_TEXTURED_STAGE_MISSING_TEXTURES: textured stage requires textures & images (found textures={len(textures)}, images={len(images)})."
            )
        if missing_uv_primitives:
            issues.append("GLB_MISSING_TEXCOORD: primitives lack TEXCOORD_0: " + ", ".join(missing_uv_primitives[:6]))
        if uv_mismatch_primitives:
            issues.append("GLB_TEXCOORD_MISMATCH: " + ", ".join(uv_mismatch_primitives[:6]))
        for img_idx, img in enumerate(images):
            bv_idx = img.get("bufferView")
            if isinstance(bv_idx, int):
                if bv_idx < 0 or bv_idx >= len(buffer_views):
                    invalid_images.append(f"image[{img_idx}]:bad_bufferView({bv_idx})")
                    continue
                bv = buffer_views[bv_idx]
                b_off = int(bv.get("byteOffset", 0))
                b_len = int(bv.get("byteLength", 0))
                if b_off < 0 or b_len <= 0 or b_off + b_len > len(bin_chunk):
                    invalid_images.append(f"image[{img_idx}]:oob_bufferView({b_off}+{b_len}>{len(bin_chunk)})")
                    continue
                fmt = _detect_image_format(bin_chunk[b_off : b_off + min(b_len, 16)])
                if fmt is None:
                    invalid_images.append(f"image[{img_idx}]:unknown_magic")
            elif not img.get("uri"):
                invalid_images.append(f"image[{img_idx}]:no_bufferView_or_uri")
        if invalid_images:
            issues.append("GLB_INVALID_EMBEDDED_IMAGES: " + ", ".join(invalid_images[:6]))
    else:
        issues.append(f"GLB_UNKNOWN_STAGE: unsupported stage '{stage}' (expected 'clay' or 'textured').")

    prefix_counts: Dict[str, int] = {}
    if required_prefixes:
        node_names = [str(n.get("name", "") or "") for n in nodes]
        mesh_names = [str(m.get("name", "") or "") for m in meshes]
        all_names = node_names + mesh_names
        for pref, min_cnt in required_prefixes.items():
            matched = len({nm for nm in all_names if nm.startswith(pref)})
            prefix_counts[pref] = matched
            if matched < min_cnt:
                issues.append(f"GLB_PREFIX_COUNT_SHORTFALL: prefix '{pref}' matched {matched} < required {min_cnt}.")

    return {
        "ok": len(issues) == 0,
        "glb_path": str(glb_path),
        "stage": stage,
        "meshes_count": len(meshes),
        "primitives_count": prim_count,
        "vertices_count": total_vertices,
        "materials_count": len(materials),
        "textures_count": len(textures),
        "images_count": len(images),
        "uv_mismatch_primitives": uv_mismatch_primitives,
        "wheel_suffix_nodes": wheel_suffix_nodes,
        "prefix_counts": prefix_counts,
        "issues": issues,
    }


def _parse_required_prefixes(raw: Optional[str]) -> Dict[str, int]:
    out: Dict[str, int] = {}
    if not raw:
        return out
    for token in raw.split(","):
        tok = token.strip()
        if not tok:
            continue
        if ":" in tok:
            pref, cnt_s = tok.rsplit(":", 1)
            out[pref.strip()] = int(cnt_s.strip())
        else:
            out[tok] = 1
    return out


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        prog="ludus world-check",
        description="LUDUS-HARNESS v8.40 Routes-First World Continuity, Layout-Freeze & Binary GLB Stage Gate",
    )
    ap.add_argument("--world", type=Path, help="Path to declarative world.json (`floors`, `spots`, optional `barriers`).")
    ap.add_argument("--routes", type=Path, help="Path to routes.json (list of positive/negative polylines).")
    ap.add_argument("--freeze-against", type=Path, help="Baseline blockout world.json to enforce Layout Freeze against.")
    ap.add_argument("--spacing", type=float, default=0.10, help="Polyline sampling step in meters (default: 0.10).")
    ap.add_argument("--max-step", type=float, default=0.36, help="Maximum climbable vertical step in meters (default: 0.36).")
    ap.add_argument("--glb", type=Path, help="Binary .glb file to inspect for stage parity & Godot _Wheel traps.")
    ap.add_argument("--stage", choices=("clay", "textured"), default="textured", help="Target GLB stage (default: textured).")
    ap.add_argument("--min-primitives", type=int, default=1)
    ap.add_argument("--min-vertices", type=int, default=4)
    ap.add_argument("--require-prefix", default="", help="Optional generic prefix quotas, e.g. 'Bridge_:1,House_:2'.")
    ap.add_argument("--json", action="store_true", help="Emit JSON output (always structured JSON).")
    args = ap.parse_args(list(argv) if argv is not None else None)

    if not args.world and not args.glb:
        ap.error("Provide at least --world or --glb.")

    report: Dict[str, Any] = {"ok": True, "issues": []}

    world_data: Optional[Dict[str, Any]] = None
    if args.world:
        world_data = json.loads(args.world.read_text(encoding="utf-8"))
        if args.routes:
            routes_data = json.loads(args.routes.read_text(encoding="utf-8"))
            route_res = audit_route_continuity(world_data, routes_data, spacing=args.spacing, max_step=args.max_step)
            report["route_audit"] = route_res
            if not route_res["ok"]:
                report["ok"] = False
                report["issues"].extend(route_res["issues"])
        else:
            schema_errs = validate_world_and_routes_schema(world_data, None)
            report["world_schema_errors"] = schema_errs
            if schema_errs:
                report["ok"] = False
                report["issues"].extend(schema_errs)

        if args.freeze_against:
            ref_world = json.loads(args.freeze_against.read_text(encoding="utf-8"))
            freeze_diffs = verify_layout_unchanged(ref_world, world_data)
            report["layout_freeze_diffs"] = freeze_diffs
            if freeze_diffs:
                report["ok"] = False
                report["issues"].extend(freeze_diffs)

    if args.glb:
        req_pref = _parse_required_prefixes(args.require_prefix)
        glb_res = inspect_glb_stage(
            args.glb,
            stage=args.stage,
            min_primitives=args.min_primitives,
            min_vertices=args.min_vertices,
            required_prefixes=req_pref or None,
        )
        report["glb_audit"] = glb_res
        if not glb_res["ok"]:
            report["ok"] = False
            report["issues"].extend(glb_res["issues"])

    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
