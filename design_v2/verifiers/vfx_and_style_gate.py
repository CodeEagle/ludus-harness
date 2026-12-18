#!/usr/bin/env python3
"""
LUDUS-HARNESS v4.4 — Commercial VFX Craft, Additive Lighting & Genre-Typography Gate (`verifiers/vfx_and_style_gate.py`)

Closes the exact Goodhart over-correction loopholes discovered when comparing real gameplay visuals:
1. `VFX-V44-01` (Anti-Flat-Vector-Matchstick-VFX): Action/shmup games MUST render projectiles, thrusters,
   and explosions using localized additive lighting (`globalCompositeOperation = 'lighter'`) and/or
   pre-rendered luminous energy stamps & volumetric `vfx_*` sprites — NOT naked hard-edged `fillRect` bars!
2. `STYLE-V44-01` (Genre-Typography & Integrated Title Lockup):
   - Modern sci-fi / aviation / cyberpunk HUDs MUST use crisp industrial sans-serif (never classical Songti/Georgia serif).
   - Rejects empty `<img ... src="">` broken-image placeholders and disconnected title-sticker layouts when a
     heraldic nameplate is expected.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

SCIFI_MILITARY_KEYWORDS = (
    "shmup",
    "interceptor",
    "fighter",
    "dreadnought",
    "plasma",
    "vulcan",
    "prism",
    "cockpit",
    "orbital",
    "cyber",
    "starship",
    "mecha",
)

CLASSICAL_SERIF_HUD_RE = re.compile(
    r"font-family\s*:\s*[^;\n]*(?:Songti\s*SC|STSong|SimSun|Times\s+New\s+Roman|Georgia,\s*serif)",
    re.IGNORECASE,
)


def audit_vfx_and_style_craft(
    source_files: Sequence[Path],
    project_root: Optional[Path] = None,
    genre: str = "auto",
) -> Dict[str, Any]:
    combined_js = ""
    combined_html = ""
    for p in source_files:
        if not p.is_file():
            continue
        try:
            txt = p.read_text(encoding="utf-8", errors="ignore")
        except Exception:
            continue
        low = p.suffix.lower()
        if low in {".html", ".htm"}:
            combined_html += "\n" + txt
            for m in re.finditer(r"<script[^>]*>([\s\S]*?)</script>", txt, re.IGNORECASE):
                combined_js += "\n" + m.group(1)
        elif low in {".js", ".mjs", ".ts"}:
            combined_js += "\n" + txt

    lighter_uses = len(re.findall(r"""globalCompositeOperation\s*=\s*['"]lighter['"]""", combined_js))
    has_glow_stamps = bool(
        re.search(r"(makeGlowStamp|makeBeamBoltStamp|vfxStamps|vfx_explosion_|createRadialGradient)", combined_js)
    )
    baked_vfx_files: List[str] = []
    if project_root and (project_root / "baked_assets").is_dir():
        baked_vfx_files = sorted(p.name for p in (project_root / "baked_assets").glob("vfx_*.png"))

    issues: List[str] = []
    warnings: List[str] = []

    # 1. Anti-Flat-Vector-VFX Gate for action/shmup genres
    is_action_vfx_genre = genre in {"shmup_survivors", "platformer_action"}
    if is_action_vfx_genre and combined_js.strip():
        if lighter_uses < 2 and not baked_vfx_files:
            issues.append(
                f"FLAT_VECTOR_VFX_BLOCK: detected only {lighter_uses} additive 'lighter' passes and 0 baked `vfx_*` "
                "sprites; commercial action/shmup VFX require localized additive energy bloom & luminous stamps/fireballs "
                "(only full-screen milky washout is forbidden)."
            )
        elif not has_glow_stamps and not baked_vfx_files:
            warnings.append("NO_PREBAKED_ENERGY_STAMPS_OR_VFX_SPRITES")

    # 2. Genre-Typography alignment check (blocks Songti/Georgia serif HUD on sci-fi/aviation shmups)
    lower_all = (combined_html + "\n" + combined_js).lower()
    is_scifi_theme = genre == "shmup_survivors" or sum(1 for kw in SCIFI_MILITARY_KEYWORDS if kw in lower_all) >= 3
    style_blocks = "\n".join(re.findall(r"<style[^>]*>([\s\S]*?)</style>", combined_html, re.IGNORECASE))
    serif_hud_hits = CLASSICAL_SERIF_HUD_RE.findall(style_blocks)
    if is_scifi_theme and serif_hud_hits:
        issues.append(
            f"GENRE_TYPOGRAPHY_MISMATCH: modern sci-fi/aviation HUD uses classical serif font ({serif_hud_hits[0][:70]}); "
            "switch to sleek industrial sans-serif."
        )

    # 3. Broken empty <img src=""> placeholder check
    empty_img_src = bool(re.search(r"""<img\b[^>]*\bsrc\s*=\s*['"]\s*['"]""", combined_html, re.IGNORECASE))
    if empty_img_src:
        issues.append(
            "BROKEN_EMPTY_IMG_SRC: `<img src=\"\">` triggers broken-image boxes in offline/JS-disabled previews; "
            "omit empty src and reveal image on load."
        )

    return {
        "vfx_style_ok": len(issues) == 0,
        "genre": genre,
        "lighter_composite_count": lighter_uses,
        "has_luminous_stamps": has_glow_stamps,
        "baked_vfx_sprites": baked_vfx_files,
        "is_scifi_theme": is_scifi_theme,
        "serif_hud_hits": len(serif_hud_hits),
        "empty_img_src": empty_img_src,
        "issues": issues,
        "warnings": warnings,
    }
