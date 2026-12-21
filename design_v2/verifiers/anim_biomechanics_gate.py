#!/usr/bin/env python3
"""
LUDUS-HARNESS v7.5 — Universal Character Rig & Animation Biomechanics Gate
(`verifiers/anim_biomechanics_gate.py`, Gate ID: `ANIM-BIOMECHANICS-01`)

100% game-agnostic, genre-agnostic, pivot-name-agnostic structural and kinematic auditor
for any `ludus.character_spec.v1` declarative character rig specification.

Grounded in first-principles animation biomechanics:
  - Richard Williams (*The Animator's Survival Kit*): Run/walk vertical COM wave must dip
    strictly lowest on weight-bearing Down/Squash and peak highest on Passing/Flight apex;
    lower limbs need distal ankle/foot counter-rotation to stay planted on the floor plane.
  - Thomas & Johnston (*The Illusion of Life*): Overlapping Action & Follow-Through require
    multi-segment secondary chains (not single rigid planks) and Anticipation -> Peak ->
    Recovery angular reversal on non-looping action clips.
  - Jonathan Cooper (*Game Anim*): Crisp silhouette excursion and grounded contact phases.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

GATE_ID = "ANIM-BIOMECHANICS-01"

DEFAULT_BIOMECHANICS_THRESHOLDS: Dict[str, float] = {
    "min_lower_limb_segments": 3.0,
    "min_distal_joint_range_deg": 8.0,
    "min_locomotion_com_range_m": 0.03,
    "max_locomotion_com_range_m": 0.22,
    "min_apex_minus_squash_com_m": 0.02,
    "min_secondary_chain_segments": 2.0,
    "min_action_total_excursion_deg": 120.0,
}

SQUASH_PHASE_TOKENS = ("down", "squash", "crouch", "absorb", "compress", "low")
APEX_PHASE_TOKENS = ("flight", "apex", "air", "up", "peak", "high", "launch")


def _build_pivot_graph(pivots: Sequence[Dict[str, Any]]) -> Tuple[Dict[str, Dict[str, Any]], Dict[str, List[str]]]:
    by_id: Dict[str, Dict[str, Any]] = {}
    children: Dict[str, List[str]] = {}
    for p in pivots:
        pid = str(p.get("id") or "")
        if not pid:
            continue
        by_id[pid] = p
        children.setdefault(pid, [])
    for pid, p in by_id.items():
        parent = p.get("parent")
        if parent and str(parent) in by_id:
            children.setdefault(str(parent), []).append(pid)
    return by_id, children


def _compute_world_rest_positions(
    by_id: Dict[str, Dict[str, Any]]
) -> Dict[str, Tuple[float, float, float]]:
    cache: Dict[str, Tuple[float, float, float]] = {}

    def resolve(pid: str, visiting: set[str]) -> Tuple[float, float, float]:
        if pid in cache:
            return cache[pid]
        if pid in visiting:
            return (0.0, 0.0, 0.0)
        visiting.add(pid)
        p = by_id[pid]
        loc = p.get("loc") or [0.0, 0.0, 0.0]
        lx = float(loc[0]) if len(loc) > 0 else 0.0
        ly = float(loc[1]) if len(loc) > 1 else 0.0
        lz = float(loc[2]) if len(loc) > 2 else 0.0
        parent = p.get("parent")
        if parent and str(parent) in by_id:
            px, py, pz = resolve(str(parent), visiting)
            res = (px + lx, py + ly, pz + lz)
        else:
            res = (lx, ly, lz)
        cache[pid] = res
        return res

    for pid in by_id:
        resolve(pid, set())
    return cache


def _extract_linear_chains(
    by_id: Dict[str, Dict[str, Any]],
    children: Dict[str, List[str]],
    world_pos: Dict[str, Tuple[float, float, float]],
) -> List[List[str]]:
    """
    Extract all leaf-terminated articulated chains starting from branch points (nodes with >= 2
    children or root) purely from pivot tree topology.
    """
    chains: List[List[str]] = []
    for pid, kids in children.items():
        if len(kids) < 2 and by_id[pid].get("parent") is not None:
            continue
        for k in kids:
            # Walk down single-child path until a leaf or sub-branch
            path = [k]
            cur = k
            seen = {pid, k}
            while True:
                sub = [c for c in children.get(cur, []) if c not in seen]
                if len(sub) == 1:
                    nxt = sub[0]
                    path.append(nxt)
                    seen.add(nxt)
                    cur = nxt
                else:
                    break
            if len(children.get(cur, [])) == 0:
                chains.append(path)
    return chains


def _detect_up_axis(world_pos: Dict[str, Tuple[float, float, float]]) -> Tuple[int, str]:
    if not world_pos:
        return 2, "loc_z"
    xs = [v[0] for v in world_pos.values()]
    ys = [v[1] for v in world_pos.values()]
    zs = [v[2] for v in world_pos.values()]
    spans = [(max(zs) - min(zs), 2, "loc_z"), (max(ys) - min(ys), 1, "loc_y"), (max(xs) - min(xs), 0, "loc_x")]
    spans.sort(reverse=True)
    return spans[0][1], spans[0][2]


def _get_joint_angle_series(frames: Sequence[Dict[str, Any]], pivot_id: str) -> List[float]:
    vals: List[float] = []
    for fr in frames:
        pose = fr.get("pose") or {}
        if not isinstance(pose, dict):
            continue
        # Check primary pitch/swing axes (rot_y, rot_x, rot_z)
        ang = None
        for suffix in (".rot_y", ".rot_x", ".rot_z"):
            key = f"{pivot_id}{suffix}"
            if key in pose:
                ang = float(pose[key])
                break
        if ang is not None:
            vals.append(ang)
    return vals


def _clip_has_procedural_pose(anim: Dict[str, Any]) -> bool:
    for fr in anim.get("frames") or []:
        if isinstance(fr, dict):
            pose = fr.get("pose")
            if isinstance(pose, dict) and len(pose) > 0:
                return True
    return False


def _is_gltf_action_driven_clip(spec: Dict[str, Any], anim: Dict[str, Any]) -> bool:
    """
    True when a clip in a glTF-rigged spec (`mesh_mode` starting with `"gltf"`) is driven
    by external skeletal `source_action`s without legacy procedural `pose` keyframe dicts.
    Such clips are biomechanically audited from real evaluated 3D `joint_angles` in G-6
    (`ANATOMICAL-GAIT-SANITY-01`) rather than static procedural `pose` dictionaries.
    """
    if _clip_has_procedural_pose(anim):
        return False
    is_gltf_spec = str(spec.get("mesh_mode") or "").strip().lower().startswith("gltf")
    if not is_gltf_spec:
        return False
    if str(anim.get("source_action") or "").strip():
        return True
    return any(
        isinstance(fr, dict) and bool(str(fr.get("source_action") or "").strip())
        for fr in (anim.get("frames") or [])
    )


def _is_locomotion_clip(anim: Dict[str, Any]) -> bool:
    if not bool(anim.get("loop", False)):
        return False
    frames = anim.get("frames") or []
    if len(frames) < 6:
        return False
    cat = str(anim.get("category") or "").strip().lower()
    if cat and cat != "locomotion":
        return False
    role = str(anim.get("role") or anim.get("motion_class") or "").strip().lower()
    if role in {
        "idle",
        "ambient",
        "rest",
        "breath",
        "fall",
        "air",
        "social",
        "utility",
        "stance",
        "defense",
        "attack",
        "melee",
        "ranged",
        "skill",
        "combat",
    }:
        return False
    if role in {"locomotion", "run", "walk", "sprint", "move"}:
        return True
    name = str(anim.get("name") or "").strip().lower()
    if any(tok in name for tok in ("idle", "fall", "hover", "float")):
        return False
    fps = float(anim.get("fps") or 12.0)
    return fps >= 10.0


def _is_action_clip(anim: Dict[str, Any]) -> bool:
    if bool(anim.get("loop", False)):
        return False
    frames = anim.get("frames") or []
    if len(frames) < 5:
        return False
    role = str(anim.get("role") or anim.get("motion_class") or "").strip().lower()
    if role in {"attack", "melee", "action", "strike", "combat"}:
        return True
    has_hold = any(bool(fr.get("hold", False)) for fr in frames if isinstance(fr, dict))
    return has_hold


def _get_com_series(frames: Sequence[Dict[str, Any]], up_key: str) -> List[float]:
    vals: List[float] = []
    for fr in frames:
        pose = fr.get("pose") or {}
        if not isinstance(pose, dict):
            vals.append(0.0)
            continue
        v = pose.get(f"root.{up_key}")
        if v is None:
            # Fallback to any root-like loc_<axis> key
            for k, val in pose.items():
                if k.endswith(f".{up_key}"):
                    v = val
                    break
        vals.append(float(v) if v is not None else 0.0)
    return vals


def audit_character_biomechanics(
    spec: Dict[str, Any],
    thresholds: Optional[Dict[str, float]] = None,
) -> Dict[str, Any]:
    """
    Audit a `ludus.character_spec.v1` dictionary for animation biomechanics invariants.
    Returns a structured verdict dictionary with `passed`, `violations`, and per-invariant metrics.
    """
    th = dict(DEFAULT_BIOMECHANICS_THRESHOLDS)
    if thresholds:
        th.update(thresholds)

    pivots = spec.get("pivots") or []
    animations = spec.get("animations") or []
    if not isinstance(pivots, list) or not isinstance(animations, list):
        return {
            "gate": GATE_ID,
            "passed": False,
            "violations": ["BIOMECH_INVALID_SPEC_STRUCTURE"],
            "metrics": {},
        }

    by_id, children = _build_pivot_graph(pivots)
    world_pos = _compute_world_rest_positions(by_id)
    up_idx, up_key = _detect_up_axis(world_pos)
    up_vals = [v[up_idx] for v in world_pos.values()] if world_pos else [0.0, 1.0]
    min_up, max_up = min(up_vals), max(up_vals)
    height_span = max(0.01, max_up - min_up)

    chains = _extract_linear_chains(by_id, children, world_pos)
    gltf_skipped_clips: List[str] = []
    locomotion_clips: List[Dict[str, Any]] = []
    action_clips: List[Dict[str, Any]] = []
    for a in animations:
        if not isinstance(a, dict):
            continue
        if _is_gltf_action_driven_clip(spec, a):
            gltf_skipped_clips.append(str(a.get("name") or "unnamed"))
            continue
        if _is_locomotion_clip(a):
            locomotion_clips.append(a)
        if _is_action_clip(a):
            action_clips.append(a)

    # 1. Detect lower-limb chains purely from vertical geometry:
    #    chain starts in lower 65% of body height AND descends to bottom 28% of body height
    #    AND has at least one animated joint during locomotion.
    loco_animated_pivots: set[str] = set()
    for a in locomotion_clips:
        for fr in a.get("frames") or []:
            pose = fr.get("pose") or {}
            if isinstance(pose, dict):
                for k in pose:
                    if "." in k:
                        loco_animated_pivots.add(k.split(".", 1)[0])

    lower_limb_chains: List[List[str]] = []
    for ch in chains:
        if len(ch) < 2:
            continue
        top_z = world_pos[ch[0]][up_idx]
        leaf_z = world_pos[ch[-1]][up_idx]
        top_norm = (top_z - min_up) / height_span
        leaf_norm = (leaf_z - min_up) / height_span
        # Leg chains descend from hip/pelvis down near ground plane AND are animated in locomotion
        if top_norm <= 0.65 and leaf_norm <= 0.30 and (top_z - leaf_z) >= 0.25 * height_span:
            if any(pid in loco_animated_pivots for pid in ch):
                lower_limb_chains.append(ch)

    violations: List[str] = []
    lower_limb_report: List[Dict[str, Any]] = []
    if len(lower_limb_chains) >= 2 and locomotion_clips:
        min_seg = int(th["min_lower_limb_segments"])
        min_distal_range = float(th["min_distal_joint_range_deg"])
        for ch in lower_limb_chains:
            distal_id = ch[-1]
            max_distal_range = 0.0
            for a in locomotion_clips:
                series = _get_joint_angle_series(a.get("frames") or [], distal_id)
                if len(series) >= 2:
                    max_distal_range = max(max_distal_range, max(series) - min(series))
            ok_depth = len(ch) >= min_seg
            ok_range = max_distal_range >= min_distal_range
            lower_limb_report.append({
                "chain": ch,
                "segments": len(ch),
                "distal_joint": distal_id,
                "distal_range_deg": round(max_distal_range, 2),
                "passed": ok_depth and ok_range,
            })
            if not ok_depth:
                violations.append(f"BIOMECH_MISSING_ANKLE_ARTICULATION:{'->'.join(ch)} (segments={len(ch)} < {min_seg})")
            elif not ok_range:
                violations.append(
                    f"BIOMECH_STATIC_DISTAL_FOOT:{distal_id} (range={max_distal_range:.1f}deg < {min_distal_range:.1f}deg)"
                )

    # 2. Locomotion vertical COM wave check (Williams: Down/Squash LOWEST, Flight/Apex HIGHEST)
    locomotion_report: List[Dict[str, Any]] = []
    for a in locomotion_clips:
        cname = str(a.get("name") or "locomotion")
        frames = a.get("frames") or []
        com_vals = _get_com_series(frames, up_key)
        com_range = (max(com_vals) - min(com_vals)) if com_vals else 0.0

        squash_vals: List[float] = []
        apex_vals: List[float] = []
        for idx, fr in enumerate(frames):
            ph = str(fr.get("phase") or "").strip().lower()
            if any(tok in ph for tok in SQUASH_PHASE_TOKENS):
                squash_vals.append(com_vals[idx])
            elif any(tok in ph for tok in APEX_PHASE_TOKENS):
                apex_vals.append(com_vals[idx])

        # Fallback phase inference purely from knee/mid-leg bend if explicit phase tags are omitted
        if (not squash_vals or not apex_vals) and lower_limb_chains:
            bend_scores: List[Tuple[float, float]] = []
            for idx, fr in enumerate(frames):
                pose = fr.get("pose") or {}
                bends = []
                for ch in lower_limb_chains:
                    if len(ch) >= 2:
                        mid = ch[1]
                        for suf in (".rot_y", ".rot_x", ".rot_z"):
                            if f"{mid}{suf}" in pose:
                                bends.append(abs(float(pose[f"{mid}{suf}"])))
                                break
                bend_scores.append((sum(bends), com_vals[idx]))
            if len(bend_scores) >= 4:
                bend_scores.sort(key=lambda pair: pair[0])
                # Lowest knee bend = extended/apex, highest knee bend = compressed/squash
                if not apex_vals:
                    apex_vals = [pair[1] for pair in bend_scores[:2]]
                if not squash_vals:
                    squash_vals = [pair[1] for pair in bend_scores[-2:]]

        entry: Dict[str, Any] = {
            "clip": cname,
            "com_range_m": round(com_range, 4),
            "squash_mean_m": round(sum(squash_vals) / len(squash_vals), 4) if squash_vals else None,
            "apex_mean_m": round(sum(apex_vals) / len(apex_vals), 4) if apex_vals else None,
            "passed": True,
        }
        if com_range < th["min_locomotion_com_range_m"]:
            entry["passed"] = False
            violations.append(
                f"BIOMECH_FLAT_LOCOMOTION_COM:{cname} (range={com_range:.4f}m < {th['min_locomotion_com_range_m']:.4f}m)"
            )
        if com_range > th["max_locomotion_com_range_m"]:
            entry["passed"] = False
            violations.append(
                f"BIOMECH_EXCESSIVE_LOCOMOTION_COM:{cname} (range={com_range:.4f}m > {th['max_locomotion_com_range_m']:.4f}m)"
            )
        if squash_vals and apex_vals:
            diff = (sum(apex_vals) / len(apex_vals)) - (sum(squash_vals) / len(squash_vals))
            entry["apex_minus_squash_m"] = round(diff, 4)
            if diff < th["min_apex_minus_squash_com_m"]:
                entry["passed"] = False
                violations.append(
                    f"BIOMECH_INVERTED_RUN_COM:{cname} (apex_minus_squash={diff:.4f}m < {th['min_apex_minus_squash_com_m']:.4f}m)"
                )
        locomotion_report.append(entry)

    # 3. Secondary-motion chains (drapery/cloth/scarf/hair/tail detected structurally via
    #    `secondary_overrides` or `spring` metadata or un-keyed dangling chains)
    secondary_pivot_ids: set[str] = set()
    for p in pivots:
        if p.get("spring") or p.get("lag_frames") is not None:
            secondary_pivot_ids.add(str(p.get("id")))
    for a in animations:
        so = a.get("secondary_overrides")
        if isinstance(so, dict):
            for k, v in so.items():
                if isinstance(v, dict) and k in by_id:
                    secondary_pivot_ids.add(k)

    secondary_chains: List[List[str]] = []
    for ch in chains:
        if any(pid in secondary_pivot_ids for pid in ch):
            secondary_chains.append(ch)
    secondary_report = {
        "detected_chains": secondary_chains,
        "max_chain_segments": max((len(c) for c in secondary_chains), default=0),
        "passed": True,
    }
    if secondary_pivot_ids:
        max_sec_seg = secondary_report["max_chain_segments"]
        if max_sec_seg < int(th["min_secondary_chain_segments"]):
            secondary_report["passed"] = False
            violations.append(
                f"BIOMECH_RIGID_SECONDARY_CHAIN (max_segments={max_sec_seg} < {int(th['min_secondary_chain_segments'])})"
            )

    # 4. Action clip Anticipation -> Peak -> Recovery arc excursion
    action_report: List[Dict[str, Any]] = []
    for a in action_clips:
        cname = str(a.get("name") or "action")
        frames = a.get("frames") or []
        all_rot_keys: set[str] = set()
        for fr in frames:
            pose = fr.get("pose") or {}
            if isinstance(pose, dict):
                for k in pose:
                    if ".rot_" in k:
                        all_rot_keys.add(k)
        total_excursion = 0.0
        has_reversal = False
        for k in sorted(all_rot_keys):
            seq = [float((fr.get("pose") or {}).get(k, 0.0)) for fr in frames]
            if len(seq) >= 3:
                rng = max(seq) - min(seq)
                total_excursion += rng
                # Check if joint reverses direction (coil -> strike -> follow-through)
                deltas = [seq[i + 1] - seq[i] for i in range(len(seq) - 1) if abs(seq[i + 1] - seq[i]) >= 12.0]
                if any(deltas[i] * deltas[i + 1] < 0 for i in range(len(deltas) - 1)):
                    has_reversal = True
        passed_act = (total_excursion >= th["min_action_total_excursion_deg"]) and has_reversal
        action_report.append({
            "clip": cname,
            "total_excursion_deg": round(total_excursion, 1),
            "has_anticipation_reversal": has_reversal,
            "passed": passed_act,
        })
        if not passed_act:
            violations.append(
                f"BIOMECH_FLAT_ACTION_ARC:{cname} (excursion={total_excursion:.1f}deg, reversal={has_reversal})"
            )

    return {
        "gate": GATE_ID,
        "character": spec.get("name", "unknown"),
        "passed": len(violations) == 0,
        "violations": violations,
        "metrics": {
            "up_axis": up_key,
            "pivot_count": len(by_id),
            "lower_limbs": lower_limb_report,
            "locomotion": locomotion_report,
            "secondary_chains": secondary_report,
            "actions": action_report,
            "gltf_action_driven_clips_skipped": gltf_skipped_clips,
        },
    }


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="LUDUS-HARNESS Universal Character Rig Biomechanics Gate")
    parser.add_argument("--spec", required=True, help="Path to *.character.json spec")
    args = parser.parse_args(argv)
    spec_path = Path(args.spec)
    if not spec_path.is_file():
        print(json.dumps({"gate": GATE_ID, "passed": False, "error": f"Spec not found: {spec_path}"}))
        return 2
    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    report = audit_character_biomechanics(spec)
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
