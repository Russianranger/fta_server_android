#include "ScriptMgr.h"
#include "SpellScript.h"
#include "SpellAuraEffects.h"
#include "ObjectAccessor.h"
#include "Player.h"
#include "Creature.h"
#include "Log.h"
#include "World.h"
#include "Map.h"
#include "Chat.h"
#include "Language.h"
#include "DatabaseEnv.h"
#include "ObjectGuid.h"
#include "ChatCommand.h"

#include "botmgr.h"
#include "bot_ai.h"

#include <fmt/format.h>
#include <cmath>
#include <vector>
#include <utility>
#include <unordered_map>
#include <algorithm>
#include <limits>

static constexpr float  DEFAULT_GRID_SPACING_YD = 16.0f;
static constexpr float  MIN_GRID_SPACING_YD = 1.0f;
static constexpr float  MAX_GRID_SPACING_YD = 40.0f;
static constexpr uint32 VISUAL_SPELL_ID = 300321;
static constexpr bool   FIRE_VISUAL = true;

static constexpr float INVALID_VMAP_Z = -5000.0f;
static constexpr int   MAX_POSITION_ATTEMPTS = 10;
static constexpr int   BOT_MOVE_DELAY_MS = 50;

namespace SquarePref
{
    static std::unordered_map<uint32, float> s_SpacingCache;

    inline float ClampSpacing(float yards)
    {
        if (yards < MIN_GRID_SPACING_YD) return MIN_GRID_SPACING_YD;
        if (yards > MAX_GRID_SPACING_YD) return MAX_GRID_SPACING_YD;
        return yards;
    }

    inline float Get(Player* player)
    {
        if (!player)
            return DEFAULT_GRID_SPACING_YD;

        uint32 key = player->GetGUID().GetCounter();
        auto it = s_SpacingCache.find(key);
        if (it != s_SpacingCache.end())
            return it->second;

        if (QueryResult result = CharacterDatabase.Query(
            "SELECT spacing FROM character_bot_square_prefs WHERE guid = {}", key))
        {
            float spacing = DEFAULT_GRID_SPACING_YD;
            if (Field* f = result->Fetch())
                spacing = ClampSpacing(f[0].Get<float>());
            s_SpacingCache[key] = spacing;
            return spacing;
        }

        s_SpacingCache[key] = DEFAULT_GRID_SPACING_YD;
        return DEFAULT_GRID_SPACING_YD;
    }

    inline void Set(Player* player, float spacingYards)
    {
        if (!player)
            return;

        float spacing = ClampSpacing(spacingYards);
        uint32 key = player->GetGUID().GetCounter();

        CharacterDatabase.Execute(
            "INSERT INTO character_bot_square_prefs (guid, spacing) VALUES ({}, {}) "
            "ON DUPLICATE KEY UPDATE spacing = VALUES(spacing)",
            key, spacing);

        s_SpacingCache[key] = spacing;
    }

    inline void LoadOnLogin(Player* player)
    {
        if (!player)
            return;
        (void)Get(player);
    }

    inline void ClearOnLogout(Player* player)
    {
        if (!player)
            return;
        s_SpacingCache.erase(player->GetGUID().GetCounter());
    }
}

class npc_bot_square_prefs_PlayerScript : public PlayerScript
{
public:
    npc_bot_square_prefs_PlayerScript() : PlayerScript("npc_bot_square_prefs_PlayerScript") {}

    void OnPlayerLogin(Player* player) override
    {
        SquarePref::LoadOnLogin(player);
        LOG_DEBUG("npcbots.square", "Square prefs loaded for [{}], spacing={:.2f}",
            player->GetGUID().ToString().c_str(), SquarePref::Get(player));
    }

    void OnPlayerLogout(Player* player) override
    {
        SquarePref::ClearOnLogout(player);
        LOG_DEBUG("npcbots.square", "Square prefs cache cleared for [{}]",
            player->GetGUID().ToString().c_str());
    }
};

using namespace Acore::ChatCommands;

