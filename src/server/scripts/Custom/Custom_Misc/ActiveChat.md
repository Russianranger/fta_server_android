# ActiveChat

`active_chat.cpp` is the native replacement for `F:\Desktop\Dinklepack\lua_scripts\ActiveChat\npcTalk.lua`.

It deliberately treats ambient chat as a presentation feature, rather than a fake-player simulation:

- It owns one lightweight `WorldScript` timer. There are no nearby-unit, grid, or per-player scans.
- It waits for the configured connected-player count, then randomly schedules a short line or an ordered scene.
- Scenes reserve their speakers and emit one line at a time, preventing the random overlapping replies of the old Lua timer.
- Stream switches independently control world, trade, LFG, PvP, and optional guild-style presentation.
- Speaker, line, and scene history reduce immediate repetition. One placeholder context is reserved for
  an entire scene, so its participants do not appear to change dungeon or zone in the middle of a conversation.
- Messages are `CHAT_MSG_SYSTEM` packets with cosmetic formatting only. The full dialogue uses the stream color (for example, World and Guild), while no real-player chat packet, account, guild, or character state is fabricated.

## SQL content and cache

The world migration `2026_08_04_00_active_chat_content.sql` restores the retired Lua library and keeps
the newer native lines. Its initial content is deliberately larger than the Lua source: 493 standalone
lines plus 273 multi-line scenes (1,034 scene steps), with 245 names and 249 placeholder values.

Content is editable in these world tables:

- `active_chat_line`: standalone copy, channel, weight, and enabled state.
- `active_chat_scene`: scene channel, weight, enabled state, and curator-facing name.
- `active_chat_scene_step`: ordered scene messages and reusable `speaker_slot` values (0 through 7).
- `active_chat_name`: cosmetic speaker names and selection weights.
- `active_chat_token`: values for `zone`, `dungeon`, `role`, `class`, and `bg` placeholders.

The server reads all five tables once during worldserver startup. The timed chat update performs no SQL
queries. After editing rows, use `.activechat reload` to build and validate a replacement cache. The old
cache remains installed if validation fails. An active scene is cancelled before reload so it cannot hold
pointers into replaced content.

Valid channel strings are `world`, `trade`, `lfg`, `pvp`, and `guild`. Set `enabled = 0` instead of deleting
seed rows when temporarily curating content. `weight` is clamped to 1 through 10,000 at load time. Use IDs
above 1,000,000 for locally added rows to avoid future seed-ID overlap.

`tools/generate_active_chat_sql.py` is the reproducible maintainer-side importer used to build the seed.
It is not used by worldserver and is not on the timed update path.

## Runtime controls

GM commands:

```
.activechat status
.activechat on
.activechat off
.activechat reset
.activechat reload
.activechat next [world|trade|lfg|pvp|guild|scene]
```

`on` and `off` are temporary for the current worldserver process. `reset` returns to `ActiveChat.Enable`.
`reload` performs the explicit world-DB read and atomically replaces the in-memory content cache.
`next` is useful for reviewing copy immediately; it can preview content even while the scheduler is configured off.

## Configuration

The `ActiveChat.*` settings live in `worldserver.conf`. The source distribution default and the two Dinklepack copies are intentionally synchronized. The scheduler remains disabled by default. The world database migration is required for the full content pool; a small compiled emergency pool is retained so a missing migration cannot prevent worldserver startup.

Keep `npcTalk.lua` disabled. It is retained only as an archival source for the original talk tables.
