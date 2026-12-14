#ifndef QUEST_REWARD_POLICY_H
#define QUEST_REWARD_POLICY_H

#include <cstddef>
#include <cstdint>
#include <utility>
#include <vector>

namespace RewardAllQuestChoices
{
    constexpr uint32_t LUCKY_COIN_ITEM_ID = 643641;

    constexpr uint32_t ExtraRewardCount(uint32_t requested, int32_t maximum, uint64_t owned, uint64_t reserved)
    {
        if (maximum <= 0)
            return requested;
        uint64_t const limit = uint32_t(maximum);
        if (owned >= limit || reserved >= limit - owned)
            return 0;
        uint64_t const remaining = limit - owned - reserved;
        return requested < remaining ? requested : uint32_t(remaining);
    }

    enum HeadRewardQuests : uint32_t
    {
        QUEST_ONYXIA_HORDE_REWARD = 7491,
        QUEST_ONYXIA_ALLIANCE_REWARD = 7496,
        QUEST_NEFARIAN_ALLIANCE_REWARD = 7782,
        QUEST_NEFARIAN_HORDE_REWARD = 7784
    };

    enum HeadItems : uint32_t
    {
        ITEM_ONYXIA_HORDE_HEAD = 18422,
        ITEM_ONYXIA_ALLIANCE_HEAD = 18423,
        ITEM_NEFARIAN_HORDE_HEAD = 19002,
        ITEM_NEFARIAN_ALLIANCE_HEAD = 19003
    };

    constexpr uint32_t RepeatHeadCost(uint32_t questId, bool previouslyRewarded)
    {
        if (!previouslyRewarded)
            return 0;

        switch (questId)
        {
            case QUEST_ONYXIA_HORDE_REWARD: return ITEM_ONYXIA_HORDE_HEAD;
            case QUEST_ONYXIA_ALLIANCE_REWARD: return ITEM_ONYXIA_ALLIANCE_HEAD;
            case QUEST_NEFARIAN_ALLIANCE_REWARD: return ITEM_NEFARIAN_ALLIANCE_HEAD;
            case QUEST_NEFARIAN_HORDE_REWARD: return ITEM_NEFARIAN_HORDE_HEAD;
            default: return 0;
        }
    }

    template<std::size_t N>
    std::vector<std::pair<uint32_t, uint32_t>> ExtraChoices(uint32_t const (&items)[N],
        uint32_t const (&counts)[N], uint32_t selected)
    {
        std::vector<std::pair<uint32_t, uint32_t>> result;
        if (selected >= N)
            return result;

        for (std::size_t slot = 0; slot < N; ++slot)
            if (slot != selected && items[slot] && counts[slot])
                result.emplace_back(items[slot], counts[slot]);

        return result;
    }
}

#endif
