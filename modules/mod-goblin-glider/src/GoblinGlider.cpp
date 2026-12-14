#include "GlideCorrection.h"
#include "GlideEnvelope.h"
#include "GliderVariants.h"

#include "Chat.h"
#include "Config.h"
#include "Item.h"
#include "Log.h"
#include "Map.h"
#include "MoveSpline.h"
#include "Player.h"
#include "ScriptMgr.h"
#include "Spell.h"
#include "SpellAuraEffects.h"
#include "SpellAuras.h"
#include "SpellMgr.h"
#include "SpellScript.h"
#include "WorldPacket.h"
#include "WorldSession.h"

#include <algorithm>
#include <atomic>
#include <charconv>
#include <chrono>
#include <cmath>
#include <deque>
#include <memory>
#include <string>
#include <string_view>
#include <unordered_set>

namespace GoblinGlider
{
namespace
{
enum Spells : uint32
{
    SPELL_GOBLIN_GLIDER = 126389,
    SPELL_FORWARD_THRUST = 126408
};

enum Items : uint32
{
    ITEM_GOBLIN_GLIDER = 109076
};

constexpr char const* StateKey = "GoblinGlider.State";
constexpr std::string_view AddonPrefix = "WXLGLIDE\t";
constexpr std::size_t RetiredCounterLimit = 32;
// Build 12340's ordinary ground jump, independently read from Wow.exe at 0xAA33DC.
constexpr double GroundJumpInitialVelocity = -7.955547332763672;
constexpr uint64 GroundJumpHistoryMs = 2500;

struct Settings
{
    bool Enabled = true;
    bool RequireOutdoors = false;
    bool AllowDungeons = true;
    bool AllowBattlegrounds = true;
    bool AllowCombat = true;
    bool CheckLineOfSight = true;
    bool Debug = true;
    float Speed = 30.0f;
    float LaunchVerticalSpeed = 15.0f;
    float TerminalDescent = 7.0f;
    uint32 DurationMs = 180000;
    uint32 CooldownMs = 180000;
    uint32 AckTimeoutMs = 1500;
    uint32 LandingConfirmationMs = 200;
    std::unordered_set<uint32> AllowedMaps = { 0, 1, 530, 571 };
    std::unordered_set<uint32> DeniedAreas;
};

std::shared_ptr<Settings const> CurrentSettings = std::make_shared<Settings>();
std::atomic<bool> SpellDataReady = false;

std::shared_ptr<Settings const> GetSettings()
{
    return std::atomic_load(&CurrentSettings);
}

uint64 NowMs()
{
    return static_cast<uint64>(std::chrono::duration_cast<std::chrono::milliseconds>(
        std::chrono::steady_clock::now().time_since_epoch()).count());
}

bool ParseUInt(std::string_view value, uint32& result)
{
    if (value.empty())
        return false;
    auto const [end, error] = std::from_chars(value.data(), value.data() + value.size(), result);
    return error == std::errc{} && end == value.data() + value.size();
}

std::unordered_set<uint32> ParseIds(std::string_view text)
{
    std::unordered_set<uint32> result;
    while (!text.empty())
    {
        std::size_t const end = text.find(',');
        std::string_view field = text.substr(0, end);
        while (!field.empty() && field.front() == ' ')
            field.remove_prefix(1);
        while (!field.empty() && field.back() == ' ')
            field.remove_suffix(1);
        uint32 id = 0;
        if (ParseUInt(field, id))
            result.insert(id);
        else
            LOG_ERROR("module.goblin_glider", "Invalid map/area identifier '{}' in configuration", field);
        if (end == std::string_view::npos)
            break;
        text.remove_prefix(end + 1);
    }
    return result;
}

struct State : DataMap::Base
{
    bool ClientReady = false;
    bool Active = false;
    bool IssuingImpulse = false;
    bool ImpulseSent = false;
    bool NativeAckSeen = false;
    bool ClientAckSeen = false;
    bool ExternalTrajectory = false;
    bool FlightObserved = false;
    bool ContactPending = false;
    bool TeleportPending = false;
    bool NativeFlight = false;
    uint64 GroundContactSinceMs = 0;
    uint32 Token = 0;
    uint32 Counter = 0;
    uint32 ExternalImpulseCounter = 0;
    uint64 ExternalImpulseMs = 0;
    bool ExternalImpulseAckSeen = false;
    float ExternalImpulseVelocity = 0.0f;
    float ExternalImpulseStartZ = 0.0f;
    uint64 GroundJumpMs = 0;
    float GroundJumpStartZ = 0.0f;
    uint32 MapId = 0;
    uint32 PhaseMask = 0;
    uint64 StartedMs = 0;
    uint32 GrantedDurationMs = 0;
    uint32 GliderItem = ITEM_GOBLIN_GLIDER;
    float NativeInitialVelocity = 0.0f;
    Position CorrectionPosition;
    Position ContactPosition;
    Position TeleportSource;
    WorldLocation TeleportDestination;
    GlideCorrection Correction;
    GlideEnvelope Envelope;
    GlideLaunch Launch;
    std::shared_ptr<Settings const> Config;
    std::shared_ptr<Settings const> CooldownConfig;
    std::deque<uint32> RetiredCounters;
};

State* FindState(Player* player)
{
    return player ? player->CustomData.Get<State>(StateKey) : nullptr;
}

GliderVariant const* FindOwnedGlider(Player* player)
{
    for (auto const& variant : GliderVariants)
        if (player->HasItemCount(variant.Item, 1))
            return &variant;
    return nullptr;
}

void RemoveGliderVisuals(Player* player)
{
    if (player)
        for (auto const& variant : GliderVariants)
            player->RemoveAurasDueToSpell(variant.VisualSpell);
}

bool ApplyGliderVisual(Player* player, GliderVariant const& variant, uint32 duration)
{
    RemoveGliderVisuals(player);
    player->CastSpell(player, variant.VisualSpell, true);
    if (Aura* visual = player->GetAura(variant.VisualSpell))
    {
        visual->SetMaxDuration(static_cast<int32>(duration));
        visual->SetDuration(static_cast<int32>(duration));
        return true;
    }
    return false;
}

void SendClient(Player* player, std::string const& payload)
{
    if (!player || !player->GetSession())
        return;
    WorldPacket packet;
    ChatHandler::BuildChatPacket(packet, CHAT_MSG_WHISPER, LANG_ADDON, player, player,
        std::string(AddonPrefix) + payload);
    player->SendDirectMessage(&packet);
}

void Stop(Player* player, char const* reason, bool removeAura = true)
{
    State* state = FindState(player);
    if (state && state->Active)
    {
        state->Active = false;
        if (state->ImpulseSent)
        {
            state->RetiredCounters.push_back(state->Counter);
            if (state->RetiredCounters.size() > RetiredCounterLimit)
                state->RetiredCounters.pop_front();
        }
        SendClient(player, "STOP|" + std::to_string(state->Token));
        if (state->Config->Debug)
            LOG_INFO("module.goblin_glider", "{} stopped glide {}: {}; impulse={}, nativeAck={}, clientAck={}",
                player->GetGUID().ToString(), state->Token, reason, state->ImpulseSent,
                state->NativeAckSeen, state->ClientAckSeen);
        state->Config.reset();
    }
    if (removeAura && player && player->HasAura(SPELL_GOBLIN_GLIDER))
        player->RemoveAurasDueToSpell(SPELL_GOBLIN_GLIDER);
    RemoveGliderVisuals(player);
}

void StopForTransition(Player* player, char const* reason, bool clearCorrection = false)
{
    if (clearCorrection)
        if (State* state = FindState(player))
        {
            state->Correction.Clear();
            state->Launch.Reset();
            state->ExternalTrajectory = false;
            state->ContactPending = false;
            state->TeleportPending = false;
            state->ExternalImpulseMs = 0;
            state->GroundJumpMs = 0;
        }
    Stop(player, reason);
}

bool IsLocationAllowed(Player* player, Settings const& config, Position const& position)
{
    Map* map = player->FindMap();
    if (!map || map->IsBattleArena())
        return false;
    // World-map selection must not accidentally exclude every dungeon, raid and battleground.
    if (map->IsDungeon() ? !config.AllowDungeons : map->IsBattleground()
        ? !config.AllowBattlegrounds : !config.AllowedMaps.count(map->GetId()))
        return false;
    PositionFullTerrainStatus terrain;
    map->GetFullTerrainStatusForPosition(player->GetPhaseMask(), position.GetPositionX(),
        position.GetPositionY(), position.GetPositionZ(), player->GetCollisionHeight(), terrain);
    return !config.DeniedAreas.count(terrain.areaId) && (!config.RequireOutdoors || terrain.outdoors);
}

bool HasWaterContact(Player* player)
{
    return player && (player->IsInWater() || player->IsUnderWater()
        || player->HasUnitMovementFlag(MOVEMENTFLAG_SWIMMING)
        || (player->GetLiquidData().Status & MAP_LIQUID_STATUS_IN_CONTACT));
}

void ReportWaterRestriction(Player* player)
{
    ChatHandler(player->GetSession()).SendSysMessage(
        "You cannot deploy your Goblin Glider while in or walking on water.");
}

bool IsCompatible(Player* player, Settings const& config, bool allowMounted = false)
{
    return player->IsInWorld() && !player->IsDuringRemoveFromWorld() && player->IsAlive()
        && !player->IsBeingTeleported() && !player->GetSession()->PlayerLogout()
        && player->m_mover == player && player->IsClientControlled(player)
        && !player->IsCharmed() && (allowMounted || !player->IsMounted()) && !player->IsInFlight()
        && !player->GetVehicle() && !player->GetTransport()
        && !HasWaterContact(player) && !player->IsRooted()
        && !player->HasUnitState(UNIT_STATE_ROOT | UNIT_STATE_STUNNED | UNIT_STATE_FLEEING | UNIT_STATE_CONFUSED)
        && player->movespline->Finalized() && (config.AllowCombat || !player->IsInCombat());
}

bool IsNearGround(Player* player, Position const& position)
{
    float const ground = player->GetMap()->GetHeight(player->GetPhaseMask(), position.GetPositionX(),
        position.GetPositionY(), position.GetPositionZ() + 0.5f, true, 10.0f);
    return std::isfinite(ground) && ground > INVALID_HEIGHT
        && std::abs(position.GetPositionZ() - player->GetHoverHeight() - ground) <= 1.0f;
}

void ObserveGroundJump(Player* player, State& state, MovementInfo const& movement)
{
    // MSG_MOVE_JUMP may carry the ground sample before native falling fields are available.
    // Require actual terrain at both accepted and received positions, normal displacement and collision.
    if (!movement.pos.IsPositionValid() || movement.HasMovementFlag(MOVEMENTFLAG_FLYING
        | MOVEMENTFLAG_CAN_FLY | MOVEMENTFLAG_DISABLE_GRAVITY | MOVEMENTFLAG_HOVER
        | MOVEMENTFLAG_ONTRANSPORT | MOVEMENTFLAG_SWIMMING)
        || !IsNearGround(player, player->GetPosition()) || !IsNearGround(player, movement.pos)
        || player->GetExactDist(&movement.pos) > 2.0f + player->GetSpeed(MOVE_RUN)
            * (MovementSampleAllowance + double(std::min<uint32>(player->GetSession()->GetLatency(), 500)) / 1000.0)
        || !player->IsWithinLOS(movement.pos.GetPositionX(), movement.pos.GetPositionY(),
            movement.pos.GetPositionZ()))
        return;
    if (state.Active)
        state.Envelope.ObservePriorJump(movement.pos.GetPositionZ(), GroundJumpInitialVelocity);
    else
    {
        state.GroundJumpMs = NowMs();
        state.GroundJumpStartZ = movement.pos.GetPositionZ();
        // A core-accepted jump from real ground also proves the preceding airborne trip has ended.
        if (!state.Launch.Used || !state.ImpulseSent || state.NativeAckSeen)
        {
            state.Launch.Reset();
            state.ExternalTrajectory = false;
        }
    }
}

SpellCastResult CheckActivation(Player* player, Settings const& config, bool checkCooldown)
{
    if (!player || !config.Enabled || !SpellDataReady.load())
        return SPELL_FAILED_CANT_DO_THAT_RIGHT_NOW;
    State* state = FindState(player);
    if (!state || !state->ClientReady)
        return SPELL_FAILED_CANT_DO_THAT_RIGHT_NOW;
    if (HasWaterContact(player))
        return SPELL_FAILED_ONLY_ABOVEWATER;
    if (state->Active || state->Correction.IsPending()
        || (checkCooldown && player->HasSpellCooldown(SPELL_GOBLIN_GLIDER))
        || !state->Launch.RemainingMs(NowMs(), config.DurationMs))
        return SPELL_FAILED_NOT_READY;
    if (!FindOwnedGlider(player))
        return SPELL_FAILED_ITEM_NOT_READY;
    if (!IsCompatible(player, config, checkCooldown))
        return !config.AllowCombat && player->IsInCombat()
            ? SPELL_FAILED_AFFECTING_COMBAT : SPELL_FAILED_NOT_IN_CONTROL;
    if (!IsLocationAllowed(player, config, player->GetPosition()))
        return SPELL_FAILED_NOT_HERE;
    return SPELL_CAST_OK;
}

void ApplyCooldown(Player* player, uint32 cooldown)
{
    State* state = FindState(player);
    if (state)
        if (GliderVariant const* variant = FindGliderVariant(state->GliderItem))
            if (variant->FixedCooldownMs)
                cooldown = variant->FixedCooldownMs;
    if (!cooldown)
    {
        player->RemoveSpellCooldown(SPELL_GOBLIN_GLIDER, true);
        return;
    }
    player->AddSpellCooldown(SPELL_GOBLIN_GLIDER, state ? state->GliderItem : ITEM_GOBLIN_GLIDER, cooldown, true);
    WorldPacket packet(SMSG_SPELL_COOLDOWN, 17);
    packet << player->GetGUID();
    packet << uint8(0);
    packet << uint32(SPELL_GOBLIN_GLIDER);
    packet << cooldown;
    player->SendDirectMessage(&packet);
}

void ResetConfiguredCooldown(Player* player)
{
    // The beginner item's fixed cooldown survives relog and a reusable-glider config reload.
    auto const& cooldowns = player->GetSpellCooldownMap();
    auto const cooldown = cooldowns.find(SPELL_GOBLIN_GLIDER);
    if (cooldown != cooldowns.end())
        if (GliderVariant const* variant = FindGliderVariant(cooldown->second.itemid))
            if (variant->FixedCooldownMs)
                return;
    player->RemoveSpellCooldown(SPELL_GOBLIN_GLIDER, true);
}

void Begin(Player* player, Aura* aura)
{
    auto config = GetSettings();
    if (CheckActivation(player, *config, false) != SPELL_CAST_OK)
    {
        Stop(player, "invalid aura application");
        return;
    }

    State* state = FindState(player);
    GliderVariant const* variant = FindGliderVariant(aura->GetCastItemEntry());
    if (!variant)
        variant = FindOwnedGlider(player);
    if (!variant)
        return;
    state->GliderItem = variant->Item;
    state->Active = true;
    state->ImpulseSent = false;
    state->NativeAckSeen = false;
    state->ClientAckSeen = false;
    state->IssuingImpulse = false;
    state->Config = config;
    if (++state->Token == 0)
        ++state->Token;
    state->MapId = player->GetMapId();
    state->PhaseMask = player->GetPhaseMask();
    state->StartedMs = NowMs();
    state->GrantedDurationMs = state->Launch.RemainingMs(state->StartedMs, config->DurationMs);
    bool const pendingExternalImpulse = state->ExternalImpulseMs && !state->ExternalImpulseAckSeen
        && state->StartedMs - state->ExternalImpulseMs <= config->AckTimeoutMs;
    bool const airborne = player->IsFalling() || pendingExternalImpulse
        || !IsNearGround(player, player->GetPosition());
    MovementInfo const& previous = player->m_movementInfo;
    // Stronger preceding leaps are authorized by their actual server impulse below, not client velocity.
    double const priorVelocity = player->IsFalling()
        ? std::max<double>(previous.jump.zspeed, GroundJumpInitialVelocity) : 0.0;
    uint32 const priorFallTime = player->IsFalling() ? previous.fallTime : 0;
    state->NativeInitialVelocity = static_cast<float>(state->Launch.Used
        ? state->Launch.NextVelocity(state->StartedMs, config->LaunchVerticalSpeed, config->TerminalDescent)
        : -config->LaunchVerticalSpeed);
    if (!state->GrantedDurationMs || !std::isfinite(state->NativeInitialVelocity))
    {
        Stop(player, "invalid launch state");
        return;
    }
    GlidePoint const point = { player->GetPositionX(), player->GetPositionY(), player->GetPositionZ() };
    if (state->Launch.Used && !state->ExternalTrajectory)
        state->Envelope.Resume(point, state->StartedMs, config->Speed,
            player->GetSession()->GetLatency(), config->TerminalDescent);
    else
    {
        state->Envelope.Begin(point, state->StartedMs, config->Speed,
            player->GetSession()->GetLatency(), config->TerminalDescent,
            std::max(0.0f, -state->NativeInitialVelocity), priorVelocity, priorFallTime);
        if (state->GroundJumpMs && state->StartedMs >= state->GroundJumpMs
            && state->StartedMs - state->GroundJumpMs <= GroundJumpHistoryMs)
            state->Envelope.ObservePriorJump(state->GroundJumpStartZ, GroundJumpInitialVelocity);
        if (state->ExternalImpulseMs && state->StartedMs >= state->ExternalImpulseMs
            && std::isfinite(state->ExternalImpulseVelocity))
        {
            double const upward = std::clamp(-double(state->ExternalImpulseVelocity), 0.0, 60.0);
            double const ageLimit = upward / GlideGravity * 1000.0 + config->AckTimeoutMs + 500.0;
            if (double(state->StartedMs - state->ExternalImpulseMs) <= ageLimit)
                state->Envelope.ObservePriorJump(state->ExternalImpulseStartZ, state->ExternalImpulseVelocity);
        }
    }
    state->GroundJumpMs = 0;
    state->ExternalTrajectory = false;
    state->FlightObserved = false;
    state->ContactPending = false;
    state->GroundContactSinceMs = 0;
    state->NativeFlight = false;
    aura->SetMaxDuration(static_cast<int32>(state->GrantedDurationMs));
    aura->SetDuration(static_cast<int32>(state->GrantedDurationMs));
    if (!ApplyGliderVisual(player, *variant, state->GrantedDurationMs))
    {
        Stop(player, "missing glider presentation");
        return;
    }
    if (config->Debug)
        LOG_INFO("module.goblin_glider", "{} began glide {}: speed={}, nativeZ={}, sink={}, duration={}ms, airborne={}",
            player->GetGUID().ToString(), state->Token, config->Speed, state->NativeInitialVelocity,
            config->TerminalDescent, state->GrantedDurationMs, airborne);
}

void ApplyInitialImpulse(Player* player)
{
    State* state = FindState(player);
    if (!state || !state->Active || state->ImpulseSent || !player->HasAura(SPELL_GOBLIN_GLIDER))
        return;
    if (!IsCompatible(player, *state->Config))
    {
        Stop(player, "incompatible state before impulse");
        return;
    }

    float const orientation = player->GetOrientation();
    state->Counter = player->GetSession()->GetOrderCounter();
    state->ImpulseSent = true;
    state->IssuingImpulse = true;
    state->Launch.Commit(NowMs(), state->NativeInitialVelocity, state->GrantedDurationMs);
    player->KnockbackFrom(player->GetPositionX() - std::cos(orientation),
        player->GetPositionY() - std::sin(orientation), state->Config->Speed, -state->NativeInitialVelocity);
    state->IssuingImpulse = false;
    // Ordered after the impulse: a redeploy cannot authorize the previous fall between packets.
    if (state->Active)
    {
        SendClient(player, "START|" + std::to_string(state->Token) + "|" + std::to_string(state->Config->Speed)
            + "|" + std::to_string(state->GrantedDurationMs) + "|" + std::to_string(state->Config->TerminalDescent)
            + "|" + std::to_string(state->Config->LandingConfirmationMs));
        if (state->Config->Debug)
            LOG_INFO("module.goblin_glider", "{} sent native impulse and START for glide {}: counter={}, xy={}, z={}",
                player->GetGUID().ToString(), state->Token, state->Counter,
                state->Config->Speed, state->NativeInitialVelocity);
    }
}

bool RejectMovement(Player* player, char const* reason)
{
    State* state = FindState(player);
    if (!state)
        return false;
    Position const accepted = player->GetPosition();
    Stop(player, reason);
    state->CorrectionPosition = accepted;
    state->Correction.Begin(NowMs());
    return false;
}

class GliderWorldScript final : public WorldScript
{
public:
    GliderWorldScript() : WorldScript("GoblinGliderWorldScript") { }

