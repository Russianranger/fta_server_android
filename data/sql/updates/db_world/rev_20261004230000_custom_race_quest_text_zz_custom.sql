-- Adapt direct player-race assumptions for the installed custom races.
-- NPC ancestry, enemy races, faction identity, disguises and racial-only unused content stay intact.
-- Exact substring guards preserve other text edits and make every update idempotent.

-- 750: Player receives hunting advice; avoids assigning the Tauren race.
UPDATE `quest_template`
SET `QuestDescription` = REPLACE(`QuestDescription`,
    'A tauren skilled',
    'Any $r skilled')
WHERE `ID` = 750 AND `QuestDescription` LIKE
    '%A tauren skilled%';

-- 757: Player is undertaking the Rite of Strength.
UPDATE `quest_template`
SET `QuestDescription` = REPLACE(`QuestDescription`,
    'a young tauren',
    'a young $r')
WHERE `ID` = 757 AND `QuestDescription` LIKE
    '%a young tauren%';

-- 1859: Reported Therzok text directly describes the player.
UPDATE `quest_template`
SET `QuestDescription` = REPLACE(`QuestDescription`,
    'an orc by your description',
    'a certain $r by your description')
WHERE `ID` = 1859 AND `QuestDescription` LIKE
    '%an orc by your description%';

-- 5922: All installed races can be druids; invitation must include all of them.
UPDATE `quest_template`
SET `QuestDescription` = REPLACE(`QuestDescription`,
    'tauren and night elf alike',
    'of every race')
WHERE `ID` = 5922 AND `QuestDescription` LIKE
    '%tauren and night elf alike%';

-- 6061: Tauren hunter trainer instructs custom-race hunters.
UPDATE `quest_template`
SET `QuestDescription` = REPLACE(`QuestDescription`,
    'As a tauren, it is important',
    'Whatever your race, $r, it is important')
WHERE `ID` = 6061 AND `QuestDescription` LIKE
    '%As a tauren, it is important%';

-- 9499: Player is invited to a Blood Elf outpost; retain its actual inhabitants.
UPDATE `quest_template`
SET `QuestDescription` = REPLACE(`QuestDescription`,
    'among fellow blood elves',
    'among the blood elves')
WHERE `ID` = 9499 AND `QuestDescription` LIKE
    '%among fellow blood elves%';

-- 9755: Infiltrator may be any installed race; disguise still remains Blood Elf.
UPDATE `quest_template`
SET `QuestDescription` = REPLACE(`QuestDescription`,
    'What we need is a draenei on the inside.',
    'What we need is someone on the inside.')
WHERE `ID` = 9755 AND `QuestDescription` LIKE
    '%What we need is a draenei on the inside.%';

-- 9756: Active version of the same infiltration dialogue.
UPDATE `quest_template`
SET `QuestDescription` = REPLACE(`QuestDescription`,
    'What we need is a draenei on the inside.',
    'What we need is someone on the inside.')
WHERE `ID` = 9756 AND `QuestDescription` LIKE
    '%What we need is a draenei on the inside.%';

-- 9801: Player needs a disguise regardless of actual race; retain Arakkoa disguise.
UPDATE `quest_template`
SET `QuestDescription` = REPLACE(`QuestDescription`,
    'may not respond well to a draenei',
    'may not respond well to an outsider')
WHERE `ID` = 9801 AND `QuestDescription` LIKE
    '%may not respond well to a draenei%';

-- 8334: Directly describes the player's race in the Sunstrider starter quest.
UPDATE `quest_request_items`
SET `CompletionText` = REPLACE(`CompletionText`,
    'as a blood elf',
    'in the life of any $r')
WHERE `ID` = 8334 AND `CompletionText` LIKE
    '%as a blood elf%';

-- 409: Speaker can recognize a living/custom-race ally without asserting that the player escaped undead mind control.
UPDATE `quest_offer_reward`
SET `RewardText` = REPLACE(`RewardText`,
    'I had believed I was the only Undead with free will, but you have shown me there are others '
    'who have broken the Lich King''s domination.',
    'I had believed I was alone in opposing the Lich King, but you have shown me that I have '
    'allies against him.')
WHERE `ID` = 409 AND `RewardText` LIKE
    '%I had believed I was the only Undead with free will, but you have shown me there are '
    'others who have broken the Lich King''s domination.%';

-- 486: Rewards the player personally for following the path of honor.
UPDATE `quest_offer_reward`
SET `RewardText` = REPLACE(`RewardText`,
    'A night elf who',
    'Any $r who')
WHERE `ID` = 486 AND `RewardText` LIKE
    '%A night elf who%';

-- 9421: Retain Draenei shaman history as the NPC's history, instead of assigning it to the player.
UPDATE `quest_offer_reward`
SET `RewardText` = REPLACE(`RewardText`,
    'it is not popular amongst your kind',
    'it is not yet widespread amongst my people')
WHERE `ID` = 9421 AND `RewardText` LIKE
    '%it is not popular amongst your kind%';

-- 9499: The player is welcomed as an ally rather than assumed to be another Blood Elf.
UPDATE `quest_offer_reward`
SET `RewardText` = REPLACE(`RewardText`,
    'Many other blood elves',
    'Many blood elves')
WHERE `ID` = 9499 AND `RewardText` LIKE
    '%Many other blood elves%';
