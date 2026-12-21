#!/usr/bin/env python3
"""
LUDUS-HARNESS v8.11 — Universal Rigged Character `.GLB` Exporter
(`design_v2/foundry/blender_character_glb_exporter.py`)

100% game-agnostic, declarative headless Blender 5.x pipeline that converts any
`gltf_humanoid_v3` character spec JSON into a compact, hardware-skinned glTF 2.0
binary (`.glb`) with:
  - 2–3 active draw calls per character (`actor_core`, `outfit__<garment_id>`, `flag__<idx>`),
    each consolidated to a single shared material & single glTF primitive.
  - Per-face-corner `TEXCOORD_0` palette index encoding (`u = (mat_id + 0.5) / 64.0, v = 0.5`)
    and linear `COLOR_0` vertex colors for O(1) GPU palette/outfit remapping.
  - Clean baked skeletal animations (one named NLA track per spec clip, all raw vendor
    actions pruned, root vertical/horizontal ground-lock baked into root bone local space).
  - Embedded `ludus.actor_glb.v1` schema metadata in node/mesh extras + binary self-validation.

Usage:
  blender --background --python design_v2/foundry/blender_character_glb_exporter.py -- \\
      --spec <spec.json> --out-glb <out.glb> [--facing-yaw-deg 0.0] [--fps 24]
"""
from __future__ import annotations

import argparse
import json
import math
import os
import shutil
import struct
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple


def _find_blender_executable() -> str:
    env_bin = os.environ.get("BLENDER_BIN")
    if env_bin and Path(env_bin).is_file():
        return env_bin
    for candidate in (
        shutil.which("blender"),
        "/opt/homebrew/bin/blender",
        "/usr/local/bin/blender",
        "/usr/bin/blender",
        "/Applications/Blender.app/Contents/MacOS/Blender",
    ):
        try:
            if candidate and Path(candidate).is_file():
                return str(candidate)
        except OSError:
            continue
    raise FileNotFoundError("Blender executable not found (set BLENDER_BIN or install Blender 4.x/5.x).")


def _normalize_anim_list(spec: Dict[str, Any]) -> List[Dict[str, Any]]:
    raw_anims = spec.get("animations") or {}
    anim_list: List[Dict[str, Any]] = []
    if isinstance(raw_anims, dict):
        for aname, adef in raw_anims.items():
            entry = dict(adef or {})
            entry.setdefault("name", str(aname))
            anim_list.append(entry)
    elif isinstance(raw_anims, list):
        anim_list = [dict(a) for a in raw_anims]
    return anim_list


def _normalize_outfits(spec: Dict[str, Any]) -> Tuple[str, Dict[str, Dict[str, Any]]]:
    raw_outfits = spec.get("outfits")
    outfits_list: List[Dict[str, Any]] = []
    if isinstance(raw_outfits, dict) and len(raw_outfits) > 0:
        for oid, odef in raw_outfits.items():
            entry = dict(odef or {})
            entry["id"] = str(entry.get("id") or oid)
            outfits_list.append(entry)
    elif isinstance(raw_outfits, list) and len(raw_outfits) > 0:
        for idx_o, odef in enumerate(raw_outfits):
            entry = dict(odef or {})
            entry["id"] = str(entry.get("id") or f"outfit_{idx_o}")
            outfits_list.append(entry)

    if not outfits_list:
        return "default", {
            "default": {
                "slots": {},
                "flags": [],
                "material_remaps": {},
            }
        }

    default_id = str(spec.get("default_outfit") or outfits_list[0]["id"])
    if not any(o["id"] == default_id for o in outfits_list):
        default_id = outfits_list[0]["id"]

    out_map: Dict[str, Dict[str, Any]] = {}
    for o in outfits_list:
        oid = str(o["id"])
        raw_flags = o.get("flags") or {}
        if isinstance(raw_flags, dict):
            enabled_flags = sorted(str(k) for k, v in raw_flags.items() if bool(v))
        elif isinstance(raw_flags, (list, tuple)):
            enabled_flags = [str(x) for x in raw_flags]
        else:
            enabled_flags = []
        raw_remaps = o.get("material_remaps") or {}
        remaps = {str(k): str(v) for k, v in raw_remaps.items()} if isinstance(raw_remaps, dict) else {}
        out_map[oid] = {
            "slots": dict(o.get("slots") or {}),
            "flags": enabled_flags,
            "material_remaps": remaps,
        }
    return default_id, out_map


def _canonical_cond(val: Any) -> Any:
    if val is None:
        return None
    if isinstance(val, (list, tuple, set)):
        return tuple(str(x) for x in val)
    return str(val)


