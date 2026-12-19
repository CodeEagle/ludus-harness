"""Hardened `agy` CLI VLM blind taste critic, stream-json parser, JSON extractor, and local CV taste rubric."""

from __future__ import annotations

import json
import math
import shlex
import shutil
import subprocess
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

from .constants_and_color import (
    Q_ALIGN_GRADE_TO_SCORE,
    TRANSIENT_AGY_CLI_ERROR_RE,
    VLM_CRITIC_PROMPT_TEMPLATE,
    VLM_RUBRIC_DIMENSIONS,
    VLM_RUBRIC_WEIGHTS,
    VLM_TASTE_JSON_SCHEMA_STR,
)


def run_agy_cli_with_retry(
    cmd: Sequence[str],
    timeout_sec: int = 120,
    max_attempts: int = 4,
    base_backoff_sec: float = 2.0,
    stdin_text: Optional[str] = None,
    cwd: Optional[str] = None,
) -> subprocess.CompletedProcess:
    """
    Execute an `agy` CLI command with exponential backoff retry ONLY when `rc != 0` or the HEAD
    (`[:400]`) of stderr/stdout matches transient CLI eligibility/EOF/quota errors (never falsely
    triggered by report prose quoting those error strings inside a successful response).
    """
    last_proc: Optional[subprocess.CompletedProcess] = None
    for attempt in range(1, max(1, max_attempts) + 1):
        proc = subprocess.run(
            list(cmd),
            input=stdin_text,
            cwd=cwd,
            capture_output=True,
            text=True,
            timeout=timeout_sec,
        )
        last_proc = proc
        head_err = (proc.stderr or "")[:400]
        head_out = (proc.stdout or "")[:400]
        is_transient = bool(
            TRANSIENT_AGY_CLI_ERROR_RE.search(head_err)
            or (proc.returncode != 0 and TRANSIENT_AGY_CLI_ERROR_RE.search(head_out))
        )
        if proc.returncode == 0 and not is_transient:
            return proc
        if attempt < max_attempts and (is_transient or proc.returncode in (124, 137)):
            time.sleep(base_backoff_sec * (2 ** (attempt - 1)))
            continue
        return proc
    assert last_proc is not None
    return last_proc


def build_agy_vlm_critic_command(
    agy_bin: str,
    model: str,
    valid_shots: Sequence[Path],
    prompt: str,
    extra_dirs: Sequence[Path] = (),
    json_schema: str = VLM_TASTE_JSON_SCHEMA_STR,
) -> List[str]:
    """
    Build a valid `agy` CLI command where ALL session options precede `"--print", prompt`
    (fixing Carbon Audit P0-01 & P0-02).
    """
    dirs_to_add = sorted({str(p.parent.resolve()) for p in valid_shots} | {str(d.resolve()) for d in extra_dirs if d and d.exists()})
    cmd: List[str] = [str(agy_bin), "--model", str(model)]
    for d in dirs_to_add:
        cmd.extend(["--add-dir", d])
    cmd.extend([
        "--dangerously-skip-permissions",
        "--disable-slash-commands",
        "--output-format",
        "stream-json",
        "--json-schema",
        json_schema,
        "--print",
        prompt,
    ])
    return cmd


def _extract_json_object(raw_text: str) -> Optional[Dict[str, Any]]:
    """
    Robust JSON object extractor using `json.JSONDecoder().raw_decode()` scanning all `{` positions.
    Immune to prose containing `{blackbox_01..04}` before the actual Rubric JSON payload (fixes P0-02).
    """
    raw = (raw_text or "").strip()
    if not raw:
        return None
    try:
        parsed = json.loads(raw)
        if isinstance(parsed, dict):
            return parsed
    except Exception:
        pass

    decoder = json.JSONDecoder()
    candidates: List[Dict[str, Any]] = []
    idx = 0
    while idx < len(raw):
        brace_pos = raw.find("{", idx)
        if brace_pos < 0:
            break
        try:
            obj, end_idx = decoder.raw_decode(raw, brace_pos)
            if isinstance(obj, dict):
                candidates.append(obj)
            idx = max(brace_pos + 1, end_idx)
        except Exception:
            idx = brace_pos + 1

    if not candidates:
        return None

    rubric_keys = set(VLM_RUBRIC_DIMENSIONS) | {"overall_score", "localized_defects", "dimension_grades"}
    return max(candidates, key=lambda d: (len(rubric_keys.intersection(d.keys())), len(d.keys())))


