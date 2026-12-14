/*
 * AzerothCore module: mod-craftspeed
 *
 * Crafting cast-time behavior is native to this module. Gathering cast-time
 * behavior is based on mod-dynamic-gathering-speed by silviu20092:
 * https://github.com/silviu20092/mod-dynamic-gathering-speed
 * Imported from commit db2f734ea3569318d8b9f9ef64a0af68809b8f21.
 */

#include "Config.h"
#include "DBCStructure.h"
#include "Log.h"
#include "ScriptMgr.h"
#include "SpellInfo.h"
#include "SpellMgr.h"

#include <array>
#include <cmath>
#include <cstddef>
#include <limits>
#include <map>

namespace
{
    constexpr bool DEFAULT_CRAFTING_ENABLE = true;
    constexpr float DEFAULT_CRAFTING_MULTIPLIER = 0.25f;
    constexpr float MIN_CRAFTING_MULTIPLIER = 0.01f;
    constexpr bool DEFAULT_GATHERING_ENABLE = true;
    constexpr bool DEFAULT_GATHERING_DEBUG = false;
    constexpr float DEFAULT_GATHERING_RATE = 1.0f;

    struct GatheringSpellDefinition
    {
        uint32 SpellId;
        char const* ConfigKey;
        char const* DisplayName;
    };

    constexpr std::array<GatheringSpellDefinition, 18>
        GATHERING_SPELLS =
    {{
        {
            2575,
            "DynamicGatheringSpeed.Mining.Apprentice.Rate",
            "Mining (Apprentice)"
        },
        {
            2576,
            "DynamicGatheringSpeed.Mining.Journeyman.Rate",
            "Mining (Journeyman)"
        },
        {
            3564,
            "DynamicGatheringSpeed.Mining.Expert.Rate",
            "Mining (Expert)"
        },
        {
            10248,
            "DynamicGatheringSpeed.Mining.Artisan.Rate",
            "Mining (Artisan)"
        },
        {
            29354,
            "DynamicGatheringSpeed.Mining.Master.Rate",
            "Mining (Master)"
        },
        {
            50310,
            "DynamicGatheringSpeed.Mining.GrandMaster.Rate",
            "Mining (Grand Master)"
        },
        {
            2366,
            "DynamicGatheringSpeed.Herbalism.Apprentice.Rate",
            "Herbalism (Apprentice)"
        },
        {
            2368,
            "DynamicGatheringSpeed.Herbalism.Journeyman.Rate",
            "Herbalism (Journeyman)"
        },
        {
            3570,
            "DynamicGatheringSpeed.Herbalism.Expert.Rate",
            "Herbalism (Expert)"
        },
        {
            11993,
            "DynamicGatheringSpeed.Herbalism.Artisan.Rate",
            "Herbalism (Artisan)"
        },
        {
            28695,
            "DynamicGatheringSpeed.Herbalism.Master.Rate",
            "Herbalism (Master)"
        },
        {
            50300,
            "DynamicGatheringSpeed.Herbalism.GrandMaster.Rate",
            "Herbalism (Grand Master)"
        },
        {
            8613,
            "DynamicGatheringSpeed.Skinning.Apprentice.Rate",
            "Skinning (Apprentice)"
        },
        {
            8617,
            "DynamicGatheringSpeed.Skinning.Journeyman.Rate",
            "Skinning (Journeyman)"
        },
        {
            8618,
            "DynamicGatheringSpeed.Skinning.Expert.Rate",
            "Skinning (Expert)"
        },
        {
            10768,
            "DynamicGatheringSpeed.Skinning.Artisan.Rate",
            "Skinning (Artisan)"
        },
        {
            32678,
            "DynamicGatheringSpeed.Skinning.Master.Rate",
            "Skinning (Master)"
        },
        {
            50305,
            "DynamicGatheringSpeed.Skinning.GrandMaster.Rate",
            "Skinning (Grand Master)"
        }
    }};

    enum class CastTimeFeature : uint8
    {
        Crafting,
        Gathering
    };

    struct CastTimeOverride
    {
        CastTimeFeature Feature;
        int32 OriginalEntryCastTime;
        uint32 OriginalCalculatedCastTime;
        SpellCastTimesEntry CustomEntry;
        std::size_t GatheringDefinitionIndex;
    };

    bool IsCraftingSpell(SpellInfo const* spellInfo)
    {
        if (!spellInfo || spellInfo->Reagent[0] <= 0)
            return false;

        for (uint8 index = 0; index < MAX_SPELL_EFFECTS; ++index)
        {
            switch (spellInfo->Effects[index].Effect)
            {
                case SPELL_EFFECT_TRADE_SKILL:
                case SPELL_EFFECT_CREATE_ITEM:
                case SPELL_EFFECT_CREATE_ITEM_2:
                case SPELL_EFFECT_ENCHANT_ITEM:
                case SPELL_EFFECT_ENCHANT_ITEM_TEMPORARY:
                    return true;
                default:
                    break;
            }
        }

        return false;
    }

