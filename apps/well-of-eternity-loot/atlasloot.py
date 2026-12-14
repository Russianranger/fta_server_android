"""Generate all three raid loot pages from the world database and owned WoE plan."""

from pathlib import Path
import json
import sys
from woe_loot import ROOT, REPO, common

SOURCE = Path(__file__).parent / "addon"
BASE = common.CLIENTS["chromiecraft"] / "Interface/AddOns"
q = lambda s: json.dumps(s, ensure_ascii=False)


def item_label(item):
    """Use the same equipment labels as the surrounding stock AtlasLoot pages."""
    if item["class"] == 2:
        weapon = {0: "Axe", 1: "Axe", 2: "Bow", 3: "Gun", 4: "Mace", 5: "Mace", 6: "Polearm",
                  7: "Sword", 8: "Sword", 10: "Staff", 13: "Fist Weapon", 15: "Dagger", 16: "Thrown",
                  18: "Crossbow", 19: "Wand"}[item["subclass"]]
        hand = {13: "One-Hand", 17: "Two-Hand", 21: "Main Hand", 22: "Off Hand"}.get(item["InventoryType"])
        return hand + ", " + weapon if hand and weapon not in ("Staff", "Polearm") else weapon
    slot = {1: "Head", 2: "Neck", 3: "Shoulder", 5: "Chest", 6: "Waist", 7: "Legs", 8: "Feet",
            9: "Wrist", 10: "Hands", 11: "Ring", 12: "Trinket", 14: "Shield", 16: "Back", 20: "Chest",
            23: "Held In Off-hand"}.get(item["InventoryType"], "Token")
    if item["class"] == 4 and item["InventoryType"] in (1, 3, 5, 6, 7, 8, 9, 10, 20):
        slot += ", " + {1: "Cloth", 2: "Leather", 3: "Mail", 4: "Plate"}[item["subclass"]]
    return slot


