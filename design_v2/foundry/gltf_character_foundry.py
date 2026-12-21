#!/usr/bin/env python3
"""
LUDUS-HARNESS v8.6 — Universal Declarative glTF Rigged Humanoid Character Foundry
(`foundry/gltf_character_foundry.py`)

100% game-agnostic, genre-agnostic, character-name-agnostic Blender 5.x foundry module
driven purely by an external `*.character.json` spec (`mesh_mode == "gltf_humanoid_v3"`).

Core Capabilities:
  1. Imports & normalizes any rigged humanoid glTF/GLB (`target_human_height_m`, declarative
     `body_build` rest-mesh physique morphs without breaking rig sockets, rest grounding at
     `z = 0.0`, clean non-animated `CharacterRoot` wrapper for facing yaw & root lock).
  2. Declarative anatomical material partitioning & smooth rest-space normal offsets across
     real sculpted vertex-group meshes (`body_regions`).
  3. Topology-cloned tailored garment shells (`garment_shells`) inheriting ALL Rigify/glTF
     vertex weights with clamped shoulder pads, slimmed sleeves, stand-up collars & coat skirts.
  4. Declarative bone-rigged attachments (`swept_hair`, `bob_cut_hair`, `ponytail_hair`,
     `mohawk_crest`, `tactical_helmet`, `aviator_shades`, `thigh_holster`, `belt_buckle`,
     `waist_scabbard`, `cyber_blade`, `arc_smear`, `heavy_pistol`, `tactical_carbine`,
     `muzzle_flash`, `wrist_holo_deck`, `forearm_buckler`, `hand_tool`) + floor-anchored
     context `stage_prop` builders (`neon_barstool`, `cyber_bike_cockpit`, `work_pedestal_console`).
  5. Blender 5.x slotted Action sampler + 26 built-in biomechanical `choreo_pose` presets
     (12 distinct standing idles <= 16° knees + 14 distinct combat attacks/skills) + in-place
     root lock + pose overrides + ground-sole calibration + 3D `joint_angles` exporter +
     role-identity metadata (`body_build`, `motion_archetype`, `choreo_pose`, `stage_prop`).
  6. Shared PBR Principled BSDF studio shader builder for 360° turntable & action videos.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple


def _srgb_to_linear(c: float) -> float:
    if c <= 0.04045:
        return c / 12.92
    return ((c + 0.055) / 1.055) ** 2.4


def hex_to_linear_rgba(hex_str: str) -> Tuple[float, float, float, float]:
    h = str(hex_str).strip().lstrip("#")
    if len(h) == 3:
        h = "".join(ch * 2 for ch in h)
    r = int(h[0:2], 16) / 255.0
    g = int(h[2:4], 16) / 255.0
    b = int(h[4:6], 16) / 255.0
    return (_srgb_to_linear(r), _srgb_to_linear(g), _srgb_to_linear(b), 1.0)


@dataclass
class GltfFoundryBundle:
    root_empty: Any
    rig_obj: Any
    body_obj: Any
    mesh_records: List[Dict[str, Any]]
    scale_factor: float
    facing_yaw_deg: float
    rest_hips_local: Tuple[float, float, float]
    bone_map: Dict[str, str]
    foot_vert_indices: Dict[str, List[int]]
    head_vert_indices: List[int]
    extra: Dict[str, Any] = field(default_factory=dict)


# ---------------------------------------------------------------------------
# Universal Physique Presets (`body_build`), Stage Props & 24 Choreo Presets
# ---------------------------------------------------------------------------
BODY_BUILD_PRESETS: Dict[str, Dict[str, float]] = {
    "slim_female": {
        "default_height_m": 1.68,
        "shoulder_x": 0.84,
        "chest_x": 0.85,
        "chest_y": 0.88,
        "bust_boost_y": 0.016,
        "waist_x": 0.74,
        "waist_y": 0.80,
        "hip_x": 1.06,
        "hip_y": 1.04,
        "arm_radial": 0.78,
        "leg_radial": 0.86,
    },
    "athletic_female": {
        "default_height_m": 1.72,
        "shoulder_x": 0.89,
        "chest_x": 0.90,
        "chest_y": 0.92,
        "bust_boost_y": 0.014,
        "waist_x": 0.80,
        "waist_y": 0.85,
        "hip_x": 1.07,
        "hip_y": 1.04,
        "arm_radial": 0.85,
        "leg_radial": 0.92,
    },
    "lean_male": {
        "default_height_m": 1.76,
        "shoulder_x": 0.93,
        "chest_x": 0.92,
        "chest_y": 0.92,
        "bust_boost_y": 0.0,
        "waist_x": 0.88,
        "waist_y": 0.90,
        "hip_x": 0.93,
        "hip_y": 0.94,
        "arm_radial": 0.88,
        "leg_radial": 0.92,
    },
    "athletic_male": {
        "default_height_m": 1.80,
        "shoulder_x": 1.00,
        "chest_x": 1.00,
        "chest_y": 1.00,
        "bust_boost_y": 0.0,
        "waist_x": 0.98,
        "waist_y": 0.98,
        "hip_x": 1.00,
        "hip_y": 1.00,
        "arm_radial": 1.00,
        "leg_radial": 1.00,
    },
    "broad_bruiser": {
        "default_height_m": 1.86,
        "shoulder_x": 1.12,
        "chest_x": 1.14,
        "chest_y": 1.14,
        "bust_boost_y": 0.0,
        "waist_x": 1.10,
        "waist_y": 1.10,
        "hip_x": 1.08,
        "hip_y": 1.08,
        "arm_radial": 1.16,
        "leg_radial": 1.12,
    },
    "heavy_juggernaut": {
        "default_height_m": 1.94,
        "shoulder_x": 1.20,
        "chest_x": 1.22,
        "chest_y": 1.22,
        "bust_boost_y": 0.0,
        "waist_x": 1.18,
        "waist_y": 1.18,
        "hip_x": 1.15,
        "hip_y": 1.14,
        "arm_radial": 1.26,
        "leg_radial": 1.20,
    },
}

STAGE_PROP_TYPES: Tuple[str, ...] = (
    "neon_barstool",
    "cyber_bike_cockpit",
    "work_pedestal_console",
)

DEFAULT_STAGE_PROP_MATERIALS: Dict[str, Dict[str, Any]] = {
    "stage_prop_frame": {
        "semantic_group": "stage_prop",
        "ramp": ["#222936", "#394458", "#55647E"],
        "roughness": 0.34,
        "porosity": 0.10,
        "metallic": 0.78,
        "tint_mask": 0.0,
    },
    "stage_prop_cushion": {
        "semantic_group": "stage_prop_pad",
        "ramp": ["#2B1B22", "#472B36", "#66404E"],
        "roughness": 0.50,
        "porosity": 0.42,
        "tint_mask": 0.0,
    },
    "stage_prop_trim": {
        "semantic_group": "stage_prop_trim",
        "ramp": ["#7689A0", "#A6B9D0", "#DCE8F6"],
        "roughness": 0.18,
        "porosity": 0.04,
        "metallic": 0.92,
        "tint_mask": 0.0,
    },
    "stage_prop_neon": {
        "semantic_group": "stage_prop_emi",
        "ramp": ["#38E6FF", "#C8FAFF"],
        "emission_color": "#38E6FF",
        "strength": 1.0,
        "roughness": 0.16,
        "porosity": 0.04,
        "tint_mask": 0.0,
        "thin_feature": True,
        "protect_outline": True,
    },
}

DEFAULT_FACIAL_MATERIALS: Dict[str, Dict[str, Any]] = {
    "eye_sclera": {
        "semantic_group": "face_detail",
        "ramp": ["#CFD5DF", "#EAEFF6"],
        "roughness": 0.22,
        "porosity": 0.08,
        "metallic": 0.0,
        "tint_mask": 0.0,
        "thin_feature": True,
        "protect_outline": True,
        "keep_micro_detail": True,
        "priority": 4,
    },
    "eye_iris": {
        "semantic_group": "face_detail",
        "ramp": ["#121620", "#222A3A"],
        "roughness": 0.14,
        "porosity": 0.04,
        "metallic": 0.0,
        "tint_mask": 0.0,
        "thin_feature": True,
        "protect_outline": True,
        "keep_micro_detail": True,
        "priority": 5,
    },
}


def _apply_body_build_morph(
    body_obj: Any,
    rig_obj: Any,
    dom_bones: Sequence[str],
    build_name: str,
    raw_z_min: float,
    raw_h: float,
) -> None:
    """
    Apply rest-space physique modulation (`body_build`) cleanly to `body_obj` BEFORE
    cloning garment shells. Scales limb thickness radially around each bone's centerline
    segment `(head_local -> tail_local)` so rig joint sockets NEVER shift or break.
    """
    from mathutils import Vector

    cfg = BODY_BUILD_PRESETS.get(str(build_name).strip().lower())
    if not cfg:
        return

    arm_scale = float(cfg.get("arm_radial", 1.0))
    leg_scale = float(cfg.get("leg_radial", 1.0))
    sh_x = float(cfg.get("shoulder_x", 1.0))
    ch_x = float(cfg.get("chest_x", 1.0))
    ch_y = float(cfg.get("chest_y", 1.0))
    bust_y = float(cfg.get("bust_boost_y", 0.0))
    wa_x = float(cfg.get("waist_x", 1.0))
    wa_y = float(cfg.get("waist_y", 1.0))
    hi_x = float(cfg.get("hip_x", 1.0))
    hi_y = float(cfg.get("hip_y", 1.0))

    bones = rig_obj.data.bones
    bone_segs: Dict[str, Tuple[Any, Any, float]] = {}
    for b in bones:
        axis = b.tail_local - b.head_local
        ln = float(axis.length)
        if ln > 1e-5:
            bone_segs[b.name] = (b.head_local.copy(), axis / ln, ln)

    def _gauss(val: float, mu: float, sig: float) -> float:
        return math.exp(-(((val - mu) / max(1e-4, sig)) ** 2))

    me = body_obj.data
    for idx, v in enumerate(me.vertices):
        bn = dom_bones[idx] if idx < len(dom_bones) else ""
        bn_l = bn.lower()
        co = v.co.copy()
        zn = (co.z - raw_z_min) / max(0.1, raw_h)

        # Preserve head, neck, hands, and boot soles cleanly for G-6 & ground contact
        if any(k in bn_l for k in ("head", "neck", "hand", "thumb", "f_", "foot", "toe")):
            continue
        if co.z <= raw_z_min + 0.025:
            continue

        # 1. Radial bone-axis scaling for arms & legs (zero joint socket drift!)
        if any(k in bn_l for k in ("upper_arm", "forearm")) and bn in bone_segs:
            h_pt, ax_u, seg_l = bone_segs[bn]
            rel = co - h_pt
            proj_t = max(0.0, min(seg_l, float(rel.dot(ax_u))))
            proj_pt = h_pt + ax_u * proj_t
            rad = co - proj_pt
            # Smoothly taper radial morph near shoulder socket (t < 0.04m)
            socket_blend = min(1.0, proj_t / 0.055) if "upper_arm" in bn_l else 1.0
            eff_s = 1.0 + (arm_scale - 1.0) * socket_blend
            v.co = proj_pt + rad * eff_s
            continue

        if any(k in bn_l for k in ("thigh", "shin")) and bn in bone_segs:
            h_pt, ax_u, seg_l = bone_segs[bn]
            rel = co - h_pt
            proj_t = max(0.0, min(seg_l, float(rel.dot(ax_u))))
            proj_pt = h_pt + ax_u * proj_t
            rad = co - proj_pt
            # Blend hip taper at top of thigh smoothly into hip_x/hip_y
            eff_s = leg_scale
            if "thigh" in bn_l and zn > 0.44:
                w_hip = _gauss(zn, 0.50, 0.055)
                eff_s = leg_scale * (1.0 - 0.55 * w_hip) + hi_x * (0.55 * w_hip)
            new_co = proj_pt + rad * eff_s
            if new_co.z < raw_z_min + 0.02:
                new_co.z = co.z
            v.co = new_co
            continue

        # 2. Smooth torso/shoulder/waist/hip contour morph (strictly inside |x| <= 0.28)
        if abs(co.x) <= 0.28 and 0.44 <= zn <= 0.87:
            edge_fade = 1.0 if abs(co.x) <= 0.20 else max(0.0, 1.0 - (abs(co.x) - 0.20) / 0.08)
            w_sh = _gauss(zn, 0.80, 0.055)
            w_ch = _gauss(zn, 0.73, 0.065)
            w_wa = _gauss(zn, 0.62, 0.055)
            w_hi = _gauss(zn, 0.51, 0.055)

            dx_s = (
                (sh_x - 1.0) * w_sh
                + (ch_x - 1.0) * w_ch * 0.75
                + (wa_x - 1.0) * w_wa
                + (hi_x - 1.0) * w_hi
            )
            dy_s = (
                (ch_y - 1.0) * (w_ch + 0.4 * w_sh)
                + (wa_y - 1.0) * w_wa
                + (hi_y - 1.0) * w_hi
            )
            sx = max(0.68, min(1.30, 1.0 + dx_s * edge_fade))
            sy = max(0.72, min(1.28, 1.0 + dy_s * edge_fade))
            co.x *= sx
            co.y *= sy
            # Subtle anterior chest contour on female builds (-Y is front!)
            if bust_y > 0.0 and co.y < -0.02 and 0.68 <= zn <= 0.79:
                w_b = _gauss(zn, 0.735, 0.032) * _gauss(abs(co.x), 0.065, 0.052)
                co.y -= bust_y * w_b
            v.co = co

    me.update()


def _match_bone_patterns(bone_name: str, patterns: Sequence[str]) -> bool:
    for pat in patterns:
        p = str(pat)
        if p.endswith("*"):
            if bone_name.startswith(p[:-1]):
                return True
        elif p.startswith("*"):
            if bone_name.endswith(p[1:]):
                return True
        elif bone_name == p:
            return True
    return False


def _point_matches_bounds(pt: Tuple[float, float, float], rule: Dict[str, Any]) -> bool:
    x, y, z = pt
    xr = rule.get("x_range")
    if isinstance(xr, (list, tuple)) and len(xr) == 2 and not (float(xr[0]) <= x <= float(xr[1])):
        return False
    yr = rule.get("y_range")
    if isinstance(yr, (list, tuple)) and len(yr) == 2 and not (float(yr[0]) <= y <= float(yr[1])):
        return False
    zr = rule.get("z_range")
    if isinstance(zr, (list, tuple)) and len(zr) == 2 and not (float(zr[0]) <= z <= float(zr[1])):
        return False
    ax_max = rule.get("abs_x_max")
    if ax_max is not None and abs(x) > float(ax_max):
        return False
    ax_min = rule.get("abs_x_min")
    if ax_min is not None and abs(x) < float(ax_min):
        return False
    return True


def _get_dominant_bones_per_vertex(mesh_obj: Any) -> Tuple[List[str], List[Dict[str, float]]]:
    vg_names = {g.index: g.name for g in mesh_obj.vertex_groups}
    dom_bones: List[str] = []
    weights_list: List[Dict[str, float]] = []
    for v in mesh_obj.data.vertices:
        wmap: Dict[str, float] = {}
        best_name = ""
        best_w = -1.0
        for g in v.groups:
            bname = vg_names.get(g.group, "")
            if not bname:
                continue
            w = float(g.weight)
            wmap[bname] = w
            if w > best_w:
                best_w = w
                best_name = bname
        dom_bones.append(best_name)
        weights_list.append(wmap)
    return dom_bones, weights_list


def _default_bone_map(rig_obj: Any) -> Dict[str, str]:
    bnames = set(rig_obj.data.bones.keys())

    def pick(*cands: str) -> str:
        for c in cands:
            if c in bnames:
                return c
        return ""

    return {
        "hips": pick("DEF-hips", "hips", "Hips", "pelvis"),
        "spine": pick("DEF-spine.001", "spine", "Spine"),
        "chest": pick("DEF-spine.003", "DEF-spine.002", "chest", "Spine2"),
        "neck": pick("DEF-neck", "neck", "Neck"),
        "head": pick("DEF-head", "head", "Head"),
        "shoulder_l": pick("DEF-shoulder.L", "shoulder.L"),
        "upper_arm_l": pick("DEF-upper_arm.L", "upper_arm.L", "LeftArm"),
        "forearm_l": pick("DEF-forearm.L", "forearm.L", "LeftForeArm"),
        "hand_l": pick("DEF-hand.L", "hand.L", "LeftHand"),
        "shoulder_r": pick("DEF-shoulder.R", "shoulder.R"),
        "upper_arm_r": pick("DEF-upper_arm.R", "upper_arm.R", "RightArm"),
        "forearm_r": pick("DEF-forearm.R", "forearm.R", "RightForeArm"),
        "hand_r": pick("DEF-hand.R", "hand.R", "RightHand"),
        "thigh_l": pick("DEF-thigh.L", "thigh.L", "LeftUpLeg"),
        "shin_l": pick("DEF-shin.L", "shin.L", "LeftLeg"),
        "foot_l": pick("DEF-foot.L", "foot.L", "LeftFoot"),
        "toe_l": pick("DEF-toe.L", "toe.L", "LeftToeBase"),
        "thigh_r": pick("DEF-thigh.R", "thigh.R", "RightUpLeg"),
        "shin_r": pick("DEF-shin.R", "shin.R", "RightLeg"),
        "foot_r": pick("DEF-foot.R", "foot.R", "RightFoot"),
        "toe_r": pick("DEF-toe.R", "toe.R", "RightToeBase"),
    }


def bind_action_safe(rig_obj: Any, action_name: str) -> Any:
    """Assign a Blender 5.x slotted Action cleanly to `rig_obj`."""
    import bpy

    act = bpy.data.actions.get(action_name)
    if act is None:
        raise KeyError(f"glTF Action '{action_name}' not found in loaded actions.")
    if rig_obj.animation_data is None:
        rig_obj.animation_data_create()
    rig_obj.animation_data.action = act
    if hasattr(rig_obj.animation_data, "action_slot") and hasattr(act, "slots") and len(act.slots) > 0:
        chosen = None
        for sl in act.slots:
            if getattr(sl, "target_id_type", "") == "OBJECT":
                chosen = sl
                break
        rig_obj.animation_data.action_slot = chosen if chosen is not None else act.slots[0]
    return act


def _bind_object_rigid_to_bone(
    mesh_obj: Any,
    rig_obj: Any,
    bone_name: str,
) -> None:
    """Bind all vertices of `mesh_obj` with weight 1.0 to `bone_name` via Armature modifier."""
    mesh_obj.parent = rig_obj
    mesh_obj.matrix_parent_inverse.identity()
    mesh_obj.vertex_groups.clear()
    vg = mesh_obj.vertex_groups.new(name=bone_name)
    all_idx = list(range(len(mesh_obj.data.vertices)))
    if all_idx:
        vg.add(all_idx, 1.0, "REPLACE")
    mod = mesh_obj.modifiers.new(name="Armature", type="ARMATURE")
    mod.object = rig_obj


def _upgrade_segmented_mannequin_to_continuous_humanoid(
    body_obj: Any,
    rig_obj: Any,
    dom_bones: Sequence[str],
    bone_map: Dict[str, str],
    body_build_name: str,
    foundry_cfg: Dict[str, Any],
) -> bool:
    """
    Universal segmented-mannequin-to-continuous-humanoid mesh upgrade (100% geometry-signal driven):
    When an imported humanoid rig consists of disconnected wooden ball-joint capsules (> 12 mesh
    islands), replace the segmented torso rings, pelvis briefs block, hip/thigh/knee/shin balls,
    and deltoid/bicep/elbow/forearm/wrist balls with smooth, continuous, quad-ring skinned tubes
    calibrated to the morphed physique while preserving the head (smoothly subdivided), neck,
    articulated hands/fingers, and grounded feet/soles untouched.
    Also aligns axial ring stations to any declared `x_range` / `z_range` material boundaries so
    cyber-limb plates, servo joints, belts, and boot tops have razor-straight perpendicular seams.
    """
    import bmesh
    from mathutils import Vector

    if not bool(foundry_cfg.get("continuous_humanoid_limbs", True)):
        return False

    me = body_obj.data
    vg_idx = {g.name: g.index for g in body_obj.vertex_groups}
    req_keys = (
        "hips", "spine", "chest", "head",
        "shoulder_l", "upper_arm_l", "forearm_l", "hand_l",
        "shoulder_r", "upper_arm_r", "forearm_r", "hand_r",
        "thigh_l", "shin_l", "foot_l", "thigh_r", "shin_r", "foot_r",
    )
    if not all(bone_map.get(k) and bone_map[k] in rig_obj.data.bones for k in req_keys):
        return False

    bm = bmesh.new()
    bm.from_mesh(me)
    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    bm.faces.ensure_lookup_table()

    # Count disconnected islands (self-calibrating segmented-mannequin detector)
    visited = set()
    islands: List[List[Any]] = []
    for v in bm.verts:
        if v.index in visited:
            continue
        stack = [v]
        comp: List[Any] = []
        visited.add(v.index)
        while stack:
            cur = stack.pop()
            comp.append(cur)
            for e in cur.link_edges:
                nb = e.other_vert(cur)
                if nb.index not in visited:
                    visited.add(nb.index)
                    stack.append(nb)
        islands.append(comp)

    if len(islands) <= 12:
        bm.free()
        return False

    cfg_b = BODY_BUILD_PRESETS.get(str(body_build_name).strip().lower()) or {}
    arm_scale = float(cfg_b.get("arm_radial", 1.0))
    leg_scale = float(cfg_b.get("leg_radial", 1.0))
    sh_x = float(cfg_b.get("shoulder_x", 1.0))
    ch_x = float(cfg_b.get("chest_x", 1.0))
    ch_y = float(cfg_b.get("chest_y", 1.0))
    bust_y = float(cfg_b.get("bust_boost_y", 0.0))
    wa_x = float(cfg_b.get("waist_x", 1.0))
    wa_y = float(cfg_b.get("waist_y", 1.0))
    hi_x = float(cfg_b.get("hip_x", 1.0))
    hi_y = float(cfg_b.get("hip_y", 1.0))

    bones = rig_obj.data.bones
    b_hips = bones[bone_map["hips"]]
    b_sp1 = bones[bone_map["spine"]]
    b_sp2 = bones.get("DEF-spine.002") or b_sp1
    b_sp3 = bones[bone_map["chest"]]
    b_head = bone_map["head"]
    b_neck = bone_map.get("neck", "DEF-neck")

    def _merge_stations(base_pts: Sequence[float], extra_pts: Sequence[float], lo: float, hi: float, min_gap: float = 0.007) -> List[float]:
        pts = sorted([p for p in list(base_pts) + list(extra_pts) if lo <= p <= hi])
        if not pts or abs(pts[0] - lo) > min_gap:
            pts.insert(0, lo)
        if abs(pts[-1] - hi) > min_gap:
            pts.append(hi)
        # Keep extra boundary cuts exact while collapsing close base stations
        extra_set = [p for p in extra_pts if lo <= p <= hi]
        out: List[float] = []
        for p in pts:
            if not out:
                out.append(p)
            elif p - out[-1] >= min_gap:
                out.append(p)
            else:
                # Prefer exact declared boundary cut over heuristic station
                if any(abs(p - ep) < 1e-4 for ep in extra_set) and not any(abs(out[-1] - ep) < 1e-4 for ep in extra_set):
                    out[-1] = p
        return out

    # Collect declared x_range / z_range cut planes from spec body_regions & garment_shells
    arm_extra_x: List[float] = []
    leg_extra_z: List[float] = []
    torso_extra_z: List[float] = []
    for rule in foundry_cfg.get("body_regions") or []:
        rb = " ".join(str(x).lower() for x in (rule.get("bones") or []))
        xr = rule.get("x_range")
        if isinstance(xr, (list, tuple)) and len(xr) == 2:
            if any(k in rb for k in ("arm", "shoulder", "hand")):
                for xv in xr:
                    arm_extra_x.append(abs(float(xv)))
        zr = rule.get("z_range")
        if isinstance(zr, (list, tuple)) and len(zr) == 2:
            if any(k in rb for k in ("shin", "thigh", "foot")):
                for zv in zr:
                    leg_extra_z.append(float(zv))
            if any(k in rb for k in ("hips", "spine")):
                for zv in zr:
                    torso_extra_z.append(float(zv))
    for sh_cfg in foundry_cfg.get("garment_shells") or []:
        scuts = sh_cfg.get("sleeve_cuts") or {}
        if isinstance(scuts, dict):
            for xv in scuts.values():
                arm_extra_x.append(abs(float(xv)))
        zr = sh_cfg.get("z_range")
        if isinstance(zr, (list, tuple)) and len(zr) == 2:
            for zv in zr:
                torso_extra_z.append(float(zv))

    # Measure real morphed torso silhouette radii from existing body vertices BEFORE deleting islands
    torso_verts = [
        v.co.copy()
        for v in bm.verts
        if abs(v.co.x) <= 0.24 and 0.84 <= v.co.z <= 1.44
    ]

    def _sample_torso_radius(z_val: float, theta: float) -> Tuple[float, float, float]:
        # Sample outer envelope of morphed torso near (z_val, theta) so all 6 body builds stay faithful
        ct, st = math.cos(theta), math.sin(theta)
        # Anatomical baseline torso ellipse scaled by build presets
        t_ch = max(0.0, min(1.0, (z_val - 1.12) / 0.26))
        t_hi = max(0.0, min(1.0, (1.14 - z_val) / 0.22))
        rx_base = (0.128 * wa_x) * (1.0 - 0.55 * t_ch) + (0.162 * ch_x * (0.6 + 0.4 * sh_x)) * (0.55 * t_ch)
        rx_base += (0.148 * hi_x - 0.128 * wa_x) * (t_hi ** 1.2)
        ry_front = (0.106 * wa_y) * (1.0 - 0.5 * t_ch) + (0.126 * ch_y) * (0.5 * t_ch) + (0.012 * hi_y) * t_hi
        ry_back = (0.096 * wa_y) * (1.0 - 0.5 * t_ch) + (0.118 * ch_y) * (0.5 * t_ch) + (0.018 * hi_y) * t_hi
        if bust_y > 0.0 and st < 0.0 and 1.24 <= z_val <= 1.40:
            w_b = math.exp(-(((z_val - 1.32) / 0.055) ** 2)) * (abs(st) ** 1.3)
            ry_front += bust_y * 0.9 * w_b

        y_off = 0.008 - 0.006 * t_ch
        ry_use = ry_front if st < 0.0 else ry_back
        base_r = math.hypot(rx_base * ct, ry_use * st)

        # Blend with measured morphed vertex hull if present at this z-band
        best_proj = 0.0
        for p in torso_verts:
            if abs(p.z - z_val) > 0.052:
                continue
            dx = p.x
            dy = p.y - y_off
            pl = math.hypot(dx, dy)
            if pl < 0.04:
                continue
            cos_d = (dx * ct + dy * st) / pl
            if cos_d > 0.91:
                best_proj = max(best_proj, pl)
        if best_proj > 0.06:
            r_final = max(base_r * 0.94, min(base_r * 1.14, 0.52 * base_r + 0.48 * best_proj))
        else:
            r_final = base_r
        # Slight anatomical flattening at front abs & subtle lumbar/rib shaping
        ux, uy = ct * r_final, y_off + st * r_final
        return ux, uy, z_val

    # 1. Identify islands to DELETE (segmented stomach rings, pelvis briefs, thigh/knee/shin capsules,
    #    and upper_arm/elbow/forearm/wrist balls) while preserving head+upper-chest, hands/fingers, and feet!
    head_chest_island = None
    max_head_cnt = -1
    for comp in islands:
        hcnt = sum(1 for v in comp if dom_bones[v.index] == b_head)
        if hcnt > max_head_cnt:
            max_head_cnt = hcnt
            head_chest_island = comp
    head_chest_set = set(head_chest_island or [])

    keep_hand_foot_tokens = ("hand", "thumb", "f_", "foot", "toe")
    replace_body_tokens = ("hips", "spine.001", "spine.002", "thigh", "shin", "upper_arm", "forearm")
    del_verts_set = set()
    for comp in islands:
        if comp is head_chest_island:
            continue
        b_counts: Dict[str, int] = {}
        for v in comp:
            bn = dom_bones[v.index]
            b_counts[bn] = b_counts.get(bn, 0) + 1
        top_b = max(b_counts.items(), key=lambda kv: kv[1])[0].lower()
        # Keep articulated hands/fingers, feet/boot soles, and neck collar intact
        if any(tok in top_b for tok in keep_hand_foot_tokens) or "neck" in top_b or "head" in top_b:
            continue
        if any(tok in top_b for tok in replace_body_tokens):
            del_verts_set.update(comp)

    # Trim lower chest overhang of head_chest_island below z < 1.355 so continuous torso bridges smoothly
    del_faces = [f for f in bm.faces if any(v in del_verts_set for v in f.verts)]
    for f in bm.faces:
        if all(v in head_chest_set for v in f.verts):
            fc = f.calc_center_median()
            if fc.z < 1.355 and abs(fc.x) < 0.22:
                del_faces.append(f)
    if del_faces:
        bmesh.ops.delete(bm, geom=list(set(del_faces)), context="FACES")

    # Remove orphaned isolated vertices left after face deletion
    orphan_vs = [v for v in bm.verts if len(v.link_faces) == 0]
    if orphan_vs:
        bmesh.ops.delete(bm, geom=orphan_vs, context="VERTS")

    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    deform_layer = bm.verts.layers.deform.verify()

    # 2. Smooth 1x subdivision on DEF-head faces so cranium, cheeks & jawline are silky-smooth (not an octagon!)
    gi_head = vg_idx.get(b_head)
    if gi_head is not None:
        head_edge_set = set()
        for f in bm.faces:
            if all((gi_head in v[deform_layer] and v[deform_layer][gi_head] >= 0.45 and v.co.z >= 1.565) for v in f.verts):
                for e in f.edges:
                    head_edge_set.add(e)
        if head_edge_set:
            bmesh.ops.subdivide_edges(
                bm,
                edges=list(head_edge_set),
                cuts=1,
                smooth=0.52,
                use_grid_fill=True,
            )

    def _set_weights(v: Any, wdict: Dict[str, float]) -> None:
        dv = v[deform_layer]
        dv.clear()
        clean = {vg_idx[k]: float(val) for k, val in wdict.items() if k in vg_idx and val > 1e-4}
        tot = sum(clean.values())
        if tot > 1e-6:
            for gi, val in clean.items():
                dv[gi] = val / tot

    def _smooth_step(a: float, b: float, x: float) -> float:
        t = max(0.0, min(1.0, (x - a) / max(1e-6, b - a)))
        return t * t * (3.0 - 2.0 * t)

    def _add_quad_tube(
        rings_coords: List[List[Tuple[float, float, float]]],
        rings_weights: List[List[Dict[str, float]]],
        cap_bottom: bool = False,
        cap_top: bool = False,
    ) -> None:
        n_r = len(rings_coords)
        n_s = len(rings_coords[0])
        bm_rings: List[List[Any]] = []
        for ri in range(n_r):
            row: List[Any] = []
            for si in range(n_s):
                v = bm.verts.new(Vector(rings_coords[ri][si]))
                _set_weights(v, rings_weights[ri][si])
                row.append(v)
            bm_rings.append(row)
        for ri in range(n_r - 1):
            r0 = bm_rings[ri]
            r1 = bm_rings[ri + 1]
            for si in range(n_s):
                sn = (si + 1) % n_s
                try:
                    f = bm.faces.new((r0[si], r0[sn], r1[sn], r1[si]))
                    f.smooth = True
                except ValueError:
                    pass
        if cap_bottom:
            c_co = sum((v.co for v in bm_rings[0]), Vector((0.0, 0.0, 0.0))) / float(n_s)
            vc = bm.verts.new(c_co)
            _set_weights(vc, rings_weights[0][0])
            for si in range(n_s):
                sn = (si + 1) % n_s
                try:
                    f = bm.faces.new((bm_rings[0][sn], bm_rings[0][si], vc))
                    f.smooth = True
                except ValueError:
                    pass
        if cap_top:
            c_co = sum((v.co for v in bm_rings[-1]), Vector((0.0, 0.0, 0.0))) / float(n_s)
            vc = bm.verts.new(c_co)
            _set_weights(vc, rings_weights[-1][0])
            for si in range(n_s):
                sn = (si + 1) % n_s
                try:
                    f = bm.faces.new((bm_rings[-1][si], bm_rings[-1][sn], vc))
                    f.smooth = True
                except ValueError:
                    pass

    # 3. Continuous Seamless Torso + Tailored Pelvis Saddle (z = 0.875 .. 1.445)
    #    ZERO horizontal stomach gap, ZERO flat pelvis-shelf step, ZERO back chevron!
    torso_base_z = [
        0.875, 0.905, 0.938, 0.972, 1.005, 1.034, 1.062,
        1.098, 1.140, 1.185, 1.230, 1.275, 1.320, 1.365, 1.410, 1.445,
    ]
    torso_zs = _merge_stations(torso_base_z, torso_extra_z, 0.875, 1.445, min_gap=0.008)
    n_tseg = 24
    raw_torso_rings: List[List[Tuple[float, float, float]]] = []
    for zv in torso_zs:
        ring_pts: List[Tuple[float, float, float]] = []
        # Smoothly round pelvis bottom (z = 0.875..0.955) inward into the two upper thighs so there is
        # ZERO horizontal Lego/box shelf at the hips or seat!
        pelvis_round = _smooth_step(0.955, 0.875, zv)
        pelvis_x_taper = 1.0 - 0.14 * (pelvis_round ** 1.4)
        pelvis_y_taper = 1.0 - 0.24 * (pelvis_round ** 1.2)
        # Gently narrow upper trapezius (z > 1.39) so collar/neck join is seamless
        upper_taper = 1.0 - 0.12 * _smooth_step(1.385, 1.445, zv)
        for si in range(n_tseg):
            th = (2.0 * math.pi * si) / float(n_tseg)
            ux, uy, uz = _sample_torso_radius(min(zv, 1.395), th)
            if zv < 0.945 and abs(math.cos(th)) < 0.42:
                uy *= (1.0 - 0.28 * pelvis_round)
            ring_pts.append((ux * pelvis_x_taper * upper_taper, uy * pelvis_y_taper * upper_taper, uz))
        raw_torso_rings.append(ring_pts)

    # 2-pass vertical smoothing across z-rings guarantees silky continuity across z=1.24m
    for _ in range(2):
        sm_rings = [list(r) for r in raw_torso_rings]
        for ri in range(1, len(raw_torso_rings) - 1):
            for si in range(n_tseg):
                p0 = raw_torso_rings[ri - 1][si]
                p1 = raw_torso_rings[ri][si]
                p2 = raw_torso_rings[ri + 1][si]
                sm_rings[ri][si] = (
                    0.22 * p0[0] + 0.56 * p1[0] + 0.22 * p2[0],
                    0.22 * p0[1] + 0.56 * p1[1] + 0.22 * p2[1],
                    p1[2],
                )
        raw_torso_rings = sm_rings

    b_hips_n = bone_map["hips"]
    b_sp1_n = bone_map["spine"]
    b_sp2_n = "DEF-spine.002" if "DEF-spine.002" in vg_idx else b_sp1_n
    b_sp3_n = bone_map["chest"]
    b_th_l_n = bone_map["thigh_l"]
    b_th_r_n = bone_map["thigh_r"]

    torso_weights: List[List[Dict[str, float]]] = []
    for ri, zv in enumerate(torso_zs):
        w_row: List[Dict[str, float]] = []
        for si in range(n_tseg):
            px, py, _ = raw_torso_rings[ri][si]
            wd: Dict[str, float] = {}
            if zv <= 0.97:
                # Pelvis saddle: hips + gentle hip-socket thigh blend at outer lower hips
                w_th = 0.28 * _smooth_step(0.95, 0.855, zv) * _smooth_step(0.03, 0.11, abs(px))
                wd[b_hips_n] = 1.0 - w_th
                if w_th > 1e-3:
                    wd[b_th_l_n if px >= 0.0 else b_th_r_n] = w_th
            elif zv <= 1.08:
                t = _smooth_step(0.97, 1.08, zv)
                wd[b_hips_n] = 1.0 - t
                wd[b_sp1_n] = t
            elif zv <= 1.21:
                t = _smooth_step(1.08, 1.21, zv)
                wd[b_sp1_n] = 1.0 - t
                wd[b_sp2_n] = t
            else:
                t = _smooth_step(1.21, 1.35, zv)
                wd[b_sp2_n] = 1.0 - t
                wd[b_sp3_n] = t
            w_row.append(wd)
        torso_weights.append(w_row)
    _add_quad_tube(raw_torso_rings, torso_weights, cap_bottom=True, cap_top=False)

    # 4. Left & Right Continuous Tailored Trouser / Leg Tubes (z = 0.102 .. 0.985)
    #    Seamless hip-to-thigh trouser drape (ZERO flat hip shelf, ZERO knee ball-joints!)
    leg_base_z = [
        0.102, 0.145, 0.195, 0.235, 0.295, 0.360, 0.425, 0.475,
        0.515, 0.548, 0.595, 0.660, 0.730, 0.800, 0.865, 0.920, 0.960, 0.990,
    ]
    leg_zs = _merge_stations(leg_base_z, leg_extra_z, 0.102, 0.990, min_gap=0.008)
    n_lseg = 16

    for side, th_k, sh_k, ft_k in (
        (1.0, "thigh_l", "shin_l", "foot_l"),
        (-1.0, "thigh_r", "shin_r", "foot_r"),
    ):
        b_th = bones[bone_map[th_k]]
        b_sh = bones[bone_map[sh_k]]
        th_n, sh_n, ft_n = bone_map[th_k], bone_map[sh_k], bone_map[ft_k]
        z_hip = float(b_th.head_local.z)
        z_knee = float(b_th.tail_local.z)
        z_ank = float(b_sh.tail_local.z)
        x_hip = float(b_th.head_local.x)
        y_hip = float(b_th.head_local.y)
        y_knee = float(b_th.tail_local.y)
        y_ank = float(b_sh.tail_local.y)

        leg_rings: List[List[Tuple[float, float, float]]] = []
        leg_w_rings: List[List[Dict[str, float]]] = []

        for zv in leg_zs:
            if zv >= z_knee:
                u = max(0.0, min(1.0, (zv - z_knee) / max(1e-4, z_hip - z_knee)))
                # Smooth hip/glute flare above z=0.80 so upper thigh merges continuously into hip contour!
                u_hip = _smooth_step(0.76, 0.96, zv)
                cx = x_hip * (1.0 - 0.18 * u_hip)
                cy = y_knee * (1.0 - u) + y_hip * u + 0.004 * math.sin(u * math.pi)
                rx = (0.060 + 0.017 * (u ** 1.05) + 0.008 * u_hip) * leg_scale * (0.60 + 0.40 * hi_x if u > 0.55 else 1.0)
                ry = (0.064 + 0.022 * (u ** 1.05) + 0.014 * u_hip) * leg_scale * (0.60 + 0.40 * hi_y if u > 0.55 else 1.0)
                # Gently tuck top ring (z > 0.945) inside waist under belt
                if zv > 0.945:
                    t_top = _smooth_step(0.945, 0.990, zv)
                    rx *= (1.0 - 0.18 * t_top)
                    ry *= (1.0 - 0.18 * t_top)
            else:
                u = max(0.0, min(1.0, (zv - z_ank) / max(1e-4, z_knee - z_ank)))
                cx = x_hip
                cy = y_ank * (1.0 - u) + y_knee * u + 0.010 * math.sin(u * math.pi)
                calf_swell = 0.006 * math.exp(-(((u - 0.62) / 0.26) ** 2))
                rx = (0.048 + 0.012 * u + calf_swell) * leg_scale
                ry = (0.053 + 0.011 * u + calf_swell * 1.25) * leg_scale

            # Subtle biker trouser knee-pad contour around knee (no concave crease!)
            knee_bump = 0.0025 * math.exp(-(((zv - z_knee) / 0.036) ** 2))

            ring_pts: List[Tuple[float, float, float]] = []
            w_row: List[Dict[str, float]] = []

            # Smooth dual-bone skinning weights across hip, knee, and ankle
            if zv >= z_hip - 0.075:
                w_h = 0.72 * _smooth_step(z_hip - 0.075, z_hip + 0.045, zv)
                wd_base = {b_hips_n: w_h, th_n: 1.0 - w_h}
            elif abs(zv - z_knee) <= 0.065:
                t_k = _smooth_step(z_knee - 0.065, z_knee + 0.065, zv)
                wd_base = {th_n: t_k, sh_n: 1.0 - t_k}
            elif zv > z_knee:
                wd_base = {th_n: 1.0}
            elif zv <= z_ank + 0.055:
                t_a = _smooth_step(z_ank, z_ank + 0.055, zv)
                wd_base = {sh_n: t_a, ft_n: 1.0 - t_a}
            else:
                wd_base = {sh_n: 1.0}

            for si in range(n_lseg):
                th = (2.0 * math.pi * si) / float(n_lseg)
                ct, st = math.cos(th), math.sin(th)
                px = cx + ct * rx
                py = cy + st * ry
                if st < 0.0:
                    py -= knee_bump * (-st)
                # Prevent inner-thigh crossover below groin while letting upper hip join cleanly
                if zv < 0.88:
                    if side > 0.0:
                        px = max(0.004, px)
                    else:
                        px = min(-0.004, px)
                ring_pts.append((px, py, zv))
                w_row.append(dict(wd_base))
            leg_rings.append(ring_pts)
            leg_w_rings.append(w_row)
        _add_quad_tube(leg_rings, leg_w_rings, cap_bottom=False, cap_top=True)

    # 5. Left & Right Continuous Anatomical / Cybernetic Arm Tubes (|x| = 0.145 .. 0.750)
    #    Exact perpendicular quad-rings at every declared x_range cut -> ZERO saw-tooth triangles!
    arm_base_x = [
        0.145, 0.180, 0.215, 0.245, 0.295, 0.340, 0.390, 0.435,
        0.466, 0.495, 0.540, 0.595, 0.650, 0.695, 0.735, 0.752,
    ]
    arm_xs = _merge_stations(arm_base_x, arm_extra_x, 0.145, 0.752, min_gap=0.007)
    n_aseg = 16

    for side, sh_k, ua_k, fa_k, hd_k in (
        (1.0, "shoulder_l", "upper_arm_l", "forearm_l", "hand_l"),
        (-1.0, "shoulder_r", "upper_arm_r", "forearm_r", "hand_r"),
    ):
        b_ua = bones[bone_map[ua_k]]
        b_fa = bones[bone_map[fa_k]]
        sh_n, ua_n, fa_n, hd_n = bone_map[sh_k], bone_map[ua_k], bone_map[fa_k], bone_map[hd_k]
        ax_sh = abs(float(b_ua.head_local.x))
        ax_el = abs(float(b_ua.tail_local.x))
        ax_wr = abs(float(b_fa.tail_local.x))
        y_sh, z_sh = float(b_ua.head_local.y), float(b_ua.head_local.z)
        y_el, z_el = float(b_ua.tail_local.y), float(b_ua.tail_local.z)
        y_wr, z_wr = float(b_fa.tail_local.y), float(b_fa.tail_local.z)

        arm_rings: List[List[Tuple[float, float, float]]] = []
        arm_w_rings: List[List[Dict[str, float]]] = []

        for ax in arm_xs:
            if ax <= ax_el:
                u = max(0.0, min(1.0, (ax - ax_sh) / max(1e-4, ax_el - ax_sh)))
                cy = y_sh * (1.0 - u) + y_el * u
                cz = z_sh * (1.0 - u) + z_el * u
                # Sculpted anatomical deltoid cap -> bicep/tricep swell -> smooth elbow
                deltoid = 0.015 * math.exp(-(((ax - (ax_sh + 0.025)) / 0.068) ** 2))
                bicep = 0.008 * math.exp(-(((u - 0.56) / 0.28) ** 2))
                socket_in = _smooth_step(0.142, 0.195, ax)
                ry = (0.043 + 0.006 * (1.0 - u) + deltoid * 0.9 + bicep * 0.8) * (0.86 + 0.14 * socket_in) * arm_scale
                rz = (0.042 + 0.009 * (1.0 - u) + deltoid * 1.15 + bicep * 1.05) * (0.86 + 0.14 * socket_in) * arm_scale
                # Slight natural deltoid elevation at top of shoulder
                cz += 0.010 * math.exp(-(((ax - (ax_sh + 0.012)) / 0.065) ** 2))
            else:
                u = max(0.0, min(1.0, (ax - ax_el) / max(1e-4, ax_wr - ax_el)))
                cy = y_el * (1.0 - u) + y_wr * u
                cz = z_el * (1.0 - u) + z_wr * u
                # Sculpted brachioradialis upper forearm tapering smoothly into wrist
                fore_swell = 0.0065 * math.exp(-(((u - 0.28) / 0.26) ** 2))
                ry = (0.043 * (1.0 - 0.30 * u) + fore_swell) * arm_scale
                rz = (0.041 * (1.0 - 0.34 * u) + fore_swell * 0.85) * arm_scale

            # Smooth dual-bone weights across shoulder, elbow, and wrist
            if ax <= ax_sh + 0.045:
                t_s = _smooth_step(0.145, ax_sh + 0.045, ax)
                wd_base = {sh_n: 1.0 - t_s, ua_n: t_s}
            elif abs(ax - ax_el) <= 0.048:
                t_e = _smooth_step(ax_el - 0.048, ax_el + 0.048, ax)
                wd_base = {ua_n: 1.0 - t_e, fa_n: t_e}
            elif ax < ax_el:
                wd_base = {ua_n: 1.0}
            elif ax >= ax_wr - 0.032:
                t_w = _smooth_step(ax_wr - 0.032, ax_wr + 0.014, ax)
                wd_base = {fa_n: 1.0 - t_w, hd_n: t_w}
            else:
                wd_base = {fa_n: 1.0}

            ring_pts: List[Tuple[float, float, float]] = []
            w_row: List[Dict[str, float]] = []
            for si in range(n_aseg):
                th = (2.0 * math.pi * si) / float(n_aseg)
                # Keep face winding outward for both +X and -X arms
                ang = th if side > 0.0 else -th
                py = cy + math.cos(ang) * ry
                pz = cz + math.sin(ang) * rz
                ring_pts.append((side * ax, py, pz))
                w_row.append(dict(wd_base))
            arm_rings.append(ring_pts)
            arm_w_rings.append(w_row)
        _add_quad_tube(arm_rings, arm_w_rings, cap_bottom=True, cap_top=True)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    for f in bm.faces:
        f.smooth = True
    bm.to_mesh(me)
    bm.free()
    me.update()
    return True


def _build_swept_hair_mesh(
    body_obj: Any,
    dom_bones: Sequence[str],
    att_cfg: Dict[str, Any],
) -> Tuple[Any, List[str], List[int]]:
    """
    Build a sculpted medium-long parted curtain hairstyle wrapping organically around the
    cranium, framing the temples/cheekbones outside the brow, and flowing smoothly down the
    back of the neck — zero flat rectangular top slabs!
    """
    import bpy
    import bmesh
    from mathutils import Vector

    head_bone = str(att_cfg.get("bone") or "DEF-head")
    mat_key = str(att_cfg.get("material") or "hair")
    crown_z = float(att_cfg.get("crown_z", 1.742))
    front_cut_y = float(att_cfg.get("front_cut_y", -0.022))
    thickness_m = float(att_cfg.get("thickness_m", 0.015))
    nape_z = float(att_cfg.get("nape_z", 1.470))
    part_x = float(att_cfg.get("part_x_m", -0.008))

    me = body_obj.data
    head_verts = [v.co.copy() for i, v in enumerate(me.vertices) if dom_bones[i] == head_bone]
    if not head_verts:
        head_verts = [Vector((0.0, 0.0, 1.69))]
    hz_min = min(v.z for v in head_verts)
    hz_max = max(v.z for v in head_verts)
    hy_min = min(v.y for v in head_verts)
    hy_max = max(v.y for v in head_verts)
    hx_max = max(abs(v.x) for v in head_verts)
    cx = 0.0
    cy = 0.5 * (hy_min + hy_max) + 0.005
    cz = 0.5 * (hz_min + hz_max)

    # 1. Clone cranium polygons from subdivided head mesh (rounded scalp dome + temples + back)
    src_bm = bmesh.new()
    src_bm.from_mesh(me)
    src_bm.verts.ensure_lookup_table()
    src_bm.faces.ensure_lookup_table()

    keep_faces = []
    for f in src_bm.faces:
        c = f.calc_center_median()
        f_bones = [dom_bones[v.index] for v in f.verts]
        if head_bone not in f_bones:
            continue
        # High arched hairline framing the forehead with natural part dip, plus temples & back skull
        hairline_z = crown_z + 0.016 * math.exp(-(((c.x - part_x) / 0.024) ** 2)) - 0.014 * min(1.0, abs(c.x) / max(0.05, hx_max))
        in_crown = c.z >= hairline_z and c.y >= (hy_min + 0.010)
        in_side_back = c.z >= (hz_min + 0.058) and c.y >= front_cut_y
        in_temple = c.z >= (hz_max - 0.125) and abs(c.x) >= (hx_max * 0.66) and c.y >= (hy_min + 0.036)
        if in_crown or in_side_back or in_temple:
            keep_faces.append(f)

    del_faces = [f for f in src_bm.faces if f not in set(keep_faces)]
    if del_faces:
        bmesh.ops.delete(src_bm, geom=del_faces, context="FACES")

    src_bm.normal_update()
    for v in src_bm.verts:
        forehead_fade = max(0.55, min(1.0, (v.co.y - hy_min) / 0.065))
        # Subtle central/off-center hair part valley on top-front crown
        part_dip = -0.0055 * math.exp(-(((v.co.x - part_x) / 0.018) ** 2)) * max(0.0, 1.0 - max(0.0, v.co.y - (-0.02)) / 0.10)
        off = thickness_m * forehead_fade + part_dip
        radial = Vector((v.co.x - cx, v.co.y - cy, max(-0.05, (v.co.z - cz) * 0.88)))
        if radial.length > 1e-5:
            radial.normalize()
        else:
            radial = Vector((0.0, 0.0, 1.0))
        v.co += radial * max(0.004, off)

    if len(src_bm.faces) > 0:
        bmesh.ops.solidify(src_bm, geom=src_bm.faces[:], thickness=0.009)

    # 2. Sculpted parted front-temple curtain locks (frame outer brow & cheekbones without covering shades!)
    def _add_hair_lock_tube(ctrl_pts: List[Tuple[float, float, float, float, float]], n_rad: int = 8) -> None:
        rings: List[List[Any]] = []
        n_c = len(ctrl_pts)
        for ci, (px, py, pz, rx, ry) in enumerate(ctrl_pts):
            p_cur = Vector((px, py, pz))
            if ci == 0:
                tang = Vector(ctrl_pts[1][:3]) - p_cur
            elif ci == n_c - 1:
                tang = p_cur - Vector(ctrl_pts[ci - 1][:3])
            else:
                tang = Vector(ctrl_pts[ci + 1][:3]) - Vector(ctrl_pts[ci - 1][:3])
            if tang.length < 1e-5:
                tang = Vector((0.0, 0.0, -1.0))
            tang.normalize()
            ref_v = Vector((0.0, -1.0, 0.0)) if abs(tang.y) < 0.85 else Vector((1.0, 0.0, 0.0))
            u_ax = tang.cross(ref_v).normalized()
            v_ax = tang.cross(u_ax).normalized()
            ring = []
            for si in range(n_rad):
                ang = (2.0 * math.pi * si) / float(n_rad)
                off_v = u_ax * (math.cos(ang) * rx) + v_ax * (math.sin(ang) * ry)
                ring.append(src_bm.verts.new(p_cur + off_v))
            rings.append(ring)
        for ci in range(n_c - 1):
            r0, r1 = rings[ci], rings[ci + 1]
            for si in range(n_rad):
                sn = (si + 1) % n_rad
                try:
                    src_bm.faces.new((r0[si], r0[sn], r1[sn], r1[si]))
                except ValueError:
                    pass
        # Cap tip & root cleanly
        for r_end, rev in ((rings[0], True), (rings[-1], False)):
            c_pt = sum((v.co for v in r_end), Vector((0.0, 0.0, 0.0))) / float(n_rad)
            vc = src_bm.verts.new(c_pt)
            for si in range(n_rad):
                sn = (si + 1) % n_rad
                try:
                    src_bm.faces.new((r_end[sn], r_end[si], vc) if rev else (r_end[si], r_end[sn], vc))
                except ValueError:
                    pass

    for side in (-1.0, 1.0):
        # Swept-back parted curtain framing lock hugging close around temples & tucking smoothly behind jaw
        asym = 0.006 if side > 0.0 else -0.003
        lock_main = [
            (part_x + side * 0.012, hy_min + 0.022, hz_max + 0.004, 0.015, 0.010),
            (part_x + side * 0.044, hy_min + 0.010, hz_max - 0.008, 0.018, 0.013),
            (side * (hx_max - 0.003), hy_min + 0.024, hz_max - 0.038, 0.018, 0.016),
            (side * (hx_max + 0.008), hy_min + 0.052, hz_max - 0.095, 0.016, 0.019),
            (side * (hx_max + 0.009), hy_min + 0.078, hz_min + 0.082, 0.015, 0.019),
            (side * (hx_max + 0.004), hy_min + 0.104, hz_min + 0.018 + asym, 0.013, 0.016),
            (side * (hx_max - 0.006), hy_min + 0.122, nape_z + 0.028 + asym, 0.007, 0.009),
        ]
        _add_hair_lock_tube(lock_main, n_rad=7)

        # Secondary mid-temple layered strand blending seamlessly into back mane
        lock_side = [
            (side * 0.028, cy - 0.038, hz_max + 0.006, 0.015, 0.012),
            (side * (hx_max + 0.005), cy - 0.022, hz_max - 0.046, 0.018, 0.018),
            (side * (hx_max + 0.013), cy + 0.004, hz_min + 0.090, 0.017, 0.020),
            (side * (hx_max + 0.009), cy + 0.028, hz_min + 0.014, 0.015, 0.018),
            (side * (hx_max + 0.002), cy + 0.044, nape_z + 0.008, 0.008, 0.010),
        ]
        _add_hair_lock_tube(lock_side, n_rad=7)

    # 3. Sculpted shoulder-length swept-back hair mane wrapping smoothly behind ears & nape
    n_u = 20
    n_v = 8
    z_top = hz_max - 0.062
    curtain_grid: List[List[Any]] = []
    for vi in range(n_v):
        tv = vi / float(n_v - 1)
        z_cur = z_top * (1.0 - tv) + nape_z * tv
        neck_curve = -0.010 * math.sin(tv * math.pi) + 0.014 * (tv ** 1.8)
        rad_x = (hx_max + 0.017) * (1.0 - 0.06 * tv) + neck_curve * 0.40
        rad_y = (hy_max + 0.018) + neck_curve
        row_verts = []
        for ui in range(n_u):
            tu = ui / float(n_u - 1)
            ang = (tu - 0.5) * math.radians(214.0)
            wave_r = 0.0055 * math.sin(tu * math.pi * 8.0) * (tv ** 1.1)
            scallop = 0.020 * abs(math.sin(tu * math.pi * 6.0)) * (tv ** 1.6)
            sx = math.sin(ang) * (rad_x + wave_r)
            sy = cy + math.cos(ang) * (rad_y + wave_r)
            if abs(ang) > math.radians(82.0):
                sy = max(front_cut_y - 0.002 - 0.004 * tv, sy)
                z_local = z_cur + 0.024 * ((abs(ang) - math.radians(82.0)) / math.radians(26.0)) * tv
            else:
                z_local = z_cur + scallop
            row_verts.append(src_bm.verts.new(Vector((sx, sy, z_local))))
        curtain_grid.append(row_verts)

    curtain_faces = []
    for vi in range(n_v - 1):
        for ui in range(n_u - 1):
            f = src_bm.faces.new((
                curtain_grid[vi][ui],
                curtain_grid[vi][ui + 1],
                curtain_grid[vi + 1][ui + 1],
                curtain_grid[vi + 1][ui],
            ))
            curtain_faces.append(f)
    if curtain_faces:
        bmesh.ops.solidify(src_bm, geom=curtain_faces, thickness=0.011)

    bmesh.ops.recalc_face_normals(src_bm, faces=src_bm.faces[:])
    for f in src_bm.faces:
        f.smooth = True

    out_mesh = bpy.data.meshes.new(f"{att_cfg.get('id', 'hair')}_Mesh")
    src_bm.to_mesh(out_mesh)
    src_bm.free()
    out_obj = bpy.data.objects.new(str(att_cfg.get("id") or "hair"), out_mesh)
    bpy.context.collection.objects.link(out_obj)
    return out_obj, [mat_key], [0] * len(out_mesh.polygons)


def _build_aviator_shades_mesh(
    body_obj: Any,
    dom_bones: Sequence[str],
    att_cfg: Dict[str, Any],
    materials_dict: Optional[Dict[str, Any]] = None,
) -> Tuple[Any, List[str], List[int]]:
    """
    Build head-proportional classic aviator sunglasses with smooth 16-segment convex teardrop
    lenses, proud metallic wire rims, double aviator brow bar, contoured nose bridge, and slim
    ear temples auto-calibrated to the real head mesh width.
    """
    import bpy
    import bmesh
    from mathutils import Matrix, Vector

    head_bone = str(att_cfg.get("bone") or "DEF-head")
    me = body_obj.data
    head_verts = [v.co.copy() for i, v in enumerate(me.vertices) if dom_bones[i] == head_bone]
    if head_verts:
        hx_max = max(abs(v.x) for v in head_verts)
        hy_min = min(v.y for v in head_verts)
        hz_min = min(v.z for v in head_verts)
        hz_max = max(v.z for v in head_verts)
    else:
        hx_max, hy_min, hz_min, hz_max = 0.086, -0.118, 1.55, 1.83

    mat_key = str(att_cfg.get("material") or "shades")
    glint_key = str(att_cfg.get("glint_material") or "shades_glint")
    raw_frame_key = str(att_cfg.get("frame_material") or "").strip()
    if raw_frame_key:
        frame_key = raw_frame_key
    elif isinstance(materials_dict, dict) and "chrome_ring" in materials_dict:
        frame_key = "chrome_ring"
    else:
        frame_key = mat_key

    slot_keys: List[str] = [mat_key, glint_key]
    if frame_key not in slot_keys:
        slot_keys.append(frame_key)
    frame_idx = slot_keys.index(frame_key)

    eye_z = float(att_cfg.get("eye_z", hz_min + 0.545 * (hz_max - hz_min)))
    eye_y = min(float(att_cfg.get("eye_y", hy_min - 0.008)), hy_min - 0.007)
    # Auto-calibrate classic full-width aviator lens proportions to actual head width hx_max
    lens_w = max(float(att_cfg.get("lens_width_m", 0.0)), hx_max * 0.68)
    lens_h = max(float(att_cfg.get("lens_height_m", 0.0)), lens_w * 0.78)

    bm = bmesh.new()

    def add_bevel_box(
        center: Tuple[float, float, float],
        size: Tuple[float, float, float],
        mat_idx: int,
        rot_z: float = 0.0,
        rot_x: float = 0.0,
        bev: float = 0.16,
    ) -> None:
        ret = bmesh.ops.create_cube(bm, size=1.0)
        verts = ret["verts"]
        vset = set(verts)
        if bev > 0.0:
            edges = [e for e in bm.edges if e.verts[0] in vset and e.verts[1] in vset]
            b_ret = bmesh.ops.bevel(bm, geom=edges, offset=bev, segments=2, affect="EDGES", clamp_overlap=True)
            verts = [v for v in (vset | set(b_ret.get("verts", []))) if v.is_valid]
            vset = set(verts)
        m_scale = Matrix.Diagonal((size[0], size[1], size[2], 1.0))
        m_rot = Matrix.Rotation(rot_z, 4, "Z") @ Matrix.Rotation(rot_x, 4, "X")
        m_tr = Matrix.Translation(Vector(center))
        bmesh.ops.transform(bm, matrix=m_tr @ m_rot @ m_scale, verts=verts)
        for f in bm.faces:
            if all(v in vset for v in f.verts):
                f.material_index = mat_idx
                f.smooth = True

    def add_wire_loop(
        pts_local: List[Tuple[float, float]],
        center: Tuple[float, float, float],
        rot_z: float,
        tube_r: float,
        mat_idx: int,
        tube_segs: int = 8,
    ) -> None:
        n_pts = len(pts_local)
        m_xform = Matrix.Translation(Vector(center)) @ Matrix.Rotation(rot_z, 4, "Z")
        rings: List[List[Any]] = []
        for i in range(n_pts):
            px, pz = pts_local[i]
            nx_p, nz_p = pts_local[(i + 1) % n_pts]
            px_p, pz_p = pts_local[(i - 1) % n_pts]
            tx = nx_p - px_p
            tz = nz_p - pz_p
            tlen = math.hypot(tx, tz) + 1e-8
            ox = -tz / tlen
            oz = tx / tlen
            ring_verts = []
            for s in range(tube_segs):
                ang = (2.0 * math.pi * s) / float(tube_segs)
                ca = math.cos(ang) * tube_r
                sa = math.sin(ang) * tube_r
                v_local = Vector((px + ox * ca, sa, pz + oz * ca))
                ring_verts.append(bm.verts.new(m_xform @ v_local))
            rings.append(ring_verts)

        for i in range(n_pts):
            r0 = rings[i]
            r1 = rings[(i + 1) % n_pts]
            for s in range(tube_segs):
                sn = (s + 1) % tube_segs
                try:
                    f = bm.faces.new((r0[s], r1[s], r1[sn], r0[sn]))
                    f.material_index = mat_idx
                    f.smooth = True
                except ValueError:
                    pass

    def add_convex_lens_cap(
        pts_local: List[Tuple[float, float]],
        center: Tuple[float, float, float],
        rot_z: float,
        dome_y: float,
        thick_y: float,
        mat_idx: int,
    ) -> None:
        """Build a smooth double-sided convex teardrop aviator lens dome from `pts_local`."""
        n_pts = len(pts_local)
        m_xform = Matrix.Translation(Vector(center)) @ Matrix.Rotation(rot_z, 4, "Z")
        cx_l = sum(p[0] for p in pts_local) / float(n_pts)
        cz_l = sum(p[1] for p in pts_local) / float(n_pts)

        # Front rim, front mid-dome ring, front apex + back rim & apex
        rim_f = [bm.verts.new(m_xform @ Vector((px, 0.0, pz))) for px, pz in pts_local]
        mid_f = [
            bm.verts.new(m_xform @ Vector((cx_l + (px - cx_l) * 0.52, -dome_y * 0.72, cz_l + (pz - cz_l) * 0.52)))
            for px, pz in pts_local
        ]
        apex_f = bm.verts.new(m_xform @ Vector((cx_l, -dome_y, cz_l)))
        rim_b = [bm.verts.new(m_xform @ Vector((px, thick_y, pz))) for px, pz in pts_local]
        apex_b = bm.verts.new(m_xform @ Vector((cx_l, thick_y * 0.5, cz_l)))

        for i in range(n_pts):
            ni = (i + 1) % n_pts
            for poly in (
                (rim_f[i], rim_f[ni], mid_f[ni], mid_f[i]),
                (mid_f[i], mid_f[ni], apex_f),
                (rim_b[ni], rim_b[i], apex_b),
                (rim_f[ni], rim_f[i], rim_b[i], rim_b[ni]),
            ):
                try:
                    f = bm.faces.new(poly)
                    f.material_index = mat_idx
                    f.smooth = True
                except ValueError:
                    pass

    hw = lens_w * 0.50
    hh = lens_h * 0.50
    lx_abs = max(0.037, hx_max * 0.445)
    for side in (-1.0, 1.0):
        lx = side * lx_abs
        ly = eye_y + 0.002
        rz = -side * 0.095

        # Smooth 16-point classic Ray-Ban Aviator teardrop contour in lens local (x, z)
        contour_xz = [
            (-side * hw * 0.92, hh * 0.72),
            (-side * hw * 0.52, hh * 0.90),
            (0.0, hh * 0.94),
            (side * hw * 0.56, hh * 0.88),
            (side * hw * 0.94, hh * 0.70),
            (side * hw * 1.03, hh * 0.34),
            (side * hw * 1.02, -hh * 0.08),
            (side * hw * 0.92, -hh * 0.52),
            (side * hw * 0.68, -hh * 0.86),
            (side * hw * 0.30, -hh * 1.02),
            (-side * hw * 0.14, -hh * 0.98),
            (-side * hw * 0.52, -hh * 0.78),
            (-side * hw * 0.80, -hh * 0.46),
            (-side * hw * 0.94, -hh * 0.06),
            (-side * hw * 0.98, hh * 0.34),
        ]

        # Slightly inset smooth convex ruby/dark teardrop lens
        lens_contour = [(px * 0.96, pz * 0.96) for px, pz in contour_xz]
        add_convex_lens_cap(lens_contour, (lx, ly + 0.0012, eye_z), rz, dome_y=0.0026, thick_y=0.0035, mat_idx=0)

        # Crisp sleek diagonal specular glint bar flush on upper-outer convex dome (slot 1)
        add_bevel_box(
            (lx + side * hw * 0.24, ly - 0.0022, eye_z + hh * 0.34),
            (lens_w * 0.26, 0.0016, 0.0038),
            1,
            rot_z=rz,
            bev=0.04,
        )

        # Proud metallic chrome wire rim around the teardrop contour
        add_wire_loop(contour_xz, (lx, ly - 0.0006, eye_z), rz, tube_r=0.0019, mat_idx=frame_idx, tube_segs=8)

        # Outer temple hinge lug + slim metallic ear temple arm + rear ear hook
        outer_x = side * (lx_abs + hw * 0.98)
        temple_x = side * (hx_max + 0.005)
        add_bevel_box((outer_x + side * 0.003, ly + 0.005, eye_z + hh * 0.56), (0.011, 0.0040, 0.0034), frame_idx, rot_z=-side * 0.16, bev=0.06)
        add_bevel_box((0.5 * (outer_x + temple_x) + side * 0.004, ly + 0.056, eye_z + hh * 0.54), (0.0030, 0.104, 0.0030), frame_idx, rot_z=side * 0.06, bev=0.08)
        add_bevel_box((temple_x + side * 0.002, ly + 0.108, eye_z + hh * 0.20), (0.0032, 0.010, 0.024), frame_idx, rot_x=0.38, bev=0.08)

    # Metallic double aviator brow bar + contoured nose bridge
    brow_span = (lx_abs + hw * 0.52) * 2.0
    bridge_span = max(0.016, (lx_abs - hw * 0.88) * 2.0 + 0.008)
    add_bevel_box((0.0, eye_y - 0.0012, eye_z + hh * 0.88), (brow_span, 0.0030, 0.0028), frame_idx, bev=0.08)
    add_bevel_box((0.0, eye_y - 0.0008, eye_z + hh * 0.34), (bridge_span, 0.0032, 0.0026), frame_idx, bev=0.08)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    out_mesh = bpy.data.meshes.new(f"{att_cfg.get('id', 'shades')}_Mesh")
    bm.to_mesh(out_mesh)
    poly_mats = [f.material_index for f in bm.faces]
    bm.free()
    out_obj = bpy.data.objects.new(str(att_cfg.get("id") or "shades"), out_mesh)
    bpy.context.collection.objects.link(out_obj)
    return out_obj, slot_keys, poly_mats


def _build_facial_features_mesh(
    body_obj: Any,
    dom_bones: Sequence[str],
    head_bone: str,
    *,
    skin_key: str,
    brow_key: str,
    include_eyes: bool = True,
    sclera_key: str = "eye_sclera",
    iris_key: str = "eye_iris",
    beard_key: str = "",
) -> Tuple[Any, List[str], List[int]]:
    """
    Build universal sculpted facial relief (contoured rounded anatomical nose + slender brow arcs
    + optional 3D eyes + sculpted lip contour + optional connected 3D moustache/jawline beard
    when `beard_key` is present) positioned cleanly from the real head mesh surface.
    """
    import bpy
    import bmesh
    from mathutils import Matrix, Vector

    me = body_obj.data
    head_verts = [v.co.copy() for i, v in enumerate(me.vertices) if dom_bones[i] == head_bone]
    if not head_verts:
        head_verts = [Vector((0.0, -0.115, 1.56)), Vector((0.0, 0.110, 1.82))]

    hz_min = min(v.z for v in head_verts)
    hz_max = max(v.z for v in head_verts)
    hx_max = max(abs(v.x) for v in head_verts)
    head_h = max(0.16, hz_max - hz_min)
    face_band = [
        v for v in head_verts
        if abs(v.x) < 0.048 and (hz_min + 0.28 * head_h) <= v.z <= (hz_min + 0.78 * head_h)
    ]
    face_y = min((v.y for v in face_band), default=min(v.y for v in head_verts))
    eye_z = hz_min + 0.545 * head_h

    slot_keys: List[str] = [skin_key]
    if brow_key not in slot_keys:
        slot_keys.append(brow_key)
    brow_idx = slot_keys.index(brow_key)
    sclera_idx = 0
    iris_idx = 0
    if include_eyes:
        if sclera_key not in slot_keys:
            slot_keys.append(sclera_key)
        sclera_idx = slot_keys.index(sclera_key)
        if iris_key not in slot_keys:
            slot_keys.append(iris_key)
        iris_idx = slot_keys.index(iris_key)
    beard_idx = -1
    if beard_key:
        if beard_key not in slot_keys:
            slot_keys.append(beard_key)
        beard_idx = slot_keys.index(beard_key)

    bm = bmesh.new()

    def add_sculpt_part(
        center: Tuple[float, float, float],
        size: Tuple[float, float, float],
        mat_idx: int,
        rot_x: float = 0.0,
        rot_y: float = 0.0,
        rot_z: float = 0.0,
        sphere: bool = False,
    ) -> None:
        if sphere:
            ret = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=0.5)
            verts = ret["verts"]
            vset = set(verts)
        else:
            ret = bmesh.ops.create_cube(bm, size=1.0)
            verts = ret["verts"]
            vset = set(verts)
            edges = [e for e in bm.edges if e.verts[0] in vset and e.verts[1] in vset]
            b_ret = bmesh.ops.bevel(bm, geom=edges, offset=0.22, segments=2, affect="EDGES", clamp_overlap=True)
            verts = [v for v in (vset | set(b_ret.get("verts", []))) if v.is_valid]
            vset = set(verts)
        m = (
            Matrix.Translation(Vector(center))
            @ Matrix.Rotation(rot_z, 4, "Z")
            @ Matrix.Rotation(rot_y, 4, "Y")
            @ Matrix.Rotation(rot_x, 4, "X")
            @ Matrix.Diagonal((size[0], size[1], size[2], 1.0))
        )
        bmesh.ops.transform(bm, matrix=m, verts=verts)
        for f in bm.faces:
            if all(v in vset for v in f.verts):
                f.material_index = mat_idx
                f.smooth = True

    def _sample_face_y(x_q: float, z_q: float) -> float:
        near = [
            v.y for v in head_verts
            if v.y < 0.0 and abs(v.x - x_q) < 0.024 and abs(v.z - z_q) < 0.024
        ]
        return min(near) if near else face_y

    # 1. Smooth contoured rounded anatomical nose (7-point semi-elliptical profile, zero brick edges!)
    ny_back = face_y + 0.010
    nose_specs = [
        # (z, half_w_base, proj_y)
        (eye_z + 0.005, 0.0075, 0.0035),
        (eye_z - 0.011, 0.0085, 0.0075),
        (eye_z - 0.026, 0.0110, 0.0118),
        (eye_z - 0.037, 0.0145, 0.0132),
        (eye_z - 0.043, 0.0130, 0.0068),
        (eye_z - 0.046, 0.0085, 0.0020),
    ]
    n_prof = 7
    nose_rings: List[List[Any]] = []
    for rz_c, hw, proj in nose_specs:
        ring = []
        for pi in range(n_prof):
            u = pi / float(n_prof - 1)  # 0 (left cheek) -> 0.5 (bridge/tip) -> 1 (right cheek)
            ang = (u - 0.5) * math.pi
            px = math.sin(ang) * hw
            py = ny_back - (face_y + 0.010 - (face_y - proj)) * (math.cos(ang) ** 1.35)
            ring.append(bm.verts.new(Vector((px, py, rz_c))))
        nose_rings.append(ring)
    for ri in range(len(nose_rings) - 1):
        r0, r1 = nose_rings[ri], nose_rings[ri + 1]
        for pi in range(n_prof - 1):
            f = bm.faces.new((r0[pi], r1[pi], r1[pi + 1], r0[pi + 1]))
            f.material_index = 0
            f.smooth = True
    # Soft nostril alar wings at nose base
    for side in (-1.0, 1.0):
        add_sculpt_part(
            (side * 0.0092, face_y - 0.0045, eye_z - 0.038),
            (0.0105, 0.010, 0.0095),
            0,
            sphere=True,
        )

    # 2. Refined brow ridge + slender natural eyebrows (tucked neatly behind/above aviator brow bar)
    for side in (-1.0, 1.0):
        add_sculpt_part(
            (side * 0.030, face_y - 0.0020, eye_z + 0.023),
            (0.032, 0.0042, 0.0038),
            brow_idx,
            rot_y=-side * 0.06,
            rot_z=-side * 0.14,
        )

    # 3. Crisp 3D eyes (sclera + dark iris/pupil) when not occluded by shades
    if include_eyes:
        for side in (-1.0, 1.0):
            ex = side * 0.030
            add_sculpt_part(
                (ex, face_y + 0.001, eye_z),
                (0.021, 0.010, 0.011),
                sclera_idx,
                rot_z=-side * 0.15,
                sphere=True,
            )
            add_sculpt_part(
                (ex + side * 0.001, face_y - 0.0042, eye_z),
                (0.0095, 0.0045, 0.0095),
                iris_idx,
                rot_z=-side * 0.15,
                sphere=True,
            )

    # 4. Subtle sculpted upper/lower lip contour
    mouth_z = eye_z - 0.067
    mouth_y = _sample_face_y(0.0, mouth_z)
    add_sculpt_part((0.0, mouth_y - 0.0022, mouth_z + 0.003), (0.034, 0.007, 0.0055), 0, sphere=True)
    add_sculpt_part((0.0, mouth_y - 0.0020, mouth_z - 0.0045), (0.030, 0.0075, 0.0065), 0, sphere=True)

    # 5. Universal sculpted 3D connected moustache + contoured jawline/chin beard & sideburns
    if beard_idx >= 0:
        # (a) Sculpted arched moustache curving smoothly from under nose around mouth corners
        m_pts = []
        n_m = 11
        for mi in range(n_m):
            tm = (mi / float(n_m - 1)) * 2.0 - 1.0  # -1 .. +1
            mx = tm * 0.030
            mz = (mouth_z + 0.0115) - 0.0135 * (tm * tm)
            my = _sample_face_y(mx, mz) - 0.0028
            rad_z = 0.0058 * (1.0 - 0.28 * abs(tm))
            rad_y = 0.0045 * (1.0 - 0.25 * abs(tm))
            m_pts.append((mx, my, mz, rad_y, rad_z))
        m_rings: List[List[Any]] = []
        n_mr = 6
        for mx, my, mz, ry, rz in m_pts:
            ring = []
            for si in range(n_mr):
                ang = (2.0 * math.pi * si) / float(n_mr)
                ring.append(bm.verts.new(Vector((mx, my + math.cos(ang) * ry, mz + math.sin(ang) * rz))))
            m_rings.append(ring)
        for mi in range(n_m - 1):
            r0, r1 = m_rings[mi], m_rings[mi + 1]
            for si in range(n_mr):
                sn = (si + 1) % n_mr
                f = bm.faces.new((r0[si], r0[sn], r1[sn], r1[si]))
                f.material_index = beard_idx
                f.smooth = True

        # (b) Sculpted soul patch + chin/jawline beard conforming to real subdivided head lower surface
        chin_bm = bmesh.new()
        chin_bm.from_mesh(me)
        chin_bm.verts.ensure_lookup_table()
        chin_bm.faces.ensure_lookup_table()
        keep_chin = []
        for f in chin_bm.faces:
            c = f.calc_center_median()
            if not any(dom_bones[v.index] == head_bone for v in f.verts):
                continue
            # Lower chin & jawline U-arc + sideburns connecting cleanly up to ear/temple level
            in_chin_jaw = (c.z <= (mouth_z - 0.006)) and (c.z >= hz_min + 0.002) and (c.y <= 0.012)
            in_jaw_rise = (c.z <= (mouth_z + 0.022)) and (abs(c.x) >= 0.036) and (c.y <= 0.010) and (c.y >= -0.095)
            in_sideburn = (c.z <= eye_z + 0.014) and (c.z >= mouth_z + 0.012) and (abs(c.x) >= hx_max * 0.78) and (-0.060 <= c.y <= 0.018)
            if in_chin_jaw or in_jaw_rise or in_sideburn:
                keep_chin.append(f)
        del_chin = [f for f in chin_bm.faces if f not in set(keep_chin)]
        if del_chin:
            bmesh.ops.delete(chin_bm, geom=del_chin, context="FACES")
        chin_bm.normal_update()
        cx_h, cy_h, cz_h = 0.0, 0.0, 0.5 * (hz_min + hz_max)
        for v in chin_bm.verts:
            rad = Vector((v.co.x - cx_h, v.co.y - cy_h, (v.co.z - cz_h) * 0.45))
            if rad.length > 1e-5:
                rad.normalize()
            v.co += rad * 0.0034
        if len(chin_bm.faces) > 0:
            bmesh.ops.solidify(chin_bm, geom=chin_bm.faces[:], thickness=0.0038)
            # Transfer sculpted jawline beard faces into `bm`
            v_map: Dict[int, Any] = {}
            chin_bm.verts.ensure_lookup_table()
            for v in chin_bm.verts:
                v_map[v.index] = bm.verts.new(v.co.copy())
            for f in chin_bm.faces:
                try:
                    nf = bm.faces.new(tuple(v_map[v.index] for v in f.verts))
                    nf.material_index = beard_idx
                    nf.smooth = True
                except ValueError:
                    pass
        chin_bm.free()

        # (c) Vertical mouth-corner goatee connectors + subtle soul-patch tuft
        add_sculpt_part((0.0, mouth_y - 0.0032, mouth_z - 0.011), (0.014, 0.006, 0.010), beard_idx, sphere=True)
        for side in (-1.0, 1.0):
            add_sculpt_part(
                (side * 0.028, _sample_face_y(side * 0.028, mouth_z - 0.008) - 0.0022, mouth_z - 0.009),
                (0.010, 0.007, 0.022),
                beard_idx,
                rot_z=-side * 0.25,
                sphere=True,
            )

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    out_mesh = bpy.data.meshes.new("facial_features_Mesh")
    bm.to_mesh(out_mesh)
    poly_mats = [f.material_index for f in bm.faces]
    bm.free()
    out_obj = bpy.data.objects.new("facial_features", out_mesh)
    bpy.context.collection.objects.link(out_obj)
    return out_obj, slot_keys, poly_mats


def _build_thigh_holster_mesh(att_cfg: Dict[str, Any]) -> Tuple[Any, List[str], List[int]]:
    """Build a compact leather thigh holster + dual wrap straps on DEF-thigh.R."""
    import bpy
    import bmesh
    from mathutils import Matrix, Vector

    mat_key = str(att_cfg.get("material") or "belt_holster")
    side = float(att_cfg.get("side", -1.0))  # -1.0 = right thigh (-X)
    cx = side * 0.096
    cz = 0.765

    bm = bmesh.new()

    # Compact outer holster pouch (L ≈ 0.185m, sleek flat profile)
    ret = bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.bevel(bm, geom=bm.edges[:], offset=0.14, segments=2, affect="EDGES", clamp_overlap=True)
    m = Matrix.Translation(Vector((cx + side * 0.072, -0.008, cz))) @ Matrix.Diagonal((0.036, 0.076, 0.185, 1.0))
    bmesh.ops.transform(bm, matrix=m, verts=bm.verts[:])

    # Two slim thigh wrap straps
    for dz in (0.045, -0.045):
        r2 = bmesh.ops.create_cone(
            bm,
            cap_ends=False,
            cap_tris=False,
            segments=18,
            radius1=0.078,
            radius2=0.078,
            depth=0.022,
        )
        m2 = Matrix.Translation(Vector((cx, -0.005, cz + dz))) @ Matrix.Diagonal((1.0, 1.08, 1.0, 1.0))
        bmesh.ops.transform(bm, matrix=m2, verts=r2["verts"])

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    for f in bm.faces:
        f.smooth = True
    out_mesh = bpy.data.meshes.new(f"{att_cfg.get('id', 'holster')}_Mesh")
    bm.to_mesh(out_mesh)
    bm.free()
    out_obj = bpy.data.objects.new(str(att_cfg.get("id") or "holster"), out_mesh)
    bpy.context.collection.objects.link(out_obj)
    return out_obj, [mat_key], [0] * len(out_mesh.polygons)


def _build_belt_buckle_mesh(att_cfg: Dict[str, Any]) -> Tuple[Any, List[str], List[int]]:
    """Build a crisp metallic waist belt buckle flush on front waist."""
    import bpy
    import bmesh
    from mathutils import Matrix, Vector

    mat_key = str(att_cfg.get("material") or "chrome_ring")
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.bevel(bm, geom=bm.edges[:], offset=0.12, segments=2, affect="EDGES", clamp_overlap=True)
    m = Matrix.Translation(Vector((0.0, -0.120, 1.032))) @ Matrix.Diagonal((0.068, 0.022, 0.048, 1.0))
    bmesh.ops.transform(bm, matrix=m, verts=bm.verts[:])
    for f in bm.faces:
        f.smooth = True
    out_mesh = bpy.data.meshes.new(f"{att_cfg.get('id', 'belt_buckle')}_Mesh")
    bm.to_mesh(out_mesh)
    bm.free()
    out_obj = bpy.data.objects.new(str(att_cfg.get("id") or "belt_buckle"), out_mesh)
    bpy.context.collection.objects.link(out_obj)
    return out_obj, [mat_key], [0] * len(out_mesh.polygons)


def _build_bob_cut_hair_mesh(
    body_obj: Any,
    dom_bones: Sequence[str],
    att_cfg: Dict[str, Any],
) -> Tuple[Any, List[str], List[int]]:
    """Build a sleek chin-length cyberpunk bob cut hugging cheeks & nape cleanly."""
    import bpy
    import bmesh
    from mathutils import Vector

    head_bone = str(att_cfg.get("bone") or "DEF-head")
    mat_key = str(att_cfg.get("material") or "hair")
    acc_key = str(att_cfg.get("accent_material") or "")
    chin_z = float(att_cfg.get("chin_z", 1.565))
    thickness_m = float(att_cfg.get("thickness_m", 0.015))

    me = body_obj.data
    head_verts = [v.co.copy() for i, v in enumerate(me.vertices) if dom_bones[i] == head_bone]
    if not head_verts:
        head_verts = [Vector((0.0, 0.0, 1.69))]
    hz_min = min(v.z for v in head_verts)
    hz_max = max(v.z for v in head_verts)
    hy_min = min(v.y for v in head_verts)
    hy_max = max(v.y for v in head_verts)
    hx_max = max(abs(v.x) for v in head_verts)
    cy = 0.5 * (hy_min + hy_max) + 0.004
    cz = 0.5 * (hz_min + hz_max)

    bm = bmesh.new()
    bm.from_mesh(me)
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()

    keep_faces = []
    for f in bm.faces:
        c = f.calc_center_median()
        if head_bone not in [dom_bones[v.index] for v in f.verts]:
            continue
        if (c.z >= hz_max - 0.072 and c.y >= -0.105) or (c.z >= hz_min + 0.065 and c.y >= -0.020):
            keep_faces.append(f)
    del_faces = [f for f in bm.faces if f not in set(keep_faces)]
    if del_faces:
        bmesh.ops.delete(bm, geom=del_faces, context="FACES")

    bm.normal_update()
    for v in bm.verts:
        radial = Vector((v.co.x, v.co.y - cy, max(-0.04, (v.co.z - cz) * 0.85)))
        if radial.length > 1e-5:
            radial.normalize()
        else:
            radial = Vector((0.0, 0.0, 1.0))
        v.co += radial * thickness_m
    if len(bm.faces) > 0:
        bmesh.ops.solidify(bm, geom=bm.faces[:], thickness=0.010)
    for f in bm.faces:
        f.material_index = 0
        f.smooth = True

    # Sleek chin-length side+back bob curtain curving gently inward at jaw
    n_u, n_v = 20, 6
    z_top = hz_max - 0.052
    grid: List[List[Any]] = []
    for vi in range(n_v):
        tv = vi / float(n_v - 1)
        z_cur = z_top * (1.0 - tv) + chin_z * tv
        inward_curl = -0.008 * (tv ** 2.0) + 0.010 * math.sin(tv * math.pi)
        rx = (hx_max + 0.013) + inward_curl
        ry = (hy_max + 0.016) + inward_curl
        row = []
        for ui in range(n_u):
            tu = ui / float(n_u - 1)
            ang = (tu - 0.5) * math.radians(220.0)
            px = math.sin(ang) * rx
            py = cy + math.cos(ang) * ry
            # Slightly longer cheek framing points in front, tapered clean back
            front_drop = -0.016 * tv if abs(ang) > math.radians(82.0) else 0.006 * tv
            row.append(bm.verts.new(Vector((px, py, z_cur + front_drop))))
        grid.append(row)

    curtain_faces = []
    for vi in range(n_v - 1):
        for ui in range(n_u - 1):
            f = bm.faces.new((grid[vi][ui], grid[vi][ui + 1], grid[vi + 1][ui + 1], grid[vi + 1][ui]))
            f.material_index = 1 if (acc_key and ui in (0, 1, n_u - 2)) else 0
            f.smooth = True
            curtain_faces.append(f)
    if curtain_faces:
        sol = bmesh.ops.solidify(bm, geom=curtain_faces, thickness=0.011)
        for g in sol.get("geom", []):
            if isinstance(g, bmesh.types.BMFace):
                g.smooth = True

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    out_mesh = bpy.data.meshes.new(f"{att_cfg.get('id', 'bob_cut_hair')}_Mesh")
    bm.to_mesh(out_mesh)
    poly_mats = [f.material_index for f in bm.faces]
    bm.free()
    out_obj = bpy.data.objects.new(str(att_cfg.get("id") or "bob_cut_hair"), out_mesh)
    bpy.context.collection.objects.link(out_obj)
    slot_keys = [mat_key, acc_key] if acc_key else [mat_key]
    return out_obj, slot_keys, poly_mats


def _build_ponytail_hair_mesh(
    body_obj: Any,
    dom_bones: Sequence[str],
    att_cfg: Dict[str, Any],
) -> Tuple[Any, List[str], List[int]]:
    """Build a tight pulled-back scalp cap + hair band + arched flowing high ponytail."""
    import bpy
    import bmesh
    from mathutils import Matrix, Vector

    head_bone = str(att_cfg.get("bone") or "DEF-head")
    mat_key = str(att_cfg.get("material") or "hair")
    acc_key = str(att_cfg.get("accent_material") or "")
    tail_z = float(att_cfg.get("tail_z", 1.44))
    thickness_m = float(att_cfg.get("thickness_m", 0.011))

    me = body_obj.data
    head_verts = [v.co.copy() for i, v in enumerate(me.vertices) if dom_bones[i] == head_bone]
    if not head_verts:
        head_verts = [Vector((0.0, 0.0, 1.69))]
    hz_min = min(v.z for v in head_verts)
    hz_max = max(v.z for v in head_verts)
    hy_min = min(v.y for v in head_verts)
    hy_max = max(v.y for v in head_verts)
    cy = 0.5 * (hy_min + hy_max) + 0.005
    cz = 0.5 * (hz_min + hz_max)

    bm = bmesh.new()
    bm.from_mesh(me)
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()

    keep_faces = []
    for f in bm.faces:
        c = f.calc_center_median()
        if head_bone not in [dom_bones[v.index] for v in f.verts]:
            continue
        if (c.z >= hz_max - 0.068 and c.y >= -0.098) or (c.z >= hz_min + 0.062 and c.y >= -0.015):
            keep_faces.append(f)
    del_faces = [f for f in bm.faces if f not in set(keep_faces)]
    if del_faces:
        bmesh.ops.delete(bm, geom=del_faces, context="FACES")

    bm.normal_update()
    for v in bm.verts:
        radial = Vector((v.co.x, v.co.y - cy, max(-0.04, (v.co.z - cz) * 0.85)))
        if radial.length > 1e-5:
            radial.normalize()
        else:
            radial = Vector((0.0, 0.0, 1.0))
        v.co += radial * thickness_m
    if len(bm.faces) > 0:
        bmesh.ops.solidify(bm, geom=bm.faces[:], thickness=0.008)
    for f in bm.faces:
        f.material_index = 0
        f.smooth = True

    slot_keys = [mat_key, acc_key] if acc_key else [mat_key]
    band_idx = 1 if acc_key else 0

    # Hair tie collar at upper-back crown
    tie_y = hy_max + 0.015
    tie_z = hz_max - 0.072
    tie_ret = bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=12, radius1=0.028, radius2=0.028, depth=0.018)
    bmesh.ops.transform(
        bm,
        matrix=Matrix.Translation(Vector((0.0, tie_y, tie_z))) @ Matrix.Rotation(math.radians(65.0), 4, "X"),
        verts=tie_ret["verts"],
    )
    tset = set(tie_ret["verts"])
    for f in bm.faces:
        if all(v in tset for v in f.verts):
            f.material_index = band_idx
            f.smooth = True

    # Arched tapered ponytail plume curving back & downward cleanly behind nape
    n_rings, n_seg = 9, 10
    rings: List[List[Any]] = []
    for ri in range(n_rings):
        tr = ri / float(n_rings - 1)
        py = tie_y + 0.088 * math.sin(tr * math.pi * 0.65) + 0.018 * tr
        pz = tie_z + 0.028 * math.sin(tr * math.pi * 0.6) - (tie_z - tail_z) * (tr ** 1.35)
        rad_x = 0.024 + 0.022 * math.sin(tr * math.pi) * (1.0 - 0.35 * tr)
        rad_y = 0.022 + 0.016 * math.sin(tr * math.pi) * (1.0 - 0.45 * tr)
        if ri == n_rings - 1:
            rad_x *= 0.25
            rad_y *= 0.25
        ring = []
        for si in range(n_seg):
            ang = (2.0 * math.pi * si) / float(n_seg)
            ring.append(bm.verts.new(Vector((math.cos(ang) * rad_x, py + math.sin(ang) * rad_y, pz))))
        rings.append(ring)

    for ri in range(n_rings - 1):
        for si in range(n_seg):
            sn = (si + 1) % n_seg
            f = bm.faces.new((rings[ri][si], rings[ri][sn], rings[ri + 1][sn], rings[ri + 1][si]))
            f.material_index = 0
            f.smooth = True
    f_tip = bm.faces.new(rings[-1])
    f_tip.material_index = 0
    f_tip.smooth = True

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    out_mesh = bpy.data.meshes.new(f"{att_cfg.get('id', 'ponytail_hair')}_Mesh")
    bm.to_mesh(out_mesh)
    poly_mats = [f.material_index for f in bm.faces]
    bm.free()
    out_obj = bpy.data.objects.new(str(att_cfg.get("id") or "ponytail_hair"), out_mesh)
    bpy.context.collection.objects.link(out_obj)
    return out_obj, slot_keys, poly_mats


def _build_mohawk_crest_mesh(
    body_obj: Any,
    dom_bones: Sequence[str],
    att_cfg: Dict[str, Any],
) -> Tuple[Any, List[str], List[int]]:
    """Build a sculpted punk/cyber mohawk central fin crest + optional buzzed scalp sides."""
    import bpy
    import bmesh
    from mathutils import Vector

    head_bone = str(att_cfg.get("bone") or "DEF-head")
    mat_key = str(att_cfg.get("material") or "hair")
    side_key = str(att_cfg.get("side_material") or "")
    crest_h = min(0.075, max(0.035, float(att_cfg.get("crest_height_m", 0.062))))
    crest_w = float(att_cfg.get("crest_width_m", 0.044))

    me = body_obj.data
    head_verts = [v.co.copy() for i, v in enumerate(me.vertices) if dom_bones[i] == head_bone]
    if not head_verts:
        head_verts = [Vector((0.0, 0.0, 1.69))]
    hz_min = min(v.z for v in head_verts)
    hz_max = max(v.z for v in head_verts)
    hy_min = min(v.y for v in head_verts)
    hy_max = max(v.y for v in head_verts)
    cy = 0.5 * (hy_min + hy_max) + 0.004
    cz = 0.5 * (hz_min + hz_max)

    bm = bmesh.new()
    # 1. Close-cropped scalp buzz base (optional contrast material)
    bm.from_mesh(me)
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    keep_faces = []
    for f in bm.faces:
        c = f.calc_center_median()
        if head_bone not in [dom_bones[v.index] for v in f.verts]:
            continue
        if (c.z >= hz_max - 0.065 and c.y >= -0.092) or (c.z >= hz_min + 0.070 and c.y >= -0.005):
            keep_faces.append(f)
    del_faces = [f for f in bm.faces if f not in set(keep_faces)]
    if del_faces:
        bmesh.ops.delete(bm, geom=del_faces, context="FACES")

    bm.normal_update()
    for v in bm.verts:
        radial = Vector((v.co.x, v.co.y - cy, max(-0.04, (v.co.z - cz) * 0.85)))
        if radial.length > 1e-5:
            radial.normalize()
        else:
            radial = Vector((0.0, 0.0, 1.0))
        v.co += radial * 0.005
    if len(bm.faces) > 0:
        bmesh.ops.solidify(bm, geom=bm.faces[:], thickness=0.005)
    slot_keys = [side_key, mat_key] if side_key else [mat_key]
    crest_idx = 1 if side_key else 0
    for f in bm.faces:
        f.material_index = 0
        f.smooth = True

    # 2. Bold central mohawk fin swept from forehead hairline over crown to back nape
    n_arc = 11
    base_l: List[Any] = []
    base_r: List[Any] = []
    top_l: List[Any] = []
    top_r: List[Any] = []
    rx_base = crest_w * 0.52
    rx_top = crest_w * 0.22
    for i in range(n_arc):
        t = i / float(n_arc - 1)
        ang = math.radians(-58.0 + 168.0 * t)  # forehead (-58°) -> crown (0°) -> nape (+110°)
        by = cy + math.sin(ang) * (hy_max - cy + 0.005)
        bz = cz + math.cos(ang) * (hz_max - cz - 0.004)
        # Subtle serrated punk ridge along top crest
        spike = 0.009 * (1.0 if (i % 2 == 1) else -0.25) * math.sin(t * math.pi)
        h_local = crest_h * (0.45 + 0.65 * math.sin(t * math.pi)) + spike
        ny = math.sin(ang)
        nz = math.cos(ang)
        ty = by + ny * h_local
        tz = bz + nz * h_local
        w_taper = 0.65 + 0.35 * math.sin(t * math.pi)
        base_l.append(bm.verts.new(Vector((rx_base * w_taper, by, bz))))
        base_r.append(bm.verts.new(Vector((-rx_base * w_taper, by, bz))))
        top_l.append(bm.verts.new(Vector((rx_top * w_taper, ty, tz))))
        top_r.append(bm.verts.new(Vector((-rx_top * w_taper, ty, tz))))

    for i in range(n_arc - 1):
        for quad in (
            (base_l[i], base_l[i + 1], top_l[i + 1], top_l[i]),
            (base_r[i + 1], base_r[i], top_r[i], top_r[i + 1]),
            (top_l[i], top_l[i + 1], top_r[i + 1], top_r[i]),
        ):
            f = bm.faces.new(quad)
            f.material_index = crest_idx
            f.smooth = True
    # Cap front & back ends
    for quad in ((base_r[0], base_l[0], top_l[0], top_r[0]), (base_l[-1], base_r[-1], top_r[-1], top_l[-1])):
        f = bm.faces.new(quad)
        f.material_index = crest_idx
        f.smooth = True

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    out_mesh = bpy.data.meshes.new(f"{att_cfg.get('id', 'mohawk_crest')}_Mesh")
    bm.to_mesh(out_mesh)
    poly_mats = [f.material_index for f in bm.faces]
    bm.free()
    out_obj = bpy.data.objects.new(str(att_cfg.get("id") or "mohawk_crest"), out_mesh)
    bpy.context.collection.objects.link(out_obj)
    return out_obj, slot_keys, poly_mats


def _build_tactical_helmet_mesh(
    body_obj: Any,
    dom_bones: Sequence[str],
    att_cfg: Dict[str, Any],
) -> Tuple[Any, List[str], List[int]]:
    """Build an enclosed sci-fi/cyber tactical combat helmet + brow trim + recessed visor."""
    import bpy
    import bmesh
    from mathutils import Matrix, Vector

    head_bone = str(att_cfg.get("bone") or "DEF-head")
    mat_shell = str(att_cfg.get("material") or "pistol_metal")
    mat_trim = str(att_cfg.get("trim_material") or att_cfg.get("accent_material") or mat_shell)
    mat_visor = str(att_cfg.get("visor_material") or att_cfg.get("emission_material") or "shades")

    slot_keys: List[str] = [mat_shell]
    trim_idx = 0
    if mat_trim and mat_trim != mat_shell:
        trim_idx = len(slot_keys)
        slot_keys.append(mat_trim)
    if mat_visor in slot_keys and mat_visor != slot_keys[-1]:
        slot_keys.append(mat_visor)
    elif mat_visor not in slot_keys:
        slot_keys.append(mat_visor)
    visor_idx = len(slot_keys) - 1

    me = body_obj.data
    head_verts = [v.co.copy() for i, v in enumerate(me.vertices) if dom_bones[i] == head_bone]
    if not head_verts:
        head_verts = [Vector((0.0, 0.0, 1.69))]
    hz_min = min(v.z for v in head_verts)
    hz_max = max(v.z for v in head_verts)
    hy_min = min(v.y for v in head_verts)
    hy_max = max(v.y for v in head_verts)
    hx_max = max(abs(v.x) for v in head_verts)
    cy = 0.5 * (hy_min + hy_max) + 0.004
    cz = 0.5 * (hz_min + hz_max)

    bm = bmesh.new()
    bm.from_mesh(me)
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()

    keep_faces = []
    for f in bm.faces:
        c = f.calc_center_median()
        if head_bone not in [dom_bones[v.index] for v in f.verts]:
            continue
        # Enclose cranium, ears, nape, and jawline while leaving central eye visor recess open
        in_visor_window = (hz_min + 0.055 <= c.z <= hz_max - 0.068) and (c.y < -0.055) and (abs(c.x) < 0.072)
        if c.z >= hz_min + 0.025 and not in_visor_window:
            keep_faces.append(f)
    del_faces = [f for f in bm.faces if f not in set(keep_faces)]
    if del_faces:
        bmesh.ops.delete(bm, geom=del_faces, context="FACES")

    bm.normal_update()
    shell_off = float(att_cfg.get("thickness_m", 0.018))
    for v in bm.verts:
        radial = Vector((v.co.x, v.co.y - cy, (v.co.z - cz) * 0.90))
        if radial.length > 1e-5:
            radial.normalize()
        else:
            radial = Vector((0.0, 0.0, 1.0))
        v.co += radial * shell_off
    if len(bm.faces) > 0:
        bmesh.ops.solidify(bm, geom=bm.faces[:], thickness=0.012)
    for f in bm.faces:
        f.material_index = 0
        f.smooth = True

    def add_box(center: Tuple[float, float, float], size: Tuple[float, float, float], midx: int, rot_x: float = 0.0) -> None:
        ret = bmesh.ops.create_cube(bm, size=1.0)
        verts = ret["verts"]
        m = (
            Matrix.Translation(Vector(center))
            @ Matrix.Rotation(rot_x, 4, "X")
            @ Matrix.Diagonal((size[0], size[1], size[2], 1.0))
        )
        bmesh.ops.transform(bm, matrix=m, verts=verts)
        vset = set(verts)
        for f in bm.faces:
            if all(v in vset for v in f.verts):
                f.material_index = midx
                f.smooth = True

    # Reinforced brow ridge, crown spine & side comm pods (trim_idx)
    eye_z = float(att_cfg.get("eye_z", 1.703))
    add_box((0.0, hy_min - 0.012, eye_z + 0.036), (hx_max * 1.65, 0.034, 0.022), trim_idx, rot_x=-0.12)
    add_box((0.0, cy + 0.015, hz_max + 0.016), (0.034, 0.145, 0.018), trim_idx)
    for side in (-1.0, 1.0):
        add_box((side * (hx_max + 0.018), cy - 0.005, eye_z - 0.012), (0.018, 0.056, 0.048), trim_idx)
    # Contoured recessed glowing visor plate across eyes (visor_idx, tight to face for G-6 head aspect!)
    add_box((0.0, hy_min - 0.008, eye_z + 0.002), (hx_max * 1.48, 0.020, 0.046), visor_idx)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    out_mesh = bpy.data.meshes.new(f"{att_cfg.get('id', 'tactical_helmet')}_Mesh")
    bm.to_mesh(out_mesh)
    poly_mats = [f.material_index for f in bm.faces]
    bm.free()
    out_obj = bpy.data.objects.new(str(att_cfg.get("id") or "tactical_helmet"), out_mesh)
    bpy.context.collection.objects.link(out_obj)
    return out_obj, slot_keys, poly_mats


def _build_waist_scabbard_mesh(att_cfg: Dict[str, Any]) -> Tuple[Any, List[str], List[int]]:
    """Build an angled waist-slung blade scabbard on DEF-hips (left hip default `side=+1.0`)."""
    import bpy
    import bmesh
    from mathutils import Euler, Matrix, Vector

    mat_main = str(att_cfg.get("material") or "belt_holster")
    mat_acc = str(att_cfg.get("accent_material") or "chrome_ring")
    mat_emi = str(att_cfg.get("emission_material") or "")
    side = float(att_cfg.get("side", 1.0))  # +1.0 = left hip (+X), -1.0 = right hip (-X)
    length_m = max(0.35, float(att_cfg.get("length_m", 0.78)))

    slot_keys: List[str] = [mat_main]
    acc_idx = 0
    if mat_acc and mat_acc != mat_main:
        acc_idx = len(slot_keys)
        slot_keys.append(mat_acc)
    emi_idx = acc_idx
    if mat_emi:
        if mat_emi not in slot_keys:
            slot_keys.append(mat_emi)
        elif mat_emi != slot_keys[-1]:
            slot_keys.append(mat_emi)
        emi_idx = len(slot_keys) - 1

    bm = bmesh.new()
    # Anchor near hip outside waist, tilted diagonally back-and-down so hilt sits ready at front waist
    pivot = Vector((side * 0.168, 0.045, 0.855))
    scab_rot = Euler((math.radians(-58.0), math.radians(side * 8.0), 0.0), "XYZ").to_matrix().to_4x4()
    base_m = Matrix.Translation(pivot) @ scab_rot

    def add_scab_box(center: Tuple[float, float, float], size: Tuple[float, float, float], midx: int) -> None:
        ret = bmesh.ops.create_cube(bm, size=1.0)
        verts = ret["verts"]
        m = base_m @ Matrix.Translation(Vector(center)) @ Matrix.Diagonal((size[0], size[1], size[2], 1.0))
        bmesh.ops.transform(bm, matrix=m, verts=verts)
        vset = set(verts)
        for f in bm.faces:
            if all(v in vset for v in f.verts):
                f.material_index = midx
                f.smooth = True

    # Main scabbard sheath along local Z
    add_scab_box((0.0, 0.0, -0.10), (0.026, 0.048, length_m), 0)
    # Mouth collar (koiguchi) & end chape (kojiri)
    add_scab_box((0.0, 0.0, -0.10 + length_m * 0.48), (0.032, 0.056, 0.036), acc_idx)
    add_scab_box((0.0, 0.0, -0.10 - length_m * 0.48), (0.030, 0.052, 0.042), acc_idx)
    # Mid suspension ring & subtle glowing tech seam
    add_scab_box((0.0, 0.0, 0.04), (0.036, 0.060, 0.026), acc_idx)
    add_scab_box((side * 0.013, 0.010, -0.10), (0.006, 0.012, length_m * 0.78), emi_idx)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    out_mesh = bpy.data.meshes.new(f"{att_cfg.get('id', 'waist_scabbard')}_Mesh")
    bm.to_mesh(out_mesh)
    poly_mats = [f.material_index for f in bm.faces]
    bm.free()
    out_obj = bpy.data.objects.new(str(att_cfg.get("id") or "waist_scabbard"), out_mesh)
    bpy.context.collection.objects.link(out_obj)
    return out_obj, slot_keys, poly_mats


def _build_stage_prop_mesh(prop_type: str) -> Tuple[Any, List[str], List[int]]:
    """
    Build a floor-anchored context stage prop in real-world meters (floor z = 0.0,
    character facing -Y) so sitting/driving/hacking clips are physically grounded.
    """
    import bpy
    import bmesh
    from mathutils import Euler, Matrix, Vector

    bm = bmesh.new()
    slot_keys = ["stage_prop_frame", "stage_prop_cushion", "stage_prop_trim", "stage_prop_neon"]

    def add_box(
        center: Tuple[float, float, float],
        size: Tuple[float, float, float],
        midx: int,
        rot_deg: Tuple[float, float, float] = (0.0, 0.0, 0.0),
    ) -> None:
        ret = bmesh.ops.create_cube(bm, size=1.0)
        verts = ret["verts"]
        m = (
            Matrix.Translation(Vector(center))
            @ Euler(tuple(math.radians(a) for a in rot_deg), "XYZ").to_matrix().to_4x4()
            @ Matrix.Diagonal((size[0], size[1], size[2], 1.0))
        )
        bmesh.ops.transform(bm, matrix=m, verts=verts)
        vset = set(verts)
        for f in bm.faces:
            if all(v in vset for v in f.verts):
                f.material_index = midx
                f.smooth = True

    def add_cyl(
        center: Tuple[float, float, float],
        r1: float,
        r2: float,
        depth: float,
        midx: int,
        segments: int = 18,
        rot_deg: Tuple[float, float, float] = (0.0, 0.0, 0.0),
    ) -> None:
        ret = bmesh.ops.create_cone(
            bm, cap_ends=True, cap_tris=False, segments=segments, radius1=r1, radius2=r2, depth=depth
        )
        verts = ret["verts"]
        m = (
            Matrix.Translation(Vector(center))
            @ Euler(tuple(math.radians(a) for a in rot_deg), "XYZ").to_matrix().to_4x4()
        )
        bmesh.ops.transform(bm, matrix=m, verts=verts)
        vset = set(verts)
        for f in bm.faces:
            if all(v in vset for v in f.verts):
                f.material_index = midx
                f.smooth = True

    if prop_type == "neon_barstool":
        # Heavy floor disc (z=0.0..0.03) + hydraulic column + footrest + glowing rim + cushion seat
        add_cyl((0.0, 0.05, 0.015), 0.24, 0.22, 0.030, 0, segments=20)
        add_cyl((0.0, 0.05, 0.275), 0.038, 0.034, 0.50, 2, segments=14)
        # Footrest ring bars at z=0.20
        add_cyl((0.0, 0.05, 0.20), 0.19, 0.19, 0.018, 2, segments=18)
        add_box((0.0, 0.05, 0.20), (0.37, 0.020, 0.018), 2)
        add_box((0.0, 0.05, 0.20), (0.020, 0.37, 0.018), 2)
        # Glowing neon under-seat ring
        add_cyl((0.0, 0.05, 0.515), 0.195, 0.195, 0.022, 3, segments=20)
        # Sculpted barstool leather cushion directly beneath seated hips
        add_cyl((0.0, 0.05, 0.560), 0.205, 0.195, 0.072, 1, segments=20)
        # Low sleek lumbar back rail
        add_box((0.0, 0.245, 0.65), (0.28, 0.032, 0.085), 1)
        add_box((-0.11, 0.225, 0.59), (0.022, 0.022, 0.14), 2, rot_deg=(-12.0, 0.0, 0.0))
        add_box((0.11, 0.225, 0.59), (0.022, 0.022, 0.14), 2, rot_deg=(-12.0, 0.0, 0.0))

    elif prop_type == "cyber_bike_cockpit":
        # Grounded heavy front/rear tires flush at z=0.0 + cruiser chassis + saddle + front cowl + handlebars
        # Rear wheel (y=+0.52, r=0.28) & Front wheel (y=-0.64, r=0.28) sitting flush on z=0.0
        add_cyl((0.0, 0.52, 0.28), 0.28, 0.28, 0.18, 0, segments=20, rot_deg=(0.0, 90.0, 0.0))
        add_cyl((0.0, 0.52, 0.28), 0.16, 0.16, 0.195, 3, segments=16, rot_deg=(0.0, 90.0, 0.0))
        add_cyl((0.0, -0.64, 0.28), 0.28, 0.28, 0.15, 0, segments=20, rot_deg=(0.0, 90.0, 0.0))
        add_cyl((0.0, -0.64, 0.28), 0.15, 0.15, 0.165, 3, segments=16, rot_deg=(0.0, 90.0, 0.0))
        # Low-slung armored chassis & engine block
        add_box((0.0, -0.04, 0.34), (0.30, 0.96, 0.30), 0)
        add_box((0.0, -0.06, 0.22), (0.36, 0.52, 0.14), 2)
        # Rider saddle cushion directly beneath seated hips (z ~ 0.54)
        add_box((0.0, 0.10, 0.54), (0.28, 0.36, 0.09), 1)
        add_box((0.0, 0.34, 0.62), (0.26, 0.16, 0.14), 0, rot_deg=(28.0, 0.0, 0.0))
        # Sculpted forward tank cowl + aerodynamic windscreen fairing
        add_box((0.0, -0.34, 0.68), (0.34, 0.44, 0.24), 0, rot_deg=(-22.0, 0.0, 0.0))
        add_box((0.0, -0.52, 0.88), (0.28, 0.26, 0.04), 3, rot_deg=(-48.0, 0.0, 0.0))
        # Twin front fork struts + handlebars positioned at rider hands
        for sx in (-0.11, 0.11):
            add_box((sx, -0.50, 0.54), (0.042, 0.048, 0.62), 2, rot_deg=(26.0, 0.0, 0.0))
        add_box((0.0, -0.35, 0.86), (0.56, 0.036, 0.036), 2)
        # Neon side light strips & headlight visor
        for sx in (-0.165, 0.165):
            add_box((sx, -0.14, 0.42), (0.016, 0.62, 0.028), 3)
        add_box((0.0, -0.60, 0.66), (0.24, 0.04, 0.07), 3)

    else:
        # Default: "work_pedestal_console" (grounded cyber-terminal / workbench in front of actor at -Y)
        # Heavy floor base plate (z=0.0..0.045)
        add_box((0.0, -0.46, 0.022), (0.56, 0.40, 0.045), 0)
        # Angled pedestal column + chrome reinforcement struts
        add_box((0.0, -0.48, 0.44), (0.38, 0.26, 0.80), 0)
        for sx in (-0.21, 0.21):
            add_box((sx, -0.46, 0.44), (0.032, 0.30, 0.78), 2)
        # Slanted ergonomic keyboard/deck tabletop (facing +Y toward actor)
        add_box((0.0, -0.40, 0.86), (0.58, 0.36, 0.055), 0, rot_deg=(16.0, 0.0, 0.0))
        add_box((0.0, -0.38, 0.895), (0.44, 0.22, 0.018), 3, rot_deg=(16.0, 0.0, 0.0))
        # Vertical glowing holographic terminal display + data bar
        add_box((0.0, -0.54, 1.12), (0.54, 0.024, 0.32), 3, rot_deg=(-8.0, 0.0, 0.0))
        add_box((0.0, -0.555, 1.12), (0.58, 0.020, 0.36), 2, rot_deg=(-8.0, 0.0, 0.0))
        # Lower status light strip
        add_box((0.0, -0.345, 0.56), (0.30, 0.018, 0.028), 3)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    out_mesh = bpy.data.meshes.new(f"StageProp_{prop_type}_Mesh")
    bm.to_mesh(out_mesh)
    poly_mats = [f.material_index for f in bm.faces]
    bm.free()
    out_obj = bpy.data.objects.new(f"StageProp_{prop_type}", out_mesh)
    bpy.context.collection.objects.link(out_obj)
    return out_obj, slot_keys, poly_mats


def _collect_referenced_stage_props(spec: Dict[str, Any]) -> List[str]:
    """Collect all unique `stage_prop` names declared anywhere in `spec`."""
    found: List[str] = []

    def _add(val: Any) -> None:
        if isinstance(val, str):
            s = val.strip()
            if s in STAGE_PROP_TYPES and s not in found:
                found.append(s)

    fc = spec.get("gltf_foundry") if isinstance(spec.get("gltf_foundry"), dict) else {}
    for sp in fc.get("stage_props") or []:
        _add(sp if isinstance(sp, str) else (sp.get("type") if isinstance(sp, dict) else ""))

    raw_anims = spec.get("animations")
    anim_entries = (
        list(raw_anims.values())
        if isinstance(raw_anims, dict)
        else (list(raw_anims) if isinstance(raw_anims, list) else [])
    )
    for a in anim_entries:
        if not isinstance(a, dict):
            continue
        _add(a.get("stage_prop"))
        for fr in a.get("frames") or []:
            if isinstance(fr, dict):
                _add(fr.get("stage_prop"))

    sc = spec.get("turntable_showcase") if isinstance(spec.get("turntable_showcase"), dict) else {}
    for bucket in ("sheet_poses", "video_clips"):
        for item in sc.get(bucket) or []:
            if isinstance(item, dict):
                _add(item.get("stage_prop"))

    return found


def _build_hand_weapon_mesh(
    rig_obj: Any,
    att_cfg: Dict[str, Any],
    bone_map: Optional[Dict[str, str]] = None,
) -> Tuple[Any, List[str], List[int]]:
    """
    Build declarative weapon/tool/VFX attachments in the target bone's exact rest-space frame:
      - `cyber_blade`: scalable hilt + guard + glowing edge along `+Z_bone` (`length_m`, `width_m`)
      - `arc_smear`: curved crescent slash smear ribbon attached to hand
      - `heavy_pistol`: detailed heavy handgun along `+Y_bone` (barrel) / `+Z_bone` (top)
      - `muzzle_flash`: crisp star-cone muzzle burst at pistol barrel tip
      - `wrist_holo_deck`: forearm deck housing + floating glowing holographic ring/disc (`radius_m`)
      - `forearm_buckler`: angled tactical riot/energy buckler shield plate along forearm (`length_m`, `width_m`)
      - `hand_tool`: configurable procedural tool (`subtype`: `scanner` | `wrench` | `ladle_cleaver`)
    """
    import bpy
    import bmesh
    from mathutils import Matrix, Vector

    atype = str(att_cfg.get("type") or "cyber_blade")
    raw_bone = str(att_cfg.get("bone") or "DEF-hand.R")
    bone_name = (
        bone_map.get(raw_bone, raw_bone)
        if (bone_map and raw_bone not in rig_obj.data.bones)
        else raw_bone
    )
    b = rig_obj.data.bones.get(bone_name)
    if b is None and bone_map:
        b = rig_obj.data.bones.get(bone_map.get("hand_r", ""))
    if b is None:
        b = rig_obj.data.bones[0]
    bone_m = b.matrix_local.copy()  # local bone space -> armature rest space
    bone_len = float(getattr(b, "length", 0.10) or 0.10)

    bm = bmesh.new()
    slot_keys: List[str] = []

    def add_local_box(
        center: Tuple[float, float, float],
        size: Tuple[float, float, float],
        mat_idx: int,
        rot_euler: Tuple[float, float, float] = (0.0, 0.0, 0.0),
    ) -> None:
        from mathutils import Euler
        ret = bmesh.ops.create_cube(bm, size=1.0)
        verts = ret["verts"]
        m_loc = (
            Matrix.Translation(Vector(center))
            @ Euler(rot_euler, "XYZ").to_matrix().to_4x4()
            @ Matrix.Diagonal((size[0], size[1], size[2], 1.0))
        )
        bmesh.ops.transform(bm, matrix=bone_m @ m_loc, verts=verts)
        vset = set(verts)
        for f in bm.faces:
            if all(v in vset for v in f.verts):
                f.material_index = mat_idx
                f.smooth = True

    def add_local_ring_xy(
        center: Tuple[float, float, float],
        r_in: float,
        r_out: float,
        thickness: float,
        mat_idx: int,
        segments: int = 16,
    ) -> None:
        cx, cy, cz = center
        ring_in = []
        ring_out = []
        for si in range(segments):
            ang = (2.0 * math.pi * si) / float(segments)
            ca, sa = math.cos(ang), math.sin(ang)
            ring_in.append(bm.verts.new(bone_m @ Vector((cx + ca * r_in, cy + sa * r_in, cz))))
            ring_out.append(bm.verts.new(bone_m @ Vector((cx + ca * r_out, cy + sa * r_out, cz))))
        ring_faces = []
        for si in range(segments):
            sn = (si + 1) % segments
            f = bm.faces.new((ring_in[si], ring_out[si], ring_out[sn], ring_in[sn]))
            f.material_index = mat_idx
            f.smooth = True
            ring_faces.append(f)
        if ring_faces and thickness > 0.0:
            sol = bmesh.ops.solidify(bm, geom=ring_faces, thickness=thickness)
            for g in sol.get("geom", []):
                if isinstance(g, bmesh.types.BMFace):
                    g.material_index = mat_idx
                    g.smooth = True

    def add_local_disc_xy(
        center: Tuple[float, float, float],
        radius: float,
        thickness: float,
        mat_idx: int,
        segments: int = 12,
    ) -> None:
        ret = bmesh.ops.create_cone(
            bm,
            cap_ends=True,
            cap_tris=False,
            segments=segments,
            radius1=radius,
            radius2=radius,
            depth=thickness,
        )
        verts = ret["verts"]
        bmesh.ops.transform(bm, matrix=bone_m @ Matrix.Translation(Vector(center)), verts=verts)
        vset = set(verts)
        for f in bm.faces:
            if all(v in vset for v in f.verts):
                f.material_index = mat_idx
                f.smooth = True

    def build_three_tier_slots(primary: str, secondary: str, emissive: str) -> Tuple[List[str], int, int]:
        keys: List[str] = [primary]
        sec_idx = 0
        if secondary and secondary != primary:
            sec_idx = len(keys)
            keys.append(secondary)
        emi_idx = sec_idx
        if emissive:
            if emissive in keys:
                # Ensure emissive key is placed at the last slot when it is distinct from primary
                if emissive != keys[-1]:
                    keys.append(emissive)
                emi_idx = len(keys) - 1
            else:
                emi_idx = len(keys)
                keys.append(emissive)
        return keys, sec_idx, emi_idx

    if atype == "cyber_blade":
        mat_hilt = str(att_cfg.get("hilt_material") or "pistol_metal")
        mat_edge = str(att_cfg.get("material") or "blade_edge")
        slot_keys = [mat_hilt, mat_edge]
        blade_len = max(0.18, float(att_cfg.get("length_m", 0.94)))
        len_scale = blade_len / 0.94
        blade_w = max(0.020, float(att_cfg.get("width_m", 0.058)))
        w_scale = blade_w / 0.058
        t_scale = 0.65 + 0.35 * w_scale

        grip_len = max(0.12, 0.18 * min(1.0, 0.65 + 0.35 * len_scale))
        grip_z = 0.04 - 0.5 * grip_len
        # Grip inside palm (y_local ≈ 0.055), blade extending along +Z_bone
        add_local_box((0.0, 0.055, grip_z), (0.024, 0.030, grip_len), 0)
        # Tsuba / guard
        add_local_box(
            (0.0, 0.055, 0.05),
            (0.048 * min(1.3, 0.60 + 0.40 * w_scale), 0.072 * (0.55 + 0.45 * w_scale), 0.020),
            0,
        )
        # Dark metallic spine along blade
        spine_len = 0.84 * len_scale
        add_local_box(
            (0.0, 0.055 - 0.009 * w_scale, 0.06 + 0.5 * spine_len),
            (0.016 * t_scale, 0.028 * w_scale, spine_len),
            0,
        )
        # Glowing high-frequency cutting edge
        edge_len = 0.86 * len_scale
        add_local_box(
            (0.0, 0.055 + 0.019 * w_scale, 0.07 + 0.5 * edge_len),
            (0.022 * t_scale, 0.030 * w_scale, edge_len),
            1,
        )
        # Tapered blade tip
        tip_len = max(0.045, 0.10 * len_scale)
        add_local_box(
            (0.0, 0.055 + 0.011 * w_scale, 0.07 + edge_len + 0.30 * tip_len),
            (0.016 * t_scale, 0.026 * w_scale, tip_len),
            1,
            rot_euler=(-0.18, 0.0, 0.0),
        )

    elif atype == "arc_smear":
        mat_smear = str(att_cfg.get("material") or "smear_cyan")
        slot_keys = [mat_smear]
        # Curved crescent ribbon trailing behind the blade sweep in bone Y-Z plane
        n_seg = 12
        r_in = 0.24
        r_out = 0.94
        ring_in = []
        ring_out = []
        for i in range(n_seg):
            t = i / float(n_seg - 1)
            ang = math.radians(-18.0 + 115.0 * t)
            # Taper outer width toward tail
            r_cur = r_in + (r_out - r_in) * (1.0 - 0.58 * t)
            p_in = bone_m @ Vector((0.0, 0.055 + math.sin(ang) * r_in, math.cos(ang) * r_in))
            p_out = bone_m @ Vector((0.0, 0.055 + math.sin(ang) * r_cur, math.cos(ang) * r_cur))
            ring_in.append(bm.verts.new(p_in))
            ring_out.append(bm.verts.new(p_out))
        faces = []
        for i in range(n_seg - 1):
            f = bm.faces.new((ring_in[i], ring_out[i], ring_out[i + 1], ring_in[i + 1]))
            f.material_index = 0
            faces.append(f)
        if faces:
            bmesh.ops.solidify(bm, geom=faces, thickness=0.024)

    elif atype == "heavy_pistol":
        mat_gun = str(att_cfg.get("material") or "pistol_metal")
        mat_chrome = str(att_cfg.get("accent_material") or "chrome_arm")
        slot_keys = [mat_gun, mat_chrome]
        # Barrel points along +Y_bone (forearm/finger direction), slide on top along +Z_bone!
        # Grip inside palm
        add_local_box((0.0, 0.045, -0.028), (0.036, 0.058, 0.125), 0, rot_euler=(0.18, 0.0, 0.0))
        # Lower receiver frame
        add_local_box((0.0, 0.175, 0.040), (0.038, 0.255, 0.044), 0)
        # Brushed-chrome heavy upper slide
        add_local_box((0.0, 0.195, 0.074), (0.040, 0.295, 0.040), 1)
        # Extended muzzle compensator
        add_local_box((0.0, 0.350, 0.068), (0.034, 0.050, 0.052), 0)

    elif atype == "muzzle_flash":
        mat_mf = str(att_cfg.get("material") or "muzzle_flash")
        slot_keys = [mat_mf]
        # Crisp bright star-cone blast right at pistol barrel tip (y_local = 0.35..0.58)
        add_local_box((0.0, 0.44, 0.065), (0.045, 0.21, 0.055), 0)
        add_local_box((0.0, 0.39, 0.065), (0.040, 0.09, 0.17), 0)
        add_local_box((0.0, 0.41, 0.065), (0.14, 0.09, 0.042), 0)

    elif atype == "wrist_holo_deck":
        mat_deck = str(att_cfg.get("material") or "pistol_metal")
        mat_holo = str(
            att_cfg.get("holo_material")
            or att_cfg.get("emission_material")
            or "blade_edge"
        )
        slot_keys = [mat_deck, mat_holo] if mat_holo != mat_deck else [mat_deck]
        holo_idx = len(slot_keys) - 1
        radius_m = max(0.045, float(att_cfg.get("radius_m", 0.11)))

        # Anchor cleanly near dorsal wrist whether bound to forearm or hand bone
        y_anchor = (bone_len * 0.72) if bone_len > 0.16 else 0.025
        z_deck = 0.054
        # Forearm deck housing + compact wrap-around cuff straps
        add_local_box((0.0, y_anchor, z_deck), (0.068, 0.116, 0.024), 0)
        add_local_box((0.0, y_anchor - 0.028, z_deck + 0.008), (0.056, 0.040, 0.016), 0)
        add_local_box((-0.044, y_anchor, 0.006), (0.014, 0.056, 0.088), 0)
        add_local_box((0.044, y_anchor, 0.006), (0.014, 0.056, 0.088), 0)
        add_local_box((0.0, y_anchor, -0.040), (0.080, 0.046, 0.014), 0)
        # Emitter projector node on top of housing
        add_local_box((0.0, y_anchor + 0.018, z_deck + 0.016), (0.032, 0.032, 0.010), holo_idx)
        # Floating glowing holographic ring + core disc + cardinal holo ticks above palm/wrist
        z_holo = z_deck + 0.062
        holo_c = (0.0, y_anchor + 0.018, z_holo)
        add_local_ring_xy(holo_c, radius_m * 0.72, radius_m, 0.010, holo_idx, segments=16)
        add_local_disc_xy(holo_c, radius_m * 0.38, 0.008, holo_idx, segments=12)
        tick_len = radius_m * 0.34
        tick_off = radius_m * 0.56
        add_local_box((holo_c[0] + tick_off, holo_c[1], z_holo), (tick_len, 0.012, 0.009), holo_idx)
        add_local_box((holo_c[0] - tick_off, holo_c[1], z_holo), (tick_len, 0.012, 0.009), holo_idx)
        add_local_box((holo_c[0], holo_c[1] + tick_off, z_holo), (0.012, tick_len, 0.009), holo_idx)
        add_local_box((holo_c[0], holo_c[1] - tick_off, z_holo), (0.012, tick_len, 0.009), holo_idx)

    elif atype == "forearm_buckler":
        mat_body = str(att_cfg.get("material") or "pistol_metal")
        mat_trim = str(att_cfg.get("trim_material") or mat_body)
        mat_emi = str(att_cfg.get("emission_material") or "")
        slot_keys, trim_idx, emi_idx = build_three_tier_slots(mat_body, mat_trim, mat_emi)

        length_m = max(0.20, float(att_cfg.get("length_m", 0.48)))
        width_m = max(0.12, float(att_cfg.get("width_m", 0.26)))
        y_center = (bone_len * 0.58) if bone_len > 0.16 else 0.055
        z_plate = 0.074

        # Forearm mounting bracket clamp
        add_local_box((0.0, y_center, 0.042), (0.072, min(0.20, length_m * 0.42), 0.048), 0)
        # Central armored shield plate
        add_local_box((0.0, y_center, z_plate), (width_m * 0.58, length_m * 0.88, 0.026), 0)
        # Angled tactical left & right riot shield side wings
        wing_w = width_m * 0.28
        wing_x = width_m * 0.35
        add_local_box(
            (-wing_x, y_center, z_plate - 0.012),
            (wing_w, length_m * 0.82, 0.022),
            0,
            rot_euler=(0.0, -0.32, 0.0),
        )
        add_local_box(
            (wing_x, y_center, z_plate - 0.012),
            (wing_w, length_m * 0.82, 0.022),
            0,
            rot_euler=(0.0, 0.32, 0.0),
        )
        # Reinforced top/bottom brow bumpers & lateral trim rails
        add_local_box((0.0, y_center + length_m * 0.44, z_plate + 0.004), (width_m * 0.72, 0.036, 0.030), trim_idx)
        add_local_box((0.0, y_center - length_m * 0.44, z_plate + 0.004), (width_m * 0.64, 0.036, 0.030), trim_idx)
        add_local_box((-width_m * 0.28, y_center, z_plate + 0.010), (0.020, length_m * 0.78, 0.016), trim_idx)
        add_local_box((width_m * 0.28, y_center, z_plate + 0.010), (0.020, length_m * 0.78, 0.016), trim_idx)
        # Glowing recessed energy core / visor strip along shield face
        add_local_box((0.0, y_center + length_m * 0.14, z_plate + 0.015), (width_m * 0.40, length_m * 0.14, 0.012), emi_idx)
        add_local_box((0.0, y_center - length_m * 0.10, z_plate + 0.015), (0.024, length_m * 0.42, 0.012), emi_idx)

    elif atype == "hand_tool":
        subtype = str(att_cfg.get("subtype") or "scanner").strip().lower()
        mat_main = str(att_cfg.get("material") or "pistol_metal")
        mat_acc = str(att_cfg.get("accent_material") or mat_main)
        mat_emi = str(att_cfg.get("emission_material") or "")
        slot_keys, acc_idx, emi_idx = build_three_tier_slots(mat_main, mat_acc, mat_emi)

        if subtype == "wrench":
            # Heavy mechanical torque wrench / spanner along +Z_bone
            add_local_box((0.0, 0.055, -0.04), (0.028, 0.034, 0.18), 0)
            add_local_box((0.0, 0.055, 0.21), (0.026, 0.042, 0.36), 0)
            add_local_box((0.0, 0.074, 0.18), (0.032, 0.020, 0.22), acc_idx)
            # Open C-jaw head
            add_local_box((0.0, 0.055, 0.405), (0.036, 0.118, 0.048), acc_idx)
            add_local_box((0.0, 0.102, 0.468), (0.032, 0.030, 0.106), acc_idx, rot_euler=(0.14, 0.0, 0.0))
            add_local_box((0.0, 0.008, 0.462), (0.032, 0.028, 0.092), acc_idx, rot_euler=(-0.14, 0.0, 0.0))
            # Torque status indicator core
            add_local_box((0.0, 0.055, 0.390), (0.040, 0.028, 0.036), emi_idx)
        elif subtype == "ladle_cleaver":
            # Broad heavy rectangular culinary cleaver / chopper along +Z_bone
            add_local_box((0.0, 0.055, -0.04), (0.026, 0.034, 0.17), 0)
            add_local_box((0.0, 0.055, 0.052), (0.032, 0.046, 0.024), acc_idx)
            # Reinforced spine + broad rectangular cleaver blade + heated edge strip
            add_local_box((0.0, 0.032, 0.225), (0.022, 0.022, 0.325), 0)
            add_local_box((0.0, 0.088, 0.225), (0.014, 0.118, 0.320), acc_idx)
            add_local_box((0.0, 0.146, 0.225), (0.016, 0.018, 0.312), emi_idx)
        else:
            # Default: "scanner" (handheld diagnostic / optical scanner along +Y_bone)
            add_local_box((0.0, 0.045, -0.025), (0.032, 0.052, 0.115), 0, rot_euler=(0.18, 0.0, 0.0))
            add_local_box((0.0, 0.135, 0.042), (0.068, 0.155, 0.046), 0)
            add_local_box((0.0, 0.130, 0.068), (0.056, 0.125, 0.014), acc_idx)
            add_local_box((-0.036, 0.135, 0.044), (0.010, 0.135, 0.028), acc_idx)
            add_local_box((0.036, 0.135, 0.044), (0.010, 0.135, 0.028), acc_idx)
            # Glowing emitter lens, rear screen & short projected scan-fan plate
            add_local_box((0.0, 0.218, 0.044), (0.058, 0.018, 0.026), emi_idx)
            add_local_box((0.0, 0.078, 0.070), (0.044, 0.038, 0.012), emi_idx)
            add_local_box((0.0, 0.275, 0.044), (0.095, 0.085, 0.008), emi_idx)

    elif atype == "tactical_carbine":
        mat_body = str(att_cfg.get("material") or "pistol_metal")
        mat_acc = str(att_cfg.get("accent_material") or "chrome_arm")
        mat_emi = str(att_cfg.get("emission_material") or "")
        slot_keys, acc_idx, emi_idx = build_three_tier_slots(mat_body, mat_acc, mat_emi)
        # Compact tactical assault carbine pointing along +Y_bone (barrel) with optics on +Z_bone
        # Collapsible buttstock extending back along -Y_bone
        add_local_box((0.0, -0.115, 0.048), (0.036, 0.210, 0.074), 0)
        add_local_box((0.0, -0.225, 0.038), (0.042, 0.028, 0.110), acc_idx)
        # Ergonomic grip inside palm
        add_local_box((0.0, 0.042, -0.030), (0.034, 0.056, 0.125), 0, rot_euler=(0.20, 0.0, 0.0))
        # Lower & upper receiver body
        add_local_box((0.0, 0.185, 0.056), (0.046, 0.340, 0.078), 0)
        # Curved forward magazine
        add_local_box((0.0, 0.205, -0.048), (0.030, 0.062, 0.145), acc_idx, rot_euler=(-0.18, 0.0, 0.0))
        # Perforated barrel shroud & suppressor tip
        add_local_box((0.0, 0.435, 0.060), (0.040, 0.210, 0.052), acc_idx)
        add_local_box((0.0, 0.595, 0.062), (0.034, 0.140, 0.034), 0)
        # Top holographic reflex sight + side tactical laser bar
        add_local_box((0.0, 0.175, 0.112), (0.038, 0.105, 0.040), acc_idx)
        add_local_box((0.0, 0.175, 0.114), (0.022, 0.022, 0.024), emi_idx)
        add_local_box((0.024, 0.415, 0.062), (0.010, 0.145, 0.014), emi_idx)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    for f in bm.faces:
        f.smooth = True
    out_mesh = bpy.data.meshes.new(f"{att_cfg.get('id', atype)}_Mesh")
    bm.to_mesh(out_mesh)
    poly_mats = [f.material_index for f in bm.faces]
    bm.free()
    out_obj = bpy.data.objects.new(str(att_cfg.get("id") or atype), out_mesh)
    bpy.context.collection.objects.link(out_obj)
    return out_obj, slot_keys, poly_mats


def _build_cloned_garment_shell(
    body_obj: Any,
    rig_obj: Any,
    dom_bones: Sequence[str],
    shell_cfg: Dict[str, Any],
) -> Dict[str, Any]:
    """
    Clone real topology from `body_obj` (preserving ALL Rigify vertex groups & Armature
    modifier!), apply smooth outward offset/solidify, plus optional stand-up collar and
    weight-transferred A-line coat skirt.
    """
    import bpy
    import bmesh
    from mathutils import Vector

    gid = str(shell_cfg["id"])
    slot_group = str(shell_cfg.get("slot_group") or "torso_outer")
    mat_key = str(shell_cfg.get("material") or "vest_cloth")
    trim_key = str(shell_cfg.get("trim_material") or "")
    include_bones = list(shell_cfg.get("bones") or [])
    exclude_bones = list(shell_cfg.get("exclude_bones") or [])
    normal_off = float(shell_cfg.get("normal_offset_m", 0.012))
    # Clamp shoulder pad boost <= 0.015m so jackets look tailored instead of puffy Michelin-man sleeves
    shoulder_boost = min(0.015, max(0.0, float(shell_cfg.get("shoulder_boost_m", 0.0))))
    solidify_m = float(shell_cfg.get("solidify_m", 0.007))
    front_open = shell_cfg.get("front_opening")
    sleeve_cuts = shell_cfg.get("sleeve_cuts") or {}
    collar_cfg = shell_cfg.get("collar")
    skirt_cfg = shell_cfg.get("skirt")
    neck_scoop = shell_cfg.get("neckline_scoop")
    tactical_panels = shell_cfg.get("tactical_panels")
    smooth_iters = max(0, min(6, int(shell_cfg.get("smooth_iterations", 0))))

    # Clone object + mesh data (keeps ALL 53 vertex groups + Armature modifier!)
    shell_mesh = body_obj.data.copy()
    shell_mesh.name = f"Shell_{gid}_Mesh"
    shell_obj = body_obj.copy()
    shell_obj.name = f"Shell_{gid}"
    shell_obj.data = shell_mesh
    bpy.context.collection.objects.link(shell_obj)
    shell_obj.parent = rig_obj
    shell_obj.matrix_parent_inverse.identity()

    # Keep only Armature modifier
    for m in list(shell_obj.modifiers):
        if m.type != "ARMATURE":
            shell_obj.modifiers.remove(m)

    bm = bmesh.new()
    bm.from_mesh(shell_mesh)
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    deform_layer = bm.verts.layers.deform.verify()
    vg_index_by_name = {g.name: g.index for g in shell_obj.vertex_groups}

    keep_set = set()
    for f in bm.faces:
        c = f.calc_center_median()
        f_bones = [dom_bones[v.index] for v in f.verts]
        if exclude_bones and any(_match_bone_patterns(bn, exclude_bones) for bn in f_bones):
            continue
        if include_bones and not any(_match_bone_patterns(bn, include_bones) for bn in f_bones):
            continue
        if not _point_matches_bounds((c.x, c.y, c.z), shell_cfg):
            continue
        # Optional sleeve length trim (e.g., expose chrome left forearm beyond x > 0.44)
        skip_sleeve = False
        for sb_pat, max_abs_x in sleeve_cuts.items():
            if any(_match_bone_patterns(bn, [sb_pat]) for bn in f_bones):
                if abs(c.x) > float(max_abs_x):
                    skip_sleeve = True
                    break
        if skip_sleeve:
            continue
        # Optional front opening (so dark inner tee shows on open jacket / duster!)
        if isinstance(front_open, dict):
            fy_max = float(front_open.get("y_max", -0.055))
            fx_half = float(front_open.get("abs_x_max", 0.068))
            fz_min = float(front_open.get("z_min", 0.90))
            fz_max = float(front_open.get("z_max", 1.56))
            if c.y < fy_max and abs(c.x) < fx_half and fz_min <= c.z <= fz_max:
                continue
        # Optional clean U/V neckline scoop cutout on sleeveless vests/tops
        if isinstance(neck_scoop, dict):
            ns_depth = float(neck_scoop.get("depth_z_m", 0.062))
            ns_hw = float(neck_scoop.get("half_width_x_m", 0.068))
            ns_y_max = float(neck_scoop.get("front_y_max", -0.015))
            zr_sh = shell_cfg.get("z_range")
            ns_z_top = float(zr_sh[1]) if (isinstance(zr_sh, (list, tuple)) and len(zr_sh) == 2) else 1.505
            if c.y < ns_y_max and c.z > (ns_z_top - ns_depth - 0.025) and abs(c.x) < ns_hw:
                nx = abs(c.x) / max(0.01, ns_hw)
                nz = max(0.0, (ns_z_top - c.z) / max(0.01, ns_depth))
                if (nx * nx + nz * nz) < 1.0:
                    continue
        keep_set.add(f)

    del_faces = [f for f in bm.faces if f not in keep_set]
    if del_faces:
        bmesh.ops.delete(bm, geom=del_faces, context="FACES")

    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    bm.faces.ensure_lookup_table()

    # Optional light tangential relaxation (preserves silhouette volume while smoothing rib creases)
    if smooth_iters > 0 and len(bm.verts) > 0:
        for _ in range(min(3, smooth_iters)):
            new_pos: Dict[int, Vector] = {}
            for v in bm.verts:
                if v.is_boundary:
                    continue
                nbs = [e.other_vert(v).co for e in v.link_edges]
                if len(nbs) >= 3:
                    avg = sum(nbs, Vector((0.0, 0.0, 0.0))) / float(len(nbs))
                    new_pos[v.index] = v.co.lerp(avg, 0.28)
            for v in bm.verts:
                if v.index in new_pos:
                    v.co = new_pos[v.index]

    bm.normal_update()

    # Smooth outward inflation with tailored sleeve slimming & clamped shoulder pad boost
    for v in bm.verts:
        dvert = v[deform_layer]
        sh_w = 0.0
        for sname in ("DEF-shoulder.L", "DEF-shoulder.R"):
            gi = vg_index_by_name.get(sname)
            if gi is not None and gi in dvert:
                sh_w += float(dvert[gi])
        ua_w = 0.0
        for sname in ("DEF-upper_arm.L", "DEF-upper_arm.R"):
            gi = vg_index_by_name.get(sname)
            if gi is not None and gi in dvert:
                ua_w += float(dvert[gi])
        fa_w = 0.0
        for sname in ("DEF-forearm.L", "DEF-forearm.R"):
            gi = vg_index_by_name.get(sname)
            if gi is not None and gi in dvert:
                fa_w += float(dvert[gi])

        sh_factor = min(1.0, sh_w + 0.45 * ua_w) * (1.0 if v.co.z > 1.38 else 0.30)
        # Taper radial inflation on sleeves so arms stay crisp & tailored (no puffy balloons)
        sleeve_taper = 1.0 - 0.38 * min(1.0, ua_w) - 0.48 * min(1.0, fa_w)
        sleeve_taper = max(0.46, min(1.0, sleeve_taper))
        off = normal_off * sleeve_taper + shoulder_boost * sh_factor * (1.0 - 0.65 * min(1.0, fa_w))
        # Blend face normal with radial torso direction on torso core to fill out mannequin rib creases smoothly
        if abs(v.co.x) < 0.19 and 1.00 <= v.co.z <= 1.48:
            rad = Vector((v.co.x, v.co.y, 0.0))
            if rad.length > 1e-4:
                rad.normalize()
                push_dir = (v.normal * 0.55 + rad * 0.45).normalized()
            else:
                push_dir = v.normal
            # Gently fill waist/ab hollow so leather jackets & coats hang straight and tailored
            waist_fill = 0.008 * max(0.0, 1.0 - abs(v.co.z - 1.15) / 0.16) if (collar_cfg or skirt_cfg) else 0.0
            v.co += push_dir * (off + waist_fill)
        else:
            v.co += v.normal * off
        if shoulder_boost > 0.0 and v.co.z > 1.40 and abs(v.co.x) > 0.11 and abs(v.co.x) < 0.27:
            v.co.z += shoulder_boost * 0.28 * sh_factor

    slot_keys = [mat_key]
    trim_idx = 0
    if trim_key:
        slot_keys.append(trim_key)
        trim_idx = 1

    for f in bm.faces:
        f.material_index = 0
        f.smooth = True

    # Optional declarative 3D tactical armor panel relief (ballistic chest trauma plates + ab ribs)
    if isinstance(tactical_panels, dict):
        seam_mat = str(tactical_panels.get("seam_material") or trim_key or mat_key)
        if seam_mat not in slot_keys:
            slot_keys.append(seam_mat)
        seam_idx = slot_keys.index(seam_mat)
        relief_m = float(tactical_panels.get("relief_m", 0.0045))
        ab_ribs = max(0, min(5, int(tactical_panels.get("ab_ribs", 3))))
        # Horizontal panel seam heights across ballistic front torso
        seam_zs: List[float] = [1.288]
        if ab_ribs > 0:
            z_lo_ab, z_hi_ab = 1.072, 1.288
            for ri in range(1, ab_ribs):
                seam_zs.append(z_lo_ab + (z_hi_ab - z_lo_ab) * (ri / float(ab_ribs)))
        # Bisect crisp horizontal & central tactical channels cleanly on front torso
        for sz in seam_zs:
            for dz in (-0.0035, 0.0035):
                geom_all = list(bm.verts) + list(bm.edges) + list(bm.faces)
                bmesh.ops.bisect_plane(
                    bm,
                    geom=geom_all,
                    plane_co=Vector((0.0, 0.0, sz + dz)),
                    plane_no=Vector((0.0, 0.0, 1.0)),
                )
        for sx in (-0.0045, 0.0045):
            geom_all = list(bm.verts) + list(bm.edges) + list(bm.faces)
            bmesh.ops.bisect_plane(
                bm,
                geom=geom_all,
                plane_co=Vector((sx, 0.0, 1.20)),
                plane_no=Vector((1.0, 0.0, 0.0)),
            )
        bm.normal_update()
        # Offset raised chest/ab armor panels outward & recess dark tactical channels
        v_relief: Dict[int, float] = {}
        bm.verts.ensure_lookup_table()
        for f in bm.faces:
            fc = f.calc_center_median()
            is_front_panel = (fc.y < -0.045) and (abs(fc.x) <= 0.118) and (1.068 <= fc.z <= 1.415)
            in_h_seam = any(abs(fc.z - sz) <= 0.0045 for sz in seam_zs)
            in_v_seam = abs(fc.x) <= 0.0055
            if is_front_panel and (in_h_seam or in_v_seam):
                f.material_index = seam_idx
                for v in f.verts:
                    v_relief[v.index] = min(v_relief.get(v.index, 0.0), -0.0018)
            elif is_front_panel:
                for v in f.verts:
                    if v.index not in v_relief:
                        v_relief[v.index] = relief_m
        for v in bm.verts:
            rv = v_relief.get(v.index, 0.0)
            if abs(rv) > 1e-6:
                v.co += v.normal * rv

    # Optional structured stand-up biker collar (extruded upward from neck rim!)
    if isinstance(collar_cfg, dict):
        c_z_min = float(collar_cfg.get("neck_z_min", 1.425))
        c_front_y = float(collar_cfg.get("front_cut_y", -0.082))
        c_height = float(collar_cfg.get("height_m", 0.044))
        c_flare = float(collar_cfg.get("flare_m", 0.015))
        c_thick = float(collar_cfg.get("thickness_m", 0.010))

        # Collect top neck boundary edges strictly around the neck ring (never shoulder/sleeve edges!)
        neck_edges = []
        for e in bm.edges:
            if e.is_boundary:
                mid = 0.5 * (e.verts[0].co + e.verts[1].co)
                if mid.z >= c_z_min and abs(mid.x) <= 0.110 and mid.y >= c_front_y:
                    neck_edges.append(e)

        if neck_edges:
            ret = bmesh.ops.extrude_edge_only(bm, edges=neck_edges)
            ext_verts = [g for g in ret["geom"] if isinstance(g, bmesh.types.BMVert)]
            ext_faces = [g for g in ret["geom"] if isinstance(g, bmesh.types.BMFace)]
            # Extrude a second ring for crisp rounded collar lip
            ext_edges = [g for g in ret["geom"] if isinstance(g, bmesh.types.BMEdge) and all(v in ext_verts for v in g.verts)]
            for v in ext_verts:
                rad = Vector((v.co.x, v.co.y - 0.01, 0.0))
                if rad.length > 1e-5:
                    rad.normalize()
                v.co.z += c_height * 0.55
                v.co.x += rad.x * (c_flare * 0.6)
                v.co.y += rad.y * (c_flare * 0.6)
                # Lock collar weights to upper chest + slight neck blend
                dvert = v[deform_layer]
                dvert.clear()
                if "DEF-spine.003" in vg_index_by_name:
                    dvert[vg_index_by_name["DEF-spine.003"]] = 0.85
                if "DEF-neck" in vg_index_by_name:
                    dvert[vg_index_by_name["DEF-neck"]] = 0.15

            if ext_edges:
                ret2 = bmesh.ops.extrude_edge_only(bm, edges=ext_edges)
                ext_verts2 = [g for g in ret2["geom"] if isinstance(g, bmesh.types.BMVert)]
                ext_faces2 = [g for g in ret2["geom"] if isinstance(g, bmesh.types.BMFace)]
                for v in ext_verts2:
                    rad = Vector((v.co.x, v.co.y - 0.01, 0.0))
                    if rad.length > 1e-5:
                        rad.normalize()
                    v.co.z += c_height * 0.48
                    v.co.x += rad.x * (c_flare * 0.5)
                    v.co.y += rad.y * (c_flare * 0.5)
                    dvert = v[deform_layer]
                    dvert.clear()
                    if "DEF-spine.003" in vg_index_by_name:
                        dvert[vg_index_by_name["DEF-spine.003"]] = 0.80
                    if "DEF-neck" in vg_index_by_name:
                        dvert[vg_index_by_name["DEF-neck"]] = 0.20
                ext_faces.extend(ext_faces2)

            for f in ext_faces:
                f.material_index = 0
                f.smooth = True

            # Build distinct inner collar lining strip (colored with `trim_material`, e.g., warm amber!)
            if trim_key and ext_faces:
                sol_ret = bmesh.ops.solidify(bm, geom=ext_faces, thickness=c_thick)
                for g in sol_ret.get("geom", []):
                    if isinstance(g, bmesh.types.BMFace):
                        # Inner & top rim faces of the high collar catch the warm amber lining!
                        fc = g.calc_center_median()
                        if fc.z >= c_z_min + c_height * 0.25:
                            g.material_index = trim_idx
                        g.smooth = True

    # Optional flowing mid-calf A-line duster coat skirt (extruded smoothly from waist!)
    if isinstance(skirt_cfg, dict):
        waist_z_max = float(skirt_cfg.get("waist_z_max", 1.075))
        hem_z = float(skirt_cfg.get("hem_z", 0.36))
        n_rings = max(3, int(skirt_cfg.get("rings", 5)))
        flare_x = float(skirt_cfg.get("flare_x_m", 0.095))
        flare_y_back = float(skirt_cfg.get("flare_y_back_m", 0.115))
        flare_y_front = float(skirt_cfg.get("flare_y_front_m", 0.045))
        open_x = float(skirt_cfg.get("front_open_abs_x", 0.068))
        open_y = float(skirt_cfg.get("front_open_y_max", -0.02))
        back_vent_x = float(skirt_cfg.get("back_vent_abs_x", 0.018))

        waist_edges = []
        for e in bm.edges:
            if e.is_boundary:
                mid = 0.5 * (e.verts[0].co + e.verts[1].co)
                if mid.z <= waist_z_max and abs(mid.x) <= 0.24:
                    # Leave open front placket slit so front legs & belt stay readable
                    if mid.y < open_y and abs(mid.x) < open_x:
                        continue
                    # Optional subtle back center vent
                    if mid.y > 0.05 and abs(mid.x) < back_vent_x:
                        continue
                    waist_edges.append(e)

        if waist_edges:
            cur_edges = waist_edges
            # Record starting positions of waist ring
            cur_verts = list({v for e in cur_edges for v in e.verts})
            start_pos = {v: v.co.copy() for v in cur_verts}
            prev_to_start = {v: start_pos[v] for v in cur_verts}

            gi_hips = vg_index_by_name.get("DEF-hips")
            gi_sp1 = vg_index_by_name.get("DEF-spine.001")
            gi_th_l = vg_index_by_name.get("DEF-thigh.L")
            gi_th_r = vg_index_by_name.get("DEF-thigh.R")
            gi_sh_l = vg_index_by_name.get("DEF-shin.L")
            gi_sh_r = vg_index_by_name.get("DEF-shin.R")

            for ri in range(1, n_rings + 1):
                tr = ri / float(n_rings)
                ret = bmesh.ops.extrude_edge_only(bm, edges=cur_edges)
                new_verts = [g for g in ret["geom"] if isinstance(g, bmesh.types.BMVert)]
                new_faces = [g for g in ret["geom"] if isinstance(g, bmesh.types.BMFace)]
                new_edges = [
                    g for g in ret["geom"]
                    if isinstance(g, bmesh.types.BMEdge) and all(v in new_verts for v in g.verts)
                ]
                # Map each new vert to its parent's original waist coordinate
                new_to_start: Dict[Any, Vector] = {}
                for g in ret["geom"]:
                    if isinstance(g, bmesh.types.BMEdge):
                        v0, v1 = g.verts[0], g.verts[1]
                        if v0 in prev_to_start and v1 in new_verts:
                            new_to_start[v1] = prev_to_start[v0]
                        elif v1 in prev_to_start and v0 in new_verts:
                            new_to_start[v0] = prev_to_start[v1]

                for v in new_verts:
                    sp = new_to_start.get(v, v.co.copy())
                    z_new = sp.z * (1.0 - tr) + hem_z * tr
                    # Smooth tailored A-line coat flare cleanly outside hips & thighs (zero poke-through!)
                    sign_x = 1.0 if sp.x >= 0.0 else -1.0
                    min_hip_x = 0.168 + flare_x * (tr ** 1.05)
                    x_base = sp.x + sign_x * (0.024 + flare_x * (tr ** 1.1))
                    if abs(sp.x) > open_x * 0.8:
                        x_new = sign_x * max(abs(x_base), min_hip_x * min(1.0, abs(sp.x) / 0.135))
                    else:
                        x_new = x_base
                    if sp.y >= 0.0:
                        y_new = max(sp.y + 0.022, 0.125) + flare_y_back * (tr ** 1.1)
                    else:
                        y_new = min(sp.y - 0.014, -0.112) - flare_y_front * (tr ** 1.1)
                    v.co = Vector((x_new, y_new, z_new))

                    # Transfer smooth Rigify skinning weights so coat tails stride cleanly with legs!
                    dvert = v[deform_layer]
                    dvert.clear()
                    # Side blend factor: 0 = pure right, 1 = pure left
                    side_l = max(0.0, min(1.0, (x_new + 0.05) / 0.10))
                    side_r = 1.0 - side_l
                    w_hips = max(0.22, 0.78 - 0.52 * tr)
                    w_thigh = min(0.62, 0.18 + 0.44 * tr)
                    w_shin = max(0.0, (tr - 0.55) * 0.36)
                    w_tot = w_hips + w_thigh + w_shin
                    w_hips /= w_tot
                    w_thigh /= w_tot
                    w_shin /= w_tot
                    if gi_hips is not None:
                        dvert[gi_hips] = w_hips * (0.85 if tr > 0.25 else 0.75)
                    if gi_sp1 is not None and tr <= 0.25:
                        dvert[gi_sp1] = w_hips * 0.25
                    if gi_th_l is not None and side_l > 0.01:
                        dvert[gi_th_l] = w_thigh * side_l
                    if gi_th_r is not None and side_r > 0.01:
                        dvert[gi_th_r] = w_thigh * side_r
                    if gi_sh_l is not None and w_shin > 0.01 and side_l > 0.01:
                        dvert[gi_sh_l] = w_shin * side_l
                    if gi_sh_r is not None and w_shin > 0.01 and side_r > 0.01:
                        dvert[gi_sh_r] = w_shin * side_r

                for f in new_faces:
                    f.material_index = 0
                    f.smooth = True

                cur_edges = new_edges
                prev_to_start = new_to_start

    # Clean uniform thickness via non-mitered Blender Solidify modifier (zero sharp-corner spikes!)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    for f in bm.faces:
        f.smooth = True
    poly_mats = [f.material_index for f in bm.faces]
    bm.to_mesh(shell_mesh)
    bm.free()

    if solidify_m > 0.0:
        sol_mod = shell_obj.modifiers.new(name="Solidify", type="SOLIDIFY")
        sol_mod.thickness = solidify_m
        sol_mod.offset = -1.0
        sol_mod.use_even_offset = False
        sol_mod.use_rim = True
        # Ensure Solidify runs BEFORE Armature deformation
        try:
            shell_obj.modifiers.move(len(shell_obj.modifiers) - 1, 0)
        except Exception:
            pass

    return {
        "id": gid,
        "obj": shell_obj,
        "slot_group": slot_group,
        "garment_id": gid,
        "slot_mat_keys": slot_keys,
        "poly_mat_indices": poly_mats,
        "emi_key": shell_cfg.get("emission_material"),
        "visible_when": shell_cfg.get("visible_when"),
        "hidden_when": shell_cfg.get("hidden_when"),
        "visible": True,
    }


def build_gltf_character_scene(
    spec: Dict[str, Any],
    spec_path: Path,
) -> GltfFoundryBundle:
    """
    Import & normalize the glTF humanoid, partition real body regions, build topology-cloned
    garment shells, and build rigged attachments strictly from `spec`.
    """
    import bpy
    from mathutils import Vector

    builtin_rig = (
        Path(__file__).resolve().parent
        / "vendor"
        / "quaternius_ual_cc0"
        / "AnimationLibrary_Godot_Standard.gltf"
    )
    gltf_rel = str(spec.get("gltf_source") or "").strip()
    if not gltf_rel or gltf_rel in {"builtin://quaternius_ual_cc0", "builtin"}:
        gltf_path = builtin_rig
    else:
        gltf_path = Path(gltf_rel)
        if not gltf_path.is_absolute():
            cand = (spec_path.parent / gltf_path).resolve()
            if cand.is_file():
                gltf_path = cand
            else:
                foundry_cand = (Path(__file__).resolve().parent / gltf_path).resolve()
                gltf_path = foundry_cand if foundry_cand.is_file() else builtin_rig
    if not gltf_path.is_file():
        raise FileNotFoundError(f"glTF source not found: {gltf_path}")

    bpy.ops.import_scene.gltf(filepath=str(gltf_path))

    # Locate Armature & primary skinned Mesh; remove non-skinned helper meshes (e.g. Icosphere)
    rig_obj = None
    skinned_meshes = []
    helper_meshes = []
    for obj in list(bpy.data.objects):
        if obj.type == "ARMATURE" and rig_obj is None:
            rig_obj = obj
        elif obj.type == "MESH":
            has_arm = any(m.type == "ARMATURE" for m in obj.modifiers) or (len(obj.vertex_groups) > 4)
            if has_arm:
                skinned_meshes.append(obj)
            else:
                helper_meshes.append(obj)

    for hobj in helper_meshes:
        bpy.data.objects.remove(hobj, do_unlink=True)

    if rig_obj is None or not skinned_meshes:
        raise RuntimeError(f"glTF '{gltf_path}' missing Armature or skinned Mesh.")

    body_obj = max(skinned_meshes, key=lambda o: len(o.data.vertices))
    for extra_m in skinned_meshes:
        if extra_m is not body_obj:
            bpy.data.objects.remove(extra_m, do_unlink=True)

    # Compute raw rest bounds (in T-pose rest mesh)
    zs = [v.co.z for v in body_obj.data.vertices]
    raw_z_min = min(zs)
    raw_z_max = max(zs)
    raw_h = max(0.1, raw_z_max - raw_z_min)

    body_build_name = str(spec.get("body_build") or "").strip().lower()
    build_cfg = BODY_BUILD_PRESETS.get(body_build_name)
    default_h = float(build_cfg["default_height_m"]) if build_cfg else 1.78
    target_h = float(spec["target_human_height_m"]) if spec.get("target_human_height_m") is not None else default_h
    facing_yaw_deg = float(spec.get("facing_yaw_deg", 68.0))
    scale_factor = target_h / raw_h

    # Clean non-animated CharacterRoot Empty wrapper so Action fcurves on Rig NEVER overwrite scale/yaw!
    root_empty = bpy.data.objects.new("CharacterRoot", None)
    bpy.context.collection.objects.link(root_empty)
    root_empty.scale = (scale_factor, scale_factor, scale_factor)
    root_empty.rotation_euler = (0.0, 0.0, math.radians(facing_yaw_deg))
    root_empty.location = (0.0, 0.0, -raw_z_min * scale_factor)

    # Dedicated floor-anchored StagePropRoot (locked strictly to z=0.0, turns cleanly with facing_yaw_deg!)
    stage_prop_root = bpy.data.objects.new("StagePropRoot", None)
    bpy.context.collection.objects.link(stage_prop_root)
    stage_prop_root.scale = (1.0, 1.0, 1.0)
    stage_prop_root.rotation_euler = (0.0, 0.0, math.radians(facing_yaw_deg))
    stage_prop_root.location = (0.0, 0.0, 0.0)

    rig_obj.parent = root_empty
    rig_obj.matrix_parent_inverse.identity()

    bone_map = _default_bone_map(rig_obj)
    if isinstance(spec.get("bone_map"), dict):
        bone_map.update({str(k): str(v) for k, v in spec["bone_map"].items()})

    hips_b = rig_obj.data.bones.get(bone_map["hips"])
    rest_hips = (
        (float(hips_b.head_local.x), float(hips_b.head_local.y), float(hips_b.head_local.z))
        if hips_b is not None
        else (0.0, 0.0, 0.90)
    )

    dom_bones, _ = _get_dominant_bones_per_vertex(body_obj)

    # Apply declarative `body_build` rest-mesh physique morph BEFORE upgrading/cloning garment shells!
    if body_build_name:
        _apply_body_build_morph(body_obj, rig_obj, dom_bones, body_build_name, raw_z_min, raw_h)

    foundry_cfg = spec.get("gltf_foundry") if isinstance(spec.get("gltf_foundry"), dict) else {}

    # Universal segmented-mannequin-to-continuous-humanoid upgrade (replaces wooden ball-joint
    # limbs/pelvis briefs/stomach splits with smooth quad-ring tubes & subdivides the head!)
    if _upgrade_segmented_mannequin_to_continuous_humanoid(
        body_obj, rig_obj, dom_bones, bone_map, body_build_name, foundry_cfg
    ):
        dom_bones, _ = _get_dominant_bones_per_vertex(body_obj)

    # Cache foot sole & head vertex indices AFTER finalizing `body_obj` topology!
    foot_l_names = {bone_map.get("foot_l", ""), bone_map.get("toe_l", "")} - {""}
    foot_r_names = {bone_map.get("foot_r", ""), bone_map.get("toe_r", "")} - {""}
    head_name = bone_map.get("head", "DEF-head")
    foot_vert_indices = {
        "foot_l": [i for i, bn in enumerate(dom_bones) if bn in foot_l_names],
        "foot_r": [i for i, bn in enumerate(dom_bones) if bn in foot_r_names],
    }
    head_vert_indices = [i for i, bn in enumerate(dom_bones) if bn == head_name]

    # ------------------------------------------------------------------
    # Step 1: Clone Garment Shells BEFORE offsetting base body vertices!
    # ------------------------------------------------------------------
    mesh_records: List[Dict[str, Any]] = []
    for sh_cfg in foundry_cfg.get("garment_shells") or []:
        mesh_records.append(_build_cloned_garment_shell(body_obj, rig_obj, dom_bones, sh_cfg))

    # ------------------------------------------------------------------
    # Step 2: Partition Base Body Regions & Smooth Normal Offsets
    # ------------------------------------------------------------------
    body_rules: List[Dict[str, Any]] = list(foundry_cfg.get("body_regions") or [])
    default_body_mat = str(foundry_cfg.get("default_body_material") or "shirt_dark")

    # Build vertex adjacency for smooth normal-offset transitions
    me = body_obj.data
    n_verts = len(me.vertices)
    v_offset_sum = [0.0] * n_verts
    v_offset_cnt = [0] * n_verts

    slot_keys_body: List[str] = [default_body_mat]
    slot_idx_map: Dict[str, int] = {default_body_mat: 0}
    poly_mat_indices: List[int] = []

    for poly in me.polygons:
        c = poly.center
        p_bones = [dom_bones[vi] for vi in poly.vertices]
        # Dominant bone of this face (mode)
        b_counts: Dict[str, int] = {}
        for bn in p_bones:
            b_counts[bn] = b_counts.get(bn, 0) + 1
        face_bone = max(b_counts.items(), key=lambda kv: kv[1])[0]

        chosen_mat = default_body_mat
        chosen_off = 0.0
        for rule in body_rules:
            rbones = rule.get("bones")
            if rbones and not _match_bone_patterns(face_bone, rbones):
                continue
            if not _point_matches_bounds((float(c.x), float(c.y), float(c.z)), rule):
                continue
            chosen_mat = str(rule["material"])
            chosen_off = float(rule.get("normal_offset_m", 0.0))
            break

        if chosen_mat not in slot_idx_map:
            slot_idx_map[chosen_mat] = len(slot_keys_body)
            slot_keys_body.append(chosen_mat)
        poly_mat_indices.append(slot_idx_map[chosen_mat])

        for vi in poly.vertices:
            v_offset_sum[vi] += chosen_off
            v_offset_cnt[vi] += 1

    # Apply crisp per-vertex rest-space normal offset (light 15% neighbor blend keeps armor/servo seams crisp!)
    raw_offs = [
        (v_offset_sum[i] / float(v_offset_cnt[i])) if v_offset_cnt[i] > 0 else 0.0
        for i in range(n_verts)
    ]
    adj: List[List[int]] = [[] for _ in range(n_verts)]
    for e in me.edges:
        a, b = e.vertices[0], e.vertices[1]
        adj[a].append(b)
        adj[b].append(a)
    smooth_offs = [0.0] * n_verts
    for i in range(n_verts):
        nb = adj[i]
        if nb:
            smooth_offs[i] = 0.85 * raw_offs[i] + 0.15 * (sum(raw_offs[j] for j in nb) / float(len(nb)))
        else:
            smooth_offs[i] = raw_offs[i]

    for i, v in enumerate(me.vertices):
        off = smooth_offs[i]
        if abs(off) > 1e-6:
            new_co = v.co + v.normal * off
            # Keep combat boot soles flat at ground plane z >= raw_z_min!
            if v.co.z <= raw_z_min + 0.018:
                new_co.z = max(raw_z_min, min(new_co.z, v.co.z))
            v.co = new_co

    for p in me.polygons:
        p.use_smooth = True
    me.update()

    mesh_records.insert(0, {
        "id": "body_mannequin",
        "obj": body_obj,
        "slot_group": None,
        "garment_id": None,
        "slot_mat_keys": slot_keys_body,
        "poly_mat_indices": poly_mat_indices,
        "emi_key": None,
        "visible_when": None,
        "hidden_when": None,
        "visible": True,
    })

    # ------------------------------------------------------------------
    # Step 3: Build Declarative Bone-Rigged Attachments
    # ------------------------------------------------------------------
    spec_materials = spec.get("materials") if isinstance(spec.get("materials"), dict) else {}
    has_unconditional_helmet = False
    has_unconditional_shades = False
    for att in foundry_cfg.get("attachments") or []:
        atype = str(att.get("type") or "")
        is_unconditional = (not att.get("slot_group")) and (not att.get("visible_when"))
        if atype == "tactical_helmet" and is_unconditional:
            has_unconditional_helmet = True
        if atype == "aviator_shades" and is_unconditional:
            has_unconditional_shades = True
        raw_bone = str(att.get("bone") or bone_map["head"])
        bone_name = (
            bone_map.get(raw_bone, raw_bone)
            if raw_bone not in rig_obj.data.bones
            else raw_bone
        )
        if atype == "swept_hair":
            obj, skeys, pmats = _build_swept_hair_mesh(body_obj, dom_bones, att)
        elif atype == "bob_cut_hair":
            obj, skeys, pmats = _build_bob_cut_hair_mesh(body_obj, dom_bones, att)
        elif atype == "ponytail_hair":
            obj, skeys, pmats = _build_ponytail_hair_mesh(body_obj, dom_bones, att)
        elif atype == "mohawk_crest":
            obj, skeys, pmats = _build_mohawk_crest_mesh(body_obj, dom_bones, att)
        elif atype == "tactical_helmet":
            obj, skeys, pmats = _build_tactical_helmet_mesh(body_obj, dom_bones, att)
        elif atype == "aviator_shades":
            obj, skeys, pmats = _build_aviator_shades_mesh(
                body_obj, dom_bones, att, materials_dict=spec_materials
            )
        elif atype == "thigh_holster":
            obj, skeys, pmats = _build_thigh_holster_mesh(att)
        elif atype == "belt_buckle":
            obj, skeys, pmats = _build_belt_buckle_mesh(att)
        elif atype == "waist_scabbard":
            obj, skeys, pmats = _build_waist_scabbard_mesh(att)
        elif atype in {
            "cyber_blade",
            "arc_smear",
            "heavy_pistol",
            "tactical_carbine",
            "muzzle_flash",
            "wrist_holo_deck",
            "forearm_buckler",
            "hand_tool",
        }:
            obj, skeys, pmats = _build_hand_weapon_mesh(rig_obj, att, bone_map=bone_map)
        else:
            continue

        _bind_object_rigid_to_bone(obj, rig_obj, bone_name)
        mesh_records.append({
            "id": str(att.get("id") or atype),
            "obj": obj,
            "slot_group": att.get("slot_group"),
            "garment_id": att.get("garment_id"),
            "slot_mat_keys": skeys,
            "poly_mat_indices": pmats,
            "emi_key": att.get("emission_material"),
            "visible_when": att.get("visible_when"),
            "hidden_when": att.get("hidden_when"),
            "visible": True,
        })

    # Universal sculpted facial features (nose bridge, brow ridge, optional 3D eyes)
    # built automatically when actor is unmasked and face is not occluded by a full helmet/visor.
    focal_arch = str(spec.get("focal_archetype") or "").strip().lower()
    is_masked = bool(spec.get("masked", False)) or bool(foundry_cfg.get("masked", False))
    face_occluded = is_masked or (focal_arch in {"helmet_visor", "masked_visor", "full_helmet"}) or has_unconditional_helmet
    skin_key = "head_skin" if "head_skin" in spec_materials else ("skin" if "skin" in spec_materials else "")
    if (not face_occluded) and skin_key and bool(foundry_cfg.get("facial_features", True)):
        brow_key = (
            "hair"
            if "hair" in spec_materials
            else ("beard" if "beard" in spec_materials else skin_key)
        )
        face_obj, face_skeys, face_pmats = _build_facial_features_mesh(
            body_obj,
            dom_bones,
            head_name,
            skin_key=skin_key,
            brow_key=brow_key,
            include_eyes=(not has_unconditional_shades),
            beard_key=("beard" if "beard" in spec_materials else ""),
        )
        _bind_object_rigid_to_bone(face_obj, rig_obj, head_name)
        mesh_records.append({
            "id": "facial_features",
            "obj": face_obj,
            "slot_group": None,
            "garment_id": None,
            "slot_mat_keys": face_skeys,
            "poly_mat_indices": face_pmats,
            "emi_key": None,
            "visible_when": None,
            "hidden_when": None,
            "visible": True,
        })

    # ------------------------------------------------------------------
    # Step 4: Build Floor-Anchored Context Stage Props (`stage_prop`)
    # ------------------------------------------------------------------
    for sp_type in _collect_referenced_stage_props(spec):
        sp_obj, sp_skeys, sp_pmats = _build_stage_prop_mesh(sp_type)
        sp_obj.parent = stage_prop_root
        sp_obj.matrix_parent_inverse.identity()
        mesh_records.append({
            "id": f"stage_prop_{sp_type}",
            "obj": sp_obj,
            "slot_group": None,
            "garment_id": None,
            "slot_mat_keys": sp_skeys,
            "poly_mat_indices": sp_pmats,
            "emi_key": "stage_prop_neon",
            "visible_when": f"stage_prop_{sp_type}",
            "hidden_when": None,
            "visible": False,
        })

    return GltfFoundryBundle(
        root_empty=root_empty,
        rig_obj=rig_obj,
        body_obj=body_obj,
        mesh_records=mesh_records,
        scale_factor=scale_factor,
        facing_yaw_deg=facing_yaw_deg,
        rest_hips_local=rest_hips,
        bone_map=bone_map,
        foot_vert_indices=foot_vert_indices,
        head_vert_indices=head_vert_indices,
        extra={
            "stage_prop_root": stage_prop_root,
            "body_build": body_build_name,
        },
    )


# ---------------------------------------------------------------------------
# 26 Built-In Biomechanical `choreo_pose` Presets (12 Standing Idles + 14 Combat)
# ---------------------------------------------------------------------------
# Limb vectors use intuitive character-local `(left_x, fwd_y, up_z)` coordinates
# (`+left_x` = character left, `+fwd_y` = facing direction, `+up_z` = up),
# converted cleanly to armature space `(left_x, -fwd_y, up_z)` so every pose is
# 100% invariant to `facing_yaw_deg` on 360° turntables and side-view renders.

STANDING_IDLE_CHOREO_PRESETS: Tuple[str, ...] = (
    "arms_crossed_stoic",
    "weapon_on_shoulder",
    "hands_behind_back",
    "iaijutsu_scabbard_ready",
    "carbine_low_ready",
    "gunkata_car_guard",
    "holo_wrist_operator",
    "idol_hip_pop_mic",
    "boxer_peekaboo_guard",
    "runner_visor_touch",
    "relaxed_street_stand",
    "low_side_weapon_carry",
)

COMBAT_ACTION_CHOREO_PRESETS: Tuple[str, ...] = (
    "high_roundhouse_kick",
    "flying_knee_strike",
    "spinning_back_kick",
    "boxing_sky_uppercut",
    "double_hammerfist_slam",
    "dual_blade_x_scissor",
    "kendo_jodan_cleave",
    "iaijutsu_horizontal_flash",
    "akimbo_cross_fire",
    "rifle_shoulder_fire",
    "riot_shield_battering_ram",
    "twin_palm_chi_shock",
    "overhead_grenade_hurl",
    "holo_sky_summon",
)

CHOREO_POSE_PRESETS: Dict[str, Dict[str, Any]] = {
    # ==================== 12 DISTINCT STANDING IDLES (knees <= 16 deg, arms lowered) ====================
    "arms_crossed_stoic": {
        "kind": "idle",
        "breath_amp": 2.4,
        "keyframes": [
            (0.0, {
                "chest_pitch": -3.0, "chest_yaw": -6.0, "head_pitch": 4.0, "head_yaw": 6.0,
                "upper_arm_l": (0.28, 0.42, -0.86), "forearm_l": (-0.88, 0.36, 0.28),
                "upper_arm_r": (-0.28, 0.44, -0.85), "forearm_r": (0.88, 0.34, 0.30),
                "thigh_l": (0.10, 0.03, -0.99), "shin_l": (0.06, -0.04, -0.995),
                "thigh_r": (-0.10, -0.02, -0.99), "shin_r": (-0.06, -0.09, -0.994),
            }),
        ],
    },
    "weapon_on_shoulder": {
        "kind": "idle",
        "breath_amp": 2.4,
        "keyframes": [
            (0.0, {
                "chest_pitch": -2.5, "chest_yaw": -10.0, "chest_tilt": -3.0, "head_yaw": 9.0,
                "upper_arm_l": (0.34, 0.14, -0.930), "forearm_l": (-0.22, 0.46, -0.860),
                "upper_arm_r": (-0.26, 0.04, -0.965), "forearm_r": (-0.14, 0.24, -0.960),
                "hand_r_dir": (-0.12, -0.54, -0.833),
                "hand_r_z_dir": (-0.28, 0.72, -0.635),
                "thigh_l": (0.08, 0.07, -0.994), "shin_l": (0.04, -0.03, -0.998),
                "thigh_r": (-0.11, -0.04, -0.993), "shin_r": (-0.07, -0.14, -0.988),
            }),
        ],
    },
    "hands_behind_back": {
        "kind": "idle",
        "breath_amp": 2.0,
        "keyframes": [
            (0.0, {
                "chest_pitch": -5.0, "chest_yaw": 4.0, "head_pitch": 3.0, "head_yaw": -4.0,
                "upper_arm_l": (0.22, -0.44, -0.87), "forearm_l": (-0.82, -0.42, -0.38),
                "upper_arm_r": (-0.22, -0.44, -0.87), "forearm_r": (0.82, -0.42, -0.38),
                "thigh_l": (0.07, 0.02, -0.997), "shin_l": (0.05, -0.03, -0.998),
                "thigh_r": (-0.07, 0.02, -0.997), "shin_r": (-0.05, -0.03, -0.998),
            }),
        ],
    },
    "iaijutsu_scabbard_ready": {
        "kind": "idle",
        "breath_amp": 2.2,
        "keyframes": [
            (0.0, {
                "chest_pitch": 5.0, "chest_yaw": 16.0, "head_yaw": -14.0,
                "upper_arm_l": (0.44, 0.42, -0.79), "forearm_l": (-0.28, 0.88, -0.38),
                "upper_arm_r": (-0.22, 0.72, -0.66), "forearm_r": (0.84, 0.48, -0.24),
                "thigh_l": (0.12, 0.14, -0.982), "shin_l": (0.08, -0.06, -0.995),
                "thigh_r": (-0.12, -0.08, -0.989), "shin_r": (-0.08, -0.24, -0.967),
            }),
        ],
    },
    "carbine_low_ready": {
        "kind": "idle",
        "breath_amp": 2.2,
        "keyframes": [
            (0.0, {
                "chest_pitch": 6.0, "chest_yaw": -14.0, "head_yaw": 12.0,
                "upper_arm_l": (0.34, 0.74, -0.58), "forearm_l": (-0.36, 0.90, -0.24),
                "upper_arm_r": (-0.26, 0.56, -0.78), "forearm_r": (0.14, 0.94, -0.30),
                "hand_r_dir": (0.05, 0.96, -0.26),
                "thigh_l": (0.11, 0.11, -0.987), "shin_l": (0.07, -0.07, -0.995),
                "thigh_r": (-0.11, -0.05, -0.992), "shin_r": (-0.07, -0.22, -0.973),
            }),
        ],
    },
    "gunkata_car_guard": {
        "kind": "idle",
        "breath_amp": 2.0,
        "keyframes": [
            (0.0, {
                "chest_pitch": 4.0, "chest_yaw": -18.0, "head_yaw": 16.0,
                "upper_arm_l": (0.36, 0.72, -0.59), "forearm_l": (-0.72, 0.48, 0.50),
                "upper_arm_r": (-0.38, 0.80, -0.46), "forearm_r": (0.58, 0.56, 0.59),
                "hand_r_dir": (0.08, 0.99, 0.02),
                "thigh_l": (0.10, 0.09, -0.990), "shin_l": (0.06, -0.06, -0.996),
                "thigh_r": (-0.10, -0.04, -0.994), "shin_r": (-0.06, -0.19, -0.980),
            }),
        ],
    },
    "holo_wrist_operator": {
        "kind": "idle",
        "breath_amp": 2.4,
        "keyframes": [
            (0.0, {
                "chest_pitch": 5.0, "chest_yaw": 8.0, "head_pitch": -10.0, "head_yaw": 10.0,
                "upper_arm_l": (0.28, 0.64, -0.71), "forearm_l": (-0.78, 0.58, 0.22),
                "upper_arm_r": (-0.32, 0.86, -0.39), "forearm_r": (0.68, 0.64, 0.34),
                "thigh_l": (0.08, 0.06, -0.995), "shin_l": (0.05, -0.06, -0.997),
                "thigh_r": (-0.08, -0.02, -0.996), "shin_r": (-0.05, -0.14, -0.989),
            }),
        ],
    },
    "idol_hip_pop_mic": {
        "kind": "idle",
        "breath_amp": 3.0,
        "keyframes": [
            (0.0, {
                "hips_yaw": 10.0, "chest_pitch": -4.0, "chest_tilt": 7.0, "head_yaw": -8.0, "head_pitch": 4.0,
                "upper_arm_l": (0.68, 0.12, -0.72), "forearm_l": (-0.78, 0.28, -0.56),
                "upper_arm_r": (-0.46, 0.74, -0.49), "forearm_r": (0.46, -0.26, 0.85),
                "thigh_l": (0.06, 0.03, -0.997), "shin_l": (0.04, -0.02, -0.999),
                "thigh_r": (-0.14, 0.12, -0.982), "shin_r": (-0.08, -0.06, -0.995),
            }),
        ],
    },
    "boxer_peekaboo_guard": {
        "kind": "idle",
        "breath_amp": 3.2,
        "keyframes": [
            (0.0, {
                "chest_pitch": 8.0, "chest_yaw": -16.0, "head_pitch": -8.0, "head_yaw": 14.0,
                "upper_arm_l": (0.28, 0.76, -0.58), "forearm_l": (-0.16, 0.16, 0.97),
                "upper_arm_r": (-0.28, 0.80, -0.52), "forearm_r": (0.22, 0.14, 0.96),
                "thigh_l": (0.12, 0.14, -0.982), "shin_l": (0.08, -0.08, -0.993),
                "thigh_r": (-0.12, -0.06, -0.991), "shin_r": (-0.08, -0.26, -0.962),
            }),
        ],
    },
    "runner_visor_touch": {
        "kind": "idle",
        "breath_amp": 2.4,
        "keyframes": [
            (0.0, {
                "chest_pitch": -2.0, "chest_yaw": 10.0, "head_yaw": -8.0,
                "upper_arm_l": (0.22, 0.18, -0.96), "forearm_l": (0.10, 0.42, -0.90),
                "upper_arm_r": (-0.46, 0.75, -0.475), "forearm_r": (0.52, -0.18, 0.835),
                "thigh_l": (0.09, 0.08, -0.992), "shin_l": (0.06, -0.04, -0.997),
                "thigh_r": (-0.09, -0.03, -0.995), "shin_r": (-0.06, -0.16, -0.985),
            }),
        ],
    },
    "relaxed_street_stand": {
        "kind": "idle",
        "breath_amp": 2.2,
        "keyframes": [
            (0.0, {
                "chest_pitch": -2.0, "chest_yaw": -6.0, "head_pitch": 2.5, "head_yaw": 6.0,
                "upper_arm_l": (0.18, -0.03, -0.983), "forearm_l": (0.09, 0.25, -0.964),
                "upper_arm_r": (-0.18, -0.02, -0.983), "forearm_r": (-0.09, 0.26, -0.961),
                "thigh_l": (0.09, 0.04, -0.995), "shin_l": (0.05, -0.04, -0.997),
                "thigh_r": (-0.10, -0.03, -0.994), "shin_r": (-0.06, -0.10, -0.993),
            }),
        ],
    },
    "low_side_weapon_carry": {
        "kind": "idle",
        "breath_amp": 2.2,
        "keyframes": [
            (0.0, {
                "hips_yaw": -5.0, "chest_pitch": -1.5, "chest_yaw": -8.0, "chest_tilt": 2.0, "head_pitch": 2.0, "head_yaw": 8.0,
                "upper_arm_l": (0.20, -0.04, -0.979), "forearm_l": (0.09, 0.22, -0.971),
                "hand_l_dir": (0.04, 0.14, -0.989),
                "upper_arm_r": (-0.22, -0.05, -0.974), "forearm_r": (-0.11, 0.16, -0.981),
                "hand_r_dir": (-0.12, -0.58, -0.806),
                "hand_r_z_dir": (-0.26, 0.68, -0.686),
                "thigh_l": (0.09, 0.06, -0.994), "shin_l": (0.05, -0.04, -0.998),
                "thigh_r": (-0.11, -0.04, -0.993), "shin_r": (-0.07, -0.12, -0.990),
            }),
        ],
    },

    # ==================== 14 DISTINCT COMBAT ATTACKS & SKILLS ====================
    "high_roundhouse_kick": {
        "kind": "combat",
        "keyframes": [
            (0.00, {
                "chest_yaw": 12.0, "chest_pitch": 6.0,
                "upper_arm_l": (0.34, 0.70, -0.62), "forearm_l": (-0.20, 0.45, 0.87),
                "upper_arm_r": (-0.34, 0.68, -0.65), "forearm_r": (0.20, 0.45, 0.87),
                "thigh_l": (0.08, 0.06, -0.995), "shin_l": (0.05, -0.06, -0.997),
                "thigh_r": (-0.26, 0.86, 0.42), "shin_r": (-0.18, -0.35, -0.92),
            }),
            (0.45, {
                "chest_yaw": -32.0, "chest_tilt": 24.0, "chest_pitch": -8.0, "head_yaw": 26.0,
                "upper_arm_l": (0.42, 0.66, -0.62), "forearm_l": (-0.30, 0.55, 0.78),
                "upper_arm_r": (-0.56, -0.32, -0.76), "forearm_r": (-0.42, -0.40, -0.81),
                "thigh_l": (0.06, 0.02, -0.998), "shin_l": (0.04, -0.04, -0.998),
                "thigh_r": (-0.28, 0.82, 0.50), "shin_r": (-0.24, 0.88, 0.42),
            }),
            (0.75, {
                "chest_yaw": -14.0, "chest_tilt": 10.0,
                "upper_arm_l": (0.32, 0.65, -0.68), "forearm_l": (-0.20, 0.50, 0.84),
                "upper_arm_r": (-0.38, 0.42, -0.82), "forearm_r": (0.18, 0.55, 0.81),
                "thigh_l": (0.08, 0.04, -0.996), "shin_l": (0.05, -0.06, -0.997),
                "thigh_r": (-0.22, 0.72, 0.05), "shin_r": (-0.14, -0.22, -0.96),
            }),
            (1.00, {
                "chest_yaw": -6.0,
                "upper_arm_l": (0.28, 0.55, -0.78), "forearm_l": (-0.15, 0.55, 0.82),
                "upper_arm_r": (-0.28, 0.55, -0.78), "forearm_r": (0.15, 0.55, 0.82),
                "thigh_l": (0.10, 0.08, -0.992), "shin_l": (0.06, -0.06, -0.996),
                "thigh_r": (-0.10, -0.04, -0.994), "shin_r": (-0.06, -0.16, -0.985),
            }),
        ],
    },
    "flying_knee_strike": {
        "kind": "combat",
        "airborne_range": (0.22, 0.68),
        "keyframes": [
            (0.00, {
                "chest_pitch": 16.0, "root_z_off": 0.0,
                "upper_arm_l": (0.32, 0.62, -0.71), "forearm_l": (-0.12, 0.75, 0.65),
                "upper_arm_r": (-0.32, 0.62, -0.71), "forearm_r": (0.12, 0.75, 0.65),
                "thigh_l": (0.12, 0.45, -0.88), "shin_l": (0.08, -0.35, -0.93),
                "thigh_r": (-0.12, 0.38, -0.92), "shin_r": (-0.08, -0.40, -0.91),
            }),
            (0.45, {
                "chest_pitch": -12.0, "chest_yaw": -14.0, "root_z_off": 0.24,
                "upper_arm_l": (0.36, -0.45, -0.82), "forearm_l": (0.18, -0.62, -0.76),
                "upper_arm_r": (-0.36, 0.56, -0.74), "forearm_r": (0.24, 0.30, 0.92),
                "thigh_l": (0.10, -0.36, -0.93), "shin_l": (0.08, -0.76, -0.64),
                "thigh_r": (-0.12, 0.88, 0.46), "shin_r": (-0.10, -0.42, -0.90),
            }),
            (0.76, {
                "chest_pitch": 8.0, "root_z_off": 0.05,
                "upper_arm_l": (0.30, 0.48, -0.82), "forearm_l": (-0.10, 0.68, 0.72),
                "upper_arm_r": (-0.30, 0.52, -0.80), "forearm_r": (0.15, 0.62, 0.77),
                "thigh_l": (0.10, 0.20, -0.97), "shin_l": (0.06, -0.18, -0.98),
                "thigh_r": (-0.10, 0.44, -0.89), "shin_r": (-0.08, -0.34, -0.93),
            }),
            (1.00, {
                "chest_pitch": 4.0, "root_z_off": 0.0,
                "upper_arm_l": (0.28, 0.55, -0.78), "forearm_l": (-0.14, 0.55, 0.82),
                "upper_arm_r": (-0.28, 0.55, -0.78), "forearm_r": (0.14, 0.55, 0.82),
                "thigh_l": (0.10, 0.08, -0.992), "shin_l": (0.06, -0.08, -0.995),
                "thigh_r": (-0.10, -0.04, -0.994), "shin_r": (-0.06, -0.16, -0.985),
            }),
        ],
    },
    "spinning_back_kick": {
        "kind": "combat",
        "keyframes": [
            (0.00, {
                "hips_yaw": -45.0, "chest_yaw": -35.0, "head_yaw": 48.0,
                "upper_arm_l": (0.34, 0.58, -0.74), "forearm_l": (-0.25, 0.62, 0.74),
                "upper_arm_r": (-0.34, 0.58, -0.74), "forearm_r": (0.25, 0.62, 0.74),
                "thigh_l": (0.10, 0.14, -0.98), "shin_l": (0.06, -0.12, -0.99),
                "thigh_r": (-0.14, 0.22, -0.96), "shin_r": (-0.10, -0.58, -0.81),
            }),
            (0.46, {
                "hips_yaw": -148.0, "chest_yaw": -128.0, "chest_pitch": 26.0, "head_yaw": 122.0,
                "upper_arm_l": (0.48, 0.50, -0.72), "forearm_l": (-0.25, 0.75, 0.61),
                "upper_arm_r": (-0.42, 0.54, -0.73), "forearm_r": (0.30, 0.72, 0.62),
                "thigh_l": (0.08, 0.12, -0.99), "shin_l": (0.05, -0.08, -0.995),
                "thigh_r": (-0.14, -0.92, 0.36), "shin_r": (-0.12, -0.95, 0.28),
            }),
            (0.78, {
                "hips_yaw": -55.0, "chest_yaw": -40.0, "chest_pitch": 8.0, "head_yaw": 42.0,
                "upper_arm_l": (0.32, 0.54, -0.78), "forearm_l": (-0.20, 0.58, 0.79),
                "upper_arm_r": (-0.32, 0.54, -0.78), "forearm_r": (0.20, 0.58, 0.79),
                "thigh_l": (0.09, 0.10, -0.99), "shin_l": (0.05, -0.08, -0.995),
                "thigh_r": (-0.12, -0.35, -0.93), "shin_r": (-0.08, -0.62, -0.78),
            }),
            (1.00, {
                "hips_yaw": 0.0, "chest_yaw": 0.0, "chest_pitch": 2.0, "head_yaw": 0.0,
                "upper_arm_l": (0.28, 0.56, -0.78), "forearm_l": (-0.16, 0.54, 0.83),
                "upper_arm_r": (-0.28, 0.56, -0.78), "forearm_r": (0.16, 0.54, 0.83),
                "thigh_l": (0.10, 0.08, -0.992), "shin_l": (0.06, -0.08, -0.995),
                "thigh_r": (-0.10, -0.04, -0.994), "shin_r": (-0.06, -0.16, -0.985),
            }),
        ],
    },
    "boxing_sky_uppercut": {
        "kind": "combat",
        "keyframes": [
            (0.00, {
                "chest_pitch": 18.0, "chest_yaw": -28.0, "chest_tilt": -10.0, "head_yaw": 24.0,
                "upper_arm_l": (0.26, 0.78, -0.57), "forearm_l": (-0.20, 0.18, 0.96),
                "upper_arm_r": (-0.30, 0.16, -0.94), "forearm_r": (0.14, 0.86, -0.48),
                "thigh_l": (0.14, 0.42, -0.90), "shin_l": (0.08, -0.26, -0.96),
                "thigh_r": (-0.14, -0.16, -0.98), "shin_r": (-0.08, -0.52, -0.85),
            }),
            (0.44, {
                "chest_pitch": -8.0, "chest_yaw": 24.0, "chest_tilt": 10.0, "head_yaw": -18.0,
                "upper_arm_l": (0.34, 0.62, -0.71), "forearm_l": (-0.36, 0.20, 0.91),
                "upper_arm_r": (-0.16, 0.94, 0.28), "forearm_r": (0.12, 0.28, 0.95),
                "thigh_l": (0.12, 0.16, -0.98), "shin_l": (0.07, -0.08, -0.994),
                "thigh_r": (-0.12, -0.12, -0.985), "shin_r": (-0.07, -0.26, -0.96),
            }),
            (0.76, {
                "chest_pitch": 0.0, "chest_yaw": 10.0, "head_yaw": -8.0,
                "upper_arm_l": (0.28, 0.72, -0.63), "forearm_l": (-0.22, 0.22, 0.95),
                "upper_arm_r": (-0.22, 0.86, -0.45), "forearm_r": (0.18, 0.30, 0.94),
                "thigh_l": (0.11, 0.14, -0.984), "shin_l": (0.07, -0.08, -0.994),
                "thigh_r": (-0.11, -0.08, -0.991), "shin_r": (-0.07, -0.22, -0.973),
            }),
            (1.00, {
                "chest_pitch": 6.0, "chest_yaw": -12.0, "head_yaw": 10.0,
                "upper_arm_l": (0.28, 0.74, -0.61), "forearm_l": (-0.18, 0.18, 0.97),
                "upper_arm_r": (-0.28, 0.76, -0.58), "forearm_r": (0.20, 0.16, 0.97),
                "thigh_l": (0.12, 0.14, -0.982), "shin_l": (0.08, -0.08, -0.993),
                "thigh_r": (-0.12, -0.06, -0.991), "shin_r": (-0.08, -0.24, -0.968),
            }),
        ],
    },
    "double_hammerfist_slam": {
        "kind": "combat",
        "keyframes": [
            (0.00, {
                "chest_pitch": -14.0, "head_pitch": 8.0,
                "upper_arm_l": (0.26, 0.90, 0.34), "forearm_l": (-0.36, 0.34, 0.87),
                "upper_arm_r": (-0.26, 0.90, 0.34), "forearm_r": (0.36, 0.34, 0.87),
                "thigh_l": (0.14, 0.16, -0.977), "shin_l": (0.09, -0.10, -0.991),
                "thigh_r": (-0.14, -0.08, -0.987), "shin_r": (-0.09, -0.24, -0.966),
            }),
            (0.48, {
                "chest_pitch": 30.0, "head_pitch": -14.0,
                "upper_arm_l": (0.18, 0.72, -0.67), "forearm_l": (-0.24, 0.64, -0.73),
                "upper_arm_r": (-0.18, 0.72, -0.67), "forearm_r": (0.24, 0.64, -0.73),
                "thigh_l": (0.16, 0.44, -0.88), "shin_l": (0.10, -0.28, -0.95),
                "thigh_r": (-0.16, 0.18, -0.97), "shin_r": (-0.10, -0.44, -0.89),
            }),
            (0.80, {
                "chest_pitch": 14.0,
                "upper_arm_l": (0.24, 0.60, -0.76), "forearm_l": (-0.14, 0.74, -0.66),
                "upper_arm_r": (-0.24, 0.60, -0.76), "forearm_r": (0.14, 0.74, -0.66),
                "thigh_l": (0.12, 0.22, -0.97), "shin_l": (0.08, -0.14, -0.987),
                "thigh_r": (-0.12, 0.04, -0.99), "shin_r": (-0.08, -0.24, -0.967),
            }),
            (1.00, {
                "chest_pitch": 4.0,
                "upper_arm_l": (0.28, 0.50, -0.82), "forearm_l": (-0.10, 0.70, 0.70),
                "upper_arm_r": (-0.28, 0.50, -0.82), "forearm_r": (0.10, 0.70, 0.70),
                "thigh_l": (0.10, 0.08, -0.992), "shin_l": (0.06, -0.06, -0.996),
                "thigh_r": (-0.10, -0.04, -0.994), "shin_r": (-0.06, -0.16, -0.985),
            }),
        ],
    },
    "dual_blade_x_scissor": {
        "kind": "combat",
        "keyframes": [
            (0.00, {
                "chest_pitch": 10.0, "chest_yaw": 8.0,
                "upper_arm_l": (0.14, 0.72, -0.68), "forearm_l": (-0.86, 0.44, 0.26),
                "upper_arm_r": (-0.14, 0.74, -0.66), "forearm_r": (0.86, 0.42, 0.28),
                "thigh_l": (0.14, 0.28, -0.95), "shin_l": (0.09, -0.18, -0.98),
                "thigh_r": (-0.14, -0.10, -0.985), "shin_r": (-0.09, -0.34, -0.936),
            }),
            (0.46, {
                "chest_pitch": 18.0, "chest_yaw": -10.0,
                "upper_arm_l": (0.86, 0.46, -0.22), "forearm_l": (0.68, 0.68, -0.26),
                "upper_arm_r": (-0.84, 0.50, 0.20), "forearm_r": (-0.62, 0.74, 0.26),
                "thigh_l": (0.16, 0.50, -0.85), "shin_l": (0.10, -0.14, -0.985),
                "thigh_r": (-0.16, -0.34, -0.926), "shin_r": (-0.10, -0.52, -0.848),
            }),
            (0.78, {
                "chest_pitch": 10.0,
                "upper_arm_l": (0.60, 0.52, -0.61), "forearm_l": (0.36, 0.78, -0.51),
                "upper_arm_r": (-0.60, 0.56, -0.57), "forearm_r": (-0.34, 0.80, -0.49),
                "thigh_l": (0.12, 0.26, -0.958), "shin_l": (0.08, -0.12, -0.990),
                "thigh_r": (-0.12, -0.16, -0.980), "shin_r": (-0.08, -0.32, -0.944),
            }),
            (1.00, {
                "chest_pitch": 4.0,
                "upper_arm_l": (0.34, 0.52, -0.78), "forearm_l": (0.08, 0.82, -0.56),
                "upper_arm_r": (-0.34, 0.52, -0.78), "forearm_r": (-0.08, 0.82, -0.56),
                "thigh_l": (0.10, 0.10, -0.990), "shin_l": (0.06, -0.06, -0.996),
                "thigh_r": (-0.10, -0.06, -0.993), "shin_r": (-0.06, -0.18, -0.982),
            }),
        ],
    },
    "kendo_jodan_cleave": {
        "kind": "combat",
        "keyframes": [
            (0.00, {
                "chest_pitch": -10.0, "chest_yaw": -10.0, "head_yaw": 8.0,
                "upper_arm_l": (0.20, 0.91, 0.36), "forearm_l": (-0.32, 0.36, 0.88),
                "upper_arm_r": (-0.22, 0.90, 0.37), "forearm_r": (0.34, 0.34, 0.88),
                "thigh_l": (0.12, 0.18, -0.976), "shin_l": (0.08, -0.08, -0.994),
                "thigh_r": (-0.12, -0.12, -0.985), "shin_r": (-0.08, -0.28, -0.957),
            }),
            (0.48, {
                "chest_pitch": 20.0, "chest_yaw": 8.0, "head_yaw": -6.0,
                "upper_arm_l": (0.14, 0.84, -0.52), "forearm_l": (-0.20, 0.86, -0.47),
                "upper_arm_r": (-0.14, 0.86, -0.49), "forearm_r": (0.20, 0.86, -0.47),
                "thigh_l": (0.14, 0.48, -0.866), "shin_l": (0.09, -0.12, -0.989),
                "thigh_r": (-0.14, -0.32, -0.937), "shin_r": (-0.09, -0.50, -0.861),
            }),
            (0.78, {
                "chest_pitch": 10.0, "chest_yaw": 4.0,
                "upper_arm_l": (0.18, 0.72, -0.67), "forearm_l": (-0.22, 0.82, -0.53),
                "upper_arm_r": (-0.18, 0.74, -0.65), "forearm_r": (0.22, 0.82, -0.53),
                "thigh_l": (0.12, 0.28, -0.952), "shin_l": (0.08, -0.10, -0.992),
                "thigh_r": (-0.12, -0.16, -0.980), "shin_r": (-0.08, -0.32, -0.944),
            }),
            (1.00, {
                "chest_pitch": 4.0, "chest_yaw": 0.0,
                "upper_arm_l": (0.24, 0.56, -0.79), "forearm_l": (-0.26, 0.86, -0.44),
                "upper_arm_r": (-0.24, 0.56, -0.79), "forearm_r": (0.26, 0.86, -0.44),
                "thigh_l": (0.10, 0.10, -0.990), "shin_l": (0.06, -0.06, -0.996),
                "thigh_r": (-0.10, -0.06, -0.993), "shin_r": (-0.06, -0.18, -0.982),
            }),
        ],
    },
    "iaijutsu_horizontal_flash": {
        "kind": "combat",
        "keyframes": [
            (0.00, {
                "chest_pitch": 18.0, "chest_yaw": 26.0, "head_yaw": -22.0,
                "upper_arm_l": (0.36, 0.44, -0.82), "forearm_l": (-0.26, 0.86, -0.44),
                "upper_arm_r": (0.12, 0.66, -0.74), "forearm_r": (0.86, 0.44, -0.26),
                "thigh_l": (0.15, 0.46, -0.875), "shin_l": (0.10, -0.26, -0.960),
                "thigh_r": (-0.15, -0.16, -0.975), "shin_r": (-0.10, -0.48, -0.871),
            }),
            (0.45, {
                "chest_pitch": 12.0, "chest_yaw": -36.0, "head_yaw": 32.0,
                "upper_arm_l": (0.48, -0.42, -0.77), "forearm_l": (0.32, -0.74, -0.59),
                "upper_arm_r": (-0.78, 0.60, 0.14), "forearm_r": (-0.54, 0.82, 0.18),
                "thigh_l": (0.16, 0.52, -0.839), "shin_l": (0.10, -0.14, -0.985),
                "thigh_r": (-0.16, -0.34, -0.926), "shin_r": (-0.10, -0.54, -0.836),
            }),
            (0.78, {
                "chest_pitch": 6.0, "chest_yaw": -22.0, "head_yaw": 18.0,
                "upper_arm_l": (0.40, -0.12, -0.91), "forearm_l": (0.10, 0.44, -0.89),
                "upper_arm_r": (-0.64, 0.54, -0.55), "forearm_r": (-0.42, 0.78, -0.46),
                "thigh_l": (0.13, 0.28, -0.951), "shin_l": (0.08, -0.10, -0.992),
                "thigh_r": (-0.13, -0.16, -0.978), "shin_r": (-0.08, -0.32, -0.944),
            }),
            (1.00, {
                "chest_pitch": 4.0, "chest_yaw": 10.0, "head_yaw": -8.0,
                "upper_arm_l": (0.40, 0.40, -0.82), "forearm_l": (-0.26, 0.86, -0.44),
                "upper_arm_r": (-0.24, 0.64, -0.73), "forearm_r": (0.76, 0.56, -0.33),
                "thigh_l": (0.12, 0.14, -0.982), "shin_l": (0.08, -0.06, -0.995),
                "thigh_r": (-0.12, -0.08, -0.989), "shin_r": (-0.08, -0.22, -0.972),
            }),
        ],
    },
    "akimbo_cross_fire": {
        "kind": "combat",
        "ranged": True,
        "keyframes": [
            (0.00, {
                "chest_pitch": 6.0, "chest_yaw": -8.0,
                "upper_arm_l": (0.34, 0.68, -0.65), "forearm_l": (-0.18, 0.96, -0.20),
                "upper_arm_r": (-0.34, 0.68, -0.65), "forearm_r": (0.18, 0.96, -0.20),
                "hand_l_dir": (-0.10, 0.99, -0.08), "hand_r_dir": (0.10, 0.99, -0.08),
                "thigh_l": (0.13, 0.20, -0.971), "shin_l": (0.08, -0.10, -0.992),
                "thigh_r": (-0.13, -0.12, -0.984), "shin_r": (-0.08, -0.28, -0.957),
            }),
            (0.45, {
                "chest_pitch": 4.0, "chest_yaw": 10.0, "head_yaw": -8.0,
                "upper_arm_l": (0.28, 0.96, 0.04), "forearm_l": (-0.14, 0.98, 0.12),
                "upper_arm_r": (-0.24, 0.96, 0.06), "forearm_r": (0.14, 0.98, 0.12),
                "hand_l_dir": (-0.06, 0.994, 0.08), "hand_r_dir": (0.06, 0.994, 0.08),
                "thigh_l": (0.14, 0.24, -0.961), "shin_l": (0.09, -0.10, -0.991),
                "thigh_r": (-0.14, -0.14, -0.980), "shin_r": (-0.09, -0.30, -0.950),
            }),
            (0.75, {
                "chest_pitch": 4.0, "chest_yaw": -8.0, "head_yaw": 6.0,
                "upper_arm_l": (0.22, 0.97, 0.02), "forearm_l": (-0.08, 0.99, 0.06),
                "upper_arm_r": (-0.28, 0.95, 0.00), "forearm_r": (0.10, 0.99, 0.05),
                "hand_l_dir": (-0.04, 0.998, 0.04), "hand_r_dir": (0.04, 0.998, 0.04),
                "thigh_l": (0.13, 0.18, -0.975), "shin_l": (0.08, -0.08, -0.994),
                "thigh_r": (-0.13, -0.10, -0.986), "shin_r": (-0.08, -0.24, -0.967),
            }),
            (1.00, {
                "chest_pitch": 4.0, "chest_yaw": 0.0,
                "upper_arm_l": (0.28, 0.88, -0.38), "forearm_l": (-0.10, 0.99, 0.00),
                "upper_arm_r": (-0.28, 0.88, -0.38), "forearm_r": (0.10, 0.99, 0.00),
                "hand_l_dir": (-0.04, 1.00, 0.00), "hand_r_dir": (0.04, 1.00, 0.00),
                "thigh_l": (0.11, 0.12, -0.987), "shin_l": (0.07, -0.06, -0.996),
                "thigh_r": (-0.11, -0.06, -0.992), "shin_r": (-0.07, -0.18, -0.981),
            }),
        ],
    },
    "rifle_shoulder_fire": {
        "kind": "combat",
        "ranged": True,
        "keyframes": [
            (0.00, {
                "chest_pitch": 6.0, "chest_yaw": -16.0, "head_yaw": 14.0,
                "upper_arm_l": (0.34, 0.80, -0.49), "forearm_l": (-0.28, 0.94, -0.18),
                "upper_arm_r": (-0.30, 0.62, -0.73), "forearm_r": (0.18, 0.95, -0.24),
                "hand_r_dir": (0.04, 0.98, -0.18),
                "thigh_l": (0.12, 0.18, -0.976), "shin_l": (0.08, -0.08, -0.994),
                "thigh_r": (-0.12, -0.10, -0.988), "shin_r": (-0.08, -0.26, -0.962),
            }),
            (0.45, {
                "chest_pitch": 8.0, "chest_yaw": -22.0, "head_yaw": 20.0, "head_pitch": -4.0,
                "upper_arm_l": (0.28, 0.95, -0.10), "forearm_l": (-0.26, 0.96, 0.06),
                "upper_arm_r": (-0.42, 0.84, -0.34), "forearm_r": (0.26, 0.96, 0.08),
                "hand_r_dir": (0.04, 0.996, 0.07),
                "thigh_l": (0.14, 0.24, -0.961), "shin_l": (0.09, -0.10, -0.991),
                "thigh_r": (-0.14, -0.14, -0.980), "shin_r": (-0.09, -0.30, -0.950),
            }),
            (0.72, {
                "chest_pitch": 5.0, "chest_yaw": -20.0, "head_yaw": 18.0,
                "upper_arm_l": (0.28, 0.96, -0.02), "forearm_l": (-0.24, 0.96, 0.12),
                "upper_arm_r": (-0.42, 0.85, -0.28), "forearm_r": (0.24, 0.96, 0.12),
                "hand_r_dir": (0.04, 0.993, 0.10),
                "thigh_l": (0.13, 0.22, -0.967), "shin_l": (0.08, -0.10, -0.992),
                "thigh_r": (-0.13, -0.12, -0.984), "shin_r": (-0.08, -0.28, -0.957),
            }),
            (1.00, {
                "chest_pitch": 6.0, "chest_yaw": -16.0, "head_yaw": 14.0,
                "upper_arm_l": (0.32, 0.84, -0.44), "forearm_l": (-0.28, 0.95, -0.10),
                "upper_arm_r": (-0.34, 0.72, -0.60), "forearm_r": (0.20, 0.98, 0.00),
                "hand_r_dir": (0.04, 1.00, 0.00),
                "thigh_l": (0.12, 0.14, -0.982), "shin_l": (0.08, -0.06, -0.995),
                "thigh_r": (-0.12, -0.08, -0.989), "shin_r": (-0.08, -0.22, -0.972),
            }),
        ],
    },
    "riot_shield_battering_ram": {
        "kind": "combat",
        "keyframes": [
            (0.00, {
                "chest_pitch": 10.0, "chest_yaw": 20.0, "head_yaw": -16.0,
                "upper_arm_l": (0.26, 0.68, -0.68), "forearm_l": (-0.72, 0.62, 0.30),
                "upper_arm_r": (-0.44, -0.32, -0.84), "forearm_r": (-0.20, 0.45, -0.87),
                "thigh_l": (0.14, 0.22, -0.965), "shin_l": (0.09, -0.16, -0.983),
                "thigh_r": (-0.14, -0.14, -0.980), "shin_r": (-0.09, -0.34, -0.936),
            }),
            (0.46, {
                "chest_pitch": 24.0, "chest_yaw": -28.0, "head_yaw": 22.0,
                "upper_arm_l": (0.18, 0.94, -0.28), "forearm_l": (-0.76, 0.62, 0.18),
                "upper_arm_r": (-0.48, -0.46, -0.75), "forearm_r": (-0.26, -0.20, -0.94),
                "thigh_l": (0.16, 0.54, -0.826), "shin_l": (0.10, -0.14, -0.985),
                "thigh_r": (-0.16, -0.40, -0.902), "shin_r": (-0.10, -0.58, -0.808),
            }),
            (0.78, {
                "chest_pitch": 14.0, "chest_yaw": -14.0, "head_yaw": 12.0,
                "upper_arm_l": (0.24, 0.82, -0.52), "forearm_l": (-0.70, 0.66, 0.26),
                "upper_arm_r": (-0.36, 0.10, -0.93), "forearm_r": (-0.08, 0.62, -0.78),
                "thigh_l": (0.14, 0.30, -0.944), "shin_l": (0.09, -0.12, -0.989),
                "thigh_r": (-0.14, -0.20, -0.970), "shin_r": (-0.09, -0.36, -0.929),
            }),
            (1.00, {
                "chest_pitch": 6.0, "chest_yaw": 0.0,
                "upper_arm_l": (0.28, 0.66, -0.70), "forearm_l": (-0.68, 0.66, 0.32),
                "upper_arm_r": (-0.28, 0.44, -0.85), "forearm_r": (0.12, 0.72, -0.68),
                "thigh_l": (0.12, 0.14, -0.982), "shin_l": (0.08, -0.06, -0.995),
                "thigh_r": (-0.12, -0.08, -0.989), "shin_r": (-0.08, -0.22, -0.972),
            }),
        ],
    },
    "twin_palm_chi_shock": {
        "kind": "combat",
        "keyframes": [
            (0.00, {
                "chest_pitch": -4.0,
                "upper_arm_l": (0.44, -0.56, -0.70), "forearm_l": (-0.18, 0.96, 0.22),
                "upper_arm_r": (-0.44, -0.56, -0.70), "forearm_r": (0.18, 0.96, 0.22),
                "thigh_l": (0.16, 0.34, -0.927), "shin_l": (0.10, -0.20, -0.975),
                "thigh_r": (-0.16, -0.12, -0.980), "shin_r": (-0.10, -0.38, -0.919),
            }),
            (0.46, {
                "chest_pitch": 20.0,
                "upper_arm_l": (0.16, 0.98, 0.04), "forearm_l": (-0.14, 0.98, 0.12),
                "upper_arm_r": (-0.16, 0.98, 0.04), "forearm_r": (0.14, 0.98, 0.12),
                "thigh_l": (0.16, 0.52, -0.839), "shin_l": (0.10, -0.12, -0.988),
                "thigh_r": (-0.16, -0.36, -0.919), "shin_r": (-0.10, -0.54, -0.836),
            }),
            (0.78, {
                "chest_pitch": 10.0,
                "upper_arm_l": (0.24, 0.84, -0.49), "forearm_l": (-0.10, 0.94, -0.32),
                "upper_arm_r": (-0.24, 0.84, -0.49), "forearm_r": (0.10, 0.94, -0.32),
                "thigh_l": (0.13, 0.26, -0.957), "shin_l": (0.08, -0.10, -0.992),
                "thigh_r": (-0.13, -0.16, -0.978), "shin_r": (-0.08, -0.30, -0.950),
            }),
            (1.00, {
                "chest_pitch": 4.0,
                "upper_arm_l": (0.28, 0.56, -0.78), "forearm_l": (-0.12, 0.84, 0.53),
                "upper_arm_r": (-0.28, 0.56, -0.78), "forearm_r": (0.12, 0.84, 0.53),
                "thigh_l": (0.10, 0.10, -0.990), "shin_l": (0.06, -0.06, -0.996),
                "thigh_r": (-0.10, -0.06, -0.993), "shin_r": (-0.06, -0.18, -0.982),
            }),
        ],
    },
    "overhead_grenade_hurl": {
        "kind": "combat",
        "keyframes": [
            (0.00, {
                "chest_pitch": -12.0, "chest_yaw": -28.0, "head_yaw": 24.0,
                "upper_arm_l": (0.24, 0.92, 0.30), "forearm_l": (-0.10, 0.94, 0.32),
                "upper_arm_r": (-0.62, -0.68, 0.38), "forearm_r": (-0.18, -0.34, 0.92),
                "thigh_l": (0.13, 0.24, -0.962), "shin_l": (0.08, -0.10, -0.992),
                "thigh_r": (-0.13, -0.22, -0.967), "shin_r": (-0.08, -0.38, -0.921),
            }),
            (0.46, {
                "chest_pitch": 22.0, "chest_yaw": 28.0, "head_yaw": -22.0,
                "upper_arm_l": (0.48, -0.44, -0.76), "forearm_l": (0.22, -0.64, -0.74),
                "upper_arm_r": (-0.12, 0.94, 0.32), "forearm_r": (0.22, 0.96, -0.16),
                "thigh_l": (0.15, 0.48, -0.864), "shin_l": (0.09, -0.12, -0.989),
                "thigh_r": (-0.15, -0.36, -0.921), "shin_r": (-0.09, -0.54, -0.837),
            }),
            (0.76, {
                "chest_pitch": 12.0, "chest_yaw": 14.0, "head_yaw": -10.0,
                "upper_arm_l": (0.36, 0.14, -0.92), "forearm_l": (0.06, 0.56, -0.82),
                "upper_arm_r": (0.24, 0.70, -0.67), "forearm_r": (0.58, 0.62, -0.53),
                "thigh_l": (0.12, 0.24, -0.963), "shin_l": (0.08, -0.10, -0.992),
                "thigh_r": (-0.12, -0.16, -0.980), "shin_r": (-0.08, -0.30, -0.950),
            }),
            (1.00, {
                "chest_pitch": 4.0, "chest_yaw": 0.0,
                "upper_arm_l": (0.28, 0.48, -0.83), "forearm_l": (-0.10, 0.72, -0.68),
                "upper_arm_r": (-0.28, 0.48, -0.83), "forearm_r": (0.10, 0.72, -0.68),
                "thigh_l": (0.10, 0.10, -0.990), "shin_l": (0.06, -0.06, -0.996),
                "thigh_r": (-0.10, -0.06, -0.993), "shin_r": (-0.06, -0.18, -0.982),
            }),
        ],
    },
    "holo_sky_summon": {
        "kind": "combat",
        "keyframes": [
            (0.00, {
                "chest_pitch": 6.0, "chest_yaw": 10.0, "head_pitch": -8.0,
                "upper_arm_l": (0.28, 0.68, -0.68), "forearm_l": (-0.72, 0.64, 0.26),
                "upper_arm_r": (-0.28, 0.76, -0.58), "forearm_r": (0.64, 0.68, 0.36),
                "thigh_l": (0.11, 0.14, -0.984), "shin_l": (0.07, -0.08, -0.994),
                "thigh_r": (-0.11, -0.06, -0.992), "shin_r": (-0.07, -0.22, -0.973),
            }),
            (0.46, {
                "chest_pitch": -10.0, "chest_yaw": -16.0, "head_pitch": 12.0, "head_yaw": 12.0,
                "upper_arm_l": (0.36, 0.88, -0.30), "forearm_l": (-0.52, 0.82, 0.24),
                "upper_arm_r": (-0.34, 0.88, 0.33), "forearm_r": (-0.16, 0.62, 0.77),
                "thigh_l": (0.13, 0.22, -0.967), "shin_l": (0.08, -0.08, -0.994),
                "thigh_r": (-0.13, -0.12, -0.984), "shin_r": (-0.08, -0.26, -0.962),
            }),
            (0.76, {
                "chest_pitch": -4.0, "chest_yaw": -8.0, "head_pitch": 6.0,
                "upper_arm_l": (0.32, 0.78, -0.54), "forearm_l": (-0.64, 0.72, 0.26),
                "upper_arm_r": (-0.32, 0.88, 0.08), "forearm_r": (-0.04, 0.84, 0.54),
                "thigh_l": (0.11, 0.16, -0.981), "shin_l": (0.07, -0.08, -0.994),
                "thigh_r": (-0.11, -0.08, -0.991), "shin_r": (-0.07, -0.22, -0.973),
            }),
            (1.00, {
                "chest_pitch": 4.0, "chest_yaw": 6.0, "head_pitch": -4.0,
                "upper_arm_l": (0.28, 0.64, -0.71), "forearm_l": (-0.74, 0.62, 0.24),
                "upper_arm_r": (-0.30, 0.76, -0.57), "forearm_r": (0.64, 0.66, 0.38),
                "thigh_l": (0.09, 0.08, -0.992), "shin_l": (0.06, -0.06, -0.996),
                "thigh_r": (-0.09, -0.04, -0.995), "shin_r": (-0.06, -0.16, -0.985),
            }),
        ],
    },
}


def _apply_char_axis_rotation_to_pose_bone(
    rig_obj: Any,
    bone_name: str,
    axis_arm: Any,
    angle_rad: float,
) -> None:
    """Apply an incremental rotation around an armature-space axis to `rig_obj.pose.bones[bone_name]`."""
    from mathutils import Matrix

    pb = rig_obj.pose.bones.get(bone_name)
    if pb is None or abs(angle_rad) < 1e-5:
        return
    ax = axis_arm.normalized()
    if ax.length < 1e-5:
        return
    rot_arm = Matrix.Rotation(angle_rad, 3, ax)
    cur_m = pb.matrix.to_3x3().copy()
    new_mat4 = (rot_arm @ cur_m).to_4x4()
    new_mat4.translation = pb.matrix.translation.copy()
    pb.matrix = new_mat4


def _aim_pose_bone_arm_dir(
    rig_obj: Any,
    bone_name: str,
    target_dir_arm: Any,
) -> None:
    """Aim `pb.head -> pb.tail` smoothly along `target_dir_arm` in armature space."""
    pb = rig_obj.pose.bones.get(bone_name)
    if pb is None:
        return
    cur_v = pb.tail - pb.head
    if cur_v.length < 1e-5 or target_dir_arm.length < 1e-5:
        return
    cur_u = cur_v.normalized()
    tgt_u = target_dir_arm.normalized()
    q = cur_u.rotation_difference(tgt_u)
    new_m = q.to_matrix() @ pb.matrix.to_3x3()
    new_mat4 = new_m.to_4x4()
    new_mat4.translation = pb.matrix.translation.copy()
    pb.matrix = new_mat4


def _sample_choreo_keyframes(preset: Dict[str, Any], t_norm: float) -> Dict[str, Any]:
    """Interpolate a `CHOREO_POSE_PRESETS` entry at `t_norm ∈ [0, 1]`."""
    kfs = preset["keyframes"]
    t = max(0.0, min(1.0, float(t_norm)))
    if len(kfs) == 1:
        base = dict(kfs[0][1])
        # Add organic breathing / secondary follow-through oscillation for looping idles
        amp = float(preset.get("breath_amp", 2.0))
        phase = math.sin(2.0 * math.pi * t)
        base["chest_pitch"] = float(base.get("chest_pitch", 0.0)) + amp * phase
        base["head_pitch"] = float(base.get("head_pitch", 0.0)) - amp * 0.45 * phase
        return base

    # Piecewise smoothstep interpolation between adjacent combat keyframes
    i0 = 0
    for idx in range(len(kfs) - 1):
        if kfs[idx][0] <= t <= kfs[idx + 1][0]:
            i0 = idx
            break
    else:
        i0 = len(kfs) - 2
    t0, d0 = kfs[i0]
    t1, d1 = kfs[i0 + 1]
    u = 0.0 if abs(t1 - t0) < 1e-6 else max(0.0, min(1.0, (t - t0) / (t1 - t0)))
    # Smoothstep ease for crisp weight & follow-through
    s = u * u * (3.0 - 2.0 * u)

    out: Dict[str, Any] = {}
    all_keys = set(d0.keys()) | set(d1.keys())
    for k in all_keys:
        v0 = d0.get(k)
        v1 = d1.get(k)
        if isinstance(v0, tuple) and isinstance(v1, tuple) and len(v0) == 3 and len(v1) == 3:
            out[k] = (
                v0[0] + (v1[0] - v0[0]) * s,
                v0[1] + (v1[1] - v0[1]) * s,
                v0[2] + (v1[2] - v0[2]) * s,
            )
        elif isinstance(v0, (int, float)) or isinstance(v1, (int, float)):
            f0 = float(v0) if v0 is not None else 0.0
            f1 = float(v1) if v1 is not None else 0.0
            out[k] = f0 + (f1 - f0) * s
        else:
            out[k] = v1 if s >= 0.5 else v0
    return out


def _apply_choreo_pose(
    bundle: GltfFoundryBundle,
    preset_name: str,
    t_norm: float,
) -> Tuple[Optional[float], Optional[bool]]:
    """
    Apply a built-in biomechanical `choreo_pose` preset in armature space (100% invariant
    to `facing_yaw_deg`). Returns `(optional_root_z_override, optional_ground_lock_override)`.
    """
    import bpy
    from mathutils import Vector

    preset = CHOREO_POSE_PRESETS.get(str(preset_name).strip())
    if not preset:
        return None, None

    rig = bundle.rig_obj
    bm = bundle.bone_map
    sampled = _sample_choreo_keyframes(preset, t_norm)

    def _cvec(tpl: Tuple[float, float, float]) -> Vector:
        # Intuitive (left_x, fwd_y, up_z) -> armature space (left_x, -fwd_y, up_z)
        return Vector((float(tpl[0]), -float(tpl[1]), float(tpl[2])))

    # 1. Hips / Torso / Chest / Head attitude in armature space (top-down hierarchy!)
    hips_yaw = float(sampled.get("hips_yaw", 0.0))
    if abs(hips_yaw) > 1e-3 and bm.get("hips"):
        _apply_char_axis_rotation_to_pose_bone(rig, bm["hips"], Vector((0.0, 0.0, 1.0)), math.radians(hips_yaw))
        bpy.context.view_layer.update()

    chest_pitch = float(sampled.get("chest_pitch", 0.0))
    chest_yaw = float(sampled.get("chest_yaw", 0.0))
    chest_tilt = float(sampled.get("chest_tilt", 0.0))
    spine_b = bm.get("spine", "")
    chest_b = bm.get("chest", "")
    for bname, weight in ((spine_b, 0.45), (chest_b, 0.55)):
        if not bname:
            continue
        if abs(chest_pitch) > 1e-3:
            # +X_arm rotation tilts +Z toward -Y (leans torso forward!)
            _apply_char_axis_rotation_to_pose_bone(rig, bname, Vector((1.0, 0.0, 0.0)), math.radians(chest_pitch * weight))
            bpy.context.view_layer.update()
        if abs(chest_tilt) > 1e-3:
            # +Y_arm (back) rotation tilts +Z toward +X (left!)
            _apply_char_axis_rotation_to_pose_bone(rig, bname, Vector((0.0, 1.0, 0.0)), math.radians(chest_tilt * weight))
            bpy.context.view_layer.update()
        if abs(chest_yaw) > 1e-3:
            _apply_char_axis_rotation_to_pose_bone(rig, bname, Vector((0.0, 0.0, 1.0)), math.radians(chest_yaw * weight))
            bpy.context.view_layer.update()

    head_pitch = float(sampled.get("head_pitch", 0.0))
    head_yaw = float(sampled.get("head_yaw", 0.0))
    head_b = bm.get("head", "")
    if head_b and (abs(head_pitch) > 1e-3 or abs(head_yaw) > 1e-3):
        if abs(head_pitch) > 1e-3:
            _apply_char_axis_rotation_to_pose_bone(rig, head_b, Vector((1.0, 0.0, 0.0)), math.radians(-head_pitch))
            bpy.context.view_layer.update()
        if abs(head_yaw) > 1e-3:
            _apply_char_axis_rotation_to_pose_bone(rig, head_b, Vector((0.0, 0.0, 1.0)), math.radians(head_yaw))
            bpy.context.view_layer.update()

    # 2. Aim limbs cleanly in parent -> child hierarchy order
    for bkey in (
        "upper_arm_l",
        "forearm_l",
        "upper_arm_r",
        "forearm_r",
        "thigh_l",
        "shin_l",
        "thigh_r",
        "shin_r",
    ):
        if bkey in sampled and bm.get(bkey):
            _aim_pose_bone_arm_dir(rig, bm[bkey], _cvec(sampled[bkey]))
            bpy.context.view_layer.update()

    # 3. Align hands cleanly along weapon barrel/grip direction (+ optional blade `+Z_bone` roll!)
    for hkey, dkey, zkey in (
        ("hand_l", "hand_l_dir", "hand_l_z_dir"),
        ("hand_r", "hand_r_dir", "hand_r_z_dir"),
    ):
        bname = bm.get(hkey)
        if not bname:
            continue
        if dkey in sampled:
            _aim_pose_bone_arm_dir(rig, bname, _cvec(sampled[dkey]))
            bpy.context.view_layer.update()
        if zkey in sampled:
            pb_h = rig.pose.bones.get(bname)
            if pb_h is not None:
                y_ax = pb_h.y_axis.normalized()
                cur_z = pb_h.z_axis.normalized()
                tgt_raw = _cvec(sampled[zkey])
                tgt_proj = tgt_raw - y_ax * float(tgt_raw.dot(y_ax))
                if tgt_proj.length > 1e-4:
                    tgt_proj.normalize()
                    dot_z = max(-1.0, min(1.0, float(cur_z.dot(tgt_proj))))
                    sin_z = float(y_ax.dot(cur_z.cross(tgt_proj)))
                    roll_rad = math.atan2(sin_z, dot_z)
                    if abs(roll_rad) > 1e-4:
                        _apply_char_axis_rotation_to_pose_bone(rig, bname, y_ax, roll_rad)
                        bpy.context.view_layer.update()

    # 4. Standing idle guarantee: enforce BOTH knees <= 15.5 deg (comfortably <= 16 deg & G-6 <= 20 deg)
    if preset.get("kind") == "idle":
        _apply_pose_overrides(bundle, {"max_knee_flex_deg": 15.5})

    # 5. Combat melee shoulder raise safety cap (keeps G-6 melee shoulder check <= 118 deg)
    if preset.get("kind") == "combat" and not preset.get("ranged"):
        _apply_pose_overrides(bundle, {"max_shoulder_raise_deg": 115.0})

    rz_ov = float(sampled["root_z_off"]) if "root_z_off" in sampled else None
    gl_ov: Optional[bool] = None
    ar = preset.get("airborne_range")
    if isinstance(ar, tuple) and len(ar) == 2 and ar[0] <= t_norm <= ar[1]:
        gl_ov = False
    return rz_ov, gl_ov


# ---------------------------------------------------------------------------
# Action Sampling, Pose Overrides, Root/Ground Lock & Biomechanical Angles
# ---------------------------------------------------------------------------
def _apply_world_axis_rotation_to_pose_bone(
    rig_obj: Any,
    bone_name: str,
    axis_world: Any,
    angle_rad: float,
) -> None:
    """Apply an incremental rotation around a world-space axis to `rig_obj.pose.bones[bone_name]`."""
    from mathutils import Matrix

    pb = rig_obj.pose.bones.get(bone_name)
    if pb is None or abs(angle_rad) < 1e-5:
        return
    mw3 = rig_obj.matrix_world.to_3x3().normalized()
    axis_arm = (mw3.inverted() @ axis_world).normalized()
    rot_arm = Matrix.Rotation(angle_rad, 3, axis_arm)
    # Apply rotation in armature space around bone head while keeping location intact
    cur_m = pb.matrix.to_3x3().copy()
    new_m = rot_arm @ cur_m
    new_mat4 = new_m.to_4x4()
    new_mat4.translation = pb.matrix.translation.copy()
    pb.matrix = new_mat4


def _apply_pose_overrides(
    bundle: GltfFoundryBundle,
    override: Dict[str, Any],
) -> None:
    """
    Apply declarative, game-agnostic pose refinements on top of the evaluated glTF action:
      - `bone_world_rot_deg`: `{bone_name: [rx, ry, rz]}` additive world-space Euler delta
      - `max_shoulder_raise_deg`: clamp arm elevation (eliminates unnatural overhead arms)
      - `aim_pitch_target_deg`: align right weapon arm & hand cleanly to exact horizontal/recoil pitch
    """
    import bpy
    from mathutils import Vector

    if not override:
        return
    rig = bundle.rig_obj
    bm = bundle.bone_map
    mw = rig.matrix_world

    # 1. Explicit additive world-space bone rotations (useful for distinct combo2 / parry / fall)
    bone_rots = override.get("bone_world_rot_deg")
    if isinstance(bone_rots, dict):
        for bname, degs in bone_rots.items():
            target_b = bm.get(bname, bname)
            if not isinstance(degs, (list, tuple)) or len(degs) < 3:
                continue
            for ax_vec, deg in (
                (Vector((1.0, 0.0, 0.0)), float(degs[0])),
                (Vector((0.0, 1.0, 0.0)), float(degs[1])),
                (Vector((0.0, 0.0, 1.0)), float(degs[2])),
            ):
                if abs(deg) > 1e-4:
                    _apply_world_axis_rotation_to_pose_bone(rig, target_b, ax_vec, math.radians(deg))
            bpy.context.view_layer.update()

    # 2. Clamp maximum shoulder raise angle (e.g., <= 86 deg on jump/fall)
    max_sh = override.get("max_shoulder_raise_deg")
    if max_sh is not None:
        limit_deg = float(max_sh)
        for side_k in ("upper_arm_l", "upper_arm_r"):
            bname = bm.get(side_k, "")
            pb = rig.pose.bones.get(bname)
            if pb is None:
                continue
            mw = rig.matrix_world
            v_arm = ((mw @ pb.tail) - (mw @ pb.head)).normalized()
            down = Vector((0.0, 0.0, -1.0))
            cur_deg = math.degrees(math.acos(max(-1.0, min(1.0, v_arm.dot(down)))))
            if cur_deg > limit_deg:
                delta_rad = math.radians(cur_deg - limit_deg)
                # Rotate arm downward toward (0,0,-1) around cross(v_arm, down)
                rot_ax = v_arm.cross(down)
                if rot_ax.length > 1e-4:
                    _apply_world_axis_rotation_to_pose_bone(rig, bname, rot_ax.normalized(), delta_rad)
                    bpy.context.view_layer.update()

    # 2b. Relax excessive knee flexion when declared (e.g., relaxed standing idle posture)
    max_knee = override.get("max_knee_flex_deg")
    if max_knee is not None:
        k_limit = float(max_knee)
        for th_k, sh_k in (("thigh_l", "shin_l"), ("thigh_r", "shin_r")):
            th_name = bm.get(th_k, "")
            sh_name = bm.get(sh_k, "")
            pb_th = rig.pose.bones.get(th_name)
            pb_sh = rig.pose.bones.get(sh_name)
            if pb_th is None or pb_sh is None:
                continue
            mw = rig.matrix_world
            v_th = ((mw @ pb_th.tail) - (mw @ pb_th.head)).normalized()
            v_sh = ((mw @ pb_sh.tail) - (mw @ pb_sh.head)).normalized()
            cur_deg = math.degrees(math.acos(max(-1.0, min(1.0, float(v_th.dot(v_sh))))))
            if cur_deg > k_limit:
                delta_rad = math.radians(cur_deg - k_limit)
                rot_ax = v_sh.cross(v_th)
                if rot_ax.length > 1e-4:
                    _apply_world_axis_rotation_to_pose_bone(rig, sh_name, rot_ax.normalized(), delta_rad)
                    bpy.context.view_layer.update()

    # 3. Horizontal/recoil weapon aim pitch calibration (for ranged/shoot clips)
    aim_tgt = override.get("aim_pitch_target_deg")
    if aim_tgt is not None:
        target_pitch = float(aim_tgt)
        fa_name = bm.get("forearm_r", "DEF-forearm.R")
        ua_name = bm.get("upper_arm_r", "DEF-upper_arm.R")
        hd_name = bm.get("hand_r", "DEF-hand.R")
        pb_fa = rig.pose.bones.get(fa_name)
        pb_hd = rig.pose.bones.get(hd_name)
        if pb_fa is not None and pb_hd is not None:
            mw = rig.matrix_world
            fa_v = ((mw @ pb_fa.tail) - (mw @ pb_fa.head)).normalized()
            cur_pitch = math.degrees(math.atan2(fa_v.z, math.hypot(fa_v.x, fa_v.y)))
            delta_deg = target_pitch - cur_pitch
            # Rotate around horizontal axis perpendicular to aim direction: cross(horiz, up)
            horiz = Vector((fa_v.x, fa_v.y, 0.0))
            if horiz.length > 1e-4:
                horiz.normalize()
                pitch_ax = horiz.cross(Vector((0.0, 0.0, 1.0))).normalized()
                # Positive angle around pitch_ax tilts +horiz UPWARD (+Z)? Check:
                # For horiz=(1,0,0), horiz x (0,0,1) = (0,-1,0). Rotating (1,0,0) around (0,-1,0) by +theta:
                # y-axis right-hand rule: +around +Y moves +X toward -Z, so +around -Y moves +X toward +Z!
                _apply_world_axis_rotation_to_pose_bone(rig, ua_name, pitch_ax, math.radians(delta_deg * 0.72))
                bpy.context.view_layer.update()
                _apply_world_axis_rotation_to_pose_bone(rig, fa_name, pitch_ax, math.radians(delta_deg * 0.28))
                bpy.context.view_layer.update()
                # Align hand pitch cleanly to exact target pitch too!
                hm = (rig.matrix_world @ pb_hd.matrix).to_3x3().normalized()
                barrel_v = (hm @ Vector((0.0, 1.0, 0.0))).normalized()
                h_pitch = math.degrees(math.atan2(barrel_v.z, math.hypot(barrel_v.x, barrel_v.y)))
                h_delta = target_pitch - h_pitch
                if abs(h_delta) > 0.3:
                    _apply_world_axis_rotation_to_pose_bone(rig, hd_name, pitch_ax, math.radians(h_delta))
                    bpy.context.view_layer.update()


def _eval_foot_soles_world(bundle: GltfFoundryBundle) -> Dict[str, Tuple[float, float, float]]:
    """Measure exact evaluated mesh sole points `(x_center, y_center, z_min)` for left & right feet."""
    import bpy

    deps = bpy.context.evaluated_depsgraph_get()
    eval_obj = bundle.body_obj.evaluated_get(deps)
    eval_me = eval_obj.to_mesh()
    mw = eval_obj.matrix_world

    out: Dict[str, Tuple[float, float, float]] = {}
    for fk in ("foot_l", "foot_r"):
        idxs = bundle.foot_vert_indices.get(fk) or []
        if not idxs:
            out[fk] = (0.0, 0.0, 0.0)
            continue
        pts = [mw @ eval_me.vertices[i].co for i in idxs]
        z_min = min(p.z for p in pts)
        # Average X/Y of sole-band vertices within 3.5cm of lowest point
        sole_pts = [p for p in pts if p.z <= z_min + 0.035]
        cx = sum(p.x for p in sole_pts) / float(len(sole_pts))
        cy = sum(p.y for p in sole_pts) / float(len(sole_pts))
        out[fk] = (float(cx), float(cy), float(z_min))

    eval_obj.to_mesh_clear()
    return out


def compute_gltf_focal_bbox_px(
    bundle: GltfFoundryBundle,
    cam_obj: Any,
    cell_w: int,
    cell_h: int,
    pad_m: float = 0.045,
) -> List[int]:
    """Compute tight screen-space `[x, y, w, h]` bbox around the real evaluated head mesh."""
    import bpy
    from rig.humanoid_rig_builder import project_world_to_cell_px

    deps = bpy.context.evaluated_depsgraph_get()
    eval_obj = bundle.body_obj.evaluated_get(deps)
    eval_me = eval_obj.to_mesh()
    mw = eval_obj.matrix_world

    idxs = bundle.head_vert_indices
    xs: List[float] = []
    ys: List[float] = []
    if idxs:
        pts = [mw @ eval_me.vertices[i].co for i in idxs]
        x_lo, x_hi = min(p.x for p in pts) - pad_m, max(p.x for p in pts) + pad_m
        z_lo, z_hi = min(p.z for p in pts) - pad_m * 0.4, max(p.z for p in pts) + pad_m * 1.1
        for wx in (x_lo, x_hi):
            for wz in (z_lo, z_hi):
                px, py = project_world_to_cell_px((wx, 0.0, wz), cam_obj, cell_w, cell_h)
                xs.append(px)
                ys.append(py)
    eval_obj.to_mesh_clear()

    if not xs:
        return [0, 0, cell_w, max(8, cell_h // 5)]
    x0 = max(0, int(math.floor(min(xs))))
    y0 = max(0, int(math.floor(min(ys))))
    x1 = min(cell_w, int(math.ceil(max(xs))))
    y1 = min(cell_h, int(math.ceil(max(ys))))
    return [x0, y0, max(4, x1 - x0), max(4, y1 - y0)]


def measure_frame_joint_angles(
    bundle: GltfFoundryBundle,
    *,
    include_aim_pitch: bool = False,
) -> Dict[str, float]:
    """
    Measure real 3D anatomical joint angles directly from the evaluated Blender Armature:
      - `knee_l_deg`, `knee_r_deg`: anatomical flexion (`0°` = straight, `60..110°` = bent)
      - `elbow_l_deg`, `elbow_r_deg`: anatomical flexion (`0°` = straight, `90°` = bent)
      - `shoulder_raise_l_deg`, `shoulder_raise_r_deg`: elevation from straight down (`0..180°`)
      - `aim_pitch_deg` (ranged/aim clips only): right hand/forearm barrel pitch from horizontal
    """
    from mathutils import Vector

    rig = bundle.rig_obj
    mw = rig.matrix_world
    bm = bundle.bone_map
    pb = rig.pose.bones

    def bvec(key: str) -> Vector:
        b = pb.get(bm.get(key, ""))
        if b is None:
            return Vector((0.0, 0.0, -1.0))
        v = (mw @ b.tail) - (mw @ b.head)
        return v.normalized() if v.length > 1e-6 else Vector((0.0, 0.0, -1.0))

    def deg_between(v1: Vector, v2: Vector) -> float:
        return math.degrees(math.acos(max(-1.0, min(1.0, float(v1.dot(v2))))))

    down = Vector((0.0, 0.0, -1.0))
    knee_l = deg_between(bvec("thigh_l"), bvec("shin_l"))
    knee_r = deg_between(bvec("thigh_r"), bvec("shin_r"))
    elbow_l = deg_between(bvec("upper_arm_l"), bvec("forearm_l"))
    elbow_r = deg_between(bvec("upper_arm_r"), bvec("forearm_r"))
    sh_l = deg_between(down, bvec("upper_arm_l"))
    sh_r = deg_between(down, bvec("upper_arm_r"))

    res: Dict[str, float] = {
        "knee_l_deg": round(knee_l, 2),
        "knee_r_deg": round(knee_r, 2),
        "elbow_l_deg": round(elbow_l, 2),
        "elbow_r_deg": round(elbow_r, 2),
        "shoulder_raise_l_deg": round(sh_l, 2),
        "shoulder_raise_r_deg": round(sh_r, 2),
    }
    if include_aim_pitch:
        hd_pb = pb.get(bm.get("hand_r", "DEF-hand.R"))
        if hd_pb is not None:
            hm = (mw @ hd_pb.matrix).to_3x3().normalized()
            aim_v = (hm @ Vector((0.0, 1.0, 0.0))).normalized()
        else:
            aim_v = bvec("forearm_r")
        aim_pitch = math.degrees(math.atan2(float(aim_v.z), math.hypot(float(aim_v.x), float(aim_v.y))))
        res["aim_pitch_deg"] = round(aim_pitch, 2)
    return res


def evaluate_gltf_frame_pose(
    bundle: GltfFoundryBundle,
    action_name: str,
    t_norm: float,
    *,
    facing_yaw_deg: Optional[float] = None,
    ground_lock: bool = True,
    root_z_offset_m: float = 0.0,
    root_x_offset_m: float = 0.0,
    pose_override: Optional[Dict[str, Any]] = None,
    choreo_pose: Optional[str] = None,
    choreo_t: Optional[float] = None,
    stage_prop: Optional[str] = None,
) -> Dict[str, Tuple[float, float, float]]:
    """
    Evaluate `action_name` at normalized progress `t_norm ∈ [0, 1]`, optionally apply a
    built-in biomechanical `choreo_pose`, enforce in-place horizontal root lock, apply
    declarative pose overrides, sync floor-anchored `StagePropRoot`, and calibrate ground contact.
    Returns evaluated world sole positions `{"foot_l": (x,y,z), "foot_r": (x,y,z)}`.
    """
    import bpy

    sc = bpy.context.scene
    act = bind_action_safe(bundle.rig_obj, action_name)
    f0, f1 = float(act.frame_range[0]), float(act.frame_range[1])
    fr = f0 + (f1 - f0) * max(0.0, min(1.0, float(t_norm)))
    f_int = int(math.floor(fr))
    sc.frame_set(f_int, subframe=fr - f_int)

    yaw_deg = bundle.facing_yaw_deg if facing_yaw_deg is None else float(facing_yaw_deg)
    bundle.root_empty.rotation_euler = (0.0, 0.0, math.radians(yaw_deg))
    bundle.root_empty.scale = (bundle.scale_factor, bundle.scale_factor, bundle.scale_factor)
    bundle.root_empty.location = (0.0, 0.0, 0.0)

    # Keep floor-anchored StagePropRoot locked to z = 0.0 & aligned with character yaw
    sp_root = bundle.extra.get("stage_prop_root") if isinstance(bundle.extra, dict) else None
    if sp_root is not None:
        sp_root.location = (0.0, 0.0, 0.0)
        sp_root.rotation_euler = (0.0, 0.0, math.radians(yaw_deg))
        sp_root.scale = (1.0, 1.0, 1.0)
    bpy.context.view_layer.update()

    eff_choreo = choreo_pose or (pose_override.get("choreo_pose") if isinstance(pose_override, dict) else None)
    eff_choreo_t = (
        float(choreo_t)
        if choreo_t is not None
        else (
            float(pose_override["choreo_t"])
            if isinstance(pose_override, dict) and pose_override.get("choreo_t") is not None
            else float(t_norm)
        )
    )

    # CRITICAL (Blender 5.x Cycles): detach the active slotted Action AFTER evaluating
    # `sc.frame_set(...)` whenever `choreo_pose` or `pose_override` modifies pose bones,
    # otherwise `bpy.ops.render.render()` re-evaluates action fcurves and snaps every
    # pose bone back to `action_name` (e.g. `Idle_Loop`) before raytracing!
    if eff_choreo or pose_override:
        ad = bundle.rig_obj.animation_data
        if ad is not None:
            ad.action = None
            if hasattr(ad, "action_slot"):
                try:
                    ad.action_slot = None
                except Exception:
                    pass
        bpy.context.view_layer.update()

    eff_rz = float(root_z_offset_m)
    eff_gl = bool(ground_lock)
    if eff_choreo:
        c_rz, c_gl = _apply_choreo_pose(bundle, str(eff_choreo), eff_choreo_t)
        if c_rz is not None and abs(eff_rz) < 1e-6:
            eff_rz = c_rz
        if c_gl is not None:
            eff_gl = c_gl

    # Apply declarative pose refinements before root/ground calibration
    if pose_override:
        _apply_pose_overrides(bundle, pose_override)

    # In-place horizontal root lock: strip horizontal (X, Y) displacement of DEF-hips
    hips_pb = bundle.rig_obj.pose.bones.get(bundle.bone_map["hips"])
    if hips_pb is not None:
        hips_w = bundle.rig_obj.matrix_world @ hips_pb.head
        bundle.root_empty.location.x = -float(hips_w.x) + float(root_x_offset_m)
        bundle.root_empty.location.y = -float(hips_w.y)
    else:
        bundle.root_empty.location.x = float(root_x_offset_m)
        bundle.root_empty.location.y = 0.0
    bpy.context.view_layer.update()

    # Ground contact calibration from real evaluated foot sole vertices
    # (For seated stage props, seat hips cleanly on cushion z ≈ 0.56..0.58m so actor NEVER floats!)
    eff_sp = stage_prop or (pose_override.get("stage_prop") if isinstance(pose_override, dict) else None)
    soles = _eval_foot_soles_world(bundle)
    min_sole_z = min(soles["foot_l"][2], soles["foot_r"][2])
    if eff_sp in {"neon_barstool", "cyber_bike_cockpit"} and hips_pb is not None:
        hips_w_z = float((bundle.rig_obj.matrix_world @ hips_pb.head).z)
        seat_target_z = 0.61 if eff_sp == "neon_barstool" else 0.60
        dz = seat_target_z - hips_w_z + eff_rz
        # Never sink feet below floor z = 0.0
        if min_sole_z + dz < 0.0:
            dz = -min_sole_z
        bundle.root_empty.location.z = dz
    elif eff_gl:
        bundle.root_empty.location.z = -min_sole_z + eff_rz
    else:
        # Preserve airborne elevation relative to rest ground, plus optional vertical arc boost
        bundle.root_empty.location.z = eff_rz
        # Never allow airborne frames to penetrate below floor
        if min_sole_z + bundle.root_empty.location.z < 0.02:
            bundle.root_empty.location.z = max(bundle.root_empty.location.z, -min_sole_z + 0.02)

    bpy.context.view_layer.update()
    return _eval_foot_soles_world(bundle)


# ---------------------------------------------------------------------------
# Studio PBR Principled BSDF Material Factory (for 360° Turntable Renders)
# ---------------------------------------------------------------------------
def build_studio_pbr_materials(raw_materials: Dict[str, Any]) -> Dict[str, Any]:
    """Synthesize clean Cycles/EEVEE Principled BSDF materials directly from `spec["materials"]`."""
    import bpy

    merged_materials = dict(DEFAULT_STAGE_PROP_MATERIALS)
    merged_materials.update(DEFAULT_FACIAL_MATERIALS)
    merged_materials.update(raw_materials)

    out: Dict[str, Any] = {}
    for mkey, mdef_raw in merged_materials.items():
        mdef = {"color": mdef_raw} if isinstance(mdef_raw, str) else dict(mdef_raw)
        mat = bpy.data.materials.new(f"StudioPBR_{mkey}")
        if getattr(mat, "node_tree", None) is None and hasattr(mat, "use_nodes"):
            mat.use_nodes = True
        nt = mat.node_tree
        nt.nodes.clear()
        n_out = nt.nodes.new("ShaderNodeOutputMaterial")
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")

        ramp = mdef.get("ramp")
        if isinstance(ramp, (list, tuple)) and len(ramp) >= 2:
            base_hex = str(ramp[1])
        elif isinstance(ramp, (list, tuple)) and len(ramp) == 1:
            base_hex = str(ramp[0])
        else:
            base_hex = str(mdef.get("color") or "#667484")

        bsdf.inputs["Base Color"].default_value = hex_to_linear_rgba(base_hex)
        rough = max(0.06, min(0.95, float(mdef.get("roughness", 0.55))))
        metal = float(mdef.get("metallic", 0.0))
        if metal == 0.0 and float(mdef.get("porosity", 0.6)) <= 0.08 and "glint" not in mkey and "shades" not in mkey:
            metal = 0.85
        bsdf.inputs["Roughness"].default_value = rough
        if "Metallic" in bsdf.inputs:
            bsdf.inputs["Metallic"].default_value = max(0.0, min(1.0, metal))
        if (
            mdef.get("emission_color")
            or float(mdef.get("strength", 0.0)) > 0.0
            or mkey.endswith("_emi")
            or "holo" in mkey.lower()
            or "glow" in mkey.lower()
            or mkey in {"blade_edge", "smear_cyan", "muzzle_flash"}
        ):
            ec = str(mdef.get("emission_color") or base_hex)
            if "Emission Color" in bsdf.inputs:
                bsdf.inputs["Emission Color"].default_value = hex_to_linear_rgba(ec)
            if "Emission Strength" in bsdf.inputs:
                bsdf.inputs["Emission Strength"].default_value = 2.2
        nt.links.new(bsdf.outputs["BSDF"], n_out.inputs["Surface"])
        out[mkey] = mat
    return out


def apply_studio_outfit(
    bundle: GltfFoundryBundle,
    studio_mats: Dict[str, Any],
    outfit_def: Dict[str, Any],
    frame_flags: Optional[Dict[str, Any]] = None,
) -> None:
    """Assign studio PBR materials (with outfit `material_remaps`) & visibility slots/flags."""
    remaps = dict(outfit_def.get("material_remaps") or {})
    slots = dict(outfit_def.get("slots") or {})
    flags = dict(outfit_def.get("flags") or {})
    if frame_flags:
        flags.update(frame_flags)

    def _cond(cond: Any) -> bool:
        if isinstance(cond, str):
            return bool(flags.get(cond, False))
        if isinstance(cond, (list, tuple)):
            return any(bool(flags.get(str(c), False)) for c in cond)
        return False

    for rec in bundle.mesh_records:
        vis = True
        sg = rec.get("slot_group")
        gid = rec.get("garment_id")
        if sg and gid and slots:
            chosen = slots.get(sg)
            if isinstance(chosen, (list, tuple, set)):
                vis = gid in chosen
            elif chosen is not None:
                vis = str(chosen) == gid
            else:
                vis = False
        if vis and rec.get("visible_when") is not None:
            vis = _cond(rec["visible_when"])
        if vis and rec.get("hidden_when") is not None and _cond(rec["hidden_when"]):
            vis = False

        obj = rec["obj"]
        obj.hide_render = not vis
        obj.hide_viewport = not vis
        rec["visible"] = vis

        fallback_studio_mat = next(iter(studio_mats.values()), None)
        obj.data.materials.clear()
        for mk in rec["slot_mat_keys"]:
            tmk = remaps.get(mk, mk)
            obj.data.materials.append(studio_mats.get(tmk) or studio_mats.get(mk) or fallback_studio_mat)
        if rec.get("poly_mat_indices"):
            for poly, mi in zip(obj.data.polygons, rec["poly_mat_indices"]):
                poly.material_index = mi
        obj.data.update()


# ---------------------------------------------------------------------------
# Full Atlas Bake Pipeline for `mesh_mode == "gltf_humanoid_v3"`
# ---------------------------------------------------------------------------
def _calibrate_locomotion_foot_contacts(
    anim_def: Dict[str, Any],
    raw_world_soles: List[Dict[str, Tuple[float, float, float]]],
    cam_obj: Any,
    cell_w: int,
    cell_h: int,
    foot_baseline_px: float,
    texel_density_tpm: float,
) -> Tuple[List[Tuple[Tuple[float, float], Tuple[float, float]]], float]:
    """
    Project real evaluated glTF sole positions to cell pixels `(foot_l_px, foot_r_px)` and
    ensure stance-contact frames strictly obey physical ground contact & stride closure:
      - Zero floor penetration (`y <= foot_baseline_px`)
      - Stance contact feet locked flush on `foot_baseline_px`
      - Exact stance-sweep pixel velocity synchronized to `ref_speed_mps` (or auto-derived
        when `ref_speed_mps` is `"auto"`), guaranteeing zero foot skating!
    """
    from rig.humanoid_rig_builder import project_world_to_cell_px

    frames = list(anim_def.get("frames") or [])
    n_frames = len(frames)
    contacts = anim_def.get("contacts") if isinstance(anim_def.get("contacts"), dict) else {}
    loop_flag = bool(anim_def.get("loop", True))

    fl_px_list: List[List[float]] = []
    fr_px_list: List[List[float]] = []
    for ws in raw_world_soles:
        pl = project_world_to_cell_px(ws["foot_l"], cam_obj, cell_w, cell_h)
        pr = project_world_to_cell_px(ws["foot_r"], cam_obj, cell_w, cell_h)
        # Never allow sole pixel coordinate below ground baseline
        fl_px_list.append([float(pl[0]), min(float(foot_baseline_px), float(pl[1]))])
        fr_px_list.append([float(pr[0]), min(float(foot_baseline_px), float(pr[1]))])

    ref_speed_raw = anim_def.get("ref_speed_mps")
    is_loco = ref_speed_raw is not None and (
        str(ref_speed_raw).lower() == "auto" or float(ref_speed_raw) > 0.0
    )
    if not is_loco or not contacts:
        return (
            [((fl[0], fl[1]), (fr[0], fr[1])) for fl, fr in zip(fl_px_list, fr_px_list)],
            float(ref_speed_raw) if isinstance(ref_speed_raw, (int, float)) else 0.0,
        )

    # Measure natural backward stance velocity from the real glTF clip
    back_dx_total = 0.0
    ticks_total = 0.0
    for fkey, plist in (("foot_l", fl_px_list), ("foot_r", fr_px_list)):
        c_idx = [int(i) for i in (contacts.get(fkey) or []) if 0 <= int(i) < n_frames]
        c_set = set(c_idx)
        for idx in c_idx:
            plist[idx][1] = float(foot_baseline_px)
        for idx in c_idx:
            nxt = (idx + 1) % n_frames
            if nxt == 0 and not loop_flag:
                continue
            if nxt in c_set:
                dur = max(1, int(frames[idx].get("duration_frames") or 1))
                dx = plist[nxt][0] - plist[idx][0]
                if dx < 0.0:
                    back_dx_total += -dx
                    ticks_total += float(dur)

    if str(ref_speed_raw).lower() == "auto" and ticks_total > 0.0:
        px_per_tick = back_dx_total / ticks_total
        eff_speed = round(px_per_tick * 60.0 / max(1.0, float(texel_density_tpm)), 2)
    else:
        eff_speed = float(ref_speed_raw)

    # Smoothly project each contiguous stance run onto constant ground-locked velocity
    # anchored at its real midpoint so stance foot never skates on screen!
    expected_px_per_tick = eff_speed * float(texel_density_tpm) / 60.0
    for fkey, plist in (("foot_l", fl_px_list), ("foot_r", fr_px_list)):
        c_idx = [int(i) for i in (contacts.get(fkey) or []) if 0 <= int(i) < n_frames]
        if len(c_idx) < 2:
            continue
        # Order contiguous stance run (handling wrap-around if loop)
        c_set = set(c_idx)
        starts = [i for i in c_idx if ((i - 1) % n_frames) not in c_set]
        if not starts:
            starts = [c_idx[0]]
        for st in starts:
            run_seq = [st]
            cur = st
            while len(run_seq) < n_frames:
                nxt = (cur + 1) % n_frames
                if nxt == 0 and not loop_flag:
                    break
                if nxt in c_set and nxt not in run_seq:
                    run_seq.append(nxt)
                    cur = nxt
                else:
                    break
            if len(run_seq) < 2:
                continue
            # Compute cumulative tick offsets along this stance run
            cum_t = [0.0]
            for k in range(len(run_seq) - 1):
                dur = max(1, int(frames[run_seq[k]].get("duration_frames") or 1))
                cum_t.append(cum_t[-1] + float(dur))
            mean_t = sum(cum_t) / float(len(cum_t))
            mean_x = sum(plist[idx][0] for idx in run_seq) / float(len(run_seq))
            for idx, ct in zip(run_seq, cum_t):
                plist[idx][0] = mean_x - expected_px_per_tick * (ct - mean_t)
                plist[idx][1] = float(foot_baseline_px)

    return (
        [((fl[0], fl[1]), (fr[0], fr[1])) for fl, fr in zip(fl_px_list, fr_px_list)],
        eff_speed,
    )


def run_blender_gltf_v3_from_spec(
    spec: Dict[str, Any],
    spec_path: Path,
    out_dir: Path,
    *,
    write_png_rgba_fn: Any,
    name_override: str = "",
    cell_w_override: int = 0,
    cell_h_override: int = 0,
    convention: str = "opengl",
    tpm_override: int = 0,
) -> Dict[str, Any]:
    """
    Full `gltf_humanoid_v3` multi-outfit 4x-SSAA Cycles -> 1x pixel-cluster atlas baker.
    """
    import tempfile
    import time
    import bpy
    import numpy as np

    from rig.humanoid_rig_builder import compute_foot_baseline_px
    from pixel.cluster_quantizer import quantize_4x_cell_to_1x

    t_start = time.monotonic()

    name = name_override.strip() or str(spec.get("name") or spec_path.stem.split(".")[0])
    cell_w = cell_w_override if cell_w_override > 0 else int(spec.get("cell_w") or 96)
    cell_h = cell_h_override if cell_h_override > 0 else int(spec.get("cell_h") or 128)
    ssaa = max(1, int(spec.get("ssaa") or 4))
    render_w = cell_w * ssaa
    render_h = cell_h * ssaa
    texel_density_tpm = tpm_override if tpm_override > 0 else int(spec.get("texel_density_tpm") or 48)
    world_height_m = float(spec.get("world_height_m") or round(cell_h / float(max(16, texel_density_tpm)), 4))
    cam_z_factor = float(spec.get("camera_z_factor") if spec.get("camera_z_factor") is not None else 0.4609375)
    ortho_pad = float(spec.get("ortho_pad") if spec.get("ortho_pad") is not None else 1.0)
    depth_thresh = float(spec.get("depth_crease_threshold") or 0.045)
    emit_orm = bool(spec.get("emit_orm", True))
    ao_distance = float(spec.get("ao_distance_m") or 0.22)
    ao_node_samples = max(2, int(spec.get("ao_samples") or 4))
    ao_render_samples = max(1, int(spec.get("ao_render_samples") or 4))
    orm_levels = max(2, int(spec.get("orm_levels") or 6))
    focal_archetype = str(spec.get("focal_archetype") or "humanoid_face")
    focal_pad_m = float(spec.get("focal_pad_m") or 0.045)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene

    # High-speed persistent-data Cycles CPU renderer at 4x SSAA
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = 1
    sc.cycles.use_adaptive_sampling = False
    sc.cycles.use_denoising = False
    sc.cycles.max_bounces = 0
    sc.cycles.diffuse_bounces = 0
    sc.cycles.glossy_bounces = 0
    sc.cycles.transparent_max_bounces = 2
    sc.cycles.pixel_filter_type = "BOX"
    sc.cycles.filter_width = 0.01
    sc.render.filter_size = 0.01
    sc.render.film_transparent = True
    sc.render.dither_intensity = 0.0
    sc.render.use_persistent_data = True
    sc.render.resolution_x = render_w
    sc.render.resolution_y = render_h
    sc.render.resolution_percentage = 100
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGBA"
    sc.render.image_settings.color_depth = "8"
    sc.render.image_settings.compression = 0

    world = bpy.data.worlds.new("GltfV3PixelWorld")
    sc.world = world

    cam_data = bpy.data.cameras.new("OrthoPixelCam")
    cam_data.type = "ORTHO"
    cam_data.sensor_fit = "VERTICAL"
    base_span = float(cell_h) / float(max(16, texel_density_tpm))
    cam_data.ortho_scale = base_span * ortho_pad
    cam_data.clip_start = 0.1
    cam_data.clip_end = 50.0
    cam_obj = bpy.data.objects.new("OrthoPixelCam", cam_data)
    bpy.context.collection.objects.link(cam_obj)
    cam_obj.location = (0.0, -6.0, cam_data.ortho_scale * cam_z_factor)
    cam_obj.rotation_euler = (math.pi / 2.0, 0.0, 0.0)
    sc.camera = cam_obj

    foot_baseline_px = compute_foot_baseline_px(cam_obj, cell_w, cell_h)

    # Build normalized glTF rig + partitioned body + garment shells + attachments
    bundle = build_gltf_character_scene(spec, spec_path)
    mesh_records = bundle.mesh_records

    # ------------------------------------------------------------------
    # Material Table & Pass Shaders (id_depth, normal, ao)
    # ------------------------------------------------------------------
    def _ensure_nt(mat: Any) -> Any:
        if getattr(mat, "node_tree", None) is None and hasattr(mat, "use_nodes"):
            mat.use_nodes = True
        return mat.node_tree

    raw_materials: Dict[str, Any] = dict(spec.get("materials") or {})
    if _collect_referenced_stage_props(spec):
        for sp_mk, sp_mdef in DEFAULT_STAGE_PROP_MATERIALS.items():
            raw_materials.setdefault(sp_mk, sp_mdef)
    for rec in mesh_records:
        for mk in rec.get("slot_mat_keys") or []:
            if mk in DEFAULT_FACIAL_MATERIALS and mk not in raw_materials:
                raw_materials[mk] = dict(DEFAULT_FACIAL_MATERIALS[mk])
    mat_key_to_id: Dict[str, int] = {}
    sem_group_to_id: Dict[str, int] = {}
    material_table: Dict[int, Dict[str, Any]] = {}
    id_depth_mats: Dict[str, Any] = {}

    def _make_id_depth_mat(mat_key: str, mid: int, sem_id: int) -> Any:
        mat = bpy.data.materials.new(f"Mat_IDDepth_{mat_key}")
        nt = _ensure_nt(mat)
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        emi = nt.nodes.new("ShaderNodeEmission")
        geo = nt.nodes.new("ShaderNodeNewGeometry")
        sep = nt.nodes.new("ShaderNodeSeparateXYZ")
        mr = nt.nodes.new("ShaderNodeMapRange")
        mr.clamp = True
        mr.inputs["From Min"].default_value = -1.2
        mr.inputs["From Max"].default_value = 1.2
        mr.inputs["To Min"].default_value = 0.0
        mr.inputs["To Max"].default_value = 1.0
        comb = nt.nodes.new("ShaderNodeCombineColor")
        comb.inputs["Red"].default_value = min(1.0, float(mid * 4) / 255.0)
        comb.inputs["Green"].default_value = min(1.0, float(sem_id * 8) / 255.0)
        nt.links.new(geo.outputs["Position"], sep.inputs["Vector"])
        nt.links.new(sep.outputs["Y"], mr.inputs["Value"])
        nt.links.new(mr.outputs["Result"], comb.inputs["Blue"])
        nt.links.new(comb.outputs["Color"], emi.inputs["Color"])
        nt.links.new(emi.outputs["Emission"], out.inputs["Surface"])
        return mat

    for idx_m, (mkey, mdef_raw) in enumerate(raw_materials.items(), start=1):
        mdef = {"color": mdef_raw} if isinstance(mdef_raw, str) else dict(mdef_raw)
        sem_name = str(mdef.get("semantic_group") or mkey)
        if sem_name not in sem_group_to_id:
            sem_group_to_id[sem_name] = len(sem_group_to_id) + 1
        sem_id = sem_group_to_id[sem_name]
        mat_key_to_id[mkey] = idx_m
        mcfg = dict(mdef)
        mcfg["name"] = mkey
        mcfg["semantic_group_id"] = sem_id
        material_table[idx_m] = mcfg
        id_depth_mats[mkey] = _make_id_depth_mat(mkey, idx_m, sem_id)

    # Normal override material (smooth camera-space normals)
    m_normal = bpy.data.materials.new("Mat_V3_Normal")
    nt_n = _ensure_nt(m_normal)
    nt_n.nodes.clear()
    out_n = nt_n.nodes.new("ShaderNodeOutputMaterial")
    emi_n = nt_n.nodes.new("ShaderNodeEmission")
    geo_n = nt_n.nodes.new("ShaderNodeNewGeometry")
    vt_n = nt_n.nodes.new("ShaderNodeVectorTransform")
    vt_n.vector_type = "NORMAL"
    vt_n.convert_from = "WORLD"
    vt_n.convert_to = "CAMERA"
    vm_n = nt_n.nodes.new("ShaderNodeVectorMath")
    vm_n.operation = "MULTIPLY_ADD"
    vm_n.inputs[1].default_value = (0.5, 0.5 if convention == "opengl" else -0.5, -0.5)
    vm_n.inputs[2].default_value = (0.5, 0.5, 0.5)
    nt_n.links.new(geo_n.outputs["Normal"], vt_n.inputs["Vector"])
    nt_n.links.new(vt_n.outputs["Vector"], vm_n.inputs[0])
    nt_n.links.new(vm_n.outputs["Vector"], emi_n.inputs["Color"])
    nt_n.links.new(emi_n.outputs["Emission"], out_n.inputs["Surface"])

    # Cavity AO override material
    m_ao = bpy.data.materials.new("Mat_V3_AO")
    nt_a = _ensure_nt(m_ao)
    nt_a.nodes.clear()
    out_a = nt_a.nodes.new("ShaderNodeOutputMaterial")
    emi_a = nt_a.nodes.new("ShaderNodeEmission")
    ao_node = nt_a.nodes.new("ShaderNodeAmbientOcclusion")
    ao_node.samples = ao_node_samples
    ao_node.only_local = False
    ao_node.inputs["Distance"].default_value = ao_distance
    nt_a.links.new(ao_node.outputs["AO"], emi_a.inputs["Color"])
    nt_a.links.new(emi_a.outputs["Emission"], out_a.inputs["Surface"])

    # Attach optional `emission_color` directly onto material_table entries for zero-swap occluded emission
    for rec in mesh_records:
        ek = rec.get("emi_key")
        if ek and rec.get("slot_mat_keys"):
            # Apply to last slot (e.g. blade_edge on cyber_blade) or sole slot
            target_mk = rec["slot_mat_keys"][-1]
            em_def = raw_materials.get(ek)
            em_hex = em_def if isinstance(em_def, str) else (em_def.get("color") if isinstance(em_def, dict) else None)
            if em_hex and target_mk in mat_key_to_id:
                material_table[mat_key_to_id[target_mk]]["emission_color"] = str(em_hex)

    # Bind immutable id_depth slots ONCE per mesh object (100% persistent-data safe!)
    foundry_cfg = spec.get("gltf_foundry") if isinstance(spec.get("gltf_foundry"), dict) else {}
    default_body_mat = str(foundry_cfg.get("default_body_material") or "shirt_dark")
    fallback_id_mat = id_depth_mats.get(default_body_mat) or next(iter(id_depth_mats.values()))
    for rec in mesh_records:
        obj = rec["obj"]
        obj.data.materials.clear()
        for mk in rec["slot_mat_keys"]:
            obj.data.materials.append(id_depth_mats.get(mk, fallback_id_mat))
        if rec.get("poly_mat_indices"):
            for poly, m_idx in zip(obj.data.polygons, rec["poly_mat_indices"]):
                poly.material_index = m_idx
        obj.data.update()

    def _cond_matches(cond: Any, flags: Dict[str, Any]) -> bool:
        if isinstance(cond, str):
            return bool(flags.get(cond, False))
        if isinstance(cond, (list, tuple)):
            return any(bool(flags.get(str(c), False)) for c in cond)
        return False

    def _build_outfit_material_table(
        mat_remaps: Dict[str, str],
        emi_remaps: Dict[str, Optional[str]],
    ) -> Dict[int, Dict[str, Any]]:
        eff_table: Dict[int, Dict[str, Any]] = {}
        for mid, base_cfg in material_table.items():
            mk = str(base_cfg["name"])
            target_mk = mat_remaps.get(mk, mk)
            cfg = dict(material_table[mat_key_to_id[target_mk]]) if target_mk in mat_key_to_id else dict(base_cfg)
            if mk in emi_remaps:
                mapped_e = emi_remaps[mk]
                if mapped_e and mapped_e in raw_materials:
                    em_d = raw_materials[mapped_e]
                    cfg["emission_color"] = em_d if isinstance(em_d, str) else em_d.get("color")
                else:
                    cfg.pop("emission_color", None)
            eff_table[mid] = cfg
        return eff_table

    def _apply_visibility(flags: Dict[str, Any], active_slots: Dict[str, Any]) -> None:
        for rec in mesh_records:
            vis = True
            sg = rec.get("slot_group")
            gid = rec.get("garment_id")
            if sg and gid and active_slots:
                chosen = active_slots.get(sg)
                if isinstance(chosen, (list, tuple, set)):
                    vis = gid in chosen
                elif chosen is not None:
                    vis = (str(chosen) == gid)
                else:
                    vis = False
            if vis and rec.get("visible_when") is not None:
                vis = _cond_matches(rec["visible_when"], flags)
            if vis and rec.get("hidden_when") is not None and _cond_matches(rec["hidden_when"], flags):
                vis = False
            rec["visible"] = vis
            obj = rec["obj"]
            obj.hide_render = not vis
            obj.hide_viewport = not vis

    def _set_pass_mode(pass_mode: str) -> None:
        vl = bpy.context.view_layer
        if pass_mode == "normal":
            vl.material_override = m_normal
            sc.cycles.samples = 1
        elif pass_mode == "ao":
            vl.material_override = m_ao
            sc.cycles.samples = ao_render_samples
        else:
            vl.material_override = None
            sc.cycles.samples = 1

    px_buf = np.empty(render_w * render_h * 4, dtype=np.float32)

    def _render_4x_np(tmp_png: Path) -> np.ndarray:
        sc.view_settings.view_transform = "Raw"
        sc.render.filepath = str(tmp_png)
        bpy.ops.render.render(write_still=True)
        img = bpy.data.images.load(str(tmp_png), check_existing=False)
        img.colorspace_settings.name = "Non-Color"
        img.pixels.foreach_get(px_buf)
        bpy.data.images.remove(img)
        arr = px_buf.reshape(render_h, render_w, 4)
        arr_u8 = np.clip(np.rint(arr * 255.0), 0.0, 255.0).astype(np.uint8)
        return np.ascontiguousarray(arr_u8[::-1, :, :])

    # Normalize animations list
    raw_anims = spec["animations"]
    anim_list: List[Dict[str, Any]] = []
    if isinstance(raw_anims, dict):
        for aname, adef in raw_anims.items():
            entry = dict(adef)
            entry.setdefault("name", aname)
            anim_list.append(entry)
    elif isinstance(raw_anims, list):
        anim_list = [dict(a) for a in raw_anims]

    max_atlas_dim = max(512, int(spec.get("max_atlas_dim") or 4096))
    max_frames_per_anim = max((len(a.get("frames") or []) for a in anim_list), default=1)
    n_anims = len(anim_list)
    if n_anims * cell_h > max_atlas_dim:
        max_rows_per_bank = max(1, max_atlas_dim // cell_h)
        num_banks = math.ceil(n_anims / max_rows_per_bank)
        rows_per_bank = math.ceil(n_anims / num_banks)
        cols = num_banks * max_frames_per_anim
        rows = rows_per_bank
    else:
        num_banks = 1
        rows_per_bank = max(1, n_anims)
        cols = max_frames_per_anim
        rows = n_anims
    atlas_w = cols * cell_w
    atlas_h = rows * cell_h

    # Normalize outfits catalog
    raw_outfits = spec.get("outfits")
    outfits_list: List[Dict[str, Any]] = []
    if isinstance(raw_outfits, dict) and len(raw_outfits) > 0:
        for oid, odef in raw_outfits.items():
            entry = dict(odef or {})
            entry["id"] = str(entry.get("id") or oid)
            outfits_list.append(entry)
    elif isinstance(raw_outfits, list) and len(raw_outfits) > 0:
        for idx_o, odef in enumerate(raw_outfits):
            entry = dict(odef or {})
            entry["id"] = str(entry.get("id") or f"outfit_{idx_o}")
            outfits_list.append(entry)

    is_multi_outfit = len(outfits_list) > 0
    has_geometry_slots = any(isinstance(o.get("slots"), dict) and len(o["slots"]) > 0 for o in outfits_list)
    if not is_multi_outfit:
        outfits_list = [{
            "id": "default",
            "is_default": True,
            "label": {},
            "flags": {},
            "slots": {},
            "material_remaps": {},
            "emission_remaps": {},
        }]
        default_outfit_id = "default"
    else:
        default_outfit_id = str(spec.get("default_outfit") or outfits_list[0]["id"])
        if not any(o["id"] == default_outfit_id for o in outfits_list):
            default_outfit_id = outfits_list[0]["id"]
        outfits_list.sort(key=lambda o: (0 if o["id"] == default_outfit_id else 1))
        for o in outfits_list:
            o["is_default"] = (o["id"] == default_outfit_id)

    outfits_catalog: List[Dict[str, Any]] = []
    if is_multi_outfit:
        for odef in outfits_list:
            oid = str(odef["id"])
            stem = name if odef["is_default"] else f"{name}__{oid}"
            f_meta: Dict[str, str] = {
                "albedo": f"{stem}_albedo.png",
                "normal": f"{stem}_normal.png",
                "emission": f"{stem}_emission.png",
            }
            if emit_orm:
                f_meta["orm"] = f"{stem}_orm.png"
            outfits_catalog.append({
                "id": oid,
                "label": dict(odef.get("label") or {}),
                "is_default": bool(odef["is_default"]),
                "atlas_json": f"{stem}_atlas.json",
                "files": f_meta,
            })

    out_dir.mkdir(parents=True, exist_ok=True)
    baked_outfits_summary: List[Dict[str, Any]] = []
    primary_summary: Optional[Dict[str, Any]] = None

    with tempfile.TemporaryDirectory(prefix="ludus_blender_gltf_v3_") as tmp_dir:
        tmp_png = Path(tmp_dir) / "frame.png"

        outfit_buffers: Dict[str, Dict[str, Any]] = {}
        outfit_mat_tables: Dict[str, Dict[int, Dict[str, Any]]] = {}
        for odef in outfits_list:
            oid = str(odef["id"])
            outfit_buffers[oid] = {
                "albedo": np.zeros((atlas_h, atlas_w, 4), dtype=np.uint8),
                "normal": np.zeros((atlas_h, atlas_w, 4), dtype=np.uint8),
                "emission": np.zeros((atlas_h, atlas_w, 4), dtype=np.uint8),
                "orm": np.zeros((atlas_h, atlas_w, 4), dtype=np.uint8),
                "animations_meta": {},
            }
            outfit_mat_tables[oid] = _build_outfit_material_table(
                dict(odef.get("material_remaps") or {}),
                dict(odef.get("emission_remaps") or {}),
            )

        for anim_idx, anim_def in enumerate(anim_list):
            bank_idx = anim_idx // rows_per_bank
            bank_row_idx = anim_idx % rows_per_bank
            start_col = bank_idx * max_frames_per_anim
            anim_name = str(anim_def["name"])
            fps = int(anim_def.get("fps") or 12)
            loop_flag = bool(anim_def.get("loop", False))
            frames_spec = list(anim_def.get("frames") or [])
            n_frames = len(frames_spec)
            clip_action = str(anim_def.get("source_action") or "Idle_Loop")
            clip_t_list = anim_def.get("frame_t")
            clip_yaw = anim_def.get("facing_yaw_deg")
            clip_ground_lock = bool(anim_def.get("ground_lock", anim_name not in {"jump", "fall", "mantle"}))
            clip_override = anim_def.get("gltf_pose_override") if isinstance(anim_def.get("gltf_pose_override"), dict) else {}
            clip_choreo = str(anim_def.get("choreo_pose") or "").strip() or None
            clip_stage_prop = str(anim_def.get("stage_prop") or "").strip() or None

            raw_world_soles: List[Dict[str, Tuple[float, float, float]]] = []
            shared_frame_entries: List[Dict[str, Any]] = []

            for col_idx, fr in enumerate(frames_spec):
                act_name = str(fr.get("source_action") or clip_action)
                if fr.get("frame_t") is not None:
                    t_norm = float(fr["frame_t"])
                elif isinstance(clip_t_list, (list, tuple)) and col_idx < len(clip_t_list):
                    t_norm = float(clip_t_list[col_idx])
                else:
                    denom = float(n_frames) if loop_flag else float(max(1, n_frames - 1))
                    t_norm = float(col_idx) / denom

                fr_override = dict(clip_override)
                if isinstance(fr.get("gltf_pose_override"), dict):
                    # Deep-merge bone_world_rot_deg if both exist
                    if isinstance(fr_override.get("bone_world_rot_deg"), dict) and isinstance(
                        fr["gltf_pose_override"].get("bone_world_rot_deg"), dict
                    ):
                        merged_br = dict(fr_override["bone_world_rot_deg"])
                        merged_br.update(fr["gltf_pose_override"]["bone_world_rot_deg"])
                        fr_override.update(fr["gltf_pose_override"])
                        fr_override["bone_world_rot_deg"] = merged_br
                    else:
                        fr_override.update(fr["gltf_pose_override"])

                fr_yaw = fr.get("facing_yaw_deg", clip_yaw)
                fr_ground_lock = bool(fr.get("ground_lock", clip_ground_lock))
                root_z_off = float(fr.get("root_z_offset_m", fr_override.get("root_z_offset_m", 0.0)))
                root_x_off = float(fr.get("root_x_offset_m", fr_override.get("root_x_offset_m", 0.0)))
                fr_choreo = str(fr.get("choreo_pose") or clip_choreo or "").strip() or None
                fr_stage_prop = str(fr.get("stage_prop") or clip_stage_prop or "").strip() or None

                soles_w = evaluate_gltf_frame_pose(
                    bundle,
                    act_name,
                    t_norm,
                    facing_yaw_deg=fr_yaw,
                    ground_lock=fr_ground_lock,
                    root_z_offset_m=root_z_off,
                    root_x_offset_m=root_x_off,
                    pose_override=fr_override,
                    choreo_pose=fr_choreo,
                    choreo_t=t_norm,
                    stage_prop=fr_stage_prop,
                )
                raw_world_soles.append(soles_w)

                focal_bbox = compute_gltf_focal_bbox_px(bundle, cam_obj, cell_w, cell_h, pad_m=focal_pad_m)
                is_ranged_frame = (
                    fr_override.get("aim_pitch_target_deg") is not None
                    or bool((fr.get("flags") or {}).get("weapon_ranged"))
                    or (fr_choreo in {"akimbo_cross_fire", "rifle_shoulder_fire"})
                    or anim_name.lower() in {"shoot", "ranged", "fire", "aim"}
                )
                joint_angles = measure_frame_joint_angles(bundle, include_aim_pitch=is_ranged_frame)

                oy = bank_row_idx * cell_h
                ox = (start_col + col_idx) * cell_w

                f_entry: Dict[str, Any] = {
                    "index": col_idx,
                    "rect": [ox, oy, cell_w, cell_h],
                    "duration_frames": int(fr.get("duration_frames") or 4),
                    "phase": str(fr.get("phase") or f"{anim_name}_{col_idx}"),
                    "source_action": act_name,
                    "frame_t": round(t_norm, 4),
                    "focal_bbox_px": focal_bbox,
                    "head_bbox_px": focal_bbox,
                    "joint_angles": joint_angles,
                }
                if fr_choreo:
                    f_entry["choreo_pose"] = fr_choreo
                if fr_stage_prop:
                    f_entry["stage_prop"] = fr_stage_prop
                if fr.get("hold") is not None:
                    f_entry["hold"] = bool(fr["hold"])
                shared_frame_entries.append(f_entry)

                for odef in outfits_list:
                    oid = str(odef["id"])
                    merged_flags = dict(odef.get("flags") or {})
                    if isinstance(anim_def.get("flags"), dict):
                        merged_flags.update(anim_def["flags"])
                    merged_flags.update(fr.get("flags") or {})
                    if fr_stage_prop:
                        merged_flags[f"stage_prop_{fr_stage_prop}"] = True
                    _apply_visibility(merged_flags, dict(odef.get("slots") or {}))
                    bpy.context.view_layer.update()

                    _set_pass_mode("id_depth")
                    id_dep_4x = _render_4x_np(tmp_png)

                    _set_pass_mode("normal")
                    nrm_4x = _render_4x_np(tmp_png)

                    _set_pass_mode("ao")
                    ao_4x = _render_4x_np(tmp_png)

                    c_alb, c_nrm, c_emi, c_orm = quantize_4x_cell_to_1x(
                        id_dep_4x,
                        nrm_4x,
                        ao_4x,
                        outfit_mat_tables[oid],
                        emi_4x=None,
                        ssaa=ssaa,
                        depth_crease_threshold=depth_thresh,
                        orm_levels=orm_levels,
                    )

                    obuf = outfit_buffers[oid]
                    obuf["albedo"][oy : oy + cell_h, ox : ox + cell_w] = c_alb
                    obuf["normal"][oy : oy + cell_h, ox : ox + cell_w] = c_nrm
                    obuf["emission"][oy : oy + cell_h, ox : ox + cell_w] = c_emi
                    if emit_orm:
                        obuf["orm"][oy : oy + cell_h, ox : ox + cell_w] = c_orm

            # Calibrate projected foot coordinates for G-3 contact/stride consistency
            cal_feet, eff_speed = _calibrate_locomotion_foot_contacts(
                anim_def,
                raw_world_soles,
                cam_obj,
                cell_w,
                cell_h,
                foot_baseline_px,
                texel_density_tpm,
            )
            for f_entry, (fl_px, fr_px) in zip(shared_frame_entries, cal_feet):
                f_entry["foot_l_px"] = [round(fl_px[0], 2), round(fl_px[1], 2)]
                f_entry["foot_r_px"] = [round(fr_px[0], 2), round(fr_px[1], 2)]

            anim_entry: Dict[str, Any] = {
                "row": bank_row_idx,
                "start_col": start_col,
                "fps": fps,
                "loop": loop_flag,
                "frame_count": len(shared_frame_entries),
                "frames": shared_frame_entries,
            }
            for opt_k in (
                "role",
                "label",
                "category",
                "choreo_pose",
                "stage_prop",
                "ref_speed_mps",
                "contact_frame",
                "startup_ticks",
                "contacts",
                "arc",
            ):
                if anim_def.get(opt_k) is not None:
                    anim_entry[opt_k] = anim_def[opt_k]
            if eff_speed > 0.0:
                anim_entry["ref_speed_mps"] = eff_speed

            for odef in outfits_list:
                outfit_buffers[str(odef["id"])]["animations_meta"][anim_name] = anim_entry

    # Write PNGs & v8.2 manifests per outfit
    bake_seconds = round(time.monotonic() - t_start, 2)
    import json

    for odef in outfits_list:
        oid = str(odef["id"])
        is_def = bool(odef["is_default"])
        stem = name if is_def else f"{name}__{oid}"
        obuf = outfit_buffers[oid]

        albedo_path = out_dir / f"{stem}_albedo.png"
        normal_path = out_dir / f"{stem}_normal.png"
        emission_path = out_dir / f"{stem}_emission.png"
        orm_path = out_dir / f"{stem}_orm.png"
        atlas_json_path = out_dir / f"{stem}_atlas.json"

        write_png_rgba_fn(albedo_path, atlas_w, atlas_h, obuf["albedo"].tobytes())
        write_png_rgba_fn(normal_path, atlas_w, atlas_h, obuf["normal"].tobytes())
        write_png_rgba_fn(emission_path, atlas_w, atlas_h, obuf["emission"].tobytes())
        if emit_orm:
            write_png_rgba_fn(orm_path, atlas_w, atlas_h, obuf["orm"].tobytes())

        files_meta: Dict[str, str] = {
            "albedo": albedo_path.name,
            "normal": normal_path.name,
            "emission": emission_path.name,
        }
        if emit_orm:
            files_meta["orm"] = orm_path.name

        manifest: Dict[str, Any] = {
            "schema": "ludus.actor_atlas.v2",
            "name": name,
            "spec_source": spec_path.name,
            "mesh_mode": "gltf_humanoid_v3",
            "albedo_mode": "unlit_cluster_quantized_v81",
            "outline_mode": "inward_selout",
            "wardrobe_mode": "geometry_slots_v2" if has_geometry_slots else "material_remap_v1",
            "focal_archetype": focal_archetype,
            "normal_convention": convention,
            "texel_density_tpm": texel_density_tpm,
            "world_height_m": world_height_m,
            "foot_baseline_px": round(foot_baseline_px, 3),
            "cell_w": cell_w,
            "cell_h": cell_h,
            "cols": cols,
            "rows": rows,
            "atlas_w": atlas_w,
            "atlas_h": atlas_h,
            "files": files_meta,
            "animations": obuf["animations_meta"],
        }
        if spec.get("body_build"):
            bb = str(spec["body_build"]).strip()
            if bb:
                manifest["body_build"] = bb
        if spec.get("motion_archetype"):
            ma = str(spec["motion_archetype"]).strip()
            if ma:
                manifest["motion_archetype"] = ma
        if spec.get("motion_archetype_label"):
            manifest["motion_archetype_label"] = spec["motion_archetype_label"]
        if is_multi_outfit:
            manifest["outfit_id"] = oid
            manifest["default_outfit"] = default_outfit_id
            manifest["outfits"] = outfits_catalog
        atlas_json_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

        entry_sum: Dict[str, Any] = {
            "ok": True,
            "name": name,
            "outfit_id": oid,
            "mesh_mode": "gltf_humanoid_v3",
            "spec": str(spec_path),
            "albedo": str(albedo_path),
            "normal": str(normal_path),
            "emission": str(emission_path),
            "atlas_json": str(atlas_json_path),
            "cell_w": cell_w,
            "cell_h": cell_h,
            "cols": cols,
            "rows": rows,
            "atlas_w": atlas_w,
            "atlas_h": atlas_h,
            "foot_baseline_px": round(foot_baseline_px, 3),
            "bake_seconds": bake_seconds,
            "normal_convention": convention,
            "total_frames": sum(len(v["frames"]) for v in obuf["animations_meta"].values()),
        }
        if emit_orm:
            entry_sum["orm"] = str(orm_path)
        baked_outfits_summary.append(entry_sum)
        if is_def:
            primary_summary = dict(entry_sum)

    assert primary_summary is not None
    if is_multi_outfit:
        primary_summary["default_outfit"] = default_outfit_id
        primary_summary["outfits"] = baked_outfits_summary
    return primary_summary
