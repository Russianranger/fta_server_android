/*
 * Bonus loot rolls for Elder Charms of Good Fortune.
 *
 * When an eligible raid boss dies, each nearby raid member with the configured
 * charm item receives one short-lived bonus-roll opportunity. Using the charm
 * consumes it, rolls against the configured success chance, and awards either
 * a usable item from that boss' creature loot table, a boss-specific bonus
 * candidate, or consolation gold.
 */

#include "AllItemScript.h"
#include "AreaDefines.h"
#include "Config.h"
#include "Creature.h"
#include "DatabaseEnv.h"
#include "GameTime.h"
#include "Group.h"
#include "Item.h"
#include "ItemTemplate.h"
#include "LootMgr.h"
#include "Mail.h"
#include "Map.h"
#include "ObjectMgr.h"
#include "Player.h"
#include "PlayerScript.h"
#include "Random.h"
#include "ScriptMgr.h"
#include "StringFormat.h"
#include "UnitScript.h"
#include "WorldScript.h"
#include "WorldSession.h"

#include <algorithm>
#include <sstream>
#include <string>
#include <unordered_map>
#include <vector>

namespace BonusLootRolls
{
    constexpr uint32 DEFAULT_ELDER_CHARM_ITEM_ID = 643641;
    constexpr uint32 NPC_ARCHIMONDE = 17968;
    constexpr uint32 NPC_THE_LURKER_BELOW = 21217;
    constexpr uint32 NPC_KALECGOS = 24850;
    constexpr uint32 NPC_SATHROVARR = 24892;
    constexpr uint32 NPC_BRUTALLUS = 24882;
    constexpr uint32 NPC_KILJAEDEN = 25315;
    constexpr uint32 NPC_ILLIDAN_STORMRAGE = 22917;
    constexpr uint32 NPC_GATHIOS_THE_SHATTERER = 22949;
    constexpr uint32 NPC_HIGH_NETHERMANCER_ZEREVOR = 22950;
    constexpr uint32 NPC_LADY_MALANDE = 22951;
    constexpr uint32 NPC_VERAS_DARKSHADOW = 22952;
    constexpr uint32 NPC_ILLIDARI_COUNCIL = 23426;
    constexpr uint32 NPC_BARON_GEDDON = 12056;
    constexpr uint32 NPC_GARR = 12057;
    constexpr uint32 ITEM_BINDINGS_LEFT = 18563;
    constexpr uint32 ITEM_BINDINGS_RIGHT = 18564;
    constexpr uint32 ITEM_TALISMAN_BINDING_SHARD = 17782;

    struct BonusLootConfig
    {
        bool Enable = true;
        bool PromptOnKill = true;
        bool RaidBossOnly = true;
        bool RequireRaidGroup = true;
        bool Debug = false;
        uint32 CharmItemId = DEFAULT_ELDER_CHARM_ITEM_ID;
        float SuccessChancePct = 15.0f;
        uint32 EligibilitySeconds = 60;
        uint32 MaxLootAttempts = 12;
        uint32 FallbackGoldMinCopper = 100000;
        uint32 FallbackGoldMaxCopper = 250000;
        uint32 MinItemQuality = ITEM_QUALITY_RARE;
        bool MoltenCoreLegendaryBonusItems = true;
        float LegendaryCandidateWeight = 0.05f;
        uint32 MailSenderEntry = 34337;
    };

    struct BonusOpportunity
    {
        ObjectGuid BossGuid;
        uint32 BossEntry = 0;
        uint32 LootId = 0;
        uint16 LootMode = LOOT_MODE_DEFAULT;
        uint32 MapId = 0;
        uint32 InstanceId = 0;
        uint32 ExpiresAt = 0;
        std::string BossName;
    };

    struct BonusItem
    {
        uint32 ItemId = 0;
        uint32 Count = 1;
        int32 RandomPropertyId = 0;
    };

    BonusLootConfig Config;
    std::unordered_map<ObjectGuid::LowType, BonusOpportunity> Opportunities;

