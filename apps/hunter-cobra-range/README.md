# Cobra Shot and Gravehook range corrections

This release also contains the requested Earthquake casting-hand reduction, described below.

Cobra Shot (601650) used range 36: 0-45 yards with no ranged deadzone flag. Aimed Shot,
Arcane Shot, Auto Shot, Steady Shot and Chimera Shot use range 114: the native Hunter range,
35 yards maximum with the standard ranged/melee-reach minimum check. Cobra now uses 114.
The shared SpellRange row itself is unchanged, preserving every other spell's behavior.

All three Hawk Eye ranks (19498, 19499, 19500) now include Cobra's existing private family
flag, word 2 bit 0x00200000. Their effect-0 mask changes from 0x00000401 to 0x00200401.
Their bonuses remain +2/+4/+6 yards, giving Cobra 35/37/39/41 yards at zero/one/two/three
ranks. The NPCBot Hunter's matching Hawk Eye mask also includes Cobra; its existing level
10 gate and +6-yard bonus are retained. Other range modifiers in the current Hunter data
only affect Mend Pet or Scatter Shot and remain unchanged.

Cobra keeps family 9, ranged damage class 3 and its private flag. It does not acquire
Aimed Shot's identity or unrelated damage, cooldown, glyph or equipment modifiers.
Damage, cast time, movement casting, Serpent Sting refresh, power restoration, Chimera
replacement and existing Lone Wolf damage/mana bonuses are unchanged.

The existing server `Spell::CheckRange` and WarcraftXL Lone Wolf module already recognize
Cobra through family 9 / ranged damage class 3. With aura 601666 active, only the minimum
range is removed. The normal/talent-adjusted maximum, facing, line of sight, class and
active-player restrictions remain. No WarcraftXL or Wow.exe modification is required.

Gravehook (979613) now uses a private 8-35-yard range, as requested. Existing range rows
are preserved. Only its initial cast gains the deadzone; its triggered impact/pull spell
retains its original range so an enemy moving closer after the throw does not cancel the
chain. Damage, stun immunity, arc, speed, landing clearance, LOS and path checks are retained.
Its new tooltip reads: "Hurl your chained weapon at an enemy, stunning them for 1 sec and
pulling yourself toward them." Range limits appear in the normal range header.

`cobra.py prepare` patches only the requested numeric cells and Gravehook description,
appends its private SpellRange row, authors five SQL overrides, and snapshots protected artifacts. `verify.py`
checks real SQL twice on temporary tables and exercises production range methods with
the candidate records. `cobra.py build` records and builds the authorized worldserver.
`deploy.py` publishes only the reviewed data, binary and source changes, then verifies
archive blocks, live SQL, installed hashes, updater state and restarted-server readiness.

Maintained clients: ChromieCraft, From_The_Ashes_Client and From_The_Ashes_Client_Updates.
Maintained servers: F: Dinklepack and both G: From_The_Ashes_Repack folders. Evidence stays
in `G:\WoW Stuff\Tools-master\Hunter_Cobra_Range_20261009` and
`G:\Codex_Workspace\DeploymentArtifacts\Hunter_Cobra_Range_20261009`.

Fresh-client gameplay remains required: compare Cobra/Aimed at point blank, normal range
and maximum range, then repeat with each Hawk Eye rank and Lone Wolf on/off. Confirm aura
removal restores the deadzone, LOS/facing still reject invalid targets, and Hunter NPCBots
use Cobra at their talent-adjusted range. Build/fixture checks are not in-game proof.
For Gravehook, also check rejection inside 8 yards and beyond 35 yards, an ordinary cast
between those limits, and a target approaching after the weapon has been thrown.

Earthquake's shared, private preparation/cast hand effects 950011/950012 are used only by
its three visual variants. The oversized Lava Burst wind-up becomes the native low Nature
hand effect at 0.6 scale, and the rock burst on release decreases from 0.55 to 0.25 scale.
Only these two SpellVisualEffectName rows change; animation, sound, ground visual/kit,
ground effect row 983258, model, alpha and textures are preserved. `earthquake.py` appends
this narrow visual patch to the release plan. Check the hands on a fresh WoW launch;
the visual change is not yet confirmed in game.
