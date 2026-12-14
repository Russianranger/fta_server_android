#!/usr/bin/env python3
"""Build the complete Ashtongue Deathsworn head/shoulder enchant package."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import shutil
import struct
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable


WDBC_HEADER = struct.Struct("<4s4I")

ITEM_ID_BASE = 340000
SPELL_ID_BASE = 600600
ENCHANT_ID_BASE = 92100
SPELL_ICON_ID_BASE = 71400
DISPLAY_ID_BASE = 99971000

ASHTONGUE_FACTION_ID = 1012
EXALTED_REPUTATION_RANK = 7
ASHTONGUE_VENDOR_ID = 23159
BUY_PRICE = 1_000_000
SELL_PRICE = 250_000

WORLD_SQL_NAME = "rev_1787229899_ashtongue_deathsworn_enchants_zz_custom.sql"
SPELL_SQL_NAME = "ashtongue_deathsworn_enchant_spells_zz_custom.sql"

ITEM_TEMPLATE_COLUMNS_EXPECTED = 138
SPELL_COLUMNS_EXPECTED = 234


@dataclass(frozen=True)
class Stat:
    key: str
    amount: int


@dataclass(frozen=True)
class EnchantSpec:
    name: str
    slot: str
    category: str
    stats: tuple[Stat, ...]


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
    "spell_power": 45,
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
    "mp5": "Mana per 5 sec.",
    "spell_power": "Spell Power",
}

ICON_ORDER = (
    "head_melee",
    "head_tank",
    "head_spell",
    "head_healer",
    "shoulder_melee",
    "shoulder_tank",
    "shoulder_spell",
    "shoulder_healer",
)

ICON_NAMES = {
    key: "INV_Ashtongue_" + "_".join(part.title() for part in key.split("_"))
    for key in ICON_ORDER
}

DISPLAY_DONORS = {
    "head_melee": 40400,
    "head_tank": 55995,
    "head_spell": 55863,
    "head_healer": 40398,
    "shoulder_melee": 40112,
    "shoulder_tank": 40082,
    "shoulder_spell": 40394,
    "shoulder_healer": 40109,
}

ICON_PROMPTS = {
    "head_melee": """Use case: stylized-concept
Asset type: 64x64 fantasy MMORPG inventory icon source
Primary request: an original Ashtongue Deathsworn melee head-enchant icon
Subject: a brutal dark obsidian horned war helm front-facing, backed by two short curved blades, ember-red edge light
Style/medium: richly hand-painted high-fantasy game UI icon, chunky readable forms, dramatic brushwork, original design
Composition/framing: exactly one centered emblem filling the square, strong silhouette, balanced and legible when reduced to 64x64
Lighting/mood: fiery orange-red glow against deep charcoal and muted fel-green shadows
Constraints: square image; no frame; no text; no letters; no numbers; no logos; no trademarks; no watermark; no character face; no scenery; no tiny details""",
    "head_tank": """Use case: stylized-concept
Asset type: 64x64 fantasy MMORPG inventory icon source
Primary request: an original Ashtongue Deathsworn tank head-enchant icon
Subject: a massive dark obsidian guardian helm front-facing with broad cheek guards and a compact shield-rune crest, reinforced metal plates
Style/medium: richly hand-painted high-fantasy game UI icon, chunky readable forms, dramatic brushwork, original design
Composition/framing: exactly one centered emblem filling the square, strong silhouette, balanced and legible when reduced to 64x64
Lighting/mood: cold teal-blue defensive glow, small antique-gold highlights, deep charcoal background
Constraints: square image; no frame; no text; no letters; no numbers; no logos; no trademarks; no watermark; no character face; no scenery; no tiny details""",
    "head_spell": """Use case: stylized-concept
Asset type: 64x64 fantasy MMORPG inventory icon source
Primary request: an original Ashtongue Deathsworn spellcaster head-enchant icon
Subject: a sharp dark-metal mystic circlet floating front-facing around a faceted violet crystal eye, arcs of violet and electric-blue magic
Style/medium: richly hand-painted high-fantasy game UI icon, chunky readable forms, dramatic brushwork, original design
Composition/framing: exactly one centered emblem filling the square, strong silhouette, balanced and legible when reduced to 64x64
Lighting/mood: luminous violet-blue arcane glow with a restrained fel-green accent, deep charcoal background
Constraints: square image; no frame; no text; no letters; no numbers; no logos; no trademarks; no watermark; no character face; no scenery; no tiny details""",
    "head_healer": """Use case: stylized-concept
Asset type: 64x64 fantasy MMORPG inventory icon source
Primary request: an original Ashtongue Deathsworn healer head-enchant icon
Subject: a dark-metal spirit circlet front-facing cradling a turquoise water droplet and a small warm golden soul-flame
Style/medium: richly hand-painted high-fantasy game UI icon, chunky readable forms, dramatic brushwork, original design
Composition/framing: exactly one centered emblem filling the square, strong silhouette, balanced and legible when reduced to 64x64
Lighting/mood: restorative turquoise and soft gold radiance against deep indigo-charcoal
Constraints: square image; no frame; no text; no letters; no numbers; no logos; no trademarks; no watermark; no character face; no scenery; no tiny details""",
    "shoulder_melee": """Use case: stylized-concept
Asset type: 64x64 fantasy MMORPG inventory icon source
Primary request: an original Ashtongue Deathsworn melee shoulder-enchant icon
Subject: one aggressive dark obsidian spiked pauldron in three-quarter view, scored by a glowing red blade slash, a short curved blade crossing behind it
Style/medium: richly hand-painted high-fantasy game UI icon, chunky readable forms, dramatic brushwork, original design
Composition/framing: exactly one centered emblem filling the square, strong silhouette, balanced and legible when reduced to 64x64
Lighting/mood: fiery orange-red attack glow against deep charcoal and muted fel-green shadows
Constraints: square image; no frame; no text; no letters; no numbers; no logos; no trademarks; no watermark; no character; no scenery; no tiny details""",
    "shoulder_tank": """Use case: stylized-concept
