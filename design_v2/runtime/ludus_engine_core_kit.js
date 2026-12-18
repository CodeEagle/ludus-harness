/**
 * LUDUS-HARNESS v6.0 — Zero-CDN Real-Time Engine Core Patterns Kit
 * (`runtime/ludus_engine_core_kit.js` — ZERO external dependencies!)
 *
 * Directly translates Robert Nystrom (*Game Programming Patterns*):
 * 1. `createFixedStepLoop`: Fixed-timestep accumulator + `dt <= 0.1s` anti-spiral clamp + `maxSubSteps`
 *    bailout + render interpolation `alpha` + dual-clock VFX hook.
 * 2. `createObjectPool`: Zero-GC dense swap-pop preallocated pool with `drop`/`evictOldest` overflow.
 * 3. `createSpatialGrid`: Flat `Int32Array` uniform broadphase grid with 4-of-8 half-neighbor pair dedup.
 * 4. `createStateStack`: Pushdown Automaton / HFSM eliminating boolean-flag spaghetti.
 * 5. `createEventQueue`: Fixed-capacity ring buffer with same-frame coalescing & anti-cycle cap.
 * 6. `createCommandBuffer`: Reified Command pattern with remappable bindings, input buffering,
 *    coyote windows, and deterministic replay recording/playback.
 * 7. `createTypeRegistry`: Copy-down single-inheritance data-driven Flyweight/Type Object registry.
 */
