#ifndef GOBLIN_GLIDE_CORRECTION_H
#define GOBLIN_GLIDE_CORRECTION_H

#include <cstdint>

namespace GoblinGlider
{
enum class CorrectionAction
{
    Wait,
    Attempt,
    Disconnect
};

// Failed movement stays blocked until native correction succeeds or the player leaves
// the trajectory. Failed teleport attempts are bounded; they never provide locomotion.
class GlideCorrection
{
public:
    void Begin(std::uint64_t now)
    {
        if (Pending)
            return;
        Pending = true;
        Failed = false;
        Attempts = 0;
        NextAttemptMs = now;
    }

    void Clear() { *this = GlideCorrection{}; }
    bool IsPending() const { return Pending; }
    std::uint32_t GetAttempts() const { return Attempts; }

    CorrectionAction Next(std::uint64_t now)
    {
        if (!Pending || Failed || now < NextAttemptMs)
            return CorrectionAction::Wait;
        if (Attempts >= 3)
        {
            Failed = true;
            return CorrectionAction::Disconnect;
        }
        ++Attempts;
        NextAttemptMs = now + 250;
        return CorrectionAction::Attempt;
    }

private:
    bool Pending = false;
    bool Failed = false;
    std::uint32_t Attempts = 0;
    std::uint64_t NextAttemptMs = 0;
};
}

#endif
