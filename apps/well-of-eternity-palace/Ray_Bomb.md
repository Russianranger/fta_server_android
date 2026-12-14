# Azshara: Glacial Ray targeting, Arcane Bomb and the unlocked timeway

## Glacial Ray

The damage radius was already 100 yards, matching the four 25-yard warning segments. Length was not changed.
The five damage casters reuse cosmetic telegraph helpers. Their constructor calls SetImmuneToAll(true).
Unit::_IsValidAttackTarget rejects outgoing attacks on players and owned NPCBots when the caster is immune
to players. The same check rejects non-player creatures when the caster is immune to NPCs. This explains why
casting 920089 personally can work while the encounter's helper casts fail.

FireRay now clears these two immunity flags only on its five damage carriers before the channel starts.
Their non-attackable/not-selectable flags remain. Ordinary cosmetic markers retain all their protections.
The native 920089 -> 920090 chain, 400 ms tick, 650 base damage, visuals 950003/950002, five-yard lane width,
C'Thun EFFECT_ALL filter, line-of-sight checks and overlap ownership remain unchanged. No damage is set in C++.

The native test now includes the actual immunity gates extracted from Unit.cpp, with both players and owned
NPCBots. It verifies that the old cosmetic flags reject them, then exercises production FireRay and filtering
through all five lanes at 360 headings and all effect slots. Prior tests omitted the caster immunity checks.

## Arcane Bomb

The user isolated the client freeze to bomb appearance, separately from Glacial Ray. The previous fix isolated
stock Wrath assets but still assigned ArcaneBomb_Missle directly as a moving creature model. That model has
no animation lookup table and is authored for spell effects, rather than creature locomotion.

The existing database's stock Arcane Sphere (24708) uses invisible creature display 11686 and aura 44263.
That aura's visual 9914/state kit 8394/effect 3773 displays the very same ArcaneBomb_Missle as a spell effect.
This repair follows that native arrangement: only creature 939036 returns to display 11686 and receives
private aura 939146 through creature_template_addon. The harmless dummy aura has no periodic trigger or damage.
It clones the native visual/state kit at private ID 939146 and uses the already isolated Sphere.m2 at scale 1.
Its visual kit requests no actor animation. The former creature display 939142 is no longer used by the bomb.

The private Wrath model, texture bytes/alpha, single movement spline, matched floor warning, two-projectile
count and impact damage/visual are preserved. No shared Arcane Sphere spell or asset is changed. This removes
the inappropriate creature-animation path implicated at spawn; in-game reproduction is still required to
confirm that it resolves the freeze. Static checks cannot establish the exact hung client instruction.

## Timeway

Spawn GUID 9390102 (entry 939000, map 939) moves to 3456.81, -5240, 230.57, preserving orientation 0.
The separate PalaceConduit position also controls fallback summons, grid loading and fallback recognition.
The palace arrival/checkpoint coordinate is retained. The conduit still unlocks only after Azshara is DONE,
including restored completed saves.

## Delivery

Tools and loose sharing folder: G:\WoW Stuff\Tools-master\Well_Of_Eternity_Ray_Bomb_20261010.
Run ray_bomb.py prepare, verify, stage; commit the source; then build, publish and verify-installed.
Publication requires WoW, WarcraftXLHost and worldserver closed. It updates all three maintained clients,
all three maintained servers, source mirrors, pending SQL and the combined palace share folder. Client DBCs
go in Patch-I.mpq; private assets go in patch-ZB.mpq. Existing DBC records remain byte-exact. No spell_dbc rows
are inserted or modified. The forward SQL uses the normal startup updater. No full MPQ backups are created.

The source/database/asset tests, build receipt, archive-preservation receipts and live startup verification
are saved beside Share. In-game validation must cover bomb launch, travel, collision and wipe cleanup, ray
hits within all five lanes and safe space beside them, player/NPCBot targets, and the post-Azshara conduit.
