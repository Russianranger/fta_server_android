#!/usr/bin/env python3
"""Build the cumulative custom TBC reputation meta-gem package."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import shutil
import struct
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable


WDBC_HEADER = struct.Struct("<4s4I")

ITEM_ID_BASE = 341000
DESIGN_ITEM_ID_BASE = 341100
GEM_PROPERTY_ID_BASE = 1800
ENCHANT_ID_BASE = 92200
CONDITION_ID_BASE = 1000
AURA_SPELL_ID_FIRST = 600700
AURA_SPELL_ID_LAST = 600750
CRAFT_SPELL_ID_BASE = 600800
CRAFT_SPELL_ID_LAST = 600850
SKILL_LINE_ABILITY_ID_BASE = 32000

BUY_PRICE = 2_000_000
SELL_PRICE = 500_000
EXALTED_REPUTATION_RANK = 7

WORLD_SQL_NAME = "rev_1787239000_custom_meta_gems_zz_custom.sql"
SPELL_SQL_NAME = "custom_meta_gem_spells_zz_custom.sql"
ACTIVE_BURNING_PATCH_X_SHA256 = "406D0EA3749A4618221969022B244464103826BBC8CF607216EDFE808984303C"

ITEM_TEMPLATE_COLUMNS_EXPECTED = 138
SPELL_COLUMNS_EXPECTED = 234

# Keep these aligned with SpellMgr.h. SpellTypeMask applies only to spell and
# periodic proc events, while SpellPhaseMask applies only to done-hit events.
PROC_FLAGS_USING_SPELL_TYPE_MASK = 0x002FFFF0
PROC_FLAGS_REQUIRING_SPELL_PHASE_MASK = 0x00255550


@dataclass(frozen=True)
class Stat:
    key: str
    amount: int


@dataclass(frozen=True)
class Requirement:
    color: str
    comparator: str
    value: int | str


@dataclass(frozen=True)
class GemSpec:
    name: str
    family: str
    stats: tuple[Stat, ...]
    special: str
    requirement_text: str
    requirements: tuple[Requirement, ...]
    vendor_group: str
    spell_key: str | None = None


@dataclass(frozen=True)
class SpellEffect:
    effect: int
    amount: int
    target: int = 1
    aura: int = 0
    misc: int = 0
    trigger_key: str | None = None
    amplitude: int = 0
    item_type: int = 0


@dataclass(frozen=True)
class ProcSpec:
    flags: int
    spell_type: int = 0
    phase: int = 0
    hit_mask: int = 0
    chance: float = 100.0
    cooldown: int = 0


@dataclass(frozen=True)
class SpellSpec:
    key: str
    spell_id: int
    name: str
    description: str
    kind: str
    duration: int
    effects: tuple[SpellEffect, ...]
    stack_amount: int = 0
    aura_interrupt_flags: int = 0
    school_mask: int = 0
    attributes_ex3: int = 0
    proc: ProcSpec | None = None
    script_name: str | None = None
    reagent: int = 0
    reagent_count: int = 0


@dataclass(frozen=True)
class Vendor:
    entry: int
    name: str
    faction: int
    faction_name: str
    flags_extra: int = 0


@dataclass(frozen=True)
class DesignSpec:
    item_id: int
    gem_offset: int
    vendor: Vendor


@dataclass(frozen=True)
class SqlRaw:
    text: str


STAT_IDS = {
    "agility": 3,
    "strength": 4,
    "intellect": 5,
    "spirit": 6,
    "stamina": 7,
    "defense": 12,
    "dodge": 13,
    "block": 15,
    "hit": 31,
    "crit": 32,
    "resilience": 35,
    "haste": 36,
    "expertise": 37,
    "attack_power": 38,
    "mp5": 43,
    "armor_penetration": 44,
    "spell_power": 45,
    "spell_penetration": 47,
}

STAT_LABELS = {
    "agility": "Agility",
    "strength": "Strength",
    "intellect": "Intellect",
    "spirit": "Spirit",
    "stamina": "Stamina",
    "defense": "Defense Rating",
    "dodge": "Dodge Rating",
    "block": "Block Rating",
    "hit": "Hit Rating",
    "crit": "Critical Strike Rating",
    "resilience": "Resilience Rating",
    "haste": "Haste Rating",
    "expertise": "Expertise Rating",
    "attack_power": "Attack Power",
    "mp5": "mana per 5 sec.",
    "armor_penetration": "Armor Penetration Rating",
    "spell_power": "Spell Power",
    "spell_penetration": "Spell Penetration",
}

COLOR_IDS = {"meta": 1, "red": 2, "yellow": 3, "blue": 4}
COMPARATORS = {"less": 2, "more": 3, "at_least": 5}

VENDORS = {
    "hellfire": (
        Vendor(17585, "Quartermaster Urgronn", 947, "Thrallmar", 1),
        Vendor(17657, "Logistics Officer Ulrike", 946, "Honor Hold", 2),
    ),
    "cenarion": (Vendor(17904, "Fedryen Swiftspear", 942, "Cenarion Expedition"),),
    "lower_city": (Vendor(21655, "Nakodu", 1011, "Lower City"),),
    "shatar": (Vendor(21432, "Almaador", 935, "The Sha'tar"),),
    "keepers": (Vendor(21643, "Alurmi", 989, "Keepers of Time"),),
    "consortium": (Vendor(20242, "Karaaz", 933, "The Consortium"),),
    "aldor_scryers": (
        Vendor(19321, "Quartermaster Endarin", 932, "The Aldor"),
        Vendor(19331, "Quartermaster Enuril", 934, "The Scryers"),
    ),
    "violet_eye": (Vendor(18255, "Apprentice Darius", 967, "The Violet Eye"),),
    "ashtongue": (Vendor(23159, "Okuno", 1012, "Ashtongue Deathsworn"),),
}


def stat(key: str, amount: int) -> Stat:
    return Stat(key, amount)


def at_least(color: str, count: int) -> Requirement:
    return Requirement(color, "at_least", count)


def more(color: str, other: str) -> Requirement:
    return Requirement(color, "more", other)


GEMS = (
    GemSpec("Tempest Skyfire Diamond", "skyfire", (stat("haste", 12), stat("attack_power", 24)), "", "Requires at least 2 Red and 2 Yellow gems.", (at_least("red", 2), at_least("yellow", 2)), "hellfire"),
    GemSpec("Veteran Earthstorm Diamond", "earthstorm", (stat("expertise", 12), stat("crit", 12)), "", "Requires at least 2 Red and 2 Blue gems.", (at_least("red", 2), at_least("blue", 2)), "hellfire"),
    GemSpec("Piercing Earthstorm Diamond", "earthstorm", (stat("armor_penetration", 12), stat("crit", 12)), "", "Requires at least 3 Red gems.", (at_least("red", 3),), "aldor_scryers"),
    GemSpec("Predator Skyfire Diamond", "skyfire", (stat("agility", 12), stat("haste", 12)), "", "Requires at least 2 Yellow and 1 Red gem.", (at_least("yellow", 2), at_least("red", 1)), "consortium"),
    GemSpec("Executioner's Earthstorm Diamond", "earthstorm", (stat("expertise", 12),), "2% increased damage to targets below 35% health", "Requires at least 2 Red and 2 Yellow gems.", (at_least("red", 2), at_least("yellow", 2)), "ashtongue", "executioner_proc"),
    GemSpec("Bloodthirsty Skyfire Diamond", "skyfire", (stat("crit", 12),), "melee critical strikes restore 100 health (8 sec. cooldown)", "Requires at least 2 Red gems.", (at_least("red", 2),), "lower_city", "bloodthirsty_proc"),
    GemSpec("Relentless Assault Diamond", "earthstorm", (stat("hit", 12), stat("attack_power", 24)), "", "Requires at least 2 Yellow and 1 Red gem.", (at_least("yellow", 2), at_least("red", 1)), "hellfire"),
    GemSpec("Quickblade Diamond", "skyfire", (stat("haste", 12),), "melee attacks have a 10% chance to grant 40 Haste Rating for 6 sec. (20 sec. cooldown)", "Requires at least 2 Yellow and 2 Red gems.", (at_least("yellow", 2), at_least("red", 2)), "consortium", "quickblade_proc"),
    GemSpec("Stormcaller's Skyfire Diamond", "skyfire", (stat("haste", 12), stat("attack_power", 24)), "", "Requires at least 1 Red, 1 Yellow, and 1 Blue gem.", (at_least("red", 1), at_least("yellow", 1), at_least("blue", 1)), "consortium"),
    GemSpec("Maelstrom Earthstorm Diamond", "earthstorm", (stat("haste", 12),), "melee critical strikes have a 10% chance to grant 40 Attack Power and 14 Spell Power for 8 sec. (20 sec. cooldown)", "Requires at least 2 Yellow and 2 Blue gems.", (at_least("yellow", 2), at_least("blue", 2)), "consortium", "maelstrom_proc"),
    GemSpec("Primal Skyfire Diamond", "skyfire", (stat("agility", 12), stat("expertise", 12)), "", "Requires at least 2 Red and 1 Yellow gem.", (at_least("red", 2), at_least("yellow", 1)), "consortium"),
    GemSpec("Elemental Fury Diamond", "skyfire", (stat("attack_power", 24), stat("spell_power", 12)), "", "Requires at least 1 Red, 1 Yellow, and 1 Blue gem.", (at_least("red", 1), at_least("yellow", 1), at_least("blue", 1)), "cenarion"),
    GemSpec("Gathering Storm Diamond", "skyfire", (stat("haste", 12),), "melee attacks have a 15% chance to grant 5 Haste Rating for 10 sec., stacking up to 3 times (3 sec. cooldown)", "Requires at least 3 Yellow gems.", (at_least("yellow", 3),), "cenarion", "gathering_proc"),
    GemSpec("Focused Skyfire Diamond", "skyfire", (stat("spell_power", 14), stat("hit", 12)), "", "Requires at least 2 Yellow gems.", (at_least("yellow", 2),), "shatar"),
    GemSpec("Temporal Skyfire Diamond", "skyfire", (stat("spell_power", 14), stat("haste", 12)), "", "Requires at least 2 Yellow and 1 Red gem.", (at_least("yellow", 2), at_least("red", 1)), "keepers"),
    GemSpec("Arcane Skyfire Diamond", "skyfire", (stat("spell_power", 14), stat("crit", 12)), "", "Requires at least 2 Red and 1 Yellow gem.", (at_least("red", 2), at_least("yellow", 1)), "shatar"),
    GemSpec("Perfected Skyfire Diamond", "skyfire", (stat("spell_power", 10), stat("hit", 10), stat("crit", 10)), "", "Requires at least 1 Red, 1 Yellow, and 1 Blue gem.", (at_least("red", 1), at_least("yellow", 1), at_least("blue", 1)), "shatar"),
    GemSpec("Netherstorm Diamond", "skyfire", (stat("haste", 12),), "spell critical strikes have a 10% chance to grant 35 Spell Power for 6 sec. (20 sec. cooldown)", "Requires at least 2 Yellow and 2 Blue gems.", (at_least("yellow", 2), at_least("blue", 2)), "shatar", "netherstorm_proc"),
    GemSpec("Leyline Diamond", "skyfire", (stat("spell_power", 14),), "casting 3 non-periodic spells within 6 sec. grants 20 Haste Rating for 8 sec.", "Requires at least 3 Yellow gems.", (at_least("yellow", 3),), "keepers", "leyline_proc"),
    GemSpec("Deep Focus Diamond", "skyfire", (stat("spell_power", 14),), "2% increased damage after standing still for 3 sec.; moving removes the bonus", "Requires at least 3 Red gems.", (at_least("red", 3),), "keepers", "deep_focus_monitor"),
    GemSpec("Spellweaver Diamond", "skyfire", (stat("spell_power", 10), stat("crit", 10), stat("haste", 10)), "", "Requires at least 2 Yellow and 1 Red gem.", (at_least("yellow", 2), at_least("red", 1)), "shatar"),
    GemSpec("Voidcaller Diamond", "earthstorm", (stat("spell_power", 14),), "2% increased periodic spell damage", "Requires more Blue gems than Yellow gems.", (more("blue", "yellow"),), "lower_city", "voidcaller_proc"),
    GemSpec("Flameheart Diamond", "skyfire", (stat("crit", 12),), "2% increased direct spell critical damage", "Requires at least 3 Red gems.", (at_least("red", 3),), "shatar", "flameheart_proc"),
    GemSpec("Benediction Earthstorm Diamond", "earthstorm", (stat("spell_power", 14), stat("mp5", 5)), "", "Requires at least 2 Blue gems.", (at_least("blue", 2),), "lower_city"),
    GemSpec("Meditative Earthstorm Diamond", "earthstorm", (stat("spirit", 12), stat("mp5", 5)), "", "Requires at least 3 Blue gems.", (at_least("blue", 3),), "cenarion"),
    GemSpec("Divine Insight Diamond", "earthstorm", (stat("intellect", 12), stat("haste", 12)), "", "Requires at least 2 Yellow and 1 Blue gem.", (at_least("yellow", 2), at_least("blue", 1)), "keepers"),
    GemSpec("Living Current Diamond", "skyfire", (stat("spell_power", 14),), "healing critical strikes have a 10% chance to grant 45 Haste Rating for 6 sec. (20 sec. cooldown)", "Requires at least 2 Blue and 2 Yellow gems.", (at_least("blue", 2), at_least("yellow", 2)), "aldor_scryers", "living_current_proc"),
    GemSpec("Overflowing Earthstorm Diamond", "earthstorm", (stat("intellect", 12),), "overhealing has a 10% chance to restore 40 mana (10 sec. cooldown)", "Requires at least 3 Blue gems.", (at_least("blue", 3),), "lower_city", "overflowing_proc"),
    GemSpec("Merciful Earthstorm Diamond", "earthstorm", (stat("spell_power", 14),), "healing a target below 35% health grants 25 Spell Power for 6 sec. (10 sec. cooldown)", "Requires at least 2 Blue and 1 Red gem.", (at_least("blue", 2), at_least("red", 1)), "lower_city", "merciful_proc"),
    GemSpec("Serene Skyfire Diamond", "skyfire", (stat("spell_power", 14), stat("spirit", 12)), "", "Requires more Blue gems than Red gems.", (more("blue", "red"),), "cenarion"),
    GemSpec("Efficient Earthstorm Diamond", "earthstorm", (stat("intellect", 12),), "1% reduced mana cost of spells", "Requires at least 1 Red, 1 Yellow, and 1 Blue gem.", (at_least("red", 1), at_least("yellow", 1), at_least("blue", 1)), "keepers", "efficient_aura"),
    GemSpec("Adamant Earthstorm Diamond", "earthstorm", (stat("defense", 12), stat("dodge", 12)), "", "Requires at least 3 Blue gems.", (at_least("blue", 3),), "cenarion"),
    GemSpec("Warden Earthstorm Diamond", "earthstorm", (stat("defense", 12), stat("expertise", 12)), "", "Requires at least 2 Blue and 1 Red gem.", (at_least("blue", 2), at_least("red", 1)), "violet_eye"),
    GemSpec("Bulwark Earthstorm Diamond", "earthstorm", (stat("defense", 12), stat("block", 12)), "", "Requires at least 2 Blue and 1 Yellow gem.", (at_least("blue", 2), at_least("yellow", 1)), "violet_eye"),
    GemSpec("Unbreakable Earthstorm Diamond", "earthstorm", (stat("stamina", 12), stat("defense", 8), stat("dodge", 8)), "", "Requires at least 3 Blue gems.", (at_least("blue", 3),), "violet_eye"),
    GemSpec("Reprisal Earthstorm Diamond", "earthstorm", (stat("expertise", 12),), "blocking an attack grants 20 Block Rating for 8 sec. (10 sec. cooldown)", "Requires at least 2 Blue and 1 Red gem.", (at_least("blue", 2), at_least("red", 1)), "violet_eye", "reprisal_proc"),
    GemSpec("Reactive Earthstorm Diamond", "earthstorm", (stat("defense", 12),), "being struck has a 10% chance to grant 120 Armor for 8 sec. (20 sec. cooldown)", "Requires at least 3 Blue gems.", (at_least("blue", 3),), "ashtongue", "reactive_proc"),
    GemSpec("Guardian Earthstorm Diamond", "earthstorm", (stat("stamina", 12),), "falling below 35% health grants 20 Dodge Rating for 6 sec. (30 sec. cooldown)", "Requires at least 3 Blue gems.", (at_least("blue", 3),), "cenarion", "guardian_proc"),
    GemSpec("Righteous Earthstorm Diamond", "earthstorm", (stat("defense", 10), stat("spell_power", 10)), "", "Requires at least 2 Blue and 1 Red gem.", (at_least("blue", 2), at_least("red", 1)), "violet_eye"),
    GemSpec("Defiant Skyfire Diamond", "skyfire", (stat("resilience", 12), stat("stamina", 12)), "", "Requires at least 2 Blue gems.", (at_least("blue", 2),), "hellfire"),
    GemSpec("Spellbreaker Diamond", "skyfire", (stat("resilience", 12), stat("spell_penetration", 15)), "", "Requires at least 2 Blue and 1 Yellow gem.", (at_least("blue", 2), at_least("yellow", 1)), "hellfire"),
    GemSpec("Unbound Skyfire Diamond", "skyfire", (stat("resilience", 12),), "5% reduced root and snare duration", "Requires at least 2 Blue and 1 Yellow gem.", (at_least("blue", 2), at_least("yellow", 1)), "aldor_scryers", "unbound_aura"),
    GemSpec("Vengeful Earthstorm Diamond", "earthstorm", (stat("resilience", 12),), "taking a critical hit grants 25 Critical Strike Rating for 8 sec. (30 sec. cooldown)", "Requires at least 2 Blue and 1 Red gem.", (at_least("blue", 2), at_least("red", 1)), "aldor_scryers", "vengeful_proc"),
    GemSpec("Tenacious Skyfire Diamond", "skyfire", (stat("stamina", 12),), "5% reduced silence duration", "Requires at least 3 Blue gems.", (at_least("blue", 3),), "hellfire", "tenacious_aura"),
    GemSpec("Equilibrium Diamond", "earthstorm", (stat("hit", 8),), "8 Critical Strike, 8 Haste, and 8 Expertise Rating", "Requires at least 1 Red, 1 Yellow, and 1 Blue gem.", (at_least("red", 1), at_least("yellow", 1), at_least("blue", 1)), "consortium", "equilibrium_aura"),
    GemSpec("Prismatic Diamond", "skyfire", (), "+6 to all primary stats", "Requires at least 2 Red, 2 Yellow, and 2 Blue gems.", (at_least("red", 2), at_least("yellow", 2), at_least("blue", 2)), "aldor_scryers", "prismatic_aura"),
    GemSpec("Unstable Skyfire Diamond", "skyfire", (stat("spell_power", 14),), "while in combat, alternates every 20 sec. between 25 Critical Strike and 25 Haste Rating", "Requires at least 1 Red, 1 Yellow, and 1 Blue gem.", (at_least("red", 1), at_least("yellow", 1), at_least("blue", 1)), "aldor_scryers", "unstable_sky_monitor"),
    GemSpec("Unstable Earthstorm Diamond", "earthstorm", (stat("attack_power", 24),), "while in combat, alternates every 20 sec. between 25 Expertise and 25 Haste Rating", "Requires at least 1 Red, 1 Yellow, and 1 Blue gem.", (at_least("red", 1), at_least("yellow", 1), at_least("blue", 1)), "ashtongue", "unstable_earth_monitor"),
    GemSpec("Soulbound Diamond", "earthstorm", (stat("stamina", 12),), "kills that yield experience or honor restore 2% health and mana", "Requires at least 1 Red, 1 Yellow, and 1 Blue gem.", (at_least("red", 1), at_least("yellow", 1), at_least("blue", 1)), "lower_city", "soulbound_proc"),
    GemSpec("Momentum Diamond", "skyfire", (stat("haste", 12),), "remaining in combat grants 3 Haste Rating every 10 sec., stacking up to 15; leaving combat clears it", "Requires at least 3 Yellow gems.", (at_least("yellow", 3),), "keepers", "momentum_monitor"),
    GemSpec("Calculated Diamond", "earthstorm", (stat("hit", 12),), "25% of Hit Rating beyond the relevant cap is converted to Critical Strike Rating", "Requires at least 2 Yellow and 1 Red gem.", (at_least("yellow", 2), at_least("red", 1)), "ashtongue", "calculated_monitor"),
)


def build_design_specs() -> tuple[DesignSpec, ...]:
    designs: list[DesignSpec] = []
    next_alternate_item_id = DESIGN_ITEM_ID_BASE + len(GEMS)
    for gem_offset, gem in enumerate(GEMS):
        for vendor_index, vendor in enumerate(VENDORS[gem.vendor_group]):
            if vendor_index == 0:
                item_id = DESIGN_ITEM_ID_BASE + gem_offset
            else:
                item_id = next_alternate_item_id
                next_alternate_item_id += 1
            designs.append(DesignSpec(item_id, gem_offset, vendor))
    return tuple(designs)


DESIGNS = build_design_specs()
DESIGN_ITEM_ID_LAST = max(design.item_id for design in DESIGNS)


def aura(amount: int, aura_type: int, misc: int = 0, trigger_key: str | None = None, amplitude: int = 0) -> SpellEffect:
    return SpellEffect(6, amount, 1, aura_type, misc, trigger_key, amplitude)


def build_spell_specs() -> tuple[SpellSpec, ...]:
    specs: list[SpellSpec] = []

    def add(spell_id: int, key: str, name: str, description: str, kind: str, duration: int,
            effects: tuple[SpellEffect, ...], **kwargs: object) -> None:
        specs.append(SpellSpec(key, spell_id, name, description, kind, duration, effects, **kwargs))

    melee = 4 | 16
    all_physical_attacks = 4 | 16 | 64 | 256
    direct_damage_spells = 65536
    healing_spells = 16384
    taken_attacks = 8 | 32 | 128 | 512
    taken_direct_spells = 131072
    all_damage_done = all_physical_attacks | direct_damage_spells

    add(600700, "executioner_proc", "Executioner's Threshold", "Increases damage dealt to targets below 35% health by 2%.", "proc", 0, (aura(1, 42, trigger_key="executioner_bonus"),), proc=ProcSpec(all_damage_done, 1, 2), script_name="spell_meta_conditional_bonus_damage")
    add(600701, "executioner_bonus", "Executioner's Bonus Damage", "Deals Physical damage equal to 2% of the triggering damage.", "damage", 0, (SpellEffect(2, 1, 6),), school_mask=1, attributes_ex3=0x20000000)
    add(600702, "bloodthirsty_proc", "Bloodthirsty Recovery", "Melee critical strikes restore 100 health. This effect cannot occur more than once every 8 sec.", "proc", 0, (aura(1, 42, trigger_key="bloodthirsty_heal"),), proc=ProcSpec(melee, 1, 2, 2, 100, 8000))
    add(600703, "bloodthirsty_heal", "Bloodthirsty Recovery", "Restores 100 health.", "heal", 0, (SpellEffect(10, 100),))
    add(600704, "quickblade_proc", "Quickblade", "Melee attacks have a 10% chance to increase Haste Rating by 40 for 6 sec. This effect cannot occur more than once every 20 sec.", "proc", 0, (aura(1, 42, trigger_key="quickblade_buff"),), proc=ProcSpec(melee, 1, 2, 0, 10, 20000))
    add(600705, "quickblade_buff", "Quickblade", "Increases Haste Rating by 40 for 6 sec.", "buff", 32, (aura(40, 189, 917504),))
    add(600706, "maelstrom_proc", "Maelstrom", "Melee critical strikes have a 10% chance to increase Attack Power by 40 and Spell Power by 14 for 8 sec. This effect cannot occur more than once every 20 sec.", "proc", 0, (aura(1, 42, trigger_key="maelstrom_buff"),), proc=ProcSpec(melee, 1, 2, 2, 10, 20000))
    add(600707, "maelstrom_buff", "Maelstrom", "Increases Attack Power by 40 and Spell Power by 14 for 8 sec.", "buff", 31, (aura(40, 99), aura(14, 13, 126), aura(14, 135)))
    add(600708, "gathering_proc", "Gathering Storm", "Melee attacks have a 15% chance to increase Haste Rating by 5 for 10 sec., stacking up to 3 times. This effect cannot occur more than once every 3 sec.", "proc", 0, (aura(1, 42, trigger_key="gathering_buff"),), proc=ProcSpec(melee, 1, 2, 0, 15, 3000))
    add(600709, "gathering_buff", "Gathering Storm", "Increases Haste Rating by 5 for 10 sec. Stacks up to 3 times.", "buff", 1, (aura(5, 189, 917504),), stack_amount=3)
    add(600710, "netherstorm_proc", "Netherstorm", "Spell critical strikes have a 10% chance to increase Spell Power by 35 for 6 sec. This effect cannot occur more than once every 20 sec.", "proc", 0, (aura(1, 42, trigger_key="netherstorm_buff"),), proc=ProcSpec(direct_damage_spells, 1, 2, 2, 10, 20000))
    add(600711, "netherstorm_buff", "Netherstorm", "Increases Spell Power by 35 for 6 sec.", "buff", 32, (aura(35, 13, 126), aura(35, 135)))
    add(600712, "leyline_proc", "Leyline Focus", "Casting 3 non-periodic spells within 6 sec. increases Haste Rating by 20 for 8 sec.", "proc", 0, (aura(1, 42, trigger_key="leyline_buff"),), proc=ProcSpec(healing_spells | direct_damage_spells, 7, 1), script_name="spell_meta_leyline")
    add(600713, "leyline_buff", "Leyline Focus", "Increases Haste Rating by 20 for 8 sec.", "buff", 31, (aura(20, 189, 917504),))
    add(600714, "deep_focus_monitor", "Deep Focus", "Standing still for 3 sec. increases all damage dealt by 2%. The bonus lasts until you move.", "periodic", 0, (aura(1, 226, amplitude=1000),), script_name="spell_meta_deep_focus")
    add(600715, "deep_focus_buff", "Deep Focus", "Increases all damage dealt by 2%. Removed when you move.", "buff", 21, (aura(2, 79, 127),), aura_interrupt_flags=8)
    add(600716, "voidcaller_proc", "Voidcaller", "Increases periodic spell damage by 2%.", "proc", 0, (aura(1, 42, trigger_key="voidcaller_bonus"),), proc=ProcSpec(262144, 1, 2), script_name="spell_meta_conditional_bonus_damage")
    add(600717, "voidcaller_bonus", "Voidcaller Bonus Damage", "Deals Shadow damage equal to 2% of the triggering periodic damage.", "damage", 0, (SpellEffect(2, 1, 6),), school_mask=32, attributes_ex3=0x20000000)
    add(600718, "flameheart_proc", "Flameheart", "Increases damage dealt by direct spell critical strikes by 2%.", "proc", 0, (aura(1, 42, trigger_key="flameheart_bonus"),), proc=ProcSpec(direct_damage_spells, 1, 2, 2), script_name="spell_meta_conditional_bonus_damage")
    add(600719, "flameheart_bonus", "Flameheart Bonus Damage", "Deals Fire damage equal to 2% of the triggering critical strike.", "damage", 0, (SpellEffect(2, 1, 6),), school_mask=4, attributes_ex3=0x20000000)
    add(600720, "living_current_proc", "Living Current", "Healing critical strikes have a 10% chance to increase Haste Rating by 45 for 6 sec. This effect cannot occur more than once every 20 sec.", "proc", 0, (aura(1, 42, trigger_key="living_current_buff"),), proc=ProcSpec(healing_spells, 2, 2, 2, 10, 20000))
    add(600721, "living_current_buff", "Living Current", "Increases Haste Rating by 45 for 6 sec.", "buff", 32, (aura(45, 189, 917504),))
    add(600722, "overflowing_proc", "Overflowing Insight", "Overhealing has a 10% chance to restore 40 mana. This effect cannot occur more than once every 10 sec.", "proc", 0, (aura(1, 42, trigger_key="overflowing_mana"),), proc=ProcSpec(healing_spells, 2, 2, 0, 10, 10000), script_name="spell_meta_overhealing")
    add(600723, "overflowing_mana", "Overflowing Insight", "Restores 40 mana.", "energize", 0, (SpellEffect(30, 40, 1, misc=0),))
    add(600724, "merciful_proc", "Merciful", "Healing a target below 35% health increases Spell Power by 25 for 6 sec. This effect cannot occur more than once every 10 sec.", "proc", 0, (aura(1, 42, trigger_key="merciful_buff"),), proc=ProcSpec(healing_spells, 2, 2, 0, 100, 10000), script_name="spell_meta_low_health_heal")
    add(600725, "merciful_buff", "Merciful", "Increases Spell Power by 25 for 6 sec.", "buff", 32, (aura(25, 13, 126), aura(25, 135)))
    add(600726, "efficient_aura", "Efficient", "Reduces the mana cost of spells by 1%.", "equip", 0, (aura(-1, 72, 127),))
    add(600727, "reprisal_proc", "Reprisal", "Blocking an attack increases Block Rating by 20 for 8 sec. This effect cannot occur more than once every 10 sec.", "proc", 0, (aura(1, 42, trigger_key="reprisal_buff"),), proc=ProcSpec(taken_attacks, 1, 0, 64, 100, 10000))
    add(600728, "reprisal_buff", "Reprisal", "Increases Block Rating by 20 for 8 sec.", "buff", 31, (aura(20, 189, 16),))
    add(600729, "reactive_proc", "Reactive Armor", "Being struck has a 10% chance to increase Armor by 120 for 8 sec. This effect cannot occur more than once every 20 sec.", "proc", 0, (aura(1, 42, trigger_key="reactive_buff"),), proc=ProcSpec(1048576, 0, 0, 0, 10, 20000))
    add(600730, "reactive_buff", "Reactive Armor", "Increases Armor by 120 for 8 sec.", "buff", 31, (aura(120, 22, 1),))
    add(600731, "guardian_proc", "Guardian", "Falling below 35% health increases Dodge Rating by 20 for 6 sec. This effect cannot occur more than once every 30 sec.", "proc", 0, (aura(1, 42, trigger_key="guardian_buff"),), proc=ProcSpec(1048576, 0, 0, 0, 100, 30000), script_name="spell_meta_guardian_threshold")
    add(600732, "guardian_buff", "Guardian", "Increases Dodge Rating by 20 for 6 sec.", "buff", 32, (aura(20, 189, 4),))
    add(600733, "unbound_aura", "Unbound", "Reduces root and snare duration by 5%.", "equip", 0, (aura(-5, 232, 11), aura(-5, 232, 7)))
    add(600734, "vengeful_proc", "Vengeful", "Taking a critical hit increases Critical Strike Rating by 25 for 8 sec. This effect cannot occur more than once every 30 sec.", "proc", 0, (aura(1, 42, trigger_key="vengeful_buff"),), proc=ProcSpec(taken_attacks | taken_direct_spells, 1, 0, 2, 100, 30000))
    add(600735, "vengeful_buff", "Vengeful", "Increases Critical Strike Rating by 25 for 8 sec.", "buff", 31, (aura(25, 189, 1792),))
    add(600736, "tenacious_aura", "Tenacious", "Reduces silence duration by 5%.", "equip", 0, (aura(-5, 232, 9),))
    add(600737, "equilibrium_aura", "Equilibrium", "Increases Critical Strike, Haste, and Expertise Rating by 8.", "equip", 0, (aura(8, 189, 1792), aura(8, 189, 917504), aura(8, 189, 8388608)))
    add(600738, "prismatic_aura", "Prismatic", "Increases all primary stats by 6.", "equip", 0, (aura(6, 29, -1),))
    add(600739, "unstable_sky_monitor", "Unstable Skyfire", "While in combat, grants 25 Critical Strike Rating for 20 sec., then 25 Haste Rating for 20 sec., alternating every 20 sec. Leaving combat removes the bonus.", "periodic", 0, (aura(1, 226, amplitude=1000),), script_name="spell_meta_unstable")
    add(600740, "unstable_sky_crit", "Unstable Skyfire: Precision", "Increases Critical Strike Rating by 25 for 20 sec., then alternates to Haste Rating.", "buff", 21, (aura(25, 189, 1792),))
    add(600741, "unstable_sky_haste", "Unstable Skyfire: Velocity", "Increases Haste Rating by 25 for 20 sec., then alternates to Critical Strike Rating.", "buff", 21, (aura(25, 189, 917504),))
    add(600742, "unstable_earth_monitor", "Unstable Earthstorm", "While in combat, grants 25 Expertise Rating for 20 sec., then 25 Haste Rating for 20 sec., alternating every 20 sec. Leaving combat removes the bonus.", "periodic", 0, (aura(1, 226, amplitude=1000),), script_name="spell_meta_unstable")
    add(600743, "unstable_earth_expertise", "Unstable Earthstorm: Precision", "Increases Expertise Rating by 25 for 20 sec., then alternates to Haste Rating.", "buff", 21, (aura(25, 189, 8388608),))
    add(600744, "unstable_earth_haste", "Unstable Earthstorm: Velocity", "Increases Haste Rating by 25 for 20 sec., then alternates to Expertise Rating.", "buff", 21, (aura(25, 189, 917504),))
    add(600745, "soulbound_proc", "Soulbound", "Kills that yield experience or honor restore 2% health and mana.", "proc", 0, (aura(1, 42, trigger_key="soulbound_restore"),), proc=ProcSpec(2, chance=100))
    add(600746, "soulbound_restore", "Soulbound", "Restores 2% health and mana.", "restore", 0, (SpellEffect(136, 2), SpellEffect(137, 2, misc=0)))
    add(600747, "momentum_monitor", "Momentum", "Every 10 sec. in combat increases Haste Rating by 3, stacking up to 5 times for a maximum of 15. Leaving combat removes all stacks.", "periodic", 0, (aura(1, 226, amplitude=1000),), script_name="spell_meta_momentum")
    add(600748, "momentum_stack", "Momentum", "Increases Haste Rating by 3 per stack, up to 5 stacks. Refreshed every 10 sec. in combat and removed when combat ends.", "buff", 21, (aura(3, 189, 917504),), stack_amount=5)
    add(600749, "calculated_monitor", "Calculated", "Every 1 sec., converts 25% of raw Hit Rating above the relevant 8% physical-special or 17% spell-hit cap into Critical Strike Rating. The calculated bonus lasts 2 sec. per refresh.", "periodic", 0, (aura(1, 226, amplitude=1000),), script_name="spell_meta_calculated")
    add(600750, "calculated_crit", "Calculated", "Increases Critical Strike Rating by 25% of Hit Rating above the relevant cap for 2 sec. Recalculated every 1 sec.", "buff", 39, (aura(1, 189, 1792),))
    return tuple(specs)


SPELLS = build_spell_specs()
CRAFT_SPELLS = tuple(
    SpellSpec(
        f"craft_{offset}",
        CRAFT_SPELL_ID_BASE + offset,
        spec.name,
        f"Cuts one {'Skyfire Diamond' if spec.family == 'skyfire' else 'Earthstorm Diamond'} into one {spec.name}.",
        "craft",
        0,
        (SpellEffect(24, 1, 1, item_type=ITEM_ID_BASE + offset),),
        reagent=25868 if spec.family == "skyfire" else 25867,
        reagent_count=1,
    )
    for offset, spec in enumerate(GEMS)
)
ALL_SPELLS = SPELLS + CRAFT_SPELLS
SPELL_IDS = {spec.key: spec.spell_id for spec in ALL_SPELLS}

EARTHSTORM_SPELL_ICON_ID = 18133
SKYFIRE_SPELL_ICON_ID = 18134

SPELL_ICON_PATHS = {
    515: "Interface\\Icons\\Ability_Rogue_SliceDice",
    562: "Interface\\Icons\\Ability_Warrior_Revenge",
    564: "Interface\\Icons\\Ability_Warrior_SavageBlow",
    1397: "Interface\\Icons\\Spell_Nature_Windfury",
    1802: "Interface\\Icons\\Spell_Holy_GreaterBlessingofKings",
    1805: "Interface\\Icons\\Spell_Holy_GreaterBlessingofWisdom",
    1871: "Interface\\Icons\\Spell_Holy_HealingFocus",
    1929: "Interface\\Icons\\Spell_Nature_HealingWay",
    1958: "Interface\\Icons\\Spell_Shadow_ConeOfSilence",
    1977: "Interface\\Icons\\Spell_Shadow_LastingAfflictions",
    1987: "Interface\\Icons\\Spell_Shadow_SoulLeech",
    2005: "Interface\\Icons\\Ability_Warrior_BloodFrenzy",
    2006: "Interface\\Icons\\Ability_Warrior_Rampage",
    2013: "Interface\\Icons\\Spell_Nature_NatureGuardian",
    2014: "Interface\\Icons\\Spell_Nature_FocusedMind",
    2015: "Interface\\Icons\\Spell_Nature_SkinofEarth",
    2018: "Interface\\Icons\\Spell_Nature_LightningOverload",
    2120: "Interface\\Icons\\Spell_Arcane_ArcanePotency",
    2121: "Interface\\Icons\\Spell_Arcane_MindMastery",
    2128: "Interface\\Icons\\Spell_Fire_Burnout",
    2138: "Interface\\Icons\\Spell_Holy_DivineIllumination",
    2213: "Interface\\Icons\\Spell_Holy_Stoicism",
    2603: "Interface\\Icons\\Spell_Nature_ElementalPrecision_2",
    2856: "Interface\\Icons\\Ability_Druid_Eclipse",
    2858: "Interface\\Icons\\Ability_Druid_PrimalPrecision",
    2982: "Interface\\Icons\\Ability_Rogue_FocusedAttacks",
    3063: "Interface\\Icons\\Spell_Shaman_StormEarthFire",
    3156: "Interface\\Icons\\Spell_Shaman_MaelstromWeapon",
    3411: "Interface\\Icons\\Ability_Hunter_FocusedAim",
    3449: "Interface\\Icons\\Ability_Druid_EclipseOrange",
    EARTHSTORM_SPELL_ICON_ID: "Interface\\Icons\\inv_misc_gem_diamond_06",
    SKYFIRE_SPELL_ICON_ID: "Interface\\Icons\\inv_misc_gem_diamond_07",
}

SUPPORT_SPELL_ICON_IDS = {
    "executioner_proc": 564,
    "executioner_bonus": 564,
    "bloodthirsty_proc": 2005,
    "bloodthirsty_heal": 2005,
    "quickblade_proc": 515,
    "quickblade_buff": 515,
    "maelstrom_proc": 3156,
    "maelstrom_buff": 3156,
    "gathering_proc": 2018,
    "gathering_buff": 2018,
    "netherstorm_proc": 2120,
    "netherstorm_buff": 2120,
    "leyline_proc": 2121,
    "leyline_buff": 2121,
    "deep_focus_monitor": 2014,
    "deep_focus_buff": 2014,
    "voidcaller_proc": 1977,
    "voidcaller_bonus": 1977,
    "flameheart_proc": 2128,
    "flameheart_bonus": 2128,
    "living_current_proc": 1929,
    "living_current_buff": 1929,
    "overflowing_proc": 2138,
    "overflowing_mana": 2138,
    "merciful_proc": 1871,
    "merciful_buff": 1871,
    "efficient_aura": 1805,
    "reprisal_proc": 562,
    "reprisal_buff": 562,
    "reactive_proc": 2015,
    "reactive_buff": 2015,
    "guardian_proc": 2013,
    "guardian_buff": 2013,
    "unbound_aura": 2213,
    "vengeful_proc": 2006,
    "vengeful_buff": 2006,
    "tenacious_aura": 1958,
    "equilibrium_aura": 2603,
    "prismatic_aura": 1802,
    "unstable_sky_monitor": 2856,
    "unstable_sky_crit": 3449,
    "unstable_sky_haste": 2856,
    "unstable_earth_monitor": 3063,
    "unstable_earth_expertise": 2858,
    "unstable_earth_haste": 1397,
    "soulbound_proc": 1987,
    "soulbound_restore": 1987,
    "momentum_monitor": 2982,
    "momentum_stack": 2982,
    "calculated_monitor": 3411,
    "calculated_crit": 3411,
}


def spell_icon_id(spec: SpellSpec) -> int:
    if spec.kind == "craft":
        return SKYFIRE_SPELL_ICON_ID if spec.reagent == 25868 else EARTHSTORM_SPELL_ICON_ID
    return SUPPORT_SPELL_ICON_IDS[spec.key]


def spell_donor_id(spec: SpellSpec) -> int:
    if spec.kind != "craft":
        return 39958
    return 32871 if spec.reagent == 25868 else 32866


class Wdbc:
    def __init__(self, path: Path) -> None:
        self.path = path
        data = path.read_bytes()
        magic, record_count, field_count, record_size, string_size = WDBC_HEADER.unpack_from(data)
        if magic != b"WDBC":
            raise ValueError(f"{path} has unsupported magic {magic!r}")
        expected_size = 20 + record_count * record_size + string_size
        if len(data) != expected_size:
            raise ValueError(f"{path} size mismatch: expected {expected_size}, got {len(data)}")
        self.field_count = field_count
        self.record_size = record_size
        self.records = [
            bytearray(data[20 + i * record_size:20 + (i + 1) * record_size])
            for i in range(record_count)
        ]
        self.string_block = bytearray(data[20 + record_count * record_size:])
        self.original_record_count = record_count
        self.original_records = bytes(data[20:20 + record_count * record_size])
        self.original_string_block = bytes(self.string_block)

    def ids(self) -> set[int]:
        return {struct.unpack_from("<I", record, 0)[0] for record in self.records}

    def index(self) -> dict[int, int]:
        return {struct.unpack_from("<I", record, 0)[0]: i for i, record in enumerate(self.records)}

    def clone(self, donor_id: int) -> int:
        donor_index = self.index().get(donor_id)
        if donor_index is None:
            raise KeyError(f"{self.path.name}: missing donor ID {donor_id}")
        self.records.append(bytearray(self.records[donor_index]))
        return len(self.records) - 1

    def append_zeroed(self) -> int:
        self.records.append(bytearray(self.record_size))
        return len(self.records) - 1

    def set_u32(self, record_index: int, field_index: int, value: int) -> None:
        struct.pack_into("<I", self.records[record_index], field_index * 4, value & 0xFFFFFFFF)

    def get_u32(self, record_index: int, field_index: int) -> int:
        return struct.unpack_from("<I", self.records[record_index], field_index * 4)[0]

    def set_f32(self, record_index: int, field_index: int, value: float) -> None:
        struct.pack_into("<f", self.records[record_index], field_index * 4, value)

    def set_string(self, record_index: int, field_index: int, value: str) -> None:
        encoded = value.encode("utf-8") + b"\0"
        offset = len(self.string_block)
        self.string_block.extend(encoded)
        self.set_u32(record_index, field_index, offset)

    def write(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        payload = b"".join(bytes(record) for record in self.records)
        header = WDBC_HEADER.pack(b"WDBC", len(self.records), self.field_count, self.record_size, len(self.string_block))
        path.write_bytes(header + payload + bytes(self.string_block))

    def validate_preserved_prefix(self) -> None:
        current = b"".join(bytes(record) for record in self.records[:self.original_record_count])
        if current != self.original_records:
            raise ValueError(f"{self.path.name}: an original record changed")
        if not bytes(self.string_block).startswith(self.original_string_block):
            raise ValueError(f"{self.path.name}: original string block was not preserved")


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest().upper()


def parse_sql_tuple(line: str) -> list[object]:
    text = line.strip()
    if text.endswith(",") or text.endswith(";"):
        text = text[:-1].rstrip()
    text = text[1:-1]
    values: list[object] = []
    cursor = 0
    while cursor < len(text):
        while cursor < len(text) and text[cursor].isspace():
            cursor += 1
        if text[cursor] == "'":
            cursor += 1
            out: list[str] = []
            while cursor < len(text):
                char = text[cursor]
                if char == "'":
                    cursor += 1
                    break
                if char == "\\":
                    cursor += 1
                    escape = text[cursor]
                    out.append({"0": "\0", "n": "\n", "r": "\r", "t": "\t", "Z": "\x1a"}.get(escape, escape))
                    cursor += 1
                    continue
                out.append(char)
                cursor += 1
            values.append("".join(out))
        else:
            start = cursor
            while cursor < len(text) and text[cursor] != ",":
                cursor += 1
            token = text[start:cursor].strip()
            values.append(None if token.upper() == "NULL" else SqlRaw(token))
        while cursor < len(text) and text[cursor].isspace():
            cursor += 1
        if cursor < len(text):
            cursor += 1
    return values


def sql_literal(value: object) -> str:
    if value is None:
        return "NULL"
    if isinstance(value, SqlRaw):
        return value.text
    escaped = str(value).replace("\\", "\\\\").replace("'", "\\'").replace("\n", "\\n")
    return f"'{escaped}'"


def find_insert_columns(path: Path, table_name: str) -> list[str]:
    prefix = f"INSERT INTO `{table_name}` ("
    with path.open("r", encoding="utf-8-sig") as handle:
        for line in handle:
            if line.startswith(prefix):
                columns_text = line[len(prefix):].split(") VALUES", 1)[0]
                return [part.strip().strip("`") for part in columns_text.split(",")]
    raise ValueError(f"{path}: no INSERT header for {table_name}")


def find_rows(path: Path, ids: Iterable[int]) -> dict[int, list[object]]:
    wanted = set(ids)
    found: dict[int, list[object]] = {}
    with path.open("r", encoding="utf-8-sig") as handle:
        for line in handle:
            stripped = line.lstrip()
            if not stripped.startswith("("):
                continue
            comma = stripped.find(",")
            try:
                row_id = int(stripped[1:comma])
            except ValueError:
                continue
            if row_id in wanted:
                found[row_id] = parse_sql_tuple(stripped)
                if found.keys() == wanted:
                    break
    missing = wanted - found.keys()
    if missing:
        raise ValueError(f"{path}: missing rows {sorted(missing)}")
    return found


def read_ids(path: Path) -> set[int]:
    ids: set[int] = set()
    with path.open("r", encoding="utf-8-sig") as handle:
        for line in handle:
            stripped = line.lstrip()
            if not stripped.startswith("("):
                continue
            comma = stripped.find(",")
            if comma > 1 and stripped[1:comma].isdigit():
                ids.add(int(stripped[1:comma]))
    return ids


def set_column(row: list[object], columns: list[str], name: str, value: object) -> None:
    row[columns.index(name)] = SqlRaw(str(value)) if isinstance(value, (int, float)) else value


def emit_insert(table: str, columns: list[str], rows: list[list[object]]) -> str:
    column_sql = ", ".join(f"`{column}`" for column in columns)
    values = ["(" + ", ".join(sql_literal(value) for value in row) + ")" for row in rows]
    return f"INSERT INTO `{table}` ({column_sql}) VALUES\n" + ",\n".join(values) + ";\n"


def stats_text(stats: tuple[Stat, ...]) -> str:
    return " and ".join(f"+{entry.amount} {STAT_LABELS[entry.key]}" for entry in stats)


def enchant_text(spec: GemSpec) -> str:
    chunks = [value for value in (stats_text(spec.stats), spec.special) if value]
    return " and ".join(chunks)


def build_item_rows(item_dump: Path) -> tuple[list[str], list[list[object]]]:
    columns = find_insert_columns(item_dump, "item_template")
    if len(columns) != ITEM_TEMPLATE_COLUMNS_EXPECTED:
        raise ValueError(f"item_template column count is {len(columns)}, expected {ITEM_TEMPLATE_COLUMNS_EXPECTED}")
    donors = find_rows(item_dump, (25890, 25896, 25907))
    rows: list[list[object]] = []
    for offset, spec in enumerate(GEMS):
        donor_id = 25890 if spec.family == "skyfire" else 25896
        row = list(donors[donor_id])
        overrides = {
            "entry": ITEM_ID_BASE + offset,
            "name": spec.name,
            "displayid": 39205 if spec.family == "skyfire" else 39203,
            "Quality": 4,
            "Flags": 4096,
            "BuyCount": 1,
            "BuyPrice": BUY_PRICE,
            "SellPrice": SELL_PRICE,
            "ItemLevel": 141,
            "RequiredLevel": 0,
            "RequiredReputationFaction": 0,
            "RequiredReputationRank": 0,
            "maxcount": 0,
            "stackable": 1,
            "bonding": 0,
            "description": "Only fits in a meta gem slot.",
            "GemProperties": GEM_PROPERTY_ID_BASE + offset,
            "VerifiedBuild": 0,
        }
        for name, value in overrides.items():
            set_column(row, columns, name, value)
        rows.append(row)

    for design_spec in sorted(DESIGNS, key=lambda entry: entry.item_id):
        spec = GEMS[design_spec.gem_offset]
        design = list(donors[25907])
        design_overrides = {
            "entry": design_spec.item_id,
            "name": f"Design: {spec.name}",
            "displayid": 6270,
            "Quality": 4,
            "Flags": 64,
            "BuyCount": 1,
            "BuyPrice": BUY_PRICE,
            "SellPrice": SELL_PRICE,
            "ItemLevel": 73,
            "RequiredLevel": 0,
            "RequiredSkill": 755,
            "RequiredSkillRank": 365,
            "RequiredReputationFaction": design_spec.vendor.faction,
            "RequiredReputationRank": EXALTED_REPUTATION_RANK,
            "FlagsExtra": design_spec.vendor.flags_extra,
            "maxcount": 0,
            "stackable": 1,
            "spellid_1": 483,
            "spelltrigger_1": 0,
            "spellcharges_1": -1,
            "spellid_2": CRAFT_SPELL_ID_BASE + design_spec.gem_offset,
            "spelltrigger_2": 6,
            "spellcharges_2": 0,
            "bonding": 1,
            "description": f"Teaches you how to cut a {spec.name}.",
            "GemProperties": 0,
            "VerifiedBuild": 0,
        }
        for name, value in design_overrides.items():
            set_column(design, columns, name, value)
        rows.append(design)
    return columns, rows


def validate_item_rows(columns: list[str], rows: list[list[object]]) -> None:
    expected_count = len(GEMS) + len(DESIGNS)
    if len(rows) != expected_count:
        raise ValueError(f"item SQL row count is {len(rows)}, expected {expected_count}")

    def value(row: list[object], column: str) -> str:
        entry = row[columns.index(column)]
        return entry.text if isinstance(entry, SqlRaw) else str(entry)

    rows_by_id = {int(value(row, "entry")): row for row in rows}
    expected_ids = set(range(ITEM_ID_BASE, ITEM_ID_BASE + len(GEMS))) | {
        design.item_id for design in DESIGNS
    }
    if set(rows_by_id) != expected_ids:
        raise ValueError("custom item SQL IDs do not match the gem and faction-specific design allocations")

    for offset in range(len(GEMS)):
        item_id = ITEM_ID_BASE + offset
        if value(rows_by_id[item_id], "RequiredLevel") != "0":
            raise ValueError(f"finished gem {item_id} must not have a required character level")

    for design in DESIGNS:
        row = rows_by_id[design.item_id]
        expected = {
            "RequiredLevel": "0",
            "RequiredSkill": "755",
            "RequiredSkillRank": "365",
            "RequiredReputationFaction": str(design.vendor.faction),
            "RequiredReputationRank": str(EXALTED_REPUTATION_RANK),
            "FlagsExtra": str(design.vendor.flags_extra),
            "spellid_2": str(CRAFT_SPELL_ID_BASE + design.gem_offset),
            "spelltrigger_2": "6",
        }
        for column, expected_value in expected.items():
            actual = value(row, column)
            if actual != expected_value:
                raise ValueError(
                    f"design {design.item_id} {column} is {actual!r}, expected {expected_value!r}"
                )


FLOAT_SPELL_FIELDS = set(range(77, 80)) | set(range(101, 104)) | set(range(119, 122)) | set(range(216, 219)) | set(range(229, 232)) | {47}


def spell_overrides(spec: SpellSpec) -> dict[int, int | float | str]:
    attributes = 448 if spec.kind in {"proc", "periodic"} else 192 if spec.kind == "equip" else 65568 if spec.kind == "craft" else 0
    values: dict[int, int | float | str] = {
        0: spec.spell_id,
        1: 1154 if spec.kind == "craft" else 0,
        4: attributes,
        5: 1024 if spec.kind == "craft" else 0,
        6: 0,
        7: spec.attributes_ex3,
        8: 0,
        9: 0,
        10: 0,
        11: 0,
        28: 35 if spec.kind == "craft" else 1,
        29: 0,
        30: 0,
        31: 15 if spec.kind == "craft" else 0,
        32: spec.aura_interrupt_flags,
        33: 0,
        34: 0,
        35: 101 if spec.kind == "craft" else 100,
        36: 0,
        37: 0,
        38: 0,
        39: 0,
        40: spec.duration,
        41: 0,
        42: 0,
        43: 0,
        44: 0,
        45: 0,
        46: 12 if spec.kind == "damage" else 1,
        47: 0.0,
        48: 0,
        49: spec.stack_amount,
        50: 20824 if spec.kind == "craft" else 0,
        51: 0,
        68: -1,
        69: 0,
        70: 0,
        131: 7373 if spec.kind == "craft" else 0,
        132: 0,
        133: spell_icon_id(spec),
        134: 0,
        135: 0,
        136: spec.name,
        170: spec.description,
        187: spec.description,
        204: 0,
        205: 0,
        206: 0,
        207: 0,
        208: 0,
        209: 0,
        210: 0,
        211: 0,
        212: 0,
        213: 0,
        214: 0,
        215: 0,
        219: 0,
        220: 0,
        221: 0,
        222: 0,
        223: 0,
        224: 0,
        225: 1 if spec.kind == "craft" else spec.school_mask,
        226: 0,
        227: 0,
        228: 0,
        232: 0,
        233: 0,
    }
    for index in range(52, 68):
        values[index] = 0
    for index in range(71, 131):
        values[index] = 0.0 if index in FLOAT_SPELL_FIELDS else 0
    for index in range(137, 204):
        values[index] = "" if index in set(range(137, 145)) | set(range(153, 162)) | set(range(171, 179)) | set(range(188, 196)) else 0
    values[136] = spec.name
    values[152] = 16712190
    values[169] = 16712172
    values[170] = spec.description
    values[186] = 16712188
    values[187] = spec.description
    values[203] = 16712188
    for index in range(216, 219):
        values[index] = 1.0
    for index in range(229, 232):
        values[index] = 0.0
    for effect_index, effect in enumerate(spec.effects):
        values[71 + effect_index] = effect.effect
        values[80 + effect_index] = effect.amount - 1
        values[86 + effect_index] = effect.target
        values[95 + effect_index] = effect.aura
        values[98 + effect_index] = effect.amplitude
        values[110 + effect_index] = effect.misc
        values[116 + effect_index] = SPELL_IDS[effect.trigger_key] if effect.trigger_key else 0
        values[107 + effect_index] = effect.item_type
    if spec.kind == "craft":
        values[52] = spec.reagent
        values[60] = spec.reagent_count
        values[74] = 1
    return values


def apply_spell_dbc_overrides(table: Wdbc, row_index: int, values: dict[int, int | float | str]) -> None:
    for index, value in values.items():
        if isinstance(value, str):
            if value:
                table.set_string(row_index, index, value)
            else:
                table.set_u32(row_index, index, 0)
        elif index in FLOAT_SPELL_FIELDS:
            table.set_f32(row_index, index, float(value))
        else:
            table.set_u32(row_index, index, int(value))


def build_spell_rows(spell_dump: Path) -> tuple[list[str], list[list[object]]]:
    columns = find_insert_columns(spell_dump, "spell")
    if len(columns) != SPELL_COLUMNS_EXPECTED:
        raise ValueError(f"spell column count is {len(columns)}, expected {SPELL_COLUMNS_EXPECTED}")
    donors = find_rows(spell_dump, (32866, 32871, 39958))
    rows: list[list[object]] = []
    for spec in ALL_SPELLS:
        row = list(donors[spell_donor_id(spec)])
        for index, value in spell_overrides(spec).items():
            row[index] = value if isinstance(value, str) else SqlRaw(str(value))
        rows.append(row)
    return columns, rows


def validate_spell_rows(columns: list[str], rows: list[list[object]]) -> None:
    if len(rows) != len(ALL_SPELLS):
        raise ValueError(f"spell SQL row count is {len(rows)}, expected {len(ALL_SPELLS)}")

    required_columns = ("ID", "PowerType", "SpellIconID", "SpellName0", "SpellDescription0", "SpellToolTip0")
    indexes = {name: columns.index(name) for name in required_columns}
    duration_text = {1: "10 sec.", 31: "8 sec.", 32: "6 sec.", 39: "2 sec."}
    spells_by_key = {spec.key: spec for spec in ALL_SPELLS}
    for spec, row in zip(ALL_SPELLS, rows, strict=True):
        expected = {
            "ID": str(spec.spell_id),
            "PowerType": "0",
            "SpellIconID": str(spell_icon_id(spec)),
            "SpellName0": spec.name,
            "SpellDescription0": spec.description,
            "SpellToolTip0": spec.description,
        }
        for column, value in expected.items():
            actual = row[indexes[column]]
            if isinstance(actual, SqlRaw):
                actual = actual.text
            if actual != value:
                raise ValueError(f"spell {spec.spell_id} {column} is {actual!r}, expected {value!r}")

        if spec.kind == "craft":
            craft_expected = {
                "Category": "1154",
                "Attributes": "65568",
                "AttributesEx": "1024",
                "CastingTimeIndex": "35",
                "InterruptFlags": "15",
                "ProcChance": "101",
                "Totem1": "20824",
                "Reagent1": str(spec.reagent),
                "ReagentCount1": str(spec.reagent_count),
                "EquippedItemClass": "-1",
                "Effect1": "24",
                "EffectDieSides1": "1",
                "EffectImplicitTargetA1": "1",
                "EffectItemType1": str(spec.effects[0].item_type),
                "SpellVisual1": "7373",
                "SchoolMask": "1",
            }
            for column, expected_value in craft_expected.items():
                actual = row[columns.index(column)]
                if isinstance(actual, SqlRaw):
                    actual = actual.text
                if actual != expected_value:
                    raise ValueError(
                        f"craft spell {spec.spell_id} {column} is {actual!r}, expected {expected_value!r}"
                    )

        required_fragments: set[str] = set()
        if spec.kind == "buff" and spec.duration in duration_text:
            required_fragments.add(duration_text[spec.duration])
        if spec.proc:
            if spec.proc.chance != 100:
                required_fragments.add(f"{spec.proc.chance:g}%")
            if spec.proc.cooldown:
                required_fragments.add(f"{spec.proc.cooldown // 1000} sec.")
            for effect in spec.effects:
                if not effect.trigger_key:
                    continue
                triggered = spells_by_key[effect.trigger_key]
                if triggered.kind == "buff" and triggered.duration in duration_text:
                    required_fragments.add(duration_text[triggered.duration])
        missing = sorted(fragment for fragment in required_fragments if fragment not in spec.description)
        if missing:
            raise ValueError(f"spell {spec.spell_id} description is missing {missing}: {spec.description!r}")


def validate_proc_specs() -> None:
    for spec in SPELLS:
        proc = spec.proc
        if not proc:
            continue
        if proc.spell_type and not proc.flags & PROC_FLAGS_USING_SPELL_TYPE_MASK:
            raise ValueError(
                f"spell {spec.spell_id} defines SpellTypeMask {proc.spell_type}, "
                f"but ProcFlags {proc.flags} will not use it"
            )
        requires_phase = bool(proc.flags & PROC_FLAGS_REQUIRING_SPELL_PHASE_MASK)
        if proc.phase and not requires_phase:
            raise ValueError(
                f"spell {spec.spell_id} defines SpellPhaseMask {proc.phase}, "
                f"but ProcFlags {proc.flags} will not use it"
            )
        if not proc.phase and requires_phase:
            raise ValueError(
                f"spell {spec.spell_id} requires SpellPhaseMask for ProcFlags {proc.flags}"
            )


def validate_spell_icons(spell_icon_path: Path) -> None:
    support_keys = {spec.key for spec in SPELLS}
    mapped_keys = set(SUPPORT_SPELL_ICON_IDS)
    if mapped_keys != support_keys:
        raise ValueError(
            f"support spell icon map mismatch; missing={sorted(support_keys - mapped_keys)}, "
            f"extra={sorted(mapped_keys - support_keys)}"
        )

    table = Wdbc(spell_icon_path)
    if (table.field_count, table.record_size) != (2, 8):
        raise ValueError(f"SpellIcon.dbc layout {(table.field_count, table.record_size)} != (2, 8)")
    icon_indexes = table.index()
    for icon_id in sorted({spell_icon_id(spec) for spec in ALL_SPELLS}):
        row_index = icon_indexes.get(icon_id)
        if row_index is None:
            raise ValueError(f"SpellIcon.dbc is missing icon ID {icon_id}")
        offset = table.get_u32(row_index, 1)
        end = table.string_block.find(b"\0", offset)
        actual_path = bytes(table.string_block[offset:end]).decode("utf-8")
        expected_path = SPELL_ICON_PATHS[icon_id]
        if actual_path.lower() != expected_path.lower():
            raise ValueError(f"SpellIcon {icon_id} path is {actual_path!r}, expected {expected_path!r}")


def append_condition(table: Wdbc, condition_id: int, requirements: tuple[Requirement, ...]) -> None:
    index = table.append_zeroed()
    record = table.records[index]
    struct.pack_into("<I", record, 0, condition_id)
    for offset, requirement in enumerate(requirements):
        record[4 + offset] = COLOR_IDS[requirement.color]
        record[29 + offset] = COMPARATORS[requirement.comparator]
        if isinstance(requirement.value, str):
            record[34 + offset] = COLOR_IDS[requirement.value]
        else:
            struct.pack_into("<I", record, 39 + offset * 4, requirement.value)
        record[59 + offset] = 1 if offset + 1 < len(requirements) else 0


def build_dbcs(dbc_dir: Path, output_dir: Path) -> dict[str, dict[str, object]]:
    tables = {
        "Spell.dbc": Wdbc(dbc_dir / "Spell.dbc"),
        "SpellItemEnchantment.dbc": Wdbc(dbc_dir / "SpellItemEnchantment.dbc"),
        "SpellItemEnchantmentCondition.dbc": Wdbc(dbc_dir / "SpellItemEnchantmentCondition.dbc"),
        "GemProperties.dbc": Wdbc(dbc_dir / "GemProperties.dbc"),
        "Item.dbc": Wdbc(dbc_dir / "Item.dbc"),
        "SkillLineAbility.dbc": Wdbc(dbc_dir / "SkillLineAbility.dbc"),
    }
    expected = {
        "Spell.dbc": (234, 936),
        "SpellItemEnchantment.dbc": (38, 152),
        "SpellItemEnchantmentCondition.dbc": (31, 64),
        "GemProperties.dbc": (5, 20),
        "Item.dbc": (8, 32),
        "SkillLineAbility.dbc": (14, 56),
    }
    for name, table in tables.items():
        if (table.field_count, table.record_size) != expected[name]:
            raise ValueError(f"{name} layout {(table.field_count, table.record_size)} != {expected[name]}")

    allocations = {
        "Spell.dbc": tuple(range(AURA_SPELL_ID_FIRST, AURA_SPELL_ID_LAST + 1)) + tuple(range(CRAFT_SPELL_ID_BASE, CRAFT_SPELL_ID_LAST + 1)),
        "SpellItemEnchantment.dbc": range(ENCHANT_ID_BASE, ENCHANT_ID_BASE + len(GEMS)),
        "SpellItemEnchantmentCondition.dbc": range(CONDITION_ID_BASE, CONDITION_ID_BASE + len(GEMS)),
        "GemProperties.dbc": range(GEM_PROPERTY_ID_BASE, GEM_PROPERTY_ID_BASE + len(GEMS)),
        "Item.dbc": tuple(range(ITEM_ID_BASE, ITEM_ID_BASE + len(GEMS))) + tuple(
            design.item_id for design in DESIGNS
        ),
        "SkillLineAbility.dbc": range(SKILL_LINE_ABILITY_ID_BASE, SKILL_LINE_ABILITY_ID_BASE + len(GEMS)),
    }
    for name, ids in allocations.items():
        collisions = tables[name].ids().intersection(ids)
        if collisions:
            raise ValueError(f"{name} ID collisions: {sorted(collisions)}")

    spell = tables["Spell.dbc"]
    for spec in ALL_SPELLS:
        row_index = spell.clone(spell_donor_id(spec))
        apply_spell_dbc_overrides(spell, row_index, spell_overrides(spec))

    enchant = tables["SpellItemEnchantment.dbc"]
    conditions = tables["SpellItemEnchantmentCondition.dbc"]
    gem_properties = tables["GemProperties.dbc"]
    items = tables["Item.dbc"]
    skill_line_ability = tables["SkillLineAbility.dbc"]
    for offset, spec in enumerate(GEMS):
        item_id = ITEM_ID_BASE + offset
        enchant_id = ENCHANT_ID_BASE + offset
        condition_id = CONDITION_ID_BASE + offset
        gem_property_id = GEM_PROPERTY_ID_BASE + offset

        item_row = items.clone(25890 if spec.family == "skyfire" else 25896)
        items.set_u32(item_row, 0, item_id)
        items.set_u32(item_row, 5, 39205 if spec.family == "skyfire" else 39203)

        skill_row = skill_line_ability.clone(14931)
        for field, value in enumerate((
            SKILL_LINE_ABILITY_ID_BASE + offset,
            755,
            CRAFT_SPELL_ID_BASE + offset,
            0,
            0,
            0,
            0,
            1,
            0,
            0,
            380,
            375,
            0,
            0,
        )):
            skill_line_ability.set_u32(skill_row, field, value)

        gem_row = gem_properties.append_zeroed()
        for field, value in enumerate((gem_property_id, enchant_id, 0, 0, 1)):
            gem_properties.set_u32(gem_row, field, value)

        append_condition(conditions, condition_id, spec.requirements)

        enchant_row = enchant.clone(2827)
        enchant.set_u32(enchant_row, 0, enchant_id)
        effects: list[tuple[int, int, int]] = [(5, entry.amount, STAT_IDS[entry.key]) for entry in spec.stats]
        if spec.spell_key:
            effects.append((3, 0, SPELL_IDS[spec.spell_key]))
        if len(effects) > 3:
            raise ValueError(f"{spec.name} has {len(effects)} enchant effects")
        for effect_index in range(3):
            effect_type, amount, argument = effects[effect_index] if effect_index < len(effects) else (0, 0, 0)
            enchant.set_u32(enchant_row, 2 + effect_index, effect_type)
            enchant.set_u32(enchant_row, 5 + effect_index, amount)
            enchant.set_u32(enchant_row, 8 + effect_index, amount)
            enchant.set_u32(enchant_row, 11 + effect_index, argument)
        enchant.set_string(enchant_row, 14, enchant_text(spec))
        for field in range(15, 30):
            enchant.set_u32(enchant_row, field, 0)
        enchant.set_u32(enchant_row, 31, 0)
        enchant.set_u32(enchant_row, 32, 0)
        enchant.set_u32(enchant_row, 33, item_id)
        enchant.set_u32(enchant_row, 34, condition_id)
        enchant.set_u32(enchant_row, 35, 0)
        enchant.set_u32(enchant_row, 36, 0)
        enchant.set_u32(enchant_row, 37, 0)

    for design in sorted(DESIGNS, key=lambda entry: entry.item_id):
        design_row = items.clone(25907)
        items.set_u32(design_row, 0, design.item_id)
        items.set_u32(design_row, 5, 6270)

    spell_indexes = spell.index()
    for spec in ALL_SPELLS:
        row_index = spell_indexes[spec.spell_id]
        if spell.get_u32(row_index, 133) != spell_icon_id(spec):
            raise ValueError(f"Spell.dbc spell {spec.spell_id} has the wrong icon")
        if spec.kind != "craft":
            continue
        craft_expected = {
            1: 1154,
            4: 65568,
            5: 1024,
            28: 35,
            31: 15,
            35: 101,
            46: 1,
            50: 20824,
            52: spec.reagent,
            60: spec.reagent_count,
            68: 0xFFFFFFFF,
            71: 24,
            74: 1,
            80: 0,
            86: 1,
            107: spec.effects[0].item_type,
            131: 7373,
            133: spell_icon_id(spec),
            152: 16712190,
            169: 16712172,
            186: 16712188,
            203: 16712188,
            225: 1,
        }
        for field, expected_value in craft_expected.items():
            actual = spell.get_u32(row_index, field)
            if actual != expected_value:
                raise ValueError(
                    f"Spell.dbc craft spell {spec.spell_id} field {field} is {actual}, expected {expected_value}"
                )

    skill_indexes = skill_line_ability.index()
    for offset in range(len(GEMS)):
        expected = (
            SKILL_LINE_ABILITY_ID_BASE + offset,
            755,
            CRAFT_SPELL_ID_BASE + offset,
            0,
            0,
            0,
            0,
            1,
            0,
            0,
            380,
            375,
            0,
            0,
        )
        row_index = skill_indexes[expected[0]]
        actual = tuple(skill_line_ability.get_u32(row_index, field) for field in range(14))
        if actual != expected:
            raise ValueError(f"SkillLineAbility.dbc row {expected[0]} is {actual}, expected {expected}")

    for table in tables.values():
        table.validate_preserved_prefix()

    client_dir = output_dir / "client" / "DBFilesClient"
    server_dir = output_dir / "server" / "dbc"
    validation: dict[str, dict[str, object]] = {}
    for name, table in tables.items():
        client_path = client_dir / name
        server_path = server_dir / name
        table.write(client_path)
        server_path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(client_path, server_path)
        if sha256(client_path) != sha256(server_path):
            raise ValueError(f"client/server {name} copies differ")
        validation[name] = {
            "source_records": table.original_record_count,
            "output_records": len(table.records),
            "added_records": len(table.records) - table.original_record_count,
            "field_count": table.field_count,
            "record_size": table.record_size,
            "sha256": sha256(client_path),
            "original_prefix_preserved": True,
        }
    return validation


def raw_row(*values: object) -> list[object]:
    return [SqlRaw(str(value)) if isinstance(value, (int, float)) else value for value in values]


def write_world_sql(path: Path, item_columns: list[str], item_rows: list[list[object]], input_hashes: dict[str, str]) -> None:
    vendor_columns = ["entry", "slot", "item", "maxcount", "incrtime", "ExtendedCost", "VerifiedBuild"]
    proc_columns = ["SpellId", "SchoolMask", "SpellFamilyName", "SpellFamilyMask0", "SpellFamilyMask1", "SpellFamilyMask2", "ProcFlags", "SpellTypeMask", "SpellPhaseMask", "HitMask", "AttributesMask", "DisableEffectsMask", "ProcsPerMinute", "Chance", "Cooldown", "Charges"]
    script_columns = ["spell_id", "ScriptName"]

    vendor_rows: list[list[object]] = []
    for design in DESIGNS:
        vendor_rows.append(raw_row(design.vendor.entry, 0, design.item_id, 0, 0, 0, 0))

    proc_rows = [
        raw_row(spec.spell_id, 0, 0, 0, 0, 0, spec.proc.flags, spec.proc.spell_type, spec.proc.phase,
                spec.proc.hit_mask, 0, 0, 0, spec.proc.chance, spec.proc.cooldown, 0)
        for spec in SPELLS if spec.proc
    ]
    script_rows = [raw_row(spec.spell_id, spec.script_name) for spec in SPELLS if spec.script_name]

    text = (
        "-- Custom TBC reputation meta gems. Runtime spell/enchant/gem records are supplied by the packaged DBCs.\n"
        f"-- item_template snapshot SHA-256: {input_hashes['item_template']}\n"
        f"-- npc_vendor snapshot SHA-256: {input_hashes['npc_vendor']}\n\n"
        + emit_insert("item_template", item_columns, item_rows).replace("INSERT INTO", "REPLACE INTO", 1)
        + f"\nDELETE FROM `npc_vendor` WHERE `item` BETWEEN {DESIGN_ITEM_ID_BASE} AND {DESIGN_ITEM_ID_LAST};\n"
        + emit_insert("npc_vendor", vendor_columns, vendor_rows)
        + f"\nDELETE FROM `conditions` WHERE `SourceTypeOrReferenceId` = 23 AND `SourceEntry` BETWEEN {DESIGN_ITEM_ID_BASE} AND {DESIGN_ITEM_ID_LAST};\n"
        + f"\nDELETE FROM `spell_proc` WHERE `SpellId` BETWEEN {AURA_SPELL_ID_FIRST} AND {AURA_SPELL_ID_LAST};\n"
        + emit_insert("spell_proc", proc_columns, proc_rows)
        + f"\nDELETE FROM `spell_script_names` WHERE `spell_id` BETWEEN {AURA_SPELL_ID_FIRST} AND {AURA_SPELL_ID_LAST};\n"
        + emit_insert("spell_script_names", script_columns, script_rows)
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


def write_spell_sql(path: Path, columns: list[str], rows: list[list[object]], input_hash: str) -> None:
    text = (
        "-- Spell-editor source rows for the custom TBC reputation meta gems.\n"
        "-- Worldserver runtime uses the packaged Spell.dbc; do not import this into acore_world.\n"
        f"-- spell snapshot SHA-256: {input_hash}\n\n"
        f"DELETE FROM `spell` WHERE `ID` BETWEEN {AURA_SPELL_ID_FIRST} AND {AURA_SPELL_ID_LAST};\n"
        f"DELETE FROM `spell` WHERE `ID` BETWEEN {CRAFT_SPELL_ID_BASE} AND {CRAFT_SPELL_ID_LAST};\n"
        + emit_insert("spell", columns, rows)
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


def write_manifest(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(["gem_item_id", "design_item_ids", "craft_spell_id", "skill_line_ability_id", "gem_property_id", "enchant_id", "condition_id", "name", "effect", "activation", "vendors", "factions", "carrier_spell", "reagent"])
        for offset, spec in enumerate(GEMS):
            vendors = VENDORS[spec.vendor_group]
            designs = [design for design in DESIGNS if design.gem_offset == offset]
            writer.writerow([
                ITEM_ID_BASE + offset,
                "; ".join(str(design.item_id) for design in designs),
                CRAFT_SPELL_ID_BASE + offset,
                SKILL_LINE_ABILITY_ID_BASE + offset,
                GEM_PROPERTY_ID_BASE + offset,
                ENCHANT_ID_BASE + offset,
                CONDITION_ID_BASE + offset,
                spec.name,
                enchant_text(spec),
                spec.requirement_text,
                "; ".join(f"{vendor.name} ({vendor.entry})" for vendor in vendors),
                "; ".join(f"{vendor.faction_name} ({vendor.faction})" for vendor in vendors),
                SPELL_IDS[spec.spell_key] if spec.spell_key else "",
                "Skyfire Diamond (25868)" if spec.family == "skyfire" else "Earthstorm Diamond (25867)",
            ])


def write_design_vendor_manifest(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow([
            "design_item_id",
            "gem_item_id",
            "name",
            "craft_spell_id",
            "vendor_entry",
            "vendor_name",
            "required_reputation_faction",
            "required_reputation_name",
            "required_reputation_rank",
            "flags_extra",
        ])
        for design in sorted(DESIGNS, key=lambda entry: entry.item_id):
            gem = GEMS[design.gem_offset]
            writer.writerow([
                design.item_id,
                ITEM_ID_BASE + design.gem_offset,
                f"Design: {gem.name}",
                CRAFT_SPELL_ID_BASE + design.gem_offset,
                design.vendor.entry,
                design.vendor.name,
                design.vendor.faction,
                design.vendor.faction_name,
                EXALTED_REPUTATION_RANK,
                design.vendor.flags_extra,
            ])


def write_proc_manifest(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(["spell_id", "key", "name", "proc_flags", "spell_type", "phase", "hit_mask", "chance", "cooldown_ms", "script"])
        for spec in SPELLS:
            if not spec.proc:
                continue
            writer.writerow([spec.spell_id, spec.key, spec.name, spec.proc.flags, spec.proc.spell_type, spec.proc.phase, spec.proc.hit_mask, spec.proc.chance, spec.proc.cooldown, spec.script_name or "DBC/spell_proc"])


def write_spell_icon_manifest(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(["spell_id", "key", "name", "kind", "spell_icon_id", "icon_path"])
        for spec in ALL_SPELLS:
            icon_id = spell_icon_id(spec)
            writer.writerow([spec.spell_id, spec.key, spec.name, spec.kind, icon_id, SPELL_ICON_PATHS[icon_id]])


def write_skill_line_csv(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(["ID", "SkillLine", "Spell", "RaceMask", "ClassMask", "ExcludeRace", "ExcludeClass", "MinSkillLineRank", "SupercededBySpell", "AcquireMethod", "TrivialSkillLineRankHigh", "TrivialSkillLineRankLow", "CharacterPoints_1", "CharacterPoints_2"])
        for offset in range(len(GEMS)):
            writer.writerow([SKILL_LINE_ABILITY_ID_BASE + offset, 755, CRAFT_SPELL_ID_BASE + offset, 0, 0, 0, 0, 1, 0, 0, 380, 375, 0, 0])


def write_readme(path: Path, active_client_patch_included: bool) -> None:
    active_client_text = ""
    if active_client_patch_included:
        active_client_text = """
