"""Shared constants, genre config loader, color-space helpers, and VLM prompt templates."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, Tuple

import numpy as np

VERIFIERS_DIR = Path(__file__).resolve().parent.parent
if str(VERIFIERS_DIR) not in sys.path:
    sys.path.insert(0, str(VERIFIERS_DIR))

from genre_cartridge_verifier import load_genre_cartridge

REQUIRED_PALETTE_ROLES = (
    "backdrop_base",
    "terrain_mid",
    "hero_focal_accent",
    "enemy_threat",
    "interactive_glow",
)

VLM_RUBRIC_DIMENSIONS = (
    "composition_hierarchy",
    "palette_harmony_and_focal_separation",
    "lighting_material_integration",
    "diegetic_ui_craft",
    "character_silhouette_and_motion",
    "commercial_polish",
)

# Cinema & Game Look-Dev First: 90% game look-dev & cinematography, 10% UI secondary weight
VLM_RUBRIC_WEIGHTS: Dict[str, float] = {
    "composition_hierarchy": 0.20,
    "palette_harmony_and_focal_separation": 0.20,
    "lighting_material_integration": 0.22,
    "character_silhouette_and_motion": 0.16,
    "commercial_polish": 0.12,
    "diegetic_ui_craft": 0.10,
}

Q_ALIGN_GRADE_TO_SCORE: Dict[str, float] = {
    "excellent": 9.5,
    "good": 8.2,
    "fair": 6.5,
    "poor": 4.5,
    "bad": 2.0,
}

VLM_TASTE_JSON_SCHEMA: Dict[str, Any] = {
    "type": "object",
    "required": [
        "localized_defects",
        "composition_hierarchy",
        "palette_harmony_and_focal_separation",
        "lighting_material_integration",
        "character_silhouette_and_motion",
        "commercial_polish",
        "diegetic_ui_craft",
        "overall_score",
        "fatal_taste_defects",
    ],
    "properties": {
        "localized_defects": {
            "type": "array",
            "items": {
                "type": "object",
                "required": ["screenshot", "bbox_norm_1000", "taxonomy_id", "severity", "evidence"],
                "properties": {
                    "screenshot": {"type": "string"},
                    "bbox_norm_1000": {
                        "type": "array",
                        "items": {"type": "number"},
                        "minItems": 4,
                        "maxItems": 4,
                    },
                    "taxonomy_id": {"type": "string"},
                    "severity": {"type": "string", "enum": ["fatal", "major", "minor"]},
                    "evidence": {"type": "string"},
                },
            },
        },
        "dimension_grades": {
            "type": "object",
            "properties": {
                k: {"type": "string", "enum": ["excellent", "good", "fair", "poor", "bad"]}
                for k in VLM_RUBRIC_DIMENSIONS
            },
        },
        "composition_hierarchy": {"type": "number"},
        "palette_harmony_and_focal_separation": {"type": "number"},
        "lighting_material_integration": {"type": "number"},
        "character_silhouette_and_motion": {"type": "number"},
        "commercial_polish": {"type": "number"},
        "diegetic_ui_craft": {"type": "number"},
        "overall_score": {"type": "number"},
        "fatal_taste_defects": {"type": "array", "items": {"type": "string"}},
    },
}
VLM_TASTE_JSON_SCHEMA_STR = json.dumps(VLM_TASTE_JSON_SCHEMA, separators=(",", ":"))

ACTION_MULTI_FRAME_GENRES = {"platformer_action", "shmup_survivors"}

TRANSIENT_AGY_CLI_ERROR_RE = re.compile(
    r"(?:^|\n)\s*(?:error:\s*Eligibility check failed|.*loadCodeAssist.*EOF|.*RESOURCE_EXHAUSTED|.*UNAVAILABLE\b|.*ECONNRESET|.*invalid model selection)",
    re.IGNORECASE,
)

VLM_CRITIC_PROMPT_TEMPLATE = (
    "You are an independent commercial Game Art Director & Cinematographer performing a strict blind Look-Dev audit "
    "(LUDUS-HARNESS v4.3 VLM-TASTE-GATE — Game Look-Dev & Cinematography 90% core weight, UI 10% secondary).\n\n"
    "MANDATORY STEP 1 (ZERO HALLUCINATION RULE): Before scoring, you MUST call `read_file` on EVERY SINGLE PNG screenshot path below:\n"
    "__SHOT_LIST__\n\n"
    "ART_BIBLE reference (if present):\n__BIBLE_SUMMARY__\n\n"
    "MANDATORY STEP 2 (VisJudge BBox Defect Localization): First inspect every screenshot visually for commercial game defects "
    "(Sky Force Reloaded / Raiden V / Hollow Knight / Ori / Nine Sols Look-Dev bar). Record every defect in `localized_defects[]` with exact "
    "`screenshot`, normalized `bbox_norm_1000: [ymin, xmin, ymax, xmax]`, `taxonomy_id` "
    "(UNFRAMED_CANVAS_HP_BAR | RADIAL_GLOW_CLIPPING | TOP_WASHOUT_HAZE_MASK | WALLPAPER_TILE_REPEAT | "
    "CUTOUT_NO_CONTACT_AO | VIEWPORT_BLACK_SEAM | STATIC_PUPPET_POSE | FLOATING_UNANCHORED_STRIP | SAAS_PILL_CHROME | "
    "FLAT_VECTOR_MATCHSTICK_VFX | STYLE_MATERIAL_MISMATCH | DISCONNECTED_TITLE_LOCKUP | GENRE_TYPOGRAPHY_MISMATCH | "
    "FRANKEN_VECTOR_OVERLAY | HORIZON_PERSPECTIVE_BREAK | STICKER_PASTE_DETACHMENT | RAINBOW_PALETTE_CHAOS | AI_BOX_HUD_SLOP), "
    "`severity` (fatal|major|minor), and concrete pixel `evidence`.\n"
    "CRITICAL v5.0 TASTE & ANTI-FRANKEN RULE: Be ruthless like a Supergiant / Ironhide / Ustwo Art Director! "
    "Immediately mark as `fatal`/`major`: (1) `FRANKEN_VECTOR_OVERLAY` — flat Canvas2D roads, thick beige strokes, "
    "black oval (+) pad buttons, or fillRect buildings pasted over a painted raster backdrop; "
    "(2) `HORIZON_PERSPECTIVE_BREAK` — distant sky/mountains in a top-down tactical map where towers/pads float in sky; "
    "(3) `STICKER_PASTE_DETACHMENT` — thick-outlined comic stickers pasted onto a moody landscape without matching line weight, "
    "ambient tint, and unified directional cast shadows; (4) `RAINBOW_PALETTE_CHAOS` — 7+ screaming hues instead of a calm 60-30-10 palette; "
    "(5) `AI_BOX_HUD_SLOP` — generic dark-navy rectangular CSS cards with thin gold/cyan borders and chamfered clip-path corners.\n"
    "CRITICAL ANTI-OVERCORRECTION RULE (v4.3.2): Localized additive energy glow (`lighter`), glowing engine thrusters, luminous "
    "reactor cores, and multi-layered fiery explosions are ESSENTIAL commercial arcade craft — do NOT penalize crisp localized bloom! "
    "Instead, STRICTLY flag as `major`/`fatal`: (a) flat hard-edged `fillRect` matchstick bullets or MS-Paint crayon missiles (`FLAT_VECTOR_MATCHSTICK_VFX`), "
    "(b) washed-out beige/clay LUT-crushed metal or cartoon ink-line maps mixed with PBR ships (`STYLE_MATERIAL_MISMATCH`), "
    "(c) title emblem floating detached from plain webpage title text (`DISCONNECTED_TITLE_LOCKUP`), or "
    "(d) classical serif/Songti fonts or crude vector stars in modern sci-fi military HUDs (`GENRE_TYPOGRAPHY_MISMATCH`).\n\n"
    "MANDATORY STEP 3 (ShotBench + Q-Align 5-Tier Anchored Scoring — prioritize Game Look-Dev & Cinematography over UI):\n"
    "Assign Q-Align anchor grade (`excellent`=9.5, `good`=8.2, `fair`=6.5, `poor`=4.5, `bad`=2.0) and numeric 0-10 score for:\n"
    "- `composition_hierarchy` (20%): framing, depth parallax, silhouette framing, integrated title lockup & enemy staging, tile variety\n"
    "- `palette_harmony_and_focal_separation` (20%): Pixar Color Script, OKLCH hero-vs-env separation, cross-room arc\n"
    "- `lighting_material_integration` (22%): PBR material fidelity, specular & emissive core pop, localized additive VFX glow, Contact AO shadow (only penalize full-screen milky washout)\n"
    "- `character_silhouette_and_motion` (16%): unmistakable silhouette, multi-frame Williams/Gilland pose, luminous propulsion & painterly fireball VFX\n"
    "- `commercial_polish` (12%): Steam/Switch/Arcade shipping polish, unified art style across map/ships/VFX/logo, zero black viewport seams\n"
    "- `diegetic_ui_craft` (10% secondary): genre-authentic typography & icons (e.g. sleek sans-serif + miniature ship life icons for sci-fi shmups; no naked fillRect bars or SaaS pills)\n\n"
    "Return ONLY a single valid JSON object matching the schema."
)


def _load_genre_art_cfg(genre: str) -> Dict[str, Any]:
    try:
        cart = load_genre_cartridge(genre)
        return dict(cart.get("v42_art_taste_requirements") or {})
    except Exception:
        return {}


def _luma_array(arr_rgb: np.ndarray) -> np.ndarray:
    return 0.2126 * arr_rgb[:, :, 0] + 0.7152 * arr_rgb[:, :, 1] + 0.0722 * arr_rgb[:, :, 2]


def _hsv_arrays(arr_rgb: np.ndarray) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Vectorized RGB [0..255] -> (hue_deg [0..360), sat [0..1], val [0..255])."""
    r = arr_rgb[:, :, 0]
    g = arr_rgb[:, :, 1]
    b = arr_rgb[:, :, 2]
    mx = np.maximum(np.maximum(r, g), b)
    mn = np.minimum(np.minimum(r, g), b)
    delta = mx - mn
    sat = delta / np.maximum(mx, 1.0)
    hue = np.zeros_like(mx, dtype=np.float32)
    nonzero = delta > 1e-4
    m_r = nonzero & (mx == r)
    m_g = nonzero & (mx == g) & ~m_r
    m_b = nonzero & ~m_r & ~m_g
    hue[m_r] = 60.0 * (((g[m_r] - b[m_r]) / delta[m_r]) % 6.0)
    hue[m_g] = 60.0 * (((b[m_g] - r[m_g]) / delta[m_g]) + 2.0)
    hue[m_b] = 60.0 * (((r[m_b] - g[m_b]) / delta[m_b]) + 4.0)
    hue = np.mod(hue, 360.0)
    return hue, sat, mx
