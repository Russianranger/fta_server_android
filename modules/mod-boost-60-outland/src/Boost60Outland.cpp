#include "ScriptMgr.h"
#include "ScriptedGossip.h"
#include "LevelingChallengeMgr.h"
#include "Player.h"
#include "WorldSession.h"
#include "Chat.h"
#include "Config.h"
#include "DatabaseEnv.h"
#include "ObjectMgr.h"
#include "Item.h"
#include "ItemTemplate.h"
#include "Log.h"
#include "Util.h"
#include "IndividualProgression.h"

#include <algorithm>
#include <array>
#include <cstdint>
#include <mutex>
#include <set>
#include <sstream>
#include <string>
#include <vector>

namespace Boost60Outland
{
    constexpr uint32 NPC_ENTRY = 601060;
    // Highest item entry in the original 3.3.5a (12340) Item.dbc.
    constexpr uint32 MAX_WOTLK_ITEM_ENTRY = 56806;

    constexpr bool IsWotlkItemEntry(uint32 entry)
    {
        return entry > 0 && entry <= MAX_WOTLK_ITEM_ENTRY;
    }

    enum BoostRole : uint8
    {
        ROLE_MELEE_DPS  = 1,
        ROLE_RANGED_DPS = 2,
        ROLE_CASTER_DPS = 3,
        ROLE_HEALER     = 4,
        ROLE_TANK       = 5
    };

    enum GossipAction : uint32
    {
        ACTION_ROLE_BASE                   = 100,
        ACTION_PROGRESS_UNCHANGED_BASE     = 200,
        ACTION_PROGRESS_RECOMMENDED_BASE   = 220,
        ACTION_CONFIRM_UNCHANGED_BASE      = 300,
        ACTION_CONFIRM_RECOMMENDED_BASE    = 320,
        ACTION_PREVIEW_BASE                = 400,
        ACTION_EXPLAIN                     = 800,
        ACTION_CANCEL                      = 900
    };

    enum IndividualProgressionChoice : uint8
    {
        IP_CHOICE_UNCHANGED   = 0,
        IP_CHOICE_RECOMMENDED = 1
    };

    constexpr uint32 ACTION_ROLE_RANGE = 20;

    enum ItemClassIds : uint8
    {
        ITEM_CLASS_WEAPON = 2,
        ITEM_CLASS_ARMOR  = 4
    };

    enum WeaponSubClassIds : uint8
    {
        WEAPON_AXE          = 0,
        WEAPON_AXE2         = 1,
        WEAPON_BOW          = 2,
        WEAPON_GUN          = 3,
        WEAPON_MACE         = 4,
        WEAPON_MACE2        = 5,
        WEAPON_POLEARM      = 6,
        WEAPON_SWORD        = 7,
        WEAPON_SWORD2       = 8,
        WEAPON_STAFF        = 10,
        WEAPON_FIST         = 13,
        WEAPON_DAGGER       = 15,
        WEAPON_THROWN       = 16,
        WEAPON_CROSSBOW     = 18,
        WEAPON_WAND         = 19
    };

    enum ArmorSubClassIds : uint8
    {
        ARMOR_MISC   = 0,
        ARMOR_CLOTH  = 1,
        ARMOR_LEATHER= 2,
        ARMOR_MAIL   = 3,
        ARMOR_PLATE  = 4,
        ARMOR_SHIELD = 6
    };

    enum InventoryTypeIds : uint8
    {
        INV_NON_EQUIP      = 0,
        INV_HEAD           = 1,
        INV_NECK           = 2,
        INV_SHOULDERS      = 3,
        INV_BODY           = 4,
        INV_CHEST          = 5,
        INV_WAIST          = 6,
        INV_LEGS           = 7,
        INV_FEET           = 8,
        INV_WRISTS         = 9,
        INV_HANDS          = 10,
        INV_FINGER         = 11,
        INV_TRINKET        = 12,
        INV_WEAPON         = 13,
        INV_SHIELD         = 14,
        INV_RANGED         = 15,
        INV_CLOAK          = 16,
        INV_2HWEAPON       = 17,
        INV_BAG            = 18,
        INV_TABARD         = 19,
        INV_ROBE           = 20,
        INV_WEAPONMAINHAND = 21,
        INV_WEAPONOFFHAND  = 22,
        INV_HOLDABLE       = 23,
        INV_THROWN         = 25,
        INV_RANGEDRIGHT    = 26
    };

    enum WotlkItemModType : uint8
    {
        ITEM_MOD_MANA                 = 0,
        ITEM_MOD_HEALTH               = 1,
        ITEM_MOD_AGILITY              = 3,
        ITEM_MOD_STRENGTH             = 4,
        ITEM_MOD_INTELLECT            = 5,
        ITEM_MOD_SPIRIT               = 6,
        ITEM_MOD_STAMINA              = 7,
        ITEM_MOD_DEFENSE_SKILL_RATING = 12,
        ITEM_MOD_DODGE_RATING         = 13,
        ITEM_MOD_PARRY_RATING         = 14,
        ITEM_MOD_BLOCK_RATING         = 15,
        ITEM_MOD_HIT_MELEE_RATING     = 16,
        ITEM_MOD_HIT_RANGED_RATING    = 17,
        ITEM_MOD_HIT_SPELL_RATING     = 18,
        ITEM_MOD_CRIT_MELEE_RATING    = 19,
        ITEM_MOD_CRIT_RANGED_RATING   = 20,
        ITEM_MOD_CRIT_SPELL_RATING    = 21,
        ITEM_MOD_HIT_RATING           = 31,
        ITEM_MOD_CRIT_RATING          = 32,
        ITEM_MOD_HASTE_RATING         = 36,
        ITEM_MOD_EXPERTISE_RATING     = 37,
        ITEM_MOD_ATTACK_POWER         = 38,
        ITEM_MOD_RANGED_ATTACK_POWER  = 39,
        ITEM_MOD_SPELL_HEALING_DONE   = 41,
        ITEM_MOD_SPELL_DAMAGE_DONE    = 42,
        ITEM_MOD_MANA_REGENERATION    = 43,
        ITEM_MOD_SPELL_POWER          = 45,
        ITEM_MOD_BLOCK_VALUE          = 48
    };

    enum ItemQualityIds : uint8
    {
        ITEM_QUALITY_POOR     = 0,
        ITEM_QUALITY_COMMON   = 1,
        ITEM_QUALITY_UNCOMMON = 2
    };

    enum RejectReason : uint8
    {
        REJECT_MISSING_ITEM = 0,
        REJECT_ITEM_ENTRY,
        REJECT_QUALITY,
        REJECT_ITEM_LEVEL,
        REJECT_REQUIRED_LEVEL,
        REJECT_CLASS_MASK,
        REJECT_RACE_MASK,
        REJECT_INVENTORY_TYPE,
        REJECT_ARMOR_SUBCLASS,
        REJECT_WEAPON_SUBCLASS,
        REJECT_ITEM_SET,
        REJECT_SOCKETED_ITEM,
        REJECT_EXCLUDED_NAME,
        REJECT_ROLE_STATS,
        REJECT_RANDOM_SUFFIX,
        REJECT_REPUTATION,
        REJECT_CAN_EQUIP,
        REJECT_COUNT
    };

    struct ItemCandidate
    {
        uint32 Entry = 0;
        std::string Name;
        uint32 Quality = 0;
        uint8 ItemClass = 0;
        uint8 SubClass = 0;
        uint8 InventoryType = 0;
        int32 AllowableClass = 0;
        int32 AllowableRace = 0;
        uint32 ItemLevel = 0;
        uint32 RequiredLevel = 0;
        int32 RandomProperty = 0;
        int32 RandomSuffix = 0;
        uint32 ItemSet = 0;
        uint32 RequiredReputationFaction = 0;
        uint32 RequiredReputationRank = 0;
        bool HasSockets = false;
        bool ExcludedName = false;
        float DmgMin = 0.0f;
        float DmgMax = 0.0f;
        uint32 Delay = 0;
        uint32 Armor = 0;
        std::array<int32, 10> StatType{};
        std::array<int32, 10> StatValue{};
        double Score = 0.0;
    };

    struct GearSlotSpec
    {
        uint8 EquipSlot;
        uint8 ItemClass;
        std::vector<uint8> InventoryTypes;
        std::vector<uint8> SubClasses;
        bool Weapon;
        bool PreferArmorValue;
        std::string Label;
    };

    struct EffectiveConfig
    {
        uint32 TargetLevel = 60;
        uint32 MaxEligibleLevel = 0;
        uint32 MinItemLevel = 80;
        uint32 MaxItemLevel = 105;
        uint32 MinItemQuality = ITEM_QUALITY_UNCOMMON;
        uint32 MaxItemQuality = ITEM_QUALITY_UNCOMMON;
        uint32 MinRequiredLevel = 0;
        uint32 RequiredLevelRelaxBelowTarget = 15;
        uint32 EffectiveRequiredLevelFloor = 45;
        bool RelaxRequiredLevelIfEmpty = true;
        bool RelaxItemLevelIfEmpty = true;
        bool AllowRandomEnchantedGreens = false;
        bool FallbackToRandomEnchantedGreens = true;
        bool ExcludeItemSets = true;
        bool ExcludeSocketedItems = false;
        bool PreferItemSets = false;
        bool ValidateOverrides = true;
        bool Debug = false;
        uint32 DebugTopCandidates = 5;
    };

    struct GearOverride
    {
        uint8 Class = 0;
        BoostRole Role = ROLE_MELEE_DPS;
        uint8 Slot = 0;
        uint32 Item = 0;
    };

    struct RejectCounters
    {
        std::array<uint32, REJECT_COUNT> Counts{};

        void Add(RejectReason reason)
        {
            ++Counts[reason];
        }
    };

    bool Enabled()
    {
        return sConfigMgr->GetOption<bool>("Boost60Outland.Enable", true);
    }

    uint32 TargetLevel()
    {
        uint32 level = sConfigMgr->GetOption<uint32>("Boost60Outland.TargetLevel", 60);
        if (level < 1)
            level = 1;
        if (level > 80)
            level = 80;
        return level;
    }

    uint32 MaxEligibleLevel()
    {
        return sConfigMgr->GetOption<uint32>("Boost60Outland.MaxEligibleLevel", 0);
    }

    uint32 MinRequiredLevel()
    {
        return sConfigMgr->GetOption<uint32>("Boost60Outland.MinRequiredLevel", 0);
    }

    uint32 RequiredLevelRelaxBelowTarget()
    {
        return sConfigMgr->GetOption<uint32>("Boost60Outland.RequiredLevelRelaxBelowTarget", 15);
    }

    bool RelaxRequiredLevelIfEmpty()
    {
        return sConfigMgr->GetOption<bool>("Boost60Outland.RelaxRequiredLevelIfEmpty", true);
    }

    bool RelaxItemLevelIfEmpty()
    {
        return sConfigMgr->GetOption<bool>("Boost60Outland.RelaxItemLevelIfEmpty", true);
    }

    uint32 MinItemLevel()
    {
        return sConfigMgr->GetOption<uint32>("Boost60Outland.MinItemLevel", 80);
    }

    uint32 MaxItemLevel()
    {
        return sConfigMgr->GetOption<uint32>("Boost60Outland.MaxItemLevel", 105);
    }

    uint32 MaxItemQuality()
    {
        return std::min<uint32>(sConfigMgr->GetOption<uint32>("Boost60Outland.MaxItemQuality", ITEM_QUALITY_UNCOMMON), 7);
    }

    bool ExcludeItemSets()
    {
        return sConfigMgr->GetOption<bool>("Boost60Outland.ExcludeItemSets", true);
    }

    bool ExcludeSocketedItems()
    {
        return sConfigMgr->GetOption<bool>("Boost60Outland.ExcludeSocketedItems", false);
    }

    bool PreferItemSets()
    {
        return sConfigMgr->GetOption<bool>("Boost60Outland.PreferItemSets", false);
    }

    bool ValidateOverrides()
    {
        return sConfigMgr->GetOption<bool>("Boost60Outland.ValidateOverrides", true);
    }

    bool Debug()
    {
        return sConfigMgr->GetOption<bool>("Boost60Outland.Debug", false);
    }

    uint32 DebugTopCandidates()
    {
        return sConfigMgr->GetOption<uint32>("Boost60Outland.DebugTopCandidates", 5);
    }

    bool AllowRandomEnchantedGreens()
    {
        return sConfigMgr->GetOption<bool>("Boost60Outland.AllowRandomEnchantedGreens", false);
    }

    bool FallbackToRandomEnchantedGreens()
    {
        return sConfigMgr->GetOption<bool>("Boost60Outland.FallbackToRandomEnchantedGreens", true);
    }

    bool OnePerCharacter()
    {
        return sConfigMgr->GetOption<bool>("Boost60Outland.OnePerCharacter", true);
    }

