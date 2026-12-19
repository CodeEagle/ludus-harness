/**
 * LUDUS-HARNESS v5.3 — Zero-CDN Game Feel, Decoupled Dual-Clock Hitstop, Actor Hit-Reaction &
 * Unified Combat Feedback Bus (`runtime/ludus_game_feel_kit.js`)
 *
 * Absorbs Swink (Game Feel), Cooper (Game Anim), Williams (Animator's Survival Kit),
 * Anthropy & Clark (Robust Negative Feedback) & Sakurai / Hades / Nine Sols impact craft:
 *
 * 1. Proportional 6-Tier Feedback (`small` / `medium` / `heavy` / `crit` / `parry` / `kill`).
 * 2. Decoupled Dual-Clock Time Dilation (`createTimeScaleController`):
 *    - Separates `simDt` (paused during hitstop & dilated during kill/parry slow-mo) from `vfxDt`
 *      so hit sparks, cut-lines, shockwaves & target tremor KEEP MOVING during hitstop!
 * 3. Directional World-Only Trauma Camera + Zoom-Punch (`createFeedbackController`):
 *    - Directional kick along hit vector + damped roll + `1.0 -> 1.045 -> 1.0` zoom-punch,
 *      keeping player reticle/HUD rock-steady and honoring `prefers-reduced-motion`.
 * 4. Rich Per-Actor Hit-Reaction (`triggerActorHitReaction` / `stepActorHitReaction`):
 *    - Williams alternating perpendicular hitstop tremor `(-1)^k A0 γ^k`,
 *    - Directional squash-and-stretch elastic spring (`scaleX`, `scaleY`),
 *    - 2-stage hit-flash envelope (`white` Frames 0–2 -> `tint` Frames 3–5 -> `none`).
 * 5. Elastic Overshoot Damage Popups (`createDamageFloaters`) with crit/parry/break hierarchy.
 * 6. Single-Call Unified Bus (`createCombatFeedbackBus`): `emitHitConfirm(hitData)` +
 *    `emitNegativeFeedback(x, y, reason)` so gameplay code never forgets post-hit layers!
 */