## Active Burning client

`client/patch-X.mpq` is the rollback-safe scoped archive for `G:\\WoW Stuff\\WotlkClient_Burning`. It preserves the active 242-row `SkillRaceClassInfo.dbc` byte-for-byte and adds the six cumulative gameplay DBCs required for the prior green gems, Ashtongue enchants, and these meta gems. It intentionally omits `CharBaseInfo.dbc`, `CharStartOutfit.dbc`, `CreatureModelData.dbc`, and `HelmetGeosetVisData.dbc` so it does not reverse the active race-compositor rollback. Back up and replace the active client's `Data\\patch-X.mpq` with this file.
"""
    text = f"""# Custom TBC Reputation Meta Gems

This cumulative package adds {len(GEMS)} epic meta gems and {len(GEMS)} Jewelcrafting cuts through {len(DESIGNS)} faction-specific design items without replacing any existing DBC row. It starts from the current Dinklepack DBCs, so the earlier green-gem ranges and Ashtongue enchant records remain byte-for-byte in the preserved prefix.

## Install

1. Back up the client and server DBC folders.
2. Copy `client/DBFilesClient/*.dbc` into the client's `DBFilesClient` path inside the client patch MPQ/source tree.
3. Copy `server/dbc/*.dbc` into the worldserver DBC folder.
4. Import `sql/world/{WORLD_SQL_NAME}` into `acore_world`. This creates both the finished gems and their recipe items, but vendors sell only the recipes.
5. Import `sql/spell_editor/{SPELL_SQL_NAME}` only into the WoW Spell Editor database. It contains all 51 cut spells and all 51 equip/proc support spells.
6. Copy `server/scripts/meta_gem_scripts.cpp` to `src/server/scripts/Custom/Custom_Spell_Scripts/` and register `AddSC_meta_gem_scripts()` in `custom_script_loader.cpp` (already applied in the source checkout used to build this package).
7. Reconfigure CMake so the new custom `.cpp` is discovered, rebuild worldserver, restart the client fully, and restart worldserver.

