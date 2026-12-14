"""Sixty mundane scenery, equipment and figurine discoveries for levels 1-20."""
from support import FIRST, FIRST_SPELL


def stock(item, count=1, chance=100, maximum=None):
    return dict(item=item, low=count, high=count if maximum is None else maximum, chance=chance)


def gear(name, donor, level, stats, **values):
    return dict(name=name, donor=donor, level=level, stats=stats, **values)


def use(name, description, effect, amount, duration=0, aura=0, misc=0):
    return dict(name=name, description=description, effect=effect, amount=amount,
                duration=duration, aura=aura, misc=misc)


def catalogue():
    rows = []

    def scenery(name, model, level, extent, zone, location, supplies):
        rows.append(dict(name=name, asset=("native", model), level=level, extent=extent,
                         kind="Scenery find", zone=zone, location=location, supplies=supplies, reward=None))

    scenery("Loose Fence Rail", "ElwynnFenceTop.m2", 1, 1.6, "Elwynn Forest",
            "Beside a farm fence, with one end resting against its neighboring post.",
            [stock(2589, 1, maximum=2), stock(4536, chance=35), stock(118, chance=15)])
    scenery("Weathered Fence Post", "ElwynnWoodPost01.m2", 3, 1.0, "Elwynn Forest",
            "At a neglected field boundary or a gap beside a roadside fence.",
            [stock(2449), stock(2589, chance=45), stock(996005, chance=15)])
    scenery("Low Stone Fence", "ElwynnStoneFence.m2", 4, 1.8, "Dun Morogh / Elwynn Forest",
            "At the end of a small stone boundary wall, away from a traveled path.",
            [stock(2835, 1, maximum=2), stock(2770, chance=35), stock(774, chance=5)])
    scenery("Weathered Signboard", "WoodSignPointerWorn01.m2", 8, 1.4, "Elwynn Forest / Westfall",
            "Beside an old side road or a field entrance, with the sign facing the trail.",
            [stock(2589, 2, maximum=3), stock(785, chance=35), stock(2455, chance=15)])
    scenery("Cactus with Ripe Fruit", "CactusApple01.m2", 1, 0.75, "Durotar",
            "Among the cactus patches outside the Valley of Trials.",
            [stock(4536, 1, maximum=2), stock(765, chance=35), stock(118, chance=10)])
    scenery("Prickly Cactus", "TanarisCactus02.m2", 4, 1.1, "Durotar",
            "On a dry bank near Sen'jin Village or at the edge of a cactus patch.",
            [stock(2449, 1, maximum=2), stock(996004, chance=25), stock(2934, chance=25)])
    scenery("Fallen Tree Log", "KalidarTreelog01.m2", 2, 1.5, "Teldrassil",
            "Just off a woodland path, with its broken end accessible to a passing traveler.",
            [stock(765), stock(2447, chance=45), stock(996000, chance=25)])
    scenery("Old Tree Stump", "ElwynnTreeStump02.m2", 6, 1.1, "Elwynn Forest / Teldrassil",
            "In a quiet clearing near a logging camp or an overgrown orchard.",
            [stock(2589, 1, maximum=3), stock(2318, chance=35), stock(818, chance=5)])
    scenery("River Stone", "ElwynnCliffRock01.m2", 3, 0.7, "Elwynn Forest",
            "At a shallow river bend, with its upper surface above the water.",
            [stock(2835), stock(774, chance=8), stock(159, chance=40)])
    scenery("Small Copper Outcrop", "copper_Miningnode_01.m2", 5, 0.9, "Durotar / Dun Morogh",
            "On a rocky shelf near a small mine, separated from ordinary mining nodes.",
            [stock(2770, 1, maximum=2), stock(2835, chance=60), stock(1210, chance=4)])
    scenery("Abandoned Nest", "KalidarNest01.m2", 4, 0.65, "Teldrassil",
            "On a low ledge or a fallen trunk where a player can reach it without flying.",
            [stock(6889, 1, maximum=2), stock(2934, chance=35), stock(996002, chance=20)])
    scenery("Animal Bones", "BlastedLandsBonePile02.m2", 6, 0.8, "Mulgore / Durotar",
            "Beside a hunting trail or a predator's den, clear of any quest remains.",
            [stock(2318, 1, maximum=2), stock(2672, chance=40), stock(858, chance=10)])
    scenery("Sandstone Rubble", "BadlandsRock03.m2", 7, 1.0, "Durotar",
            "At the base of a sandstone ridge or beside an abandoned shallow dig.",
            [stock(2835, 2, maximum=3), stock(2770, chance=35), stock(818, chance=6)])
    scenery("Discarded Iron Gear", "BallistaWheel01.m2", 11, 0.85, "Westfall",
            "Beside a broken cart on a farm road, partly covered by dry grass.",
            [stock(2840, 1, maximum=2), stock(4357, chance=40), stock(2592, chance=30)])
    scenery("Rusted Lantern", "GeneralLantern01.m2", 12, 0.45, "Westfall / Silverpine Forest",
            "At an abandoned camp or on a low stone outside a deserted house.",
            [stock(4357, 1, maximum=2), stock(2840, chance=40), stock(929, chance=10)])
    scenery("Discarded Bucket", "bucket.m2", 7, 0.55, "Elwynn Forest / Dun Morogh",
            "Beside an unused well or behind a cottage, with its opening visible.",
            [stock(159, 1, maximum=2), stock(996001, chance=30), stock(2840, chance=25)])
    scenery("Weathered Gravestone", "TombStone05.m2", 8, 0.8, "Tirisfal Glades",
            "On the edge of a small burial plot, away from marked quest graves.",
            [stock(2589, 1, maximum=2), stock(2449, chance=40), stock(996007, chance=15)])
    scenery("Broken Fence Panel", "DuskWoodFenceBrokenSegment.m2", 13, 1.8, "Westfall / Silverpine Forest",
            "In a damaged farm fence, with enough room beside it to search the debris.",
            [stock(2592, 1, maximum=3), stock(2319, chance=25), stock(2841, chance=25)])
    scenery("Washed-up Driftwood", "WestFallDriftwood.m2", 14, 1.3, "Darkshore / Westfall",
            "Along a quiet beach above the waterline, near other washed-up timber.",
            [stock(2592, 1, maximum=2), stock(2450, chance=35), stock(996027, chance=15)])
    scenery("Cracked Stone Urn", "TitanVase01.m2", 15, 0.65, "Ghostlands / Darkshore",
            "On a low shelf among old ruins or in the rubble outside an abandoned shrine.",
            [stock(2836, 1, maximum=2), stock(1210, chance=8), stock(996023, chance=15)])
    scenery("Fallen Pine Cone", "PineCone.M2", 12, 0.4, "Loch Modan / Darkshore",
            "Among roots beside a mature tree, with its outline visible through the grass.",
            [stock(785, 1, maximum=2), stock(2452, chance=30), stock(996016, chance=15)])
    scenery("Flowering Cactus", "DurotarBush03.m2", 16, 0.9, "The Barrens",
            "On a remote dry trail near thorn scrub, without blocking the road.",
            [stock(2450, 1, maximum=2), stock(2319, chance=30), stock(996025, chance=15)])
    scenery("Old Fishing Net", "DeadMineCargoNet01.m2", 18, 1.25, "Darkshore / Silverpine Forest",
            "Spread on a beach beside an abandoned fishing spot or a stranded skiff.",
            [stock(2592, 2, maximum=3), stock(1205, chance=35), stock(996036, chance=15)])
    scenery("Damaged Supply Cart", "WestfallWagon01.m2", 20, 1.9, "Westfall / Bloodmyst Isle",
            "Beside an outlying expedition camp or a farm track, with the damaged side facing the path.",
            [stock(2841, 1, maximum=2), stock(6450, chance=40), stock(3385, chance=20)])

    equipment = [
        gear("Militia Spear", 15810, 20, [(4, 3), (7, 2)], damage=(35, 55), delay=3000),
        gear("Hunting Pike", 1406, 20, [(3, 3), (7, 2)], damage=(33, 51), delay=2800),
        gear("Woodcutter's Axe", 768, 4, [(4, 1)], damage=(5, 10), delay=2000),
        gear("Notched Hatchet", 2066, 9, [(4, 1), (7, 1)], damage=(9, 16), delay=2200),
        gear("Balanced Handaxe", 2845, 14, [(4, 2), (7, 1)], damage=(15, 25), delay=2200),
        gear("Iron Battleaxe", 3195, 19, [(4, 3), (7, 2)], damage=(38, 59), delay=3100),
        gear("Worn Buckler", 17183, 3, [(7, 1)], armor=150, block=2),
        gear("Wooden Round Shield", 2129, 7, [(7, 1)], armor=225, block=4),
        gear("Iron-rimmed Shield", 1193, 12, [(7, 2)], armor=350, block=6),
        gear("Dented Kite Shield", 1202, 18, [(4, 2), (7, 2)], armor=470, block=9),
        gear("Pointed Cloth Hat", 14178, 5, [(6, 1)], armor=12),
        gear("Leather Hunting Hat", 8174, 10, [(3, 1), (7, 1)], armor=44),
        gear("Scratched Mail Cap", 3885, 15, [(4, 1), (7, 2)], armor=100),
        gear("Militia Helm", 3836, 20, [(4, 2), (7, 3)], armor=135),
        gear("Copper Pendant", 27978, 5, [(7, 1)]),
        gear("Blue Glass Pendant", 25438, 10, [(5, 2)]),
        gear("Red Stone Pendant", 21934, 15, [(3, 2), (7, 1)]),
        gear("Blue Stone Necklace", 21933, 20, [(5, 3), (6, 2)]),
        gear("Plain Gemstone Band", 21931, 4, [(6, 1)]),
        gear("Red Glass Ring", 8350, 8, [(3, 1), (7, 1)]),
        gear("Dark Stone Ring", 12053, 13, [(7, 2), (6, 1)]),
        gear("Pale Stone Ring", 1189, 18, [(4, 2), (7, 2)]),
    ]
    zones = [
        "Westfall / The Barrens", "Loch Modan / Darkshore", "Elwynn Forest", "Durotar / Tirisfal Glades",
        "Loch Modan / Silverpine Forest", "Westfall / The Barrens", "Elwynn Forest / Mulgore",
        "Durotar / Elwynn Forest", "Loch Modan / Ghostlands", "Westfall / Silverpine Forest",
        "Teldrassil / Eversong Woods", "Elwynn Forest / Durotar", "Loch Modan / The Barrens",
        "Westfall / Ghostlands", "Elwynn Forest / Eversong Woods", "Azuremyst Isle / Teldrassil",
        "The Barrens / Darkshore", "Ghostlands / Loch Modan", "Dun Morogh / Durotar",
        "Teldrassil / Mulgore", "Loch Modan / Silverpine Forest", "Westfall / The Barrens",
    ]
    for index, reward in enumerate(equipment):
        level = reward["level"]
        jewelry = index >= 14
        model = ("necklace" if index < 18 else "ring") if jewelry else "item"
        kind = "Jewelry find" if jewelry else "Equipment find"
        place = ("On a low stump, rock or fallen board beside an abandoned camp. Keep it visible without enlarging it."
                 if jewelry else "Resting beside a broken cart, training ground or abandoned camp at this level.")
        rows.append(dict(name=reward["name"], asset=(model, index % (2 if index < 18 else 3) + 1),
                         level=level, extent=0.22 if jewelry else 1.35 if index < 6 else 0.7,
                         kind=kind, zone=zones[index], location=place, reward=reward,
                         supplies=[stock(2589 if level <= 10 else 2592, chance=30)]))

    figures = [
        ("Small Stone Idol", "g_relicnefigurine", 5, 0.45, "Teldrassil / Mulgore",
         gear("Wooden Healing Charm", 2920, 5, [(6, 1)], trinket=True,
              use=use("Wooden Healing Charm", "Restores 30 health.", 10, 30)),
         [stock(765, chance=35)]),
        ("Lion Statuette", "lionstatue", 10, 0.65, "Elwynn Forest / Dun Morogh",
         gear("Carved Lion Charm", 2921, 10, [(4, 1)], trinket=True,
              use=use("Carved Lion Charm", "Increases attack power by 12 for 8 sec.", 6, 12, 8, 99)),
         [stock(774, chance=8)]),
        ("Dwarf Warrior Statuette", "statuedmmountainking", 12, 0.7, "Loch Modan",
         None, [stock(2836, 1, maximum=2), stock(2771, chance=35), stock(818, chance=8)]),
        ("Elven Mage Statuette", "statuehemmage", 14, 0.7, "Eversong Woods / Ghostlands",
         gear("Pewter Prayer Token", 2922, 14, [(5, 2)], trinket=True,
              use=use("Pewter Prayer Token", "Restores 45 mana.", 30, 45)),
         [stock(2450, chance=30)]),
        ("Ranger Statuette", "statuehefranger", 16, 0.7, "Ghostlands / Darkshore",
         None, [stock(2319, 1, maximum=2), stock(996026, chance=25), stock(785, chance=35)]),
        ("Human Soldier Figurine", "12ph_shop_wc3_human_minifigure01", 9, 0.5, "Elwynn Forest / Westfall",
         gear("Small Defender's Token", 3004, 9, [(7, 1)], trinket=True,
              use=use("Small Defender's Token", "Absorbs 40 damage. Lasts 10 sec.", 6, 40, 10, 69, 127)),
         [stock(2589, chance=30)]),
        ("Forsaken Guard Figurine", "12ph_shop_wc3_forsaken_minifigure01", 11, 0.5, "Tirisfal / Silverpine Forest",
         None, [stock(2449, 1, maximum=2), stock(996022, chance=25), stock(2592, chance=35)]),
        ("Goblin Statuette", "goblinstatuebooty", 7, 0.55, "Durotar / The Barrens",
         None, [stock(2840, 1, maximum=2), stock(4357, chance=35), stock(774, chance=8)]),
        ("Stone Bird Figurine", "eaglestatue01", 12, 0.55, "The Barrens / Darkshore",
         gear("Carved Bird Charm", 3006, 12, [(3, 1)], trinket=True,
              use=use("Carved Bird Charm", "Increases movement speed by 10% for 6 sec.", 6, 10, 6, 31)),
         [stock(2318, chance=35)]),
        ("Carved Snake Statuette", "swampsnakestatue01", 17, 0.65, "The Barrens / Silverpine Forest",
         None, [stock(2450, 1, maximum=2), stock(996037, chance=25), stock(1210, chance=8)]),
        ("Jaguar Statuette", "jaguarstatue", 19, 0.65, "Darkshore / The Barrens",
         None, [stock(2319, 1, maximum=2), stock(996034, chance=25), stock(2452, chance=35)]),
        ("Stone Guardian Figurine", "lotharstatue", 18, 0.8, "Westfall / Loch Modan",
         None, [stock(2836, 2, maximum=3), stock(996036, chance=25), stock(2841, chance=35)]),
        ("Dark Iron Dwarf Statuette", "blackwingv2_darkirondwarfstatue_01", 20, 0.75, "Loch Modan / Westfall",
         gear("Iron Ward Charm", 2923, 20, [(7, 3)], trinket=True,
              use=use("Iron Ward Charm", "Increases armor by 90 for 8 sec.", 6, 90, 8, 22, 1)),
         [stock(2771, chance=35)]),
        ("Small Elven Statue", "be_statue01", 4, 0.65, "Eversong Woods / Teldrassil",
         None, [stock(2447, 1, maximum=2), stock(996006, chance=15), stock(774, chance=5)]),
    ]
    spell_index = 0
    for name, model, level, extent, zone, reward, supplies in figures:
        if reward:
            reward["spell"] = FIRST_SPELL + spell_index
            spell_index += 1
        rows.append(dict(name=name, asset=("export", model), level=level, extent=extent,
                         kind="Small statue", zone=zone,
                         location="On a low ruin, shrine shelf, abandoned campsite or rocky ledge suited to the zone.",
                         reward=reward, supplies=supplies))
    for index, row in enumerate(rows):
        row["entry"] = FIRST + index
        row["band"] = [(row["level"] - 1) // 5 * 5 + 1, (row["level"] - 1) // 5 * 5 + 5]
        if row["reward"]:
            row["reward"]["entry"] = row["entry"]
    assert len(rows) == 60 and len({r["name"] for r in rows}) == 60
    assert sum(r["reward"] is not None for r in rows) == 28 and spell_index == 6
    assert set(r["level"] for r in rows) == set(range(1, 21))
    return rows
