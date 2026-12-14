-- Remove only the optional Smart Judgement cast-redirection binding.
-- Standard Judgements, custom tier effects, and multi-seal behavior remain registered.
DELETE FROM `spell_script_names` WHERE `ScriptName` = 'spell_custom_pal_smart_judgement';