def parse_stream_json_vlm_output(
    raw_stdout: str,
    expected_shots: Sequence[Path],
) -> Dict[str, Any]:
    """
    Parse `agy --output-format stream-json` NDJSON event stream, verifying which target PNG
    screenshots were actually opened via `read_file` tool calls, and extracting the final response JSON.
    """
    lines = [ln.strip() for ln in (raw_stdout or "").splitlines() if ln.strip()]
    is_ndjson = False
    events: List[Dict[str, Any]] = []
    for ln in lines:
        if ln.startswith("{") and ln.endswith("}"):
            try:
                obj = json.loads(ln)
                if isinstance(obj, dict):
                    events.append(obj)
            except Exception:
                pass

    if len(events) >= 2 or (
        len(events) == 1
        and any(k in events[0] for k in ("type", "event", "tool_calls", "result", "message", "content"))
        and not any(k in events[0] for k in VLM_RUBRIC_DIMENSIONS)
    ):
        is_ndjson = True

    read_paths: set[str] = set()
    final_text_chunks: List[str] = []
    direct_result_dict: Optional[Dict[str, Any]] = None

    def _collect_read_file_calls(node: Any) -> None:
        if isinstance(node, dict):
            name = str(node.get("name") or node.get("tool") or node.get("tool_name") or "").lower()
            if name in ("read_file", "view_file", "readfile"):
                args = node.get("input") or node.get("arguments") or node.get("args") or node.get("parameters") or {}
                if isinstance(args, str):
                    try:
                        args = json.loads(args)
                    except Exception:
                        args = {"path": args}
                if isinstance(args, dict):
                    for pk in ("Path", "path", "file_path", "filepath", "AbsolutePath"):
                        val = args.get(pk)
                        if isinstance(val, str) and val.strip():
                            read_paths.add(val.strip())
                            try:
                                read_paths.add(str(Path(val.strip()).resolve()))
                            except Exception:
                                pass
            for v in node.values():
                _collect_read_file_calls(v)
        elif isinstance(node, list):
            for item in node:
                _collect_read_file_calls(item)

    if is_ndjson:
        for ev in events:
            _collect_read_file_calls(ev)
            ev_type = str(ev.get("type") or ev.get("event") or "").lower()
            if ev_type in ("result", "final", "turn_complete", "assistant", "message", "text"):
                res_field = ev.get("result") or ev.get("text") or ev.get("content") or ev.get("output")
                if isinstance(res_field, dict) and any(k in res_field for k in VLM_RUBRIC_DIMENSIONS):
                    direct_result_dict = res_field
                elif isinstance(res_field, str) and res_field.strip():
                    final_text_chunks.append(res_field)
                elif isinstance(res_field, list):
                    for part in res_field:
                        if isinstance(part, dict) and isinstance(part.get("text"), str):
                            final_text_chunks.append(part["text"])
            msg = ev.get("message")
            if isinstance(msg, dict):
                mc = msg.get("content")
                if isinstance(mc, str):
                    final_text_chunks.append(mc)
                elif isinstance(mc, list):
                    for part in mc:
                        if isinstance(part, dict) and isinstance(part.get("text"), str):
                            final_text_chunks.append(part["text"])

        parsed = direct_result_dict
        if parsed is None:
            for chunk in reversed(final_text_chunks):
                cand = _extract_json_object(chunk)
                if cand and any(k in cand for k in (*VLM_RUBRIC_DIMENSIONS, "overall_score", "dimension_grades")):
                    parsed = cand
                    break
        if parsed is None:
            parsed = _extract_json_object("\n".join(final_text_chunks))
    else:
        parsed = _extract_json_object(raw_stdout)

    matched_shots: List[str] = []
    missing_shots: List[str] = []
    for sp in expected_shots:
        sp_res = str(sp.resolve())
        sp_name = sp.name
        if sp_res in read_paths or str(sp) in read_paths or any(rp.endswith("/" + sp_name) or rp == sp_name for rp in read_paths):
            matched_shots.append(sp.name)
        else:
            missing_shots.append(sp.name)

    return {
        "is_stream_json": is_ndjson,
        "images_expected": len(expected_shots),
        "images_actually_read": len(matched_shots),
        "matched_shots": matched_shots,
        "missing_shots": missing_shots,
        "parsed_json": parsed,
    }


