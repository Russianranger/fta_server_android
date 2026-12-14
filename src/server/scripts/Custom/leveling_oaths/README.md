# Leveling Challenges and Oaths

The existing **Embark on your Journey** AIO window now includes a Challenges page. The C++ manager owns
eligibility, restrictions, earnings, hunter encounters and rewards. Lua only presents verified state and sends
requests with the current revision; editing the client UI cannot grant rewards or restore eligibility.

## Player quickstart

1. Speak to an **Embark on your Adventure** guide in a starting area, or type `/oaths` or `/challenges` at any level.
2. Enable any combination throughout level 1, 60 or 70, including after quests or XP at that level.
   Enrollment is blocked at other levels. Press **Start challenges** when ready; gameplay also starts it automatically.
3. Open the page later to inspect active, eligible, failed, forfeited and completed challenges, earned stack
   tiers, completion across all three brackets, hunter strikes, permanent bonuses and stored gold.
4. Disabling an eligible challenge requires confirmation and forfeits its current campaign.
   You can reselect a forfeited challenge while still at that campaign's starting level (1, 60 or 70).
   Once you level up, the forfeit is locked until the next bracket. Failed challenges remain locked for
   the current campaign, including at the starting level. Other challenges continue independently.
5. At levels 60 and 70, choose your next campaign before gaining more XP. Active restrictions persist during
   this selection. At level 80 the completed campaigns close and the earned legacy rewards remain permanent.

The Starting Zones page is available at every level beside any of the eight local adventure guides. It retains
the faction's four destinations and requires a fresh conversation within eight yards while out of combat.
Each guide wears a complete Tier 1 outfit through DressNPC. See `apps/starter-adventure-guides/roster.json`.
This travel option does not change challenge enrollment levels or NPCBot restrictions.

Enrollment is available throughout the starting level (1, 60 or 70), including after earning XP or questing.
Other levels cannot enroll. Any active challenge blocks boosting and use of that character as an altbot. The player trying to
recruit that altbot receives an explanation. Normal NPCBots are still permitted except during Dungeoneer.

| Challenge | Active restriction | Permanent individual reward per campaign, plus mastery |
| --- | --- | --- |
| Unfallen | Any actual death fails this campaign | 1% maximum health |
| Self-Made | No auction house, player trade, incoming mail items/gold or guild bank withdrawals | 1% attributes |
| Adversity | Deal 40% less damage, take 200% more damage, receive 50% less healing | 1% damage and healing |
| Wanderer | No ordinary or temporary mounts, gliders or travel/aquatic/flight/Ghost Wolf forms | 2% movement speed |
| Underdog | Equip only grey and white equipment | 1% critical strike chance |
| Dungeoneer | From level 17, earn XP only through verified solo dungeon play | 1% elite/boss damage |
| Privation | Store the existing wallet on activation; keep 25% of new earnings and store 75%; no mail | 2% gold; mastery adds 4% |
| Hunted | Survive periodic scaled hunters without exhausting campaign strikes | 1% less NPC damage taken |
| Slow and Steady | Receive 33% of final XP; personal XP multiplier is temporarily 1x | 1% armor and all resistances; mastery shortens specified control effects by 1% |

Enabling a challenge plays a brief Level Up visual on the player (spell 47292, cosmetic only). It plays once
per successful activation, including re-enrollment, and does not replay on login, refresh, or disabling a challenge.
Every active challenge has a visible cosmetic buff. Disable it through the Challenges page; the buff itself
cannot be canceled. Slow and Steady preserves your saved personal XP preference, blocks rate commands while
active, and resumes that preference on disable. Rested XP, heirlooms and server modifiers are calculated
before the final 33% reduction. Fractional XP carries forward; crossing a bracket does not reduce pending XP twice.
Its mastery uses native incoming duration modifiers for stuns, fears, roots and snares and respects spells
that prohibit target duration modification.

