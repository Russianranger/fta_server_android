"""Record verified deployment separately from the outstanding in-game acceptance check."""
from pathlib import Path
import data as task


def main():
    report = task.load(task.DELIVERY / "Final_Verification.json")
    assert report["passed"]
    text = f"""# Death Knight spell update — deployed 2026-10-09

- Wraith Walk is now a four-second aura, avoiding the native channel/attack restriction.
  Root removal, 70% movement speed, ghost particles, transparency, aura-driven hover and
  the supplied cast sound are preserved. Casting or starting melee ends it; cooldown is 45 seconds.
- Scourge Strike ranks 1-4: 90% weapon damage, 16% additional Shadow damage per disease,
  and 20 base Runic Power generated. Native glyph, talent and equipment modifiers remain.
- Death and Decay ranks 1-4: no rune or Runic Power cost, with its existing 15 base RP
  generation and 30-second base cooldown retained.
- NPCBot production-method fixtures passed: free Death and Decay with all six runes on
  cooldown, no rune consumption, all four Scourge Strike ranks granting 20 RP, existing
  Unholy Scourge Strike priority, and Death Coil spending the accumulated power.

All three maintained client Patch-I archives and F:/G: server DBC, pending SQL and source
folders were updated and read back. The sparse G: server Updates folder now includes
SpellRuneCost.dbc. {report['unchanged_archive_blocks']:,} unrelated compressed archive blocks
and {report['verified_files']} delivered/protected files were verified. Visual tables, supplied
sound, CreatureDisplayInfo, ItemDisplayInfo and runtime binaries are unchanged. No full MPQ
backups were created; this data revision requires no new server/client runtime build.

Worldserver PID {report['process']['ProcessId']} reached ready with an empty Errors.log and
answered the native 0x01EC challenge. Live SQL and the pending migration's SHA-1 are verified.
Temporary-table SQL tests passed twice; scoped SQL lint and production C++ callback fixtures
passed. Repository-wide lint has unrelated existing findings.

Source commit: `{report['source_commit']}`.
Migration: `rev_20261009220000_dk_wraith_scourge_zz_custom.sql`.
Receipt: `G:\\Codex_Workspace\\DeploymentArtifacts\\DK_Wraith_Scourge_20261009\\Final_Verification.json`.

Restart WoW for its updated Spell/SpellRuneCost data. In-game combat and rendering remain
unverified: check attack/spell cancellation, restored movement after expiration, the retained
visuals, Scourge Strike damage/power, and free Death and Decay for players and NPCBots.
Wraith Walk has no channel bar now; manual cancellation uses its buff or `/cancelaura Wraith Walk`.
The prior channel-hook gameplay failure is retained as a failed result, not overwritten as success.

[Technical findings](Findings.md).
"""
    for root in (task.ROOT, task.DELIVERY):
        task.publisher.install_bytes(root / "Deployment.md", text.encode("utf-8"))
    changelog = Path(r"G:\Codex_Workspace\Changelogs\From_The_Ashes_Running_Changelog.md")
    heading = "## 2026-10-09 - Wraith aura, Scourge Strike tuning and free Death and Decay"
    entry = f"""\n\n{heading}

- Wraith Walk: authorized aura fallback after the native channel attack workaround failed gameplay.
  Retains four seconds, 70% speed, root removal, ghost/hover/sound and 45-second cooldown; casts/melee cancel.
- Scourge Strike ranks 1-4: 90% weapon damage, 16% Shadow per disease, 20 base RP.
- Death and Decay ranks 1-4: zero rune/power cost; existing 15 RP generation and cooldown retained.
- NPCBot production rune/AoE/Unholy fixtures passed, including empty-rune D&D and 20 RP Scourge Strike.
- Three client Patch-I archives and all F/G server/update/source folders verified; 13 SQL rows updated.
  {report['unchanged_archive_blocks']:,} unrelated MPQ blocks exact; runtime binaries and visuals unchanged.
- Source {report['source_commit']}; worldserver PID {report['process']['ProcessId']} ready with no startup errors.
  Live SQL/updater/hash checks passed. No full archive backups; fresh-client gameplay remains pending.
- Findings: G:\\WoW Stuff\\Tools-master\\DK_Wraith_Scourge_20261009\\Deployment.md.
"""
    with task.lease("running-changelog"):
        raw = changelog.read_bytes()
        if heading not in raw.decode("utf-8-sig"):
            task.publisher.install_bytes(changelog, raw + entry.encode("utf-8"))
    with task.lease("wxl-runtime-write"):
        path = Path(r"G:\Codex_Workspace\DeploymentArtifacts\WarcraftXL_CURRENT_RELEASE.json")
        current = task.load(path)
        current["wraith_aura_scourge_decay"] = dict(
            utc=report["utc"], source_commit=report["source_commit"],
            prior_channel_attack_workaround="failed: user still received cannot-attack-while-channeling",
            wraith_is_aura=True, runtime_binaries_unchanged=True,
            receipt=str(task.DELIVERY / "Final_Verification.json"),
            receipt_sha256=task.sha((task.DELIVERY / "Final_Verification.json").read_bytes()),
            findings=str(task.ROOT / "Deployment.md"), gameplay_verified=False)
        task.save(path, current)
    print("Findings, deployment report, running changelog and release metadata updated", flush=True)


if __name__ == "__main__":
    main()
