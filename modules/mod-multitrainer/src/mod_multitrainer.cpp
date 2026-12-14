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

/*
 * C++-driven AzerothCore adaptation of the multitrainer concept published by
 * CyberMist2/Asandru and Rochet2:
 * https://github.com/Rochet2/TrinityCore/tree/multitrainer_3.3.5/src/server/scripts/Custom/multitrainer
 */

#include "Config.h"
#include "Creature.h"
#include "GameTime.h"
#include "GossipDef.h"
#include "Log.h"
#include "ObjectMgr.h"
#include "Opcodes.h"
#include "Player.h"
#include "ScriptMgr.h"
#include "ScriptedGossip.h"
#include "SpellInfo.h"
#include "SpellMgr.h"
#include "Trainer.h"
#include "WorldPacket.h"
#include "WorldSession.h"

#include <algorithm>
#include <array>
#include <memory>
#include <mutex>
#include <optional>
#include <string>
#include <unordered_map>
#include <unordered_set>
#include <utility>
#include <vector>

namespace
{
constexpr uint32 DEFAULT_SELECTION_TIMEOUT_SECONDS = 300;
constexpr uint32 MIN_SELECTION_TIMEOUT_SECONDS = 30;
constexpr uint32 MAX_SELECTION_TIMEOUT_SECONDS = 3600;
constexpr uint32 INDIVIDUAL_PROGRESSION_QUEST_BASE = 66000;
constexpr uint8 INDIVIDUAL_PROGRESSION_FIRST_STAGE = 1;
constexpr uint8 INDIVIDUAL_PROGRESSION_TBC_STAGE = 8;
constexpr uint8 INDIVIDUAL_PROGRESSION_WOTLK_STAGE = 13;
constexpr uint8 INDIVIDUAL_PROGRESSION_LAST_STAGE = 18;
constexpr uint8 VANILLA_CLASS_LEVEL_CAP = 60;
constexpr uint8 TBC_CLASS_LEVEL_CAP = 70;
constexpr uint16 VANILLA_PROFESSION_SKILL_CAP = 300;
constexpr uint16 TBC_PROFESSION_SKILL_CAP = 375;
constexpr uint32 SPELL_APPRENTICE_RIDING = 33388;
constexpr uint32 SPELL_JOURNEYMAN_RIDING = 33391;
constexpr uint32 SPELL_EXPERT_RIDING = 34090;
constexpr uint32 SPELL_ARTISAN_RIDING = 34091;

enum class ProgressionExpansion : uint8
{
    Vanilla,
    BurningCrusade,
    Wrath
};

enum class TrainerCatalog : uint8
{
    Unrestricted,
    Class,
    Profession,
    Riding
};

enum MultiTrainerAction : uint32
{
    ACTION_CLASS_TRAINING = GOSSIP_ACTION_INFO_DEF + 1,
    ACTION_PROFESSION_MENU = GOSSIP_ACTION_INFO_DEF + 2,
    ACTION_WEAPON_TRAINING = GOSSIP_ACTION_INFO_DEF + 3,
    ACTION_RIDING_TRAINING = GOSSIP_ACTION_INFO_DEF + 4,
    ACTION_PET_TRAINING = GOSSIP_ACTION_INFO_DEF + 5,
    ACTION_MAIN_MENU = GOSSIP_ACTION_INFO_DEF + 6,

    ACTION_PROFESSION_ALCHEMY = GOSSIP_ACTION_INFO_DEF + 100,
    ACTION_PROFESSION_BLACKSMITHING = GOSSIP_ACTION_INFO_DEF + 101,
    ACTION_PROFESSION_ENCHANTING = GOSSIP_ACTION_INFO_DEF + 102,
    ACTION_PROFESSION_ENGINEERING = GOSSIP_ACTION_INFO_DEF + 103,
    ACTION_PROFESSION_HERBALISM = GOSSIP_ACTION_INFO_DEF + 104,
    ACTION_PROFESSION_INSCRIPTION = GOSSIP_ACTION_INFO_DEF + 105,
    ACTION_PROFESSION_JEWELCRAFTING = GOSSIP_ACTION_INFO_DEF + 106,
    ACTION_PROFESSION_LEATHERWORKING = GOSSIP_ACTION_INFO_DEF + 107,
    ACTION_PROFESSION_MINING = GOSSIP_ACTION_INFO_DEF + 108,
    ACTION_PROFESSION_SKINNING = GOSSIP_ACTION_INFO_DEF + 109,
    ACTION_PROFESSION_TAILORING = GOSSIP_ACTION_INFO_DEF + 110,
    ACTION_PROFESSION_COOKING = GOSSIP_ACTION_INFO_DEF + 111,
    ACTION_PROFESSION_FIRST_AID = GOSSIP_ACTION_INFO_DEF + 112,
    ACTION_PROFESSION_FISHING = GOSSIP_ACTION_INFO_DEF + 113
};

enum TrainerSourceEntry : uint32
{
    SOURCE_WARRIOR = 913,
    SOURCE_PALADIN_ALLIANCE = 927,
    SOURCE_PALADIN_HORDE = 16275,
    SOURCE_HUNTER = 987,
    SOURCE_ROGUE = 917,
    SOURCE_PRIEST = 376,
    SOURCE_DEATH_KNIGHT = 28471,
    SOURCE_SHAMAN = 986,
    SOURCE_MAGE = 328,
    SOURCE_WARLOCK = 461,
    SOURCE_DRUID = 3033,

    SOURCE_MAGE_PORTAL_STORMWIND = 2485,
    SOURCE_MAGE_PORTAL_IRONFORGE = 2489,
    SOURCE_MAGE_PORTAL_UNDERCITY = 2492,
    SOURCE_MAGE_PORTAL_DARNASSUS = 4165,
    SOURCE_MAGE_PORTAL_THUNDER_BLUFF = 5957,
    SOURCE_MAGE_PORTAL_ORGRIMMAR = 5958,
    SOURCE_MAGE_PORTAL_EXODAR = 16755,
    SOURCE_MAGE_PORTAL_SILVERMOON = 16654,
    SOURCE_MAGE_PORTAL_SHATTRATH = 20791,
    SOURCE_MAGE_PORTAL_THERAMORE = 27703,
    SOURCE_MAGE_PORTAL_STONARD = 27705,
    SOURCE_MAGE_PORTAL_DALARAN = 29156,