    class CraftSpeedManager
    {
    public:
        CraftSpeedManager()
        {
            _gatheringRates.fill(DEFAULT_GATHERING_RATE);
        }

        void LoadConfig(bool reload)
        {
            _craftingEnabled = sConfigMgr->GetOption<bool>(
                "CraftingCastTime.Enable", DEFAULT_CRAFTING_ENABLE);
            _craftingMultiplier = ReadCraftingMultiplier();
            _gatheringEnabled = sConfigMgr->GetOption<bool>(
                "DynamicGatheringSpeed.Enable",
                DEFAULT_GATHERING_ENABLE);
            _gatheringDebug = sConfigMgr->GetOption<bool>(
                "DynamicGatheringSpeed.DebugLog",
                DEFAULT_GATHERING_DEBUG);

            for (std::size_t index = 0;
                 index < GATHERING_SPELLS.size(); ++index)
            {
                _gatheringRates[index] = ReadGatheringRate(
                    GATHERING_SPELLS[index]);
            }

            if (reload)
                RebuildCastTimes();

            LOG_INFO(
                "module",
                "mod-craftspeed: crafting {} (multiplier {:.3f}); "
                "gathering {}.",
                _craftingEnabled ? "enabled" : "disabled",
                _craftingMultiplier,
                _gatheringEnabled ? "enabled" : "disabled");
        }

        void RegisterSpell(SpellInfo* spellInfo)
        {
            if (!spellInfo || !spellInfo->CastTimeEntry)
                return;

            int32 const originalEntryCastTime =
                spellInfo->CastTimeEntry->CastTime;
            if (originalEntryCastTime <= 0)
                return;

            std::size_t const gatheringIndex =
                FindGatheringDefinition(spellInfo->Id);
            CastTimeFeature feature;

            if (gatheringIndex < GATHERING_SPELLS.size())
                feature = CastTimeFeature::Gathering;
            else if (IsCraftingSpell(spellInfo))
                feature = CastTimeFeature::Crafting;
            else
                return;

            uint32 const calculatedCastTime =
                feature == CastTimeFeature::Crafting
                    ? spellInfo->CalcCastTime()
                    : static_cast<uint32>(originalEntryCastTime);
            if (calculatedCastTime == 0)
                return;

            CastTimeOverride castTimeOverride
            {
                feature,
                originalEntryCastTime,
                calculatedCastTime,
                *spellInfo->CastTimeEntry,
                gatheringIndex
            };

            auto const [iterator, inserted] = _castTimeOverrides.emplace(
                spellInfo->Id, castTimeOverride);
            (void)inserted;
            ApplyCastTime(iterator->second, spellInfo);
        }

        void LogStartupSummary() const
        {
            std::size_t craftingCount = 0;
            std::size_t gatheringCount = 0;

            for (auto const& [spellId, castTimeOverride] :
                 _castTimeOverrides)
            {
                (void)spellId;

                if (castTimeOverride.Feature ==
                    CastTimeFeature::Crafting)
                    ++craftingCount;
                else
                    ++gatheringCount;
            }

            LOG_INFO(
                "module",
                "mod-craftspeed: tracking {} crafting/enchanting and {} "
                "gathering spell cast times.",
                craftingCount, gatheringCount);
        }

    private:
        float ReadCraftingMultiplier() const
        {
            float const configuredMultiplier =
                sConfigMgr->GetOption<float>(
                    "CraftingCastTime.Multiplier",
                    DEFAULT_CRAFTING_MULTIPLIER);

            if (std::isfinite(configuredMultiplier) &&
                configuredMultiplier > 0.0f)
                return configuredMultiplier;

            LOG_WARN(
                "module",
                "mod-craftspeed: CraftingCastTime.Multiplier value {} is "
                "invalid; using minimum {:.2f}.",
                configuredMultiplier, MIN_CRAFTING_MULTIPLIER);
            return MIN_CRAFTING_MULTIPLIER;
        }

        float ReadGatheringRate(
            GatheringSpellDefinition const& definition) const
        {
            float const configuredRate = sConfigMgr->GetOption<float>(
                definition.ConfigKey, DEFAULT_GATHERING_RATE);

            if (std::isfinite(configuredRate) &&
                configuredRate >= 0.0f)
                return configuredRate;

            LOG_WARN(
                "module",
                "mod-craftspeed: {} value {} is invalid; using {:.1f}.",
                definition.ConfigKey, configuredRate,
                DEFAULT_GATHERING_RATE);
            return DEFAULT_GATHERING_RATE;
        }

        std::size_t FindGatheringDefinition(uint32 spellId) const
        {
            for (std::size_t index = 0;
                 index < GATHERING_SPELLS.size(); ++index)
            {
                if (GATHERING_SPELLS[index].SpellId == spellId)
                    return index;
            }

            return GATHERING_SPELLS.size();
        }

