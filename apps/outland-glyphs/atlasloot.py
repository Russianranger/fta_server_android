"""Audit the actual Outland quartermasters and author a narrow AtlasLoot 5.1 overlay."""
from pathlib import Path
import json
import sys

from catalog import GLYPHS, REPO, ROOT, VENDORS

sys.path.insert(0, str(REPO / 'apps/glyph-mage-repairs'))
from glyph_common import load, query, save
from native_io import DBC

sys.path.insert(0, r'G:\WoW Stuff\Tools-master\Codex Research\Runtime Dependencies\Python312')
from lupa.lua51 import LuaRuntime

BASE = Path(r'G:\WoW Stuff\ChromieCraft_3.3.5a\Interface\AddOns')
SOURCE = Path(__file__).parent / 'addon'
FACTIONS = {
    946: ('Honor Hold', 'HonorHold1'), 947: ('Thrallmar', 'Thrallmar1'),
    942: ('Cenarion Expedition', 'CExpedition1'), 935: ("The Sha'tar", 'Shatar1'),
    1011: ('Lower City', 'LowerCity1'), 989: ('Keepers of Time', 'KeepersofTime1'),
    933: ('The Consortium', 'Consortium1'), 932: ('The Aldor', 'Aldor1'),
    934: ('The Scryers', 'Scryer1'), 1077: ('Shattered Sun Offensive', 'SunOffensive1'),
}
CLASSES = {1: 'Warrior', 2: 'Paladin', 3: 'Hunter', 4: 'Rogue', 5: 'Priest', 6: 'Death Knight',
           7: 'Shaman', 8: 'Mage', 9: 'Warlock', 11: 'Druid'}
RANKS = ['Hated', 'Hostile', 'Unfriendly', 'Neutral', 'Friendly', 'Honored', 'Revered', 'Exalted']
Q = lambda value: json.dumps(value, ensure_ascii=False)


def execute(lua, path):
    lua.execute(path.read_text(encoding='utf-8-sig'))


def snapshot(value):
    return {str(k): snapshot(v) for k, v in value.items()} if hasattr(value, 'items') else value


def runtime():
    lua = LuaRuntime(unpack_returned_tuples=True)
    lua.execute('''
local pass = setmetatable({}, {__index = function(t, k) return k end})
function LibStub() return { GetLocale = function() return pass end } end
function AtlasLoot_GetLocaleLibBabble() return pass end
LOCALIZED_CLASS_NAMES_MALE = pass
function GetSpellInfo(id) return "Spell"..id, "Rank", "icon" end
function GetLocale() return "enUS" end
function GetItemInfo() return nil end
function strtrim(s) return s:match("^%s*(.-)%s*$") end
gsub = string.gsub
AtlasLoot_Data = {}; AtlasLoot_TableNames = {}; AtlasLootCharDB = {}
AtlasLoot_DewDropDown_SubTables = {}
AtlasLoot_DewDropDown = {{["Classic Instances"] = {}}, {["BC Instances"] = {}}}
AtlasLoot = {db = {profile = {SearchOn = {All = true}, PartialMatching = true}}}
DEFAULT_CHAT_FRAME = {AddMessage = function() error("unexpected addon error") end}
function AtlasLoot_ShowItemsFrame(...) lastSearchShow = {...} end
function AtlasLoot_CategorizeWishList(rows) return {SearchResultPage1 = rows} end
''')
    for relative in ('AtlasLoot/Menus/RepMenus.lua', 'AtlasLoot/Menus/CraftingMenus.lua',
                     'AtlasLoot/Menus/SetMenus.lua', 'AtlasLoot/TableRegister/loottables.en.lua'):
        execute(lua, BASE / relative)
    # The current custom overlays are part of the baseline, not disposable stock data.
    for addon in ('AtlasLoot', 'AtlasLoot_BurningCrusade'):
        toc = BASE / addon / (addon + '.toc')
        for line in toc.read_text(encoding='utf-8-sig').splitlines():
            line = line.strip()
            if line.endswith('.lua') and line != 'custom_outland_glyphs.lua':
                execute(lua, BASE / addon / line)
    return lua


