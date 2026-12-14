# Goblin Glider for AzerothCore 3.3.5a

This feature pairs an AzerothCore module, custom client/server DBC records, a dedicated
glider visual and a WarcraftXL movement extension for the audited build 12340 client.
The reusable item is **109076** (`.additem 109076`), the glider spell is **126389**, and
the internal Forward Thrust helper is **126408**.

Deploy from the ground, while falling, or while already rising from another jump effect.
The current tuning starts with one 30 yd/s forward impulse and a 15 yd/s upward
launch, including airborne deployment after an ordinary jump or Holy Leap. Native gravity
limits that rise to about 5.8 yards above deployment and then
converges to a 7 yd/s descent. Turn using normal keyboard or mouse controls. Sustained landing
stows the glider after the configured confirmation time (200 ms by default). There is no upward or downward flight input. The default duration and
shared cooldown are three minutes; both are configurable. Existing inventories
and loot tables are unchanged. Engineering supply vendors sell three expansion schematics.
The legacy item's testing-only zero cooldown overrides are reset to inherit the shared
three-minute spell default; no other legacy item-template fields are changed.

The first deployment sets upward velocity to 15 yd/s from either ground or air. A bounded,
one-time native acknowledgement anchors the launch at the client's actual handoff height;
queued movement from a superseded jump is discarded. Horizontal speed is set to 30 yd/s,
not added to the preceding movement speed.

An ordinary jump is remembered from its native `MSG_MOVE_JUMP`, even when that packet still
contains a ground sample. Terrain and collision must confirm the jump's ground position.
Server-issued leaps contribute their actual upward impulse and starting height before the
client acknowledges them. These only bound the first handoff height; they do not renew
the glider's launch, horizontal credit or lifetime. A core-accepted jump from real ground
also re-arms the next airborne trip without requiring a grounded waiting period.

Canceling and redeploying while still airborne restores forward travel without another
upward boost, new descent grace, or renewed three-minute airborne lifetime. Vertical
velocity continues from the original launch. A verified terrain landing permits a new
launch. Activation while the glider is already active remains blocked.

## Why this implementation

Public MoP/WoD references separate the initial Forward Thrust from the ability to turn
while falling. UWoW implements 126408 through a facing-relative native jump; WoWCircle
sets its horizontal magnitude to 250, corresponding to 25 yd/s. Their later clients
also understand a glide/turn-while-falling aura and movement message. WotLK has neither
that aura nor that message. Copying the newer aura number or repeatedly issuing
knockback packets would not reproduce that native behavior.

Those references inform the native steering architecture. The current 30 yd/s speed,
15 yd/s deployment boost and shared three-minute timers are requested custom tuning, rather
than a claim that retail uses those values.

The module therefore uses AzerothCore's existing feather-fall aura and one native
knockback. WarcraftXL restores steering only for the local player while the server
grant, matching aura and original falling impulse remain valid. Native code continues
to handle position integration, input, gravity, collision, landing and movement packets.
The extension does not grant flight or periodically teleport the player.

The seated presentation uses an aura model attachment and the native Mount animation.
It does not set the player's mounted state. See [visual-provenance.md](docs/visual-provenance.md)
for the extracted Legion records, model derivative and static validation.

Primary movement references:

- [UWoW_WoD Forward Thrust](https://github.com/fluxurion/UWoW_WoD/blob/f1aced340ab73f4d491c8ffb4542a00a85c762e5/src/server/game/Spells/SpellEffects.cpp#L6506-L6532)
- [WoWCircle spell corrections](https://github.com/FALL1N1/WoWCircle-5.4.7/blob/577c19c5ec9c6d8b5b88b3b926670dbe3cccd1e9/src/server/game/Spells/SpellMgr.cpp#L3655-L3660)
- [WoWCircle glide aura handler](https://github.com/FALL1N1/WoWCircle-5.4.7/blob/577c19c5ec9c6d8b5b88b3b926670dbe3cccd1e9/src/server/game/Spells/Auras/SpellAuraEffects.cpp#L3955-L3965)

## Configuration and installation

### Beginner gliders and area transitions

Every newly created character receives one stack of 50 **Beginner's Gliders (981316)**,
including custom races and all classes through the normal `playercreateinfo_item` wildcard.
Existing characters receive no automatic inventory grant. The common-quality starter item
requires level 1 and no profession, binds on pickup, and consumes one glider per successful use.
Its fixed three-minute cooldown uses the same movement spell as the reusable gliders, so
switching items cannot bypass it. This fixed cooldown survives relog and is not cleared by
setting the reusable glider cooldown configuration to zero. Direct casts without a cast item
cannot use a consumable-only inventory to avoid consumption.

Normal same-map area and progression-phase changes retain the existing glider grant,
remaining duration, launch budget and movement envelope. Teleports, map transfers, restricted
areas, landing and the existing incompatible states still end the glide. Cancellation logs
now distinguish the active-state checks instead of one generic state-change message.

The matching client path is `Creature\DinkleGlider\DinkleGliderBeginner.m2`, with a stitched
blue/ivory canvas atlas and its own inventory icon. Geometry, UVs, native animation and skin
files remain identical to the accepted model; native texture alpha is preserved in every mip.
See [beginner-glider.md](docs/beginner-glider.md) for the data, artwork and validation contract.

Install `rev_20261009010000_beginner_glider_zz_custom.sql` with the updated server module,
client runtime, eight generated client/server DBCs and six new visual assets. Generate each
deployment's DBCs from its own current baseline with `tools/build_beginner_data.py`.
The builder preserves all unrelated records/string offsets, verifies repeated output is compatible,
and changes only the shared movement spell mounted/landing flags. It refuses an occupied beginner ID that differs from the contract. Client DBCs go in Patch-I;
new model/skin/texture/icon members go in Patch-ZB after merging with its latest contents.


### Wall contact and mounted use

`GoblinGlider.LandingConfirmationMs = 200` requires continuous native contact before stowing.
The server clamps it to 50..1000 ms and sends it in each version-5 grant. Reloading server
configuration applies a new value without rebuilding; as with other glider settings, the
reload ends current glides. During contact, native ground physics retains control. Falling
again before the threshold restores the original horizontal speed with no upward impulse,
fall-clock rewrite, duration renewal or launch-budget reset. The server has a separate
confirmation fallback 650 ms longer to tolerate stale landing packets between heartbeats.

The shared movement spell allows casting while mounted, and its BeforeCast handler removes
the mount before deploying. Taxis, vehicles, transport, water and incompatible control still
block use. Hover buffs remain allowed. Authorized unmounted flight temporarily retains native
movement ownership without removing the glider grant; it does not extend the grant lifetime.
The spell no longer automatically removes feather fall on the first landing opcode.

### Engineering gliders

The original Goblin Glider remains available. Three crafted appearances use the same
movement spell, cooldown and airborne trip budget. Changing items cannot bypass a
cooldown, renew a launch boost or extend the continuous airborne lifetime.

| Finished item | Schematic | Engineering | Vendor | Schematic base price |
| --- | --- | --- | --- | --- |
| Ironwing Glider (981310) | 981313 | 300 | Xizzer Fizzbolt, Everlook (11185) | 25 gold |
| Felweave Glider (981311) | 981314 | 350 | Viggz Shinesparked, Shattrath (19661) | 100 gold |
| Frostwind Glider (981312) | 981315 | 425 | Bryan Landers, Dalaran (28722) | 250 gold |

Schematics are consumed when learned. Finished gliders are reusable, can be sold or
traded before use, and bind when used. Their use requires no profession or engineering
specialization. Learning requires the listed engineering rank; the craft spell also
checks that rank, including recipes learned by a GM or retained after losing the skill.

- Ironwing: 20 Arcanite Bars, 16 Thorium Tubes, 40 Bolts of Runecloth, 40 Rugged Leather,
  and 8 Delicate Arcanite Converters.
- Felweave: 5 Hardened Adamantite Tubes, 8 Adamantite Frames, 24 Bolts of Netherweave,
  20 Heavy Knothide Leather, 8 Primal Air, and 20 Handfuls of Fel Iron Bolts.
- Frostwind: 8 Titansteel Bars, 40 Saronite Bars, 32 Bolts of Frostweave, 20 Heavy Borean
  Leather, 12 Overcharged Capacitors, and 8 Eternal Air.

These deliberately substantial recipes use farmed and crafted materials available in
the initial phase of their expansion, with no raid-only reagents or later-phase unlock.
The native crafting spell consumes reagents and creates one glider. No custom currency,
crafting timer or parallel profession system is introduced.

`data/variant-contract.json` owns the IDs, model/atlas paths, materials and vendor data.
`tools/build_expansion_data.py` stages matching Spell, Item, ItemDisplayInfo, SkillLineAbility
and visual/icon DBC rows from each current baseline. It preserves all existing records
except the common movement spell's visual, duration and default cooldown fields: a hidden, timed presentation aura
selects exactly one glider model. The shared movement aura stays 126389 for the existing
WarcraftXL handshake. Original item 109076 retains its original visual through 126423.
All presentation auras are cleared on interruption, expiry, login and other transitions.

The accompanying migration is
`data/sql/updates/pending_db_world/rev_202610040001_expansion_gliders_zz_custom.sql`.
Install the nine generated DBCs, three model/atlas/icon asset families, SQL and updated
server module together. DBCs belong in Patch-I and visuals in Patch-ZB. Extend the
WarcraftXL visual matcher for the three exact themed M2 paths to preserve wing unfurling.
Verify crafting, non-engineer item use, seated presentation and interruption in game.

`conf/mod_goblin_glider.conf.dist` defines speed, launch velocity, terminal descent, duration, cooldown,
client acknowledgement timeout, landing confirmation, permitted world maps/areas, outdoor/combat restrictions and
line-of-sight validation. Reloading configuration ends active glides. Collision checks
depend on the server's normal map/VMAP data. Review allowed locations against custom
content before enabling traversal there. Dungeons (including raids) and battlegrounds
are allowed by default independently of `AllowedMaps`, which selects world maps only.
Arenas are always refused. `RequireOutdoors = 0` and `AllowCombat = 1` permit indoor and
combat use; these remain independently tunable restrictions. `DeniedAreas` applies to
world maps and instances alike.

The module is compiled by the standard AzerothCore module loader. It uses three narrow,
default-permissive core script hooks: before a native player impulse, before accepting
a movement packet, and before accepting a knockback acknowledgement. Other movement
continues through the existing paths when the module has no active glider state.

Install the matching WarcraftXL build, generated client patch, generated server DBCs,
module configuration and pending SQL migration together. Restart the client and server
after DBC or binary replacement. The module refuses deployment without its spell data
or the version-5 client handshake. Merely copying source files or loose assets is not installation.
The matching Spell.dbc advertises three minutes through native duration 25 and default
recovery; the module sets the actual aura duration and applies the configured `CooldownMs`
after a successful cast. Duration is limited to 180000 ms by both server and client;
cooldown supports 0..3600000 ms. `.cooldown 126389` clears a nonzero native cooldown. Login or
configuration reload clears an old reusable glider cooldown when `CooldownMs = 0`;
the beginner item's fixed three-minute cooldown is retained.

The data builders append dedicated records to a supplied current DBC baseline, refuse
occupied IDs and preserve original strings and unrelated records. The beginner builder also updates
the shared movement spell mounted-use and landing-interrupt flags. Do not use a stale DBC
snapshot over a newer client patch. The SQL migration is
`data/sql/updates/pending_db_world/rev_202610030001_goblin_glider_zz_custom.sql` in the
server repository. It owns only item 109076 and the two dedicated spell bindings/attributes.

## Safety and validation

The server limits cumulative horizontal travel using server time, rejects excess altitude gain
and sustained hovering, checks collision and restrictions, enforces one impulse per
activation, and rejects retired or duplicate impulse acknowledgements. An invalid move
is dropped before ordinary movement processing; one deferred native teleport can return
the player to the last accepted position. That correction is exploit recovery, not glide
locomotion. Auras cannot be saved across sessions.

Death, teleport, logout, map changes, mounting after deployment, vehicles, water, incompatible control
states, external impulses, cancellation and expiry end the grant and remove its aura.
Native feather-fall removal handles overlapping ordinary feather-fall auras safely.
Swimming, submersion and terrain-confirmed water-surface contact (including water walking)
refuse item use before a spell is created. Direct spell casts have the same water check.
The native cast failure clears the pending item use, and a private system message explains the restriction.
Being above water in the air or having a water-walking aura while on dry land does not block deployment.
Nonzero cooldowns use AzerothCore's normal cooldown persistence; no private timer can
override the native reset command.

`tests/GlideEnvelopeTests.cpp` exercises legitimate travel, latency tolerance, turning,
packet bursts, speed/altitude abuse, launch/redeploy budgets and invalid numeric input. The paired WarcraftXL
module has separate authorization/native-helper policy tests and executable signature
checks. `tools/test_database.py` runs the migration twice against connection-local
temporary tables built from the current schema. `tools/verify_package.py` checks DBC
references, source preservation, animation aliases and asset closure.

These checks do not prove gameplay feel. The delivery report must separately record
actual client/server startup and the in-game acceptance matrix below.

| Scenario | Required observation |
| --- | --- |
| Ground, rising jump, low ledge, cliff, tower and mountain | One small launch, forward travel, gravity, natural landing |
| Keyboard and mouse turns, full circles | Smooth steering, no teleport or renewed altitude |
| Wall, roof, ramp, steep slope | Native collision, no wall crossing or sustained climbing |
| Water landing and underwater activation | Clean stow; underwater deployment refused |
| Repeat use, spam, aura refresh/cancel | One impulse per activation; no second airborne boost or renewed lifetime |
| Cooldown 0, then a nonzero value and `.cooldown 126389` | Immediate testing reuse; native cooldown and reset work |
| Death, logout/reconnect, teleport/map change | No saved aura or stale steering grant |
| Ordinary area/phase change | Existing glide continues without renewed lifetime |
| Use while mounted, including flying mount | Dismount then deploy; failed eligibility keeps the mount |
| Hover buff or authorized unmounted flight | Buff retained; native flight owns movement while active |
| Vehicle, taxi, stun/root, external knockback | Existing movement takes ownership cleanly |
| Ordinary Slow Fall before/during/after a glide | Unrelated aura and native physics remain valid |
| Low/high configured sink and expiration in midair | No vertical discontinuity; ordinary fall resumes |
| Missing client support and restricted areas | Deployment refused with no movement side effects |
| Multiple players and observers | Only authorized local movement changes; normal packet visibility |

Until the delivery report records those observations, treat gameplay acceptance as pending.