        static int32 ClampCastTime(double castTime)
        {
            if (castTime <= 0.0)
                return 0;

            constexpr double MAX_CAST_TIME =
                static_cast<double>(std::numeric_limits<int32>::max());
            if (castTime >= MAX_CAST_TIME)
                return std::numeric_limits<int32>::max();

            return static_cast<int32>(castTime);
        }

        int32 CalculateCastTime(
            CastTimeOverride const& castTimeOverride) const
        {
            if (castTimeOverride.Feature == CastTimeFeature::Crafting)
            {
                if (!_craftingEnabled)
                    return castTimeOverride.OriginalEntryCastTime;

                double const castTime =
                    static_cast<double>(
                        castTimeOverride.OriginalCalculatedCastTime) *
                    static_cast<double>(_craftingMultiplier);
                return ClampCastTime(castTime);
            }

            if (!_gatheringEnabled)
                return castTimeOverride.OriginalEntryCastTime;

            float const rate = _gatheringRates[
                castTimeOverride.GatheringDefinitionIndex];
            if (rate == 0.0f)
                return 0;

            double const castTime =
                static_cast<double>(
                    castTimeOverride.OriginalEntryCastTime) /
                static_cast<double>(rate);
            return ClampCastTime(castTime);
        }

        void ApplyCastTime(
            CastTimeOverride& castTimeOverride,
            SpellInfo* spellInfo)
        {
            int32 const newCastTime =
                CalculateCastTime(castTimeOverride);
            castTimeOverride.CustomEntry.CastTime = newCastTime;
            spellInfo->CastTimeEntry = &castTimeOverride.CustomEntry;

            if (castTimeOverride.Feature ==
                    CastTimeFeature::Gathering &&
                _gatheringDebug)
                LogGatheringCastTime(castTimeOverride, newCastTime);
        }

        void RebuildCastTimes()
        {
            for (auto& [spellId, castTimeOverride] :
                 _castTimeOverrides)
            {
                SpellInfo* spellInfo = const_cast<SpellInfo*>(
                    sSpellMgr->GetSpellInfo(spellId));
                if (!spellInfo)
                    continue;

                ApplyCastTime(castTimeOverride, spellInfo);
            }
        }

        void LogGatheringCastTime(
            CastTimeOverride const& castTimeOverride,
            int32 newCastTime) const
        {
            GatheringSpellDefinition const& definition =
                GATHERING_SPELLS[
                    castTimeOverride.GatheringDefinitionIndex];
            int32 const originalCastTime =
                castTimeOverride.OriginalEntryCastTime;
            char const* change;

            if (newCastTime == 0)
                change = "instant";
            else if (newCastTime == originalCastTime)
                change = "unchanged";
            else if (newCastTime < originalCastTime)
                change = "faster";
            else
                change = "slower";

            float const effectiveRate = _gatheringEnabled
                ? _gatheringRates[
                    castTimeOverride.GatheringDefinitionIndex]
                : DEFAULT_GATHERING_RATE;

            LOG_INFO(
                "module",
                "mod-craftspeed: {} cast time {} ms -> {} ms "
                "({}, rate {:.3f}).",
                definition.DisplayName, originalCastTime, newCastTime,
                change, effectiveRate);
        }

        bool _craftingEnabled = DEFAULT_CRAFTING_ENABLE;
        float _craftingMultiplier = DEFAULT_CRAFTING_MULTIPLIER;
        bool _gatheringEnabled = DEFAULT_GATHERING_ENABLE;
        bool _gatheringDebug = DEFAULT_GATHERING_DEBUG;
        std::array<float, GATHERING_SPELLS.size()> _gatheringRates;
        std::map<uint32, CastTimeOverride> _castTimeOverrides;
    };

    CraftSpeedManager& GetCraftSpeedManager()
    {
        static CraftSpeedManager manager;
        return manager;
    }

    class CraftSpeedWorldScript : public WorldScript
    {
    public:
        CraftSpeedWorldScript()
            : WorldScript(
                "CraftSpeedWorldScript",
                {
                    WORLDHOOK_ON_AFTER_CONFIG_LOAD,
                    WORLDHOOK_ON_STARTUP
                })
        {
        }

        void OnAfterConfigLoad(bool reload) override
        {
            GetCraftSpeedManager().LoadConfig(reload);
        }

        void OnStartup() override
        {
            GetCraftSpeedManager().LogStartupSummary();
        }
    };

    class CraftSpeedGlobalScript : public GlobalScript
    {
    public:
        CraftSpeedGlobalScript()
            : GlobalScript(
                "CraftSpeedGlobalScript",
                {
                    GLOBALHOOK_ON_LOAD_SPELL_CUSTOM_ATTR
                })
        {
        }

        void OnLoadSpellCustomAttr(SpellInfo* spellInfo) override
        {
            GetCraftSpeedManager().RegisterSpell(spellInfo);
        }
    };
}

void AddCraftSpeedScripts()
{
    new CraftSpeedWorldScript();
    new CraftSpeedGlobalScript();
}
