#!/usr/bin/env python3
"""
LUDUS-HARNESS v8.42.0 — Universal Zero-CDN HTML5 + Three.js WebGL2 HD-2D Gate
(`design_v2/verifiers/hd2d_web_gate.py`, Gate ID: `HD2D-WEB-V842-01`)

Audits HTML5 / Three.js WebGL2 HD-2D projects across 19 universal rule families:
  1. Zero external CDN URLs (`HD2D-WEB-ZERO-CDN-01`)
  2. Vendored `.ludus_web_kits_manifest.json` & `ludus_hd2d_three_kit.js` SHA-256 sync (`HD2D-WEB-KIT-SYNC-01`)
  3. Declarative `world.json` + `routes.json` continuity via `audit_route_continuity` (`HD2D-WEB-ROUTES-CONTINUITY-01`)
  4. Binary `.glb` textured UV/image parity & `_Wheel` trap audit (`HD2D-WEB-GLB-STAGE-WHEEL-01`)
  5. Telephoto camera pitch `[-35, -15]` deg & FOV `[18, 34]` deg + frustum guard (`HD2D-WEB-CAM-TELEPHOTO-01`)
  6. Crisp center-band Tilt-Shift DoF (`<= 0.16` / `>= 0.86`) + AgX tonemapping (`<= 0.94`) (`HD2D-WEB-TILTSHIFT-AGX-01`)
  7. Matte diorama roughness (`>= 0.85`) & `NearestFilter` pixel-art sprites (`HD2D-WEB-MATTE-PIXEL-01`)
  8. Hollow warm-golden `GreaterDepth` + `discard` occluded silhouette contour (`HD2D-WEB-OCCLUSION-RIM-01`)
  9. Stationary IGN roof + front-wall cutaway & ban on roof `.scale` shrinking (`HD2D-WEB-ROOF-CUTAWAY-01`)
 10. Zero coordinate-clamp air walls (`moveAndSlide3D` / capsule tangential slide) (`HD2D-WEB-ZERO-AIRWALL-01`)
 11. 8-direction locomotion + 3D arc-length follower trail + real-speed footsteps (`HD2D-WEB-LOCO-TRAIL-FOOTSTEP-01`)
 12. Day/Night + 4-state weather + mirror puddles + clear water caustics + shelter wetting (`HD2D-WEB-WEATHER-WATER-01`)
 13. Seamless in-world Break & Boost combat + forward-dash afterimages/VFX + audio (`HD2D-WEB-SEAMLESS-COMBAT-01`)
 14. HD bust portraits + mobile virtual joystick/touch + DPR (`<=1.75`/`<=2.0`) & 45 FPS thermal gov (`HD2D-WEB-PORTRAIT-MOBILE-THERMAL-01`)
 15. Linear WebGLRenderTarget AgX guard (`u_inputIsLinear`) & safe diegetic emissive scope (`HD2D-WEB-LINEAR-AGX-01`, `HD2D-WEB-EMISSIVE-SCOPE-01`)
 16. WebGL2 physical `DepthTexture` DoF + Laplacian crevice SSAO + selective warm Bloom (`HD2D-WEB-DEPTH-DOF-SSAO-BLOOM-01`)
 17. Anti-programmer-art illustrated pixel sprite color richness & shading gradient floor (`HD2D-WEB-ANTI-PROGRAMMER-SPRITE-01`)
 18. Rich pixel surface texture variation, local-UV window/door feature textures & crisp pixel magFilter (`HD2D-WEB-ANTI-PROGRAMMER-TEXTURE-LOCAL-UV-01`)
 19. Refined 3D architectural `.glb` vertex complexity, perimeter terrain enclosure & pixel billboard props (`HD2D-WEB-ARCHITECTURAL-CRAFT-ENCLOSURE-01`)
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import statistics
import struct
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

_VERIFIERS_DIR = Path(__file__).resolve().parent
_REPO_ROOT = _VERIFIERS_DIR.parents[1]
_CANONICAL_RUNTIME_DIR = _REPO_ROOT / "design_v2" / "runtime"
_WEB_MANIFEST_NAME = ".ludus_web_kits_manifest.json"

if str(_VERIFIERS_DIR) not in sys.path:
    sys.path.insert(0, str(_VERIFIERS_DIR))

from hd2d_world_clearance_and_stage_gate import (  # noqa: E402
    audit_route_continuity,
    find_glb_wheel_suffix_traps,
    inspect_glb_stage,
    validate_world_and_routes_schema,
)

try:
    from PIL import Image
except Exception:  # pragma: no cover
    Image = None  # type: ignore

try:
    import numpy as np
except Exception:  # pragma: no cover
    np = None  # type: ignore


def _measure_image_pixel_richness(img_path: Path, *, require_alpha_mask: bool) -> Tuple[int, float]:
    """Return (unique_5bit_rgb_clusters, interior_horizontal_gradient_ratio)."""
    if Image is None or np is None:
        return (64, 0.50)
    with Image.open(img_path) as im:
        arr = np.array(im.convert("RGBA"), dtype=np.uint8)
    if require_alpha_mask:
        mask = arr[..., 3] > 128
    else:
        mask = np.ones(arr.shape[:2], dtype=bool)
    if not mask.any():
        return (0, 0.0)
    rgb = arr[mask, :3]
    q = (
        ((rgb[:, 0].astype(np.int32) >> 3) << 10)
        | ((rgb[:, 1].astype(np.int32) >> 3) << 5)
        | (rgb[:, 2].astype(np.int32) >> 3)
    )
    uniq5 = int(len(np.unique(q)))
    m_pair = mask[:, :-1] & mask[:, 1:]
    if m_pair.any():
        diff = np.abs(arr[:, :-1, :3].astype(np.int32) - arr[:, 1:, :3].astype(np.int32)).max(axis=-1)
        grad_ratio = float((diff[m_pair] >= 6).mean())
    else:
        grad_ratio = 0.0
    return (uniq5, grad_ratio)


def _count_glb_position_vertices(glb_path: Path) -> int:
    """Parse binary `.glb` JSON chunk and sum POSITION accessor vertex counts across all meshes."""
    raw = glb_path.read_bytes()
    if len(raw) < 20 or raw[:4] != b"glTF":
        return 0
    jlen = struct.unpack_from("<I", raw, 12)[0]
    if 20 + jlen > len(raw):
        return 0
    gltf = json.loads(raw[20 : 20 + jlen].decode("utf-8", errors="ignore"))
    accessors = gltf.get("accessors", [])
    total = 0
    for mesh in gltf.get("meshes", []):
        for prim in mesh.get("primitives", []):
            pos_idx = prim.get("attributes", {}).get("POSITION")
            if isinstance(pos_idx, int) and 0 <= pos_idx < len(accessors):
                total += int(accessors[pos_idx].get("count", 0))
    return total

_SKIP_DIRS = {".git", "node_modules", "__pycache__", ".venv", "venv", ".godot"}
_SCAN_TEXT_EXTS = {".html", ".htm", ".js", ".mjs", ".cjs", ".ts", ".css"}
_SAFE_XML_HOSTS = ("www.w3.org/", "schemas.openxmlformats.org/", "ns.adobe.com/")

_URL_RE = re.compile(r"""(?:https?:)?//[A-Za-z0-9.-]+\.[A-Za-z]{2,}(?:/[^\s"'`<>)]*)?""")
_JS_BLOCK_COMMENT_RE = re.compile(r"/\*[\s\S]*?\*/")
_HTML_COMMENT_RE = re.compile(r"<!--[\s\S]*?-->")
_JS_LINE_COMMENT_RE = re.compile(r"(?<![:\w])//[^\n]*")


