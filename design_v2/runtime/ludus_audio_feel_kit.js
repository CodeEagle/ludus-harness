/**
 * LUDUS-HARNESS v5.3 — Zero-CDN Vertical-Layered Procedural Combat Audio & Anti-Repetition Kit
 * (`runtime/ludus_audio_feel_kit.js`)
 *
 * Directly translates Stevens & Raybould (*The Game Audio Tutorial*), Aaron Marks (*Complete Guide
 * to Game Audio*), Steve Swink (*Game Feel*), and Anthropy & Clark (*A Game Design Vocabulary*)
 * into a reusable browser-native WebAudio engine:
 *
 * 1. Vertical 3-Layer Impact Synthesis (`Transient Attack` x `Material Body` x `Debris/Reverb Tail`)
 *    differentiated by surface (`armor` / `flesh` / `energy` / `wood`) & tier (`small..kill`).
 * 2. Anti-Repetition Combinatorial Randomization (non-repeating variant shuffle + ±9% pitch jitter
 *    + subtle gain variance) so 100 rapid sword hits never trigger ear-fatiguing machine-gun effect.
 * 3. Stevens `0.3s` Voice-Avalanche Cap Limiter (max 4 impact voices per 300ms sliding window) +
 *    Master DynamicsCompressor to guarantee zero digital clipping or phase-cancellation mud.
 * 4. Climax Pre-Ducking Bus (`duckAmbientBus`) so heavy/crit/parry/kill hits cut cleanly through BGM.
 * 5. Combo Semitone Escalation & Anthropy Robust Negative Feedback (`playRejectTing`).
 */
