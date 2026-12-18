#!/usr/bin/env python3
"""
LUDUS-HARNESS v5.0 — Style Direction Archetype Loader & North-Star Style Frame Compiler
(`style_archetypes/style_archetype_loader.py`)

Loads curated commercial Style Direction Archetypes and compiles:
1. A disciplined, anti-slop North-Star Style Frame prompt (Step 0 complete mock in-game screenshot);
2. A single-medium Wave-2A asset brief strictly locked to the archetype's 60-30-10 palette,
   camera pitch, directional sun shadow angle, line weight, and frameless HUD budget.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List

ARCHETYPES_DIR = Path(__file__).resolve().parent

DEFAULT_BY_GENRE = {
    "tower_defense": "kingdom_diorama_painted",
    "platformer_action": "graphic_cel_editorial",
    "shmup_survivors": "graphic_cel_editorial",
    "ccg_strategy_avg": "modern_integer_pixel",
    "rhythm": "graphic_cel_editorial",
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
    benches = ", ".join(archetype["benchmarks"])
    bans = "; ".join(archetype.get("anti_patterns", []))
    hud_clause = (
        f"DIEGETIC MINIMAL UI: {archetype['hud_style']}"
        if include_minimal_hud
        else "ZERO UI, ZERO text, ZERO icons — pure clean gameplay canvas only."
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
        f"{lit['ambient_bounce']}.\n"
        f"LIVE IN-GAME SCENE COMPOSITION: {scene_details}\n"
        f"{hud_clause}\n"
        f"STRICT HARD BANS: {bans}; NO sticker-pasted cartoon cutouts, NO dark-navy gold-bordered CSS dashboard boxes, "
        f"NO neon rainbow clutter, NO blurry AI sludge, NO garbled gibberish text."
    )


if __name__ == "__main__":
    print(json.dumps({"available_archetypes": list_style_archetypes()}, indent=2))
