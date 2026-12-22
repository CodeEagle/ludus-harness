#!/usr/bin/env python3
"""
LUDUS-HARNESS v8.15 — Universal Cinematic 2.5D Pixel-Noir Gate
(`verifiers/cinematic_25d_gate.py`, Gate ID: `CINEMATIC-25D-GAME-01`)

100% game-agnostic, genre-agnostic verifier adhering strictly to AGENTS.md Iron Rule 1
(Zero Game-Specific Hacks).

Audits any Three.js WebGL2 2.5D Cinematic Pixel-Noir project across:
  1. `ACTOR-GLB-CRAFT-01`: Binary `.glb` geometry, single-primitive GPU consolidation,
     `ludus.actor_glb.v1` schema, skin/clip completeness, `TEXCOORD_0` palette UV integrity,
     trunk-zone spatial continuity (rejects un-upgraded segmented wooden mannequins),
     and weapon-carry `idle` flag consistency.
  2. `CIN25D-ZERO-CDN-01`: Strict offline/zero-CDN runtime enforcement.
  3. `CIN25D-DUAL-CLOCK-GHOST-01`: Real-time 3D actor rendering + decoupled sim/vfx hitstop
     clocks + 3D posed dodge/attack ghost trail system.
  4. `CIN25D-WEATHER-PUDDLE-COUPLE-01`: Planar puddle reflection + coupled weather/shelter
     wetness simulation.
  5. `CIN25D-LANDSCAPE-DPAD-01`: Always-landscape auto-rotation & D-pad touch input mapping.
  6. Optional Live Visual & Telemetry Subgates (delegating to existing universal verifiers):
     - `--night-shot` -> `CINEMATIC-ATMOSPHERE-HALATION-01`
     - `--lens-on` + `--lens-off` -> `CAMERA-LENS-WEATHER-OPTICS-01`
     - `--refl-on` + `--refl-off` -> `PLANAR-PUDDLE-REFLECTION-01`
     - `--mobile-shot` + `--mobile-telemetry` -> `ALWAYS-LANDSCAPE-DPAD-01` +
       `NATIVE-HD-GPU-EFFICIENCY-01` (with `require_3d_actors=True` when 3D fields present or requested)
"""
from __future__ import annotations

import argparse
import json
import math
import re
import struct
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

VERIFIERS_DIR = Path(__file__).resolve().parent
if str(VERIFIERS_DIR) not in sys.path:
    sys.path.insert(0, str(VERIFIERS_DIR))

from cinematic_atmosphere_gate import (  # noqa: E402
    evaluate_camera_lens_weather_response,
    evaluate_cinematic_atmosphere,
)
from planar_puddle_reflection_gate import evaluate_planar_puddle_reflection  # noqa: E402
from viewport_adaptation_gate import (  # noqa: E402
    evaluate_always_landscape_dpad_adaptation,
    evaluate_native_hd_gpu_efficiency,
)

GATE_ID = "CINEMATIC-25D-GAME-01"
ACTOR_GLB_GATE_ID = "ACTOR-GLB-CRAFT-01"

GLB_MAGIC = 0x46546C67  # b"glTF"
GLB_CHUNK_JSON = 0x4E4F534A
GLB_CHUNK_BIN = 0x004E4942

WEAPON_CARRY_IDLE_POSES = frozenset(
    {
        "low_side_weapon_carry",
        "weapon_on_shoulder",
        "iaijutsu_scabbard_ready",
        "carbine_low_ready",
        "gunkata_car_guard",
    }
)

DEFAULT_ACTOR_GLB_THRESHOLDS: Dict[str, float] = {
    "min_skins": 1.0,
    "min_animations": 6.0,
    "min_triangles": 2000.0,
    "max_triangles": 36000.0,
    "max_trunk_zone_islands": 18.0,
    "trunk_y_min": 0.16,
    "trunk_y_max": 1.48,
    "trunk_abs_x_max": 0.65,
    "palette_v_target": 0.5,
    "palette_v_tolerance": 0.025,
    "palette_u_min": 0.5 / 64.0 - 0.002,
    "palette_u_max": 63.5 / 64.0 + 0.002,
}

CDN_URL_RE = re.compile(
    r"""(?:src|href|from)\s*(?:=|\s)\s*['"]https?://(?:unpkg\.com|cdn\.jsdelivr\.net|cdnjs\.cloudflare\.com|esm\.sh|fonts\.googleapis\.com|cdn\.skypack\.dev)[^'"]*['"]""",
    re.IGNORECASE,
)

