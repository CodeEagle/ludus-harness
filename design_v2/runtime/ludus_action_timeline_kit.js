/**
 * LUDUS-HARNESS v7.0 — Universal 60Hz Integer-Tick Action Timeline & Warped Root-Motion Kit
 * (`runtime/ludus_action_timeline_kit.js` — ZERO DOM / ZERO Three.js / ZERO external dependencies!)
 *
 * Frame-data-driven action state machine for any real-time action, platformer, fighting, or
 * top-down melee game:
 * - Deterministic 60Hz integer tick stepping (`simDt <= 0` strictly freezes ALL internal timers,
 *   buffers, phase progress, and root-motion outputs for authentic hit-stop decoupling).
 * - Declarative input buffering (`request(role, clipId)` with `bufferTicks`) and cancel-window
 *   routing (`canCancelInto(role)` with optional hit-confirm gating).
 * - Exact integer error-amortized root motion (`warpedRootDelta(framedata, tick, warp)`) using
 *   prefix-sum rounding so multi-tick climbs, dashes, and dodge rolls land with 0.0px cumulative drift.
 */
(function (root) {
  'use strict';

  function resolveSimDt(simDt, defaultDt, maxDt) {
    if (simDt === undefined || simDt === null || Number.isNaN(simDt)) {
      return defaultDt;
    }
    if (simDt <= 0) {
      return 0;
    }
    return Math.min(maxDt, simDt);
  }

  function normalizeRange(range) {
    if (!range) return null;
    if (Array.isArray(range) && range.length >= 2) {
      return { from: Math.floor(range[0]), to: Math.floor(range[1]) };
    }
    if (typeof range === 'object') {
      const from = range.from != null ? range.from : (range.start != null ? range.start : 0);
      const to = range.to != null ? range.to : (range.end != null ? range.end : from);
      return { from: Math.floor(from), to: Math.floor(to) };
    }
    return null;
  }

  function inRange(tick, range) {
    if (!range) return false;
    return tick >= range.from && tick <= range.to;
  }

  function computeClipTotalTicks(clip) {
    if (!clip) return 1;
    if (Number.isFinite(clip.totalTicks) && clip.totalTicks > 0) {
      return Math.floor(clip.totalTicks);
    }
    if (Array.isArray(clip.frames) && clip.frames.length > 0) {
      let sum = 0;
      for (let i = 0; i < clip.frames.length; i++) {
        const fr = clip.frames[i];
        const dur = fr && (fr.durationTicks != null ? fr.durationTicks : fr.duration_frames);
        sum += Math.max(1, Math.floor(dur != null ? dur : 1));
      }
      return Math.max(1, sum);
    }
    const s = Math.max(0, Math.floor(clip.startupTicks || 0));
    const a = Math.max(0, Math.floor(clip.activeTicks || 0));
    const r = Math.max(0, Math.floor(clip.recoveryTicks || 0));
    if (s + a + r > 0) return s + a + r;
    return 1;
  }

  function resolveClipCancelRules(clip) {
    const out = [];
    if (!clip || !clip.cancelWindows) return out;
    const cw = clip.cancelWindows;
    if (Array.isArray(cw)) {
      for (let i = 0; i < cw.length; i++) {
        const entry = cw[i];
        if (!entry) continue;
        const roles = Array.isArray(entry.roles)
          ? entry.roles.slice()
          : (entry.role ? [entry.role] : ['*']);
        const from = entry.from != null ? Math.floor(entry.from) : 0;
        const to = entry.to != null ? Math.floor(entry.to) : Number.MAX_SAFE_INTEGER;
        out.push({ roles, from, to, onHitOnly: Boolean(entry.onHitOnly) });
      }
    } else if (typeof cw === 'object') {
      const keys = Object.keys(cw);
      for (let i = 0; i < keys.length; i++) {
        const role = keys[i];
        const r = normalizeRange(cw[role]);
        if (r) {
          out.push({ roles: [role], from: r.from, to: r.to, onHitOnly: false });
        }
      }
    }
    return out;
  }

  function sampleFrameEntry(clip, tick) {
    if (!clip || !Array.isArray(clip.frames) || clip.frames.length === 0) {
      return { frameIndex: 0, framePhase: null };
    }
    let acc = 0;
    for (let i = 0; i < clip.frames.length; i++) {
      const fr = clip.frames[i];
      const dur = Math.max(1, Math.floor(
        fr && fr.durationTicks != null ? fr.durationTicks : (fr && fr.duration_frames != null ? fr.duration_frames : 1)
      ));
      if (tick < acc + dur) {
        return {
          frameIndex: fr && fr.index != null ? fr.index : i,
          framePhase: fr && fr.phase ? fr.phase : null,
        };
      }
      acc += dur;
    }
    const last = clip.frames[clip.frames.length - 1];
    return {
      frameIndex: last && last.index != null ? last.index : clip.frames.length - 1,
      framePhase: last && last.phase ? last.phase : null,
    };
  }

  function resolvePhase(clip, tick, activeRange) {
    if (!clip) return 'idle';
    if (clip.role === 'idle' || clip.id === 'idle') return 'idle';
    const sampled = sampleFrameEntry(clip, tick);
    if (activeRange) {
      if (tick < activeRange.from) return 'startup';
      if (tick <= activeRange.to) return 'active';
      return 'recovery';
    }
    const s = Math.max(0, Math.floor(clip.startupTicks || 0));
    const a = Math.max(0, Math.floor(clip.activeTicks || 0));
    if (s > 0 || a > 0) {
      if (tick < s) return 'startup';
      if (tick < s + a) return 'active';
      return 'recovery';
    }
    if (sampled.framePhase) return sampled.framePhase;
    return clip.role || 'active';
  }

  /**
   * Computes exact integer error-amortized root motion delta for a single integer tick.
   *
   * `framedata`: clip object containing optional `rootMotion`:
   *   - Array of `{ dx, dy }` indexed by tick
   *   - Function `(tick) => ({ dx, dy })`
   *   - Object `{ dx, dy }` distributed across `totalTicks` via exact prefix-sum rounding
   * `tick`: 0-based integer tick index inside the clip
   * `warp`: optional `{ errX, errY, overTicks, startTick }` error correction amortized across
   *         `overTicks` using exact integer prefix-sum rounding (zero cumulative drift!).
   */
  function warpedRootDelta(framedata, tick, warp) {
    const t = Math.floor(tick || 0);
    let baseDx = 0;
    let baseDy = 0;

    if (framedata && framedata.rootMotion != null) {
      const rm = framedata.rootMotion;
      if (typeof rm === 'function') {
        const res = rm(t) || {};
        baseDx = Number(res.dx) || 0;
        baseDy = Number(res.dy) || 0;
      } else if (Array.isArray(rm)) {
        if (t >= 0 && t < rm.length && rm[t]) {
          baseDx = Number(rm[t].dx) || 0;
          baseDy = Number(rm[t].dy) || 0;
        }
      } else if (typeof rm === 'object') {
        const totalTicks = computeClipTotalTicks(framedata);
        if (t >= 0 && t < totalTicks) {
          const tx = Number(rm.dx) || 0;
          const ty = Number(rm.dy) || 0;
          baseDx = Math.round((tx * (t + 1)) / totalTicks) - Math.round((tx * t) / totalTicks);
          baseDy = Math.round((ty * (t + 1)) / totalTicks) - Math.round((ty * t) / totalTicks);
        }
      }
    }

    let warpDx = 0;
    let warpDy = 0;
    if (warp && typeof warp === 'object') {
      const overTicks = Math.max(1, Math.floor(warp.overTicks || 1));
      const startTick = Math.floor(warp.startTick || 0);
      const k = t - startTick;
      if (k >= 0 && k < overTicks) {
        const errX = Number(warp.errX) || 0;
        const errY = Number(warp.errY) || 0;
        if (warp.integer === false) {
          warpDx = errX / overTicks;
          warpDy = errY / overTicks;
        } else {
          // Exact integer Bresenham prefix-sum amortization:
          // sum_{k=0}^{overTicks-1} warpDx === Math.round(errX) with 0.0px residual error!
          warpDx = Math.round((errX * (k + 1)) / overTicks) - Math.round((errX * k) / overTicks);
          warpDy = Math.round((errY * (k + 1)) / overTicks) - Math.round((errY * k) / overTicks);
        }
      }
    }

    return {
      dx: baseDx + warpDx,
      dy: baseDy + warpDy,
      baseDx,
      baseDy,
      warpDx,
      warpDy,
    };
  }

  /**
   * Creates a deterministic 60Hz integer-tick action timeline controller.
   */
  function createActionTimeline(framedataById, opts) {
    const clips = framedataById || {};
    const cfg = Object.assign({
      tickHz: 60,
      bufferTicks: 6,
      defaultClip: 'idle',
      initialClip: null,
      maxStepDt: 0.1,
      immediateOnRequest: true,
    }, opts || {});

    const tickDt = 1 / Math.max(1, cfg.tickHz);
    const clipIds = Object.keys(clips);
    const fallbackClip = clips[cfg.defaultClip] ? cfg.defaultClip : (clipIds[0] || 'idle');

    let clipId = cfg.initialClip && clips[cfg.initialClip] ? cfg.initialClip : fallbackClip;
    let tick = 0;
    let accumSec = 0;
    let elapsedTicks = 0;
    let completed = false;
    let hitConfirmed = false;
    let frozen = false;
    let activeWarp = null;
    let lastRootDelta = { dx: 0, dy: 0, baseDx: 0, baseDy: 0, warpDx: 0, warpDy: 0 };
    let buffered = null; // { role, clipId, remainingTicks, warp }

    function currentClip() {
      return clips[clipId] || null;
    }

    function activeRangeFor(clip) {
      if (!clip) return null;
      if (clip.activeWindow) return normalizeRange(clip.activeWindow);
      const s = Math.max(0, Math.floor(clip.startupTicks || 0));
      const a = Math.max(0, Math.floor(clip.activeTicks || 0));
      if (a > 0) return { from: s, to: s + a - 1 };
      return null;
    }

    function canCancelInto(role) {
      const clip = currentClip();
      if (!clip || completed) return true;
      const isInterruptible = clip.interruptible !== undefined ? Boolean(clip.interruptible) : Boolean(clip.loop);
      if (isInterruptible) return true;
      const rules = resolveClipCancelRules(clip);
      for (let i = 0; i < rules.length; i++) {
        const r = rules[i];
        if (tick < r.from || tick > r.to) continue;
        if (r.onHitOnly && !hitConfirmed) continue;
        if (r.roles.indexOf('*') !== -1 || r.roles.indexOf(role) !== -1) {
          return true;
        }
      }
      return false;
    }

    function getActiveCancelRoles() {
      const clip = currentClip();
      if (!clip || completed) return ['*'];
      const isInterruptible = clip.interruptible !== undefined ? Boolean(clip.interruptible) : Boolean(clip.loop);
      if (isInterruptible) return ['*'];
      const rules = resolveClipCancelRules(clip);
      const set = [];
      for (let i = 0; i < rules.length; i++) {
        const r = rules[i];
        if (tick < r.from || tick > r.to) continue;
        if (r.onHitOnly && !hitConfirmed) continue;
        for (let j = 0; j < r.roles.length; j++) {
          if (set.indexOf(r.roles[j]) === -1) set.push(r.roles[j]);
        }
      }
      return set;
    }

    function startClip(nextClipId, playOpts) {
      const targetId = clips[nextClipId] ? nextClipId : fallbackClip;
      clipId = targetId;
      tick = 0;
      completed = false;
      hitConfirmed = false;
      activeWarp = playOpts && playOpts.warp ? Object.assign({}, playOpts.warp) : null;
      lastRootDelta = { dx: 0, dy: 0, baseDx: 0, baseDy: 0, warpDx: 0, warpDy: 0 };
      if (!playOpts || playOpts.keepBuffer !== true) {
        buffered = null;
      }
      return getState();
    }

    function getState() {
      const clip = currentClip();
      const totalTicks = computeClipTotalTicks(clip);
      const actRange = activeRangeFor(clip);
      const invRange = clip ? normalizeRange(clip.invulnWindow) : null;
      const parryRange = clip ? normalizeRange(clip.parryWindow) : null;
      const sampled = sampleFrameEntry(clip, tick);
      const phase = resolvePhase(clip, tick, actRange);
      return {
        clipId,
        role: (clip && clip.role) || clipId,
        tick,
        totalTicks,
        phase,
        frameIndex: sampled.frameIndex,
        hitActive: !completed && inRange(tick, actRange),
        invuln: !completed && inRange(tick, invRange),
        parryActive: !completed && inRange(tick, parryRange),
        hitConfirmed,
        completed,
        frozen,
        cancelRoles: getActiveCancelRoles(),
        buffered: buffered ? Object.assign({}, buffered) : null,
        rootDelta: Object.assign({}, lastRootDelta),
        elapsedTicks,
      };
    }

    function advanceOneTick() {
      // Check buffered cancel BEFORE advancing current tick so buffer fires on the exact first legal cancel tick!
      if (buffered && canCancelInto(buffered.role)) {
        const nextReq = buffered;
        buffered = null;
        startClip(nextReq.clipId, { warp: nextReq.warp });
      }

      const clip = currentClip();
      const totalTicks = computeClipTotalTicks(clip);
      lastRootDelta = warpedRootDelta(clip, tick, activeWarp);

      elapsedTicks += 1;
      tick += 1;

      if (tick >= totalTicks) {
        if (buffered) {
          const nextReq = buffered;
          buffered = null;
          startClip(nextReq.clipId, { warp: nextReq.warp });
        } else if (clip && clip.loop) {
          tick = 0;
          hitConfirmed = false;
        } else {
          const nextId = (clip && clip.nextClip) || cfg.defaultClip;
          if (nextId && clips[nextId] && nextId !== clipId) {
            startClip(nextId);
          } else {
            tick = totalTicks;
            completed = true;
          }
        }
      } else if (buffered) {
        // Check again if advancing tick just entered a cancel window
        if (canCancelInto(buffered.role)) {
          const nextReq = buffered;
          buffered = null;
          startClip(nextReq.clipId, { warp: nextReq.warp });
        } else {
          buffered.remainingTicks -= 1;
          if (buffered.remainingTicks <= 0) {
            buffered = null;
          }
        }
      }
    }

    return {
      play(nextClipId, playOpts) {
        return startClip(nextClipId, playOpts);
      },
      request(role, targetClipId, reqOpts) {
        const nextId = targetClipId || role;
        const warp = reqOpts && reqOpts.warp ? Object.assign({}, reqOpts.warp) : null;
        if (cfg.immediateOnRequest && canCancelInto(role)) {
          startClip(nextId, { warp });
          return { accepted: true, immediate: true, buffered: false, state: getState() };
        }
        const ttl = Math.max(
          1,
          Math.floor(reqOpts && reqOpts.bufferTicks != null ? reqOpts.bufferTicks : cfg.bufferTicks)
        );
        buffered = { role, clipId: nextId, remainingTicks: ttl, warp };
        return { accepted: true, immediate: false, buffered: true, state: getState() };
      },
      confirmHit() {
        hitConfirmed = true;
      },
      setWarp(warp) {
        activeWarp = warp ? Object.assign({}, warp) : null;
      },
      step(simDt) {
        const d = resolveSimDt(simDt, tickDt, cfg.maxStepDt);
        if (d <= 0) {
          // Strictly frozen during hit-stop: zero accumulator, tick, buffer, or root-delta progression!
          frozen = true;
          return getState();
        }
        frozen = false;
        accumSec += d;
        let stepped = 0;
        while (accumSec + 1e-9 >= tickDt) {
          accumSec = Math.max(0, accumSec - tickDt);
          advanceOneTick();
          stepped += 1;
        }
        if (stepped === 0) {
          lastRootDelta = { dx: 0, dy: 0, baseDx: 0, baseDy: 0, warpDx: 0, warpDy: 0 };
        }
        return getState();
      },
      getState,
      canCancelInto,
      reset(initialId) {
        accumSec = 0;
        elapsedTicks = 0;
        frozen = false;
        buffered = null;
        return startClip(initialId || fallbackClip);
      },
    };
  }

  const api = {
    createActionTimeline,
    warpedRootDelta,
  };

  if (typeof module !== 'undefined' && module.exports) {
    module.exports = api;
  } else {
    root.LudusActionTimeline = api;
  }
})(typeof globalThis !== 'undefined' ? globalThis : window);
