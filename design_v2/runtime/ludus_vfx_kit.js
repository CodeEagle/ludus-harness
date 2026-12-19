/**
 * LUDUS-HARNESS v5.3 — Zero-CDN Post-Hit VFX, Ground Decals, Afterimage & Calligraphic Slash Kit
 * (`runtime/ludus_vfx_kit.js`)
 *
 * Synthesizes commercial 2D/2.5D combat VFX anatomy (Hades, Nine Sols, Hollow Knight, Katana ZERO,
 * Dead Cells, Street Fighter 6, Gilland's Elemental Magic & Bruce Block's Contrast/Affinity):
 *
 * 1. Ignition Layer (`spawnHitCross`, `spawnCutLine`):
 *    - Frame 0–2 crisp 4/6-point needle cross-star flash rotated to impact vector + overexposed core.
 *    - Razor-tapered bisecting hit cut-line slicing across the struck target then snapping to 0px.
 * 2. Directional Material Sparks (`spawnDirectionalSparks`):
 *    - NEVER sprays 360° uniformly! Fires along the hit-vector cone + counter-ricochet with
 *      exponential air drag, gravity arc, optional floor bounce (`groundY`), Gilland Big/Med/Small
 *      hierarchy, and surface differentiation (`armor`, `flesh`, `energy`, `wood`).
 * 3. Grounded Spatial Shockwave (`spawnEllipticalRing`, `spawnKnockbackDust`):
 *    - 2.5D perspective-foreshortened double-ring shockwave (`perspectiveY: 0.45–0.65`) with
 *      optional 4-frame localized RGB chromatic split (`chromatic: true`, zero WebGL required).
 *    - Directional sliding knockback dust puffs behind recoiling targets.
 * 4. Persistent Aftermath Decals (`spawnDecal` + `renderGroundDecals`):
 *    - Ground-layer pooled battle scars (`scorch`, `ink_splat`, `slash_scar`, `crater`, cap 48)
 *      rendered UNDER actors so combat visibly marks the arena without visual clutter.
 * 5. Impact Frame & Speed-Lines Punctuation (`triggerImpactFrame` + `renderImpactPostFx`):
 *    - Strict <= 2-3f localized high-contrast vignette + radial speed-lines for heavy/crit/parry/kill
 *      punctuation; automatically disabled under `prefers-reduced-motion`.
 * 6. Afterimage Ghost Pool (`createAfterimagePool`) & Tapered Calligraphic Slash (`drawCalligraphicSlash`).
 * 7. Single-Call Composite Emitter (`spawnHitImpact`) so AI agents never drop post-hit layers.
 */