    void OnAfterConfigLoad(bool /*reload*/) override
    {
        auto config = std::make_shared<Settings>();
        config->Enabled = sConfigMgr->GetOption<bool>("GoblinGlider.Enable", true);
        config->RequireOutdoors = sConfigMgr->GetOption<bool>("GoblinGlider.RequireOutdoors", false);
        config->AllowDungeons = sConfigMgr->GetOption<bool>("GoblinGlider.AllowDungeons", true);
        config->AllowBattlegrounds = sConfigMgr->GetOption<bool>("GoblinGlider.AllowBattlegrounds", true);
        config->AllowCombat = sConfigMgr->GetOption<bool>("GoblinGlider.AllowCombat", true);
        config->CheckLineOfSight = sConfigMgr->GetOption<bool>("GoblinGlider.CheckLineOfSight", true);
        config->Debug = sConfigMgr->GetOption<bool>("GoblinGlider.Debug", true);
        float const speed = sConfigMgr->GetOption<float>("GoblinGlider.HorizontalSpeed", 30.0f);
        config->Speed = std::isfinite(speed) ? std::clamp(speed, 7.0f, 40.0f) : 30.0f;
        float const launch = sConfigMgr->GetOption<float>("GoblinGlider.LaunchVerticalSpeed", 15.0f);
        config->LaunchVerticalSpeed = std::isfinite(launch)
            ? std::clamp(launch, 0.0f, MaximumLaunchSpeed) : 15.0f;
        float const sink = sConfigMgr->GetOption<float>("GoblinGlider.TerminalDescent", 7.0f);
        config->TerminalDescent = std::isfinite(sink) ? std::clamp(sink, 3.0f, 15.0f) : 7.0f;
        config->DurationMs = std::clamp(sConfigMgr->GetOption<uint32>("GoblinGlider.DurationMs", 180000),
            1000u, 180000u);
        config->CooldownMs = std::min(sConfigMgr->GetOption<uint32>("GoblinGlider.CooldownMs", 180000), 3600000u);
        config->AckTimeoutMs = std::clamp(sConfigMgr->GetOption<uint32>("GoblinGlider.ClientAckTimeoutMs", 1500),
            500u, 5000u);
        config->LandingConfirmationMs = std::clamp(
            sConfigMgr->GetOption<uint32>("GoblinGlider.LandingConfirmationMs", 200), 50u, 1000u);
        config->AllowedMaps = ParseIds(sConfigMgr->GetOption<std::string>("GoblinGlider.AllowedMaps", "0,1,530,571"));
        config->DeniedAreas = ParseIds(sConfigMgr->GetOption<std::string>("GoblinGlider.DeniedAreas", ""));
        std::atomic_store(&CurrentSettings, std::shared_ptr<Settings const>(config));
        LOG_INFO("module.goblin_glider", "Goblin Glider enabled={}, speed={}, launch={}, sink={}, "
            "duration={}ms, cooldown={}ms, landing={}ms", config->Enabled, config->Speed,
            config->LaunchVerticalSpeed, config->TerminalDescent, config->DurationMs, config->CooldownMs,
            config->LandingConfirmationMs);
    }

