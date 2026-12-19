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

  function round2(v) {
    return Math.round(v * 100) / 100;
  }

  function extractPair(entry) {
    if (entry && typeof entry === 'object') {
      return {
        hp: entry.hp != null ? Number(entry.hp) : 1.0,
        dps: entry.dps != null ? Number(entry.dps) : 1.0,
      };
    }
    const mult = entry != null ? Number(entry) : 1.0;
    return { hp: mult, dps: mult };
  }

  /**
   * Kramarzewski & De Nucci (*Practical Game Design* Ch. 11 — `SYS-GATE-03`, Axiom `A11`):
   * Derives a formula-compliant Tier-5 unit stat table from Tiers 1-4 (Globals -> Role Ratios ->
   * Archetype Modifiers -> Rarity Multipliers -> Level Factor) with zero hand-edited cells.
   */
  function deriveMbtFiveTierStats(spec) {
    const cfg = spec || {};
    const tier1 = cfg.tier1_globals || {};
    const tier2 = cfg.tier2_role_ratios || { mbt: { hp: 1.0, dps: 1.0 } };
    const tier3 = cfg.tier3_archetype_modifiers || {};
    const tier4 = cfg.tier4_rarity_multipliers != null ? cfg.tier4_rarity_multipliers : {};

    const baseHp = Number(tier1.mbt_base_hp != null ? tier1.mbt_base_hp : 100);
    const baseDps = Number(tier1.mbt_base_dps != null ? tier1.mbt_base_dps : 10);
    const growthRate = tier1.level_growth_rate != null ? Number(tier1.level_growth_rate) : 0.08;
    const growthMode = String(tier1.level_growth_mode || 'linear').toLowerCase();
    const roundMode = String(cfg.roundMode || 'decimal2').toLowerCase();

    function resolveRarity(rarity) {
      if (rarity == null || rarity === '') return { hp: 1.0, dps: 1.0 };
      if (Array.isArray(tier4)) {
        const idx = Number(rarity);
        if (Number.isInteger(idx) && idx >= 0 && idx < tier4.length) {
          return extractPair(tier4[idx]);
        }
        return { hp: 1.0, dps: 1.0 };
      }
      if (tier4 && typeof tier4 === 'object' && Object.prototype.hasOwnProperty.call(tier4, String(rarity))) {
        return extractPair(tier4[String(rarity)]);
      }
      return { hp: 1.0, dps: 1.0 };
    }

    function computeRow(unitId, role, archetype, rarity, level) {
      const lv = Math.max(1, Math.floor(Number(level != null ? level : 1)));
      const rolePair = extractPair(tier2[role]);
      const archPair = (archetype != null && archetype !== '' && Object.prototype.hasOwnProperty.call(tier3, String(archetype)))
        ? extractPair(tier3[String(archetype)])
        : { hp: 1.0, dps: 1.0 };
      const rarPair = resolveRarity(rarity);
      const levelFactor = growthMode === 'exponential'
        ? Math.pow(1.0 + growthRate, lv - 1)
        : (1.0 + growthRate * (lv - 1));

      const rawHp = baseHp * rolePair.hp * archPair.hp * rarPair.hp * levelFactor;
      const rawDps = baseDps * rolePair.dps * archPair.dps * rarPair.dps * levelFactor;
      const hp = roundMode === 'int' ? Math.round(rawHp) : round2(rawHp);
      const dps = roundMode === 'int' ? Math.round(rawDps) : round2(rawDps);

      const row = {
        unit_id: String(unitId),
        role: String(role),
        level: lv,
        hp,
        dps,
      };
      if (archetype != null && archetype !== '') row.archetype = archetype;
      if (rarity != null && rarity !== '') row.rarity = rarity;
      return row;
    }

    const rows = [];
    const requestedSpecs = Array.isArray(cfg.specs)
      ? cfg.specs
      : (Array.isArray(cfg.units) ? cfg.units : null);

    if (requestedSpecs) {
      for (let i = 0; i < requestedSpecs.length; i++) {
        const s = requestedSpecs[i] || {};
        const role = s.role || 'mbt';
        const archetype = s.archetype != null ? s.archetype : null;
        const rarity = s.rarity != null ? s.rarity : null;
        if (Array.isArray(s.levels) && s.levels.length > 0) {
          for (let j = 0; j < s.levels.length; j++) {
            const lv = s.levels[j];
            const uid = s.unit_id ? `${s.unit_id}_lv${lv}` : `${role}_lv${lv}`;
            rows.push(computeRow(uid, role, archetype, rarity, lv));
          }
        } else {
          const lv = s.level != null ? s.level : 1;
          const uid = s.unit_id || `${role}${archetype ? '_' + archetype : ''}${rarity != null ? '_' + rarity : ''}_lv${lv}`;
          rows.push(computeRow(uid, role, archetype, rarity, lv));
        }
      }
    } else {
      const roles = Object.keys(tier2);
      const archKeys = Object.keys(tier3);
      const archetypes = archKeys.length > 0 ? archKeys : [null];
      let rarities = [null];
      if (Array.isArray(tier4) && tier4.length > 0) {
        rarities = tier4.map((_, idx) => idx);
      } else if (tier4 && typeof tier4 === 'object' && Object.keys(tier4).length > 0) {
        rarities = Object.keys(tier4);
      }
      const levels = Array.isArray(cfg.levels) && cfg.levels.length > 0 ? cfg.levels : [1];

      for (const role of roles) {
        for (const archetype of archetypes) {
          for (const rarity of rarities) {
            for (const lv of levels) {
              const uid = `${role}${archetype ? '_' + archetype : ''}${rarity != null ? '_' + rarity : ''}_lv${lv}`;
              rows.push(computeRow(uid, role, archetype, rarity, lv));
            }
          }
        }
      }
    }

    return {
      tier1_globals: tier1,
      tier2_role_ratios: tier2,
      tier3_archetype_modifiers: tier3,
      tier4_rarity_multipliers: tier4,
      tier5_derived_table: rows,
    };
  }

  const api = { createEconomyGraph, simulateLanchesterAttrition, deriveMbtFiveTierStats };
  if (typeof module !== 'undefined' && module.exports) {
    module.exports = api;
  } else {
    root.LudusEconomyKit = api;
    root.LudusEconomyBalanceKit = api;
  }
})(typeof globalThis !== 'undefined' ? globalThis : window);
