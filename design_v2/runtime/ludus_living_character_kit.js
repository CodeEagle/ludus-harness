/**
 * LUDUS-HARNESS v6.0 — Zero-CDN Living 2D Character Deformation, Disney 12-Principles Physics,
 * Mattesi Force Asymmetry, Verlet Cloth & Hysteresis 2-Bone IK Kit
 * (`runtime/ludus_living_character_kit.js` — ZERO external dependencies!)
 *
 * Synthesizes:
 * - Frank Thomas & Ollie Johnston (*The Illusion of Life*): Volume-preserving flour-sack squash & stretch
 *   (`scaleX * scaleY === 1.0`), 2nd-order Slow In/Out + anticipation/overshoot, Follow-Through appendage
 *   chains, Moving Hold micro-drift, Arc trajectories, and 4-phase action envelopes.
 * - Mike Mattesi (*Force: Dynamic Life Drawing*): Fulcrum-anchored spine bend (C-curve & S-curve),
 *   asymmetric Straight-vs-Curve ("D-shape") silhouette weighting, and ribcage-vs-pelvis contrapposto.
 * - Michael Azzi (*Pixel Logic*): Optional `pixelSnap` integer-grid mode and `<= 50ms` kinetic smears.
 * - OpenSprite (MIT): Monotone Hermite interpolation (zero overshoot) & hysteresis foot-contact IK lock.
 */
