# mod-npcbot-banter

`mod-npcbot-banter` is a DB-configurable banter engine for AzerothCore 3.3.5. It is meant for NPCBots, fake-player creatures, mercenaries, or any custom companion NPCs that should feel more like party members and less like red-name cardboard with a sword.

The module does **not** require direct Trickerer NPCBot internals. It selects nearby speaker creatures from `mod_npcbot_banter_speakers`, checks DB-driven filters, then emits a line through one of several chat styles.

## Main features

- DB-configurable events, speakers, fake player names, filters, weights, chances, and cooldowns.
- Player-like chat packet mode using AzerothCore `ChatHandler::BuildChatPacket()` with `CHAT_MSG_SAY`, `CHAT_MSG_PARTY`, `CHAT_MSG_RAID`, `CHAT_MSG_GUILD`, `CHAT_MSG_YELL`, and `CHAT_MSG_WHISPER`.
- Formatted-system fallback mode that mimics ActiveChat-style channel output with clickable `|Hplayer:name|h[name]|h` links.
- Old native NPC chat mode if you intentionally want `Creature::Say`, `Creature::Yell`, or `Creature::Whisper`.
- Optional fake-player name pool for generic fake-player creature entries.
- Context filters for map, zone, area, player class, race, speaker class, race, level, group size, health, combat state, dead/alive state, specific speaker entry, and specific killed/target creature entry.

## Install

Place the folder in:

```text
azerothcore/modules/mod-npcbot-banter
```

Re-run CMake and rebuild worldserver.

Copy:

```text
conf/mod_npcbot_banter.conf.dist
```

into your server config folder as:

```text
mod_npcbot_banter.conf
```

Import the world SQL:

```text
data/sql/db-world/base/mod_npcbot_banter.sql
```

If you already installed the first draft of this module, import this migration too:

```text
data/sql/db-world/updates/mod_npcbot_banter_player_chat_update.sql
```

## Chat render modes

The important config is:

```ini
NpcBotBanter.ChatPacketMode = 1
```

Values:

```text
0 = formatted system fallback
1 = raw player-like SMSG_MESSAGECHAT packets
2 = native NPC chat
```

Mode `1` is the fun one. It builds real chat packets with player chat types such as `CHAT_MSG_PARTY` instead of monster chat types. On most 3.3.5-era clients, this is the closest server-side route to making a creature/fake-player speaker look like a player in chat. If your client refuses to display creature GUIDs cleanly for player chat types, switch to mode `0`, which formats the line like chat and sends it as system text. That fallback is the same broad trick used by Lua scripts that call `SendWorldMessage()` with colored chat-link strings.

## Output types

Set `mod_npcbot_banter_lines.output_type`:

```text
0  = player-like SAY
1  = player-like YELL
2  = player-like WHISPER to triggering player
3  = native text emote
4  = player-like PARTY
5  = player-like RAID
6  = player-like GUILD
7  = faux WORLD/system line
8  = forced native NPC SAY
9  = forced native NPC YELL
10 = forced native NPC WHISPER
```

Output types `0`, `1`, `2`, `4`, `5`, and `6` obey `NpcBotBanter.ChatPacketMode`.

Output type `7` is intentionally formatted-system only. It imitates a world channel rather than trying to inject into a real channel object.

Output types `8`, `9`, and `10` always use native creature chat.

## Tables

### `mod_npcbot_banter_speakers`

Add creature entries that are allowed to speak.

```sql
REPLACE INTO `mod_npcbot_banter_speakers`
(`entry`, `enabled`, `name_override`, `use_name_pool`, `fallback_class`, `fallback_race`, `comment`)
VALUES
(832714, 1, '', 1, 0, 0, 'Fake player creature entry');
```

`use_name_pool = 1` assigns stable fake player names from `mod_npcbot_banter_names` per creature GUID. This is useful if the creature template name is generic, like `Fake Player`.

`name_override` forces one name for that creature entry.

`fallback_class` controls class-colored links when no name-pool class is used:

```text
1 Warrior, 2 Paladin, 3 Hunter, 4 Rogue, 5 Priest, 6 Death Knight, 7 Shaman, 8 Mage, 9 Warlock, 11 Druid
```

### `mod_npcbot_banter_names`

Optional fake-player name pool. The base SQL includes a large starter list inspired by the uploaded `npc_name.lua` style.

```sql
REPLACE INTO `mod_npcbot_banter_names`
(`enabled`, `weight`, `name`, `class_id`, `race_id`, `comment`)
VALUES
(1, 1, 'Stormbringer', 1, 1, 'Example fake player name');
```

### `mod_npcbot_banter_lines`

This is where the lines live.

```sql
INSERT INTO `mod_npcbot_banter_lines`
(`event_id`, `enabled`, `weight`, `chance_pct`, `cooldown_ms`, `output_type`, `speaker_entry`, `target_entry`, `map_id`, `zone_id`, `area_id`, `min_group_size`, `text`)
VALUES
(4, 1, 100, 100, 60000, 4, 0, 19899, 547, -1, -1, 2, 'Totem down. Mennu is about to become significantly less smug.');
```

That example means: on creature kill, when target entry `19899` dies in map `547`, speak in party chat, requiring at least a two-person group.

## Supported events

