class_name HD2DJRPGCampaignKit
extends RefCounted
## LUDUS-HARNESS v8.22 — Universal Long-Form JRPG Campaign, Progression & Economy Kit
## (`HD2D-LONGFORM-PROGRESSION-01` / `HD2D-LONGFORM-EXPLORATION-01` / `SYS-GATE-03`)
## Pure, game-agnostic RPG math & campaign architecture helpers:
##   - Smooth Lv.1..75 quadratic-polynomial EXP curve for 12-20+ hour campaigns
##   - 8-Stat RPG sheet (`max_hp`, `max_sp`, `atk`, `matk`, `def`, `edef`, `spd`, `crit`, `eva`)
##   - 3-slot Equipment (`weapon`, `armor`, `accessory`), weapon forging (+1..+5), & stat nuts
##   - Active + Bench (75%) EXP & JP sharing with automatic level-up HP/SP delta top-up
##   - Level- or JP-unlocked skill progression, HH:MM:SS playtime formatting, and content-hour estimator
##   - Kramarzewski 5-Tier MBT Formula-Derived Stat Pyramid (`derive_mbt_five_tier_stats`)

const MAX_LEVEL := 75
const DEFAULT_BENCH_EXP_RATIO := 0.75
const BOND_RANK_THRESHOLDS: Array[int] = [0, 60, 150, 280, 450]


static func compute_bond_rank(bond_points: int) -> int:
	var pts := maxi(0, bond_points)
	var rank := 1
	for i in range(BOND_RANK_THRESHOLDS.size()):
		if pts >= BOND_RANK_THRESHOLDS[i]:
			rank = i + 1
	return clampi(rank, 1, BOND_RANK_THRESHOLDS.size())


static func compute_bond_stat_bonus(bond_rank: int) -> Dictionary:
	var r := clampi(bond_rank, 1, 5)
	var step := float(maxi(0, r - 1))
	return {
		"stat_mult": 1.0 + 0.03 * step,
		"assist_chance": 0.08 * step,
	}


static func exp_for_next_level(level: int) -> int:
	var lv := clampi(level, 1, MAX_LEVEL)
	return int(40 + 22 * lv + 5 * lv * lv)


static func compute_battle_jp_gain(exp_gain: int, is_boss: bool = false) -> int:
	return maxi(14, int(round(sqrt(float(maxi(1, exp_gain))) * 2.6)) + (38 if is_boss else 0))


static func compute_effective_stats(
	base: Dictionary,
	level: int,
	rank_tier: int,
	equip_map: Dictionary,
	equip_db: Dictionary
) -> Dictionary:
	var lv := clampi(level, 1, MAX_LEVEL)
	var lv_off := float(lv - 1)
	var rank_off := float(maxi(0, rank_tier - 1))

	var b_hp := float(base.get("base_max_hp", base.get("max_hp", 260)))
	var b_sp := float(base.get("base_max_sp", base.get("max_sp", 80)))
	var b_atk := float(base.get("base_atk", base.get("atk", 36)))
	var b_matk := float(base.get("base_matk", base.get("matk", 36)))
	var b_def := float(base.get("base_def", base.get("def", 20)))
	var b_spd := float(base.get("base_spd", base.get("spd", 28)))
	var b_edef := 0.85 * b_def + 0.25 * b_matk
	if base.has("base_edef"):
		b_edef = float(base["base_edef"])
	elif not base.has("base_def") and base.has("edef"):
		b_edef = float(base["edef"])

	var is_lead := bool(base.get("is_protagonist", false))
	var r_hp := (24.0 * rank_off) if is_lead else (8.0 * rank_off)
	var r_sp := (10.0 * rank_off) if is_lead else (4.0 * rank_off)
	var r_off := (4.0 * rank_off) if is_lead else (1.5 * rank_off)

	var max_hp := int(round(b_hp * (1.0 + 0.085 * lv_off) + r_hp))
	var max_sp := int(round(b_sp * (1.0 + 0.055 * lv_off) + r_sp))
	var atk := int(round(b_atk * (1.0 + 0.068 * lv_off) + r_off))
	var matk := int(round(b_matk * (1.0 + 0.068 * lv_off) + r_off))
	var def_v := int(round(b_def * (1.0 + 0.062 * lv_off) + r_off * 0.7))
	var edef_v := int(round(b_edef * (1.0 + 0.062 * lv_off) + r_off * 0.7))
	var spd := int(round(b_spd * (1.0 + 0.022 * lv_off)))
	var crit_v := 10 + int(b_spd * 0.15)
	var eva_v := 6 + int(b_spd * 0.14)

	var weapon_plus := clampi(int(base.get("weapon_plus", 0)), 0, 5)
	var has_weapon_equip := false

	for slot_key in ["weapon", "armor", "accessory"]:
		var eq_id := String(equip_map.get(slot_key, ""))
		if eq_id.is_empty() or not equip_db.has(eq_id):
			continue
		var eq: Dictionary = equip_db[eq_id]
		max_hp += int(eq.get("hp", 0))
		max_sp += int(eq.get("sp", 0))
		if slot_key == "weapon":
			has_weapon_equip = true
			var w_mult := 1.0 + 0.12 * float(weapon_plus)
			atk += int(round(float(eq.get("atk", 0)) * w_mult)) + 3 * weapon_plus
			matk += int(round(float(eq.get("matk", 0)) * w_mult)) + 3 * weapon_plus
		else:
			atk += int(eq.get("atk", 0))
			matk += int(eq.get("matk", 0))
		var eq_def := int(eq.get("def", 0))
		def_v += eq_def
		if eq.has("edef"):
			edef_v += int(eq.get("edef", 0))
		elif slot_key == "armor" or slot_key == "accessory":
			edef_v += int(round(0.8 * float(eq_def)))
		spd += int(eq.get("spd", 0))
		crit_v += int(eq.get("crit", 0))
		eva_v += int(eq.get("eva", 0))

	if weapon_plus > 0 and not has_weapon_equip:
		atk += 4 * weapon_plus
		matk += 4 * weapon_plus

	var nuts_v: Variant = base.get("nut_bonuses", {})
	if typeof(nuts_v) == TYPE_DICTIONARY:
		var nuts: Dictionary = nuts_v
		max_hp += int(nuts.get("hp", 0))
		max_sp += int(nuts.get("sp", 0))
		atk += int(nuts.get("atk", 0))
		matk += int(nuts.get("matk", 0))
		def_v += int(nuts.get("def", 0))
		edef_v += int(nuts.get("edef", 0))
		spd += int(nuts.get("spd", 0))
		crit_v += int(nuts.get("crit", 0))
		eva_v += int(nuts.get("eva", 0))

	return {
		"level": lv,
		"max_hp": maxi(80, max_hp),
		"max_sp": maxi(30, max_sp),
		"atk": maxi(12, atk),
		"matk": maxi(12, matk),
		"def": maxi(8, def_v),
		"edef": maxi(8, edef_v),
		"spd": maxi(10, spd),
		"crit": clampi(crit_v, 8, 48),
		"eva": clampi(eva_v, 5, 38),
	}


