#!/usr/bin/env python3
"""
LUDUS-HARNESS v4.4 — Commercial VFX Craft, Additive Lighting & Genre-Typography Gate (`verifiers/vfx_and_style_gate.py`)

Closes the exact Goodhart over-correction loopholes discovered when comparing real gameplay visuals:
1. `VFX-V44-01` (Anti-Flat-Vector-Matchstick-VFX): Action/shmup games MUST render projectiles, thrusters,
   and explosions using localized additive lighting (`globalCompositeOperation = 'lighter'`) and/or
   pre-rendered luminous energy stamps & volumetric `vfx_*` sprites — NOT naked hard-edged `fillRect` bars!
2. `STYLE-V44-01` (Genre-Typography & Integrated Title Lockup):
   - Modern sci-fi / aviation / cyberpunk HUDs MUST use crisp industrial sans-serif (never classical Songti/Georgia serif).
   - Rejects empty `<img ... src="">` broken-image placeholders and disconnected title-sticker layouts when a
     heraldic nameplate is expected.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

VERIFIERS_DIR = Path(__file__).resolve().parent
if str(VERIFIERS_DIR) not in sys.path:
    sys.path.insert(0, str(VERIFIERS_DIR))

from art_direction_v5_gate import detect_visual_medium_track

SCIFI_MILITARY_KEYWORDS = (
    "shmup",
    "interceptor",
    "fighter",
    "dreadnought",
    "plasma",
    "vulcan",
    "prism",
    "cockpit",
    "orbital",
    "cyber",
    "starship",
    "mecha",
)

CLASSICAL_SERIF_HUD_RE = re.compile(
    r"font-family\s*:\s*[^;\n]*(?:Songti\s*SC|STSong|SimSun|Times\s+New\s+Roman|Georgia,\s*serif)",
    re.IGNORECASE,
)


def audit_vfx_and_style_craft(
    source_files: Sequence[Path],
    project_root: Optional[Path] = None,
    genre: str = "auto",
    visual_track: str = "auto",
) -> Dict[str, Any]:
    combined_js = ""
    combined_html = ""
    for p in source_files:
        if not p.is_file():
            continue
        try:
            txt = p.read_text(encoding="utf-8", errors="ignore")
        except Exception:
            continue
        low = p.suffix.lower()
        if low in {".html", ".htm"}:
            combined_html += "\n" + txt
            for m in re.finditer(r"<script[^>]*>([\s\S]*?)</script>", txt, re.IGNORECASE):
                combined_js += "\n" + m.group(1)
        elif low in {".js", ".mjs", ".ts", ".tsx"}:
            combined_js += "\n" + txt

    canvas_lighter_uses = len(re.findall(r"""globalCompositeOperation\s*=\s*['"]lighter['"]""", combined_js))
    webgl_additive_uses = len(
        re.findall(
            r"(?:\b(?:THREE\.)?AdditiveBlending\b|\bUnrealBloomPass\b|\bBloomEffect\b|"
            r"new\s+(?:THREE\.)?Color\s*\(\s*(?:[2-9](?:\.\d+)?|\d{2,}(?:\.\d+)?|1\.[2-9]\d*)\s*,|"
            r"\bShaderMaterial\b[\s\S]{0,160}?(?:AdditiveBlending|emissive|glow|bloom))",
            combined_js,
        )
    )
    lighter_uses = canvas_lighter_uses + webgl_additive_uses
    has_glow_stamps = bool(
        re.search(
            r"(makeGlowStamp|makeBeamBoltStamp|vfxStamps|vfx_explosion_|createRadialGradient|"
            r"AdditiveBlending|ShaderMaterial|UnrealBloomPass|BloomEffect|EffectComposer|emissiveMap|emissiveIntensity)",
            combined_js,
        )
    )
    baked_vfx_files: List[str] = []
    if project_root:
        for vdir in (project_root / "baked_assets", project_root / "public" / "assets", project_root / "assets"):
            if vdir.is_dir():
                baked_vfx_files.extend(p.name for p in sorted(vdir.glob("vfx_*.png")))
        baked_vfx_files = sorted(set(baked_vfx_files))

    issues: List[str] = []
    warnings: List[str] = []

    # Resolve visual medium track via single canonical source (`art_direction_v5_gate.detect_visual_medium_track`)
    resolved_track = (visual_track or "auto").strip().lower()
    if resolved_track == "auto" and project_root:
        resolved_track = detect_visual_medium_track(project_root)

    # 1. Signal-driven Anti-Flat-Vector-VFX Gate (zero genre whitelist! Same verdict for `--genre auto` & explicit genres;
    #    exempt `integer_grid_pixel` from blurry radial 'lighter' bloom!)
    has_action_vfx_signals = bool(
        re.search(
            r"(?:ctx\.fillRect|ctx\.arc|ctx\.drawImage|AdditiveBlending|ShaderMaterial|PointsMaterial|"
            r"\b(?:projectile|bullet|explosion|spark|slash|parry|hitStop|hitstop|attack|enemy|boss|vfx|beam|laser)\b)",
            combined_js,
            re.IGNORECASE,
        )
    )
    if has_action_vfx_signals and combined_js.strip() and resolved_track != "integer_grid_pixel":
        if lighter_uses < 2 and not baked_vfx_files:
            issues.append(
                f"FLAT_VECTOR_VFX_BLOCK: detected only {lighter_uses} additive/HDR luminous passes and 0 baked `vfx_*` "
                "sprites; commercial action/shmup VFX require localized additive energy bloom (`lighter` / `AdditiveBlending` / HDR bloom) "
                "or volumetric stamps/fireballs (only full-screen milky washout is forbidden)."
            )
        elif not has_glow_stamps and not baked_vfx_files:
            warnings.append("NO_PREBAKED_ENERGY_STAMPS_OR_VFX_SPRITES")

    # 2. Genre-Typography alignment check (blocks Songti/Georgia serif HUD on sci-fi/aviation shmups)
    lower_all = (combined_html + "\n" + combined_js).lower()
    is_scifi_theme = genre == "shmup_survivors" or sum(1 for kw in SCIFI_MILITARY_KEYWORDS if kw in lower_all) >= 3
    style_blocks = "\n".join(re.findall(r"<style[^>]*>([\s\S]*?)</style>", combined_html, re.IGNORECASE))
    serif_hud_hits = CLASSICAL_SERIF_HUD_RE.findall(style_blocks)
    if is_scifi_theme and serif_hud_hits:
        issues.append(
            f"GENRE_TYPOGRAPHY_MISMATCH: modern sci-fi/aviation HUD uses classical serif font ({serif_hud_hits[0][:70]}); "
            "switch to sleek industrial sans-serif."
        )

    # 3. Broken empty <img src=""> placeholder check
    empty_img_src = bool(re.search(r"""<img\b[^>]*\bsrc\s*=\s*['"]\s*['"]""", combined_html, re.IGNORECASE))
    if empty_img_src:
        issues.append(
            "BROKEN_EMPTY_IMG_SRC: `<img src=\"\">` triggers broken-image boxes in offline/JS-disabled previews; "
            "omit empty src and reveal image on load."
        )

    return {
        "vfx_style_ok": len(issues) == 0,
        "genre": genre,
        "visual_medium_track": resolved_track,
        "lighter_composite_count": lighter_uses,
        "has_luminous_stamps": has_glow_stamps,
        "baked_vfx_sprites": baked_vfx_files,
        "is_scifi_theme": is_scifi_theme,
        "serif_hud_hits": len(serif_hud_hits),
        "empty_img_src": empty_img_src,
        "issues": issues,
        "warnings": warnings,
    }


