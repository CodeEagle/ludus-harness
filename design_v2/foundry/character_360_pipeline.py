#!/usr/bin/env python3
"""
LUDUS-HARNESS v8.3 — Universal 5-Stage 360° Character Production & Verification Pipeline
(`foundry/character_360_pipeline.py`)

100% game-agnostic, genre-agnostic, character-name-agnostic orchestration CLI and Python
module adhering strictly to AGENTS.md Iron Rule 1 (Zero Game-Specific Hacks).

Codifies the 5-stage character production SOP driven purely by any `*.character.json` spec:
  Stage 1: Reference Sheets Audit (`audit_reference_sheets`)
           Validates optional `reference_sheets` (turnaround / outfits) dimensions,
           4-column visual content distribution, and SHA-256 provenance hashes.
  Stage 2: Multi-Channel Sprite Atlas Bake (`run_blender_sprite_bake`)
           Invokes `blender_pixel_sprite_renderer.py` to bake albedo/normal/emission/ORM
           atlases + JSON manifests for single-outfit or multi-outfit specs.
  Stage 3: 360° Studio Turntable & 8-View Turnaround Render (`run_blender_turntable_360`)
           Invokes `blender_turntable_video_renderer.py` to generate the 8-angle turnaround
           contact sheet PNG and 1280x720 H.264 360° showcase MP4.
  Stage 4: Turntable Output Audit (`audit_turntable_outputs`)
           Validates `<actor>_360_turnaround_8view.png` resolution/non-blank content and
           `<actor>_360_turntable.mp4` file integrity (`>= 16384` bytes).
  Stage 5: Automated Craft & Multi-Outfit Wardrobe Gates (`verify_character_outputs`)
           Runs `character_craft_and_raster_gate.py` (G-1..G-4, plus G-6 when joint angles
           are present) on every baked outfit atlas, and `actor_wardrobe_gate.py`
           (`ACTOR-WARDROBE-SWITCH-01`) whenever multiple outfits are present.

Writes `<out_dir>/<actor_id>_pipeline_manifest.json` summarizing provenance and gate verdicts.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union

import numpy as np
from PIL import Image

FOUNDRY_DIR = Path(__file__).resolve().parent
DESIGN_V2_DIR = FOUNDRY_DIR.parent
VERIFIERS_DIR = DESIGN_V2_DIR / "verifiers"
if str(VERIFIERS_DIR) not in sys.path:
    sys.path.insert(0, str(VERIFIERS_DIR))

from actor_wardrobe_gate import evaluate_wardrobe_from_atlas_json
from character_craft_and_raster_gate import (
    SUBGATE_G1,
    SUBGATE_G2,
    SUBGATE_G3,
    SUBGATE_G4,
    SUBGATE_G6_GAIT_SANITY,
    _atlas_has_joint_angles,
    evaluate_anatomical_gait_sanity,
    evaluate_focal_dominance,
    evaluate_ground_contact_and_stride,
    evaluate_phase_silhouette_sync,
    evaluate_pixel_cluster_integrity,
)

PIPELINE_SCHEMA = "ludus.character_360_pipeline_manifest.v1"

MIN_REF_SHEET_WIDTH = 512
MIN_REF_SHEET_HEIGHT = 256
MIN_REF_COLUMN_STD = 8.0
MIN_REF_ACTIVE_COLUMNS = 3

MIN_TURNTABLE_SHEET_WIDTH = 800
MIN_TURNTABLE_SHEET_STD = 8.0
MIN_TURNTABLE_VIDEO_BYTES = 16384


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _resolve_actor_id(spec: Dict[str, Any], spec_path: Optional[Path] = None) -> str:
    raw = str(spec.get("name") or "").strip()
    if raw:
        return raw
    if spec_path is not None:
        return spec_path.stem.split(".")[0]
    return "actor"


def _find_blender_executable(blender_bin: Optional[str] = None) -> str:
    if blender_bin:
        cand = Path(blender_bin)
        if cand.is_file():
            return str(cand)
        resolved = shutil.which(blender_bin)
        if resolved:
            return resolved
        raise FileNotFoundError(f"Specified Blender executable not found: {blender_bin}")
    env_bin = os.environ.get("BLENDER_BIN")
    if env_bin and Path(env_bin).is_file():
        return env_bin
    on_path = shutil.which("blender")
    if on_path:
        return on_path
    for path_cand in (
        "/opt/homebrew/bin/blender",
        "/usr/local/bin/blender",
        "/Applications/Blender.app/Contents/MacOS/Blender",
    ):
        try:
            if Path(path_cand).is_file():
                return path_cand
        except OSError:
            continue
    raise FileNotFoundError("Blender executable not found on PATH or standard install locations.")


def _find_primary_manifest(actor_id: str, out_dir: Path) -> Optional[Path]:
    for name in (f"{actor_id}_atlas.json", f"{actor_id}_wardrobe.json", f"{actor_id}.json"):
        cand = out_dir / name
        if cand.is_file():
            return cand
    return None


# ---------------------------------------------------------------------------
# Stage 1: Reference Sheets Audit
# ---------------------------------------------------------------------------
def audit_reference_sheets(spec: Dict[str, Any], spec_dir: Union[Path, str]) -> Dict[str, Any]:
    """
    Validate optional `spec["reference_sheets"]` entries (`turnaround`, `outfits`, etc.).
    For each declared image path (resolved relative to `spec_dir`):
      - verifies file exists and opens cleanly via Pillow RGB;
      - checks `width >= 512` and `height >= 256`;
      - checks horizontal content distribution across 4 vertical columns (at least 3 columns
        have `std > 8.0` so blank/broken sheets fail);
      - computes SHA-256 provenance digest.
    If `reference_sheets` is absent or empty, returns `status="skipped_optional", passed=True`.
    """
    raw_refs = spec.get("reference_sheets")
    if not isinstance(raw_refs, dict) or len(raw_refs) == 0:
        return {
            "stage": "reference_sheets",
            "status": "skipped_optional",
            "passed": True,
            "violations": [],
            "sheets": {},
        }

    base_dir = Path(spec_dir)
    violations: List[str] = []
    sheets_report: Dict[str, Any] = {}

    for sheet_key, rel_value in raw_refs.items():
        key = str(sheet_key)
        if not isinstance(rel_value, str) or not rel_value.strip():
            violations.append(f"REF_SHEET_INVALID_PATH:{key}:{rel_value!r}")
            sheets_report[key] = {"path": str(rel_value), "exists": False, "passed": False}
            continue

        rel_path = Path(rel_value)
        full_path = rel_path if rel_path.is_absolute() else (base_dir / rel_path)
        if not full_path.is_file():
            violations.append(f"REF_SHEET_MISSING:{key}:{rel_value}")
            sheets_report[key] = {"path": rel_value, "exists": False, "passed": False}
            continue

        try:
            with Image.open(full_path) as im:
                rgb = np.asarray(im.convert("RGB"), dtype=np.float32)
        except Exception as exc:
            violations.append(f"REF_SHEET_UNREADABLE:{key}:{exc}")
            sheets_report[key] = {"path": rel_value, "exists": True, "passed": False, "error": str(exc)}
            continue

        h, w = int(rgb.shape[0]), int(rgb.shape[1])
        sheet_violations: List[str] = []
        if w < MIN_REF_SHEET_WIDTH or h < MIN_REF_SHEET_HEIGHT:
            sheet_violations.append(
                f"REF_SHEET_TOO_SMALL:{key}:{w}x{h} < {MIN_REF_SHEET_WIDTH}x{MIN_REF_SHEET_HEIGHT}"
            )

        col_stds: List[float] = []
        active_cols = 0
        for ci in range(4):
            x0 = (w * ci) // 4
            x1 = max(x0 + 1, (w * (ci + 1)) // 4)
            c_std = float(np.std(rgb[:, x0:x1, :]))
            col_stds.append(round(c_std, 3))
            if c_std > MIN_REF_COLUMN_STD:
                active_cols += 1

        if active_cols < MIN_REF_ACTIVE_COLUMNS:
            sheet_violations.append(
                f"REF_SHEET_LOW_COLUMN_CONTENT:{key}:active_cols={active_cols} < {MIN_REF_ACTIVE_COLUMNS} (stds={col_stds})"
            )

        violations.extend(sheet_violations)
        sheets_report[key] = {
            "path": rel_value,
            "exists": True,
            "width": w,
            "height": h,
            "column_stds": col_stds,
            "active_columns": active_cols,
            "sha256": _sha256_file(full_path),
            "passed": len(sheet_violations) == 0,
        }

    return {
        "stage": "reference_sheets",
        "status": "passed" if len(violations) == 0 else "failed",
        "passed": len(violations) == 0,
        "violations": violations,
        "sheets": sheets_report,
    }


# ---------------------------------------------------------------------------
# Stage 2: Blender Multi-Channel Sprite Bake
# ---------------------------------------------------------------------------
def run_blender_sprite_bake(
    spec_path: Union[Path, str],
    out_dir: Union[Path, str],
    blender_bin: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Invoke `blender_pixel_sprite_renderer.py` via headless Blender and verify return code 0
    plus generated `<actor>_atlas.json` / `<actor>_wardrobe.json` / `<actor>.json`.
    """
    sp = Path(spec_path).resolve()
    od = Path(out_dir).resolve()
    od.mkdir(parents=True, exist_ok=True)
    spec = json.loads(sp.read_text(encoding="utf-8"))
    actor_id = _resolve_actor_id(spec, sp)

    blender_exec = _find_blender_executable(blender_bin)
    renderer_script = FOUNDRY_DIR / "blender_pixel_sprite_renderer.py"
    cmd = [
        blender_exec,
        "--background",
        "--python",
        str(renderer_script),
        "--",
        "--spec",
        str(sp),
        "--out-dir",
        str(od),
    ]

    proc = subprocess.run(cmd, check=False, capture_output=True, text=True)
    violations: List[str] = []
    if proc.returncode != 0:
        violations.append(f"SPRITE_BAKE_NONZERO_EXIT:rc={proc.returncode}")

    manifest_path = _find_primary_manifest(actor_id, od)
    if manifest_path is None:
        violations.append(
            f"SPRITE_BAKE_MANIFEST_MISSING:expected {actor_id}_atlas.json or {actor_id}_wardrobe.json or {actor_id}.json"
        )

    return {
        "stage": "sprite_bake",
        "passed": len(violations) == 0,
        "returncode": int(proc.returncode),
        "actor_id": actor_id,
        "manifest_name": manifest_path.name if manifest_path is not None else None,
        "violations": violations,
        "stderr_tail": (proc.stderr or "")[-800:] if proc.returncode != 0 else "",
    }


