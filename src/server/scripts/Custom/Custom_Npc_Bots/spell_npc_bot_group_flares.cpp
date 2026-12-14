#include "ScriptMgr.h"
#include "SpellScript.h"
#include "Player.h"
#include "Creature.h"
#include "Group.h"
#include "Log.h"
#include "World.h"
#include "Map.h"
#include "DatabaseEnv.h"
#include "ObjectGuid.h"

#include "botmgr.h"
#include "bot_ai.h"

#include <cmath>
#include <vector>
#include <utility>
#include <unordered_map>
#include <limits>

static constexpr uint32 SPELL_GROUP_FLARE_1 = 300341; // subgroup 0
static constexpr uint32 SPELL_GROUP_FLARE_2 = 300342; // subgroup 1
static constexpr uint32 SPELL_GROUP_FLARE_3 = 300343; // subgroup 2
static constexpr uint32 SPELL_GROUP_FLARE_4 = 300344; // subgroup 3
static constexpr uint32 SPELL_GROUP_FLARE_5 = 300345; // subgroup 4
static constexpr uint32 SPELL_GROUP_FLARE_6 = 300346; // subgroup 5
static constexpr uint32 SPELL_GROUP_FLARE_7 = 300347; // subgroup 6
static constexpr uint32 SPELL_GROUP_FLARE_8 = 300348; // subgroup 7

static constexpr uint32 VISUAL_SPELL_ID = 300321;
static constexpr bool   FIRE_VISUAL = true;

// Terrain/LOS safety
static constexpr float  INVALID_VMAP_Z = -5000.0f;
static constexpr int    MAX_POSITION_ATTEMPTS = 10;
static constexpr int    BOT_MOVE_DELAY_MS = 40;

// Spacing policy
static constexpr float  DEFAULT_GRID_SPACING_YD = 16.0f;
static constexpr float  MIN_GRID_SPACING_YD = 1.0f;
static constexpr float  MAX_GRID_SPACING_YD = 40.0f;

namespace SquarePref
{
    static std::unordered_map<uint32, float> s_SpacingCache;

    inline float Clamp(float v)
    {
        if (v < MIN_GRID_SPACING_YD) return MIN_GRID_SPACING_YD;
        if (v > MAX_GRID_SPACING_YD) return MAX_GRID_SPACING_YD;
        return v;
    }

    inline float Get(Player* plr)
    {
        if (!plr) return DEFAULT_GRID_SPACING_YD;
        uint32 key = plr->GetGUID().GetCounter();
        auto it = s_SpacingCache.find(key);
        if (it != s_SpacingCache.end())
            return it->second;

        if (QueryResult res = CharacterDatabase.Query(
            "SELECT spacing FROM character_bot_square_prefs WHERE guid = {}", key))
        {
            float spacing = DEFAULT_GRID_SPACING_YD;
            if (Field* f = res->Fetch())
                spacing = Clamp(f[0].Get<float>());
            s_SpacingCache[key] = spacing;
            return spacing;
        }

        s_SpacingCache[key] = DEFAULT_GRID_SPACING_YD;
        return DEFAULT_GRID_SPACING_YD;
    }
}

// ============================================================================
// Helpers
// ============================================================================
namespace
{
    inline bool IsInvalidZ(float z) { return z <= INVALID_VMAP_Z; }

    // Tri-ray VMAP probe around a reference height (prevZ) to pick the correct WMO floor.
    // Mirrors Spell.cpp BLINK/LEAP logic: probe prevZ+H, prevZ, prevZ-H/2 and select shortest 3D ray.
    inline float ResolveHeightTriRay(Map* map, uint32 phaseMask, float x, float y, float prevZ, float maxTravelDistZ = 6.0f)
    {
        if (!map)
            return prevZ;

        // Use bounded search distance to stabilize VMAP rays inside WMOs.
        float z1 = map->GetHeight(phaseMask, x, y, prevZ + maxTravelDistZ, /*useVmaps=*/true, /*searchDist=*/25.0f);
        float z2 = map->GetHeight(phaseMask, x, y, prevZ,               /*useVmaps=*/true, /*searchDist=*/25.0f);
        float z3 = map->GetHeight(phaseMask, x, y, prevZ - maxTravelDistZ / 2.0f, /*useVmaps=*/true, /*searchDist=*/25.0f);

        bool v1 = !IsInvalidZ(z1);
        bool v2 = !IsInvalidZ(z2);
        bool v3 = !IsInvalidZ(z3);

        if (!v1 && !v2 && !v3)
            return prevZ;

        auto dist3D = [&](float zr) -> float
            {
                float dz = zr - prevZ;
                return std::sqrt(dz * dz);
            };

        float bestZ = prevZ;
        float bestD = std::numeric_limits<float>::max();

        if (v1) { float d = dist3D(z1); if (d < bestD) { bestD = d; bestZ = z1; } }
        if (v2) { float d = dist3D(z2); if (d < bestD) { bestD = d; bestZ = z2; } }
        if (v3) { float d = dist3D(z3); if (d < bestD) { bestD = d; bestZ = z3; } }

        return bestZ;
    }