Asset type: 64x64 fantasy MMORPG inventory icon source
Primary request: an original Ashtongue Deathsworn tank shoulder-enchant icon
Subject: one broad layered dark obsidian pauldron in three-quarter view with a compact shield-rune boss and heavy reinforced rim
Style/medium: richly hand-painted high-fantasy game UI icon, chunky readable forms, dramatic brushwork, original design
Composition/framing: exactly one centered emblem filling the square, strong silhouette, balanced and legible when reduced to 64x64
Lighting/mood: cold teal-blue defensive glow and antique-gold rim light against deep charcoal
Constraints: square image; no frame; no text; no letters; no numbers; no logos; no trademarks; no watermark; no character; no scenery; no tiny details""",
    "shoulder_spell": """Use case: stylized-concept
Asset type: 64x64 fantasy MMORPG inventory icon source
Primary request: an original Ashtongue Deathsworn spellcaster shoulder-enchant icon
Subject: one angular dark-metal rune-etched pauldron in three-quarter view with a faceted violet crystal socket, crackling violet and electric-blue magic
Style/medium: richly hand-painted high-fantasy game UI icon, chunky readable forms, dramatic brushwork, original design
Composition/framing: exactly one centered emblem filling the square, strong silhouette, balanced and legible when reduced to 64x64
Lighting/mood: luminous violet-blue arcane energy with restrained fel-green accents, deep charcoal background
Constraints: square image; no frame; no text; no letters; no numbers; no logos; no trademarks; no watermark; no character; no scenery; no tiny details""",
    "shoulder_healer": """Use case: stylized-concept