    void LoadConfig(bool /*reload*/)
    {
        Config.Enable = sConfigMgr->GetOption<bool>("BonusLoot.Enable", true);
        Config.PromptOnKill = sConfigMgr->GetOption<bool>("BonusLoot.PromptOnKill", true);
        Config.RaidBossOnly = sConfigMgr->GetOption<bool>("BonusLoot.RaidBossOnly", true);
        Config.RequireRaidGroup = sConfigMgr->GetOption<bool>("BonusLoot.RequireRaidGroup", true);
        Config.Debug = sConfigMgr->GetOption<bool>("BonusLoot.Debug", false);
        Config.CharmItemId = sConfigMgr->GetOption<uint32>("BonusLoot.ElderCharmItemId", DEFAULT_ELDER_CHARM_ITEM_ID);
        Config.SuccessChancePct = std::clamp(sConfigMgr->GetOption<float>("BonusLoot.SuccessChancePct", 15.0f), 0.0f, 100.0f);
        Config.EligibilitySeconds = std::clamp(sConfigMgr->GetOption<uint32>("BonusLoot.EligibilitySeconds", 60), 1u, 600u);
        Config.MaxLootAttempts = std::clamp(sConfigMgr->GetOption<uint32>("BonusLoot.MaxLootAttempts", 12), 1u, 50u);
        Config.FallbackGoldMinCopper = sConfigMgr->GetOption<uint32>("BonusLoot.FallbackGoldMinCopper", 100000);
        Config.FallbackGoldMaxCopper = sConfigMgr->GetOption<uint32>("BonusLoot.FallbackGoldMaxCopper", 250000);
        Config.MinItemQuality = std::clamp(sConfigMgr->GetOption<uint32>("BonusLoot.MinItemQuality", ITEM_QUALITY_RARE), 0u, 7u);
        Config.MoltenCoreLegendaryBonusItems = sConfigMgr->GetOption<bool>("BonusLoot.MoltenCoreLegendaryBonusItems", true);
        Config.LegendaryCandidateWeight = std::clamp(sConfigMgr->GetOption<float>("BonusLoot.LegendaryCandidateWeight", 0.05f), 0.0f, 1.0f);
        Config.MailSenderEntry = sConfigMgr->GetOption<uint32>("BonusLoot.MailSenderEntry", 34337);

        if (Config.FallbackGoldMinCopper > Config.FallbackGoldMaxCopper)
            std::swap(Config.FallbackGoldMinCopper, Config.FallbackGoldMaxCopper);
    }

    ObjectGuid::LowType GetPlayerKey(Player const* player)
    {
        return player->GetGUID().GetCounter();
    }

    uint32 GetNow()
    {
        return uint32(GameTime::GetGameTime().count());
    }

    void Notify(Player* player, std::string const& message)
    {
        if (player && player->GetSession())
            player->GetSession()->SendAreaTriggerMessage("{}", message);
    }

    void Debug(Player* player, std::string const& message)
    {
        if (Config.Debug)
            Notify(player, "[BonusLoot] " + message);
    }

    bool HasCharm(Player const* player)
    {
        return Config.CharmItemId && player->HasItemCount(Config.CharmItemId, 1, false);
    }

    uint32 GetCreatureLootId(Creature const* killed)
    {
        CreatureTemplate const* creatureTemplate = killed ? killed->GetCreatureTemplate() : nullptr;
        return creatureTemplate ? creatureTemplate->lootid : 0;
    }

    bool HasCreatureLootTemplate(Creature const* killed)
    {
        uint32 lootId = GetCreatureLootId(killed);
        return lootId && LootTemplates_Creature.HaveLootFor(lootId);
    }

    bool IsArchimondeInHyjal(Creature const* killed)
    {
        return killed && killed->GetEntry() == NPC_ARCHIMONDE && killed->GetMapId() == MAP_THE_BATTLE_FOR_MOUNT_HYJAL;
    }

    bool IsLurkerBelowInSerpentshrine(Creature const* killed)
    {
        return killed && killed->GetEntry() == NPC_THE_LURKER_BELOW && killed->GetMapId() == MAP_COILFANG_SERPENTSHRINE_CAVERN;
    }

    bool IsKalecgosEncounterEntry(uint32 entry)
    {
        return entry == NPC_KALECGOS || entry == NPC_SATHROVARR;
    }

    bool IsKalecgosEncounterInSunwell(Creature const* killed)
    {
        return killed && killed->GetMapId() == MAP_THE_SUNWELL && IsKalecgosEncounterEntry(killed->GetEntry());
    }

    bool IsBrutallusInSunwell(Creature const* killed)
    {
        return killed && killed->GetEntry() == NPC_BRUTALLUS && killed->GetMapId() == MAP_THE_SUNWELL;
    }

    bool IsKiljaedenInSunwell(Creature const* killed)
    {
        return killed && killed->GetEntry() == NPC_KILJAEDEN && killed->GetMapId() == MAP_THE_SUNWELL;
    }

    bool IsIllidanInBlackTemple(Creature const* killed)
    {
        return killed && killed->GetEntry() == NPC_ILLIDAN_STORMRAGE && killed->GetMapId() == MAP_BLACK_TEMPLE;
    }

    bool IsIllidariCouncilEntry(uint32 entry)
    {
        switch (entry)
        {
            case NPC_GATHIOS_THE_SHATTERER:
            case NPC_HIGH_NETHERMANCER_ZEREVOR:
            case NPC_LADY_MALANDE:
            case NPC_VERAS_DARKSHADOW:
            case NPC_ILLIDARI_COUNCIL:
                return true;
            default:
                return false;
        }
    }

    bool IsIllidariCouncilInBlackTemple(Creature const* killed)
    {
        return killed && killed->GetMapId() == MAP_BLACK_TEMPLE && IsIllidariCouncilEntry(killed->GetEntry());
    }

