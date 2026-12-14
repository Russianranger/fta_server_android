# Leveling challenges: NPCBot ownership restrictions

Unfallen, Adversity and Underdog prohibit hiring or controlling NPCBots, including alt bots. Dungeoneer retains
its level-17 threshold. Other challenges retain their existing recruitment rules.

- Activation requires no active, unbound or persistently owned bots, and no shared bot access. Unbinding alone
  does not qualify. The normal dismissal UI remains available before activating a challenge.
- Login, periodic reconciliation and level changes release existing restricted hires. Ordinary NPCBot gear
  is returned through the existing mail/ownership-safe unequip path before permanent ownership is cleared.
  Shared access is removed without taking the real owner's gear. Alt bots despawn without unequipping their
  underlying characters; their progress follows the existing flush-on-despawn behavior.
  Cleanup runs on the existing synchronized queue after map workers finish. Restricted owners' bot updates
  stop immediately, and queued cleanup rechecks the owner's connection and current challenge state.
- If a missing bot or invalid equipment prevents safe return, the remaining gear/ownership is preserved.
  Recruitment and XP are blocked until the inventory problem is repaired. Reconciliation retries safely.
- Central recruitment, automatic rebinding, ownership assignment and shared ownership all enforce the rule.
  The rejection is fatal to the automatic owner-binding path, preventing an unregistered bot from attaching.
- A character with **any** active challenge cannot become an alt bot, regardless of whether that challenge
  prevents the character from owning ordinary bots. Both creation and central addition check this. Logging
  into an alt already despawns its bot projection before character loading/activation.

Ordinary class pets remain permitted. This implements personal ownership/control restrictions; it does not
introduce new grouping or outside-assistance rules. Dungeoneer's existing solo-XP rules still apply.

## Deployment

Build authorization was supplied in this conversation. Run `verify.py`, commit the changes, then use
`deploy.py stage`, `deploy.py build`, and `deploy.py publish`. Publication requires a stopped worldserver and
zero online characters. It merges source deltas into the F: server and both G: repack source mirrors, updates
their Lua UI, and installs matching worldserver binaries/symbols. No SQL migration, DBC, MPQ, or client asset
change is required.

The Tools folder receives build/test/deployment receipts, findings and a loose `Share` folder. Its `Server`
folder can be overlaid onto a matching stopped repack. Its `Source/AzerothCore` folder contains the relevant
source files. A shared worldserver binary requires the matching custom core/dependencies from this repack.

## Verification

`verify.py` compiles the actual challenge-rule test suite and production dismissal/recruitment functions in
an isolated native fixture. It covers all challenge-mask/level combinations, permanent and unbound hires,
shared owners, alt projection preservation, failed gear return, missing bots, update-lock retries,
activation/XP gates, and the level-17 boundary. It also checks lifecycle integration and Lua syntax.
These automated checks do not substitute for an in-game mail, relog, recruitment and paperdoll test.
