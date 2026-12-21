/**
 * LUDUS-HARNESS v6.1 — Zero-CDN Articulated 2D Skeletal Puppet Runtime & OpenBone Lite Adapter
 * (`runtime/ludus_skeletal_2d_kit.js` — ZERO external dependencies!)
 *
 * Directly renders rigs exported by `foundry/opensprite_autorig_foundry.py` (`*_rig_bundle.json`)
 * on pure Canvas2D with:
 * - Hierarchical bone transforms (`root -> torso -> head / left_arm / right_arm; root -> left_leg / right_leg`)
 * - Universal `stanceMode: 'side_3_4' | 'front'` converting front-facing A-pose auto-rigs into
 *   dynamic 3/4 asymmetric combat stances (Mattesi *Force* Line of Action + Disney *Staging*
 *   clear silhouette separation + back-limb depth shading!)
 * - Exact forward-kinematics socket readout (`getPartSocketWorld`) so attached weapons, shields,
 *   and Verlet scarves stay 100% locked to the rotated bone matrix!
 * - Smooth crossfade animation blending (`idle`, `walk`, `run`, `attack`, `guard`, `hitstun`, `jump`)
 * - Optional bone & joint debug overlay (`showBones: true`) and `OpenBone Lite` adapter.
 */
(function (root) {
  'use strict';

  function clamp(v, lo, hi) { return Math.max(lo, Math.min(hi, v)); }

  function resolveStepDt(dt, minDt, maxDt) {
    if (dt === undefined || dt === null || Number.isNaN(dt)) {
      return 1 / 60;
    }
    if (dt <= 0) {
      return 0;
    }
    return Math.min(maxDt, Math.max(minDt, dt));
  }

  const DEFAULT_DRAW_ORDER = ['left_arm', 'left_leg', 'torso', 'right_leg', 'head', 'right_arm'];

  function evalProceduralPose(state, t, phaseProgress, stanceMode) {
    const p = clamp(phaseProgress || 0, 0, 1);
    const side = stanceMode === 'side_3_4';
    // In side_3_4 mode, pull A-pose splayed arms & straight legs into an asymmetric martial combat stance!
    const baseLArm = side ? -0.45 : -0.10;
    const baseRArm = side ? -0.72 : 0.12;
    const baseLLeg = side ? 0.24 : -0.04;
    const baseRLeg = side ? -0.26 : 0.05;
    const baseTorso = side ? 0.12 : 0.03;

    if (state === 'walk' || state === 'run') {
      const freq = state === 'run' ? 11.5 : 8.2;
      const amp = state === 'run' ? 0.56 : 0.42;
      const w = Math.sin(t * freq);
      const lift = Math.abs(Math.cos(t * freq)) * (state === 'run' ? 0.034 : 0.02);
      return {
        rootY: -lift,
        torso: baseTorso + (state === 'run' ? 0.14 : 0.07),
        head: -0.06 + Math.sin(t * freq * 2) * 0.03,
        left_arm: baseLArm - w * amp * 0.85,
        right_arm: baseRArm + w * amp * 0.65,
        left_leg: baseLLeg + w * amp,
        right_leg: baseRLeg - w * amp,
      };
    }
    if (state === 'attack') {
      // Disney 3-beat: Anticipation (0..0.24) -> Explosive Forward Lunge Slash (0.24..0.56) -> Follow-through (0.56..1.0)
      let torso = baseTorso, rArm = baseRArm, lArm = baseLArm, head = 0, lLeg = baseLLeg, rLeg = baseRLeg, rootY = 0;
      if (p < 0.24) {
        const u = p / 0.24;
        torso = baseTorso - 0.30 * u;
        rArm = baseRArm - 1.35 * u;
        lArm = baseLArm + 0.42 * u;
        head = -0.10 * u;
        lLeg = baseLLeg - 0.16 * u;
        rLeg = baseRLeg + 0.14 * u;
        rootY = 0.026 * u;
      } else if (p < 0.56) {
        const u = (p - 0.24) / 0.32;
        const s = 1 - Math.pow(1 - u, 3);
        torso = (baseTorso - 0.30) + 0.68 * s;
        rArm = (baseRArm - 1.35) + 2.35 * s;
        lArm = (baseLArm + 0.42) - 0.96 * s;
        head = -0.10 + 0.22 * s;
        lLeg = (baseLLeg - 0.16) + 0.52 * s;
        rLeg = (baseRLeg + 0.14) - 0.46 * s;
        rootY = 0.026 - 0.032 * s;
      } else {
        const u = (p - 0.56) / 0.44;
        const e = u * u * (3 - 2 * u);
        torso = baseTorso + 0.38 * (1 - e);
        rArm = baseRArm + 1.00 * (1 - e);
        lArm = baseLArm - 0.54 * (1 - e);
        head = 0.12 * (1 - e);
        lLeg = baseLLeg + 0.36 * (1 - e);
        rLeg = baseRLeg - 0.32 * (1 - e);
      }
      return { rootY, torso, head, left_arm: lArm, right_arm: rArm, left_leg: lLeg, right_leg: rLeg };
    }
    if (state === 'guard' || state === 'parry') {
      const brace = Math.sin(t * 4.5) * 0.025;
      return {
        rootY: 0.03,
        torso: baseTorso - 0.22 + brace,
        head: 0.08,
        left_arm: baseLArm - 0.55,
        right_arm: baseRArm - 0.72,
        left_leg: baseLLeg + 0.18,
        right_leg: baseRLeg - 0.22,
      };
    }
    if (state === 'hitstun') {
      const recoil = Math.sin(p * Math.PI);
      return {
        rootY: 0.018 * recoil,
        torso: baseTorso - 0.42 * recoil,
        head: -0.32 * recoil,
        left_arm: baseLArm + 0.65 * recoil,
        right_arm: baseRArm - 0.55 * recoil,
        left_leg: baseLLeg - 0.18 * recoil,
        right_leg: baseRLeg + 0.26 * recoil,
      };
    }
    if (state === 'jump') {
      return {
        rootY: -0.05,
        torso: baseTorso + 0.18,
        head: -0.08,
        left_arm: baseLArm - 0.65,
        right_arm: baseRArm + 0.55,
        left_leg: baseLLeg - 0.48,
        right_leg: baseRLeg + 0.42,
      };
    }
    // Idle: Moving Hold breathing + asymmetric martial contrapposto
    const b = Math.sin(t * 3.1);
    return {
      rootY: -b * 0.014,
      torso: baseTorso + b * 0.04,
      head: -0.04 - b * 0.03,
      left_arm: baseLArm - b * 0.08,
      right_arm: baseRArm + b * 0.09,
      left_leg: baseLLeg,
      right_leg: baseRLeg,
    };
  }

  function createSkeletalPuppet(rigBundle, opts) {
    const o = opts || {};
    const stanceMode = o.stanceMode || 'side_3_4';
    const partImages = {};
    let loadedCount = 0;
    const partNames = Object.keys((rigBundle && rigBundle.parts) || {});
    for (let i = 0; i < partNames.length; i++) {
      const name = partNames[i];
      const meta = rigBundle.parts[name];
      if (typeof Image !== 'undefined' && meta && meta.data_uri) {
        const img = new Image();
        img.onload = () => { loadedCount += 1; };
        img.src = meta.data_uri;
        partImages[name] = img;
      }
    }

    const joints = (rigBundle && rigBundle.joints) || [];
    const bounds = (rigBundle && rigBundle.bounds) || { l: 0, r: 100, t: 0, b: 200, w: 100, h: 200, cx: 50 };
    const originX = bounds.cx;
    const originY = bounds.b;
    const refH = Math.max(1, bounds.h);

    let state = o.initialState || 'idle';
    let timeSec = 0;
    let stateTime = 0;
    let stateDuration = 0.55;
    const curAngles = evalProceduralPose(state, 0, 0, stanceMode);

    function jointOffset(idxA, idxB) {
      const a = joints[idxA] || { x: originX, y: originY };
      const b = joints[idxB] || { x: originX, y: originY };
      return { x: b.x - a.x, y: b.y - a.y };
    }

    function computeLocalTransforms() {
      const pelvis = joints[0] || { x: originX, y: originY - refH * 0.45 };
      const pelvisOffX = pelvis.x - originX;
      const pelvisOffY = pelvis.y - originY + curAngles.rootY * refH;
      const torsoCos = Math.cos(curAngles.torso);
      const torsoSin = Math.sin(curAngles.torso);

      function torsoChildPos(jointIdx) {
        const d = jointOffset(0, jointIdx);
        return {
          x: pelvisOffX + d.x * torsoCos - d.y * torsoSin,
          y: pelvisOffY + d.x * torsoSin + d.y * torsoCos,
        };
      }

      return {
        torso: { x: pelvisOffX, y: pelvisOffY, rot: curAngles.torso },
        head: Object.assign(torsoChildPos(1), { rot: curAngles.torso + curAngles.head }),
        left_arm: Object.assign(torsoChildPos(3), { rot: curAngles.torso + curAngles.left_arm }),
        right_arm: Object.assign(torsoChildPos(7), { rot: curAngles.torso + curAngles.right_arm }),
        left_leg: {
          x: (joints[11] ? joints[11].x - originX : pelvisOffX - 12),
          y: (joints[11] ? joints[11].y - originY : pelvisOffY) + curAngles.rootY * refH * 0.5,
          rot: curAngles.left_leg,
        },
        right_leg: {
          x: (joints[15] ? joints[15].x - originX : pelvisOffX + 12),
          y: (joints[15] ? joints[15].y - originY : pelvisOffY) + curAngles.rootY * refH * 0.5,
          rot: curAngles.right_leg,
        },
      };
    }

    return {
      setState(nextState, durationSec) {
        if (nextState !== state || nextState === 'attack' || nextState === 'hitstun') {
          state = nextState;
          stateTime = 0;
          stateDuration = durationSec || (nextState === 'attack' ? 0.42 : 0.35);
        }
      },
      step(dt) {
        const d = resolveStepDt(dt, 0.001, 0.05);
        if (d <= 0) {
          return this.getState();
        }
        timeSec += d;
        stateTime += d;
        const prog = clamp(stateTime / Math.max(0.05, stateDuration), 0, 1);
        const target = evalProceduralPose(state, timeSec, prog, stanceMode);
        const blendRate = state === 'attack' ? 28 : 14;
        const k = 1 - Math.exp(-blendRate * d);
        for (const key of Object.keys(curAngles)) {
          curAngles[key] += (target[key] - curAngles[key]) * k;
        }
        return this.getState();
      },
      /**
       * Exact Forward-Kinematics world socket coordinates (tracks rotated limb bones accurately!).
       * Example: `getPartSocketWorld('right_arm', 'RightHand', footX, footY, drawH, facing)`.
       */
      getPartSocketWorld(partName, jointName, footX, footY, drawH, facing) {
        const scale = drawH / refH;
        const flip = facing === -1 ? -1 : 1;
        const hSquish = stanceMode === 'side_3_4' ? 0.86 : 1.0;
        const transforms = computeLocalTransforms();
        const tr = transforms[partName] || transforms.torso;
        const partMeta = rigBundle && rigBundle.parts && rigBundle.parts[partName];
        const pivotIdx = partMeta ? partMeta.pivot_joint_index : 0;
        const jPivot = joints[pivotIdx] || { x: originX, y: originY };
        const jTarget = joints.find((pt) => pt.name === jointName) || jPivot;
        const lx = jTarget.x - jPivot.x;
        const ly = jTarget.y - jPivot.y;
        const c = Math.cos(tr.rot);
        const s = Math.sin(tr.rot);
        const rx = tr.x + lx * c - ly * s;
        const ry = tr.y + lx * s + ly * c;
        return {
          x: footX + rx * scale * flip * hSquish,
          y: footY + ry * scale,
          rot: flip === 1 ? tr.rot : -tr.rot,
        };
      },
      getAnchorWorld(jointName, footX, footY, drawH, facing) {
        if (jointName === 'RightHand' || jointName === 'RightWrist') {
          return this.getPartSocketWorld('right_arm', jointName, footX, footY, drawH, facing);
        }
        if (jointName === 'LeftHand' || jointName === 'LeftWrist') {
          return this.getPartSocketWorld('left_arm', jointName, footX, footY, drawH, facing);
        }
        return this.getPartSocketWorld('torso', jointName, footX, footY, drawH, facing);
      },
      render(ctx, footX, footY, drawH, renderOpts) {
        if (!ctx || !rigBundle || !rigBundle.parts) return;
        const ro = renderOpts || {};
        const scale = drawH / refH;
        const flip = ro.flipX === -1 ? -1 : 1;
        const hSquish = stanceMode === 'side_3_4' ? 0.86 : 1.0;
        const scaleX = (ro.scaleX != null ? ro.scaleX : 1.0) * hSquish;
        const scaleY = ro.scaleY != null ? ro.scaleY : 1.0;
        const showBones = Boolean(ro.showBones);
        const transforms = computeLocalTransforms();

        ctx.save();
        ctx.translate(footX, footY);
        ctx.scale(flip * scale * scaleX, scale * scaleY);

        const order = ro.drawOrder || DEFAULT_DRAW_ORDER;
        for (let i = 0; i < order.length; i++) {
          const gname = order[i];
          const meta = rigBundle.parts[gname];
          const img = partImages[gname];
          const tr = transforms[gname];
          if (!meta || !tr || !img || !img.complete || !img.naturalWidth) continue;
          ctx.save();
          ctx.translate(tr.x, tr.y);
          ctx.rotate(tr.rot);
          // Back-limb atmospheric depth separation in side_3_4 mode
          if (stanceMode === 'side_3_4' && (gname === 'left_arm' || gname === 'left_leg') && 'filter' in ctx) {
            ctx.filter = 'brightness(0.84)';
          }
          ctx.drawImage(img, -meta.pivot_local_x, -meta.pivot_local_y, meta.width, meta.height);
          ctx.filter = 'none';
          ctx.restore();
        }

        if (showBones) {
          const links = [
            ['torso', 'head'], ['torso', 'left_arm'], ['torso', 'right_arm'],
            ['torso', 'left_leg'], ['torso', 'right_leg'],
          ];
          ctx.strokeStyle = '#38bdf8';
          ctx.lineWidth = 3 / Math.max(0.25, scale);
          for (let i = 0; i < links.length; i++) {
            const a = transforms[links[i][0]];
            const b = transforms[links[i][1]];
            if (!a || !b) continue;
            ctx.beginPath();
            ctx.moveTo(a.x, a.y);
            ctx.lineTo(b.x, b.y);
            ctx.stroke();
          }
          for (const key of Object.keys(transforms)) {
            const tr = transforms[key];
            ctx.fillStyle = key === 'torso' ? '#fbbf24' : '#34d399';
            ctx.beginPath();
            ctx.arc(tr.x, tr.y, 6 / Math.max(0.25, scale), 0, Math.PI * 2);
            ctx.fill();
          }
        }
        ctx.restore();
      },
      isReady() { return partNames.length === 0 || loadedCount >= partNames.length; },
      getState() { return { state, stanceMode, timeSec, stateTime, angles: Object.assign({}, curAngles), loadedCount, partCount: partNames.length }; },
    };
  }

  function createOpenBoneAdapter(openBoneGlobal, doc, imageResolver, opts) {
    if (!openBoneGlobal || !openBoneGlobal.OpenBoneInstance || !openBoneGlobal.CanvasRenderer) {
      return null;
    }
    const inst = new openBoneGlobal.OpenBoneInstance(doc);
    inst.animationState.defaultMix = (opts && opts.defaultMix) || 0.2;
    return {
      instance: inst,
      play(animName, loop) { inst.play(animName, loop !== false); },
      step(dt) {
        const d = resolveStepDt(dt, 0.001, 0.05);
        if (d <= 0) return;
        inst.advance(d);
      },
      createRenderer(ctx) { return new openBoneGlobal.CanvasRenderer(ctx, imageResolver); },
    };
  }

  const api = { createSkeletalPuppet, createOpenBoneAdapter, evalProceduralPose };
  if (typeof module !== 'undefined' && module.exports) {
    module.exports = api;
  } else {
    root.LudusSkeletal2DKit = api;
  }
})(typeof globalThis !== 'undefined' ? globalThis : window);
