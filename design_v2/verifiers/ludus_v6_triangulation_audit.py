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
import inspect
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

VERIFIERS_DIR = Path(__file__).resolve().parent
if str(VERIFIERS_DIR) not in sys.path:
    sys.path.insert(0, str(VERIFIERS_DIR))

import balance_and_level_gate
import oklch_palette_engine
import ux_audio_a11y_gate
import vfx_and_style_gate
from ai_and_arch_gate import audit_ai_and_arch_static
from anim_motion_gate import audit_actor_atlas_motion
from art_direction_v5_gate import audit_art_direction_v5, detect_visual_medium_track
from balance_and_level_gate import (
    audit_cascading_certainty_and_concentric_hygiene,
    audit_feedback_loops_and_flow_cup,
    audit_intransitive_payoff_matrix,
    audit_lanchester_encounter_balance,
    audit_level_architecture,
    audit_transitive_cost_curve,
    audit_verb_object_elegance_and_scale,
)
from composition_and_silhouette_gate import (
    audit_framed_ink_composition,
    audit_sprite_sheet_directory,
)
from craft_and_alignment_gate import audit_craft_and_alignment
from detail_density_gate import audit_actor_detail_density, audit_scene_bandpass_detail
from cinematic_25d_gate import evaluate_cinematic_25d_project
from evidence_manifest_and_scorecard_gate import audit_evidence_manifest
from hd2d_godot_gate import audit_hd2d_godot_project
from hd2d_visual_parity_loop import compare_to_reference
from hd2d_web_gate import audit_hd2d_web_project
from threejs_vfx_and_diagnostics_gate import evaluate_threejs_vfx_and_diagnostics
from north_star_fidelity_gate import audit_north_star_fidelity
from oklch_palette_engine import (
    audit_lighting_and_shadow_physics,
    audit_screenshot_gamut_mask,
    build_gamut_mask_from_bible,
)
from readability_25d_gate import audit_readability_25d
from ux_audio_a11y_gate import audit_ux_audio_a11y_v58 as audit_ux_audio_a11y
from vfx_and_style_gate import audit_post_hit_feel_v53, audit_vfx_and_style_craft

_EXCLUDED_SCREENSHOT_TOKENS = (
    "north_star",
    "blueprint",
    "diff",
    "overlay",
    "barcode",
    "coherence",
    "layer_mask",
    "_mask",
)
_EXCLUDED_SRC_DIR_PARTS = {"node_modules", "dist", ".git", "__pycache__", ".vite", "build"}
_VITE_SRC_EXTS = {".js", ".mjs", ".ts", ".tsx", ".css"}


