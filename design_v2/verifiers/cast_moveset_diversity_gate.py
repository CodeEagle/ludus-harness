#!/usr/bin/env python3
"""
LUDUS-HARNESS v8.6 — Universal Cast Role-Identity Moveset Depth & Diversity Gate
(`verifiers/cast_moveset_diversity_gate.py`, Gate ID: `CAST-MOVESET-DIVERSITY-01`)

100% game-agnostic, genre-agnostic, character-name-agnostic pure-Python verifier
adhering strictly to AGENTS.md Iron Rule 1 (Zero Game-Specific Hacks).

Audits one or more character atlas manifests (`*_atlas.json`) for:
  1. Per-character moveset repertoire depth:
       - `total_clips >= 20` (configurable)
       - `idle_variant_count >= 3` (clips with `category == "idle"` or `name == "idle"`
         or `name.startswith("idle_")`)
       - `signature_action_count >= 6` (clips outside basic `{idle, walk, run, jump, fall,
         land, hit, dead}` and non-idle variants — i.e. attacks, skills, stances, utility,
         social, parry/dodge)
       - Non-empty `motion_archetype` string in manifest
  2. Cast-wide role diversity across `N >= 2` manifests:
       - Unique `motion_archetype` count `>= min(6, max(2, math.ceil(N * 0.6)))`
       - Pairwise Core Idle+Attack/Skill Action-Source overlap across characters with
         distinct archetypes `<= 0.72` (extracts `(clip_role_bucket, action_or_choreo_token)`
         from idle & attack/combo/skill clips; rejects copy-pasted animations!)
       - Primary idle signature reuse cap: `max_chars_sharing_primary_idle_signature <= max(2, math.ceil(N * 0.15))`
         (self-calibrating proportional ceiling using `gltf_action` + `choreo_pose` signature)
       - Pairwise 3D `joint_angles` L1 distance `>= 22.0` deg across distinct primary idle
         poses (when pose telemetry is present)
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple, Union

GATE_ID = "CAST-MOVESET-DIVERSITY-01"

ManifestInput = Union[Path, str, Dict[str, Any]]

BASIC_SURVIVAL_LOCO_CLIPS = frozenset({
    "idle",
    "walk",
    "run",
    "jump",
    "fall",
    "land",
    "hit",
    "dead",
})

DEFAULT_THRESHOLDS: Dict[str, Any] = {
    "min_total_clips": 20,
    "min_idle_variants": 3,
    "min_signature_actions": 6,
    "max_cross_archetype_core_overlap": 0.72,
    "archetype_diversity_ratio": 0.6,
    "archetype_diversity_cap": 6,
    "primary_idle_share_ratio": 0.15,
    "min_primary_idle_share_cap": 2,
    "max_chars_sharing_primary_idle_signature": None,
    "min_primary_idle_joint_l1_deg": 22.0,
}

PRIMARY_IDLE_JOINT_KEYS: Tuple[str, ...] = (
    "knee_l_deg",
    "knee_r_deg",
    "elbow_l_deg",
    "elbow_r_deg",
    "shoulder_raise_l_deg",
    "shoulder_raise_r_deg",
)


def _normalize_animations(raw_anims: Any) -> Dict[str, Dict[str, Any]]:
    out: Dict[str, Dict[str, Any]] = {}
    if isinstance(raw_anims, dict):
        for k, v in raw_anims.items():
            if isinstance(v, dict):
                out[str(k)] = v
    elif isinstance(raw_anims, list):
        for entry in raw_anims:
            if isinstance(entry, dict) and entry.get("name"):
                out[str(entry["name"])] = entry
    return out


def _is_idle_clip(clip_name: str, anim_def: Dict[str, Any]) -> bool:
    cat = str(anim_def.get("category") or "").strip().lower()
    cl = clip_name.strip().lower()
    return cat == "idle" or cl == "idle" or cl.startswith("idle_")


def _is_signature_action_clip(clip_name: str, anim_def: Dict[str, Any]) -> bool:
    cl = clip_name.strip().lower()
    if cl in BASIC_SURVIVAL_LOCO_CLIPS:
        return False
    cat = str(anim_def.get("category") or "").strip().lower()
    # Prevent padding signature action count with extra idle_* variants
    if cat == "idle" or (not cat and cl.startswith("idle_")):
        return False
    return True


def _classify_core_bucket(clip_name: str, anim_def: Dict[str, Any]) -> Optional[str]:
    cat = str(anim_def.get("category") or "").strip().lower()
    role = str(anim_def.get("role") or "").strip().lower()
    cl = clip_name.strip().lower()

    if cat == "idle" or role == "idle" or cl == "idle" or cl.startswith("idle_"):
        return "idle"
    if cat in {"attack", "melee", "ranged", "combat"}:
        return "attack"
    if cat in {"skill", "special", "ability", "ultimate"}:
        return "skill"
    if cat in {"locomotion", "utility", "social", "defense"}:
        return None

    # Fallback inference when optional `category` is omitted
    if role in {"attack", "combo", "melee", "ranged", "shoot"}:
        return "attack"
    if role in {"skill", "special", "ability"}:
        return "skill"
    if any(
        kw in cl
        for kw in (
            "attack",
            "combo",
            "slash",
            "strike",
            "punch",
            "kick",
            "shoot",
            "fire",
            "snipe",
            "blast",
            "cleave",
            "stab",
            "swing",
            "thrust",
        )
    ):
        return "attack"
    if any(
        kw in cl
        for kw in (
            "skill",
            "special",
            "ult",
            "cast",
            "hack",
            "breach",
            "burst",
            "slam",
            "deploy",
            "overload",
            "counter",
        )
    ):
        return "skill"
    return None


def _extract_clip_source_actions(anim_def: Dict[str, Any]) -> Set[str]:
    """
    Extract action-source tokens for a clip. When `choreo_pose` is declared on the clip
    or frame, emit `choreo:<preset>` so distinct choreographed movesets on a shared neutral
    glTF base action (e.g. `Idle_Loop`) are recognized as distinct choreography while
    copy-pasted identical `choreo_pose` presets still collide cleanly.
    """
    actions: Set[str] = set()
    clip_choreo = str(anim_def.get("choreo_pose") or "").strip()
    if clip_choreo:
        actions.add(f"choreo:{clip_choreo}")

    frames = [fr for fr in (anim_def.get("frames") or []) if isinstance(fr, dict)]
    frame_choreos = {str(fr.get("choreo_pose") or "").strip() for fr in frames if str(fr.get("choreo_pose") or "").strip()}
    for fc in frame_choreos:
        actions.add(f"choreo:{fc}")

    if not actions:
        top_act = anim_def.get("source_action")
        if isinstance(top_act, str) and top_act.strip():
            actions.add(top_act.strip())
        for fr in frames:
            fa = fr.get("source_action")
            if isinstance(fa, str) and fa.strip():
                actions.add(fa.strip())
    return actions


def _extract_primary_idle_signature(anims: Dict[str, Dict[str, Any]]) -> str:
    idle_def = anims.get("idle")
    if not isinstance(idle_def, dict):
        return ""
    frames = [fr for fr in (idle_def.get("frames") or []) if isinstance(fr, dict)]
    gltf_act = str(idle_def.get("source_action") or "").strip()
    if not gltf_act and frames:
        gltf_act = str(frames[0].get("source_action") or "").strip()
    choreo = str(idle_def.get("choreo_pose") or "").strip()
    if not choreo and frames:
        choreo = str(frames[0].get("choreo_pose") or "").strip()
    if choreo and gltf_act:
        return f"{gltf_act}::{choreo}"
    if choreo:
        return f"choreo::{choreo}"
    return gltf_act


def _extract_primary_idle_joint_vector(anims: Dict[str, Dict[str, Any]]) -> Optional[Dict[str, float]]:
    idle_def = anims.get("idle")
    if not isinstance(idle_def, dict):
        return None
    sums: Dict[str, float] = {}
    counts: Dict[str, int] = {}
    for fr in idle_def.get("frames") or []:
        if not isinstance(fr, dict):
            continue
        ja = fr.get("joint_angles")
        if not isinstance(ja, dict):
            continue
        for k in PRIMARY_IDLE_JOINT_KEYS:
            val = ja.get(k)
            if isinstance(val, (int, float)):
                sums[k] = sums.get(k, 0.0) + float(val)
                counts[k] = counts.get(k, 0) + 1
    if len(counts) < 4:
        return None
    return {k: sums[k] / float(counts[k]) for k in counts}


def _load_manifest(item: ManifestInput, index: int) -> Tuple[str, Optional[Dict[str, Any]], Optional[str]]:
    if isinstance(item, dict):
        actor_id = str(item.get("name") or f"actor_{index}")
        return actor_id, item, None
    p = Path(item)
    actor_id = p.stem.replace("_atlas", "")
    if not p.is_file():
        return actor_id, None, f"CAST_MANIFEST_MISSING:{p}"
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except Exception as exc:
        return actor_id, None, f"CAST_MANIFEST_INVALID_JSON:{p} ({exc})"
    if not isinstance(data, dict):
        return actor_id, None, f"CAST_MANIFEST_INVALID_ROOT:{p}"
    actor_id = str(data.get("name") or actor_id)
    return actor_id, data, None


def evaluate_cast_moveset_diversity(
    atlas_paths: Sequence[ManifestInput],
    thresholds: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    `CAST-MOVESET-DIVERSITY-01`:
    Verifies per-character moveset repertoire depth and cast-wide role archetype &
    core animation-source diversity across `atlas_paths` (file paths or loaded dicts).
    """
    th = dict(DEFAULT_THRESHOLDS)
    if thresholds:
        th.update(thresholds)

    min_total_clips = int(th["min_total_clips"])
    min_idle_variants = int(th["min_idle_variants"])
    min_signature_actions = int(th["min_signature_actions"])
    max_overlap = float(th["max_cross_archetype_core_overlap"])
    div_ratio = float(th["archetype_diversity_ratio"])
    div_cap = int(th["archetype_diversity_cap"])
    idle_share_ratio = float(th["primary_idle_share_ratio"])
    min_idle_share_cap = int(th["min_primary_idle_share_cap"])
    explicit_max_shared_idle = th.get("max_chars_sharing_primary_idle_signature")
    min_idle_joint_l1 = float(th["min_primary_idle_joint_l1_deg"])

    violations: List[str] = []
    if not atlas_paths:
        return {
            "gate": GATE_ID,
            "passed": False,
            "violations": ["CAST_EMPTY_MANIFEST_LIST"],
            "metrics": {
                "cast_size": 0,
                "characters": {},
                "pairwise_overlaps": [],
            },
        }

    records: List[Dict[str, Any]] = []
    per_char_metrics: Dict[str, Any] = {}

    for idx, item in enumerate(atlas_paths):
        actor_id, meta, err = _load_manifest(item, idx)
        # Disambiguate duplicate actor names in metrics dictionary
        metric_key = actor_id
        suffix = 2
        while metric_key in per_char_metrics:
            metric_key = f"{actor_id}#{suffix}"
            suffix += 1

        if err is not None or meta is None:
            violations.append(err or f"CAST_MANIFEST_UNREADABLE:{actor_id}")
            per_char_metrics[metric_key] = {"loaded": False, "error": err}
            continue

        anims = _normalize_animations(meta.get("animations"))
        total_clips = len(anims)
        idle_clips = [cn for cn, ad in anims.items() if _is_idle_clip(cn, ad)]
        sig_clips = [cn for cn, ad in anims.items() if _is_signature_action_clip(cn, ad)]
        archetype = str(meta.get("motion_archetype") or "").strip()

        core_tokens: Set[Tuple[str, str]] = set()
        for cn, ad in anims.items():
            bucket = _classify_core_bucket(cn, ad)
            if bucket is None:
                continue
            for act_src in _extract_clip_source_actions(ad):
                core_tokens.add((bucket, act_src))

        char_violations: List[str] = []
        if not archetype:
            v = f"CAST_MISSING_MOTION_ARCHETYPE:{metric_key}"
            violations.append(v)
            char_violations.append(v)
        if total_clips < min_total_clips:
            v = f"CAST_SHALLOW_REPERTOIRE:{metric_key}:total_clips={total_clips} < {min_total_clips}"
            violations.append(v)
            char_violations.append(v)
        if len(idle_clips) < min_idle_variants:
            v = f"CAST_INSUFFICIENT_IDLE_VARIANTS:{metric_key}:idle_variants={len(idle_clips)} < {min_idle_variants}"
            violations.append(v)
            char_violations.append(v)
        if len(sig_clips) < min_signature_actions:
            v = (
                f"CAST_INSUFFICIENT_SIGNATURE_ACTIONS:{metric_key}:"
                f"signature_actions={len(sig_clips)} < {min_signature_actions}"
            )
            violations.append(v)
            char_violations.append(v)

        primary_idle_sig = _extract_primary_idle_signature(anims)
        primary_idle_joints = _extract_primary_idle_joint_vector(anims)

        rec = {
            "id": metric_key,
            "motion_archetype": archetype,
            "body_build": str(meta.get("body_build") or "").strip(),
            "primary_idle_signature": primary_idle_sig,
            "primary_idle_joints": primary_idle_joints,
            "total_clips": total_clips,
            "idle_variant_count": len(idle_clips),
            "signature_action_count": len(sig_clips),
            "core_tokens": core_tokens,
        }
        records.append(rec)
        per_char_metrics[metric_key] = {
            "loaded": True,
            "motion_archetype": archetype,
            "motion_archetype_label": meta.get("motion_archetype_label"),
            "body_build": rec["body_build"] or None,
            "primary_idle_signature": primary_idle_sig or None,
            "has_idle_joint_telemetry": primary_idle_joints is not None,
            "total_clips": total_clips,
            "idle_variant_count": len(idle_clips),
            "signature_action_count": len(sig_clips),
            "core_action_token_count": len(core_tokens),
            "passed": len(char_violations) == 0,
            "violations": char_violations,
        }

    n_loaded = len(records)
    unique_archetypes = sorted({r["motion_archetype"] for r in records if r["motion_archetype"]})
    req_unique_archetypes = 0
    if n_loaded >= 2:
        req_unique_archetypes = min(div_cap, max(2, int(math.ceil(n_loaded * div_ratio))))
        if len(unique_archetypes) < req_unique_archetypes:
            violations.append(
                f"CAST_LOW_ARCHETYPE_DIVERSITY:unique_archetypes={len(unique_archetypes)} "
                f"< required={req_unique_archetypes} (cast_size={n_loaded})"
            )

    pairwise_overlaps: List[Dict[str, Any]] = []
    max_observed_overlap = 0.0
    if n_loaded >= 2:
        for i in range(n_loaded):
            for j in range(i + 1, n_loaded):
                a = records[i]
                b = records[j]
                arch_a = a["motion_archetype"]
                arch_b = b["motion_archetype"]
                if not arch_a or not arch_b or arch_a == arch_b:
                    continue
                tok_a: Set[Tuple[str, str]] = a["core_tokens"]
                tok_b: Set[Tuple[str, str]] = b["core_tokens"]
                if not tok_a or not tok_b:
                    continue
                inter = tok_a & tok_b
                union = tok_a | tok_b
                # Sørensen-Dice overlap: directly measures shared fraction of core tokens
                dice_overlap = (2.0 * float(len(inter))) / float(len(tok_a) + len(tok_b))
                jaccard_overlap = float(len(inter)) / float(max(1, len(union)))
                max_observed_overlap = max(max_observed_overlap, dice_overlap)

                pair_entry = {
                    "pair": f"{a['id']}_vs_{b['id']}",
                    "archetypes": [arch_a, arch_b],
                    "overlap": round(dice_overlap, 4),
                    "jaccard_overlap": round(jaccard_overlap, 4),
                    "shared_token_count": len(inter),
                    "tokens_a": len(tok_a),
                    "tokens_b": len(tok_b),
                    "passed": dice_overlap <= max_overlap,
                }
                pairwise_overlaps.append(pair_entry)
                if dice_overlap > max_overlap:
                    violations.append(
                        f"CAST_COPYPASTED_MOVESET:{a['id']}({arch_a})_vs_{b['id']}({arch_b}):"
                        f"core_overlap={dice_overlap:.4f} > {max_overlap:.2f} "
                        f"(shared={len(inter)}/{min(len(tok_a), len(tok_b))})"
                    )

    # Primary idle signature reuse cap (self-calibrating: max(2, ceil(N * 0.15)), or explicit override)
    if explicit_max_shared_idle is not None:
        max_shared_primary_idle = int(explicit_max_shared_idle)
    else:
        max_shared_primary_idle = max(min_idle_share_cap, int(math.ceil(n_loaded * idle_share_ratio))) if n_loaded >= 2 else min_idle_share_cap

    idle_sig_groups: Dict[str, List[str]] = {}
    for r in records:
        sig = r["primary_idle_signature"]
        if sig:
            idle_sig_groups.setdefault(sig, []).append(r["id"])
    max_shared_sig_count = max((len(v) for v in idle_sig_groups.values()), default=0)
    if n_loaded >= 2 and max_shared_sig_count > max_shared_primary_idle:
        for sig, actors in sorted(idle_sig_groups.items()):
            if len(actors) > max_shared_primary_idle:
                violations.append(
                    f"CAST_REPEATED_PRIMARY_IDLE_SIGNATURE:signature={sig}:"
                    f"count={len(actors)} > {max_shared_primary_idle} (actors={','.join(actors)})"
                )

    # Pairwise 3D primary idle joint-angle L1 distance (when pose telemetry is present)
    pairwise_idle_joint_distances: List[Dict[str, Any]] = []
    min_observed_idle_l1: Optional[float] = None
    if n_loaded >= 2:
        for i in range(n_loaded):
            for j in range(i + 1, n_loaded):
                a = records[i]
                b = records[j]
                ja = a["primary_idle_joints"]
                jb = b["primary_idle_joints"]
                if not ja or not jb:
                    continue
                sig_a = a["primary_idle_signature"]
                sig_b = b["primary_idle_signature"]
                # Evaluate distinct primary idle poses (or distinct archetypes when signature omitted)
                if sig_a and sig_b and sig_a == sig_b:
                    continue
                common_k = [k for k in PRIMARY_IDLE_JOINT_KEYS if k in ja and k in jb]
                if len(common_k) < 4:
                    continue
                l1_deg = sum(abs(ja[k] - jb[k]) for k in common_k)
                min_observed_idle_l1 = l1_deg if min_observed_idle_l1 is None else min(min_observed_idle_l1, l1_deg)
                ok_l1 = l1_deg >= min_idle_joint_l1
                pairwise_idle_joint_distances.append({
                    "pair": f"{a['id']}_vs_{b['id']}",
                    "signatures": [sig_a, sig_b],
                    "joint_l1_deg": round(l1_deg, 2),
                    "passed": ok_l1,
                })
                if not ok_l1:
                    violations.append(
                        f"CAST_INDISTINCT_PRIMARY_IDLE_POSE:{a['id']}_vs_{b['id']}:"
                        f"joint_l1={l1_deg:.2f}deg < {min_idle_joint_l1:.1f}deg"
                    )

    return {
        "gate": GATE_ID,
        "passed": len(violations) == 0,
        "violations": violations,
        "metrics": {
            "cast_size": n_loaded,
            "unique_archetype_count": len(unique_archetypes),
            "required_unique_archetypes": req_unique_archetypes,
            "unique_archetypes": unique_archetypes,
            "max_cross_archetype_core_overlap": round(max_observed_overlap, 4),
            "max_chars_sharing_primary_idle_signature": max_shared_sig_count,
            "primary_idle_signature_groups": idle_sig_groups,
            "min_primary_idle_joint_l1_deg": round(min_observed_idle_l1, 2) if min_observed_idle_l1 is not None else None,
            "thresholds": {
                "min_total_clips": min_total_clips,
                "min_idle_variants": min_idle_variants,
                "min_signature_actions": min_signature_actions,
                "max_cross_archetype_core_overlap": max_overlap,
                "max_chars_sharing_primary_idle_signature": max_shared_primary_idle,
                "min_primary_idle_joint_l1_deg": min_idle_joint_l1,
            },
            "characters": per_char_metrics,
            "pairwise_overlaps": pairwise_overlaps,
            "pairwise_idle_joint_distances": pairwise_idle_joint_distances,
        },
    }


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        description="LUDUS-HARNESS v8.5 Cast Role-Identity Moveset Depth & Diversity Gate"
    )
    ap.add_argument(
        "--manifests",
        nargs="+",
        required=True,
        help="List of character primary *_atlas.json manifest paths",
    )
    ap.add_argument("--json-out", default="", help="Optional output path to save JSON gate report")
    ap.add_argument("--min-clips", type=int, default=DEFAULT_THRESHOLDS["min_total_clips"])
    ap.add_argument("--min-idles", type=int, default=DEFAULT_THRESHOLDS["min_idle_variants"])
    ap.add_argument("--min-signature", type=int, default=DEFAULT_THRESHOLDS["min_signature_actions"])
    ap.add_argument(
        "--max-overlap",
        type=float,
        default=DEFAULT_THRESHOLDS["max_cross_archetype_core_overlap"],
    )
    ap.add_argument(
        "--max-shared-primary-idle",
        type=int,
        default=None,
        help="Optional explicit cap on chars sharing primary idle signature (default: max(2, ceil(N * 0.15)))",
    )
    ap.add_argument(
        "--min-idle-joint-l1",
        type=float,
        default=DEFAULT_THRESHOLDS["min_primary_idle_joint_l1_deg"],
    )
    args = ap.parse_args(argv)

    thresholds = {
        "min_total_clips": args.min_clips,
        "min_idle_variants": args.min_idles,
        "min_signature_actions": args.min_signature,
        "max_cross_archetype_core_overlap": args.max_overlap,
        "max_chars_sharing_primary_idle_signature": args.max_shared_primary_idle,
        "min_primary_idle_joint_l1_deg": args.min_idle_joint_l1,
    }
    res = evaluate_cast_moveset_diversity(args.manifests, thresholds=thresholds)
    payload = json.dumps(res, indent=2, ensure_ascii=False)
    if args.json_out:
        out_p = Path(args.json_out)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(payload + "\n", encoding="utf-8")
    print(payload)
    return 0 if res["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
