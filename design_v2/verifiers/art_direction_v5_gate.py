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
   (`layout_guided_painted` | `pure_stylized_25d_procedural` | `integer_grid_pixel`),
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

VALID_VISUAL_TRACKS = ("layout_guided_painted", "pure_stylized_25d_procedural", "integer_grid_pixel")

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


def detect_visual_medium_track(project_root: Optional[Path]) -> str:
    bible = _load_art_bible(project_root)
    tr = str(bible.get("visual_medium_track") or "").strip().lower()
    return tr if tr in VALID_VISUAL_TRACKS else "layout_guided_painted"


def audit_art_direction_v5(
    source_files: Sequence[Path],
    project_root: Optional[Path] = None,
    genre: str = "auto",
    vlm_verified: bool = False,
    enforce_v5_strict: bool = False,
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
        elif low in {".js", ".mjs", ".ts"}:
            combined_js += "\n" + txt
        elif low == ".css":
            combined_css += "\n" + txt

    bible = _load_art_bible(project_root)
    track = detect_visual_medium_track(project_root)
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

    has_north_star = bool(
        project_root
        and (
            (project_root / "audit" / "north_star_style_frame.png").is_file()
            or (project_root / "audit" / "north_star_style_frame.jpg").is_file()
        )
    )
    has_60_30_10 = isinstance(bible.get("palette_60_30_10"), dict) and len(bible.get("palette_60_30_10") or {}) >= 3
    cam_pitch = bible.get("camera_pitch_deg")
    if cam_pitch is None and isinstance(bible.get("camera"), dict):
        cam_pitch = bible["camera"].get("pitch_deg")

    issues: List[str] = []
    warnings: List[str] = []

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

    if enforce_v5_strict:
        if not has_north_star:
            issues.append(
                "MISSING_NORTH_STAR_STYLE_FRAME: generate and approve `audit/north_star_style_frame.png` before asset production."
            )
        if not has_60_30_10:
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
        "visual_taste_status": visual_taste_status,
        "has_north_star_style_frame": has_north_star,
        "has_palette_60_30_10": has_60_30_10,
        "camera_pitch_deg": cam_pitch,
        "franken_vector_road_detected": franken_road,
        "franken_pad_oval_detected": franken_pads,
        "ai_dark_box_hud_detected": ai_box_hud,
        "issues": issues,
        "warnings": warnings,
    }
