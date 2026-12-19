"""Multi-frame sprite animation forensics: adjacent-frame L1 pixel diff and alpha silhouette XOR verification."""

from __future__ import annotations

import json
import math
import re
from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np
from PIL import Image

from .constants_and_color import ACTION_MULTI_FRAME_GENRES, _load_genre_art_cfg


def _compute_adjacent_frame_motion_pairs(frames_rgba: List[np.ndarray]) -> Dict[str, Any]:
    """
    Compute real L1 pixel diff and Alpha silhouette XOR across consecutive animation frames.
    Blocks the P1-03 "copy same static image 4 times" bypass!
    """
    if len(frames_rgba) < 2:
        return {"pair_count": 0, "distinct_motion_pairs": 0, "pair_diffs": []}

    # Standardize all frames to the first frame's dimensions
    th, tw = frames_rgba[0].shape[:2]
    normed: List[np.ndarray] = []
    for fr in frames_rgba:
        if fr.shape[:2] != (th, tw):
            im = Image.fromarray(fr.astype(np.uint8), mode="RGBA").resize((tw, th), Image.Resampling.BILINEAR)
            normed.append(np.array(im).astype(np.float32))
        else:
            normed.append(fr.astype(np.float32))

    distinct_pairs = 0
    pair_diffs: List[Dict[str, float]] = []
    for i in range(len(normed) - 1):
        a = normed[i]
        b = normed[i + 1]
        a_fg = a[:, :, 3] > 64.0
        b_fg = b[:, :, 3] > 64.0
        union = a_fg | b_fg
        union_px = int(np.sum(union))
        if union_px > 0:
            mean_abs_diff = float(np.mean(np.abs(a[:, :, :3][union] - b[:, :, :3][union])))
            alpha_xor_ratio = float(np.sum(a_fg ^ b_fg)) / float(union_px)
        else:
            mean_abs_diff = float(np.mean(np.abs(a[:, :, :3] - b[:, :, :3])))
            alpha_xor_ratio = 0.0
        moved = bool(mean_abs_diff >= 3.5 or alpha_xor_ratio >= 0.04)
        if moved:
            distinct_pairs += 1
        pair_diffs.append({
            "pair": f"{i}->{i+1}",
            "mean_abs_diff": round(mean_abs_diff, 3),
            "alpha_xor_ratio": round(alpha_xor_ratio, 4),
            "distinct": moved,
        })

    return {
        "pair_count": len(pair_diffs),
        "distinct_motion_pairs": distinct_pairs,
        "pair_diffs": pair_diffs,
    }


