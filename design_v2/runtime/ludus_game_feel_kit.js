/**
 * LUDUS-HARNESS v4.4 — Reusable Zero-CDN Game Feel, Decoupled Trauma Camera & Input Hygiene Kit
 * (`runtime/ludus_game_feel_kit.js`)
 *
 * Absorbs battle-tested patterns from Swink, Cooper, Eiserloh & OpenGame (`game-feel-craft.md`):
 * 1. Proportional 3-Tier Feedback (`small` / `medium` / `heavy`) — NEVER fires global hitstop or
 *    whole-screen wobble on rapid-fire light chip hits!
 * 2. Decoupled World-Only Camera Trauma (`trauma^2` quadratic ease) — shakes backdrop/enemies/VFX
 *    while keeping the player's own avatar, aiming reticle & cursor 100% rock-steady.
 * 3. Per-Actor Reciprocal Hit-Recoil (`applyActorRecoil` / `stepActorRecoil`) — struck enemies
 *    visibly flinch and micro-pause on armor impact without freezing player controls.
 * 4. Bulletproof Keyboard Input Hygiene (`attachInputHygiene`) — clears stuck directional keys on
 *    `window.blur` & `visibilitychange` (preserving `Shift` focus/dash) and respects `prefers-reduced-motion`.
 */
(function (root) {
  'use strict';

  const FEEDBACK_TIERS = Object.freeze({
    small: { trauma: 0.12, hitStopFrames: 0, sparks: 3, recoilPx: 3.5 },
    medium: { trauma: 0.38, hitStopFrames: 2, sparks: 8, recoilPx: 5.5 },
    heavy: { trauma: 0.78, hitStopFrames: 4, sparks: 16, recoilPx: 8.0 },
  });

  function prefersReducedMotion() {
    try {
      return Boolean(root.matchMedia && root.matchMedia('(prefers-reduced-motion: reduce)').matches);
    } catch (_) {
      return false;
    }
  }

  function createFeedbackController(opts) {
    const cfg = Object.assign({
      shakeScale: 1.0,
      maxOffsetPx: 6.0,
      maxRollDeg: 0.9,
      traumaDecayPerSec: 2.8,
      visualTraumaThreshold: 0.22,
    }, opts || {});

    let trauma = 0;
    let sign = 1;
    let tick = 0;

    return {
      FEEDBACK_TIERS,
      trigger(tierName, scale) {
        const tier = FEEDBACK_TIERS[tierName] || FEEDBACK_TIERS.small;
        const mult = typeof scale === 'number' ? scale : 1.0;
        trauma = Math.min(1.0, Math.max(trauma, tier.trauma * mult));
        sign = -sign;
        return tier;
      },
      step(dt) {
        tick += 1;
        trauma = Math.max(0, trauma - cfg.traumaDecayPerSec * Math.max(0, dt || (1 / 60)));
      },
      getWorldShake() {
        if (prefersReducedMotion() || trauma < cfg.visualTraumaThreshold) {
          return { x: 0, y: 0, rollRad: 0, trauma };
        }
        const t = (trauma - cfg.visualTraumaThreshold) / (1.0 - cfg.visualTraumaThreshold);
        const q = t * t * cfg.shakeScale;
        const osc = Math.sin(tick * 1.9) >= 0 ? 1 : -1;
        return {
          x: sign * osc * q * cfg.maxOffsetPx,
          y: -q * cfg.maxOffsetPx * 0.65,
          rollRad: (sign * q * cfg.maxRollDeg * Math.PI) / 180,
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

  function applyActorRecoil(actor, impulseX, impulseY, pauseFrames) {
    if (!actor) return;
    actor.hitRecoilX = Math.max(-8, Math.min(8, (actor.hitRecoilX || 0) + (impulseX || 0)));
    actor.hitRecoilY = Math.max(-9, Math.min(9, (actor.hitRecoilY || 0) + (impulseY || 0)));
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
      return true; // actor micro-frozen this frame
    }
    return false;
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

  function createDamageFloaters(maxItems) {
    const cap = maxItems || 32;
    const list = [];
    return {
      spawn(x, y, text, opts) {
        const o = opts || {};
        list.push({
          x,
          y,
          vx: o.vx || 0,
          vy: o.vy != null ? o.vy : -52,
          text: String(text),
          color: o.color || '#fef08a',
          size: o.size || 13,
          life: o.life || 28,
          maxLife: o.life || 28,
          crit: Boolean(o.crit),
        });
        if (list.length > cap) list.shift();
      },
      step(dt) {
        const d = dt || (1 / 60);
        for (let i = list.length - 1; i >= 0; i--) {
          const f = list[i];
          f.life -= 1;
          if (f.life <= 0) {
            list.splice(i, 1);
            continue;
          }
          f.x += f.vx * d;
          f.y += f.vy * d;
          f.vy *= 0.92;
        }
      },
      items() { return list; },
    };
  }

  const api = {
    FEEDBACK_TIERS,
    prefersReducedMotion,
    createFeedbackController,
    applyActorRecoil,
    stepActorRecoil,
    attachInputHygiene,
    stepGhostHp,
    getComboTier,
    createDamageFloaters,
  };

  if (typeof module !== 'undefined' && module.exports) {
    module.exports = api;
  } else {
    root.LudusGameFeelKit = api;
  }
})(typeof globalThis !== 'undefined' ? globalThis : window);
