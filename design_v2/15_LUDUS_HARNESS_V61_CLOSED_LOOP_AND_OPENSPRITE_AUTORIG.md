# LUDUS-HARNESS v6.1 — Automated 23-Book Closed-Loop Protocol & Zero-ML OpenSprite/OpenBone Auto-Rigging

> **Goal**: Turn the 23-book engineering canon from passive documentation into an **executable, self-enforcing closed loop** (`Build Game → Live Playwright Capture → Single-Command 23-Book Triangulation Audit → Visual Diff vs. North-Star → Universal Harness Upgrade → Next-Round Verification`), while proving **zero-ML single-image 19-joint auto-rigging** in a real playable game!

---

## 1. New v6.1 Universal Infrastructure

1. **Zero-ML Single-Image 19-Joint Auto-Rigging Foundry (`foundry/opensprite_autorig_foundry.py`)**:
   - Directly translates `selimagirel/OpenSprite` (MIT) `infer()` + `reconnect()` algorithms into pure Python + NumPy + Pillow (zero PyTorch/ML dependencies, zero manual body-part cutting!).
   - Accepts ONE transparent or `#FF00FF` A-pose/T-pose character artwork → infers all **19 humanoid joints** → segments **6 overlapping anatomical RGBA parts** (`torso`, `head`, `left_arm`, `right_arm`, `left_leg`, `right_leg`) with connected-component island reconnection → exports BOTH a zero-CDN `*_rig_bundle.json` AND a valid `@openbone/core` v0.4.x `.obone` skeleton document!
2. **Articulated 2D Skeletal Puppet Runtime (`runtime/ludus_skeletal_2d_kit.js`)**:
   - Pure Canvas2D hierarchical bone player with `stanceMode: 'side_3_4' | 'front'` (automatically converts front-facing A-pose auto-rigs into asymmetric 3/4 martial combat stances with back-limb depth dimming), exact forward-kinematics socket readout (`getPartSocketWorld`) so weapons/scarves lock 100% onto rotated limbs, live `showBones` debug overlay, and seamless `createOpenBoneAdapter` for `OpenBone Lite` (`82.9 KB` MIT).
3. **Single-Command 23-Book Triangulation Auditor (`verifiers/ludus_v6_triangulation_audit.py`)**:
   - Runs all 6 universal pillars (`Art Direction / Color & Light`, `Composition / Silhouettes / Skeletal Rigs`, `Game Feel / 9-Layer VFX / Audio`, `UX / Onboarding / Adaptive BGM / A11y`, `Engine Architecture / Fair AI`, `Balance Math / Level Architecture`) in one pass and writes `v6_triangulation_audit.json` + `V6_TRIANGULATION_REPORT.md`.
4. **Dispatcher Injection (`orchestrator/ludus_multi_agent_dispatcher.py`)**:
   - Upgraded Wave prompts so every spawned AI agent explicitly receives the 23-book constitution, all 14 zero-CDN `v6.1` runtime kits, `opensprite_autorig_foundry.py`, and the mandatory `ludus_v6_triangulation_audit.py --strict` exit gate.

---

## 2. Live Closed-Loop Case Study — *Ashen Ronin: Moonlit Bridge* (Round 1 → Round 3)

Built from zero using ONLY the `v6.1` Harness (North-Star Style Frame → Empty Bridge Stage → 2 single A-pose drawings auto-rigged into 19-joint skeletal puppets → single zero-CDN HTML5 game wiring 11 runtime kits):

| Loop Round | Automated 23-Book Audit (`--strict`) | Real Defects Caught (Audit + Human Visual Diff) | Universal Harness Upgrades Triggered (Zero Game-Specific Hacks!) |
|---|---|---|---|
| **Round 1** | `4/6` PASS (`1` issue, `1` warn: `MUDDY_MIDTONE_COLLAPSE`, `mid_ratio=0.833`) | 1. Import/kwarg bug in `ludus_v6_triangulation_audit.py` (`audit_ux_audio_a11y_v58`).<br>2. Front-facing A-pose puppets looked splayed in side-view; katana read rest-pose wrist instead of rotated bone.<br>3. Melee Oni walked too close (`81px`), creating silhouette tangents.<br>4. Empty backdrop lacked deep Notan shadow mass (`mid_ratio=0.833` vs North-Star `0.649`). | 1. Fixed auditor imports + added `rigs/` integrity check (`>=15` joints & `>=5` parts).<br>2. Upgraded `ludus_skeletal_2d_kit.js`: added `stanceMode: 'side_3_4'` + exact rotated FK `getPartSocketWorld()`.<br>3. Upgraded `ludus_ai_steering_kit.js`: added `Steering.keepPersonalSpace()`.<br>4. Upgraded `ludus_diorama_lighting_kit.js`: added `drawChiaroscuroFraming()`. |
| **Round 2** | `4/6` PASS (`mid_ratio` improved `0.833 → 0.798`; silhouettes & wrist katana 100% fixed!) | 1. `drawChiaroscuroFraming` radial vignette alone left top sky/bottom arch in midtone (`0.798 > 0.74`).<br>2. `drawCalligraphicSlash` positional arguments mismatched (`progress` vs `angle`). | Upgraded `drawChiaroscuroFraming()` with universal Framed Ink `topBandStrength` + `bottomBandStrength` chromatic shadow masses to sculpt 2–3 clear Notan planes on ANY backdrop. |
| **Round 3** | **`6/6` PASS · `0` issues · `0` warnings!** (`0` Playwright errors, `1170 KB` zero-CDN single HTML) | Clean 3-mass Notan depth matching North-Star, crisp separated Ronin vs Oni 19-joint silhouettes, katana locked to rotated hand bone, flowing Verlet jade scarf, 9-layer post-hit VFX, fixed-step 60Hz loop. | Closed-loop verified! Promoted all universal improvements into `ludus-harness` CI. |
