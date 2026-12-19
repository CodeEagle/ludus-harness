"""Modular Art Taste, OKLCH Art Bible, Screenshot/Animation Forensics & VLM Critic rule suite (LUDUS-HARNESS v8.19)."""

from __future__ import annotations

from . import (
    animation_forensics,
    art_bible_contract,
    constants_and_color,
    screenshot_forensics,
    vlm_taste_critic,
)
from .animation_forensics import (
    _compute_adjacent_frame_motion_pairs,
    audit_multi_frame_animation_assets,
)
from .art_bible_contract import (
    _audit_baked_palette_separation,
    _audit_source_saas_pill_chrome,
    audit_art_bible_contract,
    find_art_bible_path,
)
from .constants_and_color import (
    ACTION_MULTI_FRAME_GENRES,
    Q_ALIGN_GRADE_TO_SCORE,
    REQUIRED_PALETTE_ROLES,
    TRANSIENT_AGY_CLI_ERROR_RE,
    VERIFIERS_DIR,
    VLM_CRITIC_PROMPT_TEMPLATE,
    VLM_RUBRIC_DIMENSIONS,
    VLM_RUBRIC_WEIGHTS,
    VLM_TASTE_JSON_SCHEMA,
    VLM_TASTE_JSON_SCHEMA_STR,
    _hsv_arrays,
    _load_genre_art_cfg,
    _luma_array,
)
from .screenshot_forensics import (
    _collect_cv_taste_issues,
    _detect_screenshot_monochrome_foreground,
    _detect_screenshot_saas_pill_chrome,
    detect_cheap_radial_glow_and_top_washout,
    detect_foot_contact_ao_defects,
    detect_ground_wallpaper_repetition,
    detect_unframed_canvas_hp_bars,
)
from .vlm_taste_critic import (
    _compute_local_cv_taste_rubric,
    _extract_json_object,
    build_agy_vlm_critic_command,
    parse_stream_json_vlm_output,
    run_agy_cli_with_retry,
    run_vlm_taste_critic,
)

__all__ = [
    "ACTION_MULTI_FRAME_GENRES",
    "Q_ALIGN_GRADE_TO_SCORE",
    "REQUIRED_PALETTE_ROLES",
    "TRANSIENT_AGY_CLI_ERROR_RE",
    "VERIFIERS_DIR",
    "VLM_CRITIC_PROMPT_TEMPLATE",
    "VLM_RUBRIC_DIMENSIONS",
    "VLM_RUBRIC_WEIGHTS",
    "VLM_TASTE_JSON_SCHEMA",
    "VLM_TASTE_JSON_SCHEMA_STR",
    "_audit_baked_palette_separation",
    "_audit_source_saas_pill_chrome",
    "_collect_cv_taste_issues",
    "_compute_adjacent_frame_motion_pairs",
    "_compute_local_cv_taste_rubric",
    "_detect_screenshot_monochrome_foreground",
    "_detect_screenshot_saas_pill_chrome",
    "_extract_json_object",
    "_hsv_arrays",
    "_load_genre_art_cfg",
    "_luma_array",
    "animation_forensics",
    "art_bible_contract",
    "audit_art_bible_contract",
    "audit_multi_frame_animation_assets",
    "build_agy_vlm_critic_command",
    "constants_and_color",
    "detect_cheap_radial_glow_and_top_washout",
    "detect_foot_contact_ao_defects",
    "detect_ground_wallpaper_repetition",
    "detect_unframed_canvas_hp_bars",
    "find_art_bible_path",
    "parse_stream_json_vlm_output",
    "run_agy_cli_with_retry",
    "run_vlm_taste_critic",
    "screenshot_forensics",
    "vlm_taste_critic",
]