Asset type: 64x64 fantasy MMORPG inventory icon source
Primary request: an original Ashtongue Deathsworn healer shoulder-enchant icon
Subject: one elegant dark-metal pauldron in three-quarter view with turquoise water inlay, a small golden soul-flame, and two simple spirit-feather shapes
Style/medium: richly hand-painted high-fantasy game UI icon, chunky readable forms, dramatic brushwork, original design
Composition/framing: exactly one centered emblem filling the square, strong silhouette, balanced and legible when reduced to 64x64
Lighting/mood: restorative turquoise and soft gold radiance against deep indigo-charcoal
Constraints: square image; no frame; no text; no letters; no numbers; no logos; no trademarks; no watermark; no character; no scenery; no tiny details""",
}


def s(key: str, amount: int) -> Stat:
    return Stat(key, amount)


ENCHANTS = (
    EnchantSpec("Arcanum of Deathsworn Ferocity", "head", "melee", (s("attack_power", 42), s("hit", 18))),
    EnchantSpec("Arcanum of the Maelstrom", "head", "melee", (s("attack_power", 36), s("haste", 12), s("expertise", 8))),
    EnchantSpec("Arcanum of the Stormwalker", "head", "melee", (s("attack_power", 32), s("haste", 16), s("hit", 8))),
    EnchantSpec("Arcanum of the Predator", "head", "melee", (s("agility", 14), s("hit", 14), s("crit", 8))),
    EnchantSpec("Arcanum of the Blademaster", "head", "melee", (s("expertise", 14), s("crit", 16), s("attack_power", 16))),
    EnchantSpec("Arcanum of the Crusader", "head", "melee", (s("strength", 16), s("crit", 12), s("intellect", 8))),
    EnchantSpec("Arcanum of Spellwrath", "head", "spell", (s("spell_power", 26), s("hit", 16))),
    EnchantSpec("Arcanum of the Tempest", "head", "spell", (s("spell_power", 25), s("haste", 16))),
    EnchantSpec("Arcanum of the Burning Eye", "head", "spell", (s("spell_power", 25), s("crit", 16))),
    EnchantSpec("Arcanum of the Perfected Mind", "head", "spell", (s("spell_power", 22), s("hit", 10), s("haste", 10))),
    EnchantSpec("Arcanum of Deathsworn Renewal", "head", "healer", (s("spell_power", 23), s("mp5", 11))),
    EnchantSpec("Arcanum of the Spiritwalker", "head", "healer", (s("spell_power", 21), s("mp5", 8), s("spirit", 10))),
    EnchantSpec("Arcanum of the Tides", "head", "healer", (s("spell_power", 22), s("mp5", 10), s("haste", 8))),
    EnchantSpec("Arcanum of Illumination", "head", "healer", (s("spell_power", 22), s("intellect", 12), s("mp5", 7))),
    EnchantSpec("Arcanum of the Deathsworn Defender", "head", "tank", (s("defense", 18), s("dodge", 20))),
    EnchantSpec("Arcanum of the Unbroken", "head", "tank", (s("defense", 18), s("dodge", 12), s("expertise", 8))),
    EnchantSpec("Arcanum of the Bulwark", "head", "tank", (s("defense", 16), s("dodge", 12), s("block", 10))),
    EnchantSpec("Arcanum of the Bear", "head", "tank", (s("stamina", 18), s("agility", 16), s("dodge", 8))),
    EnchantSpec("Arcanum of Shadowmoon Resilience", "head", "tank", (s("stamina", 22), s("resilience", 22))),
    EnchantSpec("Deathsworn Inscription of Vengeance", "shoulder", "melee", (s("attack_power", 36), s("crit", 12))),
    EnchantSpec("Deathsworn Inscription of the Blade", "shoulder", "melee", (s("attack_power", 26), s("crit", 18))),
    EnchantSpec("Deathsworn Inscription of the Maelstrom", "shoulder", "melee", (s("attack_power", 30), s("haste", 15))),
    EnchantSpec("Deathsworn Inscription of Stormstrike", "shoulder", "melee", (s("attack_power", 26), s("expertise", 10), s("haste", 8))),
    EnchantSpec("Deathsworn Inscription of the Predator", "shoulder", "melee", (s("agility", 14), s("hit", 14))),
    EnchantSpec("Deathsworn Inscription of the Executioner", "shoulder", "melee", (s("expertise", 12), s("crit", 12), s("attack_power", 12))),
    EnchantSpec("Deathsworn Inscription of the Crusader", "shoulder", "melee", (s("strength", 14), s("crit", 10), s("intellect", 6))),
    EnchantSpec("Deathsworn Inscription of Discipline", "shoulder", "spell", (s("spell_power", 22), s("crit", 12))),
    EnchantSpec("Deathsworn Inscription of the Orb", "shoulder", "spell", (s("spell_power", 18), s("crit", 18))),
    EnchantSpec("Deathsworn Inscription of the Tempest", "shoulder", "spell", (s("spell_power", 20), s("haste", 14))),
    EnchantSpec("Deathsworn Inscription of Focus", "shoulder", "spell", (s("spell_power", 20), s("hit", 14))),
    EnchantSpec("Deathsworn Inscription of Convergence", "shoulder", "spell", (s("spell_power", 18), s("hit", 8), s("haste", 8))),
    EnchantSpec("Deathsworn Inscription of Faith", "shoulder", "healer", (s("spell_power", 22), s("mp5", 7))),
    EnchantSpec("Deathsworn Inscription of the Oracle", "shoulder", "healer", (s("spell_power", 18), s("mp5", 10))),
    EnchantSpec("Deathsworn Inscription of Communion", "shoulder", "healer", (s("spell_power", 18), s("spirit", 8), s("mp5", 6))),
    EnchantSpec("Deathsworn Inscription of the Tides", "shoulder", "healer", (s("spell_power", 19), s("haste", 8), s("mp5", 5))),
    EnchantSpec("Deathsworn Inscription of Warding", "shoulder", "tank", (s("defense", 16), s("dodge", 16))),
    EnchantSpec("Deathsworn Inscription of the Knight", "shoulder", "tank", (s("defense", 18), s("dodge", 12), s("expertise", 6))),
    EnchantSpec("Deathsworn Inscription of the Bulwark", "shoulder", "tank", (s("defense", 14), s("dodge", 10), s("block", 10))),
    EnchantSpec("Deathsworn Inscription of the Wild", "shoulder", "tank", (s("agility", 14), s("stamina", 14), s("dodge", 6))),
    EnchantSpec("Deathsworn Inscription of Defiance", "shoulder", "tank", (s("stamina", 16), s("resilience", 16))),
)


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
        if field_index >= self.field_count:
            raise IndexError(f"field {field_index} >= {self.field_count}")
        struct.pack_into("<I", self.records[record_index], field_index * 4, value & 0xFFFFFFFF)

    def get_u32(self, record_index: int, field_index: int) -> int:
        return struct.unpack_from("<I", self.records[record_index], field_index * 4)[0]

    def set_string(self, record_index: int, field_index: int, value: str) -> None:
        encoded = value.encode("utf-8") + b"\0"
        offset = len(self.string_block)
        self.string_block.extend(encoded)
        self.set_u32(record_index, field_index, offset)

    def get_string(self, record_index: int, field_index: int) -> str:
        offset = self.get_u32(record_index, field_index)
        end = self.string_block.index(0, offset)
        return self.string_block[offset:end].decode("utf-8")

    def write(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        payload = b"".join(bytes(record) for record in self.records)
        header = WDBC_HEADER.pack(
            b"WDBC", len(self.records), self.field_count, self.record_size, len(self.string_block)
        )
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


def png_dimensions(path: Path) -> tuple[int, int]:
    data = path.read_bytes()[:24]
    if len(data) != 24 or data[:8] != b"\x89PNG\r\n\x1a\n" or data[12:16] != b"IHDR":
        raise ValueError(f"{path} is not a supported PNG")
    return struct.unpack(">II", data[16:24])


def parse_sql_tuple(line: str) -> list[object]:
    text = line.strip()
    if not text.startswith("("):
        raise ValueError("SQL tuple does not start with '('")
    if text.endswith(",") or text.endswith(";"):
        text = text[:-1].rstrip()
    if not text.endswith(")"):
        raise ValueError("SQL tuple does not end with ')'")
    text = text[1:-1]
    values: list[object] = []
    cursor = 0
    while cursor < len(text):
        while cursor < len(text) and text[cursor].isspace():
            cursor += 1
        if cursor >= len(text):
            break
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
                    if cursor >= len(text):
                        raise ValueError("truncated MySQL escape")
                    escape = text[cursor]
                    out.append({"0": "\0", "n": "\n", "r": "\r", "t": "\t", "Z": "\x1a"}.get(escape, escape))
                    cursor += 1
                    continue
                out.append(char)
                cursor += 1
            else:
                raise ValueError("unterminated SQL string")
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
            if text[cursor] != ",":
                raise ValueError(f"unexpected character at SQL tuple offset {cursor}")
            cursor += 1
    return values


def sql_literal(value: object) -> str:
    if value is None:
        return "NULL"
    if isinstance(value, SqlRaw):
        return value.text
    if not isinstance(value, str):
        raise TypeError(f"unsupported SQL value: {value!r}")
    escaped = (
        value.replace("\\", "\\\\")
        .replace("'", "\\'")
        .replace("\0", "\\0")
        .replace("\x1a", "\\Z")
        .replace("\n", "\\n")
        .replace("\r", "\\r")
        .replace("\t", "\\t")
    )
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
            if comma < 2:
                continue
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
            if comma < 2:
                continue
            token = stripped[1:comma]
            if token.isdigit():
                ids.add(int(token))
    return ids


def set_column(row: list[object], columns: list[str], name: str, value: object) -> None:
    row[columns.index(name)] = SqlRaw(str(value)) if isinstance(value, (int, float)) else value


def stats_display(stats: tuple[Stat, ...]) -> str:
    chunks = [f"+{stat.amount} {STAT_LABELS[stat.key]}" for stat in stats]
    if len(chunks) == 1:
        return chunks[0]
    if len(chunks) == 2:
        return f"{chunks[0]} and {chunks[1]}"
    return f"{', '.join(chunks[:-1])}, and {chunks[-1]}"


def spell_description(spec: EnchantSpec) -> str:
    stats = stats_display(spec.stats)
    return (
        f"Permanently adds {stats} to a {spec.slot} slot item.\n\n"
        "Enchanting the item causes it to become soulbound."
    )


def icon_key(spec: EnchantSpec) -> str:
    return f"{spec.slot}_{spec.category}"


def build_item_rows(item_dump: Path) -> tuple[list[str], list[list[object]]]:
    columns = find_insert_columns(item_dump, "item_template")
    if len(columns) != ITEM_TEMPLATE_COLUMNS_EXPECTED:
        raise ValueError(f"item_template column count is {len(columns)}, expected {ITEM_TEMPLATE_COLUMNS_EXPECTED}")
    donors = find_rows(item_dump, (29192, 28888))
    output: list[list[object]] = []
    for offset, spec in enumerate(ENCHANTS):
        row = list(donors[29192 if spec.slot == "head" else 28888])
        display_offset = ICON_ORDER.index(icon_key(spec))
        overrides = {
            "entry": ITEM_ID_BASE + offset,
            "class": 12,
            "subclass": 0,
            "SoundOverrideSubclass": -1,
            "name": spec.name,
            "displayid": DISPLAY_ID_BASE + display_offset,
            "Quality": 4,
            "Flags": 4160,
            "FlagsExtra": 0,
            "BuyCount": 1,
            "BuyPrice": BUY_PRICE,
            "SellPrice": SELL_PRICE,
            "InventoryType": 0,
            "AllowableClass": -1,
            "AllowableRace": -1,
            "ItemLevel": 141,
            "RequiredLevel": 70,
            "RequiredSkill": 0,
            "RequiredSkillRank": 0,
            "requiredspell": 0,
            "RequiredReputationFaction": ASHTONGUE_FACTION_ID,
            "RequiredReputationRank": EXALTED_REPUTATION_RANK,
            "maxcount": 0,
            "stackable": 20,
            "spellid_1": SPELL_ID_BASE + offset,
            "spelltrigger_1": 0,
            "spellcharges_1": -1,
            "spellppmRate_1": -1,
            "spellcooldown_1": -1,
            "spellcategory_1": 0,
            "spellcategorycooldown_1": -1,
            "bonding": 1,
            "description": "",
            "flagsCustom": 0,
            "VerifiedBuild": 0,
        }
        for name, value in overrides.items():
            set_column(row, columns, name, value)
        output.append(row)
    return columns, output


def build_spell_rows(spell_dump: Path) -> tuple[list[str], list[list[object]]]:
    columns = find_insert_columns(spell_dump, "spell")
    if len(columns) != SPELL_COLUMNS_EXPECTED:
        raise ValueError(f"spell column count is {len(columns)}, expected {SPELL_COLUMNS_EXPECTED}")
    donors = find_rows(spell_dump, (35452, 35417))
    output: list[list[object]] = []
    for offset, spec in enumerate(ENCHANTS):
        row = list(donors[35452 if spec.slot == "head" else 35417])
        display_offset = ICON_ORDER.index(icon_key(spec))
        overrides = {
            "ID": SPELL_ID_BASE + offset,
            "EffectMiscValue1": ENCHANT_ID_BASE + offset,
            "SpellIconID": SPELL_ICON_ID_BASE + display_offset,
            "SpellName0": spec.name,
            "SpellDescription0": spell_description(spec),
        }
        for name, value in overrides.items():
            set_column(row, columns, name, value)
        output.append(row)
    return columns, output


def emit_insert(table: str, columns: list[str], rows: list[list[object]]) -> str:
    column_sql = ", ".join(f"`{column}`" for column in columns)
    values = []
    for row in rows:
        if len(row) != len(columns):
            raise ValueError(f"{table}: {len(row)} values for {len(columns)} columns")
        values.append("(" + ", ".join(sql_literal(value) for value in row) + ")")
    return f"INSERT INTO `{table}` ({column_sql}) VALUES\n" + ",\n".join(values) + ";\n"


def write_world_sql(path: Path, columns: list[str], rows: list[list[object]], input_hashes: dict[str, str]) -> None:
    vendor_columns = ["entry", "slot", "item", "maxcount", "incrtime", "ExtendedCost", "VerifiedBuild"]
    vendor_rows = [
        [SqlRaw(str(ASHTONGUE_VENDOR_ID)), SqlRaw("0"), SqlRaw(str(ITEM_ID_BASE + i)), SqlRaw("0"), SqlRaw("0"), SqlRaw("0"), SqlRaw("0")]
        for i in range(len(ENCHANTS))
    ]
    text = (
        "-- Ashtongue Deathsworn epic head and shoulder enchants.\n"
        "-- Generated from the supplied item_template and npc_vendor snapshots.\n"
        f"-- item_template snapshot SHA-256: {input_hashes['item_template']}\n"
        f"-- npc_vendor snapshot SHA-256: {input_hashes['npc_vendor']}\n\n"
        f"DELETE FROM `npc_vendor` WHERE `entry` = {ASHTONGUE_VENDOR_ID} "
        f"AND `item` BETWEEN {ITEM_ID_BASE} AND {ITEM_ID_BASE + len(ENCHANTS) - 1};\n"
        f"DELETE FROM `item_template` WHERE `entry` BETWEEN {ITEM_ID_BASE} "
        f"AND {ITEM_ID_BASE + len(ENCHANTS) - 1};\n"
        + emit_insert("item_template", columns, rows)
        + f"\nDELETE FROM `npc_vendor` WHERE `entry` = {ASHTONGUE_VENDOR_ID} "
        + f"AND `item` BETWEEN {ITEM_ID_BASE} AND {ITEM_ID_BASE + len(ENCHANTS) - 1};\n"
        + emit_insert("npc_vendor", vendor_columns, vendor_rows)
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


def write_spell_sql(path: Path, columns: list[str], rows: list[list[object]], input_hash: str) -> None:
    text = (
        "-- Spell-editor source rows for the Ashtongue Deathsworn enchant application spells.\n"
        "-- Runtime use is supplied by the packaged Spell.dbc; this SQL only keeps the editor DB aligned.\n"
        f"-- spell snapshot SHA-256: {input_hash}\n\n"
        f"DELETE FROM `spell` WHERE `ID` BETWEEN {SPELL_ID_BASE} AND {SPELL_ID_BASE + len(ENCHANTS) - 1};\n"
        + emit_insert("spell", columns, rows)
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


def build_dbcs(dbc_dir: Path, output_dir: Path) -> dict[str, dict[str, object]]:
    spell = Wdbc(dbc_dir / "Spell.dbc")
    enchant = Wdbc(dbc_dir / "SpellItemEnchantment.dbc")
    spell_icon = Wdbc(dbc_dir / "SpellIcon.dbc")
    item_display = Wdbc(dbc_dir / "ItemDisplayInfo.dbc")

    expected_layouts = {
        "Spell.dbc": (234, 936),
        "SpellItemEnchantment.dbc": (38, 152),
        "SpellIcon.dbc": (2, 8),
        "ItemDisplayInfo.dbc": (25, 100),
    }
    for table in (spell, enchant, spell_icon, item_display):
        expected = expected_layouts[table.path.name]
        if (table.field_count, table.record_size) != expected:
            raise ValueError(
                f"{table.path.name} layout {(table.field_count, table.record_size)} != {expected}"
            )

    allocations = {
        spell: range(SPELL_ID_BASE, SPELL_ID_BASE + len(ENCHANTS)),
        enchant: range(ENCHANT_ID_BASE, ENCHANT_ID_BASE + len(ENCHANTS)),
        spell_icon: range(SPELL_ICON_ID_BASE, SPELL_ICON_ID_BASE + len(ICON_ORDER)),
        item_display: range(DISPLAY_ID_BASE, DISPLAY_ID_BASE + len(ICON_ORDER)),
    }
    for table, ids in allocations.items():
        collisions = table.ids().intersection(ids)
        if collisions:
            raise ValueError(f"{table.path.name} ID collisions: {sorted(collisions)}")

    for icon_offset, key in enumerate(ICON_ORDER):
        icon_name = ICON_NAMES[key]
        icon_row = spell_icon.append_zeroed()
        spell_icon.set_u32(icon_row, 0, SPELL_ICON_ID_BASE + icon_offset)
        spell_icon.set_string(icon_row, 1, f"Interface\\Icons\\{icon_name}")

        display_row = item_display.clone(DISPLAY_DONORS[key])
        item_display.set_u32(display_row, 0, DISPLAY_ID_BASE + icon_offset)
        item_display.set_string(display_row, 5, icon_name)

    for offset, spec in enumerate(ENCHANTS):
        enchant_row = enchant.clone(3003)
        enchant.set_u32(enchant_row, 0, ENCHANT_ID_BASE + offset)
        for effect_index in range(3):
            if effect_index < len(spec.stats):
                stat = spec.stats[effect_index]
                enchant.set_u32(enchant_row, 2 + effect_index, 5)
                enchant.set_u32(enchant_row, 5 + effect_index, stat.amount)
                enchant.set_u32(enchant_row, 8 + effect_index, stat.amount)
                enchant.set_u32(enchant_row, 11 + effect_index, STAT_IDS[stat.key])
            else:
                enchant.set_u32(enchant_row, 2 + effect_index, 0)
                enchant.set_u32(enchant_row, 5 + effect_index, 0)
                enchant.set_u32(enchant_row, 8 + effect_index, 0)
                enchant.set_u32(enchant_row, 11 + effect_index, 0)
        enchant.set_string(enchant_row, 14, stats_display(spec.stats))
        enchant.set_u32(enchant_row, 31, 0)
        enchant.set_u32(enchant_row, 32, 1)
        enchant.set_u32(enchant_row, 33, 0)
        enchant.set_u32(enchant_row, 34, 0)
        enchant.set_u32(enchant_row, 35, 0)
        enchant.set_u32(enchant_row, 36, 0)
        enchant.set_u32(enchant_row, 37, 0)

        spell_row = spell.clone(35452 if spec.slot == "head" else 35417)
        spell.set_u32(spell_row, 0, SPELL_ID_BASE + offset)
        spell.set_u32(spell_row, 110, ENCHANT_ID_BASE + offset)
        spell.set_u32(spell_row, 133, SPELL_ICON_ID_BASE + ICON_ORDER.index(icon_key(spec)))
        spell.set_string(spell_row, 136, spec.name)
        spell.set_string(spell_row, 170, spell_description(spec))

    for table in (spell, enchant, spell_icon, item_display):
        table.validate_preserved_prefix()

    client_dir = output_dir / "client" / "DBFilesClient"
    server_dir = output_dir / "server" / "dbc"
    server_dir.mkdir(parents=True, exist_ok=True)
    outputs = {
        "Spell.dbc": (spell, True),
        "SpellItemEnchantment.dbc": (enchant, True),
        "SpellIcon.dbc": (spell_icon, False),
        "ItemDisplayInfo.dbc": (item_display, True),
    }
    validation: dict[str, dict[str, object]] = {}
    for name, (table, server_required) in outputs.items():
        client_path = client_dir / name
        table.write(client_path)
        if server_required:
            server_path = server_dir / name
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


def validate_blp(path: Path) -> dict[str, object]:
    data = path.read_bytes()
    if len(data) < 148 or data[:4] != b"BLP2":
        raise ValueError(f"{path} is not a BLP2 texture")
    image_type = struct.unpack_from("<I", data, 4)[0]
    encoding, alpha_depth, alpha_encoding, has_mips = data[8:12]
    width, height = struct.unpack_from("<II", data, 12)
    offsets = struct.unpack_from("<16I", data, 20)
    sizes = struct.unpack_from("<16I", data, 84)
    if (image_type, encoding, alpha_depth, width, height) != (1, 2, 0, 64, 64):
        raise ValueError(
            f"{path}: unexpected BLP2 header "
            f"{(image_type, encoding, alpha_depth, alpha_encoding, has_mips, width, height)}"
        )
    populated = [(offset, size) for offset, size in zip(offsets, sizes) if offset and size]
    if len(populated) != 7:
        raise ValueError(f"{path}: expected 7 mip levels, got {len(populated)}")
    for offset, size in populated:
        if offset < 148 or offset + size > len(data):
            raise ValueError(f"{path}: mip range is outside the file")
    return {
        "format": "BLP2_DXT1_A0",
        "width": width,
        "height": height,
        "mip_levels": len(populated),
        "sha256": sha256(path),
    }


def stage_icons(icon_dir: Path, blp_converter: Path, package_dir: Path) -> dict[str, dict[str, object]]:
    png_dir = package_dir / "source" / "icons" / "png_64"
    high_dir = package_dir / "source" / "icons" / "high_resolution"
    client_icon_dir = package_dir / "client" / "Interface" / "Icons"
    png_dir.mkdir(parents=True, exist_ok=True)
    high_dir.mkdir(parents=True, exist_ok=True)
    client_icon_dir.mkdir(parents=True, exist_ok=True)
    validation: dict[str, dict[str, object]] = {}
    for key in ICON_ORDER:
        source_64 = icon_dir / f"ashtongue_{key}.png"
        source_high = icon_dir / f"ashtongue_{key}_source.png"
        if png_dimensions(source_64) != (64, 64):
            raise ValueError(f"{source_64} is not exactly 64x64")
        destination_png = png_dir / f"{ICON_NAMES[key]}.png"
        destination_high = high_dir / f"{ICON_NAMES[key]}_source.png"
        destination_blp = client_icon_dir / f"{ICON_NAMES[key]}.blp"
        shutil.copy2(source_64, destination_png)
        shutil.copy2(source_high, destination_high)
        result = subprocess.run(
            [str(blp_converter), "/FBLP_DXT1_A0", str(destination_png), str(destination_blp)],
            check=False,
            capture_output=True,
            text=True,
        )
        if result.returncode != 0:
            raise RuntimeError(
                f"BLP conversion failed for {key}: {result.stdout.strip()} {result.stderr.strip()}"
            )
        details = validate_blp(destination_blp)
        details.update({
            "png_sha256": sha256(destination_png),
            "high_resolution_dimensions": list(png_dimensions(destination_high)),
            "display_id": DISPLAY_ID_BASE + ICON_ORDER.index(key),
            "spell_icon_id": SPELL_ICON_ID_BASE + ICON_ORDER.index(key),
        })
        validation[key] = details
    return validation


def write_manifest(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow([
            "item_id", "spell_id", "enchant_id", "slot", "category", "name", "stats",
            "display_id", "spell_icon_id", "icon_name", "required_reputation_faction",
            "required_reputation_rank", "buy_price", "sell_price", "vendor_entry",
        ])
        for offset, spec in enumerate(ENCHANTS):
            key = icon_key(spec)
            icon_offset = ICON_ORDER.index(key)
            writer.writerow([
                ITEM_ID_BASE + offset,
                SPELL_ID_BASE + offset,
                ENCHANT_ID_BASE + offset,
                spec.slot,
                spec.category,
                spec.name,
                "; ".join(f"{stat.key}={stat.amount}" for stat in spec.stats),
                DISPLAY_ID_BASE + icon_offset,
                SPELL_ICON_ID_BASE + icon_offset,
                ICON_NAMES[key],
                ASHTONGUE_FACTION_ID,
                EXALTED_REPUTATION_RANK,
                BUY_PRICE,
                SELL_PRICE,
                ASHTONGUE_VENDOR_ID,
            ])


def write_prompts(path: Path) -> None:
    parts = ["# Ashtongue Deathsworn icon prompts\n\nGenerated with the built-in image generation tool.\n"]
    for key in ICON_ORDER:
        parts.append(f"\n## {key}\n\n```text\n{ICON_PROMPTS[key]}\n```\n")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(parts), encoding="utf-8", newline="\n")


def write_readme(path: Path, condition_hash: str) -> None:
    text = f"""# Ashtongue Deathsworn epic enchants

