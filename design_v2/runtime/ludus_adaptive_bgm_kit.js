/**
 * LUDUS-HARNESS v5.8 — Zero-CDN Universal Adaptive BGM & Conflict-Intensity Music Engine
 * (`runtime/ludus_adaptive_bgm_kit.js`)
 *
 * Directly translates Stevens & Raybould (*The Game Audio Tutorial* — Vertical Layering &
 * Music-as-Input Beat Quantization), Aaron Marks (*Complete Guide to Game Audio* — single-key
 * palette & subtractive midrange headroom for SFX/VO), and Bruce Block (*The Visual Story* —
 * unified conflict-intensity curve I in [0, 1]) into a genre-agnostic browser WebAudio engine:
 *
 * 1. Four Seamless Vertical Intensity Layers driven by ONE universal scalar `setIntensity(0..1)`:
 *    - Layer 0 (0.00+): Warm low-passed root drone + calm arpeggio bed (subtractive midrange carve).
 *    - Layer 1 (0.25+): Driving rhythmic pulse (soft kick + filtered percussion).
 *    - Layer 2 (0.58+): Escalating bassline + tension harmony.
 *    - Layer 3 (0.82+): High-stakes climax lead motif + brighter filter opening.
 * 2. Shared Bus Integration: Accepts `destinationNode` (e.g. `LudusAudioFeelKit.getAmbientBus()`)
 *    so heavy combat hits automatically Pre-Duck BGM without muddying the mix!
 * 3. Musical Stingers (`playStinger('victory' | 'defeat' | 'climax' | 'phase')`) & Beat Clock
 *    (`getNextBeatMs()`, Stevens CM-02 Music-as-Input).
 * 4. Universal Scale/Mood Presets (`pentatonic_dusk`, `minor_cyber`, `dorian_heroic`, `lydian_calm`).
 */
