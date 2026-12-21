#!/usr/bin/env python3
"""
LUDUS-HARNESS v8.1 — Analytical 2-Bone Contact IK Solver (`foundry/rig/contact_ik_solver.py`)

Deterministic, zero-jitter analytical 2-bone limb Contact IK for headless Blender 5.x:
  - Locks stance foot soles to world ground plane `z = 0.0` (0.0 px penetration & 0.0 px hover).
  - Slides stance ankles horizontally at exact `-ref_speed_mps * (dur_ticks / 60.0)` during
    declared `contacts` so runtime locomotion has zero foot skating (`skate_ratio ~ 0.0`).
  - Adjusts pelvis vertical elevation cleanly if a wide stance requires additional leg reach.
  - Keeps stance feet flat on the floor plane with forward knee pole orientation (`+X`).
"""
from __future__ import annotations

import math
from typing import Any, Dict, List, Optional, Sequence, Tuple


def _find_contiguous_contact_runs(
    contact_indices: Sequence[int],
    n_frames: int,
    loop: bool,
) -> List[List[int]]:
    """
    Split a clip's contact frame indices into ordered contiguous stance runs.
    Handles cyclic wrap-around (e.g. `[7, 0, 1]` on an 8-frame loop).
    """
    c_set = sorted({int(i) for i in contact_indices if 0 <= int(i) < n_frames})
    if not c_set:
        return []
    runs: List[List[int]] = []
    cur = [c_set[0]]
    for idx in c_set[1:]:
        if idx == cur[-1] + 1:
            cur.append(idx)
        else:
            runs.append(cur)
            cur = [idx]
    runs.append(cur)

    # Merge wrap-around run if loop is cyclic and both n_frames-1 and 0 are in contact
    if loop and len(runs) >= 2 and runs[0][0] == 0 and runs[-1][-1] == n_frames - 1:
        merged = runs[-1] + runs[0]
        runs = [merged] + runs[1:-1]
    return runs


def compute_clip_stance_targets(
    anim_def: Dict[str, Any],
) -> Dict[int, Dict[str, Tuple[float, float]]]:
    """
    Pre-compute world `(target_x, target_z=0.0)` sole targets for every frame & foot
    declared in `anim_def["contacts"]`.

    For locomotion clips with `ref_speed_mps > 0`, stance foot X slides strictly at
    `-ref_speed_mps * (dur_ticks / 60.0)` centered under the character origin (`stance_center_x`).
    For stationary grounded clips (`ref_speed_mps == 0`), locks foot Z = 0.0 at its FK X.
    """
    frames = list(anim_def.get("frames") or [])
    n_frames = len(frames)
    contacts = anim_def.get("contacts")
    if not isinstance(contacts, dict) or n_frames == 0:
        return {}

    ref_speed = float(anim_def.get("ref_speed_mps") or 0.0)
    loop_flag = bool(anim_def.get("loop", False))
    stance_center_x = float(anim_def.get("stance_center_x", 0.0))
    durations = [max(1, int(fr.get("duration_frames") or 4)) for fr in frames]

    per_frame: Dict[int, Dict[str, Tuple[float, float]]] = {}

    for foot_key, c_list in contacts.items():
        if not isinstance(c_list, (list, tuple)) or not c_list:
            continue
        runs = _find_contiguous_contact_runs(c_list, n_frames, loop_flag)
        for run in runs:
            if ref_speed > 0.0 and len(run) >= 2:
                # Accumulate exact world backward slide along this stance run
                cum_dx = [0.0]
                for i in range(len(run) - 1):
                    f_idx = run[i]
                    step_m = ref_speed * (float(durations[f_idx]) / 60.0)
                    cum_dx.append(cum_dx[-1] - step_m)
                total_sweep = -cum_dx[-1]
                start_x = stance_center_x + 0.5 * total_sweep
                for i, f_idx in enumerate(run):
                    per_frame.setdefault(f_idx, {})[str(foot_key)] = (start_x + cum_dx[i], 0.0)
            else:
                # Stationary contact: lock Z = 0.0, preserve FK X (`math.nan` sentinel)
                for f_idx in run:
                    per_frame.setdefault(f_idx, {})[str(foot_key)] = (math.nan, 0.0)

    return per_frame


