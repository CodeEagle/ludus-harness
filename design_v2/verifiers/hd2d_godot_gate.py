#!/usr/bin/env python3
"""
LUDUS-HARNESS v7.2 — Universal Godot 4 HD-2D, Zero-Invisible-Walls & Steam Readiness Gate
(`verifiers/hd2d_godot_gate.py`, Gate ID: `HD2D-GODOT-V72-01`)

Audits plain-text Godot 4 `.godot`, `.tscn`, `.tres`, `.gd`, and `.gdshader` files (ZERO game-specific
hardcoding!) across the universal HD-2D + Zero-Invisible-Walls + Steam commercial laws:
  1. `HD2D-MAT-01`: Nearest-neighbor pixel filtering (`default_texture_filter=0` or `filter_nearest`)
     AND matte environment roughness (`roughness >= 0.92`, banning plastic low-roughness sheen!).
  2. `HD2D-FOLIAGE-01`: Anti-clay-sphere foliage discipline (checks per-file for `.glb` / leaf-card
     foliage without raw `SphereMesh` tree canopies).
  3. `HD2D-CAM-01`: Fixed HD-2D telephoto camera pitch (`-35° <= pitch <= -22°`, FOV `18°..32°`)
     + roof dissolve / behind-wall silhouette occlusion handling.
  4. `HD2D-DOF-01`: Tilt-shift Depth of Field (`dof_blur_near_enabled`, `dof_blur_far_enabled`)
     + dynamic battle camera focus rack / orbit.
  5. `HD2D-JRPG-01`: Break & Boost tactical combat signals (BP boost, weakness reveal, shield break
     shatter/hitstop, multi-surface footsteps, BGM ducking/audio manager).
  6. `STEAM-REL-01`: Long-horizon `docs/` 4-pack (`PROJECT_SPEC.md`, `ASSET_MANIFEST.md`,
     `MILESTONES.md`, `PROGRESS_LOG.md`), save/load persistence, settings, gamepad + keyboard bindings.
  7. `HD2D-TEXEL-01` & `HD2D-ANIM-01` (v6.3): Living SpriteFrames actors without low-res procedural clash.
  8. `HD2D-AUDIO-01` (v6.4): Adaptive BGM system (`AudioStreamGenerator`/`AudioStreamPlayer` with
     mood/scene switching + impact ducking).
  9. `HD2D-JUICE-01` (v6.4): World-space 3D combat feedback (`Label3D` floating damage numbers +
     elemental skill VFX emitters) and diegetic title/continue entry flow.
 10. `HD2D-EXPORT-IO-01` & `HD2D-WEB-FONT-01` (v6.5): Export-safe `ResourceLoader` & bundled CJK font.
 11. `HD2D-8DIR-01`, `HD2D-ATLAS-PACK-01` & `HD2D-POV-01` (v6.8): 8-way locomotion, <=4096px WebGL2
     atlas cap, story arc & portraits.
 12. `HD2D-PBR-01`, `HD2D-ATMO-01` & `HD2D-VFX-SHADER-01` (v7.0–v7.1): Pixel PBR normal/wetness maps,
     volumetric lighting, horizon depth, and shader-driven combat VFX.
 13. `HD2D-ENV-BOUNDARY-01` (v7.2 — Zero Invisible Walls / 严禁空气墙): Per-function ban on ad-hoc
     actor coordinate-projection air-walls (`clampf(p.x/z)` / conditional axis snaps outside `Camera3D`),
     requiring physics-first `CharacterBody3D.move_and_slide()` + `StaticBody3D` / `-col` world barriers.
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


def audit_hd2d_godot_project(
    project_root: Path,
    enforce_strict: bool = False,
    enforce_commercial: bool = False,
) -> Dict[str, Any]:
    godot_dir = project_root / "godot_project" if (project_root / "godot_project" / "project.godot").is_file() else project_root
    proj_file = godot_dir / "project.godot"

    issues: List[str] = []
    warnings: List[str] = []

    if not proj_file.is_file():
        return {
            "hd2d_godot_ok": False,
            "godot_dir": str(godot_dir),
            "issues": [f"MISSING_PROJECT_GODOT: {proj_file} not found."],
            "warnings": [],
        }

    proj_txt = proj_file.read_text(encoding="utf-8", errors="ignore")
    gd_files: List[tuple[Path, str]] = []
    gd_texts: List[str] = []
    tres_texts: List[str] = []
    shader_texts: List[str] = []

    for p in sorted(godot_dir.rglob("*")):
        if not p.is_file() or ".godot" in p.parts:
            continue
        suf = p.suffix.lower()
        if suf == ".gd":
            txt = p.read_text(encoding="utf-8", errors="ignore")
            gd_files.append((p, txt))
            gd_texts.append(txt)
        elif suf in {".tres", ".tscn"}:
            tres_texts.append(p.read_text(encoding="utf-8", errors="ignore"))
        elif suf == ".gdshader":
            shader_texts.append(p.read_text(encoding="utf-8", errors="ignore"))

    all_gd = "\n".join(gd_texts)
    all_tres = "\n".join(tres_texts)
    all_shaders = "\n".join(shader_texts)
    all_code = proj_txt + "\n" + all_gd + "\n" + all_tres + "\n" + all_shaders

    # 1. HD2D-MAT-01a (Sprite/UI crisp nearest) & HD2D-MAT-01b / HD2D-TEX-AA-01 (3D environment mipmaps + anisotropy!)
    has_nearest = bool(
        re.search(r"default_texture_filter\s*=\s*0|filter_nearest|TEXTURE_FILTER_NEAREST|BaseMaterial3D\.TEXTURE_FILTER_(?:NEAREST|LINEAR)_WITH_MIPMAPS_ANISOTROPIC", all_code)
    )
    rough_vals = [float(m.group(1)) for m in re.finditer(r"roughness\s*=\s*([0-9]*\.?[0-9]+)", all_gd + "\n" + all_tres)]
    has_matte_roughness = any(r >= 0.92 for r in rough_vals)
    plastic_roughness = [r for r in rough_vals if 0.05 < r < 0.72]

    # HD2D-MAT-01b: Ban bare TEXTURE_FILTER_NEAREST (without mipmaps+anisotropy) on 3D StandardMaterial3D ground/world
    bare_env_nearest_files: List[str] = []
    for gd_path, gd_src in gd_files:
        is_sprite3d_class = bool(re.search(r"^\s*extends\s+(?:Animated)?Sprite(?:Base)?3D\b", gd_src, re.MULTILINE))
        # Check StandardMaterial3D assignments (excluding Sprite3D / SpriteBase3D which legitimately use bare NEAREST)
        for line in gd_src.splitlines():
            if "BaseMaterial3D.TEXTURE_FILTER_NEAREST" in line and "_WITH_MIPMAPS" not in line:
                # Allow Sprite3D lines (`sp.texture_filter` / `sprite.texture_filter` or bare `texture_filter` on Sprite3D subclasses)
                if re.search(r"(?:\b\w*(?:sprite|actor|billboard|icon)\w*|\bsp\w*)\.texture_filter\b", line, re.IGNORECASE):
                    continue
                if is_sprite3d_class and re.match(r"^\s*(?:self\.)?texture_filter\s*=", line):
                    continue
                bare_env_nearest_files.append(gd_path.name)
                break

    # HD2D-TEX-AA-01: Check 3D environment .import mipmaps, anisotropy, normal_scale floor bug & specular aliasing
    aniso_match = re.search(r"anisotropic_filtering_level\s*=\s*(\d+)", proj_txt)
    has_anisotropic_filtering = bool(aniso_match and int(aniso_match.group(1)) >= 2)
    env_tex_imports_missing_mips: List[str] = []
    for env_dir_rel in (("assets", "textures"), ("assets", "models")):
        env_tex_dir = godot_dir.joinpath(*env_dir_rel)
        if env_tex_dir.is_dir():
            for imp in sorted(env_tex_dir.rglob("*.png.import")):
                if any(part in ("sprites", "portraits", "ui") for part in imp.parts):
                    continue
                imp_txt = imp.read_text(encoding="utf-8", errors="ignore")
                if re.search(r"mipmaps/generate\s*=\s*false", imp_txt):
                    env_tex_imports_missing_mips.append(imp.name)
    has_normal_floor_bug = bool(re.search(r"maxf\s*\(\s*(?:1\.\d+|[2-9]\.\d+)\s*,\s*[\w\.]*normal_scale\s*\)", all_gd))
    has_env_tex_aa = (
        len(bare_env_nearest_files) == 0
        and len(env_tex_imports_missing_mips) == 0
        and has_anisotropic_filtering
        and not has_normal_floor_bug
    )

    if not has_nearest:
        issues.append("HD2D_MAT_MISSING_NEAREST_FILTER: keep crisp `TEXTURE_FILTER_NEAREST` on 2D/Sprite3D characters and `*_WITH_MIPMAPS_ANISOTROPIC` on 3D environments.")
    if bare_env_nearest_files:
        warnings.append(
            f"HD2D_ENV_NEAREST_NO_MIPMAP: bare `TEXTURE_FILTER_NEAREST` without mipmaps+anisotropy found on 3D environment materials in {', '.join(bare_env_nearest_files[:4])}; use `TEXTURE_FILTER_LINEAR_WITH_MIPMAPS_ANISOTROPIC` or `TEXTURE_FILTER_NEAREST_WITH_MIPMAPS_ANISOTROPIC` so oblique ground/roofs never shimmer (HD2D-MAT-01b)."
        )
    if env_tex_imports_missing_mips:
        warnings.append(
            f"HD2D_TEX_MIPMAP_OFF: 3D environment textures have `mipmaps/generate=false` ({', '.join(env_tex_imports_missing_mips[:4])}); enable mipmaps and re-import (HD2D-TEX-AA-01)."
        )
    if not has_anisotropic_filtering:
        warnings.append(
            "HD2D_TEX_NO_ANISOTROPY: set `textures/default_filters/anisotropic_filtering_level=3` in `project.godot` to prevent oblique ground blurring/aliasing (HD2D-TEX-AA-01)."
        )
    if has_normal_floor_bug:
        warnings.append(
            "HD2D_PBR_NORMAL_FLOOR_BUG: detected `maxf(>=1.0, normal_scale)` forcing harsh pixel normal aliasing; cap with `minf(normal_scale, 0.55)` instead (HD2D-TEX-AA-01)."
        )
    if not has_matte_roughness:
        (issues if enforce_strict else warnings).append("HD2D_MAT_MISSING_MATTE_ROUGHNESS: set environment 3D material `roughness >= 0.95` to eliminate cheap plastic sheen.")
    if len(plastic_roughness) >= 3:
        warnings.append(f"HD2D_MAT_PLASTIC_SHEEN_RISK: found {len(plastic_roughness)} low-roughness values ({plastic_roughness[:4]}); keep HD-2D terrain/buildings matte.")

    # 2. HD2D-FOLIAGE-01: Per-file ban on clay-ball SphereMesh trees (strip `#` comments first so doc notes never false-positive!)
    def _strip_gd_comments(code: str) -> str:
        return "\n".join(re.sub(r"#.*$", "", ln) for ln in code.splitlines())

    clay_sphere_tree = any(
        bool(re.search(r"(?<!inside_)(?<!get_)(?:tree|canopy|foliage)[\s\S]{0,160}?SphereMesh", _strip_gd_comments(src), re.IGNORECASE))
        for _, src in gd_files
    )
    glb_count = len(list(godot_dir.rglob("*.glb")))
    if clay_sphere_tree:
        issues.append("HD2D_FOLIAGE_CLAY_SPHERE_BANNED: detected SphereMesh tree canopy; use Blender curved bowl-shaped pixel-leaf alpha-scissor cards (`blender_hd2d_asset_foundry.py`).")

    # 3. HD2D-CAM-01: Fixed pitch (-36..-15 deg) & telephoto FOV (18..34) — supports typed `@export var pitch_degrees: float = -24.0`!
    pitch_matches = [float(m.group(1)) for m in re.finditer(r"pitch_degrees\s*(?::\s*float\s*)?:?=\s*(-?[0-9]+\.?[0-9]*)", all_gd)]
    fov_matches = [float(m.group(1)) for m in re.finditer(r"(?:default_fov|fov)\s*(?::\s*float\s*)?:?=\s*([0-9]+\.?[0-9]*)", all_gd)]
    pitch_ok = bool(pitch_matches) and all(-36.0 <= p <= -15.0 for p in pitch_matches)
    fov_ok = bool(fov_matches) and any(18.0 <= f <= 34.0 for f in fov_matches)
    has_roof_or_rim = bool(re.search(r"(roof_dissolve|dissolve|occluded_silhouette|silhouette_rim|fade_roof|Roof)", all_code, re.IGNORECASE))

    if not pitch_ok:
        (issues if enforce_strict else warnings).append(
            f"HD2D_CAM_PITCH_OUT_OF_RANGE: detected pitch_degrees={pitch_matches}; lock HD-2D camera pitch within [-35, -15] deg so 2D sprites never flatten."
        )
    if not fov_ok:
        warnings.append(f"HD2D_CAM_FOV_NOT_TELEPHOTO: detected fov={fov_matches}; recommend telephoto diorama FOV in [20, 30] deg.")
    if not has_roof_or_rim:
        (issues if enforce_strict else warnings).append("HD2D_CAM_MISSING_OCCLUSION_HANDLING: implement smooth roof dissolve (`0.45s`) and/or behind-wall warm golden silhouette rim.")

    # 4. HD2D-DOF-01: Tilt-shift Bokeh DoF + Battle focus rack / orbit
    has_dof = bool(re.search(r"dof_blur_near_enabled\s*=\s*true", all_code) and re.search(r"dof_blur_far_enabled\s*=\s*true", all_code))
    has_focus_rack = bool(re.search(r"(focal_override|focus_rack|rack_focus|orbit_camera|dof_blur_far_distance)", all_code, re.IGNORECASE))
    if not has_dof:
        (issues if enforce_strict else warnings).append("HD2D_DOF_MISSING_TILT_SHIFT: enable both `dof_blur_near_enabled` and `dof_blur_far_enabled` on CameraAttributesPractical.")
    if not has_focus_rack:
        warnings.append("HD2D_DOF_MISSING_BATTLE_FOCUS_RACK: add dynamic battle focus rack / camera orbit between caster and distant Boss.")

    # 5. HD2D-JRPG-01: Break & Boost combat + multi-surface footsteps + audio ducking
    has_break_boost = bool(
        re.search(r"\b(boost_level|bp|boost_points)\b", all_gd, re.IGNORECASE)
        and re.search(r"\b(shield|break_state|is_broken|trigger_break)\b", all_gd, re.IGNORECASE)
        and re.search(r"\b(weakness|revealed_weaknesses)\b", all_gd, re.IGNORECASE)
    )
    has_footsteps = bool(re.search(r"(footstep|surface_type|stone.*wood.*grass)", all_gd, re.IGNORECASE))
    if not has_break_boost:
        (issues if enforce_strict else warnings).append("HD2D_JRPG_MISSING_BREAK_BOOST: implement Octopath-style BP Boost + Shield Break + Weakness Reveal system.")
    if not has_footsteps:
        warnings.append("HD2D_JRPG_MISSING_SURFACE_FOOTSTEPS: add surface-differentiated footsteps (stone/wood/grass/water).")

    # 6. STEAM-REL-01: Persistent docs/ 4-pack + Save/Load + Settings + Gamepad/Keyboard
    req_docs = ["PROJECT_SPEC.md", "ASSET_MANIFEST.md", "MILESTONES.md", "PROGRESS_LOG.md"]
    missing_docs = [d for d in req_docs if not (project_root / "docs" / d).is_file()]
    has_save_load = bool(re.search(r"(FileAccess|save_game|load_game|user://)", all_gd))
    has_gamepad = bool(re.search(r"(InputEventJoypad|joy_button|joy_axis)", proj_txt + "\n" + all_gd))
    if missing_docs:
        (issues if enforce_strict else warnings).append(f"STEAM_DOCS_MISSING: missing persistent memory docs in docs/: {missing_docs}.")
    if not has_save_load:
        warnings.append("STEAM_MISSING_SAVE_PERSISTENCE: add `user://` save/load slot persistence.")
    if not has_gamepad:
        warnings.append("STEAM_MISSING_GAMEPAD_BINDINGS: add Joypad input bindings alongside keyboard for Steam Deck/controller verification.")

    # 7. HD2D-TEXEL-01 & HD2D-ANIM-01 (v6.3): Anti-placeholder procedural character texel clash & living SpriteFrames
    has_animated_actors = bool(re.search(r"(AnimatedSprite3D|SpriteFrames|Skeleton2D)", all_gd + "\n" + all_tres))
    has_proc_block_actor = bool(
        re.search(
            r"func\s+_?make_(?:villager|npc|enemy|character|hero)[a-z0-9_]*[\s\S]{0,420}?Image\.create\(\s*(?:16|24|32|48|64)\s*,\s*(?:16|24|32|48|64)",
            all_gd,
            re.IGNORECASE,
        )
    )
    if has_proc_block_actor:
        (issues if enforce_strict else warnings).append(
            "HD2D_TEXEL_CLASH_PROCEDURAL_ACTOR: detected low-res procedural Image.create(<=64px) character/NPC/enemy builder; "
            "use matching-density sliced pixel sheets (`cel_spritesheet_slicer.py` + `hd2d_spriteframes_foundry.py`) so NPCs & enemies match hero texel craft."
        )

    # 8. HD2D-AUDIO-01 (v6.4): Adaptive BGM system (mood/scene switching + impact ducking)
    has_audio_engine = bool(re.search(r"\b(AudioStreamGenerator|AudioStreamPlayer(?:2D|3D)?)\b", all_code))
    has_bgm_switching = bool(
        re.search(r"\b(set_mood|crossfade|crossfade_bgm|switch_bgm|play_bgm|bgm_mood|bgm)\b", all_gd, re.IGNORECASE)
    )
    has_bgm_ducking = bool(
        re.search(r"(duck_bgm|duck_music|bgm_duck|audio_duck|\bduck(?:ing|_volume|_gain)?\b)", all_gd, re.IGNORECASE)
    )
    has_adaptive_bgm = has_audio_engine and has_bgm_switching and has_bgm_ducking
    if not has_adaptive_bgm:
        (issues if enforce_commercial else warnings).append(
            "HD2D_AUDIO_MISSING_ADAPTIVE_BGM: implement an adaptive BGM system using AudioStreamGenerator or "
            "AudioStreamPlayer with mood/scene switching (set_mood/crossfade/bgm) and impact ducking (duck)."
        )

    # 9. HD2D-JUICE-01 (v6.4): World-space 3D combat feedback & diegetic title/continue entry
    has_label3d_damage = bool(
        re.search(r"\bLabel3D\b", all_gd + "\n" + all_tres)
        and re.search(
            r"(damage|dmg|floating_?num|damage_?num|damage_?pop|hit_?pop|combat_?text|pop_?num|spawn_?damage|show_?damage|crit)",
            all_gd,
            re.IGNORECASE,
        )
    )
    has_skill_vfx_emitters = bool(
        re.search(r"\b(GPUParticles3D|CPUParticles3D|ParticleProcessMaterial)\b", all_gd + "\n" + all_tres)
        or re.search(
            r"(elemental_?vfx|skill_?vfx|spell_?vfx|spawn_?vfx|emit_?vfx|vfx_?emitter|burst_?particles|impact_?vfx)",
            all_gd,
            re.IGNORECASE,
        )
    )
    has_3d_combat_juice = has_label3d_damage and has_skill_vfx_emitters
    has_title_flow = bool(
        re.search(r"(title_screen|start_new_game|continue_game|TitleScreen)", all_gd + "\n" + all_tres, re.IGNORECASE)
    )
    if not has_3d_combat_juice:
        (issues if enforce_commercial else warnings).append(
            "HD2D_JUICE_MISSING_3D_COMBAT_FEEDBACK: add world-space Label3D floating damage numbers and "
            "elemental/skill 3D VFX emitters (GPUParticles3D/CPUParticles3D)."
        )
    if not has_title_flow:
        (issues if enforce_commercial else warnings).append(
            "HD2D_JUICE_MISSING_TITLE_FLOW: add diegetic title screen entry with title_screen / start_new_game / continue_game flow."
        )

    # 10. HD2D-EXPORT-IO-01 & HD2D-WEB-FONT-01 (v6.5): Exported .pck / WebAssembly asset & CJK font safety!
    bad_export_io = bool(
        re.search(
            r"(?:Image\.load_from_file|append_from_file)\s*\([^\n]*?(?:globalize_path|abs_path|res://)",
            all_gd,
        )
    )
    if bad_export_io:
        issues.append(
            "HD2D_EXPORT_IO_UNSAFE_DISK_LOAD: detected `Image.load_from_file` / `append_from_file` on runtime `res://` assets; "
            "this breaks exported `.pck` / WebAssembly / Steam builds (white floors & missing GLBs). Use `ResourceLoader.load(res_path)`."
        )

    has_cjk_ui = bool(re.search(r"[\u4e00-\u9fff]", all_gd))
    has_custom_font_cfg = bool(re.search(r"custom_font\s*=\s*\"res://[^\"]+\.(?:ttf|ttc|otf|woff2?)\"", proj_txt, re.IGNORECASE))
    bundled_font_files = [
        p for p in godot_dir.rglob("*")
        if p.is_file() and ".godot" not in p.parts and p.suffix.lower() in {".ttf", ".ttc", ".otf", ".woff", ".woff2"}
    ]
    has_bundled_cjk_font = has_custom_font_cfg and len(bundled_font_files) > 0
    if has_cjk_ui and not has_bundled_cjk_font:
        (issues if (enforce_strict or enforce_commercial) else warnings).append(
            "HD2D_WEB_FONT_MISSING_CJK: detected CJK UI strings without a bundled `.ttf/.otf` font wired to "
            "`[gui] theme/custom_font` in `project.godot`; WebAssembly & Linux builds will render tofu boxes!"
        )

    # 11. HD2D-STORY-01 & HD2D-CHAR-01 (v6.6): Complete playable narrative arc & character portrait craft
    has_story_arc = bool(
        re.search(r"(opening_prologue|prologue|intro_cutscene)", all_gd, re.IGNORECASE)
        and re.search(r"(ending_epilogue|epilogue|credits|show_epilogue_credits)", all_gd, re.IGNORECASE)
    )
    portrait_files = [
        p for p in godot_dir.rglob("*")
        if p.is_file() and ".godot" not in p.parts and "portrait" in p.name.lower() and p.suffix.lower() in {".png", ".jpg", ".webp"}
    ]
    has_character_portraits = len(portrait_files) >= 2 or bool(re.search(r"get_portrait_path|portrait_rect", all_gd, re.IGNORECASE))
    if not has_story_arc:
        warnings.append("HD2D_STORY_MISSING_ARC: add complete opening prologue & ending epilogue/credits narrative beats.")
    if not has_character_portraits:
        warnings.append("HD2D_CHAR_MISSING_PORTRAITS: bundle character dialogue portraits (`*portrait*.png`) and bind them to UI.")

    # 12. HD2D-8DIR-01, HD2D-ATLAS-PACK-01 & HD2D-POV-01 (v6.8): 8-way spriteframes, WebGL2 <=4096px atlas cap, dynamic POV/storyboard
    dir8_actors = 0
    oversized_atlases: List[str] = []
    for meta_p in godot_dir.rglob("*_anim_meta.json"):
        if ".godot" in meta_p.parts:
            continue
        try:
            mdata = json.loads(meta_p.read_text(encoding="utf-8", errors="ignore"))
        except Exception:
            continue
        if mdata.get("directional_8way"):
            dir8_actors += 1
        sw = int(mdata.get("sheet_width", 0) or 0)
        sh = int(mdata.get("sheet_height", 0) or 0)
        if sw > 4096 or sh > 4096:
            oversized_atlases.append(f"{meta_p.name}({sw}x{sh})")
    has_8dir_locomotion = dir8_actors > 0 or bool(
        re.search(r"(vector_to_dir8|update_locomotion|walk_nw|walk_se)", all_gd + "\n" + all_tres)
    )
    if oversized_atlases:
        issues.append(
            "HD2D_ATLAS_EXCEEDS_WEBGL2_4096: animated sprite sheets exceed 4096x4096 WebGL2 limit: "
            + ", ".join(oversized_atlases)
            + ". Repack with compact 2D atlas layout in hd2d_spriteframes_foundry.py."
        )
    has_dynamic_pov = bool(
        re.search(r"(active_party_ids|set_story_act|set_active_party|pov_character)", all_gd, re.IGNORECASE)
    )
    has_storyboard_doc = (project_root / "docs" / "STORYBOARD.md").is_file()
    if not has_8dir_locomotion:
        warnings.append("HD2D_8DIR_MISSING_LOCOMOTION: upgrade character movement to 8-direction animation states (`walk_nw`/`walk_se`).")
    if not has_dynamic_pov:
        warnings.append("HD2D_POV_MISSING_DYNAMIC_PARTY: drive active party / POV dynamically from story state rather than static full-party spawns.")
    if not has_storyboard_doc:
        warnings.append("HD2D_STORYBOARD_MISSING: add `docs/STORYBOARD.md` shot-by-shot camera & narrative plan.")

    # 13. HD2D-PBR-01 & HD2D-ATMO-01 (v7.0): Pixel-aligned PBR normal/roughness maps, volumetric lighting & horizon depth
    normal_maps = [
        p for p in godot_dir.rglob("*_normal.png")
        if p.is_file() and ".godot" not in p.parts
    ]
    has_pbr_pixel_normals = len(normal_maps) > 0 or bool(re.search(r"normal_enabled\s*=\s*true", all_gd))
    has_volumetric_lighting = bool(
        re.search(r"(volumetric_fog_enabled|volumetric_light_beam|spawn_volumetric_beam|ssao_enabled)", all_gd + "\n" + "\n".join(shader_texts), re.IGNORECASE)
    )
    has_horizon_backdrop = bool(
        re.search(r"(spawn_horizon_backdrop|bg_night_horizon|HorizonPanorama)", all_gd, re.IGNORECASE)
    )
    if not has_pbr_pixel_normals:
        warnings.append("HD2D_PBR_MISSING_PIXEL_NORMALS: generate pixel-aligned `_normal.png`/`_roughness.png` maps via `hd2d_pbr_pixel_foundry.py`.")
    if not has_volumetric_lighting:
        warnings.append("HD2D_ATMO_MISSING_VOLUMETRICS: enable SSAO + volumetric fog or additive light shafts for Octopath atmosphere.")
    if not has_horizon_backdrop:
        warnings.append("HD2D_ATMO_MISSING_HORIZON_BACKDROP: add a distant horizon panorama backdrop behind the diorama.")

    # 14. HD2D-TRAVERSAL-01 & HD2D-VFX-SHADER-01 (v7.1): Bridge/ramp surface parity & shader-driven combat VFX
    has_bridge_surface_parity = bool(
        re.search(r"(sample_bridge_surface_y|bridge_surface_y|sample_ramp_surface_y|Bridge_DeckRamp-colonly|floor_snap_length)", all_gd + "\n" + all_tres, re.IGNORECASE)
    )
    vfx_shader_files = [
        p for p in godot_dir.rglob("*.gdshader")
        if p.is_file() and ".godot" not in p.parts and re.search(r"(vfx|slash|impact|shockwave|lightning|spell|break)", p.name, re.IGNORECASE)
    ]
    has_shader_combat_vfx = len(vfx_shader_files) >= 1 and bool(
        re.search(r"(vfx_slash_arc|vfx_impact_ring|ShaderMaterial)", all_gd, re.IGNORECASE)
    )
    if not has_bridge_surface_parity:
        warnings.append("HD2D_TRAVERSAL_MISSING_SURFACE_PARITY: use `-col` / `-colonly` ramp colliders with `floor_snap_length` or shared surface height sampling.")
    if not has_shader_combat_vfx:
        warnings.append("HD2D_VFX_MISSING_SHADER_COMBAT: add custom `.gdshader` slash arcs & radial impact shockwave rings instead of raw primitive cubes.")

    # 15. HD2D-ENV-BOUNDARY-01 (v7.2 — Zero Invisible Walls / 严禁空气墙):
    # Naming-agnostic per-function ban on ad-hoc actor coordinate-projection air walls (`clampf(p.x/z)` / axis snaps)
    # outside Camera3D framing rigs, requiring CharacterBody3D.move_and_slide() + StaticBody3D / -col world barriers.
    func_split_re = re.compile(r"^func\s+\w+\s*\(", re.M)
    axis_clamp_re = re.compile(r"clamp[fi]?\(\s*[\w\.\[\]\"]+\.(?:x|z)\s*,")
    vec_clamp_re = re.compile(r"Vector3\(\s*clamp[fi]?\(")
    axis_snap_re = re.compile(r"^\s*\w+\.(?:x|z)\s*=\s*-?(?:\d+\.\d+|[A-Z_]{2,}[\w\s\+\-\*\.]*)\s*$", re.M)
    if_axis_cmp_re = re.compile(r"\bif\b[^\n]*\b\w+\.(?:x|z)\s*[<>]=?\s*-?[\d\.A-Z_]")
    cam_script_re = re.compile(r"var\s+\w+\s*(?::\s*Camera3D|:?=\s*Camera3D\.new|.*as\s+Camera3D)|\bCamera3D\b")
    move_input_re = re.compile(r"Input\.(?:get_vector|get_axis|get_action_strength|is_action_pressed)")

    coord_wall_files: List[str] = []
    for gd_path, gd_src in gd_files:
        # Exempt camera rigs (camera framing bounds clamping is legitimate)
        if cam_script_re.search(gd_src):
            continue
        for fn_body in func_split_re.split(gd_src)[1:]:
            clamps = len(axis_clamp_re.findall(fn_body)) + len(vec_clamp_re.findall(fn_body))
            snaps = len(axis_snap_re.findall(fn_body)) if if_axis_cmp_re.search(fn_body) else 0
            if clamps + snaps >= 2:
                coord_wall_files.append(f"{gd_path.name}(clamps={clamps},snaps={snaps})")
                break

    has_move_input = any(move_input_re.search(src) for _, src in gd_files)
    has_physics_actor = bool(re.search(r"\bCharacterBody3D\b", all_gd) and re.search(r"move_and_slide\s*\(", all_gd))
    has_static_world = bool(
        re.search(r"\bStaticBody3D\b|-colonly|-col\b|add_diegetic_barrier|create_(?:trimesh|convex)_collision", all_code)
    )
    has_zero_invisible_walls_physics = (len(coord_wall_files) == 0) and ((not has_move_input) or (has_physics_actor and has_static_world))

    # 16. HD2D-MOBILE-TOUCH-01, HD2D-MOBILE-PERF-01 & HD2D-WEB-AUDIO-PERF-01 (v7.2-v7.5)
    has_mobile_touch_support = bool(
        re.search(r"emulate_mouse_from_touch\s*=\s*true", proj_txt)
        and re.search(r"(InputEventScreenTouch|HD2DMobileTouchOverlay|VirtualThumbstick)", all_gd)
    )
    patch_scripts_txt = "\n".join(
        p.read_text(encoding="utf-8", errors="ignore")
        for p in project_root.glob("scripts/*.py")
        if p.is_file()
    )
    web_html_txt = ""
    for hp in (project_root / "dist" / "web" / "index.html", godot_dir / "dist" / "web" / "index.html"):
        if hp.is_file():
            web_html_txt += "\n" + hp.read_text(encoding="utf-8", errors="ignore")
    has_web_dpr_guard = bool(
        re.search(r"allow_hidpi\.web\s*=\s*false", proj_txt)
        or (
            re.search(r"allow_hidpi\.web\s*=\s*true", proj_txt)
            and re.search(r"devicePixelRatio", patch_scripts_txt + "\n" + web_html_txt + "\n" + all_gd)
        )
    )
    has_mobile_web_perf_and_scale = bool(
        has_web_dpr_guard
        and re.search(r"content_scale_factor", all_gd)
        and re.search(r"scaling_3d_scale", all_gd)
    )
    uses_gen_bgm = bool(re.search(r"\bAudioStreamGenerator\b", all_gd))
    has_web_wav_fast_path = (not uses_gen_bgm) or bool(
        re.search(r'OS\.has_feature\s*\(\s*["\']web["\']\s*\)', all_gd)
        and re.search(r"\bAudioStreamWAV\b", all_gd)
    )
    if not has_mobile_touch_support:
        warnings.append(
            "HD2D_MOBILE_TOUCH_MISSING: enable `pointing/emulate_mouse_from_touch=true` in `project.godot` and wire a touch overlay (`InputEventScreenTouch` / `HD2DMobileTouchOverlay`) for mobile play."
        )
    if not has_mobile_web_perf_and_scale:
        warnings.append(
            "HD2D_MOBILE_WEB_PERF_MISSING: configure a Web DPR cap (`allow_hidpi.web=true` + pre-boot JS `devicePixelRatio` cap <= 1.5x or `allow_hidpi.web=false`) and adapt `content_scale_factor` + `scaling_3d_scale` for crisp 60fps mobile play."
        )
    if not has_web_wav_fast_path:
        warnings.append(
            "HD2D_WEB_AUDIO_GENERATOR_STALL: `AudioStreamGenerator` per-frame GDScript PCM synthesis stalls single-threaded WebAssembly; add an `OS.has_feature('web')` pre-baked looping `AudioStreamWAV` fast path (HD2D-WEB-AUDIO-PERF-01)."
        )

    if coord_wall_files:
        (issues if (enforce_strict or enforce_commercial) else warnings).append(
            "HD2D_BOUNDARY_COORD_WALL: detected coordinate-projection air-wall clamps/snaps in "
            + ", ".join(coord_wall_files)
            + "; replace with CharacterBody3D.move_and_slide() + coupled StaticBody3D visible diegetic barriers (HD2D-ENV-BOUNDARY-01)."
        )
    if has_move_input and not (has_physics_actor and has_static_world):
        (issues if enforce_commercial else warnings).append(
            "HD2D_BOUNDARY_NO_PHYSICS_ACTOR: player movement input exists without CharacterBody3D.move_and_slide() + StaticBody3D/-col world barriers (HD2D-ENV-BOUNDARY-01)."
        )

    # 17. HD2D-WAYFIND-01 & HD2D-LOCO-STRIDE-01 (v7.8/v7.9):
    #     - Walkable vs non-walkable visual affordance (dedicated walkable road/path ribbon, runner curbs, stepping stones, or signpost)
    #     - Side-walk leg alternation check on 8-way animated sprite sheets (catches frozen AI stride rows!)
    has_walkable_path_affordance = bool(
        re.search(
            r"(WalkableRoad|walkable_road|walkable_path|runner_curb|stepping_stone|Signpost|wayfinding|px_dirt_path|add_road_ribbon)",
            all_gd,
            re.IGNORECASE,
        )
    )
    if has_move_input and not has_walkable_path_affordance:
        warnings.append(
            "HD2D_WAYFIND_LOW_CONTRAST: no dedicated walkable thoroughfare vs non-walkable border visual affordance found "
            "(add contrasting walkable road ribbons, runner curbs, stepping stones, or signposts per HD2D-WAYFIND-01)."
        )

    frozen_side_walk_actors: List[str] = []
    checked_side_walk_actors = 0
    anim_dir = godot_dir / "assets" / "sprites" / "animated"
    if anim_dir.is_dir():
        try:
            import numpy as _np
            from PIL import Image as _PILImage

            for meta_p in sorted(anim_dir.glob("*_anim_meta.json")):
                try:
                    mdata = json.loads(meta_p.read_text(encoding="utf-8", errors="ignore"))
                except Exception:
                    continue
                anims = mdata.get("animations", {})
                if not isinstance(anims, dict) or ("walk_e" not in anims and "walk_w" not in anims):
                    continue
                sheet_p = anim_dir / meta_p.name.replace("_anim_meta.json", "_anim_sheet.png")
                if not sheet_p.is_file():
                    continue
                checked_side_walk_actors += 1
                with _PILImage.open(sheet_p) as sim:
                    sarr = _np.asarray(sim.convert("RGBA"), dtype=_np.uint8)
                for dkey in ("walk_e", "walk_w"):
                    if dkey not in anims:
                        continue
                    regs = anims[dkey].get("regions", [])
                    if len(regs) < 4:
                        continue
                    spans: List[float] = []
                    for r in regs:
                        rx, ry, rw, rh = int(r["x"]), int(r["y"]), int(r["w"]), int(r["h"])
                        sub = sarr[ry : ry + rh, rx : rx + rw, 3] > 28
                        ys, _ = _np.where(sub)
                        if len(ys) == 0:
                            continue
                        y0, y1 = int(ys.min()), int(ys.max())
                        bh = max(4, int(round((y1 - y0 + 1) * 0.14)))
                        _, bxs = _np.where(sub[max(y0, y1 - bh) : y1 + 1, :])
                        if len(bxs) > 0:
                            spans.append(float(int(bxs.max()) - int(bxs.min()) + 1))
                    if len(spans) >= 2 and max(spans) > 0.0:
                        if (min(spans) / max(spans)) > 0.78:
                            frozen_side_walk_actors.append(f"{meta_p.stem}:{dkey}")
                            break
        except Exception:
            pass

    has_side_walk_stride_alternation = (checked_side_walk_actors == 0) or (len(frozen_side_walk_actors) == 0)
    if frozen_side_walk_actors:
        warnings.append(
            f"HD2D_LOCO_FROZEN_SIDE_WALK: horizontal walk rows have frozen non-alternating feet ({', '.join(frozen_side_walk_actors[:4])}); "
            "run `hd2d_spriteframes_foundry.py` v7.8 seamless 4-phase stride repair (HD2D-LOCO-STRIDE-01)."
        )

    # 18. HD2D-PARTICLE-CRAFT-01 (v8.0 — Book-Grounded Particle & Hurt-Impact VFX Craft):
    #     - Ban raw unshaded square BoxMesh/QuadMesh ambient particles without radial SDF / alpha texture
    #     - Require 4-layer hurt/hit VFX stack (Contact Starburst + Dark Smoke Contrast Backing +
    #       Directional Exponential-Drag Sparks + Floor-Bouncing Shards + Hurt Recoil) when combat exists
    all_gd_clean = "\n".join(_strip_gd_comments(src) for _, src in gd_files)
    all_shaders_txt = "\n".join(shader_texts)
    has_sdf_particle_shader = bool(
        any(p.name == "hd2d_vfx_particle.gdshader" for p in godot_dir.rglob("*.gdshader") if ".godot" not in p.parts)
        or re.search(r"\bshape_mode\b[\s\S]{0,600}?smoothstep\s*\(", all_shaders_txt)
    )
    has_layered_hurt_particles = bool(
        re.search(r"\bHD2DParticleVFXKit\b", all_gd_clean)
        or (
            re.search(r"\bspawn_hurt_impact\b", all_gd_clean)
            and re.search(r"\bapply_hurt_recoil\b", all_gd_clean)
        )
    )
    raw_cube_ambient_particles = bool(
        re.search(
            r"\b(?:ember|mote|firefly|spore|wisp)[\w]*_mesh\s*(?::\s*\w+\s*)?:?=\s*BoxMesh\.new\s*\(",
            all_gd_clean,
            re.IGNORECASE,
        )
        or re.search(
            r"motes\.name\s*=[\s\S]{0,420}?StandardMaterial3D\.new\s*\(\)(?![\s\S]{0,240}?(?:albedo_texture|ShaderMaterial))",
            all_gd_clean,
            re.IGNORECASE,
        )
    )
    if raw_cube_ambient_particles:
        warnings.append(
            "HD2D_PARTICLE_RAW_SQUARE_BAN: detected raw BoxMesh/untextured-QuadMesh ambient particles; "
            "replace with SDF soft-bokeh particles via `hd2d_vfx_particle.gdshader` / `HD2DParticleVFXKit.make_ambient_bokeh_motes()` (HD2D-PARTICLE-CRAFT-01)."
        )
    if has_3d_combat_juice and not (has_sdf_particle_shader and has_layered_hurt_particles):
        warnings.append(
            "HD2D_PARTICLE_MISSING_HURT_STACK: combat VFX lacks the 4-layer book-grounded hurt/hit stack "
            "(Contact Starburst + Dark Smoke Contrast Backing + Directional Exponential-Drag Needle Sparks + Floor-Bouncing Shards + Hurt Recoil); "
            "wire `HD2DParticleVFXKit` + `hd2d_vfx_particle.gdshader` (HD2D-PARTICLE-CRAFT-01)."
        )

    # 19. HD2D-ANIM-INTEGRITY-01 (v8.1): SpriteFrames `.tres` & `_anim_meta.json` UV bounds + non-empty frame integrity
    #     Vacuous-pass safe on partial fixtures that have neither `*_anim_meta.json` nor `*_frames.tres`.
    meta_files = sorted(
        p for p in godot_dir.rglob("*_anim_meta.json")
        if p.is_file() and ".godot" not in p.parts
    )
    frames_tres_files = sorted(
        p for p in godot_dir.rglob("*_frames.tres")
        if p.is_file() and ".godot" not in p.parts
    )
    anim_integrity_errors: List[str] = []
    if meta_files or frames_tres_files:
        try:
            import numpy as _np
            from PIL import Image as _PILImage

            _png_cache: Dict[Path, Any] = {}

            def _load_rgba(png_path: Path) -> Optional[Any]:
                if png_path in _png_cache:
                    return _png_cache[png_path]
                if not png_path.is_file():
                    return None
                with _PILImage.open(png_path) as im:
                    arr = _np.asarray(im.convert("RGBA"), dtype=_np.uint8)
                _png_cache[png_path] = arr
                return arr

            for meta_p in meta_files:
                try:
                    mdata = json.loads(meta_p.read_text(encoding="utf-8", errors="ignore"))
                except Exception as exc:
                    anim_integrity_errors.append(f"{meta_p.name}: invalid JSON ({exc})")
                    continue
                anims = mdata.get("animations")
                if not isinstance(anims, dict) or len(anims) == 0:
                    continue
                sheet_p = meta_p.with_name(meta_p.name.replace("_anim_meta.json", "_anim_sheet.png"))
                if not sheet_p.is_file():
                    s_res = str(mdata.get("sheet_res_path", "")).strip()
                    if s_res.startswith("res://"):
                        sheet_p = godot_dir / s_res[len("res://"):]
                sarr = _load_rgba(sheet_p)
                if sarr is None:
                    anim_integrity_errors.append(f"{meta_p.name}: missing sheet PNG ({sheet_p.name})")
                    continue
                sh, sw = sarr.shape[:2]
                for aname, ameta in anims.items():
                    if not isinstance(ameta, dict):
                        continue
                    for idx, reg in enumerate(ameta.get("regions", [])):
                        if not isinstance(reg, dict):
                            continue
                        rx, ry = int(reg.get("x", -1)), int(reg.get("y", -1))
                        rw, rh = int(reg.get("w", 0)), int(reg.get("h", 0))
                        if rw <= 0 or rh <= 0 or rx < 0 or ry < 0 or (rx + rw) > sw or (ry + rh) > sh:
                            anim_integrity_errors.append(
                                f"{meta_p.name}:{aname}[{idx}] UV ({rx},{ry},{rw},{rh}) out of bounds ({sw}x{sh})"
                            )
                            break
                        if not bool(_np.any(sarr[ry : ry + rh, rx : rx + rw, 3] > 8)):
                            anim_integrity_errors.append(
                                f"{meta_p.name}:{aname}[{idx}] completely transparent/empty frame"
                            )
                            break

            for tres_p in frames_tres_files:
                tres_txt = tres_p.read_text(encoding="utf-8", errors="ignore")
                ext_tex_map: Dict[str, Path] = {}
                for em in re.finditer(r"\[ext_resource\s+([^\]]+)\]", tres_txt):
                    attrs = em.group(1)
                    if 'type="Texture2D"' not in attrs:
                        continue
                    pm = re.search(r'path="([^"]+)"', attrs)
                    im_id = re.search(r'id="([^"]+)"', attrs)
                    if pm and im_id:
                        rel = pm.group(1)
                        if rel.startswith("res://"):
                            rel = rel[len("res://"):]
                        ext_tex_map[im_id.group(1)] = godot_dir / rel

                for blk in re.finditer(r"\[sub_resource\s+([^\]]+)\](.*?)(?=\n\[|\Z)", tres_txt, re.S):
                    hdr, body = blk.group(1), blk.group(2)
                    if 'type="AtlasTexture"' not in hdr:
                        continue
                    sid_m = re.search(r'id="([^"]+)"', hdr)
                    sub_id = sid_m.group(1) if sid_m else "AtlasTexture"
                    ext_m = re.search(r'atlas\s*=\s*ExtResource\("([^"]+)"\)', body)
                    reg_m = re.search(
                        r"region\s*=\s*Rect2\(\s*([-+]?\d*\.?\d+)\s*,\s*([-+]?\d*\.?\d+)\s*,\s*([-+]?\d*\.?\d+)\s*,\s*([-+]?\d*\.?\d+)\s*\)",
                        body,
                    )
                    if not ext_m or not reg_m:
                        continue
                    tex_p = ext_tex_map.get(ext_m.group(1))
                    sarr = _load_rgba(tex_p) if tex_p is not None else None
                    if sarr is None:
                        anim_integrity_errors.append(f"{tres_p.name}:{sub_id} missing texture PNG")
                        break
                    sh, sw = sarr.shape[:2]
                    rx_f, ry_f, rw_f, rh_f = (
                        float(reg_m.group(1)),
                        float(reg_m.group(2)),
                        float(reg_m.group(3)),
                        float(reg_m.group(4)),
                    )
                    if rw_f <= 0 or rh_f <= 0 or rx_f < 0 or ry_f < 0 or (rx_f + rw_f) > sw or (ry_f + rh_f) > sh:
                        anim_integrity_errors.append(
                            f"{tres_p.name}:{sub_id} Rect2({rx_f},{ry_f},{rw_f},{rh_f}) out of bounds ({sw}x{sh})"
                        )
                        break
                    ix, iy, iw, ih = int(round(rx_f)), int(round(ry_f)), int(round(rw_f)), int(round(rh_f))
                    if iw <= 0 or ih <= 0 or not bool(_np.any(sarr[iy : iy + ih, ix : ix + iw, 3] > 8)):
                        anim_integrity_errors.append(
                            f"{tres_p.name}:{sub_id} empty transparent Rect2({ix},{iy},{iw},{ih})"
                        )
                        break
        except Exception as exc:
            anim_integrity_errors.append(f"integrity_audit_error: {exc}")

    has_anim_integrity = len(anim_integrity_errors) == 0
    if anim_integrity_errors:
        (issues if (enforce_strict or enforce_commercial) else warnings).append(
            "HD2D_ANIM_FRAME_INTEGRITY_FAIL: " + "; ".join(anim_integrity_errors[:6])
        )

    # 20. HD2D-CHAR-DISTINCT-01 (v8.1 — 100% naming-agnostic structural check):
    #     Detects when a single SpriteFrames `.tres` is reused across >= 2 actor-setup call sites with
    #     distinct display-name literals or Color(...) tints in world/exploration scripts, OR when
    #     len(portrait_files) >= 3 while distinct `*_frames.tres` <= 1.
    distinct_spriteframes_count = len(frames_tres_files)
    clone_reuse_reasons: List[str] = []
    if len(portrait_files) >= 3 and distinct_spriteframes_count <= 1:
        clone_reuse_reasons.append(
            f"portraits={len(portrait_files)} while distinct *_frames.tres={distinct_spriteframes_count}"
        )

    def _extract_paren_args(text: str, open_idx: int) -> str:
        depth = 0
        in_str: Optional[str] = None
        i = open_idx
        n = len(text)
        while i < n:
            ch = text[i]
            if in_str:
                if ch == "\\" and i + 1 < n:
                    i += 2
                    continue
                if ch == in_str:
                    in_str = None
            else:
                if ch in ('"', "'"):
                    in_str = ch
                elif ch == "(":
                    depth += 1
                elif ch == ")":
                    depth -= 1
                    if depth == 0:
                        return text[open_idx + 1 : i]
            i += 1
        return ""

    def _split_top_args(arg_str: str) -> List[str]:
        parts: List[str] = []
        cur: List[str] = []
        depth = 0
        in_str: Optional[str] = None
        i = 0
        while i < len(arg_str):
            ch = arg_str[i]
            if in_str:
                cur.append(ch)
                if ch == "\\" and i + 1 < len(arg_str):
                    cur.append(arg_str[i + 1])
                    i += 2
                    continue
                if ch == in_str:
                    in_str = None
            else:
                if ch in ('"', "'"):
                    in_str = ch
                    cur.append(ch)
                elif ch in ("(", "[", "{"):
                    depth += 1
                    cur.append(ch)
                elif ch in (")", "]", "}"):
                    depth = max(0, depth - 1)
                    cur.append(ch)
                elif ch == "," and depth == 0:
                    parts.append("".join(cur).strip())
                    cur = []
                    i += 1
                    continue
                else:
                    cur.append(ch)
            i += 1
        tail = "".join(cur).strip()
        if tail:
            parts.append(tail)
        return parts

    _dir_tokens = {"s", "sw", "w", "nw", "n", "ne", "e", "se", "idle", "walk", "attack", "cast", "hurt", "skill", "victory"}

    def _collect_names_and_colors(args_text: str) -> Tuple[List[str], List[str]]:
        names_found: List[str] = []
        colors_found: List[str] = []
        for cm in re.finditer(r"Color\s*\([^)]+\)", args_text):
            colors_found.append(re.sub(r"\s+", "", cm.group(0)))
        for sm in re.finditer(r'["\']([^"\']+)["\']', args_text):
            val = sm.group(1).strip()
            if not val or val.startswith("res://") or val.startswith("user://") or val.endswith(".tres"):
                continue
            if val.lower() in _dir_tokens or len(val) < 2:
                continue
            names_found.append(val)
        return names_found, colors_found

    for gd_path, gd_src in gd_files:
        clean_src = _strip_gd_comments(gd_src)
        # Focus on world/exploration scripts (skip combat/battle encounter scripts)
        if re.search(r"\b(weakness|revealed_weaknesses|boost_level|shield_break)\b", clean_src):
            continue

        alias_map: Dict[str, str] = {}
        for am in re.finditer(
            r"^\s*(?:const|var)\s+(\w+)\s*(?::\s*String\s*)?:?=\s*[\"']([^\"']+\.tres)[\"']",
            clean_src,
            re.M,
        ):
            alias_map[am.group(1)] = am.group(2)

        def _resolve_tres_expr(expr: str) -> Optional[str]:
            s = expr.strip()
            lit = re.match(r'^["\']([^"\']+\.tres)["\']$', s)
            if lit:
                return lit.group(1)
            if s in alias_map:
                return alias_map[s]
            lm = re.match(r"^(?:ResourceLoader\.)?load\s*\(\s*([^)]+)\s*\)(?:\s+as\s+\w+)?$", s)
            if lm:
                return _resolve_tres_expr(lm.group(1))
            return None

        # Parse functions to detect actor-setup wrapper functions (both fixed .tres and parameterized .tres)
        fn_headers = list(re.finditer(r"^func\s+(\w+)\s*\(([^)]*)\)", clean_src, re.M))
        wrappers: Dict[str, Tuple[Optional[str], Optional[int]]] = {}
        func_ranges: List[Tuple[str, int, int]] = []
        for fi, fm in enumerate(fn_headers):
            fn_name = fm.group(1)
            params_raw = fm.group(2)
            body_start = fm.end()
            body_end = fn_headers[fi + 1].start() if fi + 1 < len(fn_headers) else len(clean_src)
            func_ranges.append((fn_name, fm.start(), body_end))
            fn_body = clean_src[body_start:body_end]
            param_names = [p.split(":")[0].split("=")[0].strip() for p in _split_top_args(params_raw) if p.strip()]

            for sm in re.finditer(r"\b\w+\.setup\s*\(", fn_body):
                arg_str = _extract_paren_args(fn_body, sm.end() - 1)
                args_list = _split_top_args(arg_str)
                if not args_list:
                    continue
                fixed = _resolve_tres_expr(args_list[0])
                if fixed is not None:
                    wrappers[fn_name] = (fixed, None)
                    break
                if args_list[0] in param_names:
                    wrappers[fn_name] = (None, param_names.index(args_list[0]))
                    break
            if fn_name not in wrappers:
                for sfm in re.finditer(r"\bsprite_frames\s*=\s*([^\n]+)", fn_body):
                    rhs = sfm.group(1).strip()
                    fixed = _resolve_tres_expr(rhs)
                    if fixed is not None:
                        wrappers[fn_name] = (fixed, None)
                        break
                    lm = re.match(r"^(?:ResourceLoader\.)?load\s*\(\s*(\w+)\s*\)", rhs)
                    arg_id = lm.group(1) if lm else rhs
                    if arg_id in param_names:
                        wrappers[fn_name] = (None, param_names.index(arg_id))
                        break

        tres_sites: Dict[str, List[Tuple[List[str], List[str]]]] = {}

        # 1. Direct `.setup(...)` and `.sprite_frames = ...` call sites (excluding inside fixed wrappers)
        for sm in re.finditer(r"\b(\w+)\.setup\s*\(", clean_src):
            recv = sm.group(1)
            pos = sm.start()
            enclosing = next((fn for fn, s0, s1 in func_ranges if s0 <= pos < s1), None)
            if enclosing in wrappers and wrappers[enclosing][0] is not None:
                continue
            arg_str = _extract_paren_args(clean_src, sm.end() - 1)
            args_list = _split_top_args(arg_str)
            if not args_list:
                continue
            tpath = _resolve_tres_expr(args_list[0])
            if tpath is None:
                continue
            names_f, colors_f = _collect_names_and_colors(arg_str)
            if enclosing is not None:
                fn_s0, fn_s1 = next((s0, s1) for fn, s0, s1 in func_ranges if fn == enclosing)
                fn_seg = clean_src[fn_s0:fn_s1]
                for rm in re.finditer(rf"\b{re.escape(recv)}\.(?:name|display_name|modulate)\s*=\s*([^\n]+)", fn_seg):
                    rn, rc = _collect_names_and_colors(rm.group(1))
                    names_f.extend(rn)
                    colors_f.extend(rc)
            tres_sites.setdefault(tpath, []).append((names_f, colors_f))

        # 2. Wrapper function call sites
        for wname, (fixed_tpath, param_idx) in wrappers.items():
            for cm in re.finditer(rf"(?<!func\s)\b{re.escape(wname)}\s*\(", clean_src):
                # Skip declaration line
                line_start = clean_src.rfind("\n", 0, cm.start()) + 1
                if re.match(r"^\s*func\s+", clean_src[line_start : cm.start()]):
                    continue
                arg_str = _extract_paren_args(clean_src, cm.end() - 1)
                args_list = _split_top_args(arg_str)
                tpath = fixed_tpath
                if tpath is None and param_idx is not None and param_idx < len(args_list):
                    tpath = _resolve_tres_expr(args_list[param_idx])
                if tpath is None:
                    continue
                names_f, colors_f = _collect_names_and_colors(arg_str)
                tres_sites.setdefault(tpath, []).append((names_f, colors_f))

        for tpath, sites in tres_sites.items():
            if len(sites) < 2:
                continue
            distinct_names = {nm for nm_list, _ in sites for nm in nm_list}
            distinct_colors = {col for _, col_list in sites for col in col_list}
            if len(distinct_names) >= 2 or len(distinct_colors) >= 2:
                clone_reuse_reasons.append(
                    f"{gd_path.name}: {Path(tpath).name} reused at {len(sites)} sites "
                    f"(names={len(distinct_names)}, tints={len(distinct_colors)})"
                )

    npc_clone_reuse_detected = len(clone_reuse_reasons) > 0
    if npc_clone_reuse_detected:
        warnings.append(
            "HD2D_NPC_CLONE_REUSE: distinct named/tinted world actors share the same SpriteFrames `.tres` ("
            + "; ".join(clone_reuse_reasons[:4])
            + "); assign independent SpriteFrames bundles per distinct NPC/companion (HD2D-CHAR-DISTINCT-01)."
        )

    # 21. HD2D-UI-READABILITY-01 (v8.1): UI & World-Label font readability + emoji tofu check
    #     - Scans `.gd` scripts for `add_theme_font_size_override("font_size", N)` and `.font_size = N`;
    #       emits HD2D_SMALL_FONT_SIZE warning ONLY if any HUD Control font size override is < 13.
    #     - When a custom `.ttf`/`.otf`/`.ttc` font is bundled, flags pictographic emoji codepoints in UI
    #       strings (`HD2D_UNSUPPORTED_EMOJI_GLYPH`) that render as missing-glyph tofu boxes.
    ui_font_sizes: List[int] = []
    small_font_locations: List[str] = []
    emoji_glyph_locations: List[str] = []
    font_override_re = re.compile(r'add_theme_font_size_override\s*\(\s*["\']font_size["\']\s*,\s*(\d+)')
    label3d_font_re = re.compile(r'\b\w+\.font_size\s*=\s*(\d+)')
    str_literal_re = re.compile(r'["\']([^"\']*)["\']')
    emoji_cp_re = re.compile(r'[\u2600-\u27bf\U0001f300-\U0001faff]')
    has_custom_ui_font = has_custom_font_cfg or len(bundled_font_files) > 0
    for gd_path, gd_src in gd_files:
        clean_src = _strip_gd_comments(gd_src)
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
        warnings.append(
            "HD2D_SMALL_FONT_SIZE: detected HUD Control font_size < 13 ("
            + ", ".join(small_font_locations[:6])
            + "); use font_size >= 13 for comfortable readability (HD2D-UI-READABILITY-01)."
        )
    if emoji_glyph_locations:
        warnings.append(
            "HD2D_UNSUPPORTED_EMOJI_GLYPH: detected pictographic emoji glyphs in UI strings with bundled custom font ("
            + ", ".join(emoji_glyph_locations[:6])
            + "); replace with ASCII/CJK glyphs or pixel icons to avoid tofu boxes (HD2D-UI-READABILITY-01)."
        )

    # 22. HD2D-GDSCRIPT-FMT-01 (v8.1): Generic GDScript parenthesized ternary `%` format trap detector
    #     Catches `("%s ..." if cond else "no placeholder") % arg`, which passes `--check-only` but
    #     crashes at runtime in Godot 4 when the branch without `%[sdfoxX]` is taken.
    format_ternary_mismatch_locations: List[str] = []
    fmt_spec_re = re.compile(r"%(?:[-+#0 ]*\d*(?:\.\d+)?)?[sdfoxX]")

    def _parse_gd_string_literal(src_txt: str, pos: int) -> Optional[Tuple[str, int]]:
        if pos >= len(src_txt) or src_txt[pos] not in ('"', "'"):
            return None
        quote = src_txt[pos]
        i = pos + 1
        chars: List[str] = []
        while i < len(src_txt):
            ch = src_txt[i]
            if ch == "\\" and i + 1 < len(src_txt):
                chars.append(src_txt[i : i + 2])
                i += 2
                continue
            if ch == quote:
                return "".join(chars), i + 1
            chars.append(ch)
            i += 1
        return None

    for gd_path, gd_src in gd_files:
        clean_src = _strip_gd_comments(gd_src)
        n_src = len(clean_src)
        i = 0
        in_str: Optional[str] = None
        while i < n_src:
            ch = clean_src[i]
            if in_str:
                if ch == "\\" and i + 1 < n_src:
                    i += 2
                    continue
                if ch == in_str:
                    in_str = None
                i += 1
                continue
            if ch in ('"', "'"):
                in_str = ch
                i += 1
                continue
            if ch == "(":
                inner = _extract_paren_args(clean_src, i)
                end_paren = i + 1 + len(inner)
                if inner and end_paren < n_src and clean_src[end_paren] == ")":
                    after = clean_src[end_paren + 1 :].lstrip()
                    if after.startswith("%") and not after.startswith("%="):
                        # Check `<str1> if <cond> else <str2>` at top level of `inner`
                        s_strip = inner.strip()
                        parsed1 = _parse_gd_string_literal(s_strip, 0)
                        if parsed1 is not None:
                            s1_val, p1_end = parsed1
                            rest1 = s_strip[p1_end:].lstrip()
                            if re.match(r"^if\b", rest1):
                                # Scan `rest1` at depth=0 outside strings for `else`
                                j = 2
                                d_in = 0
                                q_in: Optional[str] = None
                                else_pos = -1
                                while j < len(rest1):
                                    rc = rest1[j]
                                    if q_in:
                                        if rc == "\\" and j + 1 < len(rest1):
                                            j += 2
                                            continue
                                        if rc == q_in:
                                            q_in = None
                                    else:
                                        if rc in ('"', "'"):
                                            q_in = rc
                                        elif rc in ("(", "[", "{"):
                                            d_in += 1
                                        elif rc in (")", "]", "}"):
                                            d_in = max(0, d_in - 1)
                                        elif d_in == 0 and rest1[j:].startswith("else") and (j == 0 or not rest1[j - 1].isalnum() and rest1[j - 1] != "_") and (j + 4 == len(rest1) or not rest1[j + 4].isalnum() and rest1[j + 4] != "_"):
                                            else_pos = j
                                            break
                                    j += 1
                                if else_pos != -1:
                                    after_else = rest1[else_pos + 4 :].lstrip()
                                    parsed2 = _parse_gd_string_literal(after_else, 0)
                                    if parsed2 is not None and after_else[parsed2[1] :].strip() == "":
                                        s2_val = parsed2[0]
                                        has_fmt1 = bool(fmt_spec_re.search(s1_val.replace("%%", "")))
                                        has_fmt2 = bool(fmt_spec_re.search(s2_val.replace("%%", "")))
                                        if has_fmt1 != has_fmt2:
                                            line_no = clean_src[:i].count("\n") + 1
                                            format_ternary_mismatch_locations.append(f"{gd_path.name}:{line_no}")
            i += 1

    if format_ternary_mismatch_locations:
        (issues if (enforce_strict or enforce_commercial) else warnings).append(
            "HD2D_FORMAT_TERNARY_MISMATCH: detected parenthesized ternary `(\"%...\" if cond else \"...\") % arg` "
            "where one branch lacks a format specifier ("
            + ", ".join(format_ternary_mismatch_locations[:6])
            + "); this crashes at runtime in Godot 4 with 'String formatting error: not all arguments converted'."
        )

    # 23. HD2D-CHAR-STYLE-01 (v8.2 — Single-Medium Character Purity / Anti Blender-Doll Style Clash):
    #     Bans rendering 2D pixel-art character sprites from blocky primitive Blender meshes (cubes/spheres/cones)
    #     alongside hand-pixelled heroes. All characters must share ONE cohesive 2D pixel-art medium.
    blender_doll_sprite_scripts: List[str] = []
    for py_p in sorted(project_root.glob("scripts/*.py")):
        if not py_p.is_file():
            continue
        py_txt = py_p.read_text(encoding="utf-8", errors="ignore")
        uses_bpy_prims = bool(
            re.search(r"bpy\.ops\.mesh\.primitive_(?:cube|uv_sphere|ico_sphere|cone|cylinder)_add", py_txt)
        )
        targets_char_sprites = bool(
            re.search(r"(?:sprites/animated|sprite_?sheet|portrait|render_sprites)", py_txt, re.IGNORECASE)
        )
        if uses_bpy_prims and targets_char_sprites:
            blender_doll_sprite_scripts.append(py_p.name)

    if blender_doll_sprite_scripts:
        (issues if (enforce_strict or enforce_commercial) else warnings).append(
            "HD2D_CHAR_BLENDER_DOLL_STYLE_CLASH: detected crude Blender primitive-mesh character sprite renderer ("
            + ", ".join(blender_doll_sprite_scripts[:4])
            + "); never mix blocky 3D primitive doll sprites with hand-pixelled 2D HD-2D heroes (HD2D-CHAR-STYLE-01)."
        )

    # 24. HD2D-ZONE-SPAWN-01 (v8.3 — Bidirectional Zone Return Spawn Parity):
    #     When >= 2 exploration scripts use `add_zone_exit_trigger`, verify entry-spawn routing exists so
    #     returning through a gate spawns the player at that gate rather than teleporting to the opposite end.
    zone_trigger_files = [
        p.name for p, src in gd_files if re.search(r"\badd_zone_exit_trigger\s*\(", _strip_gd_comments(src))
    ]
    has_zone_spawn_routing = (len(zone_trigger_files) < 2) or bool(
        re.search(r"\b(entry_spawn|spawn_point|spawn_pos|from_east|from_west|arrival_point)\b", all_gd_clean)
    )
    if not has_zone_spawn_routing:
        warnings.append(
            "HD2D_ZONE_MISSING_SPAWN_PARITY: multi-zone `add_zone_exit_trigger` scenes ("
            + ", ".join(zone_trigger_files[:4])
            + ") lack entry-spawn routing (`entry_spawn` / `from_east` / `spawn_point`); returning through a gate will spawn the player at the wrong end (HD2D-ZONE-SPAWN-01)."
        )

    # 25. HD2D-NO-DEV-CHEAT-HUD-01 (v8.3 — Commercial HUD Purity / No Dev-Skip Hotkey Buttons):
    #     Player-facing UI strings (`.text = "..."` or menu button labels) must never ship prototype
    #     dev-teleport / boss-skip cheat hotkeys like `[F1]`/`[F2]`/`[F3]` or `Skip to Boss`.
    dev_cheat_hud_locations: List[str] = []
    dev_cheat_re = re.compile(
        r"""(?:text\s*=|_make_(?:menu|primary_gold|ghost_secondary)_btn\s*\()\s*["'][^"'\n]*(?:\[F[1-9]\]|\bF[1-4]\s+(?:Boss|Skip|Debug|决战)|Skip\s+to\s+Boss|Debug\s+Teleport)[^"'\n]*["']""",
        re.IGNORECASE,
    )
    for gd_path, gd_src in gd_files:
        clean_src = _strip_gd_comments(gd_src)
        for m in dev_cheat_re.finditer(clean_src):
            line_no = clean_src[: m.start()].count("\n") + 1
            dev_cheat_hud_locations.append(f"{gd_path.name}:{line_no}")
    if dev_cheat_hud_locations:
        (issues if (enforce_strict or enforce_commercial) else warnings).append(
            "HD2D_DEV_CHEAT_HUD_EXPOSED: detected prototype dev-skip hotkey label/button in player-facing HUD ("
            + ", ".join(dev_cheat_hud_locations[:6])
            + "); remove dev cheat buttons (`[F1]`/`[F2]` boss teleports) from shipped player UI and expose Pause/Save (`[ESC]`) instead (HD2D-NO-DEV-CHEAT-HUD-01)."
        )

    # 26. HD2D-OCCLUSION-RIM-01 (v8.4 — WebGL2-Safe 2-Pass Occluded Character Silhouette Rim Highlight):
    #     When an HD-2D project mounts `HD2DAnimatedActor` / `AnimatedSprite3D` actors, verify an occluded
    #     silhouette rim pass exists (`depth_test_disabled` + `render_priority` / `hd2d_occluded_silhouette.gdshader`)
    #     so characters remain readable with a glowing rim contour when walking behind roofs, stalls, or trees.
    has_occlusion_rim_pass = (not has_animated_actors) or bool(
        any(p.name == "hd2d_occluded_silhouette.gdshader" for p in godot_dir.rglob("*.gdshader") if ".godot" not in p.parts)
        or (
            re.search(r"depth_test_disabled", all_shaders_txt)
            and re.search(r"render_priority\s*=", all_gd_clean)
        )
    )
    if not has_occlusion_rim_pass:
        warnings.append(
            "HD2D_OCCLUSION_RIM_MISSING: animated 3D sprite actors lack a WebGL2-safe occluded silhouette rim pass "
            "(`hd2d_occluded_silhouette.gdshader` + 2-pass `render_priority`); characters will vanish invisibly behind stalls/roofs/trees (HD2D-OCCLUSION-RIM-01)."
        )

    # 27. HD2D-MOBILE-RESPONSIVE-01 (v8.4 — Responsive Mobile Portrait/Landscape HUD & Clean Touch Ergonomics):
    #     When mobile touch support is enabled, verify responsive `size_changed` HUD/camera adaptation exists
    #     and mobile touch overlays do not expose prototype dev quick-jump buttons (`quick_battle_pressed`).
    has_mobile_responsive_hud = (not has_mobile_touch_support) or bool(
        re.search(r"size_changed\.connect\s*\(", all_gd_clean)
        and re.search(r"(?:_apply_responsive_|_update_responsive_layout|_update_viewport_framing)", all_gd_clean)
    )
    mobile_touch_dev_clutter = bool(
        re.search(r"\bquick_battle_pressed\b", all_gd_clean)
    )
    if not has_mobile_responsive_hud:
        warnings.append(
            "HD2D_MOBILE_HUD_NOT_RESPONSIVE: mobile touch project lacks `size_changed` responsive HUD/camera clamping "
            "(portrait phone panels will clip or overlap; wire `_apply_responsive_hud` per HD2D-MOBILE-RESPONSIVE-01)."
        )
    if mobile_touch_dev_clutter:
        (issues if (enforce_strict or enforce_commercial) else warnings).append(
            "HD2D_MOBILE_TOUCH_DEV_CLUTTER: mobile touch overlay exposes prototype quick-jump boss shortcut (`quick_battle_pressed`); "
            "keep mobile touch cluster clean with Interact + Menu/Save only (HD2D-MOBILE-RESPONSIVE-01)."
        )

    # 28. HD2D-WEATHER-SYS-01 & HD2D-WEATHER-PARTICLES-01 (v8.5/v8.7 — Dynamic Multi-State Weather & Particle Craft):
    #     Verifies outdoor HD-2D scenes wire a coupled multi-state weather controller AND proper particle craft
    #     (wind-slanted precipitation via `slant_rad`, flat expanding ground ripple rings, and curve-driven snow/foliage).
    has_dynamic_weather_system = bool(
        re.search(r"\bHD2DWeatherController\b", all_gd_clean)
        or (
            re.search(r"\btrigger_lightning_strike\b", all_gd_clean)
            and re.search(r"\bget_wind_sway\b", all_gd_clean)
        )
    )
    has_weather_particle_craft = (not has_dynamic_weather_system) or bool(
        re.search(r"\bslant_rad\b", all_shaders_txt)
        and re.search(r"\bscale_amount_curve\b", all_gd_clean)
    )
    if has_move_input and not has_dynamic_weather_system:
        warnings.append(
            "HD2D_WEATHER_SYSTEM_STATIC: outdoor exploration lacks a dynamic multi-state weather controller "
            "(`HD2DWeatherController` with wind/rain/thunder-lightning/snow + live wind-sway coupling per HD2D-WEATHER-SYS-01)."
        )
    if has_dynamic_weather_system and not has_weather_particle_craft:
        warnings.append(
            "HD2D_WEATHER_PARTICLE_CRAFT_MISSING: dynamic weather lacks wind-slanted rain (`slant_rad`) and curve-driven "
            "ground ripples / crystalline snow (`scale_amount_curve`); upgrade `hd2d_vfx_particle.gdshader` & `HD2DParticleVFXKit` (HD2D-WEATHER-PARTICLES-01)."
        )

    # 29. HD2D-WEATHER-INTERACTION-01 (v8.8 — Bidirectional Weather ↔ Ground Puddle & Character Physical Coupling):
    #     When an HD-2D project combines a dynamic weather controller with animated actors, verify weather couples to
    #     BOTH environment ground water (`hd2d_rain_puddle.gdshader` / `add_puddle_zone`) AND character physical state
    #     (`hd2d_actor_weather.gdshader` / `snow_frost` + `is_position_sheltered` shelter drying & wet clothes).
    has_weather_ground_puddles = (not has_dynamic_weather_system) or bool(
        any(p.name == "hd2d_rain_puddle.gdshader" for p in godot_dir.rglob("*.gdshader") if ".godot" not in p.parts)
        or re.search(r"\badd_puddle_zone\b", all_gd_clean)
    )
    has_weather_character_coupling = (not (has_dynamic_weather_system and has_animated_actors)) or bool(
        (
            any(p.name == "hd2d_actor_weather.gdshader" for p in godot_dir.rglob("*.gdshader") if ".godot" not in p.parts)
            or re.search(r"\bsnow_frost\b", all_shaders_txt)
        )
        and re.search(r"\bis_position_sheltered\b", all_gd_clean)
    )
    if has_dynamic_weather_system and has_animated_actors and (
        not has_weather_ground_puddles or not has_weather_character_coupling
    ):
        warnings.append(
            "HD2D_WEATHER_WORLD_CHAR_UNCOUPLED: dynamic weather is detached from ground puddles or character physical state "
            "(wire `hd2d_rain_puddle.gdshader` + `add_puddle_zone` AND `hd2d_actor_weather.gdshader` + `is_position_sheltered` per HD2D-WEATHER-INTERACTION-01)."
        )

    # 30. HD2D-DAYNIGHT-WATER-REFLECTION-01 (v8.9 — Day/Night Cycle, Planar Puddle Reflections & Translucent Clear Water):
    has_day_night_cycle = (not (has_dynamic_weather_system and has_animated_actors)) or bool(
        re.search(r"\b(cycle_time_of_day|set_time_of_day)\b", all_gd_clean)
    )
    has_planar_puddle_reflection = (not (has_weather_ground_puddles and has_dynamic_weather_system and has_animated_actors)) or bool(
        re.search(r"\bplanar_refl_tex\b", all_shaders_txt)
        and re.search(r"\bSubViewport\b", all_gd_clean)
    )
    water_shader_paths = [
        p for p in godot_dir.rglob("hd2d_water.gdshader") if ".godot" not in p.parts
    ]
    has_translucent_clear_water = True
    if water_shader_paths:
        w_txt = "\n".join(p.read_text(encoding="utf-8", errors="ignore") for p in water_shader_paths)
        has_water_alpha = bool(re.search(r"\bALPHA\s*=", w_txt))
        has_riverbed_caustics = bool(
            any(p.name == "hd2d_riverbed_caustics.gdshader" for p in godot_dir.rglob("*.gdshader") if ".godot" not in p.parts)
            or re.search(r"\bcaustic", all_shaders_txt, re.IGNORECASE)
        )
        has_translucent_clear_water = has_water_alpha and has_riverbed_caustics
    if has_dynamic_weather_system and has_animated_actors and not has_day_night_cycle:
        warnings.append(
            "HD2D_DAY_NIGHT_CYCLE_MISSING: dynamic outdoor exploration lacks a Day/Night time-of-day cycle "
            "(`set_time_of_day` / `cycle_time_of_day` with diegetic lamp/window switching per HD2D-DAYNIGHT-WATER-REFLECTION-01)."
        )
    if has_weather_ground_puddles and has_dynamic_weather_system and has_animated_actors and not has_planar_puddle_reflection:
        warnings.append(
            "HD2D_PUDDLE_PLANAR_REFLECTION_MISSING: rain puddles lack real-time upside-down planar mirror reflections "
            "(`SubViewport` Layer-1 reflection camera + `planar_refl_tex` per HD2D-DAYNIGHT-WATER-REFLECTION-01)."
        )
    if water_shader_paths and not has_translucent_clear_water:
        warnings.append(
            "HD2D_WATER_OPAQUE_MURKY: `hd2d_water.gdshader` is opaque (`ALPHA` missing) or lacks submerged riverbed caustics "
            "(`hd2d_riverbed_caustics.gdshader`); render crystal-clear translucent water over a sculpted riverbed (HD2D-DAYNIGHT-WATER-REFLECTION-01)."
        )

    # 31. HD2D-ROOF-CUTAWAY-01 (v8.10–v8.11 — Ban Jarring Roof Scale-Shrink & Require Opaque Shader Cutaway):
    #     Tweening or clamping a roof node's `scale` to ~0.01 breaks immersion like a cartoon balloon;
    #     instead, outdoor diorama buildings with `.glb` landmarks must use an opaque-pass spatial shader
    #     cutaway (`hd2d_roof_cutaway.gdshader` + `HD2DRoofCutawayController` / `cutaway_amount`).
    roof_scale_shrink_files: List[str] = []
    roof_scale_re = re.compile(
        r"""(?:tween_property\s*\([^,\n]*roof[^,\n]*,\s*["']scale["']|\b\w*roof\w*\.scale\s*=\s*Vector3)""",
        re.IGNORECASE,
    )
    for gd_path, gd_src in gd_files:
        clean_src = _strip_gd_comments(gd_src)
        if roof_scale_re.search(clean_src):
            roof_scale_shrink_files.append(gd_path.name)
    if roof_scale_shrink_files:
        (issues if (enforce_strict or enforce_commercial) else warnings).append(
            "HD2D_ROOF_SCALE_SHRINK_BANNED: detected jarring roof scale-shrink/inflate animation ("
            + ", ".join(roof_scale_shrink_files[:4])
            + "); never scale roof meshes — use stationary opaque-pass radial cutaway shader (`hd2d_roof_cutaway.gdshader` + `HD2DRoofCutawayController`) (HD2D-ROOF-CUTAWAY-01)."
        )

    has_roof_cutaway_shader = (not (glb_count >= 2 and has_move_input)) or bool(
        any(p.name == "hd2d_roof_cutaway.gdshader" for p in godot_dir.rglob("*.gdshader") if ".godot" not in p.parts)
        or (re.search(r"\bHD2DRoofCutawayController\b", all_gd_clean) and re.search(r"\bcutaway_amount\b", all_shaders_txt))
    )
    if glb_count >= 2 and has_move_input and not has_roof_cutaway_shader:
        warnings.append(
            "HD2D_ROOF_CUTAWAY_MISSING: outdoor diorama exploration with `.glb` buildings lacks an architectural roof cutaway shader "
            "(`hd2d_roof_cutaway.gdshader` + `HD2DRoofCutawayController` with hysteresis AABB & IGN radial wipe per HD2D-ROOF-CUTAWAY-01)."
        )

    # 32. HD2D-GDSCRIPT-TYPED-ARR-01 (v8.12 — Ban Runtime-Crashing Typed-Array Ternary Assignments):
    #     In Godot 4 GDScript, `var x: Array[T] = [...] if cond else [...]` passes static parse checks
    #     but crashes at runtime because ternary expressions infer untyped `Array`.
    typed_array_ternary_locations: List[str] = []
    typed_arr_tern_re = re.compile(r":\s*Array\[[^\]]+\]\s*=\s*[^\n]*\bif\b[^\n]*\belse\b")
    for gd_path, gd_src in gd_files:
        clean_src = _strip_gd_comments(gd_src)
        for line_no, ln in enumerate(clean_src.splitlines(), 1):
            if typed_arr_tern_re.search(ln):
                typed_array_ternary_locations.append(f"{gd_path.name}:{line_no}")
    if typed_array_ternary_locations:
        (issues if (enforce_strict or enforce_commercial) else warnings).append(
            "HD2D_TYPED_ARRAY_TERNARY_CRASH: detected typed `Array[T] = ... if ... else ...` assignment ("
            + ", ".join(typed_array_ternary_locations[:6])
            + "); Godot 4 ternary expressions evaluate to untyped `Array` and crash at runtime. Assign via `if/else` block or untyped `Array` (HD2D-GDSCRIPT-TYPED-ARR-01)."
        )

    # 33. HD2D-BATTLE-FLOOR-01 (v8.12 — Calm Organic Battle Arena Ground):
    #     Battle scripts should use calm dusty/sandstone arena floors (`px_sanctum_floor` / `px_cavern_floor`),
    #     never high-frequency town cobblestone (`px_stone_flag`) that competes with 2D battle sprites.
    battle_brick_floor_files: List[str] = []
    for gd_path, gd_src in gd_files:
        clean_src = _strip_gd_comments(gd_src)
        if re.search(r"\b(weakness|revealed_weaknesses|boost_level|shield_break)\b", clean_src):
            uses_cobble = bool(re.search(r"px_stone_flag", clean_src))
            uses_calm_floor = bool(re.search(r"(px_sanctum_floor|px_cavern_floor|arena_floor)", clean_src, re.IGNORECASE))
            if uses_cobble and not uses_calm_floor:
                battle_brick_floor_files.append(gd_path.name)
    if battle_brick_floor_files:
        warnings.append(
            "HD2D_BATTLE_ARENA_BRICK_FLOOR: combat arena script loads town cobblestone `px_stone_flag` instead of calm organic ground "
            "(" + ", ".join(battle_brick_floor_files[:4]) + "); use `px_sanctum_floor.png` or `px_cavern_floor.png` so fighters & shadows read cleanly (HD2D-BATTLE-FLOOR-01)."
        )

    # 34. HD2D-OVERWORLD-CAM-FRAMING-01 (v8.12 — Establishing Town Diorama Camera Distance):
    #     Town overworld scenes using `HD2DCameraRig.configure_mode("overworld", ...)` should keep camera distance >= 18.0m
    #     so building curved roofs, bridge span, canal water, and horizon sky all frame cohesively without tight cropping.
    tight_overworld_cam_files: List[str] = []
    ow_cam_re = re.compile(r"""configure_mode\s*\(\s*["']overworld["']\s*,\s*-?[0-9.]+\s*,\s*[0-9.]+\s*,\s*([0-9.]+)""")
    for gd_path, gd_src in gd_files:
        clean_src = _strip_gd_comments(gd_src)
        for m in ow_cam_re.finditer(clean_src):
            if float(m.group(1)) < 18.0:
                tight_overworld_cam_files.append(f"{gd_path.name}(dist={m.group(1)})")
    if tight_overworld_cam_files:
        warnings.append(
            "HD2D_TOWN_CAM_TOO_TIGHT: overworld camera distance < 18.0m ("
            + ", ".join(tight_overworld_cam_files[:4])
            + "); recommend dist >= 19.5m and pitch ~ -21.5 deg so curved roofs, bridge, river & sky horizon all frame together (HD2D-OVERWORLD-CAM-FRAMING-01)."
        )

    # 35. HD2D-MULTI-SCENE-DEDUP-01 (v8.13 — Data-Driven Multi-Chapter Consolidation):
    #     Detect copy-pasted numbered/chaptered scene script clones (e.g., `overworld_1.gd` + `overworld_2.gd` or
    #     `battle_ch1.gd` + `battle_ch2.gd`). Multi-chapter games should use ONE parameterized scene script per
    #     architectural archetype driven by a declarative chapter registry.
    duplicate_scene_clone_files: List[str] = []
    clone_groups: Dict[str, List[str]] = {}
    scene_clone_re = re.compile(r"^([a-z][a-z0-9_]*?)(?:_?(?:ch|chapter|act|stage|zone|level)?_?)(\d+)$", re.IGNORECASE)
    for gd_path, _gd_src in gd_files:
        stem = gd_path.stem
        if stem.startswith("test_") or stem.startswith("hd2d_"):
            continue
        m_clone = scene_clone_re.match(stem)
        if m_clone:
            base_stem = m_clone.group(1).rstrip("_").lower()
            if len(base_stem) >= 3:
                clone_groups.setdefault(base_stem, []).append(gd_path.name)
    for _base, fnames in sorted(clone_groups.items()):
        if len(fnames) >= 2:
            duplicate_scene_clone_files.extend(sorted(fnames))
    if duplicate_scene_clone_files:
        warnings.append(
            "HD2D_DUPLICATE_SCENE_CLONE_RISK: detected numbered/chaptered duplicate scene script clones ("
            + ", ".join(duplicate_scene_clone_files[:6])
            + "); consolidate into ONE parameterized scene engine driven by a declarative ChapterRegistry (HD2D-MULTI-SCENE-DEDUP-01)."
        )

    # 36. HD2D-TEXEL-UNIFY-01 (v8.13 — Cross-Source 8-Dir Party Texel & Scale Unification):
    #     Across all 8-direction locomotion actors (`walk_s/n/e/w/ne/nw/se/sw` in `*_anim_meta.json`),
    #     enforce consistent pixel cell height (`max_h / min_h <= 1.85`) so merged multi-chapter rosters
    #     stand side-by-side without mixel or scale mismatch.
    dir8_actor_heights: Dict[str, int] = {}
    _req_dir8_keys = ("walk_s", "walk_n", "walk_e", "walk_w", "walk_ne", "walk_nw", "walk_se", "walk_sw")
    for meta_p in meta_files:
        try:
            mdata = json.loads(meta_p.read_text(encoding="utf-8", errors="ignore"))
        except Exception:
            continue
        anims = mdata.get("animations")
        if not isinstance(anims, dict) or not all(k in anims for k in _req_dir8_keys):
            continue
        hs: List[int] = []
        for k in _req_dir8_keys:
            ameta = anims.get(k)
            if isinstance(ameta, dict):
                for reg in ameta.get("regions", []):
                    if isinstance(reg, dict) and int(reg.get("h", 0)) > 0:
                        hs.append(int(reg["h"]))
        if hs:
            hs.sort()
            dir8_actor_heights[meta_p.stem] = hs[len(hs) // 2]
    party_scale_height_ratio = 1.0
    if len(dir8_actor_heights) >= 2:
        min_h = min(dir8_actor_heights.values())
        max_h = max(dir8_actor_heights.values())
        if min_h > 0:
            party_scale_height_ratio = round(float(max_h) / float(min_h), 3)
    if party_scale_height_ratio > 1.85:
        (issues if enforce_strict else warnings).append(
            f"HD2D_PARTY_SCALE_MISMATCH: 8-dir playable actor cell heights diverge by {party_scale_height_ratio:.2f}x (> 1.85x) "
            f"across {dict(sorted(dir8_actor_heights.items()))}; normalize merged sheets to a unified texel height before packing (HD2D-TEXEL-UNIFY-01)."
        )

    # 37. HD2D-ROOM-FRONT-CUTAWAY-01 (v8.14 — Dollhouse Front-Wall + Roof Cutaway for Enterable Rooms):
    #     When an HD-2D project uses `HD2DRoofCutawayController`, verify it supports dissolving BOTH
    #     the roof AND camera-facing front facade (`register_building_cutaway`) so stepping inside
    #     buildings gives an unobstructed cross-section view of the interior.
    uses_roof_cutaway_ctrl = bool(re.search(r"\bHD2DRoofCutawayController\b", all_gd_clean))
    has_room_front_wall_cutaway = (not uses_roof_cutaway_ctrl) or bool(
        re.search(r"\bregister_building_cutaway\b", all_gd_clean)
    )
    if uses_roof_cutaway_ctrl and not has_room_front_wall_cutaway:
        warnings.append(
            "HD2D_ROOM_FRONT_WALL_OPAQUE: `HD2DRoofCutawayController` only hides roof meshes without dissolving camera-facing front walls; "
            "wire `register_building_cutaway(...)` so stepping inside reveals a clear dollhouse interior (HD2D-ROOM-FRONT-CUTAWAY-01)."
        )

    # 38. HD2D-MOBILE-THERMAL-GOV-01 (v8.14 — Mobile Thermal Governor & Frustum-Safe Actor Follow):
    #     Projects with `HD2DMobileTouchOverlay` + `HD2DCameraRig` + `HD2DWeatherController` should cap
    #     mobile frame rate (`Engine.max_fps`), cull inactive daytime/mobile reflection & light overhead
    #     (`UPDATE_DISABLED` / `mobile_fast_mode`), and enforce frustum-safe actor containment
    #     (`_clamp_focus_to_keep_actor_on_screen` / `set_follow_actor`) so heroes never walk off-screen on phones.
    uses_full_hd2d_mobile_stack = bool(
        re.search(r"\bHD2DMobileTouchOverlay\b", all_gd_clean)
        and re.search(r"\bHD2DCameraRig\b", all_gd_clean)
        and re.search(r"\bHD2DWeatherController\b", all_gd_clean)
    )
    has_mobile_thermal_gov = (not uses_full_hd2d_mobile_stack) or bool(
        re.search(r"\bEngine\.max_fps\b", all_gd_clean)
        and re.search(r"\bUPDATE_DISABLED\b", all_gd_clean)
        and re.search(r"\b(?:set_follow_actor|_clamp_focus_to_keep_actor_on_screen)\b", all_gd_clean)
    )
    if uses_full_hd2d_mobile_stack and not has_mobile_thermal_gov:
        warnings.append(
            "HD2D_MOBILE_THERMAL_OR_FRUSTUM_MISSING: mobile HD-2D stack lacks thermal FPS/reflection governance "
            "(`Engine.max_fps`, `SubViewport.UPDATE_DISABLED`) or frustum-safe mobile camera containment (`set_follow_actor`); "
            "update runtime kits per HD2D-MOBILE-THERMAL-GOV-01."
        )

    return {
        "hd2d_godot_ok": len(issues) == 0,
        "godot_dir": str(godot_dir),
        "glb_assets_count": glb_count,
        "gd_scripts_count": len(gd_texts),
        "shaders_count": len(shader_texts),
        "has_nearest_filter": has_nearest,
        "has_matte_roughness": has_matte_roughness,
        "clay_sphere_tree_detected": clay_sphere_tree,
        "camera_pitch_deg": pitch_matches,
        "camera_fov_deg": fov_matches,
        "has_roof_dissolve_or_rim": has_roof_or_rim,
        "has_tilt_shift_dof": has_dof,
        "has_battle_focus_rack": has_focus_rack,
        "has_break_and_boost": has_break_boost,
        "has_surface_footsteps": has_footsteps,
        "has_animated_actors": has_animated_actors,
        "proc_block_actor_detected": has_proc_block_actor,
        "has_adaptive_bgm": has_adaptive_bgm,
        "has_3d_combat_juice": has_3d_combat_juice,
        "has_title_flow": has_title_flow,
        "unsafe_export_io_detected": bad_export_io,
        "has_bundled_cjk_font": has_bundled_cjk_font,
        "has_story_arc": has_story_arc,
        "has_character_portraits": has_character_portraits,
        "portrait_assets_count": len(portrait_files),
        "has_8dir_locomotion": has_8dir_locomotion,
        "dir8_actors_count": dir8_actors,
        "oversized_atlases": oversized_atlases,
        "has_dynamic_pov": has_dynamic_pov,
        "has_storyboard_doc": has_storyboard_doc,
        "has_pbr_pixel_normals": has_pbr_pixel_normals,
        "has_volumetric_lighting": has_volumetric_lighting,
        "has_horizon_backdrop": has_horizon_backdrop,
        "has_bridge_surface_parity": has_bridge_surface_parity,
        "has_shader_combat_vfx": has_shader_combat_vfx,
        "vfx_shader_count": len(vfx_shader_files),
        "coord_wall_files": coord_wall_files,
        "has_zero_invisible_walls_physics": has_zero_invisible_walls_physics,
        "has_mobile_touch_support": has_mobile_touch_support,
        "has_mobile_web_perf_and_scale": has_mobile_web_perf_and_scale,
        "has_web_wav_fast_path": has_web_wav_fast_path,
        "has_env_tex_aa": has_env_tex_aa,
        "bare_env_nearest_files": bare_env_nearest_files,
        "env_tex_imports_missing_mips": env_tex_imports_missing_mips,
        "has_walkable_path_affordance": has_walkable_path_affordance,
        "has_side_walk_stride_alternation": has_side_walk_stride_alternation,
        "frozen_side_walk_actors": frozen_side_walk_actors,
        "has_sdf_particle_shader": has_sdf_particle_shader,
        "has_layered_hurt_particles": has_layered_hurt_particles,
        "raw_cube_ambient_particles": raw_cube_ambient_particles,
        "has_anim_integrity": has_anim_integrity,
        "anim_integrity_errors": anim_integrity_errors,
        "npc_clone_reuse_detected": npc_clone_reuse_detected,
        "distinct_spriteframes_count": distinct_spriteframes_count,
        "min_ui_font_size": min_ui_font_size,
        "small_font_locations": small_font_locations,
        "emoji_glyph_locations": emoji_glyph_locations,
        "format_ternary_mismatch_locations": format_ternary_mismatch_locations,
        "blender_doll_sprite_scripts": blender_doll_sprite_scripts,
        "has_zone_spawn_routing": has_zone_spawn_routing,
        "dev_cheat_hud_locations": dev_cheat_hud_locations,
        "has_occlusion_rim_pass": has_occlusion_rim_pass,
        "has_mobile_responsive_hud": has_mobile_responsive_hud,
        "mobile_touch_dev_clutter": mobile_touch_dev_clutter,
        "has_dynamic_weather_system": has_dynamic_weather_system,
        "has_weather_particle_craft": has_weather_particle_craft,
        "has_weather_ground_puddles": has_weather_ground_puddles,
        "has_weather_character_coupling": has_weather_character_coupling,
        "has_day_night_cycle": has_day_night_cycle,
        "has_planar_puddle_reflection": has_planar_puddle_reflection,
        "has_translucent_clear_water": has_translucent_clear_water,
        "roof_scale_shrink_files": roof_scale_shrink_files,
        "has_roof_cutaway_shader": has_roof_cutaway_shader,
        "typed_array_ternary_locations": typed_array_ternary_locations,
        "battle_brick_floor_files": battle_brick_floor_files,
        "tight_overworld_cam_files": tight_overworld_cam_files,
        "duplicate_scene_clone_files": duplicate_scene_clone_files,
        "party_scale_height_ratio": party_scale_height_ratio,
        "has_room_front_wall_cutaway": has_room_front_wall_cutaway,
        "has_mobile_thermal_gov": has_mobile_thermal_gov,
        "missing_docs": missing_docs,
        "has_save_load": has_save_load,
        "has_gamepad": has_gamepad,
        "issues": issues,
        "warnings": warnings,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="LUDUS-HARNESS v8.0 Godot 4 HD-2D, Zero-Invisible-Walls, Anti-Aliasing, Particle Craft & Steam Readiness Gate")
    ap.add_argument("--project-root", required=True)
    ap.add_argument("--strict", action="store_true")
    ap.add_argument("--commercial", action="store_true", help="Enforce commercial & Zero-Invisible-Walls physics checks as hard errors.")
    args = ap.parse_args()
    res = audit_hd2d_godot_project(
        Path(args.project_root),
        enforce_strict=args.strict,
        enforce_commercial=args.commercial,
    )
    print(json.dumps(res, indent=2, ensure_ascii=False))
    return 0 if res["hd2d_godot_ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