def audit_multi_frame_animation_assets(
    project_root: Optional[Path],
    source_files: List[Path],
    genre: str = "platformer_action",
    historical_report: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    `ART-V42-03`: Anti-Static Single-Frame & Identical-Copy Puppet Gate (P1-03).
    Requires `>= min_run_frames` distinct animation frames WITH real adjacent pixel L1 diff >= 3.5
    or Alpha silhouette XOR >= 4% (`>= min_run_frames - 1` moving pairs).
    Supports `animation_frame_plan`, `grid_cols x grid_rows` (`2x2` atlases), and extended prefixes.
    """
    gcfg = _load_genre_art_cfg(genre)
    min_frames = int(gcfg.get("min_run_animation_frames", 4 if genre in ACTION_MULTI_FRAME_GENRES else 0))
    if min_frames <= 0:
        return {
            "multi_frame_ok": True,
            "applicable": False,
            "genre": genre,
            "hero_run_frames_detected": 0,
            "distinct_motion_pairs": 0,
            "issues": [],
        }

    baked_dir = (project_root / "baked_assets") if (project_root and (project_root / "baked_assets").is_dir()) else None
    sprite_names: List[str] = []
    if baked_dir:
        sprite_names = sorted(p.name for p in baked_dir.glob("*.png") if not p.stem.endswith("_n"))
    elif historical_report:
        forensics = historical_report.get("sprite_multimodal_forensics") or {}
        audited = forensics.get("audited_sprites") or {}
        if isinstance(audited, dict):
            sprite_names = sorted(str(k) for k in audited.keys())

    run_slice_re = re.compile(
        r"^(?:hero|heroine|player|ship|craft|avatar|knight)_(?:run|walk|move|fly|thrust|stride)[_-]?(?:f|frame)?\d+\.png$",
        re.IGNORECASE,
    )
    single_run_re = re.compile(
        r"^(?:hero|heroine|player|ship|craft|avatar|knight)_(?:run|walk|move|fly|thrust|stride)\.png$",
        re.IGNORECASE,
    )

    run_slice_files = sorted(n for n in sprite_names if run_slice_re.match(n))
    single_run_file = sorted(n for n in sprite_names if single_run_re.match(n))

    detected_frames = 0
    detection_source = "none"
    motion_stats: Dict[str, Any] = {"pair_count": 0, "distinct_motion_pairs": 0, "pair_diffs": []}

    # 1. Multi-file slices WITH real pixel-diff verification
    if len(run_slice_files) >= min_frames:
        detected_frames = len(run_slice_files)
        detection_source = "multi_file_slices"
        if baked_dir:
            loaded_frames: List[np.ndarray] = []
            for n in run_slice_files:
                with Image.open(baked_dir / n) as _im:
                    loaded_frames.append(np.array(_im.convert("RGBA")))
            motion_stats = _compute_adjacent_frame_motion_pairs(loaded_frames)
    elif len(run_slice_files) > 0:
        detected_frames = len(run_slice_files)
        detection_source = "multi_file_slices_insufficient"

    # 2. Metadata / grid spritesheet (`spritesheet_meta.json`, `animation_manifest.json`, `ART_BIBLE.json` including `animation_frame_plan`!)
    if detected_frames < min_frames and project_root and project_root.is_dir():
        meta_candidates = [
            project_root / "baked_assets" / "spritesheet_meta.json",
            project_root / "baked_assets" / "animation_manifest.json",
            project_root / "tracks" / "wave2_art_foundry" / "ART_BIBLE.json",
            project_root / "ART_BIBLE.json",
        ]
        for mp in meta_candidates:
            if not mp.is_file():
                continue
            try:
                md = json.loads(mp.read_text(encoding="utf-8"))
                anims = (
                    md.get("animations")
                    or md.get("spritesheets")
                    or md.get("sheets")
                    or md.get("animation_frame_plan")
                    or {}
                )
                run_entry = (
                    anims.get("hero_run")
                    or anims.get("run")
                    or anims.get("hero_walk")
                    or anims.get("player_run")
                    or anims.get("ship_thrust")
                    or anims.get("avatar_move")
                )
                if isinstance(run_entry, dict):
                    fc = int(run_entry.get("frames") or run_entry.get("frame_count") or 0)
                    cols = int(run_entry.get("grid_cols") or run_entry.get("cols") or 0)
                    rows = int(run_entry.get("grid_rows") or run_entry.get("rows") or 0)
                    if cols > 0 and rows > 0 and fc == 0:
                        fc = cols * rows
                    sheet_file = run_entry.get("file") or run_entry.get("sheet")
                    if fc >= min_frames and sheet_file and baked_dir and (baked_dir / str(sheet_file)).is_file():
                        with Image.open(baked_dir / str(sheet_file)) as _sim:
                            sim_w, sim_h = _sim.width, _sim.height
                            sarr = np.array(_sim.convert("RGBA"))
                        if cols > 0 and rows > 0:
                            eff_cols, eff_rows = cols, rows
                        else:
                            aspect = sim_w / float(max(1, sim_h))
                            if aspect >= 2.2:
                                eff_cols, eff_rows = fc, 1
                            else:
                                # Auto-infer square grid e.g. 2x2 for 4 frames
                                eff_cols = int(math.ceil(math.sqrt(fc)))
                                eff_rows = int(math.ceil(fc / float(eff_cols)))
                        cw = sim_w // max(1, eff_cols)
                        ch = sim_h // max(1, eff_rows)
                        if cw >= 16 and ch >= 16:
                            sub_frames: List[np.ndarray] = []
                            for r_i in range(eff_rows):
                                for c_i in range(eff_cols):
                                    if len(sub_frames) >= fc:
                                        break
                                    sub_frames.append(sarr[r_i * ch : (r_i + 1) * ch, c_i * cw : (c_i + 1) * cw])
                            detected_frames = len(sub_frames)
                            detection_source = f"verified_atlas:{sheet_file}({eff_cols}x{eff_rows}={detected_frames}f)"
                            motion_stats = _compute_adjacent_frame_motion_pairs(sub_frames)
                            break
            except Exception:
                pass

    # 3. Direct wide strip inspection (horizontal multi-frame strip with pixel-diff verification)
    if detected_frames < min_frames and baked_dir and single_run_file:
        p = baked_dir / single_run_file[0]
        if p.is_file():
            with Image.open(p) as _sim:
                sim_w, sim_h = _sim.width, _sim.height
                aspect = sim_w / float(max(1, sim_h))
                sarr = np.array(_sim.convert("RGBA")) if aspect >= 3.2 else None
            if aspect >= 3.2 and sarr is not None:
                est_frames = int(round(aspect))
                if est_frames >= min_frames:
                    cw = sim_w // est_frames
                    sub_frames = [sarr[:, i * cw : (i + 1) * cw] for i in range(est_frames)]
                    detected_frames = est_frames
                    detection_source = f"wide_strip_geometry:{p.name}(aspect={aspect:.2f})"
                    motion_stats = _compute_adjacent_frame_motion_pairs(sub_frames)

    # 4. Source code fallback only when no baked_dir and no historical sprite list contradict it
    if detected_frames < min_frames and not sprite_names and source_files:
        combined = "\n".join(p.read_text(encoding="utf-8", errors="ignore") for p in source_files if p.is_file())
        m = re.search(
            r"(?:hero_?run|runFrames|run_frames|shipThrustFrames)\s*[:=]\s*\[([^\]]{12,500})\]",
            combined,
            re.IGNORECASE,
        )
        if m:
            items = [x.strip() for x in m.group(1).split(",") if x.strip()]
            if len(items) >= min_frames:
                detected_frames = len(items)
                detection_source = "source_frame_array"

    issues: List[str] = []
    if detected_frames < min_frames:
        if single_run_file:
            issues.append(
                f"STATIC_SINGLE_FRAME_PUPPET_DETECTED: Found only single static sprite {single_run_file} "
                f"(hero_run_frames={detected_frames} < {min_frames} required for {genre}); slice >= {min_frames} distinct frames."
            )
        else:
            issues.append(
                f"INSUFFICIENT_HERO_RUN_ANIMATION_FRAMES: hero_run_frames={detected_frames} (< {min_frames} required for {genre})."
            )
    elif motion_stats["pair_count"] > 0:
        req_pairs = max(1, min_frames - 1)
        if motion_stats["distinct_motion_pairs"] < req_pairs:
            issues.append(
                f"DUPLICATE_STATIC_ANIMATION_FRAMES_BYPASS_DETECTED: Found {detected_frames} files/cells but only "
                f"{motion_stats['distinct_motion_pairs']}/{motion_stats['pair_count']} adjacent pairs exhibit real pose change "
                f"(require >= {req_pairs} pairs with L1 diff >= 3.5 or alpha XOR >= 4%)."
            )

    return {
        "multi_frame_ok": len(issues) == 0,
        "applicable": True,
        "genre": genre,
        "hero_run_frames_detected": detected_frames,
        "detection_source": detection_source,
        "run_slice_files": run_slice_files,
        "single_static_run_files": single_run_file,
        "distinct_motion_pairs": motion_stats["distinct_motion_pairs"],
        "frame_motion_diff": motion_stats,
        "issues": issues,
    }
