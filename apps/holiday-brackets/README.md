# Seasonal encounter brackets

Coren Direbrew and the Headless Horseman support level 60, 70 and 80 groups.
Ahune supports level 70 and 80 groups. NPCBots use the same encounters as players.

During the corresponding holiday, enter Blackrock Depths, Scarlet Monastery's
graveyard or the Slave Pens normally and use the event's existing summon interaction.
The highest player level currently inside the instance chooses the bracket:
60-69 selects 60, 70-79 selects 70, and 80 selects 80. Game masters other than the
summoner do not raise it. Ahune's summoner must be at least 70; the other summoners
must be at least 60. The bracket stays fixed for that attempt, including its adds
and rewards. A late arrival cannot promote an easier boss's loot.

Native holiday dungeon-finder runs retain level-80 encounters and daily bags,
including their existing level-75 entry range. Completion goes to the initiating
LFG group. Regular rewards drop from the boss or Ahune's chest. At 60/70, rare
gear and seasonal collectibles also drop there because those brackets cannot use
the native holiday queues. At 80, rare gear and collectibles retain the native
daily-bag route; no second boss roll is added. Existing level-80 bag currency is
unchanged.

## Gear

The eight encounter/bracket combinations provide 51 corresponding reward choices.
31 reuse existing items; 20 new items occupy 812600-812619. Existing item instances
and template stats are preserved. The new items retain the original models/icons.

- Level 60: Molten Core opening-tier budget, mainly item level 66, plus the existing
  item-level-68 Horseman rings. No sockets. The new trinket use effects are 120 attack
  power, 80 or 90 spell power, and 75 shield block value. Those four auras use
  978600-978603; the original TBC spells are unchanged.
- Level 70: existing item-level-110/115 holiday gear and comparable existing pieces.
  The missing Tankard uses item level 115 and 87.5 DPS. The existing strength cloak
  322098 supplies Ahune's fifth role; its budget is comparable to Karazhan cloaks.
- Level 80: item level 200. Ahune's new cloaks and staff use Naxxramas/heroic-equivalent
  budgets instead of the original item-level-232 versions. The new Tankard has
  143.5 DPS. New Brewmaiden charms provide 111 stamina. Already-owned stronger
  versions remain intact; future event drops use the balanced versions.

New equipment uses the corresponding expansion's epic disenchant table. Existing
item restrictions, shared item cooldown categories and cosmetic effects carry over.
Level-60 Brewmaiden and Pumpkin Soldier guardians also use level-60 weapon damage;
their existing owner-level health/armor and level-70/80 behavior are preserved.

## Encounter integration

`Custom/HolidayEncounterScaling` owns the seasonal creature stat profiles. Both
Timewalking and MapCreatureRates exclude these exact entries, preventing their
normal map scaling from overwriting the locked seasonal bracket. Health, armor,
weapon damage, attack power and numeric spell damage use the appropriate expansion
base stats. Weapon-based and percentage-health mechanics keep their normal semantics.
At level 60 and 70, Coren and Horseman's body/head receive 15% additional health,
rounded up to a whole hit point. Their damage, adds and level-80 health are unchanged.
Ahune and his exposed core share one maximum-health profile and flush transferred
damage at phase transitions. Coren's minions now route to Coren's instance ID rather
than Magmus. Horseman state is independent of the Scarlet Cathedral encounter.

When the player's water bucket lands on an active village fire, nearby available
owned NPCBots throw normal water missiles at nearby active fires. They prefer
different fires, obey range, line of sight, phase, cast/CC/command restrictions and
a three-second response cooldown. They do not start fighting fires independently,
throw extra buckets to players, or complete training-fire quests for the owner.

Horseman's final body death at level 60, 70 or 80 summons one random wardrobe chest
from entries 910950-910958, with equal odds for all nine costumes. Detached head
phases, wipes and resets do not award a chest. It appears two yards from the body
at the nearby ground height and retains the encounter's phase. The temporary
object survives corpse removal and expires after approximately five minutes;
an open wardrobe can finish its native restock cycle before cleanup. The existing
wardrobe loot, sex conditions and shared restock behavior remain unchanged.
Chest loot uses its normal default loot mode, independently of the boss's
bracket-specific equipment loot. No permanent gameobject spawn is written to DB.
All nine wardrobes use the same zero-skill Opening interaction (Lock 57) as normal
unlocked chests. The forward wardrobe-opening migration also repairs existing installs.
The accompanying cache migration raises older client-cache revisions to 18 so a
reconnection refreshes previously cached Lock 0 templates without deleting cache files.
The village Shade also summons one chest beside the pumpkin lantern when it dies
after the successful fire-defense event. The shared reward covers all six village
routes; failure, fleeing and landing before the kill do not award a chest. The
normal pumpkin lantern and nearby quest credit are preserved.

## Build and release

Rebuild worldserver with the new custom scripts registered. Apply
`data/sql/updates/pending_db_world/rev_20261006120000_holiday_brackets_zz_custom.sql`.
Install the additive `Item.dbc` and `Spell.dbc` outputs on the server and inside
`DBFilesClient` in each client's existing Patch-I. Restart the server and client.
Generate each DBC from that installation's own current baseline; never replace
unrelated rows or a whole custom archive from another installation.

`profiles.py` is the authored budget/loot mapping. `build_data.py` accepts an audited
JSON snapshot of full donor item templates and writes deterministic SQL and DBCs.
Its binary writer preserves every original record/string and rejects ID collisions.
The release's external artifact directory holds donor snapshots, rollback, tests,
database rehearsal and deployment hashes; none belong in live deployment folders.

## In-game acceptance

1. With similarly leveled player/NPCBot groups, run Coren and Horseman at 60, 70 and
   80, and Ahune at 70 and 80. Confirm boss/add levels, finish every phase, and inspect
   the required level and stats of the awarded gear.
2. Wipe and retry each encounter. Check Coren's adds disappear, Horseman can be
   summoned again, and Ahune restores the ice stone. Relog/reload a completed Slave
   Pens save and confirm Ahune cannot be started again in that saved instance.
3. Verify the native holiday queue still grants its daily level-80 bag once. Inspect
   the new Tankard/Ahune staff if awarded; older owned items must stay unchanged.
4. At a village attack, land a bucket on a burning building with owned bots nearby.
   Confirm visible bot throws, reduced fire stacks and normal event completion.
   Check moving away, disabling casts, combat and training fires do not trigger help.
5. Equip/use new trinkets and weapons on a player and a bot. Confirm correct icons,
   visuals, use amounts, cooldown sharing and summoned-pet level/damage.
6. Finish Horseman at each bracket. Confirm exactly one wardrobe chest appears
   after the final head phase, with one of the nine named entries, correct ground
   placement and native outfit contents. Confirm it remains after corpse removal,
   follows its temporary cleanup timer, and no chest appears during a wipe/reset.
7. Defend each village and defeat the landed Shade. Confirm the normal pumpkin
   lantern and one wardrobe chest appear together, including after kiting the
   Shade away from the landing spot. A failed fire-defense event grants no chest.

Automated checks and a clean server startup do not replace these gameplay checks.