static func sync_actor_stats_inplace(
	actor: Dictionary,
	rank_tier: int,
	equip_db: Dictionary,
	refill_delta: bool = true
) -> void:
	var old_max_hp := int(actor.get("max_hp", 260))
	var old_max_sp := int(actor.get("max_sp", 80))
	var lv := clampi(int(actor.get("level", 1)), 1, MAX_LEVEL)
	var eq_map: Dictionary = actor.get("equip", {})
	var eff := compute_effective_stats(actor, lv, rank_tier, eq_map, equip_db)
	actor["max_hp"] = int(eff["max_hp"])
	actor["max_sp"] = int(eff["max_sp"])
	actor["atk"] = int(eff["atk"])
	actor["matk"] = int(eff["matk"])
	actor["def"] = int(eff["def"])
	actor["edef"] = int(eff["edef"])
	actor["spd"] = int(eff["spd"])
	actor["crit"] = int(eff["crit"])
	actor["eva"] = int(eff["eva"])
	if refill_delta:
		var d_hp := maxi(0, int(actor["max_hp"]) - old_max_hp)
		var d_sp := maxi(0, int(actor["max_sp"]) - old_max_sp)
		actor["hp"] = clampi(int(actor.get("hp", actor["max_hp"])) + d_hp, 1, int(actor["max_hp"]))
		actor["sp"] = clampi(int(actor.get("sp", actor["max_sp"])) + d_sp, 0, int(actor["max_sp"]))
	else:
		actor["hp"] = clampi(int(actor.get("hp", actor["max_hp"])), 1, int(actor["max_hp"]))
		actor["sp"] = clampi(int(actor.get("sp", actor["max_sp"])), 0, int(actor["max_sp"]))


