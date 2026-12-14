# Northrend battlefield art prompts

These fourteen PocketPals battlefield assets were generated with the built-in image generator in **stylized-concept** reference-image mode. The existing Blasted Lands and Eastern Kingdoms battlefields were supplied as style references only. Generated PNG sources were converted without cropping to opaque, uncompressed, 24-bit TrueColor TGA at 1024x512.

The local 3.3.5 `AreaTable.csv` was treated as authoritative for the thirteen client-visible Northrend root-zone names. `Battlefield_Northrend.tga` is the separate instance and raid fallback.

## Shared prompt

```text
Use case: stylized-concept
Asset type: PocketPals full-frame in-game turn-based battle background for a World of Warcraft 3.3.5 fantasy battle-pet addon
Input images: style references only for established crisp pixel-art rendering, side-view arena perspective, depth layering, and clean playable foreground; do not copy either scene
Primary request: create a new battlefield themed specifically for <zone>, Northrend
Scene/backdrop: <zone brief>
Composition/framing: exact 2:1 landscape composition intended for 1024x512; distant landmark and skyline in the upper half; lower 55 percent is a broad, readable, mostly empty ground plane for two combatants, with gentle perspective and no center obstruction
Style/medium: polished hand-painted 16-bit-era fantasy pixel art, crisp deliberate pixel clusters, rich atmospheric depth, matching the supplied PocketPals battlefield style
Lighting/mood: dramatic but readable zone-authentic ambient light
Constraints: no characters, no creatures, no pets, no mounts, no NPCs, no foreground weapons, no UI, no text, no logos, no watermark, no battle circles, no health bars; keep the entire lower-center combat area unobstructed; no photorealism, no blur, no smooth vector art
```

The Hrothgar's Landing and generic fallback jobs used the same prompt without appending a redundant trailing `, Northrend` to the primary request.

## Zone briefs

- **Borean Tundra:** a windswept cold tundra of tawny grass and frost, blue ice cliffs, steaming geothermal vents at the arena edges, a distant tuskarr coastal settlement and low ziggurat silhouettes, with a broad frozen-earth foreground.
- **Crystalsong Forest:** an enchanted lavender-white crystal forest, translucent crystalline tree trunks and branches, blue-violet magical glow, the tiny floating silhouette of Dalaran high in the distant sky, and a wide smooth crystal-dusted clearing.
- **Dragonblight:** a solemn snow-covered dragon graveyard with enormous ancient rib bones framing the sides, Wyrmrest Temple rising far on the horizon, pale blue aurora and blowing snow, and a broad gently frozen combat floor.
- **Grizzly Hills:** a warm russet-and-gold pine forest among rugged hills, distant timber lodge and river bridge silhouettes, amber sunset shafts through tall conifers, scattered wildflowers at the edges, and a broad earthen woodland clearing.
- **Howling Fjord:** a dramatic cold coastal fjord between towering dark cliffs, teal seawater and thin waterfalls far below, distant vrykul timber halls and a moored longship with no inhabitants, with a broad snow-dusted rocky-grass plateau in front.
- **Icecrown:** a bleak black-saronite glacier wasteland beneath a steel-blue blizzard sky, Icecrown Citadel looming far on the horizon, blue runic ice fissures and jagged frozen spires framing a broad dark icy battlefield.
- **Sholazar Basin:** a lush tropical basin enclosed by snowy mountains, dense emerald jungle, a tall distant waterfall and titan stone pillars, warm golden mist and colorful flowers at the edges, with a broad sunlit grassy clearing.
- **The Storm Peaks:** a vast high-altitude snowy titan mountain range, monumental Ulduar gates and storm-forged statues far in the distance, branching lightning across dark clouds, windblown snow, and a wide frost-covered stone plateau.
- **Wintergrasp:** a stark snowbound battlefield beneath a cold slate sky, Wintergrasp Fortress and massive stone walls far in the distance, frost-covered siege debris confined to the side edges, blue Alliance and red Horde pennants too distant to contain readable symbols, and a broad churned snow-and-stone foreground.
- **Zul'Drak:** a brooding high-altitude troll kingdom of ruined dark stone terraces and stepped ziggurats, weathered gold-and-purple ornament, snow-dusted black pines, green witchfire glowing in distant braziers, and a broad cracked ceremonial plaza.
- **Dalaran:** an elegant floating Kirin Tor city plaza of violet roofs, pale carved stone, gold trim and glowing blue-violet arcane lamps, distant spires and suspended city fragments beneath a magical sunset sky, with a broad empty patterned courtyard.
- **The Frozen Sea:** a vast dark-blue arctic ocean covered by fractured pack ice, towering icebergs and a distant glacial coastline beneath green-blue aurora, sparse snow flurries, and one broad stable sheet of textured sea ice as the combat floor.
- **Hrothgar's Landing:** a remote storm-lashed island north of Icecrown, steep black sea cliffs, snow-covered vrykul ruins and a distant fortified hall, wrecked longship ribs confined to the shore edges, slate ocean and blowing sleet, with a broad rocky snowfield foreground.
- **Northrend fallback:** a cohesive frozen-continent vista combining blue glaciers, dark pine slopes, titan stone ruins, a few ancient dragon bones at the side edges, a distant black citadel silhouette beneath green aurora, and a broad neutral snow-dusted stone arena without favoring one zone.
