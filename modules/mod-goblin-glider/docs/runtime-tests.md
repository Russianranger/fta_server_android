# Goblin Glider verification

The standalone policy executable is automated coverage of received-movement limits. It does not prove client
animation, input, collision, deployment, or gameplay. A restarted client and server with the matching data and
WarcraftXL module are required for the runtime checks below.

## Automated coverage

`tests/GlideEnvelopeTests.cpp` compiles independently with C++20 and assertions enabled. It covers a full
120-second glide plus a three-minute persistent launch budget, ballistic launch trajectories at 35 yards/second,
terminal descent at 3/7/15 yards/second, packet bursts,
rejected-packet anchoring, cumulative small climbs, hovering, long-idle credit banking, bounded latency,
non-finite positions, and a regressing server clock.

Launch tests exercise 539,999 timed redeploys and 30,000 same-time recasts. They require the signed native
velocity to continue toward terminal descent, the original airborne expiration to remain fixed, and
ascent/descent allowances and horizontal burst credit to survive cancellation without renewal. Ground,
low-ledge and high-altitude samples cover bounded native ascent; current 15 yd/s tuning adds about 5.8 yards.

Cadence regressions run full glides at 25/35/40 yd/s with 100/500/1000 ms samples and 0/100/250/500 ms
latency. The bounded distance bucket accommodates native 500 ms heartbeats and one batched heartbeat.
It still rejects large banked jumps and prevents recasts from replenishing the packet allowance.

It also checks the rejected-movement latch: failed native correction calls stay blocked, retry at most
three times with 250 ms spacing, cannot renew their budget on replay, and request one disconnect if
another module permanently vetoes the correction. A successful native teleport or actual trajectory
teardown clears the latch. Mount, vehicle, combat, and knockback callbacks alone do not clear it.

`tools/test_trigger_ordering.py --output <file.cpp>` checks the current core's phase order and emits a C++20
harness using the actual production main/helper script class bodies. It tests both launch-hook suppressions,
post-aura helper dispatch, repeated callbacks, cancellation and foreign targets. The pre-fix source supplied
with `--source` must fail as a negative control. Its observable impulse sink is a test adapter; native packets
and in-game behavior still require the runtime checks below.

The server uses a monotonic clock. Horizontal allowance is shared across packets and has a fixed ceiling;
replaying small packets cannot gain a new tolerance on every packet. Altitude allowance is measured against
the fixed launch apex and subsequent running minimum. These checks validate positions; they never generate movement.

## Spell and packet ordering

The main spell is 126389, with feather fall in effect 0, the lifecycle dummy aura in effect 1, and a trigger
for 126408 in effect 2. The helper spell has one dummy effect. `Spell::DoSpellHitOnUnit` registers the aura
before its ordered effect loop. `Spell::EffectApplyAura` applies the indexed aura effect immediately. The
automatic effect-64 trigger executes earlier in LAUNCH, so the main script suppresses it in both launch
hooks. Only its AfterHit callback casts helper 126408, after feather fall and the dummy aura have initialized
the grant. The helper sends one native `SMSG_MOVE_KNOCK_BACK` at the configured horizontal speed, with native signed velocity -15
on the first deployment (the packet convention is downward-positive). Only after that packet is sent does
the server send START. This ordering prevents a redeploy from binding the client grant to the previous fall.
Later airborne deployments preserve elapsed gravity and send the resulting signed velocity instead of
restarting at -15 or zero. `HELLO|5` / `READY|5` require the paired client supporting the three-minute grant
and the server's landing-confirmation argument (50..1000 ms, default 200).

On startup, confirm the log contains `Goblin Glider spell chain 126389 -> 126408 validated`. Missing or
mismatched effect data prevents activation. Confirm that both database script bindings load without errors.
The startup data check alone does not prove the database bindings or client deployment.

With `GoblinGlider.Debug = 1`, a successful activation logs begin, post-hit helper dispatch, helper hit,
native impulse plus START, native acknowledgement, and client steering acknowledgement. Termination logs
its reason and which stages completed. The two acknowledgement messages may arrive in either order.

The native impulse and module authorization have independent acknowledgements. The client sends
`ACK|token` only after its native hook accepts the granted fall. The server also requires the matching
native knockback acknowledgement. Activation times out if either is absent. The capability handshake is
compatibility negotiation, not trusted-client attestation; server movement checks remain necessary.

## In-game acceptance checks

Record client/server build hashes, latency, map, starting position, and observed outcome for each case.
Use an ordinary player account for movement checks, with reusable item 109076 or a crafted variant in inventory.
Test 981310/981311/981312 separately for native item cooldowns, matching visual appearance and seated/unfurling
animation. Learn and craft from 981313/981314/981315 at engineering 300/350/425, then transfer the finished glider
to a non-engineer before first use. Confirm the schematic is consumed, the correct native reagents are spent,
the finished item remains after repeated use and binds on use, and a lost profession blocks further crafting.

