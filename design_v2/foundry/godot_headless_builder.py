#!/usr/bin/env python3
"""
LUDUS-HARNESS v8.11 — Universal Zero-Editor Godot 4.x Headless Importer & WebGL2 PCK v4 Builder
(`foundry/godot_headless_builder.py`)

Eliminates Godot Editor `--import` / `--export-release` hangs (e.g. macOS FUSE/SMB mounted-volume stalls
or headless CI containers without EditorFileSystem) by building 100% native Godot 4.x imported binaries
and standalone WebGL2 `dist/web/` bundles using pure Python + Godot Runtime (`--headless --script`):

  1. `.godot/global_script_class_cache.cfg`: scans `class_name` / `extends` across `scripts/**/*.gd`.
  2. `.png` -> `.godot/imported/<name>.png-<md5>.ctex` (`GST2` v1 lossless PNG mipmap chain for 3D env
     textures & HD illustrated `portraits/` >= 192px; single crisp mip for 2D `sprites/` & `ui/`) + `.png.import` compliant with
     `HD2D-TEX-AA-01` (`mipmaps/generate=true`, `compress/normal_map=1`, `roughness/mode=2`).
  3. `.glb` -> `.godot/imported/<name>.glb-<md5>.scn` + `.glb.import` via Godot Runtime `GLTFDocument`
     (auto-building `-col` and `-colonly` `StaticBody3D` trimesh colliders identical to Godot Editor).
  4. `.ttf`/`.ttc`/`.otf` -> `.godot/imported/<name>-<md5>.res` (`FontFile`) + `.import`.
  5. Optional `--export-web <dist_web_dir>`: unpacks Godot 4.x `web_nothreads_release.zip`, writes PCK v4
     `index.pck`, fills `$GODOT_CONFIG` with exact `fileSizes`, and patches mobile DPR cap + touch CSS.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import fnmatch
import hashlib
import io
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

from PIL import Image

# Godot 4 GST2 CompressedTexture2D format bits & Image::Format enums
FORMAT_BIT_HAS_MIPMAPS = 1 << 23
DATA_FORMAT_PNG = 1
DATA_FORMAT_WEBP = 2
IMG_FORMAT_RGB8 = 4
IMG_FORMAT_RGBA8 = 5
BUILDER_FORMAT_MARKER = ".ludus_builder_v837_webp_audio"
AUDIO_OGG_THRESHOLD_BYTES = 140_000

RUNTIME_IMPORT_GDSCRIPT = r'''extends SceneTree

func _init() -> void:
	var args := OS.get_cmdline_user_args()
	var manifest_path := ""
	if args.size() > 0:
		manifest_path = args[0]
	if manifest_path.is_empty() or not FileAccess.file_exists(manifest_path):
		push_error("LUDUS_IMPORT: missing manifest json")
		quit(2)
		return

	var raw := FileAccess.get_file_as_string(manifest_path)
	var data = JSON.parse_string(raw)
	if typeof(data) != TYPE_DICTIONARY:
		push_error("LUDUS_IMPORT: invalid manifest json")
		quit(2)
		return

	var glb_list: Array = data.get("glbs", [])
	for item in glb_list:
		var abs_in: String = String(item["abs_in"])
		var res_out: String = String(item["res_out"])
		var gltf := GLTFDocument.new()
		var st := GLTFState.new()
		var err := gltf.append_from_file(abs_in, st)
		if err != OK:
			push_error("LUDUS_IMPORT GLB failed (%d): %s" % [err, abs_in])
			quit(3)
			return
		var root := gltf.generate_scene(st)
		if root == null:
			push_error("LUDUS_IMPORT GLB null scene: %s" % abs_in)
			quit(3)
			return
		_process_col_suffixes(root)
		_assign_owners(root, root)
		var ps := PackedScene.new()
		var perr := ps.pack(root)
		if perr != OK:
			push_error("LUDUS_IMPORT pack failed (%d): %s" % [perr, res_out])
			quit(3)
			return
		var serr := ResourceSaver.save(ps, res_out, ResourceSaver.FLAG_COMPRESS)
		root.free()
		if serr != OK:
			push_error("LUDUS_IMPORT save scn failed (%d): %s" % [serr, res_out])
			quit(3)
			return

	var font_list: Array = data.get("fonts", [])
	for fitem in font_list:
		var abs_f: String = String(fitem["abs_in"])
		var res_f: String = String(fitem["res_out"])
		var ff := FontFile.new()
		var ferr := ff.load_dynamic_font(abs_f)
		if ferr != OK:
			push_error("LUDUS_IMPORT FontFile failed (%d): %s" % [ferr, abs_f])
			quit(4)
			return
		var fserr := ResourceSaver.save(ff, res_f, ResourceSaver.FLAG_COMPRESS)
		if fserr != OK:
			push_error("LUDUS_IMPORT save font failed (%d): %s" % [fserr, res_f])
			quit(4)
			return

	var ogg_list: Array = data.get("audio_ogg", [])
	for oitem in ogg_list:
		var abs_o: String = String(oitem["abs_in"])
		var res_o: String = String(oitem["res_out"])
		var ogg := AudioStreamOggVorbis.load_from_file(abs_o)
		if ogg == null:
			push_error("LUDUS_IMPORT OggVorbis failed: %s" % abs_o)
			quit(5)
			return
		var oserr := ResourceSaver.save(ogg, res_o, ResourceSaver.FLAG_COMPRESS)
		if oserr != OK:
			push_error("LUDUS_IMPORT save oggvorbisstr failed (%d): %s" % [oserr, res_o])
			quit(5)
			return

	var wav_list: Array = data.get("audio_wav", [])
	for witem in wav_list:
		var abs_w: String = String(witem["abs_in"])
		var res_w: String = String(witem["res_out"])
		var wav := AudioStreamWAV.load_from_file(abs_w)
		if wav == null:
			push_error("LUDUS_IMPORT AudioStreamWAV failed: %s" % abs_w)
			quit(6)
			return
		var wserr := ResourceSaver.save(wav, res_w, ResourceSaver.FLAG_COMPRESS)
		if wserr != OK:
			push_error("LUDUS_IMPORT save sample failed (%d): %s" % [wserr, res_w])
			quit(6)
			return

	print("LUDUS_RUNTIME_IMPORT_OK glbs=%d fonts=%d ogg=%d wav=%d" % [glb_list.size(), font_list.size(), ogg_list.size(), wav_list.size()])
	quit(0)


func _process_col_suffixes(node: Node) -> void:
	var children := node.get_children()
	for ch in children:
		_process_col_suffixes(ch)
	if node is MeshInstance3D:
		var mi := node as MeshInstance3D
		if mi.name.ends_with("-colonly"):
			mi.create_trimesh_collision()
			var parent := mi.get_parent()
			if parent != null:
				for sub in mi.get_children():
					if sub is StaticBody3D:
						var sb := sub as StaticBody3D
						sb.name = mi.name.replace("-colonly", "_colbody")
						mi.remove_child(sb)
						parent.add_child(sb)
						sb.transform = mi.transform
			mi.get_parent().remove_child(mi)
			mi.free()
		elif mi.name.ends_with("-col"):
			mi.create_trimesh_collision()


func _assign_owners(node: Node, owner_root: Node) -> void:
	for ch in node.get_children():
		ch.owner = owner_root
		_assign_owners(ch, owner_root)
'''


def _res_md5(rel_posix: str) -> str:
    return hashlib.md5(f"res://{rel_posix}".encode("utf-8")).hexdigest()


def _is_env_3d_png(rel_posix: str) -> bool:
    parts = Path(rel_posix).parts
    if any(p in ("sprites", "portraits", "ui", "cg", "icons", "backgrounds") for p in parts):
        return False
    return len(parts) >= 2 and parts[0] == "assets" and parts[1] in ("textures", "models")


def _is_painted_illustration_png(rel_posix: str, filename: str) -> bool:
    """True for painted illustrations (lossy high-quality WebP); False for pixel art/PBR (bit-exact lossless WebP)."""
    lower_rel = rel_posix.lower()
    lower_name = filename.lower()
    if "/cg/" in lower_rel or "/ui/" in lower_rel or "/backgrounds/" in lower_rel:
        return True
    if "/portraits/" in lower_rel and lower_name.startswith("bust_"):
        return True
    if lower_name.startswith("bg_horizon_"):
        return True
    return False


def compile_png_to_ctex(
    src_png: Path,
    out_ctex: Path,
    generate_mipmaps: bool,
    lossy_webp: bool = False,
    webp_quality: int = 82,
) -> Tuple[int, int, int]:
    """Writes a Godot 4.x `GST2` v1 CompressedTexture2D (`DATA_FORMAT_WEBP`, raw RIFF/WEBP bytes)."""
    im = Image.open(src_png)
    has_alpha = im.mode in ("RGBA", "LA", "PA") or (im.mode == "P" and "transparency" in im.info)
    im = im.convert("RGBA" if has_alpha else "RGB")
    w, h = im.size
    img_fmt = IMG_FORMAT_RGBA8 if has_alpha else IMG_FORMAT_RGB8

    levels: List[Image.Image] = [im]
    if generate_mipmaps:
        cw, ch = w, h
        cur = im
        while cw > 1 or ch > 1:
            cw = max(1, cw // 2)
            ch = max(1, ch // 2)
            cur = cur.resize((cw, ch), Image.Resampling.LANCZOS)
            levels.append(cur)

    df = FORMAT_BIT_HAS_MIPMAPS if (generate_mipmaps and len(levels) > 1) else 0
    mip_count = len(levels) - 1  # Godot stores additional mipmaps beyond level 0

    buf = bytearray()
    # 52-byte GST2 header matching Godot 4.x CompressedTexture2D::_load_data
    buf.extend(
        struct.pack(
            "<4sIIIIIIIIIHHII",
            b"GST2",
            1,          # version
            w,          # width
            h,          # height
            df,         # flags
            0xFFFFFFFF, # mipmap_limit
            0, 0, 0,    # reserved[3]
            DATA_FORMAT_WEBP,
            w,          # mip0 width (uint16)
            h,          # mip0 height (uint16)
            mip_count,
            img_fmt,
        )
    )
    for lvl in levels:
        bio = io.BytesIO()
        if lossy_webp:
            lvl.save(bio, format="WEBP", quality=webp_quality, method=4)
        else:
            lvl.save(bio, format="WEBP", lossless=True, exact=True, method=4)
        # Godot 4 DATA_FORMAT_WEBP expects raw RIFF....WEBP bytes directly (no 4-byte prefix).
        payload = bio.getvalue()
        buf.extend(struct.pack("<I", len(payload)))
        buf.extend(payload)

    out_ctex.parent.mkdir(parents=True, exist_ok=True)
    out_ctex.write_bytes(buf)
    return w, h, len(levels)


def generate_global_script_class_cache(godot_dir: Path) -> int:
    """Builds `.godot/global_script_class_cache.cfg` by scanning `class_name` in all `.gd` files."""
    entries: List[Dict[str, str]] = []
    cn_re = re.compile(r"^\s*class_name\s+(\w+)", re.M)
    ex_re = re.compile(r"^\s*extends\s+(\w+)", re.M)
    for gd in sorted(godot_dir.rglob("*.gd")):
        if ".godot" in gd.parts:
            continue
        txt = gd.read_text(encoding="utf-8", errors="ignore")
        cm = cn_re.search(txt)
        if not cm:
            continue
        em = ex_re.search(txt)
        base = em.group(1) if em else "RefCounted"
        rel = gd.relative_to(godot_dir).as_posix()
        entries.append({"base": base, "class": cm.group(1), "path": f"res://{rel}"})

    entries.sort(key=lambda e: e["class"])
    blocks = []
    for e in entries:
        blocks.append(
            '{\n'
            f'"base": &"{e["base"]}",\n'
            f'"class": &"{e["class"]}",\n'
            '"icon": "",\n'
            '"is_abstract": false,\n'
            '"is_tool": false,\n'
            '"language": &"GDScript",\n'
            f'"path": "{e["path"]}"\n'
            '}'
        )
    cfg_path = godot_dir / ".godot" / "global_script_class_cache.cfg"
    cfg_path.parent.mkdir(parents=True, exist_ok=True)
    cfg_path.write_text("list=[" + ", ".join(blocks) + "]\n", encoding="utf-8")
    return len(entries)


def resolve_godot_bin(explicit: Optional[str] = None) -> str:
    """Resolves the Godot 4.x CLI binary across macOS, Linux, and Windows."""
    if explicit and explicit.strip() and explicit.strip().lower() != "auto":
        return explicit.strip()
    env_bin = os.environ.get("GODOT_BIN", "").strip()
    if env_bin:
        return env_bin
    for name in ("godot", "godot4"):
        found = shutil.which(name)
        if found:
            return found
    for candidate in (
        "/opt/homebrew/bin/godot",
        "/usr/local/bin/godot",
        "/Applications/Godot.app/Contents/MacOS/Godot",
    ):
        try:
            if Path(candidate).is_file():
                return candidate
        except OSError:
            continue
    return "godot"


def build_headless_imports(godot_dir: Path, godot_bin: str = "auto") -> Dict[str, int]:
    """Generates `.godot/global_script_class_cache.cfg`, WebP `.ctex`, `.scn`, `.res`, `.oggvorbisstr`/`.sample`, and `.import` files."""
    resolved_godot_bin = resolve_godot_bin(godot_bin)
    godot_dir = godot_dir.resolve()
    imported_dir = godot_dir / ".godot" / "imported"
    imported_dir.mkdir(parents=True, exist_ok=True)
    marker_path = imported_dir / BUILDER_FORMAT_MARKER
    force_ctex_rebuild = not marker_path.is_file()

    class_count = generate_global_script_class_cache(godot_dir)
    active_imported: Set[str] = {BUILDER_FORMAT_MARKER}

    png_jobs: List[Tuple[Path, Path, bool, bool, str, str, int, int, str]] = []
    for png in sorted(godot_dir.rglob("*.png")):
        if ".godot" in png.parts or "raw" in png.parts:
            continue
        rel = png.relative_to(godot_dir).as_posix()
        h = _res_md5(rel)
        is_3d = _is_env_3d_png(rel)
        is_portrait_hd = False
        if "portraits" in png.parts:
            try:
                with Image.open(png) as _pim:
                    is_portrait_hd = max(_pim.size) >= 192
            except Exception:
                is_portrait_hd = False
        want_mips = is_3d or is_portrait_hd
        lossy = _is_painted_illustration_png(rel, png.name)
        ctex_name = f"{png.name}-{h}.ctex"
        ctex_path = imported_dir / ctex_name
        active_imported.add(ctex_name)

        norm_mode = 1 if (is_3d and png.name.endswith("_normal.png")) else 0
        rough_mode = 2 if (is_3d and png.name.endswith("_roughness.png")) else 0
        rough_src = ""
        if rough_mode == 2:
            norm_peer = png.with_name(png.name.replace("_roughness.png", "_normal.png"))
            if norm_peer.exists():
                rough_src = f"res://{norm_peer.relative_to(godot_dir).as_posix()}"

        png_jobs.append((png, ctex_path, want_mips, lossy, rel, ctex_name, norm_mode, rough_mode, rough_src))

    def _run_png_job(job: Tuple[Path, Path, bool, bool, str, str, int, int, str]) -> None:
        png, ctex_path, want_mips, lossy, rel, ctex_name, norm_mode, rough_mode, rough_src = job
        need_build = (
            force_ctex_rebuild
            or not ctex_path.is_file()
            or ctex_path.stat().st_size == 0
            or ctex_path.stat().st_mtime_ns < png.stat().st_mtime_ns
        )
        if need_build:
            compile_png_to_ctex(png, ctex_path, generate_mipmaps=want_mips, lossy_webp=lossy, webp_quality=82)
        imp_txt = (
            "[remap]\n\n"
            'importer="texture"\n'
            'type="CompressedTexture2D"\n'
            f'path="res://.godot/imported/{ctex_name}"\n'
            'metadata={\n"vram_texture": false\n}\n\n'
            "[deps]\n\n"
            f'source_file="res://{rel}"\n'
            f'dest_files=["res://.godot/imported/{ctex_name}"]\n\n'
            "[params]\n\n"
            f"compress/mode={1 if lossy else 0}\n"
            f"compress/normal_map={norm_mode}\n"
            f"mipmaps/generate={'true' if want_mips else 'false'}\n"
            f"roughness/mode={rough_mode}\n"
            f'roughness/src_normal="{rough_src}"\n'
        )
        imp_path = png.with_name(png.name + ".import")
        if not imp_path.is_file() or imp_path.read_text(encoding="utf-8", errors="ignore") != imp_txt:
            imp_path.write_text(imp_txt, encoding="utf-8")

    with ThreadPoolExecutor(max_workers=min(8, max(1, os.cpu_count() or 4))) as pool:
        list(pool.map(_run_png_job, png_jobs))
    png_count = len(png_jobs)

    glbs: List[Dict[str, str]] = []
    glbs_to_build: List[Dict[str, str]] = []
    for glb in sorted(godot_dir.rglob("*.glb")):
        if ".godot" in glb.parts:
            continue
        rel = glb.relative_to(godot_dir).as_posix()
        h = _res_md5(rel)
        scn_name = f"{glb.name}-{h}.scn"
        scn_path = imported_dir / scn_name
        active_imported.add(scn_name)
        item = {"rel": rel, "abs_in": str(glb), "res_out": f"res://.godot/imported/{scn_name}", "scn_name": scn_name}
        glbs.append(item)
        if not scn_path.is_file() or scn_path.stat().st_size == 0 or scn_path.stat().st_mtime_ns < glb.stat().st_mtime_ns:
            glbs_to_build.append(item)

    fonts: List[Dict[str, str]] = []
    fonts_to_build: List[Dict[str, str]] = []
    for ext in ("*.ttf", "*.ttc", "*.otf"):
        for fnt in sorted(godot_dir.rglob(ext)):
            if ".godot" in fnt.parts:
                continue
            rel = fnt.relative_to(godot_dir).as_posix()
            h = _res_md5(rel)
            res_name = f"{fnt.name}-{h}.res"
            res_path = imported_dir / res_name
            active_imported.add(res_name)
            fitem = {"rel": rel, "abs_in": str(fnt), "res_out": f"res://.godot/imported/{res_name}", "res_name": res_name}
            fonts.append(fitem)
            if not res_path.is_file() or res_path.stat().st_size == 0 or res_path.stat().st_mtime_ns < fnt.stat().st_mtime_ns:
                fonts_to_build.append(fitem)

    ffmpeg_bin = shutil.which("ffmpeg")
    audio_items: List[Dict[str, str]] = []
    audio_ogg_to_build: List[Dict[str, str]] = []
    audio_wav_to_build: List[Dict[str, str]] = []
    tmp_ogg_dir = Path(tempfile.mkdtemp(prefix="ludus_ogg_"))
    try:
        ogg_transcode_jobs: List[Tuple[Path, Path, Dict[str, str]]] = []
        for wav in sorted(godot_dir.rglob("*.wav")):
            if ".godot" in wav.parts or "raw" in wav.parts:
                continue
            rel = wav.relative_to(godot_dir).as_posix()
            h = _res_md5(rel)
            use_ogg = bool(ffmpeg_bin) and wav.stat().st_size >= AUDIO_OGG_THRESHOLD_BYTES
            if use_ogg:
                dest_name = f"{wav.name}-{h}.oggvorbisstr"
                dest_path = imported_dir / dest_name
                active_imported.add(dest_name)
                aitem = {
                    "rel": rel,
                    "dest_name": dest_name,
                    "importer": "oggvorbisstr",
                    "type": "AudioStreamOggVorbis",
                }
                audio_items.append(aitem)
                if not dest_path.is_file() or dest_path.stat().st_size == 0 or dest_path.stat().st_mtime_ns < wav.stat().st_mtime_ns:
                    tmp_ogg = tmp_ogg_dir / f"{h}.ogg"
                    ogg_transcode_jobs.append(
                        (wav, tmp_ogg, {"abs_in": str(tmp_ogg), "res_out": f"res://.godot/imported/{dest_name}"})
                    )
            else:
                dest_name = f"{wav.name}-{h}.sample"
                dest_path = imported_dir / dest_name
                active_imported.add(dest_name)
                aitem = {
                    "rel": rel,
                    "dest_name": dest_name,
                    "importer": "wav",
                    "type": "AudioStreamWAV",
                }
                audio_items.append(aitem)
                if not dest_path.is_file() or dest_path.stat().st_size == 0 or dest_path.stat().st_mtime_ns < wav.stat().st_mtime_ns:
                    audio_wav_to_build.append({"abs_in": str(wav), "res_out": f"res://.godot/imported/{dest_name}"})

        if ogg_transcode_jobs and ffmpeg_bin:
            def _transcode_ogg(job: Tuple[Path, Path, Dict[str, str]]) -> Dict[str, str]:
                src_wav, out_ogg, entry = job
                proc = subprocess.run(
                    [ffmpeg_bin, "-y", "-i", str(src_wav), "-ac", "2", "-strict", "-2", "-c:a", "vorbis", "-b:a", "64k", str(out_ogg)],
                    capture_output=True,
                    text=True,
                    timeout=30,
                )
                if proc.returncode != 0 or not out_ogg.is_file():
                    raise RuntimeError(f"ffmpeg vorbis failed for {src_wav}: {proc.stderr[-300:]}")
                return entry

            with ThreadPoolExecutor(max_workers=min(8, max(1, os.cpu_count() or 4))) as pool:
                audio_ogg_to_build = list(pool.map(_transcode_ogg, ogg_transcode_jobs))

        if glbs_to_build or fonts_to_build or audio_ogg_to_build or audio_wav_to_build:
            script_path = godot_dir / ".godot" / "_ludus_headless_import.gd"
            manifest_path = godot_dir / ".godot" / "_ludus_headless_manifest.json"
            script_path.write_text(RUNTIME_IMPORT_GDSCRIPT, encoding="utf-8")
            manifest_path.write_text(
                json.dumps(
                    {
                        "glbs": glbs_to_build,
                        "fonts": fonts_to_build,
                        "audio_ogg": audio_ogg_to_build,
                        "audio_wav": audio_wav_to_build,
                    },
                    indent=2,
                ),
                encoding="utf-8",
            )
            try:
                proc = subprocess.run(
                    [resolved_godot_bin, "--headless", "--path", str(godot_dir), "--script", str(script_path), "--", str(manifest_path)],
                    capture_output=True,
                    text=True,
                    timeout=180,
                )
                if proc.returncode != 0:
                    raise RuntimeError(f"Runtime import failed (rc={proc.returncode}):\n{proc.stdout}\n{proc.stderr}")
            finally:
                script_path.unlink(missing_ok=True)
                manifest_path.unlink(missing_ok=True)
    finally:
        shutil.rmtree(tmp_ogg_dir, ignore_errors=True)

    for item in glbs:
        rel = item["rel"]
        scn_name = item["scn_name"]
        imp_txt = (
            "[remap]\n\n"
            'importer="scene"\n'
            "importer_version=1\n"
            'type="PackedScene"\n'
            f'path="res://.godot/imported/{scn_name}"\n\n'
            "[deps]\n\n"
            f'source_file="res://{rel}"\n'
            f'dest_files=["res://.godot/imported/{scn_name}"]\n\n'
            "[params]\n\n"
            "nodes/use_name_suffixes=true\n"
        )
        imp_p = godot_dir / (rel + ".import")
        if not imp_p.is_file() or imp_p.read_text(encoding="utf-8", errors="ignore") != imp_txt:
            imp_p.write_text(imp_txt, encoding="utf-8")

    for fitem in fonts:
        rel = fitem["rel"]
        res_name = fitem["res_name"]
        imp_txt = (
            "[remap]\n\n"
            'importer="font_data_dynamic"\n'
            'type="FontFile"\n'
            f'path="res://.godot/imported/{res_name}"\n\n'
            "[deps]\n\n"
            f'source_file="res://{rel}"\n'
            f'dest_files=["res://.godot/imported/{res_name}"]\n\n'
            "[params]\n\n"
            "compress=true\n"
        )
        imp_p = godot_dir / (rel + ".import")
        if not imp_p.is_file() or imp_p.read_text(encoding="utf-8", errors="ignore") != imp_txt:
            imp_p.write_text(imp_txt, encoding="utf-8")

    for aitem in audio_items:
        rel = aitem["rel"]
        dest_name = aitem["dest_name"]
        imp_txt = (
            "[remap]\n\n"
            f'importer="{aitem["importer"]}"\n'
            f'type="{aitem["type"]}"\n'
            f'path="res://.godot/imported/{dest_name}"\n\n'
            "[deps]\n\n"
            f'source_file="res://{rel}"\n'
            f'dest_files=["res://.godot/imported/{dest_name}"]\n'
        )
        imp_p = godot_dir / (rel + ".import")
        if not imp_p.is_file() or imp_p.read_text(encoding="utf-8", errors="ignore") != imp_txt:
            imp_p.write_text(imp_txt, encoding="utf-8")

    pruned_orphans = 0
    for existing in list(imported_dir.iterdir()):
        if existing.is_file() and existing.name not in active_imported:
            existing.unlink(missing_ok=True)
            pruned_orphans += 1
    marker_path.write_text("v837_webp_audio_ok\n", encoding="utf-8")

    return {
        "classes": class_count,
        "pngs": png_count,
        "glbs": len(glbs),
        "fonts": len(fonts),
        "audio": len(audio_items),
        "pruned_orphans": pruned_orphans,
    }


def _align(val: int, boundary: int = 16) -> int:
    rem = val % boundary
    return val if rem == 0 else val + (boundary - rem)


def _find_web_template_zip(explicit: Optional[Path] = None) -> Path:
    if explicit is not None and explicit.is_file():
        return explicit
    env_zip = os.environ.get("GODOT_WEB_TEMPLATE_ZIP", "").strip()
    if env_zip:
        env_path = Path(env_zip).expanduser()
        if env_path.is_file():
            return env_path

    template_bases: List[Path] = [
        Path.home() / "Library" / "Application Support" / "Godot" / "export_templates",
        Path.home() / ".local" / "share" / "godot" / "export_templates",
    ]
    appdata = os.environ.get("APPDATA", "").strip()
    if appdata:
        template_bases.append(Path(appdata) / "Godot" / "export_templates")

    candidates: List[Path] = [
        base / "4.8.stable" / "web_nothreads_release.zip"
        for base in template_bases
    ]
    for base in template_bases:
        if base.is_dir():
            for z in sorted(base.glob("4.*/web_nothreads_release.zip"), reverse=True):
                candidates.append(z)
    for c in candidates:
        if c.is_file():
            return c
    raise FileNotFoundError("Godot 4.x web_nothreads_release.zip export template not found.")


def _infer_template_godot_version(template_zip: Optional[Path]) -> Tuple[int, int, int]:
    """Infers (major, minor, patch) from the template parent folder (e.g. `4.3.stable`, `4.4.1.stable`, `4.8.rc1`)."""
    if template_zip is not None:
        parent_name = template_zip.parent.name
        m = re.match(r"^(\d+)\.(\d+)(?:\.(\d+))?(?:$|[.\-_a-zA-Z].*)", parent_name)
        if m:
            return (int(m.group(1)), int(m.group(2)), int(m.group(3) or 0))
    return (4, 8, 0)


def _write_pck_v4_from_files(
    files: Dict[str, bytes],
    out_pck: Path,
    godot_version: Tuple[int, int, int] = (4, 8, 0),
) -> Tuple[int, int]:
    """Writes a Godot 4.x PCK v4 (`flags=2, file_base=112`) from an in-memory `{rel_path: bytes}` map."""
    out = bytearray(112)
    entries: List[Tuple[str, int, int, bytes]] = []
    file_base = 112

    for path in sorted(files.keys()):
        data = files[path]
        pad = _align(len(out), 16) - len(out)
        if pad:
            out.extend(b"\x00" * pad)
        rel_ofs = len(out) - file_base
        out.extend(data)
        entries.append((path, rel_ofs, len(data), hashlib.md5(data).digest()))

    pad = _align(len(out), 16) - len(out)
    if pad:
        out.extend(b"\x00" * pad)
    dir_ofs = len(out)

    out.extend(struct.pack("<I", len(entries)))
    for path, rel_ofs, sz, md5_b in entries:
        pb = path.encode("utf-8") + b"\x00"
        ppad = (4 - (len(pb) % 4)) % 4
        pb += b"\x00" * ppad
        out.extend(struct.pack("<I", len(pb)))
        out.extend(pb)
        out.extend(struct.pack("<QQ16sI", rel_ofs, sz, md5_b, 0))

    maj, min_v, patch = godot_version
    struct.pack_into("<4sIIIIIQQ", out, 0, b"GDPC", 4, maj, min_v, patch, 2, file_base, dir_ofs)

    out_pck.parent.mkdir(parents=True, exist_ok=True)
    tmp_p = out_pck.with_suffix(".pck.tmp")
    tmp_p.write_bytes(out)
    os.replace(tmp_p, out_pck)
    return len(entries), len(out)


def _matches_any_pattern(rel_path: str, patterns: List[str]) -> bool:
    for pat in patterns:
        p = str(pat).strip()
        if not p:
            continue
        if p.startswith("res://"):
            p = p[6:]
        if p.endswith("/"):
            if rel_path.startswith(p):
                return True
        elif any(ch in p for ch in "*?["):
            if fnmatch.fnmatch(rel_path, p):
                return True
        elif rel_path == p:
            return True
    return False


def _collect_logical_assets(godot_dir: Path) -> Tuple[Dict[str, List[str]], Dict[str, List[str]]]:
    """Maps every logical source `rel_path` -> PCK member files, and `.tres` -> transitive `res://` deps."""
    imp_path_re = re.compile(r'res://(\.godot/imported/[^"\'\s\]]+)')
    tres_dep_re = re.compile(r'path="res://([^"]+)"')
    include_exts = {".gd", ".gdshader", ".tscn", ".tres", ".json", ".cfg"}
    logical_members: Dict[str, List[str]] = {}
    tres_deps: Dict[str, List[str]] = {}

    for p in sorted(godot_dir.rglob("*")):
        if not p.is_file() or ".godot" in p.parts or "raw" in p.parts:
            continue
        if p.name == "export_presets.cfg":
            continue
        rel = p.relative_to(godot_dir).as_posix()
        suf = p.suffix.lower()
        if suf == ".import":
            src_rel = rel[:-7]
            imp_txt = p.read_text(encoding="utf-8", errors="ignore")
            members = [rel]
            for m in imp_path_re.finditer(imp_txt):
                imp_rel = m.group(1)
                if (godot_dir / imp_rel).is_file() and imp_rel not in members:
                    members.append(imp_rel)
            logical_members[src_rel] = members
        elif suf in include_exts:
            logical_members[rel] = [rel]
            if suf == ".tres":
                txt = p.read_text(encoding="utf-8", errors="ignore")
                deps = [m.group(1) for m in tres_dep_re.finditer(txt)]
                if deps:
                    tres_deps[rel] = deps
        elif suf in (".wav", ".ogg"):
            if not (p.parent / (p.name + ".import")).is_file():
                logical_members[rel] = [rel]
    return logical_members, tres_deps


def pack_pck_v4(godot_dir: Path, out_pck: Path, godot_version: Tuple[int, int, int] = (4, 8, 0)) -> Tuple[int, int]:
    """Packs a Godot 4.x PCK v4 (`flags=2, file_base=112`) from a headless-imported project directory."""
    godot_dir = godot_dir.resolve()
    files: Dict[str, bytes] = {}

    proj_cfg = godot_dir / "project.godot"
    if not proj_cfg.is_file():
        raise FileNotFoundError(proj_cfg)
    files["project.godot"] = proj_cfg.read_bytes()

    gcache = godot_dir / ".godot" / "global_script_class_cache.cfg"
    if gcache.is_file():
        files[".godot/global_script_class_cache.cfg"] = gcache.read_bytes()

    logical_members, _tres_deps = _collect_logical_assets(godot_dir)
    for members in logical_members.values():
        for mrel in members:
            fp = godot_dir / mrel
            if fp.is_file():
                files[mrel] = fp.read_bytes()

    return _write_pck_v4_from_files(files, out_pck, godot_version=godot_version)


def build_split_web_packs(
    godot_dir: Path,
    dist_web: Path,
    pack_plan_path: Path,
    godot_version: Tuple[int, int, int] = (4, 8, 0),
) -> Dict[str, Any]:
    """Splits a project into compact Core `index.pck` + on-demand `packs/<id>.pck` bundles & `packs_manifest.json`."""
    godot_dir = godot_dir.resolve()
    dist_web = dist_web.resolve()
    plan = json.loads(pack_plan_path.read_text(encoding="utf-8"))
    packs_subdir = str(plan.get("packs_subdir", "packs")).strip("/") or "packs"
    core_keep: List[str] = list(plan.get("core_keep", []))
    pack_rules: Dict[str, List[str]] = {str(k): list(v) for k, v in plan.get("packs", {}).items()}

    logical_members, tres_deps = _collect_logical_assets(godot_dir)
    mandatory_core_prefixes = ("scenes/", "scripts/", "shaders/", "assets/fonts/")
    core_sources: Set[str] = set()
    for src_rel in logical_members:
        if (
            src_rel in ("project.godot", "packs_manifest.json")
            or src_rel.startswith(mandatory_core_prefixes)
            or _matches_any_pattern(src_rel, core_keep)
        ):
            core_sources.add(src_rel)

    pack_sources: Dict[str, Set[str]] = {pid: set() for pid in pack_rules}
    claimed_by_any_pack: Set[str] = set()
    for pid, pats in pack_rules.items():
        for src_rel in logical_members:
            if src_rel in core_sources:
                continue
            if _matches_any_pattern(src_rel, pats):
                pack_sources[pid].add(src_rel)
                claimed_by_any_pack.add(src_rel)

    # Pull transitive `.tres` ext_resource dependencies into owning packs (unless already Core)
    for pid, srcs in pack_sources.items():
        expanded = set(srcs)
        queue = list(srcs)
        while queue:
            cur = queue.pop()
            for dep in tres_deps.get(cur, []):
                if dep in logical_members and dep not in core_sources and dep not in expanded:
                    expanded.add(dep)
                    claimed_by_any_pack.add(dep)
                    queue.append(dep)
        pack_sources[pid] = expanded

    # Everything not claimed by a sub-pack stays in Core!
    for src_rel in logical_members:
        if src_rel not in claimed_by_any_pack:
            core_sources.add(src_rel)

    # Also pull transitive `.tres` deps for Core sources into Core (so Core is 100% self-contained!)
    core_queue = list(core_sources)
    while core_queue:
        cur = core_queue.pop()
        for dep in tres_deps.get(cur, []):
            if dep in logical_members and dep not in core_sources:
                core_sources.add(dep)
                core_queue.append(dep)
    for pid in pack_sources:
        pack_sources[pid] -= core_sources

    packs_dir = dist_web / packs_subdir
    packs_dir.mkdir(parents=True, exist_ok=True)
    expected_pck_names = {f"{pid}.pck" for pid in pack_sources}
    for old_f in packs_dir.glob("*.pck"):
        if old_f.name not in expected_pck_names:
            old_f.unlink(missing_ok=True)

    manifest_packs: Dict[str, Dict[str, Any]] = {}
    asset_to_pack: Dict[str, str] = {}
    pack_sizes: Dict[str, int] = {}

    for pid in sorted(pack_sources.keys()):
        srcs = sorted(pack_sources[pid])
        p_files: Dict[str, bytes] = {}
        for src_rel in srcs:
            asset_to_pack.setdefault(f"res://{src_rel}", pid)
            for mrel in logical_members.get(src_rel, []):
                fp = godot_dir / mrel
                if fp.is_file():
                    p_files[mrel] = fp.read_bytes()
        out_sub_pck = packs_dir / f"{pid}.pck"
        ecount, pbytes = _write_pck_v4_from_files(p_files, out_sub_pck, godot_version=godot_version)
        sha16 = hashlib.sha256(out_sub_pck.read_bytes()).hexdigest()[:16]
        sentinel = f"res://{srcs[0]}" if srcs else ""
        manifest_packs[pid] = {
            "url": f"{packs_subdir}/{pid}.pck",
            "bytes": pbytes,
            "sha16": sha16,
            "files_count": ecount,
            "sentinel": sentinel,
        }
        pack_sizes[pid] = pbytes

    manifest_obj = {
        "format": 1,
        "packs": manifest_packs,
        "asset_to_pack": asset_to_pack,
    }
    manifest_bytes = json.dumps(manifest_obj, indent=2, ensure_ascii=False).encode("utf-8")
    (packs_dir / "packs_manifest.json").write_bytes(manifest_bytes)

    core_files: Dict[str, bytes] = {}
    proj_cfg = godot_dir / "project.godot"
    if not proj_cfg.is_file():
        raise FileNotFoundError(proj_cfg)
    core_files["project.godot"] = proj_cfg.read_bytes()
    gcache = godot_dir / ".godot" / "global_script_class_cache.cfg"
    if gcache.is_file():
        core_files[".godot/global_script_class_cache.cfg"] = gcache.read_bytes()
    core_files["packs_manifest.json"] = manifest_bytes

    for src_rel in sorted(core_sources):
        for mrel in logical_members.get(src_rel, []):
            fp = godot_dir / mrel
            if fp.is_file():
                core_files[mrel] = fp.read_bytes()

    core_entries, core_bytes = _write_pck_v4_from_files(core_files, dist_web / "index.pck", godot_version=godot_version)
    return {
        "core_entries": core_entries,
        "core_bytes": core_bytes,
        "packs_count": len(manifest_packs),
        "pack_sizes": pack_sizes,
        "total_subpacks_bytes": sum(pack_sizes.values()),
    }


def export_web_build(
    godot_dir: Path,
    dist_web: Path,
    title: Optional[str] = None,
    template_zip: Optional[Path] = None,
    godot_version: Optional[Tuple[int, int, int]] = None,
    pack_plan_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """Exports a complete standalone WebGL2 `dist/web/` directory without invoking Godot Editor."""
    dist_web = dist_web.resolve()
    dist_web.mkdir(parents=True, exist_ok=True)

    tzip = _find_web_template_zip(template_zip)
    ver = godot_version or _infer_template_godot_version(tzip)

    pck_path = dist_web / "index.pck"
    split_summary: Optional[Dict[str, Any]] = None
    if pack_plan_path is not None and pack_plan_path.is_file():
        split_summary = build_split_web_packs(godot_dir, dist_web, pack_plan_path, godot_version=ver)
        entry_count = int(split_summary["core_entries"])
        pck_size = int(split_summary["core_bytes"])
    else:
        entry_count, pck_size = pack_pck_v4(godot_dir, pck_path, godot_version=ver)

    wasm_size = 0
    html_raw = ""
    with zipfile.ZipFile(tzip, "r") as zf:
        for name in zf.namelist():
            data = zf.read(name)
            if name == "godot.html":
                html_raw = data.decode("utf-8")
            elif name == "godot.js":
                js_txt = data.decode("utf-8", errors="ignore")
                # Release each preloaded ArrayBuffer immediately after copyToFS so peak RAM doesn't double during boot.
                js_txt = re.sub(
                    r"for\s*\(\s*const\s+file\s+of\s+preloader\.preloadedFiles\s*\)\s*\{\s*me\.rtenv\['copyToFS'\]\(file\.path,\s*file\.buffer\);\s*\}",
                    "for (const file of preloader.preloadedFiles) { const _ludusBuf = file.buffer; file.buffer = null; me.rtenv['copyToFS'](file.path, _ludusBuf); }",
                    js_txt,
                    count=1,
                )
                (dist_web / "index.js").write_bytes(js_txt.encode("utf-8"))
            elif name == "godot.wasm":
                (dist_web / "index.wasm").write_bytes(data)
                wasm_size = len(data)
            elif name.startswith("godot."):
                (dist_web / ("index." + name[len("godot."):])).write_bytes(data)

    if not title:
        proj_txt = (godot_dir / "project.godot").read_text(encoding="utf-8", errors="ignore")
        m = re.search(r'config/name\s*=\s*"([^"]+)"', proj_txt)
        title = m.group(1) if m else godot_dir.parent.name

    cfg = {
        "args": [],
        "canvasResizePolicy": 2,
        "emscriptenPoolSize": 8,
        "ensureCrossOriginIsolationHeaders": False,
        "executable": "index",
        "experimentalVK": False,
        "fileSizes": {"index.pck": pck_size, "index.wasm": wasm_size},
        "focusCanvas": True,
        "gdextensionLibs": [],
        "godotPoolSize": 4,
    }
    html = (
        html_raw.replace("$GODOT_PROJECT_NAME", title)
        .replace("$GODOT_HEAD_INCLUDE", "")
        .replace("$GODOT_URL", "index.js")
        .replace("$GODOT_CONFIG", json.dumps(cfg))
        .replace("$GODOT_THREADS_ENABLED", "false")
        .replace("$GODOT_SPLASH_COLOR", "#0d1322")
        .replace("$GODOT_SPLASH_CLASSES", "show-image--false fullsize--true use-filter--true")
        .replace("$GODOT_SPLASH", "data:image/gif;base64,R0lGODlhAQABAIAAAAAAAP///yH5BAEAAAAALAAAAAABAAEAAAIBRAA7")
    )
    leftover = re.findall(r"\$GODOT_[A-Z0-9_]+", html)
    if leftover:
        raise RuntimeError(f"Unexpanded Godot HTML placeholders remain: {sorted(set(leftover))}")
    html_path = dist_web / "index.html"
    html_path.write_text(html, encoding="utf-8")

    # Apply LUDUS-HARNESS mobile DPR cap & touch-safe CSS patch
    prep_dir = Path(__file__).resolve().parent
    if str(prep_dir) not in sys.path:
        sys.path.insert(0, str(prep_dir))
    import godot_web_and_import_prep as prep

    prep.patch_web_html(html_path)
    res: Dict[str, Any] = {"entries": entry_count, "pck_bytes": pck_size, "wasm_bytes": wasm_size}
    if split_summary is not None:
        res["packs_count"] = split_summary["packs_count"]
        res["total_subpacks_bytes"] = split_summary["total_subpacks_bytes"]
    return res


def main() -> int:
    ap = argparse.ArgumentParser(description="LUDUS-HARNESS v8.38 Zero-Editor Godot 4.x Headless Importer & WebGL2 Builder")
    ap.add_argument("--godot-dir", type=Path, required=True, help="Path to godot_project/ directory")
    ap.add_argument("--export-web", type=Path, default=None, help="Optional output directory for WebGL2 dist/web/")
    ap.add_argument("--pack-plan", type=Path, default=None, help="Optional JSON plan splitting chapter/feature assets into on-demand packs/*.pck")
    ap.add_argument("--title", type=str, default=None, help="Optional HTML title override")
    ap.add_argument("--godot-bin", type=str, default="auto", help="Godot 4.x CLI binary (default: auto)")
    ap.add_argument("--template-zip", type=Path, default=None, help="Optional web_nothreads_release.zip path")
    args = ap.parse_args()

    imp_res = build_headless_imports(args.godot_dir, godot_bin=args.godot_bin)
    print(f"HEADLESS_IMPORTS_OK: {json.dumps(imp_res)}")
    if args.export_web is not None:
        web_res = export_web_build(
            args.godot_dir,
            args.export_web,
            title=args.title,
            template_zip=args.template_zip,
            pack_plan_path=args.pack_plan,
        )
        print(f"WEB_EXPORT_OK: {json.dumps(web_res)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