def _compute_local_cv_taste_rubric(
    art_bible_audit: Dict[str, Any],
    lighting_metrics: Dict[str, Dict[str, Any]],
    palette_shot_metrics: Dict[str, Dict[str, Any]],
    baked_palette_audit: Dict[str, Any],
    pill_shot_metrics: Dict[str, Dict[str, Any]],
    ui_chrome_audit: Optional[Dict[str, Any]],
    source_ui_audit: Dict[str, Any],
    anim_audit: Dict[str, Any],
    canvas_bar_metrics: Dict[str, Dict[str, Any]],
    wallpaper_metrics: Dict[str, Dict[str, Any]],
    foot_ao_metrics: Dict[str, Dict[str, Any]],
    notan_metrics: Dict[str, Dict[str, Any]],
    cv_min_overall: float = 7.5,
) -> Dict[str, Any]:
    """
    Deterministic local CV Taste Score (0-10) weighted toward Game Look-Dev & Cinematography
    (90% Look-Dev, 10% Diegetic UI secondary weight).
    """
    fatal_defects: List[str] = []

    comp = 9.0
    top_wash_shots = [k for k, v in lighting_metrics.items() if v.get("has_top_washout_band")]
    if top_wash_shots:
        comp -= min(3.5, 1.5 + 0.7 * len(top_wash_shots))
        fatal_defects.append(f"top_viewport_white_haze_washout_band:{top_wash_shots}")
    wallpaper_shots = [k for k, v in wallpaper_metrics.items() if v.get("has_wallpaper_tile_repeat")]
    if wallpaper_shots:
        comp -= min(2.5, 1.2 + 0.5 * len(wallpaper_shots))
        fatal_defects.append(f"wallpaper_1d_ground_tile_repeat:{wallpaper_shots}")
    muddy_notan = [k for k, v in notan_metrics.items() if v.get("muddy_midtone_collapse")]
    if muddy_notan:
        comp -= 1.2
    if not art_bible_audit.get("art_bible_ok"):
        comp -= 1.2

    pal = 9.0
    mud_shots = [k for k, v in palette_shot_metrics.items() if v.get("monochrome_mud_detected")]
    if mud_shots:
        pal -= min(4.5, 2.2 + 0.8 * len(mud_shots))
        fatal_defects.append(f"monochrome_foreground_mud_no_hero_focal_accent:{mud_shots}")
    if baked_palette_audit.get("issues"):
        pal -= min(3.5, 1.8 * len(baked_palette_audit["issues"]))
        fatal_defects.extend(baked_palette_audit["issues"])

    light = 9.0
    glow_shots = [k for k, v in lighting_metrics.items() if v.get("has_cheap_radial_glow_washout")]
    if glow_shots:
        light -= min(4.5, 2.5 + 1.0 * len(glow_shots))
        fatal_defects.append(f"cheap_radial_glow_orb_silhouette_washout:{glow_shots}")
    ao_bad_shots = [k for k, v in foot_ao_metrics.items() if v.get("has_inverted_foot_ao_disc")]
    if ao_bad_shots:
        light -= 1.8
        fatal_defects.append(f"inverted_white_foot_ao_disc:{ao_bad_shots}")

    ui_score = 9.0
    use_shot_pill_fallback = ui_chrome_audit is None
    pill_hud_shots = [k for k, v in pill_shot_metrics.items() if v.get("has_top_saas_hud_pills")] if use_shot_pill_fallback else []
    pill_title_shots = [k for k, v in pill_shot_metrics.items() if v.get("has_title_saas_pill")] if use_shot_pill_fallback else []
    dom_pill_issues = (ui_chrome_audit or {}).get("issues", [])
    src_pill_issues = source_ui_audit.get("issues", [])
    naked_bar_shots = [k for k, v in canvas_bar_metrics.items() if v.get("has_unframed_canvas_hp_bar")]

    if pill_hud_shots or pill_title_shots:
        ui_score -= min(4.0, 2.0 + 0.6 * (len(pill_hud_shots) + len(pill_title_shots)))
        fatal_defects.append(f"saas_web_pill_chrome_detected:hud={pill_hud_shots},title={pill_title_shots}")
    if naked_bar_shots:
        ui_score -= min(3.5, 2.0 + 0.6 * len(naked_bar_shots))
        fatal_defects.append(f"unframed_canvas_solid_boss_hp_bar:{naked_bar_shots}")
    if dom_pill_issues:
        ui_score -= min(3.5, 1.5 * len(dom_pill_issues))
        fatal_defects.extend([f"dom_ui_taste:{x}" for x in dom_pill_issues])
    if src_pill_issues:
        ui_score -= min(2.5, 1.2 * len(src_pill_issues))
        fatal_defects.extend([f"source_ui_taste:{x}" for x in src_pill_issues])

    motion = 9.0
    if anim_audit.get("applicable") and not anim_audit.get("multi_frame_ok"):
        motion -= 3.8
        fatal_defects.extend(anim_audit.get("issues", []))

    polish = 9.0
    if not art_bible_audit.get("present"):
        polish -= 2.5
    elif not art_bible_audit.get("art_bible_ok"):
        polish -= 1.5
    if fatal_defects:
        polish -= min(3.5, 0.8 * len(fatal_defects))

    dims = {
        "composition_hierarchy": round(max(1.0, comp), 2),
        "palette_harmony_and_focal_separation": round(max(1.0, pal), 2),
        "lighting_material_integration": round(max(1.0, light), 2),
        "character_silhouette_and_motion": round(max(1.0, motion), 2),
        "commercial_polish": round(max(1.0, polish), 2),
        "diegetic_ui_craft": round(max(1.0, ui_score), 2),
    }
    overall = round(sum(dims[k] * VLM_RUBRIC_WEIGHTS[k] for k in VLM_RUBRIC_DIMENSIONS), 2)
    return {
        "mode": "local_cv_taste_rubric",
        **dims,
        "rubric_weights": VLM_RUBRIC_WEIGHTS,
        "overall_score": overall,
        "cv_taste_score": overall,
        "fatal_taste_defects": fatal_defects,
        "passed": bool(overall >= cv_min_overall and len(fatal_defects) == 0),
    }


