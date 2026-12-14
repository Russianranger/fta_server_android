#!/usr/bin/env python3
"""Build the ActiveChat world-DB seed from the retired Lua library and C++ fallback pool.

The generated migration uses stable IDs and INSERT IGNORE, so applying it again does not
overwrite administrator edits. This is a maintainer utility; worldserver reads only SQL.
"""

from __future__ import annotations

import argparse
import ast
from dataclasses import dataclass
from pathlib import Path
import re


CHANNELS = {
    "World": "world",
    "Trade": "trade",
    "LookingForGroup": "lfg",
    "Pvp": "pvp",
    "Guild": "guild",
}


@dataclass(frozen=True)
class Line:
    id: int
    channel: str
    text: str
    source: str


@dataclass(frozen=True)
class Scene:
    id: int
    channel: str
    name: str
    steps: tuple[tuple[int, str], ...]
    source: str


def _lua_strings(source: str) -> list[str]:
    """Extract quoted Lua strings while ignoring comments."""
    result: list[str] = []
    index = 0
    while index < len(source):
        if source.startswith("--[[", index):
            end = source.find("]]", index + 4)
            index = len(source) if end < 0 else end + 2
            continue
        if source.startswith("--", index):
            end = source.find("\n", index + 2)
            index = len(source) if end < 0 else end + 1
            continue
        if source[index] not in {'"', "'"}:
            index += 1
            continue

        quote = source[index]
        index += 1
        value: list[str] = []
        while index < len(source):
            char = source[index]
            if char == "\\" and index + 1 < len(source):
                escaped = source[index + 1]
                value.append({"n": "\n", "r": "\r", "t": "\t"}.get(escaped, escaped))
                index += 2
                continue
            if char == quote:
                index += 1
                break
            value.append(char)
            index += 1
        result.append("".join(value))
    return result


def _matching_brace(source: str, start: int) -> int:
    depth = 0
    quote: str | None = None
    escaped = False
    block_comment = False
    line_comment = False
    index = start
    while index < len(source):
        char = source[index]
        if block_comment:
            if source.startswith("]]", index):
                block_comment = False
                index += 2
            else:
                index += 1
            continue
        if line_comment:
            if char == "\n":
                line_comment = False
            index += 1
            continue
        if quote:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == quote:
                quote = None
            index += 1
            continue
        if source.startswith("--[[", index):
            block_comment = True
            index += 4
            continue
        if source.startswith("--", index):
            line_comment = True
            index += 2
            continue
        if char in {'"', "'"}:
            quote = char
        elif char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                return index
        index += 1
    raise ValueError("unterminated Lua/C++ table")


def _lua_top_level_entries(path: Path) -> list[list[str]]:
    source = path.read_text(encoding="utf-8-sig")
    declaration = source.index("local text")
    start = source.index("{", declaration)
    end = _matching_brace(source, start)
    body = source[start + 1 : end]

    entries: list[str] = []
    depth = 0
    quote: str | None = None
    escaped = False
    block_comment = False
    line_comment = False
    entry_start = 0
    index = 0
    while index < len(body):
        char = body[index]
        if block_comment:
            if body.startswith("]]", index):
                block_comment = False
                index += 2
            else:
                index += 1
            continue
        if line_comment:
            if char == "\n":
                line_comment = False
            index += 1
            continue
        if quote:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == quote:
                quote = None
            index += 1
            continue
        if body.startswith("--[[", index):
            block_comment = True
            index += 4
            continue
        if body.startswith("--", index):
            line_comment = True
            index += 2
            continue
        if char in {'"', "'"}:
            quote = char
        elif char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
        elif char == "," and depth == 0:
            value = body[entry_start:index].strip()
            if value:
                entries.append(value)
            entry_start = index + 1
        index += 1

    tail = body[entry_start:].strip()
    if tail:
        entries.append(tail)

    return [_lua_strings(entry) for entry in entries if not entry.lstrip().startswith("[0]")]


def _lua_named_array(path: Path, name: str) -> list[str]:
    source = path.read_text(encoding="utf-8-sig")
    match = re.search(rf"\blocal\s+{re.escape(name)}\s*=\s*\{{", source)
    if not match:
        raise ValueError(f"could not find Lua array {name} in {path}")
    start = source.index("{", match.start())
    return _lua_strings(source[start : _matching_brace(source, start) + 1])


def _cpp_string(value: str) -> str:
    return ast.literal_eval(f'"{value}"')


