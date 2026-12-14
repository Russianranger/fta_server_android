#include "TimewalkingMgr.h"
#include "../../../src/server/scripts/Custom/HolidayEncounterScaling.h"

#include "Chat.h"
#include "Configuration/Config.h"
#include "Creature.h"
#include "DatabaseEnv.h"
#include "DBCStores.h"
#include "Dynamic/TypeContainerVisitor.h"
#include "Group.h"
#include "GridDefines.h"
#include "Log.h"
#include "Map.h"
#include "ObjectAccessor.h"
#include "ObjectMgr.h"
#include "Player.h"
#include "Random.h"
#include "SpellInfo.h"
#include "SpellMgr.h"
#include "StringFormat.h"
#include "Unit.h"
#include "World.h"
#include "WorldPacket.h"
#include "WorldSession.h"

#include <algorithm>
#include <cctype>
#include <cmath>
#include <ctime>
#include <limits>
#include <random>
#include <sstream>
#include <string_view>
#include <unordered_set>

namespace Timewalking
{
    namespace
    {
        constexpr char const* TIMEWALKING_ADDON_PREFIX = "DinkleTW";
        constexpr char LOG_CATEGORY[] = "module.Timewalking";
        constexpr char MAP_DATA_KEY[] = "TimewalkingMapData";
        constexpr char CREATURE_DATA_KEY[] = "TimewalkingCreatureData";
        constexpr char MCR_EXCLUSION_KEY[] = "Timewalking.McrExcluded";
        constexpr char MCR_CLAIMED_CREATURE_KEY[] = "Timewalking.McrClaimedCreature";

        struct TimewalkingMapData : public DataMap::Base
        {
            bool Active = false;
            uint32 MapId = 0;
            uint8 TargetLevel = 0;
            uint8 LowestOriginalLevel = 0;
            uint8 HighestOriginalLevel = 0;
            bool SourceRangeLocked = false;
            uint32 ConfigSerial = 0;
            bool RewardedAnyBoss = false;
            bool AurasSelected = false;
            uint32 PlayerAuraSpellId = 0;
            uint32 NpcAuraSpellId = 0;
        };

        struct TimewalkingCreatureData : public DataMap::Base
        {
            bool Processed = false;
            bool Rewarded = false;
            bool RestoringNative = false;
            uint8 OriginalLevel = 0;
            uint8 SelectedLevel = 0;
            uint8 LastSourceMinLevel = 0;
            uint8 LastReferenceLevel = 0;
            uint32 LastConfigSerial = 0;
            float DamageMultiplier = 1.0f;
            uint32 LastMaxHealth = 0;
            uint32 LastMaxMana = 0;
            uint32 LastArmor = 0;
        };

        class CreatureCollectVisitor
        {
        public:
            explicit CreatureCollectVisitor(std::vector<Creature*>& creatures) : _creatures(creatures) { }

            void Visit(std::unordered_map<ObjectGuid, Creature*>& creatures)
            {
                for (auto const& pair : creatures)
                    _creatures.push_back(pair.second);
            }

            template<class T>
            void Visit(std::unordered_map<ObjectGuid, T*>&) { }

        private:
            std::vector<Creature*>& _creatures;
        };

        bool IsPeriodicDamageScaleSpell(SpellInfo const* spellInfo)
        {
            if (!spellInfo)
                return false;

            return spellInfo->HasAura(SPELL_AURA_PERIODIC_DAMAGE)
                || spellInfo->HasAura(SPELL_AURA_PERIODIC_DAMAGE_PERCENT)
                || spellInfo->HasAura(SPELL_AURA_PERIODIC_LEECH);
        }

        bool IsHealScaleSpell(SpellInfo const* spellInfo)
        {
            if (!spellInfo)
                return false;

            if (spellInfo->HasEffect(SPELL_EFFECT_HEALTH_LEECH) || spellInfo->HasAura(SPELL_AURA_PERIODIC_LEECH))
                return false;

            return spellInfo->HasEffect(SPELL_EFFECT_HEAL)
                || spellInfo->HasEffect(SPELL_EFFECT_HEAL_MAX_HEALTH)
                || spellInfo->HasEffect(SPELL_EFFECT_HEAL_MECHANICAL)
                || spellInfo->HasEffect(SPELL_EFFECT_HEAL_PCT)
                || spellInfo->HasAura(SPELL_AURA_PERIODIC_HEAL)
                || spellInfo->HasAura(SPELL_AURA_OBS_MOD_HEALTH)
                || spellInfo->HasAura(SPELL_AURA_PERIODIC_HEALTH_FUNNEL);
        }

        std::string LowerCopy(std::string value)
        {
            std::transform(value.begin(), value.end(), value.begin(), [](unsigned char c) { return static_cast<char>(std::tolower(c)); });
            return value;
        }

        std::string NormalizeInstanceMode(std::string value)
        {
            value = LowerCopy(value);
            value.erase(std::remove_if(value.begin(), value.end(), [](unsigned char c)
            {
                return std::isspace(c) || c == '-' || c == '_';
            }), value.end());

            if (value == "10n")
                return "10m";
            if (value == "25n")
                return "25m";
            if (value == "5n")
                return "normal";
            if (value == "5h")
                return "heroic";

            return value.empty() ? "normal" : value;
        }

        uint8 DifficultyFromInstanceMode(std::string const& mode, bool raid)
        {
            if (raid)
            {
                if (mode == "25m")
                    return RAID_DIFFICULTY_25MAN_NORMAL;
                if (mode == "10h")
                    return RAID_DIFFICULTY_10MAN_HEROIC;
                if (mode == "25h")
                    return RAID_DIFFICULTY_25MAN_HEROIC;

                return RAID_DIFFICULTY_10MAN_NORMAL;
            }

            if (mode == "heroic")
                return DUNGEON_DIFFICULTY_HEROIC;
            if (mode == "epic")
                return DUNGEON_DIFFICULTY_EPIC;

            return DUNGEON_DIFFICULTY_NORMAL;
        }

        std::string DefaultInstanceModeForMap(uint32 mapId)
        {
            if (MapEntry const* mapEntry = sMapStore.LookupEntry(mapId))
                return mapEntry->IsRaid() ? "10m" : "normal";

            return "normal";
        }

        std::vector<std::string_view> Split(std::string_view text, char delimiter)
        {
            std::vector<std::string_view> parts;
            size_t start = 0;
            while (start <= text.size())
            {
                size_t end = text.find(delimiter, start);
                if (end == std::string_view::npos)
                    end = text.size();

                parts.emplace_back(text.substr(start, end - start));

                if (end == text.size())
                    break;

                start = end + 1;
            }

            return parts;
        }

        bool ParseUInt(std::string_view text, uint32& value)
        {
            if (text.empty())
                return false;

            uint64 result = 0;
            for (char c : text)
            {
                if (!std::isdigit(static_cast<unsigned char>(c)))
                    return false;

                result = (result * 10) + static_cast<uint32>(c - '0');
                if (result > std::numeric_limits<uint32>::max())
                    return false;
            }

            value = static_cast<uint32>(result);
            return true;
        }

        void Send(Player* player, std::string const& message)
        {
            if (player && player->GetSession())
                ChatHandler(player->GetSession()).SendSysMessage(message.c_str());
        }

        std::string SanitizeForAddon(std::string value, size_t maxLength = 180)
        {
            for (char& c : value)
            {
                unsigned char u = static_cast<unsigned char>(c);
                if (c == '|' || c == '\t' || u < 0x20)
                    c = ' ';
            }

            if (value.size() > maxLength)
                value.resize(maxLength);

            return value;
        }

        void SendAddonMessage(Player* player, std::string const& payload)
        {
            if (!player || !player->GetSession())
                return;

            std::string message = std::string(TIMEWALKING_ADDON_PREFIX) + "\t" + payload;
            WorldPacket data;
            ChatHandler::BuildChatPacket(data, CHAT_MSG_WHISPER, LANG_ADDON, player, player, message);
            player->GetSession()->SendPacket(&data);
        }

        void SendAddonError(Player* player, uint32 requestId, std::string const& message)
        {
            SendAddonMessage(player, Acore::StringFormat("ERR|{}|{}", requestId, SanitizeForAddon(message)));
        }

        TimewalkingMapData* GetMapData(Map const* map)
        {
            if (!map)
                return nullptr;

            // CustomData is intentionally mutable runtime state even though many read paths are const.
            return const_cast<Map*>(map)->CustomData.GetDefault<TimewalkingMapData>(MAP_DATA_KEY);
        }

        TimewalkingCreatureData* GetCreatureData(Creature const* creature)
        {
            if (!creature)
                return nullptr;

            return const_cast<Creature*>(creature)->CustomData.GetDefault<TimewalkingCreatureData>(CREATURE_DATA_KEY);
        }

        bool IsTemplateExcludedFromSourceRange(CreatureTemplate const* creatureTemplate)
        {
            if (!creatureTemplate)
                return true;

            if (HolidayEncounter::IsManagedEntry(creatureTemplate->Entry))
                return true;

            if (creatureTemplate->HasFlagsExtra(CREATURE_FLAG_EXTRA_TRIGGER))
                return true;

            if (creatureTemplate->type == CREATURE_TYPE_CRITTER || creatureTemplate->type == CREATURE_TYPE_NON_COMBAT_PET)
                return true;

            if (creatureTemplate->IsNPCBotOrPet())
                return true;

            return false;
        }

        std::string MapName(uint32 mapId)
        {
            if (MapEntry const* mapEntry = sMapStore.LookupEntry(mapId))
                return mapEntry->name[0] && *mapEntry->name[0] ? mapEntry->name[0] : ("map " + std::to_string(mapId));

            return "map " + std::to_string(mapId);
        }

        std::string MapDisplayName(Timewalking::MapConfig const& mapConfig)
        {
            std::string mode = mapConfig.InstanceMode.empty() ? DefaultInstanceModeForMap(mapConfig.MapId) : mapConfig.InstanceMode;
            return MapName(mapConfig.MapId) + " (" + mode + ")";
        }

        float ClampChance(float chance)
        {
            if (chance < 0.0f)
                return 0.0f;
            if (chance > 100.0f)
                return 100.0f;
            return chance;
        }

        float CombineScale(float mapValue, float configValue)
        {
            return std::max<float>(0.01f, mapValue + configValue - 1.0f);
        }

        uint8 ClampExpansion(uint8 expansion)
        {
            return std::min<uint8>(expansion, MAX_EXPANSIONS - 1);
        }

