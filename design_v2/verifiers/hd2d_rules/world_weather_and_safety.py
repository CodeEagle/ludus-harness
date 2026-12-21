"""World boundaries, mobile/web perf, weather, day/night, runtime kit drift & GDScript safety rules (Rules 15, 16, 22, 24, 27, 28, 29, 30, 32, 35, 38, 43)."""
from __future__ import annotations

import hashlib
import re
from pathlib import Path
from typing import Dict, List, Optional

from .context import (
    HD2DAuditContext,
    extract_paren_args,
    parse_gd_string_literal,
    strip_gd_comments,
)
from hd2d_world_clearance_and_stage_gate import find_glb_wheel_suffix_traps


def _normalized_lf_sha256(path: Path) -> str:
    """Compute SHA-256 over LF-normalized file bytes so CRLF checkouts do not false-drift."""
    raw = path.read_bytes().replace(b"\r\n", b"\n").replace(b"\r", b"\n")
    return hashlib.sha256(raw).hexdigest()


def run_world_weather_and_safety_rules(ctx: HD2DAuditContext) -> None:
    """Evaluate HD2D-ENV-BOUNDARY-01, HD2D-MOBILE-*, HD2D-GDSCRIPT-FMT-01, HD2D-ZONE-SPAWN-01, HD2D-WEATHER-*, HD2D-DAYNIGHT-WATER-REFLECTION-01, HD2D-GDSCRIPT-TYPED-ARR-01, HD2D-MULTI-SCENE-DEDUP-01, HD2D-MOBILE-THERMAL-GOV-01."""
    # 15. HD2D-ENV-BOUNDARY-01 (v7.2 — Zero Invisible Walls / 严禁空气墙)
    func_split_re = re.compile(r"^func\s+\w+\s*\(", re.M)
    axis_clamp_re = re.compile(r"clamp[fi]?\(\s*[\w\.\[\]\"]+\.(?:x|z)\s*,")
    vec_clamp_re = re.compile(r"Vector3\(\s*clamp[fi]?\(")
    axis_snap_re = re.compile(r"^\s*\w+\.(?:x|z)\s*=\s*-?(?:\d+\.\d+|[A-Z_]{2,}[\w\s\+\-\*\.]*)\s*$", re.M)
    if_axis_cmp_re = re.compile(r"\bif\b[^\n]*\b\w+\.(?:x|z)\s*[<>]=?\s*-?[\d\.A-Z_]")
    cam_script_re = re.compile(r"var\s+\w+\s*(?::\s*Camera3D|:?=\s*Camera3D\.new|.*as\s+Camera3D)|\bCamera3D\b")

    coord_wall_files: List[str] = []
    for gd_path, gd_src in ctx.gd_files:
        if cam_script_re.search(gd_src):
            continue
        for fn_body in func_split_re.split(gd_src)[1:]:
            clamps = len(axis_clamp_re.findall(fn_body)) + len(vec_clamp_re.findall(fn_body))
            snaps = len(axis_snap_re.findall(fn_body)) if if_axis_cmp_re.search(fn_body) else 0
            if clamps + snaps >= 2:
                coord_wall_files.append(f"{gd_path.name}(clamps={clamps},snaps={snaps})")
                break

    has_physics_actor = bool(re.search(r"\bCharacterBody3D\b", ctx.all_gd) and re.search(r"move_and_slide\s*\(", ctx.all_gd))
    has_static_world = bool(
        re.search(r"\bStaticBody3D\b|-colonly|-col\b|add_diegetic_barrier|create_(?:trimesh|convex)_collision", ctx.all_code)
    )
    has_zero_invisible_walls_physics = (len(coord_wall_files) == 0) and (
        (not ctx.has_move_input) or (has_physics_actor and has_static_world)
    )

    # 16. HD2D-MOBILE-TOUCH-01, HD2D-MOBILE-PERF-01 & HD2D-WEB-AUDIO-PERF-01 (v7.2-v7.5)
    has_mobile_touch_support = ctx.has_mobile_touch_support
    patch_scripts_txt = "\n".join(
        p.read_text(encoding="utf-8", errors="ignore")
        for p in ctx.project_root.glob("scripts/*.py")
        if p.is_file()
    )
    web_html_txt = ""
    for hp in (ctx.project_root / "dist" / "web" / "index.html", ctx.godot_dir / "dist" / "web" / "index.html"):
        if hp.is_file():
            web_html_txt += "\n" + hp.read_text(encoding="utf-8", errors="ignore")
    has_web_dpr_guard = bool(
        re.search(r"allow_hidpi\.web\s*=\s*false", ctx.proj_txt)
        or (
            re.search(r"allow_hidpi\.web\s*=\s*true", ctx.proj_txt)
            and re.search(r"devicePixelRatio", patch_scripts_txt + "\n" + web_html_txt + "\n" + ctx.all_gd)
        )
    )
    has_mobile_web_perf_and_scale = bool(
        has_web_dpr_guard
        and re.search(r"content_scale_factor", ctx.all_gd)
        and re.search(r"scaling_3d_scale", ctx.all_gd)
    )
    uses_gen_bgm = bool(re.search(r"\bAudioStreamGenerator\b", ctx.all_gd))
    has_web_wav_fast_path = (not uses_gen_bgm) or bool(
        re.search(r'OS\.has_feature\s*\(\s*["\']web["\']\s*\)', ctx.all_gd)
        and re.search(r"\bAudioStreamWAV\b", ctx.all_gd)
    )
    if not has_mobile_touch_support:
        ctx.warnings.append(
            "HD2D_MOBILE_TOUCH_MISSING: enable `pointing/emulate_mouse_from_touch=true` in `project.godot` and wire a touch overlay (`InputEventScreenTouch` / `HD2DMobileTouchOverlay`) for mobile play."
        )
    if not has_mobile_web_perf_and_scale:
        ctx.warnings.append(
            "HD2D_MOBILE_WEB_PERF_MISSING: configure a Web DPR cap (`allow_hidpi.web=true` + pre-boot JS `devicePixelRatio` cap <= 1.5x or `allow_hidpi.web=false`) and adapt `content_scale_factor` + `scaling_3d_scale` for crisp 60fps mobile play."
        )
    if not has_web_wav_fast_path:
        ctx.warnings.append(
            "HD2D_WEB_AUDIO_GENERATOR_STALL: `AudioStreamGenerator` per-frame GDScript PCM synthesis stalls single-threaded WebAssembly; add an `OS.has_feature('web')` pre-baked looping `AudioStreamWAV` fast path (HD2D-WEB-AUDIO-PERF-01)."
        )

    if coord_wall_files:
        (ctx.issues if (ctx.enforce_strict or ctx.enforce_commercial) else ctx.warnings).append(
            "HD2D_BOUNDARY_COORD_WALL: detected coordinate-projection air-wall clamps/snaps in "
            + ", ".join(coord_wall_files)
            + "; replace with CharacterBody3D.move_and_slide() + coupled StaticBody3D visible diegetic barriers (HD2D-ENV-BOUNDARY-01)."
        )
    if ctx.has_move_input and not (has_physics_actor and has_static_world):
        (ctx.issues if ctx.enforce_commercial else ctx.warnings).append(
            "HD2D_BOUNDARY_NO_PHYSICS_ACTOR: player movement input exists without CharacterBody3D.move_and_slide() + StaticBody3D/-col world barriers (HD2D-ENV-BOUNDARY-01)."
        )

    # 22. HD2D-GDSCRIPT-FMT-01 (v8.1): Generic GDScript parenthesized ternary `%` format trap detector
    format_ternary_mismatch_locations: List[str] = []
    fmt_spec_re = re.compile(r"%(?:[-+#0 ]*\d*(?:\.\d+)?)?[sdfoxX]")

    for gd_path, gd_src in ctx.gd_files:
        clean_src = strip_gd_comments(gd_src)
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
                inner = extract_paren_args(clean_src, i)
                end_paren = i + 1 + len(inner)
                if inner and end_paren < n_src and clean_src[end_paren] == ")":
                    after = clean_src[end_paren + 1 :].lstrip()
                    if after.startswith("%") and not after.startswith("%="):
                        s_strip = inner.strip()
                        parsed1 = parse_gd_string_literal(s_strip, 0)
                        if parsed1 is not None:
                            s1_val, p1_end = parsed1
                            rest1 = s_strip[p1_end:].lstrip()
                            if re.match(r"^if\b", rest1):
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
                                        elif (
                                            d_in == 0
                                            and rest1[j:].startswith("else")
                                            and (j == 0 or not rest1[j - 1].isalnum() and rest1[j - 1] != "_")
                                            and (
                                                j + 4 == len(rest1)
                                                or not rest1[j + 4].isalnum()
                                                and rest1[j + 4] != "_"
                                            )
                                        ):
                                            else_pos = j
                                            break
                                    j += 1
                                if else_pos != -1:
                                    after_else = rest1[else_pos + 4 :].lstrip()
                                    parsed2 = parse_gd_string_literal(after_else, 0)
                                    if parsed2 is not None and after_else[parsed2[1] :].strip() == "":
                                        s2_val = parsed2[0]
                                        has_fmt1 = bool(fmt_spec_re.search(s1_val.replace("%%", "")))
                                        has_fmt2 = bool(fmt_spec_re.search(s2_val.replace("%%", "")))
                                        if has_fmt1 != has_fmt2:
                                            line_no = clean_src[:i].count("\n") + 1
                                            format_ternary_mismatch_locations.append(f"{gd_path.name}:{line_no}")
            i += 1

    if format_ternary_mismatch_locations:
        (ctx.issues if (ctx.enforce_strict or ctx.enforce_commercial) else ctx.warnings).append(
            "HD2D_FORMAT_TERNARY_MISMATCH: detected parenthesized ternary `(\"%...\" if cond else \"...\") % arg` "
            "where one branch lacks a format specifier ("
            + ", ".join(format_ternary_mismatch_locations[:6])
            + "); this crashes at runtime in Godot 4 with 'String formatting error: not all arguments converted'."
        )

    # 24. HD2D-ZONE-SPAWN-01 (v8.3 — Bidirectional Zone Return Spawn Parity)
    zone_trigger_files = [
        p.name for p, src in ctx.gd_files if re.search(r"\badd_zone_exit_trigger\s*\(", strip_gd_comments(src))
    ]
    has_zone_spawn_routing = (len(zone_trigger_files) < 2) or bool(
        re.search(r"\b(entry_spawn|spawn_point|spawn_pos|from_east|from_west|arrival_point)\b", ctx.all_gd_clean)
    )
    if not has_zone_spawn_routing:
        ctx.warnings.append(
            "HD2D_ZONE_MISSING_SPAWN_PARITY: multi-zone `add_zone_exit_trigger` scenes ("
            + ", ".join(zone_trigger_files[:4])
            + ") lack entry-spawn routing (`entry_spawn` / `from_east` / `spawn_point`); returning through a gate will spawn the player at the wrong end (HD2D-ZONE-SPAWN-01)."
        )

    # 27. HD2D-MOBILE-RESPONSIVE-01 (v8.4 — Responsive Mobile Portrait/Landscape HUD & Clean Touch Ergonomics)
    has_mobile_responsive_hud = (not has_mobile_touch_support) or bool(
        re.search(r"size_changed\.connect\s*\(", ctx.all_gd_clean)
        and re.search(r"(?:_apply_responsive_|_update_responsive_layout|_update_viewport_framing)", ctx.all_gd_clean)
    )
    mobile_touch_dev_clutter = bool(re.search(r"\bquick_battle_pressed\b", ctx.all_gd_clean))
    if not has_mobile_responsive_hud:
        ctx.warnings.append(
            "HD2D_MOBILE_HUD_NOT_RESPONSIVE: mobile touch project lacks `size_changed` responsive HUD/camera clamping "
            "(portrait phone panels will clip or overlap; wire `_apply_responsive_hud` per HD2D-MOBILE-RESPONSIVE-01)."
        )
    if mobile_touch_dev_clutter:
        (ctx.issues if (ctx.enforce_strict or ctx.enforce_commercial) else ctx.warnings).append(
            "HD2D_MOBILE_TOUCH_DEV_CLUTTER: mobile touch overlay exposes prototype quick-jump boss shortcut (`quick_battle_pressed`); "
            "keep mobile touch cluster clean with Interact + Menu/Save only (HD2D-MOBILE-RESPONSIVE-01)."
        )

    # 28. HD2D-WEATHER-SYS-01 & HD2D-WEATHER-PARTICLES-01 (v8.5/v8.7)
    has_dynamic_weather_system = ctx.has_dynamic_weather_system
    has_weather_particle_craft = (not has_dynamic_weather_system) or bool(
        re.search(r"\bslant_rad\b", ctx.all_shaders)
        and re.search(r"\bscale_amount_curve\b", ctx.all_gd_clean)
    )
    if ctx.has_move_input and not has_dynamic_weather_system:
        ctx.warnings.append(
            "HD2D_WEATHER_SYSTEM_STATIC: outdoor exploration lacks a dynamic multi-state weather controller "
            "(`HD2DWeatherController` with wind/rain/thunder-lightning/snow + live wind-sway coupling per HD2D-WEATHER-SYS-01)."
        )
    if has_dynamic_weather_system and not has_weather_particle_craft:
        ctx.warnings.append(
            "HD2D_WEATHER_PARTICLE_CRAFT_MISSING: dynamic weather lacks wind-slanted rain (`slant_rad`) and curve-driven "
            "ground ripples / crystalline snow (`scale_amount_curve`); upgrade `hd2d_vfx_particle.gdshader` & `HD2DParticleVFXKit` (HD2D-WEATHER-PARTICLES-01)."
        )

    # 29. HD2D-WEATHER-INTERACTION-01 (v8.8 — Bidirectional Weather ↔ Ground Puddle & Character Physical Coupling)
    has_weather_ground_puddles = ctx.has_weather_ground_puddles
    has_weather_character_coupling = (not (has_dynamic_weather_system and ctx.has_animated_actors)) or bool(
        (
            any(p.name == "hd2d_actor_weather.gdshader" for p in ctx.godot_dir.rglob("*.gdshader") if ".godot" not in p.parts)
            or re.search(r"\bsnow_frost\b", ctx.all_shaders)
        )
        and re.search(r"\bis_position_sheltered\b", ctx.all_gd_clean)
    )
    if has_dynamic_weather_system and ctx.has_animated_actors and (
        not has_weather_ground_puddles or not has_weather_character_coupling
    ):
        ctx.warnings.append(
            "HD2D_WEATHER_WORLD_CHAR_UNCOUPLED: dynamic weather is detached from ground puddles or character physical state "
            "(wire `hd2d_rain_puddle.gdshader` + `add_puddle_zone` AND `hd2d_actor_weather.gdshader` + `is_position_sheltered` per HD2D-WEATHER-INTERACTION-01)."
        )

    # 30. HD2D-DAYNIGHT-WATER-REFLECTION-01 (v8.9 — Day/Night Cycle, Planar Puddle Reflections & Translucent Clear Water)
    has_day_night_cycle = (not (has_dynamic_weather_system and ctx.has_animated_actors)) or bool(
        re.search(r"\b(cycle_time_of_day|set_time_of_day)\b", ctx.all_gd_clean)
    )
    has_planar_puddle_reflection = (
        not (has_weather_ground_puddles and has_dynamic_weather_system and ctx.has_animated_actors)
    ) or bool(
        re.search(r"\bplanar_refl_tex\b", ctx.all_shaders)
        and re.search(r"\bSubViewport\b", ctx.all_gd_clean)
    )
    water_shader_paths = [p for p in ctx.godot_dir.rglob("hd2d_water.gdshader") if ".godot" not in p.parts]
    has_translucent_clear_water = True
    if water_shader_paths:
        w_txt = "\n".join(p.read_text(encoding="utf-8", errors="ignore") for p in water_shader_paths)
        has_water_alpha = bool(re.search(r"\bALPHA\s*=", w_txt))
        has_riverbed_caustics = bool(
            any(p.name == "hd2d_riverbed_caustics.gdshader" for p in ctx.godot_dir.rglob("*.gdshader") if ".godot" not in p.parts)
            or re.search(r"\bcaustic", ctx.all_shaders, re.IGNORECASE)
        )
        has_translucent_clear_water = has_water_alpha and has_riverbed_caustics
    if has_dynamic_weather_system and ctx.has_animated_actors and not has_day_night_cycle:
        ctx.warnings.append(
            "HD2D_DAY_NIGHT_CYCLE_MISSING: dynamic outdoor exploration lacks a Day/Night time-of-day cycle "
            "(`set_time_of_day` / `cycle_time_of_day` with diegetic lamp/window switching per HD2D-DAYNIGHT-WATER-REFLECTION-01)."
        )
    if has_weather_ground_puddles and has_dynamic_weather_system and ctx.has_animated_actors and not has_planar_puddle_reflection:
        ctx.warnings.append(
            "HD2D_PUDDLE_PLANAR_REFLECTION_MISSING: rain puddles lack real-time upside-down planar mirror reflections "
            "(`SubViewport` Layer-1 reflection camera + `planar_refl_tex` per HD2D-DAYNIGHT-WATER-REFLECTION-01)."
        )
    if water_shader_paths and not has_translucent_clear_water:
        ctx.warnings.append(
            "HD2D_WATER_OPAQUE_MURKY: `hd2d_water.gdshader` is opaque (`ALPHA` missing) or lacks submerged riverbed caustics "
            "(`hd2d_riverbed_caustics.gdshader`); render crystal-clear translucent water over a sculpted riverbed (HD2D-DAYNIGHT-WATER-REFLECTION-01)."
        )

    # 32. HD2D-GDSCRIPT-TYPED-ARR-01 (v8.12 — Ban Runtime-Crashing Typed-Array Ternary Assignments)
    typed_array_ternary_locations: List[str] = []
    typed_arr_tern_re = re.compile(r":\s*Array\[[^\]]+\]\s*=\s*[^\n]*\bif\b[^\n]*\belse\b")
    for gd_path, gd_src in ctx.gd_files:
        clean_src = strip_gd_comments(gd_src)
        for line_no, ln in enumerate(clean_src.splitlines(), 1):
            if typed_arr_tern_re.search(ln):
                typed_array_ternary_locations.append(f"{gd_path.name}:{line_no}")
    if typed_array_ternary_locations:
        (ctx.issues if (ctx.enforce_strict or ctx.enforce_commercial) else ctx.warnings).append(
            "HD2D_TYPED_ARRAY_TERNARY_CRASH: detected typed `Array[T] = ... if ... else ...` assignment ("
            + ", ".join(typed_array_ternary_locations[:6])
            + "); Godot 4 ternary expressions evaluate to untyped `Array` and crash at runtime. Assign via `if/else` block or untyped `Array` (HD2D-GDSCRIPT-TYPED-ARR-01)."
        )

    # 35. HD2D-MULTI-SCENE-DEDUP-01 (v8.13 — Data-Driven Multi-Chapter Consolidation)
    duplicate_scene_clone_files: List[str] = []
    clone_groups: Dict[str, List[str]] = {}
    scene_clone_re = re.compile(r"^([a-z][a-z0-9_]*?)(?:_?(?:ch|chapter|act|stage|zone|level)?_?)(\d+)$", re.IGNORECASE)
    for gd_path, _gd_src in ctx.gd_files:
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
        ctx.warnings.append(
            "HD2D_DUPLICATE_SCENE_CLONE_RISK: detected numbered/chaptered duplicate scene script clones ("
            + ", ".join(duplicate_scene_clone_files[:6])
            + "); consolidate into ONE parameterized scene engine driven by a declarative ChapterRegistry (HD2D-MULTI-SCENE-DEDUP-01)."
        )

    # 38. HD2D-MOBILE-THERMAL-GOV-01 (v8.14 — Mobile Thermal Governor & Frustum-Safe Actor Follow)
    uses_full_hd2d_mobile_stack = bool(
        re.search(r"\bHD2DMobileTouchOverlay\b", ctx.all_gd_clean)
        and re.search(r"\bHD2DCameraRig\b", ctx.all_gd_clean)
        and re.search(r"\bHD2DWeatherController\b", ctx.all_gd_clean)
    )
    has_mobile_thermal_gov = (not uses_full_hd2d_mobile_stack) or bool(
        re.search(r"\bEngine\.max_fps\b", ctx.all_gd_clean)
        and re.search(r"\bUPDATE_DISABLED\b", ctx.all_gd_clean)
        and re.search(r"\b(?:set_follow_actor|_clamp_focus_to_keep_actor_on_screen)\b", ctx.all_gd_clean)
    )
    if uses_full_hd2d_mobile_stack and not has_mobile_thermal_gov:
        ctx.warnings.append(
            "HD2D_MOBILE_THERMAL_OR_FRUSTUM_MISSING: mobile HD-2D stack lacks thermal FPS/reflection governance "
            "(`Engine.max_fps`, `SubViewport.UPDATE_DISABLED`) or frustum-safe mobile camera containment (`set_follow_actor`); "
            "update runtime kits per HD2D-MOBILE-THERMAL-GOV-01."
        )

    # 43. HD2D-RUNTIME-KIT-SYNC-01 (v8.19 — Downstream Godot Runtime Kit SHA-256 Drift Gate & v8.16 Track-D Telemetry)
    canonical_godot_dir = Path(__file__).resolve().parents[2] / "runtime" / "godot"
    canonical_shaders_dir = canonical_godot_dir / "shaders"
    drifted_ludus_kits: List[str] = []

    scripts_dir = ctx.godot_dir / "scripts"
    if scripts_dir.is_dir() and canonical_godot_dir.is_dir():
        canonical_scripts = {p.name: p for p in canonical_godot_dir.glob("*.gd") if p.is_file()}
        for vendored in sorted(scripts_dir.glob("*.gd")):
            canon = canonical_scripts.get(vendored.name)
            if canon is not None and _normalized_lf_sha256(vendored) != _normalized_lf_sha256(canon):
                drifted_ludus_kits.append(f"scripts/{vendored.name}")

    shaders_dir = ctx.godot_dir / "shaders"
    if shaders_dir.is_dir() and canonical_shaders_dir.is_dir():
        canonical_shaders = {p.name: p for p in canonical_shaders_dir.glob("*.gdshader") if p.is_file()}
        for vendored in sorted(shaders_dir.glob("*.gdshader")):
            canon = canonical_shaders.get(vendored.name)
            if canon is not None and _normalized_lf_sha256(vendored) != _normalized_lf_sha256(canon):
                drifted_ludus_kits.append(f"shaders/{vendored.name}")

    has_synced_ludus_kits = len(drifted_ludus_kits) == 0
    if drifted_ludus_kits:
        ctx.warnings.append(
            "HD2D_RUNTIME_KIT_DRIFT: vendored harness kits drifted from canonical runtime/godot ("
            + ", ".join(drifted_ludus_kits[:6])
            + "); run 'python3 -m ludus sync-godot-kits --godot-dir <dir>' (HD2D-RUNTIME-KIT-SYNC-01)."
        )

    has_stevens_audio_buses = bool(
        re.search(r"\b(?:ensure_stevens_audio_buses|AudioEffectEQ(?:6|10|21)?)\b", ctx.all_gd_clean)
    )
    has_reduced_motion_camera = bool(re.search(r"\breduced_motion\b", ctx.all_gd_clean))
    has_gilland_erosion_vfx = bool(re.search(r"\berosion_progress\b", ctx.all_shaders + "\n" + ctx.all_gd_clean))

    # 76. HD2D-GLB-WHEEL-TRAP-01 (v8.40 — Ban Raw `_Wheel`/`-wheel` GLB Suffixes Auto-Converted to VehicleWheel3D)
    wheel_suffix_glb_traps: List[str] = []
    for glb_path in sorted(ctx.godot_dir.rglob("*.glb")):
        if ".godot" in glb_path.parts or not glb_path.is_file():
            continue
        for node_name in find_glb_wheel_suffix_traps(glb_path):
            wheel_suffix_glb_traps.append(f"{glb_path.name}:{node_name}")
    if wheel_suffix_glb_traps:
        (ctx.issues if (ctx.enforce_strict or ctx.enforce_commercial) else ctx.warnings).append(
            "HD2D_GLB_WHEEL_SUFFIX_TRAP: GLB node/mesh names ending in `_Wheel`/`-wheel` ("
            + ", ".join(wheel_suffix_glb_traps[:6])
            + ") are silently converted to physics-drifting `VehicleWheel3D` nodes by Godot 4; rename suffix (e.g. `_WheelRim`) (HD2D-GLB-WHEEL-TRAP-01)."
        )

    ctx.metrics.update(
        {
            "coord_wall_files": coord_wall_files,
            "has_zero_invisible_walls_physics": has_zero_invisible_walls_physics,
            "has_mobile_touch_support": has_mobile_touch_support,
            "has_mobile_web_perf_and_scale": has_mobile_web_perf_and_scale,
            "has_web_wav_fast_path": has_web_wav_fast_path,
            "format_ternary_mismatch_locations": format_ternary_mismatch_locations,
            "has_zone_spawn_routing": has_zone_spawn_routing,
            "has_mobile_responsive_hud": has_mobile_responsive_hud,
            "mobile_touch_dev_clutter": mobile_touch_dev_clutter,
            "has_dynamic_weather_system": has_dynamic_weather_system,
            "has_weather_particle_craft": has_weather_particle_craft,
            "has_weather_ground_puddles": has_weather_ground_puddles,
            "has_weather_character_coupling": has_weather_character_coupling,
            "has_day_night_cycle": has_day_night_cycle,
            "has_planar_puddle_reflection": has_planar_puddle_reflection,
            "has_translucent_clear_water": has_translucent_clear_water,
            "typed_array_ternary_locations": typed_array_ternary_locations,
            "duplicate_scene_clone_files": duplicate_scene_clone_files,
            "has_mobile_thermal_gov": has_mobile_thermal_gov,
            "drifted_ludus_kits": drifted_ludus_kits,
            "has_synced_ludus_kits": has_synced_ludus_kits,
            "has_stevens_audio_buses": has_stevens_audio_buses,
            "has_reduced_motion_camera": has_reduced_motion_camera,
            "has_gilland_erosion_vfx": has_gilland_erosion_vfx,
            "wheel_suffix_glb_traps": wheel_suffix_glb_traps,
        }
    )
