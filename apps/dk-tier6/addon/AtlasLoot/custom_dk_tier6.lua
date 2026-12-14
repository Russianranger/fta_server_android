-- Register after the existing DK Tier 4/5 overlay.
local AL = LibStub("AceLocale-3.0"):GetLocale("AtlasLoot")
AtlasLoot_DKTier6 = {
    {
        key = "T6DeathKnightBlood", menuKey = "T456DeathKnightBlood",
        name = "Crimson Revenant Dreadplate", spec = "Blood", items = {
            { 931400, "Crimson Revenant Helm", "DKT6_Blood_27", "Helm", 31096, "Helm of the Forgotten Vanquisher" },
            { 931401, "Crimson Revenant Pauldrons", "DKT6_Blood_29", "Shoulders", 31102, "Pauldrons of the Forgotten Vanquisher" },
            { 931402, "Crimson Revenant Battleplate", "DKT6_Blood_25", "Chest", 31090, "Chestguard of the Forgotten Vanquisher" },
            { 931403, "Crimson Revenant Gauntlets", "DKT6_Blood_26", "Gloves", 31093, "Gloves of the Forgotten Vanquisher" },
            { 931404, "Crimson Revenant Legplates", "DKT6_Blood_28", "Legs", 31099, "Leggings of the Forgotten Vanquisher" },
            { 931405, "Crimson Revenant Bracers", "DKT6_Blood_24", "Bracers", 34852, "Bracers of the Forgotten Vanquisher" },
            { 931406, "Crimson Revenant Girdle", "DKT6_Blood_22", "Belt", 34855, "Belt of the Forgotten Vanquisher" },
            { 931407, "Crimson Revenant Greaves", "DKT6_Blood_23", "Boots", 34858, "Boots of the Forgotten Vanquisher" },
        },
    },
    {
        key = "T6DeathKnightFrost", menuKey = "T456DeathKnightFrost",
        name = "Hoarfrost Reaper Dreadplate", spec = "Frost", items = {
            { 931408, "Hoarfrost Reaper Helm", "DKT6_Frost_27", "Helm", 31096, "Helm of the Forgotten Vanquisher" },
            { 931409, "Hoarfrost Reaper Pauldrons", "DKT6_Frost_29", "Shoulders", 31102, "Pauldrons of the Forgotten Vanquisher" },
            { 931410, "Hoarfrost Reaper Battleplate", "DKT6_Frost_25", "Chest", 31090, "Chestguard of the Forgotten Vanquisher" },
            { 931411, "Hoarfrost Reaper Gauntlets", "DKT6_Frost_26", "Gloves", 31093, "Gloves of the Forgotten Vanquisher" },
            { 931412, "Hoarfrost Reaper Legplates", "DKT6_Frost_28", "Legs", 31099, "Leggings of the Forgotten Vanquisher" },
            { 931413, "Hoarfrost Reaper Bracers", "DKT6_Frost_24", "Bracers", 34852, "Bracers of the Forgotten Vanquisher" },
            { 931414, "Hoarfrost Reaper Girdle", "DKT6_Frost_22", "Belt", 34855, "Belt of the Forgotten Vanquisher" },
            { 931415, "Hoarfrost Reaper Greaves", "DKT6_Frost_23", "Boots", 34858, "Boots of the Forgotten Vanquisher" },
        },
    },
    {
        key = "T6DeathKnightUnholy", menuKey = "T456DeathKnightUnholy",
        name = "Viridian Harbinger Dreadplate", spec = "Unholy", items = {
            { 931416, "Viridian Harbinger Helm", "DKT6_Unholy_27", "Helm", 31096, "Helm of the Forgotten Vanquisher" },
            { 931417, "Viridian Harbinger Pauldrons", "DKT6_Unholy_29", "Shoulders", 31102, "Pauldrons of the Forgotten Vanquisher" },
            { 931418, "Viridian Harbinger Battleplate", "DKT6_Unholy_25", "Chest", 31090, "Chestguard of the Forgotten Vanquisher" },
            { 931419, "Viridian Harbinger Gauntlets", "DKT6_Unholy_26", "Gloves", 31093, "Gloves of the Forgotten Vanquisher" },
            { 931420, "Viridian Harbinger Legplates", "DKT6_Unholy_28", "Legs", 31099, "Leggings of the Forgotten Vanquisher" },
            { 931421, "Viridian Harbinger Bracers", "DKT6_Unholy_24", "Bracers", 34852, "Bracers of the Forgotten Vanquisher" },
            { 931422, "Viridian Harbinger Girdle", "DKT6_Unholy_22", "Belt", 34855, "Belt of the Forgotten Vanquisher" },
            { 931423, "Viridian Harbinger Greaves", "DKT6_Unholy_23", "Boots", 34858, "Boots of the Forgotten Vanquisher" },
        },
    },
}
for _, set in ipairs(AtlasLoot_DKTier6) do
    AtlasLoot_TableNames[set.key] = { LOCALIZED_CLASS_NAMES_MALE["DEATHKNIGHT"].." - "..
        set.spec.." ("..AL["Tier 6"]..")", "AtlasLootBurningCrusade" }
end
