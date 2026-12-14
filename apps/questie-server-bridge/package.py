"""Stage bounded Questie integration edits and the companion addon, preserving all other customizations."""
from pathlib import Path
import hashlib
import json
import sys

REPO = Path(__file__).resolve().parents[2]
APP = Path(__file__).resolve().parent
ROOT = Path(r"G:\WoW Stuff\Tools-master\Questie_Server_Bridge_20261009")
DELIVERY = Path(r"G:\Codex_Workspace\DeploymentArtifacts\Questie_Server_Bridge_20261009")
CLIENTS = {
    "chromie": Path(r"G:\WoW Stuff\ChromieCraft_3.3.5a"),
    "client": Path(r"G:\From_The_Ashes_Client"),
    "updates": Path(r"G:\From_The_Ashes_Client_Updates"),
}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def replace(source, old, new):
    if new in source:
        return source
    assert source.count(old) == 1, f"Unexpected Questie source near {old[:100]}"
    return source.replace(old, new, 1)


def patches():
    hotfix = json.loads((APP / "Hotfix.patch.json").read_text())
    # Accept the hotfix's preserved before/after keys, without relying on saved live copies.
    return hotfix


def stage():
    plan = []
    for label, client in CLIENTS.items():
        addon = client / "Interface/AddOns/Questie-335"
        assert addon.is_dir(), addon
        files = {}
        db = (addon / "Database/QuestieDB.lua").read_text(encoding="utf-8-sig")
        patch = patches()
        db = replace(db, patch["old"], patch["new"])
        db = replace(db, 'if o[5] and o[5][1] then -- db ref',
            'if type(o[5]) == "table" and type(o[5][1]) == "table" then -- db ref')
        db = replace(db, "QO.isHidden = rawdata.hidden or QuestieCorrections.hiddenQuests[questId]",
            "QO.isHidden = rawdata.hidden or (not (FTAQuestieBridge and FTAQuestieBridge.connected) "
            "and QuestieCorrections.hiddenQuests[questId])")
        files["Database/QuestieDB.lua"] = db
        available = (addon / "Modules/Quest/AvailableQuests.lua").read_text(encoding="utf-8-sig")
        available = replace(available, "local questData = QuestieDB.QuestPointers or QuestieDB.questData",
            "local questData = QuestieDB.QuestPointers or QuestieDB.questData\n"
            "    if FTAQuestieBridge then questData = FTAQuestieBridge:GetAvailableQuestPointers(questData) end")
        # Keep the user's visibility filters; use server eligibility instead of baked-in race/progression blacklists.
        for field, original in (("autoBlacklist", "QuestieDB.autoBlacklist"),
                                ("hiddenQuests", "QuestieCorrections.hiddenQuests")):
            available = replace(available, f"local {field} = {original}",
                f"local {field} = (FTAQuestieBridge and FTAQuestieBridge.connected) and {{}} or {original}")
        available = replace(available, "local completedQuests = Questie.db.char.complete",
            "local completedQuests = (FTAQuestieBridge and FTAQuestieBridge.connected) and {} or Questie.db.char.complete")
        files["Modules/Quest/AvailableQuests.lua"] = available
        compat = (addon / "Compat/Compat.lua").read_text(encoding="utf-8-sig")
        marker = "-- FTA Questie server bridge: register current native DBC bounds without inventing map coordinates."
        if marker in compat:
            compat = compat.split(marker, 1)[0].rstrip() + "\n"
        compat += (APP / "RegisterServerMap.lua").read_text()
        files["Compat/Compat.lua"] = compat
        toc = (addon / "Questie-335.toc").read_text(encoding="utf-8-sig")
        if "ServerBridge\\Bridge.lua" not in toc:
            toc = toc.rstrip() + "\n\n# Server-backed quest data\nServerBridge\\Bridge.lua\n"
        files["Questie-335.toc"] = toc
        for relative, source in files.items():
            destination = addon / relative
            before = destination.read_bytes()
            # Preserve the installation's newline convention.
            data = source.replace("\r\n", "\n").replace("\n", "\r\n" if b"\r\n" in before else "\n").encode()
            candidate = DELIVERY / "Candidates" / label / "Interface/AddOns/Questie-335" / relative
            candidate.parent.mkdir(parents=True, exist_ok=True)
            candidate.write_bytes(data)
            backup = ROOT / "Before" / label / relative
            if not backup.exists():
                backup.parent.mkdir(parents=True, exist_ok=True)
                backup.write_bytes(before)
            plan.append(dict(label=label, source=str(candidate), destination=str(destination),
                before=sha(before), sha256=sha(data)))
        companion = REPO / "modules/mod-questie-bridge/client/Questie_ServerBridge"
        for source in (companion / "Bridge.lua",):
            destination = addon / "ServerBridge" / source.name
            plan.append(dict(label=label, source=str(source), destination=str(destination),
                before=sha(destination.read_bytes()) if destination.exists() else None, sha256=sha(source.read_bytes())))
    ROOT.mkdir(parents=True, exist_ok=True)
    (ROOT / "Client_Plan.json").write_text(json.dumps(plan, indent=2))
    return plan


if __name__ == "__main__":
    print(json.dumps(dict(staged=len(stage()), installed=False)))
