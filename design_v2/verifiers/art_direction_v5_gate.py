#!/usr/bin/env python3
"""
LUDUS-HARNESS v5.0 — Art Direction, Single-Medium Purity & Anti-Franken-Collage Gate
(`verifiers/art_direction_v5_gate.py`, Gate ID: `TASTE-V50-01`)

Directly eliminates the 5 systemic art-taste defects discovered in v4.x:
1. `FRANKEN_VECTOR_STAGE_OVERLAY`: Detects drawing wide procedural Canvas2D roads (`lineWidth >= 32`
   along waypoints), identical dark oval build-pad buttons, or `fillRect` buildings on top of a
   hand-painted raster backdrop (`bg_*`).
2. `AI_DARK_BOX_HUD_SLOP`: Detects generic dark-navy/charcoal CSS HUD cards combining chamfered
   `clip-path: polygon(...)` with thin `1-2px` gold/cyan borders (`#c99b44` / `#c9a45c` / `#3fe0d0`).
3. `SINGLE_MEDIUM_TRACK_CONTRACT`: Validates `ART_BIBLE.json` `visual_medium_track`
   (`layout_guided_painted` | `pure_stylized_25d_procedural` | `integer_grid_pixel` | `hd2d_3d_pixel_diorama` | `cinematic_25d_pixel_pbr`),
   `camera_pitch_deg >= 50` for top-down tactical genres, `palette_60_30_10`, and Step-0
   `audit/north_star_style_frame.png` lock when operating in strict `v5` mode.
4. `HONEST_VISUAL_TASTE_STATUS`: Explicitly reports whether visual taste was truly audited by a
   multimodal VLM / Carbon reviewer (`VERIFIED_MULTIMODAL`) vs CV-heuristics only
   (`UNVERIFIED_CV_ONLY`) so CV proxies never masquerade as human-grade art taste approval.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

VALID_VISUAL_TRACKS = (
    "layout_guided_painted",
    "pure_stylized_25d_procedural",
    "integer_grid_pixel",
    "hd2d_3d_pixel_diorama",
    "hd2d_html_threejs_diorama",
    "cinematic_25d_pixel_pbr",
)

_ARCHETYPE_TO_TRACK_CACHE: Optional[Dict[str, str]] = None


def _get_archetype_to_track_map() -> Dict[str, str]:
    global _ARCHETYPE_TO_TRACK_CACHE
    if _ARCHETYPE_TO_TRACK_CACHE is not None:
        return _ARCHETYPE_TO_TRACK_CACHE
    mapping: Dict[str, str] = {}
    arch_dir = Path(__file__).resolve().parent.parent / "style_archetypes"
    if arch_dir.is_dir():
        for p in sorted(arch_dir.glob("*.json")):
            try:
                data = json.loads(p.read_text(encoding="utf-8"))
                track = str(data.get("visual_medium_track") or "").strip().lower()
                if track in VALID_VISUAL_TRACKS:
                    aid = str(data.get("archetype_id") or p.stem).strip().lower()
                    if aid:
                        mapping[aid] = track
                    mapping[p.stem.strip().lower()] = track
            except Exception:
                continue
    _ARCHETYPE_TO_TRACK_CACHE = mapping
    return mapping

FRANKEN_ROAD_STROKE_RE = re.compile(
    r"(?:traceRoundedRoadPath|drawRoad|PATH_WAYPOINTS)[\s\S]{0,420}?lineWidth\s*=\s*(?:[3-9]\d|\d{3,})",
    re.IGNORECASE,
)
FRANKEN_PAD_OVAL_RE = re.compile(
    r"(?:drawEngravedPads|buildPads)[\s\S]{0,650}?(?:ctx\.ellipse|sctx\.ellipse)\s*\([^)]*,\s*(?:2\d|3\d|4\d)[\s\S]{0,120}?\.fill\s*\(",
    re.IGNORECASE,
)
AI_DARK_BOX_HUD_RE = re.compile(
    r"(?:clip-path\s*:\s*polygon\([^)]+\)[\s\S]{0,260}?border\s*:\s*1\.?\d*px\s+solid\s+#(?:c99b44|c9a45c|f2c14e|3fe0d0|b88b4a)|"
    r"border\s*:\s*1\.?\d*px\s+solid\s+#(?:c99b44|c9a45c|f2c14e|3fe0d0|b88b4a)[\s\S]{0,260}?clip-path\s*:\s*polygon\([^)]+\))",
    re.IGNORECASE,
)
# Universal structural detector: catches ANY character/actor renderer function drawing bodies
# with repeated raw Canvas2D geometric primitives over a hand-painted raster backdrop when no
# character sprites are rendered — completely independent of function or variable naming!
ACTOR_DRAW_FN_RE = re.compile(
    r"function\s+(?:draw|render)[A-Za-z0-9_]*(?:Hero|Player|Fighter|Character|Enemy|Boss|Unit|Avatar|Stick|Puppet|Capsule)[A-Za-z0-9_]*\s*\([^)]*\)\s*\{([\s\S]{0,2400}?)\n\s*\}",
    re.IGNORECASE,
)
RAW_PRIMITIVE_RE = re.compile(r"\b(?:ctx|g)\.(?:arc|ellipse|fillRect|strokeRect|roundRect|lineTo)\s*\(")
ACTOR_SPRITE_DRAW_RE = re.compile(r"\b(?:ctx|g)\.drawImage\s*\(")


def _load_art_bible(project_root: Optional[Path]) -> Dict[str, Any]:
    if not project_root:
        return {}
    for cand in (
        project_root / "ART_BIBLE.json",
        project_root / "tracks" / "wave2_art_foundry" / "ART_BIBLE.json",
    ):
        if cand.is_file():
            try:
                return json.loads(cand.read_text(encoding="utf-8"))
            except Exception:
                return {}
    return {}


def _resolve_visual_medium_track(bible: Dict[str, Any]) -> tuple[str, Optional[str], Optional[str]]:
    """
    Resolve canonical visual_medium_track from ART_BIBLE.json without silent degradation.
    Returns `(resolved_track, unknown_explicit_value, source_field)`.
    - Checks explicit track keys (`visual_medium_track`, `track`) first, then pipeline / style archetype
      keys (`render_pipeline`, `style_archetype`, `style_profile`, `archetype_id`).
    - Maps registered style archetypes (e.g. `cinematic_25d_pixel_noir` -> `cinematic_25d_pixel_pbr`)
      dynamically via `design_v2/style_archetypes/*.json`.
    - Only falls back to `layout_guided_painted` when NO track/archetype field is declared at all.
    - If an explicit non-empty track is declared and not recognized, preserves the raw value and flags it
      as `unknown_explicit_value` so `audit_art_direction_v5` can report `UNKNOWN_VISUAL_MEDIUM_TRACK`.
    """
    if not isinstance(bible, dict) or not bible:
        return ("layout_guided_painted", None, None)

    arch_map = _get_archetype_to_track_map()

    # 1. Explicit track fields (highest priority)
    for field in ("visual_medium_track", "track"):
        raw = bible.get(field)
        if isinstance(raw, str) and raw.strip():
            norm = raw.strip().lower()
            if norm in VALID_VISUAL_TRACKS:
                return (norm, None, field)
            if norm in arch_map:
                return (arch_map[norm], None, field)
            return (norm, norm, field)

    # 2. Render pipeline / style archetype fields (canonical mapping)
    unknown_secondary: Optional[tuple[str, str]] = None
    for field in ("render_pipeline", "style_archetype", "style_profile", "archetype_id"):
        raw = bible.get(field)
        if isinstance(raw, str) and raw.strip():
            norm = raw.strip().lower()
            if norm in VALID_VISUAL_TRACKS:
                return (norm, None, field)
            if norm in arch_map:
                return (arch_map[norm], None, field)
            if unknown_secondary is None and field in {"style_archetype", "render_pipeline"}:
                unknown_secondary = (norm, field)

    if unknown_secondary is not None:
        return (unknown_secondary[0], unknown_secondary[0], unknown_secondary[1])

    return ("layout_guided_painted", None, None)


def detect_visual_medium_track(project_root: Optional[Path]) -> str:
    bible = _load_art_bible(project_root)
    resolved, _, source_field = _resolve_visual_medium_track(bible)
    if source_field is not None:
        return resolved
    if project_root and (
        (project_root / "godot_project" / "project.godot").is_file()
        or (project_root / "project.godot").is_file()
    ):
        return "hd2d_3d_pixel_diorama"
    if project_root and (
        (project_root / "vendor" / "ludus" / "ludus_hd2d_three_kit.js").is_file()
        or (project_root / "public" / "vendor" / "ludus" / "ludus_hd2d_three_kit.js").is_file()
    ):
        return "hd2d_html_threejs_diorama"
    return resolved


def _has_north_star_artifact(project_root: Optional[Path]) -> bool:
    if not project_root:
        return False
    checks = (
        (project_root / "audit", "north_star_style_frame.*"),
        (project_root / "docs" / "screenshots", "north_star*"),
        (project_root / "artifacts", "*north_star*"),
    )
    for directory, pattern in checks:
        if directory.is_dir():
            for cand in directory.glob(pattern):
                if cand.is_file():
                    return True
    return False


def audit_art_direction_v5(
    source_files: Sequence[Path],
    project_root: Optional[Path] = None,
    genre: str = "auto",
    vlm_verified: bool = False,
    enforce_v5_strict: bool = False,
    screenshot_paths: Optional[Sequence[Path]] = None,
) -> Dict[str, Any]:
    combined_js = ""
    combined_css = ""
    for p in source_files:
        if not p.is_file():
            continue
        try:
            txt = p.read_text(encoding="utf-8", errors="ignore")
        except Exception:
            continue
        low = p.suffix.lower()
        if low in {".html", ".htm"}:
            for m in re.finditer(r"<script[^>]*>([\s\S]*?)</script>", txt, re.IGNORECASE):
                combined_js += "\n" + m.group(1)
            for m in re.finditer(r"<style[^>]*>([\s\S]*?)</style>", txt, re.IGNORECASE):
                combined_css += "\n" + m.group(1)
        elif low in {".js", ".mjs", ".ts", ".tsx"}:
            combined_js += "\n" + txt
        elif low == ".css":
            combined_css += "\n" + txt

    bible = _load_art_bible(project_root)
    track, unknown_track, track_source_field = _resolve_visual_medium_track(bible)
    if track_source_field is None and project_root:
        if (
            (project_root / "godot_project" / "project.godot").is_file()
            or (project_root / "project.godot").is_file()
        ):
            track = "hd2d_3d_pixel_diorama"
        elif (
            (project_root / "vendor" / "ludus" / "ludus_hd2d_three_kit.js").is_file()
            or (project_root / "public" / "vendor" / "ludus" / "ludus_hd2d_three_kit.js").is_file()
        ):
            track = "hd2d_html_threejs_diorama"
    has_painted_bg = bool(
        re.search(r"\bbg_[a-z0-9_]+\b", combined_js)
        or (project_root and any((project_root / "baked_assets").glob("bg_*.*")) if (project_root and (project_root / "baked_assets").is_dir()) else False)
    )

    franken_road = bool(has_painted_bg and track == "layout_guided_painted" and FRANKEN_ROAD_STROKE_RE.search(combined_js))
    franken_pads = bool(has_painted_bg and track == "layout_guided_painted" and FRANKEN_PAD_OVAL_RE.search(combined_js))

    # Universal check: on `layout_guided_painted`, if a character/actor draw function uses >= 4 raw
    # geometric primitives (circles/ovals/rects/lines) and ZERO `drawImage` sprite calls, flag medium clash!
    capsule_puppet_clash = False
    if has_painted_bg and track == "layout_guided_painted":
        for m in ACTOR_DRAW_FN_RE.finditer(combined_js):
            fn_body = m.group(1)
            prim_count = len(RAW_PRIMITIVE_RE.findall(fn_body))
            has_sprite_draw = bool(ACTOR_SPRITE_DRAW_RE.search(fn_body))
            if prim_count >= 4 and not has_sprite_draw:
                capsule_puppet_clash = True
                break
        if not capsule_puppet_clash and re.search(r"\bdrawLimbCapsule\b", combined_js) and not re.search(r"\bdrawImage\b", combined_js):
            capsule_puppet_clash = True
    ai_box_hud = bool(AI_DARK_BOX_HUD_RE.search(combined_css))

    has_north_star = _has_north_star_artifact(project_root)
    has_60_30_10 = (
        (isinstance(bible.get("palette_60_30_10"), dict) and len(bible.get("palette_60_30_10") or {}) >= 3)
        or (isinstance(bible.get("palette_oklch"), dict) and len(bible.get("palette_oklch") or {}) >= 3)
    )
    cam_pitch = bible.get("camera_pitch_deg")
    if cam_pitch is None and isinstance(bible.get("camera"), dict):
        cam_pitch = bible["camera"].get("pitch_deg")
    if cam_pitch is None and isinstance(bible.get("camera_and_scale"), dict):
        cam_pitch = bible["camera_and_scale"].get("pitch_deg")

    issues: List[str] = []
    warnings: List[str] = []

    if unknown_track is not None:
        issues.append(
            f"UNKNOWN_VISUAL_MEDIUM_TRACK: ART_BIBLE.json field `{track_source_field}` declares unregistered "
            f"track `{unknown_track}`; expected one of {list(VALID_VISUAL_TRACKS)} or a registered style archetype."
        )

    if franken_road:
        msg = (
            "FRANKEN_VECTOR_STAGE_OVERLAY: detected wide procedural Canvas2D road stroke painted over raster backdrop; "
            "use `foundry/layout_guided_map_foundry.py` to paint the complete road seamlessly inside the map art (0px Canvas2D road drawing)."
        )
        (issues if enforce_v5_strict else warnings).append(msg)

    if franken_pads:
        msg = (
            "FRANKEN_PAD_OVAL_OVERLAY: detected procedural Canvas2D dark oval build-pad buttons over painted terrain; "
            "embed natural stone clearings into the unified layout-guided map instead."
        )
        (issues if enforce_v5_strict else warnings).append(msg)

    if ai_box_hud:
        msg = (
            "AI_DARK_BOX_HUD_SLOP: detected generic dark chamfered `clip-path: polygon(...)` + thin gold/cyan border CSS cards; "
            "replace with frameless floating editorial glyphs (<= 6% screen area) per v5.0 Taste Constitution."
        )
        (issues if enforce_v5_strict else warnings).append(msg)

    if capsule_puppet_clash:
        msg = (
            "ANTI_CAPSULE_PUPPET_CLASH: detected procedural Canvas2D geometric-primitive character rendering over a hand-painted "
            "raster backdrop (zero `drawImage` actor sprites); either bake reference-anchored spritesheets (`foundry/cel_spritesheet_slicer.py`) "
            "or commit to `pure_stylized_25d_procedural` for single-medium purity."
        )
        (issues if enforce_v5_strict else warnings).append(msg)

    # LUDUS-HARNESS v6.0 — Pixel Logic Track C static hygiene checks
    pixel_missing_smoothing_off = False
    pixel_blurry_api_used = False
    if track == "integer_grid_pixel" and combined_js.strip():
        has_smoothing_off = bool(re.search(r"imageSmoothingEnabled\s*=\s*false", combined_js))
        has_pixel_css = bool(re.search(r"image-rendering\s*:\s*(?:pixelated|crisp-edges)", combined_css, re.IGNORECASE))
        if not has_smoothing_off:
            pixel_missing_smoothing_off = True
            (issues if enforce_v5_strict else warnings).append(
                "PIXEL_MISSING_SMOOTHING_OFF: integer_grid_pixel track must set `ctx.imageSmoothingEnabled = false`."
            )
        if combined_css.strip() and not has_pixel_css:
            warnings.append("PIXEL_MISSING_CSS_IMAGE_RENDERING: add `image-rendering: pixelated;` on canvas.")
        if re.search(r"\bshadowBlur\s*=\s*[1-9]|\bcreateRadialGradient\s*\(", combined_js):
            pixel_blurry_api_used = True
            (issues if enforce_v5_strict else warnings).append(
                "PIXEL_BLURRY_CANVAS_API: avoid `shadowBlur` / `createRadialGradient` on integer_grid_pixel track; use crisp indexed pixel clusters."
            )

    # Optional v6.0 Screenshot CV wiring: Gurney Gamut Mask + Chromatic Shadow Physics + Framed Ink Composition
    cv_art_audit: Dict[str, Any] = {}
    if screenshot_paths:
        valid_shots = [p for p in screenshot_paths if p.is_file()]
        if valid_shots:
            try:
                from oklch_palette_engine import (
                    audit_lighting_and_shadow_physics,
                    audit_screenshot_gamut_mask,
                    build_gamut_mask_from_bible,
                )
                from composition_and_silhouette_gate import audit_framed_ink_composition

                gmask = build_gamut_mask_from_bible(bible) if bible else None
                gamut_res = audit_screenshot_gamut_mask(valid_shots[0], gamut_mask=gmask)
                light_res = audit_lighting_and_shadow_physics(valid_shots[0])
                comp_res = audit_framed_ink_composition(valid_shots[0], enforce_strict=False)
                cv_art_audit = {"gamut": gamut_res, "lighting": light_res, "composition": comp_res}
                if gamut_res.get("rainbow_soup_detected"):
                    (issues if enforce_v5_strict else warnings).append(
                        f"GAMUT_RAINBOW_SOUP: active_hue_sectors={gamut_res['active_hue_sectors_30deg']}, hull_coverage={gamut_res['chroma_hull_coverage']}."
                    )
                if light_res.get("clipped_black_shadow_ratio", 0.0) > 0.42:
                    warnings.append(
                        f"DEAD_BLACK_CLIPPED_SHADOWS: clipped_black_shadow_ratio={light_res['clipped_black_shadow_ratio']} (> 0.42); tint shadows chromatically."
                    )
                for w in comp_res.get("warnings", []):
                    warnings.append(w)
            except Exception:
                pass

    if enforce_v5_strict:
        is_godot_no_bible = track == "hd2d_3d_pixel_diorama" and not bible
        has_explicit_audit_ns_req = bool(
            project_root
            and (project_root / "audit").is_dir()
            and any(
                p.is_file() and "north_star" in p.name.lower()
                for p in (project_root / "audit").iterdir()
            )
        )
        if not has_north_star:
            ns_msg = "MISSING_NORTH_STAR_STYLE_FRAME: generate and approve `audit/north_star_style_frame.png` before asset production."
            if is_godot_no_bible and not has_explicit_audit_ns_req:
                warnings.append(ns_msg)
            else:
                issues.append(ns_msg)
        if not has_60_30_10 and not is_godot_no_bible:
            issues.append(
                "MISSING_PALETTE_60_30_10_RESTRAINT: declare `palette_60_30_10` in ART_BIBLE.json to prevent rainbow clutter."
            )
        if genre in {"tower_defense", "shmup_survivors"} and (cam_pitch is None or float(cam_pitch) < 50.0):
            issues.append(
                f"HORIZON_PERSPECTIVE_RISK: top-down tactical genre '{genre}' requires camera_pitch_deg >= 50 (got {cam_pitch}) with 0% sky strip."
            )

    visual_taste_status = "VERIFIED_MULTIMODAL" if vlm_verified else "UNVERIFIED_CV_ONLY"
    if not vlm_verified:
        warnings.append(
            "TASTE_UNVERIFIED_CV_ONLY: deterministic CV heuristics passed technical checks, but true art taste requires multimodal VLM / Carbon inspection against North-Star Style Frame & commercial benchmarks."
        )

    return {
        "taste_v5_ok": len(issues) == 0,
        "visual_medium_track": track,
        "visual_medium_track_source": track_source_field,
        "unknown_visual_medium_track": unknown_track,
        "visual_taste_status": visual_taste_status,
        "has_north_star_style_frame": has_north_star,
        "has_palette_60_30_10": has_60_30_10,
        "camera_pitch_deg": cam_pitch,
        "franken_vector_road_detected": franken_road,
        "franken_pad_oval_detected": franken_pads,
        "ai_dark_box_hud_detected": ai_box_hud,
        "pixel_missing_smoothing_off": pixel_missing_smoothing_off,
        "pixel_blurry_api_used": pixel_blurry_api_used,
        "cv_art_audit": cv_art_audit,
        "issues": issues,
        "warnings": warnings,
    }