This package adds 19 head arcanums and 21 shoulder inscriptions to Ashtongue quartermaster Okuno (`npc_vendor.entry = {ASHTONGUE_VENDOR_ID}`). It contains 40 epic items, 40 permanent-enchant application spells, 40 `SpellItemEnchantment` records, eight shared item/spell icon records, and eight original 64x64 icon textures.

## Design defaults

- Item IDs: `{ITEM_ID_BASE}-{ITEM_ID_BASE + len(ENCHANTS) - 1}`
- Spell IDs: `{SPELL_ID_BASE}-{SPELL_ID_BASE + len(ENCHANTS) - 1}`
- Enchant IDs: `{ENCHANT_ID_BASE}-{ENCHANT_ID_BASE + len(ENCHANTS) - 1}`
- Spell icon IDs: `{SPELL_ICON_ID_BASE}-{SPELL_ICON_ID_BASE + len(ICON_ORDER) - 1}`
- Item display IDs: `{DISPLAY_ID_BASE}-{DISPLAY_ID_BASE + len(ICON_ORDER) - 1}`
- Quality/item level/required level: Epic / 141 / 70
- Reputation: Ashtongue Deathsworn (`{ASHTONGUE_FACTION_ID}`), Exalted (`{EXALTED_REPUTATION_RANK}`)
- Price: 100 gold buy / 25 gold sell
- Binding/stack: binds on pickup / stack of 20
- Vendor: Okuno (`{ASHTONGUE_VENDOR_ID}`), unlimited stock, gold cost only

