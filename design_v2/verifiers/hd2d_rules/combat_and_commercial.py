"""Combat, VFX craft, audio, UI readability, long-form JRPG campaign, spectacle, seamless transitions, cast parity & attack choreography rules (Rules 5, 6, 8-11, 14, 18, 21, 25, 33, 39, 43-45, 47-52)."""
from __future__ import annotations

import re
from typing import List, Optional

from .context import HD2DAuditContext, strip_gd_comments


def run_combat_and_commercial_rules(ctx: HD2DAuditContext) -> None:
    """Evaluate HD2D-JRPG-01, STEAM-REL-01, HD2D-AUDIO-01, HD2D-JUICE-01, HD2D-EXPORT-IO-01, HD2D-WEB-FONT-01, HD2D-STORY-01, HD2D-TRAVERSAL-01, HD2D-VFX-SHADER-01, HD2D-PARTICLE-CRAFT-01, HD2D-UI-READABILITY-01, HD2D-NO-DEV-CHEAT-HUD-01, HD2D-BATTLE-FLOOR-01, HD2D-LONGFORM-PROGRESSION-01, HD2D-LONGFORM-EXPLORATION-01."""
    # 5. HD2D-JRPG-01: Break & Boost combat + multi-surface footsteps + audio ducking
    has_break_boost = bool(
        re.search(r"\b(boost_level|bp|boost_points)\b", ctx.all_gd, re.IGNORECASE)
        and re.search(r"\b(shield|break_state|is_broken|trigger_break)\b", ctx.all_gd, re.IGNORECASE)
        and re.search(r"\b(weakness|revealed_weaknesses)\b", ctx.all_gd, re.IGNORECASE)
    )
    has_footsteps = bool(re.search(r"(footstep|surface_type|stone.*wood.*grass)", ctx.all_gd, re.IGNORECASE))
    if not has_break_boost:
        (ctx.issues if ctx.enforce_strict else ctx.warnings).append(
            "HD2D_JRPG_MISSING_BREAK_BOOST: implement Octopath-style BP Boost + Shield Break + Weakness Reveal system."
        )
    if not has_footsteps:
        ctx.warnings.append(
            "HD2D_JRPG_MISSING_SURFACE_FOOTSTEPS: add surface-differentiated footsteps (stone/wood/grass/water)."
        )

    # 6. STEAM-REL-01: Persistent docs/ 4-pack + Save/Load + Settings + Gamepad/Keyboard
    req_docs = ["PROJECT_SPEC.md", "ASSET_MANIFEST.md", "MILESTONES.md", "PROGRESS_LOG.md"]
    missing_docs = [d for d in req_docs if not (ctx.project_root / "docs" / d).is_file()]
    has_save_load = bool(re.search(r"(FileAccess|save_game|load_game|user://)", ctx.all_gd))
    has_gamepad = bool(re.search(r"(InputEventJoypad|joy_button|joy_axis)", ctx.proj_txt + "\n" + ctx.all_gd))
    if missing_docs:
        (ctx.issues if ctx.enforce_strict else ctx.warnings).append(
            f"STEAM_DOCS_MISSING: missing persistent memory docs in docs/: {missing_docs}."
        )
    if not has_save_load:
        ctx.warnings.append("STEAM_MISSING_SAVE_PERSISTENCE: add `user://` save/load slot persistence.")
    if not has_gamepad:
        ctx.warnings.append(
            "STEAM_MISSING_GAMEPAD_BINDINGS: add Joypad input bindings alongside keyboard for Steam Deck/controller verification."
        )

    # 8. HD2D-AUDIO-01 (v6.4): Adaptive BGM system (mood/scene switching + impact ducking)
    has_audio_engine = bool(re.search(r"\b(AudioStreamGenerator|AudioStreamPlayer(?:2D|3D)?)\b", ctx.all_code))
    has_bgm_switching = bool(
        re.search(r"\b(set_mood|crossfade|crossfade_bgm|switch_bgm|play_bgm|bgm_mood|bgm)\b", ctx.all_gd, re.IGNORECASE)
    )
    has_bgm_ducking = bool(
        re.search(r"(duck_bgm|duck_music|bgm_duck|audio_duck|\bduck(?:ing|_volume|_gain)?\b)", ctx.all_gd, re.IGNORECASE)
    )
    has_adaptive_bgm = has_audio_engine and has_bgm_switching and has_bgm_ducking
    if not has_adaptive_bgm:
        (ctx.issues if ctx.enforce_commercial else ctx.warnings).append(
            "HD2D_AUDIO_MISSING_ADAPTIVE_BGM: implement an adaptive BGM system using AudioStreamGenerator or "
            "AudioStreamPlayer with mood/scene switching (set_mood/crossfade/bgm) and impact ducking (duck)."
        )

    # 9. HD2D-JUICE-01 (v6.4): World-space 3D combat feedback & diegetic title/continue entry
    has_3d_combat_juice = ctx.has_3d_combat_juice
    has_title_flow = bool(
        re.search(r"(title_screen|start_new_game|continue_game|TitleScreen)", ctx.all_gd + "\n" + ctx.all_tres, re.IGNORECASE)
    )
    if not has_3d_combat_juice:
        (ctx.issues if ctx.enforce_commercial else ctx.warnings).append(
            "HD2D_JUICE_MISSING_3D_COMBAT_FEEDBACK: add world-space Label3D floating damage numbers and "
            "elemental/skill 3D VFX emitters (GPUParticles3D/CPUParticles3D)."
        )
    if not has_title_flow:
        (ctx.issues if ctx.enforce_commercial else ctx.warnings).append(
            "HD2D_JUICE_MISSING_TITLE_FLOW: add diegetic title screen entry with title_screen / start_new_game / continue_game flow."
        )

    # 10. HD2D-EXPORT-IO-01 & HD2D-WEB-FONT-01 (v6.5): Exported .pck / WebAssembly asset & CJK font safety!
    bad_export_io = bool(
        re.search(
            r"(?:Image\.load_from_file|append_from_file)\s*\([^\n]*?(?:globalize_path|abs_path|res://)",
            ctx.all_gd,
        )
    )
    if bad_export_io:
        ctx.issues.append(
            "HD2D_EXPORT_IO_UNSAFE_DISK_LOAD: detected `Image.load_from_file` / `append_from_file` on runtime `res://` assets; "
            "this breaks exported `.pck` / WebAssembly / Steam builds (white floors & missing GLBs). Use `ResourceLoader.load(res_path)`."
        )

    has_cjk_ui = bool(re.search(r"[\u4e00-\u9fff]", ctx.all_gd))
    has_bundled_cjk_font = ctx.has_custom_font_cfg and len(ctx.bundled_font_files) > 0
    if has_cjk_ui and not has_bundled_cjk_font:
        (ctx.issues if (ctx.enforce_strict or ctx.enforce_commercial) else ctx.warnings).append(
            "HD2D_WEB_FONT_MISSING_CJK: detected CJK UI strings without a bundled `.ttf/.otf` font wired to "
            "`[gui] theme/custom_font` in `project.godot`; WebAssembly & Linux builds will render tofu boxes!"
        )

    # 11. HD2D-STORY-01 & HD2D-CHAR-01 (v6.6): Complete playable narrative arc & character portrait craft
    has_story_arc = bool(
        re.search(r"(opening_prologue|prologue|intro_cutscene)", ctx.all_gd, re.IGNORECASE)
        and re.search(r"(ending_epilogue|epilogue|credits|show_epilogue_credits)", ctx.all_gd, re.IGNORECASE)
    )
    has_character_portraits = len(ctx.portrait_files) >= 2 or bool(
        re.search(r"get_portrait_path|portrait_rect", ctx.all_gd, re.IGNORECASE)
    )
    if not has_story_arc:
        ctx.warnings.append("HD2D_STORY_MISSING_ARC: add complete opening prologue & ending epilogue/credits narrative beats.")
    if not has_character_portraits:
        ctx.warnings.append(
            "HD2D_CHAR_MISSING_PORTRAITS: bundle character dialogue portraits (`*portrait*.png`) and bind them to UI."
        )

    # 14. HD2D-TRAVERSAL-01 & HD2D-VFX-SHADER-01 (v7.1): Bridge/ramp surface parity & shader-driven combat VFX
    has_bridge_surface_parity = bool(
        re.search(
            r"(sample_bridge_surface_y|bridge_surface_y|sample_ramp_surface_y|Bridge_DeckRamp-colonly|floor_snap_length)",
            ctx.all_gd + "\n" + ctx.all_tres,
            re.IGNORECASE,
        )
    )
    vfx_shader_files = [
        p
        for p in ctx.godot_dir.rglob("*.gdshader")
        if p.is_file()
        and ".godot" not in p.parts
        and re.search(r"(vfx|slash|impact|shockwave|lightning|spell|break)", p.name, re.IGNORECASE)
    ]
    has_shader_combat_vfx = len(vfx_shader_files) >= 1 and bool(
        re.search(r"(vfx_slash_arc|vfx_impact_ring|ShaderMaterial)", ctx.all_gd, re.IGNORECASE)
    )
    if not has_bridge_surface_parity:
        ctx.warnings.append(
            "HD2D_TRAVERSAL_MISSING_SURFACE_PARITY: use `-col` / `-colonly` ramp colliders with `floor_snap_length` or shared surface height sampling."
        )
    if not has_shader_combat_vfx:
        ctx.warnings.append(
            "HD2D_VFX_MISSING_SHADER_COMBAT: add custom `.gdshader` slash arcs & radial impact shockwave rings instead of raw primitive cubes."
        )

    # 18. HD2D-PARTICLE-CRAFT-01 (v8.0 — Book-Grounded Particle & Hurt-Impact VFX Craft)
    has_sdf_particle_shader = bool(
        any(p.name == "hd2d_vfx_particle.gdshader" for p in ctx.godot_dir.rglob("*.gdshader") if ".godot" not in p.parts)
        or re.search(r"\bshape_mode\b[\s\S]{0,600}?smoothstep\s*\(", ctx.all_shaders)
    )
    has_layered_hurt_particles = bool(
        re.search(r"\bHD2DParticleVFXKit\b", ctx.all_gd_clean)
        or (
            re.search(r"\bspawn_hurt_impact\b", ctx.all_gd_clean)
            and re.search(r"\bapply_hurt_recoil\b", ctx.all_gd_clean)
        )
    )
    raw_cube_ambient_particles = bool(
        re.search(
            r"\b(?:ember|mote|firefly|spore|wisp)[\w]*_mesh\s*(?::\s*\w+\s*)?:?=\s*BoxMesh\.new\s*\(",
            ctx.all_gd_clean,
            re.IGNORECASE,
        )
        or re.search(
            r"motes\.name\s*=[\s\S]{0,420}?StandardMaterial3D\.new\s*\(\)(?![\s\S]{0,240}?(?:albedo_texture|ShaderMaterial))",
            ctx.all_gd_clean,
            re.IGNORECASE,
        )
    )
    if raw_cube_ambient_particles:
        ctx.warnings.append(
            "HD2D_PARTICLE_RAW_SQUARE_BAN: detected raw BoxMesh/untextured-QuadMesh ambient particles; "
            "replace with SDF soft-bokeh particles via `hd2d_vfx_particle.gdshader` / `HD2DParticleVFXKit.make_ambient_bokeh_motes()` (HD2D-PARTICLE-CRAFT-01)."
        )
    if has_3d_combat_juice and not (has_sdf_particle_shader and has_layered_hurt_particles):
        ctx.warnings.append(
            "HD2D_PARTICLE_MISSING_HURT_STACK: combat VFX lacks the 4-layer book-grounded hurt/hit stack "
            "(Contact Starburst + Dark Smoke Contrast Backing + Directional Exponential-Drag Needle Sparks + Floor-Bouncing Shards + Hurt Recoil); "
            "wire `HD2DParticleVFXKit` + `hd2d_vfx_particle.gdshader` (HD2D-PARTICLE-CRAFT-01)."
        )

    # 21. HD2D-UI-READABILITY-01 (v8.1): UI & World-Label font readability + emoji tofu check
    ui_font_sizes: List[int] = []
    small_font_locations: List[str] = []
    emoji_glyph_locations: List[str] = []
    font_override_re = re.compile(r'add_theme_font_size_override\s*\(\s*["\']font_size["\']\s*,\s*(\d+)')
    label3d_font_re = re.compile(r"\b\w+\.font_size\s*=\s*(\d+)")
    str_literal_re = re.compile(r'["\']([^"\']*)["\']')
    emoji_cp_re = re.compile(r"[\u2600-\u27bf\U0001f300-\U0001faff]")
    has_custom_ui_font = ctx.has_custom_font_cfg or len(ctx.bundled_font_files) > 0
    for gd_path, gd_src in ctx.gd_files:
        clean_src = strip_gd_comments(gd_src)
        for line_no, line in enumerate(clean_src.splitlines(), 1):
            for fm in font_override_re.finditer(line):
                sz = int(fm.group(1))
                ui_font_sizes.append(sz)
                if sz < 13:
                    small_font_locations.append(f"{gd_path.name}:{line_no}(font_size={sz})")
            for lm in label3d_font_re.finditer(line):
                ui_font_sizes.append(int(lm.group(1)))
            if has_custom_ui_font:
                for sm in str_literal_re.finditer(line):
                    em = emoji_cp_re.search(sm.group(1))
                    if em:
                        emoji_glyph_locations.append(f"{gd_path.name}:{line_no}({em.group(0)})")

    min_ui_font_size: Optional[int] = min(ui_font_sizes) if ui_font_sizes else None
    if small_font_locations:
        ctx.warnings.append(
            "HD2D_SMALL_FONT_SIZE: detected HUD Control font_size < 13 ("
            + ", ".join(small_font_locations[:6])
            + "); use font_size >= 13 for comfortable readability (HD2D-UI-READABILITY-01)."
        )
    if emoji_glyph_locations:
        ctx.warnings.append(
            "HD2D_UNSUPPORTED_EMOJI_GLYPH: detected pictographic emoji glyphs in UI strings with bundled custom font ("
            + ", ".join(emoji_glyph_locations[:6])
            + "); replace with ASCII/CJK glyphs or pixel icons to avoid tofu boxes (HD2D-UI-READABILITY-01)."
        )

    # 25. HD2D-NO-DEV-CHEAT-HUD-01 (v8.3 — Commercial HUD Purity / No Dev-Skip Hotkey Buttons)
    dev_cheat_hud_locations: List[str] = []
    dev_cheat_re = re.compile(
        r"""(?:text\s*=|_make_(?:menu|primary_gold|ghost_secondary)_btn\s*\()\s*["'][^"'\n]*(?:\[F[1-9]\]|\bF[1-4]\s+(?:Boss|Skip|Debug|决战)|Skip\s+to\s+Boss|Debug\s+Teleport)[^"'\n]*["']""",
        re.IGNORECASE,
    )
    for gd_path, gd_src in ctx.gd_files:
        clean_src = strip_gd_comments(gd_src)
        for m in dev_cheat_re.finditer(clean_src):
            line_no = clean_src[: m.start()].count("\n") + 1
            dev_cheat_hud_locations.append(f"{gd_path.name}:{line_no}")
    if dev_cheat_hud_locations:
        (ctx.issues if (ctx.enforce_strict or ctx.enforce_commercial) else ctx.warnings).append(
            "HD2D_DEV_CHEAT_HUD_EXPOSED: detected prototype dev-skip hotkey label/button in player-facing HUD ("
            + ", ".join(dev_cheat_hud_locations[:6])
            + "); remove dev cheat buttons (`[F1]`/`[F2]` boss teleports) from shipped player UI and expose Pause/Save (`[ESC]`) instead (HD2D-NO-DEV-CHEAT-HUD-01)."
        )

    # 33. HD2D-BATTLE-FLOOR-01 (v8.12 — Calm Organic Battle Arena Ground)
    battle_brick_floor_files: List[str] = []
    for gd_path, gd_src in ctx.gd_files:
        clean_src = strip_gd_comments(gd_src)
        if re.search(r"\b(weakness|revealed_weaknesses|boost_level|shield_break)\b", clean_src):
            uses_cobble = bool(re.search(r"px_stone_flag", clean_src))
            uses_calm_floor = bool(re.search(r"(px_sanctum_floor|px_cavern_floor|arena_floor)", clean_src, re.IGNORECASE))
            if uses_cobble and not uses_calm_floor:
                battle_brick_floor_files.append(gd_path.name)
    if battle_brick_floor_files:
        ctx.warnings.append(
            "HD2D_BATTLE_ARENA_BRICK_FLOOR: combat arena script loads town cobblestone `px_stone_flag` instead of calm organic ground "
            "("
            + ", ".join(battle_brick_floor_files[:4])
            + "); use `px_sanctum_floor.png` or `px_cavern_floor.png` so fighters & shadows read cleanly (HD2D-BATTLE-FLOOR-01)."
        )

    # 39. HD2D-LONGFORM-PROGRESSION-01 & HD2D-LONGFORM-EXPLORATION-01 (v8.17 — Long-Form JRPG Campaign Gate)
    ch_order_ids = set()
    for ch_match in re.finditer(r"\bCHAPTER_ORDER\b[^=\n]*=\s*\[([\s\S]*?)\]", ctx.all_gd_clean):
        for cid in re.findall(r'["\'](ch\d+_[a-z0-9_]+)["\']', ch_match.group(1), re.IGNORECASE):
            ch_order_ids.add(cid.lower())
    if ch_order_ids:
        chapter_count = len(ch_order_ids)
    else:
        fallback_ch_ids = {
            cid.lower()
            for cid in re.findall(r'["\'](ch\d+_[a-z0-9_]+)["\']', ctx.all_gd_clean, re.IGNORECASE)
        }
        chapter_count = max(1, len(fallback_ch_ids))

    has_exp_level_curve = bool(
        re.search(r"\bHD2DJRPGCampaignKit\b", ctx.all_gd_clean)
        or (
            re.search(r"\bexp_for_next_level\b", ctx.all_gd_clean)
            and re.search(r"\b(award_party_exp|unlock_lv)\b", ctx.all_gd_clean)
        )
    )
    has_equipment_and_shop = bool(
        re.search(r'["\']weapon["\']', ctx.all_gd_clean)
        and re.search(r'["\']armor["\']', ctx.all_gd_clean)
        and re.search(r'["\']accessory["\']', ctx.all_gd_clean)
        and re.search(r"\b(buy_shop_item|get_shop_stock)\b", ctx.all_gd_clean)
    )
    has_roaming_and_chest_loop = bool(
        (
            re.search(r"\bget_roaming_pack\b", ctx.all_gd_clean)
            or (
                re.search(r"\broaming\b", ctx.all_gd_clean, re.IGNORECASE)
                and re.search(r'["\'][^"\']*roam[^"\']*["\']', ctx.all_gd_clean, re.IGNORECASE)
            )
        )
        and re.search(r"\bopened_chests\b", ctx.all_gd_clean)
        and re.search(r"\b(get_chest_loot|claim_chest_loot)\b", ctx.all_gd_clean)
    )
    has_sidequests_and_compendium = bool(
        re.search(r"\b(get_all_side_quests|quests_state)\b", ctx.all_gd_clean)
        and re.search(r"\bbestiary_seen\b", ctx.all_gd_clean)
        and re.search(r"\b(get_abyss_floor_cfg|abyss_highest_cleared|tower_floor)\b", ctx.all_gd_clean)
    )
    has_playtime_multisave = bool(
        re.search(r"\bplaytime_sec\b", ctx.all_gd_clean)
        and re.search(r"\bformat_playtime\b", ctx.all_gd_clean)
        and re.search(r"\b(save_game_slot|SAVE_SLOT_FMT)\b", ctx.all_gd_clean)
    )
    has_battle_speed_qol = bool(
        re.search(r"\bbattle_speed_mult\b", ctx.all_gd_clean)
        and re.search(r"\bbattle_auto_mode\b", ctx.all_gd_clean)
    )

    battle_timescale_mutations: List[str] = []
    timescale_assign_re = re.compile(r"\bEngine\.time_scale\s*(?:[+\-*/])?=(?!=)")
    func_def_re = re.compile(r"^\s*(?:static\s+)?func\s+([A-Za-z_]\w*)")
    for gd_path, gd_src in ctx.gd_files:
        lname = gd_path.name.lower()
        if any(tok in lname for tok in ("test", "smoke", "vfx", "particle", "hitstop")):
            continue
        clean_src = strip_gd_comments(gd_src)
        is_battle_script = (
            ("battle" in lname or "combat" in lname)
            or bool(re.search(r"\b(battle_speed_mult|battle_auto_mode|revealed_weaknesses|boost_level)\b", clean_src))
        )
        if not is_battle_script:
            continue
        cur_func = ""
        for line_no, line in enumerate(clean_src.splitlines(), 1):
            fm = func_def_re.match(line)
            if fm:
                cur_func = fm.group(1).lower()
            if timescale_assign_re.search(line):
                if "hitstop" not in cur_func and "hitstop" not in line.lower():
                    battle_timescale_mutations.append(f"{gd_path.name}:{line_no}")
    if battle_timescale_mutations:
        ctx.warnings.append(
            "HD2D_GLOBAL_TIMESCALE_MUTATION: battle script mutates global `Engine.time_scale` outside hitstop ("
            + ", ".join(battle_timescale_mutations[:6])
            + "); scale local battle tweens and animations via `battle_speed_mult` instead (HD2D-LONGFORM-PROGRESSION-01)."
        )

    side_quest_ids = {
        sq.lower()
        for sq in re.findall(r'["\'](sq_[a-z0-9_]+)["\']', ctx.all_gd_clean, re.IGNORECASE)
    }
    side_quest_count = len(side_quest_ids)

    # Generic endgame tower / abyss / gauntlet floor extraction (zero hardcoded project floor counts)
    tower_floor_count = 0
    explicit_floor_consts = [
        int(m.group(1))
        for m in re.finditer(
            r"\b(?:MAX_TOWER_FLOORS|TOWER_FLOORS|ABYSS_FLOORS|GAUNTLET_FLOORS|ENDGAME_FLOORS)\b[^=\n]*=\s*(\d+)",
            ctx.all_gd_clean,
            re.IGNORECASE,
        )
    ]
    if explicit_floor_consts:
        tower_floor_count = max(0, max(explicit_floor_consts))
    else:
        inferred_range_floors: List[int] = []
        floor_ctx_re = re.compile(r"(?:floor|abyss|tower|gauntlet)", re.IGNORECASE)
        generic_range_re = re.compile(r"\brange\s*\(\s*1\s*,\s*(\d+)\s*\)")
        for _gd_path, gd_src in ctx.gd_files:
            clean_src = strip_gd_comments(gd_src)
            if floor_ctx_re.search(clean_src):
                for m_rng in generic_range_re.finditer(clean_src):
                    upper = int(m_rng.group(1))
                    if 4 <= upper <= 500:
                        inferred_range_floors.append(upper - 1)
        if inferred_range_floors:
            tower_floor_count = max(inferred_range_floors)
        elif re.search(r"\b(get_abyss_floor_cfg|abyss_highest_cleared|tower_floor)\b", ctx.all_gd_clean):
            floor_key_ids = {
                int(fk)
                for fk in re.findall(r'["\'](?:floor|abyss_floor|tower_floor)_(\d+)["\']', ctx.all_gd_clean, re.IGNORECASE)
            }
            if len(floor_key_ids) >= 2:
                tower_floor_count = max(floor_key_ids)
            else:
                # Conservative default when an endgame floor system API is explicitly wired without a numeric bound
                tower_floor_count = 24

    # Align with HD2DJRPGCampaignKit.estimate_campaign_hours when zone/dialogue metadata is available
    zone_ids = {
        zid.lower()
        for zid in re.findall(
            r'["\']((?:zone|map|town|dungeon|field|sanctum|village|forest|cavern|ruins)_[a-z0-9_]+)["\']',
            ctx.all_gd_clean,
            re.IGNORECASE,
        )
    }
    dialogue_line_count = len(
        re.findall(r'(?:["\']speaker["\']\s*:|\badd_dialogue_line\s*\()', ctx.all_gd_clean)
    )
    structural_hours = chapter_count * 0.65 + side_quest_count * 0.14 + tower_floor_count * 0.11
    kit_aligned_hours = (
        len(zone_ids) * (10.0 / 60.0)
        + side_quest_count * (6.0 / 60.0)
        + tower_floor_count * (3.5 / 60.0)
        + dialogue_line_count * 0.0038
    )
    estimated_campaign_hours = round(max(structural_hours, kit_aligned_hours), 2)

    if ctx.enforce_long_form:
        missing_longform: List[str] = []
        if chapter_count < 10:
            missing_longform.append(f"chapter_count={chapter_count}<10")
        if not has_exp_level_curve:
            missing_longform.append("exp_level_curve")
        if not has_equipment_and_shop:
            missing_longform.append("equipment_and_shop")
        if not has_roaming_and_chest_loop:
            missing_longform.append("roaming_and_chest_loop")
        if not has_sidequests_and_compendium:
            missing_longform.append("sidequests_and_compendium")
        if not has_playtime_multisave:
            missing_longform.append("playtime_multisave")
        if not has_battle_speed_qol:
            missing_longform.append("battle_speed_qol")
        if missing_longform:
            ctx.issues.append(
                "HD2D_LONGFORM_SYSTEMS_INCOMPLETE: missing long-form JRPG campaign pillars ["
                + ", ".join(missing_longform)
                + "] (HD2D-LONGFORM-PROGRESSION-01)."
            )
        if estimated_campaign_hours < 12.0:
            ctx.issues.append(
                f"HD2D_LONGFORM_CAMPAIGN_TOO_SHORT: estimated {estimated_campaign_hours}h < 12.0h target (HD2D-LONGFORM-EXPLORATION-01)."
            )

    # 43. HD2D-VFX-MAGIC-CIRCLE-01 (v8.19 — Procedural Rotating Magic Circle Shader VFX)
    magic_circle_shaders = [
        p
        for p in ctx.godot_dir.rglob("*.gdshader")
        if p.is_file()
        and ".godot" not in p.parts
        and any(tok in p.name.lower() for tok in ("magic_circle", "rune_circle", "sigil"))
    ]
    has_magic_circle_vfx = bool(magic_circle_shaders) and bool(
        re.search(
            r"(vfx_magic_circle|spawn_magic_circle|spawn_ultimate_cutin_vfx|magic_circle)",
            ctx.all_gd_clean,
            re.IGNORECASE,
        )
    )
    if (has_shader_combat_vfx or re.search(r"\bHD2DCombatVFX\b", ctx.all_gd_clean)) and not has_magic_circle_vfx:
        ctx.warnings.append(
            "HD2D_VFX_MAGIC_CIRCLE_MISSING: combat VFX lacks a procedural rotating magic-circle shader array "
            "(`vfx_magic_circle.gdshader` + script binding); wire underfoot skill/ultimate magic circles (HD2D-VFX-MAGIC-CIRCLE-01)."
        )

    # 44. HD2D-COMBAT-ULTIMATE-CUTIN-01 (v8.19 — Dramatic Ultimate / MAX-Boost Cut-In Banner & VFX)
    has_ultimate_cutin = bool(
        re.search(r"\bspawn_ultimate_cutin_vfx\b", ctx.all_gd_clean)
        or (
            re.search(
                r"\b(ultimate_cutin|cutin_overlay|cut_in_banner|show_ultimate_cutin|_show_ultimate_cutin)\b",
                ctx.all_gd_clean,
                re.IGNORECASE,
            )
            and re.search(r"\b(ultimate_quote|boost_level|max_boost)\b", ctx.all_gd_clean, re.IGNORECASE)
        )
    )
    if has_break_boost and has_3d_combat_juice and not has_ultimate_cutin:
        ctx.warnings.append(
            "HD2D_COMBAT_ULTIMATE_CUTIN_MISSING: Break & Boost JRPG combat lacks a MAX-Boost / Ultimate cut-in banner & VFX "
            "(`spawn_ultimate_cutin_vfx` / cut-in overlay with character bust & quote) (HD2D-COMBAT-ULTIMATE-CUTIN-01)."
        )

    # 45. HD2D-CHAR-BONDS-CHOICES-01 (v8.19 — Character Bond Ranks & Branching Moral Choices)
    has_bond_system = bool(
        re.search(r"\b(compute_bond_rank|compute_bond_stat_bonus|party_bonds|get_bond_rank|add_party_bond)\b", ctx.all_gd_clean)
    )
    has_story_choices = bool(
        re.search(r"\b(record_story_choice|moral_alignment|chapter_choices|get_chapter_dilemma)\b", ctx.all_gd_clean)
    )
    has_character_bonds_and_choices = has_bond_system and has_story_choices
    if chapter_count >= 5 and has_story_arc and not has_character_bonds_and_choices:
        ctx.warnings.append(
            "HD2D_CHAR_BONDS_CHOICES_MISSING: multi-chapter JRPG lacks companion bond rank progression "
            "(`compute_bond_rank`/`party_bonds`) and branching moral story choices (`record_story_choice`/`moral_alignment`) "
            "(HD2D-CHAR-BONDS-CHOICES-01)."
        )

    # 47. HD2D-TRANSITION-CACHE-01 (v8.20 — Persistent Resource Cache / Prewarm & Zero-Hitch Transitions)
    has_transition_resource_cache = bool(
        re.search(r"\b(load_cached_resource|_resource_cache|prewarm_resources)\b", ctx.all_gd_clean)
        and re.search(
            r"\b(prewarm_resources|_transition_with_fade|_prewarm_bgm_queue|debounced_autosave|load_cached_resource)\b",
            ctx.all_gd_clean,
        )
    )
    if (
        re.search(r"\bHD2DSceneHelpers\b", ctx.all_gd_clean)
        and chapter_count >= 5
        and not has_transition_resource_cache
    ):
        ctx.warnings.append(
            "HD2D_TRANSITION_CACHE_MISSING: multi-chapter world lacks persistent resource caching / idle prewarm "
            "(`load_cached_resource` / `prewarm_resources` + non-blocking transitions) (HD2D-TRANSITION-CACHE-01)."
        )

    # 48. HD2D-SEAMLESS-BATTLE-01 (v8.20 — Seamless In-World Battle Staging Without World Teardown)
    has_seamless_battle_transition = bool(
        (
            re.search(r"\bsuspend_for_seamless_battle\b", ctx.all_gd_clean)
            and re.search(r"\bresume_from_seamless_battle\b", ctx.all_gd_clean)
        )
        or re.search(r"\bconfigure_seamless_host\b", ctx.all_gd_clean)
    )
    if has_break_boost and has_3d_combat_juice and chapter_count >= 5 and not has_seamless_battle_transition:
        ctx.warnings.append(
            "HD2D_SEAMLESS_BATTLE_MISSING: multi-chapter JRPG lacks seamless in-world battle staging "
            "(`suspend_for_seamless_battle` / `resume_from_seamless_battle` / `configure_seamless_host`) "
            "(HD2D-SEAMLESS-BATTLE-01)."
        )

    # 49. HD2D-BATTLE-HUD-RICH-01 (v8.20 — Commercial Tactical Battle HUD: Portrait Timeline, Gauges, Weakness Pills & Command Deck)
    has_portrait_timeline = bool(
        re.search(r"\b(_?timeline\w*|turn_order\w*)\b", ctx.all_gd_clean, re.IGNORECASE)
        and re.search(r"\bTextureRect\b", ctx.all_gd_clean)
    )
    has_styled_battle_gauges = bool(
        re.search(r"\b(ProgressBar|StyleBoxFlat)\b", ctx.all_gd_clean)
        and re.search(
            r"\b_?(?:bp_orb|bp_pip|bp_seg|boost_gauge|hp_bar|sp_bar|enemy_hp|party_card|hero_card)\w*\b",
            ctx.all_gd_clean,
            re.IGNORECASE,
        )
    )
    has_weakness_and_deck = bool(
        re.search(r"\b(weakness|revealed_weaknesses)\b", ctx.all_gd_clean, re.IGNORECASE)
        and re.search(r"\b(_cmd_panel|command_deck|skill_btn|skill_card)\b", ctx.all_gd_clean, re.IGNORECASE)
    )
    has_rich_tactical_battle_hud = has_portrait_timeline and has_styled_battle_gauges and has_weakness_and_deck
    if has_break_boost and has_3d_combat_juice and chapter_count >= 5 and not has_rich_tactical_battle_hud:
        ctx.warnings.append(
            "HD2D_BATTLE_HUD_TOO_PLAIN: commercial JRPG battle HUD lacks portrait turn-order ribbon, "
            "styled HP/SP/BP gauges, weakness chips, or caster command deck (HD2D-BATTLE-HUD-RICH-01)."
        )

    # 50. HD2D-CAST-PARITY-01 (v8.20 — Unified HD Portraits >= 180px & Bust-to-Sprite Asset Coverage)
    has_bust_sprite_palette_parity = True
    portraits_dir = ctx.godot_dir / "assets" / "portraits"
    if portraits_dir.is_dir():
        portrait_pngs = sorted(
            p for p in portraits_dir.glob("*.png")
            if p.is_file() and "portrait" in p.name.lower()
        )
        referenced_portraits = set(
            re.findall(r'res://(assets/portraits/[A-Za-z0-9_.\-]+\.png)', ctx.all_gd_clean)
        )
        lowres_portraits: List[str] = []
        missing_ref_portraits: List[str] = []
        try:
            from PIL import Image as _PILImage

            for pp in portrait_pngs:
                with _PILImage.open(pp) as pim:
                    pw, ph = pim.size
                if min(pw, ph) < 180:
                    lowres_portraits.append(f"{pp.name}({pw}x{ph})")
            for rel_p in sorted(referenced_portraits):
                full_p = ctx.godot_dir / rel_p
                if not full_p.is_file():
                    missing_ref_portraits.append(rel_p)
                else:
                    with _PILImage.open(full_p) as rim:
                        rw, rh = rim.size
                    if "bust_" in full_p.name.lower():
                        if rh < 420:
                            lowres_portraits.append(f"{full_p.name}({rw}x{rh})")
                    elif min(rw, rh) < 180:
                        lowres_portraits.append(f"{full_p.name}({rw}x{rh})")
        except Exception as exc:
            lowres_portraits.append(f"portrait_read_error({exc})")

        if lowres_portraits or missing_ref_portraits:
            has_bust_sprite_palette_parity = False
            p_reasons: List[str] = []
            if lowres_portraits:
                p_reasons.append("sub-HD/chibi portraits (<180px): " + ", ".join(lowres_portraits[:6]))
            if missing_ref_portraits:
                p_reasons.append("missing portrait/bust files: " + ", ".join(missing_ref_portraits[:6]))
            ctx.warnings.append(
                "HD2D_CAST_PORTRAIT_PARITY_FAIL: "
                + "; ".join(p_reasons)
                + "; unify all UI portraits to >= 180px HD illustrated avatars matching busts/sprites (HD2D-CAST-PARITY-01)."
            )

    # 51. HD2D-COMBAT-CHOREO-01 (v8.21 — Forward Dash + Afterimage Multi-Phase Combat Choreography)
    has_forward_dash_attack_choreo = bool(
        re.search(r"\bplay_combat_dash_to\b", ctx.all_gd_clean)
        and re.search(r"\b(spawn_dash_afterimage|play_combat_return|play_hurt_shudder)\b", ctx.all_gd_clean)
    )
    if has_break_boost and has_3d_combat_juice and chapter_count >= 5 and not has_forward_dash_attack_choreo:
        ctx.warnings.append(
            "HD2D_COMBAT_DASH_CHOREO_MISSING: multi-chapter JRPG combat lacks forward-dash attack choreography "
            "(`play_combat_dash_to` + `spawn_dash_afterimage` + `play_combat_return` / `play_hurt_shudder`) "
            "(HD2D-COMBAT-CHOREO-01)."
        )

    # 52. HD2D-WEAPON-PROJ-VFX-01 (v8.21 — 3D Weapon Swings, Energy Beam Shader & Traveling Projectiles)
    energy_beam_shaders = [
        p
        for p in ctx.godot_dir.rglob("*.gdshader")
        if p.is_file()
        and ".godot" not in p.parts
        and any(tok in p.name.lower() for tok in ("energy_beam", "weapon_trail", "beam_ribbon"))
    ]
    has_weapon_and_projectile_vfx = (
        bool(energy_beam_shaders)
        and bool(re.search(r"\b(HD2DWeaponVisualKit|spawn_melee_weapon_swing)\b", ctx.all_gd_clean))
        and bool(re.search(r"\bspawn_traveling_projectile_vfx\b", ctx.all_gd_clean))
    )
    if has_break_boost and has_3d_combat_juice and chapter_count >= 5 and not has_weapon_and_projectile_vfx:
        ctx.warnings.append(
            "HD2D_WEAPON_PROJECTILE_VFX_MISSING: multi-chapter JRPG combat lacks 3D weapon swings & traveling elemental "
            "projectiles (`vfx_energy_beam.gdshader` + `HD2DWeaponVisualKit.spawn_melee_weapon_swing` + `spawn_traveling_projectile_vfx`) "
            "(HD2D-WEAPON-PROJ-VFX-01)."
        )

    # 53. HD2D-SEAMLESS-SIGNAL-GUARD-01 (v8.22 — Suspended-Battle Party Refresh Guard)
    has_world_party_followers = bool(
        re.search(r"\b(_refresh_active_party_visuals|_on_party_updated|follower_actors)\b", ctx.all_gd_clean)
    )
    has_suspended_battle_signal_guard = bool(
        re.search(r"\b_pending_party_refresh\b", ctx.all_gd_clean)
        and re.search(r"\b_battle_suspended\b", ctx.all_gd_clean)
        and re.search(
            r"\b(_refresh_active_party_visuals|_on_party_updated|resume_from_seamless_battle)\b",
            ctx.all_gd_clean,
        )
    )
    if has_seamless_battle_transition and has_world_party_followers and not has_suspended_battle_signal_guard:
        ctx.warnings.append(
            "HD2D_SEAMLESS_SIGNAL_GUARD_MISSING: seamless-battle world scene lacks suspended-state party-refresh guard "
            "(`_pending_party_refresh` + `_battle_suspended` deferred flush inside `resume_from_seamless_battle`) "
            "(HD2D-SEAMLESS-SIGNAL-GUARD-01)."
        )

    # 54. HD2D-FOLLOWER-FACING-01 (v8.22 — Directional Follower Trail & Facing Alignment)
    has_follower_locomotion = bool(
        re.search(r"\b(follower_actors|_update_followers)\b", ctx.all_gd_clean)
    )
    has_directional_follower_alignment = bool(
        re.search(r"\bget_facing_dir8\b", ctx.all_gd_clean)
        and re.search(r"\bdir8_to_vec3\b", ctx.all_gd_clean)
        and re.search(r"\b(follower_actors|_update_followers|_breadcrumbs)\b", ctx.all_gd_clean)
    )
    if has_follower_locomotion and not has_directional_follower_alignment:
        ctx.warnings.append(
            "HD2D_FOLLOWER_FACING_UNALIGNED: exploration party followers lack directional facing & behind-hero alignment "
            "(`get_facing_dir8` + `dir8_to_vec3` + synchronized idle facing & breadcrumbs) (HD2D-FOLLOWER-FACING-01)."
        )

    # 55. HD2D-RPG-STAT-CMD-DEPTH-01 (v8.22 — 8-Stat RPG Math, JP Skill Learning & Tactical Battle Commands)
    has_8stat_rpg_math = bool(
        re.search(r'["\']edef["\']|\bedef\b', ctx.all_gd_clean)
        and re.search(r'["\']crit["\']|\bcrit\b', ctx.all_gd_clean)
        and re.search(r'["\']eva["\']|\beva\b', ctx.all_gd_clean)
    )
    has_jp_progression = bool(
        re.search(r"\b(compute_battle_jp_gain|learn_skill_with_jp|learned_skill_ids)\b", ctx.all_gd_clean)
    )
    has_tactical_cmds = bool(
        re.search(r'["\']defending["\']|\b(defending|_exec_defend|_on_defend|defend_action)\b', ctx.all_gd_clean, re.IGNORECASE)
        and re.search(r'["\']limit["\']|\b(assess|synergy|synergy_pips|limit_break|limit_gauge)\b', ctx.all_gd_clean, re.IGNORECASE)
    )
    has_tactical_rpg_stat_and_command_depth = has_8stat_rpg_math and has_jp_progression and has_tactical_cmds
    if has_break_boost and has_3d_combat_juice and chapter_count >= 5 and not has_tactical_rpg_stat_and_command_depth:
        ctx.warnings.append(
            "HD2D_RPG_STAT_CMD_DEPTH_MISSING: multi-chapter JRPG lacks 8-stat combat math (`edef`/`crit`/`eva`), "
            "JP skill progression (`compute_battle_jp_gain`/`learn_skill_with_jp`), or tactical Defend/Assess/Synergy/Limit commands "
            "(HD2D-RPG-STAT-CMD-DEPTH-01)."
        )

    # 56. HD2D-AUDIO-TREASURY-01 (v8.23 — Pre-Baked Audio Treasury & In-World Jukebox)
    audio_dir = ctx.godot_dir / "assets" / "audio"
    audio_asset_files = (
        [p for p in audio_dir.rglob("*") if p.is_file() and p.suffix.lower() in (".wav", ".ogg", ".mp3")]
        if audio_dir.is_dir()
        else []
    )
    has_prebaked_audio_treasury_and_jukebox = (
        len(audio_asset_files) >= 4
        and bool(re.search(r"\b(get_jukebox_tracks|play_jukebox_track)\b", ctx.all_gd_clean))
        and bool(re.search(r"\b(play_bgm|play_sfx|LOOP_FORWARD)\b", ctx.all_gd_clean))
    )
    if has_adaptive_bgm and chapter_count >= 5 and not has_prebaked_audio_treasury_and_jukebox:
        ctx.warnings.append(
            "HD2D_AUDIO_TREASURY_MISSING: multi-chapter JRPG lacks pre-baked WAV/OGG audio treasury "
            "(`assets/audio/*.wav`) and jukebox playback API (`get_jukebox_tracks` / `play_jukebox_track`) "
            "(HD2D-AUDIO-TREASURY-01)."
        )

    # 57. HD2D-ICONS-BOSS-P2-01 (v8.23 — Pixel RPG Item Icons & Boss Phase-2 Visual Morph)
    icons_dir = ctx.godot_dir / "assets" / "icons"
    icon_png_files = [p for p in icons_dir.rglob("*.png") if p.is_file()] if icons_dir.is_dir() else []
    has_rpg_item_icons = len(icon_png_files) >= 16 and bool(
        re.search(r'res://assets/icons/|\bicon\b', ctx.all_gd_clean)
    )
    has_boss_phase2_morph = bool(
        re.search(r"\bmorph_frames\b", ctx.all_gd_clean)
        and re.search(r"\b(phase2_portrait|phase2_morphed)\b", ctx.all_gd_clean)
    )
    has_rpg_item_icons_and_boss_phase2_morph = has_rpg_item_icons and has_boss_phase2_morph
    if has_equipment_and_shop and has_break_boost and chapter_count >= 5 and not has_rpg_item_icons_and_boss_phase2_morph:
        ctx.warnings.append(
            "HD2D_ICONS_OR_BOSS_P2_MISSING: multi-chapter JRPG lacks pixel-art equipment/item icons "
            "(`assets/icons/*.png`) or Boss Phase-2 visual morph swap (`morph_frames` + `phase2_portrait`) "
            "(HD2D-ICONS-BOSS-P2-01)."
        )

    # 58. HD2D-WORLD-MAP-ATLAS-01 (v8.24 — Interactive Painted World Map & Connected 3D Continent Atlas)
    has_world_atlas_graph = bool(
        re.search(r"\b(WorldAtlasRegistry|WORLD_NODES|WORLD_ROUTES)\b", ctx.all_gd_clean)
        and re.search(r"\b(discover_world_node|get_world_node_status|activate_world_shrine)\b", ctx.all_gd_clean)
    )
    has_continent_and_overlay = bool(
        re.search(r"\b(GrandWorldContinentScene|grand_world|world_map_overlay|world_map)\b", ctx.all_gd_clean, re.IGNORECASE)
    )
    has_interactive_world_map_and_continent = has_world_atlas_graph and has_continent_and_overlay
    if chapter_count >= 5 and has_roaming_and_chest_loop and not has_interactive_world_map_and_continent:
        ctx.warnings.append(
            "HD2D_WORLD_MAP_CONTINENT_MISSING: multi-chapter JRPG lacks an interactive painted continent world map "
            "& connected 3D overworld node/route atlas (`WORLD_NODES`/`WORLD_ROUTES` + `discover_world_node` + `grand_world`/`world_map`) "
            "(HD2D-WORLD-MAP-ATLAS-01)."
        )

    # 59. HD2D-MINIMAP-RADAR-01 (v8.24 — Live Exploration Corner Mini-Map & Compass Radar)
    has_live_exploration_minimap_radar = bool(
        re.search(r"\b(HD2DMiniMapRadar|minimap_radar)\b", ctx.all_gd_clean)
        and re.search(r"\bget_minimap_markers\b", ctx.all_gd_clean)
        and re.search(r"\bget_world_bounds\b", ctx.all_gd_clean)
    )
    if has_interactive_world_map_and_continent and not has_live_exploration_minimap_radar:
        ctx.warnings.append(
            "HD2D_MINIMAP_RADAR_MISSING: connected continent JRPG lacks a live exploration corner mini-map & compass radar "
            "(`HD2DMiniMapRadar` + `get_minimap_markers` + `get_world_bounds`) (HD2D-MINIMAP-RADAR-01)."
        )

    # 60. HD2D-STORY-CG-LORE-GALLERY-01 (v8.25 — Per-Chapter Illustrated Story CGs & Codex Lore Gallery)
    assets_dir = ctx.godot_dir / "assets"
    cg_png_files = (
        [p for p in assets_dir.rglob("cg_*.png") if p.is_file() and ".godot" not in p.parts]
        if assets_dir.is_dir()
        else []
    )
    has_illustrated_story_cg_and_lore_gallery = (
        len(cg_png_files) >= 4
        and bool(re.search(r"\b(get_chapter_cg_path|chapter_cg_path|cg_path)\b", ctx.all_gd_clean))
        and bool(
            re.search(
                r"\b(CHAPTER_CG_CAPTIONS|get_chapter_cg_caption|cg_gallery|HERO_DOSSIERS|BESTIARY_ENTRIES|get_hero_dossier)\b",
                ctx.all_gd_clean,
            )
        )
    )
    if chapter_count >= 5 and has_story_arc and not has_illustrated_story_cg_and_lore_gallery:
        ctx.warnings.append(
            "HD2D_STORY_CG_LORE_GALLERY_MISSING: multi-chapter story JRPG lacks per-chapter illustrated story CG panels "
            "(`assets/**/cg_*.png` >= 4 + `get_chapter_cg_path`) paired with a codex lore / CG gallery "
            "(`CHAPTER_CG_CAPTIONS` / `get_chapter_cg_caption` / `HERO_DOSSIERS` / `BESTIARY_ENTRIES`) (HD2D-STORY-CG-LORE-GALLERY-01)."
        )

    # 61. HD2D-REGIONAL-BGM-OVERLORDS-01 (v8.25 — Per-Region BGM Moods & Endgame Sovereign Overlord Floors)
    regional_bgm_files = [p for p in audio_asset_files if "region" in p.name.lower()]
    has_regional_bgm_and_endgame_overlords = (
        len(regional_bgm_files) >= 3
        and bool(re.search(r"\bregion_[a-z0-9_]+\b", ctx.all_gd_clean))
        and bool(re.search(r"\b(is_overlord|ABYSSAL_OVERLORD_IDS|get_all_abyssal_overlords|overlord)\b", ctx.all_gd_clean))
    )
    if has_adaptive_bgm and has_interactive_world_map_and_continent and chapter_count >= 5 and not has_regional_bgm_and_endgame_overlords:
        ctx.warnings.append(
            "HD2D_REGIONAL_BGM_OVERLORDS_MISSING: connected-continent JRPG lacks per-macro-region BGM moods "
            "(`assets/audio/*region*.wav` >= 3 + `region_*` mood keys) or endgame sovereign overlord floors "
            "(`is_overlord` / `ABYSSAL_OVERLORD_IDS`) (HD2D-REGIONAL-BGM-OVERLORDS-01)."
        )

    # 62. HD2D-WEAPON-ARSENAL-MANIFEST-01 (v8.25 — Per-Hero/Per-Equip 3D Weapon Model Manifest)
    models_dir = ctx.godot_dir / "assets" / "models"
    weapon_glb_files = (
        [p for p in models_dir.rglob("wpn_*.glb") if p.is_file()] if models_dir.is_dir() else []
    )
    has_weapon_glb_arsenal_manifest = len(weapon_glb_files) >= 4 and bool(
        re.search(
            r"\b(resolve_weapon_path|HERO_TO_WEAPON_ID|EQUIP_TO_WEAPON_ID|WeaponArsenalManifest)\b",
            ctx.all_gd_clean,
        )
    )
    if has_weapon_and_projectile_vfx and chapter_count >= 5 and not has_weapon_glb_arsenal_manifest:
        ctx.warnings.append(
            "HD2D_WEAPON_ARSENAL_MANIFEST_MISSING: 3D weapon-swing JRPG lacks a bespoke weapon `.glb` arsenal "
            "(`assets/models/wpn_*.glb` >= 4) with a hero/equipment lookup manifest (`resolve_weapon_path`) "
            "(HD2D-WEAPON-ARSENAL-MANIFEST-01)."
        )

    # 63. HD2D-EPILOGUE-CG-BANQUET-01 (v8.26 — Epilogue Story CG Panels & Regional Banquet Meal Buffs)
    epilogue_cg_files = (
        [p for p in assets_dir.rglob("cg_epilogue_*.png") if p.is_file() and ".godot" not in p.parts]
        if assets_dir.is_dir()
        else []
    )
    food_icon_files = [p for p in icon_png_files if "food" in p.name.lower()]
    has_epilogue_cgs = len(epilogue_cg_files) >= 4 and bool(
        re.search(r"\b(get_chapter_epilogue_cg_path|EPILOGUE_CG_CAPTIONS|get_epilogue_cg_caption)\b", ctx.all_gd_clean)
    )
    has_culinary_buffs = len(food_icon_files) >= 4 and bool(
        re.search(r"\b(BANQUET_DISHES|order_banquet_dish|CULINARY_TEA_LORE)\b", ctx.all_gd_clean)
        and re.search(r"\bactive_banquet_buff\b", ctx.all_gd_clean)
    )
    has_epilogue_cgs_and_culinary_buff_system = has_epilogue_cgs and has_culinary_buffs
    if has_illustrated_story_cg_and_lore_gallery and has_equipment_and_shop and chapter_count >= 5 and not has_epilogue_cgs_and_culinary_buff_system:
        ctx.warnings.append(
            "HD2D_EPILOGUE_CG_OR_BANQUET_MISSING: story-CG JRPG lacks chapter epilogue CG panels "
            "(`cg_epilogue_*.png` >= 4 + `get_chapter_epilogue_cg_path`) or regional inn banquet meal buffs "
            "(`BANQUET_DISHES`/`order_banquet_dish` + `active_banquet_buff` + `icon_food_*.png`) "
            "(HD2D-EPILOGUE-CG-BANQUET-01)."
        )

    # 64. HD2D-ACHIEVEMENT-SEALS-DUAL-TECHS-01 (v8.27 — Chronicle Achievement Seals & Named Bond Dual-Strike Techs)
    trophy_icon_files = [
        p for p in icon_png_files if ("trophy" in p.name.lower() or "seal" in p.name.lower())
    ]
    has_achievement_seals = len(trophy_icon_files) >= 4 and bool(
        re.search(
            r"\b(ACHIEVEMENT_SEALS|get_unlocked_achievement_seals|ACHIEVEMENT_SEAL_INSCRIPTIONS)\b",
            ctx.all_gd_clean,
        )
    )
    has_named_dual_techs = bool(
        re.search(r"\b(BOND_DUAL_TECHS|get_dual_tech_for_pair|DUAL_TECH_LORE)\b", ctx.all_gd_clean)
    )
    has_achievement_seals_and_named_dual_techs = has_achievement_seals and has_named_dual_techs
    if (
        has_epilogue_cgs_and_culinary_buff_system
        and has_character_bonds_and_choices
        and chapter_count >= 5
        and not has_achievement_seals_and_named_dual_techs
    ):
        ctx.warnings.append(
            "HD2D_ACHIEVEMENT_SEALS_OR_DUAL_TECHS_MISSING: full-campaign bond JRPG lacks chronicle achievement seals "
            "(`ACHIEVEMENT_SEALS`/`get_unlocked_achievement_seals` + `icon_trophy_*.png` >= 4) or named bond "
            "dual-strike combo techs (`BOND_DUAL_TECHS`/`get_dual_tech_for_pair`) "
            "(HD2D-ACHIEVEMENT-SEALS-DUAL-TECHS-01)."
        )

    # 65. HD2D-BOND-CGS-CRAFTING-01 (v8.28 — Companion Bond Memory CGs & Waterside Fishing / Herb-Alchemy Loop)
    bond_cg_files = (
        [p for p in assets_dir.rglob("cg_bond_*.png") if p.is_file() and ".godot" not in p.parts]
        if assets_dir.is_dir()
        else []
    )
    fish_herb_icon_files = [
        p for p in icon_png_files if ("fish" in p.name.lower() or "herb" in p.name.lower())
    ]
    has_bond_cgs = len(bond_cg_files) >= 4 and bool(
        re.search(
            r"\b(BOND_CG_CATALOG|get_all_bond_cgs|get_bond_cg_for_hero|BOND_MEMORY_CHRONICLES)\b",
            ctx.all_gd_clean,
        )
    )
    has_fishing_alchemy = len(fish_herb_icon_files) >= 4 and bool(
        re.search(r"\b(SPIRIT_FISH_CATALOG|catch_spirit_fish)\b", ctx.all_gd_clean)
        and re.search(r"\b(ALCHEMY_ELIXIR_CATALOG|brew_alchemy_elixir)\b", ctx.all_gd_clean)
    )
    has_bond_cgs_and_fishing_alchemy_loop = has_bond_cgs and has_fishing_alchemy
    if (
        has_achievement_seals_and_named_dual_techs
        and has_epilogue_cgs_and_culinary_buff_system
        and chapter_count >= 5
        and not has_bond_cgs_and_fishing_alchemy_loop
    ):
        ctx.warnings.append(
            "HD2D_BOND_CGS_OR_CRAFTING_LOOP_MISSING: anthology bond JRPG lacks companion bond memory CGs "
            "(`cg_bond_*.png` >= 4 + `BOND_CG_CATALOG`/`get_bond_cg_for_hero`) or waterside fishing & herb-alchemy "
            "crafting loop (`catch_spirit_fish` + `brew_alchemy_elixir` + `icon_fish_*`/`icon_herb_*` >= 4) "
            "(HD2D-BOND-CGS-CRAFTING-01)."
        )

    # 66. HD2D-BOSS-AWAKENING-REMATCH-01 (v8.29 — Boss Phase-2 Awakening Splash Cut-Ins & Chronicle Rematch Mirror)
    boss_p2_cg_files = (
        [p for p in assets_dir.rglob("cg_boss_p2_*.png") if p.is_file() and ".godot" not in p.parts]
        if assets_dir.is_dir()
        else []
    )
    has_boss_awakening_cutin = len(boss_p2_cg_files) >= 4 and bool(
        re.search(
            r"\b(BOSS_PHASE2_SPLASH_CATALOG|get_boss_phase2_splash|_show_boss_phase2_awakening_cutin|preview_boss_phase2_awakening)\b",
            ctx.all_gd_clean,
        )
    )
    has_rematch_mirror = bool(
        re.search(
            r"\b(BOSS_REMATCH_TRIALS|get_all_boss_rematch_trials|record_boss_rematch_victory|BOSS_REMATCH_CHRONICLES)\b",
            ctx.all_gd_clean,
        )
        and re.search(r"\bboss_rematch_records\b", ctx.all_gd_clean)
    )
    has_boss_awakening_cutin_and_rematch_mirror = has_boss_awakening_cutin and has_rematch_mirror
    if (
        has_bond_cgs_and_fishing_alchemy_loop
        and has_rpg_item_icons_and_boss_phase2_morph
        and chapter_count >= 5
        and not has_boss_awakening_cutin_and_rematch_mirror
    ):
        ctx.warnings.append(
            "HD2D_BOSS_AWAKENING_OR_REMATCH_MISSING: endgame boss-morph JRPG lacks Phase-2 awakening splash cut-in CGs "
            "(`cg_boss_p2_*.png` >= 4 + `BOSS_PHASE2_SPLASH_CATALOG`/`_show_boss_phase2_awakening_cutin`) or chronicle "
            "boss-rematch mirror trials (`BOSS_REMATCH_TRIALS` + `boss_rematch_records`) "
            "(HD2D-BOSS-AWAKENING-REMATCH-01)."
        )

    # Theme-agnostic generic secondary gameplay loops (v8.43.0 — obeys AGENTS.md Zero Theme Lock-In):
    # Any non-folklore JRPG (sci-fi, western fantasy, steampunk, etc.) can declare closed secondary
    # gameplay loops via `SECONDARY_GAMEPLAY_LOOPS` + `register_secondary_loop` (>= 6 catalog/action/state
    # entries + >= 6 icons & >= 4 CGs) instead of Chinese-folklore-specific identifiers.
    generic_loop_entries = re.findall(
        r'["\']catalog["\']\s*:\s*["\'][A-Z0-9_]+["\'][\s\S]{0,160}?["\']action["\']\s*:\s*["\'][a-z0-9_]+["\'][\s\S]{0,160}?["\']state["\']\s*:\s*["\'][a-z0-9_]+["\']',
        ctx.all_gd_clean,
    )
    all_cg_pngs = (
        [p for p in assets_dir.rglob("cg_*.png") if p.is_file() and ".godot" not in p.parts]
        if assets_dir.is_dir()
        else []
    )
    has_generic_secondary_loop_suite = (
        bool(re.search(r"\bSECONDARY_GAMEPLAY_LOOPS\b", ctx.all_gd_clean))
        and len(generic_loop_entries) >= 6
        and len(icon_png_files) >= 6
        and len(all_cg_pngs) >= 4
    )

    # 67. HD2D-CURIO-APPRAISAL-TEA-CEREMONY-01 (v8.30 — Antique Curio Appraisal & Tea-Ceremony Spirit Resonance / Generic Secondary Loop Pair 1)
    tea_icon_files = [p for p in icon_png_files if "tea" in p.name.lower()]
    curio_icon_files = [
        p for p in icon_png_files if ("curio" in p.name.lower() or "mask" in p.name.lower())
    ]
    has_curio_appraisal = len(curio_icon_files) >= 4 and bool(
        re.search(r"\b(APPRAISABLE_CURIO_CATALOG|appraise_curio|appraised_curios)\b", ctx.all_gd_clean)
    )
    has_tea_ceremony = len(tea_icon_files) >= 4 and bool(
        re.search(r"\b(TEA_CEREMONY_CATALOG|steep_tea_ceremony)\b", ctx.all_gd_clean)
        and re.search(r"\bactive_tea_resonance\b", ctx.all_gd_clean)
    )
    has_curio_appraisal_and_tea_ceremony_system = (has_curio_appraisal and has_tea_ceremony) or has_generic_secondary_loop_suite
    if (
        has_boss_awakening_cutin_and_rematch_mirror
        and has_bond_cgs_and_fishing_alchemy_loop
        and chapter_count >= 5
        and not has_curio_appraisal_and_tea_ceremony_system
    ):
        ctx.warnings.append(
            "HD2D_CURIO_APPRAISAL_OR_TEA_CEREMONY_MISSING: scholar-anthology JRPG lacks antique curio appraisal "
            "(`APPRAISABLE_CURIO_CATALOG`/`appraise_curio` + `icon_curio_*`/`icon_mask_*` >= 4) or tea-ceremony "
            "spirit resonance buffs (`TEA_CEREMONY_CATALOG`/`steep_tea_ceremony` + `active_tea_resonance` + `icon_tea_*` >= 4) "
            "(or declare theme-agnostic `SECONDARY_GAMEPLAY_LOOPS`) (HD2D-CURIO-APPRAISAL-TEA-CEREMONY-01)."
        )

    # 68. HD2D-STARCHART-EXPEDITION-01 (v8.31 — Celestial Star-Chart Divination & Secret Grotto Expeditions / Generic Secondary Loop Pair 2)
    star_icon_files = [
        p
        for p in icon_png_files
        if ("star" in p.name.lower() or "compass" in p.name.lower() or "crystal" in p.name.lower())
    ]
    grotto_cg_files = (
        [p for p in assets_dir.rglob("cg_grotto_*.png") if p.is_file() and ".godot" not in p.parts]
        if assets_dir.is_dir()
        else []
    )
    has_celestial_divination = len(star_icon_files) >= 4 and bool(
        re.search(r"\b(STAR_CHART_DIVINATIONS|divine_star_chart)\b", ctx.all_gd_clean)
        and re.search(r"\bactive_star_omen\b", ctx.all_gd_clean)
    )
    has_expedition_realms = len(grotto_cg_files) >= 4 and bool(
        re.search(
            r"\b(SECRET_GROTTO_EXPEDITIONS|dispatch_grotto_expedition|completed_grotto_expeditions)\b",
            ctx.all_gd_clean,
        )
    )
    has_celestial_divination_and_expedition_realms = (has_celestial_divination and has_expedition_realms) or has_generic_secondary_loop_suite
    if (
        has_curio_appraisal_and_tea_ceremony_system
        and has_boss_awakening_cutin_and_rematch_mirror
        and chapter_count >= 5
        and not has_celestial_divination_and_expedition_realms
    ):
        ctx.warnings.append(
            "HD2D_STARCHART_OR_EXPEDITION_MISSING: celestial-observatory JRPG lacks star-chart omen divination "
            "(`STAR_CHART_DIVINATIONS`/`divine_star_chart` + `active_star_omen` + `icon_star_*` >= 4) or secret "
            "grotto expedition realms (`SECRET_GROTTO_EXPEDITIONS`/`dispatch_grotto_expedition` + `cg_grotto_*.png` >= 4) "
            "(or declare theme-agnostic `SECONDARY_GAMEPLAY_LOOPS`) (HD2D-STARCHART-EXPEDITION-01)."
        )

    # 69. HD2D-WOODBLOCK-RIDDLE-01 (v8.32 — Woodblock Book-Printing Folios & Lantern Riddle Poetry Society / Generic Secondary Loop Pair 3)
    woodblock_cg_files = (
        [p for p in assets_dir.rglob("cg_woodblock_*.png") if p.is_file() and ".godot" not in p.parts]
        if assets_dir.is_dir()
        else []
    )
    book_riddle_icon_files = [
        p
        for p in icon_png_files
        if ("book" in p.name.lower() or "riddle" in p.name.lower() or "brush" in p.name.lower())
    ]
    has_woodblock_printing = len(woodblock_cg_files) >= 4 and bool(
        re.search(
            r"\b(WOODBLOCK_FOLIO_CATALOG|print_woodblock_folio|printed_woodblock_folios)\b",
            ctx.all_gd_clean,
        )
        and re.search(r"\bactive_literary_inspiration\b", ctx.all_gd_clean)
    )
    has_lantern_riddles = len(book_riddle_icon_files) >= 4 and bool(
        re.search(
            r"\b(LANTERN_RIDDLE_CATALOG|solve_lantern_riddle|solved_lantern_riddles)\b",
            ctx.all_gd_clean,
        )
    )
    has_woodblock_folio_and_lantern_riddle_system = (has_woodblock_printing and has_lantern_riddles) or has_generic_secondary_loop_suite
    if (
        has_celestial_divination_and_expedition_realms
        and has_curio_appraisal_and_tea_ceremony_system
        and chapter_count >= 5
        and not has_woodblock_folio_and_lantern_riddle_system
    ):
        ctx.warnings.append(
            "HD2D_WOODBLOCK_OR_RIDDLE_MISSING: literary-chronicle JRPG lacks woodblock book-printing folios "
            "(`WOODBLOCK_FOLIO_CATALOG`/`print_woodblock_folio` + `active_literary_inspiration` + `cg_woodblock_*.png` >= 4) "
            "or lantern riddle poetry society (`LANTERN_RIDDLE_CATALOG`/`solve_lantern_riddle` + `icon_book_*`/`icon_riddle_*` >= 4) "
            "(or declare theme-agnostic `SECONDARY_GAMEPLAY_LOOPS`) (HD2D-WOODBLOCK-RIDDLE-01)."
        )

    # 70. HD2D-HOMESTEAD-KEEPSAKE-01 (v8.33 — Spirit Homestead Gardening, Silk Weaving & Companion Keepsake Gifts / Generic Secondary Loop Pair 4)
    homestead_cg_files = (
        [p for p in assets_dir.rglob("cg_homestead_*.png") if p.is_file() and ".godot" not in p.parts]
        if assets_dir.is_dir()
        else []
    )
    homestead_icon_files = [
        p
        for p in icon_png_files
        if ("seed" in p.name.lower() or "silk" in p.name.lower() or "keepsake" in p.name.lower())
    ]
    has_spirit_homestead = len(homestead_cg_files) >= 4 and bool(
        re.search(
            r"\b(SPIRIT_HOMESTEAD_CROPS|harvest_spirit_garden|harvested_homestead_crops)\b",
            ctx.all_gd_clean,
        )
        and re.search(r"\bactive_homestead_blessing\b", ctx.all_gd_clean)
    )
    has_companion_keepsakes = len(homestead_icon_files) >= 4 and bool(
        re.search(
            r"\b(COMPANION_KEEPSAKE_CATALOG|gift_companion_keepsake|gifted_companion_keepsakes)\b",
            ctx.all_gd_clean,
        )
    )
    has_spirit_homestead_and_companion_keepsakes = (has_spirit_homestead and has_companion_keepsakes) or has_generic_secondary_loop_suite
    if (
        has_woodblock_folio_and_lantern_riddle_system
        and has_celestial_divination_and_expedition_realms
        and chapter_count >= 5
        and not has_spirit_homestead_and_companion_keepsakes
    ):
        ctx.warnings.append(
            "HD2D_HOMESTEAD_OR_KEEPSAKE_MISSING: pastoral-chronicle JRPG lacks spirit homestead gardening & silk-weaving "
            "(`SPIRIT_HOMESTEAD_CROPS`/`harvest_spirit_garden` + `active_homestead_blessing` + `cg_homestead_*.png` >= 4) "
            "or companion keepsake gift exchange (`COMPANION_KEEPSAKE_CATALOG`/`gift_companion_keepsake` + "
            "`icon_seed_*`/`icon_silk_*`/`icon_keepsake_*` >= 4) (or declare theme-agnostic `SECONDARY_GAMEPLAY_LOOPS`) (HD2D-HOMESTEAD-KEEPSAKE-01)."
        )

    # 71. HD2D-CARAVAN-MOUNT-FORMATION-01 (v8.34 — Caravan Trade Routes, Sacred Spirit Mounts & Tactical Battle Formations / Generic Secondary Loop Pair 5)
    caravan_cg_files = (
        [p for p in assets_dir.rglob("cg_caravan_*.png") if p.is_file() and ".godot" not in p.parts]
        if assets_dir.is_dir()
        else []
    )
    caravan_icon_files = [
        p
        for p in icon_png_files
        if ("mount" in p.name.lower() or "trade" in p.name.lower() or "formation" in p.name.lower())
    ]
    has_caravan_trade = len(caravan_cg_files) >= 4 and bool(
        re.search(
            r"\b(CARAVAN_TRADE_ROUTES|dispatch_caravan_trade|completed_caravan_trades)\b",
            ctx.all_gd_clean,
        )
    )
    has_tactical_formations = len(caravan_icon_files) >= 4 and bool(
        re.search(
            r"\b(TACTICAL_FORMATION_CATALOG|set_tactical_formation|active_tactical_formation)\b",
            ctx.all_gd_clean,
        )
        and re.search(
            r"\b(SACRED_MOUNT_CATALOG|equip_sacred_mount|active_sacred_mount)\b",
            ctx.all_gd_clean,
        )
    )
    has_caravan_trade_and_tactical_formations = (has_caravan_trade and has_tactical_formations) or has_generic_secondary_loop_suite
    if (
        has_spirit_homestead_and_companion_keepsakes
        and has_woodblock_folio_and_lantern_riddle_system
        and chapter_count >= 5
        and not has_caravan_trade_and_tactical_formations
    ):
        ctx.warnings.append(
            "HD2D_CARAVAN_OR_FORMATION_MISSING: grand-continent JRPG lacks caravan trade contracts "
            "(`CARAVAN_TRADE_ROUTES`/`dispatch_caravan_trade` + `cg_caravan_*.png` >= 4) or sacred mounts & "
            "tactical battle formations (`SACRED_MOUNT_CATALOG`/`equip_sacred_mount` + "
            "`TACTICAL_FORMATION_CATALOG`/`set_tactical_formation` + `icon_mount_*`/`icon_trade_*`/`icon_formation_*` >= 4) "
            "(or declare theme-agnostic `SECONDARY_GAMEPLAY_LOOPS`) (HD2D-CARAVAN-MOUNT-FORMATION-01)."
        )

    # 72. HD2D-SHADOW-PUPPET-OPERA-01 (v8.35 — Shadow-Puppet Theatre Plays & Classical Opera Role Masteries / Generic Secondary Loop Pair 6)
    puppet_cg_files = (
        [p for p in assets_dir.rglob("cg_puppet_*.png") if p.is_file() and ".godot" not in p.parts]
        if assets_dir.is_dir()
        else []
    )
    opera_icon_files = [
        p
        for p in icon_png_files
        if ("puppet" in p.name.lower() or "opera" in p.name.lower() or "crest" in p.name.lower())
    ]
    has_shadow_puppet_plays = len(puppet_cg_files) >= 4 and bool(
        re.search(
            r"\b(SHADOW_PUPPET_REPERTOIRE|stage_shadow_play|staged_shadow_plays)\b",
            ctx.all_gd_clean,
        )
    )
    has_opera_repertoire = len(opera_icon_files) >= 4 and bool(
        re.search(
            r"\b(OPERA_ROLE_MASTERIES|master_opera_role|mastered_opera_roles)\b",
            ctx.all_gd_clean,
        )
        and re.search(r"\bactive_opera_stance\b", ctx.all_gd_clean)
    )
    has_shadow_puppet_theatre_and_opera_repertoire = (has_shadow_puppet_plays and has_opera_repertoire) or has_generic_secondary_loop_suite
    if (
        has_caravan_trade_and_tactical_formations
        and has_spirit_homestead_and_companion_keepsakes
        and chapter_count >= 5
        and not has_shadow_puppet_theatre_and_opera_repertoire
    ):
        ctx.warnings.append(
            "HD2D_PUPPET_OR_OPERA_MISSING: theatrical-chronicle JRPG lacks shadow-puppet theatre plays "
            "(`SHADOW_PUPPET_REPERTOIRE`/`stage_shadow_play` + `cg_puppet_*.png` >= 4) or classical opera "
            "role masteries (`OPERA_ROLE_MASTERIES`/`master_opera_role` + `active_opera_stance` + "
            "`icon_puppet_*`/`icon_opera_*`/`icon_crest_*` >= 4) (or declare theme-agnostic `SECONDARY_GAMEPLAY_LOOPS`) (HD2D-SHADOW-PUPPET-OPERA-01)."
        )

    # 73. HD2D-WEB-PCK-BUDGET-01: Mobile-Safe WebGL2 PCK Budget & Import Hygiene
    web_pck_path = ctx.project_root / "dist" / "web" / "index.pck"
    packs_dir = ctx.project_root / "dist" / "web" / "packs"
    packs_manifest_path = packs_dir / "packs_manifest.json"
    has_split_packs_manifest = packs_manifest_path.is_file()
    imported_dir = ctx.godot_dir / ".godot" / "imported"
    orphaned_fontdata: List[str] = []
    if imported_dir.is_dir():
        fontdata_files = sorted(imported_dir.glob("*.fontdata"))
        if fontdata_files:
            referenced_import_paths = set()
            for imp_file in ctx.godot_dir.rglob("*.import"):
                if ".godot" in imp_file.parts:
                    continue
                try:
                    imp_txt = imp_file.read_text(encoding="utf-8", errors="ignore")
                    for m_ref in re.findall(r'res://\.godot/imported/([^\s"\']+)', imp_txt):
                        referenced_import_paths.add(m_ref)
                except OSError:
                    continue
            for fd in fontdata_files:
                if fd.name not in referenced_import_paths:
                    orphaned_fontdata.append(fd.name)
    has_mobile_safe_web_pck_budget = True
    web_pck_budget_bytes = (90 * 1024 * 1024) if has_split_packs_manifest else (220 * 1024 * 1024)  # 90 MiB Core when split, 220 MiB monolithic cap
    if web_pck_path.is_file():
        pck_size = web_pck_path.stat().st_size
        if pck_size > web_pck_budget_bytes:
            has_mobile_safe_web_pck_budget = False
            pck_mb = pck_size / (1024 * 1024)
            lim_mb = web_pck_budget_bytes / (1024 * 1024)
            (ctx.issues if (ctx.enforce_strict or ctx.enforce_commercial) else ctx.warnings).append(
                f"HD2D_WEB_PCK_OVERSIZED: dist/web/index.pck is {pck_mb:.1f} MiB (> {lim_mb:.1f} MiB mobile-safe budget); "
                "enable WebP GST2 texture packing, Ogg Vorbis audio transcoding, and modular per-chapter `.pck` streaming in `godot_headless_builder.py` "
                "to prevent Mobile WebKit Jetsam OOM / post-load black screens (HD2D-WEB-PCK-BUDGET-01)."
            )
    if orphaned_fontdata:
        has_mobile_safe_web_pck_budget = False
        (ctx.issues if (ctx.enforce_strict or ctx.enforce_commercial) else ctx.warnings).append(
            "HD2D_ORPHANED_FONTDATA_CACHE: detected unreferenced `.fontdata` cache(s) in `.godot/imported/` ("
            + ", ".join(orphaned_fontdata[:4])
            + "); prune orphaned font caches so WebGL2 `.pck` does not pack duplicate CJK fonts (HD2D-WEB-PCK-BUDGET-01)."
        )

    # 74. HD2D-CHAPTER-PACK-STREAM-01: On-Demand Per-Chapter `.pck` Streaming & Light Title Boot
    eager_title_3d_mount = bool(
        re.search(
            r"func\s+_show_title_screen\s*\([^)]*\)\s*(?:->\s*\w+\s*)?:[\s\S]{0,900}?_mount_scene_now\s*\(\s*[\"']overworld[\"']\s*\)",
            ctx.all_gd_clean,
        )
    )
    has_pack_streamer_api = bool(
        re.search(r"\b(ensure_packs_loaded|load_resource_pack)\b", ctx.all_gd_clean)
    )
    sub_pck_files = sorted(packs_dir.glob("*.pck")) if packs_dir.is_dir() else []
    has_on_demand_chapter_pack_streaming = True
    if eager_title_3d_mount:
        has_on_demand_chapter_pack_streaming = False
        (ctx.issues if (ctx.enforce_strict or ctx.enforce_commercial) else ctx.warnings).append(
            "HD2D_TITLE_EAGER_3D_MOUNT: `_show_title_screen()` synchronously mounts 3D `overworld` behind the 2D title backdrop; "
            "keep Title Screen 3D-free to avoid Frame-0 mobile GPU stalls / black screens (HD2D-CHAPTER-PACK-STREAM-01)."
        )
    if chapter_count >= 5 and web_pck_path.is_file():
        if not (has_pack_streamer_api and has_split_packs_manifest and len(sub_pck_files) >= 5):
            has_on_demand_chapter_pack_streaming = False
            (ctx.issues if (ctx.enforce_strict or ctx.enforce_commercial) else ctx.warnings).append(
                f"HD2D_CHAPTER_PACK_STREAM_MISSING: multi-chapter WebGL2 build ({chapter_count} chapters) lacks on-demand per-chapter `.pck` streaming "
                f"(api={has_pack_streamer_api}, manifest={has_split_packs_manifest}, sub_packs={len(sub_pck_files)}<5); "
                "split chapter assets via `godot_headless_builder.py --pack-plan` and mount via `HD2DSceneHelpers.ensure_packs_loaded()` (HD2D-CHAPTER-PACK-STREAM-01)."
            )

    # 75. HD2D-STREAM-PREFETCH-01: Resilient Pack Streaming (No Short Fixed Total Timeout) & Silent Background Prefetch
    has_fixed_pack_http_timeout = bool(
        has_pack_streamer_api
        and re.search(
            r"\breq\.timeout\s*=\s*(?:[1-9](?:\.\d+)?|[1-5]\d(?:\.\d+)?|60(?:\.0+)?)\b",
            ctx.all_gd_clean,
        )
    )
    has_background_pack_prefetch = bool(
        re.search(r"\bprefetch_packs_in_background\b", ctx.all_gd_clean)
    )
    has_resilient_pack_prefetch = True
    if has_fixed_pack_http_timeout:
        has_resilient_pack_prefetch = False
        (ctx.issues if (ctx.enforce_strict or ctx.enforce_commercial) else ctx.warnings).append(
            "HD2D_PACK_STREAM_FIXED_TIMEOUT: pack streaming sets a short fixed total-duration `req.timeout` (1..60s), "
            "which aborts active multi-MB `.pck` downloads on slow networks; set `req.timeout = 0.0` with an idle byte-progress "
            "stall watchdog instead (HD2D-STREAM-PREFETCH-01)."
        )
    if chapter_count >= 5 and web_pck_path.is_file() and has_pack_streamer_api and not has_background_pack_prefetch:
        has_resilient_pack_prefetch = False
        (ctx.issues if (ctx.enforce_strict or ctx.enforce_commercial) else ctx.warnings).append(
            "HD2D_PACK_PREFETCH_MISSING: split-pack WebGL2 build lacks silent background prefetch "
            "(`HD2DSceneHelpers.prefetch_packs_in_background`) for adjacent zones/chapters, causing repeated blocking "
            "download modals during normal progression (HD2D-STREAM-PREFETCH-01)."
        )

    ctx.metrics.update(
        {
            "has_break_and_boost": has_break_boost,
            "has_surface_footsteps": has_footsteps,
            "missing_docs": missing_docs,
            "has_save_load": has_save_load,
            "has_gamepad": has_gamepad,
            "has_adaptive_bgm": has_adaptive_bgm,
            "has_3d_combat_juice": has_3d_combat_juice,
            "has_title_flow": has_title_flow,
            "unsafe_export_io_detected": bad_export_io,
            "has_bundled_cjk_font": has_bundled_cjk_font,
            "has_story_arc": has_story_arc,
            "has_character_portraits": has_character_portraits,
            "portrait_assets_count": len(ctx.portrait_files),
            "has_bridge_surface_parity": has_bridge_surface_parity,
            "has_shader_combat_vfx": has_shader_combat_vfx,
            "vfx_shader_count": len(vfx_shader_files),
            "has_sdf_particle_shader": has_sdf_particle_shader,
            "has_layered_hurt_particles": has_layered_hurt_particles,
            "raw_cube_ambient_particles": raw_cube_ambient_particles,
            "min_ui_font_size": min_ui_font_size,
            "small_font_locations": small_font_locations,
            "emoji_glyph_locations": emoji_glyph_locations,
            "dev_cheat_hud_locations": dev_cheat_hud_locations,
            "battle_brick_floor_files": battle_brick_floor_files,
            "chapter_count": chapter_count,
            "has_exp_level_curve": has_exp_level_curve,
            "has_equipment_and_shop": has_equipment_and_shop,
            "has_roaming_and_chest_loop": has_roaming_and_chest_loop,
            "has_sidequests_and_compendium": has_sidequests_and_compendium,
            "has_playtime_multisave": has_playtime_multisave,
            "has_battle_speed_qol": has_battle_speed_qol,
            "tower_floor_count": tower_floor_count,
            "estimated_campaign_hours": estimated_campaign_hours,
            "has_magic_circle_vfx": has_magic_circle_vfx,
            "has_ultimate_cutin": has_ultimate_cutin,
            "has_character_bonds_and_choices": has_character_bonds_and_choices,
            "has_transition_resource_cache": has_transition_resource_cache,
            "has_seamless_battle_transition": has_seamless_battle_transition,
            "has_rich_tactical_battle_hud": has_rich_tactical_battle_hud,
            "has_bust_sprite_palette_parity": has_bust_sprite_palette_parity,
            "has_forward_dash_attack_choreo": has_forward_dash_attack_choreo,
            "has_weapon_and_projectile_vfx": has_weapon_and_projectile_vfx,
            "has_suspended_battle_signal_guard": has_suspended_battle_signal_guard,
            "has_directional_follower_alignment": has_directional_follower_alignment,
            "has_tactical_rpg_stat_and_command_depth": has_tactical_rpg_stat_and_command_depth,
            "has_prebaked_audio_treasury_and_jukebox": has_prebaked_audio_treasury_and_jukebox,
            "has_rpg_item_icons_and_boss_phase2_morph": has_rpg_item_icons_and_boss_phase2_morph,
            "has_interactive_world_map_and_continent": has_interactive_world_map_and_continent,
            "has_live_exploration_minimap_radar": has_live_exploration_minimap_radar,
            "has_illustrated_story_cg_and_lore_gallery": has_illustrated_story_cg_and_lore_gallery,
            "has_regional_bgm_and_endgame_overlords": has_regional_bgm_and_endgame_overlords,
            "has_weapon_glb_arsenal_manifest": has_weapon_glb_arsenal_manifest,
            "has_epilogue_cgs_and_culinary_buff_system": has_epilogue_cgs_and_culinary_buff_system,
            "has_achievement_seals_and_named_dual_techs": has_achievement_seals_and_named_dual_techs,
            "has_bond_cgs_and_fishing_alchemy_loop": has_bond_cgs_and_fishing_alchemy_loop,
            "has_boss_awakening_cutin_and_rematch_mirror": has_boss_awakening_cutin_and_rematch_mirror,
            "has_curio_appraisal_and_tea_ceremony_system": has_curio_appraisal_and_tea_ceremony_system,
            "has_celestial_divination_and_expedition_realms": has_celestial_divination_and_expedition_realms,
            "has_woodblock_folio_and_lantern_riddle_system": has_woodblock_folio_and_lantern_riddle_system,
            "has_spirit_homestead_and_companion_keepsakes": has_spirit_homestead_and_companion_keepsakes,
            "has_caravan_trade_and_tactical_formations": has_caravan_trade_and_tactical_formations,
            "has_shadow_puppet_theatre_and_opera_repertoire": has_shadow_puppet_theatre_and_opera_repertoire,
            "has_mobile_safe_web_pck_budget": has_mobile_safe_web_pck_budget,
            "has_on_demand_chapter_pack_streaming": has_on_demand_chapter_pack_streaming,
            "has_resilient_pack_prefetch": has_resilient_pack_prefetch,
        }
    )
