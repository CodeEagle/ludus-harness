# LUDUS-HARNESS `v6.5` — WebAssembly Export Safety (`HD2D-EXPORT-IO-01`, `HD2D-WEB-FONT-01`), Commercial Polish (`HD2D-AUDIO-01`, `HD2D-JUICE-01`) & Rigid Pixel Animation

> **Design Principle (AGENTS.md Constitution)**: Every gate and foundry upgrade in `v6.4`–`v6.5` was forged directly from real end-to-end **Godot 4.8 Desktop + Live Browser WebAssembly (Playwright Chromium)** testing — zero game-specific hacks.

---

## 1. Real-Browser Production Bugs Caught & Codified Universally

| Real Browser Defect Observed | Root Cause | Universal `LUDUS-HARNESS v6.5` Gate / Foundry Fix |
|---|---|---|
| **White floor & missing `.glb` buildings/trees in WebAssembly** | Runtime loaders called `ProjectSettings.globalize_path("res://...")` + `Image.load_from_file` / `GLTFDocument.append_from_file`, which fail inside exported `.pck`/`.wasm` bundles | **`HD2D-EXPORT-IO-01`** in [`verifiers/hd2d_godot_gate.py`](verifiers/hd2d_godot_gate.py): HARD BLOCKS `Image.load_from_file` / `append_from_file` on runtime `res://` assets, enforcing `ResourceLoader.load(res_path)` |
| **CJK Chinese UI rendered as hex tofu boxes (`[762C][4E00]`) in WebAssembly** | Desktop OS falls back to system fonts, whereas WebAssembly sandbox ships ASCII-only default font | **`HD2D-WEB-FONT-01`** in [`verifiers/hd2d_godot_gate.py`](verifiers/hd2d_godot_gate.py): HARD BLOCKS CJK UI strings without a bundled `.ttf/.otf` font wired to `[gui] theme/custom_font` |
| **Rubbery / gelatinous single-image pixel warp on idle/walk** | Continuous non-1.0 `scale_x`/`scale_y` and row-shearing across pixel faces/eyes/weapons destroys 32-bit pixel outlines (*Pixel Logic*) | Upgraded [`foundry/hd2d_spriteframes_foundry.py`](foundry/hd2d_spriteframes_foundry.py) to **Rigid-Part Integer Pixel Animation** (`scale = 1.0`, `<= 0.5px` foot drift, boot-only stride band) + **`--walk-strip` native artist multi-frame strip ingester** |
| **Missing commercial presentation polish (BGM, 3D damage pops, Title Screen)** | Vertical slices skipped diegetic entry, adaptive audio, and world-space hit feedback | **`HD2D-AUDIO-01`** (adaptive mood-switching BGM + impact ducking) & **`HD2D-JUICE-01`** (`Label3D` floating damage + elemental 3D VFX + diegetic title/continue flow) with `--commercial` CLI flag |

---

## 2. Regression & Live Verification
- Added [`verifiers/test_ludus_v64_hd2d_commercial_polish.py`](verifiers/test_ludus_v64_hd2d_commercial_polish.py) verifying `HD2D-AUDIO-01`, `HD2D-JUICE-01`, `HD2D-EXPORT-IO-01`, and `HD2D-WEB-FONT-01` pass & block behavior.
- Verified live inside real Chromium WebGL (`Playwright`) on *Emberbell Chronicles* WebAssembly build (`web_r6_title.png`, `web_r6_town.png`): crisp bundled OFL CJK typography, 100% loaded Blender matte `.glb` buildings/trees/bridges, and `AudioServer.PLAYBACK_TYPE_STREAM` clean WebAudio streaming.
