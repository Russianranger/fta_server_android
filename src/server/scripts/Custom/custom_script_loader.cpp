/*
 * This file is part of the AzerothCore Project. See AUTHORS file for Copyright information
 *
 * This program is free software; you can redistribute it and/or modify
 * it under the terms of the GNU General Public License as published by
 * the Free Software Foundation; either version 2 of the License, or
 * (at your option) any later version.
 *
 * This program is distributed in the hope that it will be useful, but WITHOUT
 * ANY WARRANTY; without even the implied warranty of MERCHANTABILITY or
 * FITNESS FOR A PARTICULAR PURPOSE. See the GNU General Public License for
 * more details.
 *
 * You should have received a copy of the GNU General Public License along
 * with this program. If not, see <http://www.gnu.org/licenses/>.
 */

// This is where scripts' loading functions should be declared:
// void MyExampleScript()

// The name of this function should match:
// void Add${NameOfDirectory}Scripts()

void AddSC_mage_custom_spells();
void AddSC_dk_wraith_walk();
void AddSC_dk_control();
void AddSC_lightforged_warframe();
void AddSC_outland_glyphs();
void AddSC_hunter_custom_spells();
void AddSC_item_custom_spells();
void AddSC_artifact_arsenal();
void AddSC_custom_commandscript();
void AddSC_CustomAreaAuras();
void AddSC_spread_command();
void AddSC_spell_npc_bot_smoke_flare_variants();
void AddSC_no_xp_with_aura();
void AddSC_spell_npc_bot_square_formation();
void AddSC_spell_npc_bot_group_flares();
void Addmod_glyph_unlocksScripts();
void AddSC_spell_remove_banish_instance_only();
void AddSC_mod_speed_commands();
void AddSC_invisible_stasis_bunny();
void AddSC_mod_timecycle();
void AddSC_MapCreatureRates_World();
void AddSC_MapCreatureRates_Apply();
void AddSC_custom_anubrekhan_director();
void AddSC_boss_custom_anubrekhan_40();
void AddSC_boss_custom_faerlina_40();
void AddSC_boss_custom_maexxna_40();
void AddSC_grobbulus_director();
void AddSC_gluth_director();
void AddSC_boss_custom_thaddius_40();
void AddSC_custom_npc_obedience_crystal();
void AddSC_boss_custom_four_horsemen_40();
void AddSC_boss_custom_heigan_40();
void AddSC_boss_custom_sapphiron_40();
void AddSC_boss_custom_kelthuzad_40();
void AddSC_npcbot_unbind_nonparty();
void AddSC_mod_spectral_repop_mounts();
void AddSC_npcbot_paperdoll_bridge();
void AddSC_hackfixes();
void AddSC_mod_gearbank();
void AddSC_custom_holy_onslaught();
void AddSC_lockpick_game();
void AddSC_custom_auction_command();
void AddSC_custom_lazy_af_gobjects();
void AddSC_gm_item_lookup();
void AddSC_npcbot_auto_hide_on_logout();
void AddSC_generic_custom_spells();
void AddSC_npcbot_performance_governor();
void Addmod_item_stat_scalerScripts();
void AddFakePlayerAmbienceScripts();
void AddSC_shaman_custom_spell_scripts();
void AddSC_priest_custom_spell_scripts();
void AddSC_custom_karazhan();
void AddSC_bonus_loot_rolls();
void AddActiveChatScripts();
void AddSC_Misc_NPC();
void AddSC_itemdisplay_commandscript();
void AddSC_npc_creator_bridge();
void AddSC_multi_vendor();
void AddSC_meta_gem_scripts();
void AddSC_shattered_sun_neck_scripts();
void AddSC_consecration_single_area();
void AddSC_spell_grappling_hook();
void AddSC_worgoblin_racials();
void AddSC_bound_in_a_flash();
void AddSC_dark_portal_siege();
void AddSC_world_discoveries();
void AddSC_encounter_telegraph();
void AddSC_powerups();
void AddSC_instance_fta_well_of_eternity();
void AddSC_boss_fta_perotharn();
void AddSC_boss_fta_azshara();
void AddSC_boss_fta_mannoroth();
void AddSC_paladin_traversal();
void AddSC_leveling_challenges();
void AddSC_thermal_anvil();
void AddSC_holiday_encounter_scaling();
void AddSC_holiday_reward_pets();
void AddSC_dk_tier4_sets();
void AddSC_dk_tier5_sets();
void AddSC_dk_tier6_sets();
void AddSC_instance_hall_of_thanes();