CANONICAL_23_BOOKS_REGISTRY: List[Dict[str, Any]] = [
    {
        "id": "B01",
        "author": "Jesse Schell",
        "title": "The Art of Game Design (3e, 2020)",
        "pillar": "6. Balance Math & Level Architecture",
        "runtime_kits": ["ludus_onboarding_kit.js", "ludus_economy_balance_kit.js"],
        "verifier_gates": ["balance_and_level_gate.py", "ux_audio_a11y_gate.py", "game_feel_live_probe.py"],
    },
    {
        "id": "B02",
        "author": "Tynan Sylvester",
        "title": "Designing Games (2013)",
        "pillar": "6. Balance Math & Level Architecture",
        "runtime_kits": ["ludus_economy_balance_kit.js"],
        "verifier_gates": [
            "balance_and_level_gate.py:audit_verb_object_elegance_and_scale",
            "balance_and_level_gate.py:audit_feedback_loops_and_flow_cup",
            "balance_and_level_gate.py:audit_cascading_certainty_and_concentric_hygiene",
        ],
    },
    {
        "id": "B03",
        "author": "Anna Anthropy & Naomi Clark",
        "title": "A Game Design Vocabulary (2014)",
        "pillar": "4. UX, Onboarding, Adaptive BGM & A11y",
        "runtime_kits": ["ludus_onboarding_kit.js", "ludus_audio_feel_kit.js"],
        "verifier_gates": [
            "balance_and_level_gate.py:audit_verb_object_elegance_and_scale",
            "ux_audio_a11y_gate.py",
            "composition_and_silhouette_gate.py",
        ],
    },
    {
        "id": "B04",
        "author": "Adam Kramarzewski & Ennio De Nucci",
        "title": "Practical Game Design (2e, 2023)",
        "pillar": "6. Balance Math & Level Architecture",
        "runtime_kits": ["ludus_economy_balance_kit.js:simulateLanchesterAttrition", "ludus_onboarding_kit.js"],
        "verifier_gates": [
            "balance_and_level_gate.py:audit_lanchester_encounter_balance",
            "balance_and_level_gate.py:audit_level_architecture",
        ],
    },
    {
        "id": "B05",
        "author": "Richard Lemarchand",
        "title": "A Playful Production Process (2021)",
        "pillar": "4. UX, Onboarding, Adaptive BGM & A11y",
        "runtime_kits": ["ludus_engine_core_kit.js", "ludus_three_vfx_and_test_hooks_kit.js"],
        "verifier_gates": [
            "balance_and_level_gate.py:audit_cascading_certainty_and_concentric_hygiene",
            "source_bound_selftest_gate.py",
            "evidence_manifest_and_scorecard_gate.py",
            "hd2d_godot_gate.py",
            "hd2d_web_gate.py",
            "cinematic_25d_gate.py",
        ],
    },
    {
        "id": "B06",
        "author": "Celia Hodent",
        "title": "The Gamer's Brain (2e, 2026)",
        "pillar": "4. UX, Onboarding, Adaptive BGM & A11y",
        "runtime_kits": ["ludus_onboarding_kit.js", "ludus_one_hand_input.js"],
        "verifier_gates": ["ux_audio_a11y_gate.py", "oklch_palette_engine.py"],
    },
    {
        "id": "B07",
        "author": "Steve Swink",
        "title": "Game Feel (2009)",
        "pillar": "3. Game Feel, 9-Layer VFX & Audio",
        "runtime_kits": [
            "ludus_game_feel_kit.js",
            "ludus_engine_core_kit.js",
            "ludus_action_timeline_kit.js",
            "ludus_combat_fairness_kit.js",
        ],
        "verifier_gates": ["game_feel_live_probe.py", "fighting_2d_feel_probe.py", "vfx_and_style_gate.py"],
    },
    {
        "id": "B08",
        "author": "Jonathan Cooper",
        "title": "Game Anim (2e, 2021)",
        "pillar": "3. Game Feel, 9-Layer VFX & Audio",
        "runtime_kits": [
            "ludus_game_feel_kit.js",
            "ludus_skeletal_2d_kit.js",
            "ludus_cinematic_25d_three_kit.js",
            "ludus_action_timeline_kit.js",
            "hd2d_animated_actor.gd",
        ],
        "verifier_gates": [
            "fighting_2d_feel_probe.py",
            "craft_and_alignment_gate.py",
            "anim_biomechanics_gate.py",
            "actor_craft_and_airborne_gate.py",
            "hd2d_godot_gate.py",
        ],
    },
    {
        "id": "B09",
        "author": "Richard Williams",
        "title": "The Animator's Survival Kit (2001)",
        "pillar": "3. Game Feel, 9-Layer VFX & Audio",
        "runtime_kits": ["ludus_living_character_kit.js", "ludus_game_feel_kit.js"],
        "verifier_gates": ["composition_and_silhouette_gate.py", "vfx_and_style_gate.py", "anim_motion_gate.py"],
    },
    {
        "id": "B10",
        "author": "Joseph Gilland",
        "title": "Elemental Magic, Vol. 1 (2009)",
        "pillar": "3. Game Feel, 9-Layer VFX & Audio",
        "runtime_kits": ["ludus_vfx_kit.js", "ludus_three_vfx_and_test_hooks_kit.js", "hd2d_particle_vfx_kit.gd"],
        "verifier_gates": [
            "vfx_and_style_gate.py",
            "craft_and_alignment_gate.py",
            "threejs_vfx_and_diagnostics_gate.py",
        ],
    },
    {
        "id": "B11",
        "author": "Bruce Block",
        "title": "The Visual Story (3e, 2020)",
        "pillar": "1. Art Direction, Color & Light",
        "runtime_kits": [
            "ludus_diorama_lighting_kit.js",
            "ludus_hd2d_three_kit.js",
            "ludus_cinematic_25d_three_kit.js",
            "agx_tonemap_canvas_webgl.js",
        ],
        "verifier_gates": [
            "oklch_palette_engine.py",
            "art_direction_v5_gate.py",
            "cinema_lookdev_gate.py",
            "visual_cognitive_pacing_verifier.py",
        ],
    },
    {
        "id": "B12",
        "author": "Richard Stevens & Dave Raybould",
        "title": "The Game Audio Tutorial (2011)",
        "pillar": "3. Game Feel, 9-Layer VFX & Audio",
        "runtime_kits": ["ludus_audio_feel_kit.js", "ludus_adaptive_bgm_kit.js"],
        "verifier_gates": ["vfx_and_style_gate.py", "ux_audio_a11y_gate.py"],
    },
    {
        "id": "B13",
        "author": "Aaron Marks",
        "title": "The Complete Guide to Game Audio (3e, 2017)",
        "pillar": "3. Game Feel, 9-Layer VFX & Audio",
        "runtime_kits": ["ludus_audio_feel_kit.js", "ludus_adaptive_bgm_kit.js"],
        "verifier_gates": ["ux_audio_a11y_gate.py", "hd2d_godot_gate.py", "hd2d_web_gate.py"],
    },
    {
        "id": "B14",
        "author": "James Gurney",
        "title": "Color and Light (2010)",
        "pillar": "1. Art Direction, Color & Light",
        "runtime_kits": [
            "ludus_diorama_lighting_kit.js",
            "ludus_hd2d_three_kit.js",
            "ludus_cinematic_25d_three_kit.js",
            "sprite_normal_rim_shader.js",
        ],
        "verifier_gates": [
            "oklch_palette_engine.py:audit_screenshot_gamut_mask",
            "oklch_palette_engine.py:audit_lighting_and_shadow_physics",
            "cinema_lookdev_gate.py",
            "planar_puddle_reflection_gate.py",
        ],
    },
    {
        "id": "B15",
        "author": "Marcos Mateu-Mestre",
        "title": "Framed Ink (2010)",
        "pillar": "2. Composition, Silhouettes & Living Motion",
        "runtime_kits": ["ludus_diorama_lighting_kit.js"],
        "verifier_gates": ["composition_and_silhouette_gate.py:audit_framed_ink_composition", "foreground_craft_gate.py"],
    },
    {
        "id": "B16",
        "author": "Frank Thomas & Ollie Johnston",
        "title": "The Illusion of Life (1981)",
        "pillar": "2. Composition, Silhouettes & Living Motion",
        "runtime_kits": ["ludus_living_character_kit.js", "ludus_game_feel_kit.js", "ludus_cinematic_25d_three_kit.js"],
        "verifier_gates": ["composition_and_silhouette_gate.py:audit_sprite_sheet_directory", "anim_biomechanics_gate.py"],
    },
    {
        "id": "B17",
        "author": "Mike Mattesi",
        "title": "Force: Dynamic Life Drawing (2017)",
        "pillar": "2. Composition, Silhouettes & Living Motion",
        "runtime_kits": ["ludus_living_character_kit.js", "ludus_skeletal_2d_kit.js", "ludus_cinematic_25d_three_kit.js"],
        "verifier_gates": [
            "composition_and_silhouette_gate.py:audit_sprite_force_and_silhouette",
            "actor_craft_and_airborne_gate.py",
        ],
    },
    {
        "id": "B18",
        "author": "Michael Azzi",
        "title": "Pixel Logic (2020)",
        "pillar": "1. Art Direction, Color & Light",
        "runtime_kits": [
            "hd2d_animated_actor.gd",
            "ludus_hd2d_three_kit.js",
            "ludus_cinematic_25d_three_kit.js",
        ],
        "verifier_gates": [
            "north_star_fidelity_gate.py:audit_integer_pixel_grid",
            "art_direction_v5_gate.py",
            "hd2d_web_gate.py",
            "cinematic_25d_gate.py",
        ],
    },
    {
        "id": "B19",
        "author": "Christopher W. Totten",
        "title": "An Architectural Approach to Level Design (2e, 2019)",
        "pillar": "6. Balance Math & Level Architecture",
        "runtime_kits": ["ludus_onboarding_kit.js:createKishotenketsuDirector", "ludus_hd2d_three_kit.js"],
        "verifier_gates": [
            "balance_and_level_gate.py:audit_level_architecture",
            "hd2d_world_clearance_and_stage_gate.py",
        ],
    },
    {
        "id": "B20",
        "author": "Ian Schreiber & Brenda Romero",
        "title": "Game Balance (2021)",
        "pillar": "6. Balance Math & Level Architecture",
        "runtime_kits": ["ludus_economy_balance_kit.js"],
        "verifier_gates": [
            "balance_and_level_gate.py:audit_transitive_cost_curve",
            "balance_and_level_gate.py:audit_intransitive_payoff_matrix",
        ],
    },
    {
        "id": "B21",
        "author": "Ernest Adams & Joris Dormans",
        "title": "Game Mechanics: Advanced Game Design (2012)",
        "pillar": "6. Balance Math & Level Architecture",
        "runtime_kits": ["ludus_economy_balance_kit.js:createEconomyGraph"],
        "verifier_gates": ["balance_and_level_gate.py:audit_feedback_loops_and_flow_cup"],
    },
    {
        "id": "B22",
        "author": "Ian Millington",
        "title": "AI for Games (3e, 2019)",
        "pillar": "5. Engine Architecture & Fair AI",
        "runtime_kits": ["ludus_ai_steering_kit.js", "ludus_combat_fairness_kit.js"],
        "verifier_gates": ["ai_and_arch_gate.py:audit_sim_trace_fairness", "ai_and_arch_gate.py:audit_ai_and_arch_static"],
    },
    {
        "id": "B23",
        "author": "Robert Nystrom",
        "title": "Game Programming Patterns (2014)",
        "pillar": "5. Engine Architecture & Fair AI",
        "runtime_kits": ["ludus_engine_core_kit.js", "ludus_three_vfx_and_test_hooks_kit.js"],
        "verifier_gates": [
            "ai_and_arch_gate.py:audit_ai_and_arch_static",
            "deterministic_replay_fuzzer.py",
            "threejs_vfx_and_diagnostics_gate.py",
        ],
    },
]


_EXCLUDED_SCREENSHOT_TOKENS = (
    "north_star",
    "blueprint",
    "diff",
    "overlay",
    "barcode",
    "coherence",
    "contact_sheet",
    "thumb",
)


def _find_best_screenshot(project_root: Path, explicit: Optional[Path]) -> Optional[Path]:
    if explicit and explicit.is_file():
        return explicit
    search_dirs = (
        project_root / "audit",
        project_root / "docs" / "screenshots",
        project_root / "artifacts",
        project_root / "godot_project" / "screenshots",
    )
    for sdir in search_dirs:
        if not sdir.is_dir():
            continue
        for pat in ("*combat*.png", "*gameplay*.png", "*live*.png", "*play*.png", "*.png"):
            cands = sorted(
                p for p in sdir.glob(pat)
                if p.is_file() and not any(tok in p.name.lower() for tok in _EXCLUDED_SCREENSHOT_TOKENS)
            )
            if cands:
                return cands[-1]
    return None


def _find_layer_mask(project_root: Path) -> Optional[Path]:
    audit_dir = project_root / "audit"
    if not audit_dir.is_dir():
        return None
    cands = sorted(audit_dir.glob("*layer_mask*.png"))
    return cands[-1] if cands else None