    bool RequireBelowTargetLevel()
    {
        return sConfigMgr->GetOption<bool>("Boost60Outland.RequireBelowTargetLevel", true);
    }

    bool LearnBasicProficiencies()
    {
        return sConfigMgr->GetOption<bool>("Boost60Outland.LearnBasicProficiencies", true);
    }

    uint32 BagItem()
    {
        return sConfigMgr->GetOption<uint32>("Boost60Outland.BagItem", 21841); // Netherweave Bag
    }

    uint32 BagCount()
    {
        return sConfigMgr->GetOption<uint32>("Boost60Outland.BagCount", 4);
    }

    int32 StartingMoneyCopper()
    {
        return sConfigMgr->GetOption<int32>("Boost60Outland.StartingMoneyCopper", 100000); // 10g
    }

    ProgressionState RecommendedIndividualProgressionState(uint32 targetLevel)
    {
        switch (targetLevel)
        {
            case 60:
                return PROGRESSION_PRE_TBC;
            case 70:
                return PROGRESSION_TBC_TIER_5;
            default:
                return PROGRESSION_START;
        }
    }

    char const* RecommendedIndividualProgressionName(uint32 targetLevel)
    {
        switch (targetLevel)
        {
            case 60:
                return "the beginning of Outland";
            case 70:
                return "the beginning of Northrend";
            default:
                return "";
        }
    }

    bool HasRecommendedIndividualProgressionChoice(EffectiveConfig const& cfg)
    {
        ProgressionState const state = RecommendedIndividualProgressionState(cfg.TargetLevel);
        if (state == PROGRESSION_START || !sIndividualProgression->enabled)
            return false;

        return !sIndividualProgression->progressionLimit || state <= sIndividualProgression->progressionLimit;
    }

    uint32 ActionForProgressionChoice(IndividualProgressionChoice choice, BoostRole role)
    {
        return (choice == IP_CHOICE_RECOMMENDED ? ACTION_PROGRESS_RECOMMENDED_BASE : ACTION_PROGRESS_UNCHANGED_BASE) + uint32(role);
    }

    uint32 ActionForConfirmation(IndividualProgressionChoice choice, BoostRole role)
    {
        return (choice == IP_CHOICE_RECOMMENDED ? ACTION_CONFIRM_RECOMMENDED_BASE : ACTION_CONFIRM_UNCHANGED_BASE) + uint32(role);
    }

    bool IsActionInRange(uint32 action, uint32 base)
    {
        return action > base && action < base + ACTION_ROLE_RANGE;
    }

    BoostRole RoleFromAction(uint32 action, uint32 base)
    {
        return BoostRole(action - base);
    }

    uint32 ClassMask(Player const* player)
    {
        return uint32(1) << (player->getClass() - 1);
    }

    uint32 RaceMask(Player const* player)
    {
        return RaceMaskFromId(player->getRace(true));
    }

    bool MaskAllows(int32 allowableMask, uint32 playerMask)
    {
        return allowableMask == -1 || (allowableMask > 0 && (uint32(allowableMask) & playerMask) != 0);
    }

    uint32 MinItemQualityForCap(uint32 maxQuality)
    {
        if (maxQuality == ITEM_QUALITY_UNCOMMON)
            return ITEM_QUALITY_UNCOMMON;

        if (maxQuality > ITEM_QUALITY_UNCOMMON)
            return ITEM_QUALITY_UNCOMMON;

        return ITEM_QUALITY_POOR;
    }

    uint32 EffectiveRequiredLevelFloor(uint32 targetLevel)
    {
        uint32 configuredFloor = MinRequiredLevel();
        if (configuredFloor)
            return configuredFloor;

        uint32 relaxBelowTarget = RequiredLevelRelaxBelowTarget();
        if (relaxBelowTarget >= targetLevel)
            return 1;

        return std::max<uint32>(1, targetLevel - relaxBelowTarget);
    }

    EffectiveConfig GetEffectiveConfig()
    {
        EffectiveConfig cfg;
        cfg.TargetLevel = TargetLevel();
        cfg.MaxEligibleLevel = MaxEligibleLevel();
        cfg.MinItemLevel = MinItemLevel();
        cfg.MaxItemLevel = MaxItemLevel();
        cfg.MaxItemQuality = MaxItemQuality();
        cfg.MinItemQuality = MinItemQualityForCap(cfg.MaxItemQuality);
        cfg.MinRequiredLevel = MinRequiredLevel();
        cfg.RequiredLevelRelaxBelowTarget = RequiredLevelRelaxBelowTarget();
        cfg.EffectiveRequiredLevelFloor = EffectiveRequiredLevelFloor(cfg.TargetLevel);
        cfg.RelaxRequiredLevelIfEmpty = RelaxRequiredLevelIfEmpty();
        cfg.RelaxItemLevelIfEmpty = RelaxItemLevelIfEmpty();
        cfg.AllowRandomEnchantedGreens = AllowRandomEnchantedGreens();
        cfg.FallbackToRandomEnchantedGreens = FallbackToRandomEnchantedGreens();
        cfg.ExcludeItemSets = ExcludeItemSets();
        cfg.ExcludeSocketedItems = ExcludeSocketedItems();
        cfg.PreferItemSets = PreferItemSets();
        cfg.ValidateOverrides = ValidateOverrides();
        cfg.Debug = Debug();
        cfg.DebugTopCandidates = DebugTopCandidates();
        return cfg;
    }

    char const* RejectReasonName(RejectReason reason)
    {
        switch (reason)
        {
            case REJECT_MISSING_ITEM:     return "missing item";
            case REJECT_ITEM_ENTRY:       return "item entry";
            case REJECT_QUALITY:          return "quality";
            case REJECT_ITEM_LEVEL:       return "item level";
            case REJECT_REQUIRED_LEVEL:   return "required level";
            case REJECT_CLASS_MASK:       return "class mask";
            case REJECT_RACE_MASK:        return "race mask";
            case REJECT_INVENTORY_TYPE:   return "inventory type";
            case REJECT_ARMOR_SUBCLASS:   return "armor subclass";
            case REJECT_WEAPON_SUBCLASS:  return "weapon subclass";
            case REJECT_ITEM_SET:         return "item set";
            case REJECT_SOCKETED_ITEM:    return "socketed item";
            case REJECT_EXCLUDED_NAME:    return "excluded name";
            case REJECT_ROLE_STATS:       return "role stats";
            case REJECT_RANDOM_SUFFIX:    return "random suffix/property";
            case REJECT_REPUTATION:       return "reputation requirement";
            case REJECT_CAN_EQUIP:        return "CanEquipItem";
            case REJECT_COUNT:            break;
        }

        return "unknown";
    }

    char const* RejectReasonKey(RejectReason reason)
    {
        switch (reason)
        {
            case REJECT_MISSING_ITEM:     return "missing_item";
            case REJECT_ITEM_ENTRY:       return "item_entry";
            case REJECT_QUALITY:          return "quality";
            case REJECT_ITEM_LEVEL:       return "item_level";
            case REJECT_REQUIRED_LEVEL:   return "required_level";
            case REJECT_CLASS_MASK:       return "class_mask";
            case REJECT_RACE_MASK:        return "race_mask";
            case REJECT_INVENTORY_TYPE:   return "inventory_type";
            case REJECT_ARMOR_SUBCLASS:   return "armor_subclass";
            case REJECT_WEAPON_SUBCLASS:  return "weapon_subclass";
            case REJECT_ITEM_SET:         return "item_set";
            case REJECT_SOCKETED_ITEM:    return "socketed_item";
            case REJECT_EXCLUDED_NAME:    return "excluded_name";
            case REJECT_ROLE_STATS:       return "role_stats";
            case REJECT_RANDOM_SUFFIX:    return "random_suffix_property";
            case REJECT_REPUTATION:       return "reputation_requirement";
            case REJECT_CAN_EQUIP:        return "CanEquipItem";
            case REJECT_COUNT:            break;
        }

        return "unknown";
    }

    void DebugLog(std::string const& message)
    {
        if (Debug())
            LOG_INFO("module", "Boost60Outland: {}", message);
    }

    void DebugLogEffectiveConfig(EffectiveConfig const& cfg)
    {
        if (!cfg.Debug)
            return;

        static bool logged = false;
        if (logged)
            return;

        logged = true;
        LOG_INFO("module",
            "Boost60Outland config: TargetLevel={} MaxEligibleLevel={} MinItemLevel={} MaxItemLevel={} "
            "MinItemQuality={} MaxItemQuality={} MinRequiredLevel={} RequiredLevelRelaxBelowTarget={} "
            "EffectiveRequiredLevelFloor={} RelaxRequiredLevelIfEmpty={} RelaxItemLevelIfEmpty={} "
            "AllowRandomEnchantedGreens={} FallbackToRandomEnchantedGreens={} ExcludeItemSets={} "
            "ExcludeSocketedItems={} PreferItemSets={} ValidateOverrides={} DebugTopCandidates={}",
            cfg.TargetLevel, cfg.MaxEligibleLevel, cfg.MinItemLevel, cfg.MaxItemLevel, cfg.MinItemQuality,
            cfg.MaxItemQuality, cfg.MinRequiredLevel, cfg.RequiredLevelRelaxBelowTarget,
            cfg.EffectiveRequiredLevelFloor, cfg.RelaxRequiredLevelIfEmpty, cfg.RelaxItemLevelIfEmpty,
            cfg.AllowRandomEnchantedGreens, cfg.FallbackToRandomEnchantedGreens, cfg.ExcludeItemSets,
            cfg.ExcludeSocketedItems, cfg.PreferItemSets, cfg.ValidateOverrides, cfg.DebugTopCandidates);
    }

    std::string JoinUint8(std::vector<uint8> const& values)
    {
        std::ostringstream out;
        for (std::size_t i = 0; i < values.size(); ++i)
        {
            if (i)
                out << ',';
            out << uint32(values[i]);
        }
        return out.str();
    }

    bool ContainsUint8(std::vector<uint8> const& values, uint32 value)
    {
        return std::find(values.begin(), values.end(), uint8(value)) != values.end();
    }

    void Send(Player* player, std::string const& text)
    {
        ChatHandler(player->GetSession()).SendSysMessage(text.c_str());
    }

    std::string GearChoiceName(Player const* player, BoostRole role)
    {
        switch (role)
        {
            case ROLE_MELEE_DPS:
                switch (player->getClass())
                {
                    case CLASS_WARRIOR:
                    case CLASS_PALADIN:
                    case CLASS_DEATH_KNIGHT:
                        return "strength starter gear";
                    case CLASS_ROGUE:
                    case CLASS_DRUID:
                    case CLASS_SHAMAN:
                        return "agility starter gear";
                    default:
                        return "combat starter gear";
                }
            case ROLE_RANGED_DPS:
                return "ranged starter gear";
            case ROLE_CASTER_DPS:
                return "spellcaster starter gear";
            case ROLE_HEALER:
                return "healer starter gear";
            case ROLE_TANK:
                return "defensive starter gear";
        }

        return "unknown gear";
    }

    bool IsStrengthMeleeClass(Player const* player)
    {
        switch (player->getClass())
        {
            case CLASS_WARRIOR:
            case CLASS_PALADIN:
            case CLASS_DEATH_KNIGHT:
                return true;
            default:
                return false;
        }
    }

    bool IsAgilityMeleeClass(Player const* player)
    {
        switch (player->getClass())
        {
            case CLASS_ROGUE:
            case CLASS_HUNTER:
            case CLASS_SHAMAN:
            case CLASS_DRUID:
                return true;
            default:
                return false;
        }
    }

    uint8 ArmorSubclassFor(Player const* player, BoostRole /*role*/, uint32 targetLevel)
    {
        switch (player->getClass())
        {
            case CLASS_MAGE:
            case CLASS_PRIEST:
            case CLASS_WARLOCK:
                return ARMOR_CLOTH;
            case CLASS_ROGUE:
            case CLASS_DRUID:
                return ARMOR_LEATHER;
            case CLASS_HUNTER:
            case CLASS_SHAMAN:
                return targetLevel >= 40 ? ARMOR_MAIL : ARMOR_LEATHER;
            case CLASS_WARRIOR:
            case CLASS_PALADIN:
                return targetLevel >= 40 ? ARMOR_PLATE : ARMOR_MAIL;
            case CLASS_DEATH_KNIGHT:
                return ARMOR_PLATE;
            default:
                return ARMOR_CLOTH;
        }
    }

