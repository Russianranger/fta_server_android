#ifndef FTA_AZSHARA_RAY_GEOMETRY_H
#define FTA_AZSHARA_RAY_GEOMETRY_H

#include "../TelegraphGeometry.h"

namespace FTAWell::AzsharaRay
{
    constexpr float Length = 100.0f;
    constexpr float Width = 5.0f;
    constexpr float HeightTolerance = 8.0f;
    constexpr unsigned Count = 5;
    constexpr unsigned WarningSegments = 4;
    constexpr float WarningSegmentLength = Length / WarningSegments;

    constexpr float DirectionOffset(unsigned index, float spacing)
    {
        return index == 0 ? 0.0f : (index % 2 ? -1.0f : 1.0f) * ((index + 1) / 2) * spacing;
    }

    inline bool Contains(float dx, float dy, float dz, float heading)
    {
        return std::isfinite(dz) && std::abs(dz) <= HeightTolerance &&
            EncounterTelegraph::ShapeContains2D(EncounterTelegraph::Geometry::Line,
                dx, dy, heading, Length, Width, 0.0f);
    }
}

#endif