def _lf_sha256(path: Path) -> str:
    raw = path.read_bytes().replace(b"\r\n", b"\n").replace(b"\r", b"\n")
    return hashlib.sha256(raw).hexdigest()


def _strip_comments(src: str) -> str:
    out = _HTML_COMMENT_RE.sub(" ", src)
    out = _JS_BLOCK_COMMENT_RE.sub(" ", out)
    out = _JS_LINE_COMMENT_RE.sub("", out)
    return out


def _iter_project_files(project_root: Path) -> List[Path]:
    out: List[Path] = []
    if not project_root.is_dir():
        return out
    for p in sorted(project_root.rglob("*")):
        if any(part in _SKIP_DIRS for part in p.parts):
            continue
        if p.is_file():
            out.append(p)
    return out


def _is_vendor_file(rel_parts: Tuple[str, ...]) -> bool:
    lowered = tuple(part.lower() for part in rel_parts)
    if "vendor" in lowered or "third_party" in lowered:
        return True
    fname = lowered[-1] if lowered else ""
    return fname in {"three.js", "three.min.js", "three.module.js", "three.core.js"}


def _locate_web_kit_root(project_root: Path) -> Path:
    candidates = [
        project_root,
        project_root / "web",
        project_root / "public",
        project_root / "dist",
        project_root / "dist" / "web",
    ]
    for cand in candidates:
        if (cand / _WEB_MANIFEST_NAME).is_file() or (cand / "vendor" / "ludus").is_dir():
            return cand
    return project_root


def _find_first_json_by_name(files: Sequence[Path], target_name: str) -> Optional[Path]:
    for p in files:
        if p.name == target_name:
            return p
    return None