    void OnStartup() override
    {
        SpellInfo const* glide = sSpellMgr->GetSpellInfo(SPELL_GOBLIN_GLIDER);
        SpellInfo const* thrust = sSpellMgr->GetSpellInfo(SPELL_FORWARD_THRUST);
        bool ready = glide && thrust
            && glide->GetMaxDuration() == 180000 && glide->RecoveryTime == 180000 && !glide->SpellVisual[0]
            && glide->HasAttribute(SPELL_ATTR0_ALLOW_WHILE_MOUNTED)
            && !(glide->AuraInterruptFlags & AURA_INTERRUPT_FLAG_LANDING)
            && glide->Effects[EFFECT_0].Effect == SPELL_EFFECT_APPLY_AURA
            && glide->Effects[EFFECT_0].ApplyAuraName == SPELL_AURA_FEATHER_FALL
            && glide->Effects[EFFECT_1].Effect == SPELL_EFFECT_APPLY_AURA
            && glide->Effects[EFFECT_1].ApplyAuraName == SPELL_AURA_DUMMY
            && glide->Effects[EFFECT_2].Effect == SPELL_EFFECT_TRIGGER_SPELL
            && glide->Effects[EFFECT_2].TriggerSpell == SPELL_FORWARD_THRUST
            && thrust->Effects[EFFECT_0].Effect == SPELL_EFFECT_DUMMY;
        for (auto const& variant : GliderVariants)
        {
            SpellInfo const* visual = sSpellMgr->GetSpellInfo(variant.VisualSpell);
            ready = ready && visual && visual->Effects[EFFECT_0].Effect == SPELL_EFFECT_APPLY_AURA
                && visual->Effects[EFFECT_0].ApplyAuraName == SPELL_AURA_DUMMY
                && visual->GetMaxDuration() == 180000 && !visual->RecoveryTime;
            if (variant.CraftSpell)
            {
                SpellInfo const* craft = sSpellMgr->GetSpellInfo(variant.CraftSpell);
                ready = ready && craft && craft->Effects[EFFECT_0].Effect == SPELL_EFFECT_CREATE_ITEM
                    && craft->Effects[EFFECT_0].ItemType == variant.Item;
            }
        }
        SpellDataReady.store(ready);
        if (!ready)
            LOG_ERROR("module.goblin_glider", "Goblin Glider disabled: matching custom Spell.dbc is missing");
        else
            LOG_INFO("module.goblin_glider", "Goblin Glider spell chain 126389 -> 126408 validated");
    }
};

class GliderPlayerScript final : public PlayerScript
{
public:
    GliderPlayerScript() : PlayerScript("GoblinGliderPlayerScript", {
        PLAYERHOOK_CAN_PLAYER_USE_PRIVATE_CHAT,
        PLAYERHOOK_ON_BEFORE_UPDATE,
        PLAYERHOOK_ON_LOGIN,
        PLAYERHOOK_ON_BEFORE_LOGOUT,
        PLAYERHOOK_ON_PLAYER_JUST_DIED,
        PLAYERHOOK_ON_MAP_CHANGED,
        PLAYERHOOK_ON_BEFORE_TELEPORT,
        PLAYERHOOK_CAN_CAST_ITEM_USE_SPELL
    }) { }