def _find_live_pair_for_mask(
    project_root: Path,
    mask_path: Path,
    explicit_shot: Optional[Path],
    fallback_shot: Optional[Path],
) -> Optional[Path]:
    """
    Generic, game-agnostic live-screenshot pairing for a detected `*layer_mask*.png`:
      1. Explicit `--screenshot` always wins.
      2. Exact stem match (`<prefix>_layer_mask(s).png` -> `<prefix>.png`).
      3. Immediately preceding non-mask PNG in sorted capture order within `audit/`.
      4. Fallback to `_find_best_screenshot`.
    """
    if explicit_shot and explicit_shot.is_file():
        return explicit_shot
    stem_clean = re.sub(r"_?layer_masks?$", "", mask_path.stem, flags=re.IGNORECASE)
    if stem_clean and stem_clean != mask_path.stem:
        exact = mask_path.with_name(f"{stem_clean}.png")
        if exact.is_file():
            return exact
    audit_dir = mask_path.parent
    if audit_dir.is_dir():
        all_pngs = sorted(audit_dir.glob("*.png"))
        preceding = [
            p for p in all_pngs
            if p.name < mask_path.name
            and not any(tok in p.name.lower() for tok in _EXCLUDED_SCREENSHOT_TOKENS)
        ]
        if preceding:
            return preceding[-1]
    return fallback_shot


def _find_north_star(project_root: Path) -> Optional[Path]:
    search_dirs = (
        project_root / "audit",
        project_root / "docs" / "screenshots",
        project_root / "artifacts",
    )
    for sdir in search_dirs:
        if not sdir.is_dir():
            continue
        for ext in ("png", "jpg", "jpeg", "webp"):
            p = sdir / f"north_star_style_frame.{ext}"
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
    seen: set[Path] = set()

    def _add(p: Path) -> None:
        if not p.is_file():
            return
        try:
            rp = p.resolve()
        except Exception:
            rp = p
        if rp not in seen:
            seen.add(rp)
            files.append(p)

    if explicit_html and explicit_html.is_file():
        _add(explicit_html)
    else:
        for cand in (project_root / "dist" / "index.html", project_root / "index.html"):
            if cand.is_file():
                _add(cand)
                break

    tracks_dir = project_root / "tracks"
    if tracks_dir.is_dir():
        for js in sorted(tracks_dir.glob("**/*.js")):
            if not any(part in _EXCLUDED_SRC_DIR_PARTS for part in js.relative_to(project_root).parts):
                _add(js)

    # Scan modern Vite / TypeScript / ESM `src/` trees (excluding node_modules, dist, .d.ts)
    src_dir = project_root / "src"
    if src_dir.is_dir():
        for p in sorted(src_dir.rglob("*")):
            if not p.is_file():
                continue
            rel_parts = p.relative_to(project_root).parts
            if any(part in _EXCLUDED_SRC_DIR_PARTS for part in rel_parts):
                continue
            name_low = p.name.lower()
            if name_low.endswith(".d.ts"):
                continue
            if p.suffix.lower() in _VITE_SRC_EXTS:
                _add(p)

    return files


def _scan_actor_atlases_v2(project_root: Path, enforce_strict: bool = False) -> Dict[str, Any]:
    """
    Universal scan for `ludus.actor_atlas.v2` multi-channel animated actor atlases across
    `public/assets`, `assets`, and `baked_assets`.

    v7.2 Anti-Goodhart Upgrade:
      NEVER grants "Living Rig" credit merely because `frame_count >= 12` in JSON!
      Every detected atlas MUST pass real pixel-silhouette motion (`ANIM-MOTION-V72-01`)
      and is audited for interior structural detail (`DETAIL-DENSITY-V72-01`).
    """
    candidates: List[Path] = []
    seen: set[Path] = set()
    for base in (project_root / "public" / "assets", project_root / "assets", project_root / "baked_assets"):
        if not base.is_dir():
            continue
        for p in sorted(base.rglob("*_atlas.json")):
            if any(part in _EXCLUDED_SRC_DIR_PARTS for part in p.relative_to(project_root).parts):
                continue
            rp = p.resolve()
            if rp not in seen:
                seen.add(rp)
                candidates.append(p)

    audited_atlases: List[Dict[str, Any]] = []
    verified_living_count = 0
    total_frames_all = 0
    issues: List[str] = []
    warnings: List[str] = []
    evidence_paths: List[str] = []

    for ap in candidates:
        try:
            data = json.loads(ap.read_text(encoding="utf-8"))
        except Exception as exc:
            issues.append(f"CORRUPT_ACTOR_ATLAS_V2: {ap.name} ({exc})")
            continue
        if not isinstance(data, dict) or data.get("schema") != "ludus.actor_atlas.v2":
            continue

        evidence_paths.append(str(ap.relative_to(project_root)))
        motion_res = audit_actor_atlas_motion(ap, enforce_strict=enforce_strict)
        alb_path = Path(motion_res["albedo_png"]) if motion_res.get("albedo_png") else None
        detail_res = (
            audit_actor_detail_density(alb_path, atlas_json_path=ap)
            if (alb_path and alb_path.is_file())
            else None
        )

        fc = int(motion_res.get("total_frames", 0))
        total_frames_all += fc
        motion_ok = bool(motion_res.get("anim_motion_ok", False))
        detail_ok = bool(detail_res.get("actor_detail_ok", False)) if detail_res else False

        for iss in motion_res.get("issues", []):
            issues.append(f"{ap.name}: {iss}")
        for w in motion_res.get("warnings", []):
            warnings.append(f"{ap.name}: {w}")
        if detail_res:
            for iss in detail_res.get("issues", []):
                (issues if enforce_strict else warnings).append(f"{ap.name}: {iss}")

        if motion_ok and fc >= 4:
            verified_living_count += 1

        audited_atlases.append({
            "file": ap.name,
            "name": data.get("name", ap.stem),
            "clips_audited": motion_res.get("clips_audited", 0),
            "frames": fc,
            "anim_motion_ok": motion_ok,
            "actor_detail_ok": detail_ok,
            "detail_rho": detail_res.get("rho") if detail_res else None,
            "detail_colors_5bit": detail_res.get("interior_colors_5bit") if detail_res else None,
        })

    return {
        "audited_count": len(audited_atlases),
        "verified_living_count": verified_living_count,
        "total_frames": total_frames_all,
        "atlases": audited_atlases,
        "evidence_paths": evidence_paths,
        "issues": issues,
        "warnings": warnings,
    }