    bool IsExplicitBonusLootBoss(Creature const* killed)
    {
        return IsArchimondeInHyjal(killed) || IsLurkerBelowInSerpentshrine(killed) ||
            IsKalecgosEncounterInSunwell(killed) || IsBrutallusInSunwell(killed) ||
            IsKiljaedenInSunwell(killed) ||
            IsIllidanInBlackTemple(killed) || IsIllidariCouncilInBlackTemple(killed);
    }

    Creature* ResolveBonusLootSource(Creature* killed)
    {
        if (IsKalecgosEncounterInSunwell(killed))
        {
            if (killed->GetEntry() == NPC_SATHROVARR)
                return killed;

            if (Creature* sathrovarr = killed->FindNearestCreature(NPC_SATHROVARR, 200.0f))
                return sathrovarr;

            if (Creature* sathrovarr = killed->FindNearestCreature(NPC_SATHROVARR, 200.0f, false))
                return sathrovarr;

            return killed;
        }

        if (!IsIllidariCouncilInBlackTemple(killed))
            return killed;

        if (killed->GetEntry() == NPC_HIGH_NETHERMANCER_ZEREVOR)
            return killed;

        if (Creature* zerevor = killed->FindNearestCreature(NPC_HIGH_NETHERMANCER_ZEREVOR, 200.0f))
            return zerevor;

        if (Creature* zerevor = killed->FindNearestCreature(NPC_HIGH_NETHERMANCER_ZEREVOR, 200.0f, false))
            return zerevor;

        return killed;
    }

    std::string GetOpportunityBossName(Creature const* killed, Creature const* opportunitySource)
    {
        if (IsKalecgosEncounterInSunwell(killed))
            return "Kalecgos";

        if (IsIllidariCouncilInBlackTemple(killed))
            return "The Illidari Council";

        return opportunitySource ? opportunitySource->GetName() : "";
    }

    bool IsEligibleBoss(Creature const* killed)
    {
        if (!killed || !Config.Enable)
            return false;

        if (!HasCreatureLootTemplate(killed))
            return false;

        if (!Config.RaidBossOnly)
            return killed->isWorldBoss() || killed->IsDungeonBoss();

        Map const* map = killed->GetMap();
        return killed->isWorldBoss() || (map && map->IsRaid() && killed->IsDungeonBoss());
    }

    bool IsExpired(BonusOpportunity const& opportunity)
    {
        return opportunity.ExpiresAt <= GetNow();
    }

    Creature* GetBossSource(Player* player, BonusOpportunity const& opportunity)
    {
        if (!player || player->GetMapId() != opportunity.MapId || player->GetInstanceId() != opportunity.InstanceId)
            return nullptr;

        return player->GetMap()->GetCreature(opportunity.BossGuid);
    }

    bool HasStat(ItemTemplate const* proto, ItemModType statType)
    {
        return proto && proto->HasStat(statType);
    }

    bool HasAnyCasterStat(ItemTemplate const* proto)
    {
        return HasStat(proto, ITEM_MOD_INTELLECT) ||
            HasStat(proto, ITEM_MOD_SPIRIT) ||
            HasStat(proto, ITEM_MOD_MANA_REGENERATION) ||
            HasStat(proto, ITEM_MOD_SPELL_POWER) ||
            HasStat(proto, ITEM_MOD_SPELL_HEALING_DONE) ||
            HasStat(proto, ITEM_MOD_SPELL_DAMAGE_DONE) ||
            HasStat(proto, ITEM_MOD_HIT_SPELL_RATING) ||
            HasStat(proto, ITEM_MOD_CRIT_SPELL_RATING) ||
            HasStat(proto, ITEM_MOD_HASTE_SPELL_RATING);
    }

    bool HasAnyPhysicalStat(ItemTemplate const* proto)
    {
        return HasStat(proto, ITEM_MOD_STRENGTH) ||
            HasStat(proto, ITEM_MOD_AGILITY) ||
            HasStat(proto, ITEM_MOD_ATTACK_POWER) ||
            HasStat(proto, ITEM_MOD_RANGED_ATTACK_POWER) ||
            HasStat(proto, ITEM_MOD_HIT_RATING) ||
            HasStat(proto, ITEM_MOD_HIT_MELEE_RATING) ||
            HasStat(proto, ITEM_MOD_HIT_RANGED_RATING) ||
            HasStat(proto, ITEM_MOD_CRIT_RATING) ||
            HasStat(proto, ITEM_MOD_CRIT_MELEE_RATING) ||
            HasStat(proto, ITEM_MOD_CRIT_RANGED_RATING) ||
            HasStat(proto, ITEM_MOD_HASTE_RATING) ||
            HasStat(proto, ITEM_MOD_HASTE_MELEE_RATING) ||
            HasStat(proto, ITEM_MOD_HASTE_RANGED_RATING) ||
            HasStat(proto, ITEM_MOD_EXPERTISE_RATING) ||
            HasStat(proto, ITEM_MOD_ARMOR_PENETRATION_RATING);
    }

