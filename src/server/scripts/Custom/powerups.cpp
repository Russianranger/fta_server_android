#include "PowerUps.h"
#include "CellImpl.h"
#include "Chat.h"
#include "CommandScript.h"
#include "DBCStores.h"
#include "GameObject.h"
#include "GameObjectAI.h"
#include "GameObjectScript.h"
#include "GridNotifiersImpl.h"
#include "Log.h"
#include "Map.h"
#include "ObjectAccessor.h"
#include "ObjectMgr.h"
#include "Player.h"
#include "RBAC.h"
#include "SpellAuras.h"
#include "SpellAuraEffects.h"
#include "SpellMgr.h"
#include "SpellScript.h"
#include "SpellScriptLoader.h"
#include "TaskScheduler.h"
#include "TemporarySummon.h"
#include "WorldScript.h"

#include <algorithm>
#include <cmath>
#include <list>

using namespace Acore::ChatCommands;

namespace
{
    enum SpellIds : uint32
    {
        SPELL_LIFE_SURGE = 975108
    };

    std::array<PowerUps::Definition, PowerUps::LIBRARY_SIZE> const DEFINITIONS =
    {{
        { PowerUps::Type::GuardianShield, "guardian", 975000, 975000, 975100, 975200,
            PowerUps::Category::Defense, PowerUps::Theme::Physical, PowerUps::StackingPolicy::Refresh, 2.0f },
        { PowerUps::Type::Bulwark, "bulwark", 975001, 975001, 975101, 975201,
            PowerUps::Category::Defense, PowerUps::Theme::Physical, PowerUps::StackingPolicy::Refresh, 2.0f },
        { PowerUps::Type::HolyShield, "holy-shield", 975002, 975002, 975102, 975202,
            PowerUps::Category::Defense, PowerUps::Theme::Holy, PowerUps::StackingPolicy::Ignore, 2.0f },
        { PowerUps::Type::Renew, "renew", 975003, 975003, 975103, 975203,
            PowerUps::Category::Healing, PowerUps::Theme::Holy, PowerUps::StackingPolicy::Refresh, 2.0f },
        { PowerUps::Type::BerserkerBlade, "blade", 975004, 975004, 975104, 975204,
            PowerUps::Category::Offense, PowerUps::Theme::Fire, PowerUps::StackingPolicy::Refresh, 2.0f },
        { PowerUps::Type::StormOrb, "storm", 975005, 975005, 975105, 975205,
            PowerUps::Category::Offense, PowerUps::Theme::Storm, PowerUps::StackingPolicy::Refresh, 2.0f },
        { PowerUps::Type::LifeOrb, "life", 975006, 975006, 975106, 975206,
            PowerUps::Category::Healing, PowerUps::Theme::Nature, PowerUps::StackingPolicy::Ignore, 2.0f },
        { PowerUps::Type::Windrunner, "wind", 975007, 975007, 975107, 975207,
            PowerUps::Category::Speed, PowerUps::Theme::Wind, PowerUps::StackingPolicy::Refresh, 2.0f }
    }};
    constexpr uint32 ARM_DELAY_MS = 600;
    constexpr uint32 SCAN_INTERVAL_MS = 100;
    constexpr float CLEAR_RANGE = 200.0f;

    PowerUps::Definition const* DefinitionForEntry(uint32 entry)
    {
        for (PowerUps::Definition const& definition : DEFINITIONS)
            if (definition.GameObjectEntry == entry)
                return &definition;
        return nullptr;
    }

    bool ValidOptions(PowerUps::SpawnOptions const& options)
    {
        return options.Mode == PowerUps::CollectionMode::SinglePlayer && options.PhaseMask != 0
            && options.LifetimeMs <= PowerUps::MAX_LIFETIME_MS && options.RespawnMs <= PowerUps::MAX_RESPAWN_MS
            && options.AuraDurationMs <= PowerUps::MAX_LIFETIME_MS && std::isfinite(options.TriggerRadius)
            && options.TriggerRadius >= 0.0f && options.TriggerRadius <= 10.0f
            && std::isfinite(options.HeightTolerance) && options.HeightTolerance > 0.0f
            && options.HeightTolerance <= 3.0f && options.MinLevel > 0 && options.MaxLevel >= options.MinLevel
            && options.Team >= -1 && options.Team <= 1;
    }
}