        uint8 TargetExpansionForLevel(uint8 targetLevel)
        {
            return targetLevel >= 80 ? EXPANSION_WRATH_OF_THE_LICH_KING : EXPANSION_THE_BURNING_CRUSADE;
        }

        uint32 GenerateHealthForExpansion(CreatureBaseStats const* stats, CreatureTemplate const* creatureTemplate, uint8 expansion)
        {
            if (!stats || !creatureTemplate)
                return 0;

            return uint32(std::ceil(float(stats->BaseHealth[ClampExpansion(expansion)]) * creatureTemplate->ModHealth));
        }

        float GenerateBaseDamageForExpansion(CreatureBaseStats const* stats, uint8 expansion)
        {
            if (!stats)
                return 0.0f;

            return stats->BaseDamage[ClampExpansion(expansion)];
        }

        bool LooksLikeNpcBotScriptName(std::string const& name)
        {
            std::string lower = LowerCopy(name);
            return lower.find("npcbot") != std::string::npos ||
                lower.find("bot_") != std::string::npos ||
                lower.find("_bot") != std::string::npos;
        }

        float GetCreatureHealthRate(uint32 rank)
        {
            switch (rank)
            {
                case CREATURE_ELITE_NORMAL:
                    return sWorld->getRate(RATE_CREATURE_NORMAL_HP);
                case CREATURE_ELITE_ELITE:
                    return sWorld->getRate(RATE_CREATURE_ELITE_ELITE_HP);
                case CREATURE_ELITE_RAREELITE:
                    return sWorld->getRate(RATE_CREATURE_ELITE_RAREELITE_HP);
                case CREATURE_ELITE_WORLDBOSS:
                    return sWorld->getRate(RATE_CREATURE_ELITE_WORLDBOSS_HP);
                case CREATURE_ELITE_RARE:
                    return sWorld->getRate(RATE_CREATURE_ELITE_RARE_HP);
                default:
                    return 1.0f;
            }
        }

        std::tm LocalTimeNow()
        {
            std::time_t now = static_cast<std::time_t>(std::time(nullptr));
            std::tm localTime{};

#if defined(_WIN32)
            localtime_s(&localTime, &now);
#else
            localtime_r(&now, &localTime);
#endif

            return localTime;
        }
    }

    TimewalkingMgr* TimewalkingMgr::instance()
    {
        static TimewalkingMgr instance;
        return &instance;
    }

    uint64 TimewalkingMgr::Now() const
    {
        return static_cast<uint64>(std::time(nullptr));
    }

    uint32 TimewalkingMgr::CurrentDayNumber() const
    {
        std::tm localTime = LocalTimeNow();
        // Keep the deterministic daily seed on the same local calendar boundary as the weekday schedule.
        return static_cast<uint32>(localTime.tm_year) * 366u + static_cast<uint32>(localTime.tm_yday);
    }

    uint8 TimewalkingMgr::CurrentWeekday() const
    {
        std::tm localTime = LocalTimeNow();
        return static_cast<uint8>(localTime.tm_wday);
    }

    void TimewalkingMgr::LoadConfig(bool reload)
    {
        _config.Enabled = sConfigMgr->GetOption<bool>("TimeWalking.Enable", true);
        _config.Debug = sConfigMgr->GetOption<bool>("TimeWalking.Debug", false);
        _config.RequireGroupLeader = sConfigMgr->GetOption<bool>("TimeWalking.RequireGroupLeader", true);
        _config.RequireSameBracket = sConfigMgr->GetOption<bool>("TimeWalking.RequireSameBracket", true);
        _config.RewardEnabled = sConfigMgr->GetOption<bool>("TimeWalking.Reward.Enabled", true);
        _config.AnnounceSelection = sConfigMgr->GetOption<bool>("TimeWalking.AnnounceSelection", true);
        _config.AutoDetectNpcBotEntries = sConfigMgr->GetOption<bool>("TimeWalking.NPCBot.AutoDetectEntries", true);

        _config.PendingRunSeconds = sConfigMgr->GetOption<uint32>("TimeWalking.PendingRunSeconds", 300);
        _config.NpcBotMinEntry = sConfigMgr->GetOption<uint32>("TimeWalking.NPCBot.MinEntry", 70000);
        _config.NpcBotMaxEntry = sConfigMgr->GetOption<uint32>("TimeWalking.NPCBot.MaxEntry", 70586);

        _config.HealthMultiplier = sConfigMgr->GetOption<float>("TimeWalking.Scale.Health", 1.00f);
        _config.ManaMultiplier = sConfigMgr->GetOption<float>("TimeWalking.Scale.Mana", 1.00f);
        _config.ArmorMultiplier = sConfigMgr->GetOption<float>("TimeWalking.Scale.Armor", 1.00f);
        _config.DamageMultiplier = sConfigMgr->GetOption<float>("TimeWalking.Scale.Damage", 1.00f);
        _config.BossHealthMultiplier = sConfigMgr->GetOption<float>("TimeWalking.Scale.Boss.Health", 1.25f);
        _config.BossDamageMultiplier = sConfigMgr->GetOption<float>("TimeWalking.Scale.Boss.Damage", 1.10f);
        _config.BossArmorMultiplier = sConfigMgr->GetOption<float>("TimeWalking.Scale.Boss.Armor", 1.00f);
        _config.RewardChanceMultiplier = sConfigMgr->GetOption<float>("TimeWalking.Reward.ChanceMultiplier", 1.00f);

        _config.DynamicLevelFloor = uint8(sConfigMgr->GetOption<uint32>("TimeWalking.Level.DynamicFloor", 0));
        _config.DynamicLevelCeiling = uint8(sConfigMgr->GetOption<uint32>("TimeWalking.Level.DynamicCeiling", 2));
        _config.BossLevelOffset = uint8(sConfigMgr->GetOption<uint32>("TimeWalking.Level.BossOffset", 3));

        _configSerial++;

        LOG_INFO(LOG_CATEGORY, "TimeWalking config {}. Enabled={}", reload ? "reloaded" : "loaded", _config.Enabled);
    }

