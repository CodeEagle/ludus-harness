#!/usr/bin/env python3
"""
LUDUS-HARNESS v8.1 — Universal Declarative Multi-Outfit Garment Layer Builder
(`foundry/mesh/garment_layers.py`)

100% declarative & game-agnostic garment geometry builder driven by `spec["garments"]`
and toggled per-outfit via `spec["outfits"][oid]["slots"]`.

Supports lofted 3D shells (`loft_shell`) and articulated sub-parts (`parts`) weighted
deterministically to declared armature bones (including 2-bone secondary spring chains
for chest/shoulder-hung flowing coats!).
"""
from __future__ import annotations

import math
from typing import Any, Dict, List, Optional, Sequence, Tuple

from .continuous_body_mesher import (
    _apply_smooth_shading,
    _create_attachment_mesh,
    bind_mesh_rigid_to_bone,
    bind_mesh_to_armature_capsule_weights,
)


def _build_loft_shell_mesh(
    name: str,
    rings: Sequence[Dict[str, Any]],
    rig: Any,
    *,
    segments: int = 16,
    cap_top: bool = True,
    cap_bottom: bool = True,
    open_front_angle_deg: float = 0.0,
    solidify_thickness: float = 0.0,
) -> Any:
    """
    Loft a smooth 3D garment shell across ordered cross-sectional rings.
    Each ring specifies:
      - `bone` (optional reference bone whose rest position is added to `offset`, or absolute `pos`)
      - `offset` or `pos`: `[x, y, z]`
      - `rx`, `ry`: half-extents in X (front-back) and Y (left-right depth)
      - `x_back_scale` (optional): asymmetrical rear flare for split-tail coats
      - `x_front_scale` (optional): asymmetrical front drape
    If `open_front_angle_deg > 0`, leaves an open front lapel gap facing `+X`.
    """
    import bpy
    import bmesh

    bm = bmesh.new()
    is_open = open_front_angle_deg > 1.0
    if is_open:
        half_gap = math.radians(open_front_angle_deg * 0.5)
        angles = [
            half_gap + (math.tau - 2.0 * half_gap) * (float(i) / float(segments))
            for i in range(segments + 1)
        ]
    else:
        angles = [math.tau * (float(i) / float(segments)) for i in range(segments)]

    ring_verts: List[List[Any]] = []
    for rdef in rings:
        if "pos" in rdef:
            cx, cy, cz = [float(v) for v in rdef["pos"]]
        else:
            bid = str(rdef.get("bone") or rig.root_id)
            bx, by, bz = rig.world_rest_pos.get(bid, (0.0, 0.0, 0.0))
            off = rdef.get("offset") or [0.0, 0.0, 0.0]
            cx, cy, cz = bx + float(off[0]), by + float(off[1]), bz + float(off[2])

        rx = float(rdef.get("rx", 0.12))
        ry = float(rdef.get("ry", 0.14))
        back_sc = float(rdef.get("x_back_scale", 1.0))
        front_sc = float(rdef.get("x_front_scale", 1.0))
        z_drop_back = float(rdef.get("z_drop_back", 0.0))

        row = []
        for ang in angles:
            ca = math.cos(ang)
            sa = math.sin(ang)
            eff_rx = rx * (front_sc if ca >= 0.0 else back_sc)
            vx = cx + eff_rx * ca
            vy = cy + ry * sa
            vz = cz + (z_drop_back * (-ca) if ca < 0.0 else 0.0)
            row.append(bm.verts.new((vx, vy, vz)))
        ring_verts.append(row)

    n_rings = len(ring_verts)
    n_pts = len(angles)
    for ri in range(n_rings - 1):
        r0 = ring_verts[ri]
        r1 = ring_verts[ri + 1]
        if is_open:
            for j in range(n_pts - 1):
                bm.faces.new((r0[j], r0[j + 1], r1[j + 1], r1[j]))
        else:
            for j in range(n_pts):
                jn = (j + 1) % n_pts
                bm.faces.new((r0[j], r0[jn], r1[jn], r1[j]))

    if not is_open:
        if cap_bottom and n_pts >= 3:
            bm.faces.new(list(reversed(ring_verts[0])))
        if cap_top and n_pts >= 3:
            bm.faces.new(ring_verts[-1])

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f in bm.faces:
        f.smooth = True

    raw_mesh = bpy.data.meshes.new(f"{name}_RawMesh")
    bm.to_mesh(raw_mesh)
    bm.free()

    if solidify_thickness > 1e-4:
        tmp_obj = bpy.data.objects.new(f"{name}_Tmp", raw_mesh)
        bpy.context.collection.objects.link(tmp_obj)
        sol = tmp_obj.modifiers.new(name="Solidify", type="SOLIDIFY")
        sol.thickness = solidify_thickness
        sol.offset = 0.0
        bpy.context.view_layer.update()
        depsgraph = bpy.context.evaluated_depsgraph_get()
        eval_obj = tmp_obj.evaluated_get(depsgraph)
        final_mesh = bpy.data.meshes.new_from_object(eval_obj)
        final_mesh.name = f"{name}_Mesh"
        _apply_smooth_shading(final_mesh)
        bpy.data.objects.remove(tmp_obj, do_unlink=True)
        bpy.data.meshes.remove(raw_mesh, do_unlink=True)
        return final_mesh

    raw_mesh.name = f"{name}_Mesh"
    return raw_mesh