struct go_powerup_pickup : GameObjectAI
{
    explicit go_powerup_pickup(GameObject* go) : GameObjectAI(go), definition(DefinitionForEntry(go->GetEntry()))
    {
        // Database-placed objects persist until collected; scripted spawns configure their own lifetime.
        options.LifetimeMs = 0;
    }

    PowerUps::Definition const* definition;
    PowerUps::SpawnOptions options;
    PowerUps::ClaimState state;
    ObjectGuid ownerGuid;
    TaskScheduler scheduler;
    bool scanReady = false;

    void Configure(PowerUps::SpawnOptions const& selected, ObjectGuid owner)
    {
        options = selected;
        ownerGuid = owner;
        Reset();
    }

    void Reset() override
    {
        scheduler.CancelAll();
        state.Set(PowerUps::State::Waiting);
        scanReady = false;
        if (!definition)
            return;
        scheduler.Schedule(Milliseconds(ARM_DELAY_MS), [this](TaskContext)
        {
            state.Set(PowerUps::State::Available);
            scanReady = true;
        });
        scheduler.Schedule(Milliseconds(SCAN_INTERVAL_MS), [this](TaskContext context)
        {
            scanReady = true;
            context.Repeat();
        });
        if (options.LifetimeMs)
            scheduler.Schedule(Milliseconds(options.LifetimeMs), [this](TaskContext)
            {
                state.Set(PowerUps::State::Expired);
                me->Delete();
            });
        if (ownerGuid)
            scheduler.Schedule(500ms, [this](TaskContext context)
            {
                WorldObject* owner = ObjectAccessor::GetWorldObject(*me, ownerGuid);
                if (!owner || (owner->IsUnit() && !owner->ToUnit()->IsAlive()))
                {
                    state.Set(PowerUps::State::Expired);
                    me->Delete();
                    return;
                }
                context.Repeat();
            });
    }

    void UpdateAI(uint32 diff) override { scheduler.Update(diff); }
    bool GossipHello(Player* /*player*/, bool /*reportUse*/) override { return true; }
    bool CanBeSeen(Player const* /*seer*/) override
    {
        return state.Get() == PowerUps::State::Waiting || state.Available();
    }

    bool Eligible(Player const* player) const
    {
        if (!player || !definition || !state.Available() || !player->IsInWorld() || !player->IsAlive()
            || player->IsCharmed() || player->IsSpectator() || player->GetTransport() || player->IsFlying()
            || !me->InSamePhase(player) || (!options.AllowGameMasters && player->IsGameMaster())
            || (!options.AllowMounted && player->IsMounted()) || player->GetLevel() < options.MinLevel
            || player->GetLevel() > options.MaxLevel
            || (options.Team >= 0 && player->GetTeamId() != static_cast<uint8>(options.Team))
            || (options.ClassMask && !(options.ClassMask & player->GetClassMask()))
            || (options.QuestId && player->GetQuestStatus(options.QuestId) != QUEST_STATUS_INCOMPLETE))
            return false;
        if (!PowerUps::WithinTrigger(player->GetPositionX() - me->GetPositionX(),
            player->GetPositionY() - me->GetPositionY(), player->GetPositionZ() - me->GetPositionZ(),
            Radius(), options.HeightTolerance) || !me->IsWithinLOSInMap(player))
            return false;
        if (definition->Stacking == PowerUps::StackingPolicy::Ignore && player->HasAura(definition->BuffSpell))
            return false;
        if (definition->Id == PowerUps::Type::GuardianShield && player->HasAura(975101))
            return false;
        return true;
    }

    float Radius() const { return options.TriggerRadius > 0.0f ? options.TriggerRadius : definition->DefaultRadius; }