    void TimewalkingMgr::LoadFromDB()
    {
        _maps.clear();
        _schedule.clear();
        _rewards.clear();
        _spellSwapsBySource.clear();
        _auraPool.clear();
        _managedPlayerAuraSpellIds.clear();
        _managedNpcAuraSpellIds.clear();
        _npcBotEntries.clear();

        if (QueryResult result = WorldDatabase.Query("SELECT map_id, enabled, min_player_level, max_player_level, min_target_level, max_target_level, source_min_level, source_max_level, team, instance_mode, min_group_members, max_group_members, weight, scale_health, scale_mana, scale_armor, scale_damage, scale_boss_health, scale_boss_damage, scale_boss_armor, teleport_x, teleport_y, teleport_z, teleport_o, comment FROM mod_timewalking_map ORDER BY map_id"))
        {
            do
            {
                Field* fields = result->Fetch();
                MapConfig cfg;
                cfg.MapId = fields[0].Get<uint32>();
                cfg.Enabled = fields[1].Get<uint8>() != 0;
                cfg.MinPlayerLevel = fields[2].Get<uint8>();
                cfg.MaxPlayerLevel = fields[3].Get<uint8>();
                cfg.MinTargetLevel = fields[4].Get<uint8>();
                cfg.MaxTargetLevel = fields[5].Get<uint8>();
                cfg.SourceMinLevel = fields[6].Get<uint8>();
                cfg.SourceMaxLevel = fields[7].Get<uint8>();
                cfg.Team = fields[8].Get<uint8>();
                MapEntry const* mapEntry = sMapStore.LookupEntry(cfg.MapId);
                cfg.InstanceMode = NormalizeInstanceMode(fields[9].Get<std::string>());
                if (mapEntry && mapEntry->IsRaid() && cfg.InstanceMode == "normal")
                    cfg.InstanceMode = "10m";
                cfg.Difficulty = DifficultyFromInstanceMode(cfg.InstanceMode, mapEntry && mapEntry->IsRaid());
                cfg.MinGroupMembers = fields[10].Get<uint8>();
                cfg.MaxGroupMembers = fields[11].Get<uint8>();
                cfg.Weight = fields[12].Get<uint32>();
                cfg.HealthMultiplier = fields[13].Get<float>();
                cfg.ManaMultiplier = fields[14].Get<float>();
                cfg.ArmorMultiplier = fields[15].Get<float>();
                cfg.DamageMultiplier = fields[16].Get<float>();
                cfg.BossHealthMultiplier = fields[17].Get<float>();
                cfg.BossDamageMultiplier = fields[18].Get<float>();
                cfg.BossArmorMultiplier = fields[19].Get<float>();
                cfg.X = fields[20].Get<float>();
                cfg.Y = fields[21].Get<float>();
                cfg.Z = fields[22].Get<float>();
                cfg.O = fields[23].Get<float>();
                cfg.Comment = fields[24].Get<std::string>();

                if (cfg.MapId && cfg.Weight)
                    _maps[cfg.MapId] = cfg;
            }
            while (result->NextRow());
        }

        if (QueryResult result = WorldDatabase.Query("SELECT weekday, map_id, weight, enabled FROM mod_timewalking_schedule"))
        {
            do
            {
                Field* fields = result->Fetch();
                ScheduleEntry entry;
                entry.Weekday = fields[0].Get<uint8>();
                entry.MapId = fields[1].Get<uint32>();
                entry.Weight = fields[2].Get<uint32>();
                entry.Enabled = fields[3].Get<uint8>() != 0;

                if (entry.Weekday <= 6 && entry.MapId && entry.Weight)
                    _schedule.push_back(entry);
            }
            while (result->NextRow());
        }

        if (QueryResult result = WorldDatabase.Query("SELECT map_id, creature_entry, player_level, item_entry, min_count, max_count, chance FROM mod_timewalking_boss_reward WHERE enabled = 1"))
        {
            do
            {
                Field* fields = result->Fetch();
                RewardConfig reward;
                reward.MapId = fields[0].Get<uint32>();
                reward.CreatureEntry = fields[1].Get<uint32>();
                reward.PlayerLevel = fields[2].Get<uint8>();
                reward.ItemEntry = fields[3].Get<uint32>();
                reward.MinCount = fields[4].Get<uint32>();
                reward.MaxCount = fields[5].Get<uint32>();
                reward.Chance = fields[6].Get<float>();

                if (reward.ItemEntry && IsEligibleLevel(reward.PlayerLevel))
                    _rewards.push_back(reward);
            }
            while (result->NextRow());
        }

        if (QueryResult result = WorldDatabase.Query("SELECT map_id, source_spell_id, dungeon_normal_spell_id, dungeon_heroic_spell_id, raid_10_spell_id, raid_25_spell_id, raid_10h_spell_id, raid_25h_spell_id FROM mod_timewalking_spell_swap WHERE enabled = 1"))
        {
            do
            {
                Field* fields = result->Fetch();
                SpellSwapConfig swap;
                swap.MapId = fields[0].Get<uint32>();
                swap.SourceSpellId = fields[1].Get<uint32>();
                swap.DungeonNormalSpellId = fields[2].Get<uint32>();
                swap.DungeonHeroicSpellId = fields[3].Get<uint32>();
                swap.Raid10SpellId = fields[4].Get<uint32>();
                swap.Raid25SpellId = fields[5].Get<uint32>();
                swap.Raid10HeroicSpellId = fields[6].Get<uint32>();
                swap.Raid25HeroicSpellId = fields[7].Get<uint32>();

                if (!swap.SourceSpellId || !sSpellMgr->GetSpellInfo(swap.SourceSpellId))
                {
                    LOG_ERROR(LOG_CATEGORY, "Skipping Timewalking spell swap with invalid source spell {}.", swap.SourceSpellId);
                    continue;
                }

                auto checkSpell = [](uint32 spellId) -> bool
                {
                    return !spellId || sSpellMgr->GetSpellInfo(spellId);
                };

                if (!checkSpell(swap.DungeonNormalSpellId) || !checkSpell(swap.DungeonHeroicSpellId) ||
                    !checkSpell(swap.Raid10SpellId) || !checkSpell(swap.Raid25SpellId) ||
                    !checkSpell(swap.Raid10HeroicSpellId) || !checkSpell(swap.Raid25HeroicSpellId))
                {
                    LOG_ERROR(LOG_CATEGORY, "Skipping Timewalking spell swap for source spell {} because one replacement spell does not exist.", swap.SourceSpellId);
                    continue;
                }

                _spellSwapsBySource[swap.SourceSpellId].push_back(swap);
            }
            while (result->NextRow());
        }

        std::unordered_map<uint64, float> auraChanceTotals;
        if (QueryResult result = WorldDatabase.Query("SELECT map_id, target_type, spell_id, chance FROM mod_timewalking_aura_pool WHERE enabled = 1 ORDER BY map_id, target_type, id"))
        {
            do
            {
                Field* fields = result->Fetch();
                AuraConfig aura;
                aura.MapId = fields[0].Get<uint32>();
                aura.TargetType = fields[1].Get<uint8>();
                aura.SpellId = fields[2].Get<uint32>();
                aura.Chance = fields[3].Get<float>();

                if (aura.TargetType > AURA_TARGET_NPC || aura.Chance <= 0.0f)
                    continue;

                if (aura.SpellId && !sSpellMgr->GetSpellInfo(aura.SpellId))
                {
                    LOG_ERROR(LOG_CATEGORY, "Skipping Timewalking aura pool row for invalid spell {}.", aura.SpellId);
                    continue;
                }

                _auraPool.push_back(aura);

                uint64 key = (uint64(aura.MapId) << 8) | uint64(aura.TargetType);
                auraChanceTotals[key] += aura.Chance;

                if (aura.SpellId)
                {
                    if (aura.TargetType == AURA_TARGET_PLAYER_BOT)
                        _managedPlayerAuraSpellIds.insert(aura.SpellId);
                    else
                        _managedNpcAuraSpellIds.insert(aura.SpellId);
                }
            }
            while (result->NextRow());
        }

        for (auto const& pair : auraChanceTotals)
        {
            if (std::abs(pair.second - 100.0f) > 0.01f)
            {
                uint32 mapId = uint32(pair.first >> 8);
                uint8 targetType = uint8(pair.first & 0xFF);
                LOG_WARN(LOG_CATEGORY, "Timewalking aura pool map {} target_type {} has total chance {:.2f}. Rows are normalized at runtime, but 100 is recommended.", mapId, uint32(targetType), pair.second);
            }
        }

        if (_config.AutoDetectNpcBotEntries)
        {
            if (QueryResult result = WorldDatabase.Query("SELECT entry, AIName, ScriptName FROM creature_template WHERE AIName <> '' OR ScriptName <> ''"))
            {
                do
                {
                    Field* fields = result->Fetch();
                    uint32 entry = fields[0].Get<uint32>();
                    std::string aiName = fields[1].Get<std::string>();
                    std::string scriptName = fields[2].Get<std::string>();

                    if (LooksLikeNpcBotScriptName(aiName) || LooksLikeNpcBotScriptName(scriptName))
                        _npcBotEntries.insert(entry);
                }
                while (result->NextRow());
            }
        }

        size_t spellSwapRows = 0;
        for (auto const& pair : _spellSwapsBySource)
            spellSwapRows += pair.second.size();

        LOG_INFO(LOG_CATEGORY, "Loaded {} maps, {} schedule rows, {} reward rows, {} spell swap rows, {} aura pool rows, {} detected NPCBot entries.",
            _maps.size(), _schedule.size(), _rewards.size(), spellSwapRows, _auraPool.size(), _npcBotEntries.size());
    }

    bool TimewalkingMgr::ValidatePlayerAndGroup(Player* player, uint8& targetLevel, std::vector<Player*>& members, size_t& memberCount, std::string& error) const
    {
        if (!player)
        {
            error = "No player context.";
            return false;
        }

        if (!IsEligibleLevel(player->GetLevel()))
        {
            error = "Timewalking is available only at level 70 or level 80.";
            return false;
        }

        Group* group = player->GetGroup();
        targetLevel = player->GetLevel();
        members.clear();
        memberCount = 0;

        if (!group)
        {
            members.push_back(player);
            memberCount = 1;
            return true;
        }

        if (_config.RequireGroupLeader && group->GetLeaderGUID() != player->GetGUID())
        {
            error = "Only the group leader can begin a Timewalking run.";
            return false;
        }

        for (GroupReference* ref = group->GetFirstMember(); ref; ref = ref->next())
        {
            Player* member = ref->GetSource();
            if (!member || !member->GetSession())
                continue;

            if (!IsEligibleLevel(member->GetLevel()))
            {
                error = member->GetName() + " is not level 70 or 80.";
                return false;
            }

            targetLevel = std::max<uint8>(targetLevel, member->GetLevel());
            members.push_back(member);
        }

        if (members.empty())
        {
            error = "No online group members were found.";
            return false;
        }

        if (_config.RequireSameBracket)
        {
            for (Player* member : members)
            {
                if (member->GetLevel() != targetLevel)
                {
                    error = "All online group members must be in the same Timewalking bracket. Set TimeWalking.RequireSameBracket = 0 to allow mixed 70/80 groups.";
                    return false;
                }
            }
        }

        memberCount = members.size();
        for (GroupBotReference const* ref = group->GetFirstBotMember(); ref; ref = ref->next())
        {
            Creature const* bot = ref->GetSource();
            if (bot && bot->IsInWorld())
                ++memberCount;
        }

        return true;
    }

    bool TimewalkingMgr::IsMapEligibleForToday(MapConfig const& mapConfig, Player const* player, uint8 targetLevel, uint32& effectiveWeight) const
    {
        if (!mapConfig.Enabled || !mapConfig.MapId || !mapConfig.Weight)
            return false;

        if (targetLevel < mapConfig.MinTargetLevel || targetLevel > mapConfig.MaxTargetLevel)
            return false;

        if (player && (player->GetLevel() < mapConfig.MinPlayerLevel || player->GetLevel() > mapConfig.MaxPlayerLevel))
            return false;

        if (player && mapConfig.Team != TEAM_MASK_BOTH)
        {
            if (mapConfig.Team == TEAM_MASK_ALLIANCE && player->GetTeamId() != TEAM_ALLIANCE)
                return false;
            if (mapConfig.Team == TEAM_MASK_HORDE && player->GetTeamId() != TEAM_HORDE)
                return false;
        }

        bool hasScheduleForToday = false;
        bool scheduledForToday = false;
        uint32 scheduledWeight = 0;
        uint8 weekday = CurrentWeekday();

        for (ScheduleEntry const& row : _schedule)
        {
            if (!row.Enabled || row.Weekday != weekday)
                continue;

            hasScheduleForToday = true;
            if (row.MapId == mapConfig.MapId)
            {
                scheduledForToday = true;
                scheduledWeight += row.Weight;
            }
        }

        if (hasScheduleForToday && !scheduledForToday)
            return false;

        effectiveWeight = scheduledForToday ? scheduledWeight : mapConfig.Weight;
        return effectiveWeight > 0;
    }

    MapConfig const* TimewalkingMgr::SelectDailyMap(Player const* player, uint8 targetLevel) const
    {
        struct Candidate
        {
            MapConfig const* Config = nullptr;
            uint32 Weight = 0;
        };

        std::vector<Candidate> candidates;
        uint32 totalWeight = 0;

        for (auto const& pair : _maps)
        {
            uint32 effectiveWeight = 0;
            if (!IsMapEligibleForToday(pair.second, player, targetLevel, effectiveWeight))
                continue;

            candidates.push_back({ &pair.second, effectiveWeight });
            totalWeight += effectiveWeight;
        }

        if (candidates.empty() || !totalWeight)
            return nullptr;

        std::sort(candidates.begin(), candidates.end(), [](Candidate const& left, Candidate const& right)
        {
            return left.Config->MapId < right.Config->MapId;
        });

        uint32 seed = CurrentDayNumber() * 1315423911u + targetLevel * 2654435761u;
        std::mt19937 engine(seed);
        std::uniform_int_distribution<uint32> distribution(1, totalWeight);
        uint32 roll = distribution(engine);

        uint32 cursor = 0;
        for (Candidate const& candidate : candidates)
        {
            cursor += candidate.Weight;
            if (roll <= cursor)
                return candidate.Config;
        }

        return candidates.back().Config;
    }

