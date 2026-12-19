/**
 * LUDUS-HARNESS v4.5 — Zero-CDN One-Hand Pointer/Touch & Bulletproof Keyboard Input Kit
 * (`runtime/ludus_one_hand_input.js`)
 *
 * Inspired by OpenGame's `OneHandInput.js` & `game-3c-modules.md`:
 * - Unified PointerEvents + legacy TouchEvent fallback for mobile/WebView compatibility.
 * - Opposing directional key cancellation (left clears right, up clears down) so rapid strafes never snag.
 * - Automatic stuck-key cleanup on `window.blur` and `document.visibilitychange` (preserving `Shift` modifier).
 */
(function (root) {
  'use strict';

  const DEFAULT_KEY_BINDINGS = Object.freeze({
    left: Object.freeze(['ArrowLeft', 'KeyA']),
    right: Object.freeze(['ArrowRight', 'KeyD']),
    up: Object.freeze(['ArrowUp', 'KeyW']),
    down: Object.freeze(['ArrowDown', 'KeyS']),
    shift: Object.freeze(['ShiftLeft', 'ShiftRight']),
    fire: Object.freeze(['KeyJ', 'KeyZ']),
    skill: Object.freeze(['Space']),
  });

  const DIRS_8 = Object.freeze(['e', 'se', 's', 'sw', 'w', 'nw', 'n', 'ne']);

  /**
   * Swink (Game Feel Ch. 6) Analog Stick Weber-Fechner Logarithmic Response Curve:
   * - Inner radial deadzone (`0.12`) eliminates hardware stick drift.
   * - Outer cap (`0.95`) guarantees effortless 100% max deflection.
   * - Logarithmic mapping `log(1 + k * norm) / log(1 + k)` preserves micro-aim precision while capping `magnitude <= 1.0`.
   */
  function mapAnalogStickWeberFechner(rawX, rawY, opts) {
    const o = opts || {};
    const rx = Number.isFinite(rawX) ? rawX : 0;
    const ry = Number.isFinite(rawY) ? rawY : 0;
    const innerDeadzone = o.innerDeadzone != null ? Math.max(0, Math.min(0.9, o.innerDeadzone)) : 0.12;
    const outerDeadzone = o.outerDeadzone != null ? Math.max(innerDeadzone + 0.01, Math.min(1.0, o.outerDeadzone)) : 0.95;
    const k = o.k != null ? Math.max(0.01, o.k) : 2.4;

    const rawMagnitude = Math.hypot(rx, ry);
    if (rawMagnitude <= innerDeadzone || rawMagnitude === 0) {
      return { x: 0, y: 0, magnitude: 0, rawMagnitude, inDeadzone: true };
    }

    const span = Math.max(1e-6, outerDeadzone - innerDeadzone);
    const norm = Math.max(0, Math.min(1, (rawMagnitude - innerDeadzone) / span));
    const magnitude = Math.min(1.0, Math.log(1 + k * norm) / Math.log(1 + k));
    const ux = rx / rawMagnitude;
    const uy = ry / rawMagnitude;

    return {
      x: ux * magnitude,
      y: uy * magnitude,
      magnitude,
      rawMagnitude,
      inDeadzone: false,
    };
  }

  function wrapAngleDiffRad(a, b) {
    let d = (a - b) % (Math.PI * 2);
    if (d > Math.PI) d -= Math.PI * 2;
    if (d < -Math.PI) d += Math.PI * 2;
    return d;
  }

  /**
   * Cooper (Game Anim Ch. 11) 8-Way Directional Quantizer with Boundary Hysteresis:
   * Maps `angleRad` to `['e', 'se', 's', 'sw', 'w', 'nw', 'n', 'ne']`, holding `prevDir8`
   * whenever the stick stays within `±(22.5 + hysteresisDeg)` of `prevDir8`'s center angle.
   */
  function quantizeDir8WithHysteresis(angleRad, prevDir8, hysteresisDeg) {
    const ang = Number.isFinite(angleRad) ? angleRad : 0;
    const hDeg = hysteresisDeg != null ? Math.max(0, Math.min(22.4, hysteresisDeg)) : 12;
    const prevIdx = typeof prevDir8 === 'string' ? DIRS_8.indexOf(prevDir8) : -1;
    if (prevIdx >= 0) {
      const prevCenter = prevIdx * (Math.PI / 4);
      const holdRadius = (22.5 + hDeg) * (Math.PI / 180);
      if (Math.abs(wrapAngleDiffRad(ang, prevCenter)) <= holdRadius) {
        return prevDir8;
      }
    }
    const norm = ((ang % (Math.PI * 2)) + Math.PI * 2) % (Math.PI * 2);
    const idx = Math.round(norm / (Math.PI / 4)) % 8;
    return DIRS_8[idx];
  }

  function cloneBindings(src) {
    const out = {};
    for (const action of Object.keys(DEFAULT_KEY_BINDINGS)) {
      const list = src && Array.isArray(src[action]) ? src[action] : DEFAULT_KEY_BINDINGS[action];
      out[action] = list.slice();
    }
    return out;
  }

  function createOneHandInput(opts) {
    const cfg = opts || {};
    const target = cfg.target || (typeof window !== 'undefined' ? window : null);
    const getScale = typeof cfg.getScale === 'function' ? cfg.getScale : () => 1.0;
    const onDrag = typeof cfg.onDrag === 'function' ? cfg.onDrag : null;
    const onAction = typeof cfg.onAction === 'function' ? cfg.onAction : null;

    const held = { left: false, right: false, up: false, down: false, shift: false, fire: false };
    let bindings = cloneBindings(DEFAULT_KEY_BINDINGS);
    let dragging = false;
    let lastX = 0;
    let lastY = 0;

    function releaseDirections() {
      held.left = false;
      held.right = false;
      held.up = false;
      held.down = false;
      held.fire = false;
      dragging = false;
    }

    function setKeyBindings(customMap) {
      if (customMap && typeof customMap === 'object') {
        for (const action of Object.keys(DEFAULT_KEY_BINDINGS)) {
          if (Object.prototype.hasOwnProperty.call(customMap, action)) {
            const val = customMap[action];
            if (typeof val === 'string' && val.trim()) {
              bindings[action] = [val.trim()];
            } else if (Array.isArray(val)) {
              const cleaned = [];
              for (const code of val) {
                if (typeof code === 'string' && code.trim() && cleaned.indexOf(code.trim()) === -1) {
                  cleaned.push(code.trim());
                }
              }
              bindings[action] = cleaned;
            }
          }
        }
        held.shift = false;
        releaseDirections();
      }
      return getKeyBindings();
    }

    function getKeyBindings() {
      return cloneBindings(bindings);
    }

    if (cfg.keyBindings && typeof cfg.keyBindings === 'object') {
      setKeyBindings(cfg.keyBindings);
    }

    function matches(action, code) {
      const list = bindings[action];
      return Boolean(list && list.indexOf(code) !== -1);
    }

    function onKeyDown(e) {
      const c = e && e.code;
      if (!c) return;
      if (matches('left', c)) { held.left = true; held.right = false; }
      else if (matches('right', c)) { held.right = true; held.left = false; }
      else if (matches('up', c)) { held.up = true; held.down = false; }
      else if (matches('down', c)) { held.down = true; held.up = false; }
      else if (matches('shift', c)) { held.shift = true; }
      else if (matches('skill', c)) { if (onAction) onAction('skill', e); }
      else if (matches('fire', c)) { held.fire = true; }
    }

    function onKeyUp(e) {
      const c = e && e.code;
      if (!c) return;
      if (matches('left', c)) held.left = false;
      else if (matches('right', c)) held.right = false;
      else if (matches('up', c)) held.up = false;
      else if (matches('down', c)) held.down = false;
      else if (matches('shift', c)) held.shift = false;
      else if (matches('fire', c)) held.fire = false;
    }

    if (typeof window !== 'undefined') {
      window.addEventListener('keydown', onKeyDown);
      window.addEventListener('keyup', onKeyUp);
      window.addEventListener('blur', releaseDirections);
      if (typeof document !== 'undefined') {
        document.addEventListener('visibilitychange', () => {
          if (document.hidden) releaseDirections();
        });
      }
    }

    if (target && typeof target.addEventListener === 'function' && onDrag) {
      if (typeof window !== 'undefined' && window.PointerEvent) {
        target.addEventListener('pointerdown', (e) => {
          dragging = true;
          lastX = e.clientX;
          lastY = e.clientY;
        });
        target.addEventListener('pointermove', (e) => {
          if (!dragging) return;
          const sc = Math.max(0.25, getScale());
          onDrag((e.clientX - lastX) / sc, (e.clientY - lastY) / sc);
          lastX = e.clientX;
          lastY = e.clientY;
        });
        const stop = () => { dragging = false; };
        target.addEventListener('pointerup', stop);
        target.addEventListener('pointercancel', stop);
      } else {
        target.addEventListener('touchstart', (e) => {
          if (!e.touches || !e.touches.length) return;
          dragging = true;
          lastX = e.touches[0].clientX;
          lastY = e.touches[0].clientY;
        }, { passive: true });
        target.addEventListener('touchmove', (e) => {
          if (!dragging || !e.touches || !e.touches.length) return;
          const sc = Math.max(0.25, getScale());
          onDrag((e.touches[0].clientX - lastX) / sc, (e.touches[0].clientY - lastY) / sc);
          lastX = e.touches[0].clientX;
          lastY = e.touches[0].clientY;
        }, { passive: true });
        target.addEventListener('touchend', () => { dragging = false; });
      }
    }

    return {
      getAxis() {
        return {
          moveX: (held.right ? 1 : 0) - (held.left ? 1 : 0),
          moveY: (held.down ? 1 : 0) - (held.up ? 1 : 0),
          slow: held.shift,
          fire: held.fire,
        };
      },
      setKeyBindings,
      getKeyBindings,
      releaseDirections,
      _simulateKeyDown: onKeyDown,
      _simulateKeyUp: onKeyUp,
    };
  }

  const api = {
    DEFAULT_KEY_BINDINGS,
    DIRS_8,
    mapAnalogStickWeberFechner,
    quantizeDir8WithHysteresis,
    createOneHandInput,
  };
  if (typeof module !== 'undefined' && module.exports) {
    module.exports = api;
  } else {
    root.LudusOneHandInput = api;
  }
})(typeof globalThis !== 'undefined' ? globalThis : window);
