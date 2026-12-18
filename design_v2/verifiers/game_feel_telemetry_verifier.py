#!/usr/bin/env python3
"""
LUDUS-HARNESS v4.2 — Interactive Game Feel, Live Causal Physics Probe, Finite-State & VFX Readability Verifier
(`verifiers/game_feel_telemetry_verifier.py`)

v4.2 Anti-False-Positive Upgrades over v4.1:
- Closes the fatal v4.1 loophole where `telemetry_checked == False` silently fell back to regex
  keyword grep (`coyote`/`hitStop`) and returned `feel_ok = True`!
- Audits `ablation_report.json` (and historical `v4_gate_final_report.json` bot-run matrices):
  if `hits_landed > 0` across runs while every single run has `max_shake_roll_deg == 0` (exact
  `ludus_platformer_v4` empty-shell bug!), immediately raises `PROBE_7_ZERO_CAMERA_ROLL_SHAKE_ON_IMPACT`.
- Integrates `game_feel_live_probe.py` (8 deterministic 3Cs & combat feel causal probes) so
  `FEEL-V42-01` verifies real live gameplay physics instead of source identifiers.
"""

from __future__ import annotations

import json
import math
import re
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional

from game_feel_live_probe import run_game_feel_live_probe
from genre_cartridge_verifier import load_genre_cartridge


@dataclass
class VerificationViolation:
    probe_id: str
    target_agent: str
    frame_index: int
    measured_value: float
    threshold_limit: float
    remediation_directive: str