    bool TimewalkingMgr::ValidateSelectedMapForStart(Player* player, MapConfig const& mapConfig, std::vector<Player*> const& members, size_t memberCount, std::string& error) const
    {
        if (memberCount < mapConfig.MinGroupMembers)
        {
            error = Acore::StringFormat("This Timewalking destination requires at least {} active group members, counting players and NPCBots. You currently have {}.",
                uint32(mapConfig.MinGroupMembers), memberCount);
            return false;
        }

        if (memberCount > mapConfig.MaxGroupMembers)
        {
            error = Acore::StringFormat("This Timewalking destination allows at most {} active group members, counting players and NPCBots. You currently have {}.",
                uint32(mapConfig.MaxGroupMembers), memberCount);
            return false;
        }

        MapEntry const* mapEntry = sMapStore.LookupEntry(mapConfig.MapId);
        if (mapEntry && mapEntry->IsNonRaidDungeon())
        {
            Group const* group = player ? player->GetGroup() : nullptr;
            if (group && group->isRaidGroup())
            {
                error = "This Timewalking destination is a 5-player dungeon, but your group is currently a raid. Convert back to a party before starting it.";
                return false;
            }
        }

        for (Player* member : members)
        {
            if (!member || member->GetMapId() != mapConfig.MapId)
                continue;

            if (member == player)
                error = "You are already inside today's Timewalking destination. Leave the instance before starting a new run.";
            else
                error = member->GetName() + " is already inside today's Timewalking destination. The run cannot be restarted while a group member is already there.";

            return false;
        }

        return true;
    }

    bool TimewalkingMgr::PrepareRun(Player* player, uint32 confirmedMapId, bool requireConfirmation, PreparedRun& prepared, std::string& error) const
    {
        prepared = PreparedRun();

        if (!_config.Enabled)
        {
            error = "Timewalking is currently disabled.";
            return false;
        }

        if (requireConfirmation && !confirmedMapId)
        {
            error = "Confirm the Timewalking destination before starting the run.";
            return false;
        }

        if (!ValidatePlayerAndGroup(player, prepared.TargetLevel, prepared.Members, prepared.MemberCount, error))
            return false;

        MapConfig const* selected = SelectDailyMap(player, prepared.TargetLevel);
        if (!selected)
        {
            error = "No Timewalking destination is configured for today and your bracket.";
            return false;
        }

        if (confirmedMapId && confirmedMapId != selected->MapId)
        {
            error = "Today's Timewalking destination changed. Refresh the selector and confirm again.";
            return false;
        }

        prepared.Map = selected;
        prepared.MapId = selected->MapId;
        prepared.MapName = MapDisplayName(*selected);

        return ValidateSelectedMapForStart(player, *selected, prepared.Members, prepared.MemberCount, error);
    }

    void TimewalkingMgr::SendAddonState(Player* player, uint32 requestId)
    {
        PreparedRun prepared;
        std::string error;
        if (!PrepareRun(player, 0, false, prepared, error))
        {
            SendAddonMessage(player, Acore::StringFormat("STATE|{}|{}|0|{}|{}|{}|{}|{}",
                requestId,
                _config.Enabled ? 1 : 0,
                uint32(prepared.TargetLevel),
                prepared.MapId,
                SanitizeForAddon(prepared.MapName),
                prepared.MemberCount,
                SanitizeForAddon(error)));
            return;
        }

        SendAddonMessage(player, Acore::StringFormat("STATE|{}|1|1|{}|{}|{}|{}|",
            requestId, uint32(prepared.TargetLevel), prepared.MapId, SanitizeForAddon(prepared.MapName), prepared.MemberCount));
    }

    void TimewalkingMgr::HandleAddonRequest(Player* player, std::string_view payload)
    {
        std::vector<std::string_view> fields = Split(payload, '|');
        if (fields.empty())
            return;

        uint32 requestId = 0;
        if (fields.size() > 1)
            ParseUInt(fields[1], requestId);

        std::string command = LowerCopy(std::string(fields[0]));
        if (command == "hello" || command == "status" || command == "refresh")
        {
            SendAddonState(player, requestId);
            return;
        }

        if (command == "prepare")
        {
            std::string error;
            PreparedRun prepared;

            if (!PrepareRun(player, 0, false, prepared, error))
            {
                SendAddonError(player, requestId, error);
                SendAddonState(player, requestId);
                return;
            }

            SendAddonMessage(player, Acore::StringFormat("READY|{}|{}|{}|{}|{}",
                requestId, prepared.MapId, uint32(prepared.TargetLevel), SanitizeForAddon(prepared.MapName), prepared.MemberCount));
            return;
        }

        if (command == "start")
        {
            uint32 confirmedMapId = 0;
            if (fields.size() > 2)
                ParseUInt(fields[2], confirmedMapId);

            std::string error;
            uint32 mapId = 0;
            uint8 targetLevel = 0;
            std::string mapName;
            size_t memberCount = 0;

            if (!StartRun(player, confirmedMapId, error, mapId, targetLevel, mapName, memberCount))
            {
                SendAddonError(player, requestId, error);
                SendAddonState(player, requestId);
                return;
            }

            SendAddonMessage(player, Acore::StringFormat("STARTED|{}|{}|{}|{}|{}",
                requestId, mapId, uint32(targetLevel), SanitizeForAddon(mapName), memberCount));
            return;
        }

        SendAddonError(player, requestId, "Unknown Timewalking addon request.");
    }

    bool TimewalkingMgr::ApplyMapDifficulty(Player* player, MapConfig const& mapConfig, std::string& error) const
    {
        if (!player)
        {
            error = "No player context.";
            return false;
        }

        MapEntry const* mapEntry = sMapStore.LookupEntry(mapConfig.MapId);
        if (!mapEntry || !mapEntry->IsDungeon())
            return true;

        Difficulty difficulty = Difficulty(mapConfig.Difficulty);
        if (mapEntry->IsRaid())
        {
            if (mapConfig.Difficulty >= MAX_RAID_DIFFICULTY)
            {
                error = Acore::StringFormat("Invalid raid instance_mode '{}' for {}.", mapConfig.InstanceMode, MapName(mapConfig.MapId));
                return false;
            }

            if (Group* group = player->GetGroup())
            {
                if (!group->isRaidGroup())
                    group->ConvertToRaid();

                group->SetRaidDifficulty(difficulty);
            }
            else
            {
                player->SetRaidDifficulty(difficulty);
                player->SendRaidDifficulty(false);
            }

            return true;
        }

        if (mapConfig.Difficulty >= MAX_DUNGEON_DIFFICULTY)
        {
            error = Acore::StringFormat("Invalid dungeon instance_mode '{}' for {}.", mapConfig.InstanceMode, MapName(mapConfig.MapId));
            return false;
        }

        if (Group* group = player->GetGroup())
            group->SetDungeonDifficulty(difficulty);
        else
        {
            player->SetDungeonDifficulty(difficulty);
            player->SendDungeonDifficulty(false);
        }

        return true;
    }

    bool TimewalkingMgr::StartRun(Player* player, uint32 confirmedMapId, std::string& error, uint32& mapId, uint8& targetLevel, std::string& mapName, size_t& memberCount)
    {
        mapId = 0;
        targetLevel = 0;
        mapName.clear();
        memberCount = 0;

        PreparedRun prepared;
        if (!PrepareRun(player, confirmedMapId, true, prepared, error))
            return false;

        if (!ApplyMapDifficulty(player, *prepared.Map, error))
            return false;

        uint64 expires = Now() + _config.PendingRunSeconds;

        for (Player* member : prepared.Members)
        {
            if (!member || !member->GetSession())
                continue;

            _pendingRuns[member->GetGUID().GetCounter()] = PendingRun{ prepared.MapId, prepared.TargetLevel, expires };

            if (_config.AnnounceSelection)
            {
                std::ostringstream oss;
                oss << "Timewalking begins: " << prepared.MapName << " scaled to level " << uint32(prepared.TargetLevel) << ".";
                Send(member, oss.str());
            }

            member->TeleportTo(prepared.MapId, prepared.Map->X, prepared.Map->Y, prepared.Map->Z, prepared.Map->O);
        }

        mapId = prepared.MapId;
        targetLevel = prepared.TargetLevel;
        mapName = prepared.MapName;
        memberCount = prepared.MemberCount;
        return true;
    }

    void TimewalkingMgr::ActivateTimewalkingMap(Map* map, MapConfig const& mapConfig, uint8 targetLevel)
    {
        if (!map || !map->IsDungeon() || map->GetId() != mapConfig.MapId || !IsEligibleLevel(targetLevel))
            return;

        TimewalkingMapData* data = map->CustomData.Get<TimewalkingMapData>(MAP_DATA_KEY);
        if (!data)
            return;

        bool rerollAuras = !data->AurasSelected || data->MapId != mapConfig.MapId || data->TargetLevel != targetLevel || data->ConfigSerial != _configSerial;

        data->Active = true;
        data->MapId = mapConfig.MapId;
        data->TargetLevel = targetLevel;
        data->ConfigSerial = _configSerial;
        data->LowestOriginalLevel = mapConfig.SourceMinLevel;
        data->HighestOriginalLevel = mapConfig.SourceMaxLevel;
        data->SourceRangeLocked = data->LowestOriginalLevel && data->HighestOriginalLevel;

        if (!data->SourceRangeLocked)
        {
            uint8 computedMinLevel = 0;
            uint8 computedMaxLevel = 0;
            if (TryBuildSourceRange(mapConfig, computedMinLevel, computedMaxLevel))
            {
                if (!data->LowestOriginalLevel)
                    data->LowestOriginalLevel = computedMinLevel;

                if (!data->HighestOriginalLevel)
                    data->HighestOriginalLevel = computedMaxLevel;

                data->SourceRangeLocked = data->LowestOriginalLevel && data->HighestOriginalLevel;
            }
        }

        if (rerollAuras)
        {
            data->PlayerAuraSpellId = SelectAuraForMap(mapConfig.MapId, AURA_TARGET_PLAYER_BOT);
            data->NpcAuraSpellId = SelectAuraForMap(mapConfig.MapId, AURA_TARGET_NPC);
            data->AurasSelected = true;
        }

        map->CustomData.GetDefault<DataMap::Base>(MCR_EXCLUSION_KEY);

        // Map::AddPlayerToMap loads nearby grids before its player-enter hook
        // activates Timewalking. Convert those existing spawns before their next
        // AI update so none retain MCR HP or get one unconverted combat action.
        std::vector<Creature*> preparedCreatures;
        preparedCreatures.reserve(map->GetObjectsStore().Size<Creature>());
        CreatureCollectVisitor worker(preparedCreatures);
        TypeContainerVisitor<CreatureCollectVisitor, MapStoredObjectTypesContainer> visitor(worker);
        visitor.Visit(map->GetObjectsStore());

        for (Creature* creature : preparedCreatures)
            ScaleCreature(creature, true);

        if (_config.Debug)
            LOG_INFO(LOG_CATEGORY, "Activated timewalking on map {} instance {} target level {} source range {}-{}{} playerAura {} npcAura {}.",
                map->GetId(), map->GetInstanceId(), uint32(targetLevel), uint32(data->LowestOriginalLevel), uint32(data->HighestOriginalLevel),
                data->SourceRangeLocked ? "" : " dynamic", data->PlayerAuraSpellId, data->NpcAuraSpellId);
    }

