#!/usr/bin/env python3
"""
LUDUS-HARNESS v8.19 — Cinema & Game Look-Dev Art Taste Engine, OKLCH Art Bible Contract,
Notan/Movie-Barcode Color Script, True Multi-Frame Diff & BBox-Localized VLM Blind Critic
(`verifiers/art_taste_and_bible_verifier.py` — thin orchestration facade over `art_taste_rules/`).
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

VERIFIERS_DIR = Path(__file__).resolve().parent
if str(VERIFIERS_DIR) not in sys.path:
    sys.path.insert(0, str(VERIFIERS_DIR))

from art_taste_rules import (  # noqa: E402
    ACTION_MULTI_FRAME_GENRES,
    Q_ALIGN_GRADE_TO_SCORE,
    REQUIRED_PALETTE_ROLES,
    TRANSIENT_AGY_CLI_ERROR_RE,
    VLM_CRITIC_PROMPT_TEMPLATE,
    VLM_RUBRIC_DIMENSIONS,
    VLM_RUBRIC_WEIGHTS,
    VLM_TASTE_JSON_SCHEMA,
    VLM_TASTE_JSON_SCHEMA_STR,
    _audit_baked_palette_separation,
    _audit_source_saas_pill_chrome,
    _collect_cv_taste_issues,
    _compute_adjacent_frame_motion_pairs,
    _compute_local_cv_taste_rubric,
    _detect_screenshot_monochrome_foreground,
    _detect_screenshot_saas_pill_chrome,
    _extract_json_object,
    _hsv_arrays,
    _load_genre_art_cfg,
    _luma_array,
    audit_art_bible_contract,
    audit_multi_frame_animation_assets,
    build_agy_vlm_critic_command,
    detect_cheap_radial_glow_and_top_washout,
    detect_foot_contact_ao_defects,
    detect_ground_wallpaper_repetition,
    detect_unframed_canvas_hp_bars,
    find_art_bible_path,
    parse_stream_json_vlm_output,
    run_agy_cli_with_retry,
    run_vlm_taste_critic,
)
from genre_cartridge_verifier import load_genre_cartridge  # noqa: E402
from oklch_palette_engine import (  # noqa: E402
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
    Master Look-Dev Art Taste, OKLCH Art Bible, Notan/Movie-Barcode Color Script,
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
    cv_taste_issues = _collect_cv_taste_issues(
        gcfg=gcfg,
        lighting_metrics=lighting_metrics,
        palette_shot_metrics=palette_shot_metrics,
        canvas_bar_metrics=canvas_bar_metrics,
        wallpaper_metrics=wallpaper_metrics,
        foot_ao_metrics=foot_ao_metrics,
        baked_palette_audit=baked_palette_audit,
        pill_shot_metrics=pill_shot_metrics,
        ui_chrome_audit=ui_chrome_audit,
        source_ui_audit=source_ui_audit,
    )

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
    ap = argparse.ArgumentParser(description="LUDUS-HARNESS v8.19 Look-Dev Art Taste, OKLCH Art Bible & VLM Critic Verifier")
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
