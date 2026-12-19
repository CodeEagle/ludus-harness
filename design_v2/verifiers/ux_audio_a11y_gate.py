#!/usr/bin/env python3
"""
LUDUS-HARNESS v5.8 — Universal Adaptive Audio, Contextual Onboarding & Accessibility Gate
(`verifiers/ux_audio_a11y_gate.py`, Gate ID: `UX-A11Y-V58-01`)

100% Genre-Agnostic & Game-Agnostic (strictly obeys AGENTS.md Zero Game-Specific Hacks):
Closes the 3 universal book-to-code gaps discovered across our 7-game audit (Stevens/Marks,
Hodent *The Gamer's Brain*, Anthropy & Clark, Kramarzewski):
  1. `ADAPTIVE_BGM_CHECK`: Detects real intensity-driven adaptive music (`createAdaptiveBgmEngine` /
     `setIntensity` / layered BGM synthesis) rather than silent backgrounds.
  2. `CONTEXTUAL_ONBOARDING_CHECK`: Detects action-verified contextual onboarding (`createContextualOnboarding` /
     `markDone` / auto-fading micro-hints) and blocks giant blocking text-wall tutorial modals.
  3. `A11Y_DEFAULTS_CHECK`: Verifies universal browser accessibility defaults (Mute toggle, Pause toggle,
     and `prefers-reduced-motion` respect).
  4. `ROBUST_NEGATIVE_FEEDBACK_CHECK`: Verifies interactive games provide audible/visual feedback on
     invalid/blocked/insufficient actions instead of silent failure.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Sequence


def audit_ux_audio_a11y_v58(
    source_files: Sequence[Path],
    enforce_strict: bool = False,
) -> Dict[str, Any]:
    combined_js = ""
    combined_html = ""
    for p in source_files:
        if not p.is_file():
            continue
        try:
            txt = p.read_text(encoding="utf-8", errors="ignore")
        except Exception:
            continue
        low = p.suffix.lower()
        if low in {".html", ".htm"}:
            combined_html += "\n" + txt
            for m in re.finditer(r"<script[^>]*>([\s\S]*?)</script>", txt, re.IGNORECASE):
                combined_js += "\n" + m.group(1)
        elif low in {".js", ".mjs", ".ts"}:
            combined_js += "\n" + txt

    issues: List[str] = []
    warnings: List[str] = []

    if not combined_js.strip():
        return {
            "ux_a11y_ok": True,
            "has_adaptive_bgm": False,
            "has_contextual_onboarding": False,
            "has_mute_control": False,
            "has_pause_control": False,
            "has_reduced_motion": False,
            "has_negative_feedback": False,
            "has_blocking_tutorial_wall": False,
            "book_fidelity_signals": {
                "has_rebindable_controls": False,
                "has_subtractive_eq_or_lifo_mix": False,
                "has_dual_task_narrative_guard": False,
                "has_beat_quantized_events": False,
            },
            "issues": issues,
            "warnings": warnings,
        }

    # 1. Real Adaptive BGM (excludes mere `ambientBus` ducking-only helpers without music scheduling!)
    has_adaptive_bgm = bool(
        re.search(
            r"(createAdaptiveBgmEngine|LudusAdaptiveBgmKit|setIntensity\s*\(|bgmLayer|adaptiveMusic|musicIntensity)",
            combined_js,
        )
    )

    # 2. Action-Verified Contextual Onboarding (and anti-text-wall guard)
    has_contextual_onboarding = bool(
        re.search(
            r"(createContextualOnboarding|LudusOnboardingKit|onboardingStepsDone|onboardingAlpha|markDone\s*\()",
            combined_js,
        )
    )
    # Catch bloated blocking modal tutorial text walls (> 360 chars inside a tutorial/howto overlay div)
    has_blocking_tutorial_wall = False
    for m in re.finditer(
        r"<div[^>]*(?:id|class)\s*=\s*['\"][^'\"]*(?:tutorial|howto|instructions|guide-modal)[^'\"]*['\"][^>]*>([\s\S]{0,1600}?)</div>",
        combined_html,
        re.IGNORECASE,
    ):
        plain = re.sub(r"<[^>]+>", " ", m.group(1))
        plain = re.sub(r"\s+", " ", plain).strip()
        if len(plain) > 360:
            has_blocking_tutorial_wall = True
            break

    # 3. Universal Accessibility Defaults (Mute, Pause, Reduced Motion)
    has_mute_control = bool(re.search(r"\b(setMuted|toggleMute|isMuted|KeyM)\b", combined_js))
    has_pause_control = bool(re.search(r"\b(setPaused|togglePause|paused|KeyP)\b", combined_js))
    has_reduced_motion = bool(re.search(r"(prefers-reduced-motion|prefersReducedMotion)", combined_js + "\n" + combined_html))

    # 4. Robust Negative Feedback (Anthropy & Clark: never silently ignore blocked/invalid actions)
    has_negative_feedback = bool(
        re.search(
            r"(emitNegativeFeedback|playRejectTing|hit_blocked|negative_feedback|playError|playDenied)",
            combined_js,
        )
    )

    bucket = issues if enforce_strict else warnings
    if not has_adaptive_bgm:
        bucket.append(
            "MISSING_ADAPTIVE_BGM: no conflict-intensity adaptive BGM engine detected; wire `runtime/ludus_adaptive_bgm_kit.js` "
            "(`createAdaptiveBgmEngine` + `setIntensity`) routed through the shared ducking bus."
        )
    if not has_contextual_onboarding:
        bucket.append(
            "MISSING_CONTEXTUAL_ONBOARDING: no action-verified contextual onboarding detected; wire `runtime/ludus_onboarding_kit.js` "
            "(`createContextualOnboarding` <= 3 chunks, auto-fades after player executes verbs)."
        )
    if has_blocking_tutorial_wall:
        issues.append(
            "BLOCKING_TUTORIAL_TEXT_WALL: tutorial/guide modal exceeds 360 chars (violates Hodent <=3-4 working-memory chunks); "
            "replace with frameless action-verified micro-onboarding."
        )
    missing_a11y = []
    if not has_mute_control:
        missing_a11y.append("mute")
    if not has_pause_control:
        missing_a11y.append("pause")
    if not has_reduced_motion:
        missing_a11y.append("prefers-reduced-motion")
    if missing_a11y:
        bucket.append(
            f"MISSING_A11Y_DEFAULTS: missing universal accessibility controls ({', '.join(missing_a11y)}); "
            "every playable build must support Mute, Pause, and prefers-reduced-motion."
        )
    if not has_negative_feedback:
        bucket.append(
            "MISSING_ROBUST_NEGATIVE_FEEDBACK: no explicit invalid/blocked-action feedback detected (`emitNegativeFeedback` / `playRejectTing`)."
        )

    # 5. v8.16 Book-Fidelity Signals (non-breaking telemetry for Hodent / Stevens-Marks / Sweet / Schell)
    book_fidelity_signals = {
        "has_rebindable_controls": bool(
            re.search(r"(setKeyBindings|rebind|InputMap|keyBindings)", combined_js)
        ),
        "has_subtractive_eq_or_lifo_mix": bool(
            re.search(r"(setMidrangeCarveDb|setDialogueCarve|createMixSnapshotStack|peaking)", combined_js)
        ),
        "has_dual_task_narrative_guard": bool(
            re.search(r"(setNarrativeActive|isSuppressedByNarrative|dialogueActive)", combined_js)
        ),
        "has_beat_quantized_events": bool(
            re.search(r"(scheduleOnNextBeat|getNextBeatMs)", combined_js)
        ),
    }

    return {
        "ux_a11y_ok": len(issues) == 0,
        "has_adaptive_bgm": has_adaptive_bgm,
        "has_contextual_onboarding": has_contextual_onboarding,
        "has_blocking_tutorial_wall": has_blocking_tutorial_wall,
        "has_mute_control": has_mute_control,
        "has_pause_control": has_pause_control,
        "has_reduced_motion": has_reduced_motion,
        "has_negative_feedback": has_negative_feedback,
        "book_fidelity_signals": book_fidelity_signals,
        "issues": issues,
        "warnings": warnings,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="LUDUS-HARNESS v5.8 Universal UX, Adaptive BGM & Accessibility Gate")
    ap.add_argument("--source", required=True, nargs="+", help="Playable HTML/JS source file(s)")
    ap.add_argument("--strict", action="store_true", help="Treat missing universal UX/Audio/A11y items as hard failures")
    args = ap.parse_args()
    res = audit_ux_audio_a11y_v58([Path(s) for s in args.source], enforce_strict=args.strict)
    print(json.dumps(res, indent=2, ensure_ascii=False))
    return 0 if res["ux_a11y_ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
