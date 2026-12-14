"""Twenty-five modest uncommon weapon finds spanning every level from 8 through 22."""


def catalogue():
    # name, required level, weapon subclass, appearance item, primary/secondary stat, suggested zone
    definitions = [
        ("Leather-wrapped Knife", 8, 15, 2266, 3, 7, "Elwynn Forest / Teldrassil"),
        ("Dented Short Sword", 9, 7, 4765, 4, 7, "Dun Morogh / Elwynn Forest"),
        ("Field Hatchet", 10, 0, 57233, 4, 7, "Durotar / Loch Modan"),
        ("Redwood Walking Staff", 10, 10, 89580, 5, 6, "Eversong Woods / Mulgore"),
        ("Brass-headed Cudgel", 11, 4, 4569, 4, 7, "Westfall / The Barrens"),
        ("Copper-hilted Dagger", 12, 15, 116564, 5, 6, "Ghostlands / Silverpine Forest"),
        ("Red Hunting Bow", 12, 2, 166789, 3, 7, "Darkshore / The Barrens"),
        ("Iron-bound Practice Sword", 13, 8, 2822, 4, 7, "Loch Modan / Silverpine Forest"),
        ("Notched Handaxe", 14, 0, 3489, 4, 7, "The Barrens / Westfall"),
        ("Amber-tipped Wand", 14, 19, 116575, 5, 6, "Ghostlands / Darkshore"),
        ("Steel Guard's Sword", 15, 7, 1469, 4, 7, "Westfall / Silverpine Forest"),
        ("Long-handled Axe", 15, 1, 1220, 4, 7, "Darkshore / The Barrens"),
        ("Blue-handled Hunting Knife", 16, 15, 118136, 3, 7, "Loch Modan / Ghostlands"),
        ("Wooden Hunting Rifle", 16, 3, 134638, 3, 7, "Loch Modan / The Barrens"),
        ("Iron-bound Mallet", 17, 4, 1214, 4, 7, "Silverpine Forest / Westfall"),
        ("Carved Willow Staff", 17, 10, 1473, 6, 5, "Darkshore / Ghostlands"),
        ("Leather-bound War Maul", 18, 5, 4778, 4, 7, "The Barrens / Loch Modan"),
        ("Bluewood Longbow", 18, 2, 134665, 3, 7, "Ghostlands / Darkshore"),
        ("Iron Hook Axe", 19, 0, 15230, 4, 7, "Silverpine Forest / The Barrens"),
        ("Broad Iron Greataxe", 20, 1, 3195, 4, 7, "Redridge Mountains / Stonetalon Mountains"),
        ("Blue-gripped Pike", 20, 6, 134668, 3, 7, "Ashenvale / Redridge Mountains"),
        ("Tempered Footman's Sword", 21, 7, 15211, 4, 7, "Redridge Mountains / Ashenvale"),
        ("Redstone Prayer Mace", 21, 4, 116568, 5, 6, "Ashenvale / Stonetalon Mountains"),
        ("Plain Steel Greatsword", 22, 8, 3196, 4, 7, "Redridge Mountains / Ashenvale"),
        ("Iron-capped Quarterstaff", 22, 10, 4566, 3, 7, "Stonetalon Mountains / Ashenvale"),
    ]
    objects = []
    private_keys = {996167: "WD22_narrow_claymore", 996171: "WD22_long_handled_wood_axe",
                    996174: "WD22_weighted_iron_club", 996173: "WD22_woodstock_hunting_rifle",
                    996180: "WD22_blue_fletched_pike"}
    for index, (name, level, subclass, donor, major, minor, zone) in enumerate(definitions):
        identity = 996160 + index
        objects.append(dict(entry=identity, name=name, level=level, subclass=subclass, donor=donor,
            major=major, minor=minor, zone=zone, asset=("item", 0),
            extent=1.25 if subclass in (1, 5, 6, 8, 10) else 0.8,
            asset_key=private_keys.get(identity) or
            "WD22_" + name.lower().replace("-", "_").replace("'", "").replace(" ", "_"),
            kind="Weapon find", location="Beside an abandoned camp, broken cart or discarded supplies. "
            "Keep the whole weapon above ground and within reach.", reward=dict(donor=donor)))
    assert len(objects) == 25 and {o["level"] for o in objects} == set(range(8, 23))
    return objects
