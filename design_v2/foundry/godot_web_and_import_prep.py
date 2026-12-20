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
     (`<= 1.75x` mobile / `<= 2.0x` desktop) and touch-safe CSS (`touch-action: none;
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
  var cap = isMob ? 1.75 : 2.0;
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
#ludus-load-label { position: absolute; left: 0; right: 0; bottom: calc(10% + 26px); text-align: center; color: #e8dec8; font: 600 14px/1.4 -apple-system, BlinkMacSystemFont, 'PingFang SC', 'Noto Sans SC', sans-serif; letter-spacing: 0.04em; text-shadow: 0 1px 4px rgba(0,0,0,0.85); pointer-events: none; }
#ludus-retry-btn { display: none; margin-top: 14px; padding: 10px 22px; border-radius: 6px; border: 1px solid #d4af37; background: #1e2942; color: #f6ead4; font: 600 15px/1.2 -apple-system, BlinkMacSystemFont, 'PingFang SC', sans-serif; cursor: pointer; z-index: 2; }
</style>"""

BOOT_GUARD_SCRIPT = """<script id="ludus-boot-guard">
(function () {
  var KEY = 'ludus_boot_attempts_v1';
  var now = Date.now();
  var hist = [];
  try {
    hist = JSON.parse(sessionStorage.getItem(KEY) || '[]').filter(function (t) { return (now - t) < 45000; });
  } catch (_e) { hist = []; }
  window.__ludusClearBootGuard = function () {
    try { sessionStorage.removeItem(KEY); } catch (_e) {}
  };
  window.__ludusRecordBootAttempt = function () {
    hist.push(Date.now());
    try { sessionStorage.setItem(KEY, JSON.stringify(hist)); } catch (_e) {}
  };
  window.__ludusShouldHaltLoop = hist.length >= 2;
  window.addEventListener('DOMContentLoaded', function () {
    var cv = document.getElementById('canvas');
    if (cv) {
      cv.addEventListener('webglcontextlost', function (ev) {
        ev.preventDefault();
        ev.stopImmediatePropagation();
        var ov = document.getElementById('status');
        if (!ov) {
          ov = document.createElement('div');
          ov.id = 'status';
          ov.style.cssText = 'position:fixed;inset:0;background:#0d1322;display:flex;flex-direction:column;justify-content:center;align-items:center;z-index:9999;color:#e8dec8;padding:24px;text-align:center;';
          ov.innerHTML = '<div style="margin-bottom:14px;font:600 15px/1.5 -apple-system,sans-serif;">图形上下文被系统回收，请点击按钮重新载入画面。</div><button type="button" onclick="window.location.reload()" style="padding:10px 22px;border-radius:6px;border:1px solid #d4af37;background:#1e2942;color:#f6ead4;font:600 15px/1.2 -apple-system,sans-serif;cursor:pointer;">重新载入</button>';
          document.body.appendChild(ov);
        }
      }, true);
    }
  });
})();
</script>"""


def fix_env_texture_imports(godot_dir: Path) -> Dict[str, int]:
    """Enables mipmaps + normal/roughness import compression on all 3D environment `.png.import` files."""
    checked = 0
    updated = 0
    for rel in (("assets", "textures"), ("assets", "models")):
        d = godot_dir.joinpath(*rel)
        if not d.is_dir():
            continue
        for imp in sorted(d.rglob("*.png.import")):
            if any(part in ("sprites", "portraits", "ui", "cg", "icons", "backgrounds") for part in imp.parts):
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
    if 'id="ludus-boot-guard"' not in txt:
        txt = re.sub(r"(<head[^>]*>)", r"\1\n" + BOOT_GUARD_SCRIPT, txt, count=1, flags=re.IGNORECASE)
    if 'id="ludus-mobile-touch"' not in txt:
        txt = re.sub(r"(</head>)", MOBILE_TOUCH_CSS + r"\n\1", txt, count=1, flags=re.IGNORECASE)
    if 'id="ludus-load-label"' not in txt:
        txt = txt.replace(
            '<progress id="status-progress"></progress>',
            '<div id="ludus-load-label">正在准备引擎资源...</div>\n\t\t\t<progress id="status-progress"></progress>\n\t\t\t<button id="ludus-retry-btn" type="button">点击重新载入</button>',
            1,
        )
    if "ludus-progress-hook" not in txt and "engine.startGame({" in txt:
        txt = txt.replace(
            "setStatusMode('progress');\n\t\tengine.startGame({",
            """// ludus-progress-hook
		const loadLabel = document.getElementById('ludus-load-label');
		const retryBtn = document.getElementById('ludus-retry-btn');
		if (window.__ludusShouldHaltLoop) {
			if (loadLabel) { loadLabel.style.display = 'none'; }
			displayFailureNotice('检测到浏览器因内存限制连续中断载入，已暂停自动重试循环。\\n请关闭其他占用内存的标签页后点击下方按钮重试。');
			if (retryBtn) {
				retryBtn.style.display = 'inline-block';
				retryBtn.onclick = function () {
					if (window.__ludusClearBootGuard) { window.__ludusClearBootGuard(); }
					window.location.reload();
				};
			}
			return;
		}
		if (window.__ludusRecordBootAttempt) { window.__ludusRecordBootAttempt(); }
		let _ludusSawBytes = false;
		setStatusMode('progress');
		engine.startGame({""",
            1,
        )
        txt = txt.replace(
            """			'onProgress': function (current, total) {
				if (current > 0 && total > 0) {
					statusProgress.value = current;
					statusProgress.max = total;
				} else {
					statusProgress.removeAttribute('value');
					statusProgress.removeAttribute('max');
				}
			},
		}).then(() => {
			setStatusMode('hidden');""",
            """			'onProgress': function (current, total) {
				if (current > 0 && total > 0) {
					_ludusSawBytes = true;
					const clamped = Math.min(current, total);
					statusProgress.value = clamped;
					statusProgress.max = total;
					if (loadLabel) {
						const pct = Math.min(100, Math.floor((clamped / total) * 100));
						const curMb = (clamped / 1048576).toFixed(1);
						const totMb = (total / 1048576).toFixed(1);
						loadLabel.textContent = pct >= 99
							? ('正在挂载引擎与场景 (' + totMb + ' MB)...')
							: ('正在载入资源 ' + curMb + ' / ' + totMb + ' MB (' + pct + '%)');
					}
				} else if (!_ludusSawBytes) {
					statusProgress.removeAttribute('value');
					statusProgress.removeAttribute('max');
				}
			},
		}).then(() => {
			if (loadLabel) { loadLabel.textContent = '正在初始化首屏画面...'; }
			let _ludusHiddenDone = false;
			const _ludusFinishBoot = function () {
				if (_ludusHiddenDone) { return; }
				_ludusHiddenDone = true;
				if (window.__ludusClearBootGuard) { window.__ludusClearBootGuard(); }
				setStatusMode('hidden');
			};
			window.__ludusNotifyFirstFrame = _ludusFinishBoot;
			if (window.__ludusEarlyFirstFrame) { _ludusFinishBoot(); }
			else { setTimeout(_ludusFinishBoot, 3500); }""",
            1,
        )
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
