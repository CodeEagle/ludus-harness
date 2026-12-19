#!/usr/bin/env python3
"""
LUDUS-HARNESS v6.1 — Single-Command 23-Book Closed-Loop Triangulation Auditor
(`verifiers/ludus_v6_triangulation_audit.py`)

Automates Iron Law #2 (`AGENTS.md`):
  Build Game -> Live Capture -> 23-Book Triangulation Audit -> Diagnose Game vs Harness Gaps -> Next Loop!

Runs every universal v6.0+v6.1 gate against ANY project directory (zero game-specific hacks):
  Pillar 1 (Color & Light — Gurney / Block): Gamut Mask + Chromatic Shadow Physics + North-Star Fidelity
  Pillar 2 (Composition & Silhouettes — Framed Ink / Force / Illusion of Life / Pixel Logic):
           Notan 3-Mass Coherence + FCCR + Edge Hierarchy + Living Character Kit / Skeletal Rig check + Silhouette Audit
  Pillar 3 (Feel, Post-Hit VFX & Audio — Swink / Cooper / Williams / Gilland / Stevens / Marks):
           FEEL-V53-01 + VFX-V44-01 + CRAFT-V46-01
  Pillar 4 (UX, Onboarding & Adaptive BGM — Hodent / Lemarchand / Anthropy & Clark):
           UX-A11Y-V58-01
  Pillar 5 (Engine Core & Fair AI — Nystrom / Millington):
           ARCH-AI-V60-01
  Pillar 6 (Balance & Level Architecture — Schreiber & Romero / Adams & Dormans / Totten):
           BAL-MATH-V60-01 + ARCH-LVL-V60-01 (when declared in SPACE_TIME_LOCK.json)

Outputs:
  - Machine-readable JSON (`--json-out`)
  - Actionable Markdown Triangulation & Loop Gap Report (`--md-out`)
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

VERIFIERS_DIR = Path(__file__).resolve().parent
if str(VERIFIERS_DIR) not in sys.path:
    sys.path.insert(0, str(VERIFIERS_DIR))

from ai_and_arch_gate import audit_ai_and_arch_static
from art_direction_v5_gate import audit_art_direction_v5, detect_visual_medium_track
from balance_and_level_gate import (
    audit_intransitive_payoff_matrix,
    audit_level_architecture,
    audit_transitive_cost_curve,
)
from composition_and_silhouette_gate import (
    audit_framed_ink_composition,
    audit_sprite_sheet_directory,
)
from craft_and_alignment_gate import audit_craft_and_alignment
from hd2d_godot_gate import audit_hd2d_godot_project
from hd2d_visual_parity_loop import compare_to_reference
from north_star_fidelity_gate import audit_north_star_fidelity
from oklch_palette_engine import (
    audit_lighting_and_shadow_physics,
    audit_screenshot_gamut_mask,
    build_gamut_mask_from_bible,
)
from ux_audio_a11y_gate import audit_ux_audio_a11y_v58 as audit_ux_audio_a11y
from vfx_and_style_gate import audit_post_hit_feel_v53, audit_vfx_and_style_craft


def _find_best_screenshot(project_root: Path, explicit: Optional[Path]) -> Optional[Path]:
    if explicit and explicit.is_file():
        return explicit
    audit_dir = project_root / "audit"
    if not audit_dir.is_dir():
        return None
    for pat in ("*combat*.png", "*gameplay*.png", "*live*.png", "*play*.png", "*.png"):
        cands = sorted(
            p for p in audit_dir.glob(pat)
            if not any(tok in p.name.lower() for tok in ("north_star", "blueprint", "diff", "overlay", "barcode", "coherence"))
        )
        if cands:
            return cands[-1]
    return None


def _find_north_star(project_root: Path) -> Optional[Path]:
    for ext in ("png", "jpg", "jpeg", "webp"):
        p = project_root / "audit" / f"north_star_style_frame.{ext}"
        if p.is_file():
            return p
    return None


def _find_unified_map(project_root: Path) -> Optional[Path]:
    baked = project_root / "baked_assets"
    if not baked.is_dir():
        return None
    for p in sorted(baked.glob("bg_*.*")):
        return p
    return None


def _collect_sources(project_root: Path, explicit_html: Optional[Path]) -> List[Path]:
    files: List[Path] = []
    if explicit_html and explicit_html.is_file():
        files.append(explicit_html)
    else:
        for cand in (project_root / "dist" / "index.html", project_root / "index.html"):
            if cand.is_file():
                files.append(cand)
                break
    for js in sorted((project_root / "tracks").glob("**/*.js")) if (project_root / "tracks").is_dir() else []:
        files.append(js)
    return files


def run_v6_triangulation_audit(
    project_root: Path,
    genre: str = "auto",
    html_path: Optional[Path] = None,
    screenshot_path: Optional[Path] = None,
    round_num: int = 1,
    enforce_strict: bool = False,
    enforce_commercial: bool = False,
) -> Dict[str, Any]:
    sources = _collect_sources(project_root, html_path)
    shot = _find_best_screenshot(project_root, screenshot_path)
    north_star = _find_north_star(project_root)
    unified_map = _find_unified_map(project_root)
    track = detect_visual_medium_track(project_root)

    is_godot = (project_root / "godot_project" / "project.godot").is_file() or (project_root / "project.godot").is_file()
    godot_res: Dict[str, Any] = {}
    godot_gd_src = ""
    if is_godot:
        godot_res = audit_hd2d_godot_project(
            project_root,
            enforce_strict=enforce_strict,
            enforce_commercial=enforce_commercial,
        )
        groot = project_root / "godot_project" if (project_root / "godot_project" / "project.godot").is_file() else project_root
        godot_gd_src = "\n".join(p.read_text(encoding="utf-8", errors="ignore") for p in sorted(groot.rglob("*.gd")))

    art_bible: Dict[str, Any] = {}
    for cand in (project_root / "ART_BIBLE.json", project_root / "tracks" / "wave2_art_foundry" / "ART_BIBLE.json"):
        if cand.is_file():
            try:
                art_bible = json.loads(cand.read_text(encoding="utf-8"))
                break
            except Exception:
                pass

    space_lock: Dict[str, Any] = {}
    lock_file = project_root / "SPACE_TIME_LOCK.json"
    if lock_file.is_file():
        try:
            space_lock = json.loads(lock_file.read_text(encoding="utf-8"))
        except Exception:
            pass

    combined_src = "\n".join(p.read_text(encoding="utf-8", errors="ignore") for p in sources if p.is_file())

    # Pillar 1: Art Direction + Color & Light + North-Star Fidelity (+ Track-D Visual Parity Loop)
    taste_res = audit_art_direction_v5(
        sources, project_root=project_root, genre=genre, vlm_verified=False,
        enforce_v5_strict=enforce_strict, screenshot_paths=[shot] if shot else None,
    )
    gamut_res = audit_screenshot_gamut_mask(shot, gamut_mask=build_gamut_mask_from_bible(art_bible) if art_bible else None) if shot else {}
    lighting_res = audit_lighting_and_shadow_physics(shot) if shot else {}
    fidelity_res = (
        audit_north_star_fidelity(shot, north_star, unified_map_path=unified_map, visual_track=track, genre=genre)
        if (shot and north_star)
        else {}
    )
    parity_res: Dict[str, Any] = {}
    if is_godot and shot and north_star:
        parity_res = compare_to_reference(north_star, shot)

    # Pillar 2: Framed Ink Composition + Silhouette / Living Character Animation + Skeletal Rig Integrity
    comp_res = audit_framed_ink_composition(shot, north_star_path=north_star, enforce_strict=enforce_strict) if shot else {}
    silh_res = audit_sprite_sheet_directory(project_root / "baked_assets", enforce_strict=enforce_strict)
    rig_bundles = sorted((project_root / "rigs").glob("*_rig_bundle.json")) if (project_root / "rigs").is_dir() else []
    rigs_audited = 0
    rig_issues: List[str] = []
    for rb in rig_bundles:
        try:
            rd = json.loads(rb.read_text(encoding="utf-8"))
            rigs_audited += 1
            if len(rd.get("joints") or []) < 15 or len(rd.get("parts") or {}) < 5:
                rig_issues.append(f"INCOMPLETE_SKELETAL_RIG: {rb.name} has {len(rd.get('joints') or [])} joints & {len(rd.get('parts') or {})} parts.")
        except Exception as exc:
            rig_issues.append(f"CORRUPT_SKELETAL_RIG: {rb.name} ({exc})")
    uses_living_or_skeletal = bool(
        re.search(r"(LudusLivingCharacterKit|LudusSkeletal2DKit|OpenBone|drawLivingSprite|createSkeletalPuppet|createLivingActor)", combined_src)
        or (is_godot and re.search(r"(Sprite3D|AnimatedSprite3D|Skeleton2D|AnimationPlayer)", godot_gd_src))
    )

    # Pillars 3, 4, 5: Web/Canvas2D sources OR Track-D Godot native checks (never vacuous pass on empty JS!)
    use_godot_native_pillars = is_godot and not sources
    feel_res: Dict[str, Any] = {}
    vfx_res: Dict[str, Any] = {}
    craft_res: Dict[str, Any] = {}
    ux_res: Dict[str, Any] = {}
    arch_ai_res: Dict[str, Any] = {}
    if not use_godot_native_pillars:
        # Pillar 3: Feel, VFX & Craft
        feel_res = audit_post_hit_feel_v53(sources, genre=genre, enforce_strict=enforce_strict)
        vfx_res = audit_vfx_and_style_craft(sources, project_root=project_root, genre=genre, visual_track=track)
        craft_res = audit_craft_and_alignment(sources, genre=genre)

        # Pillar 4: UX, Onboarding, Adaptive BGM & Accessibility
        ux_res = audit_ux_audio_a11y(sources, enforce_strict=enforce_strict)

        # Pillar 5: Engine Architecture & Fair AI
        arch_ai_res = audit_ai_and_arch_static(sources, genre=genre, enforce_strict=enforce_strict)

    # Pillar 6: Balance Math & Level Architecture (if declared in SPACE_TIME_LOCK.json)
    bal_transitive = {}
    bal_intransitive = {}
    lvl_arch = {}
    if isinstance(space_lock.get("cost_curve"), dict):
        cc = space_lock["cost_curve"]
        bal_transitive = audit_transitive_cost_curve(cc.get("items", []), cc.get("anchor_weights", {}), mode=cc.get("mode", "pvp_identity"))
    if isinstance(space_lock.get("payoff_matrix"), dict):
        pm = space_lock["payoff_matrix"]
        bal_intransitive = audit_intransitive_payoff_matrix(pm.get("labels", []), pm.get("matrix", []))
    if isinstance(space_lock.get("level_topology"), dict):
        lvl_arch = audit_level_architecture(space_lock["level_topology"])

    # Aggregate 6-Pillar (or 7-Pillar Track-D) 23-Book Scorecard
    pillars: List[Dict[str, Any]] = []

    def add_pillar(name: str, books: str, issues: List[str], warnings: List[str], extra: Dict[str, Any]) -> None:
        status = "PASS" if (not issues and not warnings) else ("WARN" if not issues else "FAIL")
        pillars.append({"pillar": name, "books": books, "status": status, "issues": issues, "warnings": warnings, "metrics": extra})

    p1_issues = list(taste_res.get("issues", [])) + list(fidelity_res.get("issues", []))
    p1_warns = [w for w in taste_res.get("warnings", []) if not w.startswith("TASTE_UNVERIFIED_CV_ONLY")] + list(fidelity_res.get("warnings", []))
    if lighting_res and not lighting_res.get("lighting_physics_ok", True):
        p1_warns.append(f"LIGHTING_RATIO_OR_BLACK_SHADOW_WARN: ratio={lighting_res.get('lighting_ratio_okL')}, clipped_black={lighting_res.get('clipped_black_shadow_ratio')}")
    p1_metrics: Dict[str, Any] = {"track": track, "gamut": gamut_res, "lighting": lighting_res, "fidelity_ok": fidelity_res.get("fidelity_ok")}
    if parity_res:
        p1_metrics["hd2d_parity"] = {
            "parity_score": parity_res.get("parity_score"),
            "parity_ok": parity_res.get("parity_ok"),
            "layout_ssim": parity_res.get("layout_ssim"),
            "hue_emd": parity_res.get("hue_emd"),
            "top_gaps": parity_res.get("top_gaps", [])[:3],
        }
        if not parity_res.get("parity_ok", True):
            gap_summary = "; ".join(
                f"{g['code']} (-{g['penalty']}): {g['advice']}" for g in parity_res.get("top_gaps", [])[:3]
            )
            msg = f"HD2D_VISUAL_PARITY_GAP: score={parity_res.get('parity_score')}/100 (<78.0); {gap_summary}"
            (p1_issues if (enforce_strict or enforce_commercial) else p1_warns).append(msg)
    add_pillar("1. Art Direction, Color & Light", "Gurney / Bruce Block", p1_issues, p1_warns, p1_metrics)

    p2_issues = list(comp_res.get("issues", [])) + list(silh_res.get("issues", [])) + rig_issues
    p2_warns = list(comp_res.get("warnings", [])) + list(silh_res.get("warnings", []))
    if not uses_living_or_skeletal:
        p2_warns.append("NO_LIVING_OR_SKELETAL_CHARACTER_KIT: consider wiring `LudusLivingCharacterKit` or `LudusSkeletal2DKit` to eliminate stiff sprite swap.")
    add_pillar("2. Composition, Silhouettes & Living Motion", "Framed Ink / Illusion of Life / Force / Pixel Logic", p2_issues, p2_warns, {"fccr": comp_res.get("focal_contrast_concentration_ratio"), "notan_trans": comp_res.get("notan_transition_rate"), "sprites_audited": silh_res.get("sprites_audited"), "rigs_audited": rigs_audited, "uses_living_or_skeletal": uses_living_or_skeletal})

    if use_godot_native_pillars:
        p3_issues: List[str] = []
        p3_warns: List[str] = []
        if not godot_res.get("has_3d_combat_juice"):
            (p3_issues if enforce_commercial else p3_warns).append(
                "HD2D_JUICE_MISSING_3D_COMBAT_FEEDBACK: add world-space Label3D floating damage numbers and 3D particle VFX emitters."
            )
        if not godot_res.get("has_adaptive_bgm"):
            (p3_issues if enforce_commercial else p3_warns).append(
                "HD2D_AUDIO_MISSING_ADAPTIVE_BGM: implement adaptive BGM mood/scene switching with impact ducking."
            )
        if not godot_res.get("has_layered_hurt_particles"):
            p3_warns.append("HD2D_VFX_MISSING_LAYERED_HURT_PARTICLES: add layered hit/hurt particle emitters for combat impact feel.")
        if not godot_res.get("has_surface_footsteps"):
            p3_warns.append("HD2D_JRPG_MISSING_SURFACE_FOOTSTEPS: add surface-differentiated footsteps (stone/wood/grass/water).")
        if not godot_res.get("has_shader_combat_vfx"):
            p3_warns.append("HD2D_VFX_MISSING_SHADER_COMBAT: add custom .gdshader slash arcs & radial impact shockwave rings.")
        add_pillar(
            "3. Game Feel, 9-Layer VFX & Audio",
            "Swink / Cooper / Williams / Gilland / Stevens / Marks",
            p3_issues,
            p3_warns,
            {
                "engine": "godot_4",
                "has_3d_combat_juice": godot_res.get("has_3d_combat_juice"),
                "has_layered_hurt_particles": godot_res.get("has_layered_hurt_particles"),
                "has_adaptive_bgm": godot_res.get("has_adaptive_bgm"),
                "has_surface_footsteps": godot_res.get("has_surface_footsteps"),
                "has_shader_combat_vfx": godot_res.get("has_shader_combat_vfx"),
            },
        )

        p4_issues: List[str] = []
        p4_warns: List[str] = []
        if not godot_res.get("has_title_flow"):
            (p4_issues if enforce_commercial else p4_warns).append(
                "HD2D_JUICE_MISSING_TITLE_FLOW: add diegetic title screen entry with start_new_game / continue_game flow."
            )
        if not godot_res.get("has_mobile_touch_support"):
            p4_warns.append("HD2D_MOBILE_TOUCH_MISSING: wire touch emulation and virtual touch controls for mobile play.")
        if not godot_res.get("has_mobile_responsive_hud"):
            p4_warns.append("HD2D_MOBILE_RESPONSIVE_HUD_MISSING: ensure HUD scales cleanly for mobile/compact viewports.")
        for msg in list(godot_res.get("issues", [])) + list(godot_res.get("warnings", [])):
            if msg.startswith("HD2D_WEB_FONT_MISSING_CJK"):
                (p4_issues if (enforce_strict or enforce_commercial) else p4_warns).append(msg)
                break
        if godot_res.get("dev_cheat_hud_locations"):
            (p4_issues if (enforce_strict or enforce_commercial) else p4_warns).append(
                f"HD2D_DEV_CHEAT_HUD_EXPOSED: remove dev/cheat HUD buttons from player UI ({godot_res['dev_cheat_hud_locations'][:4]})."
            )
        if godot_res.get("small_font_locations"):
            p4_warns.append(
                f"HD2D_UI_SMALL_FONT_DETECTED: raise cramped UI font sizes ({godot_res['small_font_locations'][:4]})."
            )
        add_pillar(
            "4. UX, Onboarding, Adaptive BGM & A11y",
            "Hodent / Lemarchand / Anthropy & Clark",
            p4_issues,
            p4_warns,
            {
                "engine": "godot_4",
                "has_title_flow": godot_res.get("has_title_flow"),
                "has_mobile_touch_support": godot_res.get("has_mobile_touch_support"),
                "has_mobile_responsive_hud": godot_res.get("has_mobile_responsive_hud"),
                "has_bundled_cjk_font": godot_res.get("has_bundled_cjk_font"),
                "dev_cheat_hud_locations": godot_res.get("dev_cheat_hud_locations"),
                "small_font_locations": godot_res.get("small_font_locations"),
            },
        )

        p5_issues: List[str] = []
        p5_warns: List[str] = []
        if not godot_res.get("has_zero_invisible_walls_physics"):
            (p5_issues if (enforce_strict or enforce_commercial) else p5_warns).append(
                f"HD2D_ENV_BOUNDARY_PHYSICS_VIOLATION: replace ad-hoc coordinate air-walls with CharacterBody3D.move_and_slide() + StaticBody3D barriers (coord_wall_files={godot_res.get('coord_wall_files')})."
            )
        if godot_res.get("unsafe_export_io_detected"):
            p5_issues.append(
                "HD2D_EXPORT_IO_UNSAFE_DISK_LOAD: detected Image.load_from_file/append_from_file on res:// assets; use ResourceLoader.load(res_path)."
            )
        if godot_res.get("format_ternary_mismatch_locations"):
            p5_issues.append(
                f"HD2D_GDSCRIPT_FORMAT_TERNARY_MISMATCH: fix GDScript format ternary mismatch ({godot_res['format_ternary_mismatch_locations'][:4]})."
            )
        if godot_res.get("typed_array_ternary_locations"):
            p5_issues.append(
                f"HD2D_GDSCRIPT_TYPED_ARRAY_TERNARY: fix typed Array ternary assignment ({godot_res['typed_array_ternary_locations'][:4]})."
            )
        if not godot_res.get("has_mobile_thermal_gov"):
            p5_warns.append(
                "HD2D_MOBILE_THERMAL_OR_FRUSTUM_MISSING: wire mobile thermal FPS cap (Engine.max_fps), SubViewport.UPDATE_DISABLED & frustum-safe actor follow."
            )
        add_pillar(
            "5. Engine Architecture & Safety",
            "Nystrom / Millington / Godot 4 Safety",
            p5_issues,
            p5_warns,
            {
                "engine": "godot_4",
                "has_zero_invisible_walls_physics": godot_res.get("has_zero_invisible_walls_physics"),
                "unsafe_export_io_detected": godot_res.get("unsafe_export_io_detected"),
                "format_ternary_mismatch_locations": godot_res.get("format_ternary_mismatch_locations"),
                "typed_array_ternary_locations": godot_res.get("typed_array_ternary_locations"),
                "has_mobile_thermal_gov": godot_res.get("has_mobile_thermal_gov"),
            },
        )
    else:
        p3_issues = list(feel_res.get("issues", [])) + list(vfx_res.get("issues", [])) + list(craft_res.get("issues", []))
        p3_warns = list(feel_res.get("warnings", [])) + list(vfx_res.get("warnings", [])) + list(craft_res.get("warnings", []))
        add_pillar("3. Game Feel, 9-Layer VFX & Audio", "Swink / Cooper / Williams / Gilland / Stevens / Marks", p3_issues, p3_warns, {"feel_layers": feel_res.get("layer_count"), "dual_clock": feel_res.get("has_dual_clock"), "audio_pitch_var": feel_res.get("has_audio_pitch_variation")})

        add_pillar("4. UX, Onboarding, Adaptive BGM & A11y", "Hodent / Lemarchand / Anthropy & Clark", list(ux_res.get("issues", [])), list(ux_res.get("warnings", [])), {"has_adaptive_bgm": ux_res.get("has_adaptive_bgm"), "has_contextual_onboarding": ux_res.get("has_contextual_onboarding")})

        add_pillar("5. Engine Architecture & Fair AI", "Nystrom / Millington", list(arch_ai_res.get("issues", [])), list(arch_ai_res.get("warnings", [])), {"fixed_step": arch_ai_res.get("has_fixed_step"), "dt_clamp": arch_ai_res.get("has_dt_clamp"), "telegraph": arch_ai_res.get("has_telegraph"), "explicit_fsm": arch_ai_res.get("has_explicit_fsm")})

    p6_issues = list(bal_transitive.get("issues", [])) + list(bal_intransitive.get("issues", [])) + list(lvl_arch.get("issues", []))
    p6_warns = list(bal_transitive.get("warnings", [])) + list(bal_intransitive.get("warnings", [])) + list(lvl_arch.get("warnings", []))
    add_pillar("6. Balance Math & Level Architecture", "Schreiber & Romero / Adams & Dormans / Totten", p6_issues, p6_warns, {"has_cost_curve": bool(bal_transitive), "has_payoff_matrix": bool(bal_intransitive), "has_level_topology": bool(lvl_arch)})

    # Optional Pillar 7 (Engine-Native HD-2D Godot 4 Gate when project.godot is present)
    if is_godot:
        add_pillar(
            "7. HD-2D 3D-Pixel Diorama & Steam Readiness",
            "Octopath HD-2D / Blender / Godot 4 / Steam Checklist",
            list(godot_res.get("issues", [])),
            list(godot_res.get("warnings", [])),
            {
                "glb_assets_count": godot_res.get("glb_assets_count"),
                "has_matte_roughness": godot_res.get("has_matte_roughness"),
                "has_tilt_shift_dof": godot_res.get("has_tilt_shift_dof"),
                "has_break_and_boost": godot_res.get("has_break_and_boost"),
                "has_save_load": godot_res.get("has_save_load"),
                "enforce_commercial": enforce_commercial,
            },
        )

    total_issues = sum(len(p["issues"]) for p in pillars)
    total_warns = sum(len(p["warnings"]) for p in pillars)
    passed_pillars = sum(1 for p in pillars if p["status"] == "PASS")

    return {
        "schema": "ludus.v6_triangulation_audit.v1",
        "project": project_root.name,
        "genre": genre,
        "round": round_num,
        "visual_medium_track": track,
        "screenshot": str(shot) if shot else None,
        "north_star": str(north_star) if north_star else None,
        "overall_ok": total_issues == 0,
        "pillars_passed": passed_pillars,
        "pillars_total": len(pillars),
        "total_issues": total_issues,
        "total_warnings": total_warns,
        "pillars": pillars,
    }


def render_markdown_report(report: Dict[str, Any]) -> str:
    lines = [
        f"# 23-Book Triangulation Audit — `{report['project']}` (Round {report['round']})",
        "",
        f"- **Genre**: `{report['genre']}` | **Track**: `{report['visual_medium_track']}` | **Overall**: `{'PASS' if report['overall_ok'] else 'BLOCKED'}`",
        f"- **Scorecard**: `{report['pillars_passed']}/{report['pillars_total']}` pillars clean | `{report['total_issues']}` issues | `{report['total_warnings']}` warnings",
        "",
        "| Pillar | Book Anchors | Status | Issues | Warnings |",
        "|---|---|---|---|---|",
    ]
    for p in report["pillars"]:
        lines.append(f"| {p['pillar']} | {p['books']} | **{p['status']}** | {len(p['issues'])} | {len(p['warnings'])} |")
    lines.append("")
    lines.append("## Detailed Findings & Next-Loop Actions")
    for p in report["pillars"]:
        if not p["issues"] and not p["warnings"]:
            continue
        lines.append(f"### {p['pillar']} ({p['books']})")
        for iss in p["issues"]:
            lines.append(f"- **[ISSUE]** {iss}")
        for w in p["warnings"]:
            lines.append(f"- **[WARN]** {w}")
        lines.append("")
    if report["total_issues"] == 0 and report["total_warnings"] == 0:
        lines.append(f"All {report['pillars_total']} pillars (23-book engineering canon) passed cleanly with zero issues and zero warnings!")
    return "\n".join(lines) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser(description="LUDUS-HARNESS v6.1 Single-Command 23-Book Closed-Loop Triangulation Auditor")
    ap.add_argument("--project-root", required=True)
    ap.add_argument("--genre", default="auto")
    ap.add_argument("--html", default="")
    ap.add_argument("--screenshot", default="")
    ap.add_argument("--round", type=int, default=1)
    ap.add_argument("--strict", action="store_true")
    ap.add_argument("--commercial", action="store_true")
    ap.add_argument("--json-out", default="")
    ap.add_argument("--md-out", default="")
    args = ap.parse_args()

    root = Path(args.project_root)
    rep = run_v6_triangulation_audit(
        root,
        genre=args.genre,
        html_path=Path(args.html) if args.html else None,
        screenshot_path=Path(args.screenshot) if args.screenshot else None,
        round_num=args.round,
        enforce_strict=args.strict,
        enforce_commercial=args.commercial,
    )
    if args.json_out:
        out_j = Path(args.json_out)
        out_j.parent.mkdir(parents=True, exist_ok=True)
        out_j.write_text(json.dumps(rep, indent=2, ensure_ascii=False), encoding="utf-8")
    if args.md_out:
        out_m = Path(args.md_out)
        out_m.parent.mkdir(parents=True, exist_ok=True)
        out_m.write_text(render_markdown_report(rep), encoding="utf-8")
    print(json.dumps({
        "overall_ok": rep["overall_ok"],
        "pillars_passed": rep["pillars_passed"],
        "pillars_total": rep["pillars_total"],
        "total_issues": rep["total_issues"],
        "total_warnings": rep["total_warnings"],
        "summary": [{p["pillar"]: p["status"]} for p in rep["pillars"]],
    }, indent=2, ensure_ascii=False))
    return 0 if rep["overall_ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
