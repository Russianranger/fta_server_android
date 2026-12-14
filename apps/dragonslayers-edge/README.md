# Dragonslayer's Edge

Item **900960** is a cosmetic two-handed axe using the existing red hidden Valarjar appearance,
display **158092**. It has no stat bonuses or progression loot placement. Add it with
`.additem 900960`; the source artifact items retain their current definitions.

The October 19 extraction from `D:/LegionClient` verified that the installed M2, SKIN, all four
color textures and PHYS exactly match the Legion originals. Reuse those assets and the existing
display instead of replacing accepted files. The installed icon remains in place.

Use `item_dbc.py --input Item.dbc --output STAGED/Item.dbc` for each recipient's current table,
then merge that single DBC member into the recipient's own Patch-I and update server Item.dbc.
The author rejects a conflicting entry and preserves every other record/string. Apply the pending
`rev_20261019180000_dragonslayers_edge_zz_custom.sql` world update. The runtime PHYS reader discovers
the existing companion automatically. A new server DBC identity takes effect after restart.