    // Individual Progression remaps many capital-city profession trainers to its deliberately
    // tiered Journeyman/Expert/Artisan catalogs. Use equivalent stock trainer donors that retain
    // each complete Vanilla catalog, then apply this module's expansion filter to the merged rows.
    SOURCE_ALCHEMY_VANILLA = 1386,
    SOURCE_ALCHEMY_MASTER = 16588,
    SOURCE_ALCHEMY_GRAND_MASTER = 26903,
    SOURCE_BLACKSMITHING_VANILLA = 2836,
    SOURCE_BLACKSMITHING_MASTER = 16583,
    SOURCE_BLACKSMITHING_GRAND_MASTER = 26904,
    SOURCE_ARMORSMITHING = 29506,
    SOURCE_WEAPONSMITHING = 7231,
    SOURCE_ENCHANTING_VANILLA = 11073,
    SOURCE_ENCHANTING_MASTER = 18753,
    SOURCE_ENCHANTING_GRAND_MASTER = 26906,
    SOURCE_ENGINEERING_VANILLA = 8736,
    SOURCE_ENGINEERING_MASTER = 17637,
    SOURCE_ENGINEERING_GRAND_MASTER = 26907,
    SOURCE_ENGINEERING_LEGACY_RECIPE = 17634,
    SOURCE_GOBLIN_ENGINEERING = 8126,
    SOURCE_GNOMISH_ENGINEERING = 7406,
    SOURCE_GOBLIN_TRANSPORTATION = 21493,
    SOURCE_GNOMISH_TRANSPORTATION = 21494,
    SOURCE_ENGINEERING_TRANSPORTERS = 24868,
    SOURCE_HERBALISM_VANILLA = 812,
    SOURCE_HERBALISM_MASTER = 18748,
    SOURCE_LEATHERWORKING_VANILLA = 11097,
    SOURCE_LEATHERWORKING_MASTER = 18754,
    SOURCE_LEATHERWORKING_GRAND_MASTER = 26996,
    SOURCE_DRAGONSCALE_LEATHERWORKING = 7866,
    SOURCE_TRIBAL_LEATHERWORKING = 7870,
    SOURCE_ELEMENTAL_LEATHERWORKING = 7868,
    SOURCE_TAILORING_VANILLA = 2399,
    SOURCE_TAILORING_IP_VANILLA_ADDITIONS = 1346,
    SOURCE_TAILORING_MASTER = 18749,
    SOURCE_TAILORING_GRAND_MASTER = 26914,
    SOURCE_SHADOWEAVE_TAILORING = 4578,
    SOURCE_JEWELCRAFTING_MASTER = 18751,
    SOURCE_JEWELCRAFTING_GRAND_MASTER = 26915,
    SOURCE_INSCRIPTION_GRAND_MASTER = 26916,
    SOURCE_HERBALISM_GRAND_MASTER = 26910,
    SOURCE_MINING_VANILLA = 1681,
    SOURCE_MINING_MASTER = 18747,
    SOURCE_MINING_GRAND_MASTER = 26912,
    SOURCE_SKINNING_VANILLA = 1292,
    SOURCE_SKINNING_MASTER = 18755,
    SOURCE_SKINNING_GRAND_MASTER = 26913,
    SOURCE_COOKING_VANILLA = 1355,
    SOURCE_COOKING_MASTER = 18987,
    SOURCE_COOKING_GRAND_MASTER = 26905,
    SOURCE_COOKING_LEGACY_RECIPE = 2818,
    SOURCE_COOKING_OUTLAND_RECIPES = 19186,
    SOURCE_FIRST_AID_VANILLA = 33621,
    SOURCE_FIRST_AID_TRAUMA_SURGEON = 12920,
    SOURCE_FIRST_AID_MASTER = 18990,
    SOURCE_FIRST_AID_GRAND_MASTER = 23734,
    SOURCE_FISHING_VANILLA = 1680,
    SOURCE_FISHING_MASTER = 18911,
    SOURCE_FISHING_GRAND_MASTER = 26909,

    SOURCE_WEAPON_BULIWYF = 11865,
    SOURCE_WEAPON_HANASHI = 2704,
    SOURCE_WEAPON_SAYOC = 11868,
    SOURCE_WEAPON_XURGYL = 10370,
    SOURCE_WEAPON_HANDIIR = 16773,
    SOURCE_WEAPON_ANSEKHWA = 11869,
    SOURCE_WEAPON_WOO_PING = 11867,
    SOURCE_WEAPON_ILEDA = 16621,
    SOURCE_WEAPON_ARCHIBALD = 11870,
    SOURCE_WEAPON_ILYENIA = 11866,
    SOURCE_WEAPON_BIXI = 13084,

