#!/usr/bin/env python3
"""
LUDUS-HARNESS v8.1 — Universal Continuous Skinned Humanoid Body Mesher & Attachment Builder
(`foundry/mesh/continuous_body_mesher.py`)

100% declarative & game-agnostic. Builds:
  1. Continuous manifold body mesh via Blender `SKIN` + `SUBSURF` modifiers evaluated cleanly
     through `depsgraph` into a smooth-shaded mesh, bound to `HumanoidArmature` using
     deterministic analytical capsule-segment distance vertex weights (NEVER `ARMATURE_AUTO`!).
  2. Crisp bone-weighted anatomical & prop sub-meshes (`head_profile`, `box`, `wedge`,
     `sphere`, `capsule`, `cylinder`, `ring`, `arc_smear`) declared in `spec["attachments"]`.
"""
from __future__ import annotations

import math
from typing import Any, Dict, List, Optional, Sequence, Tuple


def _point_to_segment_dist(
    p: Tuple[float, float, float],
    a: Tuple[float, float, float],
    b: Tuple[float, float, float],
) -> float:
    ax, ay, az = a
    bx, by, bz = b
    abx, aby, abz = bx - ax, by - ay, bz - az
    apx, apy, apz = p[0] - ax, p[1] - ay, p[2] - az
    ab2 = abx * abx + aby * aby + abz * abz
    if ab2 <= 1e-10:
        return math.sqrt(apx * apx + apy * apy + apz * apz)
    t = max(0.0, min(1.0, (apx * abx + apy * aby + apz * abz) / ab2))
    cx, cy, cz = ax + t * abx, ay + t * aby, az + t * abz
    dx, dy, dz = p[0] - cx, p[1] - cy, p[2] - cz
    return math.sqrt(dx * dx + dy * dy + dz * dz)


def bind_mesh_to_armature_capsule_weights(
    obj: Any,
    rig: Any,
    *,
    allowed_bones: Optional[Sequence[str]] = None,
    sigma: float = 0.038,
    max_influences: int = 2,
) -> None:
    """
    Deterministic analytical capsule-segment distance vertex skinning into
    `obj.vertex_groups[bone_name]` + `ARMATURE` modifier. Zero `ARMATURE_AUTO` calls!
    Strictly restricts secondary bone blending to direct parent-child bone pairs so
    large limb rotations (e.g., overhead slashes / raised arms) never pull ribcage
    or contralateral limb vertices across anatomical boundaries.
    """
    bone_ids = list(allowed_bones) if allowed_bones else list(rig.bone_segments.keys())
    bone_ids = [b for b in bone_ids if b in rig.bone_segments]
    if not bone_ids:
        return

    vgs = {}
    for bid in bone_ids:
        vg = obj.vertex_groups.get(bid) or obj.vertex_groups.new(name=bid)
        vgs[bid] = vg

    # Build direct parent-child adjacency from the Blender Armature so non-adjacent limbs never cross-deform
    parent_map: Dict[str, Optional[str]] = {}
    if getattr(rig, "arm_obj", None) is not None and getattr(rig.arm_obj, "data", None) is not None:
        for b in rig.arm_obj.data.bones:
            parent_map[b.name] = b.parent.name if b.parent is not None else None

    def _is_adjacent(a: str, b: str) -> bool:
        if not parent_map:
            return True
        return parent_map.get(a) == b or parent_map.get(b) == a

    segs = [(bid, rig.bone_segments[bid]) for bid in bone_ids]
    inv_sig2 = 1.0 / max(1e-6, sigma * sigma)

    for v in obj.data.vertices:
        p = (float(v.co.x), float(v.co.y), float(v.co.z))
        scored: List[Tuple[float, str]] = []
        for bid, (ha, hb, rad) in segs:
            d = _point_to_segment_dist(p, ha, hb)
            eff = max(0.0, d - rad * 0.35)
            w = math.exp(-(eff * eff) * inv_sig2)
            scored.append((w, bid))
        scored.sort(key=lambda item: item[0], reverse=True)
        primary_w, primary_b = scored[0]
        top: List[Tuple[float, str]] = [(primary_w, primary_b)]
        if max_influences > 1:
            for w, bid in scored[1:]:
                if _is_adjacent(primary_b, bid):
                    top.append((w, bid))
                    if len(top) >= max_influences:
                        break
        tot = sum(w for w, _ in top)
        if tot <= 1e-12:
            vgs[primary_b].add([v.index], 1.0, "REPLACE")
        else:
            for w, bid in top:
                wn = w / tot
                if wn >= 0.02:
                    vgs[bid].add([v.index], wn, "REPLACE")

    arm_mod = obj.modifiers.new(name="ArmatureDeform", type="ARMATURE")
    arm_mod.object = rig.arm_obj
    arm_mod.use_vertex_groups = True


