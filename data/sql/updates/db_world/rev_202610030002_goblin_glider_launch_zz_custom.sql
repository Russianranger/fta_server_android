-- Ground and airborne launch; the module owns the configurable native cooldown.
UPDATE `item_template` SET
`spellcooldown_1` = 0,
`spellcategorycooldown_1` = 0,
`description` = 'Folding wings packed into a battered metal frame.'
WHERE `entry` = 109076 AND `spellid_1` = 126389;
