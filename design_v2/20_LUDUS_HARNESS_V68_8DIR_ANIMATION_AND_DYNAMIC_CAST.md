# LUDUS-HARNESS `v6.8` — True 8-Direction Frame Animation Foundry, WebGL2 Atlas Packing & Story-Driven Dynamic Cast

> **Zero-Hack Universal Upgrade** addressing two recurring commercial-quality gaps in AI-generated 2.5D/HD-2D RPGs: (1) stiff single-pose horizontal-flip sliding locomotion, and (2) mechanical "4-hero conga line from second 0" templates that contradict story pacing.

## 1. True 8-Direction Multi-Frame SpriteFrames Foundry (`HD2D-8DIR-01`)
`design_v2/foundry/hd2d_spriteframes_foundry.py` supports two universal artist multi-direction sprite-sheet inputs:
- `--dir5-sheet <path> --dir-cols 4`: Ingests a **5-row (`S, SW, W, NW, N`) × N-column** pixel walk-cycle sheet on solid `#FF00FF`, automatically mirrors `SW→SE`, `W→E`, `NW→NE`, and synthesizes crisp 1px torso-breath `idle_<dir>` loops + real multi-frame `walk_<dir>` loops for all **8 compass directions (`s, sw, w, nw, n, ne, e, se`)** while keeping `idle`/`walk`/`attack`/`cast`/`hurt`/`victory` backwards-compatible.
- `--dir8-sheet <path> --dir-cols 4`: Ingests full 8-row asymmetrical directional sheets directly.
- **Bounded Projection-Valley Cutting**: Searches `±12%` around uniform cell divisions for the minimum foreground scanline so heads/weapons/feet never clip across adjacent rows.
- **1px Magenta Edge Despill**: Removes residual `.jpg` purple fringe pixels touching transparent alpha borders without eroding dark 1px outlines.
- **Uniform World-Height Normalization**: `HD2DAnimatedActor.create_from_frames(tres_path, px_size, target_world_height)` dynamically normalizes `pixel_size = target_world_height / frame_h` so wide-weapon characters whose atlases were scaled to fit `<= 4096px` render at identical on-screen scale to narrow-silhouette characters.

## 2. WebGL2 Compact 2D Atlas Cap (`HD2D-ATLAS-PACK-01`)
Stacking 22 animation rows (6 action + 8 directional idle + 8 directional walk) vertically can exceed `8192px`, breaking WebGL2 browsers (`MAX_TEXTURE_SIZE = 4096` on many mobile/WebGL contexts).
- `hd2d_spriteframes_foundry.py` automatically packs `> 10` animations into a **2-column strip atlas** and nearest-neighbor scales cell dimensions whenever `width > 4096` or `height > 4096`.
- `hd2d_godot_gate.py` enforces **`HD2D_ATLAS_EXCEEDS_WEBGL2_4096`** across all `*_anim_meta.json` files as a hard gate.

## 3. Cross-Renderer GPU Depth-Tested Behind-Wall Silhouette Outline (`HD2D-OCCLUDE-01`)
Never rely on hardcoded world bounding boxes (`_is_hero_occluded(pos)`) to show character silhouettes behind walls — they miss bridges, pillars, watchtowers, and trees, and fall out of sync with 8-direction animation frames.
- Embed a live frame-synced child quad directly inside `HD2DAnimatedActor.enable_occluded_silhouette()` using `render_mode unshaded, depth_test_disabled, depth_draw_never, cull_disabled` and `uniform sampler2D depth_tex : hint_depth_texture`.
- Convert raw depth to linear view distance using `#if CURRENT_RENDERER == RENDERER_COMPATIBILITY` (`ndc_z = raw_depth * 2.0 - 1.0`) vs Forward+ Reverse-Z (`ndc_z = raw_depth`), discarding any pixel not strictly behind an opaque 3D occluder (`frag_dist <= scene_dist + 0.14`).
- Sample the active `AtlasTexture` sub-region (`atlas_rect`) with 8-neighbor `2px` edge detection so **ONLY the occluded portion** of any 8-direction walking character glows with a razor-sharp warm golden outline — identically on Desktop Metal 4.0 and Browser WebAssembly WebGL2.

## 4. Storyboard-First Planning & Story-Driven Dynamic Party / POV Switching (`HD2D-POV-01`)
Never hardcode a 4-hero conga line into Act 1 when the story begins with a solitary protagonist or shifts POV mid-narrative:
1. **Read Source → Design Bible → Shot-by-Shot Storyboard First**: Author `docs/GAME_DESIGN_BIBLE.md` and `docs/STORYBOARD.md` (with camera pitch/FOV/DoF, lighting temp, 8-direction blocking, audio cues, and interactive triggers) before implementing gameplay scenes.
2. **Dynamic `active_party_ids` State Machine**: Drive overworld spawn, follow-train count, HUD roster, and battle combatants from a single authoritative `GameState.active_party_ids` array (`1` solo hero, `1` hero + `1` escort NPC, POV switch to a second protagonist, `2`-hero tactical showdown, and post-game free-roam reunion).
