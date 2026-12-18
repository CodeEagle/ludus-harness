/**
 * LUDUS-HARNESS v5.8 — Universal Zero-Death Contextual Onboarding, Kishōtenketsu Pacing &
 * Working-Memory Budget Kit (`runtime/ludus_onboarding_kit.js`)
 *
 * Directly translates Celia Hodent (*The Gamer's Brain* — Lock-Before-Key, Learning-by-Doing,
 * <= 3-4 working-memory chunks, zero blocking tutorial walls) and Anna Anthropy & Naomi Clark
 * (*A Game Design Vocabulary* — Safe Intro -> Escalation -> Inversion -> Resolution):
 *
 * 1. `createContextualOnboarding(steps, opts)`:
 *    - Enforces Hodent's `<= 3` concurrent cognitive chunks cap.
 *    - Progresses ONLY when the player actually performs each verb (`markDone(id)`) — zero passive
 *      reading walls, zero timed auto-dismiss while the player hasn't acted!
 *    - Supports Lock-Before-Key contextual nudges (`nudge(text, durationSec)`) and frameless
 *      editorial Canvas rendering (`render(ctx, width, height)`) occupying <= 2.5% viewport.
 * 2. `createPacingDirector(opts)`:
 *    - Computes a smooth universal conflict-intensity curve `intensity in [0, 1]` across
 *      `exposition -> escalation -> climax -> resolution`, feeding both Bruce Block visual tension
 *      and `LudusAdaptiveBgmKit.setIntensity(I)`!
 */