    bool OnPlayerCanCastItemUseSpell(Player* player, Item* item, SpellCastTargets const& /*targets*/,
        uint8 castCount, uint32 /*glyphIndex*/) override
    {
        if (!item || !FindGliderVariant(item->GetEntry()) || !HasWaterContact(player))
            return true;
        ReportWaterRestriction(player);
        // Reject before item spells are created and clear the client's matching pending use/cast.
        if (SpellInfo const* spellInfo = sSpellMgr->GetSpellInfo(SPELL_GOBLIN_GLIDER))
            Spell::SendCastResult(player, spellInfo, castCount, SPELL_FAILED_ONLY_ABOVEWATER);
        return false;
    }

    bool OnPlayerCanUseChat(Player* player, uint32 type, uint32 language,
        std::string& message, Player* receiver) override
    {
        if (!player || receiver != player || type != CHAT_MSG_WHISPER || language != LANG_ADDON)
            return true;
        std::string_view payload(message);
        if (payload.substr(0, AddonPrefix.size()) != AddonPrefix)
            return true;
        payload.remove_prefix(AddonPrefix.size());
        if (payload.size() > 64)
            return false;
        State* state = player->CustomData.GetDefault<State>(StateKey);
        if (payload == "HELLO|5")
        {
            state->ClientReady = true;
            if (GetSettings()->Enabled && SpellDataReady.load())
                SendClient(player, "READY|5");
        }
        else if (payload.substr(0, 4) == "ACK|")
        {
            uint32 token = 0;
            if (ParseUInt(payload.substr(4), token) && token && state->Active && token == state->Token)
            {
                if (!state->ClientAckSeen && state->Config->Debug)
                    LOG_INFO("module.goblin_glider", "{} client steering acknowledged glide {}",
                        player->GetGUID().ToString(), token);
                state->ClientAckSeen = true;
            }
        }
        else if (payload.substr(0, 7) == "CANCEL|")
        {
            uint32 token = 0;
            if (ParseUInt(payload.substr(7), token) && token && state->Active && token == state->Token)
                Stop(player, "client ended native gliding");
        }
        return false;
    }