EXCLUDED_DIRS = frozenset(
    {
        "node_modules",
        "dist",
        "build",
        ".git",
        "__pycache__",
        "audit",
        "vendor",
    }
)

SOURCE_EXTENSIONS = frozenset({".ts", ".tsx", ".js", ".mjs", ".jsx", ".html", ".css"})


def _read_glb_chunks(glb_path: Path) -> Tuple[Dict[str, Any], bytes]:
    raw = glb_path.read_bytes()
    if len(raw) < 20:
        raise ValueError(f"GLB too short ({len(raw)} bytes)")
    magic, version, total_len = struct.unpack_from("<III", raw, 0)
    if magic != GLB_MAGIC:
        raise ValueError(f"Invalid GLB magic 0x{magic:08x}")
    if version != 2:
        raise ValueError(f"Unsupported glTF version {version}")
    if total_len > len(raw):
        raise ValueError(f"Truncated GLB: header={total_len} > file={len(raw)}")

    offset = 12
    doc: Optional[Dict[str, Any]] = None
    bin_blob = b""
    while offset + 8 <= total_len:
        chunk_len, chunk_type = struct.unpack_from("<II", raw, offset)
        offset += 8
        chunk_data = raw[offset : offset + chunk_len]
        offset += chunk_len
        if chunk_type == GLB_CHUNK_JSON:
            doc = json.loads(chunk_data.decode("utf-8").rstrip("\x00 "))
        elif chunk_type == GLB_CHUNK_BIN:
            bin_blob = chunk_data
    if doc is None:
        raise ValueError("Missing GLB JSON chunk")
    return doc, bin_blob


def _read_accessor(doc: Dict[str, Any], bin_blob: bytes, acc_idx: int) -> List[Any]:
    acc = doc["accessors"][acc_idx]
    bv = doc["bufferViews"][acc["bufferView"]]
    start = int(bv.get("byteOffset", 0)) + int(acc.get("byteOffset", 0))
    ctype = int(acc["componentType"])
    fmt_map = {5120: "b", 5121: "B", 5122: "h", 5123: "H", 5125: "I", 5126: "f"}
    cnt_map = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}
    if ctype not in fmt_map or acc["type"] not in cnt_map:
        raise ValueError(f"Unsupported accessor format ctype={ctype} type={acc['type']}")
    fmt_ch = fmt_map[ctype]
    comp_cnt = cnt_map[acc["type"]]
    elem_sz = struct.calcsize("<" + fmt_ch)
    stride = int(bv.get("byteStride") or (elem_sz * comp_cnt))
    pack_fmt = "<" + (fmt_ch * comp_cnt)
    out: List[Any] = []
    for i in range(int(acc["count"])):
        vals = struct.unpack_from(pack_fmt, bin_blob, start + i * stride)
        out.append(vals[0] if comp_cnt == 1 else vals)
    return out


