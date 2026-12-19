"""Art Bible contract auditing, baked OKLCH palette separation, and source SaaS pill chrome checks."""

from __future__ import annotations

import json
import math
import re
from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np
from PIL import Image

from .constants_and_color import (
    ACTION_MULTI_FRAME_GENRES,
    REQUIRED_PALETTE_ROLES,
    _load_genre_art_cfg,
)
from oklch_palette_engine import (
    evaluate_oklch_role_separation,
    extract_kmedoids_palette_clusters,
    hex_to_oklab_and_oklch,
    hue_diff_deg,
    oklab_delta_e,
)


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
            with Image.open(p) as _im:
                arr = np.array(_im.convert("RGBA"))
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
