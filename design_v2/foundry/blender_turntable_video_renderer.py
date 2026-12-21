#!/usr/bin/env python3
"""
LUDUS-HARNESS v8.5 — Universal 360° Studio Turntable & Action Showcase Video Renderer
(`foundry/blender_turntable_video_renderer.py`)

100% declarative & game-agnostic. Driven purely by any `gltf_humanoid_v3` `*.character.json`
spec (with optional `turntable_showcase` directives for role-specific poses & showcase clips).
Generates:
  1. `<name>_360_turnaround_8view.png` — Studio 8-angle turnaround sheet (top row) +
     all outfits side-by-side & 6 declarative 3D action poses (bottom row).
  2. `<name>_360_turntable.mp4` — 1280x720 24fps H.264 showcase video:
       - 0-3s (72f): Smooth 360° turntable of all outfits side-by-side (evaluating spec `idle`)
       - 3-6s (72f): Smooth 360° orbit across `turntable_showcase.orbit_clips` (default `walk`, `run`)
       - 6-9s (72f): Side-view 4-clip action showcase (`turntable_showcase.video_clips`)

Usage:
  python3 design_v2/foundry/blender_turntable_video_renderer.py \\
    --spec path/to/actor.character.json \\
    --out-sheet path/to/actor_360_turnaround_8view.png \\
    --out-video path/to/actor_360_turntable.mp4
"""
from __future__ import annotations

import argparse
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


def _find_blender() -> str:
    env_bin = os.environ.get("BLENDER_BIN")
    if env_bin and Path(env_bin).is_file():
        return env_bin
    found = shutil.which("blender")
    if found:
        return found
    for cand in (
        "/opt/homebrew/bin/blender",
        "/usr/local/bin/blender",
        "/Applications/Blender.app/Contents/MacOS/Blender",
    ):
        try:
            if Path(cand).is_file():
                return cand
        except OSError:
            continue
    raise FileNotFoundError("Blender executable not found.")


def _find_ffmpeg() -> str:
    found = shutil.which("ffmpeg")
    if found:
        return found
    for cand in ("/opt/homebrew/bin/ffmpeg", "/usr/local/bin/ffmpeg", "/usr/bin/ffmpeg"):
        if Path(cand).is_file():
            return cand
    raise FileNotFoundError("ffmpeg executable not found.")


def _setup_studio_scene(
    *,
    bg_rgb: Tuple[float, float, float],
    res_x: int,
    res_y: int,
    samples: int = 10,
) -> Tuple[Any, Any]:
    import bpy
    from mathutils import Vector

    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = samples
    sc.cycles.use_adaptive_sampling = True
    sc.cycles.adaptive_threshold = 0.04
    sc.cycles.use_denoising = True
    sc.cycles.max_bounces = 2 if samples >= 10 else 1
    sc.cycles.diffuse_bounces = 1
    sc.cycles.glossy_bounces = 1
    sc.cycles.transparent_max_bounces = 1
    sc.render.use_persistent_data = True
    sc.render.film_transparent = False
    sc.render.resolution_x = res_x
    sc.render.resolution_y = res_y
    sc.render.resolution_percentage = 100
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGB"
    sc.render.image_settings.color_depth = "8"
    sc.render.image_settings.compression = 15
    sc.view_settings.view_transform = "AgX"
    try:
        sc.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        pass
    sc.view_settings.exposure = 0.25

    world = bpy.data.worlds.new("StudioWorld")
    sc.world = world
    if getattr(world, "node_tree", None) is None and hasattr(world, "use_nodes"):
        world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    w_out = nt.nodes.new("ShaderNodeOutputWorld")
    w_bg = nt.nodes.new("ShaderNodeBackground")
    w_bg.inputs["Color"].default_value = (bg_rgb[0], bg_rgb[1], bg_rgb[2], 1.0)
    w_bg.inputs["Strength"].default_value = 0.85
    nt.links.new(w_bg.outputs["Background"], w_out.inputs["Surface"])

    # Studio shadow-catching floor disc
    bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=3.5, depth=0.04, location=(0.0, 0.0, -0.021))
    floor = bpy.context.active_object
    floor.name = "StudioFloor"
    fmat = bpy.data.materials.new("StudioFloorMat")
    if getattr(fmat, "node_tree", None) is None and hasattr(fmat, "use_nodes"):
        fmat.use_nodes = True
    fnt = fmat.node_tree
    fnt.nodes.clear()
    fo = fnt.nodes.new("ShaderNodeOutputMaterial")
    fbsdf = fnt.nodes.new("ShaderNodeBsdfPrincipled")
    fbsdf.inputs["Base Color"].default_value = (bg_rgb[0] * 0.88, bg_rgb[1] * 0.88, bg_rgb[2] * 0.90, 1.0)
    fbsdf.inputs["Roughness"].default_value = 0.62
    fnt.links.new(fbsdf.outputs["BSDF"], fo.inputs["Surface"])
    floor.data.materials.append(fmat)

    def add_area_light(name: str, loc: Tuple[float, float, float], target: Tuple[float, float, float], energy: float, size: float, col: Tuple[float, float, float]) -> Any:
        ldata = bpy.data.lights.new(name, type="AREA")
        ldata.energy = energy
        ldata.size = size
        ldata.color = col
        lobj = bpy.data.objects.new(name, ldata)
        bpy.context.collection.objects.link(lobj)
        lobj.location = loc
        direction = Vector(target) - Vector(loc)
        lobj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
        return lobj

    # 3-Point Commercial Studio Lighting
    add_area_light("KeyLight", (2.4, -3.0, 2.8), (0.0, 0.0, 1.0), 420.0, 2.2, (1.0, 0.96, 0.92))
    add_area_light("FillLight", (-2.6, -2.2, 1.8), (0.0, 0.0, 1.0), 210.0, 2.8, (0.86, 0.93, 1.0))
    add_area_light("RimLight", (0.2, 3.2, 2.6), (0.0, 0.0, 1.1), 360.0, 1.8, (0.90, 0.96, 1.0))

    cam_data = bpy.data.cameras.new("StudioCam")
    cam_data.lens = 58.0
    cam_data.sensor_fit = "VERTICAL"
    cam_data.sensor_height = 24.0
    cam_obj = bpy.data.objects.new("StudioCam", cam_data)
    bpy.context.collection.objects.link(cam_obj)
    sc.camera = cam_obj
    return sc, cam_obj


