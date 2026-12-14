/*
 * This file is part of the AzerothCore Project. See AUTHORS file for Copyright information
 * This program is free software; you can redistribute it and/or modify it under the terms of the
 * GNU General Public License as published by the Free Software Foundation; either version 2 of
 * the License, or (at your option) any later version.
 */

#ifndef AC_LEVELING_CHALLENGE_STATE_H
#define AC_LEVELING_CHALLENGE_STATE_H

#include "Define.h"
#include <array>
#include <map>
#include <string>
#include <vector>

namespace LevelingChallenges
{
    enum class Id : uint8
    {
        Unfallen, SelfMade, Adversity, Wanderer, Underdog, Dungeoneer, Privation, Hunted, SlowSteady, Count
    };

    constexpr uint32 Bit(Id id) { return uint32(1) << uint8(id); }
    constexpr uint8 CampaignCount = 3;
    constexpr uint32 AllMask = (uint32(1) << uint8(Id::Count)) - 1;
    constexpr uint32 AchievementBase = 60010;
    constexpr uint32 TitleBase = 60010;
    constexpr uint32 RewardSpellBase = 943000;
    constexpr uint32 AdversitySpell = 943032;
    constexpr uint32 SlowAchievementBase = 60058;
    constexpr uint32 SlowTitleBase = 60058;
    constexpr uint32 ActiveSpellBase = 943070;
    constexpr uint32 EnduranceSpell = 943064;
    constexpr uint32 ResolveSpell = 943065;
    constexpr uint32 ResolveSnareSpell = 943066;

    // Earned awards receive permanent gold bonuses; transfers are withheld without those bonuses.
    // Refunds and internal movements restore existing money and must never be treated as earnings.
    enum class MoneySource : uint8
    {
        Earned, Transfer, Refund, Internal, Admin, ReservePayout
    };

    struct Campaign
    {
        uint32 selected = 0;
        uint32 eligible = 0;
        uint32 failed = 0;
        uint32 forfeited = 0;
        uint32 completed = 0;
        uint32 hunterDefeats = 0;
        uint8 stackTier = 0;
        bool started = false;
        bool closed = false;
    };

    struct State
    {
        uint32 active = 0;
        uint32 revision = 1;
        uint64 reserve = 0;
        uint8 moneyRemainder = 0;
        uint8 campaign = 0;
        uint32 mastery = 0;
        uint8 fullStackTier = 0;
        bool loaded = false;
        bool corrupt = false;
        bool naturalLevel = false;
        bool deathHandled = false;
        bool reconciling = false;
        bool transitionPending = false;
        bool replayingPending = false;
        bool dirty = false;
        uint32 auditTimer = 0;
        std::array<Campaign, CampaignCount> campaigns;
        // Generic, versioned counters retain extension data without changing the database schema.
        std::map<std::string, uint64> progress;
        std::map<uint32, uint32> soloQuests;
        uint32 lastNoticeMs = 0;
        uint32 nextHunterMs = 0;
        uint32 hunterWarningMs = 0;
        uint32 activeHunterEntry = 0;
        uint64 hunterGuid = 0;
    };

    struct ExperienceAward
    {
        uint32 base = 0;
        uint32 bonus = 0;
        uint8 remainder = 0;
    };

    // Reward history is independent of the character's current campaign and escrow.
    struct Rewards
    {
        std::array<uint32, CampaignCount> completed{};
        std::array<uint8, CampaignCount> stackTiers{};
        uint32 mastery = 0;
        uint8 fullStackTier = 0;

        bool operator==(Rewards const&) const = default;
    };

    struct MoneyAward
    {
        uint32 liquid = 0;
        uint64 withheld = 0;
        uint32 gross = 0;
        uint8 remainder = 0;
        bool valid = true;
    };

    struct Bonuses
    {
        uint32 health = 0;
        uint32 attributes = 0;
        uint32 damageHealing = 0;
        uint32 speed = 0;
        uint32 critical = 0;
        uint32 eliteDamage = 0;
        uint32 gold = 0;
        uint32 npcReduction = 0;
        uint32 reputation = 0;
        uint32 armorResistance = 0;
        uint32 controlDuration = 0;
    };
}

#endif