    bool HasAnyTankStat(ItemTemplate const* proto)
    {
        return HasStat(proto, ITEM_MOD_DEFENSE_SKILL_RATING) ||
            HasStat(proto, ITEM_MOD_DODGE_RATING) ||
            HasStat(proto, ITEM_MOD_PARRY_RATING) ||
            HasStat(proto, ITEM_MOD_BLOCK_RATING) ||
            HasStat(proto, ITEM_MOD_BLOCK_VALUE);
    }

    bool IsWeapon(ItemTemplate const* proto)
    {
        return proto && proto->Class == ITEM_CLASS_WEAPON;
    }

    bool IsShield(ItemTemplate const* proto)
    {
        return proto && proto->Class == ITEM_CLASS_ARMOR && proto->SubClass == ITEM_SUBCLASS_ARMOR_SHIELD;
    }

    uint32 GetPreferredArmorSubclass(Player const* player)
    {
        if (!player)
            return 0;

        switch (player->getClass())
        {
            case CLASS_WARRIOR:
            case CLASS_PALADIN:
                return player->GetLevel() >= 40 ? ITEM_SUBCLASS_ARMOR_PLATE : ITEM_SUBCLASS_ARMOR_MAIL;
            case CLASS_DEATH_KNIGHT:
                return ITEM_SUBCLASS_ARMOR_PLATE;
            case CLASS_HUNTER:
            case CLASS_SHAMAN:
                return player->GetLevel() >= 40 ? ITEM_SUBCLASS_ARMOR_MAIL : ITEM_SUBCLASS_ARMOR_LEATHER;
            case CLASS_ROGUE:
            case CLASS_DRUID:
                return ITEM_SUBCLASS_ARMOR_LEATHER;
            case CLASS_PRIEST:
            case CLASS_MAGE:
            case CLASS_WARLOCK:
                return ITEM_SUBCLASS_ARMOR_CLOTH;
            default:
                return 0;
        }
    }

    bool IsClassArmorPiece(ItemTemplate const* proto)
    {
        return proto &&
            proto->Class == ITEM_CLASS_ARMOR &&
            proto->InventoryType != INVTYPE_CLOAK &&
            proto->SubClass >= ITEM_SUBCLASS_ARMOR_CLOTH &&
            proto->SubClass <= ITEM_SUBCLASS_ARMOR_PLATE;
    }

    bool IsArmorSubclassMatch(Player const* player, ItemTemplate const* proto)
    {
        if (!IsClassArmorPiece(proto))
            return true;

        uint32 const preferredSubclass = GetPreferredArmorSubclass(player);
        return preferredSubclass && proto->SubClass == preferredSubclass;
    }

    bool IsCasterWeapon(ItemTemplate const* proto)
    {
        if (!IsWeapon(proto))
            return false;

        return HasAnyCasterStat(proto) || proto->SubClass == ITEM_SUBCLASS_WEAPON_WAND || proto->InventoryType == INVTYPE_HOLDABLE;
    }

    bool IsPhysicalWeapon(ItemTemplate const* proto)
    {
        return IsWeapon(proto) && proto->SubClass != ITEM_SUBCLASS_WEAPON_WAND && !IsCasterWeapon(proto);
    }

    bool IsHunterRangedWeapon(ItemTemplate const* proto)
    {
        if (!IsWeapon(proto))
            return false;

        switch (proto->SubClass)
        {
            case ITEM_SUBCLASS_WEAPON_BOW:
            case ITEM_SUBCLASS_WEAPON_GUN:
            case ITEM_SUBCLASS_WEAPON_CROSSBOW:
                return true;
            default:
                return false;
        }
    }

    bool IsThrownWeapon(ItemTemplate const* proto)
    {
        return IsWeapon(proto) && proto->SubClass == ITEM_SUBCLASS_WEAPON_THROWN;
    }

    bool HasRequiredItemSkill(Player* player, ItemTemplate const* proto)
    {
        if (!player || !proto)
            return false;

        uint32 skill = proto->GetSkill();
        return !skill || player->GetSkillValue(skill) != 0;
    }

    bool HasClassMatch(Player const* player, ItemTemplate const* proto)
    {
        return player && proto && (proto->AllowableClass & player->getClassMask()) != 0;
    }

    bool IsTierTokenBonusItem(Player* player, ItemTemplate const* proto)
    {
        if (!player || !proto)
            return false;

        if (proto->Class != ITEM_CLASS_MISC || proto->SubClass != 0)
            return false;

        if (proto->Quality < std::max<uint32>(Config.MinItemQuality, ITEM_QUALITY_EPIC))
            return false;

        if (!HasClassMatch(player, proto))
            return false;

        return player->CanUseItem(proto) == EQUIP_ERR_OK;
    }

