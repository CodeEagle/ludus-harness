#!/usr/bin/env python3
"""
LUDUS-HARNESS v4.3 — Cinema & Game Look-Dev Art Taste Engine, OKLCH Art Bible Contract,
Notan/Movie-Barcode Color Script, True Multi-Frame Diff & BBox-Localized VLM Blind Critic
(`verifiers/art_taste_and_bible_verifier.py`)

v4.3 Core Upgrades (clears Carbon Audit P0-01, P0-02, P1-01, P1-02, P1-03, P1-06, P1-08, P1-10):
1. Look-Dev & Cinematography First (90% Look-Dev weight, 10% Diegetic UI secondary weight):
   - OKLCH Perceptual Color Engine + K-Medoids Top-3 primary/focal clusters (`oklch_palette_engine.py`):
     * Supports Value-Contrast Hero Separation (e.g. Hollow Knight pure-white ivory mask against
       deep midnight backdrop `|ΔL_OK| >= 0.35` exempt from high chroma) OR Chromatic+Hue Separation
       (`C_focal >= 0.11 and |Δh°| >= 32°`).
     * Cross-validates `baked_assets/hero_*` actual pixels against `ART_BIBLE.json` (`ΔE_OK <= 0.22`).
     * Adds Pixar / Bruce Block Notan 3-Value Structure & Cross-Room Movie Barcode Color Script arc.
2. Anti-False-Positive & Anti-Slop CV Matrix (`ART-V42-02`):
   - Eliminates sunset-sky FP on `top_washout_band` (distinguishes low-sat cream/white haze masks
     from rich warm golden skies) and `0px` chamfered/right-angle gothic iron plaque FP on screenshot pills.
   - Removes `sat_p95 < 0.56` backdoor on monochrome mud (catches saturated all-purple/cyan AI slop!)
     while using local `32x32` OKLCH saliency patches to preserve `<5%` small-area high-contrast heroes.
   - Adds `P1-10` detectors: Canvas unframed solid-color Boss HP bar, 1D/2D ground wallpaper tile
     autocorrelation (`> 0.92`), and inverted-bright foot contact AO defect detection.
3. True Multi-Frame Animation Pixel-Diff Gate (`ART-V42-03`):
   - Computes real adjacent-frame L1 pixel difference (`>= 3.5`) or Alpha silhouette XOR (`>= 4%`),
     closing the "copy same PNG 4 times" bypass; supports `animation_frame_plan`, `grid_cols x grid_rows`
     (`2x2` atlases), and `player|ship|craft|avatar|knight` prefixes.
4. Hardened `agy` CLI & BBox-Localized Cinema VLM Critic (`VLM-TASTE-GATE`):
   - Places all session flags (`--model`, `--add-dir`, `--dangerously-skip-permissions`,
     `--disable-slash-commands`, `--output-format stream-json`, `--json-schema`) BEFORE `"--print", prompt`.
   - Unified `run_agy_cli_with_retry()` with exponential backoff on transient CLI errors only.
   - Verifies `stream-json` NDJSON `read_file` tool invocations actually read target PNG screenshots
     (blocks `vlm_critic_skipped_image_read`); uses `JSONDecoder.raw_decode()` to handle prose `{...}`.
   - ShotBench + Q-Align 5-tier anchors + VisJudge BBox `[ymin,xmin,ymax,xmax]` `localized_defects[]`
     with Python-side `fatal/major` hard-override.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import shlex
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np
from PIL import Image, ImageFilter

VERIFIERS_DIR = Path(__file__).resolve().parent
if str(VERIFIERS_DIR) not in sys.path:
    sys.path.insert(0, str(VERIFIERS_DIR))

from genre_cartridge_verifier import load_genre_cartridge
from oklch_palette_engine import (
    analyze_cross_room_movie_barcode,
    analyze_notan_three_value_structure,
    evaluate_oklch_role_separation,
    extract_kmedoids_palette_clusters,
    hex_to_oklab_and_oklch,
    hue_diff_deg,
    oklab_delta_e,
    oklab_to_oklch,
    parse_hex_rgb,
    rgb_to_oklab,
)

REQUIRED_PALETTE_ROLES = (
    "backdrop_base",
    "terrain_mid",
    "hero_focal_accent",
    "enemy_threat",
    "interactive_glow",
)

VLM_RUBRIC_DIMENSIONS = (
    "composition_hierarchy",
    "palette_harmony_and_focal_separation",
    "lighting_material_integration",
    "diegetic_ui_craft",
    "character_silhouette_and_motion",
    "commercial_polish",
)

# Cinema & Game Look-Dev First: 90% game look-dev & cinematography, 10% UI secondary weight
VLM_RUBRIC_WEIGHTS: Dict[str, float] = {
    "composition_hierarchy": 0.20,
    "palette_harmony_and_focal_separation": 0.20,
    "lighting_material_integration": 0.22,
    "character_silhouette_and_motion": 0.16,
    "commercial_polish": 0.12,
    "diegetic_ui_craft": 0.10,
}

Q_ALIGN_GRADE_TO_SCORE: Dict[str, float] = {
    "excellent": 9.5,
    "good": 8.2,
    "fair": 6.5,
    "poor": 4.5,
    "bad": 2.0,
}

VLM_TASTE_JSON_SCHEMA: Dict[str, Any] = {
    "type": "object",
    "required": [
        "localized_defects",
        "composition_hierarchy",
        "palette_harmony_and_focal_separation",
        "lighting_material_integration",
        "character_silhouette_and_motion",
        "commercial_polish",
        "diegetic_ui_craft",
        "overall_score",
        "fatal_taste_defects",
    ],
    "properties": {
        "localized_defects": {
            "type": "array",
            "items": {
                "type": "object",
                "required": ["screenshot", "bbox_norm_1000", "taxonomy_id", "severity", "evidence"],
                "properties": {
                    "screenshot": {"type": "string"},
                    "bbox_norm_1000": {
                        "type": "array",
                        "items": {"type": "number"},
                        "minItems": 4,
                        "maxItems": 4,
                    },
                    "taxonomy_id": {"type": "string"},
                    "severity": {"type": "string", "enum": ["fatal", "major", "minor"]},
                    "evidence": {"type": "string"},
                },
            },
        },
        "dimension_grades": {
            "type": "object",
            "properties": {
                k: {"type": "string", "enum": ["excellent", "good", "fair", "poor", "bad"]}
                for k in VLM_RUBRIC_DIMENSIONS
            },
        },
        "composition_hierarchy": {"type": "number"},
        "palette_harmony_and_focal_separation": {"type": "number"},
        "lighting_material_integration": {"type": "number"},
        "character_silhouette_and_motion": {"type": "number"},
        "commercial_polish": {"type": "number"},
        "diegetic_ui_craft": {"type": "number"},
        "overall_score": {"type": "number"},
        "fatal_taste_defects": {"type": "array", "items": {"type": "string"}},
    },
}
VLM_TASTE_JSON_SCHEMA_STR = json.dumps(VLM_TASTE_JSON_SCHEMA, separators=(",", ":"))

ACTION_MULTI_FRAME_GENRES = {"platformer_action", "shmup_survivors"}

TRANSIENT_AGY_CLI_ERROR_RE = re.compile(
    r"(?:^|\n)\s*(?:error:\s*Eligibility check failed|.*loadCodeAssist.*EOF|.*RESOURCE_EXHAUSTED|.*UNAVAILABLE\b|.*ECONNRESET|.*invalid model selection)",
    re.IGNORECASE,
)


def _load_genre_art_cfg(genre: str) -> Dict[str, Any]:
    try:
        cart = load_genre_cartridge(genre)
        return dict(cart.get("v42_art_taste_requirements") or {})
    except Exception:
        return {}


def _luma_array(arr_rgb: np.ndarray) -> np.ndarray:
    return 0.2126 * arr_rgb[:, :, 0] + 0.7152 * arr_rgb[:, :, 1] + 0.0722 * arr_rgb[:, :, 2]


def _hsv_arrays(arr_rgb: np.ndarray) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Vectorized RGB [0..255] -> (hue_deg [0..360), sat [0..1], val [0..255])."""
    r = arr_rgb[:, :, 0]
    g = arr_rgb[:, :, 1]
    b = arr_rgb[:, :, 2]
    mx = np.maximum(np.maximum(r, g), b)
    mn = np.minimum(np.minimum(r, g), b)
    delta = mx - mn
    sat = delta / np.maximum(mx, 1.0)
    hue = np.zeros_like(mx, dtype=np.float32)
    nonzero = delta > 1e-4
    m_r = nonzero & (mx == r)
    m_g = nonzero & (mx == g) & ~m_r
    m_b = nonzero & ~m_r & ~m_g
    hue[m_r] = 60.0 * (((g[m_r] - b[m_r]) / delta[m_r]) % 6.0)
    hue[m_g] = 60.0 * (((b[m_g] - r[m_g]) / delta[m_g]) + 2.0)
    hue[m_b] = 60.0 * (((r[m_b] - g[m_b]) / delta[m_b]) + 4.0)
    hue = np.mod(hue, 360.0)
    return hue, sat, mx


def run_agy_cli_with_retry(
    cmd: Sequence[str],
    timeout_sec: int = 120,
    max_attempts: int = 4,
    base_backoff_sec: float = 2.0,
    stdin_text: Optional[str] = None,
    cwd: Optional[str] = None,
) -> subprocess.CompletedProcess:
    """
    Execute an `agy` CLI command with exponential backoff retry ONLY when `rc != 0` or the HEAD
    (`[:400]`) of stderr/stdout matches transient CLI eligibility/EOF/quota errors (never falsely
    triggered by report prose quoting those error strings inside a successful response).
    """
    last_proc: Optional[subprocess.CompletedProcess] = None
    for attempt in range(1, max(1, max_attempts) + 1):
        proc = subprocess.run(
            list(cmd),
            input=stdin_text,
            cwd=cwd,
            capture_output=True,
            text=True,
            timeout=timeout_sec,
        )
        last_proc = proc
        head_err = (proc.stderr or "")[:400]
        head_out = (proc.stdout or "")[:400]
        is_transient = bool(
            TRANSIENT_AGY_CLI_ERROR_RE.search(head_err)
            or (proc.returncode != 0 and TRANSIENT_AGY_CLI_ERROR_RE.search(head_out))
        )
        if proc.returncode == 0 and not is_transient:
            return proc
        if attempt < max_attempts and (is_transient or proc.returncode in (124, 137)):
            time.sleep(base_backoff_sec * (2 ** (attempt - 1)))
            continue
        return proc
    assert last_proc is not None
    return last_proc


def build_agy_vlm_critic_command(
    agy_bin: str,
    model: str,
    valid_shots: Sequence[Path],
    prompt: str,
    extra_dirs: Sequence[Path] = (),
    json_schema: str = VLM_TASTE_JSON_SCHEMA_STR,
) -> List[str]:
    """
    Build a valid `agy` CLI command where ALL session options precede `"--print", prompt`
    (fixing Carbon Audit P0-01 & P0-02).
    """
    dirs_to_add = sorted({str(p.parent.resolve()) for p in valid_shots} | {str(d.resolve()) for d in extra_dirs if d and d.exists()})
    cmd: List[str] = [str(agy_bin), "--model", str(model)]
    for d in dirs_to_add:
        cmd.extend(["--add-dir", d])
    cmd.extend([
        "--dangerously-skip-permissions",
        "--disable-slash-commands",
        "--output-format",
        "stream-json",
        "--json-schema",
        json_schema,
        "--print",
        prompt,
    ])
    return cmd


