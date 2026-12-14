"""Focused regression checks; use Lupa's Lua 5.1 runtime for addon policy."""
from pathlib import Path
import re
import struct
from patch_skill_dbcs import patch
from lupa.lua51 import LuaRuntime

ROOT = Path(__file__).resolve().parents[2]
source = (ROOT / 'client-addons/AshenBotUpgrade/AshenBotUpgrade.lua').read_text()
lua = LuaRuntime(unpack_returned_tuples=True)
assert lua.eval('function(s) return loadstring(s) ~= nil end')(source), 'Addon syntax invalid'
parts = []
for name in ('ARMOR_SLOT', 'CLASS_ARMOR', 'ARMOR_ALLOW', 'ARMOR_RANK', 'EQUIPMENT_CLASS_ID'):
    parts.append(re.search(r'local '+name+r' = \{.*?\}(?=\r?\n)', source, re.S).group())
for name in ('IsArmorSubtypeUsable', 'GetArmorPreferencePenalty', 'GetBotEquipmentClassId'):
    parts.append(re.search(r'local function '+name+r'\(.*?\nend', source, re.S).group())
# Preference uses the equipment class helper as a lexical local.
parts[-1], parts[-2] = parts[-2], parts[-1]
lua.execute('\n'.join(parts) + '\ncheckArmor=IsArmorSubtypeUsable; penalty=GetArmorPreferencePenalty')
checks = 0
for level in (1, 39, 40, 80):
    shaman = lua.table_from({'classId': 7, 'level': level})
    for slot in ('HEAD', 'SHOULDER', 'CHEST', 'WAIST', 'LEGS', 'FEET', 'WRIST', 'HANDS'):
        assert not lua.globals().checkArmor(shaman, slot, 'Armor', 'Plate', 7)
        assert lua.globals().checkArmor(shaman, slot, 'Armor', 'Mail', 4) == (level >= 40)
        assert lua.globals().checkArmor(shaman, slot, 'Armor', 'Leather', 4)
        checks += 3
    assert lua.globals().checkArmor(shaman, 'OFFHAND', 'Armor', 'Shields', 4)
    assert lua.globals().penalty(shaman, lua.table_from({'itemType':'Armor','itemSubType':'Mail'}), 'CHEST') == 0
    checks += 2
for class_id in (1, 2, 6):
    assert lua.globals().checkArmor(lua.table_from({'classId':class_id,'level':80}), 'CHEST', 'Armor', 'Plate', 4)
    checks += 1
for name, fields, mask_col in (('SkillRaceClassInfo.dbc',8,3),('SkillLineAbility.dbc',14,4)):
    rows=[]
    for index, mask in enumerate((64, 0, 99, 35)):
        row=[0]*fields
        row[0],row[1],row[mask_col]=index+1,293,mask
        if fields==14: row[2]=750
        rows.append(row)
    mail=[0]*fields; mail[0]=100; mail[1]=413; mail[mask_col]=68; rows.append(mail)
    data=struct.pack('<4s4I',b'WDBC',len(rows),fields,fields*4,1)+b''.join(struct.pack(f'<{fields}I',*r) for r in rows)+b'\0'
    output=patch(data,name)
    assert patch(output,name)==output
    masks=[struct.unpack_from('<I',output,20+i*fields*4+mask_col*4)[0] for i in range(4)]
    assert masks==[1471,35,35,68]
    assert output[-fields*4-1:]==data[-fields*4-1:]
    for invalid in (b'', data[:-1], b'BAD!'+data[4:]):
        try: patch(invalid,name)
        except ValueError: pass
        else: raise AssertionError('Invalid DBC accepted')
print(f'Passed {checks} Lua policy assertions, full addon syntax and DBC wildcard/idempotency/preservation checks.')
