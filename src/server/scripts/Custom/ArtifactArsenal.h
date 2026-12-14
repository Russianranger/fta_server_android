/*
 * This file is part of the AzerothCore Project. See AUTHORS file for Copyright information
 * SPDX-License-Identifier: GPL-2.0-or-later
 */

#ifndef ARTIFACT_ARSENAL_H
#define ARTIFACT_ARSENAL_H

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <limits>

namespace ArtifactArsenal
{
    enum Items : std::uint32_t
    {
        ITEM_DRAGONSLAYERS_EDGE = 900960,
        ITEM_LEGIONBREAKER_MACE = 900961,
        ITEM_LEGIONBREAKER_SHIELD = 900962
    };

    enum Spells : std::uint32_t
    {
        SPELL_DRAGONSLAYERS_HEART = 901600,
        SPELL_CINDERBRAND = 901601,
        SPELL_WYRMFALL = 901602,
        SPELL_SLAYERS_MOMENTUM = 901603,
        SPELL_HEART_OF_DEEP_EARTH = 901606,
        SPELL_FAULTLINE = 901607,
        SPELL_SUNDERING_IMPACT = 901608,
        SPELL_AFTERSHOCK = 901609,
        SPELL_OBSIDIAN_SCALES = 901610,
        SPELL_DEEP_EARTH_REPOSE = 901611,
        SPELL_EARTHWARDERS_COVENANT = 901612,
        SPELL_LAST_BASTION = 901613,
        SPELL_STONEHEARTS_REPOSE = 901614,
        SPELL_EARTHWARDERS_REPRISAL = 901615
    };

    constexpr std::uint8_t MaximumBurstTargets = 5;
    constexpr std::int32_t ResonanceReductionMs = 3000;

    inline std::int32_t BoundedAmount(double value)
    {
        if (!std::isfinite(value) || value <= 0.)
            return 0;
        return static_cast<std::int32_t>(std::min(value,
            static_cast<double>(std::numeric_limits<std::int32_t>::max())));
    }

    inline std::int32_t ScaledAmount(double base, double coefficient, double attackPower)
    {
        return BoundedAmount(base + coefficient * std::max(0., attackPower));
    }

    constexpr std::uint8_t BrandThreshold(bool wounded)
    {
        return wounded ? 3 : 5;
    }

    inline bool AddPressure(std::uint64_t& pressure, std::uint32_t damage, std::uint32_t maximumHealth,
        bool wounded)
    {
        std::uint64_t threshold = std::max<std::uint64_t>(1, std::uint64_t(maximumHealth) * 20 / 100);
        pressure = std::min(threshold, pressure + damage);
        return damage && (pressure == threshold || wounded);
    }

    inline std::int32_t BastionCapacity(std::uint32_t maximumHealth, double attackPower)
    {
        return ScaledAmount(maximumHealth * .20, .50, attackPower);
    }

    inline std::int32_t ReprisalDamage(std::uint64_t absorbed, std::uint32_t maximumHealth, double attackPower)
    {
        return BoundedAmount(std::min(1000. + absorbed * 1.5,
            maximumHealth * .30 + std::max(0., attackPower) * .50));
    }
}

#endif