    SOURCE_RIDING = 28746,
    SOURCE_PET = 543
};

struct ClassTrainerRoute
{
    uint8 ClassId;
    char const* ClassName;
};

struct TrainerRoute
{
    uint32 Action;
    char const* Label;
};

constexpr std::array<ClassTrainerRoute, 10> CLASS_TRAINER_ROUTES =
{{
    { CLASS_WARRIOR, "Warrior" },
    { CLASS_PALADIN, "Paladin" },
    { CLASS_HUNTER, "Hunter" },
    { CLASS_ROGUE, "Rogue" },
    { CLASS_PRIEST, "Priest" },
    { CLASS_DEATH_KNIGHT, "Death Knight" },
    { CLASS_SHAMAN, "Shaman" },
    { CLASS_MAGE, "Mage" },
    { CLASS_WARLOCK, "Warlock" },
    { CLASS_DRUID, "Druid" }
}};

constexpr std::array<TrainerRoute, 14> PROFESSION_TRAINER_ROUTES =
{{
    { ACTION_PROFESSION_ALCHEMY, "Alchemy" },
    { ACTION_PROFESSION_BLACKSMITHING, "Blacksmithing" },
    { ACTION_PROFESSION_ENCHANTING, "Enchanting" },
    { ACTION_PROFESSION_ENGINEERING, "Engineering" },
    { ACTION_PROFESSION_HERBALISM, "Herbalism" },
    { ACTION_PROFESSION_INSCRIPTION, "Inscription" },
    { ACTION_PROFESSION_JEWELCRAFTING, "Jewelcrafting" },
    { ACTION_PROFESSION_LEATHERWORKING, "Leatherworking" },
    { ACTION_PROFESSION_MINING, "Mining" },
    { ACTION_PROFESSION_SKINNING, "Skinning" },
    { ACTION_PROFESSION_TAILORING, "Tailoring" },
    { ACTION_PROFESSION_COOKING, "Cooking" },
    { ACTION_PROFESSION_FIRST_AID, "First Aid" },
    { ACTION_PROFESSION_FISHING, "Fishing" }
}};

// These trainer spells were added after Vanilla despite requiring no more than 300 skill. The era-specific
// source lists exclude the normal high-tier blocks; this list handles the low-rank additions that
// Blizzard also placed on Artisan or specialization trainers.
constexpr std::array<uint32, 27> POST_VANILLA_LOW_RANK_PROFESSION_SPELLS =
{{
    34979, 34981, 34982, 36074, 36075, 36076, 36122, 36124, 36125, 36126, 36128,
    37836, 53042, 54083, 54084, 54254, 54255, 54256, 54257, 60969, 62941, 63732,
    63742, 63743, 63746, 63750, 70524
}};

// These WotLK additions live on Master-or-lower trainer lists and therefore need an origin check in
// addition to the normal 375 skill cap.
constexpr std::array<uint32, 15> WOTLK_LOW_RANK_PROFESSION_SPELLS =
{{
    53042, 54083, 54084, 54254, 54255, 54256, 54257, 60969, 62941, 63732, 63742,
    63743, 63746, 63750, 70524
}};

// Keep expansion-only class abilities and portals gated by progression. Spells assigned an explicit
// lower training level in apps/class-spell-levels/lower_alignment.json use their normal trainer level
// instead of an obsolete expansion exclusion. Profession and riding filters remain separate.
constexpr std::array<uint32, 30> TBC_CLASS_SPELLS =
{{
    26669, 30016, 30404, 30413, 31789, 32266, 32267, 32271, 32272, 32593, 32699, 33041, 33690, 33691,
    33950, 33982, 33986, 34074, 34411, 34412, 34428, 34767, 34768, 34863, 34864, 34916, 35715, 35717,
    36936, 45438
}};

// Seal of Corruption (53736) uses the custom level-60 trainer path, like Seal of Vengeance.
constexpr std::array<uint32, 55> WOTLK_CLASS_SPELLS =
{{
    24398, 33736, 34120, 44780, 48673, 48689, 49358, 49359, 49360, 49361, 50764, 50765, 50766, 50767,
    50768, 50769, 51722, 51730, 51988, 51991, 51992, 51993, 52127, 52129, 52131, 52134, 52136, 52138,
    53005, 53140, 53142, 53199, 53223, 53225, 53248, 53407, 53408, 55359, 56641, 57720, 57721, 57994,
    59156, 59161, 59170, 60051, 61299, 62124, 62600, 63668, 63669, 63670, 66842, 66843, 66844
}};

constexpr std::array<uint32, 11> WEAPON_TRAINER_SOURCES =
{{
    SOURCE_WEAPON_BULIWYF,
    SOURCE_WEAPON_HANASHI,
    SOURCE_WEAPON_SAYOC,
    SOURCE_WEAPON_XURGYL,
    SOURCE_WEAPON_HANDIIR,
    SOURCE_WEAPON_ANSEKHWA,
    SOURCE_WEAPON_WOO_PING,
    SOURCE_WEAPON_ILEDA,
    SOURCE_WEAPON_ARCHIBALD,
    SOURCE_WEAPON_ILYENIA,
    SOURCE_WEAPON_BIXI
}};

using TrainerSourceList = std::vector<uint32>;

TrainerSourceList const EMPTY_TRAINER_SOURCES = { };
TrainerSourceList const WEAPON_TRAINER_SOURCE_LIST(WEAPON_TRAINER_SOURCES.begin(), WEAPON_TRAINER_SOURCES.end());
TrainerSourceList const RIDING_TRAINER_SOURCE_LIST = { SOURCE_RIDING };
TrainerSourceList const WARRIOR_TRAINER_SOURCES = { SOURCE_WARRIOR };
TrainerSourceList const PALADIN_ALLIANCE_TRAINER_SOURCES = { SOURCE_PALADIN_ALLIANCE };
TrainerSourceList const PALADIN_HORDE_TRAINER_SOURCES = { SOURCE_PALADIN_HORDE };
TrainerSourceList const HUNTER_TRAINER_SOURCES = { SOURCE_HUNTER };
TrainerSourceList const ROGUE_TRAINER_SOURCES = { SOURCE_ROGUE };
TrainerSourceList const PRIEST_TRAINER_SOURCES = { SOURCE_PRIEST };
TrainerSourceList const DEATH_KNIGHT_TRAINER_SOURCES = { SOURCE_DEATH_KNIGHT };
TrainerSourceList const SHAMAN_TRAINER_SOURCES = { SOURCE_SHAMAN };
TrainerSourceList const MAGE_ALLIANCE_TRAINER_SOURCES =
{
    SOURCE_MAGE,
    SOURCE_MAGE_PORTAL_STORMWIND,
    SOURCE_MAGE_PORTAL_IRONFORGE,
    SOURCE_MAGE_PORTAL_DARNASSUS,
    SOURCE_MAGE_PORTAL_EXODAR,
    SOURCE_MAGE_PORTAL_THERAMORE,
    SOURCE_MAGE_PORTAL_SHATTRATH,
    SOURCE_MAGE_PORTAL_DALARAN
};
TrainerSourceList const MAGE_HORDE_TRAINER_SOURCES =
{
    SOURCE_MAGE,
    SOURCE_MAGE_PORTAL_UNDERCITY,
    SOURCE_MAGE_PORTAL_THUNDER_BLUFF,
    SOURCE_MAGE_PORTAL_ORGRIMMAR,
    SOURCE_MAGE_PORTAL_SILVERMOON,
    SOURCE_MAGE_PORTAL_STONARD,
    SOURCE_MAGE_PORTAL_SHATTRATH,
    SOURCE_MAGE_PORTAL_DALARAN
};
TrainerSourceList const WARLOCK_TRAINER_SOURCES = { SOURCE_WARLOCK };
TrainerSourceList const DRUID_TRAINER_SOURCES = { SOURCE_DRUID };

TrainerSourceList const VANILLA_ALCHEMY_TRAINER_SOURCES = { SOURCE_ALCHEMY_VANILLA };
TrainerSourceList const VANILLA_BLACKSMITHING_TRAINER_SOURCES =
{
    SOURCE_BLACKSMITHING_VANILLA,
    SOURCE_ARMORSMITHING,
    SOURCE_WEAPONSMITHING
};
TrainerSourceList const VANILLA_ENCHANTING_TRAINER_SOURCES = { SOURCE_ENCHANTING_VANILLA };
TrainerSourceList const VANILLA_ENGINEERING_TRAINER_SOURCES =
{
    SOURCE_ENGINEERING_VANILLA,
    SOURCE_GOBLIN_ENGINEERING,
    SOURCE_GNOMISH_ENGINEERING
};
TrainerSourceList const VANILLA_HERBALISM_TRAINER_SOURCES = { SOURCE_HERBALISM_VANILLA };
TrainerSourceList const VANILLA_LEATHERWORKING_TRAINER_SOURCES =
{
    SOURCE_LEATHERWORKING_VANILLA,
    SOURCE_DRAGONSCALE_LEATHERWORKING,
    SOURCE_TRIBAL_LEATHERWORKING,
    SOURCE_ELEMENTAL_LEATHERWORKING
};
TrainerSourceList const VANILLA_MINING_TRAINER_SOURCES = { SOURCE_MINING_VANILLA };
TrainerSourceList const VANILLA_SKINNING_TRAINER_SOURCES = { SOURCE_SKINNING_VANILLA };
TrainerSourceList const VANILLA_TAILORING_TRAINER_SOURCES =
{
    SOURCE_TAILORING_VANILLA,
    SOURCE_TAILORING_IP_VANILLA_ADDITIONS,
    SOURCE_SHADOWEAVE_TAILORING
};
TrainerSourceList const VANILLA_COOKING_TRAINER_SOURCES =
{
    SOURCE_COOKING_VANILLA,
    SOURCE_COOKING_LEGACY_RECIPE
};
TrainerSourceList const VANILLA_FIRST_AID_TRAINER_SOURCES =
{
    SOURCE_FIRST_AID_VANILLA,
    SOURCE_FIRST_AID_TRAUMA_SURGEON
};
TrainerSourceList const VANILLA_FISHING_TRAINER_SOURCES = { SOURCE_FISHING_VANILLA };

TrainerSourceList const TBC_ALCHEMY_TRAINER_SOURCES = { SOURCE_ALCHEMY_MASTER };
TrainerSourceList const TBC_BLACKSMITHING_TRAINER_SOURCES =
{
    SOURCE_BLACKSMITHING_MASTER,
    SOURCE_ARMORSMITHING,
    SOURCE_WEAPONSMITHING
};
TrainerSourceList const TBC_ENCHANTING_TRAINER_SOURCES = { SOURCE_ENCHANTING_MASTER };
TrainerSourceList const TBC_ENGINEERING_TRAINER_SOURCES =
{
    SOURCE_ENGINEERING_MASTER,
    SOURCE_ENGINEERING_LEGACY_RECIPE,
    SOURCE_GOBLIN_ENGINEERING,
    SOURCE_GNOMISH_ENGINEERING,
    SOURCE_GOBLIN_TRANSPORTATION,
    SOURCE_GNOMISH_TRANSPORTATION,
    SOURCE_ENGINEERING_TRANSPORTERS
};
TrainerSourceList const TBC_HERBALISM_TRAINER_SOURCES = { SOURCE_HERBALISM_MASTER };
TrainerSourceList const TBC_JEWELCRAFTING_TRAINER_SOURCES = { SOURCE_JEWELCRAFTING_MASTER };
TrainerSourceList const TBC_LEATHERWORKING_TRAINER_SOURCES =
{
    SOURCE_LEATHERWORKING_MASTER,
    SOURCE_DRAGONSCALE_LEATHERWORKING,
    SOURCE_TRIBAL_LEATHERWORKING,
    SOURCE_ELEMENTAL_LEATHERWORKING
};
TrainerSourceList const TBC_MINING_TRAINER_SOURCES = { SOURCE_MINING_MASTER };
TrainerSourceList const TBC_SKINNING_TRAINER_SOURCES = { SOURCE_SKINNING_MASTER };
TrainerSourceList const TBC_TAILORING_TRAINER_SOURCES =
{
    SOURCE_TAILORING_MASTER,
    SOURCE_SHADOWEAVE_TAILORING
};
TrainerSourceList const TBC_COOKING_TRAINER_SOURCES =
{
    SOURCE_COOKING_MASTER,
    SOURCE_COOKING_LEGACY_RECIPE,
    SOURCE_COOKING_OUTLAND_RECIPES
};
TrainerSourceList const TBC_FIRST_AID_TRAINER_SOURCES = { SOURCE_FIRST_AID_MASTER };
TrainerSourceList const TBC_FISHING_TRAINER_SOURCES = { SOURCE_FISHING_MASTER };

TrainerSourceList const ALCHEMY_TRAINER_SOURCES =
{
    SOURCE_ALCHEMY_MASTER,
    SOURCE_ALCHEMY_GRAND_MASTER
};
TrainerSourceList const BLACKSMITHING_TRAINER_SOURCES =
{
    SOURCE_BLACKSMITHING_GRAND_MASTER,
    SOURCE_ARMORSMITHING,
    SOURCE_WEAPONSMITHING
};
TrainerSourceList const ENCHANTING_TRAINER_SOURCES =
{
    SOURCE_ENCHANTING_MASTER,
    SOURCE_ENCHANTING_GRAND_MASTER
};
TrainerSourceList const ENGINEERING_TRAINER_SOURCES =
{
    SOURCE_ENGINEERING_GRAND_MASTER,
    SOURCE_ENGINEERING_LEGACY_RECIPE,
    SOURCE_GOBLIN_ENGINEERING,
    SOURCE_GNOMISH_ENGINEERING,
    SOURCE_GOBLIN_TRANSPORTATION,
    SOURCE_GNOMISH_TRANSPORTATION,
    SOURCE_ENGINEERING_TRANSPORTERS
};
TrainerSourceList const HERBALISM_TRAINER_SOURCES = { SOURCE_HERBALISM_GRAND_MASTER };
TrainerSourceList const INSCRIPTION_TRAINER_SOURCES = { SOURCE_INSCRIPTION_GRAND_MASTER };
TrainerSourceList const JEWELCRAFTING_TRAINER_SOURCES = { SOURCE_JEWELCRAFTING_GRAND_MASTER };
TrainerSourceList const LEATHERWORKING_TRAINER_SOURCES =
{
    SOURCE_LEATHERWORKING_GRAND_MASTER,
    SOURCE_DRAGONSCALE_LEATHERWORKING,
    SOURCE_TRIBAL_LEATHERWORKING,
    SOURCE_ELEMENTAL_LEATHERWORKING
};
TrainerSourceList const MINING_TRAINER_SOURCES = { SOURCE_MINING_GRAND_MASTER };
TrainerSourceList const SKINNING_TRAINER_SOURCES = { SOURCE_SKINNING_GRAND_MASTER };
TrainerSourceList const TAILORING_TRAINER_SOURCES =
{
    SOURCE_TAILORING_GRAND_MASTER,
    SOURCE_SHADOWEAVE_TAILORING
};
TrainerSourceList const COOKING_TRAINER_SOURCES =
{
    SOURCE_COOKING_GRAND_MASTER,
    SOURCE_COOKING_LEGACY_RECIPE,
    SOURCE_COOKING_OUTLAND_RECIPES
};
TrainerSourceList const FIRST_AID_TRAINER_SOURCES = { SOURCE_FIRST_AID_GRAND_MASTER };
TrainerSourceList const FISHING_TRAINER_SOURCES = { SOURCE_FISHING_GRAND_MASTER };

struct MultiTrainerConfig
{
    bool Enabled = true;
    uint32 SelectionTimeoutSeconds = DEFAULT_SELECTION_TIMEOUT_SECONDS;
    bool ClassTraining = true;
    bool ProfessionTraining = true;
    bool WeaponTraining = true;
    bool RidingTraining = true;
    bool PetTraining = true;
    bool HideJewelcraftingBeforeTbc = true;
    bool HideInscriptionBeforeWotlk = true;
    bool RespectIndividualProgression = false;
    bool IndividualProgressionEnabled = false;
    uint8 IndividualProgressionLimit = 0;
    bool Debug = false;
};

struct ActiveTrainerSelection
{
    ObjectGuid ShellGuid;
    uint32 ShellEntry = 0;
    uint32 Action = 0;
    uint32 LastActivityMs = 0;
};

class MultiTrainerManager
{
public:
    static MultiTrainerManager& Instance()
    {
        static MultiTrainerManager instance;
        return instance;
    }