    bool IsClassRoleWeaponMatch(Player* player, ItemTemplate const* proto)
    {
        if (!player || !IsWeapon(proto))
            return true;

        if (IsHunterRangedWeapon(proto))
            return player->getClass() == CLASS_HUNTER;

        if (IsThrownWeapon(proto))
            return player->getClass() == CLASS_ROGUE || player->getClass() == CLASS_WARRIOR;

        if (proto->SubClass == ITEM_SUBCLASS_WEAPON_WAND || IsCasterWeapon(proto))
            return player->HasCasterSpec() || player->HasHealSpec();

        if (IsPhysicalWeapon(proto))
            return player->HasTankSpec() || player->HasMeleeSpec() || player->getClass() == CLASS_HUNTER;

        return true;
    }

    bool IsUsableBonusItem(Player* player, ItemTemplate const* proto)
    {
        if (!player || !proto)
            return false;

        if (proto->Quality < Config.MinItemQuality)
            return false;

        if (IsTierTokenBonusItem(player, proto))
            return true;

        if (proto->Class != ITEM_CLASS_ARMOR && proto->Class != ITEM_CLASS_WEAPON)
            return false;

        if (proto->InventoryType == INVTYPE_NON_EQUIP || proto->InventoryType == INVTYPE_BAG || proto->InventoryType == INVTYPE_TABARD)
            return false;

        if (!IsArmorSubclassMatch(player, proto))
            return false;

        if (!HasRequiredItemSkill(player, proto))
            return false;

        if (!IsClassRoleWeaponMatch(player, proto))
            return false;

        return player->CanUseItem(proto) == EQUIP_ERR_OK;
    }

    bool IsSpecMatch(Player* player, ItemTemplate const* proto)
    {
        if (!player || !proto)
            return false;

        if (IsTierTokenBonusItem(player, proto))
            return true;

        bool casterStats = HasAnyCasterStat(proto) || IsCasterWeapon(proto);
        bool physicalStats = HasAnyPhysicalStat(proto) || IsPhysicalWeapon(proto);
        bool tankStats = HasAnyTankStat(proto) || IsShield(proto);

        if (player->HasTankSpec())
            return tankStats || (player->getClass() == CLASS_DRUID && physicalStats);

        if (player->HasHealSpec())
            return casterStats && !physicalStats;

        if (player->getClass() == CLASS_HUNTER || player->HasMeleeSpec())
            return physicalStats && !casterStats;

        if (player->HasCasterSpec())
            return casterStats && !physicalStats;

        return true;
    }

    void AddCandidateIfMissing(std::vector<BonusItem>& candidates, uint32 itemId)
    {
        if (!sObjectMgr->GetItemTemplate(itemId))
            return;

        auto itr = std::find_if(candidates.begin(), candidates.end(), [itemId](BonusItem const& bonusItem)
        {
            return bonusItem.ItemId == itemId;
        });

        if (itr != candidates.end())
            return;

        BonusItem bonusItem;
        bonusItem.ItemId = itemId;
        candidates.push_back(bonusItem);
    }

    std::vector<BonusItem> BuildBossSpecificCandidates(BonusOpportunity const& opportunity)
    {
        std::vector<BonusItem> candidates;

        if (!Config.MoltenCoreLegendaryBonusItems)
            return candidates;

        switch (opportunity.BossEntry)
        {
            case NPC_BARON_GEDDON:
                AddCandidateIfMissing(candidates, ITEM_BINDINGS_LEFT);
                AddCandidateIfMissing(candidates, ITEM_TALISMAN_BINDING_SHARD);
                break;
            case NPC_GARR:
                AddCandidateIfMissing(candidates, ITEM_BINDINGS_RIGHT);
                break;
            default:
                break;
        }

        return candidates;
    }

    bool IsExplicitBossSpecificBonusItem(uint32 itemId)
    {
        return itemId == ITEM_BINDINGS_LEFT ||
            itemId == ITEM_BINDINGS_RIGHT ||
            itemId == ITEM_TALISMAN_BINDING_SHARD;
    }

    bool IsLegendaryBonusItem(BonusItem const& bonusItem)
    {
        if (IsExplicitBossSpecificBonusItem(bonusItem.ItemId))
            return true;

        ItemTemplate const* proto = sObjectMgr->GetItemTemplate(bonusItem.ItemId);
        return proto && proto->Quality == ITEM_QUALITY_LEGENDARY;
    }

    double GetCandidateWeight(BonusItem const& bonusItem)
    {
        return IsLegendaryBonusItem(bonusItem) ? Config.LegendaryCandidateWeight : 1.0;
    }

    BonusItem const* SelectWeightedBonusItem(std::vector<BonusItem> const& candidates)
    {
        if (candidates.empty())
            return nullptr;

        std::vector<double> weights;
        weights.reserve(candidates.size());

        double totalWeight = 0.0;
        for (BonusItem const& candidate : candidates)
        {
            double weight = GetCandidateWeight(candidate);
            weights.push_back(weight);
            totalWeight += weight;
        }

        if (totalWeight <= 0.0)
            return nullptr;

        return &candidates[urandweighted(candidates.size(), weights.data())];
    }