static func award_party_exp(
	party_data: Dictionary,
	active_ids: Array[String],
	unlocked_ids: Array[String],
	exp_gain: int,
	equip_db: Dictionary,
	rank_tier: int,
	bench_share: float = DEFAULT_BENCH_EXP_RATIO
) -> Array[Dictionary]:
	var level_ups: Array[Dictionary] = []
	if exp_gain <= 0:
		return level_ups

	var targets: Array[String] = []
	for aid in active_ids:
		if party_data.has(aid) and not targets.has(aid):
			targets.append(aid)
	for uid in unlocked_ids:
		if party_data.has(uid) and not targets.has(uid):
			targets.append(uid)

	for tid in targets:
		var actor: Dictionary = party_data[tid]
		var is_active := active_ids.has(tid)
		var gain := exp_gain if is_active else maxi(1, int(round(float(exp_gain) * bench_share)))
		var old_lv := clampi(int(actor.get("level", 1)), 1, MAX_LEVEL)
		var cur_lv := old_lv
		var cur_exp := int(actor.get("exp", 0)) + gain
		while cur_lv < MAX_LEVEL:
			var req := exp_for_next_level(cur_lv)
			if cur_exp >= req:
				cur_exp -= req
				cur_lv += 1
			else:
				break
		actor["level"] = cur_lv
		actor["exp"] = cur_exp
		if cur_lv > old_lv:
			sync_actor_stats_inplace(actor, rank_tier, equip_db, true)
			actor["hp"] = int(actor["max_hp"])
			actor["sp"] = int(actor["max_sp"])
			level_ups.append({
				"id": tid,
				"old_lv": old_lv,
				"new_lv": cur_lv,
				"is_active": is_active,
			})
	return level_ups


static func get_unlocked_skills(all_skills: Array, level: int, learned_skill_ids: Array = []) -> Array:
	var out: Array = []
	for sk in all_skills:
		if typeof(sk) == TYPE_DICTIONARY:
			var sk_dict: Dictionary = sk
			var req_lv := int(sk_dict.get("unlock_lv", 1))
			var sk_id := String(sk_dict.get("id", ""))
			if level >= req_lv or (not sk_id.is_empty() and learned_skill_ids.has(sk_id)):
				out.append(sk_dict)
	if out.is_empty() and not all_skills.is_empty():
		out.append(all_skills[0])
	return out


static func format_playtime(seconds: float) -> String:
	var total := maxi(0, int(floor(seconds)))
	var hrs := total / 3600
	var mins := (total % 3600) / 60
	var secs := total % 60
	return "%02d:%02d:%02d" % [hrs, mins, secs]


static func estimate_campaign_hours(
	chapter_count: int,
	zones_per_chapter: int,
	side_quest_count: int,
	gauntlet_floors: int,
	total_dialogue_lines: int
) -> float:
	# Calibrated against commercial HD-2D JRPG pacing benchmarks:
	#   - Town/wilderness/dungeon exploration + roaming battles + bosses: ~10 min/zone
	#   - Side quests (investigation + bounty + lore): ~6 min/quest
	#   - Endgame gauntlet floors (1-3 enemy waves + boss milestones): ~3.5 min/floor
	#   - Story dialogue reading + equipment/party curation: ~0.004 hr/line
	var zone_hrs := float(chapter_count * zones_per_chapter) * (10.0 / 60.0)
	var quest_hrs := float(side_quest_count) * (6.0 / 60.0)
	var tower_hrs := float(gauntlet_floors) * (3.5 / 60.0)
	var story_hrs := float(total_dialogue_lines) * 0.0038
	return snappedf(zone_hrs + quest_hrs + tower_hrs + story_hrs, 0.1)


static func derive_mbt_five_tier_stats(
	globals_cfg: Dictionary,
	role_ratios: Dictionary,
	archetype_mods: Dictionary,
	rarity_mult: float,
	level: int
) -> Dictionary:
	# Kramarzewski & De Nucci (*Practical Game Design* Ch. 11 — SYS-GATE-03):
	# Formula-derived Tier-5 unit stats: Tier1 * Tier2 * Tier3 * Tier4 * level_factor(level).
	var base_hp := maxf(0.01, float(globals_cfg.get("mbt_base_hp", 100.0)))
	var base_dps := maxf(0.01, float(globals_cfg.get("mbt_base_dps", 10.0)))
	var growth_rate := float(globals_cfg.get("level_growth_rate", 0.08))
	var growth_mode := String(globals_cfg.get("level_growth_mode", "linear")).to_lower()
	var lv := maxi(1, level)
	var level_factor := 1.0 + growth_rate * float(lv - 1)
	if growth_mode == "exponential":
		level_factor = pow(1.0 + growth_rate, float(lv - 1))

	var r_hp := float(role_ratios.get("hp", 1.0))
	var r_dps := float(role_ratios.get("dps", 1.0))
	var a_hp := float(archetype_mods.get("hp", 1.0))
	var a_dps := float(archetype_mods.get("dps", 1.0))
	var rar := maxf(0.01, rarity_mult)

	var hp := snappedf(base_hp * r_hp * a_hp * rar * level_factor, 0.01)
	var dps := snappedf(base_dps * r_dps * a_dps * rar * level_factor, 0.01)
	return {
		"level": lv,
		"hp": hp,
		"dps": dps,
		"level_factor": snappedf(level_factor, 0.0001),
		"ttk_sec": snappedf(hp / maxf(0.01, dps), 0.01),
	}