def _audit_all_sprite_dirs(project_root: Path, enforce_strict: bool = False) -> Dict[str, Any]:
    """Scan `baked_assets`, `public/assets`, and `assets` for standalone RGBA sprites (excluding atlas maps)."""
    total_sprites = 0
    all_issues: List[str] = []
    all_warnings: List[str] = []
    dirs_scanned: List[str] = []
    for rel in ("baked_assets", "public/assets", "assets"):
        d = project_root / rel
        if not d.is_dir():
            continue
        # Skip channel-baked atlas textures (`*_albedo.png`, `*_normal.png`, `*_emission.png`) here because
        # multi-frame atlases are audited per-frame by `ANIM-MOTION-V72-01` & `DETAIL-DENSITY-V72-01`.
        _aux_or_sheet_png_suffixes = (
            "_albedo.png",
            "_normal.png",
            "_emission.png",
            "_partid.png",
            "_orm.png",
            "_roughness.png",
            "_ao.png",
            "_depth.png",
            "_360_turnaround_8view.png",
            "_turnaround_sheet.png",
            "_outfits_sheet.png",
        )
        loose_pngs = [
            p for p in sorted(d.glob("*.png"))
            if not p.name.lower().endswith(_aux_or_sheet_png_suffixes)
        ]
        if not loose_pngs:
            continue
        if rel == "baked_assets":
            res = audit_sprite_sheet_directory(d, enforce_strict=enforce_strict)
            total_sprites += int(res.get("sprites_audited") or 0)
            all_issues.extend(res.get("issues") or [])
            all_warnings.extend(res.get("warnings") or [])
            if res.get("sprites_audited"):
                dirs_scanned.append(rel)
        else:
            from composition_and_silhouette_gate import audit_sprite_force_and_silhouette
            from PIL import Image

            non_actor_prefixes = (
                "bg_", "vfx_", "ui_", "map_", "tile_", "prop_",
                "tower_", "building_", "structure_", "shrine_", "turret_", "icon_",
            )
            counted = 0
            for p in loose_pngs:
                if p.name.lower().startswith(non_actor_prefixes):
                    continue
                try:
                    im = Image.open(p).convert("RGBA")
                    sres = audit_sprite_force_and_silhouette(im, pose_kind="action")
                    counted += 1
                    for iss in sres.get("issues", []):
                        (all_issues if enforce_strict else all_warnings).append(f"{p.name}: {iss}")
                    for w in sres.get("warnings", []):
                        all_warnings.append(f"{p.name}: {w}")
                except Exception:
                    continue
            if counted > 0:
                total_sprites += counted
                dirs_scanned.append(rel)
    return {
        "sprites_audited": total_sprites,
        "dirs_scanned": dirs_scanned,
        "issues": all_issues,
        "warnings": all_warnings,
    }