static bool HandleBotSquare(ChatHandler* handler, char const* args)
{
    Player* player = handler->GetPlayer();
    if (!player)
        return false;

    if (!args || !*args)
    {
        float current = SquarePref::Get(player);
        handler->SendSysMessage(fmt::format(
            "Square formation spacing: {:.2f} yards (min {:.1f}, max {:.1f}). Usage: .bot square <yards>",
            current, MIN_GRID_SPACING_YD, MAX_GRID_SPACING_YD));
        return true;
    }

    char* end = nullptr;
    float yards = strtof(args, &end);
    if (end == args || !std::isfinite(yards))
    {
        handler->SendSysMessage("Invalid number. Usage: .bot square <yards>");
        handler->SetSentErrorMessage(true);
        return false;
    }

    yards = SquarePref::ClampSpacing(yards);
    SquarePref::Set(player, yards);

    handler->SendSysMessage(fmt::format("Square formation spacing set to {:.2f} yards. (Persisted)", yards));
    LOG_INFO("npcbots.square", "Player [{}] set square spacing to {:.2f} yd",
        player->GetGUID().ToString().c_str(), yards);
    return true;
}

/* Chat framework wants a function reference (not a pointer) */
static bool(&BotSquareHandler)(ChatHandler*, char const*) = HandleBotSquare;

class npc_bot_square_cmd_CommandScript final : public CommandScript
{
public:
    npc_bot_square_cmd_CommandScript() : CommandScript("npc_bot_square_cmd_CommandScript") {}

    ChatCommandTable GetCommands() const override
    {
        static ChatCommandTable botSubTable =
        {
            ChatCommandBuilder("square", BotSquareHandler,
                               SEC_PLAYER, Console::No)
        };

        static ChatCommandTable root =
        {
            { "bot", botSubTable }
        };
        return root;
    }
};

namespace
{
    inline bool IsInvalidZ(float z) { return z <= INVALID_VMAP_Z; }

    // Tri-ray VMAP probe around a reference height (prevZ) to pick the correct WMO floor.
    // Probes prevZ+H, prevZ, prevZ-H/2 with a bounded search distance and selects the shortest 3D ray.
    inline float ResolveHeightTriRay(Map* map, uint32 phaseMask, float x, float y, float prevZ, float maxTravelDistZ = 6.0f)
    {
        if (!map)
            return prevZ;

        float z1 = map->GetHeight(phaseMask, x, y, prevZ + maxTravelDistZ, /*useVmaps=*/true, /*searchDist=*/25.0f);
        float z2 = map->GetHeight(phaseMask, x, y, prevZ,               /*useVmaps=*/true, /*searchDist=*/25.0f);
        float z3 = map->GetHeight(phaseMask, x, y, prevZ - maxTravelDistZ / 2.0f, /*useVmaps=*/true, /*searchDist=*/25.0f);

        bool v1 = !IsInvalidZ(z1);
        bool v2 = !IsInvalidZ(z2);
        bool v3 = !IsInvalidZ(z3);

        if (!v1 && !v2 && !v3)
            return prevZ;

        auto d3 = [&](float zr) -> float { float dz = zr - prevZ; return std::sqrt(dz * dz); };

        float bestZ = prevZ;
        float bestD = std::numeric_limits<float>::max();
        if (v1) { float d = d3(z1); if (d < bestD) { bestD = d; bestZ = z1; } }
        if (v2) { float d = d3(z2); if (d < bestD) { bestD = d; bestZ = z2; } }
        if (v3) { float d = d3(z3); if (d < bestD) { bestD = d; bestZ = z3; } }
        return bestZ;
    }

    inline void CollectGroupBots(Player* player, std::vector<Creature*>& out)
    {
        out.clear();
        if (!player)
            return;

        Map* playerMap = player->GetMap();
        for (Unit* member : BotMgr::GetAllGroupMembers(player))
        {
            if (!member || !member->IsInWorld() || !member->IsAlive())
                continue;

            if (member->FindMap() != playerMap)
                continue;

            Creature* c = member->ToCreature();
            if (!c || !c->IsNPCBot())
                continue;

            out.push_back(c);
        }
    }

    // Per-bot safety: clamp Z to allowed ground/water before sending.
    inline void SafeMoveBotTo(Creature* bot, Position const& dest, uint32 delayMs)
    {
        if (!bot || !bot->IsAlive())
            return;

        float x = dest.GetPositionX();
        float y = dest.GetPositionY();
        float z = dest.GetPositionZ();

        if (!bot->CanFly())
            bot->UpdateAllowedPositionZ(x, y, z);

        Position finalPos;
        finalPos.Relocate(x, y, z, dest.GetOrientation());

        if (bot_ai* ai = bot->GetBotAI())
            ai->QueueSendPosition(finalPos, delayMs);
    }

