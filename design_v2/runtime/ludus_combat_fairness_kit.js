/**
 * LUDUS-HARNESS v7.0 — Universal Combat Fairness Coordinator & 250ms Reaction-Bot (`C-BOT`) Auditor
 * (`runtime/ludus_combat_fairness_kit.js` — ZERO DOM / ZERO Three.js / ZERO external dependencies!)
 *
 * Eliminates unfair multi-enemy dogpiling, off-screen/backstab cheap hits, and unreactable
 * frame-0 attacks across ALL side-scrolling & melee action games:
 * 1. `createAttackTokenCoordinator`: enforces concurrent attack token budget, automatic >= 1.4x
 *    telegraph dilation for rear/off-screen threats, and >= 14f minimum active-window separation
 *    between attacks aimed at the player (or opt-in single-parry sync coverage).
 * 2. `runReactionBotAudit` (`C-BOT`): black-box human reaction bot consuming ONLY public telegraph
 *    signals; proves encounters are zero-damage passable at human reaction latency (`15f = 250ms`)
 *    while still punishing late reaction (`24f = 400ms`), verifying both fairness & skill ceiling.
 */
(function (root) {
  'use strict';

  /**
   * 1. Attack Token Coordinator with Back-Attack Telegraph Dilation & Active-Window Separation.
   */
  function createAttackTokenCoordinator(opts) {
    const cfg = Object.assign({
      tokenBudget: 2,
      minActiveSeparationTicks: 14,
      backAttackTelegraphMult: 1.4,
      parryCoverageTicks: 6,
      historyRetentionTicks: 120,
    }, opts || {});

    const activeTokens = new Map();
    const recentActiveWindows = []; // { enemyId, activeStartTick, activeEndTick }

    function getActiveCount() {
      let total = 0;
      for (const entry of activeTokens.values()) {
        total += entry.cost;
      }
      return total;
    }

    function pruneHistory(currentTick) {
      const cutoff = currentTick - cfg.historyRetentionTicks;
      while (recentActiveWindows.length > 0 && recentActiveWindows[0].activeEndTick < cutoff) {
        recentActiveWindows.shift();
      }
    }

    function findSeparationConflict(enemyId, activeStartTick, allowSingleParrySync) {
      // Check currently held tokens first
      for (const entry of activeTokens.values()) {
        if (entry.enemyId === enemyId) continue;
        const delta = Math.abs(activeStartTick - entry.activeStartTick);
        if (allowSingleParrySync && delta <= cfg.parryCoverageTicks) {
          continue;
        }
        if (delta < cfg.minActiveSeparationTicks) {
          return { conflictEnemyId: entry.enemyId, otherActiveStartTick: entry.activeStartTick, delta };
        }
      }
      // Also check recently released attacks so releasing a token mid-active cannot defeat separation
      for (let i = 0; i < recentActiveWindows.length; i++) {
        const win = recentActiveWindows[i];
        if (win.enemyId === enemyId) continue;
        const delta = Math.abs(activeStartTick - win.activeStartTick);
        if (allowSingleParrySync && delta <= cfg.parryCoverageTicks) {
          continue;
        }
        if (delta < cfg.minActiveSeparationTicks) {
          return { conflictEnemyId: win.enemyId, otherActiveStartTick: win.activeStartTick, delta };
        }
      }
      return null;
    }

    function requestToken(enemyId, reqOpts) {
      const r = reqOpts || {};
      const cost = Math.max(1, Number(r.cost != null ? r.cost : 1));
      const tick = Math.floor(r.tick != null ? r.tick : 0);
      const isBackAttack = Boolean(r.isBackAttack || r.isOffscreen);
      const baseTelegraphTicks = Math.max(1, Math.floor(r.baseTelegraphTicks != null ? r.baseTelegraphTicks : 20));
      const activeDurationTicks = Math.max(1, Math.floor(r.activeDurationTicks != null ? r.activeDurationTicks : 6));
      const allowSingleParrySync = Boolean(r.allowSingleParrySync);
      const autoDefer = Boolean(r.autoDefer);

      pruneHistory(tick);

      if (activeTokens.has(enemyId)) {
        return {
          granted: false,
          reason: 'already_holding_token',
          enemyId,
          activeTokens: getActiveCount(),
          tokenBudget: cfg.tokenBudget,
        };
      }

      const used = getActiveCount();
      if (used + cost > cfg.tokenBudget) {
        return {
          granted: false,
          reason: 'token_budget_exhausted',
          enemyId,
          requestedCost: cost,
          activeTokens: used,
          tokenBudget: cfg.tokenBudget,
        };
      }

      const telegraphMult = isBackAttack ? Math.max(1.4, cfg.backAttackTelegraphMult) : 1.0;
      let effectiveTelegraphTicks = Math.ceil(baseTelegraphTicks * telegraphMult);
      let activeStartTick = tick + effectiveTelegraphTicks;

      let conflict = findSeparationConflict(enemyId, activeStartTick, allowSingleParrySync);
      if (conflict) {
        if (autoDefer) {
          // Push telegraph forward until separation against all active/recent windows is respected
          let safety = 0;
          while (conflict && safety < 16) {
            activeStartTick = Math.max(activeStartTick + 1, conflict.otherActiveStartTick + cfg.minActiveSeparationTicks);
            effectiveTelegraphTicks = activeStartTick - tick;
            conflict = findSeparationConflict(enemyId, activeStartTick, allowSingleParrySync);
            safety += 1;
          }
        } else {
          return {
            granted: false,
            reason: 'active_separation_violation',
            enemyId,
            conflictEnemyId: conflict.conflictEnemyId,
            actualSeparation: conflict.delta,
            minActiveSeparationTicks: cfg.minActiveSeparationTicks,
            proposedActiveStartTick: activeStartTick,
            suggestedTelegraphTicks: Math.max(
              effectiveTelegraphTicks,
              conflict.otherActiveStartTick + cfg.minActiveSeparationTicks - tick
            ),
            activeTokens: used,
            tokenBudget: cfg.tokenBudget,
          };
        }
      }

      const activeEndTick = activeStartTick + activeDurationTicks;
      const grant = {
        granted: true,
        enemyId,
        cost,
        requestTick: tick,
        isBackAttack,
        baseTelegraphTicks,
        telegraphMult,
        telegraphTicks: effectiveTelegraphTicks,
        activeStartTick,
        activeEndTick,
        activeTokens: used + cost,
        tokenBudget: cfg.tokenBudget,
      };
      activeTokens.set(enemyId, grant);
      return Object.assign({}, grant);
    }

    function releaseToken(enemyId) {
      const existing = activeTokens.get(enemyId);
      if (!existing) return false;
      activeTokens.delete(enemyId);
      recentActiveWindows.push({
        enemyId: existing.enemyId,
        activeStartTick: existing.activeStartTick,
        activeEndTick: existing.activeEndTick,
      });
      return true;
    }

    function getHolders() {
      return Array.from(activeTokens.values()).map((e) => Object.assign({}, e));
    }

    function reset() {
      activeTokens.clear();
      recentActiveWindows.length = 0;
    }

    /**
     * Audits a recorded event trace for token budget, back-attack telegraph dilation,
     * and minimum active-window separation invariants.
     *
     * Supports two normalized event shapes:
     *   A) Discrete lifecycle events: `{ type: 'acquire'|'telegraph'|'active'|'release', enemyId, tick, cost?, isBackAttack?, baseTelegraphTicks?, telegraphTicks? }`
     *   B) Interval attack records:   `{ enemyId, telegraphTick, activeStartTick, releaseTick, cost?, isBackAttack?, baseTelegraphTicks?, allowSingleParrySync? }`
     */
    function auditTrace(events) {
      const list = Array.isArray(events) ? events : [];
      const issues = [];
      let maxConcurrentTokens = 0;
      let minObservedSeparation = Infinity;

      const intervals = [];
      const openByEnemy = new Map();
      const sorted = list.slice().sort((a, b) => {
        const ta = a.tick != null ? a.tick : (a.telegraphTick != null ? a.telegraphTick : 0);
        const tb = b.tick != null ? b.tick : (b.telegraphTick != null ? b.telegraphTick : 0);
        return ta - tb;
      });

      // Normalize into attack intervals + concurrent timeline points
      const timelineOps = [];
      for (let i = 0; i < sorted.length; i++) {
        const ev = sorted[i];
        if (!ev) continue;
        if (ev.telegraphTick != null && ev.activeStartTick != null) {
          const cost = Math.max(1, Number(ev.cost != null ? ev.cost : 1));
          const releaseTick = ev.releaseTick != null ? ev.releaseTick : (ev.activeEndTick != null ? ev.activeEndTick : ev.activeStartTick + 6);
          const rec = {
            enemyId: ev.enemyId || ('enemy_' + i),
            cost,
            telegraphTick: ev.telegraphTick,
            activeStartTick: ev.activeStartTick,
            releaseTick,
            telegraphTicks: ev.telegraphTicks != null ? ev.telegraphTicks : (ev.activeStartTick - ev.telegraphTick),
            baseTelegraphTicks: ev.baseTelegraphTicks != null ? ev.baseTelegraphTicks : null,
            isBackAttack: Boolean(ev.isBackAttack || ev.isOffscreen),
            allowSingleParrySync: Boolean(ev.allowSingleParrySync),
          };
          intervals.push(rec);
          timelineOps.push({ tick: rec.telegraphTick, delta: cost, order: 1 });
          timelineOps.push({ tick: rec.releaseTick, delta: -cost, order: 0 });
        } else if (ev.type === 'acquire' || ev.type === 'telegraph') {
          const cost = Math.max(1, Number(ev.cost != null ? ev.cost : 1));
          const rec = {
            enemyId: ev.enemyId || ('enemy_' + i),
            cost,
            telegraphTick: ev.tick,
            activeStartTick: ev.activeStartTick != null ? ev.activeStartTick : (ev.telegraphTicks != null ? ev.tick + ev.telegraphTicks : null),
            releaseTick: null,
            telegraphTicks: ev.telegraphTicks != null ? ev.telegraphTicks : null,
            baseTelegraphTicks: ev.baseTelegraphTicks != null ? ev.baseTelegraphTicks : null,
            isBackAttack: Boolean(ev.isBackAttack || ev.isOffscreen),
            allowSingleParrySync: Boolean(ev.allowSingleParrySync),
          };
          openByEnemy.set(rec.enemyId, rec);
          timelineOps.push({ tick: ev.tick, delta: cost, order: 1 });
        } else if (ev.type === 'active') {
          const rec = openByEnemy.get(ev.enemyId);
          if (rec) {
            rec.activeStartTick = ev.tick;
            rec.telegraphTicks = ev.tick - rec.telegraphTick;
          } else {
            intervals.push({
              enemyId: ev.enemyId || ('enemy_' + i),
              cost: Math.max(1, Number(ev.cost != null ? ev.cost : 1)),
              telegraphTick: ev.telegraphTick != null ? ev.telegraphTick : ev.tick,
              activeStartTick: ev.tick,
              releaseTick: ev.tick + 6,
              telegraphTicks: ev.telegraphTicks != null ? ev.telegraphTicks : 0,
              baseTelegraphTicks: ev.baseTelegraphTicks != null ? ev.baseTelegraphTicks : null,
              isBackAttack: Boolean(ev.isBackAttack || ev.isOffscreen),
              allowSingleParrySync: Boolean(ev.allowSingleParrySync),
            });
          }
        } else if (ev.type === 'release') {
          const rec = openByEnemy.get(ev.enemyId);
          if (rec) {
            rec.releaseTick = ev.tick;
            intervals.push(rec);
            openByEnemy.delete(ev.enemyId);
            timelineOps.push({ tick: ev.tick, delta: -rec.cost, order: 0 });
          }
        }
      }
      for (const rec of openByEnemy.values()) {
        intervals.push(rec);
      }

      // 1. Check concurrent token budget
      timelineOps.sort((a, b) => (a.tick - b.tick) || (a.order - b.order));
      let concurrent = 0;
      for (let i = 0; i < timelineOps.length; i++) {
        concurrent += timelineOps[i].delta;
        if (concurrent > maxConcurrentTokens) {
          maxConcurrentTokens = concurrent;
        }
      }
      if (maxConcurrentTokens > cfg.tokenBudget) {
        issues.push(
          'TOKEN_BUDGET_EXCEEDED: max concurrent tokens ' + maxConcurrentTokens + ' > budget ' + cfg.tokenBudget
        );
      }

      // 2. Check back-attack telegraph dilation
      for (let i = 0; i < intervals.length; i++) {
        const rec = intervals[i];
        if (rec.isBackAttack && rec.baseTelegraphTicks != null && rec.telegraphTicks != null) {
          const required = Math.ceil(rec.baseTelegraphTicks * cfg.backAttackTelegraphMult);
          if (rec.telegraphTicks < required) {
            issues.push(
              'BACK_ATTACK_TELEGRAPH_TOO_SHORT: enemy=' + rec.enemyId +
              ' got ' + rec.telegraphTicks + 'f < required ' + required + 'f (' + cfg.backAttackTelegraphMult + 'x)'
            );
          }
        }
      }

      // 3. Check active-window separation between different enemies
      const withActive = intervals
        .filter((r) => r.activeStartTick != null)
        .sort((a, b) => a.activeStartTick - b.activeStartTick);
      for (let i = 0; i < withActive.length; i++) {
        for (let j = i + 1; j < withActive.length; j++) {
          const a = withActive[i];
          const b = withActive[j];
          if (a.enemyId === b.enemyId) continue;
          const sep = Math.abs(b.activeStartTick - a.activeStartTick);
          if (sep < minObservedSeparation) minObservedSeparation = sep;
          const coveredBySingleParry = (a.allowSingleParrySync || b.allowSingleParrySync) && sep <= cfg.parryCoverageTicks;
          if (!coveredBySingleParry && sep < cfg.minActiveSeparationTicks) {
            issues.push(
              'ACTIVE_SEPARATION_VIOLATION: ' + a.enemyId + '@' + a.activeStartTick + 'f vs ' +
              b.enemyId + '@' + b.activeStartTick + 'f (sep=' + sep + 'f < ' + cfg.minActiveSeparationTicks + 'f)'
            );
          }
        }
      }

      return {
        fair: issues.length === 0,
        tokenBudget: cfg.tokenBudget,
        maxConcurrentTokens,
        minActiveSeparationTicks: cfg.minActiveSeparationTicks,
        minObservedSeparation: Number.isFinite(minObservedSeparation) ? minObservedSeparation : null,
        attackCount: intervals.length,
        issues,
      };
    }

    return {
      requestToken,
      releaseToken,
      getActiveCount,
      getHolders,
      auditTrace,
      reset,
    };
  }

  /**
   * 2. Universal 250ms Human Reaction Bot (`C-BOT`) Encounter Fairness Verifier.
   *
   * Strictly observes ONLY public telegraph onset signals (zero access to private AI internals or
   * future impact timestamps), reacts after `latencyTicks`, and verifies:
   *   - At `passLatencyTicks` (default 15f = 250ms): encounter is zero-damage passable.
   *   - At `failLatencyTicks` (default 24f = 400ms): late reaction takes damage (real skill ceiling).
   *
   * `encounterRunner` may be:
   *   A) Factory function `() => ({ step(tick, botAction) => { telegraphs?, damageTaken?, done? } })`
   *   B) Factory function or object returning declarative `{ attacks: [{ id, telegraphTick, activeStartTick, activeEndTick?, parryable?, dodgeable?, damage? }] }`
   */
  function runReactionBotAudit(encounterRunner, opts) {
    const cfg = Object.assign({
      passLatencyTicks: 15,
      failLatencyTicks: 24,
      maxTicks: 600,
      parryWindowTicks: 8,
      dodgeInvulnTicks: 10,
      actionCooldownTicks: 10,
    }, opts || {});

    function runDeclarativeEncounter(attacks, latencyTicks) {
      const list = (attacks || []).slice().sort((a, b) => a.telegraphTick - b.telegraphTick);
      const pendingReactions = []; // { reactTick, actionType, signalId }
      const seenIds = new Set();
      let defenseActiveUntil = -1;
      let defenseType = null;
      let cooldownUntil = -1;
      let damageTaken = 0;
      let hitsTaken = 0;
      let parries = 0;
      let dodges = 0;
      const handledAttacks = new Set();

      let maxT = 0;
      for (let i = 0; i < list.length; i++) {
        const endT = list[i].activeEndTick != null ? list[i].activeEndTick : (list[i].activeStartTick + 6);
        if (endT + 2 > maxT) maxT = endT + 2;
      }
      const limit = Math.min(cfg.maxTicks, Math.max(1, maxT));

      for (let t = 0; t <= limit; t++) {
        // 1. Observe ONLY public telegraph onset at tick `t`
        for (let i = 0; i < list.length; i++) {
          const atk = list[i];
          const sigId = atk.id != null ? atk.id : ('atk_' + i);
          if (!seenIds.has(sigId) && t >= atk.telegraphTick) {
            seenIds.add(sigId);
            const preferParry = atk.parryable !== false;
            pendingReactions.push({
              reactTick: atk.telegraphTick + latencyTicks,
              actionType: preferParry ? 'parry' : 'dodge',
              signalId: sigId,
            });
          }
        }

        // 2. Execute scheduled reaction when bot latency elapses
        for (let i = pendingReactions.length - 1; i >= 0; i--) {
          const rx = pendingReactions[i];
          if (t >= rx.reactTick) {
            pendingReactions.splice(i, 1);
            if (t >= cooldownUntil) {
              const winLen = rx.actionType === 'parry' ? cfg.parryWindowTicks : cfg.dodgeInvulnTicks;
              defenseActiveUntil = t + winLen;
              defenseType = rx.actionType;
              cooldownUntil = t + cfg.actionCooldownTicks;
            }
          }
        }

        // 3. Evaluate any attacks entering their active frame at tick `t`
        for (let i = 0; i < list.length; i++) {
          const atk = list[i];
          const sigId = atk.id != null ? atk.id : ('atk_' + i);
          if (handledAttacks.has(sigId)) continue;
          const actEnd = atk.activeEndTick != null ? atk.activeEndTick : (atk.activeStartTick + 1);
          if (t >= atk.activeStartTick && t <= actEnd) {
            handledAttacks.add(sigId);
            const defended =
              t < defenseActiveUntil &&
              ((defenseType === 'parry' && atk.parryable !== false) ||
               (defenseType === 'dodge' && atk.dodgeable !== false));
            if (defended) {
              if (defenseType === 'parry') parries += 1;
              else dodges += 1;
            } else {
              damageTaken += Number(atk.damage != null ? atk.damage : 1);
              hitsTaken += 1;
            }
          }
        }
      }

      return {
        latencyTicks,
        damageTaken,
        hitsTaken,
        parries,
        dodges,
        ticksSimulated: limit,
        attacksObserved: seenIds.size,
      };
    }

    function runInteractiveEncounter(instance, latencyTicks) {
      const pendingReactions = [];
      const seenIds = new Set();
      let cooldownUntil = -1;
      let damageTaken = 0;
      let hitsTaken = 0;
      let parries = 0;
      let dodges = 0;
      let ticksSimulated = 0;

      for (let t = 0; t < cfg.maxTicks; t++) {
        ticksSimulated = t + 1;
        let botAction = null;
        for (let i = pendingReactions.length - 1; i >= 0; i--) {
          const rx = pendingReactions[i];
          if (t >= rx.reactTick) {
            pendingReactions.splice(i, 1);
            if (t >= cooldownUntil) {
              botAction = {
                type: rx.actionType,
                signalId: rx.signalId,
                latencyTicks,
                windowTicks: rx.actionType === 'parry' ? cfg.parryWindowTicks : cfg.dodgeInvulnTicks,
              };
              cooldownUntil = t + cfg.actionCooldownTicks;
              break;
            }
          }
        }

        const out = instance.step(t, botAction) || {};
        const signals = out.telegraphs || out.signals || [];
        for (let i = 0; i < signals.length; i++) {
          const sig = signals[i];
          if (!sig) continue;
          const sigId = sig.id != null ? sig.id : ('sig_' + t + '_' + i);
          if (!seenIds.has(sigId)) {
            seenIds.add(sigId);
            const onsetTick = sig.telegraphTick != null ? sig.telegraphTick : t;
            const actionType = sig.parryable !== false ? 'parry' : 'dodge';
            pendingReactions.push({
              reactTick: onsetTick + latencyTicks,
              actionType,
              signalId: sigId,
            });
          }
        }

        const dmg = Number(out.damageTaken || out.playerDamageTaken || 0);
        if (dmg > 0) {
          damageTaken += dmg;
          hitsTaken += 1;
        }
        if (out.parried) parries += 1;
        if (out.dodged) dodges += 1;
        if (out.done) break;
      }

      return {
        latencyTicks,
        damageTaken,
        hitsTaken,
        parries,
        dodges,
        ticksSimulated,
        attacksObserved: seenIds.size,
      };
    }

    function runSingleTrial(latencyTicks) {
      const target = typeof encounterRunner === 'function' ? encounterRunner({ latencyTicks }) : encounterRunner;
      if (target && typeof target.step === 'function') {
        return runInteractiveEncounter(target, latencyTicks);
      }
      if (target && Array.isArray(target.attacks)) {
        return runDeclarativeEncounter(target.attacks, latencyTicks);
      }
      if (Array.isArray(target)) {
        return runDeclarativeEncounter(target, latencyTicks);
      }
      throw new TypeError('runReactionBotAudit requires an encounterRunner returning { step(tick, action) } or { attacks: [...] }.');
    }

    const passRun = runSingleTrial(cfg.passLatencyTicks);
    const failRun = runSingleTrial(cfg.failLatencyTicks);
    const issues = [];

    if (passRun.attacksObserved === 0) {
      issues.push('CBOT_NO_TELEGRAPH_SIGNALS: encounter emitted 0 public telegraph signals');
    }
    if (passRun.damageTaken > 0) {
      issues.push(
        'CBOT_UNFAIR_AT_PASS_LATENCY: took ' + passRun.damageTaken + ' damage (' + passRun.hitsTaken +
        ' hits) at ' + cfg.passLatencyTicks + 'f reaction latency'
      );
    }
    if (failRun.damageTaken <= 0) {
      issues.push(
        'CBOT_NO_SKILL_CEILING_AT_FAIL_LATENCY: took 0 damage even at sluggish ' +
        cfg.failLatencyTicks + 'f reaction latency'
      );
    }

    return {
      ok: issues.length === 0,
      fairAtPassLatency: passRun.damageTaken === 0 && passRun.attacksObserved > 0,
      punishesFailLatency: failRun.damageTaken > 0,
      passLatencyTicks: cfg.passLatencyTicks,
      failLatencyTicks: cfg.failLatencyTicks,
      passRun,
      failRun,
      issues,
    };
  }

  const api = {
    createAttackTokenCoordinator,
    runReactionBotAudit,
  };

  if (typeof module !== 'undefined' && module.exports) {
    module.exports = api;
  } else {
    root.LudusCombatFairness = api;
  }
})(typeof globalThis !== 'undefined' ? globalThis : window);
