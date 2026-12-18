#!/usr/bin/env python3
"""
LUDUS-HARNESS v6.0 — Style Direction Archetype Loader, North-Star Compositional Compiler
& Mattesi-Force Character Spritesheet Prompt Compiler (`style_archetypes/style_archetype_loader.py`)

Loads curated commercial Style Direction Archetypes and compiles:
1. A disciplined, anti-slop North-Star Style Frame prompt incorporating James Gurney (*Color and Light*
   Gamut Mask + 3-System Lighting) and Marcos Mateu-Mestre (*Framed Ink* Notan Value Grouping, Focal
   Contrast Anchor, 3-Plane Depth, Shape Language & Anti-Tangent laws);
2. A Mattesi-*Force* + Azzi-*Pixel Logic* character spritesheet prompt preventing symmetrical
   mannequin poses, pillow shading, and mixels across ALL 2D genres.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Sequence, Tuple

ARCHETYPES_DIR = Path(__file__).resolve().parent

DEFAULT_BY_GENRE = {
    "tower_defense": "kingdom_diorama_painted",
    "platformer_action": "graphic_cel_editorial",
    "shmup_survivors": "graphic_cel_editorial",
    "fighting_2d": "graphic_cel_editorial",
    "ccg_strategy_avg": "modern_integer_pixel",
    "rhythm": "graphic_cel_editorial",
    "jrpg_hd2d": "hd2d_octopath_diorama",
}


def list_style_archetypes() -> List[str]:
    return sorted(p.stem for p in ARCHETYPES_DIR.glob("*.json"))


def load_style_archetype(archetype_id: str, genre: str = "tower_defense") -> Dict[str, Any]:
    aid = (archetype_id or "").strip() or DEFAULT_BY_GENRE.get(genre, "kingdom_diorama_painted")
    p = ARCHETYPES_DIR / f"{aid}.json"
    if not p.is_file():
        raise ValueError(f"Unknown style archetype '{aid}'. Available: {list_style_archetypes()}")
    return json.loads(p.read_text(encoding="utf-8"))


def compile_north_star_style_frame_prompt(
    archetype: Dict[str, Any],
    game_concept: str,
    scene_details: str,
    include_minimal_hud: bool = True,
) -> str:
    cam = archetype["camera"]
    pal = archetype["palette_60_30_10"]
    lit = archetype["lighting"]
    rig = archetype.get("gamut_and_lighting_rig") or {}
    comp = archetype.get("composition_framed_ink") or {}
    benches = ", ".join(archetype["benchmarks"])
    bans = "; ".join(archetype.get("anti_patterns", []))
    hud_clause = (
        f"DIEGETIC MINIMAL UI: {archetype['hud_style']}"
        if include_minimal_hud
        else "ZERO UI, ZERO text, ZERO icons — pure clean gameplay canvas only."
    )

    gurney_clause = ""
    if rig:
        gurney_clause = (
            f"\nCOLOR & LIGHT GAMUT MASK ({rig.get('mask_type', 'mood_and_accent')}): "
            f"Lock chromatic range to mood primaries {rig.get('mood_primaries_hex', [])} with isolated accents "
            f"{rig.get('accent_hex', [])} (zero rainbow fruit-salad soup). "
            f"3-SYSTEM LIGHTING ({rig.get('shadow_polarity', 'warm_key_cool_shadow')}): "
            f"Key {rig.get('key_light_hex', '')} + Sky Fill {rig.get('sky_fill_hex', '')} + "
            f"Ground Bounce {rig.get('ground_bounce_hex', '')}; preserve chromatic non-black shadows, "
            f"distance-softening cast penumbra, and {rig.get('edge_hierarchy', 'clear focal edge hierarchy')}."
        )

    framed_ink_clause = ""
    if comp:
        framed_ink_clause = (
            f"\nCOMPOSITIONAL STORYTELLING (FRAMED INK): "
            f"Notan Value Grouping = {comp.get('notan_value_budget', '')}; "
            f"Focal Contrast Anchor = {comp.get('focal_contrast_anchor', '')}; "
            f"3-Plane Depth (lens ~{comp.get('lens_mm', 50)}mm) = {comp.get('depth_planes', '')}; "
            f"Shape Language = {comp.get('shape_language', '')}; "
            f"Silhouettes & Anti-Tangents = {comp.get('anti_tangents_and_silhouettes', '')}."
        )

    return (
        f"Create a museum-grade 16:9 commercial indie game in-game screenshot (North-Star Visual Target Style Frame) "
        f"for: {game_concept}.\n"
        f"ARTISTIC BENCHMARKS: {benches} ({archetype['display_name']}).\n"
        f"SINGLE-MEDIUM PURITY ({archetype['visual_medium_track']}): {archetype['line_and_material']}\n"
        f"CAMERA & FRAMING: {cam['projection']} (camera pitch ~{cam['pitch_deg']} degrees). "
        f"Preserve >= {cam['negative_space_min_pct']}% calm, uncluttered negative space so focal silhouettes breathe effortlessly.\n"
        f"EDITORIAL 60-30-10 PALETTE RESTRAINT: "
        f"60% calm ground {pal['dominant_60_ground']}; 30% cohesive structure {pal['secondary_30_structure']}; "
        f"10% restrained focal accents {pal['accent_10_focal']}. {pal['rules']}\n"
        f"UNIFIED LIGHTING & CAST SHADOWS: {lit['key_light']} (all shadows aligned strictly along {lit['sun_shadow_angle_deg']} deg); "
        f"{lit['ambient_bounce']}."
        f"{gurney_clause}"
        f"{framed_ink_clause}\n"
        f"LIVE IN-GAME SCENE COMPOSITION: {scene_details}\n"
        f"{hud_clause}\n"
        f"STRICT HARD BANS: {bans}; NO sticker-pasted cartoon cutouts, NO dark-navy gold-bordered CSS dashboard boxes, "
        f"NO pure #000000 clipped black shadow mud, NO neon rainbow clutter, NO blurry AI sludge, NO garbled gibberish text."
    )


def compile_character_spritesheet_prompt(
    archetype: Dict[str, Any],
    character_brief: str,
    poses: Sequence[str] = ("idle", "attack", "guard", "hitstun"),
    grid: Tuple[int, int] = (2, 2),
    chroma_bg: str = "#FF00FF",
    view_angle: str = "side_3_4",
) -> str:
    """
    Compiles a Mattesi-Force + Disney-Staging + Pixel-Logic character spritesheet prompt locked
    to the archetype's single visual medium — preventing stiff symmetrical mannequin poses!
    """
    cols, rows = grid
    track = archetype.get("visual_medium_track", "layout_guided_painted")
    pose_directives = {
        "idle": "Asymmetric contrapposto S-curve stance (shoulder vs hip tilt >= 12 deg), weight planted over lead fulcrum foot, rear foot lightly poised.",
        "attack": "Explosive 35-45 deg diagonal C-curve projecting Center of Gravity past front foot, weapon/fist/chest as leading edge, trailing garment stretched taut on convex arc and pinched on concave side.",
        "guard": "Coiled defensive concave C-curve bracing backward over grounded rear fulcrum, limbs clearly separated in readable silhouette (zero blobby collapse).",
        "hitstun": "Reversed recoil C-curve hollowing chest inward from impact, trailing limbs & cloth whipped dynamically behind.",
        "walk": "Mid-stride dynamic tilt with opposing arm/leg swing (zero parallel 'twins' limbs), clear knee bend and planted heel-toe weight transfer.",
    }
    pose_lines = []
    for idx, p in enumerate(poses):
        desc = pose_directives.get(p.lower(), f"Dynamic asymmetrical '{p}' action pose with clear Line of Action and unobstructed silhouette.")
        pose_lines.append(f"  Cell {idx + 1} ({p.upper()}): {desc}")

    pixel_clause = ""
    if track == "integer_grid_pixel":
        pc = archetype.get("pixel_craft_contract") or {}
        pixel_clause = (
            f"\nPIXEL LOGIC CRAFT LOCK: Strictly uniform integer 1px pixel grid (ZERO mixels, ZERO blur/anti-aliased haze); "
            f"<= {pc.get('max_colors_per_sprite', 16)} curated colors; hue-shifted color ramps (warm highlights -> cool indigo/purple shadows, "
            f"NO pure #000000 black outlines or muddy black inlines); clean Puyo-Puyo pixel clusters with ZERO stray 1px noise, "
            f"ZERO banding, ZERO pillow shading, and ZERO dithering on animated sprites."
        )

    return (
        f"Create a clean {cols}x{rows} character pose spritesheet on a flat solid {chroma_bg} chroma-key background "
        f"(view: {view_angle}, consistent scale & bottom-foot baseline across all {len(poses)} cells) for: {character_brief}.\n"
        f"VISUAL MEDIUM LOCK ({track}): {archetype['line_and_material']}\n"
        f"FORCE & SOLID DRAWING RULES (MATTESI / DISNEY): "
        f"1) Every pose MUST follow a clear curved Line of Action with asymmetric Straight-vs-Curve ('D-shape') limbs "
        f"(hard structural straight edge opposing curved flexed muscle/cloth edge — NEVER rubber-hose parallel tubes, NEVER mirrored 'twins' limbs). "
        f"2) Break all contour tangents with crisp T-junction overlaps and foreshortening. "
        f"3) Every pose MUST read unmistakably as a pure solid-black silhouette with distinct limbs/weapon held away from the torso.\n"
        f"POSE GRID SPECIFICATION:\n" + "\n".join(pose_lines) + pixel_clause + "\n"
        f"STRICT BANS: ZERO text labels, ZERO grid border lines, ZERO cast floor shadows on the {chroma_bg} sheet, "
        f"ZERO symmetrical stiff front-facing T-pose/A-pose mannequins."
    )


if __name__ == "__main__":
    print(json.dumps({"available_archetypes": list_style_archetypes()}, indent=2))
