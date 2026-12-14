#ifndef FTA_MANNOROTH_FIRESTORM_H
#define FTA_MANNOROTH_FIRESTORM_H

#include <cmath>

namespace FTAWell::Firestorm
{
    constexpr unsigned Arms = 4;
    constexpr unsigned Steps = 10;
    constexpr float Radius = 5.0f;
    constexpr unsigned WarningMs = 3000;
    constexpr unsigned StepDelayMs = 1000;

    struct Offset
    {
        float X;
        float Y;
    };

    inline Offset CircleOffset(unsigned arm, unsigned step, float heading)
    {
        float const distance = 10.0f + step * 8.0f;
        float const angle = heading + arm * (6.2831853072f / Arms) + step * 0.20f;
        return { distance * std::cos(angle), distance * std::sin(angle) };
    }
}

#endif