    bool RoleAllowed(Player const* player, BoostRole role)
    {
        switch (player->getClass())
        {
            case CLASS_WARRIOR:
                return role == ROLE_MELEE_DPS;
            case CLASS_PALADIN:
                return role == ROLE_MELEE_DPS;
            case CLASS_HUNTER:
                return role == ROLE_RANGED_DPS;
            case CLASS_ROGUE:
                return role == ROLE_MELEE_DPS;
            case CLASS_PRIEST:
                return role == ROLE_CASTER_DPS;
            case CLASS_DEATH_KNIGHT:
                return role == ROLE_MELEE_DPS;
            case CLASS_SHAMAN:
                return role == ROLE_MELEE_DPS || role == ROLE_CASTER_DPS;
            case CLASS_MAGE:
                return role == ROLE_CASTER_DPS;
            case CLASS_WARLOCK:
                return role == ROLE_CASTER_DPS;
            case CLASS_DRUID:
                return role == ROLE_MELEE_DPS || role == ROLE_CASTER_DPS;
            default:
                return false;
        }
    }

    std::vector<BoostRole> AllowedRoles(Player const* player)
    {
        std::vector<BoostRole> roles;
        for (BoostRole role : { ROLE_MELEE_DPS, ROLE_RANGED_DPS, ROLE_CASTER_DPS })
        {
            if (RoleAllowed(player, role))
                roles.push_back(role);
        }
        return roles;
    }

    bool HasClaimed(Player const* player)
    {
        if (!OnePerCharacter())
            return false;

        std::ostringstream q;
        q << "SELECT 1 FROM mod_boost60_claims WHERE `guid` = " << player->GetGUID().GetCounter() << " LIMIT 1";
        QueryResult result = CharacterDatabase.Query(q.str().c_str());
        return bool(result);
    }

    void RecordClaim(Player const* player, BoostRole role)
    {
        std::ostringstream q;
        q << "REPLACE INTO mod_boost60_claims (`guid`, `account`, `role`) VALUES ("
          << player->GetGUID().GetCounter() << ", "
          << player->GetSession()->GetAccountId() << ", "
          << uint32(role) << ")";
        CharacterDatabase.Execute(q.str().c_str());
    }

    void DeleteClaim(CharacterDatabaseTransaction trans, uint32 guid)
    {
        trans->Append("DELETE FROM mod_boost60_claims WHERE `guid` = {}", guid);
    }

    void LearnSpellIfMissing(Player* player, uint32 spellId)
    {
        if (!spellId || player->HasSpell(spellId))
            return;

        player->learnSpell(spellId, false);
    }

    void LearnBasicProficienciesFor(Player* player)
    {
        if (!LearnBasicProficiencies())
            return;

        constexpr uint32 SPELL_CLOTH       = 9078;
        constexpr uint32 SPELL_LEATHER     = 9077;
        constexpr uint32 SPELL_MAIL        = 8737;
        constexpr uint32 SPELL_PLATE       = 750;
        constexpr uint32 SPELL_SHIELD      = 9116;
        constexpr uint32 SPELL_DAGGER      = 1180;
        constexpr uint32 SPELL_FIST        = 15590;
        constexpr uint32 SPELL_AXE         = 196;
        constexpr uint32 SPELL_AXE2        = 197;
        constexpr uint32 SPELL_MACE        = 198;
        constexpr uint32 SPELL_MACE2       = 199;
        constexpr uint32 SPELL_POLEARM     = 200;
        constexpr uint32 SPELL_SWORD       = 201;
        constexpr uint32 SPELL_SWORD2      = 202;
        constexpr uint32 SPELL_STAFF       = 227;
        constexpr uint32 SPELL_THROWN      = 2567;
        constexpr uint32 SPELL_BOW         = 264;
        constexpr uint32 SPELL_GUN         = 266;
        constexpr uint32 SPELL_WAND        = 5009;
        constexpr uint32 SPELL_CROSSBOW    = 5011;

        LearnSpellIfMissing(player, SPELL_CLOTH);

        switch (player->getClass())
        {
            case CLASS_WARRIOR:
                LearnSpellIfMissing(player, SPELL_LEATHER);
                LearnSpellIfMissing(player, SPELL_MAIL);
                LearnSpellIfMissing(player, SPELL_PLATE);
                LearnSpellIfMissing(player, SPELL_SHIELD);
                LearnSpellIfMissing(player, SPELL_AXE);
                LearnSpellIfMissing(player, SPELL_AXE2);
                LearnSpellIfMissing(player, SPELL_MACE);
                LearnSpellIfMissing(player, SPELL_MACE2);
                LearnSpellIfMissing(player, SPELL_POLEARM);
                LearnSpellIfMissing(player, SPELL_SWORD);
                LearnSpellIfMissing(player, SPELL_SWORD2);
                LearnSpellIfMissing(player, SPELL_DAGGER);
                LearnSpellIfMissing(player, SPELL_FIST);
                LearnSpellIfMissing(player, SPELL_THROWN);
                LearnSpellIfMissing(player, SPELL_BOW);
                LearnSpellIfMissing(player, SPELL_GUN);
                LearnSpellIfMissing(player, SPELL_CROSSBOW);
                break;
            case CLASS_PALADIN:
                LearnSpellIfMissing(player, SPELL_LEATHER);
                LearnSpellIfMissing(player, SPELL_MAIL);
                LearnSpellIfMissing(player, SPELL_PLATE);
                LearnSpellIfMissing(player, SPELL_SHIELD);
                LearnSpellIfMissing(player, SPELL_AXE);
                LearnSpellIfMissing(player, SPELL_AXE2);
                LearnSpellIfMissing(player, SPELL_MACE);
                LearnSpellIfMissing(player, SPELL_MACE2);
                LearnSpellIfMissing(player, SPELL_POLEARM);
                LearnSpellIfMissing(player, SPELL_SWORD);
                LearnSpellIfMissing(player, SPELL_SWORD2);
                break;
            case CLASS_HUNTER:
                LearnSpellIfMissing(player, SPELL_LEATHER);
                LearnSpellIfMissing(player, SPELL_MAIL);
                LearnSpellIfMissing(player, SPELL_AXE);
                LearnSpellIfMissing(player, SPELL_AXE2);
                LearnSpellIfMissing(player, SPELL_DAGGER);
                LearnSpellIfMissing(player, SPELL_FIST);
                LearnSpellIfMissing(player, SPELL_POLEARM);
                LearnSpellIfMissing(player, SPELL_STAFF);
                LearnSpellIfMissing(player, SPELL_SWORD);
                LearnSpellIfMissing(player, SPELL_SWORD2);
                LearnSpellIfMissing(player, SPELL_THROWN);
                LearnSpellIfMissing(player, SPELL_BOW);
                LearnSpellIfMissing(player, SPELL_GUN);
                LearnSpellIfMissing(player, SPELL_CROSSBOW);
                break;
            case CLASS_ROGUE:
                LearnSpellIfMissing(player, SPELL_LEATHER);
                LearnSpellIfMissing(player, SPELL_DAGGER);
                LearnSpellIfMissing(player, SPELL_FIST);
                LearnSpellIfMissing(player, SPELL_MACE);
                LearnSpellIfMissing(player, SPELL_SWORD);
                LearnSpellIfMissing(player, SPELL_THROWN);
                LearnSpellIfMissing(player, SPELL_BOW);
                LearnSpellIfMissing(player, SPELL_GUN);
                LearnSpellIfMissing(player, SPELL_CROSSBOW);
                break;
            case CLASS_PRIEST:
                LearnSpellIfMissing(player, SPELL_DAGGER);
                LearnSpellIfMissing(player, SPELL_MACE);
                LearnSpellIfMissing(player, SPELL_STAFF);
                LearnSpellIfMissing(player, SPELL_WAND);
                break;
            case CLASS_DEATH_KNIGHT:
                LearnSpellIfMissing(player, SPELL_LEATHER);
                LearnSpellIfMissing(player, SPELL_MAIL);
                LearnSpellIfMissing(player, SPELL_PLATE);
                LearnSpellIfMissing(player, SPELL_AXE);
                LearnSpellIfMissing(player, SPELL_AXE2);
                LearnSpellIfMissing(player, SPELL_MACE);
                LearnSpellIfMissing(player, SPELL_MACE2);
                LearnSpellIfMissing(player, SPELL_POLEARM);
                LearnSpellIfMissing(player, SPELL_SWORD);
                LearnSpellIfMissing(player, SPELL_SWORD2);
                break;
            case CLASS_SHAMAN:
                LearnSpellIfMissing(player, SPELL_LEATHER);
                LearnSpellIfMissing(player, SPELL_MAIL);
                LearnSpellIfMissing(player, SPELL_SHIELD);
                LearnSpellIfMissing(player, SPELL_AXE);
                LearnSpellIfMissing(player, SPELL_AXE2);
                LearnSpellIfMissing(player, SPELL_DAGGER);
                LearnSpellIfMissing(player, SPELL_FIST);
                LearnSpellIfMissing(player, SPELL_MACE);
                LearnSpellIfMissing(player, SPELL_MACE2);
                LearnSpellIfMissing(player, SPELL_STAFF);
                break;
            case CLASS_MAGE:
                LearnSpellIfMissing(player, SPELL_DAGGER);
                LearnSpellIfMissing(player, SPELL_STAFF);
                LearnSpellIfMissing(player, SPELL_SWORD);
                LearnSpellIfMissing(player, SPELL_WAND);
                break;
            case CLASS_WARLOCK:
                LearnSpellIfMissing(player, SPELL_DAGGER);
                LearnSpellIfMissing(player, SPELL_STAFF);
                LearnSpellIfMissing(player, SPELL_SWORD);
                LearnSpellIfMissing(player, SPELL_WAND);
                break;
            case CLASS_DRUID:
                LearnSpellIfMissing(player, SPELL_LEATHER);
                LearnSpellIfMissing(player, SPELL_DAGGER);
                LearnSpellIfMissing(player, SPELL_FIST);
                LearnSpellIfMissing(player, SPELL_MACE);
                LearnSpellIfMissing(player, SPELL_MACE2);
                LearnSpellIfMissing(player, SPELL_POLEARM);
                LearnSpellIfMissing(player, SPELL_STAFF);
                break;
            default:
                break;
        }
    }

    void MaxBoostedSkillsForLevel(Player* player)
    {
        // Keep boosted combat skills aligned with the configured target level.
        player->UpdateSkillsToMaxSkillsForLevel();
        DebugLog("maxed non-profession skills for boosted level");
    }

    double StatWeight(Player const* player, BoostRole role, int32 statType)
    {
        if (role == ROLE_MELEE_DPS)
        {
            switch (statType)
            {
                case ITEM_MOD_STRENGTH:         return IsStrengthMeleeClass(player) ? 6.0 : 1.0;
                case ITEM_MOD_AGILITY:          return IsAgilityMeleeClass(player) ? 6.0 : 1.5;
                case ITEM_MOD_STAMINA:          return 1.2;
                case ITEM_MOD_ATTACK_POWER:     return 3.5;
                case ITEM_MOD_HIT_RATING:       return 5.0;
                case ITEM_MOD_HIT_MELEE_RATING: return 5.0;
                case ITEM_MOD_CRIT_RATING:      return 4.5;
                case ITEM_MOD_CRIT_MELEE_RATING:return 4.5;
                case ITEM_MOD_HASTE_RATING:     return 3.0;
                case ITEM_MOD_EXPERTISE_RATING: return 5.0;
                default:                        return 0.0;
            }
        }

        if (role == ROLE_RANGED_DPS)
        {
            switch (statType)
            {
                case ITEM_MOD_AGILITY:              return 7.0;
                case ITEM_MOD_STAMINA:              return 1.2;
                case ITEM_MOD_ATTACK_POWER:         return 3.0;
                case ITEM_MOD_RANGED_ATTACK_POWER:  return 4.0;
                case ITEM_MOD_HIT_RATING:           return 5.0;
                case ITEM_MOD_HIT_RANGED_RATING:    return 5.0;
                case ITEM_MOD_CRIT_RATING:          return 4.5;
                case ITEM_MOD_CRIT_RANGED_RATING:   return 4.5;
                case ITEM_MOD_HASTE_RATING:         return 3.0;
                case ITEM_MOD_INTELLECT:            return 1.0;
                default:                            return 0.0;
            }
        }

        if (role == ROLE_CASTER_DPS)
        {
            switch (statType)
            {
                case ITEM_MOD_INTELLECT:          return 5.0;
                case ITEM_MOD_SPIRIT:             return player->getClass() == CLASS_PRIEST ? 2.5 : 1.2;
                case ITEM_MOD_STAMINA:            return 1.2;
                case ITEM_MOD_SPELL_POWER:        return 8.0;
                case ITEM_MOD_SPELL_DAMAGE_DONE:  return 8.0;
                case ITEM_MOD_HIT_RATING:         return 5.0;
                case ITEM_MOD_HIT_SPELL_RATING:   return 5.0;
                case ITEM_MOD_CRIT_RATING:        return 4.0;
                case ITEM_MOD_CRIT_SPELL_RATING:  return 4.0;
                case ITEM_MOD_HASTE_RATING:       return 4.0;
                case ITEM_MOD_MANA_REGENERATION:  return 1.5;
                case ITEM_MOD_MANA:               return 0.2;
                default:                          return 0.0;
            }
        }

        return 0.0;
    }