def chain(lua, first):
    keys, items = [], set()
    while first:
        assert first not in keys, ('Existing reputation page cycle', first)
        keys.append(first)
        page = lua.globals().AtlasLoot_Data[first]
        assert page is not None, first
        items.update(int(page[i][2]) for i in range(1, len(page) + 1)
                     if isinstance(page[i][2], (int, float)) and page[i][2] > 0)
        first = page['Next']
    return keys, items


def inventory():
    identities = ','.join(str(v) for members in VENDORS.values() for v, _ in members)
    rows = query('SELECT v.entry vendor,c.name vendor_name,v.item,v.maxcount,v.incrtime,v.ExtendedCost,'
                 'i.name,i.Quality,i.BuyPrice,i.BuyCount,i.RequiredSkill,i.RequiredSkillRank,'
                 'i.RequiredReputationFaction,i.RequiredReputationRank,i.class,i.subclass,i.displayid '
                 'FROM npc_vendor v JOIN creature_template c ON c.entry=v.entry '
                 'JOIN item_template i ON i.entry=v.item WHERE v.entry IN (' + identities + ')')
    ranks = {g['recipe']: 6 if g['major'] else 5 for g in GLYPHS}
    for row in rows:
        if int(row['item']) in ranks:
            row['glyph_rank'] = ranks[int(row['item'])]
    conditions = query('SELECT * FROM conditions WHERE SourceTypeOrReferenceId=23 AND SourceGroup IN ('
                       + identities + ')')
    items = {int(i['entry']): i for i in load(ROOT / 'Payload/Items.json')}
    names = {int(r['vendor']): r['vendor_name'] for r in rows}
    for glyph in GLYPHS:
        for vendor, faction in glyph['vendors']:
            row = dict(vendor=vendor, vendor_name=names[vendor], item=glyph['recipe'], maxcount=0,
                       incrtime=0, ExtendedCost=0)
            row.update({key: items[glyph['recipe']][key] for key in
                        ('name', 'Quality', 'BuyPrice', 'BuyCount', 'RequiredSkill', 'RequiredSkillRank',
                         'RequiredReputationFaction', 'RequiredReputationRank', 'class', 'subclass', 'displayid')})
            row['glyph_rank'] = 6 if glyph['major'] else 5
            rows.append(row)
    save(ROOT / 'AtlasLoot/Vendor_Inventory.json', dict(rows=rows, conditions=conditions))
    return rows, conditions


def row_lua(row):
    tokens = [str(v) if isinstance(v, (int, float)) else Q(v) for v in row]
    lines, line = [], '{ '
    for n, token in enumerate(tokens):
        token += ', ' if n + 1 < len(tokens) else ' }'
        if len(line) + len(token) > 112:
            lines.append(line.rstrip())
            line = '        '
        line += token
    return '\n'.join(lines + [line])


def money(copper):
    gold, remainder = divmod(int(copper), 10000)
    silver, copper = divmod(remainder, 100)
    return ' '.join(str(amount) + ' #' + unit + '#' for amount, unit in
                    ((gold, 'gold'), (silver, 'silver'), (copper, 'copper')) if amount)


def write(path, lines):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text('\n'.join(lines) + '\n', encoding='utf-8', newline='\n')