    void OnPlayerBeforeUpdate(Player* player, uint32 /*diff*/) override
    {
        State* state = FindState(player);
        if (!state)
            return;
        auto settings = GetSettings();
        if (state->CooldownConfig != settings)
        {
            state->CooldownConfig = settings;
            if (!settings->CooldownMs)
                ResetConfiguredCooldown(player);
        }
        if (state->TeleportPending)
        {
            state->TeleportPending = false;
            WorldLocation const& destination = player->GetTeleportDest();
            bool const completed = player->GetMapId() == state->TeleportDestination.GetMapId()
                && destination.GetMapId() == state->TeleportDestination.GetMapId()
                && destination.GetExactDist(&state->TeleportDestination) < 0.1f
                && player->GetExactDist(&state->TeleportDestination) < 0.1f
                && state->TeleportSource.GetExactDist(&state->TeleportDestination) > 0.1f;
            if (player->IsBeingTeleported() || completed)
            {
                state->Launch.Reset();
                state->ExternalTrajectory = false;
                state->ExternalImpulseMs = 0;
                state->GroundJumpMs = 0;
                state->ContactPending = false;
            }
        }
        if (state->ContactPending)
        {
            state->ContactPending = false;
            // Confirm after normal core processing actually accepted the landing/water position.
            Map* map = player->FindMap();
            bool const water = map && map->IsUnderWater(player->GetPhaseMask(), player->GetPositionX(),
                player->GetPositionY(), player->GetPositionZ(), player->GetCollisionHeight());
            if (!state->Active && map && player->IsInWorld()
                && !state->Correction.IsPending() && !player->IsBeingTeleported()
                && player->GetExactDist(&state->ContactPosition) < 3.0f
                && !player->IsFlying() && !player->GetTransport()
                && (water || (!player->IsFalling() && IsNearGround(player, player->GetPosition()))))
            {
                state->Launch.Reset();
                state->ExternalTrajectory = false;
                state->ExternalImpulseMs = 0;
                state->GroundJumpMs = 0;
            }
        }
        if (state->Correction.IsPending())
        {
            if (!player->IsAlive() || !player->IsInWorld() || player->IsBeingTeleported()
                || player->GetMapId() != state->MapId || player->GetPhaseMask() != state->PhaseMask)
            {
                state->Correction.Clear();
                return;
            }
            CorrectionAction const action = state->Correction.Next(NowMs());
            if (action == CorrectionAction::Attempt)
            {
                // Only an accepted native correction releases the movement rejection latch.
                // Another module may veto teleportation, so retry failed calls with a fixed bound.
                bool const accepted = player->TeleportTo(state->MapId, state->CorrectionPosition.GetPositionX(),
                    state->CorrectionPosition.GetPositionY(), state->CorrectionPosition.GetPositionZ(),
                    state->CorrectionPosition.GetOrientation());
                if (accepted || player->IsBeingTeleported())
                    state->Correction.Clear();
                else
                    LOG_WARN("module.goblin_glider", "{} glide movement correction attempt {} was rejected",
                        player->GetGUID().ToString(), state->Correction.GetAttempts());
            }
            else if (action == CorrectionAction::Disconnect)
            {
                LOG_ERROR("module.goblin_glider", "{} disconnected after three rejected glide movement corrections",
                    player->GetGUID().ToString());
                player->GetSession()->KickPlayer("Goblin Glider movement correction was repeatedly rejected");
            }
            return;
        }
        if (!state->Active)
        {
            // Recover from a missing landing opcode after ordinary movement has resumed. Require
            // observed flight and sustained real terrain contact; a pre-ACK ground sample is insufficient.
            state->Launch.ObserveGround(NowMs(), state->FlightObserved && IsCompatible(player, *settings)
                && !player->IsFalling() && IsNearGround(player, player->GetPosition()));
            return;
        }
        state->Launch.ObserveGround(NowMs(), false);
        auto config = state->Config;
        uint64 const elapsed = NowMs() - state->StartedMs;
        if (config != settings)
            Stop(player, "configuration changed");
        else if (!IsCompatible(player, *config))
            Stop(player, "incompatible player state");
        else if (player->GetMapId() != state->MapId)
            Stop(player, "map changed");
        else if (!IsLocationAllowed(player, *config, player->GetPosition()))
            Stop(player, "restricted location");
        else if (!player->HasAura(SPELL_GOBLIN_GLIDER)
            || !player->HasAura(FindGliderVariant(state->GliderItem)->VisualSpell))
            Stop(player, "glider aura missing");
        else if (elapsed >= state->GrantedDurationMs)
            Stop(player, "duration expired");
        else if (elapsed > config->AckTimeoutMs
            && (!state->ClientAckSeen || !state->NativeAckSeen || !state->ImpulseSent))
            Stop(player, "client activation acknowledgement timed out");
        else
        {
            // Area/progression phasing changes visibility, not the current airborne trip.
            // Collision queries already use the current phase; retain the original movement budget.
            state->PhaseMask = player->GetPhaseMask();
            // The client confirms continuous contact for the configured time. This longer server fallback
            // covers a missing cancellation message without treating one stale landing packet as rest.
            bool const grounded = state->FlightObserved && !player->IsFalling() && !player->IsFlying()
                && IsNearGround(player, player->GetPosition());
            if (!grounded)
                state->GroundContactSinceMs = 0;
            else if (!state->GroundContactSinceMs)
                state->GroundContactSinceMs = NowMs();
            else if (NowMs() - state->GroundContactSinceMs >= config->LandingConfirmationMs + 650)
            {
                Stop(player, "confirmed landing");
                state->Launch.Reset();
            }
        }
    }