def _build_palette_entries(
    spec: Dict[str, Any],
    mesh_records: Sequence[Dict[str, Any]],
    outfits_meta: Dict[str, Dict[str, Any]],
    default_stage_mats: Dict[str, Dict[str, Any]],
    default_facial_mats: Dict[str, Dict[str, Any]],
    hex_to_linear_rgba_fn: Any,
) -> Tuple[List[Dict[str, Any]], Dict[str, int]]:
    raw_materials: Dict[str, Any] = dict(spec.get("materials") or {})
    ordered_keys: List[str] = []

    def _register_key(mk: str) -> None:
        if mk and mk not in ordered_keys:
            ordered_keys.append(mk)

    # 1. Spec-declared materials first
    for mk in raw_materials.keys():
        _register_key(str(mk))

    # 2. Material slots referenced on any mesh record
    emi_override_by_key: Dict[str, str] = {}
    for rec in mesh_records:
        skeys = list(rec.get("slot_mat_keys") or [])
        for mk in skeys:
            _register_key(str(mk))
        ek = rec.get("emi_key")
        if ek and skeys:
            target_mk = str(skeys[-1])
            em_def = raw_materials.get(ek) or default_stage_mats.get(ek)
            em_hex = em_def if isinstance(em_def, str) else (em_def.get("color") if isinstance(em_def, dict) else None)
            if em_hex:
                emi_override_by_key[target_mk] = str(em_hex)

    # 3. Outfit material remap source & target keys
    for odef in outfits_meta.values():
        for fk, tk in (odef.get("material_remaps") or {}).items():
            _register_key(str(fk))
            _register_key(str(tk))

    if not ordered_keys:
        ordered_keys = ["default_mat"]

    if len(ordered_keys) > 64:
        ordered_keys = ordered_keys[:64]

    fallback_catalog = dict(default_stage_mats)
    fallback_catalog.update(default_facial_mats)

    materials_out: List[Dict[str, Any]] = []
    mat_key_to_id: Dict[str, int] = {}

    for idx, mk in enumerate(ordered_keys):
        mdef_raw = raw_materials.get(mk)
        if mdef_raw is None:
            mdef_raw = fallback_catalog.get(mk, {})
        mdef = {"color": mdef_raw} if isinstance(mdef_raw, str) else dict(mdef_raw or {})

        ramp = mdef.get("ramp")
        if isinstance(ramp, (list, tuple)) and len(ramp) >= 2:
            base_hex = str(ramp[1])
        elif isinstance(ramp, (list, tuple)) and len(ramp) == 1:
            base_hex = str(ramp[0])
        else:
            base_hex = str(mdef.get("color") or "#667484")

        base_lin = [round(float(c), 5) for c in hex_to_linear_rgba_fn(base_hex)[:3]]
        rough = round(max(0.06, min(0.95, float(mdef.get("roughness", 0.55)))), 4)
        porosity = round(max(0.0, min(1.0, float(mdef.get("porosity", 0.45)))), 4)
        metal = float(mdef.get("metallic", 0.0))
        if metal == 0.0 and porosity <= 0.08 and "glint" not in mk and "shades" not in mk:
            metal = 0.85
        metal = round(max(0.0, min(1.0, metal)), 4)

        is_emissive = bool(
            mdef.get("emission_color")
            or mk in emi_override_by_key
            or float(mdef.get("strength", 0.0)) > 0.0
            or mk.endswith("_emi")
            or "holo" in mk.lower()
            or "glow" in mk.lower()
            or mk in {"blade_edge", "smear_cyan", "muzzle_flash"}
        )
        if is_emissive:
            ec_hex = str(mdef.get("emission_color") or emi_override_by_key.get(mk) or base_hex)
            emi_lin = [round(float(c), 5) for c in hex_to_linear_rgba_fn(ec_hex)[:3]]
            emi_strength = round(max(0.5, float(mdef.get("strength") or 2.0)), 4)
        else:
            emi_lin = [0.0, 0.0, 0.0]
            emi_strength = 0.0

        mat_key_to_id[mk] = idx
        materials_out.append({
            "id": idx,
            "key": mk,
            "base_linear": base_lin,
            "roughness": rough,
            "metallic": metal,
            "porosity": porosity,
            "emissive_linear": emi_lin,
            "emissive_strength": emi_strength,
        })

    return materials_out, mat_key_to_id


def _create_action_from_captured_frames(
    rig_obj: Any,
    clip_name: str,
    def_bones: Sequence[str],
    frame_times_kf: Sequence[float],
    captured_trs: Sequence[Dict[str, Tuple[Tuple[float, float, float], Tuple[float, float, float, float], Tuple[float, float, float]]]],
) -> Any:
    """
    Build a clean Blender Action with exact bone-local TRS keyframes for every deform bone,
    compatible with both Blender 5.x slotted actions and Blender 4.x legacy fcurves.
    """
    import bpy

    act = bpy.data.actions.new(name=clip_name)
    act.use_fake_user = False

    # Resolve target fcurves container (Blender 5.x layered/slotted API or 4.x flat API)
    fcurves = None
    slot = None
    if hasattr(act, "layers") and hasattr(act, "slots"):
        slot = act.slots.new(id_type="OBJECT", name=rig_obj.name)
        layer = act.layers.new(name="Layer") if len(act.layers) == 0 else act.layers[0]
        strip = layer.strips.new(type="KEYFRAME") if len(layer.strips) == 0 else layer.strips[0]
        cb = strip.channelbag(slot, ensure=True)
        fcurves = cb.fcurves
    else:
        fcurves = act.fcurves

    n_kf = len(frame_times_kf)
    if n_kf == 0:
        return act, slot

    for bn in def_bones:
        # Ensure quaternion sign continuity across consecutive keyframes (prevent slerp flips!)
        locs: List[Tuple[float, float, float]] = []
        rots: List[Tuple[float, float, float, float]] = []
        scls: List[Tuple[float, float, float]] = []
        prev_q: Optional[Tuple[float, float, float, float]] = None
        for fr_map in captured_trs:
            loc, rq, scl = fr_map[bn]
            if prev_q is not None:
                dot = prev_q[0] * rq[0] + prev_q[1] * rq[1] + prev_q[2] * rq[2] + prev_q[3] * rq[3]
                if dot < 0.0:
                    rq = (-rq[0], -rq[1], -rq[2], -rq[3])
            prev_q = rq
            locs.append(loc)
            rots.append(rq)
            scls.append(scl)

        # Write location, rotation_quaternion, and scale channels (skip constant identity scale if static 1,1,1)
        loc_path = f'pose.bones["{bn}"].location'
        rot_path = f'pose.bones["{bn}"].rotation_quaternion'
        scl_path = f'pose.bones["{bn}"].scale'

        has_loc_motion = any(
            abs(v[0]) > 1e-5 or abs(v[1]) > 1e-5 or abs(v[2]) > 1e-5 for v in locs
        )
        has_rot_motion = any(
            abs(v[0] - 1.0) > 1e-5 or abs(v[1]) > 1e-5 or abs(v[2]) > 1e-5 or abs(v[3]) > 1e-5
            for v in rots
        )
        has_scl_motion = any(
            abs(v[0] - 1.0) > 1e-4 or abs(v[1] - 1.0) > 1e-4 or abs(v[2] - 1.0) > 1e-4 for v in scls
        )

        def _is_constant(seq: Sequence[Tuple[float, ...]], eps: float = 1e-5) -> bool:
            first = seq[0]
            return all(max(abs(v[i] - first[i]) for i in range(len(first))) <= eps for v in seq[1:])

        def _write_vec_channel(data_path: str, dim: int, seq: Sequence[Tuple[float, ...]]) -> None:
            if n_kf > 2 and _is_constant(seq):
                use_times = [frame_times_kf[0], frame_times_kf[-1]]
                use_seq = [seq[0], seq[-1]]
            else:
                use_times = list(frame_times_kf)
                use_seq = list(seq)
            m_kf = len(use_times)
            for ci in range(dim):
                fc = fcurves.new(data_path=data_path, index=ci)
                fc.keyframe_points.add(m_kf)
                flat_co: List[float] = []
                for ki in range(m_kf):
                    flat_co.append(float(use_times[ki]))
                    flat_co.append(float(use_seq[ki][ci]))
                fc.keyframe_points.foreach_set("co", flat_co)
                for kp in fc.keyframe_points:
                    kp.interpolation = "LINEAR"
                fc.update()

        if has_loc_motion or bn == def_bones[0]:
            _write_vec_channel(loc_path, 3, locs)
        if has_rot_motion or bn == def_bones[0]:
            _write_vec_channel(rot_path, 4, rots)
        if has_scl_motion:
            _write_vec_channel(scl_path, 3, scls)

    return act, slot