def run_v6_triangulation_audit(
    project_root: Path,
    genre: str = "auto",
    html_path: Optional[Path] = None,
    screenshot_path: Optional[Path] = None,
    round_num: int = 1,
    enforce_strict: bool = False,
    enforce_commercial: bool = False,
    enforce_long_form: bool = False,
) -> Dict[str, Any]:
    sources = _collect_sources(project_root, html_path)
    shot = _find_best_screenshot(project_root, screenshot_path)
    layer_mask = _find_layer_mask(project_root)
    readability_shot = (
        _find_live_pair_for_mask(project_root, layer_mask, screenshot_path, shot)
        if layer_mask
        else None
    )
    north_star = _find_north_star(project_root)
    unified_map = _find_unified_map(project_root)
    track = detect_visual_medium_track(project_root)

    is_godot = (project_root / "godot_project" / "project.godot").is_file() or (project_root / "project.godot").is_file()
    godot_res: Dict[str, Any] = {}
    godot_gd_src = ""
    godot_gd_paths: List[Path] = []
    if is_godot:
        godot_res = audit_hd2d_godot_project(
            project_root,
            enforce_strict=enforce_strict,
            enforce_commercial=enforce_commercial,
            enforce_long_form=enforce_long_form,
            include_ux_audio_veto=False,
        )
        groot = project_root / "godot_project" if (project_root / "godot_project" / "project.godot").is_file() else project_root
        godot_gd_paths = sorted(groot.rglob("*.gd"))
        godot_gd_src = "\n".join(p.read_text(encoding="utf-8", errors="ignore") for p in godot_gd_paths)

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

    # Optional cross-module Pillar 1 auditors (seamlessly activate when present in oklch_palette_engine)
    colorblind_res: Dict[str, Any] = {}
    cb_auditor = getattr(oklch_palette_engine, "audit_colorblind_palette_and_frame", None)
    if callable(cb_auditor) and shot:
        try:
            sig = inspect.signature(cb_auditor)
            cb_kwargs: Dict[str, Any] = {}
            if "art_bible" in sig.parameters:
                cb_kwargs["art_bible"] = art_bible
            elif "palette" in sig.parameters and art_bible:
                cb_kwargs["palette"] = art_bible.get("palette") or art_bible.get("role_colors")
            if "enforce_strict" in sig.parameters:
                cb_kwargs["enforce_strict"] = enforce_strict
            if "image_path" in sig.parameters:
                cb_kwargs["image_path"] = shot
                colorblind_res = cb_auditor(**cb_kwargs) or {}
            elif "screenshot_path" in sig.parameters:
                cb_kwargs["screenshot_path"] = shot
                colorblind_res = cb_auditor(**cb_kwargs) or {}
            else:
                colorblind_res = cb_auditor(shot, **cb_kwargs) or {}
        except Exception:
            colorblind_res = {}

    block_val_res: Dict[str, Any] = {}
    block_val_auditor = getattr(oklch_palette_engine, "audit_block_color_value_hierarchy", None)
    if callable(block_val_auditor) and shot:
        try:
            sig = inspect.signature(block_val_auditor)
            bv_kwargs: Dict[str, Any] = {}
            if "enforce_strict" in sig.parameters:
                bv_kwargs["enforce_strict"] = enforce_strict
            block_val_res = block_val_auditor(shot, **bv_kwargs) or {}
        except Exception:
            block_val_res = {}

    # Pillar 2: Framed Ink Composition + Silhouette / Living Motion (`ANIM-MOTION-V72-01`) + Detail Density (`DETAIL-DENSITY-V72-01`) + 2.5D Readability
    comp_res = audit_framed_ink_composition(shot, north_star_path=north_star, enforce_strict=enforce_strict) if shot else {}
    silh_res = _audit_all_sprite_dirs(project_root, enforce_strict=enforce_strict)
    if (silh_res.get("sprites_audited") or 0) == 0 and is_godot:
        for cand in (
            project_root / "godot_project" / "assets" / "sprites",
            project_root / "assets" / "sprites",
        ):
            if cand.is_dir():
                g_silh = audit_sprite_sheet_directory(cand, enforce_strict=enforce_strict)
                if (g_silh.get("sprites_audited") or 0) > 0:
                    silh_res = {
                        "sprites_audited": g_silh.get("sprites_audited", 0),
                        "dirs_scanned": [str(cand.relative_to(project_root))],
                        "issues": list(g_silh.get("issues", [])),
                        "warnings": list(g_silh.get("warnings", [])),
                    }
                    break
    readability_res: Dict[str, Any] = {}
    scene_detail_res: Dict[str, Any] = {}
    if layer_mask and readability_shot and readability_shot.is_file():
        readability_res = audit_readability_25d(
            readability_shot,
            layer_mask,
            enforce_strict=enforce_strict,
        )
        scene_detail_res = audit_scene_bandpass_detail(
            readability_shot,
            layer_mask,
            north_star_path=north_star,
        )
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
    actor_atlas_v2 = _scan_actor_atlases_v2(project_root, enforce_strict=enforce_strict)
    rig_issues.extend(actor_atlas_v2["issues"])
    # v7.2 Anti-Goodhart: `ludus.actor_atlas.v2` ONLY satisfies Living Character Rig if it ACTUALLY passed
    # `ANIM-MOTION-V72-01` pixel-silhouette motion verification (`verified_living_count > 0`)!
    has_3d_glb_actors = bool(
        re.search(r"(createPixelNoir3DActor|parseLudusActorGlb|SkinnedMesh|realtime_3d_glb)", combined_src)
    )
    uses_living_or_skeletal = bool(
        re.search(r"(LudusLivingCharacterKit|LudusSkeletal2DKit|OpenBone|drawLivingSprite|createSkeletalPuppet|createLivingActor)", combined_src)
        or (is_godot and re.search(r"(Sprite3D|AnimatedSprite3D|Skeleton2D|AnimationPlayer)", godot_gd_src))
        or actor_atlas_v2["verified_living_count"] > 0
        or has_3d_glb_actors
    )

    # Pillars 3, 4, 5: Web/Canvas2D sources OR Track-D Godot native checks (never vacuous pass on empty JS!)
    use_godot_native_pillars = is_godot and not sources
    feel_res: Dict[str, Any] = {}
    vfx_res: Dict[str, Any] = {}
    craft_res: Dict[str, Any] = {}
    gilland_res: Dict[str, Any] = {}
    ux_res: Dict[str, Any] = {}
    arch_ai_res: Dict[str, Any] = {}
    if not use_godot_native_pillars:
        # Pillar 3: Feel, VFX & Craft
        feel_res = audit_post_hit_feel_v53(sources, genre=genre, enforce_strict=enforce_strict)
        vfx_res = audit_vfx_and_style_craft(sources, project_root=project_root, genre=genre, visual_track=track)
        craft_res = audit_craft_and_alignment(sources, genre=genre)

        # Optional cross-module Pillar 3 Gilland stagecraft auditor
        gilland_auditor = getattr(vfx_and_style_gate, "audit_gilland_vfx_stagecraft", None)
        if callable(gilland_auditor) and sources:
            try:
                sig = inspect.signature(gilland_auditor)
                g_kwargs: Dict[str, Any] = {}
                if "project_root" in sig.parameters:
                    g_kwargs["project_root"] = project_root
                if "genre" in sig.parameters:
                    g_kwargs["genre"] = genre
                if "enforce_strict" in sig.parameters:
                    g_kwargs["enforce_strict"] = enforce_strict
                gilland_res = gilland_auditor(sources, **g_kwargs) or {}
            except Exception:
                gilland_res = {}

        # Pillar 4: UX, Onboarding, Adaptive BGM & Accessibility
        ux_res = audit_ux_audio_a11y(sources, enforce_strict=enforce_strict)

        # Pillar 5: Engine Architecture & Fair AI
        arch_ai_res = audit_ai_and_arch_static(sources, genre=genre, enforce_strict=enforce_strict)

    # Optional v8.19 Pillar 3 WAV Mastering DSP hook (applies to BOTH Web and Godot projects)
    wav_dsp_res: Dict[str, Any] = {}
    wav_auditor = getattr(ux_audio_a11y_gate, "audit_wav_mastering_dsp", None)
    if callable(wav_auditor):
        try:
            wav_dsp_res = wav_auditor(project_root, enforce_strict=enforce_strict) or {}
        except Exception:
            wav_dsp_res = {}

    # Optional v8.19 Pillar 4 Track-D Godot dark-patterns hook
    godot_dp_res: Dict[str, Any] = {}
    dp_auditor = getattr(ux_audio_a11y_gate, "audit_dark_patterns", None)
    if callable(dp_auditor) and is_godot:
        try:
            godot_dp_res = dp_auditor(godot_gd_paths, enforce_strict=enforce_strict) or {}
        except Exception:
            godot_dp_res = {}

    # Pillar 6: Balance Math, Lanchester, Verb Elegance, Feedback/Flow-Cup, Cascading Hygiene, MBT Ledger & Level Architecture
    bal_transitive: Dict[str, Any] = {}
    bal_intransitive: Dict[str, Any] = {}
    lvl_arch: Dict[str, Any] = {}
    bal_lanchester: Dict[str, Any] = {}
    bal_verb_elegance: Dict[str, Any] = {}
    bal_feedback_flow: Dict[str, Any] = {}
    bal_mbt_ledger: Dict[str, Any] = {}
    if isinstance(space_lock.get("cost_curve"), dict):
        cc = space_lock["cost_curve"]
        bal_transitive = audit_transitive_cost_curve(cc.get("items", []), cc.get("anchor_weights", {}), mode=cc.get("mode", "pvp_identity"))
    if isinstance(space_lock.get("payoff_matrix"), dict):
        pm = space_lock["payoff_matrix"]
        bal_intransitive = audit_intransitive_payoff_matrix(pm.get("labels", []), pm.get("matrix", []))
    if isinstance(space_lock.get("level_topology"), dict):
        lvl_arch = audit_level_architecture(space_lock["level_topology"])
    if isinstance(space_lock.get("lanchester_encounters"), list):
        bal_lanchester = audit_lanchester_encounter_balance(space_lock["lanchester_encounters"])
    if isinstance(space_lock.get("verb_object_matrix"), dict):
        bal_verb_elegance = audit_verb_object_elegance_and_scale(space_lock["verb_object_matrix"])
    if isinstance(space_lock.get("feedback_loops"), dict):
        bal_feedback_flow = audit_feedback_loops_and_flow_cup(space_lock["feedback_loops"])
    has_dependency_stack = isinstance(space_lock.get("dependency_stack"), list) and len(space_lock["dependency_stack"]) > 0
    bal_cascading_hygiene = audit_cascading_certainty_and_concentric_hygiene(
        space_lock["dependency_stack"] if isinstance(space_lock.get("dependency_stack"), list) else [],
        project_root=project_root,
    )
    has_mbt_stat_ledger = False
    mbt_auditor = getattr(balance_and_level_gate, "audit_mbt_five_tier_stat_ledger", None)
    if callable(mbt_auditor) and isinstance(space_lock.get("mbt_stat_ledger"), dict):
        try:
            bal_mbt_ledger = mbt_auditor(space_lock["mbt_stat_ledger"]) or {}
            has_mbt_stat_ledger = True
        except Exception:
            bal_mbt_ledger = {}

    # Aggregate 6-Pillar (or 7-Pillar Track-D) 23-Book Scorecard (Four-State Model: PASS / WARN / FAIL / UNVERIFIED)
    pillars: List[Dict[str, Any]] = []
    src_labels = [str(p.relative_to(project_root)) if p.is_relative_to(project_root) else p.name for p in sources]

    def add_pillar(
        name: str,
        books: str,
        issues: List[str],
        warnings: List[str],
        extra: Dict[str, Any],
        evidence_sources: List[str],
    ) -> None:
        if issues:
            status = "FAIL"
        elif not evidence_sources:
            status = "UNVERIFIED"
        elif warnings:
            status = "WARN"
        else:
            status = "PASS"
        pillars.append({
            "pillar": name,
            "books": books,
            "status": status,
            "evidence_sources": evidence_sources,
            "issues": issues,
            "warnings": warnings,
            "metrics": extra,
        })

    p1_evidence: List[str] = []
    if sources:
        p1_evidence.extend(src_labels[:6])
    if art_bible:
        p1_evidence.append("ART_BIBLE.json")
    if shot:
        p1_evidence.append(str(shot.relative_to(project_root)) if shot.is_relative_to(project_root) else shot.name)
    if north_star:
        p1_evidence.append(str(north_star.relative_to(project_root)) if north_star.is_relative_to(project_root) else north_star.name)

    evidence_manifest_path = project_root / "artifacts" / "evidence.json"
    evidence_manifest_res: Dict[str, Any] = {}
    if evidence_manifest_path.is_file():
        evidence_manifest_res = audit_evidence_manifest(evidence_manifest_path, project_root=project_root)
        p1_evidence.append("artifacts/evidence.json")

    if is_godot:
        p1_evidence.append("project.godot")
    p1_issues = (
        list(taste_res.get("issues", []))
        + list(fidelity_res.get("issues", []))
        + list(colorblind_res.get("issues", []))
        + list(block_val_res.get("issues", []))
        + list(evidence_manifest_res.get("violations", []))
    )
    p1_warns = (
        [w for w in taste_res.get("warnings", []) if not w.startswith("TASTE_UNVERIFIED_CV_ONLY")]
        + list(fidelity_res.get("warnings", []))
        + list(colorblind_res.get("warnings", []))
        + list(block_val_res.get("warnings", []))
    )
    fidelity_status = "VERIFIED" if fidelity_res else "UNVERIFIED"
    if shot and not north_star:
        msg_ns = "FIDELITY_UNVERIFIED_MISSING_NORTH_STAR: live screenshot present but `audit/north_star_style_frame.png` is missing; North-Star fidelity is UNVERIFIED."
        (p1_issues if enforce_strict else p1_warns).append(msg_ns)
    if lighting_res and not lighting_res.get("lighting_physics_ok", True):
        p1_warns.append(f"LIGHTING_RATIO_OR_BLACK_SHADOW_WARN: ratio={lighting_res.get('lighting_ratio_okL')}, clipped_black={lighting_res.get('clipped_black_shadow_ratio')}")
    p1_metrics: Dict[str, Any] = {
        "track": track,
        "gamut": gamut_res,
        "lighting": lighting_res,
        "fidelity_ok": fidelity_res.get("fidelity_ok"),
        "fidelity_status": fidelity_status,
    }
    if colorblind_res:
        p1_metrics["colorblind"] = colorblind_res
    if block_val_res:
        p1_metrics["block_value_hierarchy"] = block_val_res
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
    add_pillar("1. Art Direction, Color & Light", "Gurney / Bruce Block", p1_issues, p1_warns, p1_metrics, p1_evidence)

    p2_evidence: List[str] = []
    if shot:
        p2_evidence.append(str(shot.relative_to(project_root)) if shot.is_relative_to(project_root) else shot.name)
    if layer_mask:
        p2_evidence.append(str(layer_mask.relative_to(project_root)) if layer_mask.is_relative_to(project_root) else layer_mask.name)
    p2_evidence.extend(actor_atlas_v2["evidence_paths"])
    if rigs_audited > 0:
        p2_evidence.append(f"rigs/({rigs_audited})")
    if silh_res["sprites_audited"] > 0:
        p2_evidence.extend(silh_res["dirs_scanned"])
    if combined_src.strip() and uses_living_or_skeletal and not actor_atlas_v2["evidence_paths"]:
        p2_evidence.extend(src_labels[:3])

    if is_godot:
        p2_evidence.append("project.godot")
    p2_issues = (
        list(comp_res.get("issues", []))
        + list(silh_res.get("issues", []))
        + list(readability_res.get("issues", []))
        + list(scene_detail_res.get("issues", []))
        + rig_issues
    )
    p2_warns = (
        list(comp_res.get("warnings", []))
        + list(silh_res.get("warnings", []))
        + list(readability_res.get("warnings", []))
        + list(scene_detail_res.get("warnings", []))
        + list(actor_atlas_v2.get("warnings", []))
    )
    if p2_evidence and not uses_living_or_skeletal:
        p2_warns.append("NO_LIVING_OR_SKELETAL_CHARACTER_KIT: consider wiring `LudusLivingCharacterKit`, `LudusSkeletal2DKit`, or a motion-verified `ludus.actor_atlas.v2` rig (`ANIM-MOTION-V72-01`) to eliminate stiff sprite swap.")
    total_sprites_and_atlases = int(silh_res.get("sprites_audited") or 0) + int(actor_atlas_v2["audited_count"])
    p2_metrics: Dict[str, Any] = {
        "fccr": comp_res.get("focal_contrast_concentration_ratio"),
        "notan_trans": comp_res.get("notan_transition_rate"),
        "sprites_audited": total_sprites_and_atlases,
        "rigs_audited": rigs_audited,
        "actor_atlases_v2_audited": actor_atlas_v2["audited_count"],
        "actor_atlases_v2_verified_living": actor_atlas_v2["verified_living_count"],
        "actor_atlas_v2_total_frames": actor_atlas_v2["total_frames"],
        "actor_atlases_v2_details": actor_atlas_v2["atlases"],
        "uses_living_or_skeletal": uses_living_or_skeletal,
    }
    if readability_res:
        p2_metrics["readability_25d"] = {
            "gate_id": readability_res.get("gate_id"),
            "ok": readability_res.get("readability_25d_ok"),
            "live_screenshot": readability_res.get("live_screenshot"),
            "layer_mask": readability_res.get("layer_mask"),
            "metrics": readability_res.get("metrics"),
        }
    if scene_detail_res:
        p2_metrics["detail_density_scene"] = {
            "gate_id": scene_detail_res.get("gate_id"),
            "ok": scene_detail_res.get("scene_detail_ok"),
            "bg_mid_energy": scene_detail_res.get("bg_mid_energy"),
            "playable_mid_energy": scene_detail_res.get("playable_mid_energy"),
        }
    add_pillar(
        "2. Composition, Silhouettes & Living Motion",
        "Framed Ink / Illusion of Life / Force / Pixel Logic",
        p2_issues,
        p2_warns,
        p2_metrics,
        p2_evidence,
    )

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
        p3_issues.extend(list(wav_dsp_res.get("issues", [])))
        p3_warns.extend(list(wav_dsp_res.get("warnings", [])))
        p3_godot_metrics: Dict[str, Any] = {
            "engine": "godot_4",
            "has_3d_combat_juice": godot_res.get("has_3d_combat_juice"),
            "has_layered_hurt_particles": godot_res.get("has_layered_hurt_particles"),
            "has_adaptive_bgm": godot_res.get("has_adaptive_bgm"),
            "has_surface_footsteps": godot_res.get("has_surface_footsteps"),
            "has_shader_combat_vfx": godot_res.get("has_shader_combat_vfx"),
        }
        if (wav_dsp_res.get("wav_files_audited") or 0) > 0:
            p3_godot_metrics["wav_files_audited"] = wav_dsp_res.get("wav_files_audited")
        add_pillar(
            "3. Game Feel, 9-Layer VFX & Audio",
            "Swink / Cooper / Williams / Gilland / Stevens / Marks",
            p3_issues,
            p3_warns,
            p3_godot_metrics,
            ["project.godot"],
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
        p4_issues.extend(list(godot_dp_res.get("issues", [])))
        p4_warns.extend(list(godot_dp_res.get("warnings", [])))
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
            ["project.godot"],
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
            ["project.godot"],
        )
    else:
        p3_evidence = src_labels[:8] if combined_src.strip() else []
        p3_issues = (
            list(feel_res.get("issues", []))
            + list(vfx_res.get("issues", []))
            + list(craft_res.get("issues", []))
            + list(gilland_res.get("issues", []))
            + list(wav_dsp_res.get("issues", []))
        )
        p3_warns = (
            list(feel_res.get("warnings", []))
            + list(vfx_res.get("warnings", []))
            + list(craft_res.get("warnings", []))
            + list(gilland_res.get("warnings", []))
            + list(wav_dsp_res.get("warnings", []))
        )
        p3_extra: Dict[str, Any] = {
            "feel_layers": feel_res.get("layer_count"),
            "dual_clock": feel_res.get("has_dual_clock"),
            "audio_pitch_var": feel_res.get("has_audio_pitch_variation"),
            "craft_feel_layers": craft_res.get("non_shake_feel_layer_count"),
        }
        if gilland_res:
            p3_extra["gilland_stagecraft"] = gilland_res
        if (wav_dsp_res.get("wav_files_audited") or 0) > 0:
            p3_extra["wav_files_audited"] = wav_dsp_res.get("wav_files_audited")
            p3_evidence.append("wav_dsp")
        add_pillar("3. Game Feel, 9-Layer VFX & Audio", "Swink / Cooper / Williams / Gilland / Stevens / Marks", p3_issues, p3_warns, p3_extra, p3_evidence)

        p4_evidence = src_labels[:8] if combined_src.strip() else []
        p4_web_issues = list(ux_res.get("issues", [])) + list(godot_dp_res.get("issues", []))
        p4_web_warns = list(ux_res.get("warnings", [])) + list(godot_dp_res.get("warnings", []))
        add_pillar("4. UX, Onboarding, Adaptive BGM & A11y", "Hodent / Lemarchand / Anthropy & Clark", p4_web_issues, p4_web_warns, {"has_adaptive_bgm": ux_res.get("has_adaptive_bgm"), "has_contextual_onboarding": ux_res.get("has_contextual_onboarding")}, p4_evidence)

        p5_evidence = src_labels[:8] if (arch_ai_res.get("evidence_count", 0) > 0 or bool(sources)) else []
        p5_web_issues = list(arch_ai_res.get("issues", []))
        p5_web_warns = list(arch_ai_res.get("warnings", []))
        if not sources and not is_godot:
            p5_web_issues.append(
                "NO_EXECUTABLE_PROJECT_SOURCES: neither playable Web HTML/JS sources nor Godot project.godot found under project_root."
            )
        add_pillar("5. Engine Architecture & Fair AI", "Nystrom / Millington", p5_web_issues, p5_web_warns, {"fixed_step": arch_ai_res.get("has_fixed_step"), "dt_clamp": arch_ai_res.get("has_dt_clamp"), "telegraph": arch_ai_res.get("has_telegraph"), "explicit_fsm": arch_ai_res.get("has_explicit_fsm")}, p5_evidence)

    p6_evidence: List[str] = []
    if bal_transitive or bal_intransitive or lvl_arch or bal_lanchester or bal_verb_elegance or bal_feedback_flow or has_dependency_stack or has_mbt_stat_ledger:
        p6_evidence.append("SPACE_TIME_LOCK.json")
    if is_godot:
        p6_evidence.append("project.godot")
    p6_issues = (
        list(bal_transitive.get("issues", []))
        + list(bal_intransitive.get("issues", []))
        + list(lvl_arch.get("issues", []))
        + list(bal_lanchester.get("issues", []))
        + list(bal_verb_elegance.get("issues", []))
        + list(bal_feedback_flow.get("issues", []))
        + list(bal_cascading_hygiene.get("issues", []))
        + list(bal_mbt_ledger.get("issues", []))
    )
    p6_warns = (
        list(bal_transitive.get("warnings", []))
        + list(bal_intransitive.get("warnings", []))
        + list(lvl_arch.get("warnings", []))
        + list(bal_lanchester.get("warnings", []))
        + list(bal_verb_elegance.get("warnings", []))
        + list(bal_feedback_flow.get("warnings", []))
        + list(bal_cascading_hygiene.get("warnings", []))
        + list(bal_mbt_ledger.get("warnings", []))
    )
    add_pillar(
        "6. Balance Math & Level Architecture",
        "Schreiber & Romero / Adams & Dormans / Totten / Kramarzewski / Sylvester / Anthropy / Lemarchand",
        p6_issues,
        p6_warns,
        {
            "has_cost_curve": bool(bal_transitive),
            "has_payoff_matrix": bool(bal_intransitive),
            "has_level_topology": bool(lvl_arch),
            "has_lanchester_encounters": bool(bal_lanchester),
            "has_verb_object_matrix": bool(bal_verb_elegance),
            "has_feedback_loops": bool(bal_feedback_flow),
            "has_dependency_stack": has_dependency_stack,
            "concentric_hygiene_checked": True,
            "has_mbt_stat_ledger": has_mbt_stat_ledger,
        },
        p6_evidence,
    )

    # Optional Pillar 7 (Engine/Track-Native Readiness Gate across Track D, Track D-Web, and Track E)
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
                "enforce_long_form": enforce_long_form,
            },
            ["project.godot"],
        )
    elif track == "hd2d_html_threejs_diorama":
        hd2d_web_res = audit_hd2d_web_project(
            project_root,
            enforce_strict=enforce_strict,
            enforce_commercial=enforce_commercial,
            include_ux_audio_veto=False,
        )
        vfx_diag_res = evaluate_threejs_vfx_and_diagnostics(project_root, enforce_strict=enforce_strict)
        p7_web_ev = src_labels[:4] if src_labels else (["ART_BIBLE.json"] if art_bible else [])
        add_pillar(
            "7. Zero-CDN HTML5 + Three.js HD-2D Diorama Readiness",
            "Three.js WebGL2 HD-2D / Depth-DoF / SSAO / Craft & VFX Gate",
            list(hd2d_web_res.get("issues", [])) + list(vfx_diag_res.get("issues", [])),
            list(hd2d_web_res.get("warnings", [])) + list(vfx_diag_res.get("warnings", [])),
            {
                "glb_assets_count": hd2d_web_res.get("glb_assets_count"),
                "has_zero_external_cdn": hd2d_web_res.get("has_zero_external_cdn"),
                "has_synced_web_kits": hd2d_web_res.get("has_synced_web_kits"),
                "has_depth_dof_ssao_and_bloom": hd2d_web_res.get("has_depth_dof_ssao_and_bloom"),
                "has_test_hooks": (vfx_diag_res.get("static") or {}).get("has_test_hooks"),
                "has_diagnostics": (vfx_diag_res.get("static") or {}).get("has_diagnostics"),
                "enforce_commercial": enforce_commercial,
            },
            p7_web_ev,
        )
    elif track == "cinematic_25d_pixel_pbr":
        cin25d_res = evaluate_cinematic_25d_project(project_root, strict=enforce_strict)
        vfx_diag_res = evaluate_threejs_vfx_and_diagnostics(project_root, enforce_strict=enforce_strict)
        cin_hard_issues: List[str] = []
        cin_soft_warns: List[str] = []
        for v in cin25d_res.get("violations", []):
            if v.startswith("MISSING_") or v == "ACTOR_GLB_NONE_FOUND":
                (cin_hard_issues if enforce_strict else cin_soft_warns).append(v)
            else:
                cin_hard_issues.append(v)
        p7_cin_ev = src_labels[:4] if src_labels else (["ART_BIBLE.json"] if art_bible else [])
        actor_sub = (cin25d_res.get("subgates") or {}).get("ACTOR-GLB-CRAFT-01") or {}
        add_pillar(
            "7. Cinematic 2.5D Pixel-Noir & 3D GLB Craft Readiness",
            "Cinematic 2.5D Pixel-Noir / 3D GLB Craft / Planar Puddle / Three.js VFX",
            cin_hard_issues + list(vfx_diag_res.get("issues", [])),
            cin_soft_warns + list(vfx_diag_res.get("warnings", [])),
            {
                "actor_glbs_audited": actor_sub.get("audited_count", 0),
                "actor_glbs_ok": actor_sub.get("passed", False),
                "has_test_hooks": (vfx_diag_res.get("static") or {}).get("has_test_hooks"),
                "has_diagnostics": (vfx_diag_res.get("static") or {}).get("has_diagnostics"),
            },
            p7_cin_ev,
        )

    total_issues = sum(len(p["issues"]) for p in pillars)
    total_warns = sum(len(p["warnings"]) for p in pillars)
    passed_pillars = sum(1 for p in pillars if p["status"] == "PASS")
    books_total = len(CANONICAL_23_BOOKS_REGISTRY)
    books_enforced = sum(
        1 for b in CANONICAL_23_BOOKS_REGISTRY if b.get("runtime_kits") or b.get("verifier_gates")
    )

    # Dynamic 2-tier empirical book verification telemetry (P0-2)
    has_exec = bool(sources) or is_godot
    has_sprites_or_anim = (
        (silh_res.get("sprites_audited") or 0) > 0
        or actor_atlas_v2["audited_count"] > 0
        or rigs_audited > 0
        or (is_godot and bool(godot_res.get("has_animated_actors")))
        or has_3d_glb_actors
    )
    exercised_by_book: Dict[str, bool] = {
        "B01": has_exec or shot is not None,
        "B02": bool(bal_verb_elegance) or bool(bal_feedback_flow) or has_dependency_stack,
        "B03": has_exec or bool(bal_verb_elegance),
        "B04": (
            bool(bal_lanchester)
            or bool(lvl_arch)
            or isinstance(space_lock.get("mbt_stat_ledger"), dict)
            or (is_godot and bool(godot_res.get("has_exp_level_curve")))
        ),
        "B05": has_exec or has_dependency_stack,
        "B06": has_exec or bool(bal_verb_elegance),
        "B07": has_exec,
        "B08": has_exec,
        "B09": has_exec,
        "B10": has_exec,
        "B11": shot is not None or bool(art_bible) or is_godot,
        "B12": has_exec,
        "B13": has_exec,
        "B14": shot is not None or bool(art_bible) or is_godot,
        "B15": shot is not None,
        "B16": has_sprites_or_anim,
        "B17": has_sprites_or_anim,
        "B18": track in {"integer_grid_pixel", "hd2d_3d_pixel_diorama", "hd2d_html_threejs_diorama", "cinematic_25d_pixel_pbr"} and has_exec,
        "B19": bool(lvl_arch) or (is_godot and bool(godot_res.get("has_zone_spawn_routing"))),
        "B20": bool(bal_transitive) or bool(bal_intransitive),
        "B21": bool(bal_feedback_flow) or bool(bal_transitive),
        "B22": has_exec,
        "B23": has_exec,
    }
    pillar_status_by_num = {p["pillar"].split(".", 1)[0].strip(): p["status"] for p in pillars}
    status_map = {"PASS": "EXERCISED_PASS", "WARN": "EXERCISED_WARN", "FAIL": "EXERCISED_FAIL", "UNVERIFIED": "EXERCISED_WARN"}
    per_book_status: Dict[str, str] = {}
    for book in CANONICAL_23_BOOKS_REGISTRY:
        bid = str(book["id"])
        if exercised_by_book.get(bid, False):
            p_num = str(book.get("pillar", "")).split(".", 1)[0].strip()
            per_book_status[bid] = status_map.get(pillar_status_by_num.get(p_num, "WARN"), "EXERCISED_WARN")
        else:
            per_book_status[bid] = "SKIPPED_MISSING_ARTIFACT"

    books_exercised_count = sum(1 for st in per_book_status.values() if st != "SKIPPED_MISSING_ARTIFACT")
    books_passed_empirically_count = sum(1 for st in per_book_status.values() if st == "EXERCISED_PASS")
    books_skipped_missing_artifacts = sorted(
        bid for bid, st in per_book_status.items() if st == "SKIPPED_MISSING_ARTIFACT"
    )
    empirical_coverage_ratio = round(books_exercised_count / max(1, books_total), 4)

    unverified_pillars = sum(1 for p in pillars if p["status"] == "UNVERIFIED")
    verified_pillars = len(pillars) - unverified_pillars

    if total_issues > 0:
        overall_status = "FAIL"
        overall_ok = False
    elif verified_pillars == 0:
        overall_status = "UNVERIFIED"
        overall_ok = False
    elif enforce_strict and any(p["status"] == "UNVERIFIED" for p in pillars[:5]):
        overall_status = "UNVERIFIED"
        overall_ok = False
    elif total_warns > 0:
        overall_status = "WARN"
        overall_ok = True
    else:
        overall_status = "PASS"
        overall_ok = True

    return {
        "schema": "ludus.v6_triangulation_audit.v2",
        "project": project_root.name,
        "genre": genre,
        "round": round_num,
        "visual_medium_track": track,
        "sources_audited_count": len(sources),
        "screenshot": str(shot) if shot else None,
        "layer_mask": str(layer_mask) if layer_mask else None,
        "readability_25d": readability_res if readability_res else None,
        "north_star": str(north_star) if north_star else None,
        "overall_status": overall_status,
        "overall_ok": overall_ok,
        "pillars_passed": passed_pillars,
        "pillars_unverified": unverified_pillars,
        "pillars_total": len(pillars),
        "total_issues": total_issues,
        "total_warnings": total_warns,
        "book_fidelity_summary": {
            "books_total": books_total,
            "books_enforced_in_code": books_enforced,
            "coverage_ratio": round(books_enforced / max(1, books_total), 4),
            "books_exercised_count": books_exercised_count,
            "books_passed_empirically_count": books_passed_empirically_count,
            "empirical_coverage_ratio": empirical_coverage_ratio,
            "books_skipped_missing_artifacts": books_skipped_missing_artifacts,
            "per_book_status": per_book_status,
            "catalog": CANONICAL_23_BOOKS_REGISTRY,
        },
        "pillars": pillars,
    }