    void OnPlayerLogin(Player* player) override
    {
        StopForTransition(player, "login", true);
        State* state = player->CustomData.GetDefault<State>(StateKey);
        state->ClientReady = false;
        state->CooldownConfig = GetSettings();
        if (!state->CooldownConfig->CooldownMs)
            ResetConfiguredCooldown(player);
    }

    void OnPlayerBeforeLogout(Player* player) override { StopForTransition(player, "logout", true); }
    void OnPlayerJustDied(Player* player) override { StopForTransition(player, "death", true); }
    void OnPlayerMapChanged(Player* player) override { StopForTransition(player, "map change", true); }

    bool OnPlayerBeforeTeleport(Player* player, uint32 map, float x, float y, float z,
        float orientation, uint32 /*options*/, Unit* /*target*/) override
    {
        StopForTransition(player, "teleport");
        if (State* state = FindState(player))
        {
            // A later script may veto the request. Reset only after native acceptance is observed.
            state->TeleportPending = true;
            state->TeleportSource = player->GetPosition();
            state->TeleportDestination = WorldLocation(map, x, y, z, orientation);
        }
        return true;
    }
};

class GliderUnitScript final : public UnitScript
{
public:
    GliderUnitScript() : UnitScript("GoblinGliderUnitScript", true, {
        UNITHOOK_ON_BEFORE_MOUNT,
        UNITHOOK_ON_BEFORE_ENTER_VEHICLE,
        UNITHOOK_ON_BEFORE_KNOCKBACK,
        UNITHOOK_ON_UNIT_DEATH,
        UNITHOOK_ON_UNIT_ENTER_COMBAT
    }) { }

    void OnBeforeMount(Unit* unit) override { StopForTransition(unit->ToPlayer(), "mount"); }
    void OnBeforeEnterVehicle(Unit* unit) override { StopForTransition(unit->ToPlayer(), "vehicle"); }
    void OnUnitDeath(Unit* unit, Unit* /*killer*/) override { StopForTransition(unit->ToPlayer(), "death", true); }

    void OnUnitEnterCombat(Unit* unit, Unit* /*victim*/) override
    {
        Player* player = unit->ToPlayer();
        if (State* state = FindState(player))
            if (state->Active && !state->Config->AllowCombat)
                StopForTransition(player, "combat");
    }

    void OnBeforeKnockback(Unit* unit, float /*speedXY*/, float speedZ) override
    {
        Player* player = unit->ToPlayer();
        if (State* state = FindState(player))
            if (!state->IssuingImpulse)
            {
                // An independently issued native jump now owns height and travel; do not validate
                // its eventual landing against the old glider curve. It does not renew our boost/lifetime.
                state->ExternalTrajectory = state->Launch.Used;
                StopForTransition(player, "external knockback");
                // Removing the glider's feather-fall aura can itself consume a movement order counter.
                state->ExternalImpulseCounter = player->GetSession()->GetOrderCounter();
                state->ExternalImpulseMs = NowMs();
                state->ExternalImpulseAckSeen = false;
                state->ExternalImpulseVelocity = -speedZ;
                state->ExternalImpulseStartZ = player->GetPositionZ();
            }
    }
};

class GliderMovementScript final : public MovementHandlerScript
{
public:
    GliderMovementScript() : MovementHandlerScript("GoblinGliderMovementScript", {
        MOVEMENTHOOK_ON_PLAYER_MOVE,
        MOVEMENTHOOK_CAN_PROCESS_MOVEMENT,
        MOVEMENTHOOK_CAN_PROCESS_KNOCKBACK_ACK
    }) { }

    void OnPlayerMove(Player* player, MovementInfo movement, uint32 opcode) override
    {
        if (State* state = FindState(player))
        {
            if (opcode == MSG_MOVE_JUMP)
                ObserveGroundJump(player, *state, movement);
            else if (opcode == MSG_MOVE_FALL_LAND && state->ExternalImpulseAckSeen
                && !movement.HasMovementFlag(MOVEMENTFLAG_FALLING | MOVEMENTFLAG_FLYING | MOVEMENTFLAG_ONTRANSPORT)
                && IsNearGround(player, movement.pos))
            {
                state->ExternalImpulseMs = 0;
                state->GroundJumpMs = 0;
            }
        }
    }

