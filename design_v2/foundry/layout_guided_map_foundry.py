#!/usr/bin/env python3
"""
LUDUS-HARNESS v5.0 — Layout-Guided Unified World Map Foundry
(`foundry/layout_guided_map_foundry.py`)

Eliminates the #1 cause of cheap "Franken-Collage" 2D games (blank painted background + Canvas2D
drawn beige roads + dark oval (+) pads + procedural fillRect buildings).

Given ANY `SPACE_TIME_LOCK.json` (`path_waypoints`, `build_pads`, `rooms`, or `arena_metrics`):
1. Renders a clean color-coded structural blueprint PNG (`audit/map_layout_blueprint.png`) at exact
   logical coordinates:
   - Warm cream ribbon = exact playable road (`path_waypoints`, width = `road_width_px`)
   - Terracotta/gold octagonal stone clearings = exact `build_pads`
   - Crimson marker = Spawn gate, Jade/Gold marker = Sanctuary goal
2. Compiles a strict Layout-Guided Image-to-Image Painting Prompt so the visual artist/generator
   paints the ENTIRE playable diorama (terrain, cobblestone road, mossy curbs, embedded stone
   clearing pads, wooden bridges, entrance/exit gates, trees, ponds, and unified directional cast
   shadows) as ONE cohesive seamless illustration — requiring **0px of Canvas2D road/pad drawing**!
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from PIL import Image, ImageDraw

HARNESS_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HARNESS_ROOT / "style_archetypes"))
from style_archetype_loader import load_style_archetype


def render_layout_blueprint(
    lock_data: Dict[str, Any],
    out_path: Path,
) -> Dict[str, Any]:
    dims = lock_data.get("world_dimensions") or {}
    w = int(dims.get("width", 1280))
    h = int(dims.get("height", 720))
    road_w = int(dims.get("road_width_px", 58))

    im = Image.new("RGB", (w, h), (74, 96, 84))  # Calm sage-green terrain base
    draw = ImageDraw.Draw(im)

    waypoints = lock_data.get("path_waypoints") or []
    pads = lock_data.get("build_pads") or []

    # Draw exact playable path in warm cream-stone
    if len(waypoints) >= 2:
        pts: List[Tuple[int, int]] = [(int(round(p["x"])), int(round(p["y"]))) for p in waypoints]
        draw.line(pts, fill=(140, 126, 102), width=road_w + 14, joint="curve")
        draw.line(pts, fill=(224, 210, 182), width=road_w, joint="curve")
        # Mark Spawn (crimson gate) & Sanctuary Goal (gold shrine)
        sx, sy = pts[0]
        gx, gy = pts[-1]
        draw.rectangle([sx - 24, sy - 34, sx + 24, sy + 34], fill=(186, 52, 42), outline=(245, 224, 170), width=3)
        draw.rectangle([gx - 24, gy - 34, gx + 24, gy + 34], fill=(218, 174, 72), outline=(255, 245, 214), width=3)

    # Draw exact build pad clearings as subtle natural terraced stone circles (NOT black buttons!)
    for pad in pads:
        px, py = int(round(pad["x"])), int(round(pad["y"]))
        draw.ellipse([px - 36, py - 24, px + 36, py + 24], fill=(168, 158, 138), outline=(218, 198, 156), width=3)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    im.save(out_path, optimize=True)
    return {
        "blueprint_path": str(out_path),
        "width": w,
        "height": h,
        "waypoints": len(waypoints),
        "build_pads": len(pads),
    }


def compile_layout_guided_map_prompt(
    archetype: Dict[str, Any],
    lock_data: Dict[str, Any],
    theme_summary: str,
) -> str:
    cam = archetype["camera"]
    pal = archetype["palette_60_30_10"]
    lit = archetype["lighting"]
    return (
        f"Transform the structural layout blueprint into a single seamless, museum-grade 16:9 hand-painted "
        f"playable game map for: {theme_summary}.\n"
        f"STRICT SPATIAL FIDELITY: Preserve the EXACT geometry and coordinates of the cream winding stone path, "
        f"every pale-stone circular terrace clearing (build pad), the left crimson entrance gate, and the right golden sanctuary gate "
        f"from the layout blueprint so live gameplay entities align 1:1 with zero Canvas2D road/pad drawing!\n"
        f"ART STYLE ({archetype['display_name']}): {archetype['line_and_material']}\n"
        f"CAMERA: {cam['projection']} (pitch ~{cam['pitch_deg']} deg, 100% playable ground/water edge-to-edge, ZERO sky, ZERO distant horizon mountains).\n"
        f"60-30-10 PALETTE RESTRAINT: 60% calm ground {pal['dominant_60_ground']}; 30% structure/path {pal['secondary_30_structure']}; "
        f"10% focal gate/lantern accents {pal['accent_10_focal']}. {pal['rules']}\n"
        f"UNIFIED LIGHTING: {lit['key_light']} (cast shadows along {lit['sun_shadow_angle_deg']} deg across trees, rocks, gates, and path edges).\n"
        f"ORGANIC INTEGRATION: Paint the winding cobblestone path naturally embedded into mossy earth with worn stepping stones, "
        f"soft grassy edges, and subtle stepping-stone clearings (NOT flat UI circles or '+' icons!). "
        f"Do NOT draw towers, enemies, HUD, UI, or any text."
    )


def main() -> int:
    ap = argparse.ArgumentParser(description="LUDUS-HARNESS v5.0 Layout-Guided Map Blueprint Foundry")
    ap.add_argument("--lock-json", required=True, help="Path to SPACE_TIME_LOCK.json")
    ap.add_argument("--out-blueprint", required=True, help="Output path for map_layout_blueprint.png")
    ap.add_argument("--archetype", default="kingdom_diorama_painted", help="Style archetype ID")
    ap.add_argument("--theme", default="Stylized Japanese Mountain Shrine Sanctuary", help="Theme summary")
    ap.add_argument("--prompt-out", default="", help="Optional output file for compiled painting prompt")
    args = ap.parse_args()

    lock_data = json.loads(Path(args.lock_json).read_text(encoding="utf-8"))
    arch = load_style_archetype(args.archetype, genre=str(lock_data.get("genre") or "tower_defense"))
    bp = render_layout_blueprint(lock_data, Path(args.out_blueprint))
    prompt = compile_layout_guided_map_prompt(arch, lock_data, args.theme)
    if args.prompt_out:
        Path(args.prompt_out).write_text(prompt, encoding="utf-8")
    print(json.dumps({**bp, "archetype": arch["archetype_id"], "prompt_chars": len(prompt)}, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
