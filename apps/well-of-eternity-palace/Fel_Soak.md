# Well of Eternity: Mannoroth soak and outro

Mannoroth's Nature circle lasts six seconds. One living player within its ten-yard radius at the deadline
prevents Fel Nova. NPCBots cannot satisfy the soak. The circle provides no healing, drops no Life Orb,
and has no Tyrande casting animation. It appears 14 seconds into combat, then every 20 seconds.

An empty circle explodes at its own position: 6,000 base Fire damage within 100 yards, followed by 250
Fire damage each second for ten seconds. Players and their NPCBots are affected; story allies are excluded.
The existing 977016 visual is cast at the circle. Only its old caster-centered cast link is removed.
Burns stop after encounter cleanup; failed telegraph summons do not punish the raid.

The sword grants +200% damage taken for two minutes. Withering Flames remains 3% every 15 seconds and
now caps at 33 stacks (99%). These values live in native Spell.dbc; no spell_dbc rows are added.

Illidan walks beside the large portal before performing the post-fight vial animation. Dialogue waits
for arrival. The vial raid warning is removed. A missing actor or unreachable destination skips the
animation after a bounded wait rather than blocking the rest of the outro.

The private Dragon Soul model is the actual Cataclysm WOE_DemonSoul_01, converted to native version 264
using the installed production converter and material rebuild. All eleven BLP textures retain their
exact original compressed bytes and alpha; the original vertices and UVs are preserved. Its five
emitters and skin bindings pass native asset validation. No WarcraftXL binary changes are required.

## Installation and verification

The maintained deployment contains all three clients and all three server/source mirrors on F: and G:.
The loose share layout is:

- `Client_Loose/Patch-I`: merge members into `Data/Patch-I.mpq` using the contained relative paths.
- `Client_Loose/patch-ZB`: merge members into `Data/patch-ZB.mpq` using the contained relative paths.
- `Server`: matching worldserver, server DBCs and pending world SQL migration.
- `Source/AzerothCore`: matching source, migration, authoring tools and regression fixture.

Close WoW before merging archives. Stop worldserver before replacing its executable or DBCs. Apply the
pending SQL migration to the matching world database, then restart both client and server. Full loose
DBCs are for a matching From the Ashes installation; other installations should use the narrow authoring
tools to merge the owned rows into their current tables.

`fel_soak.py verify` compiles production methods with the native EventMap and checks deadline boundaries,
player/bot eligibility, destination casts, aura cleanup and arrival-gated walking. Data preparation checks
all unaffected DBC records byte-for-byte and exercises the SQL twice inside a rolled-back transaction.
Archive publication preserves unrelated compressed blocks and reads back effective members.

In-game checks remain required: occupy/leave the circle at expiry, fail with players and bots nearby,
verify 6,000 + ten 250 ticks before mitigation, inspect sword/healing auras, watch Illidan walk, and view
the Dragon Soul during both scenes. Offline asset previews do not prove client particle rendering.