    bool CanProcessKnockbackAck(Player* player, uint32 counter, MovementInfo const& movement) override
    {
        State* state = FindState(player);
        if (!state)
            return true;
        if (std::find(state->RetiredCounters.begin(), state->RetiredCounters.end(), counter)
            != state->RetiredCounters.end())
            return false;
        if (!state->Active)
        {
            if (counter == state->ExternalImpulseCounter)
                state->ExternalImpulseAckSeen = true;
            return true;
        }
        // An ACK for the preceding Holy Leap may be queued ahead of our newer impulse.
        // Discard its superseded trajectory rather than correcting the player's position.
        if (state->ImpulseSent && counter < state->Counter)
        {
            if (!state->NativeAckSeen && counter == state->ExternalImpulseCounter)
                state->Envelope.ObservePriorJump(state->ExternalImpulseStartZ, state->ExternalImpulseVelocity);
            return false;
        }
        if (!state->ImpulseSent || counter != state->Counter)
            return RejectMovement(player, "unexpected impulse acknowledgement");
        if (state->NativeAckSeen)
            return false;
        if (!movement.pos.IsPositionValid() || !std::isfinite(movement.jump.xyspeed)
            || !std::isfinite(movement.jump.zspeed)
            || !std::isfinite(movement.jump.cosAngle) || !std::isfinite(movement.jump.sinAngle)
            || std::abs(movement.jump.xyspeed - state->Config->Speed) > 0.5f
            || std::abs(movement.jump.zspeed - state->NativeInitialVelocity) > 0.5f)
            return RejectMovement(player, "invalid initial impulse acknowledgement");
        MovementVerdict const anchor = state->Envelope.AcknowledgeLaunch({ movement.pos.GetPositionX(),
            movement.pos.GetPositionY(), movement.pos.GetPositionZ() }, NowMs(), state->NativeInitialVelocity,
            movement.fallTime, 7.0);
        if (anchor != MovementVerdict::Accept)
        {
            if (state->Config->Debug)
                LOG_INFO("module.goblin_glider", "{} glide {} rejected native handoff: verdict={}, receivedZ={}, "
                    "sourceZ={}, priorPeakZ={}, priorVelocity={}, fallTime={}ms, elapsed={}ms",
                    player->GetGUID().ToString(), state->Token, static_cast<uint32>(anchor),
                    movement.pos.GetPositionZ(), state->Envelope.StartZ, state->Envelope.PriorJumpPeakZ,
                    state->Envelope.PriorRisingVelocity, movement.fallTime, NowMs() - state->StartedMs);
            return RejectMovement(player, "invalid launch handoff position");
        }
        state->NativeAckSeen = true;
        state->FlightObserved = true;
        if (state->ExternalImpulseMs && state->ExternalImpulseCounter < state->Counter)
        {
            state->RetiredCounters.push_back(state->ExternalImpulseCounter);
            if (state->RetiredCounters.size() > RetiredCounterLimit)
                state->RetiredCounters.pop_front();
        }
        // Consume the preceding trajectory once. A new grounded deployment cannot reuse its old apex.
        state->ExternalImpulseMs = 0;
        state->GroundJumpMs = 0;
        if (state->Config->Debug)
            LOG_INFO("module.goblin_glider", "{} native impulse acknowledged glide {}: counter={}, xy={}, z={}, "
                "position=({},{},{}), launchZ={}", player->GetGUID().ToString(), state->Token, counter,
                movement.jump.xyspeed, movement.jump.zspeed, movement.pos.GetPositionX(),
                movement.pos.GetPositionY(), movement.pos.GetPositionZ(), state->Envelope.StartZ);
        return true;
    }

    bool CanProcessMovement(Player* player, MovementInfo const& movement, uint32 opcode) override
    {
        State* state = FindState(player);
        if (!state)
            return true;
        if (state->Correction.IsPending())
            return false;
        if (!state->Active)
        {
            // Keep the accepted anchor current while an ordinary cancelled fall continues.
            // Unrelated movement retains its normal core path; only validated terrain contact
            // releases our one-launch latch. A forged ground flag alone never releases it.
            GlideEnvelope next = state->Envelope;
            bool const valid = state->Launch.Used && next.Check({ movement.pos.GetPositionX(),
                movement.pos.GetPositionY(), movement.pos.GetPositionZ() }, NowMs()) == MovementVerdict::Accept;
            if (valid)
                state->Envelope = next;
            if (state->Launch.Used && movement.HasMovementFlag(MOVEMENTFLAG_FALLING))
                state->FlightObserved = true;
            bool const ground = opcode == MSG_MOVE_FALL_LAND
                && !movement.HasMovementFlag(MOVEMENTFLAG_FALLING | MOVEMENTFLAG_FLYING | MOVEMENTFLAG_ONTRANSPORT)
                && IsNearGround(player, movement.pos);
            bool const water = opcode == MSG_MOVE_START_SWIM && player->GetMap()->IsUnderWater(player->GetPhaseMask(),
                movement.pos.GetPositionX(), movement.pos.GetPositionY(), movement.pos.GetPositionZ(),
                player->GetCollisionHeight());
            if (state->Launch.Used && state->FlightObserved && (valid || state->ExternalTrajectory)
                && (ground || water)
                && player->IsWithinLOS(movement.pos.GetPositionX(), movement.pos.GetPositionY(),
                    movement.pos.GetPositionZ()))
            {
                state->ContactPending = true;
                state->ContactPosition = movement.pos;
            }
            return true;
        }
        auto config = state->Config;
        // Movement already in transit still belongs to the previous jump/fall. The matching
        // native ACK establishes the new trajectory before any of its movement is accepted.
        if (state->ImpulseSent && !state->NativeAckSeen
            && NowMs() - state->StartedMs <= config->AckTimeoutMs)
        {
            if (opcode == MSG_MOVE_JUMP)
                ObserveGroundJump(player, *state, movement);
            return false;
        }
        if (!IsCompatible(player, *config))
        {
            StopForTransition(player, "movement state changed");
            return true;
        }
        if (movement.HasMovementFlag(MOVEMENTFLAG_ONTRANSPORT))
            return RejectMovement(player, "incompatible movement flags");
        if (!IsLocationAllowed(player, *config, movement.pos))
            return RejectMovement(player, "restricted destination");

        if (movement.HasMovementFlag(MOVEMENTFLAG_FLYING | MOVEMENTFLAG_DISABLE_GRAVITY))
        {
            // Keep an authorized unmounted flight aura independent of the glider. The ordinary core
            // owns that movement; a client flag alone does not create permission to fly.
            if (!player->IsFreeFlying() && !player->IsGameMaster())
                return RejectMovement(player, "flight movement without permission");
            state->NativeFlight = true;
            state->GroundContactSinceMs = 0;
            return true;
        }
        if (state->NativeFlight)
        {
            // Resume from the core-accepted flight position, with no boost or renewed trip duration.
            auto const& position = player->GetPosition();
            state->Envelope.Begin({position.GetPositionX(), position.GetPositionY(), position.GetPositionZ()},
                NowMs(), config->Speed, player->GetSession()->GetLatency(), config->TerminalDescent);
            state->Envelope.LaunchAnchorPending = false;
            state->NativeFlight = false;
        }

        GlideEnvelope next = state->Envelope;
        MovementVerdict const verdict = next.Check({ movement.pos.GetPositionX(), movement.pos.GetPositionY(),
            movement.pos.GetPositionZ() }, NowMs());
        if (verdict != MovementVerdict::Accept)
        {
            if (config->Debug)
                LOG_INFO("module.goblin_glider", "{} glide {} rejected movement: verdict={}, received=({},{},{}), "
                    "accepted=({},{},{}), elapsed={}ms", player->GetGUID().ToString(), state->Token,
                    static_cast<uint32>(verdict), movement.pos.GetPositionX(), movement.pos.GetPositionY(),
                    movement.pos.GetPositionZ(), state->Envelope.Last.X, state->Envelope.Last.Y,
                    state->Envelope.Last.Z, NowMs() - state->StartedMs);
            return RejectMovement(player, "movement envelope exceeded");
        }
        if (config->CheckLineOfSight
            && !player->IsWithinLOS(movement.pos.GetPositionX(), movement.pos.GetPositionY(),
                movement.pos.GetPositionZ()))
            return RejectMovement(player, "movement crossed collision");
        state->Envelope = next;

        bool const ground = opcode == MSG_MOVE_FALL_LAND && IsNearGround(player, movement.pos);
        bool const water = opcode == MSG_MOVE_START_SWIM && player->GetMap()->IsUnderWater(player->GetPhaseMask(),
            movement.pos.GetPositionX(), movement.pos.GetPositionY(), movement.pos.GetPositionZ(),
            player->GetCollisionHeight());
        if (state->FlightObserved && (ground || water))
        {
            state->ContactPending = true;
            state->ContactPosition = movement.pos;
        }

        // Native landing packets can describe a brief downward clip on an object. Keep feather fall
        // through normal HandleFall, and let confirmed contact end the aura instead of this opcode.
        if (movement.HasMovementFlag(MOVEMENTFLAG_FALLING))
            state->GroundContactSinceMs = 0;
        if (water || movement.HasMovementFlag(MOVEMENTFLAG_SWIMMING))
            Stop(player, "water contact");
        return true;
    }
};

class spell_goblin_glider : public SpellScript
{
    PrepareSpellScript(spell_goblin_glider);

