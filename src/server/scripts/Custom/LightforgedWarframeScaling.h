#ifndef LIGHTFORGED_WARFRAME_SCALING_H
#define LIGHTFORGED_WARFRAME_SCALING_H

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <limits>

namespace LightforgedWarframe
{
    // A power curve passes through both anchors and remains positive below level 60.
    // Clamp the input to the supported player range; round only the final result.
    inline uint32_t ScaleForLevel(double at60, double at70, uint32_t level)
    {
        double const exponent = std::log(at70 / at60) / std::log(70.0 / 60.0);
        double const value = at60 * std::pow(double(std::clamp(level, 1u, 80u)) / 60.0, exponent);
        return uint32_t(std::round(std::clamp(value, 1.0, double(std::numeric_limits<int32_t>::max()))));
    }
}

#endif
