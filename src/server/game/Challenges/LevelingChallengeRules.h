/*
 * This file is part of the AzerothCore Project. See AUTHORS file for Copyright information
 * This program is free software; you can redistribute it and/or modify it under the terms of the
 * GNU General Public License as published by the Free Software Foundation; either version 2 of
 * the License, or (at your option) any later version.
 */

#ifndef AC_LEVELING_CHALLENGE_RULES_H
#define AC_LEVELING_CHALLENGE_RULES_H

#include "LevelingChallengeState.h"

namespace LevelingChallenges
{
    constexpr std::array<uint8, CampaignCount> CampaignStarts = {1, 60, 70};
    constexpr bool BlocksNPCBots(uint32 active, uint8 level)
    {
        return (active & (Bit(Id::Unfallen) | Bit(Id::Adversity) | Bit(Id::Underdog)))
            || (level >= 17 && (active & Bit(Id::Dungeoneer)));
    }

    uint8 CampaignForLevel(uint8 level);
    bool EnrollChallenge(State& state, uint8 level, Id id);
    uint32 Count(uint32 mask);
    Rewards EarnedRewards(State const& state);
    bool ValidRewards(Rewards const& rewards);
    bool MergeRewards(Rewards& target, Rewards const& earned);
    Bonuses CalculateBonuses(Rewards const& rewards);
    Bonuses CalculateBonuses(State const& state);
    ExperienceAward PlanExperience(uint32 xp, uint32 bonus, uint8 remainder);
    MoneyAward PlanMoney(State const& state, uint32 amount, bool earned);
    MoneyAward PlanMoney(State const& state, uint32 amount, bool earned, uint32 goldBonus);
    std::string SerializeState(State const& state);
    bool DeserializeState(std::string const& text, State& state);
}

#endif