    bool SelectTrapTarget(Unit*& target, float /*templateRadius*/) override
    {
        target = nullptr;
        if (!scanReady || !definition || !state.Available())
            return true;
        scanReady = false;
        // Reuse the trap's local cell/player search with exact-center geometry and script eligibility.
        // A PlayerSearcher never visits pets, guardians, or NPCBot creatures.
        Player* selected = nullptr;
        auto check = [this](Player* player) { return Eligible(player); };
        Acore::PlayerSearcher<decltype(check)> searcher(me, selected, check);
        Cell::VisitObjects(me, searcher, Radius() + 1.0f);
        target = selected;
        return true;
    }

    void OnStateChanged(uint32 lootState, Unit* target) override
    {
        if (lootState != GO_ACTIVATED)
            return;
        if (!target || !Eligible(target->ToPlayer()) || !state.TryClaim())
        {
            me->SetLootState(GO_READY);
            return;
        }
        Player* player = target->ToPlayer();
        // This GO is updated on its map thread. Claim before casting or sending feedback.
        bool const lifeOrb = definition->Id == PowerUps::Type::LifeOrb;
        uint32 const buffSpell = lifeOrb && player->IsFullHealth() ? SPELL_LIFE_SURGE : definition->BuffSpell;
        bool applied = player->CastSpell(player, buffSpell, true) == SPELL_CAST_OK;
        if (!lifeOrb || buffSpell == SPELL_LIFE_SURGE)
        {
            Aura* aura = player->GetAura(buffSpell, player->GetGUID());
            applied = applied && aura;
            if (applied)
            {
                aura->SetStackAmount(1);
                if (options.AuraDurationMs)
                    aura->SetMaxDuration(static_cast<int32>(options.AuraDurationMs));
                aura->RefreshDuration();
                if (definition->Id == PowerUps::Type::Bulwark)
                    player->RemoveAurasDueToSpell(975100);
            }
        }
        if (!applied)
        {
            state.Set(PowerUps::State::Available);
            me->SetLootState(GO_READY);
            return;
        }
        player->CastSpell(player, definition->PickupSpell, true);
        me->SendObjectDeSpawnAnim(me->GetGUID());
        me->SetLootState(GO_READY); // Native GO_ACTIVATED must not cast/despawn this managed trap next tick.
        me->UpdateObjectVisibility();
        if (!options.RespawnMs)
        {
            scheduler.Schedule(1ms, [this](TaskContext) { state.Set(PowerUps::State::Expired); me->Delete(); });
            return;
        }
        state.Set(PowerUps::State::CoolingDown);
        scheduler.Schedule(Milliseconds(options.RespawnMs), [this](TaskContext)
        {
            if (state.Get() != PowerUps::State::CoolingDown)
                return;
            state.Set(PowerUps::State::Waiting);
            me->UpdateObjectVisibility();
            scheduler.Schedule(Milliseconds(ARM_DELAY_MS), [this](TaskContext)
            {
                state.Set(PowerUps::State::Available);
                scanReady = true;
            });
        });
    }
};

namespace PowerUps
{
    std::array<Definition, LIBRARY_SIZE> const& GetDefinitions() { return DEFINITIONS; }
    Definition const* GetDefinition(Type type)
    {
        for (Definition const& definition : DEFINITIONS)
            if (definition.Id == type)
                return &definition;
        return nullptr;
    }
    Definition const* GetDefinition(std::string_view name)
    {
        if (name == "shield")
            name = "guardian";
        if (name == "haste")
            name = "storm";
        if (name == "speed")
            name = "wind";
        for (Definition const& definition : DEFINITIONS)
            if (definition.Name == name)
                return &definition;
        return nullptr;
    }