def audit_post_hit_feel_v53(
    source_files: Sequence[Path],
    genre: str = "auto",
    enforce_strict: bool = False,
) -> Dict[str, Any]:
    """
    LUDUS-HARNESS v5.3 — Post-Hit VFX Depth, Decoupled Hitstop & Anti-Repetition Audio Gate (`FEEL-V53-01`).

    Catches the top 3 Books <-> Harness <-> Game combat-feel regressions observed in live builds:
      1. `HITSTOP_FREEZES_VFX`: Returning early on `hitStopFrames > 0` without advancing VFX/particles/slashes,
         which kills impact energy instead of letting sparks & cut-lines tear across frozen actors.
      2. `SHALLOW_POST_HIT_VFX`: Combat builds relying solely on uniform 360° sparks or screen shake without
         layered post-hit anatomy (cross-star / cut-line / directional cone / elliptical ring / target squash-tremor / decals).
      3. `MONOTONE_COMBAT_AUDIO`: Synthesizing combat WebAudio SFX with zero pitch/detune randomization.
    """
    combined_js = ""
    for p in source_files:
        if not p.is_file():
            continue
        try:
            txt = p.read_text(encoding="utf-8", errors="ignore")
        except Exception:
            continue
        low = p.suffix.lower()
        if low in {".html", ".htm"}:
            for m in re.finditer(r"<script[^>]*>([\s\S]*?)</script>", txt, re.IGNORECASE):
                combined_js += "\n" + m.group(1)
        elif low in {".js", ".mjs", ".ts", ".tsx"}:
            combined_js += "\n" + txt

    issues: List[str] = []
    warnings: List[str] = []

    # Universal signal-driven gating (zero genre whitelist — identical outcome for `--genre auto` & explicit genres)
    has_combat_signals = bool(
        re.search(
            r"\b(hitStop|hitstop|hitPause|hit[Ss]topFrames|takeDamage|dealDamage|hurtbox|hitbox|attack|enemy|enemies|boss|projectile|hp\s*-=|emitHitConfirm|spawnHitImpact|updateParticles|stepVfx)\b",
            combined_js,
            re.IGNORECASE,
        )
    )
    should_audit = bool(combined_js.strip()) and has_combat_signals
    if not should_audit:
        return {
            "feel_v53_ok": True,
            "genre": genre,
            "detected_layers": [],
            "layer_count": 0,
            "has_dual_clock": False,
            "hitstop_freezes_vfx": False,
            "has_webaudio": False,
            "has_audio_pitch_variation": False,
            "evidence_count": 0,
            "issues": issues,
            "warnings": warnings,
        }

    # 1. Check for Hitstop-freezes-VFX anti-pattern (case-insensitive `hit[Ss]topFrames`):
    #    `if (...hit[Ss]topFrames > 0) { ... return; }` with NO VFX step / vfxDt / stepVfx inside the block!
    hitstop_freezes_vfx = False
    has_dual_clock = bool(
        re.search(r"(createTimeScaleController|vfxDt|stepVfx|vfx\.step\(|updateVfx|updateParticles|combatVfx\.update)", combined_js)
    )
    for m in re.finditer(r"if\s*\([^)]*hit[Ss]topFrames\s*>\s*0[^)]*\)\s*\{([\s\S]{0,420}?)\}", combined_js):
        body = m.group(1)
        if "return" in body:
            steps_vfx_inside = bool(
                re.search(r"(vfx|particle|spark|slash|decal|floater|tremor|hitReact|stepVfx|updateVfx)", body, re.IGNORECASE)
            )
            if not steps_vfx_inside and not re.search(r"(createTimeScaleController|vfxDt)", combined_js):
                hitstop_freezes_vfx = True
                break

    if hitstop_freezes_vfx:
        msg = (
            "HITSTOP_FREEZES_VFX: `hitStopFrames > 0` returns early without advancing particles/VFX/target tremor; "
            "use `createTimeScaleController()` (`simDt` vs `vfxDt`) or advance VFX during hitstop so sparks & cut-lines stay alive."
        )
        if enforce_strict:
            issues.append(msg)
        else:
            warnings.append(msg)

    # 2. Detect layered post-hit feedback mechanisms
    layer_patterns = {
        "unified_bus_or_impact": r"(emitHitConfirm|spawnHitImpact|createCombatFeedbackBus)",
        "cross_star_flash": r"(spawnHitCross|crossStar|drawHitCross|starburst)",
        "bisect_cut_line": r"(spawnCutLine|cutLine|slashCut|drawCutLine)",
        "directional_sparks": r"(spawnDirectionalSparks|dirSpark|coneCenter|hitAngle|counterRatio)",
        "elliptical_or_chromatic_ring": r"(spawnEllipticalRing|ellipticalRing|perspectiveY|chromatic)",
        "actor_tremor_or_squash": r"(triggerActorHitReaction|stepActorHitReaction|tremor|squash|scaleX)",
        "ground_decals": r"(spawnDecal|renderGroundDecals|slash_scar|ink_splat|scorch)",
        "impact_frame_or_zoom_punch": r"(triggerImpactFrame|renderImpactPostFx|zoomPunch|triggerKillSlowMo)",
        "afterimage_or_overshoot_popup": r"(createAfterimagePool|createDamageFloaters|damageFloaters|overshoot)",
    }
    detected_layers = [name for name, pat in layer_patterns.items() if re.search(pat, combined_js)]
    if len(detected_layers) < 3:
        msg = (
            f"SHALLOW_POST_HIT_VFX: detected only {len(detected_layers)} post-hit feedback layers ({detected_layers}); "
            "combat games should wire `LudusVfxKit.spawnHitImpact` + `LudusGameFeelKit.createCombatFeedbackBus` (>= 3 layers)."
        )
        if enforce_strict:
            issues.append(msg)
        else:
            warnings.append(msg)

    # 3. Check WebAudio combat anti-repetition pitch/detune variation
    has_webaudio = bool(re.search(r"(AudioContext|webkitAudioContext|createAudioFeelEngine)", combined_js))
    has_audio_pitch_var = bool(
        re.search(r"(createAudioFeelEngine|playHitImpact|pitchJitter|detune|playbackRate|random\(\)\s*\*\s*0\.[0-3])", combined_js)
    )
    if has_webaudio and not has_audio_pitch_var:
        msg = (
            "MONOTONE_COMBAT_AUDIO: WebAudio SFX detected without pitch/detune randomization or `LudusAudioFeelKit`; "
            "add ±8-12% pitch jitter + vertical layering + 0.3s voice cap to avoid ear fatigue."
        )
        if enforce_strict:
            issues.append(msg)
        else:
            warnings.append(msg)

    return {
        "feel_v53_ok": len(issues) == 0,
        "genre": genre,
        "detected_layers": detected_layers,
        "layer_count": len(detected_layers),
        "has_dual_clock": has_dual_clock,
        "hitstop_freezes_vfx": hitstop_freezes_vfx,
        "has_webaudio": has_webaudio,
        "has_audio_pitch_variation": has_audio_pitch_var,
        "evidence_count": 1,
        "issues": issues,
        "warnings": warnings,
    }


