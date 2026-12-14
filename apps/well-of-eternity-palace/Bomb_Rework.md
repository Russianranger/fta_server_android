# Arcane Bomb carrier and post-Azshara flight

The no-bomb encounter test stopped the freeze. Standalone sphere aura 939146 and impact 939123 also passed
the user's tests. This isolates the fault to the bomb encounter path; it does not prove that a particular
model or client function caused the freeze.

The old implementation moved two creatures per bomb. Its separate floor-marker model has only a Stand
sequence, while the script requested running movement. The bomb carrier also lacked the flight movement
template used by native Arcane Sphere 24708.

The replacement uses private creature 939041, native invisible display 11686, and the stock sphere's trigger
flags and gravity-free movement template. Aura 939146 supplies the visible sphere. Movement starts after
200 milliseconds, at a constant four yards per second, toward the target's original position. Two spheres
are restored per cast. The floor-marker NPC is no longer spawned. No shared telegraph assets are removed.

Impact 939123 and slow 939124 remain data-defined and unchanged. Reset, magus death, encounter end, arrival,
collision, and timeout still clean up the bomb. Azshara's only raid-warning emote is Glacial Ray; her other
spoken dialogue remains. The post-fight scene's two informational emotes become ordinary chat emotes.

Neltharion, Alexstrasza, Ysera, and Soridormi (939028-939031) use scale 0.8 instead of 1.0. Their templates
allow flight, and arrival/departure explicitly select the Fly animation tier, including stationary hovering.
All four installed models contain FlyStand, FlyWalk, and FlyRun sequences (229, 233, 234).

This is a server executable, source, and SQL change. It does not alter client archives, DBCs, textures,
alpha, shared models, Glacial Ray, or the already corrected timeway coordinates. No spell_dbc rows are added.

Deploy the executable and pending SQL together with worldserver stopped. The loose Share uses the normal
Server and Source/AzerothCore layout. The migration is
`Server/Data/data/sql/updates/pending_db_world/rev_20261010130000_well_palace_flight_zz_custom.sql`.

Acceptance requires an encounter run through both Arcane Magus waves and the post-Azshara scene. Static
checks, the native lifecycle fixture, and clean server startup cannot establish that the client freeze is gone.
