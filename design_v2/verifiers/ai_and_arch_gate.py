#!/usr/bin/env python3
"""
LUDUS-HARNESS v6.0 — Universal Engine Architecture & Fair Readable AI Gate
(`verifiers/ai_and_arch_gate.py`, Gate ID: `ARCH-AI-V60-01`)

Directly translates Robert Nystrom (*Game Programming Patterns*) & Ian Millington (*AI for Games*):
1. `ARCH-LOOP-01`: Fixed-timestep accumulator / bounded `dt` clamp check (`<= 0.1s` anti-spiral guard).
2. `ARCH-GC-01`: Uncapped hot-loop allocation check & pool/slice hygiene.
3. `AI-FAIR-01`: Enemy telegraph / windup state presence check (zero unfair frame-0 hits).
4. `AI-STATE-01`: Boolean-flag state spaghetti detector (`>= 5` mutually exclusive `isXxx` flags without FSM).
5. `audit_sim_trace_fairness`: Dynamic trace evaluator checking anti-clumping pairwise enemy overlap,
   minimum telegraph windup duration, and anti-psychic AI reaction latency!
"""
from __future__ import annotations

import json
import math
import re
from pathlib import Path
from typing import Any, Dict, List, Sequence


def audit_ai_and_arch_static(
    source_files: Sequence[Path],
    genre: str = "auto",
    enforce_strict: bool = False,
) -> Dict[str, Any]:
    combined_js = ""
    for p in source_files:
        if not p.is_file():
            continue
        txt = p.read_text(encoding="utf-8", errors="ignore")
        if p.suffix.lower() in {".html", ".htm"}:
            for m in re.finditer(r"<script[^>]*>([\s\S]*?)</script>", txt, re.IGNORECASE):
                combined_js += "\n" + m.group(1)
        elif p.suffix.lower() in {".js", ".mjs", ".ts", ".tsx"}:
            combined_js += "\n" + txt

    if not combined_js.strip():
        return {"arch_ai_ok": True, "evidence_count": 0, "issues": [], "warnings": []}

    issues: List[str] = []
    warnings: List[str] = []

    has_raf = bool(re.search(r"\brequestAnimationFrame\s*\(", combined_js))
    has_fixed_step = bool(
        re.search(
            r"(?:\b(?:createFixedStepLoop|FIXED_DT|fixedDt|accumulator|stepSim)\b|\b(?:accum|lag|simAccum|timeAccum)\s*\+=)",
            combined_js,
        )
    )
    # Argument-order-agnostic dt clamp detector: supports `Math.min(0.05, dt)` AND `Math.min(dt, 0.05)`
    # including parenthesized expressions like `Math.min((now - lastTs) / 1000, 0.05)`!
    has_dt_clamp = bool(
        re.search(
            r"Math\.min\s*\(\s*(?:0?\.(?:0\d+|10*)\b\s*,|(?:[^(),]*|\([^()]*\))+\s*,\s*0?\.(?:0\d+|10*)\b\s*\))",
            combined_js,
        )
        or re.search(r"\bcreateFixedStepLoop\b|\bcreateTimeScaleController\b", combined_js)
    )

    if has_raf and not has_dt_clamp:
        msg = "ARCH_LOOP_UNCLAMPED_DT: requestAnimationFrame loop lacks dt <= 0.1s anti-spiral-of-death clamp (use `LudusEngineCoreKit.createFixedStepLoop`)."
        (issues if enforce_strict else warnings).append(msg)
    if has_raf and not has_fixed_step:
        warnings.append("ARCH_LOOP_VARIABLE_DT: simulation loop has no fixed-timestep accumulator (`FIXED_DT` / `createFixedStepLoop`); 120Hz determinism may drift.")

    # Signal-driven hostile combat AI telegraph presence (zero genre whitelist!)
    has_enemy_ai = bool(re.search(r"\b(enemies|boss|opponent|updateEnemy|updateBoss|updateAI|aiStep)\b", combined_js))
    has_telegraph = bool(
        re.search(r"\b(windup|telegraph|startup|anticipation|createFairAttackCycle|chargeTimer|warningRing)\b", combined_js, re.IGNORECASE)
    )
    if has_enemy_ai and not has_telegraph:
        msg = "AI_FAIR_MISSING_TELEGRAPH: enemy/boss AI logic detected with zero windup/telegraph/startup phase (`createFairAttackCycle`)."
        (issues if enforce_strict else warnings).append(msg)

    # Boolean-flag state spaghetti detector (Nystrom Ch. 7 State Pattern)
    bool_flags = sorted(set(re.findall(r"\.(is(?:Jumping|Ducking|Attacking|Guarding|Dashing|Hitstun|Stunned|Dead|Paused|Charging|Falling|Sliding))\b", combined_js)))
    has_state_enum = bool(re.search(r"\b(createStateStack|\.state\s*===|\.state\s*=|switch\s*\(\s*[a-zA-Z0-9_.]*state\s*\))", combined_js))
    if len(bool_flags) >= 5 and not has_state_enum:
        msg = f"AI_STATE_BOOLEAN_SPAGHETTI: {len(bool_flags)} overlapping boolean state flags ({bool_flags[:6]}) with no explicit FSM/StateStack."
        (issues if enforce_strict else warnings).append(msg)

    return {
        "arch_ai_ok": len(issues) == 0,
        "evidence_count": 1,
        "has_raf": has_raf,
        "has_fixed_step": has_fixed_step,
        "has_dt_clamp": has_dt_clamp,
        "has_enemy_ai": has_enemy_ai,
        "has_telegraph": has_telegraph,
        "boolean_state_flags": bool_flags,
        "has_explicit_fsm": has_state_enum,
        "issues": issues,
        "warnings": warnings,
    }