(function (root) {
  'use strict';

  function createContextualOnboarding(rawSteps, opts) {
    const cfg = Object.assign({
      maxVisibleChunks: 3, // Hodent Ch 4 working-memory budget cap (never > 4!)
      fadeOutSpeed: 1.8,
      bottomOffsetPx: 14,
      font: '700 13px system-ui, -apple-system, sans-serif',
    }, opts || {});

    const steps = (rawSteps || []).slice(0, 6).map((s, idx) => ({
      id: s.id || `step_${idx}`,
      key: s.key || '',
      label: s.label || String(s.id || ''),
      done: false,
    }));

    let alpha = 1.0;
    let activeNudge = null; // { text, remainingSec, maxSec }
    let elapsedSec = 0;

    return {
      steps,
      markDone(id) {
        let changed = false;
        for (const s of steps) {
          if (s.id === id && !s.done) {
            s.done = true;
            changed = true;
          }
        }
        return changed;
      },
      nudge(text, durationSec) {
        if (!text) return;
        const dur = Math.max(1.2, durationSec || 2.8);
        activeNudge = { text: String(text), remainingSec: dur, maxSec: dur };
      },
      isComplete() {
        return steps.length === 0 || steps.every(s => s.done);
      },
      getVisibleSteps() {
        const pending = steps.filter(s => !s.done);
        return pending.slice(0, Math.min(4, cfg.maxVisibleChunks));
      },
      step(dt) {
        const d = Math.min(0.05, Math.max(0.001, dt || (1 / 60)));
        elapsedSec += d;
        if (this.isComplete()) {
          alpha = Math.max(0, alpha - cfg.fadeOutSpeed * d);
        }
        if (activeNudge) {
          activeNudge.remainingSec -= d;
          if (activeNudge.remainingSec <= 0) activeNudge = null;
        }
      },
      render(ctx, width, height) {
        if (!ctx) return;
        const w = width || 1280;
        const h = height || 720;

        // 1. Contextual Lock-Before-Key Nudge (top-center subtle floating cue, never modal!)
        if (activeNudge) {
          const u = Math.min(1, activeNudge.remainingSec / Math.min(0.6, activeNudge.maxSec));
          ctx.save();
          ctx.globalAlpha = u * 0.94;
          ctx.font = '800 15px system-ui, -apple-system, sans-serif';
          ctx.textAlign = 'center';
          ctx.lineWidth = 4;
          ctx.lineJoin = 'round';
          ctx.strokeStyle = 'rgba(18, 14, 26, 0.88)';
          ctx.fillStyle = '#fde047';
          ctx.strokeText(activeNudge.text, w * 0.5, 104);
          ctx.fillText(activeNudge.text, w * 0.5, 104);
          ctx.restore();
        }

        // 2. Frameless <=3-chunk Action-Verified Micro-Checklist (fades automatically once learned!)
        if (alpha <= 0.02 || steps.length === 0) return;
        const visible = this.getVisibleSteps();
        if (!visible.length) return;

        const parts = visible.map(s => (s.key ? `[${s.key}] ${s.label}` : s.label));
        const line = parts.join('  ·  ');
        ctx.save();
        ctx.globalAlpha = alpha * 0.88;
        ctx.font = cfg.font;
        ctx.textAlign = 'center';
        ctx.lineWidth = 3.5;
        ctx.lineJoin = 'round';
        ctx.strokeStyle = 'rgba(18, 14, 26, 0.90)';
        ctx.fillStyle = '#f8f4ec';
        ctx.strokeText(line, w * 0.5, h - cfg.bottomOffsetPx);
        ctx.fillText(line, w * 0.5, h - cfg.bottomOffsetPx);
        ctx.restore();
      },
      getAlpha() { return alpha; },
      reset() {
        for (const s of steps) s.done = false;
        alpha = 1.0;
        activeNudge = null;
        elapsedSec = 0;
      },
    };
  }

  /**
   * Universal Kishōtenketsu & Bruce Block Conflict-Intensity Director (`createPacingDirector`)
   * Maps any game's real-time state `{ playerHpRatio, threatRatio, combo, isClimax, isResolved }`
   * into `{ phase, intensity }` driving adaptive BGM & visual contrast curves.
   */
  function createPacingDirector(opts) {
    const cfg = Object.assign({
      smoothing: 0.08,
    }, opts || {});

    let intensity = 0.20;
    let phase = 'exposition'; // 'exposition' | 'escalation' | 'climax' | 'resolution'

    return {
      update(signals) {
        const s = signals || {};
        if (s.isResolved) {
          phase = 'resolution';
          intensity += (0.12 - intensity) * cfg.smoothing * 2;
          return { phase, intensity };
        }
        const hpDanger = s.playerHpRatio != null ? Math.max(0, 1 - s.playerHpRatio) : 0;
        const threat = s.threatRatio != null ? Math.max(0, Math.min(1, s.threatRatio)) : 0.35;
        const comboBoost = Math.min(0.25, Math.max(0, (s.combo || 0) * 0.04));
        const raw = s.isClimax
          ? Math.max(0.85, 0.72 + hpDanger * 0.25 + comboBoost)
          : Math.min(1, 0.18 + threat * 0.48 + hpDanger * 0.32 + comboBoost);

        intensity += (raw - intensity) * cfg.smoothing;
        if (intensity >= 0.80 || s.isClimax) phase = 'climax';
        else if (intensity >= 0.42) phase = 'escalation';
        else phase = 'exposition';
        return { phase, intensity };
      },
      getState() { return { phase, intensity }; },
      reset() { intensity = 0.20; phase = 'exposition'; },
    };
  }

  /**
   * Architectural Kishōtenketsu 4-Beat Teaching & Skill-Gate Director (Totten Ch. 3 & Ch. 8):
   * Guides levels through Safe Sandbox (`safe_intro`) -> Development (`escalate`) ->
   * Twist (`twist`) -> Mastery Exam (`mastery_exam`) with demonstrative in-world cues!
   */
  function createKishotenketsuDirector(stages) {
    const beats = (stages && stages.length ? stages : [
      { id: 'ki', beat: 'safe_intro', hazardRatio: 0.25 },
      { id: 'sho', beat: 'escalate', hazardRatio: 0.60 },
      { id: 'ten', beat: 'twist', hazardRatio: 0.85 },
      { id: 'ketsu', beat: 'mastery_exam', hazardRatio: 1.0 },
    ]).map((s) => Object.assign({ passed: false }, s));
    const skillGates = new Map();
    const demonstrativeCues = [];
    let currentIdx = 0;

    return {
      registerSkillGate(stageId, predicateFn) {
        skillGates.set(stageId, predicateFn);
      },
      triggerDemonstrativeCue(entityId, targetPos, label) {
        demonstrativeCues.push({ entityId, targetPos, label: label || '', triggeredAt: Date.now() });
        return demonstrativeCues[demonstrativeCues.length - 1];
      },
      evaluate(worldState) {
        const cur = beats[currentIdx];
        if (!cur) return { beat: 'complete', stageIndex: currentIdx, completed: true };
        const gate = skillGates.get(cur.id);
        if (gate && gate(worldState)) {
          cur.passed = true;
          if (currentIdx < beats.length - 1) currentIdx += 1;
        }
        return {
          beat: beats[currentIdx].beat,
          stageId: beats[currentIdx].id,
          stageIndex: currentIdx,
          hazardRatio: beats[currentIdx].hazardRatio,
          completed: beats.every((b) => b.passed),
          demonstrativeCueCount: demonstrativeCues.length,
        };
      },
      getState() {
        return {
          stageIndex: currentIdx,
          current: beats[currentIdx] || null,
          passedCount: beats.filter((b) => b.passed).length,
          totalStages: beats.length,
          demonstrativeCueCount: demonstrativeCues.length,
        };
      },
    };
  }

  const api = { createContextualOnboarding, createPacingDirector, createKishotenketsuDirector };
  if (typeof module !== 'undefined' && module.exports) {
    module.exports = api;
  } else {
    root.LudusOnboardingKit = api;
  }
})(typeof globalThis !== 'undefined' ? globalThis : window);
