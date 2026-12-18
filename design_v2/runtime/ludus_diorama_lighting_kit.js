/**
 * LUDUS-HARNESS v6.0 — Zero-CDN Diorama Lighting, Contact Occlusion + Penumbra Cast Shadows,
 * 3-System Shadow Palette & Aerial Perspective Kit (`runtime/ludus_diorama_lighting_kit.js`)
 *
 * Distilled from James Gurney (*Color and Light*) & empirical North-Star visual testing:
 * - Contact Occlusion + Distance-Widening Penumbra Cast Shadows (`bakePenumbraShadowPair`,
 *   `drawGroundedShadowWithPenumbra`): tight dark contact anchor at feet + progressively softer
 *   far cast shadow (`sigma(d) = sigma0 + d * tan(theta/2)`), NEVER pure `#000000` black!
 * - 3-System Lighting Derivation (`computeShadowPaletteFromKey`): Key + Cool Sky Fill + Warm Ground Bounce.
 * - Aerial & Reverse-Aerial Atmospheric Perspective (`applyAtmosphericDepthColor`, `drawDualGradientSky`).
 */
(function (root, factory) {
  const api = factory();
  if (typeof module === 'object' && module.exports) module.exports = api;
  if (root) root.LudusDioramaLightingKit = api;
})(typeof globalThis !== 'undefined' ? globalThis : (typeof window !== 'undefined' ? window : this), function () {
  'use strict';

  function parseHexRgb(hex) {
    const h = String(hex || '#273a42').replace('#', '').trim();
    const full = h.length === 3 ? h.split('').map(c => c + c).join('') : h.padEnd(6, '0');
    return [
      parseInt(full.slice(0, 2), 16) || 0,
      parseInt(full.slice(2, 4), 16) || 0,
      parseInt(full.slice(4, 6), 16) || 0,
    ];
  }

  function rgbToHex(r, g, b) {
    const c = v => Math.max(0, Math.min(255, Math.round(v))).toString(16).padStart(2, '0');
    return `#${c(r)}${c(g)}${c(b)}`;
  }

  function bakeTintedSilhouette(img, fillStyle, blurPx) {
    if (typeof document === 'undefined' || !img) return null;
    try {
      const c = document.createElement('canvas');
      const pad = blurPx ? Math.ceil(blurPx * 2) : 0;
      c.width = (img.naturalWidth || img.width || 64) + pad * 2;
      c.height = (img.naturalHeight || img.height || 64) + pad * 2;
      const g = c.getContext('2d');
      if (!g) return null;
      if (blurPx && 'filter' in g) g.filter = `blur(${blurPx}px)`;
      g.drawImage(img, pad, pad);
      g.filter = 'none';
      g.globalCompositeOperation = 'source-in';
      g.fillStyle = fillStyle;
      g.fillRect(0, 0, c.width, c.height);
      return c;
    } catch (_) {
      return null;
    }
  }

  function bakeDirectionalShadow(img, shadowTint, blurPx) {
    return bakeTintedSilhouette(img, shadowTint || '#273a42', blurPx === undefined ? 4 : blurPx);
  }

  function bakeHitFlashSilhouette(img, flashTint) {
    return bakeTintedSilhouette(img, flashTint || '#fff8e6', 0);
  }

  /**
   * Gurney Penumbra Law (p. 50): bake near-sharp contact shadow + far-soft penumbra shadow pair.
   */
  function bakePenumbraShadowPair(img, shadowTint, nearBlurPx, farBlurPx) {
    const tint = shadowTint || '#263448';
    return {
      near: bakeTintedSilhouette(img, tint, nearBlurPx != null ? nearBlurPx : 1.5),
      far: bakeTintedSilhouette(img, tint, farBlurPx != null ? farBlurPx : 6.5),
      tint,
    };
  }

  function drawDirectionalCastShadow(ctx, shadowImg, anchorX, anchorY, drawW, drawH, opts) {
    if (!ctx || !shadowImg) return;
    const o = opts || {};
    const mode = o.cameraMode || 'isometric'; // Universal presets: 'isometric' | 'top_down' | 'side_view'
    const angleDeg = typeof o.sunShadowAngleDeg === 'number' ? o.sunShadowAngleDeg : 135;
    const rad = (angleDeg * Math.PI) / 180;
    const defaultSkewX = mode === 'side_view' ? Math.cos(rad) * -0.45 : Math.cos(rad) * -0.88;
    const defaultSkewY = mode === 'side_view' ? 0.0 : (mode === 'top_down' ? 0.04 : 0.12);
    const defaultScaleY = mode === 'side_view' ? -0.24 : (mode === 'top_down' ? 0.42 : 0.36);

    const skewX = typeof o.skewX === 'number' ? o.skewX : defaultSkewX;
    const skewY = typeof o.skewY === 'number' ? o.skewY : defaultSkewY;
    const scaleY = typeof o.scaleY === 'number' ? o.scaleY : defaultScaleY;
    const flipX = typeof o.flipX === 'number' ? o.flipX : 1.0;
    const opacity = typeof o.opacity === 'number' ? o.opacity : 0.32;
    const yOffset = mode === 'side_view' && scaleY < 0 ? -drawH * 0.96 : -drawH * 0.92;

    ctx.save();
    ctx.translate(anchorX, anchorY);
    ctx.transform(flipX, skewY, skewX, scaleY, 0, 0);
    ctx.globalAlpha = opacity;
    ctx.drawImage(shadowImg, -drawW * 0.48, yOffset, drawW, drawH);
    ctx.restore();
  }

  /**
   * Combined Contact Occlusion + Stratified Penumbra Cast Shadow (Gurney Ch. 3 pp. 50, 54).
   */
  function drawGroundedShadowWithPenumbra(ctx, shadowPair, anchorX, anchorY, drawW, drawH, opts) {
    if (!ctx) return;
    const o = opts || {};
    const altitude = Math.max(0, o.altitudePx || 0);
    const atten = Math.max(0.16, 1.0 - altitude / 140);
    const tint = (shadowPair && shadowPair.tint) || o.shadowTint || '#243146';
    const [sr, sg, sb] = parseHexRgb(tint);

    // 1. Tight chromatic contact occlusion directly at feet/base (never pure black)
    ctx.save();
    const rx = Math.max(8, drawW * 0.34 * (0.72 + 0.28 * atten));
    const ry = Math.max(3, rx * 0.22);
    const grad = ctx.createRadialGradient(anchorX, anchorY, rx * 0.08, anchorX, anchorY, rx);
    grad.addColorStop(0, `rgba(${sr},${sg},${sb},${(0.56 * atten).toFixed(3)})`);
    grad.addColorStop(0.65, `rgba(${sr},${sg},${sb},${(0.24 * atten).toFixed(3)})`);
    grad.addColorStop(1, `rgba(${sr},${sg},${sb},0)`);
    ctx.fillStyle = grad;
    ctx.beginPath();
    ctx.ellipse(anchorX, anchorY, rx, ry, 0, 0, Math.PI * 2);
    ctx.fill();
    ctx.restore();

    if (!shadowPair) return;
    // 2. Near-sharp base shadow + far-soft penumbra shadow
    const baseOpacity = (typeof o.opacity === 'number' ? o.opacity : 0.34) * atten;
    if (shadowPair.near) {
      drawDirectionalCastShadow(ctx, shadowPair.near, anchorX, anchorY, drawW * 0.94, drawH * 0.72, Object.assign({}, o, {
        opacity: baseOpacity * 0.72,
      }));
    }
    if (shadowPair.far) {
      drawDirectionalCastShadow(ctx, shadowPair.far, anchorX, anchorY, drawW * 1.04, drawH * 1.02, Object.assign({}, o, {
        opacity: baseOpacity * 0.45,
      }));
    }
  }

  /**
   * Derive a cohesive non-black 3-system shadow palette from Key, Sky Fill & Ground Bounce (Gurney pp. 28, 67).
   */
  function computeShadowPaletteFromKey(keyHex, skyHex, bounceHex) {
    const k = parseHexRgb(keyHex || '#FFF1D6');
    const s = parseHexRgb(skyHex || '#5D7CA6');
    const b = parseHexRgb(bounceHex || '#B59B78');
    // Chromatic cast shadow leans toward darkened sky fill, never pure #000000
    const castTint = rgbToHex(Math.max(16, s[0] * 0.38), Math.max(18, s[1] * 0.40), Math.max(26, s[2] * 0.48));
    const coreShadow = rgbToHex(Math.max(14, (s[0] * 0.25 + b[0] * 0.12)), Math.max(16, (s[1] * 0.25 + b[1] * 0.12)), Math.max(24, (s[2] * 0.34 + b[2] * 0.10)));
    return {
      keyHex: rgbToHex(k[0], k[1], k[2]),
      skyFillHex: rgbToHex(s[0], s[1], s[2]),
      groundBounceHex: rgbToHex(b[0], b[1], b[2]),
      castShadowHex: castTint,
      coreShadowHex: coreShadow,
    };
  }

  /**
   * Aerial, Reverse-Aerial & Underwater Depth Color Transform (Gurney Ch. 10 pp. 176-178, 204).
   */
  function applyAtmosphericDepthColor(rgb, depth01, opts) {
    const o = opts || {};
    const z = Math.max(0, Math.min(1, depth01 || 0));
    const density = o.density != null ? o.density : 1.35;
    const mode = o.mode || 'aerial'; // 'aerial' | 'reverse_aerial' | 'underwater'
    const haze = o.hazeRgb || (mode === 'reverse_aerial' ? [242, 184, 118] : (mode === 'underwater' ? [24, 96, 134] : [142, 172, 206]));
    const lift = 1 - Math.exp(-density * z);

    if (mode === 'underwater') {
      // Red absorbed first, then green, leaving cyan-blue
      const r = rgb[0] * Math.exp(-2.8 * z) + haze[0] * lift * 0.65;
      const g = rgb[1] * Math.exp(-1.1 * z) + haze[1] * lift * 0.72;
      const b = rgb[2] * Math.exp(-0.45 * z) + haze[2] * lift * 0.80;
      return [Math.min(255, Math.round(r)), Math.min(255, Math.round(g)), Math.min(255, Math.round(b))];
    }

    const luma = (0.2126 * rgb[0] + 0.7152 * rgb[1] + 0.0722 * rgb[2]) / 255;
    // Gurney p.176: Darks lift fastest toward haze; bright sunlit whites warm slightly instead of cooling!
    const darkBias = mode === 'aerial' ? (1 - luma * 0.45) : (0.65 + 0.35 * z);
    const blend = Math.max(0, Math.min(0.92, lift * darkBias));
    let r = rgb[0] + (haze[0] - rgb[0]) * blend;
    let g = rgb[1] + (haze[1] - rgb[1]) * blend;
    let b = rgb[2] + (haze[2] - rgb[2]) * blend;
    if (mode === 'aerial' && luma > 0.82) {
      // Rayleigh transmission warming for distant bright highlights/clouds
      r = Math.min(255, r + 14 * lift);
      b = Math.max(0, b - 12 * lift);
    }
    return [Math.round(r), Math.round(g), Math.round(b)];
  }

  /**
   * Dual-Gradient Sky Renderer: Horizon Glow + Solar Glare (Gurney Ch. 10 pp. 174-175).
   */
  function drawDualGradientSky(ctx, width, height, opts) {
    if (!ctx) return;
    const o = opts || {};
    const zenith = o.zenithColor || '#26436e';
    const horizon = o.horizonColor || '#b9d4e3';
    const glare = o.solarGlareColor || 'rgba(255, 240, 200, 0.42)';
    const sunX = o.sunX != null ? o.sunX : width * 0.25;
    const sunY = o.sunY != null ? o.sunY : height * 0.32;

    ctx.save();
    const vGrad = ctx.createLinearGradient(0, 0, 0, height);
    vGrad.addColorStop(0, zenith);
    vGrad.addColorStop(1, horizon);
    ctx.fillStyle = vGrad;
    ctx.fillRect(0, 0, width, height);

    const sGrad = ctx.createRadialGradient(sunX, sunY, 8, sunX, sunY, Math.max(width, height) * 0.72);
    sGrad.addColorStop(0, glare);
    sGrad.addColorStop(1, 'rgba(255, 240, 200, 0)');
    ctx.fillStyle = sGrad;
    ctx.fillRect(0, 0, width, height);
    ctx.restore();
  }

  /**
   * Framed Ink + Gurney Chiaroscuro Perimeter Framing & Focal Pool:
   * Deepens outer perimeter corners chromatically (NEVER pure #000000 black!) while preserving a
   * bright clear focal playfield so Notan 3-mass contrast and FCCR stay crisp across any backdrop.
   */
  function drawChiaroscuroFraming(ctx, width, height, opts) {
    if (!ctx) return;
    const o = opts || {};
    const shadowHex = o.shadowTint || '#182136';
    const [sr, sg, sb] = parseHexRgb(shadowHex);
    const strength = o.strength != null ? o.strength : 0.56;
    const focusX = o.focusX != null ? o.focusX : width * 0.5;
    const focusY = o.focusY != null ? o.focusY : height * 0.58;
    const topBand = o.topBandStrength != null ? o.topBandStrength : 0.34;
    const bottomBand = o.bottomBandStrength != null ? o.bottomBandStrength : 0.36;

    ctx.save();
    // 1. Chromatic radial framing vignette keeping center focal zone crisp
    const grad = ctx.createRadialGradient(focusX, focusY, Math.min(width, height) * 0.26, width * 0.5, height * 0.5, Math.max(width, height) * 0.72);
    grad.addColorStop(0, `rgba(${sr},${sg},${sb},0)`);
    grad.addColorStop(0.60, `rgba(${sr},${sg},${sb},${(strength * 0.38).toFixed(3)})`);
    grad.addColorStop(1, `rgba(${sr},${sg},${sb},${strength.toFixed(3)})`);
    ctx.fillStyle = grad;
    ctx.fillRect(0, 0, width, height);

    // 2. Framed Ink top atmospheric mass & bottom grounding shadow band (sculpts 2-3 clear Notan value masses!)
    if (topBand > 0) {
      const tg = ctx.createLinearGradient(0, 0, 0, height * 0.42);
      tg.addColorStop(0, `rgba(${sr},${sg},${sb},${topBand.toFixed(3)})`);
      tg.addColorStop(1, `rgba(${sr},${sg},${sb},0)`);
      ctx.fillStyle = tg;
      ctx.fillRect(0, 0, width, height * 0.42);
    }
    if (bottomBand > 0) {
      const bg = ctx.createLinearGradient(0, height * 0.78, 0, height);
      bg.addColorStop(0, `rgba(${sr},${sg},${sb},0)`);
      bg.addColorStop(1, `rgba(${sr},${sg},${sb},${bottomBand.toFixed(3)})`);
      ctx.fillStyle = bg;
      ctx.fillRect(0, height * 0.78, width, height * 0.22);
    }
    ctx.restore();
  }

  return {
    bakeTintedSilhouette,
    bakeDirectionalShadow,
    bakeHitFlashSilhouette,
    bakePenumbraShadowPair,
    drawDirectionalCastShadow,
    drawGroundedShadowWithPenumbra,
    computeShadowPaletteFromKey,
    applyAtmosphericDepthColor,
    drawDualGradientSky,
    drawChiaroscuroFraming,
  };
});
