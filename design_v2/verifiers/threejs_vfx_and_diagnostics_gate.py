#!/usr/bin/env python3
"""
LUDUS-HARNESS v8.43.0 — Universal Three.js AAA VFX, Deterministic Test Hooks, Live Diagnostics &
3D Limb-Chain Integrity Gate (`design_v2/verifiers/threejs_vfx_and_diagnostics_gate.py`,
Gate ID: `THREE-VFX-DIAG-V843-01`)

100% game-agnostic, genre-agnostic verifier adhering strictly to AGENTS.md Iron Laws:
  1. `audit_threejs_vfx_and_hooks_static`:
     - Audits `__THREE_GAME_TEST_HOOKS__` (`setSeed`, `setState`, `setPausedForScreenshot`) and
       `__THREE_GAME_DIAGNOSTICS__` (`frame`, `drawCalls`, `triangles`, `frameTimeMs`).
     - Audits NaN-safe GLSL shader math (`pow(max(0.0001, ...))` / `safePow`), catches non-deterministic
       `Math.random()` inside scrubbable `evaluateAt(...)` evaluators, catches low-threshold bloom
       washout (`threshold < 0.85`), and checks `dispose()` + `prefers-reduced-motion` / `setReducedMotion`.
     - Audits UI 7-state coverage (`gameplay`, `pause`, `settings`, `fail/retry`, `win/milestone`,
       `loading`, `touch controls`).
  2. `audit_peak_vfx_combat_budget`:
     - Enforces Law 6 Peak Combat VFX Budgets (`drawCalls <= 45` desktop / `<= 20` mobile,
       procedural VFX textures `<= 384px` / `<= 256px`, pooled `PointLight`s `<= 3` / `<= 1`,
       fullscreen overdraw `<= 3` / `<= 2`, dormant `ImpactPostPass` fast-path when idle).
  3. `audit_glb_limb_chain_and_clip_scale`:
     - Validates binary `.glb` humanoid limb bone chain depth (`>= 3` bones per arm/leg chain;
       blocks 1-bone warped legs) and rejects destructive animation scale tracks or bone-stretching
       non-root limb translation tracks.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import struct
import sys
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Set, Tuple

GATE_ID = "THREE-VFX-DIAG-V843-01"

EXCLUDED_DIRS = frozenset({"node_modules", "dist", "build", ".git", "__pycache__", "vendor", ".godot"})
SOURCE_EXTS = frozenset({".js", ".mjs", ".cjs", ".ts", ".tsx", ".jsx", ".html", ".htm"})

PEAK_BUDGETS: Dict[str, Dict[str, Any]] = {
    "desktop": {
        "max_draw_calls": 45,
        "max_procedural_texture_px": 384,
        "max_active_point_lights": 3,
        "max_fullscreen_overdraw_passes": 3,
    },
    "mobile": {
        "max_draw_calls": 20,
        "max_procedural_texture_px": 256,
        "max_active_point_lights": 1,
        "max_fullscreen_overdraw_passes": 2,
    },
}

_GLB_MAGIC = 0x46546C67
_GLB_JSON = 0x4E4F534A
_GLB_BIN = 0x004E4942

_ARM_KEYWORDS = ("shoulder", "clavicle", "upperarm", "arm", "forearm", "lowerarm", "elbow", "wrist", "hand")
_LEG_KEYWORDS = ("thigh", "upperleg", "hip_l", "hip_r", "leg", "shin", "calf", "lowerleg", "knee", "ankle", "foot", "toe")

_JS_BLOCK_COMMENT_RE = re.compile(r"/\*[\s\S]*?\*/")
_HTML_COMMENT_RE = re.compile(r"<!--[\s\S]*?-->")
_JS_LINE_COMMENT_RE = re.compile(r"(?<![:\w])//[^\n]*")


def _strip_comments(text: str) -> str:
    out = _HTML_COMMENT_RE.sub(" ", text)
    out = _JS_BLOCK_COMMENT_RE.sub(" ", out)
    out = _JS_LINE_COMMENT_RE.sub("", out)
    return out


def _iter_source_files(project_root: Path) -> Iterable[Path]:
    for p in sorted(project_root.rglob("*")):
        if not p.is_file():
            continue
        rel_parts = p.relative_to(project_root).parts
        if any(part in EXCLUDED_DIRS for part in rel_parts):
            continue
        if p.name.lower().endswith(".d.ts"):
            continue
        if p.suffix.lower() in SOURCE_EXTS:
            yield p


def _find_unsafe_glsl_pow_calls(clean_corpus: str) -> List[str]:
    """
    Detect raw GLSL `pow(base, exp)` calls inside shader source blocks where `base` is not
    wrapped in `max(`, `clamp(`, `abs(`, or a positive numeric literal (NaN black-box bloom risk).
    """
    hits: List[str] = []
    glsl_markers = ("gl_Position", "gl_FragColor", "varying ", "sampler2D", "FragColor")
    if not any(tok in clean_corpus for tok in glsl_markers):
        return hits

    for m in re.finditer(r"(?<![A-Za-z0-9_])pow\s*\(\s*([^,()]+(?:\([^()]*\))?)\s*,", clean_corpus):
        arg0 = m.group(1).strip()
        if re.match(r"^(?:max|clamp|abs|safePow|vec[234]\s*\(\s*(?:0\.\d+|[1-9]))\b", arg0):
            continue
        if re.match(r"^(?:0\.\d*[1-9]\d*|[1-9]\d*(?:\.\d+)?)$", arg0):
            continue
        hits.append(f"pow({arg0}, ...)")
    return hits


def _find_math_random_inside_evaluate_at(clean_corpus: str) -> bool:
    for m in re.finditer(r"\bevaluateAt\s*(?::\s*function\s*)?\([^)]*\)\s*\{([\s\S]{0,1600}?)\}", clean_corpus):
        if "Math.random(" in m.group(1):
            return True
    return False


def audit_threejs_vfx_and_hooks_static(
    project_root: Path | str,
    *,
    enforce_strict: bool = False,
    enforce_hooks_and_ui: bool = False,
) -> Dict[str, Any]:
    root = Path(project_root).resolve()
    issues: List[str] = []
    warnings: List[str] = []

    chunks: List[str] = []
    file_count = 0
    for sf in _iter_source_files(root):
        file_count += 1
        try:
            raw = sf.read_text(encoding="utf-8", errors="ignore")
        except Exception:
            continue
        chunks.append(_strip_comments(raw))

    corpus = "\n".join(chunks)

    has_test_hooks = bool(
        re.search(r"__THREE_GAME_TEST_HOOKS__|installThreeGameTestHooks", corpus)
        and (
            re.search(r"installThreeGameTestHooks", corpus)
            or (
                re.search(r"\bsetSeed\b", corpus)
                and re.search(r"\bsetState\b", corpus)
                and re.search(r"\bsetPausedForScreenshot\b", corpus)
            )
        )
    )
    has_diagnostics = bool(
        re.search(r"__THREE_GAME_DIAGNOSTICS__|createThreeGameDiagnostics", corpus)
    )

    unsafe_pow_hits = _find_unsafe_glsl_pow_calls(corpus)
    random_in_eval = _find_math_random_inside_evaluate_at(corpus)

    # Check bloom threshold washout (`UnrealBloomPass(..., strength, radius, threshold < 0.85)`)
    low_bloom_thresholds: List[float] = []
    for m_bl in re.finditer(
        r"UnrealBloomPass\s*\([^,]+,\s*(\d+(?:\.\d+)?)\s*,\s*(\d+(?:\.\d+)?)\s*,\s*(\d+(?:\.\d+)?)\s*\)",
        corpus,
    ):
        th_val = float(m_bl.group(3))
        if th_val < 0.85:
            low_bloom_thresholds.append(th_val)
    for m_th in re.finditer(r"bloomThreshold\s*[:=]\s*(\d+(?:\.\d+)?)", corpus):
        th_val = float(m_th.group(1))
        if th_val < 0.85:
            low_bloom_thresholds.append(th_val)

    has_two_pass_depth = bool(
        re.search(r"\b(?:createTwoPassVfxStage|uHasDepth|u_depthTex|DepthTexture)\b", corpus)
    )
    has_reduced_motion = bool(
        re.search(r"\b(?:setReducedMotion|prefers-reduced-motion|prefersReducedMotion)\b", corpus)
    )
    has_dispose_hygiene = bool(re.search(r"\.dispose\s*\(", corpus))

    ui_state_checks = {
        "gameplay": bool(re.search(r"\b(?:gameplay|playing|active_play)\b", corpus, re.IGNORECASE)),
        "pause": bool(re.search(r"\b(?:pause|paused)\b", corpus, re.IGNORECASE)),
        "settings": bool(re.search(r"\b(?:settings|options|audioSettings)\b", corpus, re.IGNORECASE)),
        "fail_retry": bool(re.search(r"\b(?:fail_retry|game_over|gameover|retry|defeat)\b", corpus, re.IGNORECASE)),
        "win_milestone": bool(re.search(r"\b(?:win_milestone|victory|stage_clear|milestone)\b", corpus, re.IGNORECASE)),
        "loading": bool(re.search(r"\b(?:loading|preload)\b", corpus, re.IGNORECASE)),
        "touch_controls": bool(re.search(r"\b(?:touch_controls|dpad|joystick|touchstart|pointerdown)\b", corpus, re.IGNORECASE)),
    }
    missing_ui_states = [k for k, ok in ui_state_checks.items() if not ok]

    # Always-hard mathematical correctness errors
    if random_in_eval:
        issues.append(
            "VFX_NON_DETERMINISTIC_MATH_RANDOM_IN_EVALUATE_AT: `evaluateAt(t)` must be a pure deterministic "
            "function of `t` + seeded RNG (`createSeededRng`); never call `Math.random()` inside `evaluateAt`."
        )
    if unsafe_pow_hits:
        msg = (
            "VFX_GLSL_UNSAFE_POW_NAN_RISK: unguarded GLSL `pow(x, p)` detected ("
            + ", ".join(unsafe_pow_hits[:4])
            + "); wrap base in `max(0.0001, x)` / `safePow` to prevent `HalfFloatType` bloom NaN black-out."
        )
        (issues if enforce_strict else warnings).append(msg)
    if low_bloom_thresholds:
        msg = (
            f"VFX_BLOOM_THRESHOLD_WASHOUT: bloom threshold {low_bloom_thresholds[:4]} < 0.85 washes out "
            "midtones; author 3-value shape first and keep selective HDR bloom threshold >= 1.05 (or >= 0.85)."
        )
        (issues if enforce_strict else warnings).append(msg)

    hook_bucket = issues if enforce_hooks_and_ui else warnings
    if not has_test_hooks:
        hook_bucket.append(
            "MISSING_THREE_GAME_TEST_HOOKS: wire `window.__THREE_GAME_TEST_HOOKS__` (`setSeed`, `setState`, "
            "`setPausedForScreenshot`) via `LudusThreeVfxAndTestHooksKit.installThreeGameTestHooks`."
        )
    if not has_diagnostics:
        hook_bucket.append(
            "MISSING_THREE_GAME_DIAGNOSTICS: expose `window.__THREE_GAME_DIAGNOSTICS__` (`frame`, `drawCalls`, "
            "`triangles`, `frameTimeMs`) via `LudusThreeVfxAndTestHooksKit.createThreeGameDiagnostics`."
        )
    if missing_ui_states:
        hook_bucket.append(
            f"INCOMPLETE_7_UI_STATES: missing UI states {missing_ui_states}; cover gameplay, pause, settings, "
            "fail/retry, win/milestone, loading, and touch controls."
        )
    if not has_reduced_motion:
        (issues if enforce_strict else warnings).append(
            "VFX_MISSING_REDUCED_MOTION: support `setReducedMotion(on)` / `prefers-reduced-motion`."
        )
    if corpus.strip() and not has_dispose_hygiene:
        warnings.append("VFX_MISSING_DISPOSE_HYGIENE: call `.dispose()` on transient Three.js geometries/materials/RTs.")

    return {
        "passed": len(issues) == 0,
        "source_files_scanned": file_count,
        "has_test_hooks": has_test_hooks,
        "has_diagnostics": has_diagnostics,
        "has_two_pass_depth": has_two_pass_depth,
        "has_reduced_motion": has_reduced_motion,
        "has_dispose_hygiene": has_dispose_hygiene,
        "unsafe_glsl_pow_hits": unsafe_pow_hits,
        "random_in_evaluate_at": random_in_eval,
        "low_bloom_thresholds": low_bloom_thresholds,
        "ui_states_covered": ui_state_checks,
        "missing_ui_states": missing_ui_states,
        "issues": issues,
        "warnings": warnings,
    }


def audit_peak_vfx_combat_budget(
    telemetry: Mapping[str, Any],
    *,
    platform: str = "desktop",
) -> Dict[str, Any]:
    plat = "mobile" if str(platform).lower() == "mobile" else "desktop"
    limits = PEAK_BUDGETS[plat]
    violations: List[str] = []

    draw_calls = int(telemetry.get("drawCalls", telemetry.get("main_pass_draw_calls", 0)) or 0)
    max_tex_px = int(telemetry.get("maxProceduralTexturePx", 0) or 0)
    active_lights = int(telemetry.get("activePointLights", 0) or 0)
    overdraw = int(telemetry.get("fullscreenOverdrawPasses", 1) or 1)
    dormant_ok = bool(telemetry.get("impactPostDormantWhenIdle", True))

    if draw_calls > limits["max_draw_calls"]:
        violations.append(
            f"VFX_PEAK_DRAW_CALLS_EXCEEDED:{plat}:drawCalls={draw_calls} > {limits['max_draw_calls']}"
        )
    if max_tex_px > limits["max_procedural_texture_px"]:
        violations.append(
            f"VFX_PROCEDURAL_TEX_TOO_LARGE:{plat}:maxProceduralTexturePx={max_tex_px} > {limits['max_procedural_texture_px']}"
        )
    if active_lights > limits["max_active_point_lights"]:
        violations.append(
            f"VFX_POINT_LIGHT_BUDGET_EXCEEDED:{plat}:activePointLights={active_lights} > {limits['max_active_point_lights']}"
        )
    if overdraw > limits["max_fullscreen_overdraw_passes"]:
        violations.append(
            f"VFX_FULLSCREEN_OVERDRAW_EXCEEDED:{plat}:fullscreenOverdrawPasses={overdraw} > {limits['max_fullscreen_overdraw_passes']}"
        )
    if not dormant_ok:
        violations.append("VFX_IMPACT_POST_NOT_DORMANT_WHEN_IDLE:ImpactPostPass must bypass shader work when intensity<=0.001")

    return {
        "passed": len(violations) == 0,
        "platform": plat,
        "limits": limits,
        "observed": {
            "drawCalls": draw_calls,
            "maxProceduralTexturePx": max_tex_px,
            "activePointLights": active_lights,
            "fullscreenOverdrawPasses": overdraw,
            "impactPostDormantWhenIdle": dormant_ok,
        },
        "violations": violations,
    }


def _read_glb(glb_path: Path) -> Tuple[Dict[str, Any], bytes]:
    raw = glb_path.read_bytes()
    if len(raw) < 20:
        raise ValueError(f"GLB too short ({len(raw)} bytes)")
    magic, version, total_len = struct.unpack_from("<III", raw, 0)
    if magic != _GLB_MAGIC or version != 2:
        raise ValueError("Invalid glTF 2.0 binary header")
    offset = 12
    doc: Optional[Dict[str, Any]] = None
    bin_blob = b""
    while offset + 8 <= min(total_len, len(raw)):
        clen, ctype = struct.unpack_from("<II", raw, offset)
        offset += 8
        cdata = raw[offset : offset + clen]
        offset += clen
        if ctype == _GLB_JSON:
            doc = json.loads(cdata.decode("utf-8").rstrip("\x00 "))
        elif ctype == _GLB_BIN:
            bin_blob = cdata
    if doc is None:
        raise ValueError("Missing GLB JSON chunk")
    return doc, bin_blob


def _read_vec3_accessor(doc: Dict[str, Any], bin_blob: bytes, acc_idx: int) -> List[Tuple[float, float, float]]:
    acc = doc["accessors"][acc_idx]
    if int(acc.get("componentType", 0)) != 5126 or acc.get("type") != "VEC3":
        return []
    bv = doc["bufferViews"][acc["bufferView"]]
    start = int(bv.get("byteOffset", 0)) + int(acc.get("byteOffset", 0))
    stride = int(bv.get("byteStride") or 12)
    count = int(acc.get("count", 0))
    out: List[Tuple[float, float, float]] = []
    for i in range(count):
        pos = start + i * stride
        if pos + 12 <= len(bin_blob):
            out.append(struct.unpack_from("<fff", bin_blob, pos))
    return out


def _matches_any_token(name_low: str, tokens: Sequence[str]) -> bool:
    return any(tok in name_low for tok in tokens)


def audit_glb_limb_chain_and_clip_scale(glb_path: Path | str) -> Dict[str, Any]:
    """
    `threejs-3d-generator` rig & clip integrity verifier:
      1. If the `.glb` contains a humanoid skin (bones matching arm/leg keywords), verifies
         that arm and leg hierarchies have chain depth `>= 3` (e.g. thigh -> shin -> foot),
         catching 1-bone warped legs (`GLB_SHALLOW_LIMB_CHAIN`).
      2. Checks all animation channels on skin joints for:
         - Destructive bone scale (`< 0.25` or `> 3.5` -> `GLB_DESTRUCTIVE_BONE_SCALE_TRACK`)
         - Bone-stretching translation on non-root child limb joints (`> 2.2x` rest bone offset
           -> `GLB_LIMB_STRETCH_TRANSLATION_TRACK`).
    """
    p = Path(glb_path)
    if not p.is_file():
        return {"file": str(p), "passed": False, "violations": [f"GLB_NOT_FOUND:{p.name}"]}

    try:
        doc, bin_blob = _read_glb(p)
    except Exception as exc:
        return {"file": p.name, "passed": False, "violations": [f"GLB_PARSE_ERROR:{exc}"]}

    skins = doc.get("skins") or []
    if not skins:
        return {"file": p.name, "passed": True, "skinned": False, "violations": []}

    nodes = doc.get("nodes") or []
    parent_of: Dict[int, int] = {}
    for idx, nd in enumerate(nodes):
        for ch in nd.get("children") or []:
            parent_of[int(ch)] = idx

    joint_set: Set[int] = set()
    for sk in skins:
        for j in sk.get("joints") or []:
            joint_set.add(int(j))

    root_joints = {j for j in joint_set if parent_of.get(j) not in joint_set}

    def _limb_chain_len(node_idx: int, tokens: Sequence[str]) -> int:
        depth = 0
        cur: Optional[int] = node_idx
        visited: Set[int] = set()
        while cur is not None and cur in joint_set and cur not in visited:
            visited.add(cur)
            nm = str((nodes[cur] or {}).get("name") or "").lower()
            if _matches_any_token(nm, tokens):
                depth += 1
            cur = parent_of.get(cur)
        return depth

    arm_joints = [j for j in joint_set if _matches_any_token(str((nodes[j] or {}).get("name") or "").lower(), _ARM_KEYWORDS)]
    leg_joints = [j for j in joint_set if _matches_any_token(str((nodes[j] or {}).get("name") or "").lower(), _LEG_KEYWORDS)]

    max_arm_chain = max((_limb_chain_len(j, _ARM_KEYWORDS) for j in arm_joints), default=0)
    max_leg_chain = max((_limb_chain_len(j, _LEG_KEYWORDS) for j in leg_joints), default=0)

    violations: List[str] = []
    if leg_joints and max_leg_chain < 3:
        violations.append(f"GLB_SHALLOW_LIMB_CHAIN:leg_chain_depth={max_leg_chain}<3 (1-2 bone warped leg rig)")
    if arm_joints and max_arm_chain < 3:
        violations.append(f"GLB_SHALLOW_LIMB_CHAIN:arm_chain_depth={max_arm_chain}<3 (shallow arm chain)")

    destructive_scales: List[str] = []
    stretched_limbs: List[str] = []
    for anim in doc.get("animations") or []:
        aname = str(anim.get("name") or "clip")
        samplers = anim.get("samplers") or []
        for ch in anim.get("channels") or []:
            tgt = ch.get("target") or {}
            node_idx = tgt.get("node")
            path_prop = tgt.get("path")
            if not isinstance(node_idx, int) or node_idx not in joint_set:
                continue
            samp_idx = ch.get("sampler")
            if not isinstance(samp_idx, int) or not (0 <= samp_idx < len(samplers)):
                continue
            out_acc = samplers[samp_idx].get("output")
            if not isinstance(out_acc, int):
                continue
            vecs = _read_vec3_accessor(doc, bin_blob, out_acc)
            if not vecs:
                continue
            bname = str((nodes[node_idx] or {}).get("name") or f"node_{node_idx}")

            if path_prop == "scale":
                for sx, sy, sz in vecs:
                    if (
                        not (math.isfinite(sx) and math.isfinite(sy) and math.isfinite(sz))
                        or min(sx, sy, sz) < 0.25
                        or max(sx, sy, sz) > 3.5
                    ):
                        destructive_scales.append(f"{aname}:{bname}")
                        break
            elif path_prop == "translation" and node_idx not in root_joints:
                rest_t = (nodes[node_idx] or {}).get("translation") or [0.0, 0.0, 0.0]
                rest_len = math.sqrt(sum(float(c) * float(c) for c in rest_t))
                if rest_len > 0.04:
                    max_len = max(math.sqrt(vx * vx + vy * vy + vz * vz) for vx, vy, vz in vecs)
                    if max_len > rest_len * 2.25:
                        stretched_limbs.append(f"{aname}:{bname}({max_len:.2f}m>{rest_len * 2.25:.2f}m)")

    if destructive_scales:
        violations.append("GLB_DESTRUCTIVE_BONE_SCALE_TRACK:" + ",".join(destructive_scales[:4]))
    if stretched_limbs:
        violations.append("GLB_LIMB_STRETCH_TRANSLATION_TRACK:" + ",".join(stretched_limbs[:4]))

    return {
        "file": p.name,
        "passed": len(violations) == 0,
        "skinned": True,
        "joints_count": len(joint_set),
        "max_arm_chain_depth": max_arm_chain,
        "max_leg_chain_depth": max_leg_chain,
        "violations": violations,
    }


def evaluate_threejs_vfx_and_diagnostics(
    project_root: Path | str,
    *,
    telemetry_path: Optional[Path | str] = None,
    platform: str = "desktop",
    enforce_strict: bool = False,
    enforce_hooks_and_ui: bool = False,
    max_glbs: int = 12,
) -> Dict[str, Any]:
    root = Path(project_root).resolve()
    static_res = audit_threejs_vfx_and_hooks_static(
        root,
        enforce_strict=enforce_strict,
        enforce_hooks_and_ui=enforce_hooks_and_ui,
    )
    issues = list(static_res["issues"])
    warnings = list(static_res["warnings"])

    budget_res: Optional[Dict[str, Any]] = None
    if telemetry_path:
        tel_obj = json.loads(Path(telemetry_path).read_text(encoding="utf-8"))
        budget_res = audit_peak_vfx_combat_budget(tel_obj, platform=platform)
        issues.extend(budget_res["violations"])

    glb_candidates: List[Path] = []
    for p in sorted(root.rglob("*.glb")):
        if any(part in EXCLUDED_DIRS for part in p.relative_to(root).parts):
            continue
        glb_candidates.append(p)

    glb_reports: List[Dict[str, Any]] = []
    for gp in glb_candidates[: max(1, int(max_glbs))]:
        rep = audit_glb_limb_chain_and_clip_scale(gp)
        glb_reports.append(rep)
        if not rep["passed"]:
            for v in rep["violations"]:
                issues.append(f"{gp.name}:{v}")

    return {
        "gate": GATE_ID,
        "project_root": str(root),
        "passed": len(issues) == 0,
        "static": static_res,
        "peak_budget": budget_res,
        "skinned_glbs": glb_reports,
        "issues": issues,
        "warnings": warnings,
    }


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        prog="ludus three-vfx-gate",
        description="LUDUS-HARNESS v8.43 Three.js AAA VFX, Test Hooks, Diagnostics & GLB Limb-Chain Gate",
    )
    ap.add_argument("--project-root", required=True, help="Target Three.js game project root")
    ap.add_argument("--telemetry", default="", help="Optional peak combat VFX telemetry JSON")
    ap.add_argument("--platform", default="desktop", choices=("desktop", "mobile"))
    ap.add_argument("--strict", action="store_true", help="Treat shader/bloom/reduced-motion warnings as errors")
    ap.add_argument("--require-hooks-and-ui", action="store_true", help="Require __THREE_GAME_TEST_HOOKS__, __THREE_GAME_DIAGNOSTICS__, and all 7 UI states")
    args = ap.parse_args(list(argv) if argv is not None else None)

    res = evaluate_threejs_vfx_and_diagnostics(
        args.project_root,
        telemetry_path=args.telemetry or None,
        platform=args.platform,
        enforce_strict=args.strict,
        enforce_hooks_and_ui=args.require_hooks_and_ui,
    )
    print(json.dumps(res, indent=2, ensure_ascii=False))
    return 0 if res["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