def build_garment_layers(
    spec: Dict[str, Any],
    rig: Any,
) -> List[Dict[str, Any]]:
    """
    Build all declarative outfit garment shells from `spec["garments"]`.
    Each garment belongs to a `slot` (e.g. `torso_outer`, `legs`, `boots`, `accessory`)
    and is toggled cleanly per-outfit by `outfits[oid]["slots"]`.
    """
    import bpy

    garments_cfg = spec.get("garments")
    if not isinstance(garments_cfg, dict):
        return []

    records: List[Dict[str, Any]] = []

    for gid, gdef in garments_cfg.items():
        if not isinstance(gdef, dict):
            continue
        slot_group = str(gdef.get("slot") or "torso_outer")
        pieces = list(gdef.get("pieces") or [])
        if not pieces and gdef.get("rings"):
            pieces = [gdef]

        for p_idx, piece in enumerate(pieces):
            pid = str(piece.get("id") or f"{gid}_p{p_idx}")
            ptype = str(piece.get("type") or ("loft_shell" if piece.get("rings") else "primitive")).lower()
            mat_key = str(piece.get("material") or gdef.get("material") or "vest_main")
            emi_key = str(piece["emission"]) if piece.get("emission") else None

            if ptype == "loft_shell":
                me = _build_loft_shell_mesh(
                    f"Garment_{gid}_{pid}",
                    piece["rings"],
                    rig,
                    segments=int(piece.get("segments", 16)),
                    cap_top=bool(piece.get("cap_top", True)),
                    cap_bottom=bool(piece.get("cap_bottom", True)),
                    open_front_angle_deg=float(piece.get("open_front_angle_deg", 0.0)),
                    solidify_thickness=float(piece.get("solidify_thickness", 0.0)),
                )
            else:
                att_like = dict(piece)
                att_like["id"] = f"{gid}_{pid}"
                me = _create_attachment_mesh(att_like, rig)

            obj = bpy.data.objects.new(f"Garment_{gid}_{pid}", me)
            bpy.context.collection.objects.link(obj)

            bones = piece.get("skin_bones") or gdef.get("skin_bones")
            if isinstance(bones, (list, tuple)) and len(bones) >= 2:
                bind_mesh_to_armature_capsule_weights(
                    obj,
                    rig,
                    allowed_bones=[str(b) for b in bones],
                    sigma=float(piece.get("skin_sigma", gdef.get("skin_sigma", 0.072))),
                    max_influences=2,
                )
            elif isinstance(bones, (list, tuple)) and len(bones) == 1:
                bind_mesh_rigid_to_bone(obj, rig, str(bones[0]))
            else:
                bone_id = str(piece.get("bone") or gdef.get("bone") or rig.root_id)
                bind_mesh_rigid_to_bone(obj, rig, bone_id)

            records.append({
                "id": f"{gid}:{pid}",
                "obj": obj,
                "slot_mat_keys": [mat_key],
                "visible_when": piece.get("visible_when") or gdef.get("visible_when"),
                "hidden_when": piece.get("hidden_when") or gdef.get("hidden_when"),
                "slot_group": slot_group,
                "garment_id": str(gid),
                "emi_key": emi_key,
                "overrides": piece.get("material_overrides") or {},
            })

    return records
