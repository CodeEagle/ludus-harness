#!/usr/bin/env python3
"""
LUDUS-HARNESS v8.43.0 — Fresh Run-ID Evidence Manifest, 10-Category AAA Visual Scorecard &
Pixel Falsification Gate (`design_v2/verifiers/evidence_manifest_and_scorecard_gate.py`,
Gate ID: `EVIDENCE-SCORECARD-V843-01`)

100% game-agnostic, genre-agnostic verifier adhering strictly to AGENTS.md Iron Laws:
  1. `probe_asset_credentials`: Boolean-only `SET` / `MISSING` check for asset-generation
     API environment variables (NEVER logs, stores, or echoes secret values or substrings).
  2. `audit_gameplay_design_contracts`: Enforces the 3 design-first contracts before coding:
     - Design Brief (`repeat_loop_sec` in `[5, 30]`, `session_escalation_min` in `[1, 5]`)
     - Core Loop Contract (`verb`, `objective`, `pressure`, `reward`, `failure_cost` + code bindings)
     - Encounter Plan (`escalation_beat_sec` in `[20, 60]` + recovery beats)
  3. `measure_screenshot_falsification_metrics`: Pure Pillow + NumPy pixel analyzer computing
     6-bit Shannon `color_entropy_bits`, `dominant_color_share`, Sobel `edge_density`,
     anti-noise `coherent_edge_ratio` (Anti-Goodhart guard against random pixel-noise spoofing),
     and `luminance_contrast_255` (`P95 - P05`).
  4. `evaluate_visual_scorecard_10cat`: Enforces the 10-category `0-3` rubric (`Less-Basic`,
     `Premium`, `Showcase`), all 6 Hard Auto-Fail conditions, and pixel-level falsification of
     inflated self-scores (`SCORECARD_FALSIFIED_BY_PIXELS`).
  5. `audit_evidence_manifest`: Enforces fresh `run_id` per verification pass (rejects stale
     reused `run_id`s), pre-declared `(viewport, state)` slot completeness, duplicate-hash
     screenshot fraud detection across states, and target tier achievement.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import sys
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

import numpy as np
from PIL import Image

GATE_ID = "EVIDENCE-SCORECARD-V843-01"

CREDENTIAL_ENV_KEYS: Tuple[str, ...] = (
    "TRIPO_API_KEY",
    "GEMINI_API_KEY",
    "ELEVENLABS_API_KEY",
    "MESHY_API_KEY",
)

SCORECARD_10_CATEGORIES: Tuple[str, ...] = (
    "art_direction",
    "hero_and_player",
    "obstacles_and_enemies",
    "rewards_and_interactables",
    "world_and_environment",
    "materials_and_textures",
    "lighting_and_render",
    "vfx_and_motion",
    "ui_and_hud",
    "performance_evidence",
)

AUTO_FAIL_CONDITION_KEYS: Tuple[str, ...] = (
    "missing_real_input_active_play_shot",
    "primitive_glow_hero",
    "rectangular_stat_card_hud",
    "fog_darkness_bloom_masking_void",
    "ui_occludes_play_path_or_clips_text",
    "missing_renderer_diagnostics",
)

TIER_RANK: Dict[str, int] = {
    "Below-Floor": 0,
    "Less-Basic": 1,
    "Premium": 2,
    "Showcase": 3,
}

PLACEHOLDER_RUN_IDS = frozenset({"", "todo", "tbd", "test", "default", "run_0", "none", "null", "placeholder"})


def probe_asset_credentials(
    env: Optional[Mapping[str, str]] = None,
    keys: Sequence[str] = CREDENTIAL_ENV_KEYS,
) -> Dict[str, Any]:
    """
    Boolean-only environment credential probe.
    Returns ONLY `'SET'` or `'MISSING'` per key — never exposes secret lengths, prefixes, or values.
    """
    source_env = os.environ if env is None else env
    statuses: Dict[str, str] = {}
    set_count = 0
    for key in keys:
        val = source_env.get(key, "")
        is_set = isinstance(val, str) and len(val.strip()) > 0
        statuses[str(key)] = "SET" if is_set else "MISSING"
        if is_set:
            set_count += 1
    return {
        "checked_keys": list(keys),
        "set_count": set_count,
        "missing_count": len(keys) - set_count,
        "credentials": statuses,
    }


def audit_gameplay_design_contracts(contracts: Mapping[str, Any]) -> Dict[str, Any]:
    """
    Validate the 3 design-first gameplay contracts:
      1. `design_brief`: `repeat_loop_sec` in `[5, 30]`, `session_escalation_min` in `[1, 5]`
      2. `core_loop_contract`: `verb`, `objective`, `pressure`, `reward`, `failure_cost` + `code_bindings`
      3. `encounter_plan`: `escalation_beat_sec` in `[20, 60]` + non-empty `recovery_beats`
    """
    violations: List[str] = []
    if not isinstance(contracts, Mapping):
        return {
            "passed": False,
            "violations": ["GAMEPLAY_CONTRACTS_NOT_OBJECT"],
        }

    brief = contracts.get("design_brief")
    if not isinstance(brief, Mapping):
        violations.append("MISSING_DESIGN_BRIEF_CONTRACT")
    else:
        rep_sec = float(brief.get("repeat_loop_sec", 0.0) or 0.0)
        esc_min = float(brief.get("session_escalation_min", 0.0) or 0.0)
        if not (5.0 <= rep_sec <= 30.0):
            violations.append(f"DESIGN_BRIEF_REPEAT_LOOP_OUT_OF_RANGE:repeat_loop_sec={rep_sec} not in [5, 30]")
        if not (1.0 <= esc_min <= 5.0):
            violations.append(f"DESIGN_BRIEF_ESCALATION_OUT_OF_RANGE:session_escalation_min={esc_min} not in [1, 5]")
        if not str(brief.get("aesthetic_anchor") or "").strip():
            violations.append("DESIGN_BRIEF_MISSING_AESTHETIC_ANCHOR")

    loop = contracts.get("core_loop_contract")
    required_loop_fields = ("verb", "objective", "pressure", "reward", "failure_cost")
    if not isinstance(loop, Mapping):
        violations.append("MISSING_CORE_LOOP_CONTRACT")
    else:
        for field in required_loop_fields:
            if not str(loop.get(field) or "").strip():
                violations.append(f"CORE_LOOP_MISSING_FIELD:{field}")
        bindings = loop.get("code_bindings")
        if not isinstance(bindings, Mapping):
            violations.append("CORE_LOOP_MISSING_CODE_BINDINGS")
        else:
            for field in required_loop_fields:
                if not str(bindings.get(field) or "").strip():
                    violations.append(f"CORE_LOOP_UNBOUND_MECHANIC:{field}")

    enc = contracts.get("encounter_plan")
    if not isinstance(enc, Mapping):
        violations.append("MISSING_ENCOUNTER_PLAN_CONTRACT")
    else:
        beat_sec = float(enc.get("escalation_beat_sec", 0.0) or 0.0)
        if not (20.0 <= beat_sec <= 60.0):
            violations.append(f"ENCOUNTER_PLAN_BEAT_OUT_OF_RANGE:escalation_beat_sec={beat_sec} not in [20, 60]")
        rec_beats = enc.get("recovery_beats")
        if not isinstance(rec_beats, Sequence) or isinstance(rec_beats, (str, bytes)) or len(rec_beats) < 1:
            violations.append("ENCOUNTER_PLAN_MISSING_RECOVERY_BEATS")

    return {
        "passed": len(violations) == 0,
        "violations": violations,
    }


def measure_screenshot_falsification_metrics(image_path: Path | str) -> Dict[str, Any]:
    """
    Compute objective canvas falsification metrics from a captured screenshot:
      - `color_entropy_bits`: 6-bit RGB quantized Shannon entropy (bits)
      - `dominant_color_share`: pixel fraction occupied by the single most frequent color bucket
      - `edge_density`: fraction of pixels with strong Sobel luminance gradient (`>= 24.0` on 0..255 scale)
      - `coherent_edge_ratio`: fraction of edge pixels with `>= 2` 8-connected edge neighbors AND
        local gradient-orientation coherence (distinguishes authored 3D/2D geometry edges from
        Goodhart random pixel noise spoofing!)
      - `luminance_contrast_255`: `P95 - P05` luminance span (`0..255`)
    """
    p = Path(image_path)
    with Image.open(p) as im:
        rgb = np.asarray(im.convert("RGB"), dtype=np.uint8)

    h, w, _ = rgb.shape
    total_px = max(1, h * w)

    # 6-bit RGB (2 bits per channel -> 64 perceptual macro buckets) for dominant_color_share & entropy
    # and 9-bit RGB (3 bits per channel -> 512 buckets) for color_entropy_bits
    q6 = (
        ((rgb[:, :, 0].astype(np.int32) >> 6) << 4)
        | ((rgb[:, :, 1].astype(np.int32) >> 6) << 2)
        | (rgb[:, :, 2].astype(np.int32) >> 6)
    )
    _, counts6 = np.unique(q6, return_counts=True)
    dominant_share = float(counts6.max() / float(total_px)) if counts6.size > 0 else 1.0

    q9 = (
        ((rgb[:, :, 0].astype(np.int32) >> 5) << 6)
        | ((rgb[:, :, 1].astype(np.int32) >> 5) << 3)
        | (rgb[:, :, 2].astype(np.int32) >> 5)
    )
    _, counts9 = np.unique(q9, return_counts=True)
    probs = counts9.astype(np.float64) / float(total_px)
    entropy_bits = float(-np.sum(probs * np.log2(np.maximum(probs, 1e-12))))

    # Rec.709 luminance in [0, 255]
    luma = (
        0.2126 * rgb[:, :, 0].astype(np.float32)
        + 0.7152 * rgb[:, :, 1].astype(np.float32)
        + 0.0722 * rgb[:, :, 2].astype(np.float32)
    )
    p05, p95 = np.percentile(luma, [5.0, 95.0])
    luminance_contrast = float(p95 - p05)

    if h >= 3 and w >= 3:
        gx = (
            -1.0 * luma[:-2, :-2] + 1.0 * luma[:-2, 2:]
            - 2.0 * luma[1:-1, :-2] + 2.0 * luma[1:-1, 2:]
            - 1.0 * luma[2:, :-2] + 1.0 * luma[2:, 2:]
        ) / 4.0
        gy = (
            -1.0 * luma[:-2, :-2] - 2.0 * luma[:-2, 1:-1] - 1.0 * luma[:-2, 2:]
            + 1.0 * luma[2:, :-2] + 2.0 * luma[2:, 1:-1] + 1.0 * luma[2:, 2:]
        ) / 4.0
        gmag = np.hypot(gx, gy)
        edge_mask = gmag >= 20.0
        edge_density = float(np.mean(edge_mask))

        # Anti-Goodhart Gradient Orientation Alignment Check:
        # Authored lines/silhouettes share aligned gradient unit vectors across adjacent pixels,
        # whereas salt-and-pepper / white-noise spoofing produces uncorrelated random gradient angles!
        edge_count = int(np.sum(edge_mask))
        if edge_count > 0 and gmag.shape[0] >= 3 and gmag.shape[1] >= 3:
            denom = np.maximum(gmag, 1e-5)
            ux = gx / denom
            uy = gy / denom
            em_c = edge_mask[1:-1, 1:-1]
            c_count = int(np.sum(em_c))
            if c_count > 0:
                align_acc = np.zeros_like(ux[1:-1, 1:-1])
                nbr_cnt = np.zeros_like(ux[1:-1, 1:-1])
                for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (-1, 1), (1, -1), (1, 1)):
                    ny_s = 1 + dy
                    ny_e = ux.shape[0] - 1 + dy
                    nx_s = 1 + dx
                    nx_e = ux.shape[1] - 1 + dx
                    n_mask = edge_mask[ny_s:ny_e, nx_s:nx_e]
                    dot = np.abs(ux[1:-1, 1:-1] * ux[ny_s:ny_e, nx_s:nx_e] + uy[1:-1, 1:-1] * uy[ny_s:ny_e, nx_s:nx_e])
                    align_acc += np.where(n_mask, dot, 0.0)
                    nbr_cnt += n_mask.astype(np.float32)
                mean_align = align_acc / np.maximum(nbr_cnt, 1.0)
                coherent = em_c & (nbr_cnt >= 2.0) & (mean_align >= 0.72)
                coherent_ratio = float(np.sum(coherent)) / float(c_count)
            else:
                coherent_ratio = 0.0
        else:
            coherent_ratio = 0.0
    else:
        edge_density = 0.0
        coherent_ratio = 0.0

    return {
        "width": int(w),
        "height": int(h),
        "color_entropy_bits": round(entropy_bits, 4),
        "dominant_color_share": round(dominant_share, 4),
        "edge_density": round(edge_density, 4),
        "coherent_edge_ratio": round(coherent_ratio, 4),
        "luminance_contrast_255": round(luminance_contrast, 2),
    }


def classify_scorecard_tier(scores: Mapping[str, float], has_auto_fail: bool) -> str:
    if has_auto_fail:
        return "Below-Floor"
    vals = [float(scores[k]) for k in SCORECARD_10_CATEGORIES]
    min_score = min(vals)
    avg_score = sum(vals) / float(len(vals))
    count_threes = sum(1 for v in vals if v >= 3.0 - 1e-6)

    if min_score >= 2.0 and count_threes >= 6 and avg_score >= 2.7 - 1e-6:
        return "Showcase"
    if min_score >= 2.0 and avg_score >= 2.3 - 1e-6:
        return "Premium"
    if min_score >= 1.0 and avg_score >= 1.6 - 1e-6:
        return "Less-Basic"
    return "Below-Floor"


def evaluate_visual_scorecard_10cat(
    scorecard: Mapping[str, Any],
    *,
    auto_fail_flags: Optional[Mapping[str, bool]] = None,
    measured_shots: Optional[Sequence[Mapping[str, Any]]] = None,
    target_tier: str = "Premium",
    clean_minimal_composition: bool = False,
    minimal_composition_rationale: str = "",
) -> Dict[str, Any]:
    """
    Validate the 10-category `0-3` AAA Visual Scorecard, check the 6 Hard Auto-Fail conditions,
    and cross-falsify self-claimed scores against real pixel measurements!
    """
    violations: List[str] = []
    scores: Dict[str, float] = {}

    for cat in SCORECARD_10_CATEGORIES:
        if cat not in scorecard:
            violations.append(f"SCORECARD_MISSING_CATEGORY:{cat}")
            scores[cat] = 0.0
            continue
        raw_v = scorecard[cat]
        try:
            fv = float(raw_v)
        except Exception:
            violations.append(f"SCORECARD_INVALID_NUMBER:{cat}:{raw_v!r}")
            scores[cat] = 0.0
            continue
        if not (0.0 <= fv <= 3.0):
            violations.append(f"SCORECARD_OUT_OF_RANGE:{cat}:{fv} not in [0, 3]")
        scores[cat] = clamp_float(fv, 0.0, 3.0)

    triggered_auto_fails: List[str] = []
    if isinstance(auto_fail_flags, Mapping):
        for k in AUTO_FAIL_CONDITION_KEYS:
            if bool(auto_fail_flags.get(k, False)):
                triggered_auto_fails.append(k)
                violations.append(f"SCORECARD_HARD_AUTO_FAIL:{k}")

    # Pixel-level falsification against measured gameplay screenshots
    allow_minimal_exemption = bool(
        clean_minimal_composition and len(str(minimal_composition_rationale or "").strip()) >= 20
    )
    if clean_minimal_composition and not allow_minimal_exemption:
        violations.append("SCORECARD_MINIMAL_EXEMPTION_MISSING_RATIONALE:rationale must be >= 20 chars")

    if measured_shots:
        for shot_entry in measured_shots:
            label = str(shot_entry.get("label") or shot_entry.get("state") or "shot")
            m = shot_entry.get("metrics") if isinstance(shot_entry.get("metrics"), Mapping) else shot_entry
            entropy = float(m.get("color_entropy_bits", 0.0))
            dom_share = float(m.get("dominant_color_share", 1.0))
            edge_d = float(m.get("edge_density", 0.0))
            coh_r = float(m.get("coherent_edge_ratio", 1.0))
            contrast = float(m.get("luminance_contrast_255", 0.0))

            claims_world_or_mat_2 = (
                scores.get("world_and_environment", 0.0) >= 2.0
                or scores.get("materials_and_textures", 0.0) >= 2.0
            )
            if claims_world_or_mat_2 and not allow_minimal_exemption:
                if entropy < 3.0 or dom_share > 0.60:
                    violations.append(
                        f"SCORECARD_FALSIFIED_BY_PIXELS:{label}:world/materials>=2 falsified by "
                        f"color_entropy_bits={entropy:.2f}(<3.0) or dominant_color_share={dom_share:.2f}(>0.60)"
                    )
                if edge_d < 0.04:
                    violations.append(
                        f"SCORECARD_FALSIFIED_BY_PIXELS:{label}:authored geometry falsified by "
                        f"edge_density={edge_d:.4f}(<0.04)"
                    )
                elif coh_r < 0.42:
                    violations.append(
                        f"SCORECARD_FALSIFIED_NOISE_SPOOFED_EDGES:{label}:edge_density={edge_d:.4f} has "
                        f"coherent_edge_ratio={coh_r:.3f}(<0.42, high-frequency noise spoofing detected)"
                    )

            if scores.get("lighting_and_render", 0.0) >= 2.0 and not allow_minimal_exemption:
                if contrast < 60.0:
                    violations.append(
                        f"SCORECARD_FALSIFIED_BY_PIXELS:{label}:lighting_and_render>=2 falsified by "
                        f"luminance_contrast_255={contrast:.1f}(<60.0)"
                    )

    has_auto_fail = len(triggered_auto_fails) > 0
    achieved_tier = classify_scorecard_tier(scores, has_auto_fail=has_auto_fail)
    req_rank = TIER_RANK.get(target_tier, TIER_RANK["Premium"])
    got_rank = TIER_RANK.get(achieved_tier, 0)
    if got_rank < req_rank:
        violations.append(f"SCORECARD_BELOW_TARGET_TIER:achieved={achieved_tier} < target={target_tier}")

    avg_val = round(sum(scores.values()) / float(max(1, len(SCORECARD_10_CATEGORIES))), 3)
    return {
        "passed": len(violations) == 0,
        "achieved_tier": achieved_tier,
        "target_tier": target_tier,
        "average_score": avg_val,
        "min_score": min(scores.values()) if scores else 0.0,
        "count_threes": sum(1 for v in scores.values() if v >= 3.0 - 1e-6),
        "scores": scores,
        "triggered_auto_fails": triggered_auto_fails,
        "minimal_exemption_active": allow_minimal_exemption,
        "violations": violations,
    }


def clamp_float(val: float, lo: float, hi: float) -> float:
    return lo if val < lo else (hi if val > hi else val)


def _sha256_bytes(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def audit_evidence_manifest(
    manifest_path: Path | str,
    *,
    project_root: Optional[Path | str] = None,
    previous_run_ids: Optional[Iterable[str]] = None,
    target_tier: Optional[str] = None,
) -> Dict[str, Any]:
    """
    `EVIDENCE-SCORECARD-V843-01` full manifest auditor (`artifacts/evidence.json`).
    Enforces:
      - Fresh non-placeholder `run_id` not colliding with `previous_run_ids` or `historical_run_ids`
      - Pre-declared `(viewport, state)` slots all present, readable on disk, dimension-matched,
        and non-duplicated across distinct states
      - Mandatory real-input active-play (`gameplay`) capture + renderer diagnostics presence
      - 10-category AAA Visual Scorecard + pixel falsification + optional 3 design contracts
    """
    mp = Path(manifest_path).resolve()
    if not mp.is_file():
        return {
            "gate": GATE_ID,
            "manifest": str(mp),
            "passed": False,
            "violations": [f"EVIDENCE_MANIFEST_NOT_FOUND:{mp.name}"],
        }

    try:
        doc = json.loads(mp.read_text(encoding="utf-8"))
    except Exception as exc:
        return {
            "gate": GATE_ID,
            "manifest": str(mp),
            "passed": False,
            "violations": [f"EVIDENCE_MANIFEST_INVALID_JSON:{exc}"],
        }

    base_dir = Path(project_root).resolve() if project_root else mp.parent.parent
    violations: List[str] = []

    run_id = str(doc.get("run_id") or "").strip()
    if run_id.lower() in PLACEHOLDER_RUN_IDS or len(run_id) < 6:
        violations.append(f"EVIDENCE_INVALID_RUN_ID:run_id={run_id!r} must be a fresh unique identifier (>=6 chars)")

    prior_ids = set(str(x).strip() for x in (previous_run_ids or []) if str(x).strip())
    for hist_id in doc.get("historical_run_ids") or []:
        if str(hist_id).strip():
            prior_ids.add(str(hist_id).strip())
    if run_id and run_id in prior_ids:
        violations.append(f"EVIDENCE_STALE_RUN_ID_REUSED:run_id={run_id!r} already used in prior verification pass")

    declared_slots = doc.get("declared_slots")
    captures = doc.get("captures")
    if not isinstance(declared_slots, list) or len(declared_slots) == 0:
        violations.append("EVIDENCE_NO_DECLARED_SLOTS:must pre-declare (viewport, state) slots")
        declared_slots = []
    if not isinstance(captures, list) or len(captures) == 0:
        violations.append("EVIDENCE_NO_CAPTURES:captures list is empty")
        captures = []

    capture_by_slot: Dict[Tuple[str, str], Dict[str, Any]] = {}
    for cap in captures:
        if not isinstance(cap, dict):
            continue
        vp = str(cap.get("viewport") or "").strip()
        st = str(cap.get("state") or "").strip()
        if vp and st:
            capture_by_slot[(vp, st)] = cap

    for slot in declared_slots:
        if not isinstance(slot, dict):
            continue
        vp = str(slot.get("viewport") or "").strip()
        st = str(slot.get("state") or "").strip()
        if (vp, st) not in capture_by_slot:
            violations.append(f"EVIDENCE_MISSING_DECLARED_SLOT:{vp}:{st}")

    measured_gameplay_shots: List[Dict[str, Any]] = []
    has_real_input_gameplay = False
    sha_to_states: Dict[str, List[str]] = {}

    for (vp, st), cap in sorted(capture_by_slot.items()):
        rel_file = str(cap.get("path") or cap.get("file") or "").strip()
        if not rel_file:
            violations.append(f"EVIDENCE_SLOT_EMPTY_PATH:{vp}:{st}")
            continue
        cand_path = (base_dir / rel_file) if not Path(rel_file).is_absolute() else Path(rel_file)
        if not cand_path.is_file():
            cand_alt = mp.parent / rel_file
            cand_path = cand_alt if cand_alt.is_file() else cand_path
        if not cand_path.is_file():
            violations.append(f"EVIDENCE_SCREENSHOT_MISSING:{vp}:{st}:{rel_file}")
            continue

        cap_run_id = str(cap.get("run_id") or run_id).strip()
        if cap_run_id != run_id:
            violations.append(f"EVIDENCE_CAPTURE_RUN_ID_MISMATCH:{vp}:{st}:{cap_run_id!r}!={run_id!r}")

        digest = _sha256_bytes(cand_path)
        sha_to_states.setdefault(digest, []).append(f"{vp}:{st}")

        metrics = measure_screenshot_falsification_metrics(cand_path)
        exp_w = cap.get("expected_width")
        exp_h = cap.get("expected_height")
        if isinstance(exp_w, int) and exp_w > 0 and metrics["width"] != exp_w:
            violations.append(f"EVIDENCE_VIEWPORT_WIDTH_MISMATCH:{vp}:{st}:{metrics['width']}!={exp_w}")
        if isinstance(exp_h, int) and exp_h > 0 and metrics["height"] != exp_h:
            violations.append(f"EVIDENCE_VIEWPORT_HEIGHT_MISMATCH:{vp}:{st}:{metrics['height']}!={exp_h}")

        if st in {"gameplay", "active_play", "combat"}:
            if bool(cap.get("real_input", True)):
                has_real_input_gameplay = True
            measured_gameplay_shots.append({
                "label": f"{vp}:{st}",
                "state": st,
                "metrics": metrics,
            })

    # Detect identical screenshot reused across distinct UI/gameplay states on the same viewport
    for digest, slot_labels in sha_to_states.items():
        distinct_states = {lbl.split(":", 1)[1] for lbl in slot_labels if ":" in lbl}
        if len(distinct_states) >= 2:
            violations.append(
                f"EVIDENCE_DUPLICATE_SCREENSHOT_ACROSS_STATES:sha256={digest[:12]} shared by {slot_labels}"
            )

    diagnostics = doc.get("renderer_diagnostics")
    has_diagnostics = (
        isinstance(diagnostics, dict)
        and all(k in diagnostics for k in ("frame", "drawCalls", "triangles", "frameTimeMs"))
    )
    if not has_diagnostics:
        violations.append("EVIDENCE_MISSING_RENDERER_DIAGNOSTICS:require frame, drawCalls, triangles, frameTimeMs")

    auto_fails = dict(doc.get("auto_fail_flags") or {})
    if not has_real_input_gameplay:
        auto_fails["missing_real_input_active_play_shot"] = True
    if not has_diagnostics:
        auto_fails["missing_renderer_diagnostics"] = True

    eff_tier = str(target_tier or doc.get("target_tier") or "Premium")
    scorecard_raw = doc.get("visual_scorecard")
    scorecard_report: Optional[Dict[str, Any]] = None
    if not isinstance(scorecard_raw, dict):
        violations.append("EVIDENCE_MISSING_VISUAL_SCORECARD")
    else:
        scorecard_report = evaluate_visual_scorecard_10cat(
            scorecard_raw,
            auto_fail_flags=auto_fails,
            measured_shots=measured_gameplay_shots,
            target_tier=eff_tier,
            clean_minimal_composition=bool(doc.get("clean_minimal_composition", False)),
            minimal_composition_rationale=str(doc.get("minimal_composition_rationale") or ""),
        )
        violations.extend(scorecard_report["violations"])

    contracts_report: Optional[Dict[str, Any]] = None
    if "gameplay_contracts" in doc:
        contracts_report = audit_gameplay_design_contracts(doc["gameplay_contracts"])
        violations.extend(contracts_report["violations"])

    return {
        "gate": GATE_ID,
        "manifest": mp.name,
        "run_id": run_id,
        "passed": len(violations) == 0,
        "declared_slots_count": len(declared_slots),
        "captured_slots_count": len(capture_by_slot),
        "has_real_input_gameplay": has_real_input_gameplay,
        "has_renderer_diagnostics": has_diagnostics,
        "measured_gameplay_shots": measured_gameplay_shots,
        "scorecard": scorecard_report,
        "gameplay_contracts": contracts_report,
        "credentials_probe": probe_asset_credentials(),
        "violations": violations,
    }


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        prog="ludus evidence-gate",
        description="LUDUS-HARNESS v8.43 Fresh Run-ID Evidence Manifest & 10-Category AAA Visual Scorecard Gate",
    )
    ap.add_argument("--manifest", required=True, help="Path to artifacts/evidence.json manifest")
    ap.add_argument("--project-root", default="", help="Optional project root directory for resolving screenshot paths")
    ap.add_argument("--target-tier", default="", choices=("", "Less-Basic", "Premium", "Showcase"))
    ap.add_argument("--prev-run-id", action="append", default=[], help="Known historical run_id(s) that must not be reused")
    ap.add_argument("--probe-credentials", action="store_true", help="Include boolean-only asset API credential status")
    args = ap.parse_args(list(argv) if argv is not None else None)

    res = audit_evidence_manifest(
        args.manifest,
        project_root=args.project_root or None,
        previous_run_ids=args.prev_run_id,
        target_tier=args.target_tier or None,
    )
    if not args.probe_credentials:
        res.pop("credentials_probe", None)
    print(json.dumps(res, indent=2, ensure_ascii=False))
    return 0 if res["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