    void LoadConfig()
    {
        MultiTrainerConfig loaded;
        loaded.Enabled = sConfigMgr->GetOption<bool>("MultiTrainer.Enable", true);
        loaded.SelectionTimeoutSeconds = std::clamp(
            sConfigMgr->GetOption<uint32>("MultiTrainer.SelectionTimeoutSeconds", DEFAULT_SELECTION_TIMEOUT_SECONDS),
            MIN_SELECTION_TIMEOUT_SECONDS, MAX_SELECTION_TIMEOUT_SECONDS);
        loaded.ClassTraining = sConfigMgr->GetOption<bool>("MultiTrainer.EnableClassTraining", true);
        loaded.ProfessionTraining = sConfigMgr->GetOption<bool>("MultiTrainer.EnableProfessionTraining", true);
        loaded.WeaponTraining = sConfigMgr->GetOption<bool>("MultiTrainer.EnableWeaponTraining", true);
        loaded.RidingTraining = sConfigMgr->GetOption<bool>("MultiTrainer.EnableRidingTraining", true);
        loaded.PetTraining = sConfigMgr->GetOption<bool>("MultiTrainer.EnablePetTraining", true);
        loaded.HideJewelcraftingBeforeTbc =
            sConfigMgr->GetOption<bool>("MultiTrainer.HideJewelcraftingBeforeTBC", true);
        loaded.HideInscriptionBeforeWotlk =
            sConfigMgr->GetOption<bool>("MultiTrainer.HideInscriptionBeforeWotLK", true);
        loaded.RespectIndividualProgression =
            sConfigMgr->GetOption<bool>("MultiTrainer.RespectIndividualProgression", false);
        loaded.IndividualProgressionEnabled =
            sConfigMgr->GetOption<bool>("IndividualProgression.Enable", false, false);
        loaded.IndividualProgressionLimit =
            sConfigMgr->GetOption<uint8>("IndividualProgression.ProgressionLimit", 0, false);
        loaded.Debug = sConfigMgr->GetOption<bool>("MultiTrainer.Debug", false);

        {
            std::lock_guard<std::mutex> lock(_mutex);
            _config = loaded;
            _selections.clear();
        }

        bool const progressionLimitsEnabled =
            loaded.RespectIndividualProgression && loaded.IndividualProgressionEnabled;
        if (loaded.RespectIndividualProgression && !loaded.IndividualProgressionEnabled)
        {
            LOG_WARN("module", "MultiTrainer: RespectIndividualProgression is enabled, but "
                "IndividualProgression.Enable is disabled or unavailable; progression limits will not be applied");
        }

        LOG_INFO("module", "MultiTrainer: enabled={}, selection timeout={} seconds, progression limits={}, "
            "hide Jewelcrafting before TBC={}, hide Inscription before WotLK={}", loaded.Enabled,
            loaded.SelectionTimeoutSeconds, progressionLimitsEnabled, loaded.HideJewelcraftingBeforeTbc,
            loaded.HideInscriptionBeforeWotlk);
    }

    [[nodiscard]] MultiTrainerConfig GetConfig() const
    {
        std::lock_guard<std::mutex> lock(_mutex);
        return _config;
    }

    void SetSelection(Player const* player, Creature const* creature, uint32 action)
    {
        if (!player || !creature)
            return;

        ActiveTrainerSelection selection;
        selection.ShellGuid = creature->GetGUID();
        selection.ShellEntry = creature->GetEntry();
        selection.Action = action;
        selection.LastActivityMs = GameTime::GetGameTimeMS().count();

        std::lock_guard<std::mutex> lock(_mutex);
        _selections[player->GetGUID().GetCounter()] = selection;
    }