def _aim_camera(cam_obj: Any, loc: Tuple[float, float, float], target: Tuple[float, float, float]) -> None:
    from mathutils import Vector

    cam_obj.location = loc
    direction = Vector(target) - Vector(loc)
    cam_obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()


def _merge_pose_override(base_ov: Any, frame_ov: Any) -> Dict[str, Any]:
    merged = dict(base_ov) if isinstance(base_ov, dict) else {}
    if isinstance(frame_ov, dict):
        if isinstance(merged.get("bone_world_rot_deg"), dict) and isinstance(
            frame_ov.get("bone_world_rot_deg"), dict
        ):
            merged_br = dict(merged["bone_world_rot_deg"])
            merged_br.update(frame_ov["bone_world_rot_deg"])
            merged.update(frame_ov)
            merged["bone_world_rot_deg"] = merged_br
        else:
            merged.update(frame_ov)
    return merged


def _resolve_label_text(raw_label: Any, fallback: str) -> str:
    if isinstance(raw_label, dict):
        for k in ("en", "zh"):
            val = raw_label.get(k)
            if isinstance(val, str) and val.strip():
                return val.strip()
    elif isinstance(raw_label, str) and raw_label.strip():
        return raw_label.strip()
    return fallback


def _resolve_clip_frame_eval(
    spec: Dict[str, Any],
    anims_by_name: Dict[str, Dict[str, Any]],
    clip_name: str,
    sample_u: float,
    *,
    frame_index: Optional[int] = None,
    extra_flags: Optional[Dict[str, Any]] = None,
) -> Tuple[str, float, bool, float, Dict[str, Any], Dict[str, Any]]:
    """
    Declaratively resolve `(act_name, t_norm, ground_lock, root_z_off, pose_override, flags)`
    directly from `anims_by_name[clip_name]` without any hardcoded clip/action assumptions.
    Handles per-frame `source_action`, `frame_t`, `gltf_pose_override`, `ground_lock`,
    `root_z_offset_m`, and `flags`, with safe fallback to `"Idle_Loop"` when absent.
    """
    _ = spec  # reserved for future spec-level defaults
    u = max(0.0, min(1.0, float(sample_u)))
    adef = anims_by_name.get(clip_name)
    if not isinstance(adef, dict):
        return (
            "Idle_Loop",
            u,
            clip_name not in {"jump", "fall", "mantle"},
            0.0,
            {},
            dict(extra_flags or {}),
        )

    frames = [f for f in (adef.get("frames") or []) if isinstance(f, dict)]
    n_frames = len(frames)
    loop_flag = bool(adef.get("loop", False))
    clip_ts = adef.get("frame_t")
    clip_action = str(adef.get("source_action") or "Idle_Loop")
    clip_ov = adef.get("gltf_pose_override") if isinstance(adef.get("gltf_pose_override"), dict) else {}
    default_gl = clip_name not in {"jump", "fall", "mantle"}
    clip_gl = bool(adef.get("ground_lock", default_gl))

    def _frame_action(idx: int) -> str:
        if 0 <= idx < n_frames:
            return str(frames[idx].get("source_action") or clip_action)
        return clip_action

    def _frame_t(idx: int) -> float:
        if 0 <= idx < n_frames and frames[idx].get("frame_t") is not None:
            return float(frames[idx]["frame_t"])
        if isinstance(clip_ts, (list, tuple)) and 0 <= idx < len(clip_ts):
            return float(clip_ts[idx])
        if n_frames > 1:
            denom = float(n_frames) if loop_flag else float(n_frames - 1)
            return float(idx) / denom
        return u

    def _frame_rz(idx: int, ov_dict: Dict[str, Any]) -> float:
        if 0 <= idx < n_frames and frames[idx].get("root_z_offset_m") is not None:
            return float(frames[idx]["root_z_offset_m"])
        return float(ov_dict.get("root_z_offset_m", adef.get("root_z_offset_m", 0.0)))

    if frame_index is not None:
        if n_frames > 0:
            fidx = max(0, min(n_frames - 1, int(frame_index)))
            fr = frames[fidx]
            act_name = _frame_action(fidx)
            t_norm = _frame_t(fidx)
        else:
            fidx = 0
            fr = {}
            act_name = clip_action
            t_norm = u
        ov = _merge_pose_override(clip_ov, fr.get("gltf_pose_override"))
        ground_lock = bool(fr.get("ground_lock", clip_gl))
        root_z_off = _frame_rz(fidx, ov)
    elif n_frames == 0:
        fr = {}
        act_name = clip_action
        t_norm = u
        ov = dict(clip_ov)
        ground_lock = clip_gl
        root_z_off = float(ov.get("root_z_offset_m", adef.get("root_z_offset_m", 0.0)))
    elif n_frames == 1:
        fr = frames[0]
        act_name = _frame_action(0)
        t_norm = _frame_t(0) if (fr.get("frame_t") is not None or isinstance(clip_ts, (list, tuple))) else u
        ov = _merge_pose_override(clip_ov, fr.get("gltf_pose_override"))
        ground_lock = bool(fr.get("ground_lock", clip_gl))
        root_z_off = _frame_rz(0, ov)
    else:
        if loop_flag:
            pos = (u % 1.0) * float(n_frames)
            i0 = int(math.floor(pos)) % n_frames
            i1 = (i0 + 1) % n_frames
            frac = pos - math.floor(pos)
        else:
            pos = u * float(n_frames - 1)
            i0 = min(n_frames - 2, int(math.floor(pos)))
            i1 = i0 + 1
            frac = max(0.0, min(1.0, pos - float(i0)))

        act0 = _frame_action(i0)
        act1 = _frame_action(i1)
        pick_idx = i0 if frac < 0.5 else i1
        fr = frames[pick_idx]
        ov0 = _merge_pose_override(clip_ov, frames[i0].get("gltf_pose_override"))
        ov1 = _merge_pose_override(clip_ov, frames[i1].get("gltf_pose_override"))
        ov = ov0 if pick_idx == i0 else ov1
        ground_lock = bool(fr.get("ground_lock", clip_gl))

        if act0 == act1:
            act_name = act0
            t0 = _frame_t(i0)
            t1 = _frame_t(i1)
            if loop_flag and t1 < t0:
                t_norm = (t0 + frac * ((t1 + 1.0) - t0)) % 1.0
            else:
                t_norm = t0 + frac * (t1 - t0)
            rz0 = _frame_rz(i0, ov0)
            rz1 = _frame_rz(i1, ov1)
            root_z_off = rz0 + frac * (rz1 - rz0)
        else:
            act_name = _frame_action(pick_idx)
            t_norm = _frame_t(pick_idx)
            root_z_off = _frame_rz(pick_idx, ov)

    flags: Dict[str, Any] = {}
    if isinstance(adef.get("flags"), dict):
        flags.update(adef["flags"])
    if isinstance(fr.get("flags"), dict):
        flags.update(fr["flags"])
    if isinstance(extra_flags, dict):
        flags.update(extra_flags)

    # Propagate declarative v8.6 `choreo_pose` & floor-anchored `stage_prop` into pose_override & flags
    eff_choreo = str(fr.get("choreo_pose") or adef.get("choreo_pose") or "").strip()
    if eff_choreo:
        ov = dict(ov)
        ov["choreo_pose"] = eff_choreo
        ov["choreo_t"] = float(t_norm) if frame_index is not None else float(u)

    eff_sp = str(fr.get("stage_prop") or adef.get("stage_prop") or "").strip()
    if eff_sp:
        ov = dict(ov)
        ov["stage_prop"] = eff_sp
        flags[f"stage_prop_{eff_sp}"] = True

    return act_name, max(0.0, min(1.0, float(t_norm))), ground_lock, float(root_z_off), ov, flags