def verify_track_c_interactive_presentation(
    telemetry: List[Dict[str, Any]],
    spec: Dict[str, Any],
) -> List[VerificationViolation]:
    violations: List[VerificationViolation] = []
    sustain_vmax = float(spec.get("sustain_run_max_speed_mps", 19.5))

    press_frames = [i for i, f in enumerate(telemetry) if f.get("input_just_pressed")]
    for pf in press_frames:
        first_motion_lag: Optional[int] = None
        f0 = telemetry[pf]
        base_pos = f0.get("root_pos") if "root_pos" in f0 else [f0.get("x", 0.0), f0.get("y", 0.0), 0.0]
        for offset in range(0, min(16, len(telemetry) - pf)):
            cur = telemetry[pf + offset]
            cur_pos = cur.get("root_pos") if "root_pos" in cur else [cur.get("x", 0.0), cur.get("y", 0.0), 0.0]
            if any(x is None or not math.isfinite(float(x)) for x in cur_pos):
                break
            disp = math.dist([float(x) for x in cur_pos], [float(x) for x in base_pos])
            pose_d = cur.get("pose_delta_norm", cur.get("poseDeltaNorm", 0.0)) or 0.0
            if disp > 1e-3 or float(pose_d) > 0.02:
                first_motion_lag = offset
                break
        if first_motion_lag is None or first_motion_lag > 6:
            violations.append(
                VerificationViolation(
                    probe_id="PROBE_1_INPUT_LATENCY",
                    target_agent="3Cs_AND_ANIMATION_AGENT",
                    frame_index=pf,
                    measured_value=float(first_motion_lag if first_motion_lag is not None else 99),
                    threshold_limit=6.0,
                    remediation_directive=(
                        "Input-to-first-motion exceeded Swink 100ms (6f@60fps) limit. "
                        "Apply Frame-1 initial_impulse > 0 and Broken Squash Pose."
                    ),
                )
            )

    flash_streak = 0
    opaque_occlusion_streak = 0
    abyss_reported = False

    for idx, frame in enumerate(telemetry):
        pos = frame.get("root_pos") if "root_pos" in frame else [frame.get("x", 0.0), frame.get("y", 0.0), 0.0]
        vel = frame.get("root_vel") if "root_vel" in frame else [frame.get("vx", 0.0), frame.get("vy", 0.0), 0.0]

        if any(v is None or not math.isfinite(float(v)) for v in [*pos, *vel, frame.get("hitStopFrames", 0.0)]):
            violations.append(
                VerificationViolation(
                    probe_id="PROBE_9_NAN_TELEMETRY_CORRUPTION",
                    target_agent="SIM_CORE_AGENT",
                    frame_index=idx,
                    measured_value=999.0,
                    threshold_limit=0.0,
                    remediation_directive="Non-finite (NaN/null) position, velocity, or hitStopFrames detected in 60fps telemetry.",
                )
            )
            break

        if not abyss_reported and len(pos) >= 2 and float(pos[1]) > 36.0:
            abyss_reported = True
            violations.append(
                VerificationViolation(
                    probe_id="PROBE_9_ABYSS_INFINITE_FALL_SOFTLOCK",
                    target_agent="SIM_CORE_AGENT",
                    frame_index=idx,
                    measured_value=float(pos[1]),
                    threshold_limit=36.0,
                    remediation_directive="Entity y-coordinate fell past abyss ceiling (> 36.0 units) without pit death/respawn recovery.",
                )
            )

        speed_xz = math.hypot(float(vel[0]), float(vel[2])) if len(vel) >= 3 and float(vel[2]) != 0.0 else abs(float(vel[0]))
        if speed_xz > sustain_vmax * 1.05:
            violations.append(
                VerificationViolation(
                    probe_id="PROBE_2_ADSR_SPEED_EXPLOIT",
                    target_agent="3Cs_FEEL_AGENT",
                    frame_index=idx,
                    measured_value=speed_xz,
                    threshold_limit=sustain_vmax * 1.05,
                    remediation_directive="Horizontal speed exceeded dash/sustain cap; clamp velocity.",
                )
            )

        if frame.get("foot_l_planted") and float(frame.get("foot_l_vel_xz_cm_per_frame", 0.0)) > 1.5:
            violations.append(
                VerificationViolation(
                    probe_id="PROBE_5_FOOT_SLIDING",
                    target_agent="CHARACTER_ANIMATION_AGENT",
                    frame_index=idx,
                    measured_value=float(frame["foot_l_vel_xz_cm_per_frame"]),
                    threshold_limit=1.5,
                    remediation_directive="Planted foot world-space sliding > 1.5 cm/frame.",
                )
            )

        if frame.get("hitstop_active") and not frame.get("hit_registered_in_window"):
            violations.append(
                VerificationViolation(
                    probe_id="PROBE_7_GHOST_HITSTOP_ON_MISS",
                    target_agent="VFX_JUICE_AGENT",
                    frame_index=idx,
                    measured_value=1.0,
                    threshold_limit=0.0,
                    remediation_directive="Hit-Stop must never trigger on miss; gate Hit-Stop strictly behind hit-confirmed branch.",
                )
            )

        if frame.get("camera_shake_active") and float(frame.get("reticle_world_ray_delta_deg", 0.0)) > 0.05:
            violations.append(
                VerificationViolation(
                    probe_id="PROBE_7_RETICLE_DESTABILIZED",
                    target_agent="3Cs_CAMERA_AGENT",
                    frame_index=idx,
                    measured_value=float(frame["reticle_world_ray_delta_deg"]),
                    threshold_limit=0.05,
                    remediation_directive="Camera shake shifted aiming reticle; switch to Roll-axis angular impulse shake.",
                )
            )

        flash_streak = flash_streak + 1 if float(frame.get("vfx_center_luminance", 0.0)) > 0.90 else 0
        if flash_streak > 3:
            violations.append(
                VerificationViolation(
                    probe_id="PROBE_8_EXCESSIVE_FLASH_DURATION",
                    target_agent="VFX_JUICE_AGENT",
                    frame_index=idx,
                    measured_value=float(flash_streak),
                    threshold_limit=3.0,
                    remediation_directive="High-luminance flash exceeded 3 frames (50ms).",
                )
            )

        opaque_occlusion_streak = (
            opaque_occlusion_streak + 1 if float(frame.get("vfx_hitbox_opaque_ratio", 0.0)) > 0.75 else 0
        )
        if opaque_occlusion_streak > 6:
            violations.append(
                VerificationViolation(
                    probe_id="PROBE_8_READABILITY_OCCLUSION_BREACH",
                    target_agent="VFX_JUICE_AGENT",
                    frame_index=idx,
                    measured_value=float(opaque_occlusion_streak),
                    threshold_limit=6.0,
                    remediation_directive="Opaque VFX occluded core silhouette > 6 frames (100ms).",
                )
            )

    return violations