    inline void ToWorldXY(float cx, float cy, float face, float ox, float oy, float& outX, float& outY)
    {
        float s = std::sin(face);
        float k = std::cos(face);
        outX = cx + (ox * k - oy * s);
        outY = cy + (ox * s + oy * k);
    }

    inline void FireVisual(Player* p, Position const& pos)
    {
        if (!p || !FIRE_VISUAL) return;
        p->CastSpell(pos.GetPositionX(), pos.GetPositionY(), pos.GetPositionZ(), VISUAL_SPELL_ID, true);
    }

    inline bool GetMemberSubGroup(Player* context, Unit* member, uint8& outSub)
    {
        if (!context || !member)
            return false;

        Group* g = context->GetGroup();
        if (!g)
            return false;

        uint8 sub = g->GetMemberGroup(member->GetGUID());
        if (sub < MAX_RAID_SUBGROUPS)
        {
            outSub = sub;
            return true;
        }
        return false;
    }

    inline void CollectBotsInSubgroup(Player* player, uint8 subgroup, std::vector<Creature*>& out)
    {
        out.clear();
        if (!player) return;

        Map* map = player->GetMap();
        for (Unit* u : BotMgr::GetAllGroupMembers(player))
        {
            if (!u || !u->IsAlive() || !u->IsInWorld())
                continue;
            if (u->FindMap() != map)
                continue;

            Creature* c = u->ToCreature();
            if (!c || !c->IsNPCBot())
                continue;

            uint8 sub = 255;
            if (!GetMemberSubGroup(player, u, sub))
                continue;

            if (sub == subgroup)
                out.push_back(c);
        }
    }

    inline uint32 CeilDiv(uint32 a, uint32 b) { return (a + b - 1u) / b; }

    inline void ComputeGridDims(uint32 n, uint32& rows, uint32& cols)
    {
        if (!n) { rows = cols = 0; return; }
        float root = std::sqrt(float(n));
        cols = uint32(std::ceil(root));
        rows = CeilDiv(n, cols);
        if (rows * cols < n) ++rows;
    }

    inline void BuildCenteredGridOffsets(uint32 rows, uint32 cols, float spacing,
        std::vector<std::pair<float, float>>& out)
    {
        out.clear();
        if (!rows || !cols) return;

        float width = (cols - 1) * spacing;
        float height = (rows - 1) * spacing;
        float sx = -width * 0.5f;
        float sy = -height * 0.5f;

        out.reserve(size_t(rows) * size_t(cols));
        for (uint32 r = 0; r < rows; ++r)
            for (uint32 c = 0; c < cols; ++c)
                out.emplace_back(sx + c * spacing, sy + r * spacing);
    }

