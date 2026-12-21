"""Camera framing, DoF, occlusion silhouette, architectural cutaway & crisp tilt-shift rules (Rules 3, 4, 26, 31, 34, 37, 40)."""
from __future__ import annotations

import re
from typing import List

from .context import HD2DAuditContext, strip_gd_comments


def run_camera_and_cutaway_rules(ctx: HD2DAuditContext) -> None:
    """Evaluate HD2D-CAM-01, HD2D-DOF-01, HD2D-OCCLUSION-RIM-01, HD2D-ROOF-CUTAWAY-01, HD2D-OVERWORLD-CAM-FRAMING-01, HD2D-ROOM-FRONT-CUTAWAY-01."""
    # 3. HD2D-CAM-01: Fixed pitch (-36..-15 deg) & telephoto FOV (18..34)
    pitch_matches = [float(m.group(1)) for m in re.finditer(r"pitch_degrees\s*(?::\s*float\s*)?:?=\s*(-?[0-9]+\.?[0-9]*)", ctx.all_gd)]
    fov_matches = [float(m.group(1)) for m in re.finditer(r"(?:default_fov|fov)\s*(?::\s*float\s*)?:?=\s*([0-9]+\.?[0-9]*)", ctx.all_gd)]
    pitch_ok = bool(pitch_matches) and all(-36.0 <= p <= -15.0 for p in pitch_matches)
    fov_ok = bool(fov_matches) and any(18.0 <= f <= 34.0 for f in fov_matches)
    has_roof_or_rim = bool(re.search(r"(roof_dissolve|dissolve|occluded_silhouette|silhouette_rim|fade_roof|Roof)", ctx.all_code, re.IGNORECASE))

    if not pitch_ok:
        (ctx.issues if ctx.enforce_strict else ctx.warnings).append(
            f"HD2D_CAM_PITCH_OUT_OF_RANGE: detected pitch_degrees={pitch_matches}; lock HD-2D camera pitch within [-35, -15] deg so 2D sprites never flatten."
        )
    if not fov_ok:
        ctx.warnings.append(
            f"HD2D_CAM_FOV_NOT_TELEPHOTO: detected fov={fov_matches}; recommend telephoto diorama FOV in [20, 30] deg."
        )
    if not has_roof_or_rim:
        (ctx.issues if ctx.enforce_strict else ctx.warnings).append(
            "HD2D_CAM_MISSING_OCCLUSION_HANDLING: implement smooth roof dissolve (`0.45s`) and/or behind-wall warm golden silhouette rim."
        )

    # 4. HD2D-DOF-01: Tilt-shift Bokeh DoF + Battle focus rack / orbit
    has_dof = bool(
        re.search(r"dof_blur_near_enabled\s*=\s*true", ctx.all_code)
        and re.search(r"dof_blur_far_enabled\s*=\s*true", ctx.all_code)
    )
    has_focus_rack = bool(re.search(r"(focal_override|focus_rack|rack_focus|orbit_camera|dof_blur_far_distance)", ctx.all_code, re.IGNORECASE))
    if not has_dof:
        (ctx.issues if ctx.enforce_strict else ctx.warnings).append(
            "HD2D_DOF_MISSING_TILT_SHIFT: enable both `dof_blur_near_enabled` and `dof_blur_far_enabled` on CameraAttributesPractical."
        )
    if not has_focus_rack:
        ctx.warnings.append(
            "HD2D_DOF_MISSING_BATTLE_FOCUS_RACK: add dynamic battle focus rack / camera orbit between caster and distant Boss."
        )

    # 26. HD2D-OCCLUSION-RIM-01 (v8.4/v8.40 — WebGL2-Safe 2-Pass Clear-Interior Occluded Character Silhouette Rim)
    occ_shader_paths = [
        p for p in ctx.godot_dir.rglob("hd2d_occluded_silhouette.gdshader") if ".godot" not in p.parts
    ]
    has_occlusion_rim_pass = (not ctx.has_animated_actors) or bool(
        occ_shader_paths
        or (
            re.search(r"depth_test_disabled", ctx.all_shaders)
            and re.search(r"render_priority\s*=", ctx.all_gd_clean)
        )
    )
    has_clear_interior_occlusion_rim = True
    if occ_shader_paths:
        occ_txt = "\n".join(p.read_text(encoding="utf-8", errors="ignore") for p in occ_shader_paths)
        has_zero_fill = bool(re.search(r"fill_color\s*:\s*source_color\s*=\s*vec4\([^)]*,\s*0(?:\.0+)?\s*\)", occ_txt))
        has_interior_discard = bool(re.search(r"if\s*\(\s*out_a\s*<\s*0\.\d+\s*\)\s*\{\s*discard;", occ_txt, re.S))
        has_clear_interior_occlusion_rim = has_zero_fill and has_interior_discard
        if not has_clear_interior_occlusion_rim:
            ctx.warnings.append(
                "HD2D_OCCLUSION_INTERIOR_FILLED: `hd2d_occluded_silhouette.gdshader` fills occluded character interior with opaque tint; "
                "default `fill_color.a = 0.0` and `discard` interior non-rim pixels so roof tiles stay clear inside the golden contour (HD2D-OCCLUSION-CLEAR-RIM-01)."
            )
    if not has_occlusion_rim_pass:
        ctx.warnings.append(
            "HD2D_OCCLUSION_RIM_MISSING: animated 3D sprite actors lack a WebGL2-safe occluded silhouette rim pass "
            "(`hd2d_occluded_silhouette.gdshader` + 2-pass `render_priority`); characters will vanish invisibly behind stalls/roofs/trees (HD2D-OCCLUSION-RIM-01)."
        )

    # 31. HD2D-ROOF-CUTAWAY-01 (v8.10–v8.11 — Ban Jarring Roof Scale-Shrink & Require Opaque Shader Cutaway)
    roof_scale_shrink_files: List[str] = []
    roof_scale_re = re.compile(
        r"""(?:tween_property\s*\([^,\n]*roof[^,\n]*,\s*["']scale["']|\b\w*roof\w*\.scale\s*=\s*Vector3)""",
        re.IGNORECASE,
    )
    for gd_path, gd_src in ctx.gd_files:
        clean_src = strip_gd_comments(gd_src)
        if roof_scale_re.search(clean_src):
            roof_scale_shrink_files.append(gd_path.name)
    if roof_scale_shrink_files:
        (ctx.issues if (ctx.enforce_strict or ctx.enforce_commercial) else ctx.warnings).append(
            "HD2D_ROOF_SCALE_SHRINK_BANNED: detected jarring roof scale-shrink/inflate animation ("
            + ", ".join(roof_scale_shrink_files[:4])
            + "); never scale roof meshes — use stationary opaque-pass radial cutaway shader (`hd2d_roof_cutaway.gdshader` + `HD2DRoofCutawayController`) (HD2D-ROOF-CUTAWAY-01)."
        )

    has_roof_cutaway_shader = (not (ctx.glb_count >= 2 and ctx.has_move_input)) or bool(
        any(p.name == "hd2d_roof_cutaway.gdshader" for p in ctx.godot_dir.rglob("*.gdshader") if ".godot" not in p.parts)
        or (re.search(r"\bHD2DRoofCutawayController\b", ctx.all_gd_clean) and re.search(r"\bcutaway_amount\b", ctx.all_shaders))
    )
    if ctx.glb_count >= 2 and ctx.has_move_input and not has_roof_cutaway_shader:
        ctx.warnings.append(
            "HD2D_ROOF_CUTAWAY_MISSING: outdoor diorama exploration with `.glb` buildings lacks an architectural roof cutaway shader "
            "(`hd2d_roof_cutaway.gdshader` + `HD2DRoofCutawayController` with hysteresis AABB & IGN radial wipe per HD2D-ROOF-CUTAWAY-01)."
        )

    # 34. HD2D-OVERWORLD-CAM-FRAMING-01 (v8.12 — Establishing Town Diorama Camera Distance)
    tight_overworld_cam_files: List[str] = []
    ow_cam_re = re.compile(r"""configure_mode\s*\(\s*["']overworld["']\s*,\s*-?[0-9.]+\s*,\s*[0-9.]+\s*,\s*([0-9.]+)""")
    for gd_path, gd_src in ctx.gd_files:
        clean_src = strip_gd_comments(gd_src)
        for m in ow_cam_re.finditer(clean_src):
            if float(m.group(1)) < 18.0:
                tight_overworld_cam_files.append(f"{gd_path.name}(dist={m.group(1)})")
    if tight_overworld_cam_files:
        ctx.warnings.append(
            "HD2D_TOWN_CAM_TOO_TIGHT: overworld camera distance < 18.0m ("
            + ", ".join(tight_overworld_cam_files[:4])
            + "); recommend dist >= 19.5m and pitch ~ -21.5 deg so curved roofs, bridge, river & sky horizon all frame together (HD2D-OVERWORLD-CAM-FRAMING-01)."
        )

    # 37. HD2D-ROOM-FRONT-CUTAWAY-01 (v8.14 — Dollhouse Front-Wall + Roof Cutaway for Enterable Rooms)
    uses_roof_cutaway_ctrl = bool(re.search(r"\bHD2DRoofCutawayController\b", ctx.all_gd_clean))
    has_room_front_wall_cutaway = (not uses_roof_cutaway_ctrl) or bool(
        re.search(r"\bregister_building_cutaway\b", ctx.all_gd_clean)
    )
    if uses_roof_cutaway_ctrl and not has_room_front_wall_cutaway:
        ctx.warnings.append(
            "HD2D_ROOM_FRONT_WALL_OPAQUE: `HD2DRoofCutawayController` only hides roof meshes without dissolving camera-facing front walls; "
            "wire `register_building_cutaway(...)` so stepping inside reveals a clear dollhouse interior (HD2D-ROOM-FRONT-CUTAWAY-01)."
        )

    # 40. HD2D-TILTSHIFT-CRISP-01 (v8.18 — Crisp Center Playfield Tilt-Shift Band)
    has_crisp_tilt_shift_band = True
    lens_srcs = [strip_gd_comments(src) for p, src in ctx.gd_files if p.name == "hd2d_tilt_shift_lens.gd"]
    ts_search_src = "\n".join(lens_srcs) if lens_srcs else ctx.all_gd_clean
    ow_block_m = re.search(
        r"""["']overworld["']\s*:(.*?)(?=\n\s*["']\w+["']\s*:|\n\s*_:\s*|\Z)""",
        ts_search_src,
        re.S,
    )
    ts_scope = ow_block_m.group(1) if ow_block_m else (ts_search_src if lens_srcs else "")
    if ts_scope:
        top_vals: List[float] = []
        bot_vals: List[float] = []
        for m in re.finditer(r"""(?:["']top_blur_end["']\s*,|\btop_blur_end\s*(?::\s*float\s*)?:?=)\s*([^\n)]+)""", ts_scope):
            top_vals.extend(float(v) for v in re.findall(r"\b\d+\.\d+\b", m.group(1)))
        for m in re.finditer(r"""(?:["']bottom_blur_start["']\s*,|\bbottom_blur_start\s*(?::\s*float\s*)?:?=)\s*([^\n)]+)""", ts_scope):
            bot_vals.extend(float(v) for v in re.findall(r"\b\d+\.\d+\b", m.group(1)))
        if any(v > 0.18 for v in top_vals) or any(v < 0.84 for v in bot_vals):
            has_crisp_tilt_shift_band = False
            ctx.warnings.append(
                "HD2D_TILTSHIFT_BLURS_PLAYFIELD: overworld tilt-shift band intrudes into center playfield; "
                "keep top_blur_end <= 0.16 and bottom_blur_start >= 0.86 (HD2D-TILTSHIFT-CRISP-01)."
            )

    ctx.metrics.update(
        {
            "camera_pitch_deg": pitch_matches,
            "camera_fov_deg": fov_matches,
            "has_roof_dissolve_or_rim": has_roof_or_rim,
            "has_tilt_shift_dof": has_dof,
            "has_battle_focus_rack": has_focus_rack,
            "has_occlusion_rim_pass": has_occlusion_rim_pass,
            "has_clear_interior_occlusion_rim": has_clear_interior_occlusion_rim,
            "roof_scale_shrink_files": roof_scale_shrink_files,
            "has_roof_cutaway_shader": has_roof_cutaway_shader,
            "tight_overworld_cam_files": tight_overworld_cam_files,
            "has_room_front_wall_cutaway": has_room_front_wall_cutaway,
            "has_crisp_tilt_shift_band": has_crisp_tilt_shift_band,
        }
    )
