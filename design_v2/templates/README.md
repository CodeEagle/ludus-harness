# Deprecated: Canonical Godot 4 Runtime Kits & Shaders Moved

All stale duplicate `.gd` and `.gdshader` files that previously lived in `design_v2/templates/` were removed in **LUDUS-HARNESS `v8.15`** to maintain a single source of truth.

## Canonical Locations

- **10 Godot 4 Runtime Kits (`.gd`)**: [`../runtime/godot/`](../runtime/godot/)
- **17 WebGL2-Safe Shaders (`.gdshader`)**: [`../runtime/godot/shaders/`](../runtime/godot/shaders/)

## Syncing Into a Project

Use the unified CLI to copy and verify all 10 runtime scripts and 17 shaders into any Godot 4 project:

```bash
python3 -m ludus sync-godot-kits --godot-dir <godot_project>
```