    void TimewalkingMgr::OnPlayerEnterMap(Map* map, Player* player)
    {
        if (!_config.Enabled || !map || !player)
            return;

        auto pending = _pendingRuns.find(player->GetGUID().GetCounter());
        if (pending == _pendingRuns.end())
        {
            if (IsTimewalkingActive(map))
                ApplyPlayerBotAura(player);
            else
                RemoveManagedAuras(player, _managedPlayerAuraSpellIds);

            return;
        }

        PendingRun run = pending->second;
        _pendingRuns.erase(pending);

        if (run.Expires < Now() || run.MapId != map->GetId())
        {
            RemoveManagedAuras(player, _managedPlayerAuraSpellIds);
            return;
        }

        auto cfg = _maps.find(run.MapId);
        if (cfg == _maps.end())
            return;

        ActivateTimewalkingMap(map, cfg->second, run.TargetLevel);
        ApplyPlayerBotAura(player);
    }

    void TimewalkingMgr::OnPlayerLeaveMap(Map* map, Player* player)
    {
        if (!player)
            return;

        RemoveManagedAuras(player, _managedPlayerAuraSpellIds);
    }

    void TimewalkingMgr::OnMapUpdate(Map* map, uint32 /*diff*/)
    {
        if (!map || _config.Enabled)
            return;

        TimewalkingMapData* data = map ? map->CustomData.Get<TimewalkingMapData>(MAP_DATA_KEY) : nullptr;
        if (data && data->Active)
            DeactivateTimewalkingMap(map);
    }

    void TimewalkingMgr::RestoreCreatureNativeStats(Creature* creature, uint32 npcAuraSpellId, uint32 playerAuraSpellId)
    {
        if (!creature)
            return;

        TimewalkingCreatureData* data = creature->CustomData.Get<TimewalkingCreatureData>(CREATURE_DATA_KEY);

        // NPCBots are excluded from creature scaling but can carry the selected
        // player/bot aura. Remove both exact selections because LoadFromDB may
        // already have replaced the managed-aura ID sets during this reload.
        if (npcAuraSpellId && creature->HasAura(npcAuraSpellId))
            creature->RemoveAurasDueToSpell(npcAuraSpellId);
        if (playerAuraSpellId && creature->HasAura(playerAuraSpellId))
            creature->RemoveAurasDueToSpell(playerAuraSpellId);
        RemoveManagedAuras(creature, _managedNpcAuraSpellIds);
        if (IsNpcBotCreature(creature))
            RemoveManagedAuras(creature, _managedPlayerAuraSpellIds);

        if (data && data->Processed && data->OriginalLevel)
        {
            uint32 previousMaxHealth = creature->GetMaxHealth();
            uint32 previousHealth = creature->GetHealth();
            uint32 previousPlayerDamageReq = creature->GetPlayerDamageReq();
            uint32 previousMaxMana = creature->GetMaxPower(POWER_MANA);
            uint32 previousMana = creature->GetPower(POWER_MANA);
            bool wasAlive = creature->IsAlive() && previousHealth != 0;
            double healthPct = previousMaxHealth ? double(previousHealth) / double(previousMaxHealth) : 1.0;
            double manaPct = previousMaxMana ? double(previousMana) / double(previousMaxMana) : 1.0;

            data->RestoringNative = true;

            // SelectLevel restores the native level's health, mana, weapon
            // damage, and attack power. The restoring flag makes the pre-select
            // hook choose the exact level captured before Timewalking.
            creature->SelectLevel(true);

            if (CreatureTemplate const* creatureTemplate = creature->GetCreatureTemplate())
            {
                if (CreatureBaseStats const* nativeStats = sObjectMgr->GetCreatureBaseStats(data->OriginalLevel, creatureTemplate->unit_class))
                    creature->SetStatFlatModifier(UNIT_MOD_ARMOR, BASE_VALUE, float(nativeStats->GenerateArmor(creatureTemplate)));
            }
            creature->UpdateAllStats();

            uint32 nativeMaxHealth = creature->GetMaxHealth();
            uint32 restoredHealth = wasAlive && nativeMaxHealth
                ? std::max<uint32>(1, uint32(std::round(double(nativeMaxHealth) * healthPct))) : 0;
            restoredHealth = std::min(restoredHealth, nativeMaxHealth);

            if (wasAlive)
            {
                creature->SetFullHealth();
                creature->ResetPlayerDamageReq();
                uint32 nativeDamageReq = creature->GetPlayerDamageReq();
                uint32 restoredDamageReq = previousMaxHealth
                    ? uint32((uint64(previousPlayerDamageReq) * uint64(nativeMaxHealth)) / uint64(previousMaxHealth))
                    : nativeDamageReq;
                restoredDamageReq = std::min(restoredDamageReq, nativeDamageReq);
                if (nativeDamageReq > restoredDamageReq)
                    creature->LowerPlayerDamageReq(nativeDamageReq - restoredDamageReq, false);
                creature->SetHealth(restoredHealth);
            }
            else
                creature->SetHealth(0);

            if (creature->getPowerType() == POWER_MANA)
            {
                uint32 nativeMaxMana = creature->GetMaxPower(POWER_MANA);
                uint32 restoredMana = nativeMaxMana
                    ? uint32(std::round(double(nativeMaxMana) * manaPct)) : 0;
                creature->SetPower(POWER_MANA, std::min(restoredMana, nativeMaxMana));
            }

            data->RestoringNative = false;
        }

        creature->CustomData.Erase(MCR_CLAIMED_CREATURE_KEY);
        creature->CustomData.Erase(CREATURE_DATA_KEY);
    }

    void TimewalkingMgr::DeactivateTimewalkingMap(Map* map)
    {
        TimewalkingMapData* data = map ? map->CustomData.Get<TimewalkingMapData>(MAP_DATA_KEY) : nullptr;
        if (!map || !data || !data->Active)
            return;

        uint32 npcAuraSpellId = data->NpcAuraSpellId;
        uint32 playerAuraSpellId = data->PlayerAuraSpellId;

        // Snapshot map storage before aura removal or script callbacks can queue
        // object removal and invalidate a live container traversal.
        std::vector<Creature*> creatures;
        creatures.reserve(map->GetObjectsStore().Size<Creature>());
        CreatureCollectVisitor worker(creatures);
        TypeContainerVisitor<CreatureCollectVisitor, MapStoredObjectTypesContainer> visitor(worker);
        visitor.Visit(map->GetObjectsStore());

        for (Creature* creature : creatures)
            RestoreCreatureNativeStats(creature, npcAuraSpellId, playerAuraSpellId);

        std::vector<Player*> playersToClean;
        Map::PlayerList const& players = map->GetPlayers();
        playersToClean.reserve(players.getSize());
        for (Map::PlayerList::const_iterator itr = players.begin(); itr != players.end(); ++itr)
            if (Player* player = itr->GetSource())
                playersToClean.push_back(player);

        for (Player* player : playersToClean)
        {
            if (playerAuraSpellId)
                player->RemoveAurasDueToSpell(playerAuraSpellId);
            RemoveManagedAuras(player, _managedPlayerAuraSpellIds);
        }

        data->Active = false;
        data->MapId = 0;
        data->TargetLevel = 0;
        data->LowestOriginalLevel = 0;
        data->HighestOriginalLevel = 0;
        data->SourceRangeLocked = false;
        data->ConfigSerial = _configSerial;
        data->RewardedAnyBoss = false;
        data->PlayerAuraSpellId = 0;
        data->NpcAuraSpellId = 0;
        data->AurasSelected = false;

        // Keep the map exclusion until every loaded creature has been restored.
        // MCR resumes on the next creature update from a native baseline.
        map->CustomData.Erase(MCR_EXCLUSION_KEY);

        LOG_INFO(LOG_CATEGORY, "Deactivated timewalking on map {} instance {}; restored native creature stats and released MCR ownership.",
            map->GetId(), map->GetInstanceId());
    }

    void TimewalkingMgr::OnPlayerReleasedGhost(Player* player)
    {
        if (RespawnPlayerAtEntrance(player))
            _blockedGraveyardRepopPlayers.insert(player->GetGUID().GetCounter());
    }

    bool TimewalkingMgr::OnPlayerCanRepopAtGraveyard(Player* player)
    {
        if (!player)
            return true;

        if (_blockedGraveyardRepopPlayers.erase(player->GetGUID().GetCounter()))
            return false;

        return true;
    }

    bool TimewalkingMgr::RespawnPlayerAtEntrance(Player* player)
    {
        if (!_config.Enabled || !player || !player->IsInWorld() || player->IsAlive())
            return false;

        Map* map = player->GetMap();
        if (!IsTimewalkingActive(map))
            return false;

        TimewalkingMapData* data = GetMapData(map);
        if (!data)
            return false;

        auto mapItr = _maps.find(data->MapId);
        if (mapItr == _maps.end())
            return false;

        MapConfig const& mapConfig = mapItr->second;
        if (mapConfig.MapId != map->GetId())
            return false;

        uint32 instanceId = map->GetInstanceId();
        if (!player->TeleportTo(mapConfig.MapId, mapConfig.X, mapConfig.Y, mapConfig.Z, mapConfig.O))
            return false;

        player->CombatStop();
        player->GetThreatMgr().RemoveMeFromThreatLists();
        player->ResurrectPlayer(1.0f);

        if (!player->IsAlive())
            return false;

        player->SpawnCorpseBones();
        player->RemovePlayerFlag(PLAYER_FLAGS_IS_OUT_OF_BOUNDS);
        ApplyPlayerBotAura(player);

        if (_config.Debug)
            LOG_INFO(LOG_CATEGORY, "Respawned {} at Timewalking entrance for map {} instance {}.",
                player->GetName(), mapConfig.MapId, instanceId);

        return true;
    }

    bool TimewalkingMgr::IsTimewalkingActive(Map const* map) const
    {
        if (!_config.Enabled || !map || !map->IsDungeon())
            return false;

        TimewalkingMapData* data = GetMapData(map);
        return data && data->Active && data->MapId == map->GetId() && IsEligibleLevel(data->TargetLevel);
    }