(function (root) {
  'use strict';

  function createFixedStepLoop(opts) {
    const cfg = Object.assign({
      fixedDt: 1 / 60,
      maxFrameDt: 0.1,
      maxSubSteps: 5,
      onFixedStep: null,
      onVfxStep: null,
      onRender: null,
    }, opts || {});

    let prevMs = null;
    let lag = 0;
    let totalSteps = 0;
    let droppedMs = 0;

    return {
      tick(nowMs) {
        if (prevMs === null) {
          prevMs = nowMs;
          if (cfg.onRender) cfg.onRender(0, 0);
          return { steps: 0, alpha: 0, frameDt: 0 };
        }
        const rawDt = Math.max(0, (nowMs - prevMs) / 1000);
        prevMs = nowMs;
        const frameDt = Math.min(cfg.maxFrameDt, rawDt);
        if (rawDt > cfg.maxFrameDt) droppedMs += (rawDt - cfg.maxFrameDt) * 1000;
        lag += frameDt;

        let steps = 0;
        while (lag >= cfg.fixedDt && steps < cfg.maxSubSteps) {
          if (cfg.onFixedStep) cfg.onFixedStep(cfg.fixedDt, totalSteps);
          lag -= cfg.fixedDt;
          totalSteps += 1;
          steps += 1;
        }
        if (steps === cfg.maxSubSteps && lag >= cfg.fixedDt) {
          droppedMs += lag * 1000;
          lag = 0;
        }
        if (cfg.onVfxStep) cfg.onVfxStep(frameDt);
        const alpha = lag / cfg.fixedDt;
        if (cfg.onRender) cfg.onRender(alpha, frameDt);
        return { steps, alpha, frameDt };
      },
      stepOnce(dt) {
        const d = dt != null ? dt : cfg.fixedDt;
        if (cfg.onFixedStep) cfg.onFixedStep(d, totalSteps);
        if (cfg.onVfxStep) cfg.onVfxStep(d);
        totalSteps += 1;
      },
      reset() {
        prevMs = null;
        lag = 0;
        totalSteps = 0;
        droppedMs = 0;
      },
      getStats() {
        return { totalSteps, alpha: lag / cfg.fixedDt, droppedMs };
      },
    };
  }

  function createObjectPool(capacity, factoryFn, resetFn, opts) {
    const cap = Math.max(1, capacity | 0);
    const overflow = (opts && opts.overflow) || 'drop'; // 'drop' | 'evictOldest'
    const items = new Array(cap);
    for (let i = 0; i < cap; i++) items[i] = factoryFn(i);
    let active = 0;

    return {
      acquire(initFn) {
        let slot;
        if (active < cap) {
          slot = items[active++];
        } else if (overflow === 'evictOldest') {
          slot = items[0];
          if (resetFn) resetFn(slot);
          // Shift oldest to active end via single swap with last? Rotate slot 0 to end to preserve oldest-first eviction
          for (let i = 0; i < cap - 1; i++) items[i] = items[i + 1];
          items[cap - 1] = slot;
        } else {
          return null;
        }
        if (initFn) initFn(slot);
        return slot;
      },
      releaseAt(idx) {
        if (idx < 0 || idx >= active) return false;
        const dead = items[idx];
        if (resetFn) resetFn(dead);
        active -= 1;
        if (idx < active) {
          items[idx] = items[active];
          items[active] = dead;
        }
        return true;
      },
      forEachActive(fn) {
        for (let i = active - 1; i >= 0; i--) {
          const keep = fn(items[i], i);
          if (keep === false) this.releaseAt(i);
        }
      },
      clear() {
        for (let i = 0; i < active; i++) {
          if (resetFn) resetFn(items[i]);
        }
        active = 0;
      },
      activeCount() { return active; },
      capacity() { return cap; },
      getAt(i) { return i >= 0 && i < active ? items[i] : null; },
    };
  }

  function createSpatialGrid(opts) {
    const cfg = Object.assign({
      width: 1280,
      height: 720,
      cellSize: 64,
      maxEntities: 1024,
    }, opts || {});

    const cellSize = Math.max(8, cfg.cellSize);
    const cols = Math.max(1, Math.ceil(cfg.width / cellSize));
    const rows = Math.max(1, Math.ceil(cfg.height / cellSize));
    const numCells = cols * rows;
    const maxN = Math.max(16, cfg.maxEntities | 0);

    const heads = new Int32Array(numCells);
    const next = new Int32Array(maxN);
    const ids = new Int32Array(maxN);
    const xs = new Float32Array(maxN);
    const ys = new Float32Array(maxN);
    let count = 0;
    heads.fill(-1);

    function cellIndex(x, y) {
      const cx = Math.max(0, Math.min(cols - 1, Math.floor(x / cellSize)));
      const cy = Math.max(0, Math.min(rows - 1, Math.floor(y / cellSize)));
      return cy * cols + cx;
    }

    return {
      clear() {
        heads.fill(-1);
        count = 0;
      },
      insert(id, x, y) {
        if (count >= maxN) return false;
        const ci = cellIndex(x, y);
        const slot = count++;
        ids[slot] = id;
        xs[slot] = x;
        ys[slot] = y;
        next[slot] = heads[ci];
        heads[ci] = slot;
        return true;
      },
      queryRadius(x, y, radius, outIds) {
        const out = outIds || [];
        out.length = 0;
        const r = Math.max(0, radius);
        const r2 = r * r;
        const minC = Math.max(0, Math.floor((x - r) / cellSize));
        const maxC = Math.min(cols - 1, Math.floor((x + r) / cellSize));
        const minR = Math.max(0, Math.floor((y - r) / cellSize));
        const maxR = Math.min(rows - 1, Math.floor((y + r) / cellSize));
        for (let cy = minR; cy <= maxR; cy++) {
          const rowOff = cy * cols;
          for (let cx = minC; cx <= maxC; cx++) {
            let slot = heads[rowOff + cx];
            while (slot !== -1) {
              const dx = xs[slot] - x;
              const dy = ys[slot] - y;
              if (dx * dx + dy * dy <= r2) out.push(ids[slot]);
              slot = next[slot];
            }
          }
        }
        return out;
      },
      // Nystrom Ch.20 4-of-8 half-neighbor pair deduplication: visits every close pair exactly once!
      forEachPair(maxDist, cb) {
        const r2 = maxDist * maxDist;
        const halfOffsets = [[1, 0], [-1, 1], [0, 1], [1, 1]];
        for (let cy = 0; cy < rows; cy++) {
          for (let cx = 0; cx < cols; cx++) {
            let a = heads[cy * cols + cx];
            while (a !== -1) {
              // Same cell (only subsequent slots to avoid duplicates)
              let b = next[a];
              while (b !== -1) {
                const dx = xs[a] - xs[b], dy = ys[a] - ys[b];
                if (dx * dx + dy * dy <= r2) cb(ids[a], ids[b], Math.hypot(dx, dy));
                b = next[b];
              }
              // 4 forward neighbor cells
              for (let k = 0; k < 4; k++) {
                const nx = cx + halfOffsets[k][0];
                const ny = cy + halfOffsets[k][1];
                if (nx < 0 || nx >= cols || ny < 0 || ny >= rows) continue;
                let nb = heads[ny * cols + nx];
                while (nb !== -1) {
                  const dx = xs[a] - xs[nb], dy = ys[a] - ys[nb];
                  if (dx * dx + dy * dy <= r2) cb(ids[a], ids[nb], Math.hypot(dx, dy));
                  nb = next[nb];
                }
              }
              a = next[a];
            }
          }
        }
      },
      count() { return count; },
    };
  }

  function createStateStack(statesMap, initialKey) {
    const map = statesMap || {};
    const stack = [];

    function push(key, data) {
      const st = map[key];
      if (!st) throw new Error(`Unknown state: ${key}`);
      const top = stack[stack.length - 1];
      if (top && top.state.onPause) top.state.onPause(top.data);
      const entry = { key, state: st, data: data || {} };
      stack.push(entry);
      if (st.onEnter) st.onEnter(entry.data);
      return key;
    }

    function pop() {
      if (!stack.length) return null;
      const dead = stack.pop();
      if (dead.state.onExit) dead.state.onExit(dead.data);
      const top = stack[stack.length - 1];
      if (top && top.state.onResume) top.state.onResume(top.data);
      return dead.key;
    }

    function replace(key, data) {
      if (stack.length) {
        const dead = stack.pop();
        if (dead.state.onExit) dead.state.onExit(dead.data);
      }
      return push(key, data);
    }

    if (initialKey) push(initialKey);

    return {
      push,
      pop,
      replace,
      current() { return stack.length ? stack[stack.length - 1].key : null; },
      depth() { return stack.length; },
      update(dt, ctx) {
        const top = stack[stack.length - 1];
        if (top && top.state.update) return top.state.update(dt, ctx, top.data);
      },
      handle(cmd, ctx) {
        const top = stack[stack.length - 1];
        if (top && top.state.handle) return top.state.handle(cmd, ctx, top.data);
      },
    };
  }

  function createEventQueue(opts) {
    const cap = Math.max(8, (opts && opts.capacity) || 64);
    const maxDrain = Math.max(1, (opts && opts.maxDrainPerTick) || cap);
    const ring = new Array(cap);
    let head = 0;
    let tail = 0;
    let count = 0;
    let dropped = 0;

    return {
      enqueue(type, payload, coalesceFn) {
        if (coalesceFn && count > 0) {
          for (let i = 0; i < count; i++) {
            const idx = (head + i) % cap;
            if (ring[idx].type === type) {
              const merged = coalesceFn(ring[idx].payload, payload);
              if (merged !== undefined) {
                ring[idx].payload = merged;
                return true;
              }
            }
          }
        }
        if (count >= cap) {
          dropped += 1;
          return false;
        }
        ring[tail] = { type, payload };
        tail = (tail + 1) % cap;
        count += 1;
        return true;
      },
      drain(onEvent) {
        let processed = 0;
        while (count > 0 && processed < maxDrain) {
          const ev = ring[head];
          ring[head] = null;
          head = (head + 1) % cap;
          count -= 1;
          processed += 1;
          if (onEvent) onEvent(ev);
        }
        return processed;
      },
      size() { return count; },
      droppedCount() { return dropped; },
      clear() { head = tail = count = 0; },
    };
  }

  function createCommandBuffer(opts) {
    const cfg = Object.assign({
      bufferFrames: 8,
      coyoteFrames: 6,
      bindings: {}, // { actionName: ['KeyJ', 'Space'] }
    }, opts || {});

    const bindings = Object.assign({}, cfg.bindings);
    const buffered = new Map(); // action -> remaining frames
    const held = new Set();
    let coyoteLeft = 0;
    let frame = 0;
    let recording = false;
    const trace = [];

    return {
      rebind(action, keys) {
        bindings[action] = Array.isArray(keys) ? keys.slice() : [keys];
      },
      resolveKey(code) {
        for (const [act, keys] of Object.entries(bindings)) {
          if (keys.includes(code)) return act;
        }
        return null;
      },
      press(action) {
        if (!action) return;
        held.add(action);
        buffered.set(action, cfg.bufferFrames);
        if (recording) trace.push({ frame, type: 'press', action });
      },
      release(action) {
        if (!action) return;
        held.delete(action);
        if (recording) trace.push({ frame, type: 'release', action });
      },
      setGrounded(isGrounded) {
        if (isGrounded) coyoteLeft = cfg.coyoteFrames;
      },
      canCoyoteJump() { return coyoteLeft > 0; },
      isHeld(action) { return held.has(action); },
      hasBuffered(action) { return (buffered.get(action) || 0) > 0; },
      consumeBuffered(action) {
        if ((buffered.get(action) || 0) > 0) {
          buffered.delete(action);
          return true;
        }
        return false;
      },
      advanceFrame() {
        frame += 1;
        if (coyoteLeft > 0) coyoteLeft -= 1;
        for (const [act, ttl] of buffered.entries()) {
          if (ttl <= 1) buffered.delete(act);
          else buffered.set(act, ttl - 1);
        }
      },
      startRecording() { recording = true; trace.length = 0; frame = 0; },
      stopRecording() { recording = false; return trace.slice(); },
      exportTrace() { return trace.slice(); },
    };
  }

  function createTypeRegistry(defs) {
    const raw = defs || {};
    const resolved = {};

    function resolveKey(key, seen) {
      if (resolved[key]) return resolved[key];
      const spec = raw[key];
      if (!spec) throw new Error(`Unknown type object: ${key}`);
      if (seen.has(key)) throw new Error(`Circular type inheritance: ${key}`);
      seen.add(key);
      const base = spec.extends ? resolveKey(spec.extends, seen) : {};
      const merged = Object.assign({}, base, spec);
      delete merged.extends;
      merged.id = key;
      resolved[key] = Object.freeze(merged);
      return resolved[key];
    }

    for (const k of Object.keys(raw)) resolveKey(k, new Set());
    return {
      get(key) { return resolved[key] || null; },
      keys() { return Object.keys(resolved); },
      spawn(key, pool, initFn) {
        const breed = resolved[key];
        if (!breed) return null;
        return pool.acquire((slot) => {
          slot.type = breed;
          if (initFn) initFn(slot, breed);
        });
      },
    };
  }

  const api = {
    createFixedStepLoop,
    createObjectPool,
    createSpatialGrid,
    createStateStack,
    createEventQueue,
    createCommandBuffer,
    createTypeRegistry,
  };
  if (typeof module !== 'undefined' && module.exports) {
    module.exports = api;
  } else {
    root.LudusEngineCoreKit = api;
  }
})(typeof globalThis !== 'undefined' ? globalThis : window);
