/**
 * LUDUS-HARNESS v6.0 — Zero-CDN Dynamic Steering, Tactical Anti-Clumping, Fair Telegraph AI
 * & Deterministic Behavior Tree / Utility Scoring Kit (`runtime/ludus_ai_steering_kit.js`)
 *
 * Directly translates Ian Millington (*AI for Games*):
 * 1. `Steering`: Dynamic acceleration-based Seek, Flee, Arrive, Pursue, Evade, Separation (anti-clumping),
 *    Obstacle Avoidance (3-whisker deflection), Orbit Ring, Weighted Blending & Priority Steering Groups.
 * 2. `createPerceptionSensor`: Non-cheating FOV/range/LOS perception with bounded reaction delay
 *    (`reactionDelaySec >= 0.12s`) — eliminates unfair frame-0 psychic input reading!
 * 3. `createFairAttackCycle`: Enforces readable `IDLE -> WINDUP (committed telegraph) -> ACTIVE -> RECOVERY`.
 * 4. `createTacticalCoordinator`: Attack-token pool (`maxTokens`) + angular flanking engagement slots.
 * 5. `BT` & `scoreUtility`: Zero-allocation deterministic Behavior Trees & hysteresis Utility Scorer.
 */
(function (root) {
  'use strict';

  function clamp(v, lo, hi) { return Math.max(lo, Math.min(hi, v)); }
  function clampMag(ax, ay, maxVal) {
    const m = Math.hypot(ax, ay);
    if (m <= maxVal || m < 1e-6) return { ax, ay };
    const s = maxVal / m;
    return { ax: ax * s, ay: ay * s };
  }

  const Steering = {
    seek(self, target, maxAccel) {
      const dx = target.x - self.x;
      const dy = target.y - self.y;
      const d = Math.hypot(dx, dy);
      if (d < 1e-5) return { ax: 0, ay: 0 };
      const a = maxAccel != null ? maxAccel : 600;
      return { ax: (dx / d) * a, ay: (dy / d) * a };
    },
    flee(self, target, maxAccel) {
      const s = Steering.seek(self, target, maxAccel);
      return { ax: -s.ax, ay: -s.ay };
    },
    arrive(self, target, opts) {
      const o = Object.assign({ maxSpeed: 220, maxAccel: 650, targetR: 6, slowR: 72, tau: 0.12 }, opts || {});
      const dx = target.x - self.x;
      const dy = target.y - self.y;
      const d = Math.hypot(dx, dy);
      if (d < o.targetR) {
        return clampMag(-(self.vx || 0) / o.tau, -(self.vy || 0) / o.tau, o.maxAccel);
      }
      const speed = d > o.slowR ? o.maxSpeed : o.maxSpeed * (d / o.slowR);
      const desVx = (dx / d) * speed;
      const desVy = (dy / d) * speed;
      return clampMag((desVx - (self.vx || 0)) / o.tau, (desVy - (self.vy || 0)) / o.tau, o.maxAccel);
    },
    pursue(self, target, opts) {
      const o = Object.assign({ maxAccel: 650, maxPrediction: 0.65 }, opts || {});
      const dist = Math.hypot(target.x - self.x, target.y - self.y);
      const mySpeed = Math.hypot(self.vx || 0, self.vy || 0);
      const pred = mySpeed <= dist / o.maxPrediction ? o.maxPrediction : dist / Math.max(1e-4, mySpeed);
      return Steering.seek(self, {
        x: target.x + (target.vx || 0) * pred,
        y: target.y + (target.vy || 0) * pred,
      }, o.maxAccel);
    },
    evade(self, target, opts) {
      const p = Steering.pursue(self, target, opts);
      return { ax: -p.ax, ay: -p.ay };
    },
    separation(self, neighbors, opts) {
      const o = Object.assign({ radius: 48, maxAccel: 720, decay: 9000 }, opts || {});
      let ax = 0, ay = 0;
      for (let i = 0; i < (neighbors || []).length; i++) {
        const nb = neighbors[i];
        if (!nb || nb === self) continue;
        const dx = self.x - nb.x;
        const dy = self.y - nb.y;
        const d = Math.hypot(dx, dy);
        if (d > 1e-4 && d < o.radius) {
          const strength = Math.min(o.decay / (d * d + 1), o.maxAccel);
          ax += (dx / d) * strength;
          ay += (dy / d) * strength;
        }
      }
      return clampMag(ax, ay, o.maxAccel);
    },
    obstacleAvoidance(self, raycastFn, opts) {
      if (!raycastFn) return { ax: 0, ay: 0 };
      const o = Object.assign({ lookahead: 68, avoidDist: 44, whiskerAngle: 0.44, maxAccel: 850 }, opts || {});
      const vx = self.vx || 0, vy = self.vy || 0;
      const spd = Math.hypot(vx, vy);
      if (spd < 1e-3) return { ax: 0, ay: 0 };
      const baseAng = Math.atan2(vy, vx);
      const rays = [
        { ang: baseAng, len: o.lookahead },
        { ang: baseAng + o.whiskerAngle, len: o.lookahead * 0.65 },
        { ang: baseAng - o.whiskerAngle, len: o.lookahead * 0.65 },
      ];
      for (let i = 0; i < rays.length; i++) {
        const hit = raycastFn(self.x, self.y, Math.cos(rays[i].ang), Math.sin(rays[i].ang), rays[i].len);
        if (hit) {
          return Steering.seek(self, {
            x: hit.x + hit.nx * o.avoidDist,
            y: hit.y + hit.ny * o.avoidDist,
          }, o.maxAccel);
        }
      }
      return { ax: 0, ay: 0 };
    },
    orbitRing(self, target, desiredR, tangentDir, opts) {
      const o = Object.assign({ maxAccel: 520, radialGain: 1.0, tangentGain: 0.75 }, opts || {});
      const dx = self.x - target.x;
      const dy = self.y - target.y;
      const d = Math.max(1, Math.hypot(dx, dy));
      const rx = dx / d, ry = dy / d;
      const radialErr = clamp((desiredR - d) / Math.max(20, desiredR), -1, 1);
      const dir = tangentDir === -1 ? -1 : 1;
      const tx = -ry * dir, ty = rx * dir;
      return clampMag(
        (rx * radialErr * o.radialGain + tx * o.tangentGain) * o.maxAccel,
        (ry * radialErr * o.radialGain + ty * o.tangentGain) * o.maxAccel,
        o.maxAccel
      );
    },
    /**
     * Personal-Space Silhouette Separation (Framed Ink Anti-Tangent + Staging Law):
     * Keeps melee actors at clean silhouette spacing (`>= minDist`) from a target so combatants
     * never stack into an unreadable blob while attacking.
     */
    keepPersonalSpace(self, target, minDist, maxAccel) {
      const dx = self.x - target.x;
      const dy = self.y - target.y;
      const d = Math.hypot(dx, dy);
      const md = minDist != null ? minDist : 118;
      if (d >= md || d < 1e-4) return { ax: 0, ay: 0 };
      const a = (maxAccel != null ? maxAccel : 780) * ((md - d) / md);
      return { ax: (dx / d) * a, ay: (dy / d) * a };
    },
    blendWeighted(weightedVecs, maxAccel) {
      let ax = 0, ay = 0;
      for (let i = 0; i < weightedVecs.length; i++) {
        const item = weightedVecs[i];
        ax += (item.vec.ax || 0) * (item.weight != null ? item.weight : 1);
        ay += (item.vec.ay || 0) * (item.weight != null ? item.weight : 1);
      }
      return clampMag(ax, ay, maxAccel != null ? maxAccel : 750);
    },
    blendPriority(groups, maxAccel, eps) {
      const threshold = eps != null ? eps : 1.0;
      for (let i = 0; i < groups.length; i++) {
        const g = groups[i];
        const res = Array.isArray(g) ? Steering.blendWeighted(g, maxAccel) : clampMag(g.ax || 0, g.ay || 0, maxAccel || 750);
        if (Math.hypot(res.ax, res.ay) > threshold) return res;
      }
      return { ax: 0, ay: 0 };
    },
  };

  /**
   * Fair & Non-Cheating Perception Sensor (bounded human-like reaction delay + FOV + memory decay).
   */
  function createPerceptionSensor(opts) {
    const cfg = Object.assign({
      sightRange: 360,
      fovRad: Math.PI * 1.35,
      reactionDelaySec: 0.16, // >= 100ms prevents psychic frame-0 input reading!
      memorySec: 3.0,
      losCheck: null,
    }, opts || {});

    let seenTimer = 0;
    let timeSinceSeen = Infinity;
    let lastKnown = null;
    let aware = false;

    return {
      sense(dt, self, target, world) {
        const d = Math.min(0.05, Math.max(0.001, dt || (1 / 60)));
        const dx = target.x - self.x;
        const dy = target.y - self.y;
        const dist = Math.hypot(dx, dy);
        let inCone = dist <= cfg.sightRange;
        if (inCone && self.facingRad != null && cfg.fovRad < Math.PI * 1.99) {
          const ang = Math.atan2(dy, dx);
          const diff = Math.abs(Math.atan2(Math.sin(ang - self.facingRad), Math.cos(ang - self.facingRad)));
          inCone = diff <= cfg.fovRad * 0.5;
        }
        const los = inCone && (!cfg.losCheck || Boolean(cfg.losCheck(self, target, world)));
        if (los) {
          seenTimer += d;
          timeSinceSeen = 0;
          lastKnown = { x: target.x, y: target.y };
          if (seenTimer >= cfg.reactionDelaySec) aware = true;
        } else {
          seenTimer = 0;
          timeSinceSeen += d;
          if (timeSinceSeen > cfg.memorySec) aware = false;
        }
        return { visible: los, aware, targetPos: lastKnown, timeSinceSeen, reactionDelaySec: cfg.reactionDelaySec };
      },
      reset() { seenTimer = 0; timeSinceSeen = Infinity; lastKnown = null; aware = false; },
    };
  }

  /**
   * Readable Fair Attack Cycle: IDLE -> WINDUP (telegraph + aim commit) -> ACTIVE -> RECOVERY.
   */
  function createFairAttackCycle(spec) {
    const cfg = Object.assign({
      windupSec: 0.38,   // >= 300ms readable PvE telegraph (or tuned per fighting move)
      activeSec: 0.14,
      recoverySec: 0.34,
      lockAimAt: 0.72,   // locks aim direction at 72% windup so skilled players can dodge/parry!
    }, spec || {});

    let phase = 'idle';
    let elapsed = 0;
    let lockedAngle = 0;
    let telegraphCount = 0;

    return {
      trigger(aimAngle) {
        if (phase !== 'idle') return false;
        phase = 'windup';
        elapsed = 0;
        lockedAngle = Number.isFinite(aimAngle) ? aimAngle : 0;
        telegraphCount += 1;
        return true;
      },
      step(dt, currentAimAngle) {
        const d = Math.min(0.05, Math.max(0.001, dt || (1 / 60)));
        if (phase === 'idle') return { phase, progress: 0, activeHitbox: false, lockedAngle };
        elapsed += d;
        if (phase === 'windup') {
          const p = clamp(elapsed / Math.max(0.01, cfg.windupSec), 0, 1);
          if (p < cfg.lockAimAt && Number.isFinite(currentAimAngle)) lockedAngle = currentAimAngle;
          if (elapsed >= cfg.windupSec) {
            phase = 'active';
            elapsed = 0;
          }
          return { phase, progress: p, activeHitbox: false, lockedAngle };
        }
        if (phase === 'active') {
          const p = clamp(elapsed / Math.max(0.01, cfg.activeSec), 0, 1);
          if (elapsed >= cfg.activeSec) {
            phase = 'recovery';
            elapsed = 0;
          }
          return { phase, progress: p, activeHitbox: true, lockedAngle };
        }
        const p = clamp(elapsed / Math.max(0.01, cfg.recoverySec), 0, 1);
        if (elapsed >= cfg.recoverySec) {
          phase = 'idle';
          elapsed = 0;
        }
        return { phase, progress: p, activeHitbox: false, lockedAngle };
      },
      cancel() { phase = 'idle'; elapsed = 0; },
      isIdle() { return phase === 'idle'; },
      getTelemetry() { return { phase, telegraphCount, windupSec: cfg.windupSec }; },
    };
  }

  /**
   * Tactical Attack-Token & Flanking Slot Coordinator (Halo / Hades anti-dogpile architecture).
   */
  function createTacticalCoordinator(opts) {
    const cfg = Object.assign({
      maxTokens: 2,
      slotCount: 8,
      ringRadii: [78, 154],
      tokenTimeoutSec: 3.5,
    }, opts || {});

    const tokens = new Map(); // agentId -> remainingSec
    const slots = new Map();  // agentId -> { ringIdx, slotIdx }

    return {
      requestToken(id) {
        if (tokens.has(id)) return true;
        if (tokens.size >= cfg.maxTokens) return false;
        tokens.set(id, cfg.tokenTimeoutSec);
        return true;
      },
      releaseToken(id) { tokens.delete(id); },
      activeTokenCount() { return tokens.size; },
      getSlotPos(id, anchorPos, anchorFacing, ringIdx) {
        const rIdx = clamp(ringIdx || 0, 0, cfg.ringRadii.length - 1);
        if (!slots.has(id)) {
          const used = new Set();
          for (const v of slots.values()) if (v.ringIdx === rIdx) used.add(v.slotIdx);
          let chosen = 0;
          for (let i = 0; i < cfg.slotCount; i++) {
            if (!used.has(i)) { chosen = i; break; }
          }
          slots.set(id, { ringIdx: rIdx, slotIdx: chosen });
        }
        const { slotIdx } = slots.get(id);
        const ang = (anchorFacing || 0) + (slotIdx / cfg.slotCount) * Math.PI * 2;
        const r = cfg.ringRadii[rIdx];
        return { x: anchorPos.x + Math.cos(ang) * r, y: anchorPos.y + Math.sin(ang) * r, angle: ang };
      },
      releaseSlot(id) { slots.delete(id); tokens.delete(id); },
      step(dt) {
        const d = Math.min(0.05, Math.max(0.001, dt || (1 / 60)));
        for (const [id, rem] of tokens.entries()) {
          if (rem - d <= 0) tokens.delete(id);
          else tokens.set(id, rem - d);
        }
      },
    };
  }

  /**
   * Lightweight Deterministic Behavior Tree & Hysteresis Utility Scorer.
   */
  const BT = {
    SUCCESS: 1,
    FAILURE: 0,
    RUNNING: 2,
    selector(children) {
      return (ctx) => {
        for (let i = 0; i < children.length; i++) {
          const r = children[i](ctx);
          if (r !== BT.FAILURE) return r;
        }
        return BT.FAILURE;
      };
    },
    sequence(children) {
      return (ctx) => {
        for (let i = 0; i < children.length; i++) {
          const r = children[i](ctx);
          if (r !== BT.SUCCESS) return r;
        }
        return BT.SUCCESS;
      };
    },
    condition(pred) {
      return (ctx) => (pred(ctx) ? BT.SUCCESS : BT.FAILURE);
    },
    action(fn) {
      return (ctx) => fn(ctx);
    },
    cooldown(sec, child, key) {
      const k = key || `_cd_${Math.random().toString(36).slice(2, 7)}`;
      return (ctx) => {
        const now = ctx.timeSec || 0;
        if (ctx[k] != null && now < ctx[k]) return BT.FAILURE;
        const r = child(ctx);
        if (r === BT.SUCCESS) ctx[k] = now + sec;
        return r;
      };
    },
  };

  function scoreUtility(candidates, ctx, opts) {
    const o = Object.assign({ currentId: null, hysteresis: 0.15 }, opts || {});
    let bestId = null;
    let bestScore = -Infinity;
    const scores = {};
    for (let i = 0; i < (candidates || []).length; i++) {
      const c = candidates[i];
      let sc = Number(c.score(ctx)) || 0;
      if (c.id === o.currentId) sc += o.hysteresis;
      scores[c.id] = sc;
      if (sc > bestScore) {
        bestScore = sc;
        bestId = c.id;
      }
    }
    return { bestId, score: bestScore, scores };
  }

  const api = {
    Steering,
    createPerceptionSensor,
    createFairAttackCycle,
    createTacticalCoordinator,
    BT,
    scoreUtility,
  };
  if (typeof module !== 'undefined' && module.exports) {
    module.exports = api;
  } else {
    root.LudusAiSteeringKit = api;
  }
})(typeof globalThis !== 'undefined' ? globalThis : window);