    uint32 TimewalkingMgr::SelectSpellSwapTarget(SpellSwapConfig const& swap, MapConfig const& mapConfig) const
    {
        MapEntry const* mapEntry = sMapStore.LookupEntry(mapConfig.MapId);
        bool raid = mapEntry && mapEntry->IsRaid();

        if (raid)
        {
            switch (Difficulty(mapConfig.Difficulty))
            {
                case RAID_DIFFICULTY_25MAN_NORMAL:
                    return swap.Raid25SpellId;
                case RAID_DIFFICULTY_10MAN_HEROIC:
                    return swap.Raid10HeroicSpellId;
                case RAID_DIFFICULTY_25MAN_HEROIC:
                    return swap.Raid25HeroicSpellId;
                case RAID_DIFFICULTY_10MAN_NORMAL:
                default:
                    return swap.Raid10SpellId;
            }
        }

        if (Difficulty(mapConfig.Difficulty) == DUNGEON_DIFFICULTY_NORMAL)
            return swap.DungeonNormalSpellId;

        return swap.DungeonHeroicSpellId;
    }

    uint32 TimewalkingMgr::GetSpellReplacement(Unit* caster, uint32 spellId) const
    {
        if (!_config.Enabled || !caster || !spellId || caster->GetTypeId() == TYPEID_PLAYER)
            return spellId;

        if (!IsTimewalkingActive(caster->GetMap()))
            return spellId;

        Creature* creature = caster->ToCreature();
        if (creature && IsCreatureExcluded(creature))
            return spellId;

        std::vector<SpellSwapConfig> const* swaps = nullptr;
        auto swapsItr = _spellSwapsBySource.find(spellId);
        if (swapsItr != _spellSwapsBySource.end())
            swaps = &swapsItr->second;
        else
        {
            uint32 difficultyId = sSpellMgr->GetSpellDifficultyId(spellId);
            if (difficultyId)
            {
                for (auto const& pair : _spellSwapsBySource)
                {
                    if (sSpellMgr->GetSpellDifficultyId(pair.first) == difficultyId)
                    {
                        swaps = &pair.second;
                        break;
                    }
                }
            }
        }

        if (!swaps)
            return spellId;

        TimewalkingMapData* data = GetMapData(caster->GetMap());
        if (!data)
            return spellId;

        auto mapItr = _maps.find(data->MapId);
        if (mapItr == _maps.end())
            return spellId;

        SpellSwapConfig const* fallback = nullptr;
        for (SpellSwapConfig const& swap : *swaps)
        {
            if (swap.MapId == data->MapId)
            {
                uint32 replacement = SelectSpellSwapTarget(swap, mapItr->second);
                if (replacement && replacement != spellId)
                    return replacement;

                return spellId;
            }

            if (swap.MapId == 0)
                fallback = &swap;
        }

        if (fallback)
        {
            uint32 replacement = SelectSpellSwapTarget(*fallback, mapItr->second);
            if (replacement && replacement != spellId)
                return replacement;
        }

        return spellId;
    }

    uint32 TimewalkingMgr::SelectAuraForMap(uint32 mapId, uint8 targetType) const
    {
        struct Candidate
        {
            AuraConfig const* Config = nullptr;
            float Chance = 0.0f;
        };

        std::vector<Candidate> candidates;
        bool hasMapSpecificRows = false;

        for (AuraConfig const& aura : _auraPool)
        {
            if (aura.TargetType != targetType || aura.Chance <= 0.0f)
                continue;

            if (aura.MapId == mapId)
                hasMapSpecificRows = true;
        }

        float totalChance = 0.0f;
        for (AuraConfig const& aura : _auraPool)
        {
            if (aura.TargetType != targetType || aura.Chance <= 0.0f)
                continue;

            if (hasMapSpecificRows ? aura.MapId != mapId : aura.MapId != 0)
                continue;

            candidates.push_back({ &aura, aura.Chance });
            totalChance += aura.Chance;
        }

        if (candidates.empty() || totalChance <= 0.0f)
            return 0;

        float roll = frand(0.0f, totalChance);
        float cursor = 0.0f;
        for (Candidate const& candidate : candidates)
        {
            cursor += candidate.Chance;
            if (roll <= cursor)
                return candidate.Config->SpellId;
        }

        return candidates.back().Config->SpellId;
    }

    void TimewalkingMgr::ApplyManagedAura(Unit* unit, uint32 selectedSpellId, std::unordered_set<uint32> const& managedSpellIds) const
    {
        if (!unit)
            return;

        for (uint32 spellId : managedSpellIds)
        {
            if (spellId && spellId != selectedSpellId && unit->HasAura(spellId))
                unit->RemoveAurasDueToSpell(spellId);
        }

        if (selectedSpellId && !unit->HasAura(selectedSpellId))
            unit->AddAura(selectedSpellId, unit);
    }

    void TimewalkingMgr::RemoveManagedAuras(Unit* unit, std::unordered_set<uint32> const& managedSpellIds) const
    {
        if (!unit)
            return;

        for (uint32 spellId : managedSpellIds)
        {
            if (spellId && unit->HasAura(spellId))
                unit->RemoveAurasDueToSpell(spellId);
        }
    }

    void TimewalkingMgr::ApplyPlayerBotAura(Unit* unit) const
    {
        if (!unit)
            return;

        bool playerOrBot = unit->GetTypeId() == TYPEID_PLAYER || IsNpcBotUnit(unit);
        if (!playerOrBot)
            return;

        if (!IsTimewalkingActive(unit->GetMap()))
        {
            RemoveManagedAuras(unit, _managedPlayerAuraSpellIds);
            return;
        }

        TimewalkingMapData* data = GetMapData(unit->GetMap());
        ApplyManagedAura(unit, data ? data->PlayerAuraSpellId : 0, _managedPlayerAuraSpellIds);
    }

    void TimewalkingMgr::ApplyNpcAura(Creature* creature) const
    {
        if (!creature || IsCreatureExcluded(creature))
            return;

        if (!IsTimewalkingActive(creature->GetMap()))
        {
            RemoveManagedAuras(creature, _managedNpcAuraSpellIds);
            return;
        }

        TimewalkingMapData* data = GetMapData(creature->GetMap());
        ApplyManagedAura(creature, data ? data->NpcAuraSpellId : 0, _managedNpcAuraSpellIds);
    }

    bool TimewalkingMgr::IsNpcBotCreature(Creature const* creature) const
    {
        if (!creature)
            return false;

        uint32 entry = creature->GetEntry();
        if (_npcBotEntries.find(entry) != _npcBotEntries.end())
            return true;

        if (_config.NpcBotMinEntry && _config.NpcBotMaxEntry && entry >= _config.NpcBotMinEntry && entry <= _config.NpcBotMaxEntry)
            return true;

        if (creature->IsNPCBotOrPet())
            return true;

        if (LooksLikeNpcBotScriptName(creature->GetScriptName()) || LooksLikeNpcBotScriptName(creature->GetAIName()))
            return true;

        return false;
    }

    bool TimewalkingMgr::IsNpcBotUnit(Unit const* unit) const
    {
        if (!unit || unit->GetTypeId() == TYPEID_PLAYER)
            return false;

        Creature const* creature = unit->GetTypeId() == TYPEID_UNIT ? const_cast<Unit*>(unit)->ToCreature() : nullptr;
        return creature && IsNpcBotCreature(creature);
    }

    bool TimewalkingMgr::IsOwnedNpcBotUnit(Unit const* unit) const
    {
        if (!unit || unit->GetTypeId() != TYPEID_UNIT)
            return false;

        Creature const* creature = const_cast<Unit*>(unit)->ToCreature();
        return creature && creature->IsNPCBot() && !creature->IsFreeBot() && creature->GetBotOwner();
    }

    bool TimewalkingMgr::IsCreatureExcluded(Creature const* creature) const
    {
        if (!creature)
            return true;

        // Seasonal encounters own their locked bracket, including their loot and summons.
        if (HolidayEncounter::IsManagedEntry(creature->GetEntry()))
            return true;

        if (creature->IsTrigger() || creature->IsCritter())
            return true;

        if (IsNpcBotCreature(creature))
            return true;

        if (creature->IsControlledByPlayer())
            return true;

        if (creature->IsPet() || creature->IsTotem())
        {
            Unit* owner = creature->GetCharmerOrOwner();
            if (!owner)
                owner = creature->GetCreator();

            if (owner && (owner->GetTypeId() == TYPEID_PLAYER || IsNpcBotUnit(owner)))
                return true;
        }

        return false;
    }

    uint8 TimewalkingMgr::ComputeSelectedLevel(Creature* creature, uint8 originalLevel)
    {
        if (!creature || !IsTimewalkingActive(creature->GetMap()))
            return originalLevel;

        TimewalkingMapData* mapData = GetMapData(creature->GetMap());
        if (!mapData)
            return originalLevel;

        if (!mapData->SourceRangeLocked)
        {
            if (!mapData->LowestOriginalLevel || originalLevel < mapData->LowestOriginalLevel)
                mapData->LowestOriginalLevel = originalLevel;

            if (originalLevel > mapData->HighestOriginalLevel)
                mapData->HighestOriginalLevel = originalLevel;
        }

        uint8 target = mapData->TargetLevel;
        bool boss = IsRewardBoss(creature);

        int32 floor = std::max<int32>(1, int32(target) - int32(_config.DynamicLevelFloor));
        int32 ceiling = int32(target) + int32(_config.DynamicLevelCeiling);
        int32 hardCeiling = target >= 80 ? 83 : 73;
        int32 selected = int32(target);

        if (boss)
        {
            floor = std::max<int32>(floor, int32(target));
            ceiling = std::max<int32>(ceiling, int32(target) + int32(_config.BossLevelOffset));
            selected = int32(target) + int32(_config.BossLevelOffset);
        }
        else
        {
            uint8 sourceMin = mapData->LowestOriginalLevel ? mapData->LowestOriginalLevel : originalLevel;
            uint8 sourceMax = std::max<uint8>(mapData->HighestOriginalLevel, originalLevel);
            if (sourceMin > sourceMax)
                std::swap(sourceMin, sourceMax);

            int32 sourceSpan = int32(sourceMax) - int32(sourceMin);
            int32 targetSpan = std::max<int32>(0, std::min<int32>(ceiling, hardCeiling) - floor);

            if (sourceSpan > 0 && targetSpan > 0)
            {
                int32 sourceOffset = std::clamp<int32>(int32(originalLevel) - int32(sourceMin), 0, sourceSpan);
                float normalized = float(sourceOffset) / float(sourceSpan);
                selected = floor + int32(std::round(normalized * float(targetSpan)));
            }
        }

        selected = std::clamp<int32>(selected, floor, std::min<int32>(ceiling, hardCeiling));
        return static_cast<uint8>(selected);
    }

