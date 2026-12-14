# PocketPals portrait-generation record

Version 4.5 Eastern Kingdoms generation is recorded separately in
`ART_PROMPTS_EASTERN_KINGDOMS.md` so the exact twenty-nine-family prompt set
remains easy to audit.

The thirty new portraits were generated as ten three-form family sheets. Image
generation used reference-image mode with `Textures/Portrait_Lavapup.tga`
converted losslessly to PNG. The reference was used only for the existing
PocketPals portrait style, proportions, shading, silhouette readability, and
background. None of Lavapup's creature design was requested or reused.

## Shared prompt

```text
Use case: stylized-concept
Asset type: PocketPals in-game portrait family sheet for a 3.3.5 fantasy battle-pet addon
Input image: reference image only for the established cute hand-painted 256x256 game portrait style, proportions, shading, crisp silhouette, and near-black violet backdrop; do not copy its creature design
Composition: exactly three separate square portrait panels in one horizontal row, equal width, no gutters, each creature centered and fully visible with generous edge padding; left is base form, middle is evolution A, right is evolution B
Style: polished Warcraft-adjacent chibi battle pet, painterly but clean, readable at 256px, strong silhouette, dark violet-black background
Constraints: no text, no labels, no symbols, no UI borders, no watermark, no extra creatures, no human characters, no cropped ears/wings/tails; the two evolutions must clearly descend from the base but differ strongly in silhouette and role
Family brief: <one brief below>
```

For the Runecub and Geistling sheets, the Composition line additionally said
`canvas aspect ratio exactly 3:1` after `one horizontal row`.

## Family briefs

1. `Classic Ashenvale lunar sabers. Left Mooncub: small moon-silver saber cub, violet leaf markings, bright cyan eyes. Middle Starclaw: athletic celestial saber, starry mane, lightning-blue claws, fast offensive silhouette. Right Duskmane: broader shadowed saber, dark leafy mane and lunar camouflage, protective stealth silhouette.`
2. `Classic Blackrock drakes. Left Cinderwhelp: stocky ember-red baby drake, coal-black scales, tiny smoking wings. Middle Obsidrake: massive quadruped black volcanic drake, obsidian armor plates, glowing furnace cracks, defensive silhouette. Right Flamewing: lean airborne crimson drake, long flaming wings and tail, swift offensive silhouette.`
3. `Classic Plaguelands insects. Left Plaguegrub: cute chunky sickly-green grub, bone-white spots and tiny mandibles. Middle Blightmoth: elegant plague moth, ragged luminous green wings, dark purple body, fast caster silhouette. Right Carrionguard: heavy carrion beetle, bone-and-chitin fortress shell, stout defensive silhouette.`
4. `Classic Great Sea crawlers. Left Tidecrawler: small teal shoreline crab with a round shell and bright curious eyes. Middle Deepclaw: huge deep-sea crab, navy armored shell, oversized crushing pincers, tank silhouette. Right Stormshell: agile blue-violet crab, lightning etched shell and sparking claws, storm caster silhouette.`
5. `The Burning Crusade Netherstorm cats. Left Netherkit: small lavender arcane lynx kitten with bright magenta eyes, short crystal whiskers, and tiny floating violet motes. Middle Netherlynx: sleek tall phase-hunting lynx with translucent violet paws, long arcane ear tufts, and a fast predatory silhouette. Right Voidmaw: heavy muscular dark-purple void cat with a luminous fanged maw, black starfield mane, and hungry caster silhouette.`
6. `The Burning Crusade Zangarmarsh mushrooms. Left Sporebud: cute squat blue mushroom creature with two tiny feet, cyan cap spots, and sleepy eyes. Middle Fungalord: broad towering fungal guardian with layered turquoise caps, root-like arms, spores, and a durable restorative silhouette. Right Glowcap: graceful luminous mushroom sprite with a wide violet-and-cyan cap, dangling bioluminescent tendrils, and a dreamy caster silhouette.`
7. `The Burning Crusade Hellfire Peninsula fel boars. Left Felboarlet: compact charcoal boar piglet with glowing green eyes, small fel-crystal tusks, and ember-green cracks. Middle Felravager: lean aggressive demonic boar with long curved green-flaming tusks, spined back, and charging offensive silhouette. Right Ironhide: massive low-slung boar with black iron armor plates, short thick tusks, and a fortress-like defensive silhouette.`
8. `Wrath of the Lich King frost proto-drakes. Left Frostbroodling: round pale-blue baby proto-drake with tiny wings, frosty horns, and snowflake breath. Middle Rimewing: lean airborne ice proto-drake with long jagged wings, swirling blizzard fins, and a swift storm silhouette. Right Glaciguard: massive quadruped glacier proto-drake with thick ice armor, broad shield-like wings, and a defensive silhouette.`
9. `Wrath of the Lich King Storm Peaks rune bears. Left Runecub: small brown-and-slate bear cub with glowing pale-blue titan runes on its forehead and paws. Middle Runebear: broad powerful stone-furred bear with carved blue rune bands, heavy paws, and an earth-shaking guardian silhouette. Right Stormursine: tall wild blue-gray bear wrapped in lightning, raised rune stones along its shoulders, and a storm-caster silhouette.`
10. `Wrath of the Lich King Icecrown undead spirits. Left Geistling: mischievous tiny pale-blue undead geist with a ragged hood, oversized glowing cyan eyes, and spectral claws; cute rather than gruesome. Middle Soulreaper: swift lanky spectral reaper beast with a flowing dark hood, long cyan soul claws, and an offensive soul-harvesting silhouette. Right Gravewarden: stout armored undead guardian with frosted saronite plates, blue ghostfire lantern core, heavy shield-like forearms, and a defensive tomb silhouette.`