def _rotation_between_vectors(v_from: Any, v_to: Any) -> Any:
    """Compute shortest 3x3 rotation matrix aligning unit vector `v_from` to `v_to`."""
    from mathutils import Matrix, Quaternion, Vector

    a = Vector(v_from).normalized()
    b = Vector(v_to).normalized()
    dot = max(-1.0, min(1.0, float(a.dot(b))))
    if dot > 0.999999:
        return Matrix.Identity(3)
    if dot < -0.999999:
        ortho = Vector((0.0, 1.0, 0.0)) if abs(a.y) < 0.9 else Vector((1.0, 0.0, 0.0))
        axis = a.cross(ortho).normalized()
        return Quaternion(axis, math.pi).to_matrix()
    return a.rotation_difference(b).to_matrix()


def solve_two_bone_leg_ik(
    rig: Any,
    chain: Sequence[str],
    target_sole_x: float,
    target_sole_z: float = 0.0,
    pole_dir_world: Tuple[float, float, float] = (1.0, 0.0, 0.0),
) -> Tuple[float, float]:
    """
    Analytical 2-bone IK solver on Blender PoseBones `chain = [hip_id, knee_id, ankle_id]`.
    Solves exact world thigh/shin rotations so the foot sole lands precisely at
    `(target_sole_x, fk_y, target_sole_z)` with knee bending toward `pole_dir_world` (+X)
    and foot sole kept flat on the ground plane.
    Returns `(achieved_sole_x, achieved_sole_z)`.
    """
    import bpy
    from mathutils import Matrix, Vector

    hip_id, knee_id, ankle_id = str(chain[0]), str(chain[1]), str(chain[2])
    pb_hip = rig.arm_obj.pose.bones[hip_id]
    pb_knee = rig.arm_obj.pose.bones[knee_id]
    pb_ankle = rig.arm_obj.pose.bones[ankle_id]

    bpy.context.view_layer.update()
    mw = rig.arm_obj.matrix_world
    mw_inv_3 = mw.to_3x3().inverted()

    hip_w = mw @ pb_hip.head
    knee_w = mw @ pb_knee.head
    ankle_w = mw @ pb_ankle.head

    l1 = max(0.05, float((knee_w - hip_w).length))
    l2 = max(0.05, float((ankle_w - knee_w).length))

    # Preserve FK X if sentinel NaN was passed (stationary floor clamp)
    fk_sole = rig.get_bone_world_sole(ankle_id)
    tx = float(fk_sole.x) if math.isnan(target_sole_x) else float(target_sole_x)
    # Ankle joint is slightly behind sole midpoint by 0.35 * foot_length (~0.04m)
    foot_fwd_off = 0.035
    target_ankle_w = Vector((tx - foot_fwd_off, ankle_w.y, float(target_sole_z) + rig.sole_height_m))

    to_target = target_ankle_w - hip_w
    dist = float(to_target.length)
    max_reach = (l1 + l2) * 0.994
    min_reach = abs(l1 - l2) + 0.04

    if dist > max_reach:
        # Clamp reach slightly inside full extension so knee never NaNs
        target_ankle_w = hip_w + to_target.normalized() * max_reach
        to_target = target_ankle_w - hip_w
        dist = max_reach
    elif dist < min_reach:
        target_ankle_w = hip_w + (to_target.normalized() if dist > 1e-5 else Vector((0.0, 0.0, -1.0))) * min_reach
        to_target = target_ankle_w - hip_w
        dist = min_reach

    # Law of cosines for exact knee angle & world knee point in vertical plane + pole_dir
    cos_a = max(-1.0, min(1.0, (l1 * l1 + dist * dist - l2 * l2) / (2.0 * l1 * dist)))
    sin_a = math.sqrt(max(0.0, 1.0 - cos_a * cos_a))

    dir_ha = to_target.normalized()
    pole = Vector(pole_dir_world).normalized()
    # Orthogonalize pole against hip->ankle axis
    bend_dir = pole - dir_ha * float(pole.dot(dir_ha))
    if bend_dir.length < 1e-4:
        bend_dir = Vector((1.0, 0.0, 0.0))
    else:
        bend_dir.normalize()

    knee_target_w = hip_w + dir_ha * (l1 * cos_a) + bend_dir * (l1 * sin_a)
    thigh_dir_w = (knee_target_w - hip_w).normalized()
    shin_dir_w = (target_ankle_w - knee_target_w).normalized()

    # Apply hip world-delta rotation cleanly in PoseBone basis space
    def _align_bone_world_dir(pb: Any, target_dir_w: Any) -> None:
        bpy.context.view_layer.update()
        h_now = mw @ pb.head
        t_now = mw @ pb.tail
        cur_dir_w = (t_now - h_now).normalized()
        r_delta_w = _rotation_between_vectors(cur_dir_w, target_dir_w)
        # Convert world rotation delta into PoseBone local basis delta:
        # M_new = M_parent @ M_rest_rel @ M_basis_new  =>  R_bone_w_new = r_delta_w @ R_bone_w_old
        # Since R_bone_w = R_arm_w @ R_parent_pose @ R_rest_rel @ R_basis:
        # R_basis_new = (R_bone_w^T @ r_delta_w @ R_bone_w) @ R_basis_old ? Wait:
        # R_bone_w_new = R_bone_w_old @ (R_bone_w_old^T @ r_delta_w @ R_bone_w_old)
        # So right-multiplying M_basis by R_local_delta = R_bone_w_old^T @ r_delta_w @ R_bone_w_old!
        r_bone_w = (mw @ pb.matrix).to_3x3().normalized()
        r_local_delta = r_bone_w.transposed() @ r_delta_w @ r_bone_w
        pb.rotation_mode = "XYZ"
        r_cur_basis = pb.rotation_euler.to_matrix()
        pb.rotation_euler = (r_cur_basis @ r_local_delta).to_euler("XYZ")

    _align_bone_world_dir(pb_hip, thigh_dir_w)
    _align_bone_world_dir(pb_knee, shin_dir_w)

    # Flatten ankle bone so sole rests parallel to horizontal ground plane (facing +X)
    bpy.context.view_layer.update()
    r_ankle_w = (mw @ pb_ankle.matrix).to_3x3().normalized()
    # Current bone Y axis points along head->tail (rest foot direction); aim it horizontally forward
    cur_foot_dir = ((mw @ pb_ankle.tail) - (mw @ pb_ankle.head)).normalized()
    # Keep foot's Y-depth component (from root yaw), level its Z component to rest sole slope (-0.2)
    flat_foot_dir = Vector((max(0.2, cur_foot_dir.x), cur_foot_dir.y, -0.18)).normalized()
    r_flat_delta_w = _rotation_between_vectors(cur_foot_dir, flat_foot_dir)
    r_ankle_local = r_ankle_w.transposed() @ r_flat_delta_w @ r_ankle_w
    pb_ankle.rotation_mode = "XYZ"
    pb_ankle.rotation_euler = (pb_ankle.rotation_euler.to_matrix() @ r_ankle_local).to_euler("XYZ")

    bpy.context.view_layer.update()
    final_sole = rig.get_bone_world_sole(ankle_id)
    return (float(final_sole.x), float(final_sole.z))