GILLAND_EXCESSIVE_FLASH_RE = re.compile(
    r"(?:flashFrames\s*[:=]\s*(?:[7-9]|\d{2,})|triggerImpactFrame\s*\([^)]*(?:life|frames)\s*[:=]\s*(?:[7-9]|\d{2,}))",
    re.IGNORECASE,
)


def audit_gilland_vfx_stagecraft(
    source_files: Sequence[Path],
    vfx_trace: Optional[Sequence[Dict[str, Any]]] = None,
    enforce_strict: bool = False,
) -> Dict[str, Any]:
    """
    LUDUS-HARNESS v8.16 — Gilland Elemental Magic (Ch. 4-8) & Axiom A14 Stagecraft Gate.

    Verifies:
      1. `GILLAND_EXCESSIVE_WHITE_FLASH`: rejects blinding >= 7-frame white flash durations (`flashFrames` or
         `triggerImpactFrame({ life / frames })`).
      2. Gilland craft presence signals: negative-space smoke erosion (`has_negative_space_erosion`),
         2/3 lit : 1/3 shadow implied-sphere smoke (`has_implied_sphere_smoke`), and actor occlusion budget
         (`has_actor_occlusion_budget`).
      3. `GILLAND_STAGECRAFT_SILHOUETTE_OCCLUSION`: when `vfx_trace` is provided
         (`[{"actor_occlusion_iou": float, "vfx_alpha": float}, ...]`), flags > 6 consecutive frames
         (> 100ms @60fps) where `actor_occlusion_iou > 0.35` and `vfx_alpha > 0.75`.
    """
    combined_js = ""
    for p in source_files:
        if not p.is_file():
            continue
        try:
            txt = p.read_text(encoding="utf-8", errors="ignore")
        except Exception:
            continue
        low = p.suffix.lower()
        if low in {".html", ".htm"}:
            for m in re.finditer(r"<script[^>]*>([\s\S]*?)</script>", txt, re.IGNORECASE):
                combined_js += "\n" + m.group(1)
        elif low in {".js", ".mjs", ".ts"}:
            combined_js += "\n" + txt

    issues: List[str] = []
    warnings: List[str] = []

    excessive_white_flash = bool(GILLAND_EXCESSIVE_FLASH_RE.search(combined_js))
    if excessive_white_flash:
        issues.append(
            "GILLAND_EXCESSIVE_WHITE_FLASH: detected >= 7-frame bright flash duration; "
            "cap impact white flash to <= 3 frames (<= 50ms @60fps) per Gilland & A14."
        )

    has_negative_space_erosion = bool(
        re.search(
            r"(erosionStart|innerHoleR|x_dissolve|donut.*dissolve|negative.?space.*erosion|spawnVolumetricSmoke)",
            combined_js,
            re.IGNORECASE,
        )
    )
    has_implied_sphere_smoke = bool(
        re.search(
            r"(litColor|shadowColor|lightAngleRad|implied.?sphere|volumetricSmoke|spawnVolumetricSmoke)",
            combined_js,
            re.IGNORECASE,
        )
    )
    has_actor_occlusion_budget = bool(
        re.search(
            r"(estimateActorOcclusion|maxConsecutiveOccludedFrames|stagecraftOk|actor_occlusion_iou)",
            combined_js,
            re.IGNORECASE,
        )
    )

    if combined_js.strip():
        missing_signals = []
        if not has_negative_space_erosion:
            missing_signals.append("negative_space_erosion")
        if not has_implied_sphere_smoke:
            missing_signals.append("implied_sphere_smoke")
        if not has_actor_occlusion_budget:
            missing_signals.append("actor_occlusion_budget")
        if missing_signals:
            msg = (
                f"GILLAND_CRAFT_SIGNALS_MISSING: missing {missing_signals}; "
                "wire LudusVfxKit.spawnVolumetricSmoke + estimateActorOcclusion for Axiom A14 compliance."
            )
            if enforce_strict:
                issues.append(msg)
            else:
                warnings.append(msg)

    max_consecutive_occluded = 0
    current_streak = 0
    trace_frames = 0
    if vfx_trace is not None:
        for frame in vfx_trace:
            trace_frames += 1
            iou = float((frame or {}).get("actor_occlusion_iou", 0.0) or 0.0)
            alpha = float((frame or {}).get("vfx_alpha", 0.0) or 0.0)
            if iou > 0.35 and alpha > 0.75:
                current_streak += 1
                if current_streak > max_consecutive_occluded:
                    max_consecutive_occluded = current_streak
            else:
                current_streak = 0

        if max_consecutive_occluded > 6:
            issues.append(
                f"GILLAND_STAGECRAFT_SILHOUETTE_OCCLUSION: actor silhouette occluded (>0.35 IoU at >0.75 alpha) "
                f"for {max_consecutive_occluded} consecutive frames (> 6f / 100ms @60fps Axiom A14 cap)."
            )

    return {
        "gilland_stagecraft_ok": len(issues) == 0,
        "excessive_white_flash_detected": excessive_white_flash,
        "has_negative_space_erosion": has_negative_space_erosion,
        "has_implied_sphere_smoke": has_implied_sphere_smoke,
        "has_actor_occlusion_budget": has_actor_occlusion_budget,
        "max_consecutive_occluded_frames": max_consecutive_occluded,
        "trace_frames_audited": trace_frames,
        "issues": issues,
        "warnings": warnings,
    }