    [[nodiscard]] std::optional<ActiveTrainerSelection> GetSelection(Player const* player)
    {
        if (!player)
            return std::nullopt;

        std::lock_guard<std::mutex> lock(_mutex);
        auto itr = _selections.find(player->GetGUID().GetCounter());
        if (itr == _selections.end())
            return std::nullopt;

        uint32 const now = GameTime::GetGameTimeMS().count();
        uint32 const timeoutMs = _config.SelectionTimeoutSeconds * IN_MILLISECONDS;
        if (now - itr->second.LastActivityMs >= timeoutMs)
        {
            _selections.erase(itr);
            return std::nullopt;
        }

        return itr->second;
    }

    void RefreshSelection(Player const* player, ActiveTrainerSelection const& expected)
    {
        if (!player)
            return;

        std::lock_guard<std::mutex> lock(_mutex);
        auto itr = _selections.find(player->GetGUID().GetCounter());
        if (itr == _selections.end())
            return;

        if (itr->second.ShellGuid != expected.ShellGuid || itr->second.Action != expected.Action)
            return;

        itr->second.LastActivityMs = GameTime::GetGameTimeMS().count();
    }

    void ClearSelection(Player const* player)
    {
        if (!player)
            return;

        std::lock_guard<std::mutex> lock(_mutex);
        _selections.erase(player->GetGUID().GetCounter());
    }

private:
    mutable std::mutex _mutex;
    MultiTrainerConfig _config;
    std::unordered_map<uint32, ActiveTrainerSelection> _selections;
};

struct ResolvedTrainer
{
    std::unique_ptr<Trainer::Trainer> OwnedTrainer;
    Trainer::Trainer* Instance = nullptr;
};

ClassTrainerRoute const* GetClassTrainerRoute(uint8 classId)
{
    auto itr = std::find_if(CLASS_TRAINER_ROUTES.begin(), CLASS_TRAINER_ROUTES.end(),
        [classId](ClassTrainerRoute const& route)
        {
            return route.ClassId == classId;
        });

    return itr != CLASS_TRAINER_ROUTES.end() ? &(*itr) : nullptr;
}

TrainerRoute const* GetProfessionTrainerRoute(uint32 action)
{
    auto itr = std::find_if(PROFESSION_TRAINER_ROUTES.begin(), PROFESSION_TRAINER_ROUTES.end(),
        [action](TrainerRoute const& route)
        {
            return route.Action == action;
        });

    return itr != PROFESSION_TRAINER_ROUTES.end() ? &(*itr) : nullptr;
}

TrainerSourceList const& GetClassTrainerSources(Player const* player)
{
    if (!player)
        return EMPTY_TRAINER_SOURCES;

    switch (player->getClass())
    {
        case CLASS_WARRIOR:
            return WARRIOR_TRAINER_SOURCES;
        case CLASS_PALADIN:
            return player->GetTeamId() == TEAM_ALLIANCE ? PALADIN_ALLIANCE_TRAINER_SOURCES :
                PALADIN_HORDE_TRAINER_SOURCES;
        case CLASS_HUNTER:
            return HUNTER_TRAINER_SOURCES;
        case CLASS_ROGUE:
            return ROGUE_TRAINER_SOURCES;
        case CLASS_PRIEST:
            return PRIEST_TRAINER_SOURCES;
        case CLASS_DEATH_KNIGHT:
            return DEATH_KNIGHT_TRAINER_SOURCES;
        case CLASS_SHAMAN:
            return SHAMAN_TRAINER_SOURCES;
        case CLASS_MAGE:
            return player->GetTeamId() == TEAM_ALLIANCE ? MAGE_ALLIANCE_TRAINER_SOURCES :
                MAGE_HORDE_TRAINER_SOURCES;
        case CLASS_WARLOCK:
            return WARLOCK_TRAINER_SOURCES;
        case CLASS_DRUID:
            return DRUID_TRAINER_SOURCES;
        default:
            return EMPTY_TRAINER_SOURCES;
    }
}

ProgressionExpansion GetIndividualProgressionExpansion(Player const* player,
    MultiTrainerConfig const& config)
{
    if (!player || !config.IndividualProgressionEnabled || player->IsGameMaster())
    {
        return ProgressionExpansion::Wrath;
    }

    uint8 progressionStage = 0;
    for (uint8 stage = INDIVIDUAL_PROGRESSION_FIRST_STAGE;
        stage <= INDIVIDUAL_PROGRESSION_LAST_STAGE; ++stage)
    {
        if (player->GetQuestStatus(INDIVIDUAL_PROGRESSION_QUEST_BASE + stage) == QUEST_STATUS_REWARDED)
            progressionStage = stage;
    }

    if (config.IndividualProgressionLimit)
        progressionStage = std::min(progressionStage, config.IndividualProgressionLimit);

    if (progressionStage < INDIVIDUAL_PROGRESSION_TBC_STAGE)
        return ProgressionExpansion::Vanilla;

    if (progressionStage < INDIVIDUAL_PROGRESSION_WOTLK_STAGE)
        return ProgressionExpansion::BurningCrusade;

    return ProgressionExpansion::Wrath;
}

ProgressionExpansion GetTrainerCatalogExpansion(Player const* player,
    MultiTrainerConfig const& config)
{
    return config.RespectIndividualProgression ? GetIndividualProgressionExpansion(player, config) :
        ProgressionExpansion::Wrath;
}

bool IsProfessionRouteVisible(uint32 action, ProgressionExpansion playerExpansion,
    MultiTrainerConfig const& config)
{
    if (action == ACTION_PROFESSION_JEWELCRAFTING && config.HideJewelcraftingBeforeTbc)
        return playerExpansion != ProgressionExpansion::Vanilla;

    if (action == ACTION_PROFESSION_INSCRIPTION && config.HideInscriptionBeforeWotlk)
        return playerExpansion == ProgressionExpansion::Wrath;

    return true;
}

TrainerSourceList const& GetVanillaProfessionTrainerSources(uint32 action)
{
    switch (action)
    {
        case ACTION_PROFESSION_ALCHEMY:
            return VANILLA_ALCHEMY_TRAINER_SOURCES;
        case ACTION_PROFESSION_BLACKSMITHING:
            return VANILLA_BLACKSMITHING_TRAINER_SOURCES;
        case ACTION_PROFESSION_ENCHANTING:
            return VANILLA_ENCHANTING_TRAINER_SOURCES;
        case ACTION_PROFESSION_ENGINEERING:
            return VANILLA_ENGINEERING_TRAINER_SOURCES;
        case ACTION_PROFESSION_HERBALISM:
            return VANILLA_HERBALISM_TRAINER_SOURCES;
        case ACTION_PROFESSION_INSCRIPTION:
            return INSCRIPTION_TRAINER_SOURCES;
        case ACTION_PROFESSION_JEWELCRAFTING:
            return TBC_JEWELCRAFTING_TRAINER_SOURCES;
        case ACTION_PROFESSION_LEATHERWORKING:
            return VANILLA_LEATHERWORKING_TRAINER_SOURCES;
        case ACTION_PROFESSION_MINING:
            return VANILLA_MINING_TRAINER_SOURCES;
        case ACTION_PROFESSION_SKINNING:
            return VANILLA_SKINNING_TRAINER_SOURCES;
        case ACTION_PROFESSION_TAILORING:
            return VANILLA_TAILORING_TRAINER_SOURCES;
        case ACTION_PROFESSION_COOKING:
            return VANILLA_COOKING_TRAINER_SOURCES;
        case ACTION_PROFESSION_FIRST_AID:
            return VANILLA_FIRST_AID_TRAINER_SOURCES;
        case ACTION_PROFESSION_FISHING:
            return VANILLA_FISHING_TRAINER_SOURCES;
        default:
            return EMPTY_TRAINER_SOURCES;
    }
}

TrainerSourceList const& GetTbcProfessionTrainerSources(uint32 action)
{
    switch (action)
    {
        case ACTION_PROFESSION_ALCHEMY:
            return TBC_ALCHEMY_TRAINER_SOURCES;
        case ACTION_PROFESSION_BLACKSMITHING:
            return TBC_BLACKSMITHING_TRAINER_SOURCES;
        case ACTION_PROFESSION_ENCHANTING:
            return TBC_ENCHANTING_TRAINER_SOURCES;
        case ACTION_PROFESSION_ENGINEERING:
            return TBC_ENGINEERING_TRAINER_SOURCES;
        case ACTION_PROFESSION_HERBALISM:
            return TBC_HERBALISM_TRAINER_SOURCES;
        case ACTION_PROFESSION_INSCRIPTION:
            return INSCRIPTION_TRAINER_SOURCES;
        case ACTION_PROFESSION_JEWELCRAFTING:
            return TBC_JEWELCRAFTING_TRAINER_SOURCES;
        case ACTION_PROFESSION_LEATHERWORKING:
            return TBC_LEATHERWORKING_TRAINER_SOURCES;
        case ACTION_PROFESSION_MINING:
            return TBC_MINING_TRAINER_SOURCES;
        case ACTION_PROFESSION_SKINNING:
            return TBC_SKINNING_TRAINER_SOURCES;
        case ACTION_PROFESSION_TAILORING:
            return TBC_TAILORING_TRAINER_SOURCES;
        case ACTION_PROFESSION_COOKING:
            return TBC_COOKING_TRAINER_SOURCES;
        case ACTION_PROFESSION_FIRST_AID:
            return TBC_FIRST_AID_TRAINER_SOURCES;
        case ACTION_PROFESSION_FISHING:
            return TBC_FISHING_TRAINER_SOURCES;
        default:
            return EMPTY_TRAINER_SOURCES;
    }
}

TrainerSourceList const& GetWrathProfessionTrainerSources(uint32 action)
{
    switch (action)
    {
        case ACTION_PROFESSION_ALCHEMY:
            return ALCHEMY_TRAINER_SOURCES;
        case ACTION_PROFESSION_BLACKSMITHING:
            return BLACKSMITHING_TRAINER_SOURCES;
        case ACTION_PROFESSION_ENCHANTING:
            return ENCHANTING_TRAINER_SOURCES;
        case ACTION_PROFESSION_ENGINEERING:
            return ENGINEERING_TRAINER_SOURCES;
        case ACTION_PROFESSION_HERBALISM:
            return HERBALISM_TRAINER_SOURCES;
        case ACTION_PROFESSION_INSCRIPTION:
            return INSCRIPTION_TRAINER_SOURCES;
        case ACTION_PROFESSION_JEWELCRAFTING:
            return JEWELCRAFTING_TRAINER_SOURCES;
        case ACTION_PROFESSION_LEATHERWORKING:
            return LEATHERWORKING_TRAINER_SOURCES;
        case ACTION_PROFESSION_MINING:
            return MINING_TRAINER_SOURCES;
        case ACTION_PROFESSION_SKINNING:
            return SKINNING_TRAINER_SOURCES;
        case ACTION_PROFESSION_TAILORING:
            return TAILORING_TRAINER_SOURCES;
        case ACTION_PROFESSION_COOKING:
            return COOKING_TRAINER_SOURCES;
        case ACTION_PROFESSION_FIRST_AID:
            return FIRST_AID_TRAINER_SOURCES;
        case ACTION_PROFESSION_FISHING:
            return FISHING_TRAINER_SOURCES;
        default:
            return EMPTY_TRAINER_SOURCES;
    }
}

TrainerSourceList const& GetProfessionTrainerSources(uint32 action, ProgressionExpansion expansion)
{
    switch (expansion)
    {
        case ProgressionExpansion::Vanilla:
            return GetVanillaProfessionTrainerSources(action);
        case ProgressionExpansion::BurningCrusade:
            return GetTbcProfessionTrainerSources(action);
        case ProgressionExpansion::Wrath:
            return GetWrathProfessionTrainerSources(action);
        default:
            return EMPTY_TRAINER_SOURCES;
    }
}

bool HasAvailableTrainerSource(TrainerSourceList const& sourceEntries)
{
    return std::any_of(sourceEntries.begin(), sourceEntries.end(), [](uint32 sourceEntry)
    {
        return sObjectMgr->GetTrainer(sourceEntry) != nullptr;
    });
}

uint16 GetTrainerSpellProfessionSkillCap(uint32 spellId)
{
    uint16 skillCap = 0;
    auto checkSpell = [&skillCap](uint32 checkedSpellId)
    {
        if (SpellLearnSkillNode const* learnedSkill = sSpellMgr->GetSpellLearnSkill(checkedSpellId))
            skillCap = std::max(skillCap, learnedSkill->maxvalue);
    };

    checkSpell(spellId);
    if (SpellInfo const* spellInfo = sSpellMgr->GetSpellInfo(spellId))
    {
        for (SpellEffectInfo const& spellEffect : spellInfo->GetEffects())
        {
            if (spellEffect.IsEffect(SPELL_EFFECT_LEARN_SPELL) && spellEffect.TriggerSpell)
                checkSpell(spellEffect.TriggerSpell);
        }
    }

    return skillCap;
}

bool IsClassTrainerSpellAllowed(Trainer::Spell const& spell, ProgressionExpansion expansion)
{
    if (expansion == ProgressionExpansion::Wrath)
        return true;

    uint8 const levelCap = expansion == ProgressionExpansion::Vanilla ?
        VANILLA_CLASS_LEVEL_CAP : TBC_CLASS_LEVEL_CAP;
    if (spell.ReqLevel > levelCap)
        return false;

    if (expansion == ProgressionExpansion::Vanilla &&
        std::find(TBC_CLASS_SPELLS.begin(), TBC_CLASS_SPELLS.end(), spell.SpellId) !=
            TBC_CLASS_SPELLS.end())
        return false;

    return std::find(WOTLK_CLASS_SPELLS.begin(), WOTLK_CLASS_SPELLS.end(), spell.SpellId) ==
        WOTLK_CLASS_SPELLS.end();
}

bool IsProfessionTrainerSpellAllowed(Trainer::Spell const& spell, ProgressionExpansion expansion)
{
    if (expansion == ProgressionExpansion::Wrath)
        return true;

    uint16 const skillCap = expansion == ProgressionExpansion::Vanilla ?
        VANILLA_PROFESSION_SKILL_CAP : TBC_PROFESSION_SKILL_CAP;
    if (spell.ReqSkillRank > skillCap || GetTrainerSpellProfessionSkillCap(spell.SpellId) > skillCap)
        return false;

    if (expansion == ProgressionExpansion::Vanilla)
    {
        return std::find(POST_VANILLA_LOW_RANK_PROFESSION_SPELLS.begin(),
            POST_VANILLA_LOW_RANK_PROFESSION_SPELLS.end(), spell.SpellId) ==
            POST_VANILLA_LOW_RANK_PROFESSION_SPELLS.end();
    }

    return std::find(WOTLK_LOW_RANK_PROFESSION_SPELLS.begin(),
        WOTLK_LOW_RANK_PROFESSION_SPELLS.end(), spell.SpellId) == WOTLK_LOW_RANK_PROFESSION_SPELLS.end();
}

bool IsRidingTrainerSpellAllowed(uint32 spellId, ProgressionExpansion expansion)
{
    if (expansion == ProgressionExpansion::Wrath)
        return true;

    if (spellId == SPELL_APPRENTICE_RIDING || spellId == SPELL_JOURNEYMAN_RIDING)
        return true;

    return expansion == ProgressionExpansion::BurningCrusade &&
        (spellId == SPELL_EXPERT_RIDING || spellId == SPELL_ARTISAN_RIDING);
}

bool IsTrainerSpellAllowed(Trainer::Spell const& spell, TrainerCatalog catalog,
    ProgressionExpansion expansion)
{
    switch (catalog)
    {
        case TrainerCatalog::Unrestricted:
            return true;
        case TrainerCatalog::Class:
            return IsClassTrainerSpellAllowed(spell, expansion);
        case TrainerCatalog::Profession:
            return IsProfessionTrainerSpellAllowed(spell, expansion);
        case TrainerCatalog::Riding:
            return IsRidingTrainerSpellAllowed(spell.SpellId, expansion);
        default:
            return false;
    }
}

std::unique_ptr<Trainer::Trainer> BuildMergedTrainer(TrainerSourceList const& sourceEntries,
    Trainer::Type type, uint32 requirement, std::string greeting, TrainerCatalog catalog,
    ProgressionExpansion expansion)
{
    std::vector<Trainer::Spell> spells;
    std::unordered_set<uint32> includedSpells;

    for (uint32 sourceEntry : sourceEntries)
    {
        Trainer::Trainer const* sourceTrainer = sObjectMgr->GetTrainer(sourceEntry);
        if (!sourceTrainer)
            continue;

        for (Trainer::Spell const& spell : sourceTrainer->GetSpells())
            if (IsTrainerSpellAllowed(spell, catalog, expansion) &&
                includedSpells.insert(spell.SpellId).second)
            {
                spells.push_back(spell);
            }
    }

    if (spells.empty())
        return nullptr;

    std::sort(spells.begin(), spells.end(), [](Trainer::Spell const& left, Trainer::Spell const& right)
    {
        return left.SpellId < right.SpellId;
    });

    return std::make_unique<Trainer::Trainer>(0, type, requirement, std::move(greeting), std::move(spells));
}

std::unique_ptr<Trainer::Trainer> BuildWeaponTrainer()
{
    return BuildMergedTrainer(WEAPON_TRAINER_SOURCE_LIST, Trainer::Type::Tradeskill, 0,
        "I can teach every weapon skill offered by Azeroth's weapon masters.",
        TrainerCatalog::Unrestricted, ProgressionExpansion::Wrath);
}

std::optional<ResolvedTrainer> ResolveTrainer(uint32 action, Player const* player,
    MultiTrainerConfig const& config)
{
    if (!player)
        return std::nullopt;

    if (action == ACTION_CLASS_TRAINING && config.ClassTraining)
    {
        ClassTrainerRoute const* route = GetClassTrainerRoute(player->getClass());
        if (!route)
            return std::nullopt;

        ProgressionExpansion const progressionExpansion = GetTrainerCatalogExpansion(player, config);
        ResolvedTrainer result;
        result.OwnedTrainer = BuildMergedTrainer(GetClassTrainerSources(player), Trainer::Type::Class,
            player->getClass(), "I can teach all abilities available to your class.",
            TrainerCatalog::Class, progressionExpansion);
        if (!result.OwnedTrainer)
            return std::nullopt;

        result.Instance = result.OwnedTrainer.get();
        return std::optional<ResolvedTrainer>(std::move(result));
    }
    else if (TrainerRoute const* route = GetProfessionTrainerRoute(action))
    {
        if (!config.ProfessionTraining)
            return std::nullopt;

        bool const needsPlayerExpansion = config.RespectIndividualProgression ||
            (action == ACTION_PROFESSION_JEWELCRAFTING && config.HideJewelcraftingBeforeTbc) ||
            (action == ACTION_PROFESSION_INSCRIPTION && config.HideInscriptionBeforeWotlk);
        ProgressionExpansion const playerExpansion = needsPlayerExpansion ?
            GetIndividualProgressionExpansion(player, config) : ProgressionExpansion::Wrath;
        if (!IsProfessionRouteVisible(action, playerExpansion, config))
            return std::nullopt;

        ProgressionExpansion const catalogExpansion = config.RespectIndividualProgression ?
            playerExpansion : ProgressionExpansion::Wrath;
        ResolvedTrainer result;
        result.OwnedTrainer = BuildMergedTrainer(
            GetProfessionTrainerSources(action, catalogExpansion), Trainer::Type::Tradeskill, 0,
            std::string("I can teach the recipes offered by ") + route->Label + " trainers.",
            TrainerCatalog::Profession, catalogExpansion);
        if (!result.OwnedTrainer)
            return std::nullopt;

        result.Instance = result.OwnedTrainer.get();
        return std::optional<ResolvedTrainer>(std::move(result));
    }
    else if (action == ACTION_WEAPON_TRAINING && config.WeaponTraining)
    {
        ResolvedTrainer result;
        result.OwnedTrainer = BuildWeaponTrainer();
        if (!result.OwnedTrainer)
            return std::nullopt;

        result.Instance = result.OwnedTrainer.get();
        return std::optional<ResolvedTrainer>(std::move(result));
    }
    else if (action == ACTION_RIDING_TRAINING && config.RidingTraining)
    {
        ProgressionExpansion const progressionExpansion = GetTrainerCatalogExpansion(player, config);
        ResolvedTrainer result;
        result.OwnedTrainer = BuildMergedTrainer(RIDING_TRAINER_SOURCE_LIST, Trainer::Type::Mount, 0,
            "I can teach riding and flying appropriate to your progression.",
            TrainerCatalog::Riding, progressionExpansion);
        if (!result.OwnedTrainer)
            return std::nullopt;

        result.Instance = result.OwnedTrainer.get();
        return std::optional<ResolvedTrainer>(std::move(result));
    }

    uint32 sourceEntry = 0;
    if (action == ACTION_PET_TRAINING && config.PetTraining && player->getClass() == CLASS_HUNTER)
        sourceEntry = SOURCE_PET;

    if (!sourceEntry)
        return std::nullopt;

    Trainer::Trainer* trainer = sObjectMgr->GetTrainer(sourceEntry);
    if (!trainer)
        return std::nullopt;

    ResolvedTrainer result;
    result.Instance = trainer;
    return std::optional<ResolvedTrainer>(std::move(result));
}

void ShowMainMenu(Player* player, Creature* creature)
{
    MultiTrainerManager& manager = MultiTrainerManager::Instance();
    MultiTrainerConfig const config = manager.GetConfig();
    manager.ClearSelection(player);
    ClearGossipMenuFor(player);

    if (config.ClassTraining)
    {
        if (ClassTrainerRoute const* route = GetClassTrainerRoute(player->getClass()))
        {
            if (HasAvailableTrainerSource(GetClassTrainerSources(player)))
            {
                AddGossipItemFor(player, GOSSIP_ICON_TRAINER,
                    std::string("Train my ") + route->ClassName + " abilities.",
                    GOSSIP_SENDER_MAIN, ACTION_CLASS_TRAINING);
            }
        }
    }

    if (config.ProfessionTraining && std::any_of(PROFESSION_TRAINER_ROUTES.begin(),
        PROFESSION_TRAINER_ROUTES.end(), [player, &config](TrainerRoute const& route)
        {
            return ResolveTrainer(route.Action, player, config).has_value();
        }))
    {
        AddGossipItemFor(player, GOSSIP_ICON_CHAT, "Browse profession training.",
            GOSSIP_SENDER_MAIN, ACTION_PROFESSION_MENU);
    }

    if (config.WeaponTraining)
        AddGossipItemFor(player, GOSSIP_ICON_TRAINER, "Train weapon skills.",
            GOSSIP_SENDER_MAIN, ACTION_WEAPON_TRAINING);

    if (config.RidingTraining && ResolveTrainer(ACTION_RIDING_TRAINING, player, config))
        AddGossipItemFor(player, GOSSIP_ICON_TRAINER, "Train riding and flying.",
            GOSSIP_SENDER_MAIN, ACTION_RIDING_TRAINING);

    if (config.PetTraining && player->getClass() == CLASS_HUNTER && sObjectMgr->GetTrainer(SOURCE_PET))
        AddGossipItemFor(player, GOSSIP_ICON_TRAINER, "Train my pet abilities.",
            GOSSIP_SENDER_MAIN, ACTION_PET_TRAINING);

    SendGossipMenuFor(player, player->GetGossipTextId(creature), creature);
}

void ShowProfessionMenu(Player* player, Creature* creature)
{
    MultiTrainerManager& manager = MultiTrainerManager::Instance();
    MultiTrainerConfig const config = manager.GetConfig();
    manager.ClearSelection(player);
    ClearGossipMenuFor(player);

    for (TrainerRoute const& route : PROFESSION_TRAINER_ROUTES)
    {
        if (ResolveTrainer(route.Action, player, config))
            AddGossipItemFor(player, GOSSIP_ICON_TRAINER, route.Label,
                GOSSIP_SENDER_MAIN, route.Action);
    }

    AddGossipItemFor(player, GOSSIP_ICON_CHAT, "Back to all training.",
        GOSSIP_SENDER_MAIN, ACTION_MAIN_MENU);
    SendGossipMenuFor(player, player->GetGossipTextId(creature), creature);
}

void OpenTrainer(Player* player, Creature* creature, uint32 action)
{
    MultiTrainerManager& manager = MultiTrainerManager::Instance();
    MultiTrainerConfig const config = manager.GetConfig();
    std::optional<ResolvedTrainer> resolved = ResolveTrainer(action, player, config);
    if (!resolved || !resolved->Instance->IsTrainerValidForPlayer(player))
    {
        manager.ClearSelection(player);
        CloseGossipMenuFor(player);
        if (config.Debug)
            LOG_DEBUG("module", "MultiTrainer: rejected action {} for player {}", action, player->GetName());
        return;
    }

    if (player->HasUnitState(UNIT_STATE_DIED))
        player->RemoveAurasByType(SPELL_AURA_FEIGN_DEATH);

    creature->PauseMovementForInteraction();
    player->PlayerTalkClass->GetGossipMenu().SetSenderGUID(creature->GetGUID());
    manager.SetSelection(player, creature, action);
    resolved->Instance->SendSpells(creature, player, player->GetSession()->GetSessionDbLocaleIndex());

    if (config.Debug)
    {
        LOG_DEBUG("module", "MultiTrainer: player {} opened route {} through creature {}",
            player->GetName(), action, creature->GetGUID().ToString());
    }
}

bool HandleTrainerBuyPacket(WorldSession* session, WorldPacket const& packet)
{
    if (!session || packet.GetOpcode() != CMSG_TRAINER_BUY_SPELL)
        return false;

    Player* player = session->GetPlayer();
    MultiTrainerManager& manager = MultiTrainerManager::Instance();
    std::optional<ActiveTrainerSelection> selection = manager.GetSelection(player);
    if (!player || !selection)
        return false;

    ObjectGuid trainerGuid;
    int32 spellId = 0;
    try
    {
        WorldPacket packetCopy(packet);
        packetCopy.rpos(0);
        packetCopy >> trainerGuid >> spellId;
        if (packetCopy.rpos() != packetCopy.size())
        {
            manager.ClearSelection(player);
            return true;
        }
    }
    catch (ByteBufferException const&)
    {
        manager.ClearSelection(player);
        return true;
    }

    if (trainerGuid != selection->ShellGuid)
    {
        manager.ClearSelection(player);
        return false;
    }

    MultiTrainerConfig const config = manager.GetConfig();
    if (!config.Enabled || spellId <= 0)
    {
        manager.ClearSelection(player);
        return true;
    }

    Creature* creature = player->GetNPCIfCanInteractWith(trainerGuid, UNIT_NPC_FLAG_TRAINER);
    if (!creature || creature->GetEntry() != selection->ShellEntry ||
        player->PlayerTalkClass->GetGossipMenu().GetSenderGUID() != trainerGuid)
    {
        manager.ClearSelection(player);
        return true;
    }

    std::optional<ResolvedTrainer> resolved = ResolveTrainer(selection->Action, player, config);
    if (!resolved || !resolved->Instance->IsTrainerValidForPlayer(player))
    {
        manager.ClearSelection(player);
        return true;
    }

    if (player->HasUnitState(UNIT_STATE_DIED))
        player->RemoveAurasByType(SPELL_AURA_FEIGN_DEATH);

    resolved->Instance->TeachSpell(creature, player, static_cast<uint32>(spellId));
    manager.RefreshSelection(player, *selection);

    if (config.Debug)
    {
        LOG_DEBUG("module", "MultiTrainer: routed spell {} purchase for player {} through route {}",
            spellId, player->GetName(), selection->Action);
    }

    return true;
}

class MultiTrainerWorldScript final : public WorldScript
{
public:
    MultiTrainerWorldScript() : WorldScript("MultiTrainerWorldScript", {
        WORLDHOOK_ON_AFTER_CONFIG_LOAD
    }) { }