The supplied `SpellItemEnchantmentCondition.dbc` was inspected but does not need a custom row. Permanent head and shoulder restrictions are encoded in each new `Spell.dbc` record (`EquippedItemClass = 4`, armor subclass mask `31`, head inventory mask `2` or shoulder inventory mask `8`). `SpellItemEnchantmentCondition.dbc` is for conditional enchant activation such as gem-color logic. Its source SHA-256 remained `{condition_hash}`.

## Package layout

- `client/DBFilesClient/`: client DBC replacements built by preserving every source record and appending only the new records.
- `client/Interface/Icons/`: eight 64x64, seven-mip BLP2 DXT1 textures using exact logical paths referenced by the DBCs.
- `server/dbc/`: byte-identical server copies of every DBC the worldserver loads.
- `sql/world/{WORLD_SQL_NAME}`: idempotent `item_template` plus `npc_vendor` install.
- `sql/spell_editor/{SPELL_SQL_NAME}`: source rows for the spell editor database. Worldserver runtime uses the packaged `Spell.dbc`; do not import this file into `acore_world`.
- `manifest/enchant_manifest.csv`: complete item/spell/enchant/icon cross-reference.
- `source/icons/`: exact 64x64 PNGs, high-resolution generated sources, and the prompts used.
- `validation.json` and `hash_manifest.sha256`: structural results and package hashes.

