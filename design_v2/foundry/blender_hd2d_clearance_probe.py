#!/usr/bin/env python3
"""
LUDUS-HARNESS v8.40 — Headless Blender 5-Point Capsule Headroom, Ground-Support & Overhang Probe
(`design_v2/foundry/blender_hd2d_clearance_probe.py`, Gate ID: `HD2D-CLEARANCE-5RAY-01`)

Run headless inside Blender 4.x / 5.x:
  blender -b scene.blend --python-exit-code 1 \
    -P design_v2/foundry/blender_hd2d_clearance_probe.py -- \
    --world world.json --routes routes.json \
    --height 1.86 --radius 0.25 --spacing 0.10 --step 0.22 [--json-out report.json]

What it checks on every visible scene mesh before `.glb` export:
  1. Downward ground-support ray at every route sample & named spot: catches missing bridge decks,
     gaps between ramp & plaza, or misaligned elevation slabs.
  2. 5-point upward capsule headroom probe (`center` + 4 cardinal `±radius` offsets from
     `foot + step` to `foot + height`): catches low bridge archways, protruding eaves, shop signs,
     overhanging terrace snow/moss lips, and dense foliage branches that would clip the player.
  3. Maps Godot right-handed Y-up `(x, y, z)` to Blender Z-up `(x, -z, y)` by default (`--coord-mode godot_xz`).
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple


def _parse_args(argv: Sequence[str]) -> argparse.Namespace:
    ap = argparse.ArgumentParser(
        prog="blender_hd2d_clearance_probe.py",
        description="LUDUS-HARNESS v8.40 Headless Blender 5-Point Capsule Clearance & Ground-Support Probe",
    )
    ap.add_argument("--world", required=True, type=Path, help="Path to world.json (`floors`, `spots`).")
    ap.add_argument("--routes", required=True, type=Path, help="Path to routes.json (polylines).")
    ap.add_argument("--height", type=float, default=1.86, help="Actor capsule headroom height in meters (default: 1.86).")
    ap.add_argument("--radius", type=float, default=0.25, help="Actor capsule horizontal radius in meters (default: 0.25).")
    ap.add_argument("--spacing", type=float, default=0.10, help="Polyline sample interval in meters (default: 0.10).")
    ap.add_argument("--step", type=float, default=0.22, help="Step-up tolerance above ground before headroom rays start (default: 0.22).")
    ap.add_argument("--max-ground-drop", type=float, default=0.45, help="Max vertical drop below expected route y before flagging missing ground.")
    ap.add_argument(
        "--coord-mode",
        choices=("godot_xz", "blender_xy"),
        default="godot_xz",
        help="Coordinate mapping: godot_xz maps (x,z,y)->(x,-z,y) in Blender; blender_xy uses (x,z,y)->(x,z,y).",
    )
    ap.add_argument(
        "--ignore-prefix",
        action="append",
        default=[],
        help="Mesh object name prefix to ignore during headroom checks (e.g. cutaway-only props). Repeatable.",
    )
    ap.add_argument("--json-out", type=Path, default=None, help="Optional output JSON report path.")
    return ap.parse_args(list(argv))


def map_world_to_blender(x: float, z: float, y: float, coord_mode: str) -> Tuple[float, float, float]:
    """Map declarative route `(x, z, y_up)` into Blender world `(bx, by, bz_up)`."""
    if coord_mode == "blender_xy":
        return (x, z, y)
    return (x, -z, y)


def collect_probe_points(
    world: Dict[str, Any],
    routes: List[List[Sequence[Any]]],
    spacing: float,
) -> List[Dict[str, Any]]:
    """Expand positive `routes.json` segments and `world.json` `spots` into deterministic probe points."""
    pts: List[Dict[str, Any]] = []
    step_sz = max(0.02, float(spacing))

    for r_idx, poly in enumerate(routes):
        for seg_idx in range(len(poly) - 1):
            p0 = poly[seg_idx]
            p1 = poly[seg_idx + 1]
            if len(p1) >= 4 and p1[3] is False:
                continue
            x0, z0, y0 = float(p0[0]), float(p0[1]), float(p0[2])
            x1, z1, y1 = float(p1[0]), float(p1[1]), float(p1[2])
            seg_len = math.hypot(x1 - x0, z1 - z0)
            steps = max(1, int(math.ceil(seg_len / step_sz)))
            start_s = 0 if seg_idx == 0 else 1
            for s in range(start_s, steps + 1):
                t = s / float(steps)
                pts.append(
                    {
                        "label": f"route[{r_idx}].seg[{seg_idx}]#{s}",
                        "x": x0 + (x1 - x0) * t,
                        "z": z0 + (z1 - z0) * t,
                        "y": y0 + (y1 - y0) * t,
                    }
                )

    for sp in world.get("spots", []) or []:
        pts.append(
            {
                "label": f"spot:{sp[0]}",
                "x": float(sp[1]),
                "z": float(sp[2]),
                "y": float(sp[3]),
            }
        )
    return pts


def _run_blender_probe(args: argparse.Namespace) -> Dict[str, Any]:
    import bpy  # type: ignore
    from mathutils import Vector  # type: ignore
    from mathutils.bvhtree import BVHTree  # type: ignore

    world = json.loads(args.world.read_text(encoding="utf-8"))
    routes = json.loads(args.routes.read_text(encoding="utf-8"))
    probe_pts = collect_probe_points(world, routes, args.spacing)

    depsgraph = bpy.context.evaluated_depsgraph_get()
    ignore_prefixes = tuple(args.ignore_prefix or [])
    bvh_entries: List[Tuple[str, Any, Any, Any]] = []

    for obj in bpy.context.view_layer.objects:
        if obj.type != "MESH" or not obj.visible_get():
            continue
        if ignore_prefixes and obj.name.startswith(ignore_prefixes):
            continue
        eval_obj = obj.evaluated_get(depsgraph)
        mesh = eval_obj.to_mesh()
        try:
            if len(mesh.polygons) == 0:
                continue
            bvh = BVHTree.FromObject(eval_obj, depsgraph)
            mat_w = eval_obj.matrix_world.copy()
            mat_inv = mat_w.inverted_safe()
            bvh_entries.append((obj.name, bvh, mat_w, mat_inv))
        finally:
            eval_obj.to_mesh_clear()

    def raycast_all(origin_w: Vector, dir_w: Vector, max_dist: float) -> Optional[Tuple[float, str, Vector]]:
        best_dist: Optional[float] = None
        best_name = ""
        best_loc: Optional[Vector] = None
        for name, bvh, mat_w, mat_inv in bvh_entries:
            o_local = mat_inv @ origin_w
            d_local = (mat_inv.to_3x3() @ dir_w)
            scale_len = d_local.length
            if scale_len < 1e-8:
                continue
            d_local_n = d_local / scale_len
            hit_loc, _hit_norm, _hit_idx, hit_dist = bvh.ray_cast(o_local, d_local_n, max_dist * scale_len)
            if hit_loc is not None and hit_dist is not None:
                world_loc = mat_w @ hit_loc
                w_dist = (world_loc - origin_w).length
                if w_dist <= max_dist + 1e-4 and (best_dist is None or w_dist < best_dist):
                    best_dist = w_dist
                    best_name = name
                    best_loc = world_loc
        if best_dist is None or best_loc is None:
            return None
        return (best_dist, best_name, best_loc)

    down_dir = Vector((0.0, 0.0, -1.0))
    up_dir = Vector((0.0, 0.0, 1.0))
    r = float(args.radius)
    cardinal_offsets = (
        ("center", 0.0, 0.0),
        ("+x", r, 0.0),
        ("-x", -r, 0.0),
        ("+y", 0.0, r),
        ("-y", 0.0, -r),
    )
    head_span = max(0.05, float(args.height) - float(args.step))

    missing_ground: List[Dict[str, Any]] = []
    headroom_hits: List[Dict[str, Any]] = []

    for pt in probe_pts:
        bx, by, bz = map_world_to_blender(pt["x"], pt["z"], pt["y"], args.coord_mode)
        ground_origin = Vector((bx, by, bz + 0.50))
        g_hit = raycast_all(ground_origin, down_dir, 1.15)
        if g_hit is None:
            missing_ground.append({"label": pt["label"], "world": [pt["x"], pt["z"], pt["y"]], "reason": "no_mesh_below"})
            continue
        foot_z = g_hit[2].z
        if abs(foot_z - bz) > float(args.max_ground_drop):
            missing_ground.append(
                {
                    "label": pt["label"],
                    "world": [pt["x"], pt["z"], pt["y"]],
                    "reason": "ground_elevation_mismatch",
                    "hit_z": round(foot_z, 3),
                    "expected_y": round(bz, 3),
                    "hit_object": g_hit[1],
                }
            )
            continue

        start_z = foot_z + float(args.step)
        for off_tag, ox, oy in cardinal_offsets:
            ray_o = Vector((bx + ox, by + oy, start_z))
            h_hit = raycast_all(ray_o, up_dir, head_span)
            if h_hit is not None:
                clearance_h = float(args.step) + h_hit[0]
                headroom_hits.append(
                    {
                        "label": pt["label"],
                        "ray": off_tag,
                        "world": [round(pt["x"], 3), round(pt["z"], 3), round(pt["y"], 3)],
                        "hit_object": h_hit[1],
                        "clearance_m": round(clearance_h, 3),
                        "required_m": round(float(args.height), 3),
                    }
                )
                break

    ok = len(missing_ground) == 0 and len(headroom_hits) == 0
    return {
        "ok": ok,
        "meshes_indexed": len(bvh_entries),
        "points_probed": len(probe_pts),
        "missing_ground_count": len(missing_ground),
        "headroom_collision_count": len(headroom_hits),
        "missing_ground": missing_ground[:50],
        "headroom_collisions": headroom_hits[:50],
    }


def main(argv: Optional[Sequence[str]] = None) -> int:
    raw_argv = list(sys.argv[1:] if argv is None else argv)
    if "--" in raw_argv:
        raw_argv = raw_argv[raw_argv.index("--") + 1 :]
    args = _parse_args(raw_argv)

    try:
        import bpy  # noqa: F401
    except ImportError:
        print(
            "ERROR: blender_hd2d_clearance_probe.py requires Blender's embedded Python (`bpy`).\n"
            "Run via: blender -b scene.blend --python-exit-code 1 -P design_v2/foundry/blender_hd2d_clearance_probe.py -- --world world.json --routes routes.json",
            file=sys.stderr,
        )
        return 2

    report = _run_blender_probe(args)
    payload = json.dumps(report, indent=2, ensure_ascii=False)
    if args.json_out:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(payload + "\n", encoding="utf-8")
    print(payload)
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