# ---------------------------------------------------------------------------
# Stage 3: 360° Studio Turntable & 8-View Turnaround Render
# ---------------------------------------------------------------------------
def run_blender_turntable_360(
    spec_path: Union[Path, str],
    turntable_dir: Union[Path, str],
    blender_bin: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Invoke `blender_turntable_video_renderer.py` (which internally drives headless Blender +
    Pillow + ffmpeg) to render `<actor>_360_turnaround_8view.png` and `<actor>_360_turntable.mp4`.
    """
    sp = Path(spec_path).resolve()
    td = Path(turntable_dir).resolve()
    td.mkdir(parents=True, exist_ok=True)
    spec = json.loads(sp.read_text(encoding="utf-8"))
    actor_id = _resolve_actor_id(spec, sp)

    out_sheet = td / f"{actor_id}_360_turnaround_8view.png"
    out_video = td / f"{actor_id}_360_turntable.mp4"
    turntable_script = FOUNDRY_DIR / "blender_turntable_video_renderer.py"

    env = dict(os.environ)
    if blender_bin:
        env["BLENDER_BIN"] = _find_blender_executable(blender_bin)

    cmd = [
        sys.executable,
        str(turntable_script),
        "--spec",
        str(sp),
        "--out-sheet",
        str(out_sheet),
        "--out-video",
        str(out_video),
    ]

    proc = subprocess.run(cmd, check=False, capture_output=True, text=True, env=env)
    violations: List[str] = []
    if proc.returncode != 0:
        violations.append(f"TURNTABLE_RENDER_NONZERO_EXIT:rc={proc.returncode}")
    if not out_sheet.is_file():
        violations.append(f"TURNTABLE_RENDER_SHEET_MISSING:{out_sheet.name}")
    if not out_video.is_file():
        violations.append(f"TURNTABLE_RENDER_VIDEO_MISSING:{out_video.name}")

    return {
        "stage": "turntable_render",
        "passed": len(violations) == 0,
        "returncode": int(proc.returncode),
        "actor_id": actor_id,
        "sheet_name": out_sheet.name,
        "video_name": out_video.name,
        "violations": violations,
        "stderr_tail": (proc.stderr or "")[-800:] if proc.returncode != 0 else "",
    }


# ---------------------------------------------------------------------------
# Stage 4: Turntable Outputs Audit
# ---------------------------------------------------------------------------
def audit_turntable_outputs(actor_id: str, turntable_dir: Union[Path, str]) -> Dict[str, Any]:
    """
    Audit `<actor_id>_360_turnaround_8view.png` (`width >= 800`, non-blank) and
    `<actor_id>_360_turntable.mp4` (`size >= 16384` bytes).
    """
    td = Path(turntable_dir)
    sheet_path = td / f"{actor_id}_360_turnaround_8view.png"
    video_path = td / f"{actor_id}_360_turntable.mp4"

    violations: List[str] = []
    sheet_info: Dict[str, Any] = {"file": sheet_path.name, "exists": sheet_path.is_file()}
    video_info: Dict[str, Any] = {"file": video_path.name, "exists": video_path.is_file()}

    if not sheet_path.is_file():
        violations.append(f"TURNTABLE_SHEET_MISSING:{sheet_path.name}")
    else:
        try:
            with Image.open(sheet_path) as im:
                rgb = np.asarray(im.convert("RGB"), dtype=np.float32)
            h, w = int(rgb.shape[0]), int(rgb.shape[1])
            std_val = float(np.std(rgb))
            sheet_info.update({
                "width": w,
                "height": h,
                "pixel_std": round(std_val, 3),
                "sha256": _sha256_file(sheet_path),
            })
            if w < MIN_TURNTABLE_SHEET_WIDTH:
                violations.append(
                    f"TURNTABLE_SHEET_TOO_NARROW:{sheet_path.name}:width={w} < {MIN_TURNTABLE_SHEET_WIDTH}"
                )
            if std_val <= MIN_TURNTABLE_SHEET_STD:
                violations.append(
                    f"TURNTABLE_SHEET_BLANK:{sheet_path.name}:std={std_val:.3f} <= {MIN_TURNTABLE_SHEET_STD:.1f}"
                )
        except Exception as exc:
            violations.append(f"TURNTABLE_SHEET_UNREADABLE:{sheet_path.name}:{exc}")

    if not video_path.is_file():
        violations.append(f"TURNTABLE_VIDEO_MISSING:{video_path.name}")
    else:
        size_bytes = int(video_path.stat().st_size)
        video_info.update({
            "size_bytes": size_bytes,
            "sha256": _sha256_file(video_path),
        })
        if size_bytes < MIN_TURNTABLE_VIDEO_BYTES:
            violations.append(
                f"TURNTABLE_VIDEO_TOO_SMALL:{video_path.name}:bytes={size_bytes} < {MIN_TURNTABLE_VIDEO_BYTES}"
            )

    return {
        "stage": "turntable_audit",
        "status": "passed" if len(violations) == 0 else "failed",
        "passed": len(violations) == 0,
        "violations": violations,
        "sheet": sheet_info,
        "video": video_info,
    }


# ---------------------------------------------------------------------------
# Stage 5: Character Craft, Contact, Phase, Gait & Multi-Outfit Wardrobe Audit
# ---------------------------------------------------------------------------
def _collect_outfit_manifest_entries(
    primary_path: Path,
    primary_meta: Dict[str, Any],
) -> List[Tuple[str, Path, Dict[str, Any]]]:
    """
    Resolve all baked outfit manifests from either a multi-outfit primary manifest
    (`outfits: [...]`) or a single-outfit manifest (`<actor>_atlas.json` / `<actor>.json`).
    """
    root_dir = primary_path.parent
    raw_outfits = primary_meta.get("outfits")
    entries: List[Tuple[str, Path, Dict[str, Any]]] = []

    if isinstance(raw_outfits, list) and len(raw_outfits) > 0:
        for idx, item in enumerate(raw_outfits):
            if not isinstance(item, dict):
                continue
            oid = str(item.get("id") or f"outfit_{idx}")
            sub_json_name = item.get("atlas_json")
            if sub_json_name and (root_dir / str(sub_json_name)).is_file():
                sub_path = (root_dir / str(sub_json_name)).resolve()
                sub_meta = json.loads(sub_path.read_text(encoding="utf-8"))
            else:
                sub_path = primary_path
                sub_meta = dict(primary_meta)
                if isinstance(item.get("files"), dict):
                    sub_meta["files"] = dict(item["files"])
            entries.append((oid, sub_path, sub_meta))
    elif isinstance(raw_outfits, dict) and len(raw_outfits) > 0:
        for oid, item in raw_outfits.items():
            if not isinstance(item, dict):
                continue
            sub_json_name = item.get("atlas_json")
            if sub_json_name and (root_dir / str(sub_json_name)).is_file():
                sub_path = (root_dir / str(sub_json_name)).resolve()
                sub_meta = json.loads(sub_path.read_text(encoding="utf-8"))
            else:
                sub_path = primary_path
                sub_meta = dict(primary_meta)
                if isinstance(item.get("files"), dict):
                    sub_meta["files"] = dict(item["files"])
            entries.append((str(oid), sub_path, sub_meta))

    if not entries:
        oid = str(primary_meta.get("outfit_id") or primary_meta.get("default_outfit") or "default")
        entries.append((oid, primary_path, primary_meta))

    return entries


def verify_character_outputs(
    spec: Dict[str, Any],
    out_dir: Union[Path, str],
    *,
    strict_wardrobe: bool = True,
) -> Dict[str, Any]:
    """
    Run `character_craft_and_raster_gate.py` subgates (G-1 Focal, G-2 Pixel Clusters,
    G-3 Ground Contact/Stride, G-4 Phase Silhouette Sync, and G-6 Anatomical Gait Sanity
    when joint angles or `gltf_humanoid_v3` are present) on every baked outfit atlas, plus
    `actor_wardrobe_gate.py` when multiple outfits exist.
    """
    od = Path(out_dir).resolve()
    actor_id = _resolve_actor_id(spec)
    primary_path = _find_primary_manifest(actor_id, od)

    if primary_path is None:
        return {
            "stage": "character_verification",
            "passed": False,
            "violations": [f"CHARACTER_MANIFEST_MISSING:{actor_id}"],
            "primary_manifest": None,
            "outfits": {},
            "wardrobe": None,
        }

    primary_meta = json.loads(primary_path.read_text(encoding="utf-8"))
    outfit_entries = _collect_outfit_manifest_entries(primary_path, primary_meta)

    violations: List[str] = []
    outfits_report: Dict[str, Any] = {}
    require_g6_by_spec = str(spec.get("mesh_mode") or "") == "gltf_humanoid_v3"

    for oid, atlas_path, meta in outfit_entries:
        files = meta.get("files") or {}
        alb_rel = files.get("albedo")
        alb_path = (atlas_path.parent / str(alb_rel)) if alb_rel else None
        if alb_path is None or not alb_path.is_file():
            msg = f"OUTFIT_ALBEDO_MISSING:{oid}:{alb_rel}"
            violations.append(msg)
            outfits_report[oid] = {"atlas_json": atlas_path.name, "passed": False, "violations": [msg]}
            continue

        emi_rel = files.get("emission")
        orm_rel = files.get("orm")
        emi_path = (atlas_path.parent / str(emi_rel)) if emi_rel and (atlas_path.parent / str(emi_rel)).is_file() else None
        orm_path = (atlas_path.parent / str(orm_rel)) if orm_rel and (atlas_path.parent / str(orm_rel)).is_file() else None

        g1 = evaluate_focal_dominance(alb_path, emission=emi_path, orm=orm_path, atlas_meta=meta)
        g2 = evaluate_pixel_cluster_integrity(alb_path, atlas_meta=meta)
        g3 = evaluate_ground_contact_and_stride(meta)
        g4 = evaluate_phase_silhouette_sync(alb_path, meta)

        subgates: Dict[str, Any] = {
            SUBGATE_G1: g1,
            SUBGATE_G2: g2,
            SUBGATE_G3: g3,
            SUBGATE_G4: g4,
        }
        if require_g6_by_spec or _atlas_has_joint_angles(meta):
            g6 = evaluate_anatomical_gait_sanity(meta, albedo_atlas=alb_path)
            subgates[SUBGATE_G6_GAIT_SANITY] = g6

        outfit_violations: List[str] = []
        for sg_name, sg_res in subgates.items():
            for v in sg_res.get("violations") or []:
                outfit_violations.append(f"[{oid}:{sg_name}] {v}")

        violations.extend(outfit_violations)
        outfits_report[oid] = {
            "atlas_json": atlas_path.name,
            "albedo": alb_path.name,
            "albedo_sha256": _sha256_file(alb_path),
            "passed": len(outfit_violations) == 0,
            "violations": outfit_violations,
            "subgate_pass": {sg: bool(res["passed"]) for sg, res in subgates.items()},
        }

    wardrobe_res: Optional[Dict[str, Any]] = None
    if len(outfit_entries) >= 2:
        wardrobe_res = evaluate_wardrobe_from_atlas_json(
            primary_path,
            strict_silhouette=bool(strict_wardrobe),
        )
        if not wardrobe_res["passed"]:
            for v in wardrobe_res.get("violations") or []:
                violations.append(f"[WARDROBE] {v}")

    return {
        "stage": "character_verification",
        "passed": len(violations) == 0,
        "violations": violations,
        "primary_manifest": primary_path.name,
        "outfit_count": len(outfit_entries),
        "strict_wardrobe": bool(strict_wardrobe),
        "outfits": outfits_report,
        "wardrobe": wardrobe_res,
    }


# ---------------------------------------------------------------------------
# Full Pipeline Orchestrator
# ---------------------------------------------------------------------------
def run_pipeline(
    spec_path: Union[Path, str],
    out_dir: Union[Path, str],
    *,
    turntable_dir: Optional[Union[Path, str]] = None,
    blender_bin: Optional[str] = None,
    verify_only: bool = False,
    strict_wardrobe: bool = True,
) -> Dict[str, Any]:
    """
    Orchestrate the full 5-stage 360° character pipeline (or verify-only audit), write
    `<out_dir>/<actor_id>_pipeline_manifest.json`, and return the full report dict.
    """
    sp = Path(spec_path).resolve()
    od = Path(out_dir).resolve()
    od.mkdir(parents=True, exist_ok=True)
    spec = json.loads(sp.read_text(encoding="utf-8"))
    actor_id = _resolve_actor_id(spec, sp)

    stages: Dict[str, Any] = {}
    all_violations: List[str] = []

    # Stage 1: Reference Sheets Audit
    ref_res = audit_reference_sheets(spec, sp.parent)
    stages["reference_sheets"] = ref_res
    all_violations.extend(ref_res.get("violations") or [])

    # Stages 2 & 3: Headless Blender Bake & 360° Turntable Render (skipped in verify_only mode)
    eff_turntable_dir = Path(turntable_dir).resolve() if turntable_dir is not None else od
    if not verify_only:
        bake_res = run_blender_sprite_bake(sp, od, blender_bin=blender_bin)
        stages["sprite_bake"] = bake_res
        all_violations.extend(bake_res.get("violations") or [])

        tt_render_res = run_blender_turntable_360(sp, eff_turntable_dir, blender_bin=blender_bin)
        stages["turntable_render"] = tt_render_res
        all_violations.extend(tt_render_res.get("violations") or [])

    # Stage 4: Turntable Outputs Audit
    if turntable_dir is not None or not verify_only:
        tt_audit = audit_turntable_outputs(actor_id, eff_turntable_dir)
    else:
        sheet_cand = od / f"{actor_id}_360_turnaround_8view.png"
        video_cand = od / f"{actor_id}_360_turntable.mp4"
        if sheet_cand.is_file() or video_cand.is_file():
            tt_audit = audit_turntable_outputs(actor_id, od)
        else:
            tt_audit = {
                "stage": "turntable_audit",
                "status": "skipped_optional",
                "passed": True,
                "violations": [],
                "sheet": None,
                "video": None,
            }
    stages["turntable_audit"] = tt_audit
    all_violations.extend(tt_audit.get("violations") or [])

    # Stage 5: Character Craft & Multi-Outfit Wardrobe Gates
    verify_res = verify_character_outputs(spec, od, strict_wardrobe=strict_wardrobe)
    stages["character_verification"] = verify_res
    all_violations.extend(verify_res.get("violations") or [])

    passed = all(bool(st.get("passed")) for st in stages.values()) and len(all_violations) == 0
    manifest_path = od / f"{actor_id}_pipeline_manifest.json"

    report: Dict[str, Any] = {
        "schema": PIPELINE_SCHEMA,
        "actor_id": actor_id,
        "spec_name": sp.name,
        "spec_sha256": _sha256_file(sp),
        "mesh_mode": str(spec.get("mesh_mode") or "declarative_v1"),
        "verify_only": bool(verify_only),
        "strict_wardrobe": bool(strict_wardrobe),
        "passed": passed,
        "violation_count": len(all_violations),
        "violations": all_violations,
        "manifest_file": manifest_path.name,
        "stages": stages,
    }

    manifest_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return report


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        description="LUDUS-HARNESS v8.3 Universal 5-Stage 360° Character Production & Verification Pipeline"
    )
    ap.add_argument("--spec", required=True, help="Path to declarative *.character.json spec")
    ap.add_argument("--out-dir", required=True, help="Output directory for sprite atlases & pipeline manifest")
    ap.add_argument(
        "--turntable-dir",
        default=None,
        help="Optional directory for 360° turnaround PNG & MP4 outputs (defaults to --out-dir when baking)",
    )
    ap.add_argument("--blender-bin", default=None, help="Optional explicit path to Blender executable")
    ap.add_argument(
        "--verify-only",
        action="store_true",
        help="Skip Blender rendering and audit existing reference sheets, turntable outputs, and baked atlases",
    )
    ap.add_argument(
        "--no-strict-wardrobe",
        action="store_true",
        help="Disable strict per-pair silhouette XOR check when auditing multi-outfit wardrobes",
    )
    args = ap.parse_args(argv)

    report = run_pipeline(
        spec_path=args.spec,
        out_dir=args.out_dir,
        turntable_dir=args.turntable_dir,
        blender_bin=args.blender_bin,
        verify_only=bool(args.verify_only),
        strict_wardrobe=not bool(args.no_strict_wardrobe),
    )
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
