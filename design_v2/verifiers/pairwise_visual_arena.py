#!/usr/bin/env python3
"""
LUDUS-HARNESS v4.4 — Pairwise Visual Blind Arena Critic (`verifiers/pairwise_visual_arena.py`)

Implements Mechanism 3 of v4.4 Aesthetic Guarantee:
Replaces easily-inflated single-image absolute 0-10 grading with a strict side-by-side
Pairwise A-vs-B blind comparison powered by independent Carbon (`gemini-4-carbon-high`) via `agy` CLI.
- Enforces 100% `read_file` screenshot inspection on BOTH Baseline A and Candidate B via `stream-json`.
- Scores 5 commercial look-dev axes (Material Coherence, VFX/Lighting Punch, Title Lockup & Composition,
  HUD Genre Fit, Figure-Ground Readability) with explicit A/B/TIE winner per axis.
- Emits concrete `targeted_rebake_tickets[]` with BBox + asset/code fix guidance whenever Candidate B
  loses any dimension or shows a commercial visual flaw.
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

VERIFIERS_DIR = Path(__file__).resolve().parent
if str(VERIFIERS_DIR) not in sys.path:
    sys.path.insert(0, str(VERIFIERS_DIR))

from art_taste_and_bible_verifier import (
    parse_stream_json_vlm_output,
    run_agy_cli_with_retry,
)

PAIRWISE_ARENA_SCHEMA: Dict[str, Any] = {
    "type": "object",
    "required": [
        "overall_winner",
        "dimensions",
        "candidate_b_score_10",
        "baseline_a_score_10",
        "summary",
        "targeted_rebake_tickets",
    ],
    "properties": {
        "overall_winner": {"type": "string", "enum": ["A", "B", "TIE"]},
        "baseline_a_score_10": {"type": "number"},
        "candidate_b_score_10": {"type": "number"},
        "dimensions": {
            "type": "object",
            "required": [
                "style_and_material_coherence",
                "vfx_and_lighting_punch",
                "title_lockup_and_composition",
                "hud_genre_authenticity",
                "figure_ground_readability",
            ],
            "properties": {
                k: {
                    "type": "object",
                    "required": ["winner", "evidence"],
                    "properties": {
                        "winner": {"type": "string", "enum": ["A", "B", "TIE"]},
                        "evidence": {"type": "string"},
                    },
                }
                for k in (
                    "style_and_material_coherence",
                    "vfx_and_lighting_punch",
                    "title_lockup_and_composition",
                    "hud_genre_authenticity",
                    "figure_ground_readability",
                )
            },
        },
        "summary": {"type": "string"},
        "targeted_rebake_tickets": {
            "type": "array",
            "items": {
                "type": "object",
                "required": ["screenshot", "target_asset_or_module", "severity", "issue", "fix_action"],
                "properties": {
                    "screenshot": {"type": "string"},
                    "target_asset_or_module": {"type": "string"},
                    "severity": {"type": "string", "enum": ["fatal", "major", "minor"]},
                    "issue": {"type": "string"},
                    "fix_action": {"type": "string"},
                },
            },
        },
    },
}


def run_pairwise_visual_arena(
    baseline_a_shots: List[Path],
    candidate_b_shots: List[Path],
    label_a: str = "Baseline A",
    label_b: str = "Candidate B",
    model: str = "gemini-4-carbon-high",
    timeout_sec: int = 180,
) -> Dict[str, Any]:
    shots_a = [p.resolve() for p in baseline_a_shots if p.is_file()][:4]
    shots_b = [p.resolve() for p in candidate_b_shots if p.is_file()][:4]
    all_shots = shots_a + shots_b
    if not shots_a or not shots_b:
        return {"invoked": False, "passed": False, "error": "need_both_baseline_a_and_candidate_b_screenshots"}

    agy_bin = shutil.which("agy") or str(Path.home() / ".local" / "bin" / "agy")
    if not Path(agy_bin).is_file():
        return {"invoked": False, "passed": False, "error": f"agy_missing:{agy_bin}"}

    dirs = sorted({str(p.parent) for p in all_shots})
    list_a = "\n".join(f"- {p}" for p in shots_a)
    list_b = "\n".join(f"- {p}" for p in shots_b)
    prompt = (
        "You are a ruthless AAA Commercial Game Art Director running a BLIND PAIRWISE A-vs-B VISUAL ARENA "
        "(LUDUS-HARNESS v4.4).\n\n"
        "MANDATORY STEP 1: You MUST call `read_file` on EVERY SINGLE screenshot in BOTH Build A and Build B below "
        "before judging (do NOT guess or skip any image):\n\n"
        f"Build A ({label_a}):\n{list_a}\n\n"
        f"Build B ({label_b}):\n{list_b}\n\n"
        "MANDATORY STEP 2: Compare Build A vs Build B strictly as a human gamer judging commercial beauty "
        "(Sky Force Reloaded / Raiden V / Ace Combat bar — do NOT inflate scores for bureaucratic checklists!).\n"
        "For each of the 5 axes, declare winner (`A`, `B`, or `TIE`) with concrete pixel-level visual evidence:\n"
        "1. `style_and_material_coherence`: unified PBR metallic rendering vs cartoon-ink mismatch or clay/muddy greying\n"
        "2. `vfx_and_lighting_punch`: luminous additive glow on bullets/thrusters/reactors & volumetric fireballs vs flat vector rectangles/matchsticks\n"
        "3. `title_lockup_and_composition`: integrated metallic heraldic title plaque & dramatic enemy formation vs disconnected floating sticker/empty frame\n"
        "4. `hud_genre_authenticity`: sleek industrial sans-serif & miniature ship life icons vs mismatched serif fonts or crude shapes\n"
        "5. `figure_ground_readability`: crisp hero, enemy, boss, and danmaku separation over rich scrolling backdrops\n\n"
        "MANDATORY STEP 3: List any remaining visual weakness in Build B inside `targeted_rebake_tickets[]` "
        "(severity `fatal`/`major`/`minor`). Return ONLY a single valid JSON object matching the schema."
    )

    cmd: List[str] = [agy_bin, "--model", model]
    for d in dirs:
        cmd.extend(["--add-dir", d])
    cmd.extend([
        "--dangerously-skip-permissions",
        "--disable-slash-commands",
        "--output-format", "stream-json",
        "--json-schema", json.dumps(PAIRWISE_ARENA_SCHEMA, separators=(",", ":")),
        "--print", prompt,
    ])

    proc = run_agy_cli_with_retry(cmd, timeout_sec=timeout_sec, max_attempts=3, base_backoff_sec=2.0)
    stream_info = parse_stream_json_vlm_output(proc.stdout, all_shots)
    parsed = stream_info["parsed_json"]
    if not parsed:
        return {
            "invoked": True,
            "passed": False,
            "images_actually_read": stream_info["images_actually_read"],
            "images_expected": stream_info["images_expected"],
            "error": "non_json_output",
            "raw_stdout": (proc.stdout or "")[:500],
        }

    tickets = parsed.get("targeted_rebake_tickets") or []
    severe_tickets = [t for t in tickets if isinstance(t, dict) and t.get("severity") in {"fatal", "major"}]
    dims = parsed.get("dimensions") or {}
    a_wins = [k for k, v in dims.items() if isinstance(v, dict) and v.get("winner") == "A"]
    b_wins = [k for k, v in dims.items() if isinstance(v, dict) and v.get("winner") == "B"]
    passed = (
        stream_info["images_actually_read"] >= stream_info["images_expected"]
        and parsed.get("overall_winner") == "B"
        and len(a_wins) == 0
        and len(severe_tickets) == 0
    )
    return {
        "invoked": True,
        "model": model,
        "label_a": label_a,
        "label_b": label_b,
        "images_actually_read": stream_info["images_actually_read"],
        "images_expected": stream_info["images_expected"],
        "passed": passed,
        "b_wins": b_wins,
        "a_wins": a_wins,
        "severe_ticket_count": len(severe_tickets),
        **parsed,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="LUDUS-HARNESS v4.4 Pairwise Visual Blind Arena (Carbon)")
    ap.add_argument("--baseline-a", nargs="+", required=True)
    ap.add_argument("--candidate-b", nargs="+", required=True)
    ap.add_argument("--label-a", default="Baseline A")
    ap.add_argument("--label-b", default="Candidate B")
    ap.add_argument("--model", default="gemini-4-carbon-high")
    ap.add_argument("--json-out", default="")
    args = ap.parse_args()

    res = run_pairwise_visual_arena(
        [Path(p) for p in args.baseline_a],
        [Path(p) for p in args.candidate_b],
        label_a=args.label_a,
        label_b=args.label_b,
        model=args.model,
    )
    txt = json.dumps(res, ensure_ascii=False, indent=2)
    if args.json_out:
        out_p = Path(args.json_out)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(txt, encoding="utf-8")
    print(txt)
    return 0 if res.get("passed") else 1


if __name__ == "__main__":
    raise SystemExit(main())