    bool IsAllowedBossSpecificCandidate(Player* player, BonusItem const& bonusItem)
    {
        if (IsExplicitBossSpecificBonusItem(bonusItem.ItemId))
            return sObjectMgr->GetItemTemplate(bonusItem.ItemId) != nullptr;

        ItemTemplate const* proto = sObjectMgr->GetItemTemplate(bonusItem.ItemId);
        return IsUsableBonusItem(player, proto) && IsSpecMatch(player, proto);
    }

    void AppendCandidatesIfMissing(std::vector<BonusItem>& candidates, std::vector<BonusItem> const& additions, Player* player)
    {
        for (BonusItem const& bonusItem : additions)
        {
            if (!IsAllowedBossSpecificCandidate(player, bonusItem))
                continue;

            AddCandidateIfMissing(candidates, bonusItem.ItemId);
        }
    }

    std::vector<BonusItem> BuildCandidates(Player* player, BonusOpportunity const& opportunity)
    {
        std::vector<BonusItem> candidates;
        std::vector<BonusItem> specCandidates;
        std::vector<BonusItem> bossSpecificCandidates = BuildBossSpecificCandidates(opportunity);
        Creature* source = GetBossSource(player, opportunity);
        ObjectGuid sourceGuid = source ? source->GetGUID() : ObjectGuid::Empty;

        for (uint32 attempt = 0; attempt < Config.MaxLootAttempts; ++attempt)
        {
            Loot loot;
            loot.FillLoot(opportunity.LootId, LootTemplates_Creature, player, true, true, opportunity.LootMode, source);

            for (LootItem const& lootItem : loot.items)
            {
                if (!lootItem.AllowedForPlayer(player, sourceGuid))
                    continue;

                ItemTemplate const* proto = sObjectMgr->GetItemTemplate(lootItem.itemid);
                if (!IsUsableBonusItem(player, proto))
                    continue;

                BonusItem bonusItem;
                bonusItem.ItemId = lootItem.itemid;
                bonusItem.Count = std::max<uint32>(lootItem.count, 1);
                bonusItem.RandomPropertyId = lootItem.randomPropertyId;

                candidates.push_back(bonusItem);

                if (IsSpecMatch(player, proto))
                    specCandidates.push_back(bonusItem);
            }

            if (!specCandidates.empty())
            {
                AppendCandidatesIfMissing(specCandidates, bossSpecificCandidates, player);
                return specCandidates;
            }
        }

        AppendCandidatesIfMissing(candidates, bossSpecificCandidates, player);
        return candidates;
    }

    std::string GetQualityColorHex(uint32 quality)
    {
        uint32 const qualityIndex = std::min<uint32>(quality, MAX_ITEM_QUALITY - 1);
        std::ostringstream color;
        color << std::hex << ItemQualityColors[qualityIndex] << std::dec;
        return color.str();
    }

    std::string BuildClientItemLink(Player const* player, ItemTemplate const* proto, int32 randomPropertyId)
    {
        if (!proto)
            return "|cffffffff[Unknown Item]|r";

        return Acore::StringFormat(
            "|c{}|Hitem:{}:0:0:0:0:0:{}:0:{}|h[{}]|h|r",
            GetQualityColorHex(proto->Quality),
            proto->ItemId,
            randomPropertyId,
            player ? player->GetLevel() : 80,
            proto->Name1
        );
    }

    std::string FormatMoney(uint32 copper)
    {
        uint32 const gold = copper / GOLD;
        copper %= GOLD;
        uint32 const silver = copper / SILVER;
        copper %= SILVER;

        std::string text;
        if (gold)
            text += std::to_string(gold) + "g";
        if (silver)
            text += (text.empty() ? "" : " ") + std::to_string(silver) + "s";
        if (copper || text.empty())
            text += (text.empty() ? "" : " ") + std::to_string(copper) + "c";

        return text;
    }

    bool MailBonusItem(Player* player, BonusItem const& bonusItem, BonusOpportunity const& opportunity)
    {
        Item* item = Item::CreateItem(bonusItem.ItemId, bonusItem.Count, player, false, bonusItem.RandomPropertyId);
        if (!item)
            return false;

        item->SetOwnerGUID(player->GetGUID());

        CharacterDatabaseTransaction trans = CharacterDatabase.BeginTransaction();
        item->SaveToDB(trans);

        MailDraft draft("Bonus Loot Roll", "Your bonus-roll reward is enclosed.");
        draft.AddItem(item);
        draft.SendMailTo(trans, MailReceiver(player, player->GetGUID().GetCounter()), MailSender(MAIL_CREATURE, Config.MailSenderEntry));
        CharacterDatabase.CommitTransaction(trans);

        ItemTemplate const* proto = sObjectMgr->GetItemTemplate(bonusItem.ItemId);
        Notify(player, "Bonus roll mailed: " + BuildClientItemLink(player, proto, bonusItem.RandomPropertyId) + " from " + opportunity.BossName + ".");
        return true;
    }

