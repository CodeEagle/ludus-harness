#!/usr/bin/env python3
"""
LUDUS-HARNESS v4.6 — Universal Craft Precision, Visual-Physics Alignment & Multi-Layer Hit-Feel Gate
(`verifiers/craft_and_alignment_gate.py`, Gate ID: `CRAFT-V46-01`)

Genre-general static & structural verifier catching real micro-craft defects across ALL games:
1. `VISUAL_PHYSICS_DESYNC_OFFSET`: Flags renderer-only magic position offsets (`visOffY` / `visOffX`)
   on combat bosses/actors that shift rendered cannons/parts away from `sim_core` hitboxes & emitters.
2. `ORPHANED_BEAM_NO_EMITTER_TRACKING`: When continuous beams/lasers exist (`corridorBeams` / `laserBeams`),
   verifies they carry an emitter/owner binding (`ownerId` / `emitterId` / `sourceId` / `attachTo`) so lasers
   stay anchored to live moving cannons instead of floating in midair when a boss moves or a pod breaks.
3. `PLAYER_COUPLED_CAMERA_SHAKE_TRAP`: Verifies that when `ctx.rotate(cameraShakeRollRad)` is applied in
   realtime 2D action/shmup renderers, the player/hero draw call is decoupled (after `ctx.restore()`) so
   camera impact shake never rotates/wobbles the player's own avatar away from cursor/finger.
4. `SHALLOW_HIT_FEEL_ONLY_SHAKE`: Ensures action/shmup games go beyond raw camera shake by implementing
   at least 3 of 5 non-shake hit-feel layers (per-target recoil/squash, in-world Ghost-HP bar, exact
   contact sparks, damage/kill floaters, combo escalation pop/decay timer).
5. `UNFULFILLED_BEAM_COPY_PROMISE`: Flags title/HUD/control copy promising lasers/railbeams (`激光`/`磁轨`/
   `laser`/`railbeam`) when the renderer contains no beam/laser rendering path.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

DESYNC_VISUAL_OFFSET_RE = re.compile(
    r"\b(?:const|let|var)\s+(?:visOff[XY]|visualOffset[XY]|bossRenderOffset[XY])\s*=\s*(?!0\b)[\d.]+",
    re.IGNORECASE,
)

BEAM_COPY_PROMISE_RE = re.compile(r"(?:激光|磁轨|laser\s*beam|rail\s*beam|plasma\s*beam)", re.IGNORECASE)
BEAM_RENDER_IMPL_RE = re.compile(
    r"(?:corridorBeams|laserBeams|playerBeam|railBeam|focusBeam|drawLaser|drawBeam|drawCorridor)",
    re.IGNORECASE,
)
BEAM_OWNER_TRACKING_RE = re.compile(
    r"(?:\.(?:ownerId|emitterId|sourceId|attachTo)\b|\b(?:trackEmitter|syncBeamEmitter)\b)",
    re.IGNORECASE,
)


def _check_player_decoupled_from_shake(js_text: str) -> bool:
    """
    Returns True if camera rotation shake is either absent, uses Three.js decoupled camera-rig
    offset (`camShake` / `camera.position`), OR `drawHero*`/`drawPlayer*` is rendered outside
    (after `ctx.restore()`) the `ctx.rotate(cameraShakeRollRad)` block.
    """
    rot_matches = list(re.finditer(r"ctx\.rotate\s*\([^)]*(?:cameraShake|shakeRoll|worldShake)[^)]*\)", js_text))
    if not rot_matches:
        return True
    # Check active renderFrame body for a restore() separating world shake from hero draw
    for m in rot_matches:
        tail = js_text[m.end() : m.end() + 2600]
        hero_m = re.search(r"\b(?:drawHeroFighter|drawPlayer|drawHero)\s*\(", tail)
        if not hero_m:
            return True
        between = tail[: hero_m.start()]
        if "ctx.restore()" in between:
            return True
    return False


def _detect_camera_shake_decoupling_mode(js_text: str) -> str:
    if re.search(r"ctx\.rotate\s*\([^)]*(?:cameraShake|shakeRoll|worldShake)[^)]*\)", js_text):
        return "canvas2d_rotate"
    if re.search(r"(?:camShake|cameraShake|shakeOffset)[\s\S]{0,300}?camera\.position|camera\.position[\s\S]{0,200}?(?:camShake|shake)", js_text):
        return "threejs_camera_position"
    return "none"


def audit_craft_and_alignment(
    source_files: Sequence[Path],
    project_root: Optional[Path] = None,
    genre: str = "auto",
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

    # Also inspect tracks/*.js if project_root provided and only HTML was passed
    if project_root and not combined_js.strip():
        for jp in sorted(project_root.glob("tracks/**/*.js")):
            try:
                combined_js += "\n" + jp.read_text(encoding="utf-8", errors="ignore")
            except Exception:
                pass

    issues: List[str] = []
    warnings: List[str] = []

    # 1. Visual-Physics Desync Offset check
    desync_hits = DESYNC_VISUAL_OFFSET_RE.findall(combined_js)
    if desync_hits:
        warnings.append(
            f"VISUAL_PHYSICS_DESYNC_OFFSET: detected renderer-only offset ({desync_hits[0]}); "
            "move targetY/anchor into sim_core ENTITY_ANATOMY_CONTRACT so cannons, hitboxes, and lasers stay 100% synced."
        )

    # 2. Orphaned beam / laser emitter tracking check
    has_beams = bool(re.search(r"\b(?:corridorBeams|laserBeams|playerBeam)\b", combined_js))
    beam_tracks_owner = bool(BEAM_OWNER_TRACKING_RE.search(combined_js)) if has_beams else True
    if has_beams and not beam_tracks_owner:
        warnings.append(
            "ORPHANED_BEAM_NO_EMITTER_TRACKING: beams/lasers lack ownerId/emitter socket tracking; "
            "bind every laser to its live emitting cannon and terminate cleanly if the part breaks."
        )

    # 3. Signal-driven player decoupled from world camera shake (zero genre whitelist!)
    shake_mode = _detect_camera_shake_decoupling_mode(combined_js)
    has_shake_or_avatar = bool(
        shake_mode != "none"
        or re.search(r"\b(?:drawHeroFighter|drawPlayer|drawHero|camShake|cameraShakeRollRad)\b", combined_js)
    )
    player_decoupled = _check_player_decoupled_from_shake(combined_js) if has_shake_or_avatar else True
    if has_shake_or_avatar and not player_decoupled:
        issues.append(
            "PLAYER_COUPLED_CAMERA_SHAKE_TRAP: player/hero draw call runs inside rotated camera-shake transform; "
            "decouple World Layer shake from Rock-Steady Player Layer so the avatar never wobbles away from input."
        )

    # 4. Signal-driven 5-Layer Hit-Feel Depth beyond raw screen shake (Canvas2D + Three.js/WebGL2)
    feel_layers = {
        "target_recoil_or_squash": bool(
            re.search(r"\b(?:hitRecoil[XY]|hitSquashFrames|applyActorRecoil|knockback|hitFlash|hitStun|hitstun|stagger|recoil)\b", combined_js)
        ),
        "in_world_ghost_hp": bool(
            re.search(r"\b(?:enemyGhostHp|ghostHp|stepGhostHp|ghostRatio|ghostBar|hpBar|healthBar|bossHp)\b", combined_js)
        ),
        "contact_sparks": bool(
            re.search(
                r"\b(?:hitSparks|spark_streak|hit_spark_flash|spawnImpactSparks|sparks|emitSlashSparks|emitParryBurst|shockwave|spawnDirectionalSparks)\b",
                combined_js,
            )
        ),
        "damage_or_kill_floaters": bool(
            re.search(r"\b(?:damageFloaters|createDamageFloaters|kill_score|floatingText|damageNumbers|spawnFloater|hitPopup)\b", combined_js)
        ),
        "combo_escalation_hud": bool(
            re.search(r"\b(?:comboTimer|comboPopFrames|getComboTier|hud-combo-fill|comboCount|comboHits|comboRank|comboDecay)\b", combined_js)
        ),
    }
    active_feel_layers = [k for k, v in feel_layers.items() if v]
    has_combat_feel_context = bool(
        re.search(
            r"\b(?:cameraShake|camShake|shakeRoll|hitStop|hitstop|takeDamage|dealDamage|corridorBeams|drawHeroFighter|attack|combat|parry|enemy|enemies|boss)\b",
            combined_js,
            re.IGNORECASE,
        )
    )
    if has_combat_feel_context and combined_js.strip() and len(active_feel_layers) < 3:
        issues.append(
            f"SHALLOW_HIT_FEEL_ONLY_SHAKE: only {len(active_feel_layers)}/5 non-shake hit-feel layers detected "
            f"({active_feel_layers}); implement >= 3 of [target_recoil_or_squash, in_world_ghost_hp, contact_sparks, "
            "damage_or_kill_floaters, combo_escalation_hud]."
        )

    # 5. Copy-vs-Reality Beam/Laser Honesty check
    visible_html_no_script = re.sub(r"<script[^>]*>[\s\S]*?</script>", "", combined_html, flags=re.IGNORECASE)
    visible_html_no_style = re.sub(r"<style[^>]*>[\s\S]*?</style>", "", visible_html_no_script, flags=re.IGNORECASE)
    promises_beam = bool(BEAM_COPY_PROMISE_RE.search(visible_html_no_style))
    implements_beam = bool(BEAM_RENDER_IMPL_RE.search(combined_js))
    if promises_beam and combined_js.strip() and not implements_beam:
        issues.append(
            "UNFULFILLED_BEAM_COPY_PROMISE: title/HUD copy promises laser/railbeam, "
            "but renderer implements no visible beam/laser rendering path."
        )

    return {
        "craft_ok": len(issues) == 0,
        "genre": genre,
        "camera_shake_mode": shake_mode,
        "player_decoupled_from_shake": player_decoupled,
        "non_shake_feel_layers": feel_layers,
        "non_shake_feel_layer_count": len(active_feel_layers),
        "desync_visual_offsets": desync_hits,
        "has_beams": has_beams,
        "beam_tracks_owner": beam_tracks_owner,
        "promises_beam": promises_beam,
        "implements_beam": implements_beam,
        "evidence_count": 1 if combined_js.strip() else 0,
        "issues": issues,
        "warnings": warnings,
    }