def _parse_and_validate_glb(
    glb_path: Path,
    expected_clip_count: int,
    expected_name: str,
) -> Dict[str, Any]:
    """Parse exported binary GLB JSON chunk and assert strict `ludus.actor_glb.v1` invariants."""
    raw = glb_path.read_bytes()
    if len(raw) < 20:
        raise RuntimeError(f"Exported GLB too small ({len(raw)} bytes): {glb_path}")
    magic, version, total_len = struct.unpack_from("<4sII", raw, 0)
    if magic != b"glTF" or version != 2:
        raise RuntimeError(f"Invalid GLB header magic={magic!r} version={version}")
    chunk_len, chunk_type = struct.unpack_from("<I4s", raw, 12)
    if chunk_type != b"JSON":
        raise RuntimeError(f"Expected JSON chunk first, got {chunk_type!r}")
    gltf = json.loads(raw[20 : 20 + chunk_len].decode("utf-8"))

    # Locate ludus_actor_glb metadata in node or mesh extras
    actor_meta: Optional[Dict[str, Any]] = None
    for coll_key in ("nodes", "meshes"):
        for item in gltf.get(coll_key) or []:
            ex = item.get("extras") or {}
            if "ludus_actor_glb" in ex:
                val = ex["ludus_actor_glb"]
                actor_meta = json.loads(val) if isinstance(val, str) else val
                break
        if actor_meta is not None:
            break

    if not isinstance(actor_meta, dict) or actor_meta.get("schema") != "ludus.actor_glb.v1":
        raise RuntimeError("Missing or invalid `ludus.actor_glb.v1` metadata in exported GLB extras!")
    if actor_meta.get("name") != expected_name:
        raise RuntimeError(f"GLB metadata name mismatch: {actor_meta.get('name')!r} != {expected_name!r}")

    skins = gltf.get("skins") or []
    animations = gltf.get("animations") or []
    meshes = gltf.get("meshes") or []
    nodes = gltf.get("nodes") or []
    accessors = gltf.get("accessors") or []

    if len(skins) < 1:
        raise RuntimeError("Exported GLB has 0 skins!")
    if len(animations) < expected_clip_count:
        raise RuntimeError(
            f"Exported GLB animation count {len(animations)} < expected {expected_clip_count}!"
        )

    mesh_prim_counts: Dict[str, int] = {}
    total_triangles = 0
    core_triangles = 0
    for mesh_idx, m in enumerate(meshes):
        mname = str(m.get("name") or f"mesh_{mesh_idx}")
        prims = m.get("primitives") or []
        if len(prims) != 1:
            raise RuntimeError(f"Mesh '{mname}' has {len(prims)} primitives (expected exactly 1)!")
        p0 = prims[0]
        attrs = p0.get("attributes") or {}
        if "TEXCOORD_0" not in attrs or "COLOR_0" not in attrs:
            raise RuntimeError(f"Mesh '{mname}' missing required TEXCOORD_0 or COLOR_0 attribute!")
        # Verify binary TEXCOORD_0 palette encoding: v == 0.5 and u in [0.5/64, 63.5/64]
        uv_acc = accessors[attrs["TEXCOORD_0"]]
        buffer_views = gltf.get("bufferViews") or []
        bin_chunk_offset = 20 + chunk_len + 8
        if uv_acc.get("componentType") == 5126 and uv_acc.get("type") == "VEC2" and len(raw) > bin_chunk_offset:
            bv = buffer_views[int(uv_acc["bufferView"])]
            byte_off = bin_chunk_offset + int(bv.get("byteOffset", 0)) + int(uv_acc.get("byteOffset", 0))
            stride = int(bv.get("byteStride") or 8)
            sample_n = min(int(uv_acc["count"]), 256)
            for si_uv in range(sample_n):
                u_s, v_s = struct.unpack_from("<ff", raw, byte_off + si_uv * stride)
                if abs(v_s - 0.5) > 0.02 or u_s < (0.5 / 64.0 - 0.004) or u_s > (63.5 / 64.0 + 0.004):
                    raise RuntimeError(
                        f"Mesh '{mname}' has corrupted TEXCOORD_0 palette UV ({u_s:.4f}, {v_s:.4f}) at vertex {si_uv}!"
                    )
        idx_acc = p0.get("indices")
        if idx_acc is not None:
            tris = int(accessors[idx_acc]["count"]) // 3
        else:
            tris = int(accessors[attrs["POSITION"]]["count"]) // 3
        total_triangles += tris
        if mname == "actor_core" or mname.startswith("actor_core"):
            core_triangles += tris
        mesh_prim_counts[mname] = len(prims)

    has_core = any(
        str(n.get("name") or "") == "actor_core"
        or (isinstance(n.get("extras"), dict) and "ludus_mesh_meta" in n["extras"])
        for n in nodes
    )
    if not has_core:
        raise RuntimeError("Exported GLB missing `actor_core` node / `ludus_mesh_meta` extras!")

    return {
        "ok": True,
        "schema": actor_meta["schema"],
        "name": actor_meta["name"],
        "out_glb": str(glb_path),
        "bytes": len(raw),
        "kb": round(len(raw) / 1024.0, 1),
        "skins": len(skins),
        "joints": len(skins[0].get("joints") or []) if skins else 0,
        "animations": len(animations),
        "clip_names": [str(a.get("name") or "") for a in animations],
        "meshes": len(meshes),
        "total_primitives": sum(mesh_prim_counts.values()),
        "total_triangles": total_triangles,
        "core_triangles": core_triangles,
        "materials_palette_count": len(actor_meta.get("materials") or []),
        "outfits_count": len(actor_meta.get("outfits") or {}),
        "rest_height_m": actor_meta.get("rest_height_m"),
    }