    bool _thrustDispatched = false;

    SpellCastResult CheckCast()
    {
        Player* player = GetCaster()->ToPlayer();
        SpellCastResult const result = CheckActivation(player, *GetSettings(), true);
        if (result == SPELL_FAILED_ONLY_ABOVEWATER)
            ReportWaterRestriction(player);
        if (result == SPELL_CAST_OK && !GetCastItem())
            if (GliderVariant const* variant = FindOwnedGlider(player))
                if (variant->Consumable)
                    // A direct spell cast must not bypass the core's one-item consumption path.
                    return SPELL_FAILED_ITEM_NOT_READY;
        return result;
    }

    void SuppressEarlyThrust(SpellEffIndex index)
    {
        // Effect 64 executes in LAUNCH, before either aura has reached HIT_TARGET.
        PreventHitDefaultEffect(index);
    }

    void DismountBeforeDeployment()
    {
        if (Player* player = GetCaster()->ToPlayer())
        {
            player->RemoveAurasByType(SPELL_AURA_MOUNTED);
            player->Dismount();
        }
    }

    void DispatchThrustAfterHit()
    {
        if (_thrustDispatched || GetHitUnit() != GetCaster())
            return;
        Player* player = GetCaster()->ToPlayer();
        State* state = FindState(player);
        if (!state || !state->Active || state->ImpulseSent || !player->HasAura(SPELL_GOBLIN_GLIDER))
            return;
        _thrustDispatched = true;
        if (state->Config->Debug)
            LOG_INFO("module.goblin_glider", "{} dispatching post-hit Forward Thrust for glide {}",
                player->GetGUID().ToString(), state->Token);
        player->CastSpell(player, SPELL_FORWARD_THRUST, true);
    }

    void FinishCast()
    {
        if (Player* player = GetCaster()->ToPlayer())
            if (State* state = FindState(player))
                if (state->Active && state->ImpulseSent)
                    ApplyCooldown(player, state->Config->CooldownMs);
    }

    void Register() override
    {
        OnCheckCast += SpellCheckCastFn(spell_goblin_glider::CheckCast);
        BeforeCast += SpellCastFn(spell_goblin_glider::DismountBeforeDeployment);
        OnEffectLaunch += SpellEffectFn(spell_goblin_glider::SuppressEarlyThrust, EFFECT_2, SPELL_EFFECT_TRIGGER_SPELL);
        OnEffectLaunchTarget += SpellEffectFn(spell_goblin_glider::SuppressEarlyThrust,
            EFFECT_2, SPELL_EFFECT_TRIGGER_SPELL);
        AfterHit += SpellHitFn(spell_goblin_glider::DispatchThrustAfterHit);
        AfterCast += SpellCastFn(spell_goblin_glider::FinishCast);
    }
};

class aura_goblin_glider : public AuraScript
{
    PrepareAuraScript(aura_goblin_glider);

    void Apply(AuraEffect const* /*effect*/, AuraEffectHandleModes /*mode*/)
    {
        if (Player* player = GetTarget()->ToPlayer())
            Begin(player, GetAura());
    }

    void Remove(AuraEffect const* /*effect*/, AuraEffectHandleModes /*mode*/)
    {
        Stop(GetTarget()->ToPlayer(), "aura removed", false);
    }

    void Register() override
    {
        AfterEffectApply += AuraEffectApplyFn(aura_goblin_glider::Apply, EFFECT_1,
            SPELL_AURA_DUMMY, AURA_EFFECT_HANDLE_REAL);
        AfterEffectRemove += AuraEffectRemoveFn(aura_goblin_glider::Remove, EFFECT_1,
            SPELL_AURA_DUMMY, AURA_EFFECT_HANDLE_REAL);
    }
};

class spell_goblin_glider_forward_thrust : public SpellScript
{
    PrepareSpellScript(spell_goblin_glider_forward_thrust);

    void Launch(SpellEffIndex /*index*/)
    {
        if (GetHitUnit() == GetCaster())
        {
            if (State* state = FindState(GetCaster()->ToPlayer()))
                if (state->Active && state->Config->Debug)
                    LOG_INFO("module.goblin_glider", "{} Forward Thrust helper hit for glide {}",
                        GetCaster()->GetGUID().ToString(), state->Token);
            ApplyInitialImpulse(GetCaster()->ToPlayer());
        }
    }

    void Register() override
    {
        OnEffectHitTarget += SpellEffectFn(spell_goblin_glider_forward_thrust::Launch, EFFECT_0, SPELL_EFFECT_DUMMY);
    }
};

class spell_goblin_glider_crafting : public SpellScript
{
    PrepareSpellScript(spell_goblin_glider_crafting);

    SpellCastResult CheckCast()
    {
        Player* player = GetCaster()->ToPlayer();
        for (auto const& variant : GliderVariants)
            if (variant.CraftSpell == GetSpellInfo()->Id)
                return player && player->GetSkillValue(SKILL_ENGINEERING) >= variant.EngineeringRank
                    ? SPELL_CAST_OK : SPELL_FAILED_LOW_CASTLEVEL;
        return SPELL_FAILED_CANT_DO_THAT_RIGHT_NOW;
    }

    void Register() override
    {
        OnCheckCast += SpellCheckCastFn(spell_goblin_glider_crafting::CheckCast);
    }
};
}
}

void AddSC_goblin_glider()
{
    using namespace GoblinGlider;
    new GliderWorldScript();
    new GliderPlayerScript();
    new GliderUnitScript();
    new GliderMovementScript();
    RegisterSpellAndAuraScriptPair(spell_goblin_glider, aura_goblin_glider);
    RegisterSpellScript(spell_goblin_glider_forward_thrust);
    RegisterSpellScript(spell_goblin_glider_crafting);
}
