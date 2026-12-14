"""Deploy only reviewed Lua files after verifying existing addon baselines."""
from pathlib import Path
import difflib
import hashlib
import json
import shutil
from prepare import OUT, ROOT, FILES
from verify import verify

TARGETS = [ROOT,
           Path(r"G:\From_The_Ashes_Client\Interface\AddOns\ElvUI"),
           Path(r"G:\From_The_Ashes_Client_Updates\Interface\AddOns\ElvUI")]


def digest(data):
    return hashlib.sha256(data).hexdigest()


def deploy():
    verify()
    # Verify all existing destinations before writing any files.
    for root in TARGETS:
        for relative in FILES:
            target = root / relative
            if target.exists():
                current = target.read_bytes().replace(b"\r\n", b"\n")
                allowed = [(OUT / folder / relative).read_bytes().replace(b"\r\n", b"\n")
                           for folder in ("original", "candidate")]
                assert current in allowed, f"Divergent addon destination: {target}"
    receipt = []
    for root in TARGETS:
        for relative in FILES:
            data = (OUT / "candidate" / relative).read_bytes()
            target = root / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
            assert target.read_bytes() == data
            receipt.append({"path": str(target), "sha256": digest(data)})
    source = Path(__file__).parent
    patch = "".join("".join(difflib.unified_diff(
        (OUT / "original" / relative).read_text(encoding="utf-8").splitlines(keepends=True),
        (OUT / "candidate" / relative).read_text(encoding="utf-8").splitlines(keepends=True),
        fromfile="a/" + relative, tofile="b/" + relative, n=0)) for relative in FILES)
    (source / "elvui-raid-visibility.patch").write_text(patch, encoding="utf-8", newline="\n")
    (OUT / "deployment.json").write_text(json.dumps(receipt, indent=2) + "\n")
    notes = '''ElvUI raid visibility repair - 2026-10-09

Reported: Onyxia60 entered as 10hc with a 25-player raid loses raid frames.
Code-confirmed failure: smart filtering forces the instance layout visible,
then CreateAndUpdateHeaderGroup can reinstall its ordinary visibility driver.
A 40-slot layout's default rule hides it below 26 members. The other layout
is already hidden, leaving neither visible. Reproduced with the original code.
The exact capacity reported by the user's live Onyxia mode still needs an
in-game check; fixtures cover both 40-slot and 10-slot capacity with 25 members.

Repair: preserve smart-forced visibility during header configuration; resolve
capacity consistently for both layouts and subgroup creation using instance
capacity, raid roster count and highest occupied subgroup; refresh on WotLK
RAID_ROSTER_UPDATE. Existing battleground map overrides remain in effect.
Smart filtering disabled, profile-disabled units, and combat deferral retain
their existing controls. SavedVariables, database and server are untouched.

Validation: all three full Lua files compile in Lua 5.1. Thirteen fixtures
exercise the actual production handlers/header creation function, including
normal 10/25/40, sparse subgroup 8, battleground override, missing capacity,
zone exit, combat defer, roster growth, and disabling smart filtering.
The original regression fails as expected; the patched cases all pass.

Deployment: nine Lua files verified byte-for-byte across the active client,
full client package and client update payload. Paths/hashes: deployment.json.
Small original Lua copies are retained here; no MPQ backups were created.

Runtime check: /reload out of combat, enter Onyxia60 in 10hc with a 25-player
roster, and confirm all occupied subgroups show and members can be targeted.
Also leave the raid and check normal layout restoration. No gameplay test
has been performed by the agent.
'''
    (OUT / "Findings.txt").write_text(notes, encoding="utf-8", newline="\n")
    for mirror in [Path(r"F:\Desktop\Dinklepack\Source\AzerothCore"),
                   Path(r"G:\From_The_Ashes_Repack\Source\AzerothCore"),
                   Path(r"G:\From_The_Ashes_Repack_Updates\Source\AzerothCore")]:
        destination = mirror / "apps" / source.name
        destination.mkdir(parents=True, exist_ok=True)
        for path in source.iterdir():
            if path.is_file():
                shutil.copyfile(path, destination / path.name)
                assert (destination / path.name).read_bytes() == path.read_bytes()
    for path in source.iterdir():
        if path.is_file():
            shutil.copyfile(path, OUT / path.name)
    print(f"Deployed and verified {len(receipt)} Lua files; findings: {OUT / 'Findings.txt'}")


if __name__ == "__main__":
    deploy()
