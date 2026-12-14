#ifndef NPCBOT_MOVEMENT_H
#define NPCBOT_MOVEMENT_H

#include <cstdint>
#include <utility>

namespace NPCBots
{
    // Owned by one bot AI and used only in its map update context.
    class MovementSequence
    {
    public:
        std::uint64_t Begin() { return ++_generation; }
        void Cancel() { if (!_applying) ++_generation; }
        bool IsCurrent(std::uint64_t generation) const { return generation == _generation; }

        template<class Callback> void Apply(std::uint64_t generation, Callback&& callback)
        {
            if (!IsCurrent(generation))
                return;
            struct Guard
            {
                bool& active;
                explicit Guard(bool& value) : active(value) { active = true; }
                ~Guard() { active = false; }
            } guard(_applying);
            // MoveToSendPosition cancels actions and sets STAY. Those internal calls must not
            // cancel the remaining steps of the sequence they are currently executing.
            std::forward<Callback>(callback)();
        }

    private:
        std::uint64_t _generation = 0;
        bool _applying = false;
    };
}

#endif