Wanderer allows world transport, flight paths and required quest/encounter transportation. Dungeoneer allows
ordinary class pets, but disallows NPCBot help, other dungeon players, borrowed helpers and outside support.
Privation reserve payouts do not count as new earnings. Money that would exceed the wallet limit remains in
the reserve; disable Privation, spend money and use **Claim reserve** to collect the rest.

## Stack rewards

Only challenges that remain eligible and complete together count. Failing two challenges from a six-challenge
run still permits a four-challenge completion. Within each campaign, only the highest earned stack tier
contributes its bonus; lower native achievements can still be collected.

| Challenges completed together | Highest campaign bonus |
| --- | --- |
| 2: Twofold Trial | 1% reputation |
| 4: Fourfold Crucible | 1% speed |
| 6: Sixfold Burden | 1% attributes |
| 8: The Impossible Road | 1% maximum health and damage/healing |

Full 1-80 stack tiers require the same challenges to complete all three campaigns. These bonuses are
cumulative: 2 adds 1% attributes; 4 adds 1% damage/healing; 6 adds 1% less NPC damage; 8 adds another 1%
attributes, maximum health and damage/healing. Individual, campaign and full-run rewards remain permanent.

The manager derives exact totals from the persisted ledger and applies four aggregate native auras. Individual
reward spell records are descriptive metadata and must not be applied as extra buffs. The 3.3.5 aura packet
does not include modified effect amounts, so the native buff tooltip directs players to `/oaths` for exact totals.
All new achievements award zero achievement points to avoid unrelated achievement-point stat allocations.

## Configuration and persistence

`LevelingChallenges.AccountWideRewards = 0` is the default. Set it to `1` to share earned completions,
achievements, titles and permanent stat/gold bonuses with every character on the same account in this realm.
Existing character completions are imported into `account_leveling_challenge_rewards` at startup. New earnings
are saved with the character transaction; online alts receive bonuses during the next one-second reconciliation.
The account ledger survives deleting the character that earned a reward. Repeated completions never multiply
the same reward. `/oaths` displays shared earnings while keeping current run statuses separate.

Only a stack actually completed by one character is shared: individual clears on several alts cannot create
a Twofold/Fourfold/Sixfold/Impossible Road reward. The highest stack earned by one character in each campaign
is used. Mastery and full 1-80 stack rewards must likewise have been earned across all three brackets by one
character; neither combined bracket clears nor combined masteries create higher stack rewards.

Active selections, eligibility, deaths, failures, forfeits, hunters, XP and Privation reserves are always personal.
Reloading config changes bonus scope within one second without altering personal ledgers. Previously granted
native achievements and titles remain unlocked if sharing is later disabled; permanent bonuses then come only
from that character's own ledger. The account history is retained for later re-enabling.

`LevelingChallenges.Enable = 1` allows new activations. Setting it to `0` blocks new activations; existing
restrictions, persistence, earned rewards and reserve claims continue. Players can still disable their active
challenges or proceed through a pending campaign. This switch does not erase character state or cancel a run.

Hunter defaults are `LevelingChallenges.HunterMinSeconds = 480`,
`LevelingChallenges.HunterMaxSeconds = 900` and `LevelingChallenges.HunterMaxDefeats = 3`. The manager clamps
intervals and strike limits to valid ranges. `/oaths` displays the configured maximum strikes.

Challenge state is a versioned character ledger. Reward auras are rebuilt from that ledger on login rather
than persisted as ordinary aura instances. Invalid state fails closed and requires investigation rather than
silently resetting eligibility. Configure, build and deployment are owned by the main integration task.

## Dungeoneer quest provenance

Dungeon kill credit records the actual victim and its combat ownership. Foreign damage, support or tanking
marks the encounter assisted until normal evade or respawn. A quest contributes XP only when every required
creature kill and item objective has verified solo dungeon provenance. Item credit must originate from an
actual dungeon corpse owned by the solo player or their class pet. Verified completed quests can be turned in
outside the dungeon and after a campaign boundary. Merely turning in a quest while standing in a dungeon is
insufficient.