    bool GrantBonusItem(Player* player, BonusItem const& bonusItem, BonusOpportunity const& opportunity)
    {
        ItemPosCountVec dest;
        InventoryResult result = player->CanStoreNewItem(NULL_BAG, NULL_SLOT, dest, bonusItem.ItemId, bonusItem.Count);
        ItemTemplate const* proto = sObjectMgr->GetItemTemplate(bonusItem.ItemId);

        if (result == EQUIP_ERR_OK)
        {
            Item* item = player->StoreNewItem(dest, bonusItem.ItemId, true, bonusItem.RandomPropertyId);
            if (!item)
                return false;

            player->SendNewItem(item, bonusItem.Count, true, false);
            Notify(player, "Bonus roll won: " + BuildClientItemLink(player, proto, bonusItem.RandomPropertyId) + " from " + opportunity.BossName + ".");
            return true;
        }

        return MailBonusItem(player, bonusItem, opportunity);
    }

    void GiveFallbackGold(Player* player, BonusOpportunity const* opportunity = nullptr)
    {
        uint32 gold = Config.FallbackGoldMinCopper;
        if (Config.FallbackGoldMaxCopper > Config.FallbackGoldMinCopper)
            gold = urand(Config.FallbackGoldMinCopper, Config.FallbackGoldMaxCopper);

        if (gold)
            player->ModifyMoney(gold);

        std::string message = "Bonus roll gold: " + FormatMoney(gold);
        if (opportunity)
            message += " from " + opportunity->BossName;
        message += ".";
        Notify(player, message);
    }

    bool RollBonusLoot(Player* player, Item* usedItem)
    {
        if (!player || !Config.Enable)
            return false;

        if (player->InBattleground())
        {
            Opportunities.erase(GetPlayerKey(player));

            if (usedItem)
                player->SendEquipError(EQUIP_ERR_CANT_DO_RIGHT_NOW, usedItem, nullptr);

            return false;
        }

        auto itr = Opportunities.find(GetPlayerKey(player));
        if (itr == Opportunities.end())
        {
            if (usedItem)
                player->SendEquipError(EQUIP_ERR_CANT_DO_RIGHT_NOW, usedItem, nullptr);

            Notify(player, "Bonus roll: you do not have an active boss loot opportunity.");
            return false;
        }

        BonusOpportunity opportunity = itr->second;
        if (IsExpired(opportunity))
        {
            Opportunities.erase(itr);

            if (usedItem)
                player->SendEquipError(EQUIP_ERR_CANT_DO_RIGHT_NOW, usedItem, nullptr);

            Notify(player, "Bonus roll: that boss loot opportunity has expired.");
            return false;
        }

        if (!HasCharm(player))
        {
            if (usedItem)
                player->SendEquipError(EQUIP_ERR_ITEM_NOT_FOUND, usedItem, nullptr);

            Notify(player, "Bonus roll: you need an Elder Charm of Good Fortune.");
            return false;
        }

        player->DestroyItemCount(Config.CharmItemId, 1, true);
        Opportunities.erase(GetPlayerKey(player));

        if (!roll_chance_f(Config.SuccessChancePct))
        {
            GiveFallbackGold(player, &opportunity);
            return true;
        }

        std::vector<BonusItem> candidates = BuildCandidates(player, opportunity);
        if (candidates.empty())
        {
            Debug(player, "No usable boss loot candidates were found for loot id " + std::to_string(opportunity.LootId) + ".");
            GiveFallbackGold(player, &opportunity);
            return true;
        }

        BonusItem const* bonusItem = SelectWeightedBonusItem(candidates);
        if (!bonusItem)
        {
            Debug(player, "No bonus loot candidates had selectable weight.");
            GiveFallbackGold(player, &opportunity);
            return true;
        }

        if (!GrantBonusItem(player, *bonusItem, opportunity))
            GiveFallbackGold(player, &opportunity);

        return true;
    }

    void NotifyOpportunity(Player* player, BonusOpportunity const& opportunity)
    {
        if (!Config.PromptOnKill || !player || !HasCharm(player))
            return;

        Notify(player, "Bonus roll available for " + opportunity.BossName + ". Use an Elder Charm within " + std::to_string(Config.EligibilitySeconds) + " seconds.");
    }

    bool HasActiveOpportunityForBoss(Player const* player, Creature const* killed)
    {
        if (!player || !killed)
            return false;

        auto itr = Opportunities.find(GetPlayerKey(player));
        return itr != Opportunities.end() && !IsExpired(itr->second) && itr->second.BossGuid == killed->GetGUID();
    }

