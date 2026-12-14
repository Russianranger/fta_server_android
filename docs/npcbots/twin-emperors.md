# Twin Emperors with NPCBots

Target either emperor and use `.npcbot order pull BOT_NAME` to prepare a coordinated pull.
Use underscores for spaces in the bot name. Raid-marker targets such as `skull` also work.
The named bot starts preparation for the whole encounter; the coordinator chooses eligible tanks.
Other encounters retain the ordinary individual pull command.

Preparation teleports the required bot tanks, support healers and their pets to checked ground positions
outside both bosses' aggro ranges.
Players retain control of their own positioning. Once tanks and healers are in range and line of sight,
assigned bot tanks engage; assigned player tanks must initiate their own attacks.
DPS waits for actual tank pickup and safe boss separation. Healing remains available during combat holds.

Use `.npcbot order pull cancel` to cancel preparation before the teams are released to engage.
Preparation expires after 60 seconds; an opening that fails to start combat expires after 15 seconds.
Stay, full-stop, queued orders, or disabled combat positioning on a required bot prevent staging.
An early player pull switches the plan directly into combat recovery.

## Roles and positioning

- Prefer two physical tanks and two caster tanks, one pair on each side.
- Physical bots need a tank/off-tank role. Eligible warrior bots own Vek'nilash's bot-tank slots.
  With one warrior, that warrior teleports across after swaps; other bot classes fill in only if no
  eligible warrior is available. An already active player tank retains control.
- Warlocks are preferred for caster slots. Mages require an explicit tank/off-tank role.
  Tank-role warlocks can tank with DPS disabled; the assigned warlock uses Searing Pain with Shadow Bolt
  as a fallback, never Soulshatter. Casting must be enabled. Tank-role mages still need DPS enabled.
- Player main-tank/LFG tank assignments are considered; suitable existing player tanks are preserved.
- With one tank of a type, that tank crosses after teleports while the other type holds its sides.
- Reserve tanks stay on their assigned side. Healer teams remain stable through temporary CC or low mana.
- Fixed boss anchors are `(-8984.38, 1186.58, -112.42)` and `(-8913.35, 1194.40, -112.50)`,
  about 71.46 yards apart. The caster starts on the nearest side; each teleport exchanges boss sides.
  Recovery and Blizzard dodges never redefine these anchors.
- On engagement, after the ordinary boss teleport, and during recovery, assigned bot tanks and their
  support healers teleport to safe encounter positions. Pets travel with them; player characters do not.
  Normal recovery requires more than eight yards of displacement; pickup/assignment changes use two yards.
  Destinations must have ground, line of sight and room bounds, and avoid known encounter hazards.
- Vek'nilash follows his tank normally. To move Vek'lor to his anchor, his bot tank first teleports beyond
  his casting range along the direction of that anchor. Once he arrives, the tank teleports 25 yards inward
  and resumes threat spells. Support healers accompany their assigned tank. A lone healer covers melee
  during the caster's out-of-range pull, then uses a shared position when both tanks are within reach.
- Bosses retain their ordinary movement and exchange their actual positions during the encounter's
  normal teleport. The previous forced boss movement and extra boss landing correction are removed.
- While both bosses have eligible, movable bot tanks, the configured brother-link range is capped at
  anchor distance minus both combat reaches minus 12 yards. Both the actual heal/enrage check and bot
  positioning use that range. This deliberate assistance keeps the closer anchors safe without disabling
  the proximity mechanic when the bosses come together. Player-only raids retain the configured range.
- The assist respects stay/full-stop, queued orders and disabled combat positioning. Tank death or loss
  of an eligible tank releases that boss to ordinary behavior until a replacement is assigned.
- Pickup and tank relocation add threat to the intended tank: at least the configured snap amount
  (default 200,000), or 150% of the highest other threat plus one. The one-second tank check restores
  lost aggro without repeatedly multiplying the tank's own threat.
- Healers prioritize their assigned tank, then the other tank, and do not return to the owner just
  because they have no enemy target. Assigned encounter targets ignore the ordinary owner-distance leash.
  Unassigned tank-role bots hold rather than competing for either emperor.
- DPS clears the melee pickup area five seconds before a scheduled teleport. Additional pickup grace
  applies only to a bot tank that must cross because its opposite-side reserve is missing.

## Build and gameplay verification

These are source changes. No SQL update is required. Build worldserver and restart it before testing.
An empty compatibility translation unit remains at `Custom/Custom_Npc_Bots/twins_director.cpp`
so existing generated projects can still compile. It does not register or run the retired director.

In-game verification is still required:

1. With two physical and two caster tanks, prepare from the entrance and observe at least three teleports.
   Tank pairs should hold sides, healers should cover the arriving tank, and DPS should wait for pickup.
2. Cancel during staging. Bots should stop staging, no pull should be forced, and ordinary commands should work.
3. Repeat with a player pulling early, then with a player tank. Existing player tanking must be respected.
4. Try two physical/one caster, one physical/two caster, and one of each. Only missing tank types should cross.
5. Kill or dismiss a tank. A replacement should fill the vacant slot without reshuffling surviving teams.
6. Test a tank-role mage, a blocked route, stay/full-stop commands, a disconnected requester, and a timeout.
7. Displace each boss, then bring both to the same side. Check tank/healer teleports, normal boss pursuit,
   healer coverage and correct pickup after the next swap. Blizzard dodges must not move the anchors.
   At the anchors, confirm melee swings and Shadow Bolts continue and no brother heal/enrage fires.
   Bring the bosses close enough to verify that the proximity mechanic still works.
8. Wipe and repull, then kill the encounter. Assignments and pending preparation must reset.
9. Verify the ordinary pull command against another encounter still performs an individual pull.
10. Test a warrior plus a paladin tank: the warrior must keep Vek'nilash through every swap. Kill the warrior
    to test fallback; revive him to test reassignment. Test two warriors, a tank-only warlock with DPS off,
    one healer and multiple healers. Keep the owner on the opposite side without manually selecting bosses.
11. Give a tank stay/full-stop, then release it. Confirm ordinary boss behavior resumes during the override
    and side recovery resumes afterward. Repeat with a player-only raid to check normal swaps and link range.

Source checks and navigation calculations are not substitutes for these gameplay checks.