## Install

1. Stop the worldserver and fully close the WoW client.
2. Snapshot the target server DBC directory, the active client's DBC/MPQ data, and any MPQ that will receive the icons.
3. Copy `server/dbc/*` into the worldserver DBC directory configured by `DataDir`.
4. Deploy `client/DBFilesClient/*` to the active client's `DBFilesClient` root, normally by importing those exact logical paths into the custom MPQ/loose-file system used by that client.
5. Import `client/Interface/Icons/*.blp` under the exact logical MPQ path `Interface\\Icons\\`.
6. Import `sql/world/{WORLD_SQL_NAME}` into `acore_world`, or use the byte-identical pending repository migration.
7. If the standalone `spell_editor` database is retained as source-of-truth, import `sql/spell_editor/{SPELL_SQL_NAME}` there as well.
8. Restart the worldserver and cold-start the client. A `/reload` does not reload DBCs or MPQ assets.

## Runtime tests still required

1. Confirm Okuno shows all 40 items only at Exalted reputation and charges 100 gold each.
2. Confirm every item has its intended 64x64 role/slot icon and no question-mark fallback.
3. Attempt a head arcanum on shoulders and a shoulder inscription on a helm; both must be rejected.
4. Apply at least one enchant from every role/slot pair, verify the tooltip text, stat-sheet delta, soulbinding, and persistence after relog.
5. Spot-check every three-stat enchant, especially mp5, block, expertise, and the feral tank entries.
6. Restart both client and worldserver again to verify the deployed DBC copies are the active copies.

