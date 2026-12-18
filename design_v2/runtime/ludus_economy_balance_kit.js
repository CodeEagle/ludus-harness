/**
 * LUDUS-HARNESS v6.0 — Zero-CDN Machinations Economy, Anti-Snowball Dynamic Friction &
 * Balance Telemetry Kit (`runtime/ludus_economy_balance_kit.js`)
 *
 * Directly translates Ernest Adams & Joris Dormans (*Game Mechanics: Advanced Game Design*)
 * and Ian Schreiber & Brenda Romero (*Game Balance*):
 * - Implements core Machinations primitives (`Pool`, `Source`, `Drain`, `Converter`, `Trader`)
 *   plus built-in **Dynamic Friction** (anti-snowball drain scaling with wealth), **Stopping
 *   Mechanism** (diminishing-return conversion decay to prevent single dominant strategies),
 *   and **Hybrid Progress-Decaying Rubber-Banding** (S&R Ch. 12: negative feedback early/mid,
 *   decisive positive feedback late).
 * - Exports standardized `getTelemetry()` (`netFlowRatioByPool`, `hoardRatioByPool`,
 *   `deadlockTicks`, `leadChanges`, `lockInRatio`) consumable across ANY game genre!
 */
(function (root) {
  'use strict';

  function clamp(v, lo, hi) { return Math.max(lo, Math.min(hi, v)); }

  function createEconomyGraph(spec) {
    const cfg = spec || {};
    const pools = {};
    const stats = {};
    for (const [id, p] of Object.entries(cfg.pools || {})) {
      const init = Number(p.init != null ? p.init : 0);
      pools[id] = {
        value: init,
        init,
        min: p.min != null ? Number(p.min) : 0,
        max: p.max != null ? Number(p.max) : Infinity,
      };
      stats[id] = { totalIn: init, totalOut: 0 };
    }

    const nodes = (cfg.nodes || []).map((n) => Object.assign({
      timer: 0,
      fireCount: 0,
    }, n));
    const nodeMap = new Map(nodes.map((n) => [n.id, n]));

    let ticks = 0;
    let deadlockTicks = 0;
    let lastLeader = null;
    let leadChanges = 0;
    let lastLeadChangeTick = 0;
    const powerTrace = [];

    function addPool(poolId, delta) {
      const p = pools[poolId];
      if (!p || !delta) return 0;
      const before = p.value;
      p.value = clamp(p.value + delta, p.min, p.max);
      const actual = p.value - before;
      if (actual > 0) stats[poolId].totalIn += actual;
      else if (actual < 0) stats[poolId].totalOut += -actual;
      return actual;
    }

    function canAfford(nodeId) {
      const n = nodeMap.get(nodeId);
      if (!n) return false;
      if (n.type === 'converter') {
        const p = pools[n.inPool];
        return Boolean(p && p.value >= (n.inRate || 0));
      }
      if (n.type === 'trader') {
        const pA = pools[n.poolA];
        return Boolean(pA && pA.value >= (n.rateA || 0));
      }
      if (n.type === 'drain') {
        const p = pools[n.source];
        return Boolean(p && p.value > p.min);
      }
      return true;
    }

    function fire(nodeId, opts) {
      const n = nodeMap.get(nodeId);
      if (!n) return false;
      const mult = (opts && opts.multiplier != null) ? opts.multiplier : 1.0;

      if (n.type === 'source') {
        const amt = (n.rate || 0) * mult;
        addPool(n.target, amt);
        n.fireCount += 1;
        return true;
      }

      if (n.type === 'drain') {
        let amt = (n.rate || 0) * mult;
        // Machinations Dynamic Friction: drain scales with current wealth to curb snowballs!
        if (n.dynamicFriction && pools[n.dynamicFriction.refPool]) {
          amt += pools[n.dynamicFriction.refPool].value * (n.dynamicFriction.coeff || 0);
        }
        addPool(n.source, -amt);
        n.fireCount += 1;
        return true;
      }

      if (n.type === 'converter') {
        if (!canAfford(nodeId)) return false;
        addPool(n.inPool, -(n.inRate || 0));
        // Machinations Stopping Mechanism: diminishing returns prevent spam dominance
        const decay = n.stoppingDecay != null ? Math.pow(n.stoppingDecay, n.fireCount) : 1.0;
        const outAmt = (n.outRate || 0) * decay * mult;
        addPool(n.outPool, outAmt);
        n.fireCount += 1;
        return true;
      }

      if (n.type === 'trader') {
        if (!canAfford(nodeId)) return false;
        addPool(n.poolA, -(n.rateA || 0));
        addPool(n.poolB, (n.rateB || 0) * mult);
        n.fireCount += 1;
        return true;
      }
      return false;
    }

    /**
     * S&R Ch. 12 Hybrid Rubber-Band Factor: provides gentle catch-up early/mid game,
     * decays linearly toward 0 as match progress approaches 1.0 so late-game stays decisive!
     */
    function computeRubberBandBoost(deficitRatio, progress01) {
      const rb = cfg.rubberBand || {};
      if (!rb.enabled) return 0;
      const maxBoost = rb.maxBoost != null ? rb.maxBoost : 0.25;
      const progDecay = rb.decayByProgress !== false ? Math.max(0, 1 - clamp(progress01 || 0, 0, 1)) : 1.0;
      return clamp(deficitRatio || 0, 0, 1) * maxBoost * progDecay;
    }

    function step(dtOrTurn, opts) {
      const d = Math.max(0.001, dtOrTurn != null ? dtOrTurn : 1);
      ticks += 1;
      for (let i = 0; i < nodes.length; i++) {
        const n = nodes[i];
        if (!n.auto) continue;
        n.timer += d;
        const interval = Math.max(0.001, n.interval || 1);
        while (n.timer >= interval) {
          n.timer -= interval;
          fire(n.id, opts);
        }
      }

      // Check interactive action deadlock (zero affordable converters/traders)
      const interactive = nodes.filter((n) => !n.auto && (n.type === 'converter' || n.type === 'trader'));
      if (interactive.length > 0 && interactive.every((n) => !canAfford(n.id))) {
        deadlockTicks += 1;
      }

      if (opts && opts.leaderId != null) {
        if (lastLeader !== null && opts.leaderId !== lastLeader) {
          leadChanges += 1;
          lastLeadChangeTick = ticks;
        }
        lastLeader = opts.leaderId;
      }
      if (opts && typeof opts.powerScore === 'number') {
        powerTrace.push(opts.powerScore);
      }
    }

    function getTelemetry() {
      const netFlowRatioByPool = {};
      const hoardRatioByPool = {};
      for (const [id, p] of Object.entries(pools)) {
        const st = stats[id];
        netFlowRatioByPool[id] = Number((st.totalIn / Math.max(1e-4, st.totalOut)).toFixed(4));
        hoardRatioByPool[id] = Number((p.value / Math.max(1e-4, st.totalIn)).toFixed(4));
      }
      return {
        ticks,
        deadlockTicks,
        leadChanges,
        lockInRatio: ticks > 0 ? Number((lastLeadChangeTick / ticks).toFixed(4)) : 0,
        netFlowRatioByPool,
        hoardRatioByPool,
        powerTrace: powerTrace.slice(),
      };
    }

    return {
      step,
      fire,
      canAfford,
      addPool,
      computeRubberBandBoost,
      getPool(id) { return pools[id] ? pools[id].value : 0; },
      getAllPools() {
        const out = {};
        for (const [id, p] of Object.entries(pools)) out[id] = p.value;
        return out;
      },
      getTelemetry,
    };
  }

  const api = { createEconomyGraph };
  if (typeof module !== 'undefined' && module.exports) {
    module.exports = api;
  } else {
    root.LudusEconomyKit = api;
  }
})(typeof globalThis !== 'undefined' ? globalThis : window);
