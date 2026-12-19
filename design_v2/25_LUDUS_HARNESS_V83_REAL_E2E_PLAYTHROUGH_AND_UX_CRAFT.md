# LUDUS-HARNESS v8.3 — Real-Player End-to-End Playthrough, Character Style Purity & Diegetic Perimeter Seal (`HD2D-E2E-FLOW-01` / `HD2D-CHAR-STYLE-01` / `HD2D-PERIMETER-SEAL-01`)

> Universal engineering lessons distilled from real end-to-end HD-2D JRPG playthroughs (Title → Prologue → Multi-Act Exploration & Quest Gates → Real Combat & Boss Phase Shift → Ending Epilogue → Post-Game Free-Roam → Save/Load Round-Trip). Strictly zero game-specific coupling (`AGENTS.md`).

---

## 1. Real-Player End-to-End Playthrough Protocol (`HD2D-E2E-FLOW-01`)

Never rely solely on `?scene=` debug teleports or unit-only scene checks to declare a game "complete". Every multi-act game MUST pass an automated **Zero-Teleport Real-Player E2E Playthrough** driving real gameplay inputs from the Title Screen to Post-Game:

1. **Title → Prologue → Act 1 Entry**:
   - Disable `Continue` button when no save file exists (`not has_save_file()`).
   - Support BOTH pointer/touch click AND `Enter`/`Space` keyboard confirmation on Title, Opening Prologue, Dialogue boxes, and Ending Epilogue.
2. **Bidirectional Zone Spawn Parity (`HD2D-ZONE-SPAWN-01`)**:
   - Every zone transition (`Area3D` exit trigger) MUST pass an explicit entry arrival tag (`entry_spawn = "from_east" | "from_west" | "after_skirmish" | "default"`) so returning through an eastern/western gate spawns the player right inside that exact gate (safely outside the `Area3D` trigger to avoid infinite bounce loops), NEVER teleporting them back to the opposite end of the map.
   - Wrap zone transitions in a brief `0.25s–0.30s` screen fade (`SceneTransitionFade`) to eliminate jarring instant camera snaps.
3. **Unmissable Narrative & Companion Beats**:
   - If a companion recruitment trigger can be bypassed by solving an environmental puzzle first (e.g., lighting lanterns before talking to the companion), the puzzle completion MUST still trigger the companion's introduction dialogue instead of silently adding them.
   - After winning a mid-story skirmish, spawn the player back into the cleared world right past the defeated roadblock so they physically walk through the newly opened archway into the next act.
4. **Full Combat Input Ergonomics**:
   - Support BOTH pointer/touch clicks AND `1/2/3/4` + `Q` (Boost) keyboard bindings in turn-based combat, with real defeat/retry/retreat loops (no hidden HP=1 godmode clamps).
5. **Commercial HUD Purity (`HD2D-NO-DEV-CHEAT-HUD-01`) & Diegetic Sightline Framing**:
   - Strip ALL prototype dev-skip buttons and hotkey legends (`[F1]`/`[F2]` boss teleports, `Skip to Boss`) from player-facing Title/HUD/Battle UI before release; replace top-right HUD shortcuts with authentic **Pause / Save (`[ESC]`)** and **Tactical Retreat** actions.
   - Verify via live browser screenshots (NOT just headless logic) that Hero default spawns and Act 1 quest NPCs stand completely unobstructed by foreground lanterns, stalls, or canopy foliage, and that Opening Prologue copy accurately matches the starting party roster.

---

## 2. Single-Medium Character Art Purity & Slit-Free Walk Cycles (`HD2D-CHAR-STYLE-01` / `HD2D-LOCO-STRIDE-02`)

1. **Ban Mixed-Medium Blender Primitive-Doll Sprites**:
   - NEVER render 2D pixel-art NPC/companion/enemy sprite sheets using crude primitive Blender geometry (`primitive_cube/uv_sphere/cone/cylinder`) alongside a hand-pixelled hero. Every character MUST share ONE cohesive 2D pixel-art medium (generated referencing the Hero's pixel style strip, then sliced/chroma-keyed via `hd2d_spriteframes_foundry.py`).
   - Enforced statically by `HD2D_CHAR_BLENDER_DOLL_STYLE_CLASH` in `hd2d_godot_gate.py`.
2. **8-Direction Stride Completeness & Slit-Free Synthesis**:
   - Run `enhance_frozen_side_walk_stride` on side/diagonal rows AND `enhance_frozen_front_back_walk_stride` on `walk_s`/`walk_n` rows so all 8 compass directions show crisp alternating footsteps.
   - Never shear/shift outer vertical pixel slices off an upper-body mask leaving a hollow transparent slit through arms/lanterns/sleeves; always blit the intact upper body first and restrict outer-edge sway to `±1px`.
   - Trailing companions MUST follow a **breadcrumb path queue** recorded every `0.20–0.25m` of Hero travel (plus bridge surface height sampling) rather than a fixed static `-X` offset that causes them to cross in front of the Hero when turning west.

---

## 3. Zero-Air-Wall Diegetic Perimeter Seal & 8-Direction Stress Probe (`HD2D-PERIMETER-SEAL-01`)

1. **Visible Backing Behind Every Transition Trigger**:
   - Place a visible diegetic closure (`StaticBody3D` coupled to a wooden pass gate, pier gatehouse, cliff rock wall, or glowing carved portal door) immediately behind every `Area3D` exit trigger so quest-locked toasts or post-game free-roam can NEVER let the player walk past the trigger and fall off the map edge.
2. **Bridge & Canal Seam Closure + Structural Riverbed Slab**:
   - Overlap canal balustrades cleanly with sleek low stone bridge side parapets (`0.40–0.45m` visible curb so bridge steps remain 100% readable, coupled with `>= 1.35m` physics collider) and lay a structural riverbed floor slab beneath recessed water.
   - Keep foreground south-edge props low-profile (`<= 1.0m`); place tall bamboo groves/trees along the NORTH backdrop so they never block camera sightlines onto the walkable road.
3. **Mandatory 8-Direction Headless Physics Stress Probe**:
   - Drive `CharacterBody3D` at full speed (`5.5 m/s` for `>= 3.0s`) into all 8 compass directions in EVERY playable exploration scene and assert `min_y >= -0.10` (`ALL_PERIMETERS_SEALED=true`).
