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

  const LANCHESTER_EXPONENTS = {
    ranged_focus: 2.0,
    melee_choke: 1.0,
    hybrid: 1.5,
  };

  /**
   * Kramarzewski & De Nucci (*Practical Game Design* Ch. 11) Lanchester attrition simulator.
   * sideA / sideB: { count, dps, ehp }
   * mode: 'ranged_focus' (alpha=2.0) | 'melee_choke' (alpha=1.0) | 'hybrid' (alpha=1.5)
   */
  function simulateLanchesterAttrition(sideA, sideB, mode) {
    const a = sideA || {};
    const b = sideB || {};
    const m = String(mode || 'hybrid').toLowerCase();
    const exponent = LANCHESTER_EXPONENTS[m] != null ? LANCHESTER_EXPONENTS[m] : 1.5;

    const countA = Math.max(0, Number(a.count != null ? a.count : 0));
    const dpsA = Math.max(0, Number(a.dps != null ? a.dps : 0));
    const ehpA = Math.max(0, Number(a.ehp != null ? a.ehp : 0));

    const countB = Math.max(0, Number(b.count != null ? b.count : 0));
    const dpsB = Math.max(0, Number(b.dps != null ? b.dps : 0));
    const ehpB = Math.max(0, Number(b.ehp != null ? b.ehp : 0));

    const powerA = Math.pow(countA, exponent) * dpsA * ehpA;
    const powerB = Math.pow(countB, exponent) * dpsB * ehpB;
    const powerRatio = powerA / Math.max(1e-6, powerB);

    let winner = 'draw';
    let remainingSurvivorsA = 0;
    let remainingSurvivorsB = 0;
    if (Math.abs(powerA - powerB) > 1e-9) {
      if (powerA > powerB) {
        winner = 'A';
        remainingSurvivorsA = countA * Math.pow(1 - (powerB / powerA), 1 / exponent);
      } else {
        winner = 'B';
        remainingSurvivorsB = countB * Math.pow(1 - (powerA / powerB), 1 / exponent);
      }
    }

    return {
      winner,
      powerA,
      powerB,
      powerRatio,
      remainingSurvivorsA,
      remainingSurvivorsB,
      exponent,
    };
  }

  function isAcceleratingSeries(series) {
    if (!series || series.length < 3) return false;
    let posSecondDiffs = 0;
    let totalSecondDiff = 0;
    for (let i = 2; i < series.length; i++) {
      const d1 = series[i - 1] - series[i - 2];
      const d2 = series[i] - series[i - 1];
      const dd = d2 - d1;
      totalSecondDiff += dd;
      if (dd > 1e-9) posSecondDiffs += 1;
    }
    return posSecondDiffs > 0 && totalSecondDiff > 1e-9;
  }

  function createEconomyGraph(spec) {
    const cfg = spec || {};
    const pools = {};
    const stats = {};
    const poolTraces = {};
    for (const [id, p] of Object.entries(cfg.pools || {})) {
      const init = Number(p.init != null ? p.init : 0);
      pools[id] = {
        value: init,
        init,
        min: p.min != null ? Number(p.min) : 0,
        max: p.max != null ? Number(p.max) : Infinity,
      };
      stats[id] = { totalIn: init, totalOut: 0 };
      poolTraces[id] = [init];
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
      for (const [id, p] of Object.entries(pools)) {
        poolTraces[id].push(p.value);
      }
    }

    function getTelemetry() {
      const netFlowRatioByPool = {};
      const hoardRatioByPool = {};
      const inflationGrowthRatioByPool = {};
      let runawaySingularityDetected = false;

      for (const [id, p] of Object.entries(pools)) {
        const st = stats[id];
        netFlowRatioByPool[id] = Number((st.totalIn / Math.max(1e-4, st.totalOut)).toFixed(4));
        hoardRatioByPool[id] = Number((p.value / Math.max(1e-4, st.totalIn)).toFixed(4));
        inflationGrowthRatioByPool[id] = Number((p.value / Math.max(1, p.init)).toFixed(4));
        if (p.init > 0 && (p.value / p.init) > 12 && isAcceleratingSeries(poolTraces[id])) {
          runawaySingularityDetected = true;
        }
      }

      if (!runawaySingularityDetected && powerTrace.length >= 3) {
        let basePower = null;
        for (let i = 0; i < powerTrace.length; i++) {
          if (powerTrace[i] > 0) {
            basePower = powerTrace[i];
            break;
          }
        }
        const finalPower = powerTrace[powerTrace.length - 1];
        if (basePower !== null && (finalPower / basePower) > 10 && isAcceleratingSeries(powerTrace)) {
          runawaySingularityDetected = true;
        }
      }

      return {
        ticks,
        deadlockTicks,
        leadChanges,
        lockInRatio: ticks > 0 ? Number((lastLeadChangeTick / ticks).toFixed(4)) : 0,
        starvationRatio: Number((deadlockTicks / Math.max(1, ticks)).toFixed(4)),
        netFlowRatioByPool,
        hoardRatioByPool,
        inflationGrowthRatioByPool,
        runawaySingularityDetected,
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

  const api = { createEconomyGraph, simulateLanchesterAttrition };
  if (typeof module !== 'undefined' && module.exports) {
    module.exports = api;
  } else {
    root.LudusEconomyKit = api;
  }
})(typeof globalThis !== 'undefined' ? globalThis : window);