| Case | Expected result |
| --- | --- |
| Activate from a cliff while falling | One small upward/forward launch, gradual descent, seated presentation |
| Turn with A/D and right-mouse facing | Smooth native heading changes while descent continues; no custom W/S bindings |
| Low ledge without a minimum clearance | Brief rising launch and glide followed by natural terrain contact |
| Activate on level ground or a slope | Small native upward launch, forward movement, natural landing |
| Activate while rising from Holy Leap or another jump | Glider takes over with its one bounded 15 yd/s launch |
| Cancel and redeploy before landing | Forward travel resumes; remaining vertical velocity and lifetime are retained |
| Cancel, receive Holy Leap, then deploy or land | Authorized new trajectory is usable; no second glider boost or renewed expiry |
| Land, then use again with CooldownMs = 0 | A fresh small launch works immediately |
| Cancel, land without a landing opcode, then walk | Verified grounded state rearms within 500 ms; no hidden lifetime lock |
| Set nonzero CooldownMs, then use `.cooldown 126389` | Native cooldown applies and the native command clears it |
| Switch among legacy and crafted gliders during the default cooldown | All share the same three-minute native cooldown |
| Remain airborne for the default duration | Aura expires at three minutes; repeated casts cannot renew that trip |
| Different cliff heights and downhill/uphill slopes | Horizontal travel follows available height; terrain ends the glide |
| Wall, building exterior, and narrow passage | Native collision applies; rejected movement causes one correction, not a movement loop |
| Land on ground | Native motion stops immediately; continuous contact stows after LandingConfirmationMs |
| Brief downward clip on a wall/object, then fall again | Glide resumes within the confirmation window, without another upward impulse |
| Enter water | Glider ends and native water movement takes over |
| Glide expires in the air | Steering and visual end; ordinary native falling resumes |
| Cancel aura, client-native cancellation, or configuration reload | Effect ends once; no lingering authorization or forced movement flags |
| Deploy from a ground or flying mount | Eligible use dismounts before deploying; blocked use retains mount |
| Hover buff or authorized unmounted flight | Buff retained; actual native flight owns motion without renewing lifetime |
| Mount after deployment, vehicle, transport, taxi, charm, root, fear or stun | Activation denied or active glide ends safely |
| Death, logout/login, near/far teleport or map change | Aura/authorization ends; no restored gliding aura on login |
| Same-map zone, area or progression-phase change | Existing glide, movement budget and expiry remain intact |
| External knockback and player JumpTo effects | Glide ends before the independent native impulse; its ACK is accepted |
| Another legitimate feather-fall aura is present | Removing this glider does not remove that other aura |
| Combat, indoors, raids, dungeons and battlegrounds with default settings | Activation and travel are allowed |
| Arena, including an arena map added to AllowedMaps | Activation and active glide are always refused |
| Denied area or disabled dungeon/BG/world permission | Configured restriction is enforced before relocation |
| Disable or omit client extension | Activation fails or acknowledgement timeout ends it; no unrestricted flight fallback |

## Abuse checks

Use an isolated test character/server and an instrumented packet harness where necessary. Do not claim these
packet-level cases were performed merely because the standalone envelope executable passes.

| Case | Expected result |
| --- | --- |
| Repeated activation or duplicate trigger while active | One impulse per active token; active-state checks prevent stacking |
| Cancel/redeploy repeatedly with zero cooldown | No renewed upward boost, descent grace, burst credit, or airborne expiry |
| Fake landing above the original launch apex or without terrain contact | Upward-boost latch stays consumed |
| Duplicate or retired native glider ACK | Packet is discarded; it cannot relocate the player |
| Wrong-token module ACK/CANCEL or oversized/invalid message | Ignored; current glide is unaffected |
| ACK with another counter during an active glide | Glide ends and rejected movement is corrected outside the packet handler |
| Burst movement at one server timestamp | Shared distance allowance is exhausted; no per-packet tolerance accumulation |
| Repeated small upward steps or sustained hovering | Altitude/descent envelope rejects the movement |
| Long pause followed by a large position jump | Bounded accumulated credit rejects the jump |
| Unauthorized actual flight, transport flags or non-finite coordinates | Invalid movement is rejected before relocation |
| 0/100/250/500 ms latency and delayed packet batches | Ordinary motion remains usable within the bounded allowance; no unlimited latency exemption |
| Old packets after cancel, then a new activation | Retired own counters and per-activation tokens cannot restart the old glide |
| A stale landing packet precedes the new native impulse ACK | Packet is dropped during bounded activation pending; fresh aura stays active |
| Rejection followed immediately by more movement | Packets remain blocked until the deferred native correction begins |
| Another script vetoes the corrective teleport | Three bounded attempts, then a logged disconnect; movement never resumes at an unvalidated position |
| Mount/vehicle/combat/knockback during a pending correction | Rejection remains latched until accepted native correction or actual teardown |

Core regression checks should include ordinary knockback, JumpTo spells, slow fall, parachutes, swimming,
vehicles, and normal landing without this item. The three new script hooks default to no action/allow.
JumpTo now uses the same session counter mechanism as KnockbackFrom so its ACK cannot alias an old glider ACK.

Collision enforcement depends on the server's map/vmap data. Area deny lists must reflect the server's custom
world layout; no generic glider can infer every custom progression boundary from geometry alone.
