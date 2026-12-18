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

  function createOneHandInput(opts) {
    const cfg = opts || {};
    const target = cfg.target || (typeof window !== 'undefined' ? window : null);
    const getScale = typeof cfg.getScale === 'function' ? cfg.getScale : () => 1.0;
    const onDrag = typeof cfg.onDrag === 'function' ? cfg.onDrag : null;
    const onAction = typeof cfg.onAction === 'function' ? cfg.onAction : null;

    const held = { left: false, right: false, up: false, down: false, shift: false, fire: false };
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

    function onKeyDown(e) {
      const c = e.code;
      if (c === 'ArrowLeft' || c === 'KeyA') { held.left = true; held.right = false; }
      else if (c === 'ArrowRight' || c === 'KeyD') { held.right = true; held.left = false; }
      else if (c === 'ArrowUp' || c === 'KeyW') { held.up = true; held.down = false; }
      else if (c === 'ArrowDown' || c === 'KeyS') { held.down = true; held.up = false; }
      else if (c === 'ShiftLeft' || c === 'ShiftRight') { held.shift = true; }
      else if (c === 'Space') { if (onAction) onAction('skill', e); }
      else if (c === 'KeyJ' || c === 'KeyZ') { held.fire = true; }
    }

    function onKeyUp(e) {
      const c = e.code;
      if (c === 'ArrowLeft' || c === 'KeyA') held.left = false;
      else if (c === 'ArrowRight' || c === 'KeyD') held.right = false;
      else if (c === 'ArrowUp' || c === 'KeyW') held.up = false;
      else if (c === 'ArrowDown' || c === 'KeyS') held.down = false;
      else if (c === 'ShiftLeft' || c === 'ShiftRight') held.shift = false;
      else if (c === 'KeyJ' || c === 'KeyZ') held.fire = false;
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
      releaseDirections,
      _simulateKeyDown: onKeyDown,
      _simulateKeyUp: onKeyUp,
    };
  }

  const api = { createOneHandInput };
  if (typeof module !== 'undefined' && module.exports) {
    module.exports = api;
  } else {
    root.LudusOneHandInput = api;
  }
})(typeof globalThis !== 'undefined' ? globalThis : window);
