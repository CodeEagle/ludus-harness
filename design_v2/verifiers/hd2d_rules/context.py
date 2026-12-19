"""Shared context and parsing utilities for LUDUS-HARNESS HD-2D Godot audit rules."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


def strip_gd_comments(code: str) -> str:
    """Strip `#` line comments from GDScript source without altering line counts."""
    return "\n".join(re.sub(r"#.*$", "", ln) for ln in code.splitlines())


def extract_paren_args(text: str, open_idx: int) -> str:
    """Extract balanced substring inside `(...)` starting at `open_idx`."""
    depth = 0
    in_str: Optional[str] = None
    i = open_idx
    n = len(text)
    while i < n:
        ch = text[i]
        if in_str:
            if ch == "\\" and i + 1 < n:
                i += 2
                continue
            if ch == in_str:
                in_str = None
        else:
            if ch in ('"', "'"):
                in_str = ch
            elif ch == "(":
                depth += 1
            elif ch == ")":
                depth -= 1
                if depth == 0:
                    return text[open_idx + 1 : i]
        i += 1
    return ""


def split_top_args(arg_str: str) -> List[str]:
    """Split a comma-separated argument string at top-level nesting depth."""
    parts: List[str] = []
    cur: List[str] = []
    depth = 0
    in_str: Optional[str] = None
    i = 0
    while i < len(arg_str):
        ch = arg_str[i]
        if in_str:
            cur.append(ch)
            if ch == "\\" and i + 1 < len(arg_str):
                cur.append(arg_str[i + 1])
                i += 2
                continue
            if ch == in_str:
                in_str = None
        else:
            if ch in ('"', "'"):
                in_str = ch
                cur.append(ch)
            elif ch in ("(", "[", "{"):
                depth += 1
                cur.append(ch)
            elif ch in (")", "]", "}"):
                depth = max(0, depth - 1)
                cur.append(ch)
            elif ch == "," and depth == 0:
                parts.append("".join(cur).strip())
                cur = []
                i += 1
                continue
            else:
                cur.append(ch)
        i += 1
    tail = "".join(cur).strip()
    if tail:
        parts.append(tail)
    return parts


def parse_gd_string_literal(src_txt: str, pos: int) -> Optional[Tuple[str, int]]:
    """Parse a single- or double-quoted GDScript string literal starting at `pos`."""
    if pos >= len(src_txt) or src_txt[pos] not in ('"', "'"):
        return None
    quote = src_txt[pos]
    i = pos + 1
    chars: List[str] = []
    while i < len(src_txt):
        ch = src_txt[i]
        if ch == "\\" and i + 1 < len(src_txt):
            chars.append(src_txt[i : i + 2])
            i += 2
            continue
        if ch == quote:
            return "".join(chars), i + 1
        chars.append(ch)
        i += 1
    return None


@dataclass
class HD2DAuditContext:
    """Pre-indexed project snapshot and mutable audit accumulators shared across rule modules."""

    project_root: Path
    godot_dir: Path
    proj_txt: str
    gd_files: List[Tuple[Path, str]]
    gd_texts: List[str]
    tres_texts: List[str]
    shader_texts: List[str]
    all_gd: str
    all_gd_clean: str
    all_tres: str
    all_shaders: str
    all_code: str
    glb_count: int
    meta_files: List[Path]
    frames_tres_files: List[Path]
    portrait_files: List[Path]
    bundled_font_files: List[Path]
    has_custom_font_cfg: bool
    has_move_input: bool
    has_animated_actors: bool
    has_3d_combat_juice: bool
    has_mobile_touch_support: bool
    has_dynamic_weather_system: bool
    has_weather_ground_puddles: bool
    enforce_strict: bool = False
    enforce_commercial: bool = False
    enforce_long_form: bool = False
    issues: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    metrics: Dict[str, Any] = field(default_factory=dict)


def build_context(
    project_root: Path,
    enforce_strict: bool = False,
    enforce_commercial: bool = False,
    enforce_long_form: bool = False,
) -> HD2DAuditContext:
    """Scan a Godot 4 project directory once and build a populated `HD2DAuditContext`."""
    godot_dir = (
        project_root / "godot_project"
        if (project_root / "godot_project" / "project.godot").is_file()
        else project_root
    )
    proj_file = godot_dir / "project.godot"
    proj_txt = proj_file.read_text(encoding="utf-8", errors="ignore") if proj_file.is_file() else ""

    gd_files: List[Tuple[Path, str]] = []
    gd_texts: List[str] = []
    tres_texts: List[str] = []
    shader_texts: List[str] = []

    if godot_dir.is_dir():
        for p in sorted(godot_dir.rglob("*")):
            if not p.is_file() or ".godot" in p.parts:
                continue
            suf = p.suffix.lower()
            if suf == ".gd":
                txt = p.read_text(encoding="utf-8", errors="ignore")
                gd_files.append((p, txt))
                gd_texts.append(txt)
            elif suf in {".tres", ".tscn"}:
                tres_texts.append(p.read_text(encoding="utf-8", errors="ignore"))
            elif suf == ".gdshader":
                shader_texts.append(p.read_text(encoding="utf-8", errors="ignore"))

    all_gd = "\n".join(gd_texts)
    all_gd_clean = "\n".join(strip_gd_comments(src) for _, src in gd_files)
    all_tres = "\n".join(tres_texts)
    all_shaders = "\n".join(shader_texts)
    all_code = proj_txt + "\n" + all_gd + "\n" + all_tres + "\n" + all_shaders

    glb_count = len(list(godot_dir.rglob("*.glb"))) if godot_dir.is_dir() else 0
    meta_files = (
        sorted(p for p in godot_dir.rglob("*_anim_meta.json") if p.is_file() and ".godot" not in p.parts)
        if godot_dir.is_dir()
        else []
    )
    frames_tres_files = (
        sorted(p for p in godot_dir.rglob("*_frames.tres") if p.is_file() and ".godot" not in p.parts)
        if godot_dir.is_dir()
        else []
    )
    portrait_files = (
        [
            p
            for p in godot_dir.rglob("*")
            if p.is_file()
            and ".godot" not in p.parts
            and "portrait" in p.name.lower()
            and p.suffix.lower() in {".png", ".jpg", ".webp"}
        ]
        if godot_dir.is_dir()
        else []
    )
    bundled_font_files = (
        [
            p
            for p in godot_dir.rglob("*")
            if p.is_file()
            and ".godot" not in p.parts
            and p.suffix.lower() in {".ttf", ".ttc", ".otf", ".woff", ".woff2"}
        ]
        if godot_dir.is_dir()
        else []
    )
    has_custom_font_cfg = bool(
        re.search(r'custom_font\s*=\s*"res://[^"]+\.(?:ttf|ttc|otf|woff2?)"', proj_txt, re.IGNORECASE)
    )

    move_input_re = re.compile(r"Input\.(?:get_vector|get_axis|get_action_strength|is_action_pressed)")
    has_move_input = any(move_input_re.search(src) for _, src in gd_files)
    has_animated_actors = bool(re.search(r"(AnimatedSprite3D|SpriteFrames|Skeleton2D)", all_gd + "\n" + all_tres))

    has_label3d_damage = bool(
        re.search(r"\bLabel3D\b", all_gd + "\n" + all_tres)
        and re.search(
            r"(damage|dmg|floating_?num|damage_?num|damage_?pop|hit_?pop|combat_?text|pop_?num|spawn_?damage|show_?damage|crit)",
            all_gd,
            re.IGNORECASE,
        )
    )
    has_skill_vfx_emitters = bool(
        re.search(r"\b(GPUParticles3D|CPUParticles3D|ParticleProcessMaterial)\b", all_gd + "\n" + all_tres)
        or re.search(
            r"(elemental_?vfx|skill_?vfx|spell_?vfx|spawn_?vfx|emit_?vfx|vfx_?emitter|burst_?particles|impact_?vfx)",
            all_gd,
            re.IGNORECASE,
        )
    )
    has_3d_combat_juice = has_label3d_damage and has_skill_vfx_emitters

    has_mobile_touch_support = bool(
        re.search(r"emulate_mouse_from_touch\s*=\s*true", proj_txt)
        and re.search(r"(InputEventScreenTouch|HD2DMobileTouchOverlay|VirtualThumbstick)", all_gd)
    )
    has_dynamic_weather_system = bool(
        re.search(r"\bHD2DWeatherController\b", all_gd_clean)
        or (
            re.search(r"\btrigger_lightning_strike\b", all_gd_clean)
            and re.search(r"\bget_wind_sway\b", all_gd_clean)
        )
    )
    has_weather_ground_puddles = (not has_dynamic_weather_system) or bool(
        (
            godot_dir.is_dir()
            and any(
                p.name == "hd2d_rain_puddle.gdshader"
                for p in godot_dir.rglob("*.gdshader")
                if ".godot" not in p.parts
            )
        )
        or re.search(r"\badd_puddle_zone\b", all_gd_clean)
    )

    return HD2DAuditContext(
        project_root=project_root,
        godot_dir=godot_dir,
        proj_txt=proj_txt,
        gd_files=gd_files,
        gd_texts=gd_texts,
        tres_texts=tres_texts,
        shader_texts=shader_texts,
        all_gd=all_gd,
        all_gd_clean=all_gd_clean,
        all_tres=all_tres,
        all_shaders=all_shaders,
        all_code=all_code,
        glb_count=glb_count,
        meta_files=meta_files,
        frames_tres_files=frames_tres_files,
        portrait_files=portrait_files,
        bundled_font_files=bundled_font_files,
        has_custom_font_cfg=has_custom_font_cfg,
        has_move_input=has_move_input,
        has_animated_actors=has_animated_actors,
        has_3d_combat_juice=has_3d_combat_juice,
        has_mobile_touch_support=has_mobile_touch_support,
        has_dynamic_weather_system=has_dynamic_weather_system,
        has_weather_ground_puddles=has_weather_ground_puddles,
        enforce_strict=enforce_strict,
        enforce_commercial=enforce_commercial,
        enforce_long_form=enforce_long_form,
    )