def prepare(extra_loot=(), extra_items=()):
    with common.connect() as conn, conn.cursor() as cur:
        cur.execute(
            "SELECT * FROM creature_loot_template WHERE Entry BETWEEN 68001 AND 68003 "
            "OR Entry BETWEEN 68101 AND 68103"
        )
        loot = list(cur.fetchall())
        assert not any(r["Reference"] for r in loot)
        ids = {r["Item"] for r in loot}
        cur.execute("SELECT * FROM item_template WHERE entry IN (" + ",".join(map(str, ids)) + ")")
        items = {r["entry"]: r for r in cur.fetchall()}
        cur.execute("SELECT Item FROM reference_loot_template WHERE Entry IN (36137,36138)")
        illidan_epics = {r["Item"] for r in cur.fetchall()} | {564200, 564201}
    additions = {(r["Entry"], r["Item"]): r for r in extra_loot}
    loot = [r for r in loot if (r["Entry"], r["Item"]) not in additions] + list(additions.values())
    items.update({r["entry"]: r for r in extra_items})
    common.save(ROOT / "AtlasLoot/Database.json", dict(loot=loot, items=list(items.values()),
                                                       illidan_epics=sorted(illidan_epics)))
    for r in common.load(ROOT / "Items.json"):
        items[r["item"]["entry"]] = r["item"]
    for r in common.load(ROOT / "Extra_Items.json"):
        items[r["item"]["entry"]] = r["item"]
    loot += common.load(ROOT / "Owned_SQL_Rows.json")["reference_loot_template"]
    displays = common.DBC(
        "ItemDisplayInfo", (common.SERVERS["dinklepack"] / "Data/dbc/ItemDisplayInfo.dbc").read_bytes()
    ).rows
    displays.update({r["ID"]: r for r in common.load(ROOT / "Owned_DBC_Rows.json")["ItemDisplayInfo"]})
    raids = [
        dict(
            key="WellOfEternity",
            name="Well of Eternity",
            category=2,
            info="",
            bosses=[
                (939200, "Peroth'arn", "WOEPerotharn"),
                (939201, "Queen Azshara", "WOEAzshara"),
                (939202, "Mannoroth", "WOEMannoroth"),
            ],
        ),
        dict(
            key="BattleForTheDarkPortal",
            name="Battle for the Dark Portal",
            category=2,
            info="Level 70 - 25 players",
            bosses=[
                (68001, "Wrath-Lord Drazkul", "DPWrathLordDrazkul"),
                (68002, "Infernus the Siege Breaker", "DPInfernus"),
                (68003, "Pit Commander Vorath", "DPPitCommanderVorath"),
            ],
        ),
        dict(
            key="DarkPortalVanguard",
            name="Battle for the Dark Portal",
            category=1,
            info="Level 60 - 10 players",
            bosses=[
                (68101, "Wrath-Lord Drazkul", "DP60Drazkul"),
                (68102, "Infernus the Siege Breaker", "DP60Infernus"),
                (68103, "Pit Commander Vorath", "DP60Vorath"),
            ],
        ),
    ]
    nav = [
        "-- Explicit raid sizes and levels; safe when reloaded after the original Dark Portal overlay.",
        'local AL = LibStub("AceLocale-3.0"):GetLocale("AtlasLoot")',
        "local function register(key, name, category, bosses)",
        "    AtlasLoot_DewDropDown_SubTables[key] = bosses",
        "    for _, boss in ipairs(bosses) do",
        '        AtlasLoot_TableNames[boss[2]] = { boss[1].." - "..name, "AtlasLootBurningCrusade" }',
        "    end",
        '    if key == "DarkPortalVanguard" then return end',
        '    local title = category == 1 and "Classic Instances" or "BC Instances"',
        "    local menu = assert(AtlasLoot_DewDropDown[category][AL[title]])",
        "    for _, entry in ipairs(menu) do",
        "        if entry[1] and entry[1][2] == key then entry[1][1] = name; return end",
        "    end",
        '    table.insert(menu, 2, { { name, key, "Submenu" } })',
        "end",
        'local classic = AtlasLoot_DewDropDown[1][AL["Classic Instances"]]',
        "for i = #classic, 1, -1 do",
        '    if classic[i][1] and classic[i][1][2] == "DarkPortalVanguard" then table.remove(classic, i) end',
        "end",
    ]
    pages = {}
    page_meta = {}
    for raid in raids:
        bossmenu = []
        for identity, name, key in raid["bosses"]:
            rows = sorted([r for r in loot if r["Entry"] == identity],
                          key=lambda r: (r.get("LootMode", 1), r["GroupId"], r["Item"]))
            assert rows
            page = [
                (1, 0, "INV_Misc_Book_11", "=q6=" + name, "=ec1=" + raid["info"]),
            ]
            index = 4
            hard_mode = False
            for r in rows:
                if r.get("LootMode", 1) == 2 and not hard_mode:
                    page.append((index + 1, 0, "INV_Misc_Book_11", "=q6=Hard Mode", ""))
                    index += 2
                    hard_mode = True
                i = items[r["Item"]]
                group = [x for x in rows if x["GroupId"] == r["GroupId"]]
                chance = r["Chance"]
                if not chance:
                    zeros = sum(x["Chance"] == 0 for x in group)
                    chance = (100 - sum(x["Chance"] for x in group if x["Chance"] > 0)) / zeros
                details = "=ds=" + item_label(i)
                if r["MinCount"] > 1:
                    details += " - " + str(r["MinCount"])
                page.append(
                    (
                        index,
                        i["entry"],
                        displays[i["displayid"]]["InventoryIcon[0]"],
                        "=q" + str(i["Quality"]) + "=" + i["name"],
                        details,
                        "",
                        f"{chance:.2f}%" if identity < 939200 else "",
                    )
                )
                index += 1
            assert len(rows) <= 27 and max(r[0] for r in page) <= 30
            pages[key] = page
            page_meta[key] = dict(raid=raid["key"], entry=identity, items=[r["Item"] for r in rows])
            bossmenu.append((name, key))
        nav.append("register(" + q(raid["key"]) + ", " + q(raid["name"]) + ", " + str(raid["category"]) + ", {")
        nav.extend("    { " + q(name) + ", " + q(key) + " }," for name, key in bossmenu)
        nav.append("})")
    data = ["-- Generated from live loot groups; percentages are per roll, not cumulative kill probabilities."]
    for raid in raids:
        for index, (_, _, key) in enumerate(raid["bosses"]):
            data.append("AtlasLoot_Data[" + q(key) + "] = {")
            for row in pages[key]:
                line = "    { "
                for n, value in enumerate(row):
                    token = (str(value) if isinstance(value, int) else q(value)) + ("," if n < len(row) - 1 else "")
                    if len(line) + len(token) > 114:
                        data.append(line.rstrip())
                        line = "        "
                    line += token + " "
                data.append(line + "},")
            if index:
                data.append("    Prev = " + q(raid["bosses"][index - 1][2]) + ",")
            if index < 2:
                data.append("    Next = " + q(raid["bosses"][index + 1][2]) + ",")
            data.append("}")
    data += ["-- Keep Illidan's existing rewards and navigation; each epic pool now has seven entries.",
             'local illidan = assert(AtlasLoot_Data["BTIllidanStormrage"])',
             "local epic = { " + ", ".join(f"[{i}]=true" for i in sorted(illidan_epics)) + " }",
             'for _, row in ipairs(illidan) do if epic[row[2]] then row[7]="14.29%" end end',
             "local additions = {"]
    for position, identity in ((25, 564200), (26, 564201)):
        i = items[identity]
        data.append("    { " + str(position) + ", " + str(identity) + ", " +
                    q(displays[i["displayid"]]["InventoryIcon[0]"]) + ", " + q("=q4=" + i["name"]) + ",")
        data.append('      "=ds=Two-Hand, Sword", "", "14.29%" },')
    data += ["}", "for _, addition in ipairs(additions) do", "    local present = false",
             "    for index, row in ipairs(illidan) do",
             "        if row[2] == addition[2] then illidan[index] = addition; present = true; break end", "    end",
             "    if not present then table.insert(illidan, addition) end", "end"]
    nav += Path(__file__).with_name("raid_selector.lua").read_text(encoding="utf-8").splitlines()
    for folder, lines in [("AtlasLoot", nav), ("AtlasLoot_BurningCrusade", data)]:
        p = SOURCE / folder / "custom_raid_loot.lua"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    common.save(ROOT / "AtlasLoot/Pages.json", page_meta)
    print("Generated nine boss pages for WoE and both Dark Portal raids", flush=True)