(function (root) {
  'use strict';

  function prefersReducedMotion() {
    try {
      return Boolean(root.matchMedia && root.matchMedia('(prefers-reduced-motion: reduce)').matches);
    } catch (_) {
      return false;
    }
  }

  function makeGlowStamp(size, innerHex, midHex, outerRgba, coreStop) {
    if (typeof document === 'undefined') return null;
    const c = document.createElement('canvas');
    c.width = size;
    c.height = size;
    const ctx = c.getContext('2d');
    if (!ctx) return c;
    const half = size * 0.5;
    const g = ctx.createRadialGradient(half, half, 0, half, half, half);
    g.addColorStop(0, innerHex);
    g.addColorStop(coreStop || 0.25, midHex);
    g.addColorStop(0.68, outerRgba);
    g.addColorStop(1, 'rgba(0,0,0,0)');
    ctx.fillStyle = g;
    ctx.fillRect(0, 0, size, size);
    return c;
  }

  function makeBeamBoltStamp(w, h, coreHex, midHex, haloRgba) {
    if (typeof document === 'undefined') return null;
    const c = document.createElement('canvas');
    c.width = w;
    c.height = h;
    const ctx = c.getContext('2d');
    if (!ctx) return c;
    const cx = w * 0.5;
    const cy = h * 0.5;
    ctx.save();
    ctx.translate(cx, cy);
    ctx.scale(1.0, h / w);
    const halo = ctx.createRadialGradient(0, 0, 0, 0, 0, w * 0.5);
    halo.addColorStop(0, midHex);
    halo.addColorStop(0.42, haloRgba);
    halo.addColorStop(1, 'rgba(0,0,0,0)');
    ctx.fillStyle = halo;
    ctx.beginPath();
    ctx.arc(0, 0, w * 0.5, 0, Math.PI * 2);
    ctx.fill();
    ctx.restore();

    const core = ctx.createLinearGradient(cx, h * 0.12, cx, h * 0.88);
    core.addColorStop(0, coreHex);
    core.addColorStop(0.55, midHex);
    core.addColorStop(1, 'rgba(0,0,0,0)');
    ctx.fillStyle = core;
    ctx.beginPath();
    ctx.moveTo(cx, h * 0.10);
    ctx.quadraticCurveTo(cx + w * 0.19, cy * 0.85, cx, h * 0.90);
    ctx.quadraticCurveTo(cx - w * 0.19, cy * 0.85, cx, h * 0.10);
    ctx.closePath();
    ctx.fill();
    return c;
  }

  const SURFACE_PRESETS = Object.freeze({
    armor: {
      primary: '#fffbeb',
      accent: '#fbbf24',
      secondary: '#f97316',
      decalKind: 'slash_scar',
      decalColor: 'rgba(28, 25, 23, 0.34)',
      sparkShape: 'needle',
      drag: 0.90,
      gravity: 420,
      bounce: 0.42,
      spreadRad: 0.85,
      counterRatio: 0.28,
    },
    flesh: {
      primary: '#fff1f2',
      accent: '#f43f5e',
      secondary: '#be123c',
      decalKind: 'ink_splat',
      decalColor: 'rgba(136, 19, 55, 0.32)',
      sparkShape: 'droplet',
      drag: 0.86,
      gravity: 340,
      bounce: 0.0,
      spreadRad: 1.05,
      counterRatio: 0.14,
    },
    energy: {
      primary: '#f0fdfa',
      accent: '#38bdf8',
      secondary: '#2dd4bf',
      decalKind: 'scorch',
      decalColor: 'rgba(15, 23, 42, 0.28)',
      sparkShape: 'shard',
      drag: 0.92,
      gravity: 80,
      bounce: 0.15,
      spreadRad: 1.25,
      counterRatio: 0.22,
    },
    wood: {
      primary: '#fef3c7',
      accent: '#d97706',
      secondary: '#78350f',
      decalKind: 'crater',
      decalColor: 'rgba(69, 26, 3, 0.30)',
      sparkShape: 'splinter',
      drag: 0.88,
      gravity: 480,
      bounce: 0.25,
      spreadRad: 1.15,
      counterRatio: 0.18,
    },
  });

  function createVfxDirector(opts) {
    const maxParticles = (opts && opts.maxParticles) || 280;
    const maxDecals = (opts && opts.maxDecals) || 48;
    const pool = [];
    const decals = [];
    const occlusionStreaks = new Map();
    let rngSeed = (opts && opts.seed) || 0x51a7f3;
    let impactFrame = null;

    const stamps = {
      amber: makeGlowStamp(48, 'rgba(255,252,225,0.96)', 'rgba(251,191,36,0.68)', 'rgba(234,88,12,0.22)', 0.25),
      cyan: makeGlowStamp(48, 'rgba(255,255,255,0.96)', 'rgba(56,189,248,0.68)', 'rgba(14,165,233,0.20)', 0.25),
      crimson: makeGlowStamp(48, 'rgba(255,240,244,0.96)', 'rgba(244,63,94,0.72)', 'rgba(190,18,60,0.22)', 0.25),
      jade: makeGlowStamp(48, 'rgba(236,253,245,0.96)', 'rgba(45,212,191,0.72)', 'rgba(15,118,110,0.22)', 0.25),
    };

    function nextRand() {
      rngSeed = (rngSeed * 1664525 + 1013904223) >>> 0;
      return rngSeed / 4294967296;
    }

    function push(p) {
      pool.push(p);
      if (pool.length > maxParticles) pool.shift();
    }

    function pushDecal(d) {
      decals.push(d);
      if (decals.length > maxDecals) decals.shift();
    }

    function resolveSurface(surface, theme) {
      if (surface && SURFACE_PRESETS[surface]) return SURFACE_PRESETS[surface];
      if (theme === 'cyan' || theme === 'plasma' || theme === 'jade') return SURFACE_PRESETS.energy;
      if (theme === 'crimson' || theme === 'yokai' || theme === 'blood') return SURFACE_PRESETS.flesh;
      return SURFACE_PRESETS.armor;
    }

    function spawnHitCross(x, y, angle, options) {
      const o = options || {};
      const life = o.life || 6;
      push({
        kind: 'crossStar',
        x,
        y,
        angle: Number.isFinite(angle) ? angle : 0,
        radius: o.radius || 44,
        points: o.points || 4,
        coreColor: o.coreColor || '#ffffff',
        accentColor: o.accentColor || '#fde047',
        flameColor: o.flameColor || '#ef4444',
        flameTongues: Boolean(o.flameTongues),
        life,
        maxLife: life,
      });
    }

    function spawnCutLine(x, y, angle, options) {
      const o = options || {};
      const life = o.life || 7;
      push({
        kind: 'cutLine',
        x,
        y,
        angle: Number.isFinite(angle) ? angle : -0.45,
        length: o.length || 96,
        thickness: o.thickness || 7,
        coreColor: o.coreColor || '#ffffff',
        accentColor: o.accentColor || '#5eead4',
        life,
        maxLife: life,
      });
    }

    function spawnDirectionalSparks(x, y, angle, options) {
      const o = options || {};
      const preset = resolveSurface(o.surface, o.theme);
      const baseAngle = Number.isFinite(angle) ? angle : 0;
      const count = Math.max(1, o.count || 10);
      const speedMin = o.speedMin || 150;
      const speedMax = o.speedMax || 420;
      const spread = o.spreadRad != null ? o.spreadRad : preset.spreadRad;
      const groundY = o.groundY != null ? o.groundY : null;
      const accent = o.accentColor || preset.accent;
      const secondary = o.secondaryColor || preset.secondary;
      const primary = o.primaryColor || preset.primary;

      for (let i = 0; i < count; i++) {
        // Gilland Big / Medium / Small size hierarchy (15% big, 35% medium, 50% small)
        const rank = i / count;
        const sizeTier = rank < 0.15 ? 1.55 : rank < 0.50 ? 1.0 : 0.62;
        const isCounter = nextRand() < preset.counterRatio;
        const coneCenter = isCounter ? baseAngle + Math.PI : baseAngle;
        const a = coneCenter + (nextRand() - 0.5) * spread * (isCounter ? 0.65 : 1.0);
        const spd = (speedMin + nextRand() * (speedMax - speedMin)) * (isCounter ? 0.65 : 1.0) * (1.25 - sizeTier * 0.2);
        const life = Math.round((9 + nextRand() * 11) * (0.85 + sizeTier * 0.25));
        const col = i === 0 ? primary : (i % 3 === 0 ? secondary : accent);
        push({
          kind: 'dirSpark',
          shape: o.shape || preset.sparkShape,
          x,
          y,
          vx: Math.cos(a) * spd,
          vy: Math.sin(a) * spd,
          drag: o.drag != null ? o.drag : preset.drag,
          gravity: o.gravity != null ? o.gravity : preset.gravity,
          bounce: o.bounce != null ? o.bounce : preset.bounce,
          groundY,
          size: (o.baseSize || 4.0) * sizeTier,
          len: (10 + nextRand() * 14) * sizeTier,
          rot: a,
          spin: (nextRand() - 0.5) * 14,
          life,
          maxLife: life,
          color: col,
          coreColor: primary,
        });
      }
    }

    function spawnEllipticalRing(x, y, options) {
      const o = options || {};
      const life = o.life || 15;
      push({
        kind: 'ellipticalRing',
        x,
        y,
        r: o.startR || 8,
        maxR: o.maxR || 64,
        perspectiveY: o.perspectiveY != null ? o.perspectiveY : 0.56,
        color: o.color || '#fef08a',
        secondaryColor: o.secondaryColor || '#ffffff',
        chromatic: Boolean(o.chromatic) && !prefersReducedMotion(),
        doubleRing: o.doubleRing !== false,
        life,
        maxLife: life,
      });
    }

    function spawnKnockbackDust(x, y, angle, options) {
      const o = options || {};
      const count = Math.max(1, o.count || 4);
      const baseAngle = Number.isFinite(angle) ? angle : 0;
      const color = o.color || 'rgba(214, 204, 186, 0.55)';
      const litColor = o.litColor || color;
      const shadowColor = o.shadowColor || 'rgba(92, 84, 78, 0.52)';
      const lightAngleRad = Number.isFinite(o.lightAngleRad) ? o.lightAngleRad : -Math.PI * 0.5;
      const erosionStart = o.erosionStart != null ? o.erosionStart : 0.36;
      for (let i = 0; i < count; i++) {
        const a = baseAngle + (nextRand() - 0.5) * 0.9;
        const spd = 35 + nextRand() * 75;
        const life = 16 + Math.round(nextRand() * 12);
        push({
          kind: 'dust',
          x: x + (nextRand() - 0.5) * 12,
          y: y + (nextRand() - 0.5) * 6,
          vx: Math.cos(a) * spd,
          vy: Math.sin(a) * spd * 0.45 - (10 + nextRand() * 18),
          r0: 5 + nextRand() * 6,
          r1: 16 + nextRand() * 14,
          color,
          litColor,
          shadowColor,
          lightAngleRad,
          erosionStart,
          alpha: o.alpha != null ? o.alpha : 0.62,
          life,
          maxLife: life,
        });
      }
    }

    /**
     * Gilland Elemental Magic (Ch. 4-6) Volumetric Smoke:
     * - Implied-Sphere `2/3 Lit : 1/3 Shadow` shading oriented along `lightAngleRad`.
     * - Negative-Space Center-Out Erosion (`X`/Donut Dissolve) once normalized age `t > erosionStart` (default `0.36`).
     */
    function spawnVolumetricSmoke(x, y, options) {
      const o = options || {};
      const count = Math.max(1, o.count || 4);
      const baseAngle = Number.isFinite(o.angle) ? o.angle : -Math.PI * 0.5;
      const spread = o.spreadRad != null ? o.spreadRad : 1.1;
      const lightAngleRad = Number.isFinite(o.lightAngleRad) ? o.lightAngleRad : -Math.PI * 0.5;
      const litColor = o.litColor || 'rgba(238, 232, 220, 0.88)';
      const shadowColor = o.shadowColor || 'rgba(84, 78, 76, 0.82)';
      const erosionStart = o.erosionStart != null ? Math.max(0.05, Math.min(0.85, o.erosionStart)) : 0.36;
      const baseAlpha = o.alpha != null ? o.alpha : 0.86;
      const spawned = [];
      for (let i = 0; i < count; i++) {
        const a = baseAngle + (nextRand() - 0.5) * spread;
        const spd = o.speed != null ? o.speed : (24 + nextRand() * 58);
        const life = o.life != null ? o.life : (28 + Math.round(nextRand() * 16));
        const r0 = o.r0 != null ? o.r0 : (10 + nextRand() * 8);
        const r1 = o.r1 != null ? o.r1 : (r0 * 2.1 + nextRand() * 12);
        const p = {
          kind: 'volumetricSmoke',
          x: x + (nextRand() - 0.5) * (o.jitterPx != null ? o.jitterPx : 14),
          y: y + (nextRand() - 0.5) * (o.jitterPx != null ? o.jitterPx * 0.6 : 8),
          vx: o.vx != null ? o.vx : Math.cos(a) * spd,
          vy: o.vy != null ? o.vy : Math.sin(a) * spd,
          drag: o.drag != null ? o.drag : 0.94,
          r0,
          r1,
          lightAngleRad,
          litColor,
          shadowColor,
          erosionStart,
          alpha: baseAlpha,
          erosionPhase: nextRand() * Math.PI * 2,
          life,
          maxLife: life,
        };
        push(p);
        spawned.push(p);
      }
      return spawned;
    }

    /**
     * Gilland Elemental Magic (Ch. 8) Magic Stardust:
     * Strict 10% coherent drifting motes + 90% stochastic twinkling motes.
     */
    function spawnGillandStardust(x, y, options) {
      const o = options || {};
      const count = Math.max(10, Math.round(o.count || 20));
      const coherentCount = Math.max(1, Math.round(count * 0.10));
      const driftAngle = Number.isFinite(o.driftAngle) ? o.driftAngle : -Math.PI * 0.45;
      const driftSpeed = o.driftSpeed != null ? o.driftSpeed : 42;
      const spreadRadius = o.radius != null ? o.radius : 36;
      const color = o.color || '#fef08a';
      const coreColor = o.coreColor || '#ffffff';
      const spawned = [];

      for (let i = 0; i < count; i++) {
        const coherent = i < coherentCount;
        const a = coherent ? (driftAngle + (nextRand() - 0.5) * 0.14) : (nextRand() * Math.PI * 2);
        const spd = coherent ? (driftSpeed * (0.88 + nextRand() * 0.24)) : (8 + nextRand() * 28);
        const life = coherent ? (36 + Math.round(nextRand() * 14)) : (18 + Math.round(nextRand() * 22));
        const ox = (nextRand() - 0.5) * spreadRadius * 2;
        const oy = (nextRand() - 0.5) * spreadRadius * 2;
        const p = {
          kind: 'stardust',
          coherent,
          x: x + ox,
          y: y + oy,
          vx: Math.cos(a) * spd,
          vy: Math.sin(a) * spd,
          drag: coherent ? 0.985 : 0.95,
          size: coherent ? (3.4 + nextRand() * 1.8) : (1.8 + nextRand() * 1.6),
          twinklePhase: nextRand() * Math.PI * 2,
          twinkleFreq: coherent ? 4.5 : (10 + nextRand() * 10),
          color,
          coreColor,
          alpha: o.alpha != null ? o.alpha : 0.88,
          life,
          maxLife: life,
        };
        push(p);
        spawned.push(p);
      }
      return {
        total: spawned.length,
        coherentCount,
        stochasticCount: spawned.length - coherentCount,
        coherentRatio: coherentCount / spawned.length,
      };
    }

    function spawnDecal(x, y, kind, angle, options) {
      const o = options || {};
      const life = o.life || 420; // ~7 seconds @ 60fps
      const pts = [];
      const n = kind === 'ink_splat' ? 6 : kind === 'crater' ? 7 : 0;
      for (let i = 0; i < n; i++) {
        pts.push({
          a: (Math.PI * 2 * i) / n + (nextRand() - 0.5) * 0.5,
          d: (0.4 + nextRand() * 0.95) * (o.radius || 18),
          r: 2.2 + nextRand() * 5.2,
        });
      }
      pushDecal({
        kind: kind || 'scorch',
        x,
        y,
        angle: Number.isFinite(angle) ? angle : 0,
        radius: o.radius || 22,
        perspectiveY: o.perspectiveY != null ? o.perspectiveY : 0.55,
        color: o.color || 'rgba(28, 25, 23, 0.30)',
        accentColor: o.accentColor || 'rgba(251, 146, 60, 0.22)',
        pts,
        life,
        maxLife: life,
      });
    }

    function triggerImpactFrame(options) {
      if (prefersReducedMotion()) return;
      const o = options || {};
      const maxCap = (o.maxFlashFrames != null && Number.isFinite(o.maxFlashFrames))
        ? Math.max(1, Math.round(o.maxFlashFrames))
        : 3; // Gilland <= 3f bright flash guardrail unless caller explicitly overrides maxFlashFrames!
      const requested = o.frames != null ? o.frames : (o.life != null ? o.life : 2);
      const frames = Math.min(maxCap, Math.max(1, requested));
      impactFrame = {
        x: o.x || 0,
        y: o.y || 0,
        frames,
        maxFrames: frames,
        style: o.style || 'contrast_vignette', // 'contrast_vignette' | 'parry_gold' | 'kill_ink'
        accentColor: o.accentColor || '#ffffff',
        speedLines: o.speedLines !== false,
      };
    }

    function getParticleAlphaAndBounds(p) {
      const u = Math.max(0, Math.min(1, p.life / Math.max(1, p.maxLife)));
      const prog = 1 - u;
      let alpha = u;
      let halfW = 6;
      let halfH = 6;
      if (p.kind === 'volumetricSmoke' || p.kind === 'dust') {
        const baseA = p.alpha != null ? p.alpha : (p.kind === 'volumetricSmoke' ? 0.86 : 0.62);
        const r = p.r0 + (p.r1 - p.r0) * (1 - Math.pow(1 - prog, 2));
        const erosionStart = p.erosionStart != null ? p.erosionStart : 0.36;
        if (prog > erosionStart) {
          const e = (prog - erosionStart) / Math.max(0.01, 1 - erosionStart);
          // Center-out erosion lowers effective opaque coverage after erosionStart
          alpha = baseA * Math.max(0, 1 - e * 0.72);
        } else {
          alpha = baseA;
        }
        halfW = r;
        halfH = r;
      } else if (p.kind === 'flash') {
        alpha = u;
        const r = p.r * (0.75 + 0.5 * prog);
        halfW = r;
        halfH = r;
      } else if (p.kind === 'crossStar') {
        alpha = u * 0.96;
        const scale = prog < 0.25 ? (0.7 + prog * 1.8) : (1.15 - (prog - 0.25) * 0.85);
        const r = p.radius * Math.max(0.15, scale) * 0.7;
        halfW = r;
        halfH = r;
      } else if (p.kind === 'cutLine') {
        alpha = u * 0.95;
        const r = p.length * 0.5;
        halfW = Math.max(4, Math.abs(Math.cos(p.angle || 0)) * r + p.thickness);
        halfH = Math.max(4, Math.abs(Math.sin(p.angle || 0)) * r + p.thickness);
      } else if (p.kind === 'ellipticalRing' || p.kind === 'ring') {
        alpha = u * 0.92;
        const r = p.r + (p.maxR - p.r) * prog;
        halfW = r;
        halfH = r * (p.perspectiveY != null ? p.perspectiveY : 1.0);
      } else if (p.kind === 'stardust') {
        alpha = (p.alpha != null ? p.alpha : 0.88) * u;
        halfW = Math.max(2, p.size || 2.5);
        halfH = halfW;
      } else {
        alpha = Math.min(1, u * 1.35);
        halfW = Math.max(2, p.size || 3);
        halfH = halfW;
      }
      return {
        alpha,
        x0: p.x - halfW,
        y0: p.y - halfH,
        x1: p.x + halfW,
        y1: p.y + halfH,
      };
    }

    /**
     * Axiom A14 / Gilland Stagecraft Budget:
     * Measures high-opacity (`alpha > 0.75`) particle bounding-box overlap ratio against each actor silhouette
     * and tracks consecutive occluded frames (`> 0.35` overlap -> budget `<= 6` frames / `<= 100ms @60fps`).
     */
    function estimateActorOcclusion(actors) {
      const list = Array.isArray(actors) ? actors : [];
      const opaqueBoxes = [];
      for (const p of pool) {
        const b = getParticleAlphaAndBounds(p);
        if (b.alpha > 0.75) opaqueBoxes.push(b);
      }

      const perActor = {};
      let maxOcclusionRatio = 0;
      let maxConsecutiveOccludedFrames = 0;
      const gridN = 8;

      for (let idx = 0; idx < list.length; idx++) {
        const a = list[idx] || {};
        const key = a.id != null ? String(a.id) : String(idx);
        const w = Math.max(1e-6, Number(a.w) || 0);
        const h = Math.max(1e-6, Number(a.h) || 0);
        const centered = Boolean(a.centered || a.anchor === 'center');
        const ax0 = centered ? (a.x - w * 0.5) : a.x;
        const ay0 = centered ? (a.y - h * 0.5) : a.y;

        let covered = 0;
        if (opaqueBoxes.length > 0 && w > 0 && h > 0) {
          for (let gy = 0; gy < gridN; gy++) {
            const py = ay0 + ((gy + 0.5) / gridN) * h;
            for (let gx = 0; gx < gridN; gx++) {
              const px = ax0 + ((gx + 0.5) / gridN) * w;
              for (let k = 0; k < opaqueBoxes.length; k++) {
                const ob = opaqueBoxes[k];
                if (px >= ob.x0 && px <= ob.x1 && py >= ob.y0 && py <= ob.y1) {
                  covered += 1;
                  break;
                }
              }
            }
          }
        }
        const occlusionRatio = covered / (gridN * gridN);
        const occluded = occlusionRatio > 0.35;
        const streak = occluded ? ((occlusionStreaks.get(key) || 0) + 1) : 0;
        occlusionStreaks.set(key, streak);

        if (occlusionRatio > maxOcclusionRatio) maxOcclusionRatio = occlusionRatio;
        if (streak > maxConsecutiveOccludedFrames) maxConsecutiveOccludedFrames = streak;

        perActor[key] = {
          id: key,
          occlusionRatio,
          occluded,
          consecutiveOccludedFrames: streak,
        };
      }

      return {
        perActor,
        maxOcclusionRatio,
        maxConsecutiveOccludedFrames,
        stagecraftOk: maxConsecutiveOccludedFrames <= 6,
      };
    }

    function spawnHitImpact(x, y, options) {
      const o = options || {};
      const tier = o.tier || 'medium';
      const angle = Number.isFinite(o.angle) ? o.angle : 0;
      const preset = resolveSurface(o.surface, o.theme);
      const accent = o.accentColor || preset.accent;
      const core = o.coreColor || preset.primary;
      const tone = o.tone || (o.surface === 'energy' ? 'cyan' : o.surface === 'flesh' ? 'crimson' : 'amber');
      const perspY = o.perspectiveY != null ? o.perspectiveY : 0.56;
      const heavy = tier === 'heavy' || tier === 'crit' || tier === 'parry' || tier === 'kill';

      // Layer 1: Soft Core Flash Stamp (2-3f)
      push({
        kind: 'flash',
        x,
        y,
        r: heavy ? 32 : tier === 'medium' ? 22 : 14,
        life: heavy ? 4 : 3,
        maxLife: heavy ? 4 : 3,
        tone,
      });

      // Layer 2: Crisp Needle Cross-Star (scale-aware + optional Street Fighter flame tongues!)
      const fxScale = o.scale || 1.0;
      spawnHitCross(x, y, angle, {
        radius: (tier === 'kill' ? 78 : tier === 'parry' ? 70 : heavy ? 64 : tier === 'medium' ? 40 : 24) * fxScale,
        points: tier === 'parry' || tier === 'kill' ? 6 : 4,
        coreColor: core,
        accentColor: accent,
        flameColor: o.flameColor || '#e11d48',
        flameTongues: o.flameTongues != null ? Boolean(o.flameTongues) : heavy,
        life: heavy ? 11 : 7,
      });

      // Layer 3: Bisecting Slash Cut-Line (medium/heavy/crit/kill)
      if (tier !== 'small') {
        spawnCutLine(x, y, angle, {
          length: (tier === 'kill' ? 180 : heavy ? 144 : 92) * fxScale,
          thickness: (tier === 'kill' ? 11 : heavy ? 8.5 : 5.0) * fxScale,
          coreColor: core,
          accentColor: accent,
          life: heavy ? 11 : 8,
        });
      }

      // Layer 4: Directional Material Sparks (cone + counter-ricochet + drag + gravity)
      const sparkCount = tier === 'kill' ? 22 : heavy ? 16 : tier === 'medium' ? 10 : 5;
      spawnDirectionalSparks(x, y, angle, {
        surface: o.surface,
        theme: o.theme,
        count: sparkCount,
        accentColor: accent,
        secondaryColor: o.secondaryColor || preset.secondary,
        primaryColor: core,
        groundY: o.groundY,
        speedMin: heavy ? 190 : 130,
        speedMax: heavy ? 490 : 320,
      });

      // Layer 5: Grounded Elliptical Double-Ring Shockwave (chromatic split on heavy/crit/parry/kill)
      if (tier !== 'small') {
        spawnEllipticalRing(x, y + (o.groundOffsetY || 8), {
          startR: heavy ? 10 : 7,
          maxR: tier === 'kill' ? 104 : heavy ? 78 : 48,
          perspectiveY: perspY,
          color: accent,
          secondaryColor: core,
          chromatic: heavy,
          doubleRing: heavy,
          life: heavy ? 16 : 12,
        });
      }

      // Layer 6: Knockback Ground Dust behind struck target
      if (tier !== 'small') {
        spawnKnockbackDust(x, y + (o.groundOffsetY || 14), angle, {
          count: heavy ? 5 : 3,
          color: o.dustColor,
        });
      }

      // Layer 7: Persistent Ground Aftermath Decal (heavy/crit/kill or explicit decal=true)
      if (o.decal !== false && (heavy || o.decal === true)) {
        spawnDecal(x, y + (o.groundOffsetY || 16), o.decalKind || preset.decalKind, angle, {
          radius: tier === 'kill' ? 30 : 20,
          perspectiveY: perspY,
          color: o.decalColor || preset.decalColor,
          accentColor: accent,
        });
      }

      // Layer 8: 1-2 Frame Localized Impact Frame & Radial Speed-Lines (crit/parry/kill/heavy)
      if (tier === 'kill' || tier === 'parry' || tier === 'crit' || (tier === 'heavy' && o.impactFrame !== false)) {
        triggerImpactFrame({
          x,
          y,
          frames: tier === 'kill' ? 3 : 2,
          style: tier === 'parry' ? 'parry_gold' : tier === 'kill' ? 'kill_ink' : 'contrast_vignette',
          accentColor: accent,
          speedLines: true,
        });
      }
    }

    return {
      stamps,
      SURFACE_PRESETS,
      // Backward-compatible v4.5 API
      spawnImpactSparks(x, y, theme, count, angle) {
        if (Number.isFinite(angle)) {
          spawnHitImpact(x, y, {
            angle,
            theme,
            tier: (count || 5) >= 12 ? 'heavy' : (count || 5) >= 7 ? 'medium' : 'small',
          });
          return;
        }
        const isCyan = theme === 'cyan' || theme === 'plasma';
        push({ kind: 'flash', x, y, r: isCyan ? 20 : 15, life: 3, maxLife: 3, tone: isCyan ? 'cyan' : 'amber' });
        spawnHitCross(x, y, 0.35, {
          radius: isCyan ? 28 : 22,
          accentColor: isCyan ? '#7dd3fc' : '#fde047',
          life: 4,
        });
        const n = count || 5;
        for (let i = 0; i < n; i++) {
          const a = (Math.PI * 2 * i) / n + (i % 2) * 0.25;
          const spd = 140 + ((i * 37) % 160);
          push({
            kind: 'streak',
            x,
            y,
            vx: Math.cos(a) * spd,
            vy: Math.sin(a) * spd,
            drag: 0.92,
            len: 8 + (i % 4) * 3,
            life: 11,
            maxLife: 11,
            color: isCyan ? '#7dd3fc' : '#fde047',
          });
        }
      },
      spawnBlastRing(x, y, maxR, color, optsRing) {
        if (optsRing && typeof optsRing === 'object') {
          spawnEllipticalRing(x, y, Object.assign({ maxR: maxR || 56, color: color || '#fef08a' }, optsRing));
          return;
        }
        push({ kind: 'ring', x, y, r: 6, maxR: maxR || 56, life: 14, maxLife: 14, color: color || '#fef08a' });
      },
      // v5.3 + v8.16 Gilland Post-Hit VFX API
      spawnHitCross,
      spawnCutLine,
      spawnDirectionalSparks,
      spawnEllipticalRing,
      spawnKnockbackDust,
      spawnVolumetricSmoke,
      spawnGillandStardust,
      spawnDecal,
      triggerImpactFrame,
      spawnHitImpact,
      estimateActorOcclusion,
      getImpactFrame() { return impactFrame ? Object.assign({}, impactFrame) : null; },
      getParticles() { return pool.slice(); },
      step(dt) {
        const d = dt || (1 / 60);
        const frameScale = d * 60;
        if (impactFrame) {
          impactFrame.frames -= frameScale;
          if (impactFrame.frames <= 0) impactFrame = null;
        }
        for (let i = pool.length - 1; i >= 0; i--) {
          const p = pool[i];
          p.life -= frameScale;
          if (p.life <= 0) {
            pool.splice(i, 1);
            continue;
          }
          if (p.vx !== undefined) {
            p.x += p.vx * d;
            p.y += p.vy * d;
            if (p.gravity) p.vy += p.gravity * d;
            if (p.drag) {
              const damp = Math.pow(p.drag, frameScale);
              p.vx *= damp;
              p.vy *= damp;
            }
            if (p.groundY != null && p.y > p.groundY && p.vy > 0) {
              p.y = p.groundY;
              if (p.bounce > 0) {
                p.vy = -p.vy * p.bounce;
                p.vx *= 0.72;
              } else {
                p.vx *= 0.35;
                p.vy = 0;
              }
            }
            if (p.spin) p.rot = (p.rot || 0) + p.spin * d;
          }
        }
        for (let i = decals.length - 1; i >= 0; i--) {
          decals[i].life -= frameScale;
          if (decals[i].life <= 0) decals.splice(i, 1);
        }
      },
      renderGroundDecals(ctx) {
        if (!ctx || !decals.length) return;
        for (const d of decals) {
          const fade = Math.min(1, d.life / Math.min(90, d.maxLife * 0.25));
          ctx.save();
          ctx.translate(d.x, d.y);
          ctx.globalAlpha = fade;
          if (d.kind === 'slash_scar') {
            ctx.rotate(d.angle);
            ctx.fillStyle = d.color;
            ctx.beginPath();
            ctx.moveTo(-d.radius * 1.45, 0);
            ctx.quadraticCurveTo(0, -d.radius * 0.16, d.radius * 1.45, 0);
            ctx.quadraticCurveTo(0, d.radius * 0.16, -d.radius * 1.45, 0);
            ctx.fill();
          } else if (d.kind === 'ink_splat') {
            ctx.scale(1, d.perspectiveY);
            ctx.fillStyle = d.color;
            ctx.beginPath();
            ctx.arc(0, 0, d.radius * 0.55, 0, Math.PI * 2);
            ctx.fill();
            for (const pt of d.pts) {
              ctx.beginPath();
              ctx.arc(Math.cos(pt.a) * pt.d, Math.sin(pt.a) * pt.d, pt.r, 0, Math.PI * 2);
              ctx.fill();
            }
          } else if (d.kind === 'crater') {
            ctx.scale(1, d.perspectiveY);
            ctx.strokeStyle = d.color;
            ctx.lineWidth = 1.6;
            for (const pt of d.pts) {
              ctx.beginPath();
              ctx.moveTo(0, 0);
              ctx.lineTo(Math.cos(pt.a) * pt.d, Math.sin(pt.a) * pt.d);
              ctx.stroke();
            }
            ctx.fillStyle = d.color;
            ctx.beginPath();
            ctx.arc(0, 0, d.radius * 0.28, 0, Math.PI * 2);
            ctx.fill();
          } else {
            // scorch
            ctx.scale(1, d.perspectiveY);
            const g = ctx.createRadialGradient(0, 0, 1, 0, 0, d.radius);
            g.addColorStop(0, d.color);
            g.addColorStop(0.65, d.accentColor);
            g.addColorStop(1, 'rgba(0,0,0,0)');
            ctx.fillStyle = g;
            ctx.beginPath();
            ctx.arc(0, 0, d.radius, 0, Math.PI * 2);
            ctx.fill();
          }
          ctx.restore();
        }
      },
      render(ctx) {
        if (!ctx) return;
        for (const p of pool) {
          const u = Math.max(0, Math.min(1, p.life / Math.max(1, p.maxLife)));
          const prog = 1 - u;
          ctx.save();
          if (p.kind === 'volumetricSmoke' || p.kind === 'dust') {
            // Gilland 2/3 Lit : 1/3 Shadow Implied-Sphere Shading + Negative-Space Center-Out Erosion (X/Donut Dissolve)
            ctx.globalCompositeOperation = 'source-over';
            const r = p.r0 + (p.r1 - p.r0) * (1 - Math.pow(1 - prog, 2));
            const baseAlpha = p.alpha != null ? p.alpha : (p.kind === 'volumetricSmoke' ? 0.86 : 0.62);
            const erosionStart = p.erosionStart != null ? p.erosionStart : 0.36;
            const lightRot = (Number.isFinite(p.lightAngleRad) ? p.lightAngleRad : -Math.PI * 0.5) + Math.PI * 0.5;
            const litCol = p.litColor || p.color || 'rgba(238, 232, 220, 0.88)';
            const shadowCol = p.shadowColor || 'rgba(84, 78, 76, 0.78)';

            ctx.translate(p.x, p.y);
            ctx.rotate(lightRot);

            if (prog <= erosionStart) {
              // Cohesive billow: 1/3 lower core shadow base + 2/3 upper lit hemisphere
              ctx.globalAlpha = baseAlpha;
              ctx.fillStyle = shadowCol;
              ctx.beginPath();
              ctx.arc(0, 0, r, 0, Math.PI * 2);
              ctx.fill();

              ctx.fillStyle = litCol;
              ctx.beginPath();
              ctx.arc(0, -r * 0.16, r * 0.84, 0, Math.PI * 2);
              ctx.fill();
            } else {
              // Negative-space center-out erosion (X / Donut dissolve opening internal void!)
              const e = Math.max(0, Math.min(1, (prog - erosionStart) / Math.max(0.01, 1 - erosionStart)));
              const innerHoleR = r * (0.22 + 0.62 * e);
              const rimThick = Math.max(1.2, r - innerHoleR);
              const ringMidR = (r + innerHoleR) * 0.5;
              const lobeSpan = (Math.PI * 0.48) * (1 - e * 0.58);
              const phase = p.erosionPhase || 0;
              ctx.globalAlpha = baseAlpha * Math.max(0.08, (1 - e * 0.75));
              // Draw 4 eroded crescent rim lobes breaking outward along X-dissolve diagonals
              const lobeAngles = [
                -Math.PI * 0.75 + phase * 0.12,
                -Math.PI * 0.25 + phase * 0.12,
                Math.PI * 0.25 + phase * 0.12,
                Math.PI * 0.75 + phase * 0.12,
              ];
              ctx.lineCap = 'round';
              ctx.lineWidth = rimThick;
              for (let li = 0; li < lobeAngles.length; li++) {
                const la = lobeAngles[li];
                // Upper 2/3 arc lobes receive litColor; lower 1/3 core shadow lobes receive shadowColor
                const isLowerShadow = Math.sin(la) > 0.33;
                ctx.strokeStyle = isLowerShadow ? shadowCol : litCol;
                ctx.beginPath();
                ctx.arc(0, 0, ringMidR, la - lobeSpan * 0.5, la + lobeSpan * 0.5);
                ctx.stroke();
              }
            }
            ctx.restore();
            continue;
          }

          if (p.kind === 'stardust') {
            const twinkle = 0.35 + 0.65 * Math.abs(Math.sin((p.twinklePhase || 0) + prog * (p.twinkleFreq || 8)));
            ctx.globalCompositeOperation = 'lighter';
            ctx.globalAlpha = Math.min(1, (p.alpha != null ? p.alpha : 0.88) * u * twinkle);
            const sz = Math.max(1.0, (p.size || 2.5) * (0.6 + 0.6 * twinkle));
            ctx.translate(p.x, p.y);
            ctx.fillStyle = p.color || '#fef08a';
            ctx.beginPath();
            ctx.moveTo(0, -sz * 1.4);
            ctx.lineTo(sz * 0.45, -sz * 0.45);
            ctx.lineTo(sz * 1.4, 0);
            ctx.lineTo(sz * 0.45, sz * 0.45);
            ctx.lineTo(0, sz * 1.4);
            ctx.lineTo(-sz * 0.45, sz * 0.45);
            ctx.lineTo(-sz * 1.4, 0);
            ctx.lineTo(-sz * 0.45, -sz * 0.45);
            ctx.closePath();
            ctx.fill();
            ctx.fillStyle = p.coreColor || '#ffffff';
            ctx.beginPath();
            ctx.arc(0, 0, sz * 0.32, 0, Math.PI * 2);
            ctx.fill();
            ctx.restore();
            continue;
          }

          ctx.globalCompositeOperation = 'lighter';
          if (p.kind === 'flash') {
            const st = stamps[p.tone] || stamps.amber;
            if (st) {
              ctx.globalAlpha = u;
              const r = p.r * (0.75 + 0.5 * prog);
              ctx.drawImage(st, p.x - r, p.y - r, r * 2, r * 2);
            }
          } else if (p.kind === 'crossStar') {
            ctx.translate(p.x, p.y);
            ctx.rotate(p.angle);
            const scale = prog < 0.25 ? (0.7 + prog * 1.8) : (1.15 - (prog - 0.25) * 0.85);
            const outerR = p.radius * Math.max(0.15, scale);
            const innerR = outerR * (0.14 * u + 0.04);
            const drawStar = (rad, inRad, fill, alpha, comp) => {
              ctx.globalCompositeOperation = comp || 'lighter';
              ctx.globalAlpha = alpha;
              ctx.fillStyle = fill;
              ctx.beginPath();
              const spikes = p.points;
              for (let s = 0; s < spikes * 2; s++) {
                const a = (Math.PI * s) / spikes;
                const boost = (s === 0 || s === spikes) ? 1.38 : 1.0;
                const r = (s % 2 === 0 ? rad * boost : inRad);
                const sx = Math.cos(a) * r;
                const sy = Math.sin(a) * r;
                if (s === 0) ctx.moveTo(sx, sy);
                else ctx.lineTo(sx, sy);
              }
              ctx.closePath();
              ctx.fill();
            };
            // Optional Street Fighter / Guilty Gear jagged cel flame tongues behind cross-star!
            if (p.flameTongues) {
              ctx.globalCompositeOperation = 'source-over';
              ctx.globalAlpha = u * 0.92;
              const tongues = 6;
              for (let t = 0; t < tongues; t++) {
                const a = (Math.PI * 2 * t) / tongues + 0.42;
                const len = outerR * (0.95 + (t % 2) * 0.34);
                const w = outerR * 0.14;
                ctx.save();
                ctx.rotate(a);
                ctx.fillStyle = p.flameColor;
                ctx.beginPath();
                ctx.moveTo(innerR, -w * 0.5);
                ctx.quadraticCurveTo(len * 0.55, -w * 1.1, len, 0);
                ctx.quadraticCurveTo(len * 0.55, w * 1.1, innerR, w * 0.5);
                ctx.closePath();
                ctx.fill();
                ctx.restore();
              }
            }
            // Bruce Block Contrast Halo: thin dark ink silhouette ensures razor pop on sunlit bright floors!
            drawStar(outerR * 1.12, innerR * 1.95, 'rgba(18, 14, 26, 0.72)', u * 0.82, 'source-over');
            drawStar(outerR, innerR * 1.4, p.accentColor, u * 0.96, 'source-over');
            drawStar(outerR * 0.72, innerR * 0.85, p.coreColor, Math.min(1, u * 1.3), 'lighter');
          } else if (p.kind === 'cutLine') {
            ctx.translate(p.x, p.y);
            ctx.rotate(p.angle);
            const halfLen = (p.length * 0.5) * (0.55 + 0.65 * Math.sin(Math.min(1, prog * 1.4) * Math.PI * 0.5));
            const halfW = Math.max(0.4, p.thickness * 0.5 * u * u);
            const drawNeedle = (hl, hw, col, a, comp) => {
              ctx.globalCompositeOperation = comp || 'lighter';
              ctx.globalAlpha = a;
              ctx.fillStyle = col;
              ctx.beginPath();
              ctx.moveTo(-hl, 0);
              ctx.quadraticCurveTo(0, -hw, hl, 0);
              ctx.quadraticCurveTo(0, hw, -hl, 0);
              ctx.closePath();
              ctx.fill();
            };
            // Dark ink backing ribbon so bisecting slash cuts cleanly across sunlit sandstone/watercolor!
            drawNeedle(halfLen * 1.06, halfW * 2.35, 'rgba(18, 14, 26, 0.68)', u * 0.78, 'source-over');
            drawNeedle(halfLen, halfW * 1.65, p.accentColor, u * 0.95, 'source-over');
            drawNeedle(halfLen * 0.92, halfW, p.coreColor, Math.min(1, u * 1.3), 'lighter');
          } else if (p.kind === 'dirSpark') {
            const spd = Math.max(1, Math.hypot(p.vx, p.vy));
            ctx.globalAlpha = Math.min(1, u * 1.35);
            if (p.shape === 'droplet') {
              ctx.globalCompositeOperation = 'source-over';
              ctx.fillStyle = p.color;
              ctx.translate(p.x, p.y);
              ctx.rotate(Math.atan2(p.vy, p.vx));
              const rx = Math.max(1.5, p.size * (1.2 + Math.min(2.2, spd / 220)) * u);
              const ry = Math.max(1.0, p.size * 0.58 * u);
              ctx.beginPath();
              ctx.ellipse(0, 0, rx, ry, 0, 0, Math.PI * 2);
              ctx.fill();
            } else if (p.shape === 'shard' || p.shape === 'splinter') {
              ctx.translate(p.x, p.y);
              ctx.rotate(p.rot || Math.atan2(p.vy, p.vx));
              const l = p.size * (p.shape === 'splinter' ? 2.8 : 2.1) * u;
              const w = p.size * (p.shape === 'splinter' ? 0.55 : 0.9) * u;
              ctx.fillStyle = p.color;
              ctx.beginPath();
              ctx.moveTo(l, 0);
              ctx.lineTo(0, w);
              ctx.lineTo(-l * 0.7, 0);
              ctx.lineTo(0, -w);
              ctx.closePath();
              ctx.fill();
            } else {
              // tapered needle spark with bright tip
              const tail = Math.min(p.len * (0.4 + 0.8 * u), spd * 0.055 + 4);
              const nx = p.vx / spd;
              const ny = p.vy / spd;
              ctx.strokeStyle = p.color;
              ctx.lineWidth = Math.max(0.8, p.size * 0.55 * u);
              ctx.lineCap = 'round';
              ctx.beginPath();
              ctx.moveTo(p.x, p.y);
              ctx.lineTo(p.x - nx * tail, p.y - ny * tail);
              ctx.stroke();
              ctx.fillStyle = p.coreColor;
              ctx.beginPath();
              ctx.arc(p.x, p.y, Math.max(0.8, p.size * 0.35 * u), 0, Math.PI * 2);
              ctx.fill();
            }
          } else if (p.kind === 'streak') {
            ctx.globalAlpha = Math.min(1, u * 1.4);
            ctx.strokeStyle = p.color;
            ctx.lineWidth = 1.8 * u + 0.5;
            ctx.lineCap = 'round';
            const spd = Math.max(1, Math.hypot(p.vx, p.vy));
            ctx.beginPath();
            ctx.moveTo(p.x, p.y);
            ctx.lineTo(p.x - (p.vx / spd) * p.len, p.y - (p.vy / spd) * p.len);
            ctx.stroke();
          } else if (p.kind === 'ellipticalRing') {
            const ease = 1 - Math.pow(1 - prog, 2.4);
            const r = p.r + (p.maxR - p.r) * ease;
            ctx.translate(p.x, p.y);
            ctx.scale(1, p.perspectiveY);
            if (p.chromatic && prog < 0.55) {
              const split = (1 - prog / 0.55) * 4.5;
              ctx.globalAlpha = u * 0.55;
              ctx.strokeStyle = '#ff3b6b';
              ctx.lineWidth = 2.0 * u + 0.6;
              ctx.beginPath();
              ctx.arc(-split, 0, r, 0, Math.PI * 2);
              ctx.stroke();
              ctx.strokeStyle = '#38bdf8';
              ctx.beginPath();
              ctx.arc(split, 0, r, 0, Math.PI * 2);
              ctx.stroke();
            }
            ctx.globalAlpha = u * 0.92;
            ctx.strokeStyle = p.color;
            ctx.lineWidth = 3.0 * u + 0.8;
            ctx.beginPath();
            ctx.arc(0, 0, r, 0, Math.PI * 2);
            ctx.stroke();
            if (p.doubleRing) {
              ctx.globalAlpha = u * 0.55;
              ctx.strokeStyle = p.secondaryColor;
              ctx.lineWidth = 1.5 * u + 0.4;
              ctx.beginPath();
              ctx.arc(0, 0, r * 0.72, 0, Math.PI * 2);
              ctx.stroke();
            }
          } else if (p.kind === 'ring') {
            const r = p.r + (p.maxR - p.r) * (1 - Math.pow(1 - prog, 2));
            ctx.globalAlpha = u * 0.9;
            ctx.strokeStyle = p.color;
            ctx.lineWidth = 2.4 * u + 0.8;
            ctx.beginPath();
            ctx.arc(p.x, p.y, r, 0, Math.PI * 2);
            ctx.stroke();
          }
          ctx.restore();
        }
      },
      renderImpactPostFx(ctx, width, height) {
        if (!ctx || !impactFrame) return;
        const u = Math.max(0, Math.min(1, impactFrame.frames / Math.max(1, impactFrame.maxFrames)));
        const w = width || 960;
        const h = height || 540;
        const cx = impactFrame.x || w * 0.5;
        const cy = impactFrame.y || h * 0.5;
        ctx.save();
        // Subtle localized contrast vignette (darkens perimeter briefly so hit-point pops without blinding seizure!)
        const innerR = Math.min(w, h) * 0.16;
        const outerR = Math.hypot(w, h) * 0.65;
        const vg = ctx.createRadialGradient(cx, cy, innerR, cx, cy, outerR);
        const edgeCol = impactFrame.style === 'parry_gold'
          ? `rgba(251, 191, 36, ${(0.24 * u).toFixed(3)})`
          : impactFrame.style === 'kill_ink'
            ? `rgba(10, 12, 18, ${(0.42 * u).toFixed(3)})`
            : `rgba(12, 16, 24, ${(0.28 * u).toFixed(3)})`;
        vg.addColorStop(0, 'rgba(0,0,0,0)');
        vg.addColorStop(1, edgeCol);
        ctx.fillStyle = vg;
        ctx.fillRect(0, 0, w, h);

        // Crisp radial speed-lines around viewport edges pointing at impact epicenter
        if (impactFrame.speedLines) {
          ctx.globalCompositeOperation = 'lighter';
          ctx.strokeStyle = impactFrame.accentColor;
          ctx.globalAlpha = 0.28 * u;
          const rays = 14;
          for (let i = 0; i < rays; i++) {
            const a = (Math.PI * 2 * i) / rays + (i % 2) * 0.09;
            const r0 = Math.min(w, h) * (0.28 + (i % 3) * 0.07);
            const r1 = Math.max(w, h) * 0.85;
            ctx.lineWidth = (i % 2 === 0 ? 2.2 : 1.1) * u;
            ctx.beginPath();
            ctx.moveTo(cx + Math.cos(a) * r0, cy + Math.sin(a) * r0);
            ctx.lineTo(cx + Math.cos(a) * r1, cy + Math.sin(a) * r1);
            ctx.stroke();
          }
        }
        ctx.restore();
      },
      hasActiveImpactFrame() { return Boolean(impactFrame); },
      count() { return pool.length; },
      decalCount() { return decals.length; },
    };
  }

  /**
   * LUDUS-HARNESS v5.3 — Pooled Afterimage Ghost Trail (`createAfterimagePool`)
   * For dash sprints, parry counters & heavy knockback trails without per-frame allocations.
   */
  function createAfterimagePool(maxItems) {
    const cap = maxItems || 16;
    const list = [];
    return {
      spawn(x, y, opts) {
        const o = opts || {};
        list.push({
          x,
          y,
          w: o.w || 64,
          h: o.h || 64,
          flipX: Boolean(o.flipX),
          angle: o.angle || 0,
          tint: o.tint || '#2dd4bf',
          sprite: o.sprite || null,
          alpha: o.alpha != null ? o.alpha : 0.45,
          life: o.life || 10,
          maxLife: o.life || 10,
        });
        if (list.length > cap) list.shift();
      },
      step(dt) {
        const fs = (dt || (1 / 60)) * 60;
        for (let i = list.length - 1; i >= 0; i--) {
          list[i].life -= fs;
          if (list[i].life <= 0) list.splice(i, 1);
        }
      },
      render(ctx) {
        if (!ctx || !list.length) return;
        for (const g of list) {
          const u = Math.max(0, g.life / Math.max(1, g.maxLife));
          ctx.save();
          ctx.translate(g.x, g.y);
          if (g.angle) ctx.rotate(g.angle);
          if (g.flipX) ctx.scale(-1, 1);
          ctx.globalAlpha = g.alpha * u * u;
          if (g.sprite) {
            ctx.drawImage(g.sprite, -g.w * 0.5, -g.h * 0.5, g.w, g.h);
          } else {
            ctx.fillStyle = g.tint;
            ctx.beginPath();
            ctx.ellipse(0, 0, g.w * 0.32, g.h * 0.44, 0, 0, Math.PI * 2);
            ctx.fill();
          }
          ctx.restore();
        }
      },
      count() { return list.length; },
    };
  }

  /**
   * LUDUS-HARNESS v5.2 — Tapered Calligraphic Crescent Slash Ribbon (Hades / Nine Sols craft).
   * Eliminates blunt concentric `ctx.arc()` donut slices by tapering width cleanly to 0px needle tips
   * at both ends + rendering a crisp luminous core & secondary speed-whip trail.
   */
  function drawCalligraphicSlash(ctx, x, y, angle, radius, progress, opts) {
    if (!ctx) return;
    const o = opts || {};
    const t = Math.max(0, Math.min(1, Number(progress || 0)));
    const alpha = Math.max(0, 1 - t * t);
    const steps = 26;
    const rOuter = (radius || 108) * (0.94 + t * 0.22);
    const a0 = (o.startAngle !== undefined ? o.startAngle : -1.75) + t * 0.45;
    const a1 = (o.endAngle !== undefined ? o.endAngle : 1.45) + t * 0.14;
    const maxThick = (o.thickness || 30) * (1 - t * 0.3);
    const outerPts = [], innerPts = [], corePts = [];
    for (let i = 0; i <= steps; i++) {
      const u = i / steps;
      const ang = a0 + (a1 - a0) * u;
      const swell = Math.sin(u * Math.PI) * Math.pow(u, 0.35);
      const thick = maxThick * swell;
      const rO = rOuter * (0.92 + 0.12 * Math.sin(u * Math.PI));
      outerPts.push({ x: Math.cos(ang) * rO, y: Math.sin(ang) * rO });
      innerPts.push({ x: Math.cos(ang) * Math.max(8, rO - thick), y: Math.sin(ang) * Math.max(8, rO - thick) });
      corePts.push({ x: Math.cos(ang) * Math.max(8, rO - thick * 0.42), y: Math.sin(ang) * Math.max(8, rO - thick * 0.42) });
    }
    const trace = (op, ip) => {
      ctx.beginPath();
      ctx.moveTo(op[0].x, op[0].y);
      for (let i = 1; i < op.length; i++) ctx.lineTo(op[i].x, op[i].y);
      for (let i = ip.length - 1; i >= 0; i--) ctx.lineTo(ip[i].x, ip[i].y);
      ctx.closePath();
    };
    ctx.save();
    ctx.translate(x, y);
    ctx.rotate(angle || 0);
    if (o.flip) ctx.scale(1, -1);
    ctx.globalCompositeOperation = 'lighter';
    ctx.globalAlpha = alpha * 0.92;
    trace(outerPts, innerPts);
    ctx.fillStyle = o.bodyColor || '#32d9b8';
    ctx.fill();
    trace(outerPts, corePts);
    ctx.fillStyle = o.coreColor || '#dffff8';
    ctx.fill();
    ctx.restore();
  }

  const api = {
    SURFACE_PRESETS,
    makeGlowStamp,
    makeBeamBoltStamp,
    createVfxDirector,
    createAfterimagePool,
    drawCalligraphicSlash,
  };
  if (typeof module !== 'undefined' && module.exports) {
    module.exports = api;
  } else {
    root.LudusVfxKit = api;
  }
})(typeof globalThis !== 'undefined' ? globalThis : window);