def bind_mesh_rigid_to_bone(obj: Any, rig: Any, bone_name: str) -> None:
    """Bind all vertices of `obj` with weight 1.0 to `bone_name` + `ARMATURE` modifier."""
    vg = obj.vertex_groups.get(bone_name) or obj.vertex_groups.new(name=bone_name)
    all_idx = [v.index for v in obj.data.vertices]
    if all_idx:
        vg.add(all_idx, 1.0, "REPLACE")
    arm_mod = obj.modifiers.new(name="ArmatureDeform", type="ARMATURE")
    arm_mod.object = rig.arm_obj
    arm_mod.use_vertex_groups = True


def _apply_smooth_shading(mesh: Any) -> None:
    for poly in mesh.polygons:
        poly.use_smooth = True


def build_continuous_body_mesh(
    spec: Dict[str, Any],
    rig: Any,
) -> Optional[Dict[str, Any]]:
    """
    Build a continuous manifold humanoid body mesh using Blender's `SKIN` + `SUBSURF`
    modifiers along declarative skeleton chains in `spec["body"]`, evaluate cleanly via
    `depsgraph`, assign per-face material slots by nearest bone segment, and skin via
    deterministic capsule-segment weights.
    """
    import bpy

    body_cfg = spec.get("body")
    if not isinstance(body_cfg, dict) or not body_cfg.get("chains"):
        return None

    chains: List[List[str]] = [list(ch) for ch in body_cfg["chains"] if isinstance(ch, (list, tuple)) and len(ch) >= 2]
    if not chains:
        return None

    radii_cfg: Dict[str, Any] = dict(body_cfg.get("radii") or {})
    bone_mats: Dict[str, str] = dict(body_cfg.get("bone_materials") or {})
    default_mat = str(body_cfg.get("default_material") or "skin")
    subsurf_levels = max(1, min(2, int(body_cfg.get("subsurf_levels", 1))))
    allowed_bones = list(body_cfg.get("skin_bones") or [])

    # 1. Build skeletal wire mesh for SKIN modifier
    node_coords: List[Tuple[float, float, float]] = []
    node_radii: List[Tuple[float, float]] = []
    node_idx_by_key: Dict[str, int] = {}
    edges: List[Tuple[int, int]] = []

    def _get_node_pos(key: str) -> Tuple[float, float, float]:
        if key.endswith(":tail"):
            bid = key[:-5]
            return rig.bone_segments[bid][1]
        if key in rig.world_rest_pos:
            return rig.world_rest_pos[key]
        return (0.0, 0.0, 0.0)

    def _get_node_rad(key: str) -> Tuple[float, float]:
        raw = radii_cfg.get(key)
        if raw is None and key.endswith(":tail"):
            raw = radii_cfg.get(key[:-5])
        if isinstance(raw, (list, tuple)) and len(raw) >= 2:
            return (float(raw[0]), float(raw[1]))
        if isinstance(raw, (int, float)):
            return (float(raw), float(raw))
        return (0.06, 0.06)

    for ch in chains:
        prev_idx: Optional[int] = None
        for node_key in ch:
            k = str(node_key)
            if k not in node_idx_by_key:
                idx = len(node_coords)
                node_idx_by_key[k] = idx
                node_coords.append(_get_node_pos(k))
                node_radii.append(_get_node_rad(k))
            cur_idx = node_idx_by_key[k]
            if prev_idx is not None and prev_idx != cur_idx:
                edge = (prev_idx, cur_idx)
                if edge not in edges and (cur_idx, prev_idx) not in edges:
                    edges.append(edge)
            prev_idx = cur_idx

    raw_mesh = bpy.data.meshes.new("ContinuousBody_SkinScaffold")
    raw_mesh.from_pydata(node_coords, edges, [])
    raw_mesh.update()
    scaf_obj = bpy.data.objects.new("ContinuousBody_Scaffold", raw_mesh)
    bpy.context.collection.objects.link(scaf_obj)

    skin_mod = scaf_obj.modifiers.new(name="BodySkin", type="SKIN")
    skin_mod.use_smooth_shade = True
    skin_mod.branch_smoothing = float(body_cfg.get("branch_smoothing", 0.35))
    skin_verts = scaf_obj.data.skin_vertices[0].data
    for idx, (rx, ry) in enumerate(node_radii):
        skin_verts[idx].radius = (rx, ry)
        skin_verts[idx].use_root = (idx == 0)

    sub_mod = scaf_obj.modifiers.new(name="BodySubsurf", type="SUBSURF")
    sub_mod.levels = subsurf_levels
    sub_mod.render_levels = subsurf_levels

    # Evaluate SKIN + SUBSURF cleanly via depsgraph into a static manifold mesh
    bpy.context.view_layer.update()
    depsgraph = bpy.context.evaluated_depsgraph_get()
    eval_obj = scaf_obj.evaluated_get(depsgraph)
    baked_mesh = bpy.data.meshes.new_from_object(eval_obj)
    baked_mesh.name = "ContinuousBody_Mesh"
    _apply_smooth_shading(baked_mesh)

    # Remove temporary scaffold
    bpy.data.objects.remove(scaf_obj, do_unlink=True)
    bpy.data.meshes.remove(raw_mesh, do_unlink=True)

    body_obj = bpy.data.objects.new("ContinuousBody", baked_mesh)
    bpy.context.collection.objects.link(body_obj)

    # Assign per-face material keys by nearest bone segment
    skin_bones = allowed_bones or sorted({
        str(k[:-5] if k.endswith(":tail") else k)
        for ch in chains
        for k in ch
        if (str(k[:-5] if k.endswith(":tail") else k) in rig.bone_segments)
    })
    segs = [(bid, rig.bone_segments[bid]) for bid in skin_bones]

    mat_keys_used: List[str] = []
    mat_slot_by_key: Dict[str, int] = {}

    def _slot_for_mat(mkey: str) -> int:
        if mkey not in mat_slot_by_key:
            mat_slot_by_key[mkey] = len(mat_keys_used)
            mat_keys_used.append(mkey)
        return mat_slot_by_key[mkey]

    poly_mat_indices: List[int] = []
    for poly in baked_mesh.polygons:
        c = poly.center
        pt = (float(c.x), float(c.y), float(c.z))
        best_bid = skin_bones[0]
        best_d = 1e9
        for bid, (ha, hb, rad) in segs:
            d = _point_to_segment_dist(pt, ha, hb) - rad * 0.25
            if d < best_d:
                best_d = d
                best_bid = bid
        mkey = bone_mats.get(best_bid, default_mat)
        poly_mat_indices.append(_slot_for_mat(mkey))

    # Populate material slots BEFORE assigning polygon.material_index (Blender clamps index to len(materials)-1!)
    for _ in mat_keys_used:
        baked_mesh.materials.append(None)
    for poly, m_idx in zip(baked_mesh.polygons, poly_mat_indices):
        poly.material_index = m_idx

    # Skin the continuous body mesh deterministically via analytical capsule weights
    bind_mesh_to_armature_capsule_weights(
        body_obj,
        rig,
        allowed_bones=skin_bones,
        sigma=float(body_cfg.get("skin_sigma", 0.038)),
        max_influences=2,
    )

    return {
        "id": "continuous_body",
        "obj": body_obj,
        "slot_mat_keys": mat_keys_used,
        "poly_mat_indices": poly_mat_indices,
        "visible_when": body_cfg.get("visible_when"),
        "hidden_when": body_cfg.get("hidden_when"),
        "slot_group": None,
        "garment_id": None,
        "emi_key": None,
        "overrides": {},
    }