    void TimewalkingMgr::OnBeforeCreatureSelectLevel(Creature* creature, uint8& level)
    {
        if (!creature)
            return;

        TimewalkingCreatureData* data = creature->CustomData.Get<TimewalkingCreatureData>(CREATURE_DATA_KEY);
        if (data && data->RestoringNative && data->OriginalLevel)
        {
            level = data->OriginalLevel;
            return;
        }

        if (!IsTimewalkingActive(creature->GetMap()) || IsCreatureExcluded(creature))
            return;

        data = GetCreatureData(creature);
        if (!data->OriginalLevel)
            data->OriginalLevel = level;

        uint8 selected = ComputeSelectedLevel(creature, data->OriginalLevel);
        data->SelectedLevel = selected;

        // Keep core initialization on the native level. ScaleCreature changes the
        // displayed level and applies the selected/native output ratio afterward.
        // Replacing `level` here also initializes weapon/AP at the selected level,
        // applying level growth twice for creatures loaded after activation.
    }

    void TimewalkingMgr::OnCreatureSelectLevel(Creature* creature)
    {
        if (creature)
            if (TimewalkingCreatureData* data = creature->CustomData.Get<TimewalkingCreatureData>(CREATURE_DATA_KEY))
                if (data->RestoringNative)
                    return;

        ScaleCreature(creature, true);
    }

    void TimewalkingMgr::OnCreatureUpdate(Creature* creature, uint32 /*diff*/)
    {
        if (creature && IsNpcBotCreature(creature))
        {
            ApplyPlayerBotAura(creature);
            return;
        }

        ScaleCreature(creature, false);
    }

    bool TimewalkingMgr::IsRewardBoss(Creature const* creature) const
    {
        if (!creature)
            return false;

        MapEntry const* mapEntry = sMapStore.LookupEntry(creature->GetMapId());
        bool raid = mapEntry && mapEntry->IsRaid();

        CreatureTemplate const* creatureTemplate = creature->GetCreatureTemplate();
        if (raid && creatureTemplate && creatureTemplate->rank == CREATURE_ELITE_WORLDBOSS)
            return true;

        if (raid && creature->isWorldBoss())
            return true;

        if (creature->IsDungeonBoss())
            return true;

        if (!raid && creatureTemplate && creatureTemplate->rank == CREATURE_ELITE_RAREELITE)
            return true;

        uint32 entry = creature->GetEntry();
        uint32 mapId = creature->GetMapId();
        return std::any_of(_rewards.begin(), _rewards.end(), [entry, mapId](RewardConfig const& reward)
        {
            bool mapMatch = reward.MapId == 0 || reward.MapId == mapId;
            bool creatureMatch = reward.CreatureEntry != 0 && reward.CreatureEntry == entry;
            return mapMatch && creatureMatch;
        });
    }

    bool TimewalkingMgr::IsRewardBossTemplate(uint32 mapId, CreatureTemplate const* creatureTemplate) const
    {
        if (!creatureTemplate)
            return false;

        MapEntry const* mapEntry = sMapStore.LookupEntry(mapId);
        bool raid = mapEntry && mapEntry->IsRaid();

        if (raid && creatureTemplate->rank == CREATURE_ELITE_WORLDBOSS)
            return true;

        if (creatureTemplate->type_flags & CREATURE_TYPE_FLAG_BOSS_MOB)
            return true;

        if (creatureTemplate->HasFlagsExtra(CREATURE_FLAG_EXTRA_DUNGEON_BOSS))
            return true;

        if (!raid && creatureTemplate->rank == CREATURE_ELITE_RAREELITE)
            return true;

        uint32 entry = creatureTemplate->Entry;
        return std::any_of(_rewards.begin(), _rewards.end(), [entry, mapId](RewardConfig const& reward)
        {
            bool mapMatch = reward.MapId == 0 || reward.MapId == mapId;
            bool creatureMatch = reward.CreatureEntry != 0 && reward.CreatureEntry == entry;
            return mapMatch && creatureMatch;
        });
    }

    bool TimewalkingMgr::TryBuildSourceRange(MapConfig const& mapConfig, uint8& sourceMinLevel, uint8& sourceMaxLevel) const
    {
        sourceMinLevel = 0;
        sourceMaxLevel = 0;

        uint8 spawnMask = mapConfig.Difficulty < 8 ? uint8(1u << mapConfig.Difficulty) : 0;
        if (!spawnMask)
            return false;

        for (auto const& pair : sObjectMgr->GetAllCreatureData())
        {
            CreatureData const& creatureData = pair.second;
            if (creatureData.mapid != mapConfig.MapId || !(creatureData.spawnMask & spawnMask))
                continue;

            uint32 entries[] = { creatureData.id, creatureData.id2, creatureData.id3 };
            for (uint32 entry : entries)
            {
                if (!entry)
                    continue;

                CreatureTemplate const* creatureTemplate = sObjectMgr->GetCreatureTemplate(entry);
                if (IsTemplateExcludedFromSourceRange(creatureTemplate) || IsRewardBossTemplate(mapConfig.MapId, creatureTemplate))
                    continue;

                uint8 minLevel = std::min(creatureTemplate->minlevel, creatureTemplate->maxlevel);
                uint8 maxLevel = std::max(creatureTemplate->minlevel, creatureTemplate->maxlevel);
                if (!minLevel || !maxLevel)
                    continue;

                if (!sourceMinLevel || minLevel < sourceMinLevel)
                    sourceMinLevel = minLevel;

                if (maxLevel > sourceMaxLevel)
                    sourceMaxLevel = maxLevel;
            }
        }

        if (sourceMinLevel && sourceMaxLevel)
        {
            if (sourceMinLevel > sourceMaxLevel)
                std::swap(sourceMinLevel, sourceMaxLevel);

            return true;
        }

        return false;
    }

    void TimewalkingMgr::ScaleCreature(Creature* creature, bool /*force*/)
    {
        if (!creature || !IsTimewalkingActive(creature->GetMap()) || IsCreatureExcluded(creature))
            return;

        if (!creature->IsAlive())
            return;

        TimewalkingMapData* mapData = GetMapData(creature->GetMap());
        TimewalkingCreatureData* data = GetCreatureData(creature);
        if (!mapData || !data)
            return;

        if (data->RestoringNative)
            return;

        if (!data->OriginalLevel)
            data->OriginalLevel = creature->GetLevel();

        uint8 selectedLevel = ComputeSelectedLevel(creature, data->OriginalLevel);
        uint8 sourceMinLevel = mapData->LowestOriginalLevel;
        uint8 referenceLevel = mapData->HighestOriginalLevel;

        bool sameScaleInputs = data->Processed
            && data->SelectedLevel == selectedLevel
            && data->LastSourceMinLevel == sourceMinLevel
            && data->LastReferenceLevel == referenceLevel
            && data->LastConfigSerial == _configSerial;
        bool scaledStatsStillApplied = data->LastMaxHealth
            && creature->GetLevel() == selectedLevel
            && creature->GetMaxHealth() == data->LastMaxHealth
            && creature->GetMaxPower(POWER_MANA) == data->LastMaxMana
            && creature->GetArmor() == data->LastArmor;

        if (sameScaleInputs && scaledStatsStillApplied)
        {
            creature->CustomData.GetDefault<DataMap::Base>(MCR_CLAIMED_CREATURE_KEY);
            ApplyNpcAura(creature);
            return;
        }

        CreatureTemplate const* creatureTemplate = creature->GetCreatureTemplate();
        if (!creatureTemplate)
            return;

        CreatureBaseStats const* originalStats = sObjectMgr->GetCreatureBaseStats(data->OriginalLevel, creatureTemplate->unit_class);
        CreatureBaseStats const* selectedStats = sObjectMgr->GetCreatureBaseStats(selectedLevel, creatureTemplate->unit_class);
        if (!originalStats || !selectedStats)
            return;

        uint8 originalExpansion = ClampExpansion(creatureTemplate->expansion);
        uint8 targetExpansion = TargetExpansionForLevel(mapData->TargetLevel);

        MapConfig const* mapConfig = nullptr;
        auto mapItr = _maps.find(mapData->MapId);
        if (mapItr != _maps.end())
            mapConfig = &mapItr->second;

        bool boss = IsRewardBoss(creature);
        float healthMod = CombineScale(mapConfig ? mapConfig->HealthMultiplier : 1.0f, _config.HealthMultiplier);
        float manaMod = CombineScale(mapConfig ? mapConfig->ManaMultiplier : 1.0f, _config.ManaMultiplier);
        float armorMod = CombineScale(mapConfig ? mapConfig->ArmorMultiplier : 1.0f, _config.ArmorMultiplier);
        float damageMod = CombineScale(mapConfig ? mapConfig->DamageMultiplier : 1.0f, _config.DamageMultiplier);

        if (boss)
        {
            healthMod *= CombineScale(mapConfig ? mapConfig->BossHealthMultiplier : 1.0f, _config.BossHealthMultiplier);
            armorMod *= CombineScale(mapConfig ? mapConfig->BossArmorMultiplier : 1.0f, _config.BossArmorMultiplier);
            damageMod *= CombineScale(mapConfig ? mapConfig->BossDamageMultiplier : 1.0f, _config.BossDamageMultiplier);
        }

        uint32 previousMaxHealth = creature->GetMaxHealth();
        uint32 previousHealth = creature->GetHealth();
        uint32 previousPlayerDamageReq = creature->GetPlayerDamageReq();
        float healthPct = previousMaxHealth ? float(previousHealth) / float(previousMaxHealth) : 1.0f;
        uint32 previousMaxMana = creature->GetMaxPower(POWER_MANA);
        uint32 previousMana = creature->GetPower(POWER_MANA);
        float manaPct = previousMaxMana ? float(previousMana) / float(previousMaxMana) : 1.0f;

        uint32 selectedHealth = std::max<uint32>(1, GenerateHealthForExpansion(selectedStats, creatureTemplate, targetExpansion));
        uint32 rank = creature->IsPet() ? 0 : creatureTemplate->rank;
        uint32 finalHealth = std::max<uint32>(1, uint32(std::round(float(selectedHealth) * GetCreatureHealthRate(rank) * healthMod)));

        uint32 originalMana = originalStats->GenerateMana(creatureTemplate);
        uint32 selectedMana = selectedStats->GenerateMana(creatureTemplate);
        uint32 finalMana = originalMana ? uint32(std::round(float(selectedMana) * manaMod)) : 0;

        uint32 selectedArmor = selectedStats->GenerateArmor(creatureTemplate);
        uint32 finalArmor = uint32(std::round(float(selectedArmor) * armorMod));

        float originalBaseDamage = std::max<float>(0.0001f, GenerateBaseDamageForExpansion(originalStats, originalExpansion));
        float selectedBaseDamage = std::max<float>(0.0001f, GenerateBaseDamageForExpansion(selectedStats, targetExpansion));
        data->DamageMultiplier = std::max<float>(0.01f, (selectedBaseDamage / originalBaseDamage) * damageMod);

        if (creature->GetLevel() != selectedLevel)
            creature->SetLevel(selectedLevel);

        creature->SetArmor(finalArmor);
        creature->SetStatFlatModifier(UNIT_MOD_ARMOR, BASE_VALUE, float(finalArmor));

        creature->SetCreateHealth(finalHealth);
        creature->SetMaxHealth(finalHealth);
        creature->SetStatFlatModifier(UNIT_MOD_HEALTH, BASE_VALUE, float(finalHealth));

        creature->SetCreateMana(finalMana);
        creature->SetMaxPower(POWER_MANA, finalMana);
        creature->SetStatFlatModifier(UNIT_MOD_MANA, BASE_VALUE, float(finalMana));

        uint32 newCurrentHealth = std::max<uint32>(1, uint32(std::round(float(finalHealth) * healthPct)));
        creature->SetHealth(std::min<uint32>(newCurrentHealth, finalHealth));

        if (creature->getPowerType() == POWER_MANA)
        {
            uint32 newCurrentMana = finalMana ? uint32(std::round(float(finalMana) * manaPct)) : 0;
            creature->SetPower(POWER_MANA, std::min<uint32>(newCurrentMana, finalMana));
        }

        bool firstScale = !data->Processed;
        creature->UpdateAllStats();

        data->Processed = true;
        data->SelectedLevel = selectedLevel;
        data->LastSourceMinLevel = sourceMinLevel;
        data->LastReferenceLevel = referenceLevel;
        data->LastConfigSerial = _configSerial;

        if (_config.Debug)
        {
            LOG_INFO(LOG_CATEGORY, "Scaled {} ({}) entry {} {} -> {} targetExp {} HP {} armor {} dmgx {:.3f}", creature->GetName(), creature->GetGUID().GetCounter(), creature->GetEntry(), uint32(data->OriginalLevel), uint32(selectedLevel), uint32(targetExpansion), finalHealth, finalArmor, data->DamageMultiplier);
        }

        ApplyNpcAura(creature);

        // Preserve resource percentages across stat-changing managed auras too.
        uint32 effectiveMaxHealth = creature->GetMaxHealth();
        if (!firstScale && effectiveMaxHealth < previousMaxHealth && previousPlayerDamageReq)
        {
            uint32 adjustedRequirement = uint32((uint64(previousPlayerDamageReq) * uint64(effectiveMaxHealth))
                / uint64(previousMaxHealth));
            creature->LowerPlayerDamageReq(previousPlayerDamageReq - adjustedRequirement, false);
        }

        uint32 effectiveHealth = effectiveMaxHealth
            ? std::max<uint32>(1, uint32(std::round(float(effectiveMaxHealth) * healthPct))) : 0;
        creature->SetHealth(std::min(effectiveHealth, effectiveMaxHealth));

        if (creature->getPowerType() == POWER_MANA)
        {
            uint32 effectiveMaxMana = creature->GetMaxPower(POWER_MANA);
            uint32 effectiveMana = effectiveMaxMana
                ? uint32(std::round(float(effectiveMaxMana) * manaPct)) : 0;
            creature->SetPower(POWER_MANA, std::min(effectiveMana, effectiveMaxMana));
        }

        if (firstScale)
        {
            // ResetPlayerDamageReq uses current health. Build the initial loot
            // threshold from the final, post-aura max HP without healing the mob.
            uint32 scaledCurrentHealth = creature->GetHealth();
            creature->SetFullHealth();
            creature->ResetPlayerDamageReq();
            creature->SetHealth(std::min(scaledCurrentHealth, creature->GetMaxHealth()));
        }

        // Managed NPC auras may legitimately modify these effective stats. Cache
        // post-aura values so the next creature update does not rescale every tick.
        data->LastMaxHealth = creature->GetMaxHealth();
        data->LastMaxMana = creature->GetMaxPower(POWER_MANA);
        data->LastArmor = creature->GetArmor();
        creature->CustomData.GetDefault<DataMap::Base>(MCR_CLAIMED_CREATURE_KEY);
    }

