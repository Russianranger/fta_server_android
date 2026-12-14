# Glyph of Death Strike

> Historical maintenance notes: the recorded builds below predate this shipment.
> Build this source distribution with the root build helper using Release.

The weapon damage handler compared runic power stored in tenths against a cap expressed in displayed
points. It therefore reached the 25% bonus at 2.5 displayed RP. The rune-generated RP is already added
before the damage handler, so ordinary successful casts appeared to have a constant bonus.

`SpellEffects.cpp` now converts stored RP to displayed points before applying the existing 25% cap.
The glyph does not spend RP. The existing damage evaluation timing, ranks, Threat of Thassarian
off-hand routing, NPCBot-specific bonuses and disease-based healing remain unchanged.

Native spell 59336 and GlyphProperties 558 are present in the installed server DBCs. The glyph's
effect 0 is 1%, and effect 1 stores the 25% cap. No matching live `spell_dbc` override exists. No
DBC or SQL change is required. Current official AzerothCore source was checked and still contains
the original unscaled comparison:
https://github.com/azerothcore/azerothcore-wotlk/blob/master/src/server/game/Spells/SpellEffects.cpp

## Validation and deployment

The regression runner compiles the actual production Death Strike branch. It sweeps every stored
RP value from 0 through 1300 for all five main-hand and five off-hand ranks, with and without the
glyph. The pre-change source must fail the expected scaling; the corrected source must pass. This
is a focused production-code fixture, not an end-to-end combat test.

Read-only live input inspection and full repository C++/SQL lint have run. The only C++ lint finding
in `SpellEffects.cpp` is a pre-existing `GetTypeId` use at line 1759; changed lines have no findings.
The repository-wide linters report other existing issues, preserved in the external logs.

The authorized RelWithDebInfo build completed from commit
`edc36d320003d9efdaf09565ddccb8a2a5aa5540`; all 2,973 frozen build inputs remained unchanged.
The production-branch fixture reproduced 2,490 failing cases before the fix and passed all 26,040
checks afterward. EXE and matching PDB were installed and read back in Dinklepack and both G: repacks.
The narrow source change and these tools are synchronized into their AzerothCore source mirrors.
Worldserver restarted cleanly and owns port 8085; authserver, configs, DBCs and SQL were preserved.

`native_combat.py` also exercised actual build-12340 combat packets with a disposable private-phase
level-80 DK and training dummy, using the same sword and fixed attack power. With rune
cost/RP generation disabled and both current/max RP fixed, three noncritical samples per case proved
the old early cap and the corrected scaling: 1 RP = 1.00%, 10 RP = 10.00%, and 25/100 RP = 25.00%.
Unglyphed 0/10/100 RP damage stayed equal within normal integer weapon variance. The temporary
accounts, characters and spawns were cleaned up after both runs. This tests the real server damage
handler, with power cheats isolating RP scaling; it does not test ordinary rune-generated RP timing
or render a WoW client. Native off-hand combat and disease-healing acceptance remain manual checks.

Delivery evidence and rollback copies are retained outside the deployments at:

`G:\Codex_Workspace\DeploymentArtifacts\Glyph_Death_Strike_20261017`

The deployed EXE SHA256 is
`63b5131be622b89b5803378e1e059a6057ea0ce51d0336cf272c5a801fd4e617`.
`deploy_server.py` retains content-addressed preimages and exact per-destination paths in
`Rollback/Plan.json`; restore only those files if rollback is needed. Do not replace configs,
DBCs, SQL or client assets. The normal server shutdown countdown is used if players are online.