def _cpp_fallback(cpp_path: Path) -> tuple[list[tuple[str, str]], list[tuple[str, str, tuple[tuple[int, str], ...]]]]:
    source = cpp_path.read_text(encoding="utf-8")
    lines_start = source.index("constexpr std::array<SingleLine")
    lines_end = source.index("constexpr SceneStep", lines_start)
    line_pattern = re.compile(r'\{\s*Channel::(\w+)\s*,\s*"((?:\\.|[^"\\])*)"\s*\}')
    lines = [(CHANNELS[channel], _cpp_string(text)) for channel, text in line_pattern.findall(source[lines_start:lines_end])]

    step_arrays: dict[str, tuple[tuple[int, str], ...]] = {}
    step_pattern = re.compile(r'\{\s*(\d+)\s*,\s*"((?:\\.|[^"\\])*)"\s*\}')
    for match in re.finditer(r"constexpr SceneStep\s+(\w+)\[\]\s*=\s*\{", source):
        start = source.index("{", match.start())
        end = _matching_brace(source, start)
        step_arrays[match.group(1)] = tuple(
            (int(speaker), _cpp_string(text)) for speaker, text in step_pattern.findall(source[start : end + 1])
        )

    scenes_start = source.index("constexpr std::array<Scene")
    scenes_end = source.index("template <typename T", scenes_start)
    scene_pattern = re.compile(r"\{\s*Channel::(\w+)\s*,\s*(\w+)\s*,")
    scenes = [
        (CHANNELS[channel], array_name, step_arrays[array_name])
        for channel, array_name in scene_pattern.findall(source[scenes_start:scenes_end])
    ]
    return lines, scenes


def _sql(value: str) -> str:
    clean = value.replace("\x00", "").replace("\r", " ").replace("\n", " ")
    return "'" + clean.replace("\\", "\\\\").replace("'", "''") + "'"


def _insert(table: str, columns: tuple[str, ...], rows: list[tuple[object, ...]], batch_size: int = 200) -> str:
    statements: list[str] = []
    quoted_columns = ", ".join(f"`{column}`" for column in columns)
    for start in range(0, len(rows), batch_size):
        values = []
        for row in rows[start : start + batch_size]:
            values.append("(" + ", ".join(str(value) if isinstance(value, int) else _sql(value) for value in row) + ")")
        statements.append(f"INSERT IGNORE INTO `{table}` ({quoted_columns}) VALUES\n" + ",\n".join(values) + ";")
    return "\n\n".join(statements)