    // Try to place a grid cell near (ox,oy) offset, nudging inward if blocked.
    inline bool FindValidCellPosition(Player* player, Position const& center, float facing,
        float ox, float oy, float baseSpacing,
        float& outX, float& outY, float& outZ)
    {
        float wx, wy;
        ToWorldXY(center.GetPositionX(), center.GetPositionY(), facing, ox, oy, wx, wy);

        float dist = std::hypot(ox, oy);
        float minDst = std::min(4.0f, std::max(1.0f, baseSpacing * 0.25f));
        float step = std::max(1.5f, baseSpacing * 0.3f);
        float nudge = std::max(0.5f, baseSpacing * 0.2f);

        int attempts = MAX_POSITION_ATTEMPTS;
        while (attempts-- > 0)
        {
            for (int lateral = 0; lateral < 3; ++lateral)
            {
                float lx = wx, ly = wy;

                if (lateral != 0)
                {
                    float px = -oy, py = ox;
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

            if (dist <= minDst)
                break;

            float scale = std::max(minDst / dist, (dist - step) / std::max(0.001f, dist));
            float nx = ox * scale, ny = oy * scale;
            ToWorldXY(center.GetPositionX(), center.GetPositionY(), facing, nx, ny, wx, wy);
            dist = std::hypot(nx, ny);
        }

        return false;
    }

    // Safety: snap Z to allowed surface for THIS bot before movement
    inline void SafeMoveOneBotTo(Creature* bot, Position const& dest, uint32 delayMs)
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

    // Core: move subgroup bots into safe grid at expl-dest
    inline void DoGroupFlare(SpellScript* self, uint8 subgroup /*0..7*/)
    {
        Unit* caster = self->GetCaster();
        if (!caster || caster->GetTypeId() != TYPEID_PLAYER)
            return;

        Player* player = caster->ToPlayer();

        // 1) Destination from spell
        float x, y, z;
        if (auto loc = self->GetExplTargetDest())
        {
            x = loc->GetPositionX(); y = loc->GetPositionY(); z = loc->GetPositionZ();
        }
        else
        {
            x = player->GetPositionX(); y = player->GetPositionY(); z = player->GetPositionZ();
        }

        // 2) WMO-safe center Z using tri-ray around player's current Z
        float refZ = player->GetPositionZ();
        z = ResolveHeightTriRay(player->GetMap(), player->GetPhaseMask(), x, y, refZ);
        Position center; center.Relocate(x, y, z);

        // 3) Visual FX
        FireVisual(player, center);

        // 4) Gather subgroup bots
        std::vector<Creature*> bots;
        CollectBotsInSubgroup(player, subgroup, bots);
        uint32 n = uint32(bots.size());
        if (!n)
        {
            LOG_DEBUG("npcbots.groupflare", "GroupFlare: subgroup {} has no bots.", uint32(subgroup + 1));
            return;
        }

        // 5) Build grid
        float spacing = SquarePref::Get(player);
        uint32 rows = 0, cols = 0;
        ComputeGridDims(n, rows, cols);

        std::vector<std::pair<float, float>> offsets;
        BuildCenteredGridOffsets(rows, cols, spacing, offsets);

        float facing = player->GetOrientation();

        // 6) Place & move
        for (uint32 i = 0; i < n; ++i)
        {
            Creature* bot = bots[i];
            float ox = offsets[i].first;
            float oy = offsets[i].second;

            float wx, wy, wz;
            bool ok = FindValidCellPosition(player, center, facing, ox, oy, spacing, wx, wy, wz);
            if (!ok)
            {
                // last resort: the center itself if LOS/height allows
                wx = center.GetPositionX(); wy = center.GetPositionY();
                wz = ResolveHeightTriRay(player->GetMap(), player->GetPhaseMask(), wx, wy, refZ);
                if (IsInvalidZ(wz) || !player->IsWithinLOS(wx, wy, wz))
                {
                    LOG_DEBUG("npcbots.groupflare", "No valid cell for bot [{}] (grp {}). Skipping.",
                        bot->GetGUID().ToString().c_str(), uint32(subgroup + 1));
                    continue;
                }
            }

            Position dest; dest.Relocate(wx, wy, wz);
            SafeMoveOneBotTo(bot, dest, i * BOT_MOVE_DELAY_MS);

            LOG_DEBUG("npcbots.groupflare", "Bot [{}] -> grp {}, idx {}, pos ({:.2f},{:.2f},{:.2f}), spacing {:.2f}",
                bot->GetGUID().ToString().c_str(), uint32(subgroup + 1), i, wx, wy, wz, spacing);

        }
    }
}

// ============================================================================
// 8 spell scripts — one per subgroup
// ============================================================================
template<uint8 SubGroupIndex /*0..7*/>
class spell_npc_bot_group_flare_t : public SpellScriptLoader
{
public:
    // Name includes subgroup number 1..8 for clarity
    spell_npc_bot_group_flare_t(char const* name) : SpellScriptLoader(name) {}

    class impl : public SpellScript
    {
        PrepareSpellScript(impl);

        void HandleLaunch(SpellEffIndex /*effIndex*/) { DoGroupFlare(this, SubGroupIndex); }
        void HandleHit(SpellEffIndex /*effIndex*/) { DoGroupFlare(this, SubGroupIndex); }

        void Register() override
        {
            OnEffectLaunch += SpellEffectFn(impl::HandleLaunch, EFFECT_0, SPELL_EFFECT_ANY);
            OnEffectHit += SpellEffectFn(impl::HandleHit, EFFECT_0, SPELL_EFFECT_ANY);
        }
    };

    SpellScript* GetSpellScript() const override { return new impl(); }
};

void AddSC_spell_npc_bot_group_flares()
{
    new spell_npc_bot_group_flare_t<0>("spell_npc_bot_group_flare_1"); // uses 300341
    new spell_npc_bot_group_flare_t<1>("spell_npc_bot_group_flare_2"); // uses 300342
    new spell_npc_bot_group_flare_t<2>("spell_npc_bot_group_flare_3"); // uses 300343
    new spell_npc_bot_group_flare_t<3>("spell_npc_bot_group_flare_4"); // uses 300344
    new spell_npc_bot_group_flare_t<4>("spell_npc_bot_group_flare_5"); // uses 300345
    new spell_npc_bot_group_flare_t<5>("spell_npc_bot_group_flare_6"); // uses 300346
    new spell_npc_bot_group_flare_t<6>("spell_npc_bot_group_flare_7"); // uses 300347
    new spell_npc_bot_group_flare_t<7>("spell_npc_bot_group_flare_8"); // uses 300348
}