    float TimewalkingMgr::GetCreatureOutputMultiplier(Unit* source) const
    {
        if (!_config.Enabled || !source)
            return 1.0f;

        if (source->GetTypeId() == TYPEID_PLAYER)
            return 1.0f;

        Creature* creature = source->ToCreature();
        if (!creature || !IsTimewalkingActive(creature->GetMap()) || IsCreatureExcluded(creature))
            return 1.0f;

        TimewalkingCreatureData* data = GetCreatureData(creature);
        if (!data || !data->Processed)
            return 1.0f;

        return data->DamageMultiplier;
    }

    float TimewalkingMgr::GetCreatureDamageMultiplier(Unit* attacker, Unit* target) const
    {
        if (!target || (target->GetTypeId() != TYPEID_PLAYER && !IsOwnedNpcBotUnit(target)))
            return 1.0f;

        return GetCreatureOutputMultiplier(attacker);
    }

    void TimewalkingMgr::ModifyPeriodicDamage(Unit* target, Unit* attacker, uint32& damage, SpellInfo const* spellInfo)
    {
        if (!damage || !IsPeriodicDamageScaleSpell(spellInfo))
            return;

        float multiplier = GetCreatureDamageMultiplier(attacker, target);
        if (multiplier != 1.0f)
            damage = uint32(std::round(float(damage) * multiplier));
    }

    void TimewalkingMgr::ModifyMeleeDamage(Unit* target, Unit* attacker, uint32& damage)
    {
        float multiplier = GetCreatureDamageMultiplier(attacker, target);
        if (multiplier != 1.0f)
            damage = uint32(std::round(float(damage) * multiplier));
    }

    void TimewalkingMgr::ModifySpellDamageTaken(Unit* target, Unit* attacker, int32& damage, SpellInfo const* /*spellInfo*/)
    {
        if (damage <= 0)
            return;

        float multiplier = GetCreatureDamageMultiplier(attacker, target);
        if (multiplier != 1.0f)
            damage = int32(std::round(float(damage) * multiplier));
    }

    void TimewalkingMgr::ModifyHealReceived(Unit* /*target*/, Unit* healer, uint32& heal, SpellInfo const* spellInfo)
    {
        if (!heal || !IsHealScaleSpell(spellInfo))
            return;

        float multiplier = GetCreatureOutputMultiplier(healer);
        if (multiplier != 1.0f)
            heal = uint32(std::round(float(heal) * multiplier));
    }

    Player* TimewalkingMgr::GetPlayerRewardSource(Unit* killer) const
    {
        if (!killer)
            return nullptr;

        if (killer->GetTypeId() == TYPEID_PLAYER)
            return killer->ToPlayer();

        if (Unit* owner = killer->GetCharmerOrOwner())
        {
            if (owner->GetTypeId() == TYPEID_PLAYER)
                return owner->ToPlayer();
        }

        if (Unit* creator = killer->GetCreator())
        {
            if (creator->GetTypeId() == TYPEID_PLAYER)
                return creator->ToPlayer();
        }

        return nullptr;
    }

    void TimewalkingMgr::OnUnitDeath(Unit* unit, Unit* killer)
    {
        if (!_config.RewardEnabled || !unit || unit->GetTypeId() == TYPEID_PLAYER)
            return;

        Creature* creature = unit->ToCreature();
        if (!creature || !IsTimewalkingActive(creature->GetMap()) || IsCreatureExcluded(creature))
            return;

        RewardBoss(creature, killer);
    }

    void TimewalkingMgr::RewardBoss(Creature* creature, Unit* killer)
    {
        if (!creature || !IsRewardBoss(creature))
            return;

        TimewalkingCreatureData* creatureData = GetCreatureData(creature);
        if (!creatureData || creatureData->Rewarded)
            return;

        TimewalkingMapData* mapData = GetMapData(creature->GetMap());
        if (!mapData || !mapData->Active)
            return;

        std::vector<Player*> recipients;
        Player* rewardSource = GetPlayerRewardSource(killer);
        Group* rewardGroup = rewardSource ? rewardSource->GetGroup() : nullptr;
        if (!rewardGroup)
            rewardGroup = creature->GetLootRecipientGroup();

        if (rewardGroup)
        {
            for (GroupReference* ref = rewardGroup->GetFirstMember(); ref; ref = ref->next())
            {
                Player* member = ref->GetSource();
                if (member && member->GetSession() && member->GetMap() == creature->GetMap() && IsEligibleLevel(member->GetLevel()))
                    recipients.push_back(member);
            }
        }
        else
        {
            Player* recipient = rewardSource ? rewardSource : creature->GetLootRecipient();
            if (recipient && recipient->GetSession() && recipient->GetMap() == creature->GetMap() && IsEligibleLevel(recipient->GetLevel()))
                recipients.push_back(recipient);
        }

        if (recipients.empty())
            return;

        creatureData->Rewarded = true;

        for (Player* player : recipients)
        {
            for (RewardConfig const& reward : _rewards)
            {
                if (reward.MapId && reward.MapId != creature->GetMapId())
                    continue;

                if (reward.CreatureEntry && reward.CreatureEntry != creature->GetEntry())
                    continue;

                if (reward.PlayerLevel != player->GetLevel())
                    continue;

                float chance = ClampChance(reward.Chance * _config.RewardChanceMultiplier);
                if (chance < 100.0f && frand(0.0f, 100.0f) > chance)
                    continue;

                uint32 minCount = std::max<uint32>(1, reward.MinCount);
                uint32 maxCount = std::max<uint32>(minCount, reward.MaxCount);
                uint32 count = minCount == maxCount ? minCount : urand(minCount, maxCount);

                if (player->AddItem(reward.ItemEntry, count))
                {
                    std::ostringstream oss;
                    oss << "Timewalking reward: item " << reward.ItemEntry << " x" << count << ".";
                    Send(player, oss.str());
                }
                else
                {
                    std::ostringstream oss;
                    oss << "Your bags are full. Timewalking reward item " << reward.ItemEntry << " x" << count << " could not be added.";
                    Send(player, oss.str());
                }
            }
        }
    }
}