Unverified item deliveries, game-object objectives, exploration, speak-to, spell-cast and player-kill objectives
do not provide this proof and cannot supply Dungeoneer XP. This conservative rule also prevents outdoor quests,
repeatable turn-ins and previously completed objectives from becoming a dungeon leveling loophole.

## Source and deployment

- `lua_scripts/zone_selector.lua`: validated AIO requests and the existing starting-zone NPC bridge.
- `lua_scripts/zone_selector_ui.lua`: existing Journey window, Challenges tab and slash commands.
- `src/server/game/Challenges/`: authoritative manager, rules and serialization.
- `modules/mod-ale/src/LuaEngine/methods/PlayerMethods.h` and `LuaFunctions.cpp`: four narrow Player methods.
- Pending custom SQL: character ledger, hunter data and native reward database overlays.
- Reward DBCs: `Spell.dbc`, `Achievement.dbc` and `CharTitles.dbc`; client DBCs belong only in `Patch-I.mpq`.

The generated package preserves existing DBC rows and string blocks and checks reserved IDs and title bits
before appending records. Native rewards use achievements 60010-60057, titles 60010-60049 with mask bits
144-183, and spells 943000-943053 excluding unused 943049. Adversity uses 943032; runtime aggregate rewards
use 943050-943053. Slow and Steady uses achievements/titles 60058-60061, title mask bits 184-187,
documentary reward spells 943060-943063, runtime reward auras 943064-943066, and the nine cosmetic indicators
943070-943078. No model or skin is required for challenge indicators.

Replace the existing pair of Lua files in each server root; do not install duplicate handlers under a second
Lua directory. Ensure AIO and the rebuilt ALE Player methods are installed together. Changes to native DBCs
require a full server/client restart. Deployment manifests and member-level rollback material are stored on D:.

## Verification checklist

- Open each local adventure guide and `/oaths`; inspect all nine rows and tooltips at small and large UI scales.
- Select starting zones on level 1 and higher-level characters of both factions; reject combat and remote requests.
- Try all nine simultaneously; fail Unfallen and Hunted independently and inspect remaining stack credit.
- Confirm forfeiture, reject stale revisions, re-enable after forfeiture and attempt late enrollment.
- Cross 60 and 70 with excess XP; choose new challenges, preserve restrictions and replay only allowed XP.
- Complete level 80; inspect achievements, titles, exact totals, cleanup and persistence after restart.
- Attempt boosting and altbot recruitment while online and offline; inspect the recruiter's message.
- Test forbidden economy paths, partial vendor stacks, fractional copper, relog and wallet-limit reserve payout.
- Test ordinary/temporary mounts, glider, travel forms, taxis and required vehicles during Wanderer.
- Test illegal equipped gear, gear sets, bank/inventory moves and login restoration during Underdog.
- Test Dungeoneer solo kills and quests, class pets, NPCBots, helpers arriving/leaving, borrowed buffs,
  outside tanking/healing, respawns and non-dungeon XP sources.
- Test hunter warning, level scaling, logout, death, water, transport, instance/map changes and strike limits.
- Set activation off: new enrollment must fail while disable, reserve payout and campaign continuation work.
- Test Slow and Steady with personal rate preferences, rested XP, small XP awards, all ordinary XP sources,
  Dungeoneer admission, pending boundary XP, relog and permanent armor/resistance/control rewards.
- Verify every active cosmetic indicator appears and disappears as the authoritative challenge state changes.

Lua 5.1 tests execute the actual server and client scripts with mocked WoW frame APIs. SQL is checked with
read-only MySQL EXPLAIN and every inserted DBC value is compared against generated native records. These
checks do not prove actual frame rendering, combat balance or full gameplay; those require a WoW session.