def audit_sim_trace_fairness(
    frames: Sequence[Dict[str, Any]],
    min_pve_windup_frames: int = 12,
    max_clump_overlap_ratio: float = 0.25,
    min_reaction_latency_frames: int = 4,
) -> Dict[str, Any]:
    """
    Dynamic fairness & anti-clumping auditor over headless simulation trace frames.
    Expected optional fields per frame dict:
      - `enemies`: [{"x": float, "y": float, "r": float, "state": str}, ...]
      - `attack_windup_frames`: [int, ...] (observed windup durations before active hitboxes)
      - `ai_reaction_latencies`: [int, ...] (frames between player action onset and AI counter switch)
    """
    overlap_ratios: List[float] = []
    windups: List[int] = []
    latencies: List[int] = []

    for fr in frames:
        enemies = fr.get("enemies") or []
        if len(enemies) >= 3:
            pairs = 0
            overlaps = 0
            for i in range(len(enemies)):
                ei = enemies[i]
                ri = float(ei.get("r", 18.0))
                for j in range(i + 1, len(enemies)):
                    ej = enemies[j]
                    rj = float(ej.get("r", 18.0))
                    pairs += 1
                    d = math.hypot(float(ei["x"]) - float(ej["x"]), float(ei["y"]) - float(ej["y"]))
                    if d < 0.45 * (ri + rj):
                        overlaps += 1
            if pairs > 0:
                overlap_ratios.append(overlaps / pairs)
        for w in fr.get("attack_windup_frames") or []:
            windups.append(int(w))
        for lat in fr.get("ai_reaction_latencies") or []:
            latencies.append(int(lat))

    mean_clump = round(float(sum(overlap_ratios) / len(overlap_ratios)), 4) if overlap_ratios else 0.0
    min_windup = min(windups) if windups else None
    median_latency = sorted(latencies)[len(latencies) // 2] if latencies else None

    issues: List[str] = []
    warnings: List[str] = []
    if overlap_ratios and mean_clump > max_clump_overlap_ratio:
        issues.append(f"AI_CLUMPING_OVERLAP: mean_enemy_overlap_ratio={mean_clump} (> {max_clump_overlap_ratio}); wire `Steering.separation` + `createTacticalCoordinator`.")
    if min_windup is not None and min_windup < min_pve_windup_frames:
        issues.append(f"AI_UNFAIR_ZERO_WINDUP: min observed attack windup={min_windup}f (< {min_pve_windup_frames}f); add readable telegraph.")
    if median_latency is not None and median_latency < min_reaction_latency_frames:
        issues.append(f"AI_PSYCHIC_INPUT_READING: median AI reaction latency={median_latency}f (< {min_reaction_latency_frames}f); add `createPerceptionSensor` reaction delay.")

    return {
        "trace_fairness_ok": len(issues) == 0,
        "frames_analyzed": len(frames),
        "mean_clump_overlap_ratio": mean_clump,
        "min_attack_windup_frames": min_windup,
        "median_ai_reaction_latency_frames": median_latency,
        "issues": issues,
        "warnings": warnings,
    }


if __name__ == "__main__":
    print(json.dumps({"module": "ai_and_arch_gate", "gate": "ARCH-AI-V60-01"}))