No SQL was imported and no live client/server files were replaced while building this package.
"""
    path.write_text(text, encoding="utf-8", newline="\n")


def write_hash_manifest(package_dir: Path) -> None:
    manifest_path = package_dir / "hash_manifest.sha256"
    files = sorted(
        path for path in package_dir.rglob("*")
        if path.is_file() and path != manifest_path
    )
    lines = [f"{sha256(path)}  {path.relative_to(package_dir).as_posix()}" for path in files]
    manifest_path.write_text("\n".join(lines) + "\n", encoding="ascii", newline="\n")


def validate_generated_crossrefs(
    item_rows: list[list[object]],
    item_columns: list[str],
    spell_rows: list[list[object]],
    spell_columns: list[str],
) -> None:
    def raw_int(row: list[object], columns: list[str], name: str) -> int:
        value = row[columns.index(name)]
        if not isinstance(value, SqlRaw):
            raise TypeError(f"{name} is not numeric: {value!r}")
        return int(value.text)

    if len(item_rows) != len(ENCHANTS) or len(spell_rows) != len(ENCHANTS):
        raise ValueError("generated SQL row count mismatch")
    for offset, (item_row, spell_row) in enumerate(zip(item_rows, spell_rows)):
        if raw_int(item_row, item_columns, "entry") != ITEM_ID_BASE + offset:
            raise ValueError(f"item row {offset} ID mismatch")
        if raw_int(item_row, item_columns, "spellid_1") != SPELL_ID_BASE + offset:
            raise ValueError(f"item row {offset} spell cross-reference mismatch")
        if raw_int(spell_row, spell_columns, "ID") != SPELL_ID_BASE + offset:
            raise ValueError(f"spell row {offset} ID mismatch")
        if raw_int(spell_row, spell_columns, "EffectMiscValue1") != ENCHANT_ID_BASE + offset:
            raise ValueError(f"spell row {offset} enchant cross-reference mismatch")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dbc-dir", type=Path, required=True)
    parser.add_argument("--item-template", type=Path, required=True)
    parser.add_argument("--npc-vendor", type=Path, required=True)
    parser.add_argument("--spell-table", type=Path, required=True)
    parser.add_argument("--icon-dir", type=Path, required=True)
    parser.add_argument("--blp-converter", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--repo-world-sql", type=Path, required=True)
    args = parser.parse_args()

    if len(ENCHANTS) != 40:
        raise ValueError(f"expected 40 enchant specifications, got {len(ENCHANTS)}")
    if args.output.exists():
        raise FileExistsError(f"refusing to overwrite existing package {args.output}")
    if args.repo_world_sql.exists():
        raise FileExistsError(f"refusing to overwrite existing SQL {args.repo_world_sql}")

    required_inputs = [
        args.dbc_dir / "Spell.dbc",
        args.dbc_dir / "SpellIcon.dbc",
        args.dbc_dir / "SpellItemEnchantment.dbc",
        args.dbc_dir / "SpellItemEnchantmentCondition.dbc",
        args.dbc_dir / "ItemDisplayInfo.dbc",
        args.item_template,
        args.npc_vendor,
        args.spell_table,
        args.blp_converter,
    ]
    missing = [str(path) for path in required_inputs if not path.is_file()]
    if missing:
        raise FileNotFoundError("missing required inputs: " + ", ".join(missing))

    item_ids = read_ids(args.item_template)
    spell_ids = read_ids(args.spell_table)
    item_collisions = sorted(item_ids.intersection(range(ITEM_ID_BASE, ITEM_ID_BASE + len(ENCHANTS))))
    spell_collisions = sorted(spell_ids.intersection(range(SPELL_ID_BASE, SPELL_ID_BASE + len(ENCHANTS))))
    if item_collisions or spell_collisions:
        raise ValueError(f"SQL snapshot collisions: items={item_collisions}, spells={spell_collisions}")

    vendor_text = args.npc_vendor.read_text(encoding="utf-8-sig")
    if f"({ASHTONGUE_VENDOR_ID}," not in vendor_text:
        raise ValueError(f"npc_vendor snapshot has no entry {ASHTONGUE_VENDOR_ID}")

    input_hashes = {
        "item_template": sha256(args.item_template),
        "npc_vendor": sha256(args.npc_vendor),
        "spell_table": sha256(args.spell_table),
        "spell_condition": sha256(args.dbc_dir / "SpellItemEnchantmentCondition.dbc"),
        "spell_dbc": sha256(args.dbc_dir / "Spell.dbc"),
        "spell_icon_dbc": sha256(args.dbc_dir / "SpellIcon.dbc"),
        "spell_enchant_dbc": sha256(args.dbc_dir / "SpellItemEnchantment.dbc"),
        "item_display_dbc": sha256(args.dbc_dir / "ItemDisplayInfo.dbc"),
    }

    args.output.mkdir(parents=True)
    item_columns, item_rows = build_item_rows(args.item_template)
    spell_columns, spell_rows = build_spell_rows(args.spell_table)
    validate_generated_crossrefs(item_rows, item_columns, spell_rows, spell_columns)

    package_world_sql = args.output / "sql" / "world" / WORLD_SQL_NAME
    package_spell_sql = args.output / "sql" / "spell_editor" / SPELL_SQL_NAME
    write_world_sql(package_world_sql, item_columns, item_rows, input_hashes)
    write_spell_sql(package_spell_sql, spell_columns, spell_rows, input_hashes["spell_table"])
    args.repo_world_sql.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(package_world_sql, args.repo_world_sql)
    if sha256(package_world_sql) != sha256(args.repo_world_sql):
        raise ValueError("repository and package world SQL copies differ")

    dbc_validation = build_dbcs(args.dbc_dir, args.output)
    icon_validation = stage_icons(args.icon_dir, args.blp_converter, args.output)
    write_manifest(args.output / "manifest" / "enchant_manifest.csv")
    write_prompts(args.output / "source" / "icons" / "prompts.md")
    shutil.copy2(Path(__file__), args.output / "source" / "build_package.py")
    write_readme(args.output / "README.md", input_hashes["spell_condition"])

    validation = {
        "status": "static_validation_passed_runtime_testing_pending",
        "input_hashes": input_hashes,
        "allocations": {
            "items": [ITEM_ID_BASE, ITEM_ID_BASE + len(ENCHANTS) - 1],
            "spells": [SPELL_ID_BASE, SPELL_ID_BASE + len(ENCHANTS) - 1],
            "enchants": [ENCHANT_ID_BASE, ENCHANT_ID_BASE + len(ENCHANTS) - 1],
            "spell_icons": [SPELL_ICON_ID_BASE, SPELL_ICON_ID_BASE + len(ICON_ORDER) - 1],
            "item_displays": [DISPLAY_ID_BASE, DISPLAY_ID_BASE + len(ICON_ORDER) - 1],
        },
        "counts": {
            "items": len(item_rows),
            "vendor_rows": len(ENCHANTS),
            "spells": len(spell_rows),
            "enchantments": len(ENCHANTS),
            "icons": len(ICON_ORDER),
        },
        "collision_checks": {
            "item_template_snapshot": True,
            "spell_table_snapshot": True,
            "dbc_tables": True,
        },
        "cross_reference_checks": {
            "item_to_spell": True,
            "spell_to_enchantment": True,
            "spell_to_spell_icon": True,
            "item_to_display": True,
            "vendor_to_item": True,
        },
        "spell_item_enchantment_condition": {
            "modified": False,
            "reason": "slot restrictions are encoded in Spell.dbc equipped-item masks",
            "sha256": input_hashes["spell_condition"],
        },
        "dbcs": dbc_validation,
        "icons": icon_validation,
        "sql": {
            "world_sha256": sha256(package_world_sql),
            "spell_editor_sha256": sha256(package_spell_sql),
            "repository_copy_matches_package": True,
            "database_imported": False,
        },
        "runtime_testing": {
            "worldserver_started": False,
            "client_started": False,
            "vendor_checked": False,
            "enchant_application_checked": False,
        },
    }
    (args.output / "validation.json").write_text(
        json.dumps(validation, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    write_hash_manifest(args.output)
    print(json.dumps({
        "package": str(args.output),
        "repo_world_sql": str(args.repo_world_sql),
        "world_sql_sha256": validation["sql"]["world_sha256"],
        "spell_editor_sql_sha256": validation["sql"]["spell_editor_sha256"],
        "dbc_validation": dbc_validation,
        "icon_count": len(icon_validation),
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