    double RoleSetStatWeight(Player const* player, BoostRole role, int32 statType)
    {
        if (role == ROLE_MELEE_DPS)
        {
            if (IsStrengthMeleeClass(player))
            {
                switch (statType)
                {
                    case ITEM_MOD_STRENGTH:
                    case ITEM_MOD_ATTACK_POWER:
                    case ITEM_MOD_HIT_RATING:
                    case ITEM_MOD_HIT_MELEE_RATING:
                    case ITEM_MOD_CRIT_RATING:
                    case ITEM_MOD_CRIT_MELEE_RATING:
                    case ITEM_MOD_HASTE_RATING:
                    case ITEM_MOD_EXPERTISE_RATING:
                    case ITEM_MOD_DEFENSE_SKILL_RATING:
                    case ITEM_MOD_DODGE_RATING:
                    case ITEM_MOD_PARRY_RATING:
                    case ITEM_MOD_BLOCK_RATING:
                    case ITEM_MOD_BLOCK_VALUE:
                        return 1.0;
                    default:
                        return 0.0;
                }
            }

            switch (statType)
            {
                case ITEM_MOD_AGILITY:
                case ITEM_MOD_ATTACK_POWER:
                case ITEM_MOD_HIT_RATING:
                case ITEM_MOD_HIT_MELEE_RATING:
                case ITEM_MOD_CRIT_RATING:
                case ITEM_MOD_CRIT_MELEE_RATING:
                case ITEM_MOD_HASTE_RATING:
                case ITEM_MOD_EXPERTISE_RATING:
                case ITEM_MOD_DODGE_RATING:
                    return 1.0;
                default:
                    return 0.0;
            }
        }

        if (role == ROLE_RANGED_DPS)
        {
            switch (statType)
            {
                case ITEM_MOD_AGILITY:
                case ITEM_MOD_ATTACK_POWER:
                case ITEM_MOD_RANGED_ATTACK_POWER:
                case ITEM_MOD_HIT_RATING:
                case ITEM_MOD_HIT_RANGED_RATING:
                case ITEM_MOD_CRIT_RATING:
                case ITEM_MOD_CRIT_RANGED_RATING:
                case ITEM_MOD_HASTE_RATING:
                    return 1.0;
                default:
                    return 0.0;
            }
        }

        if (role == ROLE_CASTER_DPS)
        {
            switch (statType)
            {
                case ITEM_MOD_INTELLECT:
                case ITEM_MOD_SPIRIT:
                case ITEM_MOD_SPELL_POWER:
                case ITEM_MOD_SPELL_DAMAGE_DONE:
                case ITEM_MOD_HIT_RATING:
                case ITEM_MOD_HIT_SPELL_RATING:
                case ITEM_MOD_CRIT_RATING:
                case ITEM_MOD_CRIT_SPELL_RATING:
                case ITEM_MOD_HASTE_RATING:
                case ITEM_MOD_MANA_REGENERATION:
                    return 1.0;
                default:
                    return 0.0;
            }
        }

        return 0.0;
    }

    bool HasRoleRelevantSetStats(Player const* player, BoostRole role, ItemCandidate const& item)
    {
        for (std::size_t i = 0; i < item.StatType.size(); ++i)
        {
            if (item.StatValue[i] > 0 && RoleSetStatWeight(player, role, item.StatType[i]) > 0.0)
                return true;
        }

        return false;
    }

    double ScoreCandidate(Player const* player, BoostRole role, GearSlotSpec const& spec, ItemCandidate const& item)
    {
        double score = double(item.ItemLevel) * 1.25;

        for (std::size_t i = 0; i < item.StatType.size(); ++i)
        {
            if (item.StatValue[i] <= 0)
                continue;

            score += double(item.StatValue[i]) * StatWeight(player, role, item.StatType[i]);
        }

        if (spec.Weapon && item.Delay > 0)
        {
            double dps = ((double(item.DmgMin) + double(item.DmgMax)) / 2.0) / (double(item.Delay) / 1000.0);

            if (role == ROLE_CASTER_DPS)
                score += dps * 0.2;
            else if (item.InventoryType == INV_RANGED || item.InventoryType == INV_RANGEDRIGHT || item.InventoryType == INV_THROWN)
                score += dps * (role == ROLE_RANGED_DPS ? 9.0 : 1.0);
            else
                score += dps * 6.0;
        }

        if (spec.PreferArmorValue)
            score += double(item.Armor) / 40.0;

        return score;
    }

    std::vector<GearOverride>& GearOverrideCacheStore()
    {
        static std::vector<GearOverride> cache;
        return cache;
    }

    std::once_flag& GearOverrideCacheLoadFlag()
    {
        static std::once_flag flag;
        return flag;
    }

    void LoadGearOverrideCache()
    {
        std::vector<GearOverride>& cache = GearOverrideCacheStore();
        cache.clear();

        QueryResult result = WorldDatabase.Query("SELECT `class`, `role`, `slot`, `item` FROM `mod_boost60_outland_overrides` ORDER BY `class` DESC");
        if (result)
        {
            do
            {
                Field* fields = result->Fetch();
                GearOverride entry;
                entry.Class = fields[0].Get<uint8>();
                entry.Role = BoostRole(fields[1].Get<uint8>());
                entry.Slot = fields[2].Get<uint8>();
                entry.Item = fields[3].Get<uint32>();
                cache.push_back(entry);
            } while (result->NextRow());
        }

        LOG_INFO("module", "Boost60Outland: cached {} exact-item gear overrides", cache.size());
    }

    void EnsureGearOverrideCache()
    {
        std::call_once(GearOverrideCacheLoadFlag(), LoadGearOverrideCache);
    }

    std::vector<GearOverride> const& GearOverrideCache()
    {
        EnsureGearOverrideCache();
        return GearOverrideCacheStore();
    }

    uint32 FindOverride(Player const* player, BoostRole role, uint8 equipSlot)
    {
        uint32 fallbackItem = 0;
        uint8 const playerClass = uint8(player->getClass());

        for (GearOverride const& gearOverride : GearOverrideCache())
        {
            if (gearOverride.Role != role || gearOverride.Slot != equipSlot)
                continue;

            if (gearOverride.Class == playerClass)
                return gearOverride.Item;

            if (gearOverride.Class == 0 && !fallbackItem)
                fallbackItem = gearOverride.Item;
        }

        return fallbackItem;
    }

    bool IsOccupiedSlotEquipError(InventoryResult result);
    bool CanMoveEquippedItemToBags(Player const* player, uint8 slot, InventoryResult* result = nullptr);
    bool MoveEquippedItemToBags(Player* player, uint8 slot, InventoryResult* result = nullptr);
    InventoryResult CanEquipItemEntry(Player const* player, uint8 slot, uint16& destination, uint32 itemEntry, bool swap);
    bool IsPreviewToleratedEquipError(InventoryResult result, ItemCandidate const& item, EffectiveConfig const& cfg);

    bool IsExcludedItemName(std::string const& name)
    {
        if (StringStartsWithI(name, "TEST"))
            return true;

        for (char c : name)
        {
            if (c == ' ' || c == '\t' || c == '\r' || c == '\n' || c == '\f' || c == '\v')
                continue;

            return c >= '0' && c <= '9';
        }

        return false;
    }

    ItemCandidate CandidateFromTemplate(ItemTemplate const* proto)
    {
        ItemCandidate item;
        if (!proto)
            return item;

        item.Entry = proto->ItemId;
        item.Name = proto->Name1;
        item.Quality = proto->Quality;
        item.ItemClass = uint8(proto->Class);
        item.SubClass = uint8(proto->SubClass);
        item.InventoryType = uint8(proto->InventoryType);
        item.AllowableClass = int32(proto->AllowableClass);
        item.AllowableRace = int32(proto->AllowableRace);
        item.ItemLevel = proto->ItemLevel;
        item.RequiredLevel = proto->RequiredLevel;
        item.RandomProperty = proto->RandomProperty;
        item.RandomSuffix = proto->RandomSuffix;
        item.ItemSet = proto->ItemSet;
        item.RequiredReputationFaction = proto->RequiredReputationFaction;
        item.RequiredReputationRank = proto->RequiredReputationRank;
        item.ExcludedName = IsExcludedItemName(item.Name);
        item.DmgMin = proto->Damage[0].DamageMin;
        item.DmgMax = proto->Damage[0].DamageMax;
        item.Delay = proto->Delay;
        item.Armor = proto->Armor;

        for (uint8 i = 0; i < MAX_ITEM_PROTO_SOCKETS; ++i)
        {
            if (proto->Socket[i].Color)
            {
                item.HasSockets = true;
                break;
            }
        }

        for (std::size_t i = 0; i < item.StatType.size(); ++i)
        {
            item.StatType[i] = int32(proto->ItemStat[i].ItemStatType);
            item.StatValue[i] = proto->ItemStat[i].ItemStatValue;
        }

        return item;
    }

    std::vector<ItemCandidate>& ItemCandidateCacheStore()
    {
        static std::vector<ItemCandidate> cache;
        return cache;
    }

    std::once_flag& ItemCandidateCacheLoadFlag()
    {
        static std::once_flag flag;
        return flag;
    }

    void LoadItemCandidateCache()
    {
        std::vector<ItemCandidate>& cache = ItemCandidateCacheStore();
        cache.clear();

        ItemTemplateContainer const* store = sObjectMgr->GetItemTemplateStore();
        cache.reserve(store->size());

        for (ItemTemplateContainer::value_type const& pair : *store)
        {
            ItemTemplate const& proto = pair.second;
            if (!IsWotlkItemEntry(proto.ItemId))
                continue;

            if (proto.Class != ITEM_CLASS_WEAPON && proto.Class != ITEM_CLASS_ARMOR)
                continue;

            if (proto.RequiredSkill || proto.Bonding == BIND_QUEST_ITEM || proto.StartQuest)
                continue;

            cache.push_back(CandidateFromTemplate(&proto));
        }

        std::sort(cache.begin(), cache.end(), [](ItemCandidate const& left, ItemCandidate const& right)
        {
            if (left.ItemLevel != right.ItemLevel)
                return left.ItemLevel > right.ItemLevel;

            if (left.Quality != right.Quality)
                return left.Quality > right.Quality;

            if (left.RequiredLevel != right.RequiredLevel)
                return left.RequiredLevel > right.RequiredLevel;

            return left.Entry < right.Entry;
        });

        LOG_INFO("module", "Boost60Outland: cached {} item_template gear candidates with entries 1-{}",
            cache.size(), MAX_WOTLK_ITEM_ENTRY);
    }

    void EnsureItemCandidateCache()
    {
        std::call_once(ItemCandidateCacheLoadFlag(), LoadItemCandidateCache);
    }

    std::vector<ItemCandidate> const& ItemCandidateCache()
    {
        EnsureItemCandidateCache();
        return ItemCandidateCacheStore();
    }

