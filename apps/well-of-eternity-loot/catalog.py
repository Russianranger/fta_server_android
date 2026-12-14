"""Installed Hellfire Citadel appearance donors; separate native tier-six stat anchors."""

SLOTS = (1, 3, 5, 9, 10, 6, 7, 8)
FAMILIES = [
    dict(
        name="Highborne",
        title="Last Highborne",
        subclass=1,
        chest=939205,
        donors=(128128, 128120, 128124, 128084, 128136, 128089, 128129, 128052),
        roles=("caster", "caster", "caster", "healer", "healer", "caster", "caster", "healer"),
    ),
    dict(
        name="Shadowwalker",
        title="Shadowwalker",
        subclass=2,
        chest=939207,
        donors=(128130, 128121, 128125, 128086, 128137, 128047, 128131, 128054),
        roles=("agility", "agility", "agility", "agility", "agility", "agility", "agility", "agility"),
    ),
    dict(
        name="Moonward",
        title="Elune's Vigil",
        subclass=3,
        chest=939206,
        donors=(128132, 128122, 128126, 128087, 128138, 128056, 128133, 128080),
        roles=("healer", "agility", "healer", "caster", "healer", "caster", "agility", "agility"),
    ),
    dict(
        name="Unbowed",
        title="Unbowed",
        subclass=4,
        chest=939204,
        donors=(128134, 128123, 128127, 128058, 128139, 128088, 128135, 128032),
        roles=("tank", "tank", "tank", "tank", "strength", "strength", "strength", "strength"),
    ),
]
for index, family in enumerate(FAMILIES):
    family["index"] = index
    family["ids"] = [family["chest"] if slot == 5 else 939300 + index * 8 + i for i, slot in enumerate(SLOTS)]

# Existing rewards keep their IDs/names and roles. New weapons use explicit local raid-budget donors.
WEAPONS = [
    (939200, 124387, None, None, "tank"),
    (939201, 111072, None, "Moonwarden's Warbow", "agility"),
    (939202, 151524, None, "Vigil of the First Moonwell", "healer"),
    (939203, 124206, None, None, "caster"),
    (939208, 124388, None, None, "strength"),
    (939209, 124357, None, None, "tank"),
    (939210, 124371, None, None, "healer"),
    (939211, 124731, None, "Spire of the Last Highborne", "caster"),
    (939340, 128093, 32269, "Fang of the First Invasion", "agility"),
    (939341, 124363, 32237, "Highmistress's Soulcarver", "caster"),
    (939342, 124378, 32248, "Glaive of the Sundering", "agility"),
    (939343, 113886, 32348, "Worldscar Cleaver", "strength"),
    (939344, 113837, 32343, "Rod of the Sealed Breach", "caster"),
    (939345, 113946, 32255, "Ward of the Last Moonwell", "caster"),
]

TRINKETS = [
    (939346, 32501, "Heart of the Unbroken Ward", "tank"),
    (939347, 33831, "Fury of the Kaldorei", "agility"),
    (939348, 33829, "Echo of the First Sundering", "caster"),
    (939349, 33828, "Tear of the Ancient Moonwell", "healer"),
]

EXTRA_WEAPONS = [
    (564200, 124389, 30902, "Edge of the Betrayer", "tank"),
    (564201, 813913, 30902, "Felwake Greatblade", "strength"),
    (901107, 113897, 901107, "Siegebreaker's Forgehammer", "healer"),
    (902143, 113897, 902143, "Vanguard's Forgehammer", "healer"),
]
