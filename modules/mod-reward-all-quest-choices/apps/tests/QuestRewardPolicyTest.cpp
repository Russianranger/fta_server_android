#include "QuestRewardPolicy.h"

#include <algorithm>
#include <cassert>
#include <cstdint>
#include <vector>

int main()
{
    using namespace RewardAllQuestChoices;
    // Rewarding another quest with the same item cannot select a historical quest.
    uint32_t const restItems[6] = {4656, 159, 360002, 360003, 0, 0};
    uint32_t const restCounts[6] = {1, 1, 1, 1, 0, 0};
    uint32_t const fixedRewardOnly[6] = {};
    for (uint32_t selected = 0; selected < 4; ++selected)
    {
        auto rewards = ExtraChoices(restItems, restCounts, selected);
        assert(rewards.size() == 3);
        rewards.emplace_back(restItems[selected], restCounts[selected]);
        std::sort(rewards.begin(), rewards.end());
        assert(std::adjacent_find(rewards.begin(), rewards.end()) == rewards.end());
    }
    assert(ExtraChoices(fixedRewardOnly, fixedRewardOnly, 0).empty());
    assert(ExtraChoices(restItems, restCounts, 6).empty());

    // Sparse choices and repeated item IDs retain their per-slot counts.
    uint32_t const sparseItems[6] = {100, 0, 100, 101, 0, 0};
    uint32_t const sparseCounts[6] = {2, 0, 3, 4, 0, 0};
    auto const sparse = ExtraChoices(sparseItems, sparseCounts, 0);
    assert(sparse.size() == 2 && sparse[0].first == 100 && sparse[0].second == 3);
    assert(sparse[1].first == 101 && sparse[1].second == 4);

    // A persisted rewarded-history bit requires one new head on every subsequent claim.
    uint32_t const quests[] = {7491, 7496, 7782, 7784};
    uint32_t const heads[] = {18422, 18423, 19003, 19002};
    for (std::size_t i = 0; i < 4; ++i)
    {
        bool savedRewardHistory = false;
        assert(RepeatHeadCost(quests[i], savedRewardHistory) == 0);
        savedRewardHistory = true;
        for (int repeat = 0; repeat < 3; ++repeat)
            assert(RepeatHeadCost(quests[i], savedRewardHistory) == heads[i]);
    }
    assert(RepeatHeadCost(2158, true) == 0);

    // A repeated head turn-in can replace a sold selected reward while preserving the
    // other already-owned unique choices. Bank and pending mail count as ownership.
    assert(ExtraRewardCount(1, 1, 1, 0) == 0);
    assert(ExtraRewardCount(1, 1, 0, 0) == 1);
    assert(ExtraRewardCount(1, 1, 0, 1) == 0);
    assert(ExtraRewardCount(3, 4, 1, 2) == 1);
    assert(ExtraRewardCount(3, 4, 4, 0) == 0);
    assert(ExtraRewardCount(3, 4, 0, 5) == 0);
    assert(ExtraRewardCount(3, 0, 20, 50) == 3);
    assert(ExtraRewardCount(3, -1, 20, 50) == 3);

    // Two reward slots with the same limited item reserve the shared allowance once.
    uint32_t reserved = 1; // selected/core reward
    uint32_t const firstExtra = ExtraRewardCount(2, 4, 0, reserved);
    reserved += firstExtra;
    uint32_t const secondExtra = ExtraRewardCount(3, 4, 0, reserved);
    assert(firstExtra == 2 && secondExtra == 1);

    // Same-transaction attachments consume currency allowance before the next mail.
    uint32_t const firstMail = ExtraRewardCount(15, 20, 0, 0);
    uint32_t const nextMail = ExtraRewardCount(10, 20, firstMail, 0);
    assert(firstMail == 15 && nextMail == 5);
    assert(ExtraRewardCount(30, 20, 20, 0) == 0);
}
