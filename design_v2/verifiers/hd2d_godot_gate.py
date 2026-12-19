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
from typing import Any, Dict, List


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
                if re.search(r"\b(sp|sprite|actor|billboard|icon)\w*\.texture_filter\b", line, re.IGNORECASE):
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
