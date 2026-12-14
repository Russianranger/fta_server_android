# Playable Goblin ears

The installed `GoblinPlayer` male/female models have ear-base caps in geoset 201.
That ID exists, so the previous topology-only validation accepted it as a complete ear option.
The actual mesh has no projecting ears. Geoset 202 contains complete ears in the same model.

This repair changes only the ear selector (field 5) of five race-9 facial-style records:

| Sex | Piercings choice in UI | Saved style ID | Ear geoset |
| --- | --- | --- | --- |
| Male | 10, 22 | 9, 21 | 201 -> 202 |
| Female | 8, 10, 20 | 7, 9, 19 | 201 -> 202 |

```text
python patch_ears.py CharacterFacialHairStyles.dbc output/CharacterFacialHairStyles.dbc
```

Preserve the input file and verify the active model/SKIN profiles before reuse. The patch leaves
saved style IDs and counts intact, keeps 25 distinct feature combinations per sex, and preserves
every unrelated byte. NPC presentation race 30, hair, faces, textures and geometry are unchanged.

Deploy matching files to Dinklepack `Data/dbc` and the `DBFilesClient` member in the current client
`Data/Patch-I.mpq`, with WoW/WarcraftXLHost closed. This archive was confirmed as the sole root-MPQ
provider of the facial-style DBC for this repair. Preserve the current archive and verify unrelated
members when merging. Restart the client and check the five choices in character creation, barber,
and transmog. Native mesh renders and package checks do not prove the in-game result.

The current server consumes race/gender/style IDs from this table, not its geoset fields.
Those IDs are unchanged, so the repair does not require a server code build or interrupt a running
server; the matching file is loaded on its next normal restart.

## Piercing textures: corrected diagnosis

The previous `patch_jewelry_uv.py` repair is withdrawn. It made jewelry visible by halving U,
but mapped metal onto gem shadows and mapped the nose bar onto unrelated hair-accessory artwork.
The native UVs were correct. The installed `hair00` atlases were incomplete: their jewelry half
was transparent. The matching source model vertex blocks in `D:/Sirius/Goblin` are byte-identical
to the models before that UV edit. Source `hair01` through `hair08` contain the missing artwork.

`restore_native_jewelry.py` restores only the recorded U changes from the verified pre-edit model.
It refuses a current model with any unrecorded changes. Preserve the earlier ear-selector DBC fix.

`select_native_jewelry_palettes.py` compares the original metal strip with each complete native
palette for all 19 hair colors. It selects the closest original metal color, as requested by the
user. Saved colors 12, 14 and 15 (UI choices 13, 15 and 16) have no close native metal match;
the report marks these as the closest available palette. The source BLPs are copied unmodified,
with all their original mip levels.
The left hair artwork has only minor differences from source BC1 versus the old BC2 compression;
mean RGBA difference remains below 0.2 on a 0-255 scale.

Deploy the two restored models and 38 complete textures into the existing private GoblinPlayer
members of Patch-ZB. These private hair00 filenames retain their DBC references while receiving
the complete source texture selected in the palette report. No DBC, SKIN, animation, or server
code change is required. Keep complete source provenance and an archive rollback.

Review native UV overlays and textured renders for every ear/nose jewelry shape, including the
straight nose bar and hoops, from front, profile and back. Opacity checks alone cannot establish
correct material mapping. Fully restart WoW and check both sexes, hair colors, creation, barber
and transmog; offline rendering and hash checks do not constitute in-game acceptance.