(function (root) {
  'use strict';

  const SURFACE_PROFILES = Object.freeze({
    armor:  { transientHz: 2600, bodyHz: 420, bodyEndHz: 180, wave: 'triangle', noiseBandHz: 3400, q: 3.5, tailMs: 140 },
    flesh:  { transientHz: 1150, bodyHz: 190, bodyEndHz: 62,  wave: 'sine',     noiseBandHz: 1350, q: 1.4, tailMs: 95  },
    energy: { transientHz: 3100, bodyHz: 680, bodyEndHz: 260, wave: 'sawtooth', noiseBandHz: 4200, q: 4.5, tailMs: 165 },
    wood:   { transientHz: 1450, bodyHz: 260, bodyEndHz: 110, wave: 'square',   noiseBandHz: 1700, q: 2.2, tailMs: 85  },
  });

  const TIER_GAIN = Object.freeze({
    small: 0.14,
    medium: 0.22,
    heavy: 0.32,
    crit: 0.36,
    parry: 0.38,
    kill: 0.42,
  });

  function createAudioFeelEngine(opts) {
    const cfg = Object.assign({
      masterGain: 0.85,
      maxVoicesPer300ms: 4,
      muted: false,
    }, opts || {});

    let ctx = null;
    let masterNode = null;
    let ambientBus = null;
    let noiseBuffer = null;
    let lastVariant = -1;
    let seed = (opts && opts.seed) || 0x91c3b7;
    const recentTimestampsMs = [];

    function nextRand() {
      seed = (seed * 1664525 + 1013904223) >>> 0;
      return seed / 4294967296;
    }

    function ensureContext() {
      if (cfg.muted) return null;
      const AC = root.AudioContext || root.webkitAudioContext;
      if (!AC) return null;
      try {
        if (!ctx) {
          ctx = new AC();
          const comp = ctx.createDynamicsCompressor();
          comp.threshold.value = -10;
          comp.knee.value = 18;
          comp.ratio.value = 6;
          comp.attack.value = 0.003;
          comp.release.value = 0.12;

          masterNode = ctx.createGain();
          masterNode.gain.value = cfg.masterGain;
          masterNode.connect(comp);
          comp.connect(ctx.destination);

          ambientBus = ctx.createGain();
          ambientBus.gain.value = 1.0;
          ambientBus.connect(masterNode);

          // Pre-bake 0.35s white noise buffer once (zero per-hit allocation)
          const len = Math.floor(ctx.sampleRate * 0.35);
          noiseBuffer = ctx.createBuffer(1, len, ctx.sampleRate);
          const data = noiseBuffer.getChannelData(0);
          for (let i = 0; i < len; i++) data[i] = nextRand() * 2 - 1;
        }
        if (ctx.state === 'suspended') ctx.resume();
        return ctx;
      } catch (_) {
        return null;
      }
    }

    function canTriggerVoice(nowMs, force) {
      while (recentTimestampsMs.length && nowMs - recentTimestampsMs[0] > 300) {
        recentTimestampsMs.shift();
      }
      if (!force && recentTimestampsMs.length >= cfg.maxVoicesPer300ms) {
        return false;
      }
      recentTimestampsMs.push(nowMs);
      return true;
    }

    function pickVariant(poolSize) {
      let v = Math.floor(nextRand() * poolSize);
      if (v === lastVariant) v = (v + 1) % poolSize;
      lastVariant = v;
      return v;
    }

    function duckAmbientBus(mult, durationMs) {
      const ac = ensureContext();
      if (!ac || !ambientBus) return;
      const t = ac.currentTime;
      const dur = Math.max(0.05, (durationMs || 140) / 1000);
      ambientBus.gain.cancelScheduledValues(t);
      ambientBus.gain.setValueAtTime(ambientBus.gain.value, t);
      ambientBus.gain.linearRampToValueAtTime(Math.max(0.15, mult || 0.28), t + 0.015);
      ambientBus.gain.exponentialRampToValueAtTime(1.0, t + dur);
    }

    function playHitImpact(hit) {
      const h = hit || {};
      const tier = h.isKill ? 'kill' : h.isParry ? 'parry' : h.isCrit ? 'crit' : (h.tier || 'medium');
      const isPriority = tier === 'heavy' || tier === 'crit' || tier === 'parry' || tier === 'kill';
      const nowMs = Date.now();
      if (!canTriggerVoice(nowMs, isPriority)) {
        return { played: false, reason: 'voice_avalanche_capped' };
      }

      const variant = pickVariant(4);
      const pitchJitter = 0.91 + nextRand() * 0.18; // ±9% anti-repetition pitch jitter
      const comboSemitones = Math.min(12, Math.max(0, h.combo || 0)) * 0.35;
      const comboPitch = Math.pow(2, comboSemitones / 12);
      const profile = SURFACE_PROFILES[h.surface] || SURFACE_PROFILES.flesh;
      const gainBase = (TIER_GAIN[tier] || 0.22) * (0.92 + nextRand() * 0.16);

      const ac = ensureContext();
      if (!ac) {
        return { played: false, reason: 'headless_or_muted', variant, tier, surface: h.surface || 'flesh' };
      }

      const t = ac.currentTime;
      if (isPriority) duckAmbientBus(tier === 'kill' ? 0.20 : 0.38, tier === 'kill' ? 220 : 120);

      // Layer 1: 0ms High-Frequency Attack Transient (Bandpass noise crack — Kyle Gabler fusion anchor)
      if (noiseBuffer) {
        const src = ac.createBufferSource();
        src.buffer = noiseBuffer;
        const bp = ac.createBiquadFilter();
        bp.type = 'bandpass';
        bp.frequency.setValueAtTime(profile.noiseBandHz * pitchJitter, t);
        bp.Q.value = profile.q;
        const g1 = ac.createGain();
        const clickDur = isPriority ? 0.055 : 0.032;
        g1.gain.setValueAtTime(gainBase * 1.15, t);
        g1.gain.exponentialRampToValueAtTime(0.001, t + clickDur);
        src.connect(bp);
        bp.connect(g1);
        g1.connect(masterNode);
        src.start(t);
        src.stop(t + clickDur + 0.01);
      }

      // Layer 2: Material Resonance Body (pitch-swept oscillator conveying virtual mass)
      const bodyOsc = ac.createOscillator();
      const bodyGain = ac.createGain();
      bodyOsc.type = profile.wave;
      const f0 = profile.bodyHz * pitchJitter * (tier === 'parry' ? 1.55 : 1.0) * (1 + variant * 0.03);
      const f1 = profile.bodyEndHz * pitchJitter;
      const bodyDur = (profile.tailMs / 1000) * (isPriority ? 1.35 : 0.9);
      bodyOsc.frequency.setValueAtTime(f0, t);
      bodyOsc.frequency.exponentialRampToValueAtTime(Math.max(28, f1), t + bodyDur);
      bodyGain.gain.setValueAtTime(gainBase, t);
      bodyGain.gain.exponentialRampToValueAtTime(0.001, t + bodyDur);
      bodyOsc.connect(bodyGain);
      bodyGain.connect(masterNode);
      bodyOsc.start(t);
      bodyOsc.stop(t + bodyDur + 0.01);

      // Layer 3: High-Order Accent / Combo Chime / Sub-Bass Thump (Crit / Parry / Kill / Combo)
      if (tier === 'crit' || tier === 'parry' || tier === 'kill' || (h.combo || 0) >= 3) {
        const accentOsc = ac.createOscillator();
        const accentGain = ac.createGain();
        accentOsc.type = tier === 'kill' ? 'sine' : 'triangle';
        const chimeHz = tier === 'kill'
          ? 74
          : (tier === 'parry' ? 1320 : 880) * comboPitch;
        const chimeEnd = tier === 'kill' ? 32 : chimeHz * 1.25;
        const chimeDur = tier === 'kill' ? 0.24 : 0.14;
        accentOsc.frequency.setValueAtTime(chimeHz, t);
        accentOsc.frequency.exponentialRampToValueAtTime(chimeEnd, t + chimeDur);
        accentGain.gain.setValueAtTime(gainBase * (tier === 'kill' ? 1.1 : 0.55), t);
        accentGain.gain.exponentialRampToValueAtTime(0.001, t + chimeDur);
        accentOsc.connect(accentGain);
        accentGain.connect(masterNode);
        accentOsc.start(t);
        accentOsc.stop(t + chimeDur + 0.01);
      }

      return { played: true, variant, tier, surface: h.surface || 'flesh', pitchJitter };
    }

    /**
     * Anthropy & Clark Robust Negative Feedback ("shovel hitting metal ting"):
     * Never stay silent when a player clicks a locked pad, blocked armor, or empty mana!
     */
    function playRejectTing() {
      const ac = ensureContext();
      if (!ac) return { played: false, reason: 'headless_or_muted' };
      const t = ac.currentTime;
      const osc = ac.createOscillator();
      const g = ac.createGain();
      osc.type = 'triangle';
      osc.frequency.setValueAtTime(980, t);
      osc.frequency.exponentialRampToValueAtTime(620, t + 0.065);
      g.gain.setValueAtTime(0.16, t);
      g.gain.exponentialRampToValueAtTime(0.001, t + 0.07);
      osc.connect(g);
      g.connect(masterNode);
      osc.start(t);
      osc.stop(t + 0.08);
      return { played: true };
    }

    return {
      SURFACE_PROFILES,
      playHitImpact,
      playRejectTing,
      duckAmbientBus,
      getAmbientBus() {
        ensureContext();
        return ambientBus;
      },
      setMuted(m) {
        cfg.muted = Boolean(m);
        if (masterNode && ctx) {
          masterNode.gain.setValueAtTime(cfg.muted ? 0 : cfg.masterGain, ctx.currentTime);
        }
      },
      isMuted() { return cfg.muted; },
      recentVoiceCount() {
        const now = Date.now();
        while (recentTimestampsMs.length && now - recentTimestampsMs[0] > 300) recentTimestampsMs.shift();
        return recentTimestampsMs.length;
      },
    };
  }

  const api = { SURFACE_PROFILES, TIER_GAIN, createAudioFeelEngine };
  if (typeof module !== 'undefined' && module.exports) {
    module.exports = api;
  } else {
    root.LudusAudioFeelKit = api;
  }
})(typeof globalThis !== 'undefined' ? globalThis : window);