def verify():
    sys.path.insert(0, str(ROOT / "ToolDeps"))
    from lupa.lua51 import LuaRuntime

    lua = LuaRuntime(unpack_returned_tuples=True)
    lua.execute("""
local pass=setmetatable({}, {__index=function(t,k) return k end})
function LibStub() return { GetLocale=function() return pass end } end
function AtlasLoot_GetLocaleLibBabble() return pass end
function GetSpellInfo(id) return "Spell"..id,"Rank","icon" end
function GetLocale() return "enUS" end
function GetItemInfo() return nil end
LOCALIZED_CLASS_NAMES_MALE=setmetatable({}, {__index=function(t,k) return k end})
function strtrim(s) return s:match("^%s*(.-)%s*$") end
gsub=string.gsub
AtlasLoot_Data={}; AtlasLoot_TableNames={}; AtlasLootCharDB={}
AtlasLoot={db={profile={SearchOn={All=true},PartialMatching=true}}}
DEFAULT_CHAT_FRAME={AddMessage=function() error("unexpected addon error") end}
function AtlasLoot_ShowItemsFrame(id, source, boss, parent)
    AtlasLootItemsFrame.refresh = {id, source, boss, parent}
    AtlasLootItemsFrame.refreshOri = AtlasLootItemsFrame.refresh
end
function CreateFrame(kind, name, parent)
    assert(not _G[name], "duplicate frame "..name)
    local frame = { visible=false, scripts={} }
    function frame:Hide() self.visible=false end
    function frame:Show() self.visible=true end
    function frame:SetChecked(checked) self.checked=checked end
    function frame:SetPoint(...) self.point={...} end
    function frame:SetFrameLevel(...) end
    function frame:GetFrameLevel() return 1 end
    function frame:SetScript(event, fn) self.scripts[event]=fn end
    _G[name]=frame
    _G[name.."Text"]={SetText=function(self,s) self.text=s end, SetFontObject=function() end}
    return frame
end
getglobal=function(name) return _G[name] end
AtlasLootItemsFrame=CreateFrame("Frame", "AtlasLootItemsFrame")
AtlasLootItemsFrame_Heroic=CreateFrame("CheckButton", "AtlasLootItemsFrame_Heroic")
AtlasLoot10Man25ManSwitch=CreateFrame("Button", "AtlasLoot10Man25ManSwitch")
function AtlasLoot_CategorizeWishList(rows) return {SearchResultPage1=rows} end
""")

    def run(p):
        lua.execute(p.read_text(encoding="utf-8-sig"))

    def snap(value):
        return {str(k): snap(v) for k, v in value.items()} if hasattr(value, "items") else value

    for relative in (
        "AtlasLoot/TableRegister/loottables.en.lua",
        "AtlasLoot/DefaultFrame/DewDropDown.lua",
        "AtlasLoot/custom_dark_portal.lua",
        "AtlasLoot_BurningCrusade/burningcrusade.lua",
        "AtlasLoot_BurningCrusade/custom_dark_portal.lua",
    ):
        run(BASE / relative)
    before = snap(lua.globals().AtlasLoot_Data)
    metadata = common.load(ROOT / "AtlasLoot/Pages.json")
    epics = common.load(ROOT / "AtlasLoot/Database.json")["illidan_epics"]
    for folder in ("AtlasLoot", "AtlasLoot_BurningCrusade"):
        run(SOURCE / folder / "custom_raid_loot.lua")
    after = snap(lua.globals().AtlasLoot_Data)
    menu = snap(lua.globals().AtlasLoot_DewDropDown)
    for key, value in before.items():
        if key == "BTIllidanStormrage":
            for k, v in value.items():
                expected = dict(v, **{"7": "14.29%"}) if isinstance(v, dict) and v.get("2") in epics else v
                assert after[key][k] == expected
            assert {r["2"] for r in after[key].values() if isinstance(r, dict)} >= {564200, 564201}
        elif key not in metadata:
            assert after[key] == value, key
    for key, meta in metadata.items():
        rows = [v for v in after[key].values() if isinstance(v, dict)]
        assert {r["2"] for r in rows if r["2"]} == {*meta["items"]}
        positions = [r["1"] for r in rows]
        assert len(positions) == len(set(positions)) and max(positions) <= 30
        assert lua.globals().AtlasLoot_TableNames[key][2] == "AtlasLootBurningCrusade"
    for folder in ("AtlasLoot", "AtlasLoot_BurningCrusade"):
        run(SOURCE / folder / "custom_raid_loot.lua")
    assert snap(lua.globals().AtlasLoot_Data) == after and snap(lua.globals().AtlasLoot_DewDropDown) == menu
    lua.execute('''
AtlasLoot_ShowItemsFrame("DPWrathLordDrazkul", "AtlasLootBurningCrusade", "", nil)
local toggle = AtlasLootDarkPortalMode
assert(toggle.visible and toggle.checked)
assert(not AtlasLootDarkPortal10 and not AtlasLootDarkPortal25)
assert(toggle.point[1] == "TOPLEFT" and toggle.point[2] == AtlasLootItemsFrame_Heroic)
assert(toggle.point[3] == "TOPLEFT" and toggle.point[4] == 0 and toggle.point[5] == 0)
assert(AtlasLootDarkPortalModeText.text == "25 player - Level 70")
assert(not AtlasLootItemsFrame_Heroic.visible and not AtlasLoot10Man25ManSwitch.visible)
toggle.scripts.OnClick(toggle)
assert(AtlasLootItemsFrame.refresh[1] == "DP60Drazkul")
assert(not toggle.checked and AtlasLoot.db.profile.DarkPortalRaidSize == 10)
assert(AtlasLootDarkPortalModeText.text == "10 player - Level 60")
AtlasLoot_ShowItemsFrame("DPInfernus", "AtlasLootBurningCrusade", "", nil)
assert(AtlasLootItemsFrame.refresh[1] == "DP60Infernus")
toggle.scripts.OnClick(toggle)
assert(AtlasLootItemsFrame.refresh[1] == "DPInfernus")
assert(toggle.checked and AtlasLoot.db.profile.DarkPortalRaidSize == 25)
assert(AtlasLootDarkPortalModeText.text == "25 player - Level 70")
AtlasLoot_ShowItemsFrame("DP60Vorath", "AtlasLootBurningCrusade", "", nil)
assert(AtlasLootItemsFrame.refresh[1] == "DPPitCommanderVorath")
AtlasLoot_ShowItemsFrame("WOEPerotharn", "AtlasLootBurningCrusade", "", nil)
assert(not toggle.visible)
AtlasLoot_ShowItemsFrame("BTIllidanStormrage", "AtlasLootBurningCrusade", "", nil)
assert(not toggle.visible)
local count = 0
for category=1,2 do
    for _,menu in pairs(AtlasLoot_DewDropDown[category]) do
        if type(menu)=="table" then
            for _,entry in ipairs(menu) do
                local e=entry[1]
                if e and e[2]=="BattleForTheDarkPortal" then
                    count=count+1; assert(e[1]=="Battle for the Dark Portal")
                end
                assert(not e or e[2]~="DarkPortalVanguard")
            end
        end
    end
end
assert(count==1)
''')
    for key in list(metadata) + ["BTIllidanStormrage"]:
        for row in after[key].values():
            if isinstance(row, dict) and isinstance(row.get("5"), str):
                assert not any(word in row["5"] for word in ("Item level", "Group ", "IP:", "guaranteed"))
    run(BASE / "AtlasLoot/Core/Search.lua")
    lua.globals().AtlasLoot_LoadAllModules = lambda: None
    for term, expected in [("Last Highborne", 8), ("Worldscar Cleaver", 1), ("Riftbinder", 8)]:
        lua.execute("AtlasLoot:Search(" + q(term) + ")")
        matches = {r[2] for _, r in lua.globals().AtlasLootCharDB["SearchResult"].items() if hasattr(r, "items")}
        assert len(matches) >= expected, (term, matches)
    common.save(
        ROOT / "Verification/AtlasLoot.json",
        dict(
            passed=True,
            lua="5.1",
            pages=9,
            all_loot_ids_present=True,
            stock_rows_preserved=True,
            idempotent=True,
            uncached_search=True,
            raid_selector=True,
            single_checkbox=True,
            native_heroic_anchor=True,
            stock_equipment_labels=True,
        ),
    )
    print("AtlasLoot Lua 5.1 navigation, loot completeness, reload and uncached search passed", flush=True)


if __name__ == "__main__":
    prepare()
    verify()