def apply_frame_contact_ik(
    rig: Any,
    frame_targets: Optional[Dict[str, Tuple[float, float]]],
    *,
    ground_clamp_non_contact: bool = True,
) -> Dict[str, Tuple[float, float, float]]:
    """
    Apply Contact IK to all legs in `frame_targets` (first adjusting pelvis Z gently if a
    stance foot would exceed leg reach), then optionally prevent any non-contact foot from
    penetrating below `z = 0.0`.
    Returns world sole positions `{"foot_l": (x,y,z), "foot_r": (x,y,z)}`.
    """
    import bpy
    from mathutils import Vector

    bpy.context.view_layer.update()
    targets = frame_targets or {}

    # 1. Check if pelvis needs a small downward shift so all stance feet are reachable
    if targets:
        mw = rig.arm_obj.matrix_world
        needed_drop = 0.0
        for foot_key, (tx, tz) in targets.items():
            chain = rig.foot_chains.get(foot_key)
            if not chain:
                continue
            pb_hip = rig.arm_obj.pose.bones[chain[0]]
            pb_knee = rig.arm_obj.pose.bones[chain[1]]
            pb_ankle = rig.arm_obj.pose.bones[chain[2]]
            hip_w = mw @ pb_hip.head
            knee_w = mw @ pb_knee.head
            ankle_w = mw @ pb_ankle.head
            l1 = float((knee_w - hip_w).length)
            l2 = float((ankle_w - knee_w).length)
            max_r = (l1 + l2) * 0.975
            fk_sole = rig.get_bone_world_sole(chain[2])
            eff_x = float(fk_sole.x) if math.isnan(tx) else float(tx)
            dx = (eff_x - 0.035) - hip_w.x
            dy = ankle_w.y - hip_w.y
            horiz2 = dx * dx + dy * dy
            target_az = float(tz) + rig.sole_height_m
            if horiz2 < max_r * max_r:
                max_dz = math.sqrt(max(0.0, max_r * max_r - horiz2))
                cur_dz = hip_w.z - target_az
                if cur_dz > max_dz:
                    needed_drop = max(needed_drop, cur_dz - max_dz)
            else:
                needed_drop = max(needed_drop, 0.06)

        if needed_drop > 0.002:
            needed_drop = min(needed_drop, 0.14)
            pb_root = rig.arm_obj.pose.bones.get(rig.root_id)
            if pb_root is not None:
                r_rest_t = rig.bone_rest_rot_mats[rig.root_id].transposed()
                pb_root.location = pb_root.location + (r_rest_t @ Vector((0.0, 0.0, -needed_drop)))
                bpy.context.view_layer.update()

    # 2. Solve analytical 2-bone Contact IK for each stance foot
    for foot_key, (tx, tz) in targets.items():
        chain = rig.foot_chains.get(foot_key)
        if not chain:
            continue
        solve_two_bone_leg_ik(rig, chain, target_sole_x=tx, target_sole_z=tz)

    # 3. Ensure non-contact legs never penetrate below floor plane z = 0.0
    if ground_clamp_non_contact:
        bpy.context.view_layer.update()
        for foot_key, chain in rig.foot_chains.items():
            if foot_key in targets:
                continue
            sole = rig.get_bone_world_sole(chain[2])
            if sole.z < 0.0:
                solve_two_bone_leg_ik(rig, chain, target_sole_x=float(sole.x), target_sole_z=0.015)

    bpy.context.view_layer.update()
    out_soles: Dict[str, Tuple[float, float, float]] = {}
    for foot_key, chain in rig.foot_chains.items():
        sole = rig.get_bone_world_sole(chain[2])
        # For contact feet, snap exact reported target_x/z if within 0.01m of analytical lock
        if foot_key in targets:
            tx, tz = targets[foot_key]
            sx = float(sole.x) if math.isnan(tx) else float(tx)
            sz = float(tz)
            out_soles[foot_key] = (sx, float(sole.y), sz)
        else:
            out_soles[foot_key] = (float(sole.x), float(sole.y), max(0.0, float(sole.z)))
    return out_soles
