"""Prepare the local ElvUI raid visibility repair without modifying the client."""
from pathlib import Path
import json
import hashlib

ROOT = Path(r"G:\WoW Stuff\ChromieCraft_3.3.5a\Interface\AddOns\ElvUI")
OUT = Path(r"G:\WoW Stuff\Tools-master\ElvUI_Raid_Visibility_20261009")
FILES = ["Modules/UnitFrames/UnitFrames.lua", "Modules/UnitFrames/Groups/Raid.lua",
         "Modules/UnitFrames/Groups/Raid40.lua"]
HELPER = '''-- Use the same capacity for smart visibility and subgroup creation. Custom
-- difficulties can report fewer slots than the roster actually occupies.
function UF:GetSmartRaidCapacity()
	local _, instanceType, _, _, maxPlayers = GetInstanceInfo()
	if instanceType == "raid" or instanceType == "pvp" then
		maxPlayers = self.instanceMapIDs[GetCurrentMapAreaID()] or maxPlayers or 0
		local members = GetNumRaidMembers()
		maxPlayers = math.max(5, maxPlayers, members)
		for index = 1, members do
			local _, _, subgroup = GetRaidRosterInfo(index)
			if subgroup then maxPlayers = math.max(maxPlayers, subgroup * 5) end
		end
		maxPlayers = math.min(40, maxPlayers)
	end
	return instanceType, maxPlayers
end

'''


def replace_once(text, old, new):
    assert text.count(old) == 1, f"Unexpected ElvUI baseline: {old[:80]!r}"
    return text.replace(old, new, 1)


def prepare():
    receipt = []
    for relative in FILES:
        raw = (ROOT / relative).read_bytes()
        original = raw.decode("utf-8").replace("\r\n", "\n")
        text = original
        if relative.endswith("UnitFrames.lua"):
            text = replace_once(text, "UF.headerGroupBy = {", HELPER + "UF.headerGroupBy = {")
            text = replace_once(text, '\t\tlocal _, instanceType, _, _, maxPlayers = GetInstanceInfo()\n'
                                '\t\tif instanceType == "raid" or instanceType == "pvp" then\n'
                                '\t\t\tlocal mapID = GetCurrentMapAreaID()\n'
                                '\t\t\tif UF.instanceMapIDs[mapID] then\n'
                                '\t\t\t\tmaxPlayers = UF.instanceMapIDs[mapID]\n\t\t\tend\n',
                                '\t\tlocal instanceType, maxPlayers = self:GetSmartRaidCapacity()\n'
                                '\t\tif instanceType == "raid" or instanceType == "pvp" then\n')
            text = replace_once(text,
                                '\t\t\tif not self[group].isForced and not self[group].blockVisibilityChanges then',
                                '\t\t\tif not self[group].isForced and not (raidFilter and self[group].isInstanceForced)\n'
                                '\t\t\t\tand not self[group].blockVisibilityChanges then')
        else:
            text = replace_once(text, 'local GetInstanceInfo = GetInstanceInfo\n', '')
            text = replace_once(text, '\t\tlocal _, instanceType, _, _, maxPlayers = GetInstanceInfo()\n'
                                '\t\tif instanceType == "raid" or instanceType == "pvp" then\n'
                                '\t\t\tlocal mapID = GetCurrentMapAreaID()\n'
                                '\t\t\tif UF.instanceMapIDs[mapID] then\n'
                                '\t\t\t\tmaxPlayers = UF.instanceMapIDs[mapID]\n\t\t\tend\n',
                                '\t\tlocal instanceType, maxPlayers = UF:GetSmartRaidCapacity()\n'
                                '\t\tif instanceType == "raid" or instanceType == "pvp" then\n')
            text = replace_once(text, '\t\theaderHolder:RegisterEvent("ZONE_CHANGED_NEW_AREA")',
                                '\t\theaderHolder:RegisterEvent("ZONE_CHANGED_NEW_AREA")\n'
                                '\t\theaderHolder:RegisterEvent("RAID_ROSTER_UPDATE")')
        for folder, data in [("original", raw), ("candidate", text.encode("utf-8"))]:
            target = OUT / folder / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
        receipt.append({"file": relative, "before": hashlib.sha256(raw).hexdigest(),
                        "after": hashlib.sha256(text.encode("utf-8")).hexdigest()})
    (OUT / "prepared.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(f"Prepared {len(receipt)} Lua files: {OUT}")


if __name__ == "__main__":
    prepare()