All designs cost 200 gold, are Bind on Pickup, require 365 Jewelcrafting, and carry their assigned faction plus `RequiredReputationRank = 7` directly in `item_template`. The 12 Thrallmar/Honor Hold and Aldor/Scryer paired listings use separate faction-bound recipe item IDs that teach the same cut spells. Finished gems are crafted and tradable with no required character level. Every cut consumes one existing uncut `Earthstorm Diamond` (25867) or `Skyfire Diamond` (25868), according to the gem family.

The 51 cut spells use native TBC meta-cut descriptors: category 1154, Simple Grinder tool 20824, cast time 35, create-item effect conventions, visual 7373, physical school mask 1, and native locale flags. `SkillLineAbility.dbc` maps all cuts to Jewelcrafting skill 755 using the same non-ID fields as native meta recipe row 14931.
{active_client_text}

## Tuning choices

- Bloodthirsty heals 100 with an 8-second cooldown.
- Quickblade, Maelstrom, Netherstorm, and Living Current use a 10% chance with a 20-second cooldown.
- Gathering Storm uses a 15% chance and a 3-second cooldown so its 3-stack state is attainable but controlled.
- Overflowing uses a 10% chance and a 10-second cooldown; only actual overhealing qualifies.
- Merciful has a 10-second cooldown and checks the target's health before the triggering heal.
- Reprisal has a 10-second cooldown; Reactive uses 10%/20 sec.; Guardian and Vengeful use 30 sec.
- Deep Focus is sampled once per second, activates on the third stationary tick, and its child buff has the native movement interrupt flag.
- Calculated uses the 8% physical-special hit cap or 17% spell hit cap at the player's level. Pure physical/caster classes select directly; Paladin, Shaman, and Druid select physical when Attack Power is more than twice spell damage power. It converts raw rating above that cap at 25%.

