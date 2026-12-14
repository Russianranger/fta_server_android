# Death Knight control abilities and Wraith Walk revision

Historical release, 2026-10-09. Grasp/Gravehook are superseded by `../dk-control-revision2/README.md`.
Wraith Walk's native-channel attack workaround failed gameplay testing; its current aura fallback and
Scourge Strike/Death and Decay tuning are in `../dk-wraith-scourge/README.md`.

| Ability | Spell ID | Behavior |
| --- | --- | --- |
| Gorefiend's Grasp | 979610 | Instant Shadow ability; friendly, hostile or self anchor within 30 yards; pulls eligible enemies within 20 yards to the anchor; 45 second cooldown. |
| Gravehook | 979613 | Spectral Hookshot chain to an enemy within 35 yards; stops about 3 game units from its center on the approach side, with extra clearance for large targets; one second stun if stunnable; 30 second cooldown. |
| Wraith Walk | 979600 | Four seconds, 70% speed, initial root removal, moving channel, one ordinary 45 second cooldown. Casting or starting melee cancels the channel. |

Both new abilities are baseline for every Death Knight race/spec. `playercreateinfo_spell_custom` uses
race mask 0 and class mask 32; a login script teaches existing Death Knights. No action bars are overwritten.
NPCBot automatic use is not added by this release.

Gorefiend's Grasp searches around the selected anchor, not the caster. Each victim must be alive, visible,
hostile, in the same map/phase, within 20 yards, and in line of sight of both caster and anchor. The caster
must have line of sight to the anchor. Death Grip's airborne-caster restriction, player 8 yard dead zone
(measured from the destination), grip/effect immunity, Deterrence, boss exclusions and Faction Champion
exceptions are retained. The existing Death Grip handler executes private helper 979611 with an explicit
destination; its taunt and force-attack effects are omitted. Its interrupt-immunity and Ring of Valor
landing handling remain active. Private helper 979612 renders the tendril toward the anchor.

`DeathGripTarget.h` shares the original boss policy with the original Death Grip; its 28 exception entries
are unchanged. Gravehook uses native `SPELL_EFFECT_CHARGE`, including root, LoS, navigation and collision
checks and the existing oversized-boss landing safeguards. It moves the Death Knight, including toward
a grip-immune enemy, rather than attempting to move the enemy. At spell impact, separate helper 979614
applies a one second stun using native stun/mechanic immunity and diminishing returns. A stun-immune
target does not prevent the movement; no immunity is removed or bypassed.

Gravehook sets a per-cast minimum charge stop distance of 3.0. The native path is shortened on its
approach to the target; the collision fallback uses the target-to-caster angle. Combat reach takes
precedence for larger targets. If already inside that distance, the caster stays in place. Other charge
spells retain their original stop distances and the oversized-boss walkable-ground fallback is preserved.

The local Legion reference was found at `D:\Legion spells\Spells\spell_dk.cpp`, lines 1401-1457.
Its sample searches around the caster; that detail was intentionally corrected to match the requested
anchor-centered behavior. The local AzerothCore Death Grip implementation remains authoritative for rules.
The requested 45 second cooldown and 20 yard radius take precedence over other game versions.

Visuals use existing native assets. Gorefiend's Grasp uses SpellIcon 4870,
`ability_deathknight_aoedeathgrip`; Gravehook uses SpellIcon 5827, `ability_rogue_grapplinghook`.
Both existing icons are 64x64 BLP2. Gravehook clones Hookshot visual 12058 and chain 764 into private rows,
retaining its texture and alpha-capable blend while tinting it pale spectral blue with alpha 170/255.
Original Hookshot, Grappling Hook and Death Grip data are untouched.

Wraith Walk keeps the accepted ghost-state particles, tint and 50% model transparency byte-for-byte.
Its channel kit requests Hover 193. WarcraftXL uses a checked Hover fallback for Broken and a native
Stand glide for Tuskarr, including Levitate. The unsuccessful shoulder-arm overlay is removed.
The supplied `F:\Downloads\Spell_DK_WrathWalk_Cast01.ogg` is installed unchanged as
`Sound\Spells\Custom\Spell_DK_WrathWalk_Cast01.ogg`. A sound-only cast kit plays it once at 0.25 volume,
with 5 yard minimum distance and 25 yard cutoff. It adds no initial cloud or persistent sound.

The client attack bug was traced in the installed build-12340 executable: StartAttack (0x523090),
AttackTarget (0x51A650), the native attack action and right-click ultimately call validator 0x72BDB0.
That validator rejects an active UNIT_CHANNEL_SPELL before sending the attack to the server. A guarded
WarcraftXL hook calls native SpellStopCasting's channel cancellation path (0x809A80) first, exclusively
for local Wraith Walk and committed attack checks. Other channels, remote units and passive queries are
unchanged. Native cancellation sends the cancel packet before the original attack validation proceeds;
no descriptor fields are patched and no ordinary target/combat checks are bypassed.

Validation covers the production filtering/pull callbacks, destination selection, boss exceptions,
LoS, phase, immunity, Deterrence and PvP boundary cases; the actual hover/attack callbacks; executable
signature verification; all DBC payloads; the actual SQL migration run twice against temporary copies of
the four affected database tables; and preservation of unrelated data. The server and complete frozen
WarcraftXL runtime build with existing production profiles. Repository-wide linters have pre-existing
failures; results for this change are recorded separately.

Deployment targets are all three maintained clients (ChromieCraft, full G client and G client Updates)
and all three maintained server roots (F Dinklepack, G Repack and G Repack Updates). DBCs go into Patch-I;
the supplied sound goes into patch-ZB. CreatureDisplayInfo, ItemDisplayInfo, original icons, runtime host,
renderer proxies and settings are protected. Every unrelated archive block is checked before/after.
No full MPQ backups are made. Source mirrors and the tools findings are updated.

Authoring and receipts:

- `G:\WoW Stuff\Tools-master\DK_Control_20261009`
- `G:\Codex_Workspace\DeploymentArtifacts\DK_Control_20261009`
- `data/sql/updates/pending_db_world/rev_20261009180000_dk_control_zz_custom.sql`

Fresh-client gameplay validation remains required: try all three Grasp anchor types, enemies behind
walls, a grip-immune boss, Gravehook across obstructed/invalid paths, and Wraith Walk cancellation by
right-click, the Attack button, `/startattack`, and a spell. Check the cast sound, hover while moving,
Broken/Tuskarr fallbacks, and normal 45 second Wraith Walk cooldown. Build, fixtures and startup alone
do not establish in-game visuals or movement behavior.