    inline uint32 CeilDiv(uint32 a, uint32 b) { return (a + b - 1u) / b; }

    inline void ComputeGridDims(uint32 n, uint32& outRows, uint32& outCols)
    {
        if (n == 0) { outRows = outCols = 0; return; }
        float root = std::sqrt(static_cast<float>(n));
        uint32 cols = static_cast<uint32>(std::ceil(root));
        uint32 rows = CeilDiv(n, cols);
        if (rows * cols < n)
            ++rows;
        outRows = rows;
        outCols = cols;
    }

    // Generate centered offsets for rows x cols with given spacing
    inline void BuildCenteredGridOffsets(uint32 rows, uint32 cols, float spacingYd,
        std::vector<std::pair<float, float>>& out)
    {
        out.clear();
        if (rows == 0 || cols == 0)
            return;

        float width = (cols - 1) * spacingYd;
        float height = (rows - 1) * spacingYd;

        float startX = -width * 0.5f;
        float startY = -height * 0.5f;

        out.reserve(static_cast<size_t>(rows) * static_cast<size_t>(cols));
        for (uint32 r = 0; r < rows; ++r)
            for (uint32 c = 0; c < cols; ++c)
                out.emplace_back(startX + c * spacingYd, startY + r * spacingYd);
    }

    inline void ToWorldXY(float cx, float cy, float facing, float ox, float oy, float& outX, float& outY)
    {
        float s = std::sin(facing);
        float k = std::cos(facing);
        outX = cx + (ox * k - oy * s);
        outY = cy + (ox * s + oy * k);
    }

    inline void FireVisual(Player* player, Position const& pos)
    {
        if (!player || !FIRE_VISUAL)
            return;
        player->CastSpell(pos.GetPositionX(), pos.GetPositionY(), pos.GetPositionZ(), VISUAL_SPELL_ID, true);
    }

    // Corridor/uneven-safe placement search, now with tri-ray WMO-safe Z
    inline bool FindValidCellPosition(Player* player, Position const& center, float facing,
        float ox, float oy, float baseSpacing,
        float& outX, float& outY, float& outZ)
    {
        // initial world point from oriented offset
        float wx, wy;
        ToWorldXY(center.GetPositionX(), center.GetPositionY(), facing, ox, oy, wx, wy);

        // params
        float dist = std::hypot(ox, oy);
        const float minDist = std::min(4.0f, std::max(1.0f, baseSpacing * 0.25f)); // don't collapse into the same point
        const float stepRad = std::max(1.5f, baseSpacing * 0.3f);                   // shrink step toward center
        const float nudge = std::max(0.5f, baseSpacing * 0.2f);                   // lateral nudge for corridors

        int attempts = MAX_POSITION_ATTEMPTS;

        while (attempts-- > 0)
        {
            // Try centerline, then +/- perpendicular offsets
            for (int lateral = 0; lateral < 3; ++lateral)
            {
                float lx = wx, ly = wy;

                if (lateral != 0)
                {
                    // perpendicular vector to the original (ox,oy)
                    float px = -oy;
                    float py = ox;
                    float plen = std::hypot(px, py);
                    if (plen > 0.001f)
                    {
                        px /= plen; py /= plen;
                        float dir = (lateral == 1 ? 1.0f : -1.0f);
                        lx += px * nudge * dir;
                        ly += py * nudge * dir;
                    }
                }

                // WMO-safe Z: tri-ray around the PLAYER's current Z
                float refZ = player->GetPositionZ();
                float lz = ResolveHeightTriRay(player->GetMap(), player->GetPhaseMask(), lx, ly, refZ);

                if (!IsInvalidZ(lz) && player->IsWithinLOS(lx, ly, lz))
                {
                    outX = lx; outY = ly; outZ = lz;
                    return true;
                }
            }

            // Reduce distance toward center and recompute wx/wy
            if (dist <= minDist)
                break;

            float scale = std::max(minDist / dist, (dist - stepRad) / std::max(dist, 0.001f));
            float nx = ox * scale;
            float ny = oy * scale;

            ToWorldXY(center.GetPositionX(), center.GetPositionY(), facing, nx, ny, wx, wy);
            dist = std::hypot(nx, ny);
        }

        return false;
    }

