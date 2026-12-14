#ifndef GOBLIN_GLIDER_VARIANTS_H
#define GOBLIN_GLIDER_VARIANTS_H

#include <array>
#include <cstdint>

namespace GoblinGlider
{
struct GliderVariant
{
    std::uint32_t Item;
    std::uint32_t VisualSpell;
    std::uint32_t CraftSpell;
    std::uint32_t EngineeringRank;
    bool Consumable = false;
    std::uint32_t FixedCooldownMs = 0;
};

// All variants cast the same movement aura: cooldowns and airborne launch budgets stay shared.
inline constexpr std::array<GliderVariant, 5> GliderVariants = {{
    { 109076, 126423, 0, 0 },
    { 981310, 126420, 126424, 300 },
    { 981311, 126421, 126425, 350 },
    { 981312, 126422, 126426, 425 },
    { 981316, 126427, 0, 0, true, 180000 }
}};

inline GliderVariant const* FindGliderVariant(std::uint32_t item)
{
    for (auto const& variant : GliderVariants)
        if (variant.Item == item)
            return &variant;
    return nullptr;
}
}

#endif