    static ObjectGuid Spawn(Map& map, Position const& floor, Type type, SpawnOptions const& options, ObjectGuid owner)
    {
        Definition const* definition = GetDefinition(type);
        if (!definition || !floor.IsPositionValid() || !ValidOptions(options))
            return ObjectGuid::Empty;
        GameObjectTemplate const* info = sObjectMgr->GetGameObjectTemplate(definition->GameObjectEntry);
        if (!info || info->type != GAMEOBJECT_TYPE_TRAP || info->displayId != definition->DisplayId
            || sObjectMgr->GetScriptName(info->ScriptId) != "go_powerup_pickup")
            return ObjectGuid::Empty;
        GameObject* object = new GameObject();
        float half = floor.GetOrientation() * 0.5f;
        if (!object->Create(map.GenerateLowGuid<HighGuid::GameObject>(), definition->GameObjectEntry, &map,
            options.PhaseMask, floor.GetPositionX(), floor.GetPositionY(), floor.GetPositionZ(),
            floor.GetOrientation(), G3D::Quat(0.0f, 0.0f, std::sin(half), std::cos(half)), 0, GO_STATE_READY))
        {
            delete object;
            return ObjectGuid::Empty;
        }
        object->SetSpellId(1); // Native temporary-GO cleanup marker; not a spell cast or player owner.
        object->SetRespawnTime(0);
        static_cast<go_powerup_pickup*>(object->AI())->Configure(options, owner);
        object->setActive(true);
        if (!map.AddToMap(object))
        {
            delete object;
            return ObjectGuid::Empty;
        }
        return object->GetGUID();
    }

    ObjectGuid SpawnPowerUp(Map& map, Position const& floor, Type type, SpawnOptions const& options)
    {
        return Spawn(map, floor, type, options, ObjectGuid::Empty);
    }
    ObjectGuid SpawnPowerUp(WorldObject& owner, Position const& floor, Type type, SpawnOptions options)
    {
        if (!owner.IsInWorld() || (owner.IsUnit() && !owner.ToUnit()->IsAlive()))
            return ObjectGuid::Empty;
        options.PhaseMask = owner.GetPhaseMask();
        return Spawn(*owner.GetMap(), floor, type, options, owner.GetGUID());
    }
    bool DespawnPowerUp(Map& map, ObjectGuid guid)
    {
        GameObject* object = map.GetGameObject(guid);
        if (!object || !DefinitionForEntry(object->GetEntry())
            || sObjectMgr->GetScriptName(object->GetGOInfo()->ScriptId) != "go_powerup_pickup")
            return false;
        object->Delete();
        return true;
    }
    bool DespawnPowerUp(WorldObject& owner, ObjectGuid guid)
    {
        if (!owner.IsInWorld())
            return false;
        GameObject* object = owner.GetMap()->GetGameObject(guid);
        if (!object || !DefinitionForEntry(object->GetEntry())
            || sObjectMgr->GetScriptName(object->GetGOInfo()->ScriptId) != "go_powerup_pickup"
            || static_cast<go_powerup_pickup*>(object->AI())->ownerGuid != owner.GetGUID())
            return false;
        object->Delete();
        return true;
    }
    ObjectGuid Collection::Spawn(WorldObject& owner, Position const& floor, Type type, SpawnOptions options)
    {
        Prune(owner);
        ObjectGuid guid = SpawnPowerUp(owner, floor, type, options);
        if (guid)
            _guids.push_back(guid);
        return guid;
    }
    void Collection::Clear(WorldObject& owner)
    {
        for (ObjectGuid guid : _guids)
            DespawnPowerUp(owner, guid);
        _guids.clear();
    }
    void Collection::Prune(WorldObject const& owner)
    {
        _guids.erase(std::remove_if(_guids.begin(), _guids.end(), [&owner](ObjectGuid guid)
        {
            return !owner.IsInWorld() || !owner.GetMap()->GetGameObject(guid);
        }), _guids.end());
    }
}

class aura_powerup_holy_shield : public AuraScript
{
    PrepareAuraScript(aura_powerup_holy_shield);
    void CalculateAbsorb(AuraEffect const* /*effect*/, int32& amount, bool& canRecalculate)
    {
        canRecalculate = false;
        amount = static_cast<int32>(GetUnitOwner()->CountPctFromMaxHealth(std::clamp(amount, 1, 100)));
    }
    void Register() override
    {
        DoEffectCalcAmount += AuraEffectCalcAmountFn(aura_powerup_holy_shield::CalculateAbsorb,
            EFFECT_0, SPELL_AURA_SCHOOL_ABSORB);
    }
};