def main():
    lua = runtime()
    before = snapshot(lua.globals().AtlasLoot_Data)
    vendors, conditions = inventory()
    dbc = Path(r'F:\Desktop\Dinklepack\Data\dbc')
    displays = DBC('ItemDisplayInfo', (dbc / 'ItemDisplayInfo.dbc').read_bytes()).rows
    extended = DBC('ItemExtendedCost', (dbc / 'ItemExtendedCost.dbc').read_bytes()).rows
    cost_ids = {extended[int(v['ExtendedCost'])][f'ItemID[{i}]'] for v in vendors
                if int(v['ExtendedCost']) for i in range(5)} - {0}
    currency = {int(r['entry']): r['name'] for r in query('SELECT entry,name FROM item_template WHERE entry IN ('
                                                        + ','.join(map(str, cost_ids)) + ')')}
    pages, registrations, missing, original_chains = {}, {}, {}, {}
    append_links = []

    def page(key, title, rows, back, prev=None, next_=None):
        assert key not in before and key not in pages, key
        rows.sort(key=lambda row: row[0])
        pages[key] = dict(rows=rows, Back=back, Prev=prev, Next=next_)
        registrations[key] = title

    vendor_menu = []
    for number, (faction, (name, first)) in enumerate(FACTIONS.items()):
        keys, present = chain(lua, first)
        original_chains[faction] = keys
        sellers = {v for members in VENDORS.values() for v, f in members if f == faction}
        seller_names = sorted({v['vendor_name'] for v in vendors if int(v['vendor']) in sellers})
        stock = {}
        for item in vendors:
            if int(item['vendor']) in sellers:
                stock.setdefault(int(item['item']), item)
        absent = [item for identity, item in stock.items() if identity not in present]
        absent.sort(key=lambda i: (int(i.get('glyph_rank', i['RequiredReputationRank'])), i['name']))
        missing[faction] = [int(item['item']) for item in absent]
        page_keys = ['OutlandVendor' + str(faction) + '_' + str(n + 1)
                     for n in range((len(absent) + 25) // 26)]
        if not page_keys:
            continue
        append_links.append((keys[-1], page_keys[0]))
        vendor_menu.append([number + 2, page_keys[0], 'INV_Misc_Book_11', '=ds=' + name,
                            '=q5=Additional Quartermaster Rewards'])
        for n, key in enumerate(page_keys):
            rows = [[1, 0, 'INV_Misc_Book_11', '=q6=' + name, '=ec1=Additional Rewards'],
                    [16, 0, 'INV_Misc_Note_01', '=q6=Quartermasters', '=ec1=' + ' / '.join(seller_names)]]
            for j, item in enumerate(absent[n * 26:(n + 1) * 26]):
                position = j + 2 if j < 13 else j + 4
                rank = int(item.get('glyph_rank', item['RequiredReputationRank']))
                for condition in conditions:
                    if (int(condition['SourceGroup']) == int(item['vendor']) and
                        int(condition['SourceEntry']) == int(item['item']) and
                        int(condition['ConditionTypeOrReference']) == 5 and
                        int(condition['ConditionValue1']) == faction):
                        mask = int(condition['ConditionValue2'])
                        rank = min(r for r in range(8) if mask & (1 << r))
                detail = RANKS[rank] if rank >= 3 else 'Quartermaster'
                if int(item['RequiredSkill']):
                    detail += ' - Skill ' + str(item['RequiredSkillRank'])
                cost = money(item['BuyPrice'])
                if int(item['ExtendedCost']):
                    value = extended[int(item['ExtendedCost'])]
                    parts = [str(value[f'ItemCount[{i}]']) + ' ' + currency[value[f'ItemID[{i}]']]
                             for i in range(5) if value[f'ItemID[{i}]']]
                    for field, label in (('HonorPoints', 'Honor'), ('ArenaPoints', 'Arena Points')):
                        if value[field]:
                            parts.append(str(value[field]) + ' ' + label)
                    cost = ', '.join(parts)
                if int(item['item']) >= 985400:
                    detail = RANKS[rank] + ' - Inscription (' + str(item['RequiredSkillRank']) + ')'
                icon = displays[int(item['displayid'])]['InventoryIcon[0]']
                rows.append([position, int(item['item']), icon,
                             '=q' + str(item['Quality']) + '=' + item['name'], '=ds=' + detail, cost])
            page(key, name + ' - Additional Rewards', rows, first,
                 page_keys[n - 1] if n else keys[-1], page_keys[n + 1] if n + 1 < len(page_keys) else None)
    page('OutlandVendorMenu', 'Outland Quartermasters - Additional Rewards', vendor_menu,
         'REPMENU_BURNINGCRUSADE')
    page('OutlandGlyphMenu', 'Outland Reputation Glyphs', [
        [2, 'OutlandMajorGlyphs1', 'INV_Inscription_Tradeskill01', '=ds=Major Glyphs',
         '=q5=Revered - Inscription (325)'],
        [3, 'OutlandMinorGlyphs1', 'INV_Inscription_Tradeskill01', '=ds=Minor Glyphs',
         '=q5=Honored - Inscription (300)'],
        [5, 'OutlandGlyphMaterials', 'INV_Inscription_Ink_Ethereal', '=ds=Materials', '=q5=Outland Herbs'],
        [17, 'OutlandVendorMenu', 'INV_Misc_Book_11', '=ds=Reputation Quartermasters',
         '=q5=Recipes and Other Additional Rewards'],
    ], 'INSCRIPTIONMENU')
    glyph_pages = {}
    for major in (True, False):
        glyphs = [g for g in GLYPHS if g['major'] == major]
        keys = ['Outland' + ('Major' if major else 'Minor') + 'Glyphs' + str(n + 1)
                for n in range((len(glyphs) + 13) // 14)]
        for n, key in enumerate(keys):
            rows = [[1, 0, 'INV_Inscription_Tradeskill01', '=q6=Glyphs', '=ec1=Crafted with Outland Materials'],
                    [16, 0, 'INV_Misc_Note_01', '=q6=Recipes', '=ec1=Revered' if major else '=ec1=Honored']]
            for j, glyph in enumerate(glyphs[n * 14:(n + 1) * 14]):
                glyph_pages[glyph['item']] = key
                faction_names = ' / '.join(FACTIONS[f][0] for _, f in glyph['vendors'])
                detail = CLASSES[glyph['character_class']] + ' - ' + ('Major' if major else 'Minor')
                rows.append([j + 2, glyph['item'], 'INV_Inscription_Tradeskill01',
                             '=q1=' + glyph['name'], '=ds=' + detail, 'Inscription (' + str(glyph['skill']) + ')'])
                rows.append([j + 17, glyph['recipe'], 'INV_Misc_Note_01',
                             ('=q3=' if major else '=q2=') + 'Technique: ' + glyph['name'],
                             '=ds=' + faction_names, ('30' if major else '15') + ' #gold#'])
            page(key, 'Outland ' + ('Major' if major else 'Minor') + ' Glyphs', rows, 'OutlandGlyphMenu',
                 keys[n - 1] if n else None, keys[n + 1] if n + 1 < len(keys) else None)
    page('OutlandGlyphMaterials', 'Outland Glyph Materials', [
        [1, 0, 'INV_Inscription_Tradeskill01', '=q6=Major Glyphs', '=ec1=Inscription (325)'],
        [2, 43124, '', '=q1=Ethereal Ink', '=ds=3 per Major Glyph - 2 Nether Pigment per Ink'],
        [3, 43125, '', '=q2=Darkflame Ink', '=ds=1 per Major Glyph - 1 Ebon Pigment per Ink'],
        [4, 39501, '', '=q1=Heavy Parchment', '=ds=1 per Glyph - Inscription Suppliers'],
        [7, 39342, '', '=q1=Nether Pigment', '=ds=Milled from Outland Herbs'],
        [8, 43108, '', '=q2=Ebon Pigment', '=ds=Uncommon Milling Result from Outland Herbs'],
        [16, 0, 'INV_Inscription_Tradeskill01', '=q6=Minor Glyphs', '=ec1=Inscription (300)'],
        [17, 43124, '', '=q1=Ethereal Ink', '=ds=2 per Minor Glyph'],
        [18, 39501, '', '=q1=Heavy Parchment', '=ds=1 per Minor Glyph'],
        [21, 0, 'INV_Misc_Book_11', '=q6=Ink Recipes', '=ec1=Inscription Trainers'],
        [22, 0, 'INV_Inscription_Ink_Ethereal', '=ds=Ethereal Ink', '=q5=Inscription (290)'],
        [23, 0, 'INV_Inscription_Ink_Darkflame', '=ds=Darkflame Ink', '=q5=Inscription (325)'],
    ], 'OutlandGlyphMenu')

    main_lines = ['-- Additional Outland quartermaster rewards and Inscription glyphs.',
                  'local pages = {']
    main_lines += ['    { ' + Q(key) + ', ' + Q(title) + ' },' for key, title in registrations.items()]
    main_lines += ['}', 'for _, page in ipairs(pages) do',
                  '    AtlasLoot_TableNames[page[1]] = { page[2], "AtlasLootBurningCrusade" }', 'end',
                  'local function link(key, row)', '    local data = assert(AtlasLoot_Data[key], key)',
                  '    for i = #data, 1, -1 do',
                  '        if data[i].outlandGlyphs then table.remove(data, i) end', '    end',
                  '    for _, old in ipairs(data) do assert(old[1] ~= row[1], "Menu slot in use") end',
                  '    row.outlandGlyphs = true', '    table.insert(data, row)',
                  '    table.sort(data, function(a, b) return a[1] < b[1] end)', 'end',
                  'link("INSCRIPTIONMENU", { 16, "OutlandGlyphMenu", "INV_Inscription_Tradeskill01",',
                  '    "=ds=Outland Reputation Glyphs", "=q5=Recipes and Materials" })',
                  'link("REPMENU_BURNINGCRUSADE", { 28, "OutlandVendorMenu", "INV_Misc_Book_11",',
                  '    "=ds=Additional Quartermaster Rewards", "=q5=Includes Inscription Glyphs" })']
    main_path = SOURCE / 'AtlasLoot/custom_outland_glyphs.lua'
    write(main_path, main_lines)
    data_lines = ['-- Append pages; preserve the stock and existing custom reputation rewards.']
    for key, data in pages.items():
        data_lines += ['AtlasLoot_Data[' + Q(key) + '] = {']
        data_lines += ['    ' + row_lua(row) + ',' for row in data['rows']]
        for field in ('Back', 'Prev', 'Next'):
            if data[field]:
                data_lines.append('    ' + field + ' = ' + Q(data[field]) + ',')
        data_lines.append('}')
    data_lines += ['local links = {']
    data_lines += ['    { ' + Q(a) + ', ' + Q(b) + ' },' for a, b in append_links]
    data_lines += ['}', 'for _, link in ipairs(links) do',
                  '    local page = assert(AtlasLoot_Data[link[1]], link[1])',
                  '    assert(not page.Next or page.Next == link[2], "Reputation continuation changed")',
                  '    page.Next = link[2]', 'end']
    data_path = SOURCE / 'AtlasLoot_BurningCrusade/custom_outland_glyphs.lua'
    write(data_path, data_lines)
    execute(lua, main_path)
    execute(lua, data_path)
    after = snapshot(lua.globals().AtlasLoot_Data)
    for key, old in before.items():
        new = after[key]
        if any(key == previous for previous, _ in append_links):
            assert {k: v for k, v in new.items() if k != 'Next'} == old, key
        elif key in ('INSCRIPTIONMENU', 'REPMENU_BURNINGCRUSADE'):
            assert all(value in new.values() for value in old.values()), key
        else:
            assert old == new, key
    for key in pages:
        p = lua.globals().AtlasLoot_Data[key]
        positions = [p[i][1] for i in range(1, len(p) + 1)]
        assert positions == sorted(set(positions)) and all(1 <= n <= 30 for n in positions), key
    for faction, (_, first) in FACTIONS.items():
        keys, present = chain(lua, first)
        sellers = {v for members in VENDORS.values() for v, f in members if f == faction}
        expected = {int(v['item']) for v in vendors if int(v['vendor']) in sellers}
        assert expected <= present, (faction, expected - present)
    execute(lua, main_path)
    execute(lua, data_path)
    assert snapshot(lua.globals().AtlasLoot_Data) == after, 'Overlay is not idempotent'
    execute(lua, BASE / 'AtlasLoot/Core/Search.lua')
    lua.globals().AtlasLoot_LoadAllModules = lambda: None
    for glyph in GLYPHS:
        lua.execute('AtlasLoot:Search(' + Q(glyph['name']) + ')')
        matches = {int(row[2]) for _, row in lua.globals().AtlasLootCharDB['SearchResult'].items()
                   if hasattr(row, 'items') and isinstance(row[2], (int, float))}
        assert {glyph['item'], glyph['recipe']} <= matches, glyph['name']
    report = dict(passed=True, lua_version='5.1', vendor_count=11, faction_count=10,
                  existing_rewards_added=sum(sum(not 985400 <= i <= 985427 for i in ids)
                                             for ids in missing.values()),
                  new_recipe_listings_added=sum(sum(985400 <= i <= 985427 for i in ids)
                                                for ids in missing.values()),
                  missing_by_faction=missing, original_chains=original_chains,
                  complete_vendor_coverage=True, original_rows_preserved=True, idempotent=True,
                  uncached_glyph_and_recipe_searches=28, client_render_checked=False)
    save(ROOT / 'Reports/AtlasLoot_Verification.json', report)
    save(ROOT / 'AtlasLoot/Page_Plan.json', dict(pages=pages, registrations=registrations))
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
