/**
 * LUDUS-HARNESS v4.3 — Troy Sobotka AgX Filmic Tonemapping, Hald-LUT Sampling & Cinematic Hue-Shift
 * Runtime Module (`runtime/agx_tonemap_canvas_webgl.js`)
 *
 * Provides both WebGL2 GLSL ES 3.00 post-process fragment shader source and a lightweight
 * Canvas2D/CPU AgX highlight-rolloff & shadow-tint helper (`window.LudusAgxLookDev`) so
 * single-file HTML5 games achieve filmic color unity without blown-out radialGradient orbs.
 */
(function (root) {
  'use strict';

  const AGX_WEBGL2_FRAGMENT_SHADER = `#version 300 es
precision highp float;

in vec2 v_uv;
out vec4 fragColor;

uniform sampler2D u_sceneTex;
uniform sampler2D u_haldLutTex;
uniform float u_lutStrength;
uniform float u_exposure;
uniform vec3 u_shadowTint;
uniform vec3 u_highlightTint;

// Troy Sobotka AgX inset/outset approximation
const mat3 AGX_INSET = mat3(
  0.842479062253094, 0.0423282422610123, 0.0423756549057051,
  0.0784335999999992, 0.878468636469772, 0.0784336,
  0.0792237451477643, 0.0791661274605434, 0.879142973793104
);

const mat3 AGX_OUTSET = mat3(
  1.19687900512017, -0.0528968517574562, -0.0529716355144438,
  -0.0980208811401368, 1.15190312990417, -0.0980434501171241,
  -0.0990297440797205, -0.0989611768448433, 1.15107367264116
);

vec3 agxDefaultContrastApprox(vec3 x) {
  vec3 x2 = x * x;
  vec3 x4 = x2 * x2;
  return +15.5 * x4 * x2
         - 40.14 * x4 * x
         + 31.96 * x4
         - 6.868 * x2 * x
         + 0.4298 * x2
         + 0.1191 * x
         - 0.00232;
}

vec3 agxTonemap(vec3 linearColor) {
  vec3 val = max(AGX_INSET * (linearColor * max(u_exposure, 0.01)), vec3(1e-6));
  val = clamp((log2(val) + 10.0) / 14.0, 0.0, 1.0);
  val = agxDefaultContrastApprox(val);
  val = clamp(AGX_OUTSET * val, 0.0, 1.0);
  // Soft highlight shoulder cap <= 0.94 to eliminate RGB clipping
  vec3 srgb = pow(val, vec3(1.0 / 2.2));
  return min(srgb, vec3(0.94));
}

vec3 applyCinematicHueShift(vec3 col) {
  float lum = dot(col, vec3(0.2126, 0.7152, 0.0722));
  float shadowMask = pow(clamp((0.45 - lum) / 0.45, 0.0, 1.0), 1.5);
  float highMask = pow(clamp((lum - 0.60) / 0.40, 0.0, 1.0), 1.5);
  return mix(mix(col, u_shadowTint, shadowMask * 0.22), u_highlightTint, highMask * 0.15);
}

void main() {
  vec4 tex = texture(u_sceneTex, v_uv);
  vec3 lin = pow(max(tex.rgb, vec3(0.0)), vec3(2.2));
  vec3 mapped = agxTonemap(lin);
  vec3 shifted = applyCinematicHueShift(mapped);
  fragColor = vec4(mix(mapped, shifted, clamp(u_lutStrength, 0.0, 1.0)), tex.a);
}
`;

  function agxTonemapPixel(r, g, b, exposure = 1.0, shoulderCap = 0.94) {
    const linR = Math.pow(Math.max(0, r / 255), 2.2) * exposure;
    const linG = Math.pow(Math.max(0, g / 255), 2.2) * exposure;
    const linB = Math.pow(Math.max(0, b / 255), 2.2) * exposure;

    const iR = Math.max(1e-6, 0.842479 * linR + 0.078434 * linG + 0.079224 * linB);
    const iG = Math.max(1e-6, 0.042328 * linR + 0.878469 * linG + 0.079166 * linB);
    const iB = Math.max(1e-6, 0.042376 * linR + 0.078434 * linG + 0.879143 * linB);

    const curve = (v) => {
      const x = Math.max(0, Math.min(1, (Math.log2(v) + 10.0) / 14.0));
      const x2 = x * x;
      const x4 = x2 * x2;
      return Math.max(0, Math.min(1, 15.5 * x4 * x2 - 40.14 * x4 * x + 31.96 * x4 - 6.868 * x2 * x + 0.4298 * x2 + 0.1191 * x - 0.00232));
    };

    const cR = curve(iR), cG = curve(iG), cB = curve(iB);
    const oR = Math.max(0, Math.min(1, 1.196879 * cR - 0.098021 * cG - 0.099030 * cB));
    const oG = Math.max(0, Math.min(1, -0.052897 * cR + 1.151903 * cG - 0.098961 * cB));
    const oB = Math.max(0, Math.min(1, -0.052972 * cR - 0.098043 * cG + 1.151074 * cB));

    const cap = (v) => {
      const s = Math.pow(v, 1 / 2.2);
      return s > 0.78 ? 0.78 + (shoulderCap - 0.78) * Math.tanh((s - 0.78) / 0.22) : s;
    };
    return [
      Math.round(cap(oR) * 255),
      Math.round(cap(oG) * 255),
      Math.round(cap(oB) * 255),
    ];
  }

  /**
   * Subtle Canvas2D atmospheric grade pass (safe directional rim & vignette; NEVER washes out silhouettes).
   */
  function applySubtleAtmosphericGrade(ctx, width, height, opts = {}) {
    const shadowRgba = opts.shadowRgba || 'rgba(14, 22, 38, 0.28)';
    const rimRgba = opts.rimRgba || 'rgba(244, 196, 128, 0.07)';
    ctx.save();
    // Subtle corner vignette framing without whitening top band
    const vig = ctx.createRadialGradient(width * 0.5, height * 0.52, height * 0.34, width * 0.5, height * 0.52, Math.max(width, height) * 0.78);
    vig.addColorStop(0, 'rgba(0,0,0,0)');
    vig.addColorStop(1, shadowRgba);
    ctx.fillStyle = vig;
    ctx.fillRect(0, 0, width, height);
    // Restrained directional warm key-light haze (never > 0.08 alpha)
    ctx.globalCompositeOperation = 'screen';
    const dir = ctx.createLinearGradient(0, 0, width * 0.65, height * 0.65);
    dir.addColorStop(0, rimRgba);
    dir.addColorStop(1, 'rgba(0,0,0,0)');
    ctx.fillStyle = dir;
    ctx.fillRect(0, 0, width, height);
    ctx.restore();
  }

  const api = {
    AGX_WEBGL2_FRAGMENT_SHADER,
    agxTonemapPixel,
    applySubtleAtmosphericGrade,
  };

  if (typeof module !== 'undefined' && module.exports) {
    module.exports = api;
  } else {
    root.LudusAgxLookDev = api;
  }
})(typeof globalThis !== 'undefined' ? globalThis : window);