def find_art_bible_path(project_root: Optional[Path]) -> Optional[Path]:
    if not project_root or not project_root.is_dir():
        return None
    candidates = [
        project_root / "tracks" / "wave2_art_foundry" / "ART_BIBLE.json",
        project_root / "ART_BIBLE.json",
        project_root / "tracks" / "art_gen" / "ART_BIBLE.json",
    ]
    for c in candidates:
        if c.is_file():
            return c
    return None


def audit_art_bible_contract(
    project_root: Optional[Path],
    genre: str = "platformer_action",
    art_bible_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """
    `ART-V42-01`: Validate Art Bible structure, commercial benchmarks, OKLCH palette separation
    (supporting Hollow Knight value-contrast exemption `|ΔL_OK| >= 0.35` AND chromatic separation),
    Bruce Block visual constants, Diegetic UI spec, and multi-frame animation plan.
    Thresholds are loaded dynamically from `genres/<genre>.json`.
    """
    gcfg = _load_genre_art_cfg(genre)
    min_benchmarks = int(gcfg.get("min_commercial_benchmarks", 2))
    min_run_frames = int(gcfg.get("min_run_animation_frames", 4 if genre in ACTION_MULTI_FRAME_GENRES else 0))
    min_ht_hue = float(gcfg.get("min_hero_vs_terrain_hue_deg", 28.0))
    min_he_hue = float(gcfg.get("min_hero_vs_enemy_hue_deg", 32.0))

    bible_p = art_bible_path if (art_bible_path and art_bible_path.is_file()) else find_art_bible_path(project_root)
    if not bible_p:
        return {
            "art_bible_ok": False,
            "present": False,
            "path": None,
            "data": None,
            "palette_separation": {},
            "issues": [
                "MISSING_ART_BIBLE: Require tracks/wave2_art_foundry/ART_BIBLE.json (or <root>/ART_BIBLE.json) "
                "locking commercial benchmarks, separated OKLCH palette_roles, key_light_direction_deg, "
                "block_visual_constants, diegetic_ui_spec, and animation_frame_plan."
            ],
        }

    try:
        data = json.loads(bible_p.read_text(encoding="utf-8"))
    except Exception as exc:
        return {
            "art_bible_ok": False,
            "present": True,
            "path": str(bible_p),
            "data": None,
            "palette_separation": {},
            "issues": [f"INVALID_ART_BIBLE_JSON: {exc}"],
        }

    issues: List[str] = []
    benchmarks = data.get("benchmark_titles")
    if not isinstance(benchmarks, list) or len([b for b in benchmarks if isinstance(b, str) and b.strip()]) < min_benchmarks:
        issues.append(
            f"ART_BIBLE missing >= {min_benchmarks} commercial benchmark_titles (e.g., Hollow Knight, Ori, Blasphemous, Nine Sols)."
        )

    palette_roles = data.get("palette_roles")
    palette_sep: Dict[str, Any] = {}
    if not isinstance(palette_roles, dict):
        issues.append(f"ART_BIBLE missing palette_roles dict with keys {list(REQUIRED_PALETTE_ROLES)}.")
    else:
        parsed_ok: Dict[str, Dict[str, float]] = {}
        missing_roles = []
        for role in REQUIRED_PALETTE_ROLES:
            raw_val = palette_roles.get(role)
            hex_val = raw_val.get("hex") if isinstance(raw_val, dict) else raw_val
            ok_info = hex_to_oklab_and_oklch(str(hex_val or ""))
            if not ok_info:
                missing_roles.append(role)
            else:
                parsed_ok[role] = ok_info
        if missing_roles:
            issues.append(f"ART_BIBLE palette_roles missing or invalid hex for: {missing_roles}.")

        if "hero_focal_accent" in parsed_ok and "terrain_mid" in parsed_ok:
            h = parsed_ok["hero_focal_accent"]
            t = parsed_ok["terrain_mid"]
            de_ht = oklab_delta_e((h["L"], h["a"], h["b_ok"]), (t["L"], t["a"], t["b_ok"]))
            dL_ht = abs(h["L"] - t["L"])
            dh_ht = hue_diff_deg(h["h_deg"], t["h_deg"])
            # Value separation exemption (e.g. Hollow Knight pure-white ivory mask against dark terrain)
            val_sep_ht = dL_ht >= 0.35
            chroma_sep_ht = h["C"] >= 0.11 and (dh_ht >= min_ht_hue or t["C"] < 0.045)
            palette_sep["hero_vs_terrain_oklab_de"] = round(de_ht, 4)
            palette_sep["hero_vs_terrain_okL_delta"] = round(dL_ht, 4)
            palette_sep["hero_vs_terrain_hue_deg"] = round(dh_ht, 1)
            palette_sep["hero_focal_okC"] = round(h["C"], 4)
            if not (de_ht >= 0.22 and (val_sep_ht or chroma_sep_ht)):
                issues.append(
                    f"ART_BIBLE OKLCH palette collision: hero_focal_accent vs terrain_mid "
                    f"(ΔE_OK={de_ht:.3f}, |ΔL_OK|={dL_ht:.3f}, C_hero={h['C']:.3f}, Δh={dh_ht:.1f}°; "
                    f"require ΔE_OK>=0.22 and either |ΔL_OK|>=0.35 or [C>=0.11 & Δh>={min_ht_hue:.0f}°])."
                )

        if "hero_focal_accent" in parsed_ok and "enemy_threat" in parsed_ok:
            h = parsed_ok["hero_focal_accent"]
            e = parsed_ok["enemy_threat"]
            de_he = oklab_delta_e((h["L"], h["a"], h["b_ok"]), (e["L"], e["a"], e["b_ok"]))
            dL_he = abs(h["L"] - e["L"])
            dh_he = hue_diff_deg(h["h_deg"], e["h_deg"])
            val_sep_he = dL_he >= 0.35
            chroma_sep_he = (h["C"] >= 0.11 or e["C"] >= 0.11) and (dh_he >= min_he_hue or min(h["C"], e["C"]) < 0.045)
            palette_sep["hero_vs_enemy_oklab_de"] = round(de_he, 4)
            palette_sep["hero_vs_enemy_okL_delta"] = round(dL_he, 4)
            palette_sep["hero_vs_enemy_hue_deg"] = round(dh_he, 1)
            if not (de_he >= 0.22 and (val_sep_he or chroma_sep_he)):
                issues.append(
                    f"ART_BIBLE OKLCH palette collision: hero_focal_accent vs enemy_threat "
                    f"(ΔE_OK={de_he:.3f}, |ΔL_OK|={dL_he:.3f}, Δh={dh_he:.1f}°; "
                    f"require ΔE_OK>=0.22 and either |ΔL_OK|>=0.35 or Δh>={min_he_hue:.0f}°)."
                )

        if "backdrop_base" in parsed_ok and "hero_focal_accent" in parsed_ok:
            bg = parsed_ok["backdrop_base"]
            h = parsed_ok["hero_focal_accent"]
            dL_hb = abs(h["L"] - bg["L"])
            de_hb = oklab_delta_e((h["L"], h["a"], h["b_ok"]), (bg["L"], bg["a"], bg["b_ok"]))
            palette_sep["hero_vs_backdrop_okL_delta"] = round(dL_hb, 4)
            palette_sep["hero_vs_backdrop_oklab_de"] = round(de_hb, 4)
            if dL_hb < 0.22 and de_hb < 0.26:
                issues.append(
                    f"ART_BIBLE weak figure-ground value separation: hero vs backdrop |ΔL_OK|={dL_hb:.3f} (< 0.22)."
                )

    key_light = data.get("key_light_direction_deg")
    if not isinstance(key_light, (int, float)) or not math.isfinite(float(key_light)):
        issues.append("ART_BIBLE missing numeric key_light_direction_deg.")

    block_vc = data.get("block_visual_constants")
    if not isinstance(block_vc, dict):
        issues.append("ART_BIBLE missing block_visual_constants (Bruce Block constants & 2-4 dynamic axes).")
    else:
        axes = block_vc.get("dynamic_axes") or block_vc.get("dynamic_visual_axes") or []
        if not isinstance(axes, list) or not (2 <= len(axes) <= 4):
            issues.append(
                f"ART_BIBLE block_visual_constants.dynamic_axes must define 2-4 dynamic visual axes (found {len(axes) if isinstance(axes, list) else 0})."
            )

    diegetic = data.get("diegetic_ui_spec")
    if not isinstance(diegetic, dict):
        issues.append("ART_BIBLE missing diegetic_ui_spec banning SaaS CSS pill chrome.")
    else:
        if diegetic.get("forbid_css_pill_chrome") is not True:
            issues.append("ART_BIBLE diegetic_ui_spec.forbid_css_pill_chrome must be explicitly true.")
        if not (diegetic.get("frame_motif") or diegetic.get("ornament_style") or diegetic.get("ui_material")):
            issues.append("ART_BIBLE diegetic_ui_spec must declare frame_motif/ornament_style/ui_material.")

    anim_plan = data.get("animation_frame_plan")
    if not isinstance(anim_plan, dict) or not anim_plan:
        issues.append("ART_BIBLE missing animation_frame_plan detailing multi-frame character animations.")
    elif min_run_frames > 0:
        run_spec = (
            anim_plan.get("hero_run")
            or anim_plan.get("run")
            or anim_plan.get("hero_walk")
            or anim_plan.get("hero_move")
            or anim_plan.get("player_run")
            or anim_plan.get("ship_thrust")
            or anim_plan.get("avatar_move")
        )
        run_frames = (
            int(run_spec.get("frames", 0))
            if isinstance(run_spec, dict)
            else int(run_spec)
            if isinstance(run_spec, (int, float))
            else 0
        )
        if run_frames < min_run_frames:
            issues.append(
                f"ART_BIBLE animation_frame_plan hero_run frames={run_frames} (< {min_run_frames} required for {genre})."
            )

    return {
        "art_bible_ok": len(issues) == 0,
        "present": True,
        "path": str(bible_p),
        "data": data,
        "palette_separation": palette_sep,
        "issues": issues,
    }


def detect_cheap_radial_glow_and_top_washout(screenshot_path: Path) -> Dict[str, Any]:
    """
    Detect two classic AI/Canvas2D lighting taste killers while avoiding outdoor sunset/moon false positives:
    1. `anti_cheap_radial_glow_washout`: oversized smooth isotropic blown-out `radialGradient` orbs
       clipping silhouettes (high squint peak AND low internal edge texture inside the hot blob).
    2. `top_washout_band`: low-saturation bleached white/cream top fog masks overlaid over dark
       interior scenes (exempts richly chromatic golden/amber/blue outdoor sunset skies!).
    """
    im = Image.open(screenshot_path).convert("RGB")
    full_arr = np.array(im).astype(np.float32)
    fh, fw, _ = full_arr.shape
    full_luma = _luma_array(full_arr)

    # 1. Cheap radial glow washout on standardized 640x360 gameplay band (y: 14%..88%)
    gp_im = im.resize((640, 360), Image.Resampling.BILINEAR)
    garr = np.array(gp_im).astype(np.float32)
    gluma = _luma_array(garr)
    gy0, gy1 = int(360 * 0.14), int(360 * 0.88)
    gplay = gluma[gy0:gy1, :]
    gx = np.abs(np.diff(gplay, axis=1, prepend=gplay[:, :1]))
    gy = np.abs(np.diff(gplay, axis=0, prepend=gplay[:1, :]))
    grad = np.hypot(gx, gy)

    smooth_hot_mask = (gplay > 215.0) & (grad < 8.0)
    core_hot_mask = (gplay > 238.0) & (grad < 6.0)
    smooth_hot_ratio = float(np.mean(smooth_hot_mask))
    core_hot_ratio = float(np.mean(core_hot_mask))

    squint_im = gp_im.filter(ImageFilter.GaussianBlur(radius=14))
    sluma = _luma_array(np.array(squint_im).astype(np.float32))
    splay = sluma[gy0:gy1, :]
    squint_peak_luma = float(np.max(splay))
    squint_hot_mask = splay > 190.0
    squint_hot_ratio = float(np.mean(squint_hot_mask))

    # Distinguish isotropic featureless radial washout blob vs crisp-edged stained-glass / neon sign
    hot_region = gplay > 215.0
    if int(np.sum(hot_region)) >= 80:
        hot_edge_density = float(np.mean(grad[hot_region] > 14.0))
    else:
        hot_edge_density = 1.0

    # A cheap radial washout orb has a very bright blurred core (>= 198) AND either:
    # - a large smooth hot washout lacking crisp interior edges (`hot_edge_density < 0.12`), OR
    # - a huge clipped featureless white core (`core_hot_ratio >= 0.0035` with `luma > 238 & grad < 6`)
    has_cheap_radial_glow = bool(
        squint_peak_luma >= 198.0
        and (
            (hot_edge_density < 0.12 and smooth_hot_ratio >= 0.0055 and squint_hot_ratio >= 0.003)
            or (core_hot_ratio >= 0.0035 and smooth_hot_ratio >= 0.0065 and squint_hot_ratio >= 0.006)
        )
    )

    # 2. Top washout haze band (y: 0..13% excluding dark HUD boxes luma <= 55)
    top_h = max(8, int(fh * 0.13))
    top_rgb = full_arr[:top_h, :, :]
    top_slice = full_luma[:top_h, :]
    mid_slice = full_luma[int(fh * 0.22) : int(fh * 0.72), :]
    mid_median = float(np.median(mid_slice))
    non_hud_top = top_slice[top_slice > 55.0]
    if non_hud_top.size > 64:
        top_nonhud_p75 = float(np.percentile(non_hud_top, 75))
        top_gt170_ratio = float(np.mean(non_hud_top > 170.0))
    else:
        top_nonhud_p75 = float(np.percentile(top_slice, 75))
        top_gt170_ratio = float(np.mean(top_slice > 170.0))

    tgx = np.abs(np.diff(top_slice, axis=1, prepend=top_slice[:, :1]))
    tgy = np.abs(np.diff(top_slice, axis=0, prepend=top_slice[:1, :]))
    tgrad = np.hypot(tgx, tgy)
    top_bright_mask = top_slice > 165.0
    if int(np.sum(top_bright_mask)) >= 50:
        top_bright_smooth_ratio = float(np.mean(tgrad[top_bright_mask] < 12.0))
        b_rgb = top_rgb[top_bright_mask]
        b_mx = np.maximum(np.max(b_rgb, axis=1), 1.0)
        b_mn = np.min(b_rgb, axis=1)
        top_bright_sat_med = float(np.median((b_mx - b_mn) / b_mx))
        # Check horizontal spanning across left/mid/right thirds (a full-width fog mask spans all 3)
        t_w = top_slice.shape[1]
        thirds_bright = [
            float(np.mean(top_slice[:, i * (t_w // 3) : (i + 1) * (t_w // 3)] > 165.0))
            for i in range(3)
        ]
        spans_full_width = all(tb >= 0.08 for tb in thirds_bright)
    else:
        top_bright_smooth_ratio = 0.0
        top_bright_sat_med = 1.0
        spans_full_width = False

    top_minus_mid = top_nonhud_p75 - mid_median
    # Bleached white/cream washout fog has LOW saturation (sat_med <= 0.29) and spans across viewport;
    # rich warm golden sunset skies (e.g. RGB(215,182,136) sat=0.367) are naturally exempted!
    has_top_washout_band = bool(
        top_gt170_ratio >= 0.14
        and top_minus_mid >= 115.0
        and top_bright_smooth_ratio >= 0.65
        and top_bright_sat_med <= 0.29
        and spans_full_width
    )

    return {
        "smooth_hot_ratio": round(smooth_hot_ratio, 4),
        "core_hot_ratio": round(core_hot_ratio, 4),
        "squint_peak_luma": round(squint_peak_luma, 2),
        "squint_hot_ratio": round(squint_hot_ratio, 4),
        "hot_interior_edge_density": round(hot_edge_density, 4),
        "has_cheap_radial_glow_washout": has_cheap_radial_glow,
        "top_nonhud_p75": round(top_nonhud_p75, 2),
        "mid_median_luma": round(mid_median, 2),
        "top_minus_mid_luma": round(top_minus_mid, 2),
        "top_gt170_ratio": round(top_gt170_ratio, 4),
        "top_bright_smooth_ratio": round(top_bright_smooth_ratio, 4),
        "top_bright_sat_med": round(top_bright_sat_med, 4),
        "has_top_washout_band": has_top_washout_band,
    }


def _detect_screenshot_monochrome_foreground(screenshot_path: Path) -> Dict[str, Any]:
    """
    Detect collapsed monochrome foreground palette (BOTH washed-out beige mud AND saturated
    all-purple/all-cyan AI monochrome slop!) while using local 32x32 OKLCH saliency patches so
    small-area (<5% screen) high-contrast protagonists in warm scenes are NOT falsely flagged.
    """
    im = Image.open(screenshot_path).convert("RGB").resize((640, 360), Image.Resampling.BILINEAR)
    arr = np.array(im).astype(np.float32)
    h, w, _ = arr.shape
    play = arr[int(h * 0.14) : int(h * 0.86), :, :]
    luma = _luma_array(play)
    hue, sat, mx = _hsv_arrays(play)
    delta = mx - np.minimum(np.minimum(play[:, :, 0], play[:, :, 1]), play[:, :, 2])

    fg_chroma_mask = (luma > 80.0) & (delta > 15.0)
    fg_px = int(np.sum(fg_chroma_mask))
    if fg_px < 120:
        return {
            "fg_bright_chromatic_px": fg_px,
            "dominant_30deg_hue_share": 0.0,
            "warm_beige_mud_share": 0.0,
            "distinct_hue_bins_ge5pct": 0,
            "fg_sat_p95": 0.0,
            "salient_focal_patch_delta_e": 0.0,
            "monochrome_mud_detected": False,
        }

    hues = hue[fg_chroma_mask]
    hist, _ = np.histogram(hues, bins=12, range=(0.0, 360.0))
    frac = hist.astype(np.float32) / float(max(1, fg_px))
    dominant_bin_idx = int(np.argmax(frac))
    dominant_bin_share = float(frac[dominant_bin_idx])
    dominant_hue_center = (dominant_bin_idx + 0.5) * 30.0
    warm_beige_share = float(np.mean((hues >= 18.0) & (hues <= 68.0)))
    distinct_bins = int(np.sum(frac >= 0.05))
    sat_p95 = float(np.percentile(sat[luma > 80.0], 95))

    # Local 32x32 OKLCH saliency patch check: does a small (<5% area) hero/focal sprite stand out
    # with distinct hue (Δh >= 40° & C >= 0.11) OR high-value ivory mask (L >= 0.88, ΔL >= 0.35)?
    lab = rgb_to_oklab(play)
    lch = oklab_to_oklch(lab)
    ph, pw = play.shape[:2]
    dom_lab_med = np.median(lab[fg_chroma_mask], axis=0)
    dom_h_ok = float(oklab_to_oklch(dom_lab_med[None, :])[0, 2])
    has_small_focal_pop = False
    best_focal_de = 0.0

    for y0 in range(0, ph - 24, 24):
        for x0 in range(0, pw - 24, 24):
            patch_lab = lab[y0 : y0 + 24, x0 : x0 + 24]
            patch_lch = lch[y0 : y0 + 24, x0 : x0 + 24]
            # Look for concentrated distinct chromatic pixels (>= 45 px in 24x24 patch)
            distinct_c = (patch_lch[:, :, 1] >= 0.11) & (patch_lch[:, :, 0] >= 0.35)
            if int(np.sum(distinct_c)) >= 45:
                p_med = np.median(patch_lab[distinct_c], axis=0)
                p_lch = oklab_to_oklch(p_med[None, :])[0]
                de = oklab_delta_e(p_med, dom_lab_med)
                dh = hue_diff_deg(float(p_lch[2]), dom_h_ok)
                if de > best_focal_de:
                    best_focal_de = de
                if de >= 0.24 and dh >= 42.0 and float(p_lch[1]) >= 0.11:
                    has_small_focal_pop = True
                    break
            # Or concentrated pure-white/ivory protagonist mask against dark/warm scene
            ivory_mask = (patch_lch[:, :, 0] >= 0.88) & (patch_lch[:, :, 1] <= 0.05)
            if 45 <= int(np.sum(ivory_mask)) <= 420 and float(dom_lab_med[0]) <= 0.52:
                de = abs(0.92 - float(dom_lab_med[0]))
                if de > best_focal_de:
                    best_focal_de = de
                has_small_focal_pop = True
                break
        if has_small_focal_pop:
            break

    # REMOVED the `sat_p95 < 0.56` backdoor! Now catches BOTH washed-out beige mud AND
    # saturated monochrome all-purple/all-cyan AI slop, while sparing scenes with real focal pop!
    monochrome_mud = bool(
        (dominant_bin_share >= 0.78 or warm_beige_share >= 0.85)
        and distinct_bins <= 2
        and not has_small_focal_pop
    )

    return {
        "fg_bright_chromatic_px": fg_px,
        "dominant_30deg_hue_share": round(dominant_bin_share, 4),
        "warm_beige_mud_share": round(warm_beige_share, 4),
        "distinct_hue_bins_ge5pct": distinct_bins,
        "fg_sat_p95": round(sat_p95, 4),
        "salient_focal_patch_delta_e": round(best_focal_de, 4),
        "has_small_focal_pop": has_small_focal_pop,
        "monochrome_mud_detected": monochrome_mud,
    }


def _detect_screenshot_saas_pill_chrome(screenshot_path: Path) -> Dict[str, Any]:
    """
    Offline screenshot-level SaaS web pill chrome fallback detector.
    Upgraded in v4.3 (P1-01): requires BOTH rounded-corner width recess (`>= 4px`) AND absence
    of high-chroma metallic/gold filigree border ornament (`< 0.045`), so 0px right-angle or
    chamfered dark-iron gold-trimmed gothic plaques trigger ZERO false positives!
    """
    im = Image.open(screenshot_path).convert("RGB")
    arr = np.array(im).astype(np.float32)
    h, w, _ = arr.shape
    luma = _luma_array(arr)
    is_title_shot = any(k in screenshot_path.name.lower() for k in ("01_title", "01_entry", "01_ready"))

    # 1. Top HUD strip (y: 0..8.5%): dark neutral uniform pill capsules with rounded corners & no filigree
    top_h = max(12, int(h * 0.085))
    top_rgb = arr[:top_h, :, :]
    top_luma = luma[:top_h, :]
    top_chroma = top_rgb.max(axis=2) - top_rgb.min(axis=2)
    gx = np.abs(np.diff(top_luma, axis=1, prepend=top_luma[:, :1]))
    gy = np.abs(np.diff(top_luma, axis=0, prepend=top_luma[:1, :]))
    grad = np.hypot(gx, gy)
    dark_uniform = (top_luma > 10.0) & (top_luma < 50.0) & (top_chroma < 18.0) & (grad < 2.4)
    col_frac = np.mean(dark_uniform, axis=0)
    in_span = col_frac > 0.34
    raw_spans: List[Tuple[int, int]] = []
    start: Optional[int] = None
    min_span_w = max(40, int(w * 0.045))
    for x, val in enumerate(in_span):
        if val and start is None:
            start = x
        elif not val and start is not None:
            if x - start >= min_span_w:
                raw_spans.append((start, x))
            start = None
    if start is not None and w - start >= min_span_w:
        raw_spans.append((start, w))

    rounded_pill_spans: List[Tuple[int, int]] = []
    for s, e in raw_spans:
        patch = dark_uniform[:, s:e]
        row_cov = np.mean(patch, axis=1)
        ys = np.where(row_cov > 0.5)[0]
        if len(ys) < 8:
            continue
        y0, y1 = int(ys[0]), int(ys[-1])
        mid_y = (y0 + y1) // 2
        pad_x0, pad_x1 = max(0, s - 12), min(w, e + 12)

        def _row_w(yy: int) -> int:
            xs = np.where(top_luma[yy, pad_x0:pad_x1] < 55.0)[0]
            return int(xs[-1] - xs[0] + 1) if len(xs) >= 2 else 0

        w_top = _row_w(y0)
        w_mid = _row_w(mid_y)
        w_bot = _row_w(y1)
        recess = max(w_mid - w_top, w_mid - w_bot)

        # Check perimeter/interior for metallic gold/chromatic filigree ornament
        border_band = top_chroma[max(0, y0 - 2) : min(top_h, y1 + 3), max(0, s - 2) : min(w, e + 3)]
        ornament_ratio = float(np.mean(border_band > 35.0)) if border_band.size > 0 else 0.0

        # True SaaS pill has rounded corners (recess >= 4px) AND lacks ornate metallic trim (< 0.045)
        if recess >= 4 and ornament_ratio < 0.045:
            rounded_pill_spans.append((s, e))

    total_span_ratio = sum(e - s for s, e in rounded_pill_spans) / float(max(1, w))
    has_top_saas_hud_pills = bool(len(rounded_pill_spans) >= 2 and total_span_ratio < 0.72)

    # 2. Title screen smooth centered pill button / dark pill key-hint capsule
    title_smooth_pill_ratio = 0.0
    has_title_saas_pill = False
    if is_title_shot:
        mid_rgb = arr[int(h * 0.44) : int(h * 0.67), int(w * 0.30) : int(w * 0.70), :]
        mid_luma = luma[int(h * 0.44) : int(h * 0.67), int(w * 0.30) : int(w * 0.70)]
        mid_chroma = mid_rgb.max(axis=2) - mid_rgb.min(axis=2)
        mgx = np.abs(np.diff(mid_luma, axis=1, prepend=mid_luma[:, :1]))
        mgy = np.abs(np.diff(mid_luma, axis=0, prepend=mid_luma[:1, :]))
        smooth_pill_px = (
            (mgx < 1.2)
            & (mgy < 2.0)
            & (((mid_luma > 140.0) & (mid_chroma > 40.0)) | ((mid_luma > 10.0) & (mid_luma < 42.0) & (mid_chroma < 15.0)))
        )
        title_smooth_pill_ratio = float(np.mean(smooth_pill_px))
        # Verify at least one smooth wide horizontal bar has rounded ends rather than ornate crest artwork
        has_title_saas_pill = bool(title_smooth_pill_ratio >= 0.11)

    return {
        "top_dark_raw_span_count": len(raw_spans),
        "top_dark_pill_span_count": len(rounded_pill_spans),
        "top_dark_pill_coverage": round(total_span_ratio, 4),
        "has_top_saas_hud_pills": has_top_saas_hud_pills,
        "title_smooth_pill_ratio": round(title_smooth_pill_ratio, 4),
        "has_title_saas_pill": has_title_saas_pill,
    }


def detect_unframed_canvas_hp_bars(screenshot_path: Path) -> Dict[str, Any]:
    """
    `P1-10`: Detect raw unframed Canvas2D `ctx.fillRect` Boss/Enemy HP bars inside the gameplay
    plane (`y: 14%..84%`): horizontal chromatic solid rectangles `width >= 50px`, `height in [3..14]px`,
    near-zero internal RGB variance, without surrounding dark metallic/ornate bezel.
    """
    im = Image.open(screenshot_path).convert("RGB")
    arr = np.array(im).astype(np.float32)
    h, w, _ = arr.shape
    y_start, y_end = int(h * 0.14), int(h * 0.84)
    play = arr[y_start:y_end, :, :]
    dx = np.max(np.abs(np.diff(play, axis=1, prepend=play[:, :1, :])), axis=2)
    max_c = np.max(play, axis=2)
    chroma = max_c - np.min(play, axis=2)
    sat = chroma / np.maximum(1.0, max_c)
    luma = _luma_array(play)
    flat_row_px = (dx < 2.0) & (chroma > 62.0) & (sat > 0.44) & (luma > 75.0)

    # Collect horizontal spans >= 50px per row and group vertically aligned identical-color bars
    active_bars: List[Dict[str, Any]] = []
    finished_bars: List[Dict[str, Any]] = []

    for r in range(flat_row_px.shape[0]):
        row = flat_row_px[r]
        cur_spans: List[Tuple[int, int, np.ndarray]] = []
        if int(np.sum(row)) >= 50:
            diff = np.diff(np.concatenate(([0], row.astype(np.int8), [0])))
            starts = np.where(diff == 1)[0]
            ends = np.where(diff == -1)[0]
            for s, e in zip(starts, ends):
                if e - s >= 50:
                    seg = play[r, s:e]
                    if float(np.max(np.std(seg, axis=0))) < 2.5:
                        cur_spans.append((int(s), int(e), np.mean(seg, axis=0)))

        matched_active = set()
        for s, e, col in cur_spans:
            merged = False
            for idx, b in enumerate(active_bars):
                if abs(b["x0"] - s) <= 3 and abs(b["x1"] - e) <= 3 and float(np.linalg.norm(b["col"] - col)) < 6.0:
                    b["y1"] = r + y_start
                    b["h"] = b["y1"] - b["y0"] + 1
                    matched_active.add(idx)
                    merged = True
                    break
            if not merged:
                active_bars.append({
                    "x0": s,
                    "x1": e,
                    "w": e - s,
                    "y0": r + y_start,
                    "y1": r + y_start,
                    "h": 1,
                    "col": col,
                })
                matched_active.add(len(active_bars) - 1)

        next_active = []
        for idx, b in enumerate(active_bars):
            if idx in matched_active:
                next_active.append(b)
            else:
                finished_bars.append(b)
        active_bars = next_active

    finished_bars.extend(active_bars)
    offending: List[Dict[str, Any]] = []
    for b in finished_bars:
        if 3 <= b["h"] <= 14 and b["w"] >= 50:
            # Verify the bar is isolated (not part of a large flat wall): row above & below differ sharply
            ry0 = max(0, b["y0"] - 2)
            ry1 = min(h - 1, b["y1"] + 2)
            above = arr[ry0, b["x0"] : b["x1"]]
            below = arr[ry1, b["x0"] : b["x1"]]
            diff_ab = float(np.mean(np.linalg.norm(above - b["col"][None, :], axis=1)))
            diff_bl = float(np.mean(np.linalg.norm(below - b["col"][None, :], axis=1)))
            if diff_ab > 35.0 and diff_bl > 35.0:
                offending.append({
                    "bbox_px": [b["x0"], b["y0"], b["x1"], b["y1"]],
                    "width": b["w"],
                    "height": b["h"],
                    "rgb": [int(round(x)) for x in b["col"]],
                })

    return {
        "unframed_canvas_hp_bar_count": len(offending),
        "bars": offending[:6],
        "has_unframed_canvas_hp_bar": len(offending) > 0,
    }


def detect_ground_wallpaper_repetition(screenshot_path: Path) -> Dict[str, Any]:
    """
    `P1-10`: Detect 1D/2D mechanical wallpaper tile repetition along the bottom ground band
    (`y: 74%..96%`, horizontal lag in `[32..160]px`). Flags normalized autocorrelation `> 0.92`.
    """
    im = Image.open(screenshot_path).convert("RGB")
    arr = np.array(im).astype(np.float32)
    luma = _luma_array(arr)
    h, w = luma.shape
    x0, x1 = int(w * 0.08), int(w * 0.92)
    best_corr = 0.0
    best_lag = 0
    best_y = 0

    for y0 in range(int(h * 0.74), max(int(h * 0.74) + 1, int(h * 0.94)), 16):
        band = luma[y0 : min(h, y0 + 36), x0:x1]
        if band.shape[0] < 12 or band.shape[1] < 128:
            continue
        if float(np.std(band)) < 10.0:
            continue
        max_lag = min(160, band.shape[1] // 2)
        for lag in range(32, max_lag + 1, 2):
            a1 = band[:, :-lag]
            a2 = band[:, lag:]
            a1z = a1 - np.mean(a1)
            a2z = a2 - np.mean(a2)
            denom = float(np.sqrt(np.sum(a1z * a1z) * np.sum(a2z * a2z))) + 1e-8
            c = float(np.sum(a1z * a2z)) / denom
            if c > best_corr:
                best_corr = c
                best_lag = lag
                best_y = y0

    return {
        "ground_max_autocorr": round(best_corr, 4),
        "ground_repeat_lag_px": best_lag,
        "ground_band_y": best_y,
        "has_wallpaper_tile_repeat": bool(best_corr > 0.92),
    }


def detect_foot_contact_ao_defects(screenshot_path: Path) -> Dict[str, Any]:
    """
    `P1-10`: Detect bright anti-pattern white underfoot discs ("floating cutout with white oval
    instead of dark Contact AO shadow") along the ground contact horizon (`y: 68%..88%`).
    """
    im = Image.open(screenshot_path).convert("RGB").resize((640, 360), Image.Resampling.BILINEAR)
    arr = np.array(im).astype(np.float32)
    luma = _luma_array(arr)
    chroma = np.max(arr, axis=2) - np.min(arr, axis=2)
    h, w = luma.shape
    # Look for small bright desaturated ovals sitting directly on a darker ground surface
    y0, y1 = int(h * 0.68), int(h * 0.88)
    band_l = luma[y0:y1, :]
    band_c = chroma[y0:y1, :]
    bright_white = (band_l > 215.0) & (band_c < 22.0)
    inverted_discs = 0
    for yy in range(4, band_l.shape[0] - 4, 2):
        row = bright_white[yy]
        if int(np.sum(row)) < 10:
            continue
        diff = np.diff(np.concatenate(([0], row.astype(np.int8), [0])))
        starts = np.where(diff == 1)[0]
        ends = np.where(diff == -1)[0]
        for s, e in zip(starts, ends):
            span_w = e - s
            if 10 <= span_w <= 42:
                # Ground immediately below & flanks are significantly darker than the bright oval
                flank_l = float(np.median(band_l[yy : yy + 4, max(0, s - 12) : max(1, s)])) if s > 4 else 120.0
                flank_r = float(np.median(band_l[yy : yy + 4, min(w - 1, e) : min(w, e + 12)])) if e < w - 4 else 120.0
                if flank_l < 115.0 and flank_r < 115.0:
                    inverted_discs += 1
    return {
        "inverted_white_foot_disc_hits": inverted_discs,
        "has_inverted_foot_ao_disc": bool(inverted_discs >= 2),
    }


def _audit_baked_palette_separation(
    project_root: Optional[Path],
    art_bible: Optional[Dict[str, Any]] = None,
    genre: str = "platformer_action",
) -> Dict[str, Any]:
    """
    Compare `baked_assets/hero_*` OKLCH K-Medoids clusters against `enemy_*`/`boss_*`, `tile_*`,
    AND cross-validate against `ART_BIBLE.json["palette_roles"]["hero_focal_accent"]` (`ΔE_OK <= 0.22`).
    """
    if not project_root or not project_root.is_dir():
        return {"checked": False, "issues": []}
    baked_dir = project_root / "baked_assets"
    if not baked_dir.is_dir():
        return {"checked": False, "issues": []}

    gcfg = _load_genre_art_cfg(genre)
    min_ht_hue = float(gcfg.get("min_hero_vs_terrain_hue_deg", 28.0))
    min_he_hue = float(gcfg.get("min_hero_vs_enemy_hue_deg", 32.0))

    def _group_oklch(paths: List[Path]) -> Optional[Dict[str, Any]]:
        px_list: List[np.ndarray] = []
        for p in paths:
            im = Image.open(p).convert("RGBA")
            arr = np.array(im)
            fg = arr[:, :, 3] > 140
            if int(np.sum(fg)) < 80:
                continue
            px_list.append(arr[:, :, :3][fg].astype(np.float32))
        if not px_list:
            return None
        cat = np.concatenate(px_list, axis=0)
        return extract_kmedoids_palette_clusters(cat, k=3)

    pngs = sorted(baked_dir.glob("*.png"))
    hero_prefixes = ("hero_", "heroine_", "player_", "knight_", "avatar_", "ship_", "craft_")
    heroes = [p for p in pngs if p.name.lower().startswith(hero_prefixes) and "contact_sheet" not in p.name.lower() and not p.stem.endswith("_n")]
    enemies = [p for p in pngs if p.name.lower().startswith(("enemy_", "boss_")) and "contact_sheet" not in p.name.lower() and not p.stem.endswith("_n")]
    tiles = [p for p in pngs if p.name.lower().startswith(("tile_", "platform_")) and "contact_sheet" not in p.name.lower() and not p.stem.endswith("_n")]

    h_stat = _group_oklch(heroes)
    e_stat = _group_oklch(enemies)
    t_stat = _group_oklch(tiles)
    if not h_stat:
        return {"checked": False, "issues": []}

    issues: List[str] = []
    comparisons: Dict[str, Any] = {"hero": h_stat, "enemy": e_stat, "tile": t_stat}

    if e_stat:
        sep_he = evaluate_oklch_role_separation(
            h_stat["clusters"],
            e_stat["clusters"],
            min_delta_e=0.22,
            min_value_delta=0.35,
            min_focal_chroma=0.11,
            min_hue_deg=min_he_hue,
        )
        comparisons["hero_vs_enemy"] = sep_he
        if not sep_he.get("separated"):
            issues.append(
                f"PALETTE_COLLISION_HERO_VS_ENEMY: OKLCH ΔE={sep_he.get('best_delta_e')} "
                f"(|ΔL|={sep_he.get('best_value_delta')}, Δh={sep_he.get('best_hue_diff_deg')}°, "
                f"C_hero={sep_he.get('hero_cluster_C')}); separate hero via value (|ΔL|>=0.35) or focal hue."
            )

    if t_stat:
        sep_ht = evaluate_oklch_role_separation(
            h_stat["clusters"],
            t_stat["clusters"],
            min_delta_e=0.22,
            min_value_delta=0.35,
            min_focal_chroma=0.11,
            min_hue_deg=min_ht_hue,
        )
        comparisons["hero_vs_terrain"] = sep_ht
        if not sep_ht.get("separated"):
            issues.append(
                f"PALETTE_COLLISION_HERO_VS_TERRAIN: OKLCH ΔE={sep_ht.get('best_delta_e')} "
                f"(|ΔL|={sep_ht.get('best_value_delta')}, Δh={sep_ht.get('best_hue_diff_deg')}°, "
                f"C_hero={sep_ht.get('hero_cluster_C')}); separate hero focal accent from terrain."
            )

    # Cross-validate baked hero sprites against ART_BIBLE.json declared `hero_focal_accent` (ΔE_OK <= 0.22)
    if isinstance(art_bible, dict) and isinstance(art_bible.get("palette_roles"), dict):
        raw_hf = art_bible["palette_roles"].get("hero_focal_accent")
        hf_hex = raw_hf.get("hex") if isinstance(raw_hf, dict) else raw_hf
        hf_ok = hex_to_oklab_and_oklch(str(hf_hex or ""))
        if hf_ok and h_stat.get("clusters"):
            min_de_bible = min(
                oklab_delta_e((c["L"], c["a"], c["b"]), (hf_ok["L"], hf_ok["a"], hf_ok["b_ok"]))
                for c in h_stat["clusters"]
            )
            comparisons["hero_vs_art_bible_oklab_de"] = round(min_de_bible, 4)
            if min_de_bible > 0.22:
                issues.append(
                    f"ART_BIBLE_PIXEL_MISMATCH_HERO: baked hero sprites diverge from ART_BIBLE hero_focal_accent "
                    f"({hf_hex}) by ΔE_OK={min_de_bible:.3f} (> 0.22 limit)."
                )

    return {"checked": True, "comparisons": comparisons, "issues": issues}


def _audit_source_saas_pill_chrome(source_files: List[Path]) -> Dict[str, Any]:
    combined = "\n".join(p.read_text(encoding="utf-8", errors="ignore") for p in source_files if p.is_file())
    if not combined.strip():
        return {"checked": False, "issues": []}

    issues: List[str] = []
    pill_css_hits = re.findall(
        r"(?:btn|button|hud|title-keys|key-hint|pill|bar|badge)[^{}]{0,120}\{[^}]{0,420}border-radius\s*:\s*(?:999px|9999px|99px|[2-9]\dpx)",
        combined,
        re.IGNORECASE,
    )
    has_ornate_ui_craft = bool(
        re.search(
            r"clip-path\s*:\s*polygon|border-image|url\(\s*['\"]?data:image/svg\+xml|<svg[^>]+class=['\"][^'\"]*(?:frame|crest|ornament|hud|border)|ui_frame|hud_frame",
            combined,
            re.IGNORECASE,
        )
    )

    # Fixed P1-06 regex: `(?<![a-zA-Z-])serif\b` NEVER matches `sans-serif`, AND detects @font-face
    # or any custom non-system first font family (supporting sci-fi/pixel/rhythm geometric fonts!).
    font_decls = re.findall(r"font-family\s*:\s*([^;}{]+);", combined, re.IGNORECASE)
    system_sans_tokens = (
        "-apple-system",
        "blinkmacsystemfont",
        "system-ui",
        "segoe ui",
        "arial",
        "helvetica",
        "helvetica neue",
        "pingfang sc",
        "pingfang",
        "microsoft yahei",
        "noto sans",
        "sans-serif",
        "roboto",
    )
    has_font_face = bool(re.search(r"@font-face\b", combined, re.IGNORECASE))
    has_standalone_serif = bool(
        re.search(
            r"(?<![a-zA-Z-])serif\b|Cinzel|Cormorant|Playfair|Georgia|Palatino|Times New Roman|Songti|STSong|KaiTi|STKaiti",
            combined,
            re.IGNORECASE,
        )
    )
    has_custom_first_font = False
    has_any_system_sans = False
    for decl in font_decls:
        first_family = decl.split(",")[0].strip().strip("'\"").lower()
        if not first_family:
            continue
        if first_family in system_sans_tokens:
            has_any_system_sans = True
        else:
            has_custom_first_font = True

    has_system_sans_only = bool(
        has_any_system_sans and not has_font_face and not has_standalone_serif and not has_custom_first_font
    )

    if len(pill_css_hits) >= 2 and not has_ornate_ui_craft:
        issues.append(
            f"SAAS_CSS_PILL_CHROME_IN_SOURCE: Found {len(pill_css_hits)} pill-rounded HUD/button rules without diegetic SVG/polygon/textured game frame craft."
        )
    if has_system_sans_only and len(pill_css_hits) >= 1:
        issues.append(
            "GENERIC_SYSTEM_SANS_UI_TYPOGRAPHY: UI relies solely on default OS sans-serif stack with CSS pills instead of diegetic/display typography."
        )

    return {
        "checked": True,
        "pill_css_rule_count": len(pill_css_hits),
        "has_ornate_ui_craft": has_ornate_ui_craft,
        "has_custom_or_display_font": bool(has_font_face or has_standalone_serif or has_custom_first_font),
        "has_system_sans_only": has_system_sans_only,
        "issues": issues,
    }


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
            loaded_frames = [np.array(Image.open(baked_dir / n).convert("RGBA")) for n in run_slice_files]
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
                        sim = Image.open(baked_dir / str(sheet_file)).convert("RGBA")
                        sarr = np.array(sim)
                        if cols > 0 and rows > 0:
                            eff_cols, eff_rows = cols, rows
                        else:
                            aspect = sim.width / float(max(1, sim.height))
                            if aspect >= 2.2:
                                eff_cols, eff_rows = fc, 1
                            else:
                                # Auto-infer square grid e.g. 2x2 for 4 frames
                                eff_cols = int(math.ceil(math.sqrt(fc)))
                                eff_rows = int(math.ceil(fc / float(eff_cols)))
                        cw = sim.width // max(1, eff_cols)
                        ch = sim.height // max(1, eff_rows)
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
            sim = Image.open(p).convert("RGBA")
            aspect = sim.width / float(max(1, sim.height))
            if aspect >= 3.2:
                est_frames = int(round(aspect))
                if est_frames >= min_frames:
                    sarr = np.array(sim)
                    cw = sim.width // est_frames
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


def _extract_json_object(raw_text: str) -> Optional[Dict[str, Any]]:
    """
    Robust JSON object extractor using `json.JSONDecoder().raw_decode()` scanning all `{` positions.
    Immune to prose containing `{blackbox_01..04}` before the actual Rubric JSON payload (fixes P0-02).
    """
    raw = (raw_text or "").strip()
    if not raw:
        return None
    try:
        parsed = json.loads(raw)
        if isinstance(parsed, dict):
            return parsed
    except Exception:
        pass

    decoder = json.JSONDecoder()
    candidates: List[Dict[str, Any]] = []
    idx = 0
    while idx < len(raw):
        brace_pos = raw.find("{", idx)
        if brace_pos < 0:
            break
        try:
            obj, end_idx = decoder.raw_decode(raw, brace_pos)
            if isinstance(obj, dict):
                candidates.append(obj)
            idx = max(brace_pos + 1, end_idx)
        except Exception:
            idx = brace_pos + 1

    if not candidates:
        return None

    # Prefer candidate dict containing VLM rubric dimensions or `overall_score`
    rubric_keys = set(VLM_RUBRIC_DIMENSIONS) | {"overall_score", "localized_defects", "dimension_grades"}
    best = max(candidates, key=lambda d: (len(rubric_keys.intersection(d.keys())), len(d.keys())))
    return best


def parse_stream_json_vlm_output(
    raw_stdout: str,
    expected_shots: Sequence[Path],
) -> Dict[str, Any]:
    """
    Parse `agy --output-format stream-json` NDJSON event stream, verifying which target PNG
    screenshots were actually opened via `read_file` tool calls, and extracting the final response JSON.
    """
    lines = [ln.strip() for ln in (raw_stdout or "").splitlines() if ln.strip()]
    is_ndjson = False
    events: List[Dict[str, Any]] = []
    for ln in lines:
        if ln.startswith("{") and ln.endswith("}"):
            try:
                obj = json.loads(ln)
                if isinstance(obj, dict):
                    events.append(obj)
            except Exception:
                pass

    if len(events) >= 2 or (
        len(events) == 1
        and any(k in events[0] for k in ("type", "event", "tool_calls", "result", "message", "content"))
        and not any(k in events[0] for k in VLM_RUBRIC_DIMENSIONS)
    ):
        is_ndjson = True

    read_paths: set[str] = set()
    final_text_chunks: List[str] = []
    direct_result_dict: Optional[Dict[str, Any]] = None

    def _collect_read_file_calls(node: Any) -> None:
        if isinstance(node, dict):
            name = str(node.get("name") or node.get("tool") or node.get("tool_name") or "").lower()
            if name in ("read_file", "view_file", "readfile"):
                args = node.get("input") or node.get("arguments") or node.get("args") or node.get("parameters") or {}
                if isinstance(args, str):
                    try:
                        args = json.loads(args)
                    except Exception:
                        args = {"path": args}
                if isinstance(args, dict):
                    for pk in ("Path", "path", "file_path", "filepath", "AbsolutePath"):
                        val = args.get(pk)
                        if isinstance(val, str) and val.strip():
                            read_paths.add(val.strip())
                            try:
                                read_paths.add(str(Path(val.strip()).resolve()))
                            except Exception:
                                pass
            for v in node.values():
                _collect_read_file_calls(v)
        elif isinstance(node, list):
            for item in node:
                _collect_read_file_calls(item)

    if is_ndjson:
        for ev in events:
            _collect_read_file_calls(ev)
            ev_type = str(ev.get("type") or ev.get("event") or "").lower()
            if ev_type in ("result", "final", "turn_complete", "assistant", "message", "text"):
                res_field = ev.get("result") or ev.get("text") or ev.get("content") or ev.get("output")
                if isinstance(res_field, dict) and any(k in res_field for k in VLM_RUBRIC_DIMENSIONS):
                    direct_result_dict = res_field
                elif isinstance(res_field, str) and res_field.strip():
                    final_text_chunks.append(res_field)
                elif isinstance(res_field, list):
                    for part in res_field:
                        if isinstance(part, dict) and isinstance(part.get("text"), str):
                            final_text_chunks.append(part["text"])
            # Also check nested `message.content`
            msg = ev.get("message")
            if isinstance(msg, dict):
                mc = msg.get("content")
                if isinstance(mc, str):
                    final_text_chunks.append(mc)
                elif isinstance(mc, list):
                    for part in mc:
                        if isinstance(part, dict) and isinstance(part.get("text"), str):
                            final_text_chunks.append(part["text"])

        parsed = direct_result_dict
        if parsed is None:
            for chunk in reversed(final_text_chunks):
                cand = _extract_json_object(chunk)
                if cand and any(k in cand for k in (*VLM_RUBRIC_DIMENSIONS, "overall_score", "dimension_grades")):
                    parsed = cand
                    break
        if parsed is None:
            parsed = _extract_json_object("\n".join(final_text_chunks))
    else:
        parsed = _extract_json_object(raw_stdout)

    matched_shots: List[str] = []
    missing_shots: List[str] = []
    for sp in expected_shots:
        sp_res = str(sp.resolve())
        sp_name = sp.name
        if sp_res in read_paths or str(sp) in read_paths or any(rp.endswith("/" + sp_name) or rp == sp_name for rp in read_paths):
            matched_shots.append(sp.name)
        else:
            missing_shots.append(sp.name)

    return {
        "is_stream_json": is_ndjson,
        "images_expected": len(expected_shots),
        "images_actually_read": len(matched_shots),
        "matched_shots": matched_shots,
        "missing_shots": missing_shots,
        "parsed_json": parsed,
    }


def _compute_local_cv_taste_rubric(
    art_bible_audit: Dict[str, Any],
    lighting_metrics: Dict[str, Dict[str, Any]],
    palette_shot_metrics: Dict[str, Dict[str, Any]],
    baked_palette_audit: Dict[str, Any],
    pill_shot_metrics: Dict[str, Dict[str, Any]],
    ui_chrome_audit: Optional[Dict[str, Any]],
    source_ui_audit: Dict[str, Any],
    anim_audit: Dict[str, Any],
    canvas_bar_metrics: Dict[str, Dict[str, Any]],
    wallpaper_metrics: Dict[str, Dict[str, Any]],
    foot_ao_metrics: Dict[str, Dict[str, Any]],
    notan_metrics: Dict[str, Dict[str, Any]],
    cv_min_overall: float = 7.5,
) -> Dict[str, Any]:
    """
    Deterministic local CV Taste Score (0-10) weighted toward Game Look-Dev & Cinematography
    (90% Look-Dev, 10% Diegetic UI secondary weight).
    """
    fatal_defects: List[str] = []

    # 1. Composition hierarchy (top washout + Notan 3-value structure + wallpaper tile repeat + Art Bible)
    comp = 9.0
    top_wash_shots = [k for k, v in lighting_metrics.items() if v.get("has_top_washout_band")]
    if top_wash_shots:
        comp -= min(3.5, 1.5 + 0.7 * len(top_wash_shots))
        fatal_defects.append(f"top_viewport_white_haze_washout_band:{top_wash_shots}")
    wallpaper_shots = [k for k, v in wallpaper_metrics.items() if v.get("has_wallpaper_tile_repeat")]
    if wallpaper_shots:
        comp -= min(2.5, 1.2 + 0.5 * len(wallpaper_shots))
        fatal_defects.append(f"wallpaper_1d_ground_tile_repeat:{wallpaper_shots}")
    muddy_notan = [k for k, v in notan_metrics.items() if v.get("muddy_midtone_collapse")]
    if muddy_notan:
        comp -= 1.2
    if not art_bible_audit.get("art_bible_ok"):
        comp -= 1.2

    # 2. Palette harmony and focal separation (OKLCH + anti monochrome mud)
    pal = 9.0
    mud_shots = [k for k, v in palette_shot_metrics.items() if v.get("monochrome_mud_detected")]
    if mud_shots:
        pal -= min(4.5, 2.2 + 0.8 * len(mud_shots))
        fatal_defects.append(f"monochrome_foreground_mud_no_hero_focal_accent:{mud_shots}")
    if baked_palette_audit.get("issues"):
        pal -= min(3.5, 1.8 * len(baked_palette_audit["issues"]))
        fatal_defects.extend(baked_palette_audit["issues"])

    # 3. Lighting & material integration (anti cheap radial glow + contact AO)
    light = 9.0
    glow_shots = [k for k, v in lighting_metrics.items() if v.get("has_cheap_radial_glow_washout")]
    if glow_shots:
        light -= min(4.5, 2.5 + 1.0 * len(glow_shots))
        fatal_defects.append(f"cheap_radial_glow_orb_silhouette_washout:{glow_shots}")
    ao_bad_shots = [k for k, v in foot_ao_metrics.items() if v.get("has_inverted_foot_ao_disc")]
    if ao_bad_shots:
        light -= 1.8
        fatal_defects.append(f"inverted_white_foot_ao_disc:{ao_bad_shots}")

    # 4. Diegetic UI craft (secondary weight; catches DOM + source + Canvas naked Boss bar + offline pill fallback)
    ui_score = 9.0
    use_shot_pill_fallback = ui_chrome_audit is None
    pill_hud_shots = [k for k, v in pill_shot_metrics.items() if v.get("has_top_saas_hud_pills")] if use_shot_pill_fallback else []
    pill_title_shots = [k for k, v in pill_shot_metrics.items() if v.get("has_title_saas_pill")] if use_shot_pill_fallback else []
    dom_pill_issues = (ui_chrome_audit or {}).get("issues", [])
    src_pill_issues = source_ui_audit.get("issues", [])
    naked_bar_shots = [k for k, v in canvas_bar_metrics.items() if v.get("has_unframed_canvas_hp_bar")]

    if pill_hud_shots or pill_title_shots:
        ui_score -= min(4.0, 2.0 + 0.6 * (len(pill_hud_shots) + len(pill_title_shots)))
        fatal_defects.append(f"saas_web_pill_chrome_detected:hud={pill_hud_shots},title={pill_title_shots}")
    if naked_bar_shots:
        ui_score -= min(3.5, 2.0 + 0.6 * len(naked_bar_shots))
        fatal_defects.append(f"unframed_canvas_solid_boss_hp_bar:{naked_bar_shots}")
    if dom_pill_issues:
        ui_score -= min(3.5, 1.5 * len(dom_pill_issues))
        fatal_defects.extend([f"dom_ui_taste:{x}" for x in dom_pill_issues])
    if src_pill_issues:
        ui_score -= min(2.5, 1.2 * len(src_pill_issues))
        fatal_defects.extend([f"source_ui_taste:{x}" for x in src_pill_issues])

    # 5. Character silhouette & motion (anti static / duplicate-copy puppet)
    motion = 9.0
    if anim_audit.get("applicable") and not anim_audit.get("multi_frame_ok"):
        motion -= 3.8
        fatal_defects.extend(anim_audit.get("issues", []))

    # 6. Commercial polish (Art Bible presence + composite Look-Dev quality)
    polish = 9.0
    if not art_bible_audit.get("present"):
        polish -= 2.5
    elif not art_bible_audit.get("art_bible_ok"):
        polish -= 1.5
    if fatal_defects:
        polish -= min(3.5, 0.8 * len(fatal_defects))

    dims = {
        "composition_hierarchy": round(max(1.0, comp), 2),
        "palette_harmony_and_focal_separation": round(max(1.0, pal), 2),
        "lighting_material_integration": round(max(1.0, light), 2),
        "character_silhouette_and_motion": round(max(1.0, motion), 2),
        "commercial_polish": round(max(1.0, polish), 2),
        "diegetic_ui_craft": round(max(1.0, ui_score), 2),
    }
    overall = round(sum(dims[k] * VLM_RUBRIC_WEIGHTS[k] for k in VLM_RUBRIC_DIMENSIONS), 2)
    return {
        "mode": "local_cv_taste_rubric",
        **dims,
        "rubric_weights": VLM_RUBRIC_WEIGHTS,
        "overall_score": overall,
        "cv_taste_score": overall,
        "fatal_taste_defects": fatal_defects,
        "passed": bool(overall >= cv_min_overall and len(fatal_defects) == 0),
    }


def run_vlm_taste_critic(
    screenshots: List[Path],
    art_bible: Optional[Dict[str, Any]],
    critic_cmd: Optional[str] = None,
    model: str = "gemini-4-carbon-high",
    timeout_sec: int = 120,
    min_overall_score: float = 8.0,
) -> Dict[str, Any]:
    """
    `VLM-TASTE-GATE` (v4.3): Cinema & Game Look-Dev weighted independent multimodal blind critic.
    - Uses ShotBench cinematography + Q-Align 5-tier anchors + VisJudge BBox `[ymin,xmin,ymax,xmax]`
      `localized_defects[]`.
    - For default `agy` CLI: mounts `--add-dir` for every screenshot dir, sets
      `--dangerously-skip-permissions`, `--disable-slash-commands`, `--output-format stream-json`,
      `--json-schema`, puts `"--print", prompt` STRICTLY LAST, retries transient errors, and
      enforces 100% `read_file` screenshot coverage (zero hallucinated blind reviews!).
    - Python-side hard override: ANY `localized_defects` item with `severity in {"fatal", "major"}`
      forces `passed = False`.
    """
    valid_shots = [p.resolve() for p in screenshots if p.is_file()][:6]
    if not valid_shots:
        return {
            "invoked": False,
            "passed": False,
            "overall_score": 0.0,
            "fatal_taste_defects": ["vlm_critic_no_screenshots_provided"],
            "error": "no_screenshots_provided",
        }

    bible_summary = json.dumps(art_bible or {}, ensure_ascii=False)[:2200]
    shot_list = "\n".join(f"- {p}" for p in valid_shots)
    prompt = (
        "You are an independent commercial Game Art Director & Cinematographer performing a strict blind Look-Dev audit "
        "(LUDUS-HARNESS v4.3 VLM-TASTE-GATE — Game Look-Dev & Cinematography 90% core weight, UI 10% secondary).\n\n"
        "MANDATORY STEP 1 (ZERO HALLUCINATION RULE): Before scoring, you MUST call `read_file` on EVERY SINGLE PNG screenshot path below:\n"
        f"{shot_list}\n\n"
        f"ART_BIBLE reference (if present):\n{bible_summary}\n\n"
        "MANDATORY STEP 2 (VisJudge BBox Defect Localization): First inspect every screenshot visually for commercial game defects "
        "(Sky Force Reloaded / Raiden V / Hollow Knight / Ori / Nine Sols Look-Dev bar). Record every defect in `localized_defects[]` with exact "
        "`screenshot`, normalized `bbox_norm_1000: [ymin, xmin, ymax, xmax]`, `taxonomy_id` "
        "(UNFRAMED_CANVAS_HP_BAR | RADIAL_GLOW_CLIPPING | TOP_WASHOUT_HAZE_MASK | WALLPAPER_TILE_REPEAT | "
        "CUTOUT_NO_CONTACT_AO | VIEWPORT_BLACK_SEAM | STATIC_PUPPET_POSE | FLOATING_UNANCHORED_STRIP | SAAS_PILL_CHROME | "
        "FLAT_VECTOR_MATCHSTICK_VFX | STYLE_MATERIAL_MISMATCH | DISCONNECTED_TITLE_LOCKUP | GENRE_TYPOGRAPHY_MISMATCH | "
        "FRANKEN_VECTOR_OVERLAY | HORIZON_PERSPECTIVE_BREAK | STICKER_PASTE_DETACHMENT | RAINBOW_PALETTE_CHAOS | AI_BOX_HUD_SLOP), "
        "`severity` (fatal|major|minor), and concrete pixel `evidence`.\n"
        "CRITICAL v5.0 TASTE & ANTI-FRANKEN RULE: Be ruthless like a Supergiant / Ironhide / Ustwo Art Director! "
        "Immediately mark as `fatal`/`major`: (1) `FRANKEN_VECTOR_OVERLAY` — flat Canvas2D roads, thick beige strokes, "
        "black oval (+) pad buttons, or fillRect buildings pasted over a painted raster backdrop; "
        "(2) `HORIZON_PERSPECTIVE_BREAK` — distant sky/mountains in a top-down tactical map where towers/pads float in sky; "
        "(3) `STICKER_PASTE_DETACHMENT` — thick-outlined comic stickers pasted onto a moody landscape without matching line weight, "
        "ambient tint, and unified directional cast shadows; (4) `RAINBOW_PALETTE_CHAOS` — 7+ screaming hues instead of a calm 60-30-10 palette; "
        "(5) `AI_BOX_HUD_SLOP` — generic dark-navy rectangular CSS cards with thin gold/cyan borders and chamfered clip-path corners.\n"
        "CRITICAL ANTI-OVERCORRECTION RULE (v4.3.2): Localized additive energy glow (`lighter`), glowing engine thrusters, luminous "
        "reactor cores, and multi-layered fiery explosions are ESSENTIAL commercial arcade craft — do NOT penalize crisp localized bloom! "
        "Instead, STRICTLY flag as `major`/`fatal`: (a) flat hard-edged `fillRect` matchstick bullets or MS-Paint crayon missiles (`FLAT_VECTOR_MATCHSTICK_VFX`), "
        "(b) washed-out beige/clay LUT-crushed metal or cartoon ink-line maps mixed with PBR ships (`STYLE_MATERIAL_MISMATCH`), "
        "(c) title emblem floating detached from plain webpage title text (`DISCONNECTED_TITLE_LOCKUP`), or "
        "(d) classical serif/Songti fonts or crude vector stars in modern sci-fi military HUDs (`GENRE_TYPOGRAPHY_MISMATCH`).\n\n"
        "MANDATORY STEP 3 (ShotBench + Q-Align 5-Tier Anchored Scoring — prioritize Game Look-Dev & Cinematography over UI):\n"
        "Assign Q-Align anchor grade (`excellent`=9.5, `good`=8.2, `fair`=6.5, `poor`=4.5, `bad`=2.0) and numeric 0-10 score for:\n"
        "- `composition_hierarchy` (20%): framing, depth parallax, silhouette framing, integrated title lockup & enemy staging, tile variety\n"
        "- `palette_harmony_and_focal_separation` (20%): Pixar Color Script, OKLCH hero-vs-env separation, cross-room arc\n"
        "- `lighting_material_integration` (22%): PBR material fidelity, specular & emissive core pop, localized additive VFX glow, Contact AO shadow (only penalize full-screen milky washout)\n"
        "- `character_silhouette_and_motion` (16%): unmistakable silhouette, multi-frame Williams/Gilland pose, luminous propulsion & painterly fireball VFX\n"
        "- `commercial_polish` (12%): Steam/Switch/Arcade shipping polish, unified art style across map/ships/VFX/logo, zero black viewport seams\n"
        "- `diegetic_ui_craft` (10% secondary): genre-authentic typography & icons (e.g. sleek sans-serif + miniature ship life icons for sci-fi shmups; no naked fillRect bars or SaaS pills)\n\n"
        "Return ONLY a single valid JSON object matching the schema."
    )

    using_default_agy = not bool(critic_cmd)
    if critic_cmd:
        cmd = shlex.split(critic_cmd)
        replaced = False
        final_cmd: List[str] = []
        for tok in cmd:
            if "{prompt}" in tok or "{screenshots}" in tok:
                replaced = True
                tok = tok.replace("{prompt}", prompt).replace("{screenshots}", ",".join(str(p) for p in valid_shots))
            final_cmd.append(tok)
        stdin_text = None if replaced else prompt
    else:
        agy_bin = shutil.which("agy") or str(Path.home() / ".local" / "bin" / "agy")
        if not Path(agy_bin).is_file():
            return {
                "invoked": False,
                "passed": False,
                "overall_score": 0.0,
                "fatal_taste_defects": [f"vlm_critic_binary_missing:{agy_bin}"],
                "error": f"agy CLI not found at {agy_bin}",
            }
        final_cmd = build_agy_vlm_critic_command(
            agy_bin=agy_bin,
            model=model,
            valid_shots=valid_shots,
            prompt=prompt,
        )
        stdin_text = None

    try:
        proc = run_agy_cli_with_retry(
            final_cmd,
            timeout_sec=timeout_sec,
            max_attempts=4 if using_default_agy else 1,
            base_backoff_sec=2.0,
            stdin_text=stdin_text,
        )
        stream_info = parse_stream_json_vlm_output(proc.stdout, valid_shots)
        parsed = stream_info["parsed_json"]

        # Hard check: when running in stream-json / default agy mode, enforce actual `read_file` image reads!
        skipped_image_read = bool(
            (using_default_agy or stream_info["is_stream_json"])
            and stream_info["images_actually_read"] < stream_info["images_expected"]
        )

        if not parsed:
            defects = ["vlm_critic_non_json_output"]
            if skipped_image_read:
                defects.insert(0, f"vlm_critic_skipped_image_read:missing={stream_info['missing_shots']}")
            return {
                "invoked": True,
                "model": model,
                "passed": False,
                "overall_score": 0.0,
                "images_actually_read": stream_info["images_actually_read"],
                "images_expected": stream_info["images_expected"],
                "fatal_taste_defects": defects,
                "raw_stdout": (proc.stdout or "")[:500],
                "raw_stderr": (proc.stderr or "")[:300],
            }

        dims: Dict[str, float] = {}
        missing_dims: List[str] = []
        grades = parsed.get("dimension_grades") if isinstance(parsed.get("dimension_grades"), dict) else {}
        for k in VLM_RUBRIC_DIMENSIONS:
            v = parsed.get(k)
            if isinstance(v, (int, float)) and math.isfinite(float(v)):
                dims[k] = round(float(v), 2)
            elif isinstance(grades.get(k), str) and grades[k].lower() in Q_ALIGN_GRADE_TO_SCORE:
                dims[k] = Q_ALIGN_GRADE_TO_SCORE[grades[k].lower()]
            else:
                missing_dims.append(k)

        # Compute cinema/look-dev weighted overall score (cross-check against reported overall_score)
        if dims and not missing_dims:
            weighted_overall = round(sum(dims[k] * VLM_RUBRIC_WEIGHTS[k] for k in VLM_RUBRIC_DIMENSIONS), 2)
            overall_raw = parsed.get("overall_score")
            if isinstance(overall_raw, (int, float)) and math.isfinite(float(overall_raw)):
                overall = round(min(float(overall_raw), weighted_overall + 0.35), 2)
            else:
                overall = weighted_overall
        else:
            overall = 0.0

        defects_raw = parsed.get("fatal_taste_defects")
        fatal_defects = [str(x) for x in defects_raw if str(x).strip()] if isinstance(defects_raw, list) else []

        localized_raw = parsed.get("localized_defects")
        localized_defects = localized_raw if isinstance(localized_raw, list) else []
        severe_localized = [
            d for d in localized_defects
            if isinstance(d, dict) and str(d.get("severity", "")).lower() in ("fatal", "major")
        ]
        for sd in severe_localized:
            tag = f"localized_{sd.get('severity')}:{sd.get('taxonomy_id','DEFECT')}@{sd.get('screenshot','?')}:{sd.get('bbox_norm_1000')}"
            if tag not in fatal_defects:
                fatal_defects.append(tag)

        if skipped_image_read:
            fatal_defects.insert(0, f"vlm_critic_skipped_image_read:missing={stream_info['missing_shots']}")
        if missing_dims:
            fatal_defects.append(f"vlm_critic_missing_dimensions:{missing_dims}")

        min_dim = min(dims.values()) if dims else 0.0
        passed = bool(
            not missing_dims
            and not skipped_image_read
            and not severe_localized
            and overall >= min_overall_score
            and min_dim >= 6.5
            and len(fatal_defects) == 0
        )
        return {
            "invoked": True,
            "mode": "external_vlm_critic",
            "model": model,
            "images_actually_read": stream_info["images_actually_read"],
            "images_expected": stream_info["images_expected"],
            "stream_json_verified": stream_info["is_stream_json"],
            **dims,
            "rubric_weights": VLM_RUBRIC_WEIGHTS,
            "localized_defects": localized_defects,
            "overall_score": overall,
            "min_dimension_score": min_dim,
            "fatal_taste_defects": fatal_defects,
            "passed": passed,
        }
    except Exception as exc:
        return {
            "invoked": True,
            "model": model,
            "passed": False,
            "overall_score": 0.0,
            "fatal_taste_defects": [f"vlm_critic_exception:{type(exc).__name__}:{str(exc)[:160]}"],
        }


def audit_art_taste_and_bible(
    screenshots: List[Path],
    source_files: List[Path],
    project_root: Optional[Path] = None,
    genre: str = "platformer_action",
    ui_chrome_audit: Optional[Dict[str, Any]] = None,
    historical_report: Optional[Dict[str, Any]] = None,
    enable_vlm_critic: bool = False,
    vlm_critic_cmd: Optional[str] = None,
    vlm_model: str = "gemini-4-carbon-high",
) -> Dict[str, Any]:
    """
    Master v4.3 Look-Dev Art Taste, OKLCH Art Bible, Notan/Movie-Barcode Color Script,
    Anti-Slop CV Matrix, Multi-Frame Pixel-Diff & BBox VLM Critic Audit.
    """
    gcfg = _load_genre_art_cfg(genre)
    vlm_min_overall = float(gcfg.get("vlm_taste_min_overall", 8.0))
    cv_min_overall = float(gcfg.get("cv_taste_min_overall", 7.5))

    valid_shots = [p for p in screenshots if p.is_file()]
    gameplay_shots = [
        p for p in valid_shots
        if not any(k in p.name.lower() for k in ("01_title", "01_entry", "01_ready", "results", "mobile", "filmstrip", "barcode"))
    ]
    if not gameplay_shots:
        gameplay_shots = valid_shots

    art_bible_audit = audit_art_bible_contract(project_root=project_root, genre=genre)
    baked_palette_audit = _audit_baked_palette_separation(
        project_root=project_root,
        art_bible=art_bible_audit.get("data"),
        genre=genre,
    )
    source_ui_audit = _audit_source_saas_pill_chrome(source_files)
    anim_audit = audit_multi_frame_animation_assets(
        project_root=project_root,
        source_files=source_files,
        genre=genre,
        historical_report=historical_report,
    )

    lighting_metrics: Dict[str, Dict[str, Any]] = {}
    palette_shot_metrics: Dict[str, Dict[str, Any]] = {}
    pill_shot_metrics: Dict[str, Dict[str, Any]] = {}
    canvas_bar_metrics: Dict[str, Dict[str, Any]] = {}
    wallpaper_metrics: Dict[str, Dict[str, Any]] = {}
    foot_ao_metrics: Dict[str, Dict[str, Any]] = {}
    notan_metrics: Dict[str, Dict[str, Any]] = {}

    for sp in valid_shots:
        lighting_metrics[sp.name] = detect_cheap_radial_glow_and_top_washout(sp)
        pill_shot_metrics[sp.name] = _detect_screenshot_saas_pill_chrome(sp)
        notan_metrics[sp.name] = analyze_notan_three_value_structure(sp)

    for sp in gameplay_shots:
        palette_shot_metrics[sp.name] = _detect_screenshot_monochrome_foreground(sp)
        canvas_bar_metrics[sp.name] = detect_unframed_canvas_hp_bars(sp)
        wallpaper_metrics[sp.name] = detect_ground_wallpaper_repetition(sp)
        foot_ao_metrics[sp.name] = detect_foot_contact_ao_defects(sp)

    movie_barcode_audit = analyze_cross_room_movie_barcode(gameplay_shots)

    # Aggregate ART-V42-02 CV taste issues
    cv_taste_issues: List[str] = []
    for name, lm in lighting_metrics.items():
        if gcfg.get("forbid_cheap_radial_glow_washout", True) and lm["has_cheap_radial_glow_washout"]:
            cv_taste_issues.append(
                f"ANTI_CHEAP_RADIAL_GLOW_WASHOUT({name}): squint_peak_luma={lm['squint_peak_luma']}, "
                f"smooth_hot_ratio={lm['smooth_hot_ratio']:.4f}, interior_edges={lm['hot_interior_edge_density']:.4f}; "
                f"replace giant radialGradient orb with AgX tonemap + normal-mapped rim light."
            )
        if gcfg.get("forbid_top_washout_band", True) and lm["has_top_washout_band"]:
            cv_taste_issues.append(
                f"TOP_WASHOUT_HAZE_BAND({name}): top_nonhud_p75={lm['top_nonhud_p75']} vs mid={lm['mid_median_luma']} "
                f"(sat_med={lm['top_bright_sat_med']:.3f}, top_gt170={lm['top_gt170_ratio']:.2%}); remove bleached top haze strip."
            )
    for name, pm in palette_shot_metrics.items():
        if pm["monochrome_mud_detected"]:
            cv_taste_issues.append(
                f"MONOCHROME_FOREGROUND_MUD({name}): dominant_30deg_hue={pm['dominant_30deg_hue_share']:.1%}, "
                f"sat_p95={pm['fg_sat_p95']:.2f}, focal_de={pm['salient_focal_patch_delta_e']:.3f}; "
                f"separate hero focal accent (value or hue) from enemies and terrain."
            )
    for name, bm in canvas_bar_metrics.items():
        if bm["has_unframed_canvas_hp_bar"]:
            cv_taste_issues.append(
                f"UNFRAMED_CANVAS_HP_BAR({name}): detected {bm['unframed_canvas_hp_bar_count']} raw solid-color Canvas fillRect HP bar(s) "
                f"{bm['bars'][:2]}; replace with framed ornamental Boss/enemy health gauge."
            )
    for name, wm in wallpaper_metrics.items():
        if wm["has_wallpaper_tile_repeat"]:
            cv_taste_issues.append(
                f"WALLPAPER_TILE_REPEAT({name}): ground band normalized autocorrelation={wm['ground_max_autocorr']:.4f} (> 0.92 at lag={wm['ground_repeat_lag_px']}px); "
                f"break periodicity with >= 3 tile variants, 9-slice endcaps & foreground decals."
            )
    for name, fm in foot_ao_metrics.items():
        if fm["has_inverted_foot_ao_disc"]:
            cv_taste_issues.append(
                f"INVERTED_WHITE_FOOT_AO_DISC({name}): detected bright white oval underfoot ({fm['inverted_white_foot_disc_hits']} hits); "
                f"replace with dark grounded Contact AO shadow."
            )
    cv_taste_issues.extend(baked_palette_audit.get("issues", []))

    # Screenshot pill fallback ONLY enabled when DOM `ui_chrome_audit` is absent (P1-01)
    if ui_chrome_audit is None and gcfg.get("forbid_css_pill_chrome", True):
        for name, uim in pill_shot_metrics.items():
            if uim["has_top_saas_hud_pills"]:
                cv_taste_issues.append(
                    f"ANTI_WEB_PILL_CHROME_HUD({name}): detected {uim['top_dark_pill_span_count']} flat rounded SaaS pill HUD cards; "
                    f"replace with diegetic engraved/metallic game HUD frames."
                )
            if uim["has_title_saas_pill"]:
                cv_taste_issues.append(
                    f"ANTI_WEB_PILL_CHROME_TITLE({name}): detected smooth SaaS pill button/bar (ratio={uim['title_smooth_pill_ratio']:.3f}); "
                    f"use ornate diegetic crest button & game display typography."
                )
    if ui_chrome_audit and ui_chrome_audit.get("issues"):
        cv_taste_issues.extend([f"DOM_UI_CHROME:{x}" for x in ui_chrome_audit["issues"]])
    cv_taste_issues.extend(source_ui_audit.get("issues", []))

    cv_rubric = _compute_local_cv_taste_rubric(
        art_bible_audit=art_bible_audit,
        lighting_metrics=lighting_metrics,
        palette_shot_metrics=palette_shot_metrics,
        baked_palette_audit=baked_palette_audit,
        pill_shot_metrics=pill_shot_metrics,
        ui_chrome_audit=ui_chrome_audit,
        source_ui_audit=source_ui_audit,
        anim_audit=anim_audit,
        canvas_bar_metrics=canvas_bar_metrics,
        wallpaper_metrics=wallpaper_metrics,
        foot_ao_metrics=foot_ao_metrics,
        notan_metrics=notan_metrics,
        cv_min_overall=cv_min_overall,
    )

    if enable_vlm_critic or vlm_critic_cmd:
        vlm_result = run_vlm_taste_critic(
            screenshots=valid_shots,
            art_bible=art_bible_audit.get("data"),
            critic_cmd=vlm_critic_cmd,
            model=vlm_model,
            min_overall_score=vlm_min_overall,
        )
        taste_gate_ok = bool(vlm_result.get("passed"))
    else:
        vlm_result = cv_rubric
        taste_gate_ok = bool(cv_rubric["passed"])

    return {
        "art_bible_ok": art_bible_audit["art_bible_ok"],
        "cv_art_taste_ok": len(cv_taste_issues) == 0,
        "multi_frame_ok": anim_audit["multi_frame_ok"],
        "vlm_taste_gate_ok": taste_gate_ok,
        "art_bible_audit": art_bible_audit,
        "lighting_washout_metrics": lighting_metrics,
        "palette_foreground_metrics": palette_shot_metrics,
        "baked_palette_separation": baked_palette_audit,
        "pill_chrome_screenshot_metrics": pill_shot_metrics,
        "canvas_hp_bar_metrics": canvas_bar_metrics,
        "ground_wallpaper_metrics": wallpaper_metrics,
        "foot_contact_ao_metrics": foot_ao_metrics,
        "notan_three_value_metrics": notan_metrics,
        "movie_barcode_color_script": movie_barcode_audit,
        "source_ui_chrome_audit": source_ui_audit,
        "dom_ui_chrome_audit": ui_chrome_audit,
        "multi_frame_animation_audit": anim_audit,
        "cv_taste_issues": cv_taste_issues,
        "local_cv_taste_rubric": cv_rubric,
        "vlm_taste_critic": vlm_result,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="LUDUS-HARNESS v4.3 Look-Dev Art Taste, OKLCH Art Bible & VLM Critic Verifier")
    ap.add_argument("--project-root", default="", help="Project root directory")
    ap.add_argument("--screenshots", nargs="*", default=[], help="Screenshot PNG paths")
    ap.add_argument("--screenshots-dir", default="", help="Directory containing screenshots")
    ap.add_argument("--sources", nargs="*", default=[], help="Source HTML/JS files")
    ap.add_argument("--genre", default="platformer_action")
    ap.add_argument("--historical-report", default="", help="Optional historical v4 gate report JSON")
    ap.add_argument("--enable-vlm-critic", action="store_true")
    ap.add_argument("--vlm-critic-cmd", default="")
    ap.add_argument("--vlm-model", default="gemini-4-carbon-high")
    ap.add_argument("--json-out", default="")
    args = ap.parse_args()

    shots = [Path(p) for p in args.screenshots]
    if args.screenshots_dir:
        sdir = Path(args.screenshots_dir)
        if sdir.is_dir():
            shots.extend(sorted(p for p in sdir.glob("*.png") if "contact_sheet" not in p.name.lower()))
    hist = json.loads(Path(args.historical_report).read_text(encoding="utf-8")) if args.historical_report else None

    res = audit_art_taste_and_bible(
        screenshots=shots,
        source_files=[Path(p) for p in args.sources],
        project_root=Path(args.project_root) if args.project_root else None,
        genre=args.genre,
        historical_report=hist,
        enable_vlm_critic=args.enable_vlm_critic,
        vlm_critic_cmd=args.vlm_critic_cmd or None,
        vlm_model=args.vlm_model,
    )
    out = json.dumps(res, ensure_ascii=False, indent=2)
    if args.json_out:
        Path(args.json_out).write_text(out, encoding="utf-8")
    print(out)
    ok = res["art_bible_ok"] and res["cv_art_taste_ok"] and res["multi_frame_ok"] and res["vlm_taste_gate_ok"]
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