Each approved silhouette was cropped independently, fitted without distortion,
and exported as an opaque 256x256, 8-bit, RLE-compressed TGA.

## Version 4.4 Kalimdor zone families

The seventy-two Kalimdor portraits were generated in **reference-image mode**
as twenty-four three-form sheets. `Portrait_Lavapup.tga`, losslessly converted
to PNG, supplied style only. Each generated 3:1 source sheet is retained in the
Codex generated-image directory; the addon uses independently fitted, opaque,
256x256, 8-bit, RLE-compressed TGA crops.

### Exact shared prompt

```text
Use case: stylized-concept
Asset type: PocketPals in-game portrait family sheet for a World of Warcraft 3.3.5 fantasy battle-pet addon
Input image: reference image only for the established cute hand-painted 256x256 game portrait style, proportions, shading, crisp silhouette, and near-black violet backdrop; do not copy its creature design
Primary request: create one cohesive three-form evolution family themed specifically for <zone>, Kalimdor
Composition: exactly three separate square portrait panels in one horizontal row, equal width, no gutters; canvas aspect ratio exactly 3:1; left is <base>, middle is <evolution A>, right is <evolution B>; each creature centered, fully visible, facing slightly inward, with generous edge padding
Style: polished Warcraft-adjacent chibi battle pet, painterly but clean, readable at 256px, strong distinct silhouettes, dark violet-black background matching the reference
Family brief: <one exact brief below>
Constraints: no text, no labels, no symbols, no UI borders, no watermark, no extra creatures, no human characters, no cropped ears, wings, horns, antlers, tusks, or tails; evolutions must clearly descend from the base but differ strongly in silhouette and combat role
```

For every generation, `<zone>`, `<base>`, `<evolution A>`, and `<evolution B>`
were replaced with the values in the corresponding heading below.

### Exact Kalimdor family briefs