    // Main worker: send all bots and place them into a centered grid at destination (terrain/LOS aware)
    inline void DoSquareFormation(SpellScript* self)
    {
        Unit* caster = self->GetCaster();
        if (!caster || caster->GetTypeId() != TYPEID_PLAYER)
            return;

        Player* player = caster->ToPlayer();

        // Resolve destination (x,y) from spell; resolve Z using WMO-safe tri-ray around PLAYER Z
        float x, y, z;
        if (auto loc = self->GetExplTargetDest())
        {
            x = loc->GetPositionX(); y = loc->GetPositionY(); z = loc->GetPositionZ();
        }
        else if (GameObject* go = self->GetHitGObj())
        {
            x = go->GetPositionX(); y = go->GetPositionY(); z = go->GetPositionZ();
        }
        else if (Unit* hu = self->GetHitUnit())
        {
            x = hu->GetPositionX(); y = hu->GetPositionY(); z = hu->GetPositionZ();
        }
        else
        {
            x = player->GetPositionX(); y = player->GetPositionY(); z = player->GetPositionZ();
        }

        float refZ = player->GetPositionZ();
        z = ResolveHeightTriRay(player->GetMap(), player->GetPhaseMask(), x, y, refZ);
        Position center; center.Relocate(x, y, z);

        // Optional visual
        if (FIRE_VISUAL)
            player->CastSpell(center.GetPositionX(), center.GetPositionY(), center.GetPositionZ(), VISUAL_SPELL_ID, true);

        // Collect bots
        std::vector<Creature*> bots;
        CollectGroupBots(player, bots);
        uint32 n = static_cast<uint32>(bots.size());
        if (n == 0)
        {
            LOG_DEBUG("npcbots.square", "SquareFormation: no bots to move.");
            return;
        }

        // Per-player spacing
        float spacing = SquarePref::Get(player);

        // Grid dims + offsets
        uint32 rows = 0, cols = 0;
        ComputeGridDims(n, rows, cols);

        std::vector<std::pair<float, float>> offsets;
        BuildCenteredGridOffsets(rows, cols, spacing, offsets);

        const float facing = player->GetOrientation();

        // Assign each bot a terrain/LOS-validated spot
        for (uint32 i = 0; i < n; ++i)
        {
            Creature* bot = bots[i];
            float ox = offsets[i].first;
            float oy = offsets[i].second;

            float wx, wy, wz;
            bool ok = FindValidCellPosition(player, center, facing, ox, oy, spacing, wx, wy, wz);

            if (!ok)
            {
                // Fall back to just the center (last resort)
                wx = center.GetPositionX();
                wy = center.GetPositionY();
                wz = ResolveHeightTriRay(player->GetMap(), player->GetPhaseMask(), wx, wy, refZ);
                if (IsInvalidZ(wz) || !player->IsWithinLOS(wx, wy, wz))
                {
                    LOG_DEBUG("npcbots.square", "SquareFormation: no valid spot for bot [{}], skipping.",
                        bot->GetGUID().ToString().c_str());
                    continue;
                }
            }

            Position dest; dest.Relocate(wx, wy, wz);

            LOG_DEBUG("npcbots.square",
                "SquareFormation: bot [{}] -> idx {}, pos ({:.2f},{:.2f},{:.2f}), spacing {:.2f}",
                bot->GetGUID().ToString().c_str(), i, wx, wy, wz, spacing);

            SafeMoveBotTo(bot, dest, i * BOT_MOVE_DELAY_MS);

        }
    }
}

class spell_npc_bot_square_formation : public SpellScriptLoader
{
public:
    spell_npc_bot_square_formation() : SpellScriptLoader("spell_npc_bot_square_formation") {}

    class impl : public SpellScript
    {
        PrepareSpellScript(impl);

        void HandleLaunch(SpellEffIndex /*effIndex*/) { DoSquareFormation(this); }
        void HandleHit(SpellEffIndex /*effIndex*/) { DoSquareFormation(this); }

        void Register() override
        {
            OnEffectLaunch += SpellEffectFn(impl::HandleLaunch, EFFECT_0, SPELL_EFFECT_ANY);
            OnEffectHit += SpellEffectFn(impl::HandleHit, EFFECT_0, SPELL_EFFECT_ANY);
        }
    };

    SpellScript* GetSpellScript() const override { return new impl(); }
};

void AddSC_spell_npc_bot_square_formation()
{
    new npc_bot_square_prefs_PlayerScript();
    new npc_bot_square_cmd_CommandScript();
    new spell_npc_bot_square_formation();
}