class powerup_commandscript : public CommandScript
{
public:
    powerup_commandscript() : CommandScript("powerup_commandscript") { }
    ChatCommandTable GetCommands() const override
    {
        static ChatCommandTable const sub =
        {
            { "spawn", HandleSpawn, rbac::RBAC_PERM_COMMAND_NPC_ADD_TEMP, Console::No },
            { "clear", HandleClear, rbac::RBAC_PERM_COMMAND_NPC_ADD_TEMP, Console::No },
            { "list", HandleList, rbac::RBAC_PERM_COMMAND_NPC_ADD_TEMP, Console::No },
            { "debug", HandleDebug, rbac::RBAC_PERM_COMMAND_NPC_ADD_TEMP, Console::No }
        };
        static ChatCommandTable const commands = { { "powerup", sub } };
        return commands;
    }
private:
    static bool HandleSpawn(ChatHandler* handler, std::string_view name, Optional<uint32> lifetimeSeconds,
        Optional<uint32> respawnSeconds, Optional<float> radius)
    {
        Player* player = handler->GetPlayer();
        PowerUps::Definition const* definition = PowerUps::GetDefinition(name);
        if (!player || !definition)
        {
            handler->SendSysMessage("Unknown power-up. Use .powerup list.");
            handler->SetSentErrorMessage(true);
            return false;
        }
        PowerUps::SpawnOptions options;
        uint32 lifetime = lifetimeSeconds.value_or(60);
        uint32 respawn = respawnSeconds.value_or(0);
        if (lifetime > 3600 || respawn > 3600)
            return false;
        options.LifetimeMs = lifetime * IN_MILLISECONDS;
        options.RespawnMs = respawn * IN_MILLISECONDS;
        options.TriggerRadius = radius.value_or(0.0f);
        if (!ValidOptions(options) || player->GetTransport() || player->IsFlying() || player->isSwimming())
        {
            handler->PSendSysMessage("Power-up placement rejected: options {}, flying {}, swimming {}, transport {}.",
                ValidOptions(options), player->IsFlying(), player->isSwimming(), player->GetTransport() != nullptr);
            handler->SetSentErrorMessage(true);
            return false;
        }
        Position floor = player->GetPosition();
        floor.m_positionX += 4.0f * std::cos(floor.GetOrientation());
        floor.m_positionY += 4.0f * std::sin(floor.GetOrientation());
        float height = player->GetMap()->GetHeight(player->GetPhaseMask(), floor.GetPositionX(),
            floor.GetPositionY(), floor.GetPositionZ() + Z_OFFSET_FIND_HEIGHT, true);
        if (!std::isfinite(height) || std::abs(height - player->GetPositionZ()) > 3.0f)
        {
            handler->PSendSysMessage("No safe floor found: player Z {}, floor Z {}, X {}, Y {}.",
                player->GetPositionZ(), height, floor.GetPositionX(), floor.GetPositionY());
            handler->SetSentErrorMessage(true);
            return false;
        }
        floor.m_positionZ = height;
        ObjectGuid guid = PowerUps::SpawnPowerUp(*player, floor, definition->Id, options);
        if (!guid)
        {
            handler->SendSysMessage("Power-up creation failed. Check the matched GO template and script data.");
            handler->SetSentErrorMessage(true);
            return false;
        }
        handler->PSendSysMessage("Power-up {} spawned 4 yd ahead: GO {}, buff {}, radius {} yd, lifetime {} s, "
            "respawn {} s. Turn GM mode off to collect. GUID {}.", definition->Name, definition->GameObjectEntry,
            definition->BuffSpell, options.TriggerRadius ? options.TriggerRadius : definition->DefaultRadius,
            lifetime, respawn, guid.ToString());
        return true;
    }
    static bool HandleClear(ChatHandler* handler)
    {
        Player* player = handler->GetPlayer();
        if (!player)
            return false;
        std::vector<uint32> entries;
        for (auto const& definition : DEFINITIONS)
            entries.push_back(definition.GameObjectEntry);
        std::list<GameObject*> objects;
        player->GetGameObjectListWithEntryInGrid(objects, entries, CLEAR_RANGE);
        uint32 cleared = 0;
        for (GameObject* object : objects)
            if (PowerUps::DespawnPowerUp(*player, object->GetGUID()))
                ++cleared;
        handler->PSendSysMessage("Removed {} of your power-ups within {} yards.", cleared, CLEAR_RANGE);
        return true;
    }
    static bool HandleList(ChatHandler* handler)
    {
        handler->SendSysMessage(".powerup spawn <name> [lifetimeSeconds=60] [respawnSeconds=0] [radiusYards=2]; "
            ".powerup clear; .powerup debug. Only living human players collect; GM mode must be off.");
        for (auto const& definition : DEFINITIONS)
            handler->PSendSysMessage("{}: GO {}, display {}, buff {}, pickup FX {}, radius {} yd.", definition.Name,
                definition.GameObjectEntry, definition.DisplayId, definition.BuffSpell, definition.PickupSpell,
                definition.DefaultRadius);
        return true;
    }
    static bool HandleDebug(ChatHandler* handler)
    {
        Player* player = handler->GetPlayer();
        if (!player)
            return false;
        std::vector<uint32> entries;
        for (auto const& definition : DEFINITIONS)
            entries.push_back(definition.GameObjectEntry);
        std::list<GameObject*> objects;
        player->GetGameObjectListWithEntryInGrid(objects, entries, 40.0f);
        for (GameObject* object : objects)
        {
            auto* ai = static_cast<go_powerup_pickup*>(object->AI());
            handler->PSendSysMessage("{}: GO {}, buff {}, radius {} yd, state {}, respawn {} ms, GUID {}.",
                ai->definition->Name, object->GetEntry(), ai->definition->BuffSpell, ai->Radius(),
                static_cast<uint32>(ai->state.Get()), ai->options.RespawnMs, object->GetGUID().ToString());
            TempSummon* ring = player->SummonCreature(972800, object->GetPosition(), TEMPSUMMON_TIMED_DESPAWN,
                10000, 0, nullptr, true);
            if (ring)
            {
                ring->SetDisplayId(972806, 1.0f);
                ring->SetObjectScale(ai->Radius() / 5.0f);
            }
        }
        return true;
    }
};