def _resolve_showcase_config(
    spec: Dict[str, Any],
    anims_by_name: Dict[str, Dict[str, Any]],
) -> Dict[str, Any]:
    """Resolve declarative `turntable_showcase` settings with backward-compatible defaults."""
    showcase = spec.get("turntable_showcase") if isinstance(spec.get("turntable_showcase"), dict) else {}

    # 1. Bottom-row 6 action poses
    default_sheet_poses: List[Dict[str, Any]] = [
        {"label": "Walk", "clip": "walk", "frame": 0, "flags": {}},
        {"label": "Run", "clip": "run", "frame": 1, "flags": {}},
        {"label": "Jump", "clip": "jump", "frame": 2, "flags": {}},
        {"label": "Shoot", "clip": "shoot", "frame": 2, "flags": {"weapon_ranged": True, "muzzle_flash": True}},
        {"label": "Combo1", "clip": "combo1", "frame": 2, "flags": {"weapon_melee": True}},
        {"label": "Roll", "clip": "dodge", "frame": 2, "flags": {}},
    ]
    raw_sheet_poses = showcase.get("sheet_poses")
    if isinstance(raw_sheet_poses, list) and len(raw_sheet_poses) > 0:
        sheet_poses: List[Dict[str, Any]] = []
        for entry in raw_sheet_poses[:6]:
            if not isinstance(entry, dict):
                continue
            cname = str(entry.get("clip") or "idle")
            adef = anims_by_name.get(cname) or {}
            lbl = _resolve_label_text(entry.get("label"), _resolve_label_text(adef.get("label"), cname.replace("_", " ").title()))
            entry_flags = dict(entry.get("flags") or {})
            entry_sp = str(entry.get("stage_prop") or "").strip()
            if entry_sp:
                entry_flags[f"stage_prop_{entry_sp}"] = True
            sheet_poses.append({
                "label": lbl,
                "clip": cname,
                "frame": int(entry.get("frame", 0)),
                "flags": entry_flags,
                "stage_prop": entry_sp or None,
            })
        if not sheet_poses:
            sheet_poses = default_sheet_poses
    else:
        sheet_poses = default_sheet_poses

    if isinstance(showcase.get("sheet_subtitle"), str) and showcase["sheet_subtitle"].strip():
        sheet_subtitle = showcase["sheet_subtitle"].strip()
    else:
        pose_labels = " / ".join(str(p["label"]).upper() for p in sheet_poses)
        sheet_subtitle = f"3 WARDROBE OUTFITS (3/4 VIEW)  |  {len(sheet_poses)} KEY 3D ACTION POSES ({pose_labels})"

    # 2. Segment B 2-clip 360° orbit
    raw_orbit = showcase.get("orbit_clips")
    if isinstance(raw_orbit, list) and len(raw_orbit) >= 2:
        orbit_clips = [str(raw_orbit[0]), str(raw_orbit[1])]
    elif isinstance(raw_orbit, list) and len(raw_orbit) == 1:
        orbit_clips = [str(raw_orbit[0]), str(raw_orbit[0])]
    else:
        orbit_clips = ["walk", "run"]

    orbit_labels: List[str] = []
    for cname in orbit_clips:
        adef = anims_by_name.get(cname) or {}
        if cname == "walk" and not adef.get("label"):
            lbl = "WALK CYCLE"
        elif cname == "run" and not adef.get("label"):
            lbl = "RUN CYCLE"
        else:
            lbl = _resolve_label_text(adef.get("label"), cname.replace("_", " ")).upper()
        orbit_labels.append(f"360° LOCOMOTION ORBIT  |  {lbl}")

    # 3. Segment C 4-clip action showcase
    default_video_clips: List[Dict[str, Any]] = [
        {"clip": "jump", "label": "ACTION SHOWCASE  |  JUMP", "flags": {}},
        {"clip": "combo1", "label": "ACTION SHOWCASE  |  MELEE COMBO", "flags": {}},
        {"clip": "shoot", "label": "ACTION SHOWCASE  |  RANGED SHOT", "flags": {}},
        {"clip": "dodge", "label": "ACTION SHOWCASE  |  EVADE / ROLL", "flags": {}},
    ]
    raw_vid = showcase.get("video_clips")
    if isinstance(raw_vid, list) and len(raw_vid) > 0:
        video_clips: List[Dict[str, Any]] = []
        for entry in raw_vid[:4]:
            if isinstance(entry, str):
                cname = entry
                adef = anims_by_name.get(cname) or {}
                lbl_txt = _resolve_label_text(adef.get("label"), cname.replace("_", " ")).upper()
                video_clips.append({
                    "clip": cname,
                    "label": f"ACTION SHOWCASE  |  {lbl_txt}",
                    "flags": {},
                })
            elif isinstance(entry, dict):
                cname = str(entry.get("clip") or "idle")
                adef = anims_by_name.get(cname) or {}
                raw_lbl = entry.get("label")
                if isinstance(raw_lbl, str) and raw_lbl.strip():
                    lbl = raw_lbl.strip()
                else:
                    lbl_txt = _resolve_label_text(raw_lbl or adef.get("label"), cname.replace("_", " ")).upper()
                    lbl = f"ACTION SHOWCASE  |  {lbl_txt}"
                vc_flags = dict(entry.get("flags") or {})
                vc_sp = str(entry.get("stage_prop") or "").strip()
                if vc_sp:
                    vc_flags[f"stage_prop_{vc_sp}"] = True
                video_clips.append({
                    "clip": cname,
                    "label": lbl,
                    "flags": vc_flags,
                    "stage_prop": vc_sp or None,
                })
        if not video_clips:
            video_clips = default_video_clips
        while len(video_clips) < 4:
            video_clips.append(dict(video_clips[-1]))
    else:
        video_clips = default_video_clips

    return {
        "sheet_poses": sheet_poses,
        "sheet_subtitle": sheet_subtitle,
        "orbit_clips": orbit_clips,
        "orbit_labels": orbit_labels,
        "video_clips": video_clips,
    }