1. **Ashenvale — Wispseed / Starbough / Sentinelroot:** `Ashenvale wisps and ancients. Base Wispseed is a tiny luminous blue forest seed-wisp with leaf fins. Starbough is a swift celestial treant-cat hybrid with starry antlers. Sentinelroot is a broad ancient guardian with owl motifs and heavy moonlit bark.`
2. **Azshara — Runescale / Tiderune / Tempestcoil:** `Azshara arcane sea serpents. Base Runescale is a small turquoise mana serpent with broken Highborne runes. Tiderune is a broad elegant blue sea serpent wrapped in water glyphs. Tempestcoil is a lean violet arcane serpent with crackling leyline fins.`
3. **Azuremyst Isle — Crystalhorn / Lightstride / Gemcrown:** `Azuremyst crystal stags. Base Crystalhorn is a small lavender fawn with translucent draenei-crystal antlers. Lightstride is a graceful white-blue stag glowing with naaru light. Gemcrown is a stocky armored gem stag with massive purple crystal antlers.`
4. **Bloodmyst Isle — Bloodspore / Corruptbloom / Ravagecap:** `Bloodmyst mutated fungi. Base Bloodspore is a cute red-purple walking mushroom with crystal lesions. Corruptbloom is a tall sinister crimson fungal beast with glowing toxic fronds. Ravagecap is a muscular low mushroom-ravager hybrid with jagged red crystal armor.`
5. **Darkshore — Gloomcub / Shadowstalker / Moontide:** `Darkshore moonstalkers. Base Gloomcub is a tiny charcoal saber cub with silver crescent markings. Shadowstalker is a sleek black panther with shadowy paws and long moonlit fangs. Moontide is a blue-gray coastal saber with flowing wave fins and a luminous lunar mane.`
6. **Desolace — Kodocalf / Rumbleback / Spiritback:** `Desolace kodos. Base Kodocalf is a small dusty gray kodo calf with tiny horns. Rumbleback is a colossal plated war kodo with cracked-earth armor and centaur trophies. Spiritback is a ghostly pale kodo with translucent ancestral markings and floating beads.`
7. **Durotar — Scorpidling / Razorclaw / Venomplate:** `Durotar scorpids. Base Scorpidling is a small red desert scorpid with oversized curious eyes. Razorclaw is a lean aggressive black-red scorpid with enormous blade pincers. Venomplate is a broad armored ochre scorpid with a glowing green venom tail and fortress shell.`
8. **Dustwallow Marsh — Mirecroaker / Dreadcroak / Marshwarden:** `Dustwallow marsh frogs. Base Mirecroaker is a squat mud-green frog with reed whiskers. Dreadcroak is a lean dark swamp toad with witch-light throat sacs and eerie eyes. Marshwarden is a huge moss-covered bullfrog with a lily-pad shield and Theramore-blue markings.`
9. **Felwood — Taintseed / Felbloom / Cleansprout:** `Felwood corrupted saplings. Base Taintseed is a tiny gnarled sprout with purple bark and green fel sap. Felbloom is a demonic thorn tree beast with green flame leaves. Cleansprout is a restored bright-green ancient sapling with blue cenarion flowers and clean golden bark.`
10. **Feralas — Faedart / Dreamwing / Prismtail:** `Feralas faerie dragons. Base Faedart is a tiny bright green-purple faerie dragon with oversized butterfly wings. Dreamwing is an elegant emerald dream dragon with soft leaf wings and sleepy starlight. Prismtail is a vivid arcane faerie dragon with crystalline rainbow fins and a long luminous tail.`
11. **Moonglade — Moonkinling / Lunaguard / Starseer:** `Moonglade moonkin. Base Moonkinling is a round adorable owl-bear chick with tiny antlers. Lunaguard is a broad armored moonkin with crescent bark plating and a guardian stance. Starseer is a tall mystical moonkin with starry feathers, glowing antlers, and floating moon motes.`
12. **Mulgore — Plainstrider / Sunrunner / Thunderplume:** `Mulgore plainstriders. Base Plainstrider is a fluffy tan-and-teal running bird chick. Sunrunner is a tall swift golden plainstrider with sunlit red crest feathers. Thunderplume is a broad blue-gray storm bird with crackling turquoise plumage and tauren beadwork.`
13. **Silithus — Qirajilarva / Hivereaver / Obsidrone:** `Silithus qiraji insects. Base Qirajilarva is a small amber silithid larva with cute huge eyes. Hivereaver is a fast mantis-like purple-gold silithid with scythe forelegs. Obsidrone is a massive black obsidian beetle with C'Thun-like amber runes and fortress armor.`
14. **Stonetalon Mountains — Wyvernpup / Cragwing / Stormtalon:** `Stonetalon wyverns. Base Wyvernpup is a small tan wyvern cub with tiny wings and a curled scorpion tail. Cragwing is a muscular brown stone-armored wyvern with broad cliff-colored wings. Stormtalon is a lean blue-violet wyvern wrapped in lightning with long swept wings.`
15. **Tanaris — Sandkit / Miragefang / Dunestalker:** `Tanaris desert foxes. Base Sandkit is a tiny sandy fennec with huge ears and brass goggles. Miragefang is a sleek pale-violet fox with translucent mirage tails and hourglass motes. Dunestalker is a sturdy ochre fox with sandstone armor, digging claws, and Gadgetzan scrap gear.`
16. **Teldrassil — Owlet / Sentinelowl / Dreamfeather:** `Teldrassil owls. Base Owlet is a tiny white-and-lavender forest owl with glowing green eyes. Sentinelowl is a sharp armored kaldorei owl with silver wing guards and alert posture. Dreamfeather is an ethereal violet owl with emerald leaf feathers and starry translucent wings.`
17. **The Barrens — Zhevrafoal / Thunderhoof / Duststripe:** `Barrens zhevras. Base Zhevrafoal is a small cream-and-black striped zhevra foal. Thunderhoof is a tall powerful blue-striped zhevra with lightning around its hooves. Duststripe is a broad rust-colored armored zhevra with savanna dust clouds and thick horn plating.`
18. **Thousand Needles — Windserpent / Cloudcoil / Skyfang:** `Thousand Needles wind serpents. Base Windserpent is a tiny turquoise feathered snake with little wings. Cloudcoil is a long pale-blue sky serpent with cloud fins and a fast spiraling silhouette. Skyfang is a fierce green-gold feathered serpent with canyon-spike fins and storm-bright fangs.`
19. **Un'Goro Crater — Ravasaur / Venomjaw / Primeclaw:** `Un'Goro ravasaurs. Base Ravasaur is a small bright green dinosaur hatchling with orange feather crests. Venomjaw is a lean black-green ravasaur with huge toxic fangs and glowing venom stripes. Primeclaw is a muscular primitive red-brown ravasaur with stone armor and enormous sickle claws.`
20. **Winterspring — Frostsabercub / Shiverfang / Auroraprowler:** `Winterspring frostsabers. Base Frostsabercub is a fluffy white-blue saber cub with violet stripes. Shiverfang is a large icy saber with jagged frost mane and long frozen fangs. Auroraprowler is a sleek dark-blue saber with flowing green-purple aurora fur and starry paws.`
21. **Darnassus — Templekit / Sentinelprowler / Moonwarden:** `Darnassus temple sabers. Base Templekit is a tiny lavender nightsaber kitten with silver temple jewelry. Sentinelprowler is a disciplined armored purple saber with kaldorei glaive motifs. Moonwarden is a regal white-violet saber with a moonwell mane, crescent crown, and protective silhouette.`
22. **Orgrimmar — Redwolfpup / Warsongworg / Doomhowler:** `Orgrimmar wolves. Base Redwolfpup is a small rust-red wolf pup with black mane and simple Horde beads. Warsongworg is a lean enormous crimson war worg with iron jaw armor and a charging pose. Doomhowler is a massive dark-brown wolf with Orgrimmar stone armor and thunder-hammer markings.`
23. **Thunder Bluff — Spiritcalf / Totemhoof / Windwalker:** `Thunder Bluff spirit calves. Base Spiritcalf is a small cream-colored tauren calf spirit with tiny horns and blue beads. Totemhoof is a huge calm armored bull with carved totem plates and earth runes. Windwalker is an ethereal sky-blue bull spirit with cloud hooves, feathers, and a forward gliding pose.`
24. **The Exodar — Elekkcalf / Vindicatorelekk / Naaruelekk:** `Exodar elekks. Base Elekkcalf is a round lavender elekk calf with tiny crystal tusks. Vindicatorelekk is a powerful armored blue-purple elekk with draenei vindicator plate and long crystal tusks. Naaruelekk is a luminous white-lavender elekk spirit with naaru glyphs and floating golden-blue crystal ornaments.`