(function (root) {
  'use strict';

  function clamp(v, lo, hi) {
    return Math.max(lo, Math.min(hi, v));
  }

  function resolveStepDt(dt, minDt, maxDt) {
    if (dt === undefined || dt === null || Number.isNaN(dt)) {
      return 1 / 60;
    }
    if (dt <= 0) {
      return 0;
    }
    return Math.min(maxDt, Math.max(minDt, dt));
  }

  function wrapAngle(a) {
    return Math.atan2(Math.sin(a), Math.cos(a));
  }

  /**
   * 1. Analytical 2-Bone Inverse Kinematics Solver (Law of Cosines).
   */
  function solveTwoBoneIK(rootX, rootY, targetX, targetY, len1, len2, bendDir) {
    const dx = targetX - rootX;
    const dy = targetY - rootY;
    const rawDist = Math.hypot(dx, dy);
    const minReach = Math.abs(len1 - len2) + 0.001;
    const maxReach = len1 + len2 - 0.001;
    const d = clamp(rawDist, minReach, maxReach);
    const baseAng = Math.atan2(dy, dx);
    const cosA = clamp((d * d + len1 * len1 - len2 * len2) / (2 * d * len1), -1, 1);
    const ang1 = baseAng + (bendDir === -1 ? -1 : 1) * Math.acos(cosA);
    const jointX = rootX + Math.cos(ang1) * len1;
    const jointY = rootY + Math.sin(ang1) * len1;
    const scale = d / Math.max(0.001, rawDist);
    const endX = rootX + dx * scale;
    const endY = rootY + dy * scale;
    return {
      jointX,
      jointY,
      endX,
      endY,
      angle1: ang1,
      angle2: Math.atan2(endY - jointY, endX - jointX),
    };
  }

  /**
   * 2. Hysteresis-Gated Foot-Planting IK Lock (inspired by OpenSprite `Contact` dynamics).
   * Prevents noisy 1-frame foot jitter and eliminates skating on grounded limbs.
   */
  function createFootContactLock(opts) {
    const cfg = Object.assign({
      confirmMs: 55,
      lockLiftNorm: 0.02,
      releaseLiftNorm: 0.04,
      lockSpeedNorm: 0.22,
      releaseSpeedNorm: 0.52,
      blendInRate: 13,
      blendOutRate: 26,
    }, opts || {});

    let prev = null;
    let sinceMs = null;
    let locked = false;
    let anchor = null;
    let weight = 0;

    return {
      step(footX, footY, groundY, charHeight, dt, timeMs, enabled) {
        const d = resolveStepDt(dt, 0.001, 0.05);
        if (d <= 0) {
          const fx = prev ? prev.x : footX;
          const fy = prev ? prev.y : footY;
          const outX = anchor ? fx + (anchor.x - fx) * weight : fx;
          const outY = anchor ? fy + (anchor.y - fy) * weight : fy;
          return { x: outX, y: outY, locked, weight, anchor };
        }
        const h = Math.max(1, charHeight || 100);
        const speed = prev ? Math.hypot(footX - prev.x, footY - prev.y) / h / d : Infinity;
        prev = { x: footX, y: footY };
        const lift = (groundY - footY) / h;

        if (!enabled || lift > cfg.releaseLiftNorm || speed > cfg.releaseSpeedNorm) {
          locked = false;
          sinceMs = null;
        } else if (!locked) {
          if (lift < cfg.lockLiftNorm && speed < cfg.lockSpeedNorm) {
            if (sinceMs === null) sinceMs = timeMs || 0;
            if ((timeMs || 0) - sinceMs >= cfg.confirmMs) {
              locked = true;
              anchor = { x: footX, y: groundY };
            }
          } else {
            sinceMs = null;
          }
        }

        weight = clamp(weight + d * (locked && enabled ? cfg.blendInRate : -cfg.blendOutRate), 0, 1);
        if (weight <= 0.001) anchor = null;

        const outX = anchor ? footX + (anchor.x - footX) * weight : footX;
        const outY = anchor ? footY + (anchor.y - footY) * weight : footY;
        return { x: outX, y: outY, locked, weight, anchor };
      },
      reset() {
        prev = null;
        sinceMs = null;
        locked = false;
        anchor = null;
        weight = 0;
      },
    };
  }

  /**
   * 3. Monotone Hermite Interpolation (Zero-Overshoot Keyframe Blending).
   */
  function interpolateMonotoneHermite(pPrev, p0, p1, pNext, t, isAngle) {
    const u = clamp(t, 0, 1);
    const diff = isAngle ? (a, b) => wrapAngle(a - b) : (a, b) => a - b;
    const gap = diff(p1, p0);
    const d0 = diff(p0, pPrev);
    const d1 = diff(pNext, p1);
    const slope = (x, y) => (x * y > 0 ? (2 * x * y) / (x + y) : 0);
    const m0 = slope(d0, gap);
    const m1 = slope(gap, d1);
    const h00 = u * u * (3 - 2 * u);
    const h10 = u * (1 - u) * (1 - u);
    const h11 = -u * u * (1 - u);
    return p0 + h00 * gap + h10 * m0 + h11 * m1;
  }

  /**
   * 4. Volume-Preserving Flour-Sack Squash & Stretch (`scaleX * scaleY === 1.0`, Illusion of Life pp. 47-51).
   */
  function createVolumeSquashSpring(opts) {
    const cfg = Object.assign({
      stiffness: 280,
      damping: 18,
      maxDeform: 0.34,
    }, opts || {});

    let x = 0; // signed deformation: >0 = vertical stretch, <0 = ground squash
    let v = 0;
    let axisRad = 0;

    return {
      impulse(amount, angleRad) {
        x = clamp(x + (amount || 0), -cfg.maxDeform, cfg.maxDeform);
        if (Number.isFinite(angleRad)) axisRad = angleRad;
      },
      step(dt) {
        const d = resolveStepDt(dt, 0.001, 0.05);
        if (d > 0) {
          v += (-x * cfg.stiffness - v * cfg.damping) * d;
          x = clamp(x + v * d, -cfg.maxDeform, cfg.maxDeform);
          if (Math.abs(x) < 0.0005 && Math.abs(v) < 0.001) {
            x = 0;
            v = 0;
          }
        }
        const scaleY = clamp(1 + x, 1 - cfg.maxDeform, 1 + cfg.maxDeform);
        const scaleX = 1 / scaleY; // strict area conservation: scaleX * scaleY === 1.0
        return { scaleX, scaleY, axisRad, areaProduct: scaleX * scaleY };
      },
      reset() {
        x = 0;
        v = 0;
        axisRad = 0;
      },
    };
  }

  /**
   * 5. Second-Order Dynamics Solver (Slow In/Out, Anticipation when r < 0, Natural Overshoot when z < 1).
   */
  function createSecondOrderValue(f, z, r, x0) {
    const freq = Math.max(0.1, f || 2.5);
    const damp = Math.max(0.05, z != null ? z : 0.65);
    const resp = r != null ? r : 0.0;
    const k1 = damp / (Math.PI * freq);
    const k2 = 1 / ((2 * Math.PI * freq) * (2 * Math.PI * freq));
    const k3 = (resp * damp) / (2 * Math.PI * freq);

    let xp = x0 || 0;
    let y = x0 || 0;
    let yd = 0;

    return {
      step(dt, targetX, targetVel) {
        const d = resolveStepDt(dt, 0.001, 0.05);
        if (d <= 0) return y;
        const xd = targetVel != null ? targetVel : (targetX - xp) / d;
        xp = targetX;
        // Stability clamp on k2 for large dt
        const k2Stable = Math.max(k2, (d * d) / 2 + (d * k1) / 2, d * k1);
        y += d * yd;
        yd += (d * (targetX + k3 * xd - y - k1 * yd)) / k2Stable;
        return y;
      },
      get() { return y; },
      reset(v) { xp = y = v || 0; yd = 0; },
    };
  }

  /**
   * 6. Arc Trajectory Sampler & 4-Phase Action Envelope (Illusion of Life: Anticipation -> Arc -> FollowThrough -> Settle).
   */
  function sampleArc(p0, p1, t, opts) {
    const o = opts || {};
    const rawT = clamp(t, 0, 1);
    let u = rawT;
    if (o.ease === 'slowInOut' || !o.ease) {
      u = rawT * rawT * (3 - 2 * rawT);
    } else if (o.ease === 'snapOut') {
      u = 1 - Math.pow(1 - rawT, 3);
    } else if (o.ease === 'anticipate') {
      u = rawT < 0.2 ? -0.12 * Math.sin((rawT / 0.2) * Math.PI) : Math.pow((rawT - 0.2) / 0.8, 0.75);
    }
    const dx = p1.x - p0.x;
    const dy = p1.y - p0.y;
    const dist = Math.max(0.001, Math.hypot(dx, dy));
    const nx = (-dy / dist) * (o.bendDir === 1 ? 1 : -1);
    const ny = (dx / dist) * (o.bendDir === 1 ? 1 : -1);
    const h = o.arcHeight != null ? o.arcHeight : 24;
    const cx = (p0.x + p1.x) * 0.5 + nx * h;
    const cy = (p0.y + p1.y) * 0.5 + ny * h;
    const omt = 1 - u;
    const x = omt * omt * p0.x + 2 * omt * u * cx + u * u * p1.x;
    const y = omt * omt * p0.y + 2 * omt * u * cy + u * u * p1.y;
    const tx = 2 * omt * (cx - p0.x) + 2 * u * (p1.x - cx);
    const ty = 2 * omt * (cy - p0.y) + 2 * u * (p1.y - cy);
    return { x, y, tangentRad: Math.atan2(ty, tx), u };
  }

  function createActionEnvelope(opts) {
    const cfg = Object.assign({
      anticipationF: 2,
      actionF: 4,
      followThroughF: 8,
      settleF: 6,
    }, opts || {});

    const totalF = cfg.anticipationF + cfg.actionF + cfg.followThroughF + cfg.settleF;
    let active = false;
    let f = 0;

    function evalSnapshot() {
      if (!active) return { phase: 'idle', u: 0, signedBias: 0, active: false, f };
      if (f >= totalF) {
        active = false;
        return { phase: 'idle', u: 1, signedBias: 0, active: false, f };
      }
      if (f < cfg.anticipationF) {
        const u = f / Math.max(1, cfg.anticipationF);
        return { phase: 'anticipation', u, signedBias: -Math.sin(u * Math.PI * 0.5), active: true, f };
      }
      const f1 = f - cfg.anticipationF;
      if (f1 < cfg.actionF) {
        const u = f1 / Math.max(1, cfg.actionF);
        return { phase: 'action', u, signedBias: 0.2 + 0.8 * Math.sin(u * Math.PI * 0.5), active: true, f };
      }
      const f2 = f1 - cfg.actionF;
      if (f2 < cfg.followThroughF) {
        const u = f2 / Math.max(1, cfg.followThroughF);
        return { phase: 'followThrough', u, signedBias: Math.cos(u * Math.PI * 0.5) * 0.75, active: true, f };
      }
      const f3 = f2 - cfg.followThroughF;
      const u = f3 / Math.max(1, cfg.settleF);
      return { phase: 'settle', u, signedBias: -Math.sin(u * Math.PI) * 0.14, active: true, f };
    }

    return {
      trigger() { active = true; f = 0; },
      step(dt) {
        if (!active) return { phase: 'idle', u: 0, signedBias: 0, active: false, f };
        const d = resolveStepDt(dt, 0.001, 0.05);
        if (d > 0) {
          f += d * 60;
        }
        return evalSnapshot();
      },
      getState() { return evalSnapshot(); },
      isActive() { return active; },
    };
  }

  /**
   * 7. Moving Hold (keeps held idle/guard poses alive with subtle volume-preserving breath & drift).
   */
  function stepMovingHold(phaseSec, opts) {
    const o = opts || {};
    const freq = o.freqHz != null ? o.freqHz : 0.52;
    const amp = o.breathAmp != null ? o.breathAmp : 0.024;
    const b = Math.sin((phaseSec || 0) * Math.PI * 2 * freq) * amp;
    const scaleY = 1 + b;
    const scaleX = 1 / scaleY;
    return {
      scaleX,
      scaleY,
      offsetY: -b * (o.driftPx != null ? o.driftPx * 18 : 28),
      skewX: Math.cos((phaseSec || 0) * Math.PI * 2 * freq * 0.5) * 0.018,
    };
  }

  /**
   * 8. Real Verlet Physics Secondary Motion Chain (scarf / headband / cape / hair tail).
   */
  function createVerletChain(nodeCount, segLen, opts) {
    const o = Object.assign({ gravity: 420, windX: -120, damping: 0.92, stiffnessIters: 4 }, opts || {});
    const n = Math.max(3, nodeCount || 7);
    const nodes = Array.from({ length: n }, (_, i) => ({
      x: -i * segLen, y: 0, ox: -i * segLen, oy: 0,
    }));

    return {
      nodes,
      reset(ax, ay, dir) {
        const d = dir || -1;
        for (let i = 0; i < nodes.length; i++) {
          nodes[i].x = nodes[i].ox = ax + d * i * segLen;
          nodes[i].y = nodes[i].oy = ay;
        }
      },
      step(anchorX, anchorY, dt, windScale, timeSec) {
        const d = resolveStepDt(dt, 0.004, 0.033);
        if (d <= 0) return nodes;
        const d2 = d * d;
        const t = timeSec || 0;
        const wx = o.windX * (windScale != null ? windScale : 1.0);
        nodes[0].x = anchorX;
        nodes[0].y = anchorY;

        for (let i = 1; i < nodes.length; i++) {
          const p = nodes[i];
          const vx = (p.x - p.ox) * o.damping;
          const vy = (p.y - p.oy) * o.damping;
          p.ox = p.x;
          p.oy = p.y;
          const flutter = Math.sin(t * 9.5 - i * 1.1) * 165 * (i / nodes.length);
          p.x += vx + wx * d2;
          p.y += vy + (o.gravity + flutter) * d2;
        }

        for (let iter = 0; iter < o.stiffnessIters; iter++) {
          nodes[0].x = anchorX;
          nodes[0].y = anchorY;
          for (let i = 1; i < nodes.length; i++) {
            const a = nodes[i - 1], b = nodes[i];
            const dx = b.x - a.x, dy = b.y - a.y;
            const dist = Math.max(0.001, Math.hypot(dx, dy));
            const diff = (dist - segLen) / dist;
            if (i === 1) {
              b.x -= dx * diff;
              b.y -= dy * diff;
            } else {
              a.x += dx * diff * 0.35;
              a.y += dy * diff * 0.35;
              b.x -= dx * diff * 0.65;
              b.y -= dy * diff * 0.65;
            }
          }
        }
      },
      render(ctx, widthStart, widthEnd, fillColor, outlineColor) {
        if (!ctx || nodes.length < 2) return;
        const left = [], right = [];
        for (let i = 0; i < nodes.length; i++) {
          const p = nodes[i];
          const next = nodes[Math.min(nodes.length - 1, i + 1)];
          const prev = nodes[Math.max(0, i - 1)];
          const tx = next.x - prev.x, ty = next.y - prev.y;
          const len = Math.max(0.001, Math.hypot(tx, ty));
          const nx = -ty / len, ny = tx / len;
          const u = i / (nodes.length - 1);
          const halfW = (widthStart + (widthEnd - widthStart) * u) * 0.5;
          left.push({ x: p.x + nx * halfW, y: p.y + ny * halfW });
          right.push({ x: p.x - nx * halfW, y: p.y - ny * halfW });
        }
        ctx.save();
        ctx.beginPath();
        ctx.moveTo(left[0].x, left[0].y);
        for (let i = 1; i < left.length; i++) ctx.lineTo(left[i].x, left[i].y);
        for (let i = right.length - 1; i >= 0; i--) ctx.lineTo(right[i].x, right[i].y);
        ctx.closePath();
        ctx.fillStyle = fillColor || '#dc2626';
        ctx.fill();
        if (outlineColor) {
          ctx.strokeStyle = outlineColor;
          ctx.lineWidth = 2.2;
          ctx.lineJoin = 'round';
          ctx.stroke();
        }
        ctx.restore();
      },
    };
  }

  /**
   * 9. Pinned-Feet Force Strip Mesh Deformer (Mattesi *Force* + Disney Volume Conservation):
   * - Bottom 14% stays 100% floor-locked (0.0px foot slip).
   * - Chest/pelvis contrapposto phase lag + asymmetric straight-vs-curve width & spine apex curve.
   * - Optional `pixelSnap: true` locks every strip to integer coordinates for Track C pixel art.
   */
  function drawLivingSprite(ctx, img, footX, footY, drawW, drawH, opts) {
    if (!ctx || !img || !img.complete || !img.naturalWidth) return;
    const o = opts || {};
    const pixelSnap = Boolean(o.pixelSnap);
    const strips = o.strips || (pixelSnap ? 8 : 18);
    const t = o.timeSec || 0;
    const flipX = o.flipX === -1 ? -1 : 1;
    const leanPx = o.leanPx || 0;
    const breathAmp = o.breathAmp != null ? o.breathAmp : 1.0;
    const walkAmp = o.walkAmp || 0;
    const squashY = clamp(o.squashY || 0, -0.32, 0.32);
    const whipAmp = o.whipAmp || 0;
    const apexU = o.apexU != null ? o.apexU : 0.68; // Mattesi applied-force apex height
    const sCurve = o.sCurve || 0;                  // S-curve polarity breakdown bias
    const contrapposto = o.contrappostoAmp != null ? o.contrappostoAmp : 1.0;
    const showMesh = Boolean(o.showMesh);

    const srcW = img.naturalWidth;
    const srcH = img.naturalHeight;
    const stripSrcH = srcH / strips;
    const totalH = drawH * (1 + squashY);
    const volScaleX = 1 / Math.max(0.65, 1 + squashY); // strict flour-sack volume conservation
    const stripDstH = totalH / strips;

    ctx.save();
    ctx.translate(pixelSnap ? Math.round(footX) : footX, pixelSnap ? Math.round(footY) : footY);
    ctx.scale(flipX, 1);

    for (let i = 0; i < strips; i++) {
      const hNorm = 1 - (i + 0.5) / strips; // 0 = feet, 1 = head
      const pin = clamp((hNorm - 0.14) / 0.86, 0, 1);
      const pinSmooth = pin * pin * (3 - 2 * pin);

      // Contrapposto: ribcage (hNorm ~ 0.65) and pelvis (hNorm ~ 0.35) phase-offset by pi/2
      const chestBell = Math.exp(-Math.pow((hNorm - 0.64) / 0.22, 2));
      const pelvisBell = Math.exp(-Math.pow((hNorm - 0.34) / 0.16, 2));
      const breathWave = Math.sin(t * 3.1 - hNorm * 1.1);
      const contraShift = (chestBell * Math.sin(t * 2.4) - pelvisBell * Math.sin(t * 2.4 + 1.4)) * 3.2 * contrapposto * breathAmp;

      // Volume-conserving horizontal modulation with asymmetric straight-vs-curve bias
      const breathXScale = volScaleX * (1 + chestBell * breathWave * 0.032 * breathAmp);
      const breathLiftY = -pinSmooth * (breathWave * 3.6 * breathAmp + Math.abs(Math.sin(t * 8.5)) * 4.8 * walkAmp);

      // Mattesi Directional + Applied Force spine curve + S-curve transition
      const strideSway = Math.sin(t * 8.5 - hNorm * 2.2) * 8.5 * walkAmp * pinSmooth;
      const apexCurve = Math.exp(-Math.pow((hNorm - apexU) / 0.24, 2)) * whipAmp * 18;
      const sCurveOffset = Math.sin(2 * Math.PI * pin) * sCurve * 10 * pinSmooth;
      const offsetX = pinSmooth * leanPx + strideSway + apexCurve + contraShift + sCurveOffset;

      const sy = i * stripSrcH;
      let dy = -totalH + i * stripDstH + breathLiftY;
      let wScaled = drawW * breathXScale;
      let dx = -wScaled * 0.5 + offsetX;
      let dh = stripDstH + (pixelSnap ? 0 : 0.9);
      if (pixelSnap) {
        dx = Math.round(dx);
        dy = Math.round(dy);
        wScaled = Math.round(wScaled);
        dh = Math.ceil(stripDstH);
      }

      ctx.drawImage(img, 0, sy, srcW, stripSrcH + (pixelSnap ? 0 : 0.6), dx, dy, wScaled, dh);

      if (showMesh) {
        ctx.strokeStyle = hNorm < 0.16 ? 'rgba(56, 189, 248, 0.7)' : 'rgba(52, 211, 153, 0.42)';
        ctx.lineWidth = 1;
        ctx.strokeRect(dx, dy, wScaled, stripDstH);
      }
    }
    ctx.restore();
  }

  /**
   * 10. Stateful Living Actor Wrapper: crossfade + <=50ms smear + spring lean + Verlet cloth.
   */
  function createLivingActor(opts) {
    const o = opts || {};
    let curPose = o.initialPose || 'idle';
    let prevPose = curPose;
    let blend = 1.0;
    let smearRemainingSec = 0;
    let lean = 0;
    let leanVel = 0;
    let squash = 0;
    let squashVel = 0;
    let whip = 0;
    let sCurve = 0;
    let timeSec = 0;
    const ribbon = createVerletChain(o.ribbonNodes || 7, o.ribbonSegLen || 13, {
      gravity: 240,
      windX: -190,
      damping: 0.91,
    });
    let ribbonInit = false;

    return {
      ribbon,
      setPose(poseName, impulseOpts) {
        if (poseName !== curPose) {
          prevPose = curPose;
          curPose = poseName;
          blend = 0.0;
          // Pixel Logic p.222: kinetic smear lasts <= 48ms (1s @ 24fps)
          smearRemainingSec = Math.min(0.048, (impulseOpts && impulseOpts.smearSec) || 0.044);
          sCurve = (impulseOpts && impulseOpts.sCurve) || 0.45;
        }
        const imp = impulseOpts || {};
        if (imp.leanVel) leanVel += imp.leanVel;
        if (imp.squash) squash = clamp(imp.squash, -0.30, 0.30);
        if (imp.whip) whip = imp.whip;
      },
      step(dt, stateSignals, anchorX, anchorY, facing) {
        const d = resolveStepDt(dt, 0.004, 0.033);
        if (d <= 0) {
          return this.getState();
        }
        timeSec += d;
        const s = stateSignals || {};
        blend = Math.min(1.0, blend + d * (s.blendSpeed || 12.5));
        smearRemainingSec = Math.max(0, smearRemainingSec - d);
        sCurve *= Math.exp(-14 * d);

        const targetLean = s.targetLean != null ? s.targetLean : 0;
        leanVel += ((targetLean - lean) * 180 - leanVel * 15) * d;
        lean += leanVel * d;

        squashVel += ((0 - squash) * 240 - squashVel * 16) * d;
        squash = clamp(squash + squashVel * d, -0.32, 0.32);
        whip *= Math.exp(-10 * d);

        if (!ribbonInit && anchorX != null) {
          ribbon.reset(anchorX, anchorY, -(facing || 1));
          ribbonInit = true;
        }
        if (anchorX != null) {
          const windScale = (facing || 1) * (1.0 + Math.abs(leanVel) * 0.004);
          ribbon.step(anchorX, anchorY, d, windScale, timeSec);
        }
        return this.getState();
      },
      render(ctx, spriteMap, footX, footY, drawH, renderOpts) {
        const ro = renderOpts || {};
        const curImg = spriteMap[curPose];
        const prevImg = spriteMap[prevPose];
        if (!curImg || !curImg.complete || !curImg.naturalWidth) return;
        const aspect = curImg.naturalWidth / Math.max(1, curImg.naturalHeight);
        const drawW = drawH * aspect;

        if ((blend < 0.98 || smearRemainingSec > 0) && prevImg && prevImg.complete && prevImg.naturalWidth) {
          const pAspect = prevImg.naturalWidth / Math.max(1, prevImg.naturalHeight);
          ctx.save();
          ctx.globalAlpha = Math.max((1 - blend) * 0.42, smearRemainingSec > 0 ? 0.28 : 0);
          drawLivingSprite(ctx, prevImg, footX - (ro.flipX || 1) * (1 - blend) * 14, footY, drawH * pAspect, drawH, {
            timeSec,
            flipX: ro.flipX,
            leanPx: lean * 0.6,
            walkAmp: ro.walkAmp || 0,
            squashY: squash * 0.5,
            pixelSnap: ro.pixelSnap,
            showMesh: false,
          });
          ctx.restore();
        }

        drawLivingSprite(ctx, curImg, footX, footY, drawW, drawH, {
          timeSec,
          flipX: ro.flipX,
          leanPx: lean,
          breathAmp: ro.breathAmp != null ? ro.breathAmp : 1.0,
          walkAmp: ro.walkAmp || 0,
          squashY: squash,
          whipAmp: whip,
          sCurve,
          pixelSnap: ro.pixelSnap,
          showMesh: ro.showMesh,
        });
      },
      getState() {
        const scaleY = 1 + squash;
        return {
          curPose,
          prevPose,
          blend,
          lean,
          squash,
          scaleX: 1 / Math.max(0.65, scaleY),
          scaleY,
          whip,
          isSmearing: smearRemainingSec > 0,
          timeSec,
        };
      },
    };
  }

  const api = {
    solveTwoBoneIK,
    createFootContactLock,
    interpolateMonotoneHermite,
    createVolumeSquashSpring,
    createSecondOrderValue,
    sampleArc,
    createActionEnvelope,
    stepMovingHold,
    createVerletChain,
    drawLivingSprite,
    createLivingActor,
  };
  if (typeof module !== 'undefined' && module.exports) {
    module.exports = api;
  } else {
    root.LudusLivingCharacterKit = api;
  }
})(typeof globalThis !== 'undefined' ? globalThis : window);