```text
1  LOGIN
2  LOGOUT
3  LEVEL_UP
4  CREATURE_KILL
5  PLAYER_DEATH
6  PLAYER_RESURRECT
7  LOW_HEALTH
8  IDLE
9  ENTER_COMBAT
10 LEAVE_COMBAT
11 AREA_CHANGE
```

## Tokens

You can use these in line text:

```text
{player}
{speaker}
{speakerlink}
{target}
{level}
{map}
{zone}
{area}
{class}
{hp}
{mana}
```

Example:

```sql
INSERT INTO `mod_npcbot_banter_lines`
(`event_id`, `output_type`, `text`)
VALUES
(7, 4, '{player}, your health is at {hp}%. That is not a number. That is a theological emergency.');
```

## Practical notes

If party chat does not appear exactly like true player party chat on your client, set:

```ini
NpcBotBanter.ChatPacketMode = 0
```

That mode will still keep the channel illusion, with class-colored clickable fake player names. It will not be red NPC say text.

For real NPCBots that already have good names, leave `use_name_pool = 0`.

For fake-player creatures that all share one boring template name, set `use_name_pool = 1`.

If you want only hired/nearby companions to talk, keep `RequireFriendlySpeakers = 1` and add only those entries to `mod_npcbot_banter_speakers`.

If you want ambient fake-player chatter, use `output_type = 7` for faux world lines and increase cooldowns aggressively. Otherwise you will create Barrens chat with a machine gun. Powerful, yes. Wise, no.

## Phrase/cluster response engine

This version also listens to real player chat through `PlayerScript::OnPlayerChat` overloads and attempts to match the message against DB-configured intent buckets.

The matcher is deliberately simple, fast, and inspectable. It normalizes chat by lowercasing it, stripping punctuation, collapsing spaces, and removing apostrophes, so `what's up?`, `whats up`, and `WHAT'S UP!!!` become comparable. It then scores each enabled intent from its triggers.

### Response tables

#### `mod_npcbot_banter_response_intents`

An intent is the broad thing the player probably means: greeting, thanks, pull request, heal request, mana break, loot complaint, wipe recovery, and so on.

Important columns:

```text
priority                 Higher wins when multiple intents match.
chance_pct               Chance that this intent may fire after matching.
cooldown_ms              Global cooldown for this specific intent.
per_player_cooldown_ms   Per-player cooldown for this specific intent.
min_score                Required total trigger score.
speaker_range            Nearby range used to find a speaking bot.
output_type              Default response output type.
max_responses            Usually 1. Higher can create call-and-response chaos.
required_chat_type       -1 for any allowed incoming chat type, otherwise raw ChatMsg enum value.
```

The default seed includes intent buckets for greetings, AFK/BRB, thanks, praise, laughter, ready/pull/go, wait/hold, mana/OOM, heal requests, tank/aggro, buffs, food/water, summons/portals, LFG/LFM, directions, quest help, wipes, loot/RNG, DPS meters, CC, PvP, farming, bugs, salt/insults, confusion, Thunderfury, retail complaints, addons/gearscore, class advice, resets, trade, mounts, fire/void zones, snacks, and bot-command-ish phrases.

#### `mod_npcbot_banter_response_triggers`

Each trigger contributes score to an intent, or blocks it.

```text
match_type 0 = contains phrase
match_type 1 = exact message
match_type 2 = starts with
match_type 3 = ends with
match_type 4 = all words in pattern must appear
match_type 5 = any word in pattern may appear
```

`required = 1` means the trigger must match for the intent to be eligible.

`negative = 1` means the intent is rejected if that trigger matches. This is useful for traps like avoiding a generic `go` intent when someone says `do not go`.

Example:

```sql
INSERT INTO `mod_npcbot_banter_response_triggers`
(`intent_id`, `match_type`, `pattern`, `score`, `required`, `negative`, `comment`)
VALUES
(1, 1, 'hi', 6, 0, 0, 'Exact greeting'),
(1, 0, 'how are you', 5, 0, 0, 'Greeting phrase'),
(6, 4, 'ready pull', 6, 0, 0, 'Ready/pull word cluster'),
(6, 0, 'do not pull', 20, 0, 1, 'Block pull intent');
```

#### `mod_npcbot_banter_response_lines`

Weighted canned lines for an intent.

`output_type = -1` means the response mirrors the incoming channel naturally: say replies in say, party replies in party, guild replies in guild, and so on.

Example:

```sql
INSERT INTO `mod_npcbot_banter_response_lines`
(`intent_id`, `weight`, `output_type`, `text`)
VALUES
(1, 1, -1, 'hey {player}'),
(1, 1, -1, 'alive, caffeinated, and emotionally prepared for loot disappointment.'),
(7, 1, -1, 'hard stop. let mana and dignity recover.');
```

### Response config

The important knobs are:

```ini
NpcBotBanter.Responses.Enable = 1
NpcBotBanter.Responses.GlobalCooldownMs = 1500
NpcBotBanter.Responses.PerPlayerCooldownMs = 4500
NpcBotBanter.Responses.MinDelayMs = 800
NpcBotBanter.Responses.MaxDelayMs = 3500
```

The short delay matters. Instant bot replies feel uncanny, like Clippy joined your dungeon group and took hostages. A small random delay makes the response feel much more like party chatter.

### Existing installs

If you already installed the player-chat version, run:

```text
data/sql/db-world/updates/mod_npcbot_banter_response_system_update.sql
```

If this is a fresh install, the base SQL already includes the response schema and seed data.
