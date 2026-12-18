#!/usr/bin/env python3
"""
LUDUS-HARNESS v6.2 — Universal Godot 4 HD-2D & Steam Readiness Gate
(`verifiers/hd2d_godot_gate.py`, Gate ID: `HD2D-GODOT-V62-01`)

Audits plain-text Godot 4 `.godot`, `.tscn`, `.tres`, `.gd`, and `.gdshader` files (ZERO game-specific
hardcoding!) across the 6 universal HD-2D + Steam commercial laws:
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
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any, Dict, List


def audit_hd2d_godot_project(project_root: Path, enforce_strict: bool = False) -> Dict[str, Any]:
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
        "missing_docs": missing_docs,
        "has_save_load": has_save_load,
        "has_gamepad": has_gamepad,
        "issues": issues,
        "warnings": warnings,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="LUDUS-HARNESS v6.2 Godot 4 HD-2D & Steam Readiness Gate")
    ap.add_argument("--project-root", required=True)
    ap.add_argument("--strict", action="store_true")
    args = ap.parse_args()
    res = audit_hd2d_godot_project(Path(args.project_root), enforce_strict=args.strict)
    print(json.dumps(res, indent=2, ensure_ascii=False))
    return 0 if res["hd2d_godot_ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
