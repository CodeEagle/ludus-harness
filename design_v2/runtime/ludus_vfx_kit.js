/**
 * LUDUS-HARNESS v4.5 — Zero-CDN Pre-Rendered Additive VFX & Pooled Impact Director (`runtime/ludus_vfx_kit.js`)
 *
 * Inspired by OpenGame's `VfxKit.js` + Gilland's Elemental Magic:
 * Eliminates flat MS-Paint `fillRect` projectiles/explosions across all future 2D/2.5D games by providing
 * ready-made luminous additive stamps (`makeGlowStamp`, `makeBeamBoltStamp`) and a pooled contact-spark,
 * volumetric fireball, and shockwave ring director (`createVfxDirector`).
 */
(function (root) {
  'use strict';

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

  function createVfxDirector(opts) {
    const maxParticles = (opts && opts.maxParticles) || 220;
    const pool = [];
    const stamps = {
      amber: makeGlowStamp(48, 'rgba(255,252,225,0.96)', 'rgba(251,191,36,0.68)', 'rgba(234,88,12,0.22)', 0.25),
      cyan: makeGlowStamp(48, 'rgba(255,255,255,0.96)', 'rgba(56,189,248,0.68)', 'rgba(14,165,233,0.20)', 0.25),
      crimson: makeGlowStamp(48, 'rgba(255,240,244,0.96)', 'rgba(244,63,94,0.72)', 'rgba(190,18,60,0.22)', 0.25),
    };

    function push(p) {
      pool.push(p);
      if (pool.length > maxParticles) pool.shift();
    }

    return {
      stamps,
      spawnImpactSparks(x, y, theme, count) {
        const isCyan = theme === 'cyan' || theme === 'plasma';
        push({ kind: 'flash', x, y, r: isCyan ? 20 : 15, life: 3, maxLife: 3, tone: isCyan ? 'cyan' : 'amber' });
        const n = count || 5;
        for (let i = 0; i < n; i++) {
          const a = (Math.PI * 2 * i) / n + (i % 2) * 0.25;
          const spd = 140 + (i * 37) % 160;
          push({
            kind: 'streak',
            x,
            y,
            vx: Math.cos(a) * spd,
            vy: Math.sin(a) * spd,
            len: 8 + (i % 4) * 3,
            life: 11,
            maxLife: 11,
            color: isCyan ? '#7dd3fc' : '#fde047',
          });
        }
      },
      spawnBlastRing(x, y, maxR, color) {
        push({ kind: 'ring', x, y, r: 6, maxR: maxR || 56, life: 14, maxLife: 14, color: color || '#fef08a' });
      },
      step(dt) {
        const d = dt || (1 / 60);
        for (let i = pool.length - 1; i >= 0; i--) {
          const p = pool[i];
          p.life -= 1;
          if (p.life <= 0) {
            pool.splice(i, 1);
            continue;
          }
          if (p.vx !== undefined) {
            p.x += p.vx * d;
            p.y += p.vy * d;
          }
        }
      },
      render(ctx) {
        if (!ctx) return;
        for (const p of pool) {
          const u = p.life / Math.max(1, p.maxLife);
          ctx.save();
          ctx.globalCompositeOperation = 'lighter';
          if (p.kind === 'flash') {
            const st = stamps[p.tone] || stamps.amber;
            if (st) {
              ctx.globalAlpha = u;
              const r = p.r * (0.75 + 0.5 * (1 - u));
              ctx.drawImage(st, p.x - r, p.y - r, r * 2, r * 2);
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
          } else if (p.kind === 'ring') {
            const prog = 1 - u;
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
      count() { return pool.length; },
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

  const api = { makeGlowStamp, makeBeamBoltStamp, createVfxDirector, drawCalligraphicSlash };
  if (typeof module !== 'undefined' && module.exports) {
    module.exports = api;
  } else {
    root.LudusVfxKit = api;
  }
})(typeof globalThis !== 'undefined' ? globalThis : window);
