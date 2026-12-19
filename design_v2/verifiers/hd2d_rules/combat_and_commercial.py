"""Combat, VFX craft, audio, UI readability & commercial release rules (Rules 5, 6, 8, 9, 10, 11, 14, 18, 21, 25, 33)."""
from __future__ import annotations

import re
from typing import List, Optional

from .context import HD2DAuditContext, strip_gd_comments


def run_combat_and_commercial_rules(ctx: HD2DAuditContext) -> None:
    """Evaluate HD2D-JRPG-01, STEAM-REL-01, HD2D-AUDIO-01, HD2D-JUICE-01, HD2D-EXPORT-IO-01, HD2D-WEB-FONT-01, HD2D-STORY-01, HD2D-TRAVERSAL-01, HD2D-VFX-SHADER-01, HD2D-PARTICLE-CRAFT-01, HD2D-UI-READABILITY-01, HD2D-NO-DEV-CHEAT-HUD-01, HD2D-BATTLE-FLOOR-01."""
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
        }
    )
