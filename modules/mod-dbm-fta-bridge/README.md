# DBM-FTA Bridge

Server-side transport for DBM-FromTheAshes.

The bridge sends passive `LANG_ADDON` whisper packets to the player using the `FTA1` addon prefix. It publishes audited encounter manifest rows so the DBM-FromTheAshes client addon can prefer live server config values over static fallback data.

## What it does

- Sends `CLASSIFY`, `TIMER`, `REPLACE`, `DISABLE`, and `ADDED` bridge payloads to DBM-FromTheAshes.
- Provides whitelisted server-side NPCBot mechanic callouts for the current proof batch.
- Optionally mirrors bot callouts to DBM-FromTheAshes through `BOT_CALLOUT` payloads.
- Keeps passive config-backed manifest rows as the source for configured DBM timer rules.
- Documents selective live-state payloads for a future dynamic-state bridge, but does not send them yet.
- Reads only real worldserver config keys already consumed by the current C++ boss scripts.
- Sends data on login, on relevant map changes, or through a GM/debug command.
- Throttles automatic sends per player.
- Appends server/client map metadata to each payload for client diagnostics and alias lookup.
- Logs each exact payload when `DBMFTABridge.Debug = 1`.

## What it does not do

- Does not control boss behavior.
- Does not implement NPCBot tactical behavior.
- Does not let the client command bots.
- Does not announce every aura.
- Does not send live encounter-state events yet.
- Does not use live sync for simple config-backed cooldowns already solved by passive manifest payloads.
- Does not require a DBM:NewMod hook and does not touch DBM-Core.

## Proof targets

- Leotheras the Blind: `SerpentShrine.Leotheras.DemonPhaseDelayMs`, boss entry `21215`, module `DBM-Serpentshrine/Leotheras`, placeholder spell `39088`.
- Lady Vashj: `SerpentShrine.LadyVashj.TaintedElemental.SpawnIntervalMs`, boss entry `21212`, module `DBM-Serpentshrine/Vashj`, placeholder spell `39088`.
- Hex Lord Malacrass: `HexLord.MindControlReplacement.*`, boss entry `24239`, module `DBM-ZulAman/Malacrass`, old spell `43550`, replacement spell `43432`.
- Nefarian: `BlackwingLair.Nefarian.DisableMindControl`, boss entry `11583`, module `DBM-BWL/Nefarian-Classic`, disabled spell `22667`.
- Prophet Skeram: `TempleOfAQ.Skeram.UseCyclone` and `TempleOfAQ.Skeram.CycloneSpell`, boss entry `15263`, module `DBM-AQ40/Skeram`, old spell `785`, replacement spell `300359`.
- The Black Morass portal timer: `BlackMorass.GateRespawnDelayMs`, instance timer row `0`, module `DBM-Party-BC/PT`, placeholder spell `33404`.
- Pathaleon the Calculator: `Pathaleon.MindControlReplacement.*`, boss entry `19220`, module `DBM-Party-BC/565`, old spell `35280`, replacement spell `118`.
- Lady Vashj Static Charge bot callout: spell `38280`, module `DBM-Serpentshrine/Vashj`, message `Static Charge on me!`.
- Brutallus Burn bot callout: spell `46394`, module `DBM-Sunwell/Brutallus`, message `Burn on me!`.
- Molten Core bot callouts: Geddon Living Bomb `20475` and Ignite Mana `19659`; Magmadar Lava Bomb `19411` and ranged Lava Bomb `20474`; Gehennas Rain of Fire `19717`.
- Shade of Aran Flame Wreath bot callout: spell `29946`, module `DBM-Karazhan/Aran`, message `Flame Wreath on me!`.
- Terestian Illhoof Sacrifice bot callout: spell `30115`, module `DBM-Karazhan/TerestianIllhoof`, message `Sacrifice on me!`.
- Vaelastrasz Burning Adrenaline bot callout: spell `18173`, module `DBM-BWL/Vaelastrasz`, message `Burning Adrenaline on me!`.
- Fankriss Entangle bot callout: spells `1121`, `720`, and `731`, module `DBM-AQ40/Fankriss`, message `Entangle on me!`.
- Naxx40 bot callouts: Maexxna Web Wrap `28622`, Sapphiron Ice Block `28522`, and Kel'Thuzad Shadow Fissure `27810`, Frost Blast `27808`, Chains `300352`, and Detonate Mana `27819`, module pack `DBM-VanillaNaxx`.
- Outland 5-man bot callouts: Omor Treacherous Aura `30695`; Maker Transmogrify `118` and Volatile Cloud `300371`; Shirrak Chain Beam `502617`; Maladaar Stolen Soul `32346`; Pandemonius Veil of Shadow `300392`; Tavarok Crystal Prison `32361`; Anzu Cyclone `40321` and Spell Bomb `40303`; Ikiss Polymorph `38245`; Murmur's Touch `33711`; Black Stalker Static Charge `31715`; Thespia Enveloping Winds `31718` and Lung Burst `31481`; Steamrigger Electrified Net `35107`; Pathaleon Domination `35280` and Polymorph `118`; Thorngrin Sacrifice `34661`; Skyriss Domination `37162` and Mind Rend `36924`.