def _create_attachment_mesh(att: Dict[str, Any], rig: Any) -> Any:
    """Create a declarative low-poly anatomical/prop mesh in armature rest space."""
    import bpy
    import bmesh
    from mathutils import Euler, Matrix, Vector

    shape = str(att.get("shape") or "box").lower()
    me = bpy.data.meshes.new(f"Att_{att['id']}_Mesh")
    bm = bmesh.new()

    if shape == "box":
        bmesh.ops.create_cube(bm, size=1.0)
        taper_x = float(att.get("taper_x", att.get("taper_top", 1.0)))
        taper_y = float(att.get("taper_y", att.get("taper_top", 1.0)))
        taper_bot_x = float(att.get("taper_bot_x", 1.0))
        for v in bm.verts:
            if v.co.z > 0.0:
                v.co.x *= taper_x
                v.co.y *= taper_y
            elif v.co.z < 0.0:
                v.co.x *= taper_bot_x
        bevel = float(att.get("bevel", 0.14))
        if bevel > 0.0:
            bmesh.ops.bevel(bm, geom=bm.edges[:], offset=bevel, segments=2, affect="EDGES", clamp_overlap=True)
    elif shape == "wedge":
        bmesh.ops.create_cube(bm, size=1.0)
        shear_x = float(att.get("shear_x", 0.30))
        taper_top = float(att.get("taper_top", 0.45))
        for v in bm.verts:
            if v.co.z > 0.0:
                v.co.x = v.co.x * taper_top + shear_x
        bevel = float(att.get("bevel", 0.08))
        if bevel > 0.0:
            bmesh.ops.bevel(bm, geom=bm.edges[:], offset=bevel, segments=2, affect="EDGES", clamp_overlap=True)
    elif shape == "sphere":
        bmesh.ops.create_uvsphere(bm, u_segments=16, v_segments=12, radius=0.5)
    elif shape == "capsule" or shape == "cylinder":
        r_top = float(att.get("radius", 0.05))
        r_bot = r_top * float(att.get("taper_bot", 0.88))
        length = float(att.get("length", 0.28))
        bmesh.ops.create_cone(
            bm,
            cap_ends=True,
            cap_tris=False,
            segments=16,
            radius1=r_bot,
            radius2=r_top,
            depth=length,
        )
        if shape == "capsule":
            bmesh.ops.bevel(bm, geom=bm.edges[:], offset=min(r_top, r_bot) * 0.28, segments=2, affect="EDGES", clamp_overlap=True)
    elif shape == "ring":
        r_out = float(att.get("radius", 0.11))
        depth = float(att.get("length", 0.055))
        bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=16, radius1=r_out, radius2=r_out, depth=depth)
        bmesh.ops.bevel(bm, geom=bm.edges[:], offset=min(r_out, depth) * 0.2, segments=2, affect="EDGES", clamp_overlap=True)
    elif shape == "arc_smear":
        # Sweeping 3D crescent ribbon for melee smear frames (3-5px wide curved arc!)
        r_in = float(att.get("inner_radius", 0.36))
        r_out = float(att.get("outer_radius", 0.62))
        a0 = math.radians(float(att.get("start_deg", -65.0)))
        a1 = math.radians(float(att.get("end_deg", 70.0)))
        segs = max(6, int(att.get("segments", 14)))
        thick = float(att.get("thickness", 0.035))
        plane = str(att.get("plane", "xz")).lower()

        front_in, front_out, back_in, back_out = [], [], [], []
        for i in range(segs + 1):
            t = float(i) / float(segs)
            ang = a0 + (a1 - a0) * t
            # Taper tips cleanly into a crisp crescent blade smear
            width_scale = math.sin(t * math.pi) ** 0.55
            ri = r_out - (r_out - r_in) * max(0.18, width_scale)
            ca, sa = math.cos(ang), math.sin(ang)
            if plane == "xy":
                pi_f = (ri * ca, ri * sa, thick * 0.5)
                po_f = (r_out * ca, r_out * sa, thick * 0.5)
                pi_b = (ri * ca, ri * sa, -thick * 0.5)
                po_b = (r_out * ca, r_out * sa, -thick * 0.5)
            else:
                # Default XZ camera plane (visible directly from side orthographic view!)
                pi_f = (ri * ca, -thick * 0.5, ri * sa)
                po_f = (r_out * ca, -thick * 0.5, r_out * sa)
                pi_b = (ri * ca, thick * 0.5, ri * sa)
                po_b = (r_out * ca, thick * 0.5, r_out * sa)
            front_in.append(bm.verts.new(pi_f))
            front_out.append(bm.verts.new(po_f))
            back_in.append(bm.verts.new(pi_b))
            back_out.append(bm.verts.new(po_b))

        for i in range(segs):
            bm.faces.new((front_in[i], front_out[i], front_out[i + 1], front_in[i + 1]))
            bm.faces.new((back_in[i + 1], back_out[i + 1], back_out[i], back_in[i]))
            bm.faces.new((front_out[i], back_out[i], back_out[i + 1], front_out[i + 1]))
            bm.faces.new((back_in[i], front_in[i], front_in[i + 1], back_in[i + 1]))
        bm.faces.new((front_in[0], back_in[0], back_out[0], front_out[0]))
        bm.faces.new((front_out[-1], back_out[-1], back_in[-1], front_in[-1]))
    else:
        bmesh.ops.create_cube(bm, size=1.0)

    # Bake local scale/rot/loc + parent bone rest position directly into armature-space mesh coords
    scale = [float(v) for v in (att.get("scale") or [1.0, 1.0, 1.0])]
    rot_deg = [float(v) for v in (att.get("rot_deg") or [0.0, 0.0, 0.0])]
    loc = [float(v) for v in (att.get("loc") or [0.0, 0.0, 0.0])]
    bone_id = str(att.get("bone") or rig.root_id)
    bone_head = rig.world_rest_pos.get(bone_id, (0.0, 0.0, 0.0))

    mat_s = Matrix.Diagonal((scale[0], scale[1], scale[2], 1.0))
    mat_r = Euler((math.radians(rot_deg[0]), math.radians(rot_deg[1]), math.radians(rot_deg[2])), "XYZ").to_matrix().to_4x4()
    mat_t = Matrix.Translation(Vector((bone_head[0] + loc[0], bone_head[1] + loc[1], bone_head[2] + loc[2])))
    xform = mat_t @ mat_r @ mat_s

    bmesh.ops.transform(bm, matrix=xform, verts=bm.verts)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f in bm.faces:
        f.smooth = True
    bm.to_mesh(me)
    bm.free()
    return me