    bool ValidateCandidate(Player const* player, EffectiveConfig const& cfg, GearSlotSpec const& spec,
        ItemCandidate const& item, uint32 minRequiredLevel, uint32 minItemLevel, uint32 maxItemLevel,
        uint32 minItemQuality, uint32 maxItemQuality, bool includeRandom, bool allowTargetLevelPreviewEquip,
        RejectReason* rejectReason = nullptr, std::string* detail = nullptr)
    {
        auto reject = [&](RejectReason reason, std::string const& reasonDetail) -> bool
        {
            if (rejectReason)
                *rejectReason = reason;
            if (detail)
                *detail = reasonDetail;
            return false;
        };

        if (!item.Entry || !sObjectMgr->GetItemTemplate(item.Entry))
            return reject(REJECT_MISSING_ITEM, "item does not exist");

        if (!IsWotlkItemEntry(item.Entry))
            return reject(REJECT_ITEM_ENTRY, "item entry is outside the original WotLK range");

        if (item.Quality < minItemQuality || item.Quality > maxItemQuality || item.Quality > cfg.MaxItemQuality)
            return reject(REJECT_QUALITY, "quality is outside configured range");

        if (item.ItemLevel < minItemLevel || item.ItemLevel > maxItemLevel || item.ItemLevel > cfg.MaxItemLevel)
            return reject(REJECT_ITEM_LEVEL, "item level is outside active range");

        if (item.RequiredLevel < minRequiredLevel || item.RequiredLevel > cfg.TargetLevel)
            return reject(REJECT_REQUIRED_LEVEL, "required level is outside effective range");

        uint32 classMask = ClassMask(player);
        if (!MaskAllows(item.AllowableClass, classMask))
        {
            std::ostringstream out;
            out << "class mask " << item.AllowableClass << " does not include player mask " << classMask;
            return reject(REJECT_CLASS_MASK, out.str());
        }

        uint32 raceMask = RaceMask(player);
        if (!MaskAllows(item.AllowableRace, raceMask))
        {
            std::ostringstream out;
            out << "race mask " << item.AllowableRace << " does not include player mask " << raceMask;
            return reject(REJECT_RACE_MASK, out.str());
        }

        if (item.ItemClass != spec.ItemClass || !ContainsUint8(spec.InventoryTypes, item.InventoryType))
            return reject(REJECT_INVENTORY_TYPE, "inventory type does not match target equipment slot");

        if (!spec.SubClasses.empty() && !ContainsUint8(spec.SubClasses, item.SubClass))
        {
            if (item.ItemClass == ITEM_CLASS_WEAPON)
                return reject(REJECT_WEAPON_SUBCLASS, "weapon subclass is not valid for class/profile");

            return reject(REJECT_ARMOR_SUBCLASS, "armor subclass is not valid for class/profile/target level");
        }

        if (cfg.ExcludeItemSets && item.ItemSet)
            return reject(REJECT_ITEM_SET, "item belongs to an item set");

        if (cfg.ExcludeSocketedItems && item.HasSockets)
            return reject(REJECT_SOCKETED_ITEM, "item has one or more gem sockets");

        if (item.ExcludedName)
            return reject(REJECT_EXCLUDED_NAME, "item name starts with an excluded prefix or number");

        if (!includeRandom && (item.RandomProperty || item.RandomSuffix))
            return reject(REJECT_RANDOM_SUFFIX, "random property/suffix is not allowed for this pass");

        if (item.RequiredReputationFaction)
        {
            std::ostringstream out;
            out << "requires reputation faction " << item.RequiredReputationFaction << " rank " << item.RequiredReputationRank;
            return reject(REJECT_REPUTATION, out.str());
        }

        uint16 destination = 0;
        InventoryResult equipResult = CanEquipItemEntry(player, spec.EquipSlot, destination, item.Entry, false);
        if (equipResult != EQUIP_ERR_OK)
        {
            if (IsOccupiedSlotEquipError(equipResult))
            {
                InventoryResult moveResult = EQUIP_ERR_OK;
                if (CanMoveEquippedItemToBags(player, spec.EquipSlot, &moveResult))
                    return true;

                std::ostringstream out;
                out << "equipped item in slot cannot be moved to bags, result " << uint32(moveResult);
                return reject(REJECT_CAN_EQUIP, out.str());
            }

            if (!(allowTargetLevelPreviewEquip && IsPreviewToleratedEquipError(equipResult, item, cfg)))
            {
                std::ostringstream out;
                out << "CanEquipItem failed with result " << uint32(equipResult);
                return reject(REJECT_CAN_EQUIP, out.str());
            }
        }

        return true;
    }

    std::string CandidateSummary(ItemCandidate const& item)
    {
        std::ostringstream out;
        out << item.Entry << " " << item.Name << " ilvl=" << item.ItemLevel << " req=" << item.RequiredLevel
            << " quality=" << item.Quality << " inv=" << uint32(item.InventoryType) << " subclass=" << uint32(item.SubClass)
            << " random=" << (item.RandomProperty || item.RandomSuffix ? 1 : 0)
            << " set=" << item.ItemSet << " socketed=" << item.HasSockets << " score=" << item.Score;
        return out.str();
    }

    void DebugLogSelectionStart(Player const* player, BoostRole role, GearSlotSpec const& spec, EffectiveConfig const& cfg,
        uint32 minRequiredLevel, uint32 minItemLevel, uint32 maxItemLevel, uint32 minItemQuality, uint32 maxItemQuality, bool includeRandom)
    {
        if (!cfg.Debug)
            return;

        std::ostringstream out;
        out << "select start player=" << player->GetName()
            << " class=" << uint32(player->getClass())
            << " race=" << uint32(player->getRace())
            << " gear=" << GearChoiceName(player, role)
            << " slot=" << spec.Label
            << " equipSlot=" << uint32(spec.EquipSlot)
            << " inventoryTypes=[" << JoinUint8(spec.InventoryTypes) << "]"
            << " subclasses=[" << JoinUint8(spec.SubClasses) << "]"
            << " itemLevel=" << minItemLevel << "-" << maxItemLevel
            << " quality=" << minItemQuality << "-" << maxItemQuality
            << " requiredLevel=" << minRequiredLevel << "-" << cfg.TargetLevel
            << " includeRandom=" << includeRandom
            << " preferItemSets=" << cfg.PreferItemSets;
        DebugLog(out.str());
    }

    void DebugLogSelectionResult(GearSlotSpec const& spec, char const* passName, std::vector<ItemCandidate> const& valid,
        uint32 candidateRows, RejectCounters const& counters, EffectiveConfig const& cfg)
    {
        if (!cfg.Debug)
            return;

        std::ostringstream out;
        out << "select pass slot=" << spec.Label << " pass=" << passName
            << " candidatesBeforeScoring=" << candidateRows
            << " valid=" << valid.size();

        for (uint8 i = 0; i < REJECT_COUNT; ++i)
            out << " rejected_" << RejectReasonKey(RejectReason(i)) << "=" << counters.Counts[i];

        DebugLog(out.str());

        uint32 topCount = std::min<uint32>(cfg.DebugTopCandidates, uint32(valid.size()));
        for (uint32 i = 0; i < topCount; ++i)
        {
            std::ostringstream top;
            top << "top candidate slot=" << spec.Label << " rank=" << (i + 1) << " " << CandidateSummary(valid[i]);
            DebugLog(top.str());
        }
    }

    bool IsOccupiedSlotEquipError(InventoryResult result)
    {
        return result == EQUIP_ERR_NO_EQUIPMENT_SLOT_AVAILABLE ||
            result == EQUIP_ERR_NO_EQUIPMENT_SLOT_AVAILABLE2 ||
            result == EQUIP_ERR_NO_EQUIPMENT_SLOT_AVAILABLE3;
    }

    bool CanMoveEquippedItemToBags(Player const* player, uint8 slot, InventoryResult* result)
    {
        Item* equipped = player->GetItemByPos(INVENTORY_SLOT_BAG_0, slot);
        if (!equipped)
            return true;

        uint16 source = uint16(INVENTORY_SLOT_BAG_0) << 8 | slot;
        InventoryResult unequipResult = player->CanUnequipItem(source, false);
        if (unequipResult != EQUIP_ERR_OK)
        {
            if (result)
                *result = unequipResult;
            return false;
        }

        ItemPosCountVec destination;
        InventoryResult storeResult = player->CanStoreItem(NULL_BAG, NULL_SLOT, destination, equipped, false);
        if (storeResult != EQUIP_ERR_OK)
        {
            if (result)
                *result = storeResult;
            return false;
        }

        return true;
    }

    bool MoveEquippedItemToBags(Player* player, uint8 slot, InventoryResult* result)
    {
        Item* equipped = player->GetItemByPos(INVENTORY_SLOT_BAG_0, slot);
        if (!equipped)
            return true;

        uint16 source = uint16(INVENTORY_SLOT_BAG_0) << 8 | slot;
        InventoryResult unequipResult = player->CanUnequipItem(source, false);
        if (unequipResult != EQUIP_ERR_OK)
        {
            if (result)
                *result = unequipResult;
            return false;
        }

        ItemPosCountVec destination;
        InventoryResult storeResult = player->CanStoreItem(NULL_BAG, NULL_SLOT, destination, equipped, false);
        if (storeResult != EQUIP_ERR_OK)
        {
            if (result)
                *result = storeResult;
            return false;
        }

        bool const inCharacterInventoryDB = equipped->GetState() != ITEM_NEW;
        player->MoveItemFromInventory(INVENTORY_SLOT_BAG_0, slot, true);
        player->MoveItemToInventory(destination, equipped, true, inCharacterInventoryDB);
        return true;
    }

    InventoryResult CanEquipItemEntry(Player const* player, uint8 slot, uint16& destination, uint32 itemEntry, bool swap)
    {
        destination = 0;

        Item* item = Item::CreateItem(itemEntry, 1, nullptr, true);
        if (!item)
            return EQUIP_ERR_ITEM_NOT_FOUND;

        InventoryResult result = player->CanEquipItem(slot, destination, item, swap);
        delete item;
        return result;
    }

    bool IsPreviewToleratedEquipError(InventoryResult result, ItemCandidate const& item, EffectiveConfig const& cfg)
    {
        if (result == EQUIP_ERR_CANT_EQUIP_LEVEL_I && item.RequiredLevel <= cfg.TargetLevel)
            return true;

        if (result == EQUIP_ERR_NO_REQUIRED_PROFICIENCY && LearnBasicProficiencies())
            return true;

        return false;
    }

    std::vector<ItemCandidate> QueryCandidates(EffectiveConfig const& cfg, GearSlotSpec const& spec,
        uint32 minRequiredLevel, uint32 minItemLevel, uint32 maxItemLevel, uint32 minItemQuality, uint32 maxItemQuality, bool includeRandom, bool requireItemSet)
    {
        std::vector<ItemCandidate> items;

        if (spec.InventoryTypes.empty())
            return items;

        std::vector<ItemCandidate> const& cache = ItemCandidateCache();
        auto candidateBegin = cache.begin();
        auto candidateEnd = cache.end();

        if (!cfg.Debug)
        {
            candidateBegin = std::lower_bound(cache.begin(), cache.end(), maxItemLevel,
                [](ItemCandidate const& item, uint32 itemLevel)
                {
                    return item.ItemLevel > itemLevel;
                });
            candidateEnd = std::upper_bound(candidateBegin, cache.end(), minItemLevel,
                [](uint32 itemLevel, ItemCandidate const& item)
                {
                    return itemLevel > item.ItemLevel;
                });
        }

        for (auto candidate = candidateBegin; candidate != candidateEnd; ++candidate)
        {
            ItemCandidate const& item = *candidate;
            if (item.ItemClass != spec.ItemClass)
                continue;

            if (requireItemSet && !item.ItemSet)
                continue;

            if (!cfg.Debug)
            {
                if (item.Quality < minItemQuality || item.Quality > maxItemQuality)
                    continue;

                if (!ContainsUint8(spec.InventoryTypes, item.InventoryType))
                    continue;

                if (item.RequiredLevel < minRequiredLevel || item.RequiredLevel > cfg.TargetLevel)
                    continue;

                if (item.ItemLevel < minItemLevel || item.ItemLevel > maxItemLevel)
                    continue;

                if (item.ExcludedName)
                    continue;

                if (!spec.SubClasses.empty() && !ContainsUint8(spec.SubClasses, item.SubClass))
                    continue;

                if (!includeRandom && (item.RandomProperty || item.RandomSuffix))
                    continue;

                if (item.RequiredReputationFaction)
                    continue;

                if (cfg.ExcludeItemSets && item.ItemSet)
                    continue;

                if (cfg.ExcludeSocketedItems && item.HasSockets)
                    continue;
            }

            items.push_back(item);
        }

        return items;
    }

    uint32 SelectFromPass(Player const* player, BoostRole role, GearSlotSpec const& spec, std::set<uint32> const& used,
        EffectiveConfig const& cfg, uint32 minRequiredLevel, uint32 minItemLevel, uint32 maxItemLevel,
        uint32 minItemQuality, uint32 maxItemQuality, bool includeRandom, bool requireItemSet, bool preview, std::string const& passName,
        ItemCandidate* selected = nullptr)
    {
        DebugLogSelectionStart(player, role, spec, cfg, minRequiredLevel, minItemLevel, maxItemLevel, minItemQuality, maxItemQuality, includeRandom);

        RejectCounters counters;
        std::vector<ItemCandidate> valid;
        std::vector<ItemCandidate> items = QueryCandidates(cfg, spec, minRequiredLevel, minItemLevel, maxItemLevel, minItemQuality, maxItemQuality, includeRandom, requireItemSet);

        for (ItemCandidate item : items)
        {
            if (used.count(item.Entry))
                continue;

            RejectReason rejectReason = REJECT_QUALITY;
            if (!ValidateCandidate(player, cfg, spec, item, minRequiredLevel, minItemLevel, maxItemLevel, minItemQuality, maxItemQuality, includeRandom, preview, &rejectReason))
            {
                counters.Add(rejectReason);
                continue;
            }

            if (requireItemSet && !HasRoleRelevantSetStats(player, role, item))
            {
                counters.Add(REJECT_ROLE_STATS);
                continue;
            }

            item.Score = ScoreCandidate(player, role, spec, item);
            valid.push_back(item);
        }

        std::sort(valid.begin(), valid.end(), [&](ItemCandidate const& left, ItemCandidate const& right)
        {
            if (left.Quality != right.Quality)
                return left.Quality > right.Quality;

            if (left.Score == right.Score)
                return left.ItemLevel > right.ItemLevel;
            return left.Score > right.Score;
        });

        DebugLogSelectionResult(spec, passName.c_str(), valid, uint32(items.size()), counters, cfg);

        if (valid.empty())
            return 0;

        if (selected)
            *selected = valid.front();

        return valid.front().Entry;
    }

