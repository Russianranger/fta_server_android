# Altbot XP rates

An active altbot inherits its controlling player's current dynamic and individual XP modifiers,
then receives 30% extra XP. Worldserver kill/quest rates are already included in the incoming reward
and are not applied again. The offline alt's saved personal rate is left intact for normal login.

The existing kill share, quest-level adjustment, XP-disabled flag, controller ceiling and individual
progression ceiling remain in effect. This changes kill and quest XP already awarded to altbots;
it does not add new XP sources or quest completion credit.

`OnPlayerApplyXPRate` applies only module rate modifiers. Both XP modules share their actual rate
calculation between ordinary player rewards and this hook, preserving module rounding before the
30% bonus. This avoids replaying `OnPlayerGiveXP` on the controller for each altbot: progression
hooks can award pet XP and Lua reward hooks can have other effects.

Dynamic brackets use the controller's level. Personal `.xp set` changes are read live, and config
reload refreshes the cached dynamic rates. Disabled rate modules contribute no multiplier; the
altbot still gets its 1.3 multiplier. No stored XP preferences, configs, SQL, DBCs or addons change.

`verify_rates.py` compiles the actual production module methods and core award block in an isolated
fixture. It checks both module orders, fractional rounding, live preference/config changes, disabled
modules and saturation. It also checks the core hook wiring and both kill/quest call paths. Build
and live protocol checks remain separate from this compiled fixture.

Evidence and rollback: `G:\Codex_Workspace\DeploymentArtifacts\Altbot_Owner_XP_20261018`.