(function (root) {
  'use strict';

  const FEEDBACK_TIERS = Object.freeze({
    small:  { trauma: 0.12, hitStopFrames: 0, sparks: 4,  recoilPx: 3.5, zoomPunch: 0.000, tremorPx: 1.5, squash: 0.10, slowMoMs: 0 },
    medium: { trauma: 0.38, hitStopFrames: 2, sparks: 10, recoilPx: 5.5, zoomPunch: 0.014, tremorPx: 3.0, squash: 0.18, slowMoMs: 0 },
    heavy:  { trauma: 0.76, hitStopFrames: 4, sparks: 16, recoilPx: 8.0, zoomPunch: 0.032, tremorPx: 4.5, squash: 0.25, slowMoMs: 0 },
    crit:   { trauma: 0.84, hitStopFrames: 5, sparks: 18, recoilPx: 9.0, zoomPunch: 0.042, tremorPx: 5.0, squash: 0.28, slowMoMs: 60 },
    parry:  { trauma: 0.72, hitStopFrames: 5, sparks: 18, recoilPx: 7.5, zoomPunch: 0.045, tremorPx: 4.0, squash: 0.20, slowMoMs: 90 },
    kill:   { trauma: 0.96, hitStopFrames: 6, sparks: 24, recoilPx: 11.0, zoomPunch: 0.055, tremorPx: 5.5, squash: 0.32, slowMoMs: 160 },
  });

  function prefersReducedMotion() {
    try {
      return Boolean(root.matchMedia && root.matchMedia('(prefers-reduced-motion: reduce)').matches);
    } catch (_) {
      return false;
    }
  }

  /**
   * Decoupled Dual-Clock Time Controller (Sakurai / Hades / Katana ZERO).
   * Returns `{ simDt, vfxDt, inHitStop, slowMoFactor }` every frame so hitstop freezes
   * combatants while hit sparks, cut-lines, rings & target tremor stay alive!
   */
  function createTimeScaleController(opts) {
    const cfg = Object.assign({
      maxHitStopFrames: 8,
      vfxTimeScaleDuringHitStop: 1.0,
      vfxMinScaleDuringSlowMo: 0.45,
    }, opts || {});

    let hitStopFrames = 0;
    let slowMoRemainingSec = 0;
    let slowMoDurationSec = 0;
    let slowMoMinScale = 1.0;

    return {
      triggerHitStop(frames) {
        const f = Math.max(0, Math.min(cfg.maxHitStopFrames, Math.round(frames || 0)));
        if (f > hitStopFrames) hitStopFrames = f;
      },
      triggerKillSlowMo(scale, durationMs) {
        if (prefersReducedMotion()) return;
        const dur = Math.max(0.03, (durationMs || 140) / 1000);
        slowMoMinScale = Math.max(0.08, Math.min(0.85, scale != null ? scale : 0.22));
        slowMoDurationSec = Math.max(slowMoDurationSec, dur);
        slowMoRemainingSec = Math.max(slowMoRemainingSec, dur);
      },
      step(realDt) {
        const dt = Math.min(0.05, Math.max(0.001, realDt || (1 / 60)));
        if (hitStopFrames > 0) {
          hitStopFrames = Math.max(0, hitStopFrames - dt * 60);
          return {
            simDt: 0,
            vfxDt: dt * cfg.vfxTimeScaleDuringHitStop,
            inHitStop: true,
            slowMoFactor: 0,
            hitStopRemaining: hitStopFrames,
          };
        }
        let slowMoFactor = 1.0;
        if (slowMoRemainingSec > 0) {
          slowMoRemainingSec = Math.max(0, slowMoRemainingSec - dt);
          const progress = 1 - slowMoRemainingSec / Math.max(0.001, slowMoDurationSec);
          // Smooth quadratic ease back to 1.0 so recovery feels crisp, never sluggish
          slowMoFactor = slowMoMinScale + (1.0 - slowMoMinScale) * (progress * progress);
          if (slowMoRemainingSec <= 0) {
            slowMoDurationSec = 0;
            slowMoMinScale = 1.0;
            slowMoFactor = 1.0;
          }
        }
        return {
          simDt: dt * slowMoFactor,
          vfxDt: dt * Math.max(cfg.vfxMinScaleDuringSlowMo, slowMoFactor),
          inHitStop: false,
          slowMoFactor,
          hitStopRemaining: 0,
        };
      },
      isFrozen() { return hitStopFrames > 0; },
      reset() {
        hitStopFrames = 0;
        slowMoRemainingSec = 0;
        slowMoDurationSec = 0;
        slowMoMinScale = 1.0;
      },
    };
  }

  function createFeedbackController(opts) {
    const cfg = Object.assign({
      shakeScale: 1.0,
      maxOffsetPx: 6.5,
      maxRollDeg: 1.1,
      maxZoomPunch: 0.055,
      traumaDecayPerSec: 2.8,
      zoomDecayPerSec: 9.5,
      visualTraumaThreshold: 0.22,
      reticleLock: false,
    }, opts || {});

    let trauma = 0;
    let sign = 1;
    let tick = 0;
    let dirX = 0;
    let dirY = 0;
    let zoomOffset = 0;

    return {
      FEEDBACK_TIERS,
      trigger(tierName, scaleOrOpts) {
        const tier = FEEDBACK_TIERS[tierName] || FEEDBACK_TIERS.small;
        const isObj = scaleOrOpts && typeof scaleOrOpts === 'object';
        const mult = typeof scaleOrOpts === 'number'
          ? scaleOrOpts
          : (isObj && typeof scaleOrOpts.scale === 'number' ? scaleOrOpts.scale : 1.0);
        trauma = Math.min(1.0, Math.max(trauma, tier.trauma * mult));
        sign = -sign;
        if (isObj && Number.isFinite(scaleOrOpts.angle)) {
          dirX = Math.cos(scaleOrOpts.angle);
          dirY = Math.sin(scaleOrOpts.angle);
        } else {
          dirX = sign * 0.85;
          dirY = -0.5;
        }
        const zp = isObj && typeof scaleOrOpts.zoomPunch === 'number'
          ? scaleOrOpts.zoomPunch
          : (tier.zoomPunch || 0) * mult;
        zoomOffset = Math.min(cfg.maxZoomPunch, Math.max(zoomOffset, zp));
        return tier;
      },
      step(dt) {
        const d = Math.max(0, dt || (1 / 60));
        tick += 1;
        trauma = Math.max(0, trauma - cfg.traumaDecayPerSec * d);
        if (zoomOffset > 0) {
          zoomOffset *= Math.exp(-cfg.zoomDecayPerSec * d);
          if (zoomOffset < 0.0008) zoomOffset = 0;
        }
      },
      getWorldShake() {
        if (prefersReducedMotion()) {
          return { x: 0, y: 0, rollRad: 0, zoom: 1.0, trauma };
        }
        const zoom = 1.0 + zoomOffset * cfg.shakeScale;
        if (trauma < cfg.visualTraumaThreshold) {
          return { x: 0, y: 0, rollRad: 0, zoom, trauma };
        }
        const t = (trauma - cfg.visualTraumaThreshold) / (1.0 - cfg.visualTraumaThreshold);
        const q = t * t * cfg.shakeScale;
        const osc = Math.sin(tick * 1.9) >= 0 ? 1 : -1;
        const rollRad = (sign * q * cfg.maxRollDeg * Math.PI) / 180;
        if (cfg.reticleLock) {
          // Cooper Ch. 8: reticle-safe pure roll shake (zero X/Y translation drift)
          return { x: 0, y: 0, rollRad, zoom, trauma };
        }
        return {
          x: (dirX * 0.65 + sign * osc * 0.35) * q * cfg.maxOffsetPx,
          y: (dirY * 0.55 - 0.35) * q * cfg.maxOffsetPx,
          rollRad,
          zoom,
          trauma,
        };
      },
      setConfig(patch) {
        Object.assign(cfg, patch || {});
      },
      getConfig() {
        return Object.assign({}, cfg);
      },
    };
  }

  // Backward-compatible simple actor recoil helpers
  function applyActorRecoil(actor, impulseX, impulseY, pauseFrames) {
    if (!actor) return;
    actor.hitRecoilX = Math.max(-10, Math.min(10, (actor.hitRecoilX || 0) + (impulseX || 0)));
    actor.hitRecoilY = Math.max(-10, Math.min(10, (actor.hitRecoilY || 0) + (impulseY || 0)));
    if (pauseFrames && pauseFrames > 0) {
      actor.hitPauseFrames = Math.max(actor.hitPauseFrames || 0, pauseFrames);
    }
  }

  function stepActorRecoil(actor, damp) {
    if (!actor) return false;
    const d = typeof damp === 'number' ? damp : 0.64;
    if (actor.hitRecoilX) {
      actor.hitRecoilX *= d;
      if (Math.abs(actor.hitRecoilX) < 0.12) actor.hitRecoilX = 0;
    }
    if (actor.hitRecoilY) {
      actor.hitRecoilY *= d;
      if (Math.abs(actor.hitRecoilY) < 0.12) actor.hitRecoilY = 0;
    }
    if (actor.hitPauseFrames > 0) {
      actor.hitPauseFrames -= 1;
      return true;
    }
    return false;
  }

  /**
   * LUDUS-HARNESS v8.16 — Full Per-Actor Post-Hit Reaction
   * (Williams pp. 99-105 Ken Harris 1-Frame Pure Contact Extreme + Alternating Tremor +
   *  Disney Volume-Preserving Squash-Stretch + 2-Stage Flash).
   * Call `triggerActorHitReaction(target, hitAngle, 'heavy')` on hit, read Frame-0 Pure Contact via
   * `getActorHitPose(target)`, and advance with `stepActorHitReaction(target, vfxDt)` every visual frame.
   */
  function triggerActorHitReaction(actor, angle, tierOrOpts) {
    if (!actor) return;
    const isStr = typeof tierOrOpts === 'string';
    const tierName = isStr ? tierOrOpts : ((tierOrOpts && tierOrOpts.tier) || 'medium');
    const tier = FEEDBACK_TIERS[tierName] || FEEDBACK_TIERS.medium;
    const opts = isStr ? {} : (tierOrOpts || {});
    const ang = Number.isFinite(angle) ? angle : 0;

    const recoil = opts.recoilPx != null ? opts.recoilPx : tier.recoilPx;
    const pauseFrames = opts.pauseFrames != null ? opts.pauseFrames : tier.hitStopFrames;
    const sq = Math.max(0, Math.min(0.34, opts.squash != null ? opts.squash : tier.squash));
    const horiz = Math.abs(Math.cos(ang)) >= Math.abs(Math.sin(ang));
    // Disney *Illusion of Life* flour-sack strict volume conservation: scaleX * scaleY === 1.0
    const pendingDeform = horiz ? -sq : sq;
    const pureContactSteps = Math.max(0, Math.floor(Number(opts.pureContactSteps) || 0));
    const flashFrames = opts.flashFrames != null ? opts.flashFrames : 5;

    actor._hitReact = {
      angle: ang,
      tremorAmp: opts.tremorPx != null ? opts.tremorPx : tier.tremorPx,
      tremorTick: 0,
      tremorFrames: Math.max(3, pauseFrames + 2),
      deform: 0,
      velDeform: 0,
      scaleX: 1,
      scaleY: 1,
      flashFrames,
      flashMaxFrames: flashFrames,
      flashTint: opts.flashTint || '#fbbf24',
      // Ken Harris 1-Frame Pure Contact Extreme (Williams pp. 99-105)
      contactPendingSnap: true,
      pureContactStepsRemaining: pureContactSteps,
      pendingDeform,
      pendingRecoilX: Math.cos(ang) * recoil,
      pendingRecoilY: Math.sin(ang) * recoil,
      pendingPauseFrames: pauseFrames,
      lastTremorX: 0,
      lastTremorY: 0,
      lastFlashPhase: 'white',
      lastFlashAlpha: 1.0,
    };
  }

  function getActorHitPose(actor) {
    if (!actor) {
      return {
        isPureContact: false,
        offsetX: 0,
        offsetY: 0,
        tremorX: 0,
        tremorY: 0,
        scaleX: 1,
        scaleY: 1,
        flashPhase: 'none',
        flashAlpha: 0,
        flashTint: '#fbbf24',
      };
    }
    const hr = actor._hitReact;
    if (!hr) {
      return {
        isPureContact: false,
        offsetX: actor.hitRecoilX || 0,
        offsetY: actor.hitRecoilY || 0,
        tremorX: 0,
        tremorY: 0,
        scaleX: 1,
        scaleY: 1,
        flashPhase: 'none',
        flashAlpha: 0,
        flashTint: '#fbbf24',
      };
    }
    if (hr.contactPendingSnap) {
      return {
        isPureContact: true,
        offsetX: 0,
        offsetY: 0,
        tremorX: 0,
        tremorY: 0,
        scaleX: 1,
        scaleY: 1,
        flashPhase: 'white',
        flashAlpha: 1.0,
        flashTint: hr.flashTint,
      };
    }
    return {
      isPureContact: false,
      offsetX: (actor.hitRecoilX || 0) + (hr.lastTremorX || 0),
      offsetY: (actor.hitRecoilY || 0) + (hr.lastTremorY || 0),
      tremorX: hr.lastTremorX || 0,
      tremorY: hr.lastTremorY || 0,
      scaleX: hr.scaleX,
      scaleY: hr.scaleY,
      flashPhase: hr.lastFlashPhase || 'none',
      flashAlpha: hr.lastFlashAlpha || 0,
      flashTint: hr.flashTint,
    };
  }

  function stepActorHitReaction(actor, dt) {
    if (!actor) {
      return { isPureContact: false, offsetX: 0, offsetY: 0, tremorX: 0, tremorY: 0, scaleX: 1, scaleY: 1, flashPhase: 'none', flashAlpha: 0, frozen: false };
    }
    const d = Math.min(0.05, Math.max(0.001, dt || (1 / 60)));
    const fs = d * 60;
    const hr = actor._hitReact;
    if (!hr) {
      const frozen = stepActorRecoil(actor);
      return {
        isPureContact: false,
        offsetX: actor.hitRecoilX || 0,
        offsetY: actor.hitRecoilY || 0,
        tremorX: 0,
        tremorY: 0,
        scaleX: 1,
        scaleY: 1,
        flashPhase: 'none',
        flashAlpha: 0,
        frozen,
      };
    }

    // 0. Ken Harris Pure Contact hold for step-before-render loops (`{ pureContactSteps: 1 }`)
    if (hr.pureContactStepsRemaining > 0) {
      hr.pureContactStepsRemaining -= 1;
      hr.scaleX = 1;
      hr.scaleY = 1;
      hr.lastTremorX = 0;
      hr.lastTremorY = 0;
      hr.lastFlashPhase = 'white';
      hr.lastFlashAlpha = 1.0;
      return {
        isPureContact: true,
        offsetX: 0,
        offsetY: 0,
        tremorX: 0,
        tremorY: 0,
        scaleX: 1,
        scaleY: 1,
        flashPhase: 'white',
        flashAlpha: 1.0,
        flashTint: hr.flashTint,
        frozen: (hr.pendingPauseFrames || 0) > 0,
      };
    }

    // First active snap out of Pure Contact into peak squash & recoil
    let justSnapped = false;
    if (hr.contactPendingSnap) {
      hr.contactPendingSnap = false;
      justSnapped = true;
      applyActorRecoil(actor, hr.pendingRecoilX, hr.pendingRecoilY, hr.pendingPauseFrames);
      hr.deform = hr.pendingDeform;
      hr.velDeform = 0;
      hr.scaleX = Math.max(0.64, Math.min(1.48, 1 + hr.deform));
      hr.scaleY = 1 / hr.scaleX;
    }

    const frozen = stepActorRecoil(actor);

    // 1. Williams alternating perpendicular hitstop tremor: (-1)^k * A0 * gamma^k
    let tremorX = 0;
    let tremorY = 0;
    if (hr.tremorFrames > 0) {
      hr.tremorTick += 1;
      hr.tremorFrames = Math.max(0, hr.tremorFrames - fs);
      const decay = Math.pow(0.76, hr.tremorTick - 1);
      const sign = (hr.tremorTick % 2 === 0 ? 1 : -1);
      const perpAngle = hr.angle + Math.PI * 0.5;
      const mag = sign * hr.tremorAmp * decay;
      tremorX = Math.cos(perpAngle) * mag;
      tremorY = Math.sin(perpAngle) * mag;
    }

    // 2. Volume-preserving critically damped elastic spring back to (1, 1) (`scaleX * scaleY === 1.0`)
    if (!justSnapped) {
      const stiffness = 260;
      const damping = 18;
      hr.velDeform = (hr.velDeform || 0) + (-(hr.deform || 0) * stiffness - (hr.velDeform || 0) * damping) * d;
      hr.deform = Math.max(-0.36, Math.min(0.36, (hr.deform || 0) + hr.velDeform * d));
      hr.scaleX = Math.max(0.64, Math.min(1.48, 1 + hr.deform));
      hr.scaleY = 1 / hr.scaleX;
    }

    // 3. 2-Stage Hit-Flash: Frames 0–2 stark white silhouette -> Frames 3–5 tinted rim afterglow
    let flashPhase = 'none';
    let flashAlpha = 0;
    if (hr.flashFrames > 0) {
      const elapsed = hr.flashMaxFrames - hr.flashFrames;
      if (elapsed < 2.2) {
        flashPhase = 'white';
        flashAlpha = 0.92;
      } else {
        flashPhase = 'tint';
        flashAlpha = Math.max(0, (hr.flashFrames / Math.max(1, hr.flashMaxFrames - 2)) * 0.65);
      }
      hr.flashFrames = Math.max(0, hr.flashFrames - fs);
    }

    hr.lastTremorX = tremorX;
    hr.lastTremorY = tremorY;
    hr.lastFlashPhase = flashPhase;
    hr.lastFlashAlpha = flashAlpha;

    return {
      isPureContact: false,
      offsetX: (actor.hitRecoilX || 0) + tremorX,
      offsetY: (actor.hitRecoilY || 0) + tremorY,
      tremorX,
      tremorY,
      scaleX: hr.scaleX,
      scaleY: hr.scaleY,
      flashPhase,
      flashAlpha,
      flashTint: hr.flashTint,
      frozen,
    };
  }

  /**
   * Cooper (Game Anim Ch. 14) Asymmetric Hitbox / Hurtbox Forgiveness:
   * - Player: hurtbox shrinks inward (`0.78`), hitbox expands (`1.12`) -> `playerHurtbox < visual <= playerHitbox`.
   * - Enemy: hitbox shrinks (`0.90`), hurtbox expands (`1.08`) -> generous player offense & fair defense.
   * Preserves box center proportionally for both top-left (`{ x, y, w, h }`) and centered (`opts.centered: true`) boxes.
   */
  function computeForgivingBoxes(visualBox, role, opts) {
    const vb = visualBox || { x: 0, y: 0, w: 0, h: 0 };
    const o = opts || {};
    const isPlayer = (role || 'player') === 'player';
    const defaultHurt = isPlayer ? 0.78 : 1.08;
    const defaultHit = isPlayer ? 1.12 : 0.90;
    const hurtScaleX = o.hurtScaleX != null ? o.hurtScaleX : (o.hurtScale != null ? o.hurtScale : defaultHurt);
    const hurtScaleY = o.hurtScaleY != null ? o.hurtScaleY : (o.hurtScale != null ? o.hurtScale : defaultHurt);
    const hitScaleX = o.hitScaleX != null ? o.hitScaleX : (o.hitScale != null ? o.hitScale : defaultHit);
    const hitScaleY = o.hitScaleY != null ? o.hitScaleY : (o.hitScale != null ? o.hitScale : defaultHit);
    const centered = Boolean(o.centered || o.anchor === 'center');

    const scaleBox = (sx, sy) => {
      const nw = vb.w * sx;
      const nh = vb.h * sy;
      return {
        x: centered ? vb.x : vb.x + (vb.w - nw) * 0.5,
        y: centered ? vb.y : vb.y + (vb.h - nh) * 0.5,
        w: nw,
        h: nh,
      };
    };

    const hurtbox = scaleBox(hurtScaleX, hurtScaleY);
    const hitbox = scaleBox(hitScaleX, hitScaleY);
    const visArea = Math.max(1e-9, vb.w * vb.h);
    const hurtboxToVisualRatio = Math.sqrt((hurtbox.w * hurtbox.h) / visArea);
    const hitboxToVisualRatio = Math.sqrt((hitbox.w * hitbox.h) / visArea);

    return {
      hurtbox,
      hitbox,
      hurtboxToVisualRatio,
      hitboxToVisualRatio,
    };
  }

  function attachInputHygiene(onReleaseAll) {
    if (typeof root.addEventListener !== 'function' || typeof onReleaseAll !== 'function') return;
    root.addEventListener('blur', onReleaseAll);
    if (typeof document !== 'undefined') {
      document.addEventListener('visibilitychange', () => {
        if (document.hidden) onReleaseAll();
      });
    }
  }

  function stepGhostHp(ghostMap, entityId, hp, maxHp) {
    if (!ghostMap || entityId == null) return hp;
    let g = ghostMap.get(entityId);
    if (g == null || g < hp) g = hp;
    else g += (hp - g) * 0.14;
    if (Math.abs(g - hp) < 0.25) g = hp;
    ghostMap.set(entityId, g);
    return Math.min(maxHp || g, g);
  }

  function getComboTier(combo) {
    if (combo >= 60) return { tier: 'unstoppable', label: `${combo} HIT · UNSTOPPABLE`, color: '#fb7185' };
    if (combo >= 30) return { tier: 'overdrive', label: `${combo} HIT · OVERDRIVE`, color: '#38bdf8' };
    if (combo >= 10) return { tier: 'ace', label: `${combo} HIT · ACE`, color: '#fde047' };
    if (combo >= 2) return { tier: 'base', label: `${combo} HIT`, color: '#fbbf24' };
    return { tier: 'none', label: '', color: '#fbbf24' };
  }

  /**
   * LUDUS-HARNESS v5.3 — Overshoot-Pop Damage & Callout Floaters (`createDamageFloaters`)
   * Supports parabolic hit-vector throw, elastic pop-in scale (0.45 -> 1.38 -> 1.0),
   * crit/parry/break callouts & zero-box editorial rendering (`render(ctx)`).
   */
  function createDamageFloaters(maxItems) {
    const cap = maxItems || 36;
    const list = [];
    return {
      spawn(x, y, text, opts) {
        const o = opts || {};
        const hasAngle = Number.isFinite(o.angle);
        const kind = o.kind || (o.crit ? 'crit' : 'normal'); // 'normal' | 'crit' | 'parry' | 'break' | 'reject'
        const life = o.life || (kind === 'crit' || kind === 'parry' ? 38 : 28);
        const speed = o.speed || (kind === 'crit' ? 78 : 48);
        list.push({
          x,
          y,
          vx: o.vx != null ? o.vx : (hasAngle ? Math.cos(o.angle) * speed : 0),
          vy: o.vy != null ? o.vy : (hasAngle ? Math.sin(o.angle) * speed * 0.45 - 88 : -72),
          gravity: o.gravity != null ? o.gravity : (hasAngle ? 220 : 60),
          text: String(text),
          color: o.color || (kind === 'crit' ? '#fde047' : kind === 'parry' ? '#5eead4' : kind === 'reject' ? '#cbd5e1' : '#fffbeb'),
          strokeColor: o.strokeColor || 'rgba(15, 23, 42, 0.85)',
          size: o.size || (kind === 'crit' ? 20 : kind === 'parry' || kind === 'break' ? 18 : 14),
          life,
          maxLife: life,
          crit: kind === 'crit' || Boolean(o.crit),
          kind,
          scale: 0.45,
        });
        if (list.length > cap) list.shift();
      },
      step(dt) {
        const d = dt || (1 / 60);
        const fs = d * 60;
        for (let i = list.length - 1; i >= 0; i--) {
          const f = list[i];
          f.life -= fs;
          if (f.life <= 0) {
            list.splice(i, 1);
            continue;
          }
          const prog = 1 - f.life / Math.max(1, f.maxLife);
          // Elastic overshoot pop-in during first 22% of lifetime
          if (prog < 0.12) {
            const p = prog / 0.12;
            f.scale = 0.45 + (1.38 - 0.45) * p;
          } else if (prog < 0.28) {
            const p = (prog - 0.12) / 0.16;
            f.scale = 1.38 - 0.38 * p;
          } else {
            f.scale = 1.0;
          }
          f.x += f.vx * d;
          f.y += f.vy * d;
          f.vy += f.gravity * d;
          f.vx *= Math.pow(0.94, fs);
        }
      },
      render(ctx) {
        if (!ctx || !list.length) return;
        for (const f of list) {
          const u = Math.max(0, f.life / Math.max(1, f.maxLife));
          const alpha = u < 0.3 ? u / 0.3 : 1.0;
          ctx.save();
          ctx.translate(f.x, f.y);
          ctx.scale(f.scale, f.scale);
          ctx.globalAlpha = alpha;
          ctx.font = `800 ${f.size}px system-ui, -apple-system, sans-serif`;
          ctx.textAlign = 'center';
          ctx.textBaseline = 'middle';
          ctx.lineWidth = f.crit ? 4 : 3;
          ctx.lineJoin = 'round';
          ctx.strokeStyle = f.strokeColor;
          ctx.strokeText(f.text, 0, 0);
          ctx.fillStyle = f.color;
          ctx.fillText(f.text, 0, 0);
          ctx.restore();
        }
      },
      items() { return list; },
    };
  }

  /**
   * LUDUS-HARNESS v5.3 — Single-Call Combat Feedback Orchestrator (`createCombatFeedbackBus`)
   * Eliminates partial/forgotten post-hit wiring by coordinating all 9 feedback channels
   * through ONE `emitHitConfirm(hitData)` call + `emitNegativeFeedback(x, y, label)`.
   */
  function createCombatFeedbackBus(deps) {
    const d = deps || {};
    const feedback = d.feedback || createFeedbackController();
    const time = d.time || createTimeScaleController();
    const floaters = d.floaters || createDamageFloaters();
    const vfx = d.vfx || null;
    const audio = d.audio || null;

    return {
      feedback,
      time,
      floaters,
      vfx,
      audio,
      emitHitConfirm(hit) {
        const h = hit || {};
        const tier = h.isKill ? 'kill'
          : h.isParry ? 'parry'
            : h.isCrit ? 'crit'
              : (h.tier || 'medium');
        const angle = Number.isFinite(h.angle) ? h.angle : 0;
        const spec = FEEDBACK_TIERS[tier] || FEEDBACK_TIERS.medium;

        // 1. World camera directional shake + zoom punch
        feedback.trigger(tier, { angle, scale: h.shakeScale != null ? h.shakeScale : 1.0 });

        // 2. Decoupled dual-clock hitstop & kill/parry slow-mo
        if (spec.hitStopFrames > 0) time.triggerHitStop(h.hitStopFrames != null ? h.hitStopFrames : spec.hitStopFrames);
        if (spec.slowMoMs > 0 && (h.isKill || h.isParry || h.allowSlowMo)) {
          time.triggerKillSlowMo(h.isKill ? 0.20 : 0.35, spec.slowMoMs);
        }

        // 3. Target actor hit-reaction (Ken Harris pure contact + perpendicular tremor + squash-stretch + 2-stage flash + recoil)
        if (h.target) {
          triggerActorHitReaction(h.target, angle, {
            tier,
            flashTint: h.accentColor || '#fbbf24',
            pureContactSteps: h.pureContactSteps,
          });
        }

        // 4. Layered Post-Hit VFX (crossStar + cutLine + directional sparks + elliptical ring + dust + decal + impactFrame)
        if (vfx && typeof vfx.spawnHitImpact === 'function') {
          vfx.spawnHitImpact(h.x || 0, h.y || 0, {
            angle,
            tier,
            surface: h.surface || (h.isParry ? 'armor' : 'flesh'),
            accentColor: h.accentColor,
            coreColor: h.coreColor,
            flameColor: h.flameColor,
            flameTongues: h.flameTongues,
            scale: h.vfxScale,
            groundY: h.groundY,
            groundOffsetY: h.groundOffsetY,
            perspectiveY: h.perspectiveY,
            decal: h.decal,
          });
        }

        // 5. Overshoot damage / callout popup (universally clears above impact radius regardless of genre!)
        if (floaters && (h.damage != null || h.label)) {
          const txt = h.label || (h.isCrit ? `${h.damage}!` : `${h.damage}`);
          const popOffX = h.popupOffsetX != null ? h.popupOffsetX : 0;
          const vfxScale = Math.max(1.0, h.vfxScale || 1.0);
          const estImpactR = h.impactRadius != null
            ? h.impactRadius
            : ((tier === 'kill' || tier === 'parry' || tier === 'crit' || tier === 'heavy') ? 54 : 24) * vfxScale;
          const popOffY = h.popupOffsetY != null ? h.popupOffsetY : -Math.round(estImpactR + 10);
          floaters.spawn((h.x || 0) + popOffX, (h.y || 0) + popOffY, txt, {
            angle,
            kind: h.isParry ? 'parry' : h.isCrit ? 'crit' : 'normal',
            color: h.popupColor,
          });
        }

        // 6. Layered WebAudio impact synthesis with pitch variation & ducking
        if (audio && typeof audio.playHitImpact === 'function') {
          audio.playHitImpact({
            tier,
            surface: h.surface || (h.isParry ? 'armor' : 'flesh'),
            combo: h.combo || 0,
            isCrit: Boolean(h.isCrit),
            isKill: Boolean(h.isKill),
            isParry: Boolean(h.isParry),
          });
        }

        return { tier, hitStopFrames: spec.hitStopFrames, slowMoMs: spec.slowMoMs };
      },
      emitNegativeFeedback(x, y, label, target) {
        // Anthropy & Clark robust negative feedback ("shovel hitting metal ting")
        if (target) {
          triggerActorHitReaction(target, Math.PI, { tier: 'small', recoilPx: 2.0, tremorPx: 2.2, squash: 0.06, flashFrames: 2, flashTint: '#94a3b8' });
        }
        if (vfx && typeof vfx.spawnHitCross === 'function') {
          vfx.spawnHitCross(x || 0, y || 0, 0.78, { radius: 14, coreColor: '#e2e8f0', accentColor: '#94a3b8', life: 4 });
        }
        if (floaters && label) {
          floaters.spawn(x || 0, (y || 0) - 14, label, { kind: 'reject', vy: -42, life: 24 });
        }
        if (audio && typeof audio.playRejectTing === 'function') {
          audio.playRejectTing();
        }
      },
    };
  }

  const api = {
    FEEDBACK_TIERS,
    prefersReducedMotion,
    createTimeScaleController,
    createFeedbackController,
    applyActorRecoil,
    stepActorRecoil,
    triggerActorHitReaction,
    getActorHitPose,
    stepActorHitReaction,
    computeForgivingBoxes,
    attachInputHygiene,
    stepGhostHp,
    getComboTier,
    createDamageFloaters,
    createCombatFeedbackBus,
  };

  if (typeof module !== 'undefined' && module.exports) {
    module.exports = api;
  } else {
    root.LudusGameFeelKit = api;
  }
})(typeof globalThis !== 'undefined' ? globalThis : window);
