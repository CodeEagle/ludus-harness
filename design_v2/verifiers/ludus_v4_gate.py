#!/usr/bin/env python3
"""
LUDUS-HARNESS v4.3 — Strict Default Master Gate Entrypoint (`verifiers/ludus_v4_gate.py`)

Runs `commercial_art_and_depth_gate.py` with `default_v4=True` (enabling isolated Headless
Playwright black-box probing with pure DOM latency, 6-frame Contact Filmstrip & UI taste audit,
mandatory >= 4 live screenshots, OKLCH Art Bible & Look-Dev CV/VLM Art Taste gates
`ART-V42-01/02/03` & `VLM-TASTE-GATE`, genre-routed live Game Feel gate `FEEL-V42-01`,
`audit/carbon_blind_review.json` enforcement, Genre Cartridge routing, Anti-Cargo-Cult
zombie-code blocking, Bruce Block foreground-background separation, Hodent HUD/onboarding &
sawtooth pacing, SHA-256 multimodal provenance, multi-agent check, and offline CSP).
"""

import sys
from commercial_art_and_depth_gate import main

if __name__ == "__main__":
    sys.exit(main(default_v4=True))
