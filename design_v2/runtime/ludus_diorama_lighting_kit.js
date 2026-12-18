/**
 * LUDUS-HARNESS v5.1 — Zero-CDN Diorama Lighting, Soft Directional Cast Shadows & Ambient Glaze Kit
 * (`runtime/ludus_diorama_lighting_kit.js`)
 *
 * Distilled from empirical North-Star visual-overlay testing:
 * - Bakes soft blurred directional cast shadow silhouettes (`bakeDirectionalShadow`) aligned to the
 *   scene's `sun_shadow_angle_deg` so sprites never float like ungrounded stickers.
 * - Bakes restrained warm translucent hit-flash silhouettes (`bakeHitFlashSilhouette`) preserving
 *   underlying watercolor/ink contour details (45-56% alpha overlay instead of 100% white cutout).
 */
(function (root, factory) {
  const api = factory();
  if (typeof module === 'object' && module.exports) module.exports = api;
  if (root) root.LudusDioramaLightingKit = api;
})(typeof globalThis !== 'undefined' ? globalThis : (typeof window !== 'undefined' ? window : this), function () {
  'use strict';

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

  function drawDirectionalCastShadow(ctx, shadowImg, anchorX, anchorY, drawW, drawH, opts) {
    if (!ctx || !shadowImg) return;
    const o = opts || {};
    const mode = o.cameraMode || 'isometric'; // Universal projection presets: 'isometric' | 'top_down' | 'side_view'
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

  return {
    bakeTintedSilhouette,
    bakeDirectionalShadow,
    bakeHitFlashSilhouette,
    drawDirectionalCastShadow,
  };
});
