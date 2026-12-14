"""Explicit seasonal reward budgets, measured against MC, Karazhan and Naxxramas gear.

Existing items and their owners are preserved. Only new bracket variants are authored.
Stat IDs are the server's ItemModType values; attack power and spell power are not
scaled as primary stats. Weapon DPS, sockets, armor and use effects have separate budgets.
"""

NEW_ITEMS = [
    dict(entry=812600, donor=38287, level=60, ilvl=66, stats=[(38, 28)], spells={2: 978600}),
    dict(entry=812601, donor=38288, level=60, ilvl=66, stats=[(45, 12)], spells={2: 978601}),
    dict(entry=812602, donor=38290, level=60, ilvl=66, stats=[(45, 18)], spells={2: 978602}),
    dict(entry=812603, donor=38289, level=60, ilvl=66, stats=[(48, 35)], spells={3: 978603}),
    dict(entry=812604, donor=37127, level=60, ilvl=66, stats=[(7, 22)]),
    dict(entry=812605, donor=37128, level=60, ilvl=66, stats=[(7, 22)]),
    dict(entry=812606, donor=37597, level=60, ilvl=66, stats=[(3, 10), (7, 10), (38, 16)], dps=48.3),
    dict(entry=812607, donor=48663, level=60, ilvl=66, stats=[(3, 6), (7, 10), (38, 12)], dps=50.4),
    dict(entry=812608, donor=33808, level=60, ilvl=66, stats=[(4, 20), (7, 24), (32, 14)], armor=608),
    dict(entry=812609, donor=38175, level=60, ilvl=66, stats=[(3, 7), (7, 10), (38, 14)], dps=47.5),
    dict(entry=812610, donor=48663, level=70, ilvl=115,
         stats=[(3, 14), (7, 15), (32, 13), (38, 24)], dps=87.5),
    dict(entry=812611, donor=48663, level=80, ilvl=200,
         stats=[(3, 29), (7, 57), (38, 80), (44, 22)], dps=143.5),
    dict(entry=812612, donor=49116, level=80, ilvl=200, stats=[(7, 111)]),
    dict(entry=812613, donor=49118, level=80, ilvl=200, stats=[(7, 111)]),
    dict(entry=812614, donor=54801, level=80, ilvl=200,
         stats=[(4, 31), (7, 66), (12, 42), (13, 25)], armor=145),
    dict(entry=812615, donor=54802, level=80, ilvl=200,
         stats=[(3, 29), (7, 54), (38, 100), (32, 38), (36, 24)], armor=150),
    dict(entry=812616, donor=54803, level=80, ilvl=200,
         stats=[(4, 40), (7, 54), (32, 38), (37, 24)], armor=150),
    dict(entry=812617, donor=54804, level=80, ilvl=200,
         stats=[(7, 42), (5, 36), (32, 38), (36, 25), (45, 58)], armor=150),
    dict(entry=812618, donor=54805, level=80, ilvl=200,
         stats=[(7, 36), (5, 38), (6, 36), (36, 28), (45, 60)], armor=150),
    dict(entry=812619, donor=54806, level=80, ilvl=200,
         stats=[(7, 90), (5, 90), (32, 80), (36, 59), (45, 408)], dps=120.2),
]

# Clone native auras rather than changing their shared TBC versions. Actual amount
# is base points + one; the unused Drunkard effect remains byte-for-byte unchanged.
NEW_SPELLS = [
    dict(entry=978600, donor=51955, points={0: 119, 1: 119}),
    dict(entry=978601, donor=51954, points={0: 79, 1: 79}),
    dict(entry=978602, donor=51953, points={0: 89, 1: 89}),
    dict(entry=978603, donor=51952, points={0: 74}),
]

# One ordinary reward per kill/chest. Extra weapons/headgear use separate rolls.
REWARDS = {
    'coren': {
        60: dict(regular=[812600, 812601, 812602, 812603, 812604, 812605], rare=[812606, 812607]),
        70: dict(regular=[38287, 38288, 38290, 38289, 37127, 37128], rare=[37597, 812610]),
        80: dict(regular=[49074, 49076, 49078, 49080, 812612, 812613], rare=[49120, 812611]),
    },
    'horseman': {
        60: dict(regular=[314046, 314047, 314048], rare=[812608, 812609]),
        70: dict(regular=[34073, 34074, 34075], rare=[33808, 38175]),
        80: dict(regular=[49123, 49124, 49121], rare=[49126, 49128]),
    },
    'ahune': {
        70: dict(regular=[35496, 35495, 322098, 35497, 35494], rare=[35514]),
        80: dict(regular=[812614, 812615, 812616, 812617, 812618], rare=[812619]),
    },
}

LOOT_MODES = {60: 4, 70: 2, 80: 1}