    uint32 FindBestItem(Player const* player, BoostRole role, GearSlotSpec const& spec, std::set<uint32> const& used,
        EffectiveConfig const& cfg, bool preview = false, ItemCandidate* selected = nullptr)
    {
        uint32 overrideItem = FindOverride(player, role, spec.EquipSlot);
        if (overrideItem && !cfg.ValidateOverrides)
            DebugLog("override ignored slot=" + spec.Label + " item=" + std::to_string(overrideItem) + " reason=ValidateOverrides is disabled");

        if (overrideItem && cfg.ValidateOverrides && !used.count(overrideItem))
        {
            ItemCandidate overrideCandidate = CandidateFromTemplate(sObjectMgr->GetItemTemplate(overrideItem));
            overrideCandidate.Score = ScoreCandidate(player, role, spec, overrideCandidate);

            RejectReason rejectReason = REJECT_MISSING_ITEM;
            std::string rejectDetail;
            if (ValidateCandidate(player, cfg, spec, overrideCandidate, cfg.EffectiveRequiredLevelFloor, cfg.MinItemLevel, cfg.MaxItemLevel,
                cfg.MinItemQuality, cfg.MaxItemQuality, cfg.AllowRandomEnchantedGreens, preview, &rejectReason, &rejectDetail))
            {
                if (selected)
                    *selected = overrideCandidate;
                DebugLog("selected override slot=" + spec.Label + " " + CandidateSummary(overrideCandidate));
                return overrideItem;
            }

            if (cfg.Debug)
            {
                std::ostringstream out;
                out << "rejected override slot=" << spec.Label << " item=" << overrideItem
                    << " reason=" << RejectReasonName(rejectReason) << " detail=" << rejectDetail;
                DebugLog(out.str());
            }
        }

        struct SelectionPass
        {
            uint32 MinRequiredLevel;
            bool IncludeRandom;
            char const* Name;
        };

        struct ItemLevelWindow
        {
            uint32 MinItemLevel;
            uint32 MaxItemLevel;
            bool Relaxed;
            std::string Name;
        };

        struct QualityWindow
        {
            uint32 Quality;
            std::string Name;
        };

        std::vector<SelectionPass> passes;
        passes.push_back({ cfg.EffectiveRequiredLevelFloor, cfg.AllowRandomEnchantedGreens, "strict" });

        if (cfg.RelaxRequiredLevelIfEmpty && cfg.EffectiveRequiredLevelFloor > 1)
            passes.push_back({ 1, cfg.AllowRandomEnchantedGreens, "relaxed-required-level" });

        if (!cfg.AllowRandomEnchantedGreens && cfg.FallbackToRandomEnchantedGreens)
        {
            passes.push_back({ cfg.EffectiveRequiredLevelFloor, true, "random-fallback" });

            if (cfg.RelaxRequiredLevelIfEmpty && cfg.EffectiveRequiredLevelFloor > 1)
                passes.push_back({ 1, true, "relaxed-required-level-random-fallback" });
        }

        std::vector<ItemLevelWindow> itemLevelWindows;
        if (cfg.MinItemLevel <= cfg.MaxItemLevel)
        {
            uint32 itemLevel = cfg.MaxItemLevel;
            while (itemLevel >= cfg.MinItemLevel)
            {
                itemLevelWindows.push_back({ itemLevel, itemLevel, false, "configured-ilvl-" + std::to_string(itemLevel) });

                if (itemLevel == cfg.MinItemLevel)
                    break;

                --itemLevel;
            }
        }

        if (cfg.RelaxItemLevelIfEmpty && cfg.MinItemLevel > 1)
        {
            uint32 fallbackMax = std::min<uint32>(cfg.MinItemLevel - 1, cfg.MaxItemLevel);
            if (fallbackMax >= 1)
            {
                uint32 itemLevel = fallbackMax;
                while (itemLevel >= 1)
                {
                    itemLevelWindows.push_back({ itemLevel, itemLevel, true, "lower-ilvl-" + std::to_string(itemLevel) });

                    if (itemLevel == 1)
                        break;

                    --itemLevel;
                }
            }
        }

        std::vector<QualityWindow> qualityWindows;
        for (uint32 quality = cfg.MaxItemQuality; quality >= cfg.MinItemQuality; --quality)
        {
            qualityWindows.push_back({ quality, "quality-" + std::to_string(quality) });
            if (quality == 0)
                break;
        }

        if (cfg.PreferItemSets && !cfg.ExcludeItemSets)
        {
            for (SelectionPass const& pass : passes)
            {
                for (QualityWindow const& qualityWindow : qualityWindows)
                {
                    for (ItemLevelWindow const& itemLevelWindow : itemLevelWindows)
                    {
                        if (itemLevelWindow.Relaxed)
                            continue;

                        std::string passName;
                        if (cfg.Debug)
                        {
                            passName = std::string("preferred-set/") + pass.Name + "/" + qualityWindow.Name + "/" +
                                itemLevelWindow.Name;
                        }

                        uint32 item = SelectFromPass(player, role, spec, used, cfg, pass.MinRequiredLevel,
                            itemLevelWindow.MinItemLevel, itemLevelWindow.MaxItemLevel, qualityWindow.Quality,
                            qualityWindow.Quality, pass.IncludeRandom, true, preview, passName, selected);
                        if (item)
                        {
                            if (cfg.Debug)
                            {
                                std::ostringstream out;
                                out << "selected item slot=" << spec.Label << " pass=" << passName << " item=" << item;
                                DebugLog(out.str());
                            }
                            return item;
                        }
                    }
                }
            }
        }

        for (SelectionPass const& pass : passes)
        {
            for (bool relaxedItemLevel : { false, true })
            {
                for (QualityWindow const& qualityWindow : qualityWindows)
                {
                    for (ItemLevelWindow const& itemLevelWindow : itemLevelWindows)
                    {
                        if (itemLevelWindow.Relaxed != relaxedItemLevel)
                            continue;

                        std::string passName;
                        if (cfg.Debug)
                            passName = std::string(pass.Name) + "/" + qualityWindow.Name + "/" + itemLevelWindow.Name;

                        uint32 item = SelectFromPass(player, role, spec, used, cfg, pass.MinRequiredLevel,
                            itemLevelWindow.MinItemLevel, itemLevelWindow.MaxItemLevel, qualityWindow.Quality,
                            qualityWindow.Quality, pass.IncludeRandom, false, preview, passName, selected);
                        if (item)
                        {
                            if (cfg.Debug)
                            {
                                std::ostringstream out;
                                out << "selected item slot=" << spec.Label << " pass=" << passName << " item=" << item;
                                DebugLog(out.str());
                            }
                            return item;
                        }
                    }
                }
            }
        }

        DebugLog("no item selected slot=" + spec.Label + " reason=no validated candidates in any pass");
        return 0;
    }

    void AddArmorSpecs(Player const* player, BoostRole role, EffectiveConfig const& cfg, std::vector<GearSlotSpec>& specs)
    {
        uint8 armorSubClass = ArmorSubclassFor(player, role, cfg.TargetLevel);

        specs.push_back({ EQUIPMENT_SLOT_HEAD,      ITEM_CLASS_ARMOR, { INV_HEAD },      { armorSubClass }, false, true,  "head" });
        specs.push_back({ EQUIPMENT_SLOT_NECK,      ITEM_CLASS_ARMOR, { INV_NECK },      { ARMOR_MISC },   false, false, "neck" });
        specs.push_back({ EQUIPMENT_SLOT_SHOULDERS, ITEM_CLASS_ARMOR, { INV_SHOULDERS }, { armorSubClass }, false, true,  "shoulders" });
        specs.push_back({ EQUIPMENT_SLOT_BACK,      ITEM_CLASS_ARMOR, { INV_CLOAK },     {},               false, false, "cloak" });
        specs.push_back({ EQUIPMENT_SLOT_CHEST,     ITEM_CLASS_ARMOR, { INV_CHEST, INV_ROBE }, { armorSubClass }, false, true, "chest" });
        specs.push_back({ EQUIPMENT_SLOT_WRISTS,    ITEM_CLASS_ARMOR, { INV_WRISTS },    { armorSubClass }, false, true,  "wrists" });
        specs.push_back({ EQUIPMENT_SLOT_HANDS,     ITEM_CLASS_ARMOR, { INV_HANDS },     { armorSubClass }, false, true,  "hands" });
        specs.push_back({ EQUIPMENT_SLOT_WAIST,     ITEM_CLASS_ARMOR, { INV_WAIST },     { armorSubClass }, false, true,  "waist" });
        specs.push_back({ EQUIPMENT_SLOT_LEGS,      ITEM_CLASS_ARMOR, { INV_LEGS },      { armorSubClass }, false, true,  "legs" });
        specs.push_back({ EQUIPMENT_SLOT_FEET,      ITEM_CLASS_ARMOR, { INV_FEET },      { armorSubClass }, false, true,  "feet" });
        specs.push_back({ EQUIPMENT_SLOT_FINGER1,   ITEM_CLASS_ARMOR, { INV_FINGER },    { ARMOR_MISC },   false, false, "finger 1" });
        specs.push_back({ EQUIPMENT_SLOT_FINGER2,   ITEM_CLASS_ARMOR, { INV_FINGER },    { ARMOR_MISC },   false, false, "finger 2" });
        specs.push_back({ EQUIPMENT_SLOT_TRINKET1,  ITEM_CLASS_ARMOR, { INV_TRINKET },   { ARMOR_MISC },   false, false, "trinket 1" });
        specs.push_back({ EQUIPMENT_SLOT_TRINKET2,  ITEM_CLASS_ARMOR, { INV_TRINKET },   { ARMOR_MISC },   false, false, "trinket 2" });
    }

