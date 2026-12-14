/*
 * This file is part of the AzerothCore Project. See AUTHORS file for Copyright information
 *
 * This program is free software; you can redistribute it and/or modify
 * it under the terms of the GNU General Public License as published by
 * the Free Software Foundation; either version 2 of the License, or
 * (at your option) any later version.
 */

#ifndef CUSTOM_TELEGRAPH_GEOMETRY_H
#define CUSTOM_TELEGRAPH_GEOMETRY_H

#include <cmath>
#include <cstdint>

namespace EncounterTelegraph
{
    enum class Geometry : std::uint8_t
    {
        Circle,
        Line,
        Cone
    };

    enum class Purpose : std::uint8_t
    {
        Danger,
        Soak
    };

    enum class Theme : std::uint8_t
    {
        Fire,
        Frost,
        Nature,
        Void,
        Arcane,
        Holy,
        Fel
    };

    // World-coordinate delta from origin, heading in radians, all distances in yards.
    // Width is the complete runtime line width; coneDegrees is the full fixed cone angle.
    inline bool ShapeContains2D(Geometry shape, float dx, float dy, float heading, float extent,
        float width, float coneDegrees)
    {
        if (!std::isfinite(dx) || !std::isfinite(dy) || !std::isfinite(heading) || !std::isfinite(extent)
            || extent <= 0.0f)
            return false;

        float distanceSquared = dx * dx + dy * dy;
        if (shape == Geometry::Circle)
            return distanceSquared <= extent * extent;

        float cosOrientation = std::cos(heading);
        float sinOrientation = std::sin(heading);
        float forward = dx * cosOrientation + dy * sinOrientation;
        if (shape == Geometry::Line)
        {
            if (!std::isfinite(width) || width <= 0.0f)
                return false;

            float lateral = -dx * sinOrientation + dy * cosOrientation;
            return forward >= 0.0f && forward <= extent && std::abs(lateral) <= width * 0.5f;
        }

        if (shape == Geometry::Cone)
        {
            if (distanceSquared > extent * extent || !std::isfinite(coneDegrees)
                || coneDegrees <= 0.0f || coneDegrees >= 180.0f)
                return false;

            constexpr float PI = 3.14159265358979323846f;
            float halfAngle = coneDegrees * PI / 360.0f;
            return forward >= std::sqrt(distanceSquared) * std::cos(halfAngle);
        }

        return false;
    }
}

#endif
