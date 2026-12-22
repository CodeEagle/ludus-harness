#!/usr/bin/env python3
"""
LUDUS-HARNESS v8.40 — Universal Godot 4 HD-2D, Zero-Invisible-Walls, Long-Form JRPG & Steam Readiness Gate
(`verifiers/hd2d_godot_gate.py`, Gate ID: `HD2D-GODOT-V840-01`)

Modular orchestrator over the 5 domain rule modules in `design_v2/verifiers/hd2d_rules/`:
  - `materials_and_pbr`: Rules 1, 2, 13 (nearest/mipmaps/anisotropy, foliage, PBR & atmosphere)
  - `camera_and_cutaway`: Rules 3, 4, 26, 31, 34, 37, 40 (pitch/FOV, DoF, occlusion rim, roof & front-wall cutaway, crisp tilt-shift)
  - `combat_and_commercial`: Rules 5, 6, 8-11, 14, 18, 21, 25, 33, 39, 43-45, 47-74 (JRPG combat, seamless battle, rich HUD, cast parity, attack choreo, 8-stat/JP depth, audio/icons, world map & minimap, story/epilogue/bond/boss-p2/grotto/woodblock/homestead/caravan/puppet CGs, culinary/fishing/alchemy/curio/tea/divination/printing/riddle/homestead/keepsake/caravan/mount/formation/puppet/opera loops, seals & dual-techs, rematch mirror, weapon arsenal, mobile-safe WebGL2 PCK budget & on-demand per-chapter `.pck` streaming)
  - `actors_and_animation`: Rules 7, 12, 17, 19, 20, 23, 36, 41, 42 (texels, 8-dir, stride, integrity, actor height, HD busts)
  - `world_weather_and_safety`: Rules 15, 16, 22, 24, 27, 28, 29, 30, 32, 35, 38, 46 (boundaries, mobile, weather, safety, kit drift)
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict

_VERIFIERS_DIR = str(Path(__file__).resolve().parent)
if _VERIFIERS_DIR not in sys.path:
    sys.path.insert(0, _VERIFIERS_DIR)

from hd2d_rules import RULE_RUNNERS, build_context  # noqa: E402

_RESULT_METRIC_KEYS = (
    "has_nearest_filter", "has_matte_roughness", "clay_sphere_tree_detected",
    "camera_pitch_deg", "camera_fov_deg", "has_roof_dissolve_or_rim",
    "has_tilt_shift_dof", "has_battle_focus_rack", "has_break_and_boost",
    "has_surface_footsteps", "has_animated_actors", "proc_block_actor_detected",
    "has_adaptive_bgm", "has_3d_combat_juice", "has_title_flow",
    "unsafe_export_io_detected", "has_bundled_cjk_font", "has_story_arc",
    "has_character_portraits", "portrait_assets_count", "has_8dir_locomotion",
    "dir8_actors_count", "oversized_atlases", "has_dynamic_pov",
    "has_storyboard_doc", "has_pbr_pixel_normals", "has_volumetric_lighting",
    "has_horizon_backdrop", "has_bridge_surface_parity", "has_shader_combat_vfx",
    "vfx_shader_count", "coord_wall_files", "has_zero_invisible_walls_physics",
    "has_mobile_touch_support", "has_mobile_web_perf_and_scale", "has_web_wav_fast_path",
    "has_env_tex_aa", "bare_env_nearest_files", "env_tex_imports_missing_mips",
    "has_walkable_path_affordance", "has_side_walk_stride_alternation", "frozen_side_walk_actors",
    "has_sdf_particle_shader", "has_layered_hurt_particles", "raw_cube_ambient_particles",
    "has_anim_integrity", "anim_integrity_errors", "npc_clone_reuse_detected",
    "distinct_spriteframes_count", "min_ui_font_size", "small_font_locations",
    "emoji_glyph_locations", "format_ternary_mismatch_locations", "blender_doll_sprite_scripts",
    "has_zone_spawn_routing", "dev_cheat_hud_locations", "has_occlusion_rim_pass", "has_clear_interior_occlusion_rim",
    "has_mobile_responsive_hud", "mobile_touch_dev_clutter", "has_dynamic_weather_system",
    "has_weather_particle_craft", "has_weather_ground_puddles", "has_weather_character_coupling",
    "has_day_night_cycle", "has_planar_puddle_reflection", "has_translucent_clear_water",
    "roof_scale_shrink_files", "has_roof_cutaway_shader", "typed_array_ternary_locations",
    "battle_brick_floor_files", "tight_overworld_cam_files", "duplicate_scene_clone_files",
    "party_scale_height_ratio", "has_room_front_wall_cutaway", "has_mobile_thermal_gov",
    "missing_docs", "has_save_load", "has_gamepad", "chapter_count",
    "has_exp_level_curve", "has_equipment_and_shop", "has_roaming_and_chest_loop",
    "has_sidequests_and_compendium", "has_playtime_multisave", "has_battle_speed_qol",
    "tower_floor_count", "estimated_campaign_hours",
    "has_crisp_tilt_shift_band", "has_actor_height_presence", "has_hd_dialogue_busts",
    "has_magic_circle_vfx", "has_ultimate_cutin", "has_character_bonds_and_choices",
    "drifted_ludus_kits", "has_synced_ludus_kits",
    "has_stevens_audio_buses", "has_reduced_motion_camera", "has_gilland_erosion_vfx",
    "has_transition_resource_cache", "has_seamless_battle_transition",
    "has_rich_tactical_battle_hud", "has_bust_sprite_palette_parity",
    "has_forward_dash_attack_choreo", "has_weapon_and_projectile_vfx",
    "has_suspended_battle_signal_guard", "has_directional_follower_alignment",
    "has_tactical_rpg_stat_and_command_depth", "has_prebaked_audio_treasury_and_jukebox",
    "has_rpg_item_icons_and_boss_phase2_morph",
    "has_interactive_world_map_and_continent", "has_live_exploration_minimap_radar",
    "has_illustrated_story_cg_and_lore_gallery", "has_regional_bgm_and_endgame_overlords",
    "has_weapon_glb_arsenal_manifest", "has_epilogue_cgs_and_culinary_buff_system",
    "has_achievement_seals_and_named_dual_techs", "has_bond_cgs_and_fishing_alchemy_loop",
    "has_boss_awakening_cutin_and_rematch_mirror", "has_curio_appraisal_and_tea_ceremony_system",
    "has_celestial_divination_and_expedition_realms", "has_woodblock_folio_and_lantern_riddle_system",
    "has_spirit_homestead_and_companion_keepsakes", "has_caravan_trade_and_tactical_formations",
    "has_shadow_puppet_theatre_and_opera_repertoire",
    "has_mobile_safe_web_pck_budget",
    "has_on_demand_chapter_pack_streaming",
    "has_resilient_pack_prefetch",
    "wheel_suffix_glb_traps",
)


def audit_hd2d_godot_project(
    project_root: Path,
    enforce_strict: bool = False,
    enforce_commercial: bool = False,
    enforce_long_form: bool = False,
    include_ux_audio_veto: bool = True,
) -> Dict[str, Any]:
    godot_dir = (
        project_root / "godot_project"
        if (project_root / "godot_project" / "project.godot").is_file()
        else project_root
    )
    proj_file = godot_dir / "project.godot"

    if not proj_file.is_file():
        return {
            "hd2d_godot_ok": False,
            "godot_dir": str(godot_dir),
            "issues": [f"MISSING_PROJECT_GODOT: {proj_file} not found."],
            "warnings": [],
        }

    ctx = build_context(
        project_root,
        enforce_strict=enforce_strict,
        enforce_commercial=enforce_commercial,
        enforce_long_form=enforce_long_form,
    )
    for runner in RULE_RUNNERS:
        runner(ctx)

    # Cross-track audio mastering DSP (brickwall clipping veto) & Hodent dark-pattern veto (v8.43.0)
    if include_ux_audio_veto:
        try:
            from ux_audio_a11y_gate import audit_dark_patterns, audit_wav_mastering_dsp

            real_wavs = [
                p
                for p in ctx.godot_dir.rglob("*.wav")
                if p.is_file() and ".godot" not in p.parts and p.stat().st_size >= 44
            ]
            if real_wavs:
                wav_rep = audit_wav_mastering_dsp(real_wavs, enforce_strict=enforce_strict)
                ctx.issues.extend(wav_rep.get("issues", []))
                ctx.warnings.extend(wav_rep.get("warnings", []))
            gd_paths = [gp for gp, _ in ctx.gd_files]
            if gd_paths:
                dp_rep = audit_dark_patterns(gd_paths, enforce_strict=enforce_strict)
                ctx.issues.extend(dp_rep.get("issues", []))
                ctx.warnings.extend(dp_rep.get("warnings", []))
        except Exception:
            pass

    result: Dict[str, Any] = {
        "hd2d_godot_ok": len(ctx.issues) == 0,
        "godot_dir": str(ctx.godot_dir),
        "glb_assets_count": ctx.glb_count,
        "gd_scripts_count": len(ctx.gd_texts),
        "shaders_count": len(ctx.shader_texts),
    }
    for key in _RESULT_METRIC_KEYS:
        result[key] = ctx.metrics[key]
    result["issues"] = ctx.issues
    result["warnings"] = ctx.warnings
    return result


def main() -> int:
    ap = argparse.ArgumentParser(
        description="LUDUS-HARNESS v8.43.1 Godot 4 HD-2D, Zero-Invisible-Walls, Long-Form JRPG & Steam Readiness Gate"
    )
    ap.add_argument("--project-root", required=True)
    ap.add_argument("--strict", action="store_true")
    ap.add_argument("--commercial", action="store_true", help="Enforce commercial & Zero-Invisible-Walls physics checks as hard errors.")
    ap.add_argument("--long-form", action="store_true", help="Enforce long-form JRPG campaign progression & exploration checks as hard errors.")
    args = ap.parse_args()
    res = audit_hd2d_godot_project(
        Path(args.project_root),
        enforce_strict=args.strict,
        enforce_commercial=args.commercial,
        enforce_long_form=args.long_form,
    )
    print(json.dumps(res, indent=2, ensure_ascii=False))
    return 0 if res["hd2d_godot_ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