    void AddWeaponSpecs(Player const* player, BoostRole role, std::vector<GearSlotSpec>& specs)
    {
        switch (player->getClass())
        {
            case CLASS_WARRIOR:
                specs.push_back({ EQUIPMENT_SLOT_MAINHAND, ITEM_CLASS_WEAPON, { INV_2HWEAPON, INV_WEAPON, INV_WEAPONMAINHAND }, { WEAPON_AXE2, WEAPON_MACE2, WEAPON_POLEARM, WEAPON_SWORD2, WEAPON_AXE, WEAPON_MACE, WEAPON_SWORD }, true, false, "main hand weapon" });
                specs.push_back({ EQUIPMENT_SLOT_OFFHAND, ITEM_CLASS_ARMOR, { INV_SHIELD }, { ARMOR_SHIELD }, false, true, "shield" });
                specs.push_back({ EQUIPMENT_SLOT_RANGED, ITEM_CLASS_WEAPON, { INV_RANGED, INV_RANGEDRIGHT, INV_THROWN }, { WEAPON_BOW, WEAPON_GUN, WEAPON_CROSSBOW, WEAPON_THROWN }, true, false, "ranged" });
                break;
            case CLASS_PALADIN:
                specs.push_back({ EQUIPMENT_SLOT_MAINHAND, ITEM_CLASS_WEAPON, { INV_2HWEAPON, INV_WEAPON, INV_WEAPONMAINHAND }, { WEAPON_AXE2, WEAPON_MACE2, WEAPON_POLEARM, WEAPON_SWORD2, WEAPON_AXE, WEAPON_MACE, WEAPON_SWORD }, true, false, "main hand weapon" });
                specs.push_back({ EQUIPMENT_SLOT_OFFHAND, ITEM_CLASS_ARMOR, { INV_SHIELD }, { ARMOR_SHIELD }, false, true, "shield" });
                break;
            case CLASS_HUNTER:
                specs.push_back({ EQUIPMENT_SLOT_MAINHAND, ITEM_CLASS_WEAPON, { INV_2HWEAPON }, { WEAPON_AXE2, WEAPON_POLEARM, WEAPON_STAFF, WEAPON_SWORD2 }, true, false, "melee weapon" });
                specs.push_back({ EQUIPMENT_SLOT_RANGED,   ITEM_CLASS_WEAPON, { INV_RANGED, INV_RANGEDRIGHT }, { WEAPON_BOW, WEAPON_GUN, WEAPON_CROSSBOW }, true, false, "ranged weapon" });
                break;
            case CLASS_ROGUE:
                specs.push_back({ EQUIPMENT_SLOT_MAINHAND, ITEM_CLASS_WEAPON, { INV_WEAPON, INV_WEAPONMAINHAND }, { WEAPON_DAGGER, WEAPON_FIST, WEAPON_MACE, WEAPON_SWORD }, true, false, "main hand" });
                specs.push_back({ EQUIPMENT_SLOT_OFFHAND,  ITEM_CLASS_WEAPON, { INV_WEAPON, INV_WEAPONOFFHAND }, { WEAPON_DAGGER, WEAPON_FIST, WEAPON_MACE, WEAPON_SWORD }, true, false, "off hand" });
                specs.push_back({ EQUIPMENT_SLOT_RANGED,   ITEM_CLASS_WEAPON, { INV_THROWN, INV_RANGED, INV_RANGEDRIGHT }, { WEAPON_THROWN, WEAPON_BOW, WEAPON_GUN, WEAPON_CROSSBOW }, true, false, "ranged" });
                break;
            case CLASS_PRIEST:
                specs.push_back({ EQUIPMENT_SLOT_MAINHAND, ITEM_CLASS_WEAPON, { INV_2HWEAPON }, { WEAPON_STAFF }, true, false, "staff" });
                specs.push_back({ EQUIPMENT_SLOT_RANGED,   ITEM_CLASS_WEAPON, { INV_RANGEDRIGHT }, { WEAPON_WAND }, true, false, "wand" });
                break;
            case CLASS_DEATH_KNIGHT:
                specs.push_back({ EQUIPMENT_SLOT_MAINHAND, ITEM_CLASS_WEAPON, { INV_2HWEAPON }, { WEAPON_AXE2, WEAPON_MACE2, WEAPON_POLEARM, WEAPON_SWORD2 }, true, false, "two-handed weapon" });
                break;
            case CLASS_SHAMAN:
                if (role == ROLE_MELEE_DPS)
                {
                    specs.push_back({ EQUIPMENT_SLOT_MAINHAND, ITEM_CLASS_WEAPON, { INV_WEAPON, INV_WEAPONMAINHAND }, { WEAPON_AXE, WEAPON_FIST, WEAPON_MACE, WEAPON_DAGGER }, true, false, "main hand" });
                    specs.push_back({ EQUIPMENT_SLOT_OFFHAND,  ITEM_CLASS_ARMOR,  { INV_SHIELD }, { ARMOR_SHIELD }, false, true, "shield" });
                }
                else
                {
                    specs.push_back({ EQUIPMENT_SLOT_MAINHAND, ITEM_CLASS_WEAPON, { INV_WEAPON, INV_WEAPONMAINHAND }, { WEAPON_MACE, WEAPON_DAGGER }, true, false, "main hand" });
                    specs.push_back({ EQUIPMENT_SLOT_OFFHAND,  ITEM_CLASS_ARMOR,  { INV_SHIELD, INV_HOLDABLE }, { ARMOR_SHIELD, ARMOR_MISC }, false, true, "off hand" });
                }
                break;
            case CLASS_MAGE:
                specs.push_back({ EQUIPMENT_SLOT_MAINHAND, ITEM_CLASS_WEAPON, { INV_2HWEAPON }, { WEAPON_STAFF }, true, false, "staff" });
                specs.push_back({ EQUIPMENT_SLOT_RANGED,   ITEM_CLASS_WEAPON, { INV_RANGEDRIGHT }, { WEAPON_WAND }, true, false, "wand" });
                break;
            case CLASS_WARLOCK:
                specs.push_back({ EQUIPMENT_SLOT_MAINHAND, ITEM_CLASS_WEAPON, { INV_2HWEAPON }, { WEAPON_STAFF }, true, false, "staff" });
                specs.push_back({ EQUIPMENT_SLOT_RANGED,   ITEM_CLASS_WEAPON, { INV_RANGEDRIGHT }, { WEAPON_WAND }, true, false, "wand" });
                break;
            case CLASS_DRUID:
                specs.push_back({ EQUIPMENT_SLOT_MAINHAND, ITEM_CLASS_WEAPON, { INV_2HWEAPON }, { WEAPON_STAFF, WEAPON_MACE2, WEAPON_POLEARM }, true, false, "two-handed weapon" });
                break;
            default:
                break;
        }
    }

    std::vector<GearSlotSpec> BuildGearSpecs(Player const* player, BoostRole role, EffectiveConfig const& cfg)
    {
        std::vector<GearSlotSpec> specs;
        AddArmorSpecs(player, role, cfg, specs);
        AddWeaponSpecs(player, role, specs);
        return specs;
    }

    bool GiveItem(Player* player, uint32 itemEntry, uint8 preferredSlot, bool tryEquip, InventoryResult* result = nullptr, bool sendError = true)
    {
        if (!IsWotlkItemEntry(itemEntry))
        {
            if (result)
                *result = EQUIP_ERR_ITEM_NOT_FOUND;
            return false;
        }

        if (tryEquip)
        {
            uint16 destination = 0;
            InventoryResult equipResult = CanEquipItemEntry(player, preferredSlot, destination, itemEntry, false);
            if (IsOccupiedSlotEquipError(equipResult))
            {
                InventoryResult moveResult = EQUIP_ERR_OK;
                if (MoveEquippedItemToBags(player, preferredSlot, &moveResult))
                    equipResult = CanEquipItemEntry(player, preferredSlot, destination, itemEntry, false);
                else
                    equipResult = moveResult;
            }

            if (equipResult == EQUIP_ERR_OK)
            {
                if (Item* equipped = player->EquipNewItem(destination, itemEntry, true))
                {
                    player->SendNewItem(equipped, 1, true, false);
                    player->AutoUnequipOffhandIfNeed();
                    return true;
                }
            }

            if (result)
                *result = equipResult;

            if (sendError)
                player->SendEquipError(equipResult, nullptr, nullptr, itemEntry);

            return false;
        }

        ItemPosCountVec destination;
        InventoryResult storeResult = player->CanStoreNewItem(NULL_BAG, NULL_SLOT, destination, itemEntry, 1);
        if (storeResult == EQUIP_ERR_OK)
        {
            if (Item* stored = player->StoreNewItem(destination, itemEntry, true))
            {
                player->SendNewItem(stored, 1, true, false);
                return true;
            }
        }
        else if (sendError)
            player->SendEquipError(storeResult, nullptr, nullptr, itemEntry);

        if (result)
            *result = storeResult;

        return false;
    }

    void GiveConfiguredBags(Player* player)
    {
        uint32 bagEntry = BagItem();
        uint32 count = BagCount();
        if (!bagEntry || !count)
            return;

        if (!IsWotlkItemEntry(bagEntry))
        {
            LOG_ERROR("module", "Boost60Outland: BagItem {} is outside the allowed item entry range 1-{}",
                bagEntry, MAX_WOTLK_ITEM_ENTRY);
            return;
        }

        if (!sObjectMgr->GetItemTemplate(bagEntry))
            return;

        uint32 equipped = 0;
        for (uint8 slot = INVENTORY_SLOT_BAG_START; slot < INVENTORY_SLOT_BAG_END && equipped < count; ++slot)
        {
            if (player->GetItemByPos(INVENTORY_SLOT_BAG_0, slot))
                continue;

            InventoryResult equipResult = EQUIP_ERR_OK;
            if (GiveItem(player, bagEntry, slot, true, &equipResult, false))
            {
                ++equipped;
                continue;
            }

            DebugLog("failed to equip configured bag item=" + std::to_string(bagEntry) + " slot=" + std::to_string(uint32(slot)) + " result=" + std::to_string(uint32(equipResult)));
        }

        for (; equipped < count; ++equipped)
            GiveItem(player, bagEntry, EQUIPMENT_SLOT_END, false);
    }

    void DestroyExistingGearForBoost(Player* player, std::vector<GearSlotSpec> const& specs)
    {
        std::set<uint8> slots;
        for (GearSlotSpec const& spec : specs)
        {
            if (spec.EquipSlot < EQUIPMENT_SLOT_END)
                slots.insert(spec.EquipSlot);
        }

        for (uint8 slot : slots)
        {
            if (!player->GetItemByPos(INVENTORY_SLOT_BAG_0, slot))
                continue;

            DebugLog("destroying existing gear before boost slot=" + std::to_string(uint32(slot)));
            player->DestroyItem(INVENTORY_SLOT_BAG_0, slot, true);
        }
    }

    void GiveGear(Player* player, BoostRole role, EffectiveConfig const& cfg)
    {
        std::set<uint32> used;
        std::vector<GearSlotSpec> specs = BuildGearSpecs(player, role, cfg);
        DestroyExistingGearForBoost(player, specs);

        for (GearSlotSpec const& spec : specs)
        {
            if (spec.EquipSlot == EQUIPMENT_SLOT_OFFHAND && player->IsTwoHandUsed())
                continue;

            std::set<uint32> blocked = used;
            for (;;)
            {
                uint32 itemEntry = FindBestItem(player, role, spec, blocked, cfg);
                if (!itemEntry)
                    break;

                InventoryResult equipResult = EQUIP_ERR_OK;
                if (GiveItem(player, itemEntry, spec.EquipSlot, true, &equipResult, false))
                {
                    used.insert(itemEntry);
                    break;
                }

                blocked.insert(itemEntry);
                DebugLog("failed to equip selected item slot=" + spec.Label + " item=" + std::to_string(itemEntry) + " result=" + std::to_string(uint32(equipResult)) + ", trying next candidate");
            }
        }
    }

    void PreviewGear(Player* player, BoostRole role)
    {
        EffectiveConfig cfg = GetEffectiveConfig();
        DebugLogEffectiveConfig(cfg);

        ChatHandler handler(player->GetSession());
        handler.PSendSysMessage("Starter gear preview for {} with {}: level {}, item level {}-{}, quality {}-{}, required level {}-{}.",
            player->GetName(), GearChoiceName(player, role), cfg.TargetLevel, cfg.MinItemLevel, cfg.MaxItemLevel,
            cfg.MinItemQuality, cfg.MaxItemQuality, cfg.EffectiveRequiredLevelFloor, cfg.TargetLevel);

        std::set<uint32> used;
        std::vector<GearSlotSpec> specs = BuildGearSpecs(player, role, cfg);
        for (GearSlotSpec const& spec : specs)
        {
            ItemCandidate selected;
            uint32 itemEntry = FindBestItem(player, role, spec, used, cfg, true, &selected);
            if (!itemEntry)
            {
                handler.PSendSysMessage("{}: no suitable item found.", spec.Label);
                continue;
            }

            used.insert(itemEntry);
            handler.PSendSysMessage("{}: {} ({}) quality {} item level {} required level {}.",
                spec.Label, selected.Name, itemEntry, selected.Quality, selected.ItemLevel, selected.RequiredLevel);
        }
    }

    void BoostLevel(Player* player, uint32 target)
    {
        if (player->GetLevel() >= target)
            return;

        player->GiveLevel(uint8(target));
        player->InitStatsForLevel(true);
        player->SetHealth(player->GetMaxHealth());
        player->SetPower(player->getPowerType(), player->GetMaxPower(player->getPowerType()));
        player->SetUInt32Value(PLAYER_XP, 0);
    }

    void ApplyIndividualProgressionChoice(Player* player, EffectiveConfig const& cfg, IndividualProgressionChoice progressionChoice)
    {
        if (progressionChoice != IP_CHOICE_RECOMMENDED)
            return;

        ProgressionState const state = RecommendedIndividualProgressionState(cfg.TargetLevel);
        if (state == PROGRESSION_START || !sIndividualProgression->enabled)
            return;

        if (sIndividualProgression->progressionLimit && state > sIndividualProgression->progressionLimit)
        {
            Send(player, "Individual Progression is currently capped below that starting point, so it was left unchanged.");
            return;
        }

        uint32 const currentArea = player->GetAreaId();
        sIndividualProgression->ForceUpdateProgressionState(player, state);
        sIndividualProgression->checkIPPhasing(player, currentArea);
        sIndividualProgression->CheckAdjustments(player);

        std::ostringstream out;
        out << "Individual Progression has been set to " << RecommendedIndividualProgressionName(cfg.TargetLevel) << ".";
        Send(player, out.str());
    }

