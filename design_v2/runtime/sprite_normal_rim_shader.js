/**
 * LUDUS-HARNESS v4.3 — 2D Normal-Mapped Rim Light & Ground Contact AO Runtime Template
 * (`runtime/sprite_normal_rim_shader.js`)
 *
 * Aligns sprite directional diffuse + Fresnel Rim Light to `ART_BIBLE.json.key_light_direction_deg`
 * and renders dark grounded Contact AO beneath feet/wheels (strictly forbidding glowing white discs).
 */
(function (root) {
  'use strict';

  const SPRITE_RIM_WEBGL2_FRAGMENT_SHADER = `#version 300 es
precision highp float;

in vec2 v_uv;
out vec4 fragColor;

uniform sampler2D u_albedoTex;
uniform sampler2D u_normalTex;
uniform float u_keyLightDeg;
uniform vec3 u_keyLightColor;
uniform vec3 u_ambientShadowColor;
uniform vec3 u_groundBounceColor;
uniform float u_coreShadowStrength;
uniform vec3 u_sssColor;
uniform float u_sssIntensity;
uniform vec3 u_rimColor;
uniform float u_rimIntensity;

void main() {
  vec4 albedo = texture(u_albedoTex, v_uv);
  if (albedo.a < 0.04) discard;

  vec3 n = normalize(texture(u_normalTex, v_uv).rgb * 2.0 - 1.0);
  float rad = radians(u_keyLightDeg);
  vec3 lightDir = normalize(vec3(cos(rad), -sin(rad), 0.65));

  // Gurney 3-System Form Principle: Key Light + Cool Sky Fill (upfacing) + Warm Ground Bounce (downfacing)
  float rawNdl = dot(n, lightDir);
  float keyMask = smoothstep(-0.08, 0.28, rawNdl);
  float upFactor = clamp(n.y * 0.5 + 0.5, 0.0, 1.0);
  vec3 shadowFill = mix(u_groundBounceColor, u_ambientShadowColor, upFactor);

  // Core Shadow band preserved just past terminator where Key & Bounce do not overlap
  float coreBand = exp(-pow((rawNdl + 0.16) / 0.16, 2.0));
  shadowFill *= (1.0 - clamp(u_coreShadowStrength, 0.0, 0.55) * coreBand);

  // Subtle subsurface scattering / transmitted chroma glow strictly at the terminator
  float sssBand = exp(-pow(rawNdl / 0.22, 2.0)) * clamp(u_sssIntensity, 0.0, 0.6);

  vec3 lit = albedo.rgb * mix(shadowFill, u_keyLightColor, keyMask) + u_sssColor * sssBand;

  // Fresnel grazing rim highlight scaled by bevel area (never uniform 1px sticker border)
  float fresnel = pow(1.0 - clamp(n.z, 0.0, 1.0), 2.2);
  float rimMask = fresnel * smoothstep(0.05, 0.75, dot(n.xy, lightDir.xy));
  lit += u_rimColor * rimMask * clamp(u_rimIntensity, 0.0, 0.85);

  fragColor = vec4(min(lit, vec3(0.95)), albedo.a);
}
`;

  /**
   * Draw dark grounded Contact AO shadow ellipse directly under entity feet (Canvas2D).
   * Prevents floating paper-cutout feel and replaces any anti-pattern white underfoot disc.
   */
  function drawContactAOShadow(ctx, footCenterX, footY, widthPx, altitudePx = 0) {
    const atten = Math.max(0.18, 1.0 - Math.max(0, altitudePx) / 140.0);
    const rx = Math.max(6, widthPx * 0.46 * (0.7 + 0.3 * atten));
    const ry = Math.max(2.5, rx * 0.24);
    ctx.save();
    const grad = ctx.createRadialGradient(footCenterX, footY, rx * 0.1, footCenterX, footY, rx);
    grad.addColorStop(0, `rgba(6, 9, 16, ${(0.68 * atten).toFixed(3)})`);
    grad.addColorStop(0.65, `rgba(8, 12, 22, ${(0.34 * atten).toFixed(3)})`);
    grad.addColorStop(1, 'rgba(8, 12, 22, 0.0)');
    ctx.fillStyle = grad;
    ctx.beginPath();
    ctx.ellipse(footCenterX, footY, rx, ry, 0, 0, Math.PI * 2);
    ctx.fill();
    ctx.restore();
  }

  /**
   * Offscreen Canvas2D directional rim-light pre-baker using a normal map canvas/image.
   */
  function compositeDirectionalRimCanvas2D(albedoImg, normalImg, opts = {}) {
    const w = albedoImg.width || 64;
    const h = albedoImg.height || 64;
    const keyDeg = typeof opts.keyLightDirectionDeg === 'number' ? opts.keyLightDirectionDeg : 42;
    const rimRgb = opts.rimRgb || [255, 220, 175];
    const rimStrength = typeof opts.rimStrength === 'number' ? opts.rimStrength : 0.42;

    const c = document.createElement('canvas');
    c.width = w;
    c.height = h;
    const ctx = c.getContext('2d', { willReadFrequently: true });
    ctx.drawImage(albedoImg, 0, 0, w, h);
    if (!normalImg) return c;

    const nC = document.createElement('canvas');
    nC.width = w;
    nC.height = h;
    const nCtx = nC.getContext('2d', { willReadFrequently: true });
    nCtx.drawImage(normalImg, 0, 0, w, h);

    const imgData = ctx.getImageData(0, 0, w, h);
    const nData = nCtx.getImageData(0, 0, w, h).data;
    const px = imgData.data;

    const rad = (keyDeg * Math.PI) / 180;
    const lx = Math.cos(rad);
    const ly = -Math.sin(rad);
    const lz = 0.65;
    const lLen = Math.hypot(lx, ly, lz);
    const ux = lx / lLen, uy = ly / lLen, uz = lz / lLen;

    for (let i = 0; i < px.length; i += 4) {
      if (px[i + 3] < 16) continue;
      const nx = (nData[i] / 255) * 2 - 1;
      const ny = (nData[i + 1] / 255) * 2 - 1;
      const nz = (nData[i + 2] / 255) * 2 - 1;
      const ndl = Math.max(0, nx * ux + ny * uy + nz * uz);
      const wrap = 0.68 + 0.32 * ndl;
      const fresnel = Math.pow(1 - Math.max(0, Math.min(1, nz)), 2.0);
      const rim = fresnel * Math.max(0, nx * ux + ny * uy) * rimStrength;
      px[i] = Math.min(242, Math.round(px[i] * wrap + rimRgb[0] * rim));
      px[i + 1] = Math.min(242, Math.round(px[i + 1] * wrap + rimRgb[1] * rim));
      px[i + 2] = Math.min(242, Math.round(px[i + 2] * wrap + rimRgb[2] * rim));
    }
    ctx.putImageData(imgData, 0, 0);
    return c;
  }

  const api = {
    SPRITE_RIM_WEBGL2_FRAGMENT_SHADER,
    drawContactAOShadow,
    compositeDirectionalRimCanvas2D,
  };

  if (typeof module !== 'undefined' && module.exports) {
    module.exports = api;
  } else {
    root.LudusSpriteRimLighting = api;
  }
})(typeof globalThis !== 'undefined' ? globalThis : window);