def render_markdown_report(report: Dict[str, Any]) -> str:
    bfs = report.get("book_fidelity_summary") or {}
    overall_label = report.get("overall_status") or ("PASS" if report["overall_ok"] else "BLOCKED")
    lines = [
        f"# 23-Book Triangulation Audit — `{report['project']}` (Round {report['round']})",
        "",
        f"- **Genre**: `{report['genre']}` | **Track**: `{report['visual_medium_track']}` | **Overall**: `{overall_label}`",
        f"- **Scorecard**: `{report['pillars_passed']}/{report['pillars_total']}` PASS | `{report.get('pillars_unverified', 0)}` UNVERIFIED | `{report['total_issues']}` issues | `{report['total_warnings']}` warnings",
    ]
    if bfs:
        lines.append(
            f"- **23-Book Fidelity**: `{bfs.get('books_enforced_in_code', 0)}/{bfs.get('books_total', 23)}` canonical books enforced in code (`coverage_ratio={float(bfs.get('coverage_ratio', 0.0)):.0%}`)"
        )
        if "books_exercised_count" in bfs:
            lines.append(
                f"- **23-Book Empirical Verification**: `{bfs.get('books_exercised_count', 0)}/{bfs.get('books_total', 23)}` exercised (`empirical_coverage_ratio={float(bfs.get('empirical_coverage_ratio', 0.0)):.0%}`, `{bfs.get('books_passed_empirically_count', 0)}` passed cleanly)"
            )
    lines.extend(
        [
            "",
            "| Pillar | Book Anchors | Status | Evidence Sources | Issues | Warnings |",
            "|---|---|---|---|---|---|",
        ]
    )
    for p in report["pillars"]:
        ev = ", ".join(p.get("evidence_sources") or []) or "_none_"
        lines.append(f"| {p['pillar']} | {p['books']} | **{p['status']}** | {ev} | {len(p['issues'])} | {len(p['warnings'])} |")
    lines.append("")
    lines.append("## Detailed Findings & Next-Loop Actions")
    for p in report["pillars"]:
        if not p["issues"] and not p["warnings"] and p["status"] != "UNVERIFIED":
            continue
        lines.append(f"### {p['pillar']} ({p['books']}) — `{p['status']}`")
        if p["status"] == "UNVERIFIED":
            lines.append("- **[UNVERIFIED]** No auditable evidence found for this pillar.")
        for iss in p["issues"]:
            lines.append(f"- **[ISSUE]** {iss}")
        for w in p["warnings"]:
            lines.append(f"- **[WARN]** {w}")
        lines.append("")
    if report["total_issues"] == 0 and report["total_warnings"] == 0 and report.get("pillars_unverified", 0) == 0:
        lines.append(f"All {report['pillars_total']} pillars (23-book engineering canon) verified cleanly with zero issues and zero warnings!")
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
    ap.add_argument("--long-form", action="store_true")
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
        enforce_long_form=args.long_form,
    )
    if args.json_out:
        out_j = Path(args.json_out)
        out_j.parent.mkdir(parents=True, exist_ok=True)
        out_j.write_text(json.dumps(rep, indent=2, ensure_ascii=False), encoding="utf-8")
    if args.md_out:
        out_m = Path(args.md_out)
        out_m.parent.mkdir(parents=True, exist_ok=True)
        out_m.write_text(render_markdown_report(rep), encoding="utf-8")
    bfs = rep.get("book_fidelity_summary") or {}
    print(json.dumps({
        "overall_ok": rep["overall_ok"],
        "pillars_passed": rep["pillars_passed"],
        "pillars_total": rep["pillars_total"],
        "total_issues": rep["total_issues"],
        "total_warnings": rep["total_warnings"],
        "book_fidelity_empirical": {
            "books_exercised": bfs.get("books_exercised_count", 0),
            "books_passed": bfs.get("books_passed_empirically_count", 0),
            "books_total": bfs.get("books_total", 23),
            "empirical_coverage_ratio": bfs.get("empirical_coverage_ratio", 0.0),
        },
        "summary": [{p["pillar"]: p["status"]} for p in rep["pillars"]],
    }, indent=2, ensure_ascii=False))
    return 0 if rep["overall_ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
