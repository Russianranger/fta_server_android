-- Additional Outland quartermaster rewards and Inscription glyphs.
local pages = {
    { "OutlandVendor946_1", "Honor Hold - Additional Rewards" },
    { "OutlandVendor947_1", "Thrallmar - Additional Rewards" },
    { "OutlandVendor942_1", "Cenarion Expedition - Additional Rewards" },
    { "OutlandVendor935_1", "The Sha'tar - Additional Rewards" },
    { "OutlandVendor1011_1", "Lower City - Additional Rewards" },
    { "OutlandVendor989_1", "Keepers of Time - Additional Rewards" },
    { "OutlandVendor989_2", "Keepers of Time - Additional Rewards" },
    { "OutlandVendor933_1", "The Consortium - Additional Rewards" },
    { "OutlandVendor932_1", "The Aldor - Additional Rewards" },
    { "OutlandVendor934_1", "The Scryers - Additional Rewards" },
    { "OutlandVendor1077_1", "Shattered Sun Offensive - Additional Rewards" },
    { "OutlandVendorMenu", "Outland Quartermasters - Additional Rewards" },
    { "OutlandGlyphMenu", "Outland Reputation Glyphs" },
    { "OutlandMajorGlyphs1", "Outland Major Glyphs" },
    { "OutlandMajorGlyphs2", "Outland Major Glyphs" },
    { "OutlandMinorGlyphs1", "Outland Minor Glyphs" },
    { "OutlandGlyphMaterials", "Outland Glyph Materials" },
}
for _, page in ipairs(pages) do
    AtlasLoot_TableNames[page[1]] = { page[2], "AtlasLootBurningCrusade" }
end
local function link(key, row)
    local data = assert(AtlasLoot_Data[key], key)
    for i = #data, 1, -1 do
        if data[i].outlandGlyphs then table.remove(data, i) end
    end
    for _, old in ipairs(data) do assert(old[1] ~= row[1], "Menu slot in use") end
    row.outlandGlyphs = true
    table.insert(data, row)
    table.sort(data, function(a, b) return a[1] < b[1] end)
end
link("INSCRIPTIONMENU", { 16, "OutlandGlyphMenu", "INV_Inscription_Tradeskill01",
    "=ds=Outland Reputation Glyphs", "=q5=Recipes and Materials" })
link("REPMENU_BURNINGCRUSADE", { 28, "OutlandVendorMenu", "INV_Misc_Book_11",
    "=ds=Additional Quartermaster Rewards", "=q5=Includes Inscription Glyphs" })