def _extract_ablation_bot_runs(payload: Any) -> List[Dict[str, Any]]:
    """Extract per-episode run summary objects from ablation_report.json or v4_gate_final_report.json."""
    runs: List[Dict[str, Any]] = []
    if not isinstance(payload, dict):
        return runs

    candidate_matrices: List[Dict[str, Any]] = []
    for k in ("multi_bot_matrix", "multi_bot_balance_matrix", "platformer_multi_bot_matrix", "bots", "policies", "results"):
        val = payload.get(k)
        if isinstance(val, dict):
            candidate_matrices.append(val)

    # Support reading nested v4_gate_final_report.json directly
    gc = payload.get("genre_cartridge_audit")
    if isinstance(gc, dict):
        w1 = gc.get("wave1_lock_metrics")
        if isinstance(w1, dict):
            pm = w1.get("platformer_multi_bot_matrix")
            if isinstance(pm, dict):
                candidate_matrices.append(pm)

    if any(k in payload for k in ("skilled", "naive", "random")):
        candidate_matrices.append(payload)

    for mat in candidate_matrices:
        for policy_key, policy_val in mat.items():
            if not isinstance(policy_val, dict):
                continue
            rlist = policy_val.get("runs")
            if isinstance(rlist, list):
                for r in rlist:
                    if isinstance(r, dict):
                        runs.append({"_policy": policy_key, **r})
            elif "hits_landed" in policy_val or "max_shake_roll_deg" in policy_val:
                runs.append({"_policy": policy_key, **policy_val})
        if runs:
            break
    return runs


def audit_ablation_summary_feel_metrics(
    payload: Any,
    genre: str = "platformer_action",
) -> Dict[str, Any]:
    """
    Audit aggregate run-level feel metrics in `ablation_report.json` / `v4_gate_final_report.json`.
    v4.3 Hardening (P1-04):
    - Supports `max_shake_roll_deg`, `maxShakeRollDeg`, `peak_shake_roll_deg`, `peakShakeRollDeg`.
    - For action genres (`platformer_action`, `shmup_survivors`), when `total_hits > 0`, BOTH
      missing shake field (`not shake_values`) AND `peak_shake < min_shake` (0.15 deg from
      `genres/<genre>.json`) trigger `PROBE_7_ZERO_CAMERA_ROLL_SHAKE_ON_IMPACT`!
    """
    runs = _extract_ablation_bot_runs(payload)
    if not runs:
        return {"runs_audited": 0, "violations": [], "total_hits_landed": 0, "peak_shake_roll_deg": None}

    try:
        gth = load_genre_cartridge(genre).get("v42_live_feel_probe_thresholds") or {}
        min_shake_deg = float(gth.get("min_camera_roll_shake_deg", 0.15))
        max_reticle_limit = float(gth.get("max_reticle_ray_delta_deg", 0.05))
    except Exception:
        min_shake_deg = 0.15
        max_reticle_limit = 0.05

    violations: List[VerificationViolation] = []
    total_hits = 0
    total_miss_hitstop = 0
    total_nans = 0
    shake_values: List[float] = []
    max_reticle_delta = 0.0

    shake_keys = ("max_shake_roll_deg", "maxShakeRollDeg", "peak_shake_roll_deg", "peakShakeRollDeg", "cameraShakeRollDeg")
    reticle_keys = ("max_reticle_ray_delta_deg", "maxReticleRayDeltaDeg", "reticle_world_ray_delta_deg")

    for r in runs:
        hits = int(r.get("hits_landed", r.get("hitsLanded", 0)) or 0)
        total_hits += hits
        total_miss_hitstop += int(r.get("hit_stop_on_miss_count", r.get("hitStopOnMissCount", 0)) or 0)
        total_nans += int(r.get("nan_count", r.get("nanCount", 0)) or 0)
        for sk in shake_keys:
            if sk in r and r[sk] is not None:
                val = float(r[sk])
                if math.isfinite(val):
                    shake_values.append(abs(val))
                break
        for rk in reticle_keys:
            if rk in r and r[rk] is not None:
                rd = abs(float(r[rk]))
                if math.isfinite(rd) and rd > max_reticle_delta:
                    max_reticle_delta = rd
                break

    peak_shake = max(shake_values) if shake_values else None
    is_action_genre = genre in ("platformer_action", "shmup_survivors")
    if is_action_genre and total_hits > 0 and (not shake_values or peak_shake is None or peak_shake < min_shake_deg):
        measured = 0.0 if peak_shake is None else float(peak_shake)
        missing_note = " (field omitted/null across all runs!)" if not shake_values else ""
        violations.append(
            VerificationViolation(
                probe_id="PROBE_7_ZERO_CAMERA_ROLL_SHAKE_ON_IMPACT",
                target_agent="3Cs_CAMERA_AND_JUICE_AGENT",
                frame_index=0,
                measured_value=measured,
                threshold_limit=min_shake_deg,
                remediation_directive=(
                    f"Empty-shell or missing impact camera Roll shake across {len(runs)} bot runs: total_hits_landed={total_hits} "
                    f"yet peak max_shake_roll_deg={measured:.4f}{missing_note} (< {min_shake_deg:.2f} deg). Implement real Roll-axis "
                    f"angular impulse shake (>= {min_shake_deg:.2f} deg on hit/parry) in sim_core & camera renderer."
                ),
            )
        )

    if total_miss_hitstop > 0:
        violations.append(
            VerificationViolation(
                probe_id="PROBE_7_GHOST_HITSTOP_ON_MISS",
                target_agent="VFX_JUICE_AGENT",
                frame_index=0,
                measured_value=float(total_miss_hitstop),
                threshold_limit=0.0,
                remediation_directive=f"Detected {total_miss_hitstop} hit-stop triggers on missed swings across bot runs.",
            )
        )

    if total_nans > 0:
        violations.append(
            VerificationViolation(
                probe_id="PROBE_9_NAN_TELEMETRY_CORRUPTION",
                target_agent="SIM_CORE_AGENT",
                frame_index=0,
                measured_value=float(total_nans),
                threshold_limit=0.0,
                remediation_directive=f"Detected {total_nans} NaN state frames across bot runs.",
            )
        )

    if max_reticle_delta > max_reticle_limit:
        violations.append(
            VerificationViolation(
                probe_id="PROBE_7_RETICLE_DESTABILIZED",
                target_agent="3Cs_CAMERA_AGENT",
                frame_index=0,
                measured_value=max_reticle_delta,
                threshold_limit=max_reticle_limit,
                remediation_directive=f"Camera shake destabilized reticle ray beyond {max_reticle_limit} deg in bot runs.",
            )
        )

    return {
        "runs_audited": len(runs),
        "total_hits_landed": total_hits,
        "peak_shake_roll_deg": peak_shake,
        "max_reticle_delta_deg": max_reticle_delta,
        "violations": violations,
    }