void AddCustomScripts()
{
    AddSC_item_custom_spells();
    AddSC_artifact_arsenal();
    AddSC_mage_custom_spells();
    AddSC_hunter_custom_spells();
    AddSC_custom_commandscript();
    AddSC_CustomAreaAuras();
    AddSC_spread_command();
    AddSC_spell_npc_bot_smoke_flare_variants();
    AddSC_no_xp_with_aura();
    AddSC_spell_npc_bot_square_formation();
    AddSC_spell_npc_bot_group_flares();
    Addmod_glyph_unlocksScripts();
    AddSC_spell_remove_banish_instance_only();
    AddSC_mod_speed_commands();
    AddSC_invisible_stasis_bunny();
    AddSC_mod_timecycle();
    AddSC_MapCreatureRates_World();
    AddSC_MapCreatureRates_Apply();
    AddSC_custom_anubrekhan_director();
    AddSC_boss_custom_anubrekhan_40();
    AddSC_boss_custom_faerlina_40();
    AddSC_boss_custom_maexxna_40();
    AddSC_grobbulus_director();
    AddSC_gluth_director();
    AddSC_boss_custom_thaddius_40();
    AddSC_custom_npc_obedience_crystal();
    AddSC_boss_custom_four_horsemen_40();
    AddSC_boss_custom_heigan_40();
    AddSC_boss_custom_sapphiron_40();
    AddSC_boss_custom_kelthuzad_40();
    AddSC_npcbot_unbind_nonparty();
    AddSC_mod_spectral_repop_mounts();
    AddSC_npcbot_paperdoll_bridge();
    AddSC_hackfixes();
    AddSC_mod_gearbank();
    AddSC_custom_holy_onslaught();
    AddSC_lockpick_game();
    AddSC_custom_auction_command();
    AddSC_custom_lazy_af_gobjects();
    AddSC_gm_item_lookup();
    AddSC_npcbot_auto_hide_on_logout();
    AddSC_generic_custom_spells();
    AddSC_npcbot_performance_governor();
    Addmod_item_stat_scalerScripts();
    AddFakePlayerAmbienceScripts();
    AddSC_shaman_custom_spell_scripts();
    AddSC_priest_custom_spell_scripts();
    AddSC_custom_karazhan();
    AddSC_bonus_loot_rolls();
    AddActiveChatScripts();
    AddSC_Misc_NPC();
    AddSC_itemdisplay_commandscript();
    AddSC_npc_creator_bridge();
    AddSC_multi_vendor();
    AddSC_meta_gem_scripts();
    AddSC_shattered_sun_neck_scripts();
    AddSC_consecration_single_area();
    AddSC_spell_grappling_hook();
    AddSC_worgoblin_racials();
    AddSC_bound_in_a_flash();
    AddSC_dark_portal_siege();
    AddSC_world_discoveries();
    AddSC_encounter_telegraph();
    AddSC_powerups();
    AddSC_instance_fta_well_of_eternity();
    AddSC_boss_fta_perotharn();
    AddSC_boss_fta_azshara();
    AddSC_boss_fta_mannoroth();
    AddSC_paladin_traversal();
    AddSC_leveling_challenges();
    AddSC_thermal_anvil();
    AddSC_holiday_encounter_scaling();
    AddSC_holiday_reward_pets();
    AddSC_dk_tier4_sets();
    AddSC_dk_tier5_sets();
    AddSC_dk_tier6_sets();
    AddSC_dk_wraith_walk();
    AddSC_dk_control();
    AddSC_lightforged_warframe();
    AddSC_outland_glyphs();
    AddSC_instance_hall_of_thanes();
}