def _render_in_blender(
    spec_path: Path,
    work_dir: Path,
    *,
    render_sheet: bool = True,
    render_video: bool = True,
    samples_sheet: int = 16,
    samples_video: int = 8,
) -> Dict[str, Any]:
    import bpy

    foundry_dir = str(Path(__file__).resolve().parent)
    if foundry_dir not in sys.path:
        sys.path.insert(0, foundry_dir)

    from gltf_character_foundry import (
        apply_studio_outfit,
        build_gltf_character_scene,
        build_studio_pbr_materials,
        evaluate_gltf_frame_pose,
    )

    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    raw_outfits = spec.get("outfits") or {}
    outfits_list: List[Dict[str, Any]] = []
    if isinstance(raw_outfits, dict) and raw_outfits:
        for oid, odef in raw_outfits.items():
            entry = dict(odef or {})
            entry["id"] = str(entry.get("id") or oid)
            outfits_list.append(entry)
    elif isinstance(raw_outfits, list) and raw_outfits:
        outfits_list = [dict(o) for o in raw_outfits]
    if not outfits_list:
        outfits_list = [{"id": "default", "slots": {}, "flags": {}, "material_remaps": {}}]

    default_id = str(spec.get("default_outfit") or outfits_list[0]["id"])
    outfits_list.sort(key=lambda o: (0 if o["id"] == default_id else 1))
    raw_anims = spec.get("animations") or []
    anims_by_name: Dict[str, Dict[str, Any]] = {}
    if isinstance(raw_anims, dict):
        for aname, adef in raw_anims.items():
            if isinstance(adef, dict):
                entry = dict(adef)
                entry.setdefault("name", str(aname))
                anims_by_name[str(aname)] = entry
    elif isinstance(raw_anims, list):
        for a in raw_anims:
            if isinstance(a, dict) and a.get("name"):
                anims_by_name[str(a["name"])] = a

    showcase_cfg = _resolve_showcase_config(spec, anims_by_name)

    t0 = time.monotonic()
    meta: Dict[str, Any] = {
        "outfits": [o["id"] for o in outfits_list],
        "sheet_top": [],
        "sheet_bot": [],
        "sheet_subtitle": showcase_cfg["sheet_subtitle"],
        "video_turntable_cols": {},
        "video_orbit_frames": [],
        "video_orbit_labels": showcase_cfg["orbit_labels"],
        "video_action_frames": [],
        "video_action_labels": [vc["label"] for vc in showcase_cfg["video_clips"]],
    }

    # ------------------------------------------------------------------
    # PART 1: 8-Angle Turnaround Sheet + Outfits + Key Action Poses
    # ------------------------------------------------------------------
    if render_sheet:
        sc, cam = _setup_studio_scene(bg_rgb=(0.62, 0.65, 0.70), res_x=288, res_y=576, samples=samples_sheet)
        bundle = build_gltf_character_scene(spec, spec_path)
        studio_mats = build_studio_pbr_materials(dict(spec.get("materials") or {}))

        sheet_dir = work_dir / "sheet"
        sheet_dir.mkdir(parents=True, exist_ok=True)
        _aim_camera(cam, (0.0, -5.0, 0.95), (0.0, 0.0, 0.90))

        # Top row: 8 angles (0..315 deg) of default outfit evaluating spec's "idle" clip (frame 0)
        idle_act, idle_t, idle_gl, idle_rz, idle_ov, idle_flags = _resolve_clip_frame_eval(
            spec, anims_by_name, "idle", 0.0, frame_index=0
        )
        apply_studio_outfit(bundle, studio_mats, outfits_list[0], idle_flags)
        for idx, deg in enumerate(range(0, 360, 45)):
            evaluate_gltf_frame_pose(
                bundle,
                idle_act,
                idle_t,
                facing_yaw_deg=float(deg),
                ground_lock=idle_gl,
                root_z_offset_m=idle_rz,
                pose_override=idle_ov,
            )
            out_p = sheet_dir / f"top_{idx:02d}_{deg}deg.png"
            sc.render.filepath = str(out_p)
            bpy.ops.render.render(write_still=True)
            meta["sheet_top"].append({"path": str(out_p), "label": f"{deg}°"})

        # Bottom row: 9 panels (256x576 each -> 2304px total, matching 8x288=2304px!)
        sc.render.resolution_x = 256
        sc.render.resolution_y = 576
        _aim_camera(cam, (0.0, -5.2, 0.95), (0.0, 0.0, 0.90))

        # 3 Outfits in crisp 3/4 Front-Right hero view (evaluating spec's "idle" clip frame 0)
        for oidx, odef in enumerate(outfits_list[:3]):
            apply_studio_outfit(bundle, studio_mats, odef, idle_flags)
            evaluate_gltf_frame_pose(
                bundle,
                idle_act,
                idle_t,
                facing_yaw_deg=26.0,
                ground_lock=idle_gl,
                root_z_offset_m=idle_rz,
                pose_override=idle_ov,
            )
            out_p = sheet_dir / f"bot_outfit_{oidx}_{odef['id']}.png"
            sc.render.filepath = str(out_p)
            bpy.ops.render.render(write_still=True)
            lbl = _resolve_label_text(odef.get("label"), odef["id"])
            meta["sheet_bot"].append({"path": str(out_p), "label": str(lbl)})

        # 6 Side-View Action Poses (declarative `turntable_showcase.sheet_poses` or defaults)
        cam.data.lens = 44.0
        _aim_camera(cam, (0.0, -5.8, 0.98), (0.0, 0.0, 0.94))
        for pidx, pspec in enumerate(showcase_cfg["sheet_poses"]):
            plabel = str(pspec["label"])
            cname = str(pspec["clip"])
            fidx = int(pspec.get("frame", 0))
            pflags = dict(pspec.get("flags") or {})
            act_name, t_norm, gl, rz_off, ov, merged_flags = _resolve_clip_frame_eval(
                spec, anims_by_name, cname, 0.25, frame_index=fidx, extra_flags=pflags
            )
            if pspec.get("stage_prop"):
                ov = dict(ov)
                ov["stage_prop"] = str(pspec["stage_prop"])
                merged_flags[f"stage_prop_{pspec['stage_prop']}"] = True
            apply_studio_outfit(bundle, studio_mats, outfits_list[0], merged_flags)
            evaluate_gltf_frame_pose(
                bundle,
                act_name,
                t_norm,
                facing_yaw_deg=float(spec.get("facing_yaw_deg", 68.0)),
                ground_lock=gl,
                root_z_offset_m=rz_off,
                pose_override=ov,
            )
            out_p = sheet_dir / f"bot_pose_{pidx}_{cname}.png"
            sc.render.filepath = str(out_p)
            bpy.ops.render.render(write_still=True)
            meta["sheet_bot"].append({"path": str(out_p), "label": plabel})

    # ------------------------------------------------------------------
    # PART 2: 360° Studio Turntable & Action Showcase Video (9s @ 24fps = 216f)
    # ------------------------------------------------------------------
    if render_video:
        vid_dir = work_dir / "video"
        vid_dir.mkdir(parents=True, exist_ok=True)

        # Segment A (0-3s, 72f): 3 outfits side-by-side 360° orbit across spec's "idle" clip
        sc, cam = _setup_studio_scene(bg_rgb=(0.14, 0.16, 0.22), res_x=320, res_y=540, samples=samples_video)
        bundle = build_gltf_character_scene(spec, spec_path)
        studio_mats = build_studio_pbr_materials(dict(spec.get("materials") or {}))
        _aim_camera(cam, (0.0, -5.0, 0.96), (0.0, 0.0, 0.90))

        for odef in outfits_list[:3]:
            oid = odef["id"]
            col_paths: List[str] = []
            prev_flags: Optional[Dict[str, Any]] = None
            for fi in range(72):
                deg = (fi / 72.0) * 360.0
                u_idle = (fi / 72.0) % 1.0
                act_name, t_norm, gl, rz_off, ov, flags = _resolve_clip_frame_eval(
                    spec, anims_by_name, "idle", u_idle
                )
                if prev_flags is None or flags != prev_flags:
                    apply_studio_outfit(bundle, studio_mats, odef, flags)
                    prev_flags = dict(flags)
                evaluate_gltf_frame_pose(
                    bundle,
                    act_name,
                    t_norm,
                    facing_yaw_deg=deg,
                    ground_lock=gl,
                    root_z_offset_m=rz_off,
                    pose_override=ov,
                )
                p = vid_dir / f"segA_{oid}_{fi:03d}.png"
                sc.render.filepath = str(p)
                bpy.ops.render.render(write_still=True)
                col_paths.append(str(p))
            meta["video_turntable_cols"][oid] = col_paths

        # Segment B (3-6s, 72f): Full 360° orbit across `orbit_clips` (2 clips, 36f each)
        sc.render.resolution_x = 640
        sc.render.resolution_y = 360
        _aim_camera(cam, (0.0, -4.6, 0.98), (0.0, 0.0, 0.90))
        orbit_clips = showcase_cfg["orbit_clips"]
        prev_flags_b: Optional[Dict[str, Any]] = None

        for fi in range(72):
            deg = 45.0 + (fi / 72.0) * 360.0
            if fi < 36:
                cname = orbit_clips[0]
                u_c = (fi % 18) / 18.0
            else:
                cname = orbit_clips[1]
                u_c = ((fi - 36) % 14) / 14.0
            act_name, t_norm, gl, rz_off, ov, flags = _resolve_clip_frame_eval(
                spec, anims_by_name, cname, u_c
            )
            if prev_flags_b is None or flags != prev_flags_b:
                apply_studio_outfit(bundle, studio_mats, outfits_list[0], flags)
                prev_flags_b = dict(flags)
            evaluate_gltf_frame_pose(
                bundle,
                act_name,
                t_norm,
                facing_yaw_deg=deg,
                ground_lock=gl,
                root_z_offset_m=rz_off,
                pose_override=ov,
            )
            p = vid_dir / f"segB_{fi:03d}.png"
            sc.render.filepath = str(p)
            bpy.ops.render.render(write_still=True)
            meta["video_orbit_frames"].append(str(p))

        # Segment C (6-9s, 72f = 4 x 18f): Side-view declarative action showcase
        side_yaw = float(spec.get("facing_yaw_deg", 68.0))
        _aim_camera(cam, (0.0, -4.5, 0.98), (0.0, 0.0, 0.90))
        video_clips = showcase_cfg["video_clips"]
        prev_flags_c: Optional[Dict[str, Any]] = None

        for fi in range(72):
            seg_i = min(3, fi // 18)
            u = (fi % 18) / 17.0
            vc = video_clips[seg_i]
            cname = str(vc["clip"])
            extra_f = dict(vc.get("flags") or {})
            act_name, t_norm, gl, rz_off, ov, flags = _resolve_clip_frame_eval(
                spec, anims_by_name, cname, u, extra_flags=extra_f
            )
            if vc.get("stage_prop"):
                ov = dict(ov)
                ov["stage_prop"] = str(vc["stage_prop"])
                flags[f"stage_prop_{vc['stage_prop']}"] = True
            if prev_flags_c is None or flags != prev_flags_c:
                apply_studio_outfit(bundle, studio_mats, outfits_list[0], flags)
                prev_flags_c = dict(flags)
            evaluate_gltf_frame_pose(
                bundle,
                act_name,
                t_norm,
                facing_yaw_deg=side_yaw,
                ground_lock=gl,
                root_z_offset_m=rz_off,
                pose_override=ov,
            )
            p = vid_dir / f"segC_{fi:03d}.png"
            sc.render.filepath = str(p)
            bpy.ops.render.render(write_still=True)
            meta["video_action_frames"].append(str(p))

    meta["render_seconds"] = round(time.monotonic() - t0, 2)
    (work_dir / "render_meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    return meta


def _assemble_sheet_and_video(
    meta: Dict[str, Any],
    out_sheet: Optional[Path],
    out_video: Optional[Path],
    work_dir: Path,
) -> Dict[str, Any]:
    from PIL import Image, ImageDraw, ImageFont

    font = ImageFont.load_default()
    res: Dict[str, Any] = {"render_seconds": meta.get("render_seconds", 0.0)}

    if out_sheet and meta.get("sheet_top"):
        top_items = meta["sheet_top"]
        bot_items = meta["sheet_bot"]
        sheet_w = 2304
        row_h = 576
        header_h = 40
        canvas = Image.new("RGB", (sheet_w, row_h * 2 + header_h * 2), (26, 30, 40))
        draw = ImageDraw.Draw(canvas)

        draw.rectangle([0, 0, sheet_w, header_h], fill=(22, 26, 36))
        draw.text((18, 13), "360° STUDIO TURNAROUND (0° - 315°, 8 ANGLES)", fill=(230, 238, 248), font=font)
        for i, item in enumerate(top_items):
            im = Image.open(item["path"]).convert("RGB")
            x = i * 288
            canvas.paste(im, (x, header_h))
            draw.rectangle([x + 6, header_h + 6, x + 64, header_h + 26], fill=(20, 24, 34))
            draw.text((x + 12, header_h + 10), item["label"], fill=(240, 244, 250), font=font)

        y_mid = header_h + row_h
        draw.rectangle([0, y_mid, sheet_w, y_mid + header_h], fill=(22, 26, 36))
        sheet_subtitle = str(
            meta.get("sheet_subtitle")
            or "3 WARDROBE OUTFITS (3/4 VIEW)  |  6 KEY 3D ACTION POSES (WALK / RUN / JUMP / SHOOT / COMBO1 / ROLL)"
        )
        draw.text((18, y_mid + 13), sheet_subtitle, fill=(230, 238, 248), font=font)
        for i, item in enumerate(bot_items):
            im = Image.open(item["path"]).convert("RGB")
            x = i * 256
            canvas.paste(im, (x, y_mid + header_h))
            draw.rectangle([x + 6, y_mid + header_h + 6, x + 118, y_mid + header_h + 26], fill=(20, 24, 34))
            draw.text((x + 12, y_mid + header_h + 10), item["label"], fill=(240, 244, 250), font=font)

        out_sheet.parent.mkdir(parents=True, exist_ok=True)
        canvas.save(out_sheet)
        res["sheet_path"] = str(out_sheet)
        res["sheet_size"] = [canvas.width, canvas.height]

    if out_video and meta.get("video_orbit_frames"):
        seq_dir = work_dir / "mp4_frames"
        seq_dir.mkdir(parents=True, exist_ok=True)
        W, H = 1280, 720
        frame_idx = 0

        # Segment A: 3 outfits side-by-side 360° orbit (72f)
        outfits = list(meta["video_turntable_cols"].keys())
        n_a = len(meta["video_turntable_cols"][outfits[0]]) if outfits else 0
        for i in range(n_a):
            canvas = Image.new("RGB", (W, H), (22, 26, 36))
            col_w = W // max(1, len(outfits))
            for ci, oid in enumerate(outfits):
                im = Image.open(meta["video_turntable_cols"][oid][i]).convert("RGB")
                im_r = im.resize((col_w, H - 56), Image.Resampling.LANCZOS)
                canvas.paste(im_r, (ci * col_w, 56))
            draw = ImageDraw.Draw(canvas)
            draw.rectangle([0, 0, W, 56], fill=(16, 20, 28))
            draw.text((24, 20), "360° OUTFIT TURNTABLE  |  " + "   /   ".join(o.upper() for o in outfits), fill=(235, 242, 252), font=font)
            canvas.save(seq_dir / f"frame_{frame_idx:04d}.png")
            frame_idx += 1

        # Segment B: 2-clip 360° locomotion orbit (72f)
        orbit_labels = list(meta.get("video_orbit_labels") or [])
        if len(orbit_labels) < 2:
            orbit_labels = [
                "360° LOCOMOTION ORBIT  |  WALK CYCLE",
                "360° LOCOMOTION ORBIT  |  RUN CYCLE",
            ]
        for i, fpath in enumerate(meta["video_orbit_frames"]):
            im = Image.open(fpath).convert("RGB").resize((W, H), Image.Resampling.LANCZOS)
            draw = ImageDraw.Draw(im)
            draw.rectangle([0, 0, W, 48], fill=(16, 20, 28))
            lbl = orbit_labels[0] if i < 36 else orbit_labels[1]
            draw.text((24, 16), str(lbl), fill=(235, 242, 252), font=font)
            im.save(seq_dir / f"frame_{frame_idx:04d}.png")
            frame_idx += 1

        # Segment C: Side-view Action Showcase (72f)
        seg_labels = list(meta.get("video_action_labels") or [])
        if len(seg_labels) < 4:
            seg_labels = [
                "ACTION SHOWCASE  |  JUMP",
                "ACTION SHOWCASE  |  MELEE COMBO",
                "ACTION SHOWCASE  |  RANGED SHOT",
                "ACTION SHOWCASE  |  EVADE / ROLL",
            ]
        for i, fpath in enumerate(meta["video_action_frames"]):
            im = Image.open(fpath).convert("RGB").resize((W, H), Image.Resampling.LANCZOS)
            draw = ImageDraw.Draw(im)
            draw.rectangle([0, 0, W, 48], fill=(16, 20, 28))
            draw.text((24, 16), str(seg_labels[min(len(seg_labels) - 1, i // 18)]), fill=(235, 242, 252), font=font)
            im.save(seq_dir / f"frame_{frame_idx:04d}.png")
            frame_idx += 1

        out_video.parent.mkdir(parents=True, exist_ok=True)
        ffmpeg = _find_ffmpeg()
        cmd = [
            ffmpeg,
            "-y",
            "-framerate",
            "24",
            "-i",
            str(seq_dir / "frame_%04d.png"),
            "-c:v",
            "libx264",
            "-preset",
            "fast",
            "-crf",
            "20",
            "-pix_fmt",
            "yuv420p",
            "-movflags",
            "+faststart",
            str(out_video),
        ]
        subprocess.run(cmd, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        res["video_path"] = str(out_video)
        res["video_frames"] = frame_idx
        res["video_bytes"] = out_video.stat().st_size

    return res


def main() -> int:
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else sys.argv[1:]
    ap = argparse.ArgumentParser(description="LUDUS-HARNESS v8.5 360° Studio Turntable & Action Video Renderer")
    ap.add_argument("--spec", required=True, help="Path to gltf_humanoid_v3 *.character.json spec")
    ap.add_argument("--out-sheet", default="", help="Output path for 8-view turnaround PNG sheet")
    ap.add_argument("--out-video", default="", help="Output path for 1280x720 MP4 turntable video")
    ap.add_argument("--work-dir", default="", help="Internal temp work dir (Blender sub-process)")
    ap.add_argument("--samples-sheet", type=int, default=14)
    ap.add_argument("--samples-video", type=int, default=6)
    ap.add_argument("--sheet-only", action="store_true")
    args = ap.parse_args(argv)

    spec_path = Path(args.spec).resolve()
    try:
        import bpy  # noqa: F401
        in_blender = True
    except ImportError:
        in_blender = False

    if in_blender:
        work_dir = Path(args.work_dir).resolve()
        _render_in_blender(
            spec_path,
            work_dir,
            render_sheet=bool(args.out_sheet or args.sheet_only),
            render_video=bool(args.out_video and not args.sheet_only),
            samples_sheet=args.samples_sheet,
            samples_video=args.samples_video,
        )
        return 0

    t_total = time.monotonic()
    with tempfile.TemporaryDirectory(prefix="ludus_turntable_") as td:
        work_dir = Path(td)
        cmd = [
            _find_blender(),
            "--background",
            "--python",
            str(Path(__file__).resolve()),
            "--",
            "--spec",
            str(spec_path),
            "--work-dir",
            str(work_dir),
            "--samples-sheet",
            str(args.samples_sheet),
            "--samples-video",
            str(args.samples_video),
        ]
        if args.out_sheet:
            cmd.extend(["--out-sheet", args.out_sheet])
        if args.out_video:
            cmd.extend(["--out-video", args.out_video])
        if args.sheet_only:
            cmd.append("--sheet-only")
        proc = subprocess.run(cmd, check=False)
        if proc.returncode != 0:
            return proc.returncode

        meta = json.loads((work_dir / "render_meta.json").read_text(encoding="utf-8"))
        summary = _assemble_sheet_and_video(
            meta,
            Path(args.out_sheet).resolve() if args.out_sheet else None,
            Path(args.out_video).resolve() if (args.out_video and not args.sheet_only) else None,
            work_dir,
        )
        summary["total_seconds"] = round(time.monotonic() - t_total, 2)
        print(json.dumps(summary, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