    void OnAfterConfigLoad(bool /*reload*/) override
    {
        MultiTrainerManager::Instance().LoadConfig();
    }
};

class MultiTrainerCreatureScript final : public CreatureScript
{
public:
    MultiTrainerCreatureScript() : CreatureScript("npc_multitrainer") { }

    bool OnGossipHello(Player* player, Creature* creature) override
    {
        MultiTrainerManager& manager = MultiTrainerManager::Instance();
        manager.ClearSelection(player);
        MultiTrainerConfig const config = manager.GetConfig();
        if (!config.Enabled)
        {
            CloseGossipMenuFor(player);
            return true;
        }

        ShowMainMenu(player, creature);
        return true;
    }

    bool OnGossipSelect(Player* player, Creature* creature, uint32 sender, uint32 action) override
    {
        MultiTrainerManager& manager = MultiTrainerManager::Instance();
        MultiTrainerConfig const config = manager.GetConfig();
        if (!config.Enabled)
        {
            manager.ClearSelection(player);
            CloseGossipMenuFor(player);
            return true;
        }

        if (sender != GOSSIP_SENDER_MAIN)
        {
            manager.ClearSelection(player);
            CloseGossipMenuFor(player);
            return true;
        }

        if (action == ACTION_PROFESSION_MENU && config.ProfessionTraining)
            ShowProfessionMenu(player, creature);
        else if (action == ACTION_MAIN_MENU)
            ShowMainMenu(player, creature);
        else
            OpenTrainer(player, creature, action);

        return true;
    }
};

class MultiTrainerServerScript final : public ServerScript
{
public:
    MultiTrainerServerScript() : ServerScript("MultiTrainerServerScript", {
        SERVERHOOK_CAN_PACKET_RECEIVE
    }) { }

    bool CanPacketReceive(WorldSession* session, WorldPacket const& packet) override
    {
        return !HandleTrainerBuyPacket(session, packet);
    }
};

class MultiTrainerPlayerScript final : public PlayerScript
{
public:
    MultiTrainerPlayerScript() : PlayerScript("MultiTrainerPlayerScript", {
        PLAYERHOOK_ON_BEFORE_LOGOUT,
        PLAYERHOOK_ON_MAP_CHANGED,
        PLAYERHOOK_ON_BEFORE_TELEPORT
    }) { }

    void OnPlayerBeforeLogout(Player* player) override
    {
        MultiTrainerManager::Instance().ClearSelection(player);
    }

    void OnPlayerMapChanged(Player* player) override
    {
        MultiTrainerManager::Instance().ClearSelection(player);
    }

    bool OnPlayerBeforeTeleport(Player* player, uint32, float, float, float, float, uint32, Unit*) override
    {
        MultiTrainerManager::Instance().ClearSelection(player);
        return true;
    }
};
}

void AddSC_mod_multitrainer()
{
    new MultiTrainerWorldScript();
    new MultiTrainerCreatureScript();
    new MultiTrainerServerScript();
    new MultiTrainerPlayerScript();
}