def _is_substantive_60fps_telemetry(frames: Any) -> bool:
    """Block 1-frame empty shell `frames: [{}]` bypass (P1-04): require >=120 frames, >=1 input press & real motion."""
    if not isinstance(frames, list) or len(frames) < 120:
        return False
    has_press = any(bool(isinstance(f, dict) and f.get("input_just_pressed")) for f in frames)
    if not has_press:
        return False
    xs: List[float] = []
    ys: List[float] = []
    for f in frames:
        if not isinstance(f, dict):
            continue
        pos = f.get("root_pos") if "root_pos" in f else [f.get("x", 0.0), f.get("y", 0.0)]
        if isinstance(pos, (list, tuple)) and len(pos) >= 2:
            try:
                x_v, y_v = float(pos[0]), float(pos[1])
                if math.isfinite(x_v) and math.isfinite(y_v):
                    xs.append(x_v)
                    ys.append(y_v)
            except Exception:
                pass
    if len(xs) < 2:
        return False
    return (max(xs) - min(xs) > 1e-2) or (max(ys) - min(ys) > 1e-2)


def audit_game_feel_and_impact_readiness(
    source_files: List[Path],
    telemetry_path: Optional[Path] = None,
    require_feel: bool = False,
    project_root: Optional[Path] = None,
    genre: str = "platformer_action",
    run_live_probe: Optional[bool] = None,
    blackbox_report: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    combined = "\n".join(p.read_text(encoding="utf-8", errors="ignore") for p in source_files if p.is_file())

    has_fixed_or_clamped_dt = bool(
        re.search(r"requestAnimationFrame|fixed_?dt|Math\.min\s*\(\s*(?:dt|delta)|1\s*/\s*60|16\.66", combined, re.IGNORECASE)
    )
    has_hitstop_or_impact_envelope = bool(
        re.search(r"hitStop|hitstop|impactFreeze|shakeRoll|cameraShake|screenShake|stagger|knockback", combined, re.IGNORECASE)
    )
    has_input_response_or_adsr = bool(
        re.search(r"coyote|jumpBuffer|inputBuffer|accel|decel|damping|lerp|easeOut|FAST_OUT|velocity", combined, re.IGNORECASE)
    )
    has_telegraph_or_cancel_window = bool(
        re.search(r"telegraph|startup|recovery|cancelWindow|interruption|windup|anticipation", combined, re.IGNORECASE)
    )

    source_bugs: List[str] = []
    if "FRAME_DATA.parry.parryHitStopFrames" in combined and "parryHitStopFrames:" not in combined:
        source_bugs.append(
            "undefined_property_FRAME_DATA.parry.parryHitStopFrames_causes_NaN_hitStopFrames"
        )

    eff_telemetry = telemetry_path
    if (not eff_telemetry or not eff_telemetry.is_file()) and project_root and project_root.is_dir():
        for cand in (
            project_root / "tracks" / "wave1_toy_mechanics" / "ablation_report.json",
            project_root / "v4_gate_final_report.json",
            project_root / "audit" / "v4_gate_final_report.json",
        ):
            if cand.is_file():
                eff_telemetry = cand
                break

    telemetry_violations: List[Dict[str, Any]] = []
    telemetry_checked = False
    ablation_summary_audit: Dict[str, Any] = {"runs_audited": 0, "violations": []}

    if eff_telemetry and eff_telemetry.is_file():
        try:
            payload = json.loads(eff_telemetry.read_text(encoding="utf-8"))
            frames = None
            spec: Dict[str, Any] = {}
            if isinstance(payload, list):
                frames = payload
            elif isinstance(payload, dict):
                spec = payload.get("spec") or {}
                raw_tel = payload.get("telemetry")
                frames = (
                    payload.get("frames")
                    or payload.get("telemetry_sample")
                    or payload.get("telemetry_frames_60fps_sample")
                    or (raw_tel if isinstance(raw_tel, list) else (raw_tel or {}).get("frames") if isinstance(raw_tel, dict) else None)
                    or (payload.get("sample_run") or {}).get("telemetry")
                )
                ablation_summary_audit = audit_ablation_summary_feel_metrics(payload, genre=genre)
                for v in ablation_summary_audit.get("violations", []):
                    telemetry_violations.append(asdict(v))
            if isinstance(frames, list) and len(frames) > 0:
                if _is_substantive_60fps_telemetry(frames):
                    telemetry_checked = True
                telemetry_violations.extend(asdict(v) for v in verify_track_c_interactive_presentation(frames, spec))
        except Exception as exc:
            source_bugs.append(f"telemetry_parse_error:{exc}")

    # Run deterministic live feel probe when requested or when require_feel=True
    primary_html = next((p for p in source_files if p.suffix.lower() in {".html", ".htm"} and p.is_file()), None)
    primary_sim = next(
        (
            p for p in source_files
            if p.is_file()
            and p.suffix.lower() in {".js", ".mjs", ".cjs"}
            and (p.name == "sim_core.js" or "createSimulation" in p.read_text(encoding="utf-8", errors="ignore"))
        ),
        None,
    )
    has_live_target = bool(
        primary_sim
        or primary_html
        or (project_root and ((project_root / "tracks" / "wave1_toy_mechanics" / "sim_core.js").is_file() or (project_root / "dist" / "index.html").is_file()))
    )
    is_action_genre = genre in ("platformer_action", "shmup_survivors")
    if run_live_probe is not None:
        should_run_live = bool(run_live_probe)
    else:
        should_run_live = bool(require_feel and (has_live_target or not is_action_genre))

    # P1-04: Verify HTML renderer actually binds camera roll shake to `ctx.rotate` / camera matrix!
    renderer_shake_bound = True
    if primary_html and primary_html.is_file() and is_action_genre:
        html_txt = primary_html.read_text(encoding="utf-8", errors="ignore")
        mentions_shake = bool(re.search(r"cameraShakeRollDeg|shakeRoll|cameraShakeRoll", html_txt))
        binds_rotate = bool(
            re.search(
                r"(?:ctx|context|g)\s*\.\s*rotate\s*\([^)]*(?:shake|roll|cam|deg|rad|angle)|"
                r"(?:cameraShakeRollDeg|shakeRoll|rollDeg)[\s\S]{0,180}\.rotate\s*\(|"
                r"u_cameraRoll|mat4\.rotateZ|rotateZ\s*\(",
                html_txt,
                re.IGNORECASE,
            )
        )
        if mentions_shake and not binds_rotate:
            renderer_shake_bound = False
            telemetry_violations.append(
                asdict(
                    VerificationViolation(
                        probe_id="PROBE_7_UNBOUND_RENDERER_CAMERA_ROLL_SHAKE",
                        target_agent="STAGE_INTEGRATOR_AGENT",
                        frame_index=0,
                        measured_value=0.0,
                        threshold_limit=1.0,
                        remediation_directive=(
                            "sim_core declares cameraShakeRollDeg/shakeRoll, but HTML renderer never binds it "
                            "to ctx.rotate(...) or a camera rotation matrix (dead shake variable)."
                        ),
                    )
                )
            )

    live_probe_report: Optional[Dict[str, Any]] = None
    live_probe_passed = False
    if should_run_live:
        live_probe_report = run_game_feel_live_probe(
            sim_js=primary_sim,
            html_path=primary_html,
            project_root=project_root,
            genre=genre,
            source_files=source_files,
            blackbox_report=blackbox_report,
        )
        live_probe_passed = bool(
            live_probe_report.get("probed")
            and live_probe_report.get("passed")
            and int(live_probe_report.get("probes_run", 0)) > 0
        )
        for iss in live_probe_report.get("issues", []):
            probe_code = iss.split(":", 1)[0].strip() if ":" in iss else "LIVE_FEEL_PROBE"
            telemetry_violations.append(
                asdict(
                    VerificationViolation(
                        probe_id=probe_code,
                        target_agent="3Cs_AND_COMBAT_FEEL_AGENT",
                        frame_index=0,
                        measured_value=1.0,
                        threshold_limit=0.0,
                        remediation_directive=iss,
                    )
                )
            )

    for bug in source_bugs:
        telemetry_violations.append(
            asdict(
                VerificationViolation(
                    probe_id="PROBE_0_HITSTOP_NAN_BUG",
                    target_agent="SIM_CORE_AGENT",
                    frame_index=0,
                    measured_value=1.0,
                    threshold_limit=0.0,
                    remediation_directive=bug,
                )
            )
        )

    # v4.3 Anti-False-Positive Lock:
    # - NEVER pass `require_feel=True` on source regex or 1-frame empty telemetry!
    # - When a live sim target exists for action genres and live probe ran, live_probe_passed MUST be True!
    live_or_frame_verified = (
        live_probe_passed if (should_run_live and is_action_genre and has_live_target) else (telemetry_checked or live_probe_passed)
    )
    if require_feel and not live_or_frame_verified:
        telemetry_violations.append(
            asdict(
                VerificationViolation(
                    probe_id="PROBE_0_MISSING_LIVE_FEEL_VERIFICATION",
                    target_agent="3Cs_AND_SIM_CORE_AGENT",
                    frame_index=0,
                    measured_value=0.0,
                    threshold_limit=1.0,
                    remediation_directive=(
                        "BLOCKED false-positive loophole: neither substantive 60fps per-frame telemetry (>=120 frames "
                        "with input & motion) nor live physics feel probe (`game_feel_live_probe.py`) verified real 3Cs mechanics."
                    ),
                )
            )
        )

    source_ready = (
        (not source_files)
        or (not is_action_genre)
        or (has_fixed_or_clamped_dt and has_hitstop_or_impact_envelope and has_input_response_or_adsr)
    )
    ok = (not require_feel) or (source_ready and renderer_shake_bound and live_or_frame_verified and not telemetry_violations)

    return {
        "feel_ok": ok,
        "has_fixed_or_clamped_dt": has_fixed_or_clamped_dt,
        "has_hitstop_or_impact_envelope": has_hitstop_or_impact_envelope,
        "has_input_response_or_adsr": has_input_response_or_adsr,
        "has_telegraph_or_cancel_window": has_telegraph_or_cancel_window,
        "renderer_shake_bound": renderer_shake_bound,
        "source_bugs": source_bugs,
        "telemetry_checked": telemetry_checked,
        "live_probe_checked": bool(live_probe_report and live_probe_report.get("probed")),
        "live_probe_passed": live_probe_passed,
        "live_probe_report": live_probe_report,
        "ablation_summary_audit": {
            "runs_audited": ablation_summary_audit.get("runs_audited", 0),
            "total_hits_landed": ablation_summary_audit.get("total_hits_landed", 0),
            "peak_shake_roll_deg": ablation_summary_audit.get("peak_shake_roll_deg"),
        },
        "telemetry_violation_count": len(telemetry_violations),
        "telemetry_violations": telemetry_violations[:25],
    }
