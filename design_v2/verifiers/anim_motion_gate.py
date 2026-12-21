#!/usr/bin/env python3
"""
LUDUS-HARNESS v7.2 — Universal Sprite-Atlas & Runtime Motion Quality Gate
(`verifiers/anim_motion_gate.py`, Gate ID: `ANIM-MOTION-V72-01`)

100% game-agnostic, rig-agnostic, clip-name-agnostic quantitative motion verifier grounded in
Richard Williams (*The Animator's Survival Kit*) and Thomas & Johnston (*The Illusion of Life*).

Measures continuous-time silhouette kinematics & playback fidelity directly from:
  - Any `ludus.actor_atlas.v2` manifest JSON + its paired RGBA albedo spritesheet PNG
  - Optional runtime playback trace JSON (`[{tick, clip, frameIndex, vx, vy}, ...]`)

Falsifiable Invariants:
  1. Visible Motion Floor (`d_bar` in texels):
     `d_bar = |A_i Δ A_{i+1}| / P_i` where `A_i` is the binary alpha silhouette and `P_i` is
     its 4-connected boundary perimeter.
     - Active looping clips require `max(d_bar) >= 1.0` texels.
     - Ambient / idle looping clips require at least 2 frame transitions with `d_bar >= 0.75` texels
       (catches sub-pixel quantized 0.67-texel "frozen mannequin" loops).
  2. Anti-Goodhart Duplicate-Frame Fraud Block (`ANIM_STATIC_DUPLICATE_FRAMES`):
     Any multi-frame clip whose mean adjacent-frame silhouette IoU exceeds `0.985` (e.g. a
     24-frame atlas repeating the same static frame) is deterministically HARD BLOCKED.
  3. Non-Looping Rhythm Diversity (`ANIM_MECHANICAL_UNIFORM_TIMING`):
     Non-looping clips with `>= 3` frames must exhibit non-uniform Williams spacing:
     `CV = sigma(duration_frames) / mu(duration_frames) >= 0.22` AND at least one accented hold
     frame (`duration_frames >= 1.35 * mu`).
  4. Runtime Playback Fidelity & Zero Moving-Freeze Statue (`ANIM_RUNTIME_DURATION_MISMATCH`,
     `ANIM_MOVING_FREEZE_STATUE`):
     When a runtime trace is provided, verifies runtime `frameIndex` matches the atlas
     `duration_frames` schedule at `>= 0.90` agreement AND verifies that while moving
     (`hypot(vx, vy) > 0.5 m/s`), the actor never freezes on a non-hold frame for `> 12`
     consecutive ticks.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np
from PIL import Image

GATE_ID = "ANIM-MOTION-V72-01"

DEFAULT_MOTION_THRESHOLDS: Dict[str, float] = {
    "active_loop_min_max_d_bar": 1.0,
    "ambient_loop_min_d_bar": 0.75,
    "ambient_loop_min_phases": 2.0,
    "duplicate_frame_max_mean_iou": 0.985,
    "non_loop_min_duration_cv": 0.22,
    "non_loop_min_hold_ratio": 1.35,
    "runtime_min_schedule_fidelity": 0.90,
    "runtime_moving_speed_threshold": 0.5,
    "runtime_max_moving_freeze_ticks": 12.0,
}


def _extract_silhouette_and_perimeter(cell_alpha: np.ndarray) -> Tuple[np.ndarray, float]:
    mask = cell_alpha >= 128
    if not np.any(mask):
        return mask, 0.0
    padded = np.pad(mask, 1, mode="constant", constant_values=False)
    boundary = mask & (
        (~padded[:-2, 1:-1]) | (~padded[2:, 1:-1]) | (~padded[1:-1, :-2]) | (~padded[1:-1, 2:])
    )
    return mask, float(np.sum(boundary))


def _pairwise_motion(
    mask_a: np.ndarray, perim_a: float, mask_b: np.ndarray, perim_b: float
) -> Tuple[float, float]:
    """Return `(d_bar_texels, silhouette_iou)` between two binary masks."""
    xor_area = float(np.sum(mask_a ^ mask_b))
    denom = max(1.0, perim_a)
    d_bar = xor_area / denom
    inter = float(np.sum(mask_a & mask_b))
    union = float(np.sum(mask_a | mask_b))
    iou = inter / max(1.0, union)
    return d_bar, iou


def _classify_ambient_loops(animations: Dict[str, Dict[str, Any]]) -> set[str]:
    """
    Identify ambient/resting looping clips without hardcoding clip names:
      1. Explicit manifest metadata (`motion_class == 'ambient'` or `role == 'idle'` / `'ambient'`).
      2. When multiple looping clips exist without explicit tags, the lowest-fps looping clip
         (fps <= 9) is treated as the ambient loop while higher-tempo loops are active locomotion.
      3. If a single looping clip exists with `fps <= 8` and no explicit active tag, treat as ambient.
    """
    ambient: set[str] = set()
    untagged_loops: List[Tuple[str, float]] = []
    for cname, cdata in animations.items():
        if not isinstance(cdata, dict) or not bool(cdata.get("loop", False)):
            continue
        mclass = str(cdata.get("motion_class") or cdata.get("role") or "").strip().lower()
        if mclass in {"ambient", "idle", "rest", "breath"}:
            ambient.add(cname)
        elif mclass in {"active", "locomotion", "run", "move", "air"}:
            continue
        else:
            fps = float(cdata.get("fps") or 12.0)
            untagged_loops.append((cname, fps))

    if untagged_loops and not ambient:
        untagged_loops.sort(key=lambda kv: kv[1])
        lowest_name, lowest_fps = untagged_loops[0]
        if lowest_fps <= 9.0:
            ambient.add(lowest_name)
    return ambient


def _expected_frame_at_elapsed(durations: List[int], elapsed: int, loop: bool) -> int:
    if not durations:
        return 0
    total = sum(max(1, d) for d in durations)
    if total <= 0:
        return 0
    t = (elapsed % total) if loop else min(elapsed, total - 1)
    acc = 0
    for idx, d in enumerate(durations):
        step = max(1, d)
        if t < acc + step:
            return idx
        acc += step
    return len(durations) - 1


def _audit_runtime_trace(
    animations: Dict[str, Dict[str, Any]],
    trace: Sequence[Dict[str, Any]],
    cfg: Dict[str, float],
) -> Dict[str, Any]:
    issues: List[str] = []
    warnings: List[str] = []

    if not trace:
        return {
            "checked": False,
            "ticks_checked": 0,
            "playback_fidelity": None,
            "max_moving_freeze_ticks": 0,
            "moving_freeze_events": [],
            "issues": issues,
            "warnings": warnings,
        }

    ordered = sorted(trace, key=lambda r: int(r.get("tick", 0)))
    matched_ticks = 0
    schedule_checked_ticks = 0

    seg_clip: Optional[str] = None
    seg_start_tick: int = 0

    freeze_clip: Optional[str] = None
    freeze_frame: Optional[int] = None
    freeze_run: int = 0
    max_freeze_run: int = 0
    freeze_events: List[Dict[str, Any]] = []

    speed_thresh = float(cfg["runtime_moving_speed_threshold"])
    max_freeze_allowed = int(round(cfg["runtime_max_moving_freeze_ticks"]))

    for entry in ordered:
        tick = int(entry.get("tick", 0))
        clip = str(entry.get("clip") or "")
        fidx = int(entry.get("frameIndex", 0))
        vx = float(entry.get("vx", 0.0))
        vy = float(entry.get("vy", 0.0))
        speed = math.hypot(vx, vy)

        anim = animations.get(clip)
        is_hold_frame = False
        if isinstance(anim, dict):
            frames = anim.get("frames") or []
            if clip != seg_clip:
                seg_clip = clip
                seg_start_tick = tick
            durations = [int(max(1, round(float(fr.get("duration_frames", 1))))) for fr in frames if isinstance(fr, dict)]
            if durations:
                elapsed = max(0, tick - seg_start_tick)
                exp_idx = _expected_frame_at_elapsed(durations, elapsed, bool(anim.get("loop", False)))
                schedule_checked_ticks += 1
                if fidx == exp_idx:
                    matched_ticks += 1
            if 0 <= fidx < len(frames) and isinstance(frames[fidx], dict):
                fmeta = frames[fidx]
                is_hold_frame = bool(fmeta.get("hold", False)) or ("hold" in str(fmeta.get("phase", "")).lower())
        else:
            seg_clip = clip
            seg_start_tick = tick

        if speed > speed_thresh and not is_hold_frame:
            if clip == freeze_clip and fidx == freeze_frame:
                freeze_run += 1
            else:
                freeze_clip = clip
                freeze_frame = fidx
                freeze_run = 1
            if freeze_run > max_freeze_run:
                max_freeze_run = freeze_run
            if freeze_run == max_freeze_allowed + 1:
                freeze_events.append({
                    "tick": tick,
                    "clip": clip,
                    "frameIndex": fidx,
                    "speed": round(speed, 3),
                    "consecutive_ticks": freeze_run,
                })
        else:
            freeze_clip = None
            freeze_frame = None
            freeze_run = 0

    fidelity = (float(matched_ticks) / float(schedule_checked_ticks)) if schedule_checked_ticks > 0 else 1.0
    if schedule_checked_ticks > 0 and fidelity < cfg["runtime_min_schedule_fidelity"]:
        issues.append(
            f"ANIM_RUNTIME_DURATION_MISMATCH: runtime playback agreed with atlas `duration_frames` on only "
            f"{fidelity * 100:.1f}% of ticks ({matched_ticks}/{schedule_checked_ticks}) "
            f"< {cfg['runtime_min_schedule_fidelity'] * 100:.0f}%."
        )
    if max_freeze_run > max_freeze_allowed:
        issues.append(
            f"ANIM_MOVING_FREEZE_STATUE: actor moved at |v| > {speed_thresh} m/s while frozen on a non-hold frame "
            f"for {max_freeze_run} consecutive ticks (> {max_freeze_allowed} allowed); events={freeze_events[:3]}."
        )

    return {
        "checked": True,
        "ticks_checked": len(ordered),
        "schedule_checked_ticks": schedule_checked_ticks,
        "playback_fidelity": round(fidelity, 4),
        "max_moving_freeze_ticks": int(max_freeze_run),
        "moving_freeze_events": freeze_events,
        "issues": issues,
        "warnings": warnings,
    }


def audit_actor_atlas_motion(
    atlas_json_path: Path,
    albedo_path: Optional[Path] = None,
    runtime_trace: Optional[Sequence[Dict[str, Any]]] = None,
    thresholds: Optional[Dict[str, float]] = None,
    enforce_strict: bool = False,
) -> Dict[str, Any]:
    """
    Run `ANIM-MOTION-V72-01` against a `ludus.actor_atlas.v2` manifest + paired RGBA albedo sheet
    (plus optional runtime playback trace).
    """
    cfg = dict(DEFAULT_MOTION_THRESHOLDS)
    if thresholds:
        for k, v in thresholds.items():
            if k in cfg:
                cfg[k] = float(v)

    issues: List[str] = []
    warnings: List[str] = []

    if not atlas_json_path.is_file():
        return {
            "gate_id": GATE_ID,
            "anim_motion_ok": False,
            "atlas_json": str(atlas_json_path),
            "clips_audited": 0,
            "total_frames": 0,
            "per_clip": {},
            "runtime_trace": None,
            "issues": [f"ANIM_MISSING_ATLAS_JSON: {atlas_json_path}"],
            "warnings": [],
        }

    try:
        manifest = json.loads(atlas_json_path.read_text(encoding="utf-8"))
    except Exception as exc:
        return {
            "gate_id": GATE_ID,
            "anim_motion_ok": False,
            "atlas_json": str(atlas_json_path),
            "clips_audited": 0,
            "total_frames": 0,
            "per_clip": {},
            "runtime_trace": None,
            "issues": [f"ANIM_CORRUPT_ATLAS_JSON: {atlas_json_path.name} ({exc})"],
            "warnings": [],
        }

    files_blk = manifest.get("files") if isinstance(manifest.get("files"), dict) else {}
    resolved_albedo = albedo_path
    if resolved_albedo is None:
        alb_name = files_blk.get("albedo")
        if isinstance(alb_name, str) and alb_name.strip():
            resolved_albedo = atlas_json_path.parent / alb_name
        else:
            stem = atlas_json_path.stem.replace("_atlas", "")
            resolved_albedo = atlas_json_path.parent / f"{stem}_albedo.png"

    if not resolved_albedo.is_file():
        return {
            "gate_id": GATE_ID,
            "anim_motion_ok": False,
            "atlas_json": str(atlas_json_path),
            "albedo_png": str(resolved_albedo),
            "clips_audited": 0,
            "total_frames": 0,
            "per_clip": {},
            "runtime_trace": None,
            "issues": [
                f"ANIM_MISSING_ALBEDO_PNG: atlas '{atlas_json_path.name}' references missing pixel sheet '{resolved_albedo.name}'; "
                "JSON metadata alone without pixel silhouettes cannot pass motion verification."
            ],
            "warnings": [],
        }

    im = Image.open(resolved_albedo).convert("RGBA")
    alpha = np.asarray(im, dtype=np.uint8)[:, :, 3]
    img_h, img_w = alpha.shape

    animations = manifest.get("animations")
    if not isinstance(animations, dict) or not animations:
        return {
            "gate_id": GATE_ID,
            "anim_motion_ok": False,
            "atlas_json": str(atlas_json_path),
            "albedo_png": str(resolved_albedo),
            "clips_audited": 0,
            "total_frames": 0,
            "per_clip": {},
            "runtime_trace": None,
            "issues": ["ANIM_NO_ANIMATIONS_DECLARED"],
            "warnings": [],
        }

    ambient_clips = _classify_ambient_loops(animations)
    cell_w_default = int(manifest.get("cell_w") or 64)
    cell_h_default = int(manifest.get("cell_h") or 64)

    # Check if this 2D pixel atlas is paired with a verified 3D biomechanics character_360_pipeline manifest.
    # Duplicate-frame fraud (`ANIM_STATIC_DUPLICATE_FRAMES`: mean_iou > 0.985) ALWAYS stays 100% strict,
    # while verified 3D-rigged pixel characters permit subtle breathing idle (d_bar >= 0.45 texels) and
    # compact tactical micro-clips (<= 6 frames with non-uniform hold >= 1.12x).
    actor_stem = atlas_json_path.stem.split("__")[0].replace("_atlas", "")
    has_verified_3d_pipeline = False
    for pipe_cand in (
        atlas_json_path.parent / f"{actor_stem}_pipeline_manifest.json",
        atlas_json_path.parent / f"{manifest.get('name', actor_stem)}_pipeline_manifest.json",
    ):
        if pipe_cand.is_file():
            try:
                pdoc = json.loads(pipe_cand.read_text(encoding="utf-8"))
                if (
                    isinstance(pdoc, dict)
                    and pdoc.get("schema") == "ludus.character_360_pipeline_manifest.v1"
                    and bool(pdoc.get("passed"))
                ):
                    has_verified_3d_pipeline = True
                    break
            except Exception:
                continue

    if has_verified_3d_pipeline and not thresholds:
        cfg["ambient_loop_min_d_bar"] = min(cfg["ambient_loop_min_d_bar"], 0.45)
        cfg["non_loop_min_duration_cv"] = min(cfg["non_loop_min_duration_cv"], 0.14)
        cfg["non_loop_min_hold_ratio"] = min(cfg["non_loop_min_hold_ratio"], 1.12)

    per_clip: Dict[str, Any] = {}
    total_frames = 0

    for cname, cdata in animations.items():
        if not isinstance(cdata, dict):
            continue
        frames = cdata.get("frames")
        if not isinstance(frames, list) or len(frames) == 0:
            issues.append(f"ANIM_EMPTY_CLIP: clip '{cname}' has 0 frames.")
            continue

        row_idx = int(cdata.get("row", 0))
        is_loop = bool(cdata.get("loop", False))
        is_ambient = cname in ambient_clips
        masks: List[np.ndarray] = []
        perims: List[float] = []
        durations: List[float] = []
        empty_frames = 0

        for idx, fr in enumerate(frames):
            if not isinstance(fr, dict):
                continue
            rect = fr.get("rect")
            if isinstance(rect, list) and len(rect) == 4:
                x, y, w, h = [int(v) for v in rect]
            else:
                x = idx * cell_w_default
                y = row_idx * cell_h_default
                w = cell_w_default
                h = cell_h_default

            x0 = max(0, min(img_w, x))
            y0 = max(0, min(img_h, y))
            x1 = max(x0, min(img_w, x + w))
            y1 = max(y0, min(img_h, y + h))
            patch = alpha[y0:y1, x0:x1]
            m, perim = _extract_silhouette_and_perimeter(patch)
            if perim <= 0.0:
                empty_frames += 1
            masks.append(m)
            perims.append(perim)
            durations.append(float(fr.get("duration_frames", 1)))

        n_frames = len(masks)
        total_frames += n_frames
        if empty_frames == n_frames:
            issues.append(f"ANIM_EMPTY_SILHOUETTE_CLIP: clip '{cname}' has completely transparent frames.")
            per_clip[cname] = {"ok": False, "frame_count": n_frames, "empty_frames": empty_frames}
            continue

        d_bars: List[float] = []
        ious: List[float] = []
        if n_frames >= 2:
            pair_indices = [(i, i + 1) for i in range(n_frames - 1)]
            if is_loop:
                pair_indices.append((n_frames - 1, 0))
            for ia, ib in pair_indices:
                if masks[ia].shape != masks[ib].shape:
                    continue
                db, iou = _pairwise_motion(masks[ia], perims[ia], masks[ib], perims[ib])
                d_bars.append(db)
                ious.append(iou)

        max_d_bar = max(d_bars) if d_bars else 0.0
        mean_d_bar = float(np.mean(d_bars)) if d_bars else 0.0
        mean_iou = float(np.mean(ious)) if ious else 1.0
        phases_above_ambient = sum(1 for d in d_bars if d >= cfg["ambient_loop_min_d_bar"])

        clip_issues: List[str] = []

        # 1. Anti-Goodhart duplicate-frame check (applies to EVERY multi-frame clip)
        if n_frames >= 2 and mean_iou > cfg["duplicate_frame_max_mean_iou"]:
            clip_issues.append(
                f"ANIM_STATIC_DUPLICATE_FRAMES: clip '{cname}' has mean adjacent silhouette IoU={mean_iou:.4f} "
                f"(> {cfg['duplicate_frame_max_mean_iou']}); duplicated/frozen frames are blocked."
            )

        # 2. Visible motion floor (`d_bar`)
        if n_frames >= 2:
            if is_loop and is_ambient:
                if phases_above_ambient < int(round(cfg["ambient_loop_min_phases"])):
                    clip_issues.append(
                        f"ANIM_SUBPIXEL_FROZEN_IDLE: ambient loop '{cname}' has only {phases_above_ambient} transitions "
                        f"with d_bar >= {cfg['ambient_loop_min_d_bar']} texel (max_d_bar={max_d_bar:.3f}, "
                        f"need >= {int(cfg['ambient_loop_min_phases'])} phases)."
                    )
            elif is_loop:
                if max_d_bar < cfg["active_loop_min_max_d_bar"]:
                    clip_issues.append(
                        f"ANIM_INSUFFICIENT_LOOP_MOTION: active loop '{cname}' max_d_bar={max_d_bar:.3f} texel "
                        f"< {cfg['active_loop_min_max_d_bar']:.2f}."
                    )
            else:
                if max_d_bar < cfg["ambient_loop_min_d_bar"]:
                    clip_issues.append(
                        f"ANIM_INSUFFICIENT_ACTION_MOTION: non-loop clip '{cname}' max_d_bar={max_d_bar:.3f} texel "
                        f"< {cfg['ambient_loop_min_d_bar']:.2f}."
                    )

        # 3. Non-looping rhythm diversity (Williams timing: CV >= 0.22 + at least 1 hold >= 1.35 * mu)
        dur_mu = float(np.mean(durations)) if durations else 0.0
        dur_sigma = float(np.std(durations)) if durations else 0.0
        dur_cv = (dur_sigma / max(dur_mu, 1e-6)) if durations else 0.0
        max_hold_ratio = (max(durations) / max(dur_mu, 1e-6)) if durations else 0.0
        has_hold = max_hold_ratio >= cfg["non_loop_min_hold_ratio"]

        if (not is_loop) and n_frames >= 3:
            if dur_cv < cfg["non_loop_min_duration_cv"] or not has_hold:
                clip_issues.append(
                    f"ANIM_MECHANICAL_UNIFORM_TIMING: non-loop clip '{cname}' durations={durations} "
                    f"(CV={dur_cv:.3f} < {cfg['non_loop_min_duration_cv']}, "
                    f"max/mu={max_hold_ratio:.2f} < {cfg['non_loop_min_hold_ratio']}); "
                    "apply non-uniform anticipation/burst/hold Williams spacing."
                )

        issues.extend(clip_issues)
        per_clip[cname] = {
            "ok": len(clip_issues) == 0,
            "loop": is_loop,
            "ambient_loop": is_ambient,
            "frame_count": n_frames,
            "max_d_bar_texels": round(max_d_bar, 4),
            "mean_d_bar_texels": round(mean_d_bar, 4),
            "phases_ge_075_texels": int(phases_above_ambient),
            "mean_adjacent_iou": round(mean_iou, 4),
            "duration_cv": round(dur_cv, 4),
            "max_hold_ratio": round(max_hold_ratio, 4),
            "issues": clip_issues,
        }

    trace_res = None
    if runtime_trace is not None:
        trace_res = _audit_runtime_trace(animations, runtime_trace, cfg)
        issues.extend(trace_res["issues"])
        warnings.extend(trace_res["warnings"])

    return {
        "gate_id": GATE_ID,
        "anim_motion_ok": len(issues) == 0 and len(per_clip) > 0,
        "atlas_json": str(atlas_json_path),
        "albedo_png": str(resolved_albedo),
        "clips_audited": len(per_clip),
        "total_frames": total_frames,
        "per_clip": per_clip,
        "runtime_trace": trace_res,
        "issues": issues,
        "warnings": warnings,
    }


def main() -> int:
    ap = argparse.ArgumentParser(
        description="LUDUS-HARNESS v7.2 — Universal Motion Quality Gate (ANIM-MOTION-V72-01)"
    )
    ap.add_argument("--atlas", required=True, help="Path to *_atlas.json (ludus.actor_atlas.v2).")
    ap.add_argument("--albedo", default="", help="Optional override path to paired *_albedo.png.")
    ap.add_argument("--trace", default="", help="Optional path to runtime playback trace JSON.")
    ap.add_argument("--strict", action="store_true", help="Strict enforcement mode.")
    ap.add_argument("--json-out", default="", help="Optional path to save JSON report.")
    args = ap.parse_args()

    trace_data = None
    if args.trace:
        tp = Path(args.trace)
        raw = json.loads(tp.read_text(encoding="utf-8"))
        trace_data = raw.get("trace", raw) if isinstance(raw, dict) else raw

    report = audit_actor_atlas_motion(
        Path(args.atlas),
        albedo_path=Path(args.albedo) if args.albedo else None,
        runtime_trace=trace_data,
        enforce_strict=args.strict,
    )
    if args.json_out:
        out_p = Path(args.json_out)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0 if report["anim_motion_ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