Activation requirements not explicitly supplied for Guardian, Unbound, Vengeful, Soulbound, Momentum, and Calculated were assigned thematically and are recorded in `manifest/meta_gems.csv`.

## Runtime gates

Static record checks cannot prove proc cadence, meta activation, movement transitions, vendor visibility, or the hybrid cap heuristic. Test representative characters at Exalted and one rank below, socket/unsocket every condition family, and combat-test each scripted/proc family after a full client restart.
"""
    path.write_text(text, encoding="utf-8", newline="\n")


def write_hash_manifest(package_dir: Path) -> None:
    output = package_dir / "SHA256SUMS.txt"
    files = sorted(path for path in package_dir.rglob("*") if path.is_file() and path != output)
    lines = [f"{sha256(path)}  {path.relative_to(package_dir).as_posix()}" for path in files]
    output.write_text("\n".join(lines) + "\n", encoding="ascii", newline="\n")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dbc-dir", type=Path, required=True)
    parser.add_argument("--item-template", type=Path, required=True)
    parser.add_argument("--npc-vendor", type=Path, required=True)
    parser.add_argument("--spell-table", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--repo-world-sql", type=Path, required=True)
    parser.add_argument("--custom-script", type=Path, required=True)
    parser.add_argument("--active-client-patch", type=Path)
    args = parser.parse_args()

    if len(GEMS) != 51 or len(DESIGNS) != 63 or len(SPELLS) != 51 or len(CRAFT_SPELLS) != 51:
        raise ValueError(
            "expected 51 gems, 63 faction-specific design items, 51 support spells, and 51 cut spells; "
            f"got {len(GEMS)}, {len(DESIGNS)}, {len(SPELLS)}, and {len(CRAFT_SPELLS)}"
        )
    validate_proc_specs()
    if args.output.exists():
        raise FileExistsError(f"refusing to overwrite existing package {args.output}")
    if args.repo_world_sql.exists():
        raise FileExistsError(f"refusing to overwrite existing SQL {args.repo_world_sql}")

    required = [
        args.dbc_dir / "Spell.dbc",
        args.dbc_dir / "SpellIcon.dbc",
        args.dbc_dir / "SpellItemEnchantment.dbc",
        args.dbc_dir / "SpellItemEnchantmentCondition.dbc",
        args.dbc_dir / "GemProperties.dbc",
        args.dbc_dir / "Item.dbc",
        args.dbc_dir / "SkillLineAbility.dbc",
        args.item_template,
        args.npc_vendor,
        args.spell_table,
        args.custom_script,
    ]
    if args.active_client_patch:
        required.append(args.active_client_patch)
    missing = [str(path) for path in required if not path.is_file()]
    if missing:
        raise FileNotFoundError(f"missing required inputs: {missing}")

    item_ids = read_ids(args.item_template)
    collisions = item_ids.intersection(range(ITEM_ID_BASE, ITEM_ID_BASE + len(GEMS)))
    collisions.update(item_ids.intersection(design.item_id for design in DESIGNS))
    if collisions:
        raise ValueError(f"item_template ID collisions: {sorted(collisions)}")

    input_hashes = {
        "item_template": sha256(args.item_template),
        "npc_vendor": sha256(args.npc_vendor),
        "spell_table": sha256(args.spell_table),
    }
    item_columns, item_rows = build_item_rows(args.item_template)
    validate_item_rows(item_columns, item_rows)
    spell_columns, spell_rows = build_spell_rows(args.spell_table)
    validate_spell_icons(args.dbc_dir / "SpellIcon.dbc")
    validate_spell_rows(spell_columns, spell_rows)
    dbc_validation = build_dbcs(args.dbc_dir, args.output)

    package_world_sql = args.output / "sql" / "world" / WORLD_SQL_NAME
    package_spell_sql = args.output / "sql" / "spell_editor" / SPELL_SQL_NAME
    write_world_sql(package_world_sql, item_columns, item_rows, input_hashes)
    write_spell_sql(package_spell_sql, spell_columns, spell_rows, input_hashes["spell_table"])
    args.repo_world_sql.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(package_world_sql, args.repo_world_sql)

    script_destination = args.output / "server" / "scripts" / "meta_gem_scripts.cpp"
    script_destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(args.custom_script, script_destination)
    source_destination = args.output / "source" / "build_package.py"
    source_destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(Path(__file__), source_destination)
    active_client_patch_hash = None
    if args.active_client_patch:
        active_client_patch_hash = sha256(args.active_client_patch)
        if active_client_patch_hash != ACTIVE_BURNING_PATCH_X_SHA256:
            raise ValueError(
                f"active client patch hash {active_client_patch_hash} != {ACTIVE_BURNING_PATCH_X_SHA256}"
            )
        shutil.copy2(args.active_client_patch, args.output / "client" / "patch-X.mpq")

    write_manifest(args.output / "manifest" / "meta_gems.csv")
    write_design_vendor_manifest(args.output / "manifest" / "design_vendors.csv")
    write_proc_manifest(args.output / "manifest" / "proc_tuning.csv")
    write_spell_icon_manifest(args.output / "manifest" / "spell_icons.csv")
    write_skill_line_csv(args.output / "source" / "dbc_csv" / "SkillLineAbility.custom.csv")
    write_readme(args.output / "README.md", args.active_client_patch is not None)
    validation = {
        "gem_count": len(GEMS),
        "logical_design_count": len(GEMS),
        "faction_specific_design_item_count": len(DESIGNS),
        "support_spell_count": len(SPELLS),
        "craft_spell_count": len(CRAFT_SPELLS),
        "spell_count": len(ALL_SPELLS),
        "explicit_spell_icon_count": len(ALL_SPELLS),
        "skill_line_ability_count": len(GEMS),
        "vendor_rows": len(DESIGNS),
        "script_bindings": sum(1 for spec in SPELLS if spec.script_name),
        "active_burning_patch_x_sha256": active_client_patch_hash,
        "input_hashes": input_hashes,
        "dbcs": dbc_validation,
        "preservation": {
            "method": "append-only records plus appended strings",
            "existing_dbc_record_prefixes_preserved": True,
            "source_spell_table_modified": False,
            "source_item_template_modified": False,
        },
    }
    (args.output / "validation.json").write_text(json.dumps(validation, indent=2) + "\n", encoding="utf-8", newline="\n")
    write_hash_manifest(args.output)
    print(json.dumps(validation, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