    void AddOpportunity(Player* player, Creature* killed, bool allowOutOfLootRange = false, Creature* lootSource = nullptr)
    {
        Creature* opportunitySource = lootSource ? lootSource : killed;
        if (!player || player->InBattleground() || !killed || !opportunitySource || !HasCharm(player) || !player->IsInMap(killed) || !player->IsInMap(opportunitySource))
            return;

        if (!allowOutOfLootRange && !player->IsAtLootRewardDistance(killed))
            return;

        if (HasActiveOpportunityForBoss(player, opportunitySource))
            return;

        uint32 lootId = GetCreatureLootId(opportunitySource);
        if (!lootId)
            return;

        BonusOpportunity opportunity;
        opportunity.BossGuid = opportunitySource->GetGUID();
        opportunity.BossEntry = opportunitySource->GetEntry();
        opportunity.LootId = lootId;
        opportunity.LootMode = opportunitySource->GetLootMode();
        opportunity.MapId = opportunitySource->GetMapId();
        opportunity.InstanceId = opportunitySource->GetInstanceId();
        opportunity.ExpiresAt = GetNow() + Config.EligibilitySeconds;
        opportunity.BossName = GetOpportunityBossName(killed, opportunitySource);

        Opportunities[GetPlayerKey(player)] = opportunity;
        NotifyOpportunity(player, opportunity);
    }

    void AddOpportunitiesForBossDeath(Player* killer, Creature* killed, bool allowOutOfLootRange = false)
    {
        Creature* lootSource = ResolveBonusLootSource(killed);

        if (allowOutOfLootRange)
        {
            if (!Config.Enable || !IsExplicitBonusLootBoss(killed) || !HasCreatureLootTemplate(lootSource))
                return;
        }
        else if (!killer || !IsEligibleBoss(lootSource))
            return;

        Player* lootRecipient = killed->GetLootRecipient();
        Group* group = killed->GetLootRecipientGroup();
        if (!group && lootSource && lootSource != killed)
            group = lootSource->GetLootRecipientGroup();
        if (!group && killer)
            group = killer->GetGroup();
        if (!group && lootRecipient)
            group = lootRecipient->GetGroup();
        if (!group && lootSource && lootSource != killed)
            if (Player* sourceLootRecipient = lootSource->GetLootRecipient())
                group = sourceLootRecipient->GetGroup();

        if (Config.RequireRaidGroup && (!group || !group->isRaidGroup()))
            return;

        if (!group)
        {
            AddOpportunity(killer ? killer : lootRecipient, killed, allowOutOfLootRange, lootSource);
            return;
        }

        for (GroupReference* ref = group->GetFirstMember(); ref != nullptr; ref = ref->next())
            if (Player* member = ref->GetSource())
                AddOpportunity(member, killed, allowOutOfLootRange, lootSource);
    }

    void AddExplicitBossDeathOpportunities(Player* killer, Creature* killed)
    {
        AddOpportunitiesForBossDeath(killer, killed, true);
    }

    class BonusLootWorldScript : public WorldScript
    {
    public:
        BonusLootWorldScript() : WorldScript("BonusLootWorldScript") { }

        void OnAfterConfigLoad(bool reload) override
        {
            LoadConfig(reload);
        }
    };

    class BonusLootPlayerScript : public PlayerScript
    {
    public:
        BonusLootPlayerScript() : PlayerScript("BonusLootPlayerScript") { }

        void OnPlayerCreatureKill(Player* killer, Creature* killed) override
        {
            AddOpportunitiesForBossDeath(killer, killed);
        }

        void OnPlayerLogout(Player* player) override
        {
            if (player)
                Opportunities.erase(GetPlayerKey(player));
        }
    };

    class BonusLootCharmScript : public AllItemScript
    {
    public:
        BonusLootCharmScript() : AllItemScript("BonusLootCharmScript") { }

        bool CanItemUse(Player* player, Item* item, SpellCastTargets const& /*targets*/) override
        {
            if (!Config.Enable || !player || !item || item->GetEntry() != Config.CharmItemId)
                return false;

            RollBonusLoot(player, item);
            return true;
        }
    };

    class BonusLootUnitScript : public UnitScript
    {
    public:
        BonusLootUnitScript() : UnitScript("BonusLootUnitScript") { }

        void OnUnitDeath(Unit* unit, Unit* killer) override
        {
            Creature* killed = unit ? unit->ToCreature() : nullptr;
            if (!IsExplicitBonusLootBoss(killed))
                return;

            Player* killerPlayer = killer ? killer->GetCharmerOrOwnerPlayerOrPlayerItself() : nullptr;
            AddOpportunitiesForBossDeath(killerPlayer, killed, true);
        }
    };
}

void AddSC_bonus_loot_rolls()
{
    BonusLootRolls::LoadConfig(false);
    new BonusLootRolls::BonusLootWorldScript();
    new BonusLootRolls::BonusLootPlayerScript();
    new BonusLootRolls::BonusLootCharmScript();
    new BonusLootRolls::BonusLootUnitScript();
}