(function (root) {
  'use strict';

  // Frequencies (Hz) in curated single-key palettes (keeps 100% harmonic affinity across layers)
  const MOOD_PRESETS = Object.freeze({
    pentatonic_dusk: {
      bpm: 108,
      rootHz: 146.83, // D3
      bass: [146.83, 146.83, 130.81, 110.00, 146.83, 146.83, 164.81, 130.81],
      arp:  [293.66, 349.23, 440.00, 523.25, 440.00, 349.23, 329.63, 293.66],
      lead: [587.33, 0, 523.25, 440.00, 659.25, 0, 587.33, 523.25],
      padWave: 'triangle',
      leadWave: 'sawtooth',
    },
    minor_cyber: {
      bpm: 128,
      rootHz: 110.00, // A2
      bass: [110.00, 110.00, 130.81, 146.83, 110.00, 98.00, 130.81, 123.47],
      arp:  [220.00, 261.63, 329.63, 392.00, 329.63, 261.63, 293.66, 329.63],
      lead: [440.00, 523.25, 0, 659.25, 587.33, 523.25, 493.88, 440.00],
      padWave: 'triangle',
      leadWave: 'square',
    },
    dorian_heroic: {
      bpm: 118,
      rootHz: 130.81, // C3
      bass: [130.81, 130.81, 146.83, 164.81, 196.00, 164.81, 146.83, 116.54],
      arp:  [261.63, 311.13, 392.00, 440.00, 392.00, 311.13, 349.23, 392.00],
      lead: [523.25, 0, 587.33, 622.25, 783.99, 698.46, 587.33, 523.25],
      padWave: 'sine',
      leadWave: 'triangle',
    },
    lydian_calm: {
      bpm: 92,
      rootHz: 174.61, // F3
      bass: [174.61, 174.61, 196.00, 196.00, 164.81, 164.81, 146.83, 174.61],
      arp:  [349.23, 440.00, 523.25, 659.25, 587.33, 523.25, 440.00, 392.00],
      lead: [698.46, 0, 659.25, 587.33, 523.25, 0, 440.00, 523.25],
      padWave: 'sine',
      leadWave: 'sine',
    },
  });

  function createAdaptiveBgmEngine(opts) {
    const cfg = Object.assign({
      mood: 'pentatonic_dusk',
      volume: 0.16,
      intensity: 0.25,
      muted: false,
      audioContext: null,
      destinationNode: null,
    }, opts || {});

    const preset = MOOD_PRESETS[cfg.mood] || MOOD_PRESETS.pentatonic_dusk;
    let ctx = cfg.audioContext || null;
    let busGain = null;
    let masterFilter = null;
    let midCarveFilter = null;
    let midrangeCarveDb = 0;
    let running = false;
    let paused = false;
    let timerId = null;
    let stepIndex = 0;
    let beatCounter = 0;
    let intensity = Math.max(0, Math.min(1, Number(cfg.intensity || 0.25)));
    let targetIntensity = intensity;
    let lastStepWallMs = 0;
    const beatQueue = [];

    function stepDurationMs() {
      // Subtle organic tempo lift (+8%) during high climax without jarring pitch warp
      const liveBpm = preset.bpm * (1 + Math.max(0, intensity - 0.5) * 0.14);
      return (60000 / liveBpm) * 0.5; // 8th-note grid
    }

    function ensureAudio() {
      if (cfg.muted || paused) return null;
      const AC = root.AudioContext || root.webkitAudioContext;
      if (!AC && !ctx) return null;
      try {
        if (!ctx) {
          ctx = cfg.destinationNode && cfg.destinationNode.context
            ? cfg.destinationNode.context
            : new AC();
        }
        if (!busGain) {
          masterFilter = ctx.createBiquadFilter();
          masterFilter.type = 'lowpass';
          masterFilter.frequency.value = 900 + intensity * 2600;
          masterFilter.Q.value = 0.8;

          // Stevens & Marks Subtractive 500-4,000 Hz Midrange Spectral Carve for SFX/VO headroom
          midCarveFilter = ctx.createBiquadFilter();
          midCarveFilter.type = 'peaking';
          midCarveFilter.frequency.value = 1650;
          midCarveFilter.Q.value = 0.85;
          midCarveFilter.gain.value = midrangeCarveDb;

          busGain = ctx.createGain();
          busGain.gain.value = cfg.muted ? 0 : cfg.volume;
          masterFilter.connect(midCarveFilter);
          midCarveFilter.connect(busGain);
          busGain.connect(cfg.destinationNode || ctx.destination);
        }
        if (ctx.state === 'suspended') ctx.resume();
        return ctx;
      } catch (_) {
        return null;
      }
    }

    function setMidrangeCarveDb(db) {
      const raw = Number(db);
      midrangeCarveDb = Number.isFinite(raw) ? Math.max(-14, Math.min(0, raw)) : 0;
      if (midCarveFilter && ctx) {
        if (midCarveFilter.gain && typeof midCarveFilter.gain.setTargetAtTime === 'function') {
          midCarveFilter.gain.setTargetAtTime(midrangeCarveDb, ctx.currentTime, 0.04);
        } else if (midCarveFilter.gain) {
          midCarveFilter.gain.value = midrangeCarveDb;
        }
      }
      return midrangeCarveDb;
    }

    function setDialogueCarve(active) {
      return setMidrangeCarveDb(active ? -9 : 0);
    }

    function getMidrangeCarveDb() {
      return midrangeCarveDb;
    }

    function flushBeatQueue(beatIndex) {
      if (beatQueue.length === 0) return 0;
      const resolvedBeat = beatIndex != null ? beatIndex : beatCounter;
      const items = beatQueue.splice(0, beatQueue.length);
      const nowMs = Date.now();
      for (let i = 0; i < items.length; i++) {
        const entry = items[i];
        if (entry.timeoutId != null) {
          clearTimeout(entry.timeoutId);
          entry.timeoutId = null;
        }
        if (entry.fired) continue;
        entry.fired = true;
        entry.callback({
          beatIndex: resolvedBeat,
          quantized: true,
          waitedMs: Math.max(0, nowMs - entry.enqueuedAtMs),
        });
      }
      return items.length;
    }

    function scheduleOnNextBeat(callback, opts) {
      if (typeof callback !== 'function') {
        return { queued: false, pendingCount: beatQueue.length };
      }
      const maxWaitMs = (opts && opts.maxWaitMs != null)
        ? Math.max(0, Number(opts.maxWaitMs))
        : 600;
      const entry = {
        callback,
        maxWaitMs,
        enqueuedAtMs: Date.now(),
        fired: false,
        timeoutId: null,
      };
      beatQueue.push(entry);
      if (running && maxWaitMs > 0 && typeof setTimeout === 'function') {
        const tid = setTimeout(() => {
          if (entry.fired) return;
          const pos = beatQueue.indexOf(entry);
          if (pos !== -1) beatQueue.splice(pos, 1);
          entry.fired = true;
          entry.timeoutId = null;
          entry.callback({
            beatIndex: beatCounter,
            quantized: false,
            timedOut: true,
            waitedMs: Math.max(0, Date.now() - entry.enqueuedAtMs),
          });
        }, Math.round(maxWaitMs));
        if (tid && typeof tid.unref === 'function') tid.unref();
        entry.timeoutId = tid;
      }
      return {
        queued: true,
        pendingCount: beatQueue.length,
        maxWaitMs,
      };
    }

    function getPendingBeatCallbacksCount() {
      return beatQueue.length;
    }

    function playNote(ac, freq, durSec, wave, gainAmt, detuneCents) {
      if (!ac || !masterFilter || !freq || freq <= 0 || gainAmt <= 0.001) return;
      const t = ac.currentTime;
      const osc = ac.createOscillator();
      const g = ac.createGain();
      osc.type = wave || 'triangle';
      osc.frequency.setValueAtTime(freq, t);
      if (detuneCents) osc.detune.setValueAtTime(detuneCents, t);
      g.gain.setValueAtTime(0.0001, t);
      g.gain.linearRampToValueAtTime(gainAmt, t + 0.012);
      g.gain.exponentialRampToValueAtTime(0.0001, t + Math.max(0.04, durSec));
      osc.connect(g);
      g.connect(masterFilter);
      osc.start(t);
      osc.stop(t + durSec + 0.02);
    }

    function playKick(ac, gainAmt) {
      if (!ac || !masterFilter || gainAmt <= 0.001) return;
      const t = ac.currentTime;
      const osc = ac.createOscillator();
      const g = ac.createGain();
      osc.type = 'sine';
      osc.frequency.setValueAtTime(124, t);
      osc.frequency.exponentialRampToValueAtTime(42, t + 0.11);
      g.gain.setValueAtTime(gainAmt, t);
      g.gain.exponentialRampToValueAtTime(0.0001, t + 0.12);
      osc.connect(g);
      g.connect(masterFilter);
      osc.start(t);
      osc.stop(t + 0.13);
    }

    function tickStep() {
      // Smooth intensity glide (prevents abrupt volume jumps)
      intensity += (targetIntensity - intensity) * 0.25;
      lastStepWallMs = Date.now();
      const idx = stepIndex % 8;
      stepIndex += 1;

      // CM-02 Bidirectional Music-as-Input: flush quantized action queue on every quarter-note beat
      if (idx % 2 === 0) {
        beatCounter += 1;
        flushBeatQueue(beatCounter);
      }

      const ac = ensureAudio();
      if (ac && masterFilter) {
        masterFilter.frequency.setTargetAtTime(750 + intensity * 2900, ac.currentTime, 0.08);
        const durSec = (stepDurationMs() / 1000) * 0.92;

        // Layer 0 (0.00+): Calm foundational arpeggio & harmonic bed
        playNote(ac, preset.arp[idx], durSec * 1.15, preset.padWave, 0.34, 0);

        // Layer 1 (0.25+): Rhythmic heartbeat kick & offbeat pulse
        if (intensity >= 0.25) {
          const l1 = Math.min(1, (intensity - 0.25) / 0.35);
          if (idx % 2 === 0) playKick(ac, 0.55 * l1);
          if (idx % 2 === 1 && intensity >= 0.40) {
            playNote(ac, preset.rootHz * 4, 0.045, 'triangle', 0.12 * l1, 14);
          }
        }

        // Layer 2 (0.55+): Driving bassline escalation
        if (intensity >= 0.55) {
          const l2 = Math.min(1, (intensity - 0.55) / 0.30);
          playNote(ac, preset.bass[idx], durSec * 0.95, 'triangle', 0.48 * l2, -6);
        }

        // Layer 3 (0.80+): Climax lead melody accent
        if (intensity >= 0.80 && preset.lead[idx] > 0) {
          const l3 = Math.min(1, (intensity - 0.80) / 0.20);
          playNote(ac, preset.lead[idx], durSec * 0.85, preset.leadWave, 0.24 * l3, 5);
        }
      }

      if (running && typeof setTimeout === 'function') {
        timerId = setTimeout(tickStep, Math.round(stepDurationMs()));
      }
    }

    function playStinger(kind) {
      const ac = ensureAudio();
      const seq = kind === 'victory'
        ? [preset.rootHz * 2, preset.rootHz * 2.5, preset.rootHz * 3, preset.rootHz * 4]
        : kind === 'defeat'
          ? [preset.rootHz * 2, preset.rootHz * 1.8, preset.rootHz * 1.5, preset.rootHz]
          : kind === 'phase'
            ? [preset.rootHz * 1.5, preset.rootHz * 2, preset.rootHz * 3]
            : [preset.rootHz * 2, preset.rootHz * 3];
      if (!ac) return { played: false, kind, notes: seq.length };
      const t0 = ac.currentTime;
      seq.forEach((hz, i) => {
        const osc = ac.createOscillator();
        const g = ac.createGain();
        osc.type = 'triangle';
        const st = t0 + i * 0.09;
        osc.frequency.setValueAtTime(hz, st);
        g.gain.setValueAtTime(0.001, st);
        g.gain.linearRampToValueAtTime(0.32, st + 0.015);
        g.gain.exponentialRampToValueAtTime(0.0001, st + 0.28);
        osc.connect(g);
        g.connect(masterFilter);
        osc.start(st);
        osc.stop(st + 0.30);
      });
      return { played: true, kind, notes: seq.length };
    }

    return {
      MOOD_PRESETS,
      start() {
        if (running) return;
        running = true;
        tickStep();
      },
      stop() {
        running = false;
        if (timerId != null) {
          clearTimeout(timerId);
          timerId = null;
        }
        for (let i = 0; i < beatQueue.length; i++) {
          if (beatQueue[i].timeoutId != null) {
            clearTimeout(beatQueue[i].timeoutId);
            beatQueue[i].timeoutId = null;
          }
        }
      },
      setIntensity(val) {
        targetIntensity = Math.max(0, Math.min(1, Number(val || 0)));
      },
      getIntensity() { return intensity; },
      getTargetIntensity() { return targetIntensity; },
      getActiveLayers() {
        let count = 1;
        if (targetIntensity >= 0.25) count = 2;
        if (targetIntensity >= 0.55) count = 3;
        if (targetIntensity >= 0.80) count = 4;
        return count;
      },
      getNextBeatMs() {
        const dur = stepDurationMs() * 2; // quarter note beat
        const elapsed = lastStepWallMs ? (Date.now() - lastStepWallMs) % dur : 0;
        return Math.max(0, Math.round(dur - elapsed));
      },
      setMidrangeCarveDb,
      setDialogueCarve,
      getMidrangeCarveDb,
      scheduleOnNextBeat,
      getPendingBeatCallbacksCount,
      flushBeatQueue,
      playStinger,
      setPaused(p) { paused = Boolean(p); },
      setMuted(m) {
        cfg.muted = Boolean(m);
        if (busGain && ctx) {
          busGain.gain.setTargetAtTime(cfg.muted ? 0 : cfg.volume, ctx.currentTime, 0.04);
        }
      },
      isMuted() { return cfg.muted; },
      isRunning() { return running; },
    };
  }

  const api = { MOOD_PRESETS, createAdaptiveBgmEngine };
  if (typeof module !== 'undefined' && module.exports) {
    module.exports = api;
  } else {
    root.LudusAdaptiveBgmKit = api;
  }
})(typeof globalThis !== 'undefined' ? globalThis : window);