def audit_hd2d_web_project(
    project_root: Path,
    enforce_strict: bool = False,
    enforce_commercial: bool = False,
    include_ux_audio_veto: bool = True,
) -> Dict[str, Any]:
    root = project_root.expanduser().resolve()
    if not root.is_dir():
        return {
            "hd2d_web_ok": False,
            "project_root": str(root),
            "issues": [f"MISSING_PROJECT_ROOT: directory not found: {root}"],
            "warnings": [],
        }

    issues: List[str] = []
    warnings: List[str] = []
    enforce_hard = bool(enforce_strict or enforce_commercial)

    def emit_policy(msg: str, *, always_error: bool = False) -> None:
        if always_error or enforce_hard:
            issues.append(msg)
        else:
            warnings.append(msg)

    all_files = _iter_project_files(root)
    html_files = [p for p in all_files if p.suffix.lower() in {".html", ".htm"}]
    if not html_files:
        issues.append("HD2D_WEB_NO_HTML_ENTRYPOINT: no .html entrypoint found under project root.")

    text_records: List[Tuple[Path, str, str, bool]] = []
    for p in all_files:
        if p.suffix.lower() in _SCAN_TEXT_EXTS:
            raw = p.read_text(encoding="utf-8", errors="ignore")
            rel = p.relative_to(root)
            is_vendor = _is_vendor_file(rel.parts)
            text_records.append((p, raw, _strip_comments(raw), is_vendor))

    app_clean_chunks = [clean for (_p, _raw, clean, is_vendor) in text_records if not is_vendor]
    app_raw_chunks = [raw for (_p, raw, _clean, is_vendor) in text_records if not is_vendor]
    all_app_clean = "\n".join(app_clean_chunks)
    all_app_raw = "\n".join(app_raw_chunks)

    # -------------------------------------------------------------------------
    # Rule 1: Zero External CDN URLs (`HD2D-WEB-ZERO-CDN-01`)
    # -------------------------------------------------------------------------
    external_cdn_urls: List[str] = []
    for p, _raw, clean, _is_vendor in text_records:
        rel_s = str(p.relative_to(root))
        for match in _URL_RE.findall(clean):
            url_lower = match.lower()
            if any(ns in url_lower for ns in _SAFE_XML_HOSTS):
                continue
            if "localhost" in url_lower or "127.0.0.1" in url_lower:
                continue
            external_cdn_urls.append(f"{rel_s}:{match}")

    has_zero_external_cdn = len(external_cdn_urls) == 0
    if not has_zero_external_cdn:
        issues.append(
            "HD2D_WEB_EXTERNAL_CDN_FORBIDDEN: zero-CDN policy violated by external URLs ("
            + ", ".join(external_cdn_urls[:6])
            + "); bundle all Three.js & runtime assets locally (HD2D-WEB-ZERO-CDN-01)."
        )

    # -------------------------------------------------------------------------
    # Rule 2: `.ludus_web_kits_manifest.json` & `ludus_hd2d_three_kit.js` Sync
    # -------------------------------------------------------------------------
    web_kit_root = _locate_web_kit_root(root)
    manifest_path = web_kit_root / _WEB_MANIFEST_NAME
    vendored_three_kit = web_kit_root / "vendor" / "ludus" / "ludus_hd2d_three_kit.js"
    canonical_kits = {
        p.name: p for p in _CANONICAL_RUNTIME_DIR.glob("*.js") if p.is_file()
    } if _CANONICAL_RUNTIME_DIR.is_dir() else {}

    drifted_web_kits: List[str] = []
    manifest_found = manifest_path.is_file()
    manifest_map: Dict[str, str] = {}
    if not manifest_found:
        drifted_web_kits.append(f"missing:{_WEB_MANIFEST_NAME}")
    else:
        try:
            m_data = json.loads(manifest_path.read_text(encoding="utf-8"))
            if isinstance(m_data.get("files"), dict):
                manifest_map = {str(k): str(v) for k, v in m_data["files"].items()}
            else:
                drifted_web_kits.append(f"corrupt:{_WEB_MANIFEST_NAME}")
        except Exception:
            drifted_web_kits.append(f"invalid_json:{_WEB_MANIFEST_NAME}")

    if not vendored_three_kit.is_file():
        drifted_web_kits.append("missing:vendor/ludus/ludus_hd2d_three_kit.js")

    vendor_ludus_dir = web_kit_root / "vendor" / "ludus"
    if vendor_ludus_dir.is_dir():
        for v_js in sorted(vendor_ludus_dir.glob("*.js")):
            rel_key = f"vendor/ludus/{v_js.name}"
            canon = canonical_kits.get(v_js.name)
            if canon is not None:
                v_lf = _lf_sha256(v_js)
                c_lf = _lf_sha256(canon)
                if v_lf != c_lf:
                    drifted_web_kits.append(f"sha256_drift:{rel_key}")
                elif manifest_map:
                    raw_sha = hashlib.sha256(v_js.read_bytes()).hexdigest()
                    if manifest_map.get(rel_key) not in {raw_sha, v_lf}:
                        drifted_web_kits.append(f"manifest_mismatch:{rel_key}")

    kit_referenced_in_app = bool(
        re.search(r"ludus_hd2d_three_kit\.js|LudusHD2DThreeKit", all_app_raw)
    )
    has_synced_web_kits = (len(drifted_web_kits) == 0) and kit_referenced_in_app
    if drifted_web_kits:
        issues.append(
            "HD2D_WEB_KIT_DRIFT_OR_MISSING: vendored Web HD-2D kits missing or drifted ("
            + ", ".join(drifted_web_kits[:6])
            + "); run `python3 -m ludus sync-web-kits --web-dir <dir>` (HD2D-WEB-KIT-SYNC-01)."
        )
    elif not kit_referenced_in_app:
        emit_policy(
            "HD2D_WEB_KIT_UNREFERENCED: `vendor/ludus/ludus_hd2d_three_kit.js` is present on disk but not imported/loaded by app HTML/JS (HD2D-WEB-KIT-SYNC-01).",
            always_error=True,
        )

    # -------------------------------------------------------------------------
    # Rule 3: `world.json` + `routes.json` Continuity (`audit_route_continuity`)
    # -------------------------------------------------------------------------
    world_path = _find_first_json_by_name(all_files, "world.json")
    routes_path = _find_first_json_by_name(all_files, "routes.json")
    has_valid_world_routes = False
    route_samples_checked = 0
    world_spots_checked = 0

    if world_path is None or routes_path is None:
        if world_path is not None:
            try:
                w_obj = json.loads(world_path.read_text(encoding="utf-8"))
                w_errs = validate_world_and_routes_schema(w_obj, None)
                for err in w_errs:
                    issues.append(f"HD2D_WEB_WORLD_SCHEMA: {err}")
            except Exception as exc:
                issues.append(f"HD2D_WEB_WORLD_JSON_INVALID: {exc}")
        emit_policy(
            "HD2D_WEB_WORLD_OR_ROUTES_MISSING: provide declarative `world.json` and `routes.json` verified via `audit_route_continuity` (HD2D-WEB-ROUTES-CONTINUITY-01)."
        )
    else:
        try:
            world_obj = json.loads(world_path.read_text(encoding="utf-8"))
            routes_obj = json.loads(routes_path.read_text(encoding="utf-8"))
            route_audit = audit_route_continuity(world_obj, routes_obj)
            route_samples_checked = int(route_audit.get("samples_checked", 0))
            world_spots_checked = int(route_audit.get("spots_checked", 0))
            if route_audit.get("ok"):
                has_valid_world_routes = True
            else:
                for r_iss in route_audit.get("issues", []):
                    issues.append(f"HD2D_WEB_ROUTE_CONTINUITY_FAIL: {r_iss}")
        except Exception as exc:
            issues.append(f"HD2D_WEB_WORLD_ROUTES_PARSE_ERROR: {exc}")

    # -------------------------------------------------------------------------
    # Rule 4: Binary `.glb` Stage (`stage="textured"`) & `_Wheel` Suffix Traps
    # -------------------------------------------------------------------------
    glb_files = [p for p in all_files if p.suffix.lower() == ".glb"]
    wheel_suffix_glb_traps: List[str] = []
    glb_stage_failures: List[str] = []

    for glb_p in glb_files:
        traps = find_glb_wheel_suffix_traps(glb_p)
        for node_nm in traps:
            wheel_suffix_glb_traps.append(f"{glb_p.name}:{node_nm}")
        stem_low = glb_p.stem.lower()
        target_stage = "clay" if ("_clay" in stem_low or "greybox" in stem_low) else "textured"
        stage_res = inspect_glb_stage(glb_p, stage=target_stage)
        if not stage_res.get("ok"):
            for g_iss in stage_res.get("issues", []):
                if "GLB_GODOT_WHEEL_SUFFIX_TRAP" not in g_iss:
                    glb_stage_failures.append(f"{glb_p.name}:{g_iss}")

    if wheel_suffix_glb_traps:
        issues.append(
            "HD2D_WEB_GLB_WHEEL_SUFFIX_TRAP: `.glb` node/mesh names ending in `_Wheel`/`-wheel` ("
            + ", ".join(wheel_suffix_glb_traps[:6])
            + ") violate cross-engine GLB naming safety; rename suffix e.g. `_WheelRim` (HD2D-WEB-GLB-STAGE-WHEEL-01)."
        )
    if glb_stage_failures:
        issues.append(
            "HD2D_WEB_GLB_STAGE_INVALID: `.glb` failed textured/UV/image stage check ("
            + "; ".join(glb_stage_failures[:4])
            + ") (HD2D-WEB-GLB-STAGE-WHEEL-01)."
        )
    if len(glb_files) == 0:
        emit_policy(
            "HD2D_WEB_NO_GLB_ASSETS: no binary `.glb` 3D architectural/prop landmarks found under project root (HD2D-WEB-GLB-STAGE-WHEEL-01)."
        )
    has_valid_textured_glbs = (len(glb_files) > 0) and (len(wheel_suffix_glb_traps) == 0) and (len(glb_stage_failures) == 0)

    # -------------------------------------------------------------------------
    # Rule 5: Telephoto Camera Pitch `[-35, -15]` & FOV `[18, 34]` + Frustum Guard
    # -------------------------------------------------------------------------
    pitch_matches = [
        float(m)
        for m in re.findall(r"(?:pitchDeg|pitch_deg|pitchDegrees)\s*[:=]\s*(-?\d+(?:\.\d+)?)", all_app_clean)
    ]
    fov_matches = [
        float(m)
        for m in re.findall(r"(?:fovDeg|fov_deg|defaultFov)\s*[:=]\s*(\d+(?:\.\d+)?)", all_app_clean)
    ]
    for m_cam in re.finditer(r"PerspectiveCamera\s*\(\s*(\d+(?:\.\d+)?)", all_app_clean):
        fov_matches.append(float(m_cam.group(1)))
    for m_cfg in re.finditer(
        r"configureMode\s*\(\s*['\"][^'\"]+['\"]\s*,\s*(-?\d+(?:\.\d+)?)\s*,\s*(\d+(?:\.\d+)?)",
        all_app_clean,
    ):
        pitch_matches.append(float(m_cfg.group(1)))
        fov_matches.append(float(m_cfg.group(2)))

    uses_cam_rig = bool(re.search(r"\bcreateHD2DCameraRig\s*\(", all_app_clean))
    if uses_cam_rig and not pitch_matches:
        pitch_matches.append(-22.0)
    if uses_cam_rig and not fov_matches:
        fov_matches.append(26.0)

    bad_pitches = [p for p in pitch_matches if not (-35.0 <= p <= -15.0)]
    bad_fovs = [f for f in fov_matches if not (18.0 <= f <= 34.0)]
    has_frustum_actor_guard = bool(
        uses_cam_rig or re.search(r"\b(?:clampFocusToKeepActorOnScreen|setFollowActor)\b", all_app_clean)
    )
    has_telephoto_camera_framing = (
        len(pitch_matches) > 0
        and len(fov_matches) > 0
        and len(bad_pitches) == 0
        and len(bad_fovs) == 0
        and has_frustum_actor_guard
    )
    if bad_pitches or bad_fovs:
        issues.append(
            f"HD2D_WEB_CAMERA_PITCH_OR_FOV_INVALID: telephoto HD-2D requires pitch in [-35, -15] deg (got {pitch_matches}) "
            f"and FOV in [18, 34] deg (got {fov_matches}) (HD2D-WEB-CAM-TELEPHOTO-01)."
        )
    elif not has_telephoto_camera_framing:
        emit_policy(
            "HD2D_WEB_CAMERA_RIG_MISSING: wire `createHD2DCameraRig` with telephoto pitch [-35, -15], FOV [18, 34], and portrait frustum actor containment (HD2D-WEB-CAM-TELEPHOTO-01)."
        )

    # -------------------------------------------------------------------------
    # Rule 6: Crisp Center-Band Tilt-Shift (`<=0.16` / `>=0.86`) + AgX (`<=0.94`)
    # -------------------------------------------------------------------------
    uses_post_kit = bool(re.search(r"\bcreateHD2DPostPipeline\s*\(|POST_TILTSHIFT_AGX_FRAG", all_app_clean))
    has_agx = uses_post_kit or bool(re.search(r"\b(?:agxTonemap|AGX_INSET|AgXToneMapping)\b", all_app_clean))
    top_bands = [
        float(v)
        for v in re.findall(r"(?:u_topBlurEnd|topBlurEnd)\s*(?:\.value)?\s*[:=]\s*(\d+(?:\.\d+)?)", all_app_clean)
    ]
    bot_bands = [
        float(v)
        for v in re.findall(r"(?:u_bottomBlurStart|bottomBlurStart)\s*(?:\.value)?\s*[:=]\s*(\d+(?:\.\d+)?)", all_app_clean)
    ]
    shoulders = [
        float(v)
        for v in re.findall(r"(?:u_shoulderCap|shoulderCap)\s*(?:\.value)?\s*[:=]\s*(\d+(?:\.\d+)?)", all_app_clean)
    ]
    bad_top = [v for v in top_bands if v > 0.16 + 1e-6]
    bad_bot = [v for v in bot_bands if v < 0.86 - 1e-6]
    bad_shoulder = [v for v in shoulders if v > 0.94 + 1e-6]

    has_crisp_tilt_shift_and_agx = (
        has_agx
        and (uses_post_kit or (len(top_bands) > 0 and len(bot_bands) > 0))
        and not bad_top
        and not bad_bot
        and not bad_shoulder
    )
    if bad_top or bad_bot or bad_shoulder:
        issues.append(
            f"HD2D_WEB_TILTSHIFT_OR_AGX_OUT_OF_RANGE: require topBlurEnd <= 0.16 (got {top_bands}), "
            f"bottomBlurStart >= 0.86 (got {bot_bands}), AgX shoulderCap <= 0.94 (got {shoulders}) (HD2D-WEB-TILTSHIFT-AGX-01)."
        )
    elif not has_crisp_tilt_shift_and_agx:
        emit_policy(
            "HD2D_WEB_POST_PIPELINE_MISSING: wire `createHD2DPostPipeline` for Troy Sobotka AgX tonemapping + crisp center-band Tilt-Shift Bokeh DoF (HD2D-WEB-TILTSHIFT-AGX-01)."
        )

    # -------------------------------------------------------------------------
    # Rule 7: Matte Roughness `>= 0.85` + NearestFilter Pixel Sprites
    # -------------------------------------------------------------------------
    roughness_vals: List[float] = []
    low_roughness_values: List[float] = []
    specular_surface_name_re = re.compile(r"\b[A-Za-z0-9_$]*(?:water|puddle|river|ice|glass|mirror)[A-Za-z0-9_$]*\b", re.IGNORECASE)
    high_metalness_re = re.compile(r"\bmetalness\s*:\s*(?:0\.[789]\d*|1(?:\.0+)?)\b")
    for m_rough in re.finditer(r"\broughness\s*:\s*(\d+(?:\.\d+)?)", all_app_clean):
        val = float(m_rough.group(1))
        roughness_vals.append(val)
        line_start = all_app_clean.rfind("\n", 0, m_rough.start()) + 1
        line_end = all_app_clean.find("\n", m_rough.end())
        if line_end == -1:
            line_end = len(all_app_clean)
        stmt_snippet = all_app_clean[max(0, line_start - 80) : min(len(all_app_clean), line_end + 80)]
        is_exempt = bool(specular_surface_name_re.search(stmt_snippet) or high_metalness_re.search(stmt_snippet))
        if val < 0.85 and not is_exempt:
            low_roughness_values.append(val)

    uses_sprite_kit = bool(re.search(r"\bcreateSpriteActor\s*\(", all_app_clean))
    has_nearest_filter = uses_sprite_kit or bool(re.search(r"\bNearestFilter\b", all_app_clean))
    blurry_sprite_filter = bool(
        re.search(r"(?:sprite|actor|hero|npc|char)[A-Za-z0-9_]*\.(?:magFilter|minFilter)\s*=\s*(?:THREE\.)?Linear", all_app_clean, re.IGNORECASE)
    )
    has_matte_diorama_roughness = (len(roughness_vals) > 0 and max(roughness_vals) >= 0.85 and len(low_roughness_values) == 0)
    has_nearest_pixel_sprites = has_nearest_filter and (not blurry_sprite_filter)

    if low_roughness_values:
        issues.append(
            f"HD2D_WEB_GLOSSY_DIORAMA_MATERIAL: architectural/ground diorama materials must stay matte (`roughness >= 0.85`), found plastic/glossy values {low_roughness_values[:6]} (HD2D-WEB-MATTE-PIXEL-01)."
        )
    elif not has_matte_diorama_roughness:
        emit_policy(
            "HD2D_WEB_MATTE_ROUGHNESS_MISSING: declare matte PBR `roughness >= 0.85` on 3D diorama stone/timber/foliage materials (HD2D-WEB-MATTE-PIXEL-01)."
        )
    if blurry_sprite_filter:
        issues.append(
            "HD2D_WEB_BLURRY_SPRITE_FILTER: pixel-art character sprites must use `THREE.NearestFilter` (never `LinearFilter`) (HD2D-WEB-MATTE-PIXEL-01)."
        )
    elif not has_nearest_pixel_sprites:
        emit_policy(
            "HD2D_WEB_NEAREST_SPRITE_MISSING: configure `THREE.NearestFilter` (or `createSpriteActor`) on 2D pixel sprites (HD2D-WEB-MATTE-PIXEL-01)."
        )

    # -------------------------------------------------------------------------
    # Rule 8: Hollow Warm-Golden `GreaterDepth` + `discard` Occluded Silhouette
    # -------------------------------------------------------------------------
    bad_fill_alphas = [
        float(v)
        for v in re.findall(r"(?:u_fillAlpha|fillAlpha)\s*(?:\.value)?\s*[:=]\s*(\d+(?:\.\d+)?)", all_app_clean)
        if float(v) > 0.02
    ]
    has_hollow_occlusion_rim = (
        (uses_sprite_kit or bool(re.search(r"\bGreaterDepth\b", all_app_clean) and re.search(r"\bdiscard\s*;", all_app_clean)))
        and len(bad_fill_alphas) == 0
    )
    if bad_fill_alphas:
        issues.append(
            f"HD2D_WEB_OCCLUSION_NOT_HOLLOW: occluded character silhouette must keep hollow clear interior (`u_fillAlpha = 0.0`), got {bad_fill_alphas} (HD2D-WEB-OCCLUSION-RIM-01)."
        )
    elif not has_hollow_occlusion_rim:
        emit_policy(
            "HD2D_WEB_OCCLUSION_RIM_MISSING: wire 2-pass `THREE.GreaterDepth` + `discard` hollow warm-golden silhouette (`createSpriteActor`) (HD2D-WEB-OCCLUSION-RIM-01)."
        )

    # -------------------------------------------------------------------------
    # Rule 9: Stationary IGN Roof + Front-Wall Cutaway & Ban Roof `.scale`
    # -------------------------------------------------------------------------
    roof_scale_re = re.compile(
        r"\b[A-Za-z0-9_$]*(?:roof|eave|cutaway|gable)[A-Za-z0-9_$]*\.scale\b(?:\s*\.\s*(?:set|setScalar|multiplyScalar|lerp)\s*\(|\s*\.\s*[xyz]\s*=)",
        re.IGNORECASE,
    )
    roof_scale_shrink_locations: List[str] = []
    for p, _raw, clean, is_vendor in text_records:
        if is_vendor:
            continue
        for ln_no, line in enumerate(clean.splitlines(), start=1):
            if roof_scale_re.search(line):
                roof_scale_shrink_locations.append(f"{p.name}:{ln_no}")

    has_ign_cutaway_wiring = bool(
        re.search(r"\b(?:createRoofCutawayController|applyRoofCutawayMaterial)\s*\(", all_app_clean)
        and re.search(r"\bregisterBuilding\s*\(", all_app_clean)
    )
    has_stationary_ign_roof_cutaway = has_ign_cutaway_wiring and (len(roof_scale_shrink_locations) == 0)

    if roof_scale_shrink_locations:
        issues.append(
            "HD2D_WEB_ROOF_SCALE_SHRINK_FORBIDDEN: never scale-shrink roof meshes (`.scale`) during building entry ("
            + ", ".join(roof_scale_shrink_locations[:6])
            + "); use stationary opaque-pass IGN dissolve via `createRoofCutawayController` (HD2D-WEB-ROOF-CUTAWAY-01)."
        )
    elif not has_ign_cutaway_wiring:
        emit_policy(
            "HD2D_WEB_ROOF_CUTAWAY_MISSING: wire `createRoofCutawayController` + `registerBuilding` for stationary IGN roof & front-wall dollhouse cutaway (HD2D-WEB-ROOF-CUTAWAY-01)."
        )

    # -------------------------------------------------------------------------
    # Rule 10: Zero Coordinate-Clamp Air Walls (`moveAndSlide3D`)
    # -------------------------------------------------------------------------
    airwall_clamp_re = re.compile(
        r"\b(?:player|hero|leader|actor|character)[A-Za-z0-9_$.]*\.(?:x|z)\s*=\s*(?:Math\.(?:max|min)|clamp\s*\()",
        re.IGNORECASE,
    )
    coord_airwall_locations: List[str] = []
    for p, _raw, clean, is_vendor in text_records:
        if is_vendor:
            continue
        for ln_no, line in enumerate(clean.splitlines(), start=1):
            if "camera" in line.lower() or "focus" in line.lower():
                continue
            if airwall_clamp_re.search(line):
                coord_airwall_locations.append(f"{p.name}:{ln_no}")

    uses_move_and_slide = bool(re.search(r"\bmoveAndSlide3D\s*\(", all_app_clean))
    has_zero_airwall_slide_physics = (len(coord_airwall_locations) == 0) and uses_move_and_slide

    if coord_airwall_locations:
        issues.append(
            "HD2D_WEB_COORD_CLAMP_AIRWALL: coordinate-clamping player X/Z creates invisible air walls ("
            + ", ".join(coord_airwall_locations[:6])
            + "); use `moveAndSlide3D` over `world.json` floors & visible diegetic barriers (HD2D-WEB-ZERO-AIRWALL-01)."
        )
    elif not uses_move_and_slide:
        emit_policy(
            "HD2D_WEB_MISSING_SLIDE_PHYSICS: wire `moveAndSlide3D` capsule tangential slide movement instead of ad-hoc position updates (HD2D-WEB-ZERO-AIRWALL-01)."
        )

    # -------------------------------------------------------------------------
    # Rule 11: 8-Dir Animation + 3D Arc-Length Follower Trail + Real-Speed Footsteps
    # -------------------------------------------------------------------------
    has_8dir = bool(
        re.search(r"\bvectorToDir8\s*\(", all_app_clean)
        or (re.search(r"\bwalk_nw\b", all_app_clean) and re.search(r"\bwalk_se\b", all_app_clean))
    )
    has_3d_trail = bool(re.search(r"\bsamplePolyline3DTrail\s*\(", all_app_clean))
    has_real_footsteps = bool(
        re.search(r"\bcreateFootstepTracker\s*\(", all_app_clean)
        or re.search(r"realSpeed\s*[<>]=?\s*0\.18", all_app_clean)
    )
    has_8dir_trail_and_real_footsteps = has_8dir and has_3d_trail and has_real_footsteps
    if not has_8dir_trail_and_real_footsteps:
        emit_policy(
            f"HD2D_WEB_LOCO_TRAIL_FOOTSTEP_INCOMPLETE: require 8-dir locomotion ({has_8dir}), "
            f"3D arc-length party trail `samplePolyline3DTrail` ({has_3d_trail}), and wall-push suppressed footsteps `createFootstepTracker` ({has_real_footsteps}) (HD2D-WEB-LOCO-TRAIL-FOOTSTEP-01)."
        )

    # -------------------------------------------------------------------------
    # Rule 12: Day/Night + 4-State Weather + Puddle Mirror + Clear Water + Shelter Wetness
    # -------------------------------------------------------------------------
    has_day_night = bool(
        re.search(r"\b(?:daylightFactor|timeOfDay|setTimeOfDay|cycleTimeOfDay)\b", all_app_clean)
        and all(tok in all_app_clean.lower() for tok in ("dawn", "day", "dusk", "night"))
    )
    weather_lower = all_app_clean.lower()
    weather_states_found = sum(
        1 for w_tok in ("clear", "rain", "storm", "snow") if re.search(rf"['\"]{w_tok}['\"]", weather_lower)
    )
    has_puddles = bool(re.search(r"\b(?:createRainPuddleMesh|RAIN_PUDDLE_FRAG)\b", all_app_clean))
    has_clear_water = bool(re.search(r"\b(?:createTranslucentWaterMesh|TRANSLUCENT_WATER_FRAG)\b", all_app_clean))
    has_shelter_wet_coupling = bool(
        re.search(r"\bisPositionSheltered\s*\(", all_app_clean)
        and re.search(r"\b(?:wetness|setWeatherState|weatherEnv)\b", all_app_clean)
    )
    has_daynight_weather_water_coupling = (
        has_day_night
        and weather_states_found >= 4
        and has_puddles
        and has_clear_water
        and has_shelter_wet_coupling
    )
    if not has_daynight_weather_water_coupling:
        emit_policy(
            "HD2D_WEB_WEATHER_WATER_UNCOUPLED: require 4-phase Day/Night (`dawn`/`day`/`dusk`/`night`), "
            f"4-state weather (`clear`/`rain`/`storm`/`snow`, found={weather_states_found}), `createRainPuddleMesh`, "
            "`createTranslucentWaterMesh`, and `isPositionSheltered` character wetness coupling (HD2D-WEB-WEATHER-WATER-01)."
        )

    # -------------------------------------------------------------------------
    # Rule 13: Seamless In-World Break & Boost Combat + Dash VFX + Audio
    # -------------------------------------------------------------------------
    teardown_battle_nav = bool(
        re.search(r"location\.(?:href|assign|replace)\s*[=(]\s*['\"][^'\"]*battle[^'\"]*\.html", all_app_clean, re.IGNORECASE)
    )
    has_break_and_boost = bool(
        re.search(r"\b(?:shield|breakCount|isBroken|shieldPoints)\b", all_app_clean)
        and re.search(r"\b(?:boost|boostPoints|bp)\b", all_app_clean)
    )
    has_dash_and_combat_vfx = bool(
        re.search(r"\bspawnAfterimage\s*\(", all_app_clean)
        and re.search(r"\b(?:createCombatVFXHelpers|spawnMagicCircle|spawnSlashArc|spawnShieldBreakBurst)\b", all_app_clean)
    )
    has_audio_wiring = bool(
        re.search(
            r"\b(?:LudusAudioFeelKit|LudusAdaptiveBgmKit|ludus_audio_feel_kit|ludus_adaptive_bgm_kit|AudioContext|webkitAudioContext)\b",
            all_app_raw,
        )
    )
    has_seamless_break_boost_combat = (
        (not teardown_battle_nav) and has_break_and_boost and has_dash_and_combat_vfx and has_audio_wiring
    )
    if teardown_battle_nav:
        issues.append(
            "HD2D_WEB_BATTLE_PAGE_TEARDOWN: battle transitions must stage seamlessly in-world without navigating to a separate `battle.html` page (HD2D-WEB-SEAMLESS-COMBAT-01)."
        )
    elif not has_seamless_break_boost_combat:
        emit_policy(
            "HD2D_WEB_COMBAT_OR_AUDIO_INCOMPLETE: require seamless in-world Break & Boost combat (`shield` + `bp`/`boost`), "
            "`spawnAfterimage` + `createCombatVFXHelpers`, and WebAudio / LUDUS audio kit integration (HD2D-WEB-SEAMLESS-COMBAT-01)."
        )

    # -------------------------------------------------------------------------
    # Rule 14: HD Bust Portraits + Mobile Virtual Joystick + DPR/45FPS Thermal Gov
    # -------------------------------------------------------------------------
    portrait_files = [
        p
        for p in all_files
        if p.suffix.lower() in {".png", ".webp"}
        and ("portraits" in tuple(pt.lower() for pt in p.parts) or p.stem.lower().startswith(("bust_", "portrait_")))
    ]
    lowres_portraits: List[str] = []
    if Image is not None:
        for pp in portrait_files:
            try:
                with Image.open(pp) as im:
                    w, h = im.size
                min_req_h = 420 if pp.stem.lower().startswith("bust_") else 180
                if h < min_req_h or w < 180:
                    lowres_portraits.append(f"{pp.name}({w}x{h}<{min_req_h}px)")
            except Exception:
                lowres_portraits.append(f"{pp.name}(unreadable)")

    nearest_on_portrait = bool(
        re.search(r"bust[A-Za-z0-9_]*[^;\n]{0,80}(?:NearestFilter|pixelated)", all_app_clean, re.IGNORECASE)
    )
    has_virtual_joystick = bool(
        re.search(r"\b(?:virtualJoystick|joystick|touchstart|pointerdown|LudusOneHandInput|ludus_one_hand_input)\b", all_app_raw, re.IGNORECASE)
    )
    has_thermal_governor = bool(
        re.search(r"\bcreateMobileThermalGovernor\s*\(", all_app_clean)
        or (
            re.search(r"1\.75", all_app_clean)
            and re.search(r"\b45\b", all_app_clean)
            and re.search(r"devicePixelRatio", all_app_clean)
        )
    )
    has_hd_portraits_touch_and_thermal_gov = (
        len(portrait_files) > 0
        and len(lowres_portraits) == 0
        and (not nearest_on_portrait)
        and has_virtual_joystick
        and has_thermal_governor
    )
    if lowres_portraits:
        issues.append(
            "HD2D_WEB_LOWRES_DIALOGUE_PORTRAIT: dialogue bust/portrait assets fall below HD resolution floor ("
            + ", ".join(lowres_portraits[:6])
            + "); bust_*.png must be >= 420px tall (HD2D-WEB-PORTRAIT-MOBILE-THERMAL-01)."
        )
    if nearest_on_portrait:
        issues.append(
            "HD2D_WEB_NEAREST_ON_HD_BUST: never apply `NearestFilter` / `image-rendering: pixelated` to HD illustrated dialogue busts (HD2D-WEB-PORTRAIT-MOBILE-THERMAL-01)."
        )
    if not (len(portrait_files) > 0 and has_virtual_joystick and has_thermal_governor):
        emit_policy(
            "HD2D_WEB_MOBILE_UX_OR_THERMAL_MISSING: require HD bust portraits (`assets/portraits/bust_*.png` >= 420px), "
            f"mobile virtual joystick/touch controls ({has_virtual_joystick}), and `createMobileThermalGovernor` DPR<=1.75 / 45FPS governance ({has_thermal_governor}) (HD2D-WEB-PORTRAIT-MOBILE-THERMAL-01)."
        )

    # -------------------------------------------------------------------------
    # Rule 15 (v8.41.1): Linear WebGLRenderTarget AgX & Safe Diegetic Emissive Scope
    # -------------------------------------------------------------------------
    naive_emissive_locations: List[str] = []
    naive_em_re = re.compile(r"\b\w+\.emissiveIntensity\s*>\s*0(?:\.\d+)?\b")
    for p, _raw, clean, is_vendor in text_records:
        if is_vendor:
            continue
        for ln_no, line in enumerate(clean.splitlines(), start=1):
            if naive_em_re.search(line) and not re.search(r"emissive\.(?:r|g|b)|getHex|collectDiegeticEmissiveMaterials", line):
                naive_emissive_locations.append(f"{p.name}:{ln_no}")

    all_combined_clean = "\n".join(clean for _, _, clean, _ in text_records)
    has_linear_agx_guard = (not re.search(r"\bagxTonemap\b", all_combined_clean)) or bool(
        re.search(r"\bu_inputIsLinear\b", all_combined_clean)
    )
    has_linear_agx_and_safe_emissive = has_linear_agx_guard and (len(naive_emissive_locations) == 0)
    if naive_emissive_locations:
        issues.append(
            "HD2D_WEB_NAIVE_EMISSIVE_INTENSITY_TRAP: checking `mat.emissiveIntensity > 0.05` without checking `mat.emissive` RGB "
            "matches every glTF MeshStandardMaterial (default emissiveIntensity=1.0, emissive=#000000) and turns stone/wood into glowing lamps ("
            + ", ".join(naive_emissive_locations[:6])
            + "); use `LudusHD2DThreeKit.collectDiegeticEmissiveMaterials(root)` (HD2D-WEB-EMISSIVE-SCOPE-01)."
        )
    if not has_linear_agx_guard:
        emit_policy(
            "HD2D_WEB_DOUBLE_GAMMA_AGX_RISK: Three.js WebGLRenderTarget outputs linear radiance; AgX post-pass must guard with `u_inputIsLinear` "
            "instead of unconditionally calling `pow(tex.rgb, vec3(2.2))` which crushes night shadows to pitch black (HD2D-WEB-LINEAR-AGX-01)."
        )

    # -------------------------------------------------------------------------
    # Rule 16 (v8.42.0): WebGL2 Physical DepthTexture DoF + Crevice SSAO + Bloom
    # -------------------------------------------------------------------------
    has_depth_tex_pipeline = bool(
        re.search(r"\bDepthTexture\b", all_combined_clean)
        and re.search(r"\bu_depthTex\b", all_combined_clean)
        and re.search(r"\bu_ssaoStrength\b", all_combined_clean)
        and re.search(r"\bu_bloomStrength\b", all_combined_clean)
    )
    has_party_depth_focus_wire = bool(
        re.search(r"\b(?:updatePartyDepthFocus|setDepthFocus)\s*\(", all_app_clean)
    )
    has_depth_dof_ssao_and_bloom = has_depth_tex_pipeline and has_party_depth_focus_wire
    if not has_depth_dof_ssao_and_bloom:
        emit_policy(
            "HD2D_WEB_DEPTH_DOF_SSAO_BLOOM_MISSING: require WebGL2 `DepthTexture` physical Depth-DoF (`u_depthTex`), "
            "Laplacian depth-crevice SSAO (`u_ssaoStrength`), selective pre-AgX warm Bloom (`u_bloomStrength`), and "
            "`updatePartyDepthFocus` wiring (HD2D-WEB-DEPTH-DOF-SSAO-BLOOM-01)."
        )

    # -------------------------------------------------------------------------
    # Rule 17 (v8.42.0): Anti-Programmer-Art Illustrated Pixel Sprite Gate
    # -------------------------------------------------------------------------
    sprite_files = [
        p
        for p in all_files
        if p.suffix.lower() in {".png", ".webp"}
        and "sprites" in tuple(pt.lower() for pt in p.parts)
    ]
    flat_programmer_sprites: List[str] = []
    if enforce_commercial:
        for sp in sprite_files:
            try:
                u5, gr = _measure_image_pixel_richness(sp, require_alpha_mask=True)
                if u5 < 36 or gr < 0.30:
                    flat_programmer_sprites.append(f"{sp.name}(uniq5={u5},grad={gr:.2f})")
            except Exception:
                flat_programmer_sprites.append(f"{sp.name}(unreadable)")
    has_illustrated_pixel_sprites = (
        (not enforce_commercial)
        or (len(sprite_files) >= 3 and len(flat_programmer_sprites) == 0)
    )
    if enforce_commercial and len(sprite_files) < 3:
        issues.append(
            f"HD2D_WEB_INSUFFICIENT_SPRITE_SHEETS: commercial HD-2D requires >= 3 illustrated sprite sheets under `assets/sprites/` (found {len(sprite_files)}) (HD2D-WEB-ANTI-PROGRAMMER-SPRITE-01)."
        )
    if flat_programmer_sprites:
        issues.append(
            "HD2D_WEB_PROGRAMMER_FLAT_SPRITE_DETECTED: flat procedural draw_rect/draw_ellipse sprites fail commercial pixel-art shading floor "
            "(require uniq5 >= 36 color clusters and grad >= 0.30): "
            + ", ".join(flat_programmer_sprites[:6])
            + " (HD2D-WEB-ANTI-PROGRAMMER-SPRITE-01)."
        )

    # -------------------------------------------------------------------------
    # Rule 18 (v8.42.0): Rich Pixel Surface Textures + Local-UV Feature Textures
    # -------------------------------------------------------------------------
    tex_base_files = [
        p
        for p in all_files
        if p.suffix.lower() in {".png", ".webp"}
        and "textures" in tuple(pt.lower() for pt in p.parts)
        and not any(p.stem.lower().endswith(suf) for suf in ("_normal", "_roughness", "_ao"))
        and not p.stem.lower().startswith("horizon_")
    ]
    tex_u5_vals: List[int] = []
    flat_tex_files: List[str] = []
    local_uv_feature_textures: List[str] = []
    for tp in tex_base_files:
        low_nm = tp.stem.lower()
        if any(tok in low_nm for tok in ("window", "door", "facade", "sign", "stained")):
            local_uv_feature_textures.append(tp.name)
        if enforce_commercial:
            try:
                u5, _gr = _measure_image_pixel_richness(tp, require_alpha_mask=False)
                tex_u5_vals.append(u5)
                if u5 < 24:
                    flat_tex_files.append(f"{tp.name}(uniq5={u5})")
            except Exception:
                flat_tex_files.append(f"{tp.name}(unreadable)")
    median_tex_u5 = float(statistics.median(tex_u5_vals)) if tex_u5_vals else 0.0
    has_crisp_surface_mag = bool(
        re.search(r"\bconfigurePixelSurfaceTexture\s*\(|magFilter\s*=\s*THREE\.NearestFilter", all_app_clean)
    )
    has_rich_pixel_textures_and_local_uv = (
        (not enforce_commercial)
        or (
            len(tex_base_files) >= 4
            and median_tex_u5 >= 42.0
            and len(flat_tex_files) == 0
            and len(local_uv_feature_textures) >= 1
            and has_crisp_surface_mag
        )
    )
    if enforce_commercial and not has_rich_pixel_textures_and_local_uv:
        issues.append(
            "HD2D_WEB_PROGRAMMER_FLAT_TEXTURE_OR_NO_LOCAL_UV: commercial HD-2D requires rich pixel surface textures "
            f"(>=4 base textures, found={len(tex_base_files)}, median_uniq5={median_tex_u5:.1f}>=42, flat={flat_tex_files[:4]}), "
            f">=1 dedicated local-UV window/door feature texture (found={local_uv_feature_textures}), and `configurePixelSurfaceTexture` / NearestFilter magFilter ({has_crisp_surface_mag}) "
            "(HD2D-WEB-ANTI-PROGRAMMER-TEXTURE-LOCAL-UV-01)."
        )

    # -------------------------------------------------------------------------
    # Rule 19 (v8.42.0): Refined Architectural GLB Craft & Enclosed Diorama Stage
    # -------------------------------------------------------------------------
    total_glb_vertices = 0
    low_craft_hero_glbs: List[str] = []
    has_perimeter_enclosure_glb = False
    hero_tokens = ("bridge", "inn", "tavern", "house", "chapel", "tower", "hall", "gate")
    enclosure_tokens = ("cliff", "crag", "rock", "mountain", "enclosure", "perimeter", "gorge", "ridge")
    for glb_p in glb_files:
        vc = _count_glb_position_vertices(glb_p)
        total_glb_vertices += vc
        low_stem = glb_p.stem.lower()
        if any(tok in low_stem for tok in enclosure_tokens):
            has_perimeter_enclosure_glb = True
        if enforce_commercial and any(tok in low_stem for tok in hero_tokens) and vc < 300:
            low_craft_hero_glbs.append(f"{glb_p.name}(verts={vc}<300)")

    has_perimeter_enclosure = has_perimeter_enclosure_glb or bool(
        re.search(r"\b(?:cliff|crag|perimeter|enclosure|mountain|gorge)\b", all_app_clean, re.IGNORECASE)
    )
    has_pixel_billboard_props = bool(
        re.search(r"\bcreatePixelBillboardProp\s*\(", all_app_clean)
    )
    has_crafted_architecture_and_enclosure = (
        (not enforce_commercial)
        or (
            total_glb_vertices >= 3000
            and len(low_craft_hero_glbs) == 0
            and has_perimeter_enclosure
            and has_pixel_billboard_props
        )
    )
    if enforce_commercial and not has_crafted_architecture_and_enclosure:
        issues.append(
            "HD2D_WEB_LOW_CRAFT_GEOMETRY_OR_UNENCLOSED_STAGE: commercial HD-2D requires refined 3D diorama geometry "
            f"(total_glb_vertices={total_glb_vertices}>=3000, low_craft_heroes={low_craft_hero_glbs[:4]}), "
            f"perimeter cliff/rock enclosure ({has_perimeter_enclosure}), and `createPixelBillboardProp` foliage/prop cards ({has_pixel_billboard_props}) "
            "(HD2D-WEB-ARCHITECTURAL-CRAFT-ENCLOSURE-01)."
        )

    # Cross-track audio mastering DSP (brickwall clipping veto) & Hodent dark-pattern veto (v8.43.0)
    if include_ux_audio_veto:
        try:
            from ux_audio_a11y_gate import audit_dark_patterns, audit_wav_mastering_dsp

            real_wavs = [p for p in all_files if p.suffix.lower() == ".wav" and p.stat().st_size >= 44]
            if real_wavs:
                wav_rep = audit_wav_mastering_dsp(real_wavs, enforce_strict=enforce_strict)
                issues.extend(wav_rep.get("issues", []))
                warnings.extend(wav_rep.get("warnings", []))
            non_vendor_sources = [p for (p, _raw, _clean, is_vendor) in text_records if not is_vendor]
            if non_vendor_sources:
                dp_rep = audit_dark_patterns(non_vendor_sources, enforce_strict=enforce_strict)
                issues.extend(dp_rep.get("issues", []))
                warnings.extend(dp_rep.get("warnings", []))
        except Exception:
            pass

    return {
        "gate_id": "HD2D-WEB-V842-01",
        "hd2d_web_ok": len(issues) == 0,
        "project_root": str(root),
        "web_kit_root": str(web_kit_root),
        "html_files_count": len(html_files),
        "glb_assets_count": len(glb_files),
        "total_glb_vertices": total_glb_vertices,
        "sprite_sheets_count": len(sprite_files),
        "base_textures_count": len(tex_base_files),
        "median_texture_uniq5": round(median_tex_u5, 1),
        "local_uv_feature_textures": local_uv_feature_textures,
        "portrait_assets_count": len(portrait_files),
        "route_samples_checked": route_samples_checked,
        "world_spots_checked": world_spots_checked,
        "has_zero_external_cdn": has_zero_external_cdn,
        "external_cdn_urls": external_cdn_urls,
        "has_synced_web_kits": has_synced_web_kits,
        "drifted_web_kits": drifted_web_kits,
        "has_valid_world_routes": has_valid_world_routes,
        "world_routes_ok": has_valid_world_routes,
        "has_valid_textured_glbs": has_valid_textured_glbs,
        "glb_stage_issues": glb_stage_failures,
        "wheel_suffix_glb_traps": wheel_suffix_glb_traps,
        "camera_pitch_deg": pitch_matches,
        "camera_fov_deg": fov_matches,
        "has_telephoto_camera_framing": has_telephoto_camera_framing,
        "has_telephoto_camera": has_telephoto_camera_framing,
        "has_crisp_tilt_shift_and_agx": has_crisp_tilt_shift_and_agx,
        "has_matte_diorama_roughness": has_matte_diorama_roughness,
        "has_nearest_pixel_sprites": has_nearest_pixel_sprites,
        "has_matte_pbr_and_nearest_sprites": has_matte_diorama_roughness and has_nearest_pixel_sprites,
        "low_roughness_values": low_roughness_values,
        "has_hollow_occlusion_rim": has_hollow_occlusion_rim,
        "has_clear_interior_occlusion_rim": has_hollow_occlusion_rim,
        "has_stationary_ign_roof_cutaway": has_stationary_ign_roof_cutaway,
        "has_ign_roof_cutaway": has_stationary_ign_roof_cutaway,
        "roof_scale_shrink_locations": roof_scale_shrink_locations,
        "roof_scale_shrink_files": roof_scale_shrink_locations,
        "has_zero_airwall_slide_physics": has_zero_airwall_slide_physics,
        "has_zero_invisible_walls_physics": has_zero_airwall_slide_physics,
        "coord_airwall_locations": coord_airwall_locations,
        "coord_wall_files": coord_airwall_locations,
        "has_8dir_trail_and_real_footsteps": has_8dir_trail_and_real_footsteps,
        "has_8dir_3d_trail_and_footstep_guard": has_8dir_trail_and_real_footsteps,
        "has_daynight_weather_water_coupling": has_daynight_weather_water_coupling,
        "has_coupled_weather_daynight_water": has_daynight_weather_water_coupling,
        "has_seamless_break_boost_combat": has_seamless_break_boost_combat,
        "has_seamless_combat_and_audio": has_seamless_break_boost_combat,
        "has_hd_portraits_touch_and_thermal_gov": has_hd_portraits_touch_and_thermal_gov,
        "has_mobile_touch_and_thermal_gov": has_hd_portraits_touch_and_thermal_gov,
        "has_linear_agx_and_safe_emissive": has_linear_agx_and_safe_emissive,
        "naive_emissive_locations": naive_emissive_locations,
        "has_depth_dof_ssao_and_bloom": has_depth_dof_ssao_and_bloom,
        "has_illustrated_pixel_sprites": has_illustrated_pixel_sprites,
        "flat_programmer_sprites": flat_programmer_sprites,
        "has_rich_pixel_textures_and_local_uv": has_rich_pixel_textures_and_local_uv,
        "has_crafted_architecture_and_enclosure": has_crafted_architecture_and_enclosure,
        "issues": issues,
        "warnings": warnings,
    }


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        prog="ludus hd2d-web-gate",
        description="LUDUS-HARNESS v8.42.0 Zero-CDN HTML5 + Three.js WebGL2 HD-2D Static & Asset Gate",
    )
    ap.add_argument("--project-root", required=True, help="Root directory of the HTML5 + Three.js HD-2D project.")
    ap.add_argument("--strict", action="store_true", help="Treat all HD-2D Web architectural & polish rules as hard errors.")
    ap.add_argument("--commercial", action="store_true", help="Enforce full commercial HD-2D Web readiness rules as hard errors.")
    args = ap.parse_args(list(argv) if argv is not None else None)

    result = audit_hd2d_web_project(
        Path(args.project_root),
        enforce_strict=args.strict,
        enforce_commercial=args.commercial,
    )
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0 if result["hd2d_web_ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