def _count_trunk_zone_islands(
    positions: Sequence[Tuple[float, float, float]],
    indices: Sequence[int],
    *,
    y_min: float,
    y_max: float,
    abs_x_max: float,
) -> Tuple[int, int]:
    """
    Count spatially welded (0.5mm tolerance) triangle-connected mesh islands overall
    and specifically inside the torso/limb trunk zone (`y ∈ [y_min, y_max]`, `|x| <= abs_x_max`).
    Excludes articulated hand fingers (`|x| > abs_x_max`), head/hair (`y > y_max`), and feet (`y < y_min`).
    """
    n = len(positions)
    if n == 0:
        return 0, 0
    parent = list(range(n))

    def find(x: int) -> int:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a: int, b: int) -> None:
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[ra] = rb

    pos_bucket: Dict[Tuple[int, int, int], int] = {}
    for i, (x, y, z) in enumerate(positions):
        key = (int(round(x * 2000.0)), int(round(y * 2000.0)), int(round(z * 2000.0)))
        prev = pos_bucket.get(key)
        if prev is not None:
            union(i, prev)
        else:
            pos_bucket[key] = i

    tri_limit = (len(indices) // 3) * 3
    for t in range(0, tri_limit, 3):
        a, b, c = int(indices[t]), int(indices[t + 1]), int(indices[t + 2])
        if 0 <= a < n and 0 <= b < n and 0 <= c < n:
            union(a, b)
            union(b, c)

    comps: Dict[int, List[Tuple[float, float, float]]] = defaultdict(list)
    for i, pt in enumerate(positions):
        comps[find(i)].append(pt)

    trunk_comps: List[List[Tuple[float, float, float]]] = []
    for pts in comps.values():
        cx = sum(p[0] for p in pts) / len(pts)
        cy = sum(p[1] for p in pts) / len(pts)
        if y_min <= cy <= y_max and abs(cx) <= abs_x_max:
            trunk_comps.append(pts)
    total_trunk_verts = sum(len(pts) for pts in trunk_comps)
    min_structural_verts = max(24, int(total_trunk_verts * 0.025))
    trunk_count = sum(1 for pts in trunk_comps if len(pts) >= min_structural_verts)
    return len(comps), trunk_count


def _extract_frame_flag_tokens(frame_flags: Any) -> List[str]:
    tokens: List[str] = []
    if isinstance(frame_flags, list):
        for item in frame_flags:
            if isinstance(item, list):
                tokens.extend(str(f) for f in item)
            elif isinstance(item, str):
                tokens.append(item)
    elif isinstance(frame_flags, dict):
        for val in frame_flags.values():
            if isinstance(val, list):
                tokens.extend(str(f) for f in val)
            elif isinstance(val, str):
                tokens.append(val)
    return tokens


def _find_matching_character_spec(glb_path: Path, project_root: Optional[Path] = None) -> Optional[Path]:
    stem = glb_path.stem
    candidates: List[Path] = []
    if project_root is not None:
        candidates.extend(
            [
                project_root / "characters" / f"{stem}.character.json",
                project_root / "assets" / "characters" / f"{stem}.character.json",
            ]
        )
    candidates.extend(
        [
            glb_path.parent / f"{stem}.character.json",
            glb_path.parent.parent / "characters" / f"{stem}.character.json",
            glb_path.parent.parent.parent / "characters" / f"{stem}.character.json",
        ]
    )
    for cand in candidates:
        if cand.is_file():
            return cand
    return None


def _extract_ludus_actor_meta(doc: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """Locate `ludus_actor_glb` metadata across asset/root/scene/node extras (JSON string or dict)."""
    candidates: List[Any] = []
    asset_ex = (doc.get("asset") or {}).get("extras")
    if isinstance(asset_ex, dict) and "ludus_actor_glb" in asset_ex:
        candidates.append(asset_ex["ludus_actor_glb"])
    root_ex = doc.get("extras")
    if isinstance(root_ex, dict) and "ludus_actor_glb" in root_ex:
        candidates.append(root_ex["ludus_actor_glb"])
    for sc in doc.get("scenes") or []:
        sc_ex = sc.get("extras") if isinstance(sc, dict) else None
        if isinstance(sc_ex, dict) and "ludus_actor_glb" in sc_ex:
            candidates.append(sc_ex["ludus_actor_glb"])
    for nd in doc.get("nodes") or []:
        nd_ex = nd.get("extras") if isinstance(nd, dict) else None
        if isinstance(nd_ex, dict) and "ludus_actor_glb" in nd_ex:
            candidates.append(nd_ex["ludus_actor_glb"])
    for raw in candidates:
        if isinstance(raw, str):
            try:
                raw = json.loads(raw)
            except Exception:
                continue
        if isinstance(raw, dict):
            return raw
    return None


def audit_actor_glb_craft(
    glb_path: Path | str,
    *,
    matching_spec_path: Optional[Path | str] = None,
    project_root: Optional[Path] = None,
    thresholds: Optional[Dict[str, float]] = None,
) -> Dict[str, Any]:
    """
    `ACTOR-GLB-CRAFT-01`:
    Inspects a single binary `.glb` exported for real-time 2.5D Pixel-Noir rendering.
    """
    th = dict(DEFAULT_ACTOR_GLB_THRESHOLDS)
    if thresholds:
        th.update(thresholds)

    path = Path(glb_path)
    violations: List[str] = []
    if not path.is_file():
        return {
            "gate": ACTOR_GLB_GATE_ID,
            "file": str(path),
            "passed": False,
            "violations": [f"GLB_NOT_FOUND:{path}"],
            "metrics": {},
        }

    try:
        doc, bin_blob = _read_glb_chunks(path)
    except Exception as exc:
        return {
            "gate": ACTOR_GLB_GATE_ID,
            "file": str(path),
            "passed": False,
            "violations": [f"GLB_PARSE_ERROR:{exc}"],
            "metrics": {},
        }

    meta = _extract_ludus_actor_meta(doc)
    schema_id = meta.get("schema") if isinstance(meta, dict) else None
    if schema_id != "ludus.actor_glb.v1":
        violations.append(f"ACTOR_GLB_BAD_SCHEMA:schema={schema_id!r} != 'ludus.actor_glb.v1'")

    skins_count = len(doc.get("skins") or [])
    anims_count = len(doc.get("animations") or [])
    if skins_count < int(th["min_skins"]):
        violations.append(f"ACTOR_GLB_MISSING_SKIN:skins={skins_count} < {int(th['min_skins'])}")
    if anims_count < int(th["min_animations"]):
        violations.append(
            f"ACTOR_GLB_TOO_FEW_ANIMATIONS:animations={anims_count} < {int(th['min_animations'])}"
        )

    meshes = doc.get("meshes") or []
    if not meshes:
        violations.append("ACTOR_GLB_NO_MESHES")

    multi_prim_meshes: List[str] = []
    primary_mesh: Optional[Dict[str, Any]] = None
    primary_tris = -1
    total_tris = 0

    for mesh in meshes:
        prims = mesh.get("primitives") or []
        mname = str(mesh.get("name") or "")
        if len(prims) != 1:
            multi_prim_meshes.append(f"{mname}:{len(prims)}")
        mesh_tris = 0
        for p in prims:
            if "indices" in p:
                mesh_tris += int(doc["accessors"][p["indices"]]["count"]) // 3
            elif "POSITION" in (p.get("attributes") or {}):
                mesh_tris += int(doc["accessors"][p["attributes"]["POSITION"]]["count"]) // 3
        total_tris += mesh_tris
        if "actor_core" in mname:
            primary_mesh = mesh
            primary_tris = mesh_tris
        elif primary_mesh is None or (mesh_tris > primary_tris and "actor_core" not in str(primary_mesh.get("name") or "")):
            primary_mesh = mesh
            primary_tris = mesh_tris

    if multi_prim_meshes:
        violations.append(f"ACTOR_GLB_UNCONSOLIDATED_PRIMITIVES:{','.join(multi_prim_meshes)}")

    if total_tris < int(th["min_triangles"]):
        violations.append(f"ACTOR_GLB_TRIANGLE_UNDERFLOW:tris={total_tris} < {int(th['min_triangles'])}")
    if total_tris > int(th["max_triangles"]):
        violations.append(f"ACTOR_GLB_TRIANGLE_OVERFLOW:tris={total_tris} > {int(th['max_triangles'])}")

    total_welded_islands = 0
    trunk_zone_islands = 0
    uv_v_max_err = 0.0
    uv_u_oob_count = 0
    uv_checked = False

    if primary_mesh is not None and primary_mesh.get("primitives"):
        prim = primary_mesh["primitives"][0]
        attrs = prim.get("attributes") or {}
        if "POSITION" in attrs:
            positions = _read_accessor(doc, bin_blob, attrs["POSITION"])
            if "indices" in prim:
                indices = _read_accessor(doc, bin_blob, prim["indices"])
            else:
                indices = list(range(len(positions)))
            total_welded_islands, trunk_zone_islands = _count_trunk_zone_islands(
                positions,
                indices,
                y_min=float(th["trunk_y_min"]),
                y_max=float(th["trunk_y_max"]),
                abs_x_max=float(th["trunk_abs_x_max"]),
            )
            if trunk_zone_islands > int(th["max_trunk_zone_islands"]):
                violations.append(
                    f"ACTOR_GLB_SEGMENTED_MANNEQUIN:trunk_zone_islands={trunk_zone_islands} "
                    f"> {int(th['max_trunk_zone_islands'])}"
                )
        if "TEXCOORD_0" in attrs:
            uvs = _read_accessor(doc, bin_blob, attrs["TEXCOORD_0"])
            uv_checked = True
            v_target = float(th["palette_v_target"])
            v_tol = float(th["palette_v_tolerance"])
            u_min = float(th["palette_u_min"])
            u_max = float(th["palette_u_max"])
            for u, v in uvs:
                if not (math.isfinite(u) and math.isfinite(v)):
                    uv_u_oob_count += 1
                    uv_v_max_err = max(uv_v_max_err, 1.0)
                    continue
                uv_v_max_err = max(uv_v_max_err, abs(v - v_target))
                if u < u_min or u > u_max:
                    uv_u_oob_count += 1
            if uv_v_max_err > v_tol or uv_u_oob_count > 0:
                violations.append(
                    f"ACTOR_GLB_PALETTE_UV_CORRUPT:max_v_err={uv_v_max_err:.4f},u_oob={uv_u_oob_count}"
                )
        else:
            violations.append("ACTOR_GLB_MISSING_TEXCOORD_0")

    # Lowered-weapon idle consistency check
    spec_path = Path(matching_spec_path) if matching_spec_path else _find_matching_character_spec(path, project_root)
    idle_pose_name: Optional[str] = None
    idle_weapon_flag_checked = False
    idle_weapon_flag_present: Optional[bool] = None

    if spec_path is not None and spec_path.is_file():
        try:
            spec_doc = json.loads(spec_path.read_text(encoding="utf-8"))
            clips_spec = spec_doc.get("clips") or {}
            idle_spec = clips_spec.get("idle") if isinstance(clips_spec, dict) else None
            if idle_spec is None and isinstance(spec_doc.get("animations"), list):
                for anim_entry in spec_doc["animations"]:
                    if isinstance(anim_entry, dict) and anim_entry.get("name") == "idle":
                        idle_spec = anim_entry
                        break
            if isinstance(idle_spec, dict):
                pose_cand = (
                    idle_spec.get("choreo_pose")
                    or idle_spec.get("standing_idle_choreo_pose")
                    or idle_spec.get("idle_pose")
                    or (spec_doc.get("character") or {}).get("standing_idle_choreo_pose")
                )
                if isinstance(pose_cand, str) and pose_cand.strip():
                    idle_pose_name = pose_cand.strip()
        except Exception:
            pass

    if idle_pose_name is None and isinstance(meta, dict):
        pose_meta = meta.get("idle_pose") or ((meta.get("clips") or {}).get("idle") or {}).get("standing_idle_choreo_pose")
        if isinstance(pose_meta, str) and pose_meta.strip():
            idle_pose_name = pose_meta.strip()

    if idle_pose_name in WEAPON_CARRY_IDLE_POSES and isinstance(meta, dict):
        clips_meta = meta.get("clips") or {}
        idle_meta = clips_meta.get("idle") if isinstance(clips_meta, dict) else None
        if isinstance(idle_meta, dict):
            idle_weapon_flag_checked = True
            flag_tokens = _extract_frame_flag_tokens(idle_meta.get("frame_flags"))
            idle_weapon_flag_present = any(
                tok in ("weapon_melee", "weapon_ranged", "prop_tool")
                or tok.startswith(("weapon_", "prop_"))
                for tok in flag_tokens
            )
            if not idle_weapon_flag_present:
                violations.append(
                    f"ACTOR_GLB_EMPTY_HAND_WEAPON_IDLE:idle_pose={idle_pose_name!r} has no weapon flag in clips.idle.frame_flags"
                )

    return {
        "gate": ACTOR_GLB_GATE_ID,
        "file": str(path),
        "passed": len(violations) == 0,
        "violations": violations,
        "metrics": {
            "schema": schema_id,
            "skins": skins_count,
            "animations": anims_count,
            "mesh_count": len(meshes),
            "total_triangles": total_tris,
            "primary_mesh_triangles": primary_tris,
            "total_welded_islands": total_welded_islands,
            "trunk_zone_islands": trunk_zone_islands,
            "uv_checked": uv_checked,
            "uv_v_max_err": round(uv_v_max_err, 5),
            "uv_u_oob_count": uv_u_oob_count,
            "idle_pose_name": idle_pose_name,
            "idle_weapon_flag_checked": idle_weapon_flag_checked,
            "idle_weapon_flag_present": idle_weapon_flag_present,
        },
    }


def _iter_project_source_files(project_root: Path) -> Iterable[Path]:
    for p in sorted(project_root.rglob("*")):
        if not p.is_file():
            continue
        if any(part in EXCLUDED_DIRS for part in p.relative_to(project_root).parts):
            continue
        if p.suffix.lower() in SOURCE_EXTENSIONS:
            yield p


def _find_project_glbs(project_root: Path) -> List[Path]:
    glbs: List[Path] = []
    seen: set[Path] = set()
    for sub in (project_root / "public" / "assets", project_root / "assets"):
        if not sub.is_dir():
            continue
        for p in sorted(sub.rglob("*.glb")):
            if not p.is_file():
                continue
            rel_parts = p.relative_to(project_root).parts
            if any(part in EXCLUDED_DIRS for part in rel_parts):
                continue
            rp = p.resolve()
            if rp not in seen:
                seen.add(rp)
                glbs.append(p)
    # Fallback recursive search if none in standard dirs
    if not glbs:
        for p in sorted(project_root.rglob("*.glb")):
            rel_parts = p.relative_to(project_root).parts
            if any(part in EXCLUDED_DIRS for part in rel_parts):
                continue
            rp = p.resolve()
            if rp not in seen:
                seen.add(rp)
                glbs.append(p)
    return glbs


def evaluate_cinematic_25d_project(
    project_root: Path | str,
    *,
    strict: bool = False,
    night_shot: Optional[Path | str] = None,
    lens_on: Optional[Path | str] = None,
    lens_off: Optional[Path | str] = None,
    refl_on: Optional[Path | str] = None,
    refl_off: Optional[Path | str] = None,
    mobile_shot: Optional[Path | str] = None,
    mobile_telemetry: Optional[Path | str] = None,
    require_3d_actors: bool = False,
    max_glbs_to_audit: int = 12,
) -> Dict[str, Any]:
    root = Path(project_root).resolve()
    violations: List[str] = []
    subgates: Dict[str, Any] = {}

    if not root.is_dir():
        return {
            "gate": GATE_ID,
            "project_root": str(root),
            "passed": False,
            "violations": [f"PROJECT_ROOT_NOT_FOUND:{root}"],
            "subgates": {},
        }

    # 1. Source architecture checks
    combined_source_chunks: List[str] = []
    cdn_hits: List[str] = []
    source_file_count = 0
    for src_file in _iter_project_source_files(root):
        source_file_count += 1
        try:
            text = src_file.read_text(encoding="utf-8", errors="ignore")
        except Exception:
            continue
        combined_source_chunks.append(text)
        for m in CDN_URL_RE.finditer(text):
            rel = src_file.relative_to(root)
            cdn_hits.append(f"{rel}:{m.group(0)[:96]}")

    corpus = "\n".join(combined_source_chunks)

    # CIN25D-ZERO-CDN-01
    zero_cdn_passed = len(cdn_hits) == 0
    subgates["CIN25D-ZERO-CDN-01"] = {
        "passed": zero_cdn_passed,
        "hits": cdn_hits,
        "source_files_scanned": source_file_count,
    }
    if not zero_cdn_passed:
        violations.append(f"CIN25D_CDN_DEPENDENCY_FOUND:{cdn_hits[0]}")

    # CIN25D-DUAL-CLOCK-GHOST-01
    has_3d_actor = bool(
        re.search(r"createPixelNoir3DActor|parseLudusActorGlb|GLTFLoader|SkinnedMesh|realtime_3d_glb", corpus)
    )
    has_dual_clock = bool(
        re.search(r"simDt|vfxDt|hitstop|createGameFeelController|freezeTimer", corpus)
    )
    has_3d_ghost = bool(
        re.search(
            r"createSkinned3DGhostTrail|capture3dGhostSnapshot|GHOST_SKINNED_3D|activeMotionGhosts|spawnGhost|ghostTrail",
            corpus,
        )
    )
    dual_clock_ghost_violations: List[str] = []
    if not has_3d_actor:
        dual_clock_ghost_violations.append("MISSING_REALTIME_3D_ACTOR_PIPELINE")
    if not has_dual_clock:
        dual_clock_ghost_violations.append("MISSING_DUAL_CLOCK_HITSTOP_DECOUPLING")
    if not has_3d_ghost:
        dual_clock_ghost_violations.append("MISSING_3D_MOTION_GHOST_TRAIL")
    subgates["CIN25D-DUAL-CLOCK-GHOST-01"] = {
        "passed": len(dual_clock_ghost_violations) == 0,
        "has_3d_actor": has_3d_actor,
        "has_dual_clock": has_dual_clock,
        "has_3d_ghost": has_3d_ghost,
        "violations": dual_clock_ghost_violations,
    }
    violations.extend(dual_clock_ghost_violations)

    # CIN25D-WEATHER-PUDDLE-COUPLE-01
    has_planar_puddle = bool(
        re.search(
            r"createPlanarWetGround|Reflector|planarReflection|uPuddleMask|reflTarget|renderReflection",
            corpus,
        )
    )
    has_weather_couple = bool(
        re.search(
            r"createCoupledWeatherController|rainShelters|wetness|rainIntensity|isSheltered|shelterZone",
            corpus,
        )
    )
    weather_puddle_violations: List[str] = []
    if not has_planar_puddle:
        weather_puddle_violations.append("MISSING_PLANAR_PUDDLE_REFLECTION")
    if not has_weather_couple:
        weather_puddle_violations.append("MISSING_COUPLED_WEATHER_WETNESS")
    subgates["CIN25D-WEATHER-PUDDLE-COUPLE-01"] = {
        "passed": len(weather_puddle_violations) == 0,
        "has_planar_puddle": has_planar_puddle,
        "has_weather_couple": has_weather_couple,
        "violations": weather_puddle_violations,
    }
    violations.extend(weather_puddle_violations)

    # CIN25D-LANDSCAPE-DPAD-01
    has_landscape_dpad = bool(
        re.search(
            r"createAlwaysLandscapeDpadRig|mapScreenDeltaToLandscapeDpad|rotate\(90deg\)|always-landscape|dpad",
            corpus,
            re.IGNORECASE,
        )
    )
    subgates["CIN25D-LANDSCAPE-DPAD-01"] = {
        "passed": has_landscape_dpad,
        "has_landscape_dpad": has_landscape_dpad,
        "violations": [] if has_landscape_dpad else ["MISSING_ALWAYS_LANDSCAPE_DPAD"],
    }
    if not has_landscape_dpad:
        violations.append("MISSING_ALWAYS_LANDSCAPE_DPAD")

    # 2. ACTOR-GLB-CRAFT-01 across project GLBs
    all_glbs = _find_project_glbs(root)
    audited_glbs = all_glbs[: max(1, int(max_glbs_to_audit))]
    glb_reports: List[Dict[str, Any]] = []
    glb_violations: List[str] = []
    if not audited_glbs:
        glb_violations.append("ACTOR_GLB_NONE_FOUND")
    for glb in audited_glbs:
        rep = audit_actor_glb_craft(glb, project_root=root)
        glb_reports.append(rep)
        if not rep["passed"]:
            for v in rep["violations"]:
                glb_violations.append(f"{glb.name}:{v}")
    subgates[ACTOR_GLB_GATE_ID] = {
        "passed": len(glb_violations) == 0,
        "total_glbs_found": len(all_glbs),
        "audited_count": len(audited_glbs),
        "violations": glb_violations,
        "actors": glb_reports,
    }
    violations.extend(glb_violations)

    # 3. Optional live visual & telemetry subgates
    if night_shot:
        atmo_res = evaluate_cinematic_atmosphere(night_shot)
        subgates["CINEMATIC-ATMOSPHERE-HALATION-01"] = atmo_res
        if not atmo_res["passed"]:
            violations.extend(f"ATMO:{v}" for v in atmo_res["violations"])
        # CINEMATIC-NOIR-CONTRAST-01: Catch double-gamma milky shadow washout in night noir frames
        # (discovered during v8.15 Clean-Room Eye-on-Pixels audit where double-gamma AgX lifted luma_p05 to 0.229)
        luma_p05 = float((atmo_res.get("metrics") or {}).get("luma_p05", 0.0))
        noir_violations: List[str] = []
        if luma_p05 > 0.16:
            noir_violations.append(
                f"NOIR_MILKY_SHADOW_WASHOUT:luma_p05={luma_p05:.4f} > 0.16 (check double-gamma or lifted fog floor)"
            )
        if luma_p05 < 0.008:
            noir_violations.append(
                f"NOIR_CRUSHED_SHADOW_FLOOR:luma_p05={luma_p05:.4f} < 0.008"
            )
        subgates["CINEMATIC-NOIR-CONTRAST-01"] = {
            "passed": len(noir_violations) == 0,
            "luma_p05": round(luma_p05, 5),
            "max_shadow_floor_luma_p05": 0.16,
            "min_shadow_floor_luma_p05": 0.008,
            "violations": noir_violations,
        }
        if noir_violations:
            violations.extend(f"NOIR:{v}" for v in noir_violations)

    if lens_on and lens_off:
        lens_res = evaluate_camera_lens_weather_response(lens_on, lens_off)
        subgates["CAMERA-LENS-WEATHER-OPTICS-01"] = lens_res
        if not lens_res["passed"]:
            violations.extend(f"LENS:{v}" for v in lens_res["violations"])

    if refl_on and refl_off:
        refl_res = evaluate_planar_puddle_reflection(refl_on, refl_off)
        subgates["PLANAR-PUDDLE-REFLECTION-01"] = refl_res
        if not refl_res["passed"]:
            violations.extend(f"PUDDLE:{v}" for v in refl_res["violations"])

    if mobile_telemetry:
        tel_data = json.loads(Path(mobile_telemetry).read_text(encoding="utf-8"))
        if mobile_shot:
            mob_res = evaluate_always_landscape_dpad_adaptation(mobile_shot, tel_data)
            subgates["ALWAYS-LANDSCAPE-DPAD-01"] = mob_res
            if not mob_res["passed"]:
                violations.extend(f"MOBILE:{v}" for v in mob_res["violations"])
        has_gpu_fields = any(
            k in tel_data
            for k in ("scene_wh", "scene_pixels", "main_pass_draw_calls", "actor_render_mode", "actor_mesh_triangles")
        )
        if require_3d_actors or has_gpu_fields:
            gpu_res = evaluate_native_hd_gpu_efficiency(
                tel_data,
                require_3d_actors=bool(require_3d_actors or ("actor_render_mode" in tel_data)),
            )
            subgates["NATIVE-HD-GPU-EFFICIENCY-01"] = gpu_res
            if not gpu_res["passed"]:
                violations.extend(f"GPU:{v}" for v in gpu_res["violations"])

    passed = len(violations) == 0
    return {
        "gate": GATE_ID,
        "project_root": str(root),
        "strict": bool(strict),
        "passed": passed,
        "violations": violations,
        "subgates": subgates,
    }


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        description="LUDUS-HARNESS v8.15 Universal Cinematic 2.5D Pixel-Noir Gate"
    )
    ap.add_argument("--project-root", required=True, help="Root directory of the 2.5D game project")
    ap.add_argument("--strict", action="store_true", help="Return non-zero exit code on any violation")
    ap.add_argument("--night-shot", default="", help="Optional night/rain screenshot PNG for atmosphere & HD parity")
    ap.add_argument("--lens-on", default="", help="Optional storm screenshot with lens droplets enabled")
    ap.add_argument("--lens-off", default="", help="Optional matched screenshot with lens droplets disabled")
    ap.add_argument("--refl-on", default="", help="Optional puddle reflection-ON screenshot PNG")
    ap.add_argument("--refl-off", default="", help="Optional matched puddle reflection-OFF screenshot PNG")
    ap.add_argument("--mobile-shot", default="", help="Optional rotated mobile portrait screenshot PNG")
    ap.add_argument("--mobile-telemetry", default="", help="Optional mobile viewport + GPU telemetry JSON")
    ap.add_argument("--require-3d-actors", action="store_true", help="Enforce real-time 3D GLB telemetry check")
    ap.add_argument("--max-glbs", type=int, default=12, help="Maximum number of GLBs to audit (default 12)")
    ap.add_argument("--json-out", default="", help="Optional output path to save full JSON report")
    args = ap.parse_args(argv)

    res = evaluate_cinematic_25d_project(
        args.project_root,
        strict=bool(args.strict),
        night_shot=args.night_shot or None,
        lens_on=args.lens_on or None,
        lens_off=args.lens_off or None,
        refl_on=args.refl_on or None,
        refl_off=args.refl_off or None,
        mobile_shot=args.mobile_shot or None,
        mobile_telemetry=args.mobile_telemetry or None,
        require_3d_actors=bool(args.require_3d_actors),
        max_glbs_to_audit=args.max_glbs,
    )

    payload = json.dumps(res, indent=2, ensure_ascii=False)
    if args.json_out:
        out_p = Path(args.json_out)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(payload + "\n", encoding="utf-8")
    print(payload)
    return 0 if res["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
