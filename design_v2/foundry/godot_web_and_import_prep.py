#!/usr/bin/env python3
"""
LUDUS-HARNESS v7.9 — Universal Godot 4.x Mipmap Import Fixer, Web Export Preset & HTML Mobile Hardener
(`foundry/godot_web_and_import_prep.py`)

Eliminates manual boilerplate across all Track-D HD-2D Godot projects:
  1. `--fix-imports <godot_dir>`: Patches all 3D environment `.png.import` files under
     `assets/textures/` & `assets/models/` (excluding 2D `sprites/`, `portraits/`, `ui/`) to
     `mipmaps/generate=true`, `compress/normal_map=1` for `*_normal`, and `roughness/mode=2` +
     `roughness/src_normal` for `*_roughness` (obeying `HD2D-TEX-AA-01`).
  2. `--ensure-web-preset <godot_dir>`: Creates a clean WebGL2 `export_presets.cfg` if missing.
  3. `--patch-web-html <index.html>`: Injects pre-boot `window.devicePixelRatio` cap
     (`<= 1.5x` mobile / `<= 1.75x` desktop) and touch-safe CSS (`touch-action: none;
     overscroll-behavior: none; viewport-fit: cover`) obeying `HD2D-MOBILE-PERF-01`.
"""
from __future__ import annotations

import argparse
import re
from pathlib import Path
from typing import Dict


DEFAULT_WEB_EXPORT_PRESETS = """[preset.0]

name="Web"
platform="Web"
runnable=true
advanced_options=false
dedicated_server=false
custom_features=""
export_filter="all_resources"
include_filter=""
exclude_filter=""
export_path="../dist/web/index.html"
patches=PackedStringArray()
encryption_include_filters=""
encryption_exclude_filters=""
seed=0
encrypt_pck=false
encrypt_directory=false
script_export_mode=2

[preset.0.options]

custom_template/debug=""
custom_template/release=""
variant/extensions_support=false
variant/thread_support=false
vram_texture_compression/for_desktop=true
vram_texture_compression/for_mobile=true
html/export_icon=true
html/custom_html_shell=""
html/head_include=""
html/canvas_resize_policy=2
html/focus_canvas_on_start=true
html/experimental_virtual_keyboard=false
progressive_web_app/enabled=false
progressive_web_app/ensure_cross_origin_isolation_headers=true
"""

DPR_CAP_SCRIPT = """<script id="ludus-dpr-cap">
(function () {
  var isMob = /iPhone|iPad|iPod|Android|Mobile/i.test(navigator.userAgent || '') || (window.innerWidth <= 960 && ('ontouchstart' in window || navigator.maxTouchPoints > 0));
  var cap = isMob ? 1.25 : 1.65;
  var orig = Number(window.devicePixelRatio || 1);
  if (orig > cap) {
    try {
      Object.defineProperty(window, 'devicePixelRatio', { get: function () { return cap; }, configurable: true });
    } catch (_e) {}
  }
})();
</script>"""

MOBILE_TOUCH_CSS = """<style id="ludus-mobile-touch">
html, body, #canvas { touch-action: none; overscroll-behavior: none; -webkit-user-select: none; user-select: none; -webkit-touch-callout: none; }
</style>"""


def fix_env_texture_imports(godot_dir: Path) -> Dict[str, int]:
    """Enables mipmaps + normal/roughness import compression on all 3D environment `.png.import` files."""
    checked = 0
    updated = 0
    for rel in (("assets", "textures"), ("assets", "models")):
        d = godot_dir.joinpath(*rel)
        if not d.is_dir():
            continue
        for imp in sorted(d.rglob("*.png.import")):
            if any(part in ("sprites", "portraits", "ui") for part in imp.parts):
                continue
            checked += 1
            txt = imp.read_text(encoding="utf-8", errors="ignore")
            orig = txt
            txt = re.sub(r"mipmaps/generate\s*=\s*false", "mipmaps/generate=true", txt)
            if imp.name.endswith("_normal.png.import"):
                txt = re.sub(r"compress/normal_map\s*=\s*\d+", "compress/normal_map=1", txt)
            elif imp.name.endswith("_roughness.png.import"):
                txt = re.sub(r"roughness/mode\s*=\s*\d+", "roughness/mode=2", txt)
                norm_peer = imp.with_name(imp.name.replace("_roughness.png.import", "_normal.png"))
                if norm_peer.exists():
                    rel_p = norm_peer.relative_to(godot_dir).as_posix()
                    txt = re.sub(r'roughness/src_normal\s*=\s*"[^"]*"', f'roughness/src_normal="res://{rel_p}"', txt)
            if txt != orig:
                imp.write_text(txt, encoding="utf-8")
                updated += 1
    return {"checked": checked, "updated": updated}


def ensure_web_export_preset(godot_dir: Path) -> bool:
    preset_path = godot_dir / "export_presets.cfg"
    if preset_path.is_file():
        return False
    preset_path.write_text(DEFAULT_WEB_EXPORT_PRESETS, encoding="utf-8")
    return True


def patch_web_html(html_path: Path) -> bool:
    """Injects pre-boot DPR cap + viewport-fit=cover + touch-action CSS idempotently into exported index.html."""
    if not html_path.is_file():
        raise FileNotFoundError(html_path)
    txt = html_path.read_text(encoding="utf-8", errors="ignore")
    orig = txt
    # Ensure viewport-fit=cover
    if "viewport-fit=cover" not in txt:
        txt = re.sub(
            r'(<meta\s+name=["\']viewport["\']\s+content=["\'])([^"\']*)(["\'])',
            lambda m: f"{m.group(1)}{m.group(2)}, viewport-fit=cover{m.group(3)}",
            txt,
            count=1,
            flags=re.IGNORECASE,
        )
    if 'id="ludus-dpr-cap"' not in txt:
        txt = re.sub(r"(<head[^>]*>)", r"\1\n" + DPR_CAP_SCRIPT, txt, count=1, flags=re.IGNORECASE)
    if 'id="ludus-mobile-touch"' not in txt:
        txt = re.sub(r"(</head>)", MOBILE_TOUCH_CSS + r"\n\1", txt, count=1, flags=re.IGNORECASE)
    if txt != orig:
        html_path.write_text(txt, encoding="utf-8")
        return True
    return False


def main() -> int:
    ap = argparse.ArgumentParser(description="LUDUS-HARNESS v7.9 Godot 4 Mipmap Import & Web Export Prep Tool")
    ap.add_argument("--fix-imports", type=Path, default=None, help="Path to godot_project/ directory to fix 3D .png.import mipmaps")
    ap.add_argument("--ensure-web-preset", type=Path, default=None, help="Path to godot_project/ directory to ensure Web export_presets.cfg")
    ap.add_argument("--patch-web-html", type=Path, default=None, help="Path to exported dist/web/index.html to inject DPR cap & touch CSS")
    args = ap.parse_args()
    if args.fix_imports is not None:
        res = fix_env_texture_imports(args.fix_imports)
        print(f"MIPMAP_IMPORTS_FIXED: checked={res['checked']} updated={res['updated']}")
    if args.ensure_web_preset is not None:
        created = ensure_web_export_preset(args.ensure_web_preset)
        print(f"WEB_EXPORT_PRESET_CREATED={created}")
    if args.patch_web_html is not None:
        patched = patch_web_html(args.patch_web_html)
        print(f"WEB_HTML_PATCHED={patched} path={args.patch_web_html}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
