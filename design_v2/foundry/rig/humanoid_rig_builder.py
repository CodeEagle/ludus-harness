#!/usr/bin/env python3
"""
LUDUS-HARNESS v8.1 — Universal Declarative Blender 5.x Humanoid Armature Builder
(`foundry/rig/humanoid_rig_builder.py`)

100% game-agnostic, character-name-agnostic Armature builder driven purely by
`spec["pivots"]` and optional `spec["rig"]["bone_map"]`.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence, Tuple


def _read_pose_channel(pose: Dict[str, Any], channel: str, default: float = 0.0) -> float:
    if channel in pose:
        return float(pose[channel])
    if "." in channel:
        piv, field_name = channel.split(".", 1)
        sub = pose.get(piv)
        if isinstance(sub, dict):
            if field_name in sub:
                return float(sub[field_name])
            axis_map = {
                "loc_x": ("loc", 0),
                "loc_y": ("loc", 1),
                "loc_z": ("loc", 2),
                "rot_x": ("rot_deg", 0),
                "rot_y": ("rot_deg", 1),
                "rot_z": ("rot_deg", 2),
            }
            if field_name in axis_map:
                arr_key, idx = axis_map[field_name]
                arr = sub.get(arr_key)
                if isinstance(arr, (list, tuple)) and len(arr) > idx:
                    return float(arr[idx])
    return default


def _compute_world_rest_positions(
    pivots_spec: Sequence[Dict[str, Any]],
) -> Dict[str, Tuple[float, float, float]]:
    by_id = {str(p["id"]): p for p in pivots_spec}
    cache: Dict[str, Tuple[float, float, float]] = {}

    def resolve(pid: str, seen: set[str]) -> Tuple[float, float, float]:
        if pid in cache:
            return cache[pid]
        if pid in seen or pid not in by_id:
            return (0.0, 0.0, 0.0)
        seen.add(pid)
        p = by_id[pid]
        loc = p.get("loc") or [0.0, 0.0, 0.0]
        lx, ly, lz = float(loc[0]), float(loc[1]), float(loc[2])
        par = p.get("parent")
        if par and str(par) in by_id:
            px, py, pz = resolve(str(par), seen)
            res = (px + lx, py + ly, pz + lz)
        else:
            res = (lx, ly, lz)
        cache[pid] = res
        return res

    for pid in by_id:
        resolve(pid, set())
    return cache


@dataclass
class RigContext:
    arm_obj: Any
    pivots_spec: List[Dict[str, Any]]
    pivots_by_id: Dict[str, Dict[str, Any]]
    pivot_order: List[str]
    pivot_defaults: Dict[str, Tuple[List[float], List[float]]]
    world_rest_pos: Dict[str, Tuple[float, float, float]]
    bone_rest_rot_mats: Dict[str, Any]
    bone_segments: Dict[str, Tuple[Tuple[float, float, float], Tuple[float, float, float], float]]
    bone_map: Dict[str, str]
    foot_chains: Dict[str, List[str]]
    focal_bones: List[str]
    sole_height_m: float = 0.075
    root_id: str = "root"
    extra: Dict[str, Any] = field(default_factory=dict)

    def reset_pose(self) -> None:
        from mathutils import Euler, Matrix, Vector

        for pid in self.pivot_order:
            pb = self.arm_obj.pose.bones.get(pid)
            if pb is None:
                continue
            pb.rotation_mode = "XYZ"
            pb.location = Vector((0.0, 0.0, 0.0))
            pb.rotation_euler = Euler((0.0, 0.0, 0.0), "XYZ")
            pb.scale = Vector((1.0, 1.0, 1.0))

    def set_bone_armature_delta(
        self,
        bone_id: str,
        rot_mat_arm: Any,
        loc_delta_arm: Optional[Tuple[float, float, float]] = None,
    ) -> None:
        """
        Apply a parent-relative rotation matrix `rot_mat_arm` (3x3 in armature XYZ coords)
        and optional translation `loc_delta_arm` (in armature XYZ coords) to PoseBone `bone_id`.
        Because `R_basis = R_rest^T @ R_arm @ R_rest`, this matches exact character-space XYZ
        Euler rotations regardless of each EditBone's anatomical head->tail orientation.
        """
        from mathutils import Vector

        pb = self.arm_obj.pose.bones.get(bone_id)
        if pb is None:
            return
        r_rest = self.bone_rest_rot_mats[bone_id]
        r_rest_t = r_rest.transposed()
        r_basis = r_rest_t @ rot_mat_arm @ r_rest
        pb.rotation_mode = "XYZ"
        pb.rotation_euler = r_basis.to_euler("XYZ")
        if loc_delta_arm is not None:
            loc_vec = r_rest_t @ Vector(loc_delta_arm)
            pb.location = loc_vec

    def apply_fk_pose(
        self,
        pose: Dict[str, Any],
        sec_angles: Optional[Dict[str, Dict[str, float]]] = None,
    ) -> None:
        """Apply declarative pose channels & solved secondary spring angles to all PoseBones."""
        from mathutils import Euler

        sec = sec_angles or {}
        for pid in self.pivot_order:
            def_loc, def_rot = self.pivot_defaults[pid]
            lx = _read_pose_channel(pose, f"{pid}.loc_x", def_loc[0])
            ly = _read_pose_channel(pose, f"{pid}.loc_y", def_loc[1])
            lz = _read_pose_channel(pose, f"{pid}.loc_z", def_loc[2])
            rx = _read_pose_channel(pose, f"{pid}.rot_x", def_rot[0])
            ry = _read_pose_channel(pose, f"{pid}.rot_y", def_rot[1])
            rz = _read_pose_channel(pose, f"{pid}.rot_z", def_rot[2])

            if pid in sec:
                sa = sec[pid]
                if "x" in sa and f"{pid}.rot_x" not in pose:
                    rx = sa["x"]
                if "y" in sa and f"{pid}.rot_y" not in pose:
                    ry = sa["y"]
                if "z" in sa and f"{pid}.rot_z" not in pose:
                    rz = sa["z"]

            loc_delta = (lx - def_loc[0], ly - def_loc[1], lz - def_loc[2])
            rot_mat = Euler((math.radians(rx), math.radians(ry), math.radians(rz)), "XYZ").to_matrix()
            self.set_bone_armature_delta(pid, rot_mat, loc_delta)

    def get_bone_world_head_tail(self, bone_id: str) -> Tuple[Any, Any]:
        pb = self.arm_obj.pose.bones[bone_id]
        mw = self.arm_obj.matrix_world
        return (mw @ pb.head, mw @ pb.tail)

    def get_bone_world_sole(self, ankle_bone_id: str) -> Any:
        """Return world position of the bottom of the foot sole below `ankle_bone_id`."""
        from mathutils import Vector

        pb = self.arm_obj.pose.bones[ankle_bone_id]
        head_w = self.arm_obj.matrix_world @ pb.head
        tail_w = self.arm_obj.matrix_world @ pb.tail
        # Foot sole point: centered slightly forward of ankle, at bottom of sole
        sole_z = min(head_w.z - self.sole_height_m, tail_w.z - self.sole_height_m * 0.5)
        sole_x = head_w.x * 0.65 + tail_w.x * 0.35
        sole_y = head_w.y * 0.65 + tail_w.y * 0.35
        return Vector((sole_x, sole_y, sole_z))


def project_world_to_cell_px(
    world_pt: Sequence[float],
    cam_obj: Any,
    cell_w: int,
    cell_h: int,
) -> Tuple[float, float]:
    """
    Project a world-space point `(wx, wy, wz)` through orthographic side-view camera
    (`rotation_euler = (pi/2, 0, 0)`, looking along `+Y`) to top-down cell pixel coords `(px, py)`.
    """
    ortho_h = float(cam_obj.data.ortho_scale)
    ortho_w = ortho_h * (float(cell_w) / float(max(1, cell_h)))
    cx = float(cam_obj.location.x)
    cz = float(cam_obj.location.z)
    u = 0.5 + (float(world_pt[0]) - cx) / max(1e-6, ortho_w)
    v_up = 0.5 + (float(world_pt[2]) - cz) / max(1e-6, ortho_h)
    return (u * float(cell_w), (1.0 - v_up) * float(cell_h))


def compute_foot_baseline_px(cam_obj: Any, cell_w: int, cell_h: int) -> float:
    """Exact projected cell pixel row of world ground plane `z = 0.0`."""
    _, py = project_world_to_cell_px((0.0, 0.0, 0.0), cam_obj, cell_w, cell_h)
    return float(py)


def compute_focal_bbox_px(
    rig: RigContext,
    cam_obj: Any,
    cell_w: int,
    cell_h: int,
    pad_m: float = 0.14,
) -> List[int]:
    """Project `rig.focal_bones` heads/tails into an integer `[x, y, w, h]` cell pixel bbox."""
    xs: List[float] = []
    ys: List[float] = []
    for bid in rig.focal_bones:
        if bid not in rig.arm_obj.pose.bones:
            continue
        hw, tw = rig.get_bone_world_head_tail(bid)
        for pt in (hw, tw):
            for dx in (-pad_m, pad_m):
                for dz in (-pad_m * 0.15, pad_m * 0.85):
                    px, py = project_world_to_cell_px((pt.x + dx, pt.y, pt.z + dz), cam_obj, cell_w, cell_h)
                    xs.append(px)
                    ys.append(py)
    if not xs:
        return [0, 0, cell_w, max(8, cell_h // 5)]
    x0 = max(0, int(math.floor(min(xs))))
    y0 = max(0, int(math.floor(min(ys))))
    x1 = min(cell_w, int(math.ceil(max(xs))))
    y1 = min(cell_h, int(math.ceil(max(ys))))
    return [x0, y0, max(4, x1 - x0), max(4, y1 - y0)]


def build_armature_from_spec(spec: Dict[str, Any]) -> RigContext:
    """
    Build a real Blender `bpy.types.Armature` from declarative `spec["pivots"]` and
    `spec.get("rig", {})`.
    """
    import bpy
    from mathutils import Vector

    pivots_spec = list(spec.get("pivots") or [])
    if not pivots_spec:
        raise ValueError("Character spec requires non-empty `pivots`.")

    pivots_by_id = {str(p["id"]): p for p in pivots_spec}
    pivot_order = [str(p["id"]) for p in pivots_spec]
    pivot_defaults: Dict[str, Tuple[List[float], List[float]]] = {}
    children_map: Dict[str, List[str]] = {pid: [] for pid in pivot_order}

    for pv in pivots_spec:
        pid = str(pv["id"])
        loc = [float(v) for v in (pv.get("loc") or [0.0, 0.0, 0.0])]
        rot_deg = [float(v) for v in (pv.get("default_rot_deg") or [0.0, 0.0, 0.0])]
        pivot_defaults[pid] = (loc, rot_deg)
        par = pv.get("parent")
        if par and str(par) in children_map:
            children_map[str(par)].append(pid)

    world_rest = _compute_world_rest_positions(pivots_spec)
    rig_cfg = spec.get("rig") if isinstance(spec.get("rig"), dict) else {}
    bone_map: Dict[str, str] = dict(rig_cfg.get("bone_map") or {})
    body_radii: Dict[str, float] = {str(k): float(v) for k, v in (rig_cfg.get("body_radii") or {}).items()}
    tail_offsets: Dict[str, List[float]] = dict(rig_cfg.get("tail_offsets") or {})
    sole_height_m = float(rig_cfg.get("sole_height_m", 0.075))

    arm_data = bpy.data.armatures.new(f"{spec.get('name', 'actor')}_Armature")
    arm_obj = bpy.data.objects.new(f"{spec.get('name', 'actor')}_Rig", arm_data)
    bpy.context.collection.objects.link(arm_obj)
    bpy.context.view_layer.objects.active = arm_obj
    arm_obj.select_set(True)

    bpy.ops.object.mode_set(mode="EDIT")
    ebones = arm_data.edit_bones
    created_eb: Dict[str, Any] = {}
    bone_segments: Dict[str, Tuple[Tuple[float, float, float], Tuple[float, float, float], float]] = {}

    for pid in pivot_order:
        pv = pivots_by_id[pid]
        h_pos = Vector(world_rest[pid])
        eb = ebones.new(pid)
        eb.head = h_pos

        # Determine anatomical tail position
        if pid in tail_offsets:
            off = tail_offsets[pid]
            t_pos = h_pos + Vector((float(off[0]), float(off[1]), float(off[2])))
        elif children_map[pid]:
            # Prefer primary structural child (skip secondary cloth/weapon children if a structural child exists)
            kids = children_map[pid]
            primary_kids = [
                k for k in kids
                if not isinstance(pivots_by_id[k].get("secondary"), dict)
                and not pivots_by_id[k].get("is_prop_pivot", False)
            ]
            chosen = primary_kids[0] if len(primary_kids) == 1 else (
                primary_kids[0] if primary_kids and len(primary_kids) > 1 and pid != pivot_order[0] else kids[0]
            )
            if pid == pivot_order[0]:
                # Root bone points vertically upward slightly
                t_pos = h_pos + Vector((0.0, 0.0, 0.20))
            elif len(primary_kids) >= 2:
                # Branch hub (pelvis/chest): point upward toward torso/head child
                up_kids = sorted(primary_kids, key=lambda k: world_rest[k][2], reverse=True)
                t_pos = Vector(world_rest[up_kids[0]])
            else:
                t_pos = Vector(world_rest[chosen])
        else:
            # Leaf bone default tail vector
            if "head" in pid or pid == bone_map.get("head"):
                t_pos = h_pos + Vector((0.0, 0.0, 0.24))
            elif "ankle" in pid or "foot" in pid:
                t_pos = h_pos + Vector((0.14, 0.0, -sole_height_m * 0.45))
            elif isinstance(pv.get("secondary"), dict):
                t_pos = h_pos + Vector((-0.03, 0.0, -0.26))
            else:
                t_pos = h_pos + Vector((0.0, 0.0, -0.14))

        if (t_pos - h_pos).length < 0.02:
            t_pos = h_pos + Vector((0.0, 0.0, 0.10))
        eb.tail = t_pos
        eb.use_connect = False
        created_eb[pid] = eb

        rad = body_radii.get(pid, 0.06)
        bone_segments[pid] = (
            (float(h_pos.x), float(h_pos.y), float(h_pos.z)),
            (float(t_pos.x), float(t_pos.y), float(t_pos.z)),
            rad,
        )

    for pid in pivot_order:
        par = pivots_by_id[pid].get("parent")
        if par and str(par) in created_eb:
            created_eb[pid].parent = created_eb[str(par)]

    bpy.ops.object.mode_set(mode="OBJECT")

    # Cache each bone's rest 3x3 rotation matrix in armature space
    bone_rest_rot_mats: Dict[str, Any] = {}
    for pid in pivot_order:
        b = arm_data.bones[pid]
        bone_rest_rot_mats[pid] = b.matrix_local.to_3x3().copy()

    # Resolve foot chains declaratively from `rig.foot_chains` or `rig.bone_map`
    foot_chains: Dict[str, List[str]] = {}
    if isinstance(rig_cfg.get("foot_chains"), dict):
        for fk, ch in rig_cfg["foot_chains"].items():
            if isinstance(ch, (list, tuple)) and len(ch) == 3:
                foot_chains[str(fk)] = [str(x) for x in ch]
    if not foot_chains:
        # Generic fallback from bone_map
        for side, fk in (("l", "foot_l"), ("r", "foot_r")):
            h_b = bone_map.get(f"thigh_{side}")
            k_b = bone_map.get(f"shin_{side}")
            a_b = bone_map.get(f"foot_{side}")
            if h_b and k_b and a_b:
                foot_chains[fk] = [h_b, k_b, a_b]

    focal_bones = [str(b) for b in (rig_cfg.get("focal_bones") or []) if str(b) in pivots_by_id]
    if not focal_bones:
        hb = bone_map.get("head")
        if hb and hb in pivots_by_id:
            focal_bones = [hb]
        else:
            # Highest structural pivot fallback
            focal_bones = [max(pivot_order, key=lambda k: world_rest[k][2])]

    return RigContext(
        arm_obj=arm_obj,
        pivots_spec=pivots_spec,
        pivots_by_id=pivots_by_id,
        pivot_order=pivot_order,
        pivot_defaults=pivot_defaults,
        world_rest_pos=world_rest,
        bone_rest_rot_mats=bone_rest_rot_mats,
        bone_segments=bone_segments,
        bone_map=bone_map,
        foot_chains=foot_chains,
        focal_bones=focal_bones,
        sole_height_m=sole_height_m,
        root_id=pivot_order[0],
    )
