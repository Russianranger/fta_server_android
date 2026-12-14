"""Author and execute the narrow Tier 6 overlay against the installed AtlasLoot 5.1 data."""
from pathlib import Path
import hashlib
import json
import sys

sys.path.insert(0, r"G:\WoW Stuff\Tools-master\Codex Research\Runtime Dependencies\Python312")
from lupa.lua51 import LuaRuntime

ROOT = Path(r"G:\WoW Stuff\Tools-master\DK_Tier6_Gravebound_20261009")
SOURCE = Path(__file__).parent / "addon"
BASE = Path(r"G:\WoW Stuff\ChromieCraft_3.3.5a\Interface\AddOns")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    plans = json.loads((ROOT / "Database/Item_Plan.json").read_text())
    displays = {r["ID"]: r for r in json.loads((ROOT / "DBCs/Owned_Rows.json").read_text())["ItemDisplayInfo"]}
    native = json.loads((ROOT / "Database/Baseline.json").read_text())
    token_names = {int(r["entry"]): r["name"] for r in native["tokens"]}
    q = json.dumps
    source = ["-- Register after the existing DK Tier 4/5 overlay.",
        'local AL = LibStub("AceLocale-3.0"):GetLocale("AtlasLoot")', "AtlasLoot_DKTier6 = {"]
    for theme in ("Blood", "Frost", "Unholy"):
        pieces = [p for p in plans if p["theme"] == theme]
        source += ["    {", f'        key = "T6DeathKnight{theme}", menuKey = "T456DeathKnight{theme}",',
            f'        name = {q(pieces[0]["set_name"]+" Dreadplate")}, spec = "{theme}", items = {{']
        for p in pieces:
            i = p["item"]["entry"]
            source.append("            { "+", ".join((str(i), q(p["item"]["name"]),
                q(displays[i]["InventoryIcon[0]"]), q(p["slot"]), str(p["token"]), q(token_names[p["token"]])))+" },")
        source += ["        },", "    },"]
    source += ["}", "for _, set in ipairs(AtlasLoot_DKTier6) do",
        '    AtlasLoot_TableNames[set.key] = { LOCALIZED_CLASS_NAMES_MALE["DEATHKNIGHT"].." - "..',
        '        set.spec.." ("..AL["Tier 6"]..")", "AtlasLootBurningCrusade" }', "end", ""]
    main_path = SOURCE / "AtlasLoot/custom_dk_tier6.lua"
    main_path.parent.mkdir(parents=True, exist_ok=True)
    main_path.write_text("\n".join(source), encoding="utf-8", newline="\n")
    data_path = SOURCE / "AtlasLoot_BurningCrusade/custom_dk_tier6.lua"
    data_path.parent.mkdir(parents=True, exist_ok=True)
    data_path.write_text('''-- All eight pieces are token exchanges, including the Sunwell slots.
local AL = LibStub("AceLocale-3.0"):GetLocale("AtlasLoot")
for _, set in ipairs(assert(AtlasLoot_DKTier6, "Missing DK Tier 6 registration")) do
    local page = {
        { 1, 0, set.items[1][3], "=q6="..set.name, "=ec1="..set.spec.." - "..AL["Tier 6"] },
        { 11, 0, "INV_Misc_Book_11", "=q6=Token Exchanges", "=ec1=Level 70 - Eight Set Pieces" },
        { 12, 0, "INV_Misc_Book_11", "=ds=Tydormu", "=q5=Hyjal: helm, shoulders, chest, gloves, legs" },
        { 13, 0, "INV_Misc_Book_11", "=ds=Theremis", "=q5=Quel'Danas: bracers, belt, boots" },
        { 14, 0, "INV_Misc_Book_11", "=ds=Veyra Dawnforged", "=q5=Beside Halduron outside Sunwell: all eight pieces" },
        { 16, 0, "INV_Misc_ArmorKit_24", "=q6=Forgotten Vanquisher", "=ec1=One Matching Token Per Piece" },
        Back = set.menuKey,
    }
    for index, item in ipairs(set.items) do
        table.insert(page, { index + 1, item[1], item[3], "=q4="..item[2], "=ds="..item[4]..", #a4#", "1 #e15#" })
        table.insert(page, { index + 16, item[5], "", "=q4="..item[6], "=ds="..item[4].." Token" })
    end
    table.sort(page, function(a, b) return a[1] < b[1] end)
    AtlasLoot_Data[set.key] = page
    local combined = assert(AtlasLoot_Data[set.menuKey], "Missing DK Tier 4/5 class page")
    for index = #combined, 1, -1 do
        if combined[index].dkTier6 then table.remove(combined, index) end
    end
    local occupied = {}
    for _, row in ipairs(combined) do occupied[row[1]] = true end
    local function add(row)
        assert(not occupied[row[1]], "DK Tier 6 menu position is occupied")
        occupied[row[1]] = true
        row.dkTier6 = true
        table.insert(combined, row)
    end
    add({ 10, 0, set.items[1][3], "=q6="..set.name, "=ec1="..AL["Tier 6"] })
    for index = 1, 5 do
        local item = set.items[index]
        add({ index + 10, item[1], item[3], "=q4="..item[2], "=ds="..item[4]..", #a4#", "1 #e15#" })
    end
    add({ 25, set.key, "INV_Misc_ArmorKit_24", "=ds="..AL["Tier 6"], "=q5=All Eight Pieces and Tokens" })
    table.sort(combined, function(a, b) return a[1] < b[1] end)
end
''', encoding="utf-8", newline="\n")
    lua = LuaRuntime(unpack_returned_tuples=True)
    lua.execute('''
local pass=setmetatable({}, {__index=function(t,k) return k end})
function LibStub() return { GetLocale=function() return pass end } end
function AtlasLoot_GetLocaleLibBabble() return pass end
LOCALIZED_CLASS_NAMES_MALE=setmetatable({DEATHKNIGHT="Death Knight"}, {__index=function(t,k) return k end})
function GetSpellInfo(id) return "Spell"..id,"Rank", "icon" end
function GetLocale() return "enUS" end
function GetItemInfo() return nil end
function strtrim(s) return s:match("^%s*(.-)%s*$") end
gsub=string.gsub
AtlasLoot_Data={}; AtlasLoot_TableNames={}; AtlasLootCharDB={}
AtlasLoot={db={profile={SearchOn={All=true},PartialMatching=true}}}
DEFAULT_CHAT_FRAME={AddMessage=function() error("unexpected addon error") end}
function AtlasLoot_ShowItemsFrame(...) lastSearchShow={...} end
function AtlasLoot_CategorizeWishList(rows) return {SearchResultPage1=rows} end
''')

    def execute(path):
        lua.execute(path.read_text(encoding="utf-8-sig"))

    def snapshot(value):
        return {str(k): snapshot(v) for k, v in value.items()} if hasattr(value, "items") else value

    for relative in ("AtlasLoot/Menus/SetMenus.lua", "AtlasLoot/TableRegister/loottables.en.lua",
                     "AtlasLoot/custom_dk_tier4.lua", "AtlasLoot/custom_dk_tier5.lua"):
        execute(BASE / relative)
    execute(main_path)
    for relative in ("AtlasLoot_BurningCrusade/burningcrusade.lua", "AtlasLoot_BurningCrusade/localization.lua",
                    "AtlasLoot_BurningCrusade/custom_dk_tier4.lua", "AtlasLoot_BurningCrusade/custom_dk_tier5.lua"):
        execute(BASE / relative)
    before = snapshot(lua.globals().AtlasLoot_Data)
    execute(data_path)
    after = snapshot(lua.globals().AtlasLoot_Data)
    owned = {"T456DeathKnight"+s for s in ("Blood", "Frost", "Unholy")}
    for key, original in before.items():
        if key not in owned:
            assert after[key] == original, key
        else:
            for value in original.values():
                assert value in after[key].values(), (key, value)
    expected = {p["item"]["entry"]: p for p in plans}
    for i in range(1, 4):
        set_ = lua.globals().AtlasLoot_DKTier6[i]
        page = lua.globals().AtlasLoot_Data[set_["key"]]
        for table in (page, lua.globals().AtlasLoot_Data[set_["menuKey"]]):
            positions = [table[j][1] for j in range(1, len(table)+1)]
            assert positions == sorted(set(positions)) and min(positions) >= 1 and max(positions) <= 30
        items = {int(row[2]): row for _, row in page.items() if hasattr(row, "items") and row[2] in expected}
        assert len(items) == 8
        for identity, row in items.items():
            assert row[4] == "=q4="+expected[identity]["item"]["name"] and row[6] == "1 #e15#"
            assert any(r[2] == expected[identity]["token"] for _, r in page.items() if hasattr(r, "items"))
    execute(main_path)
    execute(data_path)
    assert snapshot(lua.globals().AtlasLoot_Data) == after
    execute(BASE / "AtlasLoot/Core/Search.lua")
    lua.globals().AtlasLoot_LoadAllModules = lambda: None
    searches = {}
    for term in ("Crimson Revenant", "Hoarfrost Reaper", "Viridian Harbinger"):
        lua.execute("AtlasLoot:Search("+q(term)+")")
        matches = {r[2] for _, r in lua.globals().AtlasLootCharDB["SearchResult"].items()
                   if hasattr(r, "items") and r[2] in expected}
        assert len(matches) == 8, (term, matches)
        searches[term] = len(matches)
    proof = dict(passed=True, lua_version="5.1", stock_and_tier45_rows_preserved=True,
        idempotent=True, uncached_search_results=searches, client_runtime_tested=False,
        inputs={str(p):sha(p) for p in (main_path, data_path)})
    folder = ROOT / "AtlasLoot"
    folder.mkdir(exist_ok=True)
    (folder / "Validation_Proof.json").write_text(json.dumps(proof, indent=2)+"\n")
    print(json.dumps(proof, indent=2))


if __name__ == "__main__":
    main()