Map alignment:

- SSC server map `548`, DBM/client map `781`.
- Sunwell Plateau server map `580`, DBM/client map `790`.
- Molten Core server map `409`, DBM/client map `697`.
- Karazhan server map `532`, DBM/client map `800`.
- Zul'Aman server map `568`, DBM/client map `782`.
- BWL server map `469`, DBM/client map `756`.
- AQ40 server map `531`, DBM/client map `767`.
- Naxx40 server map `533`, DBM/client map `536`.
- Black Morass server map `269`, DBM/client map `730`.
- Mechanar server map `554`, DBM/client map `731`.
- Outland 5-man callout maps: Ramparts `543/723`, Blood Furnace `542/798`, Auchenai Crypts `558/711`, Mana-Tombs `557/724`, Sethekk Halls `556/729`, Shadow Labyrinth `555/732`, Underbog `546/727`, Steamvault `545/728`, Botanica `553/735`, Arcatraz `552/799`.

## Install

1. Place this folder at:
   `modules/mod-dbm-fta-bridge`
2. Copy `conf/DBMFTABridge.conf.dist` into your worldserver config chain if your module loader does not do that automatically.
3. Re-run CMake and rebuild the server.
4. Make sure the DBM-FromTheAshes client addon is installed and enabled.

## GM/debug commands

- `.dbmfta status` shows payload count, payload type counts, enabled/debug state, prefix, throttle, send toggles, target toggles, bot callout settings, and passive/no-broad-live-sync status.
- `.dbmfta send` sends the manifest to your client immediately.
- `.dbmfta reload` reloads bridge config and rebuilds payload rows.

Expected payload count is `16` with current Dinklepack config values and all current bridge targets enabled. Expected payload type mix is `CLASSIFY=7, TIMER=4, REPLACE=3, DISABLE=1, ADDED=1, MODULE=0`.

## Payload shapes

The first `mapId` field is the DBM/client map ID. The trailing map fields preserve the real server map ID and DBM/client map ID.

```text
CLASSIFY|mapId|bossEntry|moduleFolder|moduleId|classification|replacementModule|source|serverMapId|clientMapId
TIMER|mapId|bossEntry|moduleFolder|moduleId|spellId|firstSeconds|cooldownSeconds|spellName|timerType|visibility|sourceConfigKey|sourceValue|sourceUnits|serverMapId|clientMapId
REPLACE|mapId|bossEntry|moduleFolder|moduleId|oldSpellId|newSpellId|visibility|sourceConfigKey|sourceValue|serverMapId|clientMapId
DISABLE|mapId|bossEntry|moduleFolder|moduleId|spellId|visibility|sourceConfigKey|sourceValue|serverMapId|clientMapId
ADDED|mapId|bossEntry|moduleFolder|moduleId|spellId|firstSeconds|cooldownSeconds|spellName|timerType|visibility|sourceConfigKey|sourceValue|sourceUnits|serverMapId|clientMapId
BOT_CALLOUT|mapId|bossEntry|moduleFolder|moduleId|botGuid|botName|spellId|mechanicName|message|calloutType|serverMapId|clientMapId

Future selective live-state payloads, not emitted by this module yet:

ENCOUNTER_START|mapId|bossEntry|moduleFolder|moduleId|bossGuid|serverMapId|clientMapId
ENCOUNTER_END|mapId|bossEntry|moduleFolder|moduleId|result|serverMapId|clientMapId
TIMER_START|mapId|bossEntry|moduleFolder|moduleId|spellId|durationSeconds|label|timerType|reason|serverMapId|clientMapId
TIMER_STOP|mapId|bossEntry|moduleFolder|moduleId|spellId|reason|serverMapId|clientMapId
PHASE|mapId|bossEntry|moduleFolder|moduleId|phase|label|serverMapId|clientMapId
SNAPSHOT|mapId|bossEntry|moduleFolder|moduleId|phase|timerData|serverMapId|clientMapId
```

Current Dinklepack config examples:

```text
TIMER|781|21215|DBM-Serpentshrine|Leotheras|39088|45.35|45.35|Demon Phase|phase|timer|SerpentShrine.Leotheras.DemonPhaseDelayMs|45350|ms|548|781
TIMER|781|21212|DBM-Serpentshrine|Vashj|39088|40.00|40.00|Tainted Elemental|next|timer_warning|SerpentShrine.LadyVashj.TaintedElemental.SpawnIntervalMs|40000|ms|548|781
REPLACE|782|24239|DBM-ZulAman|Malacrass|43550|43432|suppress_or_replace|HexLord.MindControlReplacement.SpellId|43432|568|782
DISABLE|756|11583|DBM-BWL|Nefarian-Classic|22667|suppress_or_replace|BlackwingLair.Nefarian.DisableMindControl|1|469|756
REPLACE|767|15263|DBM-AQ40|Skeram|785|300359|suppress_or_replace|TempleOfAQ.Skeram.CycloneSpell|300359|531|767
TIMER|730|0|DBM-Party-BC|PT|33404|30.00|30.00|Next Portal|cd|timer|BlackMorass.GateRespawnDelayMs|30000|ms|269|730
REPLACE|731|19220|DBM-Party-BC|565|35280|118|suppress_or_replace|Pathaleon.MindControlReplacement.SpellId|118|554|731
ADDED|731|19220|DBM-Party-BC|565|118|10.00|27.00|Mind Control Replacement|cd|timer_warning|Pathaleon.MindControlReplacement.SpellId|118|spellId|554|731
BOT_CALLOUT|781|21212|DBM-Serpentshrine|Vashj|123456|Botname|38280|Static Charge|Static Charge on me!|MOVE_AWAY_FROM_ME|548|781
BOT_CALLOUT|790|24882|DBM-Sunwell|Brutallus|123460|Burnbot|46394|Burn|Burn on me!|MOVE_AWAY_FROM_ME|580|790
BOT_CALLOUT|723|17308|DBM-Party-BC|528|123457|Aurabot|30695|Treacherous Aura|Treacherous Aura on me!|MOVE_AWAY_FROM_ME|543|723
BOT_CALLOUT|798|17381|DBM-Party-BC|555|123458|Polymorphbot|118|Transmogrify|Transmogrify on me!|DEBUFF_ON_ME|542|798
BOT_CALLOUT|536|351019|DBM-VanillaNaxx|Kel'Thuzad-Vanilla|123459|Manabot|27819|Detonate Mana|Detonate Mana on me!|MOVE_AWAY_FROM_ME|533|536
```

## NPCBot callout config

```ini
DBMFTABridge.BotCallouts.Enable = 1
DBMFTABridge.BotCallouts.Debug = 0
DBMFTABridge.BotCallouts.UseSay = 1
DBMFTABridge.BotCallouts.UseYell = 0
DBMFTABridge.BotCallouts.SendAddonMirror = 1
DBMFTABridge.BotCallouts.DefaultCooldownMs = 5000
DBMFTABridge.BotCallouts.MaxPerBotPerMinute = 12
DBMFTABridge.BotCallouts.MaxPerEncounterPerMinute = 60
```

The callout helper is server-authoritative and whitelist-only. It currently supports Vashj Static Charge `38280`, Brutallus Burn `46394`, the Molten Core callout batch, Aran Flame Wreath `29946`, Illhoof Sacrifice `30115`, Vaelastrasz Burning Adrenaline `18173`, Fankriss Entangle `1121`/`720`/`731`, the Naxx40 custom-script callout batch, and the Outland 5-man callout batch from explicit boss-script or AuraScript paths. Module-aware helper overloads disambiguate duplicate spell IDs such as `118`. The bot speaks locally through `Creature::Say` by default. The optional addon mirror is outbound-only and cannot command bots.

Runtime proof:

1. Enable bot callouts and temporarily enable debug if you want proof logs.
2. Rebuild/restart the server.
3. Enter SSC, Sunwell Plateau, Molten Core, Karazhan, BWL, AQ40, Naxx40, or a supported Outland 5-man with NPCBots.
4. Pull one implemented boss.
5. Wait for or force the supported target mechanic onto an NPCBot.
6. Confirm the bot says the matching `... on me!` message.
7. If mirror is enabled, run `/ftadbm botcalls` in the client and confirm the stored callout row.
8. Disable `DBMFTABridge.BotCallouts.Enable` and confirm bots no longer announce.

## Runtime verification status

Build verification confirms the module compiles and payload generation aligns with the targeted DBM-Warmane module IDs. Final completion still requires an in-game boss proof where a config change plus server restart changes one real DBM timer without Lua edits, plus an in-game Vashj proof where an NPCBot affected by Static Charge announces once and does not spam.

## Known limits

This module is currently a passive manifest bridge. A future selective live-state bridge should be used only for dynamic server state such as random selected events, actual boss AI timer starts/resets, phase transitions, chained mechanics, and snapshot recovery. It should not duplicate simple config-backed cooldowns already solved by passive payloads.