class powerup_worldscript : public WorldScript
{
public:
    powerup_worldscript() : WorldScript("powerup_worldscript", { WORLDHOOK_ON_STARTUP }) { }
    void OnStartup() override
    {
        SpellInfo const* lifeSurge = sSpellMgr->GetSpellInfo(SPELL_LIFE_SURGE);
        bool const lifeSurgeValid = lifeSurge && lifeSurge->Effects[EFFECT_0].Effect == SPELL_EFFECT_APPLY_AURA
            && lifeSurge->Effects[EFFECT_0].ApplyAuraName == SPELL_AURA_MOD_INCREASE_HEALTH_PERCENT
            && lifeSurge->Effects[EFFECT_0].CalcValue() == 30 && lifeSurge->GetDuration() == 12000
            && lifeSurge->StackAmount <= 1;
        if (!lifeSurgeValid)
            LOG_ERROR("scripts.powerups", "Life Surge {} requires 30% maximum health, 12 seconds and one stack",
                uint32(SPELL_LIFE_SURGE));
        uint32 valid = 0;
        for (auto const& definition : DEFINITIONS)
        {
            GameObjectTemplate const* info = sObjectMgr->GetGameObjectTemplate(definition.GameObjectEntry);
            if (info && info->type == GAMEOBJECT_TYPE_TRAP && info->displayId == definition.DisplayId
                && !info->trap.spellId && !info->trap.stealthed && !info->trap.invisible
                && sObjectMgr->GetScriptName(info->ScriptId) == "go_powerup_pickup"
                && sGameObjectDisplayInfoStore.LookupEntry(definition.DisplayId)
                && sSpellMgr->GetSpellInfo(definition.BuffSpell) && sSpellMgr->GetSpellInfo(definition.PickupSpell)
                && (definition.Id != PowerUps::Type::LifeOrb || lifeSurgeValid))
                ++valid;
            else
                LOG_ERROR("scripts.powerups", "Power-up {} has missing or mismatched client/server data",
                    definition.Name);
        }
        LOG_INFO("scripts.powerups", "Power-ups initialized: {}/8 native trap pickups", valid);
    }
};

void AddSC_powerups()
{
    RegisterGameObjectAI(go_powerup_pickup);
    RegisterSpellScript(aura_powerup_holy_shield);
    new powerup_commandscript();
    new powerup_worldscript();
}
