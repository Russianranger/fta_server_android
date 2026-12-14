# Baseline Death Knight Wraith Walk

**Superseded release:** Wraith Walk now uses a four-second aura, one 45-second cooldown, Hover and the
user's cast sound. The native-channel attack workaround failed gameplay testing and is superseded by
[`../dk-wraith-scourge/README.md`](../dk-wraith-scourge/README.md). The scripts below preserve the original
release evidence; they are not the current deployment entry point.

Spell 979600 is available to every Death Knight race and specialization from creation.
Existing Death Knights learn it on login. SkillLineAbility 979600 places it in the Unholy
spellbook tab without requiring the Unholy specialization. It is free and requires no runes.

- Four-second native channel; forward/backward movement and turning remain available.
- Removes existing roots at application, including root auras missing mechanic metadata.
  It does not remove slows or grant immunity to subsequent roots.
- Increases movement speed by 70% through the normal run-speed aura.
- Two charges with independent 60-second recharge deadlines, using the existing SQL charge system.
  The ordinary 1.5-second global cooldown applies. The charge is spent at activation, even if canceled.
- Casting a spell or starting a melee attack cancels the effect. Passive triggered procs,
  damage, movement, turning, talking and looting do not count as cancellation actions.
  Autoattack is stopped on entry. Cast-time and out-of-range autoattack starts are detected within 100 ms;
  ordinary casts and actual melee swings also use native interruption handling.
- The existing Wraith Walk icon (SpellIcon 72806) is a native 64x64 DXT3 BLP with seven mip levels.
- Private visual 979600 uses the native ghost tint and 50% model opacity. State kit 979600 retains
  Ghost_state effect 717: four native looping particle emitters, with the original alpha-bearing texture.
  No precast, cast, impact or expiration cloud is added. The particles belong to the aura state kit.
- Channel kit 979601 requests native Monk2HLIdle 1076, whose weapon flag draws the weapon.
  WarcraftXL replaces the body pose with Hover 193 and overlays only right-arm key bone 1 with 1076.
  The raised weapon arm is taken from the actual model; lower-body hovering remains intact.
  Missing poses/key bones skip the overlay. No character M2 files or animation tables are rewritten.
- Levitate and Wraith Walk use checked Hover/Stand fallbacks for forward/backward movement, walking,
  sprinting and idle. Broken male/female have Hover but lack 1076; Tuskarr has neither and glides in Stand.
  Broken/Tuskarr are admitted only to this aura presentation; general Animation Studio and combat-profile
  eligibility are unchanged. Root ownership, canonical paths and bounded sequence validation still apply.
  Levitate never gets the Wraith Walk weapon-arm overlay.
  Hover is an animation/movement presentation, not flight, water walking or slow fall.

The custom server script handles guaranteed root removal, cast/attack cancellation and existing-character
learning. The SQL migration adds only the new spell override, script binding, charge definition and
all-races Death Knight creation row. No existing character spell rows or action bars are rewritten.
The four DBC tables are merged additively per destination: Spell, SkillLineAbility, SpellVisual and
SpellVisualKit. Existing records and string blocks remain exact. CreatureDisplayInfo, ItemDisplayInfo,
SpellIcon and the existing icon asset are protected by hashes.
The follow-up Ghost_Pose_Revision changes only the two owned SpellVisualKit rows. It reuses stock
Ghost_state/Flame02 assets already present in both full clients; the Updates overlay requires those
normal recipient base assets, like other stock spell visuals. No new MPQ asset payload is needed.

The first startup exposed a charge-loader restriction against every channeled spell. SpellMgr now admits
action-allowed mobile channels while retaining the passive, stationary-channel, category, rank and
event-start cooldown checks. A regression fixture compiles the actual rejection predicate, in addition
to the actual custom spell callbacks and production SpellChargeState. Charges are spent once at cast
activation; ticks and early cancellation do not consume/refund another charge.

Tools and findings: `G:\WoW Stuff\Tools-master\Wraith_Walk_20261009`.
Release evidence: `G:\Codex_Workspace\DeploymentArtifacts\Wraith_Walk_20261009`.
Authoritative sources are the AzerothCore checkout and `F:\Desktop\Dinklepack\Source\WarcraftXL`.
Maintain ChromieCraft, both G: client folders, Dinklepack and both G: repack/source folders.
Use shared publication locks and no whole-MPQ backups.

`prepare.py` creates collision-checked data candidates and the pending world SQL migration.
`verify.py data` verifies DBC semantics and runs the actual migration twice against temporary tables.
`verify.py callbacks` compiles extracted production callbacks and the real SpellChargeState header.
`build.py server` uses the existing worldserver build profile. `build.py client-freeze` and
`build.py client-build` preserve every current WarcraftXL input and use its native Win32/static-CRT profile.
Builds require the user's explicit authorization; the current session has authorized build and deployment.
`revision.py` prepares, verifies, builds and publishes the ownership-aware ghost/pose revision under
`Ghost_Pose_Revision` in both evidence roots. It does not replay the already-applied database migration.
`revision.py hover` compiles the actual presentation callbacks with native-call adapters, covering missing
animations, key-bone bounds, aura removal, reentrancy, protected motion and Levitate isolation.

After deployment, fully restart WoW and test a new and an existing Death Knight. Check channel duration,
root removal, movement at +70%, hovering while moving forward/backward, model opacity and cloud absence.
Check that spell casts and melee attacks end the channel immediately, while incoming damage and movement
do not. Spend charges at t=0 and t=5 and confirm their returns at t=60 and t=65; check the charge display
after relogging. Stopcasting, expiration, death and zoning must restore ordinary speed/opacity/hover state.
Test native Levitate, including Broken and Tuskarr, as a regression check. With a weapon equipped, check
the Wraith Walk shoulder pose, both stationary and moving, and normal arm restoration afterward.
Offline pose previews establish the source pose, not the final game blend. File, fixture and startup
verification do not prove these in-game animation or gameplay results.