def build(legacy_dir: Path, cpp_path: Path) -> str:
    world_entries = _lua_top_level_entries(legacy_dir / "talk_text" / "npc_text.lua")
    guild_entries = _lua_top_level_entries(legacy_dir / "talk_text" / "npc_text_guild.lua")
    cpp_lines, cpp_scenes = _cpp_fallback(cpp_path)

    lines: list[Line] = []
    scenes: list[Scene] = []
    next_line = 1
    next_scene = 1
    for channel, entries, label in (("world", world_entries, "Legacy world"), ("guild", guild_entries, "Legacy guild")):
        for entry in entries:
            if len(entry) == 1:
                lines.append(Line(next_line, channel, entry[0], "legacy_lua"))
                next_line += 1
                continue
            speaker_count = min(5, len(entry))
            steps = tuple((index % speaker_count, text) for index, text in enumerate(entry))
            scenes.append(Scene(next_scene, channel, f"{label} {next_scene:04d}", steps, "legacy_lua"))
            next_scene += 1

    existing_lines = {(line.channel, line.text) for line in lines}
    next_native_line = 100001
    for channel, text in cpp_lines:
        if channel not in CHANNELS.values() or (channel, text) in existing_lines:
            continue
        lines.append(Line(next_native_line, channel, text, "native_cpp"))
        existing_lines.add((channel, text))
        next_native_line += 1

    next_native_scene = 100001
    for channel, name, steps in cpp_scenes:
        scenes.append(Scene(next_native_scene, channel, name, steps, "native_cpp"))
        next_native_scene += 1

    talk_path = legacy_dir / "npcTalk.lua"
    names = list(dict.fromkeys(_lua_strings((legacy_dir / "npc_name.lua").read_text(encoding="utf-8-sig"))))
    legacy_name_count = len(names)
    cpp_source = cpp_path.read_text(encoding="utf-8")
    names_match = re.search(r"constexpr std::array<std::string_view,\s*\d+> Names\s*=\s*\{", cpp_source)
    if not names_match:
        raise ValueError("could not find compiled fallback names")
    names_start = cpp_source.index("{", names_match.start())
    for name in _lua_strings(cpp_source[names_start : _matching_brace(cpp_source, names_start) + 1]):
        if name not in names:
            names.append(name)

    token_values = {
        "zone": _lua_named_array(talk_path, "zones"),
        "dungeon": _lua_named_array(talk_path, "instances"),
        "role": [value.lower() for value in _lua_named_array(talk_path, "roles")],
        "class": [value.lower() for value in _lua_named_array(talk_path, "classes")],
        "bg": _lua_named_array(talk_path, "battlegrounds"),
    }
    cpp_token_arrays = {"zone": "Zones", "dungeon": "Dungeons", "role": "Roles", "class": "Classes", "bg": "Battlegrounds"}
    for key, cpp_name in cpp_token_arrays.items():
        match = re.search(rf"constexpr std::array<std::string_view,\s*\d+> {cpp_name}\s*=\s*\{{", cpp_source)
        if not match:
            raise ValueError(f"could not find compiled fallback token array {cpp_name}")
        start = cpp_source.index("{", match.start())
        token_values[key].extend(_lua_strings(cpp_source[start : _matching_brace(cpp_source, start) + 1]))
        token_values[key] = list(dict.fromkeys(token_values[key]))

    name_rows = [
        (index, name, 1, 1, "legacy_lua" if index <= legacy_name_count else "native_cpp")
        for index, name in enumerate(names, 1)
    ]
    token_rows: list[tuple[object, ...]] = []
    token_id = 1
    for key, values in token_values.items():
        for value in values:
            token_rows.append((token_id, key, value, 1, 1, "legacy_lua"))
            token_id += 1
    line_rows = [(line.id, line.channel, line.text, 1, 1, line.source) for line in lines]
    scene_rows = [(scene.id, scene.channel, scene.name, 1, 1, scene.source) for scene in scenes]
    step_rows = [
        (scene.id, order, speaker, text, 1)
        for scene in scenes
        for order, (speaker, text) in enumerate(scene.steps, 1)
    ]

    header = f"""-- ActiveChat SQL-backed content cache.
-- Generated from the retired Lua library plus the native C++ fallback pool.
-- Seed totals: {len(name_rows)} names, {len(token_rows)} tokens, {len(line_rows)} standalone lines,
--              {len(scene_rows)} scenes, {len(step_rows)} scene steps.
-- INSERT IGNORE deliberately preserves administrator edits when this migration is reapplied.

CREATE TABLE IF NOT EXISTS `active_chat_name` (
  `id` int unsigned NOT NULL,
  `name` varchar(64) NOT NULL,
  `weight` smallint unsigned NOT NULL DEFAULT '1',
  `enabled` tinyint unsigned NOT NULL DEFAULT '1',
  `source` varchar(32) NOT NULL DEFAULT 'custom',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_active_chat_name` (`name`),
  KEY `idx_active_chat_name_enabled` (`enabled`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `active_chat_token` (
  `id` int unsigned NOT NULL,
  `token_key` varchar(24) NOT NULL,
  `value` varchar(191) NOT NULL,
  `weight` smallint unsigned NOT NULL DEFAULT '1',
  `enabled` tinyint unsigned NOT NULL DEFAULT '1',
  `source` varchar(32) NOT NULL DEFAULT 'custom',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_active_chat_token` (`token_key`, `value`),
  KEY `idx_active_chat_token_enabled_key` (`enabled`, `token_key`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `active_chat_line` (
  `id` int unsigned NOT NULL,
  `channel` varchar(16) NOT NULL DEFAULT 'world',
  `text` text NOT NULL,
  `weight` smallint unsigned NOT NULL DEFAULT '1',
  `enabled` tinyint unsigned NOT NULL DEFAULT '1',
  `source` varchar(32) NOT NULL DEFAULT 'custom',
  PRIMARY KEY (`id`),
  KEY `idx_active_chat_line_enabled_channel` (`enabled`, `channel`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `active_chat_scene` (
  `id` int unsigned NOT NULL,
  `channel` varchar(16) NOT NULL DEFAULT 'world',
  `name` varchar(100) NOT NULL,
  `weight` smallint unsigned NOT NULL DEFAULT '1',
  `enabled` tinyint unsigned NOT NULL DEFAULT '1',
  `source` varchar(32) NOT NULL DEFAULT 'custom',
  PRIMARY KEY (`id`),
  KEY `idx_active_chat_scene_enabled_channel` (`enabled`, `channel`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `active_chat_scene_step` (
  `scene_id` int unsigned NOT NULL,
  `step_order` smallint unsigned NOT NULL,
  `speaker_slot` tinyint unsigned NOT NULL DEFAULT '0',
  `text` text NOT NULL,
  `enabled` tinyint unsigned NOT NULL DEFAULT '1',
  PRIMARY KEY (`scene_id`, `step_order`),
  KEY `idx_active_chat_scene_step_enabled` (`enabled`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
"""

    sections = [
        _insert("active_chat_name", ("id", "name", "weight", "enabled", "source"), name_rows),
        _insert("active_chat_token", ("id", "token_key", "value", "weight", "enabled", "source"), token_rows),
        _insert("active_chat_line", ("id", "channel", "text", "weight", "enabled", "source"), line_rows),
        _insert("active_chat_scene", ("id", "channel", "name", "weight", "enabled", "source"), scene_rows),
        _insert("active_chat_scene_step", ("scene_id", "step_order", "speaker_slot", "text", "enabled"), step_rows),
    ]
    return header + "\n" + "\n\n".join(sections) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--legacy-dir", required=True, type=Path)
    parser.add_argument("--cpp", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()

    sql = build(args.legacy_dir, args.cpp)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(sql, encoding="utf-8", newline="\n")
    print(f"wrote {args.output} ({len(sql.encode('utf-8')):,} bytes)")


if __name__ == "__main__":
    main()