def build_attachment_meshes(
    spec: Dict[str, Any],
    rig: Any,
) -> List[Dict[str, Any]]:
    """Build all declarative anatomical & prop attachment meshes bound to `rig.arm_obj`."""
    import bpy

    records: List[Dict[str, Any]] = []
    for att in spec.get("attachments") or []:
        if not isinstance(att, dict):
            continue
        aid = str(att["id"])
        bone_id = str(att.get("bone") or rig.root_id)
        me = _create_attachment_mesh(att, rig)
        obj = bpy.data.objects.new(f"Att_{aid}", me)
        bpy.context.collection.objects.link(obj)

        skin_bones = att.get("skin_bones")
        if isinstance(skin_bones, (list, tuple)) and len(skin_bones) >= 2:
            bind_mesh_to_armature_capsule_weights(
                obj,
                rig,
                allowed_bones=[str(b) for b in skin_bones],
                sigma=float(att.get("skin_sigma", 0.065)),
                max_influences=2,
            )
        else:
            bind_mesh_rigid_to_bone(obj, rig, bone_id)

        mat_key = str(att.get("material") or "skin")
        emi_key = str(att["emission"]) if att.get("emission") else None
        records.append({
            "id": aid,
            "obj": obj,
            "slot_mat_keys": [mat_key],
            "visible_when": att.get("visible_when"),
            "hidden_when": att.get("hidden_when"),
            "slot_group": att.get("slot_group"),
            "garment_id": att.get("garment_id"),
            "emi_key": emi_key,
            "overrides": att.get("material_overrides") or {},
        })
    return records
