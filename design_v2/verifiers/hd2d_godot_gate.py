#!/usr/bin/env python3
"""
LUDUS-HARNESS v6.4 — Universal Godot 4 HD-2D & Steam Readiness Gate
(`verifiers/hd2d_godot_gate.py`, Gate ID: `HD2D-GODOT-V64-01`)

Audits plain-text Godot 4 `.godot`, `.tscn`, `.tres`, `.gd`, and `.gdshader` files (ZERO game-specific
hardcoding!) across the universal HD-2D + Steam commercial laws:
  1. `HD2D-MAT-01`: Nearest-neighbor pixel filtering (`default_texture_filter=0` or `filter_nearest`)
     AND matte environment roughness (`roughness >= 0.92`, banning plastic low-roughness sheen!).
  2. `HD2D-FOLIAGE-01`: Anti-clay-sphere foliage discipline (checks for curved/card foliage or `.glb`
     trees without raw `SphereMesh` tree canopies).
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
    gd_texts: List[str] = []
    tres_texts: List[str] = []
    shader_texts: List[str] = []

    for p in sorted(godot_dir.rglob("*")):
        if not p.is_file() or ".godot" in p.parts:
            continue
        suf = p.suffix.lower()
        if suf == ".gd":
            gd_texts.append(p.read_text(encoding="utf-8", errors="ignore"))
        elif suf in {".tres", ".tscn"}:
            tres_texts.append(p.read_text(encoding="utf-8", errors="ignore"))
        elif suf == ".gdshader":
            shader_texts.append(p.read_text(encoding="utf-8", errors="ignore"))

    all_gd = "\n".join(gd_texts)
    all_tres = "\n".join(tres_texts)
    all_shaders = "\n".join(shader_texts)
    all_code = proj_txt + "\n" + all_gd + "\n" + all_tres + "\n" + all_shaders

    # 1. HD2D-MAT-01: Nearest texture filtering & matte roughness (>= 0.92)
    has_nearest = bool(
        re.search(r"default_texture_filter\s*=\s*0|filter_nearest|TEXTURE_FILTER_NEAREST|BaseMaterial3D\.TEXTURE_FILTER_NEAREST", all_code)
    )
    rough_vals = [float(m.group(1)) for m in re.finditer(r"roughness\s*=\s*([0-9]*\.?[0-9]+)", all_gd + "\n" + all_tres)]
    has_matte_roughness = any(r >= 0.92 for r in rough_vals)
    plastic_roughness = [r for r in rough_vals if 0.05 < r < 0.72]

    if not has_nearest:
        issues.append("HD2D_MAT_MISSING_NEAREST_FILTER: set `textures/canvas_textures/default_texture_filter=0` and `TEXTURE_FILTER_NEAREST` for crisp pixel art.")
    if not has_matte_roughness:
        (issues if enforce_strict else warnings).append("HD2D_MAT_MISSING_MATTE_ROUGHNESS: set environment 3D material `roughness >= 0.95` to eliminate cheap plastic sheen.")
    if len(plastic_roughness) >= 3:
        warnings.append(f"HD2D_MAT_PLASTIC_SHEEN_RISK: found {len(plastic_roughness)} low-roughness values ({plastic_roughness[:4]}); keep HD-2D terrain/buildings matte.")

    # 2. HD2D-FOLIAGE-01: Ban clay-ball SphereMesh trees; verify .glb or leaf-card foliage
    clay_sphere_tree = bool(re.search(r"(?:tree|canopy|foliage)[\s\S]{0,160}?SphereMesh", all_code, re.IGNORECASE))
    glb_count = len(list(godot_dir.rglob("*.glb")))
    if clay_sphere_tree:
        issues.append("HD2D_FOLIAGE_CLAY_SPHERE_BANNED: detected SphereMesh tree canopy; use Blender curved bowl-shaped pixel-leaf alpha-scissor cards (`blender_hd2d_asset_foundry.py`).")

    # 3. HD2D-CAM-01: Fixed pitch (-35..-22 deg), telephoto FOV (18..32), roof dissolve / gold occlusion rim
    pitch_matches = [float(m.group(1)) for m in re.finditer(r"pitch_degrees\s*:?=\s*(-?[0-9]+\.?[0-9]*)", all_gd)]
    fov_matches = [float(m.group(1)) for m in re.finditer(r"(?:default_fov|fov)\s*:?=\s*([0-9]+\.?[0-9]*)", all_gd)]
    pitch_ok = bool(pitch_matches) and all(-36.0 <= p <= -20.0 for p in pitch_matches)
    fov_ok = bool(fov_matches) and any(18.0 <= f <= 34.0 for f in fov_matches)
    has_roof_or_rim = bool(re.search(r"(roof_dissolve|dissolve|occluded_silhouette|silhouette_rim|fade_roof|Roof)", all_code, re.IGNORECASE))

    if not pitch_ok:
        (issues if enforce_strict else warnings).append(
            f"HD2D_CAM_PITCH_OUT_OF_RANGE: detected pitch_degrees={pitch_matches}; lock HD-2D camera pitch within [-35, -22] deg so 2D sprites never flatten."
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
    has_custom_font_cfg = bool(re.search(r"custom_font\s*=\s*\"res://[^\"]+\.(?:ttf|otf|woff2?)\"", proj_txt, re.IGNORECASE))
    bundled_font_files = [
        p for p in godot_dir.rglob("*")
        if p.is_file() and ".godot" not in p.parts and p.suffix.lower() in {".ttf", ".otf", ".woff", ".woff2"}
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
        "missing_docs": missing_docs,
        "has_save_load": has_save_load,
        "has_gamepad": has_gamepad,
        "issues": issues,
        "warnings": warnings,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="LUDUS-HARNESS v6.4 Godot 4 HD-2D & Steam Readiness Gate")
    ap.add_argument("--project-root", required=True)
    ap.add_argument("--strict", action="store_true")
    ap.add_argument("--commercial", action="store_true", help="Enforce v6.4 commercial polish checks (HD2D-AUDIO-01, HD2D-JUICE-01) as hard errors.")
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