def run_vlm_taste_critic(
    screenshots: List[Path],
    art_bible: Optional[Dict[str, Any]],
    critic_cmd: Optional[str] = None,
    model: str = "gemini-4-carbon-high",
    timeout_sec: int = 120,
    min_overall_score: float = 8.0,
) -> Dict[str, Any]:
    """
    `VLM-TASTE-GATE` (v4.3): Cinema & Game Look-Dev weighted independent multimodal blind critic.
    Enforces 100% `read_file` screenshot coverage in stream-json/agy mode and Python-side
    `fatal`/`major` `localized_defects` hard override.
    """
    valid_shots = [p.resolve() for p in screenshots if p.is_file()][:6]
    if not valid_shots:
        return {
            "invoked": False,
            "passed": False,
            "overall_score": 0.0,
            "fatal_taste_defects": ["vlm_critic_no_screenshots_provided"],
            "error": "no_screenshots_provided",
        }

    bible_summary = json.dumps(art_bible or {}, ensure_ascii=False)[:2200]
    shot_list = "\n".join(f"- {p}" for p in valid_shots)
    prompt = (
        VLM_CRITIC_PROMPT_TEMPLATE
        .replace("__SHOT_LIST__", shot_list)
        .replace("__BIBLE_SUMMARY__", bible_summary)
    )

    using_default_agy = not bool(critic_cmd)
    if critic_cmd:
        cmd = shlex.split(critic_cmd)
        replaced = False
        final_cmd: List[str] = []
        for tok in cmd:
            if "{prompt}" in tok or "{screenshots}" in tok:
                replaced = True
                tok = tok.replace("{prompt}", prompt).replace("{screenshots}", ",".join(str(p) for p in valid_shots))
            final_cmd.append(tok)
        stdin_text = None if replaced else prompt
    else:
        agy_bin = shutil.which("agy") or str(Path.home() / ".local" / "bin" / "agy")
        if not Path(agy_bin).is_file():
            return {
                "invoked": False,
                "passed": False,
                "overall_score": 0.0,
                "fatal_taste_defects": [f"vlm_critic_binary_missing:{agy_bin}"],
                "error": f"agy CLI not found at {agy_bin}",
            }
        final_cmd = build_agy_vlm_critic_command(
            agy_bin=agy_bin,
            model=model,
            valid_shots=valid_shots,
            prompt=prompt,
        )
        stdin_text = None

    try:
        proc = run_agy_cli_with_retry(
            final_cmd,
            timeout_sec=timeout_sec,
            max_attempts=4 if using_default_agy else 1,
            base_backoff_sec=2.0,
            stdin_text=stdin_text,
        )
        stream_info = parse_stream_json_vlm_output(proc.stdout, valid_shots)
        parsed = stream_info["parsed_json"]

        skipped_image_read = bool(
            (using_default_agy or stream_info["is_stream_json"])
            and stream_info["images_actually_read"] < stream_info["images_expected"]
        )

        if not parsed:
            defects = ["vlm_critic_non_json_output"]
            if skipped_image_read:
                defects.insert(0, f"vlm_critic_skipped_image_read:missing={stream_info['missing_shots']}")
            return {
                "invoked": True,
                "model": model,
                "passed": False,
                "overall_score": 0.0,
                "images_actually_read": stream_info["images_actually_read"],
                "images_expected": stream_info["images_expected"],
                "fatal_taste_defects": defects,
                "raw_stdout": (proc.stdout or "")[:500],
                "raw_stderr": (proc.stderr or "")[:300],
            }

        dims: Dict[str, float] = {}
        missing_dims: List[str] = []
        grades = parsed.get("dimension_grades") if isinstance(parsed.get("dimension_grades"), dict) else {}
        for k in VLM_RUBRIC_DIMENSIONS:
            v = parsed.get(k)
            if isinstance(v, (int, float)) and math.isfinite(float(v)):
                dims[k] = round(float(v), 2)
            elif isinstance(grades.get(k), str) and grades[k].lower() in Q_ALIGN_GRADE_TO_SCORE:
                dims[k] = Q_ALIGN_GRADE_TO_SCORE[grades[k].lower()]
            else:
                missing_dims.append(k)

        if dims and not missing_dims:
            weighted_overall = round(sum(dims[k] * VLM_RUBRIC_WEIGHTS[k] for k in VLM_RUBRIC_DIMENSIONS), 2)
            overall_raw = parsed.get("overall_score")
            if isinstance(overall_raw, (int, float)) and math.isfinite(float(overall_raw)):
                overall = round(min(float(overall_raw), weighted_overall + 0.35), 2)
            else:
                overall = weighted_overall
        else:
            overall = 0.0

        defects_raw = parsed.get("fatal_taste_defects")
        fatal_defects = [str(x) for x in defects_raw if str(x).strip()] if isinstance(defects_raw, list) else []

        localized_raw = parsed.get("localized_defects")
        localized_defects = localized_raw if isinstance(localized_raw, list) else []
        severe_localized = [
            d for d in localized_defects
            if isinstance(d, dict) and str(d.get("severity", "")).lower() in ("fatal", "major")
        ]
        for sd in severe_localized:
            tag = f"localized_{sd.get('severity')}:{sd.get('taxonomy_id','DEFECT')}@{sd.get('screenshot','?')}:{sd.get('bbox_norm_1000')}"
            if tag not in fatal_defects:
                fatal_defects.append(tag)

        if skipped_image_read:
            fatal_defects.insert(0, f"vlm_critic_skipped_image_read:missing={stream_info['missing_shots']}")
        if missing_dims:
            fatal_defects.append(f"vlm_critic_missing_dimensions:{missing_dims}")

        min_dim = min(dims.values()) if dims else 0.0
        passed = bool(
            not missing_dims
            and not skipped_image_read
            and not severe_localized
            and overall >= min_overall_score
            and min_dim >= 6.5
            and len(fatal_defects) == 0
        )
        return {
            "invoked": True,
            "mode": "external_vlm_critic",
            "model": model,
            "images_actually_read": stream_info["images_actually_read"],
            "images_expected": stream_info["images_expected"],
            "stream_json_verified": stream_info["is_stream_json"],
            **dims,
            "rubric_weights": VLM_RUBRIC_WEIGHTS,
            "localized_defects": localized_defects,
            "overall_score": overall,
            "min_dimension_score": min_dim,
            "fatal_taste_defects": fatal_defects,
            "passed": passed,
        }
    except Exception as exc:
        return {
            "invoked": True,
            "model": model,
            "passed": False,
            "overall_score": 0.0,
            "fatal_taste_defects": [f"vlm_critic_exception:{type(exc).__name__}:{str(exc)[:160]}"],
        }