def export_character_glb(
    spec_path: Path,
    out_glb: Path,
    *,
    facing_yaw_deg: float = 0.0,
    export_fps: int = 24,
    decimate_ratio: float = 1.0,
) -> Dict[str, Any]:
    import bpy
    from mathutils import Matrix, Vector

    foundry_dir = str(Path(__file__).resolve().parent)
    if foundry_dir not in sys.path:
        sys.path.insert(0, foundry_dir)
    import gltf_character_foundry as gcf

    t_start = time.monotonic()
    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    char_name = str(spec.get("name") or spec_path.stem.replace(".character", ""))

    # Clean empty scene so zero stray cameras/lights/cubes enter the exported GLB
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.fps = int(max(1, export_fps))
    sc.render.fps_base = 1.0

    # 1. Build rigged character bundle
    bundle = gcf.build_gltf_character_scene(spec, spec_path)
    bundle.facing_yaw_deg = float(facing_yaw_deg)
    rig_obj = bundle.rig_obj
    scale_factor = float(bundle.scale_factor)

    body_zs = [float(v.co.z) for v in bundle.body_obj.data.vertices]
    rest_height_m = round(max(0.1, (max(body_zs) - min(body_zs)) * scale_factor), 4)

    anim_list = _normalize_anim_list(spec)
    default_outfit_id, outfits_meta = _normalize_outfits(spec)

    # Identify deform bones & top-level root deform bones
    def_bones: List[str] = [b.name for b in rig_obj.data.bones if b.use_deform]
    root_bones = {
        b.name
        for b in rig_obj.data.bones
        if b.use_deform and (b.parent is None or not b.parent.use_deform)
    }

    # Ensure quaternion rotation mode on all pose bones for clean slerp animation export
    for pb in rig_obj.pose.bones:
        pb.rotation_mode = "QUATERNION"

    # 2. Evaluate ALL spec animations FIRST into memory (before pruning raw vendor actions!)
    captured_clips: List[Dict[str, Any]] = []
    clips_meta: Dict[str, Dict[str, Any]] = {}

    for anim_def in anim_list:
        anim_name = str(anim_def["name"])
        fps = max(1, int(anim_def.get("fps") or 12))
        loop_flag = bool(anim_def.get("loop", False))
        frames_spec = list(anim_def.get("frames") or [])
        n_frames = len(frames_spec)
        if n_frames == 0:
            frames_spec = [{"duration_frames": max(1, round(60.0 / fps))}]
            n_frames = 1

        clip_action = str(anim_def.get("source_action") or "Idle_Loop")
        clip_t_list = anim_def.get("frame_t")
        clip_ground_lock = bool(anim_def.get("ground_lock", anim_name not in {"jump", "fall", "mantle"}))
        clip_override = anim_def.get("gltf_pose_override") if isinstance(anim_def.get("gltf_pose_override"), dict) else {}
        clip_choreo = str(anim_def.get("choreo_pose") or "").strip() or None
        clip_stage_prop = str(anim_def.get("stage_prop") or "").strip() or None

        frame_trs_list: List[Dict[str, Tuple[Tuple[float, float, float], Tuple[float, float, float, float], Tuple[float, float, float]]]] = []
        frame_flags_list: List[List[str]] = []
        frame_durations: List[int] = []
        frame_times_kf: List[float] = []
        tick_cursor = 0

        for col_idx, fr in enumerate(frames_spec):
            act_name = str(fr.get("source_action") or clip_action)
            if fr.get("frame_t") is not None:
                t_norm = float(fr["frame_t"])
            elif isinstance(clip_t_list, (list, tuple)) and col_idx < len(clip_t_list):
                t_norm = float(clip_t_list[col_idx])
            else:
                denom = float(n_frames) if loop_flag else float(max(1, n_frames - 1))
                t_norm = float(col_idx) / denom

            fr_override = dict(clip_override)
            if isinstance(fr.get("gltf_pose_override"), dict):
                if isinstance(fr_override.get("bone_world_rot_deg"), dict) and isinstance(
                    fr["gltf_pose_override"].get("bone_world_rot_deg"), dict
                ):
                    merged_br = dict(fr_override["bone_world_rot_deg"])
                    merged_br.update(fr["gltf_pose_override"]["bone_world_rot_deg"])
                    fr_override.update(fr["gltf_pose_override"])
                    fr_override["bone_world_rot_deg"] = merged_br
                else:
                    fr_override.update(fr["gltf_pose_override"])

            fr_ground_lock = bool(fr.get("ground_lock", clip_ground_lock))
            root_z_off = float(fr.get("root_z_offset_m", fr_override.get("root_z_offset_m", 0.0)))
            root_x_off = float(fr.get("root_x_offset_m", fr_override.get("root_x_offset_m", 0.0)))
            fr_choreo = str(fr.get("choreo_pose") or clip_choreo or "").strip() or None
            fr_stage_prop = str(fr.get("stage_prop") or clip_stage_prop or "").strip() or None

            # Always evaluate at facing_yaw_deg (0.0 by default so character faces Blender -Y -> glTF +Z)
            gcf.evaluate_gltf_frame_pose(
                bundle,
                act_name,
                t_norm,
                facing_yaw_deg=float(facing_yaw_deg),
                ground_lock=fr_ground_lock,
                root_z_offset_m=root_z_off,
                root_x_offset_m=root_x_off,
                pose_override=fr_override,
                choreo_pose=fr_choreo,
                choreo_t=t_norm,
                stage_prop=fr_stage_prop,
            )

            # Bake root_empty world translation (in-place horizontal lock + vertical ground/jump offset)
            # cleanly into top-level root bone local space!
            rot_inv = Matrix.Rotation(-math.radians(float(facing_yaw_deg)), 3, "Z")
            root_loc_w = Vector(bundle.root_empty.location)
            delta_arm = (rot_inv @ root_loc_w) / max(1e-6, scale_factor)

            fr_trs: Dict[str, Tuple[Tuple[float, float, float], Tuple[float, float, float, float], Tuple[float, float, float]]] = {}
            for bn in def_bones:
                pb = rig_obj.pose.bones[bn]
                if bn in root_bones:
                    m_target_arm = Matrix.Translation(delta_arm) @ pb.matrix
                    m_basis = pb.bone.matrix_local.inverted() @ m_target_arm
                else:
                    m_basis = pb.matrix_basis
                loc, rot_q, scl = m_basis.decompose()
                fr_trs[bn] = (
                    (float(loc.x), float(loc.y), float(loc.z)),
                    (float(rot_q.w), float(rot_q.x), float(rot_q.y), float(rot_q.z)),
                    (float(scl.x), float(scl.y), float(scl.z)),
                )

            dur_ticks = max(1, int(fr.get("duration_frames") or round(60.0 / fps)))
            t_sec = float(tick_cursor) / 60.0
            frame_times_kf.append(t_sec * float(export_fps))
            frame_trs_list.append(fr_trs)
            frame_durations.append(dur_ticks)

            merged_flags: Dict[str, Any] = {}
            if isinstance(anim_def.get("flags"), dict):
                merged_flags.update(anim_def["flags"])
            if isinstance(fr.get("flags"), dict):
                merged_flags.update(fr["flags"])
            if fr_stage_prop:
                merged_flags[f"stage_prop_{fr_stage_prop}"] = True
            frame_flags_list.append(sorted(str(k) for k, v in merged_flags.items() if bool(v)))

            tick_cursor += dur_ticks

        total_ticks = max(1, tick_cursor)
        duration_sec = round(float(total_ticks) / 60.0, 5)
        end_kf = (float(total_ticks) / 60.0) * float(export_fps)

        # Append exact closing keyframe so exported glTF clip duration == duration_sec
        # (loops wrap cleanly back to frame 0; one-shots hold final pose)
        if end_kf > frame_times_kf[-1] + 1e-4:
            frame_times_kf.append(end_kf)
            frame_trs_list.append(frame_trs_list[0] if loop_flag else frame_trs_list[-1])

        captured_clips.append({
            "name": anim_name,
            "frame_times_kf": frame_times_kf,
            "frame_trs_list": frame_trs_list,
        })
        clips_meta[anim_name] = {
            "fps": fps,
            "loop": loop_flag,
            "total_ticks": total_ticks,
            "duration_sec": duration_sec,
            "frame_durations": frame_durations,
            "frame_flags": frame_flags_list,
        }

    # 3. Prune ALL raw vendor actions & clear NLA tracks on rig_obj, reset to clean rest pose
    if rig_obj.animation_data is not None:
        rig_obj.animation_data.action = None
        if hasattr(rig_obj.animation_data, "action_slot"):
            try:
                rig_obj.animation_data.action_slot = None
            except Exception:
                pass
        for tr in list(rig_obj.animation_data.nla_tracks):
            rig_obj.animation_data.nla_tracks.remove(tr)

    for act in list(bpy.data.actions):
        bpy.data.actions.remove(act, do_unlink=True)

    for pb in rig_obj.pose.bones:
        pb.location = (0.0, 0.0, 0.0)
        pb.rotation_quaternion = (1.0, 0.0, 0.0, 0.0)
        pb.scale = (1.0, 1.0, 1.0)

    # Detach rig_obj cleanly from helper Empties so exported GLB has one clean root Armature
    rig_obj.parent = None
    rig_obj.matrix_parent_inverse.identity()
    rig_obj.location = (0.0, 0.0, 0.0)
    rig_obj.rotation_euler = (0.0, 0.0, math.radians(float(facing_yaw_deg)))
    rig_obj.scale = (scale_factor, scale_factor, scale_factor)

    sp_root = bundle.extra.get("stage_prop_root") if isinstance(bundle.extra, dict) else None
    for helper_obj in (bundle.root_empty, sp_root):
        if helper_obj is not None and helper_obj.name in bpy.data.objects:
            # Keep stage prop children alive before deleting helper
            for ch in list(helper_obj.children):
                ch.parent = None
            bpy.data.objects.remove(helper_obj, do_unlink=True)
    bpy.context.view_layer.update()

    # 4. Draw-Call Consolidation & Material Palette Encoding
    materials_palette, mat_key_to_id = _build_palette_entries(
        spec,
        bundle.mesh_records,
        outfits_meta,
        gcf.DEFAULT_STAGE_PROP_MATERIALS,
        gcf.DEFAULT_FACIAL_MATERIALS,
        gcf.hex_to_linear_rgba,
    )
    base_lin_by_id: Dict[int, Tuple[float, float, float]] = {
        int(m["id"]): (float(m["base_linear"][0]), float(m["base_linear"][1]), float(m["base_linear"][2]))
        for m in materials_palette
    }

    # Build ONE shared glTF material wired to linear corner Color attribute
    shared_mat = bpy.data.materials.new("ludus_actor_shared_mat")
    if getattr(shared_mat, "node_tree", None) is None and hasattr(shared_mat, "use_nodes"):
        shared_mat.use_nodes = True
    nt = shared_mat.node_tree
    nt.nodes.clear()
    n_out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    vcol = nt.nodes.new("ShaderNodeVertexColor")
    vcol.layer_name = "Color"
    bsdf.inputs["Roughness"].default_value = 0.55
    nt.links.new(vcol.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(bsdf.outputs["BSDF"], n_out.inputs["Surface"])

    # Prepare placeholder slots so Solidify/Bevel/Mirror preserve poly.material_index cleanly
    placeholder_mats: List[Any] = []
    for i in range(64):
        pm = bpy.data.materials.new(f"_tmp_slot_{i}")
        placeholder_mats.append(pm)

    def _prepare_mesh_record(rec: Dict[str, Any]) -> Tuple[Any, bool]:
        obj = rec["obj"]
        obj.hide_viewport = False
        obj.hide_render = False
        me = obj.data
        skeys = list(rec.get("slot_mat_keys") or [])
        pmats = list(rec.get("poly_mat_indices") or [])

        # Assign placeholder material slots matching `skeys` & apply poly_mat_indices
        me.materials.clear()
        n_slots = max(1, len(skeys))
        for si in range(n_slots):
            me.materials.append(placeholder_mats[si % len(placeholder_mats)])
        if len(pmats) == len(me.polygons):
            for poly, midx in zip(me.polygons, pmats):
                poly.material_index = max(0, min(n_slots - 1, int(midx)))

        is_skinned = any(m.type == "ARMATURE" for m in obj.modifiers)

        # If this is a non-skinned floor-anchored stage prop, convert from world meters into rig local space
        if not is_skinned:
            inv_s = 1.0 / max(1e-6, scale_factor)
            for v in me.vertices:
                v.co.x *= inv_s
                v.co.y *= inv_s
                v.co.z *= inv_s
            me.update()
            obj.parent = rig_obj
            obj.matrix_parent_inverse.identity()
            obj.location = (0.0, 0.0, 0.0)
            obj.rotation_euler = (0.0, 0.0, 0.0)
            obj.scale = (1.0, 1.0, 1.0)
        else:
            obj.parent = rig_obj
            obj.matrix_parent_inverse.identity()

        # Apply ALL non-ARMATURE modifiers (Solidify, Bevel, Mirror, Subsurf, etc.)
        bpy.ops.object.select_all(action="DESELECT")
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
        for mod in list(obj.modifiers):
            if mod.type != "ARMATURE":
                bpy.ops.object.modifier_apply(modifier=mod.name)

        # Only apply silhouette-preserving collapse decimation when explicitly requested
        # or on ultra-dense meshes (> 28,000 polys), preserving smooth normals & clean seams.
        if 0.05 < float(decimate_ratio) < 0.99 and len(obj.data.polygons) > 1200:
            dm = obj.modifiers.new(name="_ludus_decimate", type="DECIMATE")
            dm.decimate_type = "COLLAPSE"
            dm.ratio = float(decimate_ratio)
            dm.delimit = {"MATERIAL"}
            bpy.ops.object.modifier_apply(modifier=dm.name)
        elif len(obj.data.polygons) > 28000:
            dm = obj.modifiers.new(name="_ludus_decimate_cap", type="DECIMATE")
            dm.decimate_type = "COLLAPSE"
            dm.ratio = 26000.0 / float(len(obj.data.polygons))
            dm.delimit = {"MATERIAL"}
            bpy.ops.object.modifier_apply(modifier=dm.name)

        me = obj.data
        # Ensure clean single UVMap ("UVMap") & linear corner color attribute ("Color").
        # Allocate both layers BEFORE taking Python references so Blender 5.x CustomData
        # array reallocation never invalidates `uv_layer` or `color_attr`.
        while len(me.uv_layers) > 0:
            me.uv_layers.remove(me.uv_layers[0])
        me.uv_layers.new(name="UVMap")

        for ca in list(me.color_attributes):
            me.color_attributes.remove(ca)
        me.color_attributes.new(name="Color", type="BYTE_COLOR", domain="CORNER")

        uv_layer = me.uv_layers["UVMap"]
        me.uv_layers.active = uv_layer
        uv_layer.active_render = True
        color_attr = me.color_attributes["Color"]
        me.color_attributes.active_color = color_attr
        me.color_attributes.render_color_index = 0

        default_mid = mat_key_to_id.get(skeys[0], 0) if skeys else 0
        has_uv_vec = hasattr(uv_layer, "uv") and len(uv_layer.uv) == len(me.loops)
        for poly in me.polygons:
            si = max(0, min(len(skeys) - 1, int(poly.material_index))) if skeys else 0
            mk = str(skeys[si]) if skeys else ""
            mid = mat_key_to_id.get(mk, default_mid)
            u_val = (float(mid) + 0.5) / 64.0
            r_l, g_l, b_l = base_lin_by_id.get(mid, (0.5, 0.5, 0.5))
            for li in poly.loop_indices:
                if has_uv_vec:
                    uv_layer.uv[li].vector = (u_val, 0.5)
                else:
                    uv_layer.data[li].uv = (u_val, 0.5)
                color_attr.data[li].color = (r_l, g_l, b_l, 1.0)
            poly.material_index = 0
            poly.use_smooth = True

        me.materials.clear()
        me.materials.append(shared_mat)
        me.update()
        return obj, is_skinned

    core_objs: List[Any] = []
    outfit_buckets: Dict[Tuple[str, str], List[Any]] = {}
    flag_buckets: Dict[Tuple[Any, Any, Any, Any, bool], Dict[str, Any]] = {}

    for rec in bundle.mesh_records:
        obj, is_skinned = _prepare_mesh_record(rec)
        sg = rec.get("slot_group")
        gid = rec.get("garment_id")
        vw = rec.get("visible_when")
        hw = rec.get("hidden_when")

        if vw is not None or hw is not None:
            fkey = (
                str(sg) if sg else None,
                str(gid) if gid else None,
                _canonical_cond(vw),
                _canonical_cond(hw),
                is_skinned,
            )
            if fkey not in flag_buckets:
                flag_buckets[fkey] = {
                    "objs": [],
                    "slot_group": str(sg) if sg else None,
                    "garment_id": str(gid) if gid else None,
                    "visible_when": vw,
                    "hidden_when": hw,
                }
            flag_buckets[fkey]["objs"].append(obj)
        elif sg and gid:
            okey = (str(sg), str(gid))
            outfit_buckets.setdefault(okey, []).append(obj)
        else:
            core_objs.append(obj)

    def _join_bucket(objs: List[Any], final_name: str, meta_dict: Dict[str, Any]) -> Any:
        assert len(objs) > 0
        bpy.ops.object.select_all(action="DESELECT")
        for o in objs:
            o.select_set(True)
        bpy.context.view_layer.objects.active = objs[0]
        if len(objs) > 1:
            bpy.ops.object.join()
        joined = bpy.context.view_layer.objects.active
        joined.name = final_name
        joined.data.name = final_name
        # Guarantee single shared material & single Armature modifier (if skinned)
        joined.data.materials.clear()
        joined.data.materials.append(shared_mat)
        arm_mods = [m for m in joined.modifiers if m.type == "ARMATURE"]
        for extra_arm in arm_mods[1:]:
            joined.modifiers.remove(extra_arm)
        if arm_mods:
            arm_mods[0].object = rig_obj
        for poly in joined.data.polygons:
            poly.material_index = 0
        joined["ludus_mesh_meta"] = json.dumps(meta_dict, separators=(",", ":"))
        joined.data["ludus_mesh_meta"] = json.dumps(meta_dict, separators=(",", ":"))
        return joined

    exported_meshes: List[Any] = []
    actor_core_obj = _join_bucket(core_objs, "actor_core", {"kind": "core"})
    exported_meshes.append(actor_core_obj)

    for (sg, gid), objs in outfit_buckets.items():
        om = _join_bucket(
            objs,
            f"outfit__{gid}",
            {"kind": "outfit", "slot_group": sg, "garment_id": gid},
        )
        exported_meshes.append(om)

    for f_idx, fentry in enumerate(flag_buckets.values()):
        fmeta: Dict[str, Any] = {"kind": "flag"}
        if fentry["slot_group"]:
            fmeta["slot_group"] = fentry["slot_group"]
        if fentry["garment_id"]:
            fmeta["garment_id"] = fentry["garment_id"]
        if fentry["visible_when"] is not None:
            fmeta["visible_when"] = fentry["visible_when"]
        if fentry["hidden_when"] is not None:
            fmeta["hidden_when"] = fentry["hidden_when"]
        fm = _join_bucket(fentry["objs"], f"flag__{f_idx}", fmeta)
        exported_meshes.append(fm)

    # Remove temporary placeholder materials
    for pm in placeholder_mats:
        if pm.name in bpy.data.materials and pm.users == 0:
            bpy.data.materials.remove(pm)

    # 5. Create clean named Actions + NLA tracks on rig_obj
    ad = rig_obj.animation_data_create()
    for clip in captured_clips:
        cname = clip["name"]
        ft_kf = clip["frame_times_kf"]
        act, slot = _create_action_from_captured_frames(
            rig_obj,
            cname,
            def_bones,
            ft_kf,
            clip["frame_trs_list"],
        )
        track = ad.nla_tracks.new()
        track.name = cname
        start_f = int(round(ft_kf[0])) if ft_kf else 0
        strip = track.strips.new(name=cname, start=start_f, action=act)
        if slot is not None and hasattr(strip, "action_slot"):
            try:
                strip.action_slot = slot
            except Exception:
                pass
        if ft_kf:
            strip.action_frame_start = float(ft_kf[0])
            strip.action_frame_end = max(float(ft_kf[0]) + 1.0, float(ft_kf[-1]))
            strip.frame_start = float(ft_kf[0])
            strip.frame_end = max(float(ft_kf[0]) + 1.0, float(ft_kf[-1]))

    # Clear active action so glTF NLA_TRACKS export emits strictly the named NLA clips
    ad.action = None
    if hasattr(ad, "action_slot"):
        try:
            ad.action_slot = None
        except Exception:
            pass

    # Reset pose bones to rest before export
    for pb in rig_obj.pose.bones:
        pb.location = (0.0, 0.0, 0.0)
        pb.rotation_quaternion = (1.0, 0.0, 0.0, 0.0)
        pb.scale = (1.0, 1.0, 1.0)
    bpy.context.view_layer.update()

    # 6. Embed `ludus.actor_glb.v1` schema metadata on rig_obj AND actor_core
    actor_glb_meta = {
        "schema": "ludus.actor_glb.v1",
        "name": char_name,
        "default_outfit": default_outfit_id,
        "facing_yaw_deg": float(facing_yaw_deg),
        "rest_height_m": rest_height_m,
        "materials": materials_palette,
        "outfits": outfits_meta,
        "clips": clips_meta,
    }
    meta_json = json.dumps(actor_glb_meta, separators=(",", ":"), ensure_ascii=False)
    rig_obj["ludus_actor_glb"] = meta_json
    actor_core_obj["ludus_actor_glb"] = meta_json

    # 7. Select rig_obj + consolidated meshes and export binary `.glb`
    out_glb.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.object.select_all(action="DESELECT")
    rig_obj.select_set(True)
    for mobj in exported_meshes:
        mobj.select_set(True)
    bpy.context.view_layer.objects.active = rig_obj

    export_kwargs: Dict[str, Any] = {
        "filepath": str(out_glb),
        "export_format": "GLB",
        "use_selection": True,
        "export_yup": True,
        "export_extras": True,
        "export_texcoords": True,
        "export_normals": True,
        "export_materials": "EXPORT",
        "export_vertex_color": "ACTIVE",
        "export_skins": True,
        "export_animations": True,
        "export_animation_mode": "NLA_TRACKS",
        "export_def_bones": True,
        "export_force_sampling": False,
        "export_bake_animation": False,
        "export_optimize_animation_size": True,
        "export_optimize_animation_keep_anim_armature": True,
        "export_optimize_animation_keep_anim_object": False,
        "export_anim_slide_to_zero": True,
    }
    # Filter kwargs defensively against installed Blender glTF exporter RNA properties
    rna_props = {p.identifier for p in bpy.ops.export_scene.gltf.get_rna_type().properties}
    filtered_kwargs = {k: v for k, v in export_kwargs.items() if k in rna_props}
    bpy.ops.export_scene.gltf(**filtered_kwargs)

    # 8. Binary self-validation
    summary = _parse_and_validate_glb(out_glb, len(anim_list), char_name)
    summary["export_seconds"] = round(time.monotonic() - t_start, 2)
    return summary


def _list_foundry_presets() -> Dict[str, Any]:
    foundry_dir = Path(__file__).resolve().parent
    if str(foundry_dir) not in sys.path:
        sys.path.insert(0, str(foundry_dir))
    import gltf_character_foundry as gcf

    builtin_rig = foundry_dir / "vendor" / "quaternius_ual_cc0" / "AnimationLibrary_Godot_Standard.gltf"
    actions: List[str] = []
    if builtin_rig.is_file():
        try:
            g = json.loads(builtin_rig.read_text(encoding="utf-8"))
            actions = [str(a.get("name")) for a in (g.get("animations") or []) if a.get("name")]
        except Exception:
            actions = []

    return {
        "schema": "ludus.actor_glb_presets.v1",
        "builtin_rig_available": builtin_rig.is_file(),
        "body_builds": sorted(gcf.BODY_BUILD_PRESETS.keys()),
        "standing_idle_choreo_poses": list(gcf.STANDING_IDLE_CHOREO_PRESETS),
        "combat_choreo_poses": list(gcf.COMBAT_ACTION_CHOREO_PRESETS),
        "stage_props": list(gcf.STAGE_PROP_TYPES),
        "attachment_types": [
            "swept_hair", "bob_cut_hair", "ponytail_hair", "mohawk_crest",
            "tactical_helmet", "aviator_shades", "thigh_holster", "belt_buckle",
            "waist_scabbard", "cyber_blade", "arc_smear", "heavy_pistol",
            "tactical_carbine", "muzzle_flash", "wrist_holo_deck", "forearm_buckler", "hand_tool",
        ],
        "builtin_source_actions": actions,
    }


def _parse_cli_args(argv: Sequence[str]) -> argparse.Namespace:
    if "--" in argv:
        argv = argv[argv.index("--") + 1 :]
    ap = argparse.ArgumentParser(description="LUDUS-HARNESS v8.15 Universal Rigged Character GLB Exporter")
    ap.add_argument("--list-presets", action="store_true", help="Print available body builds, choreo poses, attachments, and built-in rig actions as JSON")
    ap.add_argument("--spec", default="", help="Path to character spec JSON")
    ap.add_argument("--out-glb", default="", help="Output .glb path")
    ap.add_argument("--facing-yaw-deg", type=float, default=0.0, help="Export facing yaw in degrees (default 0.0 -> glTF +Z)")
    ap.add_argument("--fps", type=int, default=24, help="Export keyframe sample rate (default 24)")
    ap.add_argument("--decimate-ratio", type=float, default=1.0, help="Material-delimited decimate ratio for dense (>1200 poly) meshes (1.0 disables)")
    return ap.parse_args(list(argv))


def main(argv: Sequence[str]) -> int:
    try:
        import bpy  # noqa: F401
        in_blender = True
    except ImportError:
        in_blender = False

    args = _parse_cli_args(argv)
    if args.list_presets:
        print(json.dumps(_list_foundry_presets(), indent=2, ensure_ascii=False))
        return 0
    if not args.spec or not args.out_glb:
        print("Error: --spec and --out-glb are required (or pass --list-presets).", file=sys.stderr)
        return 2

    if not in_blender:
        blender_bin = _find_blender_executable()
        cmd = [
            blender_bin,
            "--background",
            "--python-exit-code",
            "1",
            "--python",
            str(Path(__file__).resolve()),
            "--",
            "--spec",
            str(Path(args.spec).resolve()),
            "--out-glb",
            str(Path(args.out_glb).resolve()),
            "--facing-yaw-deg",
            str(args.facing_yaw_deg),
            "--fps",
            str(args.fps),
            "--decimate-ratio",
            str(args.decimate_ratio),
        ]
        proc = subprocess.run(cmd, check=False)
        return int(proc.returncode)

    summary = export_character_glb(
        Path(args.spec).resolve(),
        Path(args.out_glb).resolve(),
        facing_yaw_deg=float(args.facing_yaw_deg),
        export_fps=int(args.fps),
        decimate_ratio=float(args.decimate_ratio),
    )
    print("LUDUS_ACTOR_GLB_SUMMARY:", json.dumps(summary, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