    bool ExecuteBoost(Player* player, BoostRole role, IndividualProgressionChoice progressionChoice)
    {
        if (sLevelingChallengeMgr->HasAny(player))
        {
            Send(player, "Active leveling challenges prevent you from using the boosting service.");
            return false;
        }
        EffectiveConfig cfg = GetEffectiveConfig();
        DebugLogEffectiveConfig(cfg);

        if (!Enabled())
        {
            Send(player, "This service is not available right now.");
            return false;
        }

        if (HasClaimed(player))
        {
            Send(player, "This character has already claimed this boost.");
            return false;
        }

        if (cfg.MaxEligibleLevel && player->GetLevel() > cfg.MaxEligibleLevel)
        {
            Send(player, "This character is too experienced to receive this boost.");
            return false;
        }

        if (RequireBelowTargetLevel() && player->GetLevel() >= cfg.TargetLevel)
        {
            Send(player, "This character is already at or above the boosted level.");
            return false;
        }

        if (!RoleAllowed(player, role))
        {
            Send(player, "That gear set is not available for your class.");
            return false;
        }

        BoostLevel(player, cfg.TargetLevel);
        ApplyIndividualProgressionChoice(player, cfg, progressionChoice);
        LearnBasicProficienciesFor(player);
        MaxBoostedSkillsForLevel(player);
        GiveConfiguredBags(player);
        GiveGear(player, role, cfg);

        int32 money = StartingMoneyCopper();
        if (money > 0)
            player->ModifyMoney(money);

        RecordClaim(player, role);
        Send(player, "Your boost is complete. New starter gear has been equipped.");
        return true;
    }

    std::string ExplainText(Player const* player)
    {
        EffectiveConfig cfg = GetEffectiveConfig();
        std::ostringstream out;
        out << "I can raise eligible characters to level " << cfg.TargetLevel
            << " and outfit them with a class-appropriate starter set. "
            << "Any equipped items replaced by the starter set will be permanently removed. ";

        if (OnePerCharacter() && HasClaimed(player))
            out << "This character has already claimed this boost.";
        else if (cfg.MaxEligibleLevel && player->GetLevel() > cfg.MaxEligibleLevel)
            out << "This character is too experienced to receive this boost.";
        else if (RequireBelowTargetLevel() && player->GetLevel() >= cfg.TargetLevel)
            out << "This character is already at or above the boosted level.";
        else
            out << "Choose the starter set that best fits how you want to play.";

        return out.str();
    }
}

class npc_boost60_outland : public CreatureScript
{
public:
    npc_boost60_outland() : CreatureScript("npc_boost60_outland") { }

    bool OnGossipHello(Player* player, Creature* creature) override
    {
        using namespace Boost60Outland;
        EffectiveConfig cfg = GetEffectiveConfig();
        DebugLogEffectiveConfig(cfg);

        ClearGossipMenuFor(player);

        if (sLevelingChallengeMgr->HasAny(player))
        {
            AddGossipItemFor(player, GOSSIP_ICON_CHAT,
                "Active leveling challenges prevent you from using the boosting service.",
                GOSSIP_SENDER_MAIN, ACTION_CANCEL);
            SendGossipMenuFor(player, DEFAULT_GOSSIP_MESSAGE, creature->GetGUID());
            return true;
        }

        if (!Enabled())
        {
            AddGossipItemFor(player, GOSSIP_ICON_CHAT, "This service is not available right now.", GOSSIP_SENDER_MAIN, ACTION_CANCEL);
            SendGossipMenuFor(player, DEFAULT_GOSSIP_MESSAGE, creature->GetGUID());
            return true;
        }

        AddGossipItemFor(player, GOSSIP_ICON_CHAT, "Tell me about this boost.", GOSSIP_SENDER_MAIN, ACTION_EXPLAIN);

        bool canBoost = true;
        if (HasClaimed(player))
        {
            AddGossipItemFor(player, GOSSIP_ICON_CHAT, "This character has already claimed this boost.", GOSSIP_SENDER_MAIN, ACTION_CANCEL);
            canBoost = false;
        }

        if (cfg.MaxEligibleLevel && player->GetLevel() > cfg.MaxEligibleLevel)
        {
            AddGossipItemFor(player, GOSSIP_ICON_CHAT, "This character is too experienced to receive this boost.", GOSSIP_SENDER_MAIN, ACTION_CANCEL);
            canBoost = false;
        }

        if (RequireBelowTargetLevel() && player->GetLevel() >= cfg.TargetLevel)
        {
            AddGossipItemFor(player, GOSSIP_ICON_CHAT, "This character is already at or above the boosted level.", GOSSIP_SENDER_MAIN, ACTION_CANCEL);
            canBoost = false;
        }

        if (canBoost)
        {
            for (BoostRole role : AllowedRoles(player))
            {
                std::ostringstream option;
                option << "Prepare me for level " << cfg.TargetLevel << " with " << GearChoiceName(player, role);
                AddGossipItemFor(player, GOSSIP_ICON_CHAT, option.str(), GOSSIP_SENDER_MAIN, ACTION_ROLE_BASE + uint32(role));
            }
        }

        if (player->GetSession()->GetSecurity() >= SEC_GAMEMASTER)
        {
            for (BoostRole role : AllowedRoles(player))
            {
                std::ostringstream option;
                option << "Preview " << GearChoiceName(player, role);
                AddGossipItemFor(player, GOSSIP_ICON_CHAT, option.str(), GOSSIP_SENDER_MAIN, ACTION_PREVIEW_BASE + uint32(role));
            }
        }

        SendGossipMenuFor(player, DEFAULT_GOSSIP_MESSAGE, creature->GetGUID());
        return true;
    }

    bool OnGossipSelect(Player* player, Creature* creature, uint32 /*sender*/, uint32 action) override
    {
        using namespace Boost60Outland;

        ClearGossipMenuFor(player);

        if (sLevelingChallengeMgr->HasAny(player))
        {
            Send(player, "Active leveling challenges prevent you from using the boosting service.");
            CloseGossipMenuFor(player);
            return true;
        }

        auto showConfirmation = [&](BoostRole role, IndividualProgressionChoice progressionChoice)
        {
            EffectiveConfig cfg = GetEffectiveConfig();
            std::ostringstream warning;
            warning << "This will raise you to level " << cfg.TargetLevel
                << ", replace your equipped gear with " << GearChoiceName(player, role)
                << ", and permanently delete equipped items in those slots.";

            if (progressionChoice == IP_CHOICE_RECOMMENDED)
                warning << " Individual Progression will be set to " << RecommendedIndividualProgressionName(cfg.TargetLevel) << ".";
            else if (HasRecommendedIndividualProgressionChoice(cfg))
                warning << " Individual Progression will be left unchanged.";

            AddGossipItemFor(player, GOSSIP_ICON_CHAT, warning.str(), GOSSIP_SENDER_MAIN, ACTION_CANCEL);

            std::ostringstream confirmPrompt;
            confirmPrompt << "This boost permanently removes equipped items that are replaced by starter gear.";
            if (progressionChoice == IP_CHOICE_RECOMMENDED)
                confirmPrompt << " It also sets Individual Progression to " << RecommendedIndividualProgressionName(cfg.TargetLevel) << ".";
            confirmPrompt << " Continue?";

            AddGossipItemFor(player, GOSSIP_ICON_CHAT, "I understand. Begin the boost.", GOSSIP_SENDER_MAIN,
                ActionForConfirmation(progressionChoice, role), confirmPrompt.str(), 0, false);
            AddGossipItemFor(player, GOSSIP_ICON_CHAT, "Not yet.", GOSSIP_SENDER_MAIN, ACTION_CANCEL);
            SendGossipMenuFor(player, DEFAULT_GOSSIP_MESSAGE, creature->GetGUID());
        };

        auto showIndividualProgressionChoice = [&](BoostRole role)
        {
            EffectiveConfig cfg = GetEffectiveConfig();
            AddGossipItemFor(player, GOSSIP_ICON_CHAT, "How should this boost handle Individual Progression?", GOSSIP_SENDER_MAIN, ACTION_CANCEL);

            std::ostringstream setOption;
            setOption << "Set Individual Progression to " << RecommendedIndividualProgressionName(cfg.TargetLevel) << ".";
            AddGossipItemFor(player, GOSSIP_ICON_CHAT, setOption.str(), GOSSIP_SENDER_MAIN, ActionForProgressionChoice(IP_CHOICE_RECOMMENDED, role));
            AddGossipItemFor(player, GOSSIP_ICON_CHAT, "Leave Individual Progression unchanged.", GOSSIP_SENDER_MAIN, ActionForProgressionChoice(IP_CHOICE_UNCHANGED, role));
            AddGossipItemFor(player, GOSSIP_ICON_CHAT, "Not yet.", GOSSIP_SENDER_MAIN, ACTION_CANCEL);
            SendGossipMenuFor(player, DEFAULT_GOSSIP_MESSAGE, creature->GetGUID());
        };

        if (action == ACTION_CANCEL)
        {
            CloseGossipMenuFor(player);
            return true;
        }

        if (action == ACTION_EXPLAIN)
        {
            AddGossipItemFor(player, GOSSIP_ICON_CHAT, ExplainText(player), GOSSIP_SENDER_MAIN, ACTION_CANCEL);
            AddGossipItemFor(player, GOSSIP_ICON_CHAT, "Back", GOSSIP_SENDER_MAIN, ACTION_CANCEL);
            SendGossipMenuFor(player, DEFAULT_GOSSIP_MESSAGE, creature->GetGUID());
            return true;
        }

        if (IsActionInRange(action, ACTION_ROLE_BASE))
        {
            BoostRole role = RoleFromAction(action, ACTION_ROLE_BASE);
            if (!RoleAllowed(player, role))
            {
                AddGossipItemFor(player, GOSSIP_ICON_CHAT, "That starter set is not available for your class.", GOSSIP_SENDER_MAIN, ACTION_CANCEL);
                SendGossipMenuFor(player, DEFAULT_GOSSIP_MESSAGE, creature->GetGUID());
                return true;
            }

            EffectiveConfig cfg = GetEffectiveConfig();
            if (HasRecommendedIndividualProgressionChoice(cfg))
                showIndividualProgressionChoice(role);
            else
                showConfirmation(role, IP_CHOICE_UNCHANGED);

            return true;
        }

        if (IsActionInRange(action, ACTION_PROGRESS_UNCHANGED_BASE) || IsActionInRange(action, ACTION_PROGRESS_RECOMMENDED_BASE))
        {
            IndividualProgressionChoice progressionChoice = IsActionInRange(action, ACTION_PROGRESS_RECOMMENDED_BASE) ? IP_CHOICE_RECOMMENDED : IP_CHOICE_UNCHANGED;
            BoostRole role = RoleFromAction(action, progressionChoice == IP_CHOICE_RECOMMENDED ? ACTION_PROGRESS_RECOMMENDED_BASE : ACTION_PROGRESS_UNCHANGED_BASE);
            if (!RoleAllowed(player, role))
            {
                AddGossipItemFor(player, GOSSIP_ICON_CHAT, "That starter set is not available for your class.", GOSSIP_SENDER_MAIN, ACTION_CANCEL);
                SendGossipMenuFor(player, DEFAULT_GOSSIP_MESSAGE, creature->GetGUID());
                return true;
            }

            showConfirmation(role, progressionChoice);
            return true;
        }

        if (IsActionInRange(action, ACTION_CONFIRM_UNCHANGED_BASE) || IsActionInRange(action, ACTION_CONFIRM_RECOMMENDED_BASE))
        {
            IndividualProgressionChoice progressionChoice = IsActionInRange(action, ACTION_CONFIRM_RECOMMENDED_BASE) ? IP_CHOICE_RECOMMENDED : IP_CHOICE_UNCHANGED;
            BoostRole role = RoleFromAction(action, progressionChoice == IP_CHOICE_RECOMMENDED ? ACTION_CONFIRM_RECOMMENDED_BASE : ACTION_CONFIRM_UNCHANGED_BASE);
            ExecuteBoost(player, role, progressionChoice);
            CloseGossipMenuFor(player);
            return true;
        }

        if (IsActionInRange(action, ACTION_PREVIEW_BASE))
        {
            if (player->GetSession()->GetSecurity() < SEC_GAMEMASTER)
            {
                CloseGossipMenuFor(player);
                return true;
            }

            BoostRole role = RoleFromAction(action, ACTION_PREVIEW_BASE);
            if (RoleAllowed(player, role))
                PreviewGear(player, role);

            CloseGossipMenuFor(player);
            return true;
        }

        CloseGossipMenuFor(player);
        return true;
    }
};

class mod_boost60_outland_player : public PlayerScript
{
public:
    mod_boost60_outland_player() : PlayerScript("mod_boost60_outland_player", { PLAYERHOOK_ON_DELETE_FROM_DB }) { }

    void OnPlayerDeleteFromDB(CharacterDatabaseTransaction trans, uint32 guid) override
    {
        Boost60Outland::DeleteClaim(trans, guid);
    }
};

class mod_boost60_outland_world : public WorldScript
{
public:
    mod_boost60_outland_world() : WorldScript("mod_boost60_outland_world") { }

    void OnStartup() override
    {
        Boost60Outland::EnsureItemCandidateCache();
        Boost60Outland::EnsureGearOverrideCache();
    }
};

void AddBoost60OutlandScripts()
{
    new npc_boost60_outland();
    new mod_boost60_outland_player();
    new mod_boost60_outland_world();
}
