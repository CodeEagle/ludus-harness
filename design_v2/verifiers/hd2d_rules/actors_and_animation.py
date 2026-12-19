"""Actor craft, 8-dir locomotion, stride alternation, animation integrity, texel, height & HD dialogue bust rules (Rules 7, 12, 17, 19, 20, 23, 36, 41, 42)."""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from .context import (
    HD2DAuditContext,
    extract_paren_args,
    split_top_args,
    strip_gd_comments,
)


def run_actors_and_animation_rules(ctx: HD2DAuditContext) -> None:
    """Evaluate HD2D-TEXEL-01, HD2D-8DIR-01, HD2D-WAYFIND-01, HD2D-LOCO-STRIDE-01, HD2D-ANIM-INTEGRITY-01, HD2D-CHAR-DISTINCT-01, HD2D-CHAR-STYLE-01, HD2D-TEXEL-UNIFY-01."""
    # 7. HD2D-TEXEL-01 & HD2D-ANIM-01 (v6.3): Anti-placeholder procedural character texel clash & living SpriteFrames
    has_animated_actors = ctx.has_animated_actors
    has_proc_block_actor = bool(
        re.search(
            r"func\s+_?make_(?:villager|npc|enemy|character|hero)[a-z0-9_]*[\s\S]{0,420}?Image\.create\(\s*(?:16|24|32|48|64)\s*,\s*(?:16|24|32|48|64)",
            ctx.all_gd,
            re.IGNORECASE,
        )
    )
    if has_proc_block_actor:
        (ctx.issues if ctx.enforce_strict else ctx.warnings).append(
            "HD2D_TEXEL_CLASH_PROCEDURAL_ACTOR: detected low-res procedural Image.create(<=64px) character/NPC/enemy builder; "
            "use matching-density sliced pixel sheets (`cel_spritesheet_slicer.py` + `hd2d_spriteframes_foundry.py`) so NPCs & enemies match hero texel craft."
        )

    # 12. HD2D-8DIR-01, HD2D-ATLAS-PACK-01 & HD2D-POV-01 (v6.8)
    dir8_actors = 0
    oversized_atlases: List[str] = []
    for meta_p in ctx.meta_files:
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
        re.search(r"(vector_to_dir8|update_locomotion|walk_nw|walk_se)", ctx.all_gd + "\n" + ctx.all_tres)
    )
    if oversized_atlases:
        ctx.issues.append(
            "HD2D_ATLAS_EXCEEDS_WEBGL2_4096: animated sprite sheets exceed 4096x4096 WebGL2 limit: "
            + ", ".join(oversized_atlases)
            + ". Repack with compact 2D atlas layout in hd2d_spriteframes_foundry.py."
        )
    has_dynamic_pov = bool(
        re.search(r"(active_party_ids|set_story_act|set_active_party|pov_character)", ctx.all_gd, re.IGNORECASE)
    )
    has_storyboard_doc = (ctx.project_root / "docs" / "STORYBOARD.md").is_file()
    if not has_8dir_locomotion:
        ctx.warnings.append(
            "HD2D_8DIR_MISSING_LOCOMOTION: upgrade character movement to 8-direction animation states (`walk_nw`/`walk_se`)."
        )
    if not has_dynamic_pov:
        ctx.warnings.append(
            "HD2D_POV_MISSING_DYNAMIC_PARTY: drive active party / POV dynamically from story state rather than static full-party spawns."
        )
    if not has_storyboard_doc:
        ctx.warnings.append("HD2D_STORYBOARD_MISSING: add `docs/STORYBOARD.md` shot-by-shot camera & narrative plan.")

    # 17. HD2D-WAYFIND-01 & HD2D-LOCO-STRIDE-01 (v7.8/v7.9)
    has_walkable_path_affordance = bool(
        re.search(
            r"(WalkableRoad|walkable_road|walkable_path|runner_curb|stepping_stone|Signpost|wayfinding|px_dirt_path|add_road_ribbon)",
            ctx.all_gd,
            re.IGNORECASE,
        )
    )
    if ctx.has_move_input and not has_walkable_path_affordance:
        ctx.warnings.append(
            "HD2D_WAYFIND_LOW_CONTRAST: no dedicated walkable thoroughfare vs non-walkable border visual affordance found "
            "(add contrasting walkable road ribbons, runner curbs, stepping stones, or signposts per HD2D-WAYFIND-01)."
        )

    frozen_side_walk_actors: List[str] = []
    checked_side_walk_actors = 0
    anim_dir = ctx.godot_dir / "assets" / "sprites" / "animated"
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
        ctx.warnings.append(
            f"HD2D_LOCO_FROZEN_SIDE_WALK: horizontal walk rows have frozen non-alternating feet ({', '.join(frozen_side_walk_actors[:4])}); "
            "run `hd2d_spriteframes_foundry.py` v7.8 seamless 4-phase stride repair (HD2D-LOCO-STRIDE-01)."
        )

    # 19. HD2D-ANIM-INTEGRITY-01 (v8.1): SpriteFrames `.tres` & `_anim_meta.json` UV bounds + non-empty frame integrity
    anim_integrity_errors: List[str] = []
    if ctx.meta_files or ctx.frames_tres_files:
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

            for meta_p in ctx.meta_files:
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
                        sheet_p = ctx.godot_dir / s_res[len("res://"):]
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

            for tres_p in ctx.frames_tres_files:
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
                        ext_tex_map[im_id.group(1)] = ctx.godot_dir / rel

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
        (ctx.issues if (ctx.enforce_strict or ctx.enforce_commercial) else ctx.warnings).append(
            "HD2D_ANIM_FRAME_INTEGRITY_FAIL: " + "; ".join(anim_integrity_errors[:6])
        )

    # 20. HD2D-CHAR-DISTINCT-01 (v8.1 — 100% naming-agnostic structural check)
    distinct_spriteframes_count = len(ctx.frames_tres_files)
    clone_reuse_reasons: List[str] = []
    if len(ctx.portrait_files) >= 3 and distinct_spriteframes_count <= 1:
        clone_reuse_reasons.append(
            f"portraits={len(ctx.portrait_files)} while distinct *_frames.tres={distinct_spriteframes_count}"
        )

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

    for gd_path, gd_src in ctx.gd_files:
        clean_src = strip_gd_comments(gd_src)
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
            param_names = [p.split(":")[0].split("=")[0].strip() for p in split_top_args(params_raw) if p.strip()]

            for sm in re.finditer(r"\b\w+\.setup\s*\(", fn_body):
                arg_str = extract_paren_args(fn_body, sm.end() - 1)
                args_list = split_top_args(arg_str)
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

        for sm in re.finditer(r"\b(\w+)\.setup\s*\(", clean_src):
            recv = sm.group(1)
            pos = sm.start()
            enclosing = next((fn for fn, s0, s1 in func_ranges if s0 <= pos < s1), None)
            if enclosing in wrappers and wrappers[enclosing][0] is not None:
                continue
            arg_str = extract_paren_args(clean_src, sm.end() - 1)
            args_list = split_top_args(arg_str)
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

        for wname, (fixed_tpath, param_idx) in wrappers.items():
            for cm in re.finditer(rf"(?<!func\s)\b{re.escape(wname)}\s*\(", clean_src):
                line_start = clean_src.rfind("\n", 0, cm.start()) + 1
                if re.match(r"^\s*func\s+", clean_src[line_start : cm.start()]):
                    continue
                arg_str = extract_paren_args(clean_src, cm.end() - 1)
                args_list = split_top_args(arg_str)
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
        ctx.warnings.append(
            "HD2D_NPC_CLONE_REUSE: distinct named/tinted world actors share the same SpriteFrames `.tres` ("
            + "; ".join(clone_reuse_reasons[:4])
            + "); assign independent SpriteFrames bundles per distinct NPC/companion (HD2D-CHAR-DISTINCT-01)."
        )

    # 23. HD2D-CHAR-STYLE-01 (v8.2 — Single-Medium Character Purity / Anti Blender-Doll Style Clash)
    blender_doll_sprite_scripts: List[str] = []
    for py_p in sorted(ctx.project_root.glob("scripts/*.py")):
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
        (ctx.issues if (ctx.enforce_strict or ctx.enforce_commercial) else ctx.warnings).append(
            "HD2D_CHAR_BLENDER_DOLL_STYLE_CLASH: detected crude Blender primitive-mesh character sprite renderer ("
            + ", ".join(blender_doll_sprite_scripts[:4])
            + "); never mix blocky 3D primitive doll sprites with hand-pixelled 2D HD-2D heroes (HD2D-CHAR-STYLE-01)."
        )

    # 36. HD2D-TEXEL-UNIFY-01 (v8.13 — Cross-Source 8-Dir Party Texel & Scale Unification)
    dir8_actor_heights: Dict[str, int] = {}
    _req_dir8_keys = ("walk_s", "walk_n", "walk_e", "walk_w", "walk_ne", "walk_nw", "walk_se", "walk_sw")
    for meta_p in ctx.meta_files:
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
        (ctx.issues if ctx.enforce_strict else ctx.warnings).append(
            f"HD2D_PARTY_SCALE_MISMATCH: 8-dir playable actor cell heights diverge by {party_scale_height_ratio:.2f}x (> 1.85x) "
            f"across {dict(sorted(dir8_actor_heights.items()))}; normalize merged sheets to a unified texel height before packing (HD2D-TEXEL-UNIFY-01)."
        )

    # 41. HD2D-ACTOR-HEIGHT-01 (v8.18 — Oblique Actor Height Compensation & Humanoid World Scale)
    has_actor_height_presence = True
    actor_kit_srcs = [
        strip_gd_comments(src)
        for p, src in ctx.gd_files
        if p.name == "hd2d_animated_actor.gd" or re.search(r"^\s*class_name\s+HD2DAnimatedActor\b", src, re.M)
    ]
    compact_dir8_actors: List[str] = []
    for meta_p in ctx.meta_files:
        try:
            mdata = json.loads(meta_p.read_text(encoding="utf-8", errors="ignore"))
        except Exception:
            continue
        anims = mdata.get("animations")
        if not isinstance(anims, dict) or not ("walk_s" in anims or "idle_s" in anims):
            continue
        hs: List[int] = []
        for ak, ameta in anims.items():
            if not isinstance(ameta, dict):
                continue
            if ak.startswith(("walk_", "idle_")):
                for reg in ameta.get("regions", []):
                    if isinstance(reg, dict) and int(reg.get("h", 0)) > 0:
                        hs.append(int(reg["h"]))
        if hs:
            hs.sort()
            med_h = hs[len(hs) // 2]
            if med_h <= 160:
                compact_dir8_actors.append(f"{meta_p.stem}({med_h}px)")

    if actor_kit_srcs and compact_dir8_actors:
        actor_kit_all = "\n".join(actor_kit_srcs)
        has_oblique_comp = bool(
            re.search(r"\boblique_height_compensation\b|scale\s*=\s*Vector3\s*\(\s*1\.0\s*,\s*1\.", actor_kit_all)
        )
        tiny_setup_hits: List[str] = []
        _non_humanoid_re = re.compile(r"(boss|giant|colossus|titan|monster|dragon|prop|fx|effect)", re.IGNORECASE)
        for gd_path, gd_src in ctx.gd_files:
            clean_src = strip_gd_comments(gd_src)
            for sm in re.finditer(r"\b\w+\.setup\s*\(", clean_src):
                arg_str = extract_paren_args(clean_src, sm.end() - 1)
                args_list = split_top_args(arg_str)
                if len(args_list) < 2:
                    continue
                if _non_humanoid_re.search(args_list[0]):
                    continue
                num_m = re.match(r"^\s*([0-9]*\.[0-9]+)\s*$", args_list[1])
                if num_m and float(num_m.group(1)) < 0.0124:
                    tiny_setup_hits.append(f"{gd_path.name}(pixel_size={num_m.group(1)})")
        if (not has_oblique_comp) or tiny_setup_hits:
            has_actor_height_presence = False
            h_reasons: List[str] = []
            if not has_oblique_comp:
                h_reasons.append("HD2DAnimatedActor missing oblique_height_compensation (Vector3(1.0, 1.12, 1.0))")
            if tiny_setup_hits:
                h_reasons.append("humanoid .setup() pixel_size < 0.0124: " + ", ".join(tiny_setup_hits[:4]))
            ctx.warnings.append(
                "HD2D_ACTOR_WORLD_SCALE_TOO_SMALL: compact 8-dir actors ("
                + ", ".join(compact_dir8_actors[:4])
                + ") lack world height presence — "
                + "; ".join(h_reasons)
                + " (HD2D-ACTOR-HEIGHT-01)."
            )

    # 42. HD2D-DIALOGUE-BUST-HD-01 (v8.18 — HD Illustrated Dialogue Bust Resolution & Smooth Linear Filtering)
    has_hd_dialogue_busts = True
    portraits_dir = ctx.godot_dir / "assets" / "portraits"
    bust_files = sorted(portraits_dir.glob("bust_*.png")) if portraits_dir.is_dir() else []
    if bust_files:
        lowres_busts: List[str] = []
        try:
            from PIL import Image as _PILImage

            for bp in bust_files:
                with _PILImage.open(bp) as bim:
                    bw, bh = bim.size
                if bh < 420:
                    lowres_busts.append(f"{bp.name}({bw}x{bh})")
        except Exception as exc:
            lowres_busts.append(f"bust_read_error({exc})")

        nearest_bust_hits: List[str] = []
        direct_nearest_re = re.compile(
            r"(?:_bust_|DialogueBust)[^\n]*texture_filter\s*=\s*[^\n]*TEXTURE_FILTER_NEAREST",
            re.IGNORECASE,
        )
        br_nearest_re = re.compile(r"\bbr\.texture_filter\s*=\s*[^\n]*TEXTURE_FILTER_NEAREST")
        for gd_path, gd_src in ctx.gd_files:
            clean_src = strip_gd_comments(gd_src)
            if direct_nearest_re.search(clean_src):
                nearest_bust_hits.append(gd_path.name)
                continue
            for m in br_nearest_re.finditer(clean_src):
                win = clean_src[max(0, m.start() - 400) : min(len(clean_src), m.end() + 400)]
                if "DialogueBust" in win:
                    nearest_bust_hits.append(gd_path.name)
                    break

        if lowres_busts or nearest_bust_hits:
            has_hd_dialogue_busts = False
            b_reasons: List[str] = []
            if lowres_busts:
                b_reasons.append("bust height < 420px: " + ", ".join(lowres_busts[:4]))
            if nearest_bust_hits:
                b_reasons.append("TEXTURE_FILTER_NEAREST on DialogueBust: " + ", ".join(nearest_bust_hits[:4]))
            ctx.warnings.append(
                "HD2D_DIALOGUE_BUST_LOWRES_OR_NEAREST: illustrated dialogue busts fail HD clarity check ("
                + "; ".join(b_reasons)
                + "); use >= 420px illustrated portraits with smooth linear + mipmap filtering (HD2D-DIALOGUE-BUST-HD-01)."
            )

    ctx.metrics.update(
        {
            "has_animated_actors": has_animated_actors,
            "proc_block_actor_detected": has_proc_block_actor,
            "has_8dir_locomotion": has_8dir_locomotion,
            "dir8_actors_count": dir8_actors,
            "oversized_atlases": oversized_atlases,
            "has_dynamic_pov": has_dynamic_pov,
            "has_storyboard_doc": has_storyboard_doc,
            "has_walkable_path_affordance": has_walkable_path_affordance,
            "has_side_walk_stride_alternation": has_side_walk_stride_alternation,
            "frozen_side_walk_actors": frozen_side_walk_actors,
            "has_anim_integrity": has_anim_integrity,
            "anim_integrity_errors": anim_integrity_errors,
            "npc_clone_reuse_detected": npc_clone_reuse_detected,
            "distinct_spriteframes_count": distinct_spriteframes_count,
            "blender_doll_sprite_scripts": blender_doll_sprite_scripts,
            "party_scale_height_ratio": party_scale_height_ratio,
            "has_actor_height_presence": has_actor_height_presence,
            "has_hd_dialogue_busts": has_hd_dialogue_busts,
        }
    )
