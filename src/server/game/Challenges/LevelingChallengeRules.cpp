/*
 * This file is part of the AzerothCore Project. See AUTHORS file for Copyright information
 * This program is free software; you can redistribute it and/or modify it under the terms of the
 * GNU General Public License as published by the Free Software Foundation; either version 2 of
 * the License, or (at your option) any later version.
 */

#include "LevelingChallengeRules.h"
#include <algorithm>
#include <bit>
#include <charconv>
#include <iomanip>
#include <limits>
#include <locale>
#include <sstream>

namespace
{
    constexpr std::size_t MaxStateBytes = 1024 * 1024;
    constexpr uint32 MaxExtensionEntries = 4096;
    constexpr std::size_t MaxExtensionKeyBytes = 128;

    template<class T>
    bool ReadUnsigned(std::istream& stream, T& value, uint64 maximum = std::numeric_limits<T>::max())
    {
        std::string token;
        if (!(stream >> token) || token.empty() || token.size() > 20 ||
            !std::all_of(token.begin(), token.end(), [](char c) { return c >= '0' && c <= '9'; }))
            return false;

        uint64 parsed = 0;
        auto const result = std::from_chars(token.data(), token.data() + token.size(), parsed);
        if (result.ec != std::errc{} || result.ptr != token.data() + token.size() || parsed > maximum)
            return false;

        value = T(parsed);
        return true;
    }

    bool ReadMask(std::istream& stream, uint32& mask)
    {
        return ReadUnsigned(stream, mask) && !(mask & ~LevelingChallenges::AllMask);
    }

    bool ReadBoolean(std::istream& stream, bool& flag)
    {
        uint8 raw = 0;
        if (!ReadUnsigned(stream, raw, 1))
            return false;
        flag = raw != 0;
        return true;
    }

    bool ValidExtensionKey(std::string const& key)
    {
        return !key.empty() && key.size() <= MaxExtensionKeyBytes &&
            std::none_of(key.begin(), key.end(), [](unsigned char c) { return c < 32 || c == 127; });
    }

    bool ValidState(LevelingChallenges::State const& state)
    {
        using namespace LevelingChallenges;
        if (state.corrupt || !state.revision || state.moneyRemainder > 3 || state.campaign > CampaignCount ||
            ((state.active | state.mastery) & ~AllMask))
            return false;
        if (state.campaign == CampaignCount && (state.active || state.transitionPending))
            return false;
        if (state.transitionPending && state.campaigns[state.campaign].started)
            return false;

        uint32 mastery = AllMask;
        for (uint8 index = 0; index < CampaignCount; ++index)
        {
            Campaign const& campaign = state.campaigns[index];
            uint32 const masks = campaign.selected | campaign.eligible | campaign.failed | campaign.forfeited
                | campaign.completed;
            if ((masks & ~AllMask) || (masks & ~campaign.selected) ||
                ((campaign.eligible | campaign.completed) & (campaign.failed | campaign.forfeited)) ||
                campaign.closed != (index < state.campaign))
                return false;
            if (campaign.closed)
            {
                if (campaign.eligible || campaign.stackTier != Count(campaign.completed) / 2)
                    return false;
            }
            else if (campaign.completed || campaign.stackTier)
                return false;
            mastery &= campaign.completed;
        }
        if (state.campaign < CampaignCount)
        {
            Campaign const& campaign = state.campaigns[state.campaign];
            if ((campaign.eligible & ~state.active) || (state.active & ~campaign.selected))
                return false;
        }
        if (state.mastery != mastery || state.fullStackTier != Count(mastery) / 2)
            return false;
        for (auto const& [id, campaign] : state.soloQuests)
            if (!id || !campaign || campaign > CampaignCount)
                return false;
        return true;
    }
}

namespace LevelingChallenges
{
    ExperienceAward PlanExperience(uint32 xp, uint32 bonus, uint8 remainder)
    {
        uint64 const total = uint64(xp) + bonus;
        uint64 const numerator = total * 33 + remainder % 100;
        uint64 const reduced = numerator / 100;
        uint32 const base = total ? uint32(reduced * xp / total) : 0;
        return {base, uint32(reduced - base), uint8(numerator % 100)};
    }

    uint8 CampaignForLevel(uint8 level)
    {
        return level < 60 ? 0 : level < 70 ? 1 : level < 80 ? 2 : CampaignCount;
    }

    bool EnrollChallenge(State& state, uint8 level, Id id)
    {
        if (state.corrupt || state.campaign >= CampaignCount || id >= Id::Count
            || level != CampaignStarts[state.campaign])
            return false;
        Campaign& campaign = state.campaigns[state.campaign];
        uint32 const bit = Bit(id);
        if (campaign.closed || (campaign.failed & bit))
            return false;

        // A forfeit can be retried throughout this bracket's starting level.
        // Failed challenges and history in the other brackets remain untouched.
        campaign.forfeited &= ~bit;
        campaign.selected |= bit;
        campaign.eligible |= bit;
        state.active |= bit;
        return true;
    }

    uint32 Count(uint32 mask)
    {
        return std::popcount(mask);
    }

    Rewards EarnedRewards(State const& state)
    {
        Rewards rewards;
        if (state.corrupt)
            return rewards;
        for (uint8 index = 0; index < CampaignCount; ++index)
        {
            rewards.completed[index] = state.campaigns[index].completed;
            rewards.stackTiers[index] = state.campaigns[index].stackTier;
        }
        rewards.mastery = state.mastery;
        rewards.fullStackTier = state.fullStackTier;
        return rewards;
    }

    bool ValidRewards(Rewards const& rewards)
    {
        if ((rewards.mastery & ~AllMask) || rewards.fullStackTier > Count(rewards.mastery) / 2)
            return false;
        for (uint8 index = 0; index < CampaignCount; ++index)
            if ((rewards.completed[index] & ~AllMask) || (rewards.mastery & ~rewards.completed[index])
                || rewards.stackTiers[index] > Count(rewards.completed[index]) / 2)
                return false;
        return true;
    }

    bool MergeRewards(Rewards& target, Rewards const& earned)
    {
        if (!ValidRewards(earned))
            return false;
        Rewards const before = target;
        for (uint8 index = 0; index < CampaignCount; ++index)
        {
            target.completed[index] |= earned.completed[index];
            target.stackTiers[index] = std::max(target.stackTiers[index], earned.stackTiers[index]);
        }
        // Never manufacture a simultaneous stack or a full run by combining different characters.
        target.mastery |= earned.mastery;
        target.fullStackTier = std::max(target.fullStackTier, earned.fullStackTier);
        return target != before;
    }

    Bonuses CalculateBonuses(State const& state)
    {
        return CalculateBonuses(EarnedRewards(state));
    }

    Bonuses CalculateBonuses(Rewards const& rewards)
    {
        Bonuses result;
        auto individual = [&result](uint32 completed, bool mastery)
        {
            result.health += bool(completed & Bit(Id::Unfallen));
            result.attributes += bool(completed & Bit(Id::SelfMade));
            result.damageHealing += bool(completed & Bit(Id::Adversity));
            result.speed += 2 * bool(completed & Bit(Id::Wanderer));
            result.critical += bool(completed & Bit(Id::Underdog));
            result.eliteDamage += bool(completed & Bit(Id::Dungeoneer));
            result.gold += (mastery ? 4 : 2) * bool(completed & Bit(Id::Privation));
            result.npcReduction += bool(completed & Bit(Id::Hunted));
            if (completed & Bit(Id::SlowSteady))
            {
                if (mastery)
                    ++result.controlDuration;
                else
                    ++result.armorResistance;
            }
        };

        for (uint8 index = 0; index < CampaignCount; ++index)
        {
            individual(rewards.completed[index], false);
            // Per campaign, only the highest stack tier grants its permanent bonus.
            switch (rewards.stackTiers[index])
            {
                case 1: ++result.reputation; break;
                case 2: ++result.speed; break;
                case 3: ++result.attributes; break;
                case 4: ++result.health; ++result.damageHealing; break;
                default: break;
            }
        }
        individual(rewards.mastery, true);

        // The full 1-80 rewards are separate milestones; their bonuses are cumulative.
        if (rewards.fullStackTier >= 1)
            ++result.attributes;
        if (rewards.fullStackTier >= 2)
            ++result.damageHealing;
        if (rewards.fullStackTier >= 3)
            ++result.npcReduction;
        if (rewards.fullStackTier >= 4)
        {
            ++result.attributes;
            ++result.health;
            ++result.damageHealing;
        }
        return result;
    }

    MoneyAward PlanMoney(State const& state, uint32 amount, bool earned)
    {
        return PlanMoney(state, amount, earned, CalculateBonuses(state).gold);
    }

    MoneyAward PlanMoney(State const& state, uint32 amount, bool earned, uint32 goldBonus)
    {
        MoneyAward award;
        award.remainder = state.moneyRemainder;
        if (state.corrupt || state.moneyRemainder > 3)
        {
            award.valid = false;
            return award;
        }

        uint64 const gross = earned ? uint64(amount) * (uint64(100) + goldBonus) / 100 : amount;
        if (gross > std::numeric_limits<int32>::max())
        {
            award.valid = false;
            return award;
        }

        award.gross = uint32(gross);
        award.liquid = award.gross;
        if (state.active & Bit(Id::Privation))
        {
            uint64 const quarters = gross + state.moneyRemainder;
            award.liquid = uint32(quarters / 4);
            award.remainder = uint8(quarters % 4);
            award.withheld = gross - award.liquid;
            if (state.reserve > std::numeric_limits<uint64>::max() - award.withheld)
                award.valid = false;
        }
        return award;
    }

    std::string SerializeState(State const& state)
    {
        if (!ValidState(state) || state.progress.size() > MaxExtensionEntries ||
            state.soloQuests.size() > MaxExtensionEntries)
            return {};

        std::ostringstream stream;
        stream.imbue(std::locale::classic());
        stream << 1 << ' ' << state.active << ' ' << state.revision << ' ' << state.reserve << ' '
               << uint32(state.moneyRemainder) << ' ' << uint32(state.campaign) << ' ' << state.mastery << ' '
               << uint32(state.fullStackTier) << ' ' << uint32(state.transitionPending);
        for (Campaign const& campaign : state.campaigns)
            stream << ' ' << campaign.selected << ' ' << campaign.eligible << ' ' << campaign.failed << ' '
                   << campaign.forfeited << ' ' << campaign.completed << ' ' << campaign.hunterDefeats << ' '
                   << uint32(campaign.stackTier) << ' ' << uint32(campaign.started) << ' ' << uint32(campaign.closed);

        stream << ' ' << state.progress.size();
        for (auto const& [key, value] : state.progress)
        {
            if (!ValidExtensionKey(key))
                return {};
            stream << ' ' << std::quoted(key) << ' ' << value;
        }

        stream << ' ' << state.soloQuests.size();
        for (auto const& [id, campaign] : state.soloQuests)
            stream << ' ' << id << ' ' << campaign;

        std::string text = stream.str();
        return text.size() <= MaxStateBytes ? text : std::string{};
    }

    bool DeserializeState(std::string const& text, State& state)
    {
        if (text.empty() || text.size() > MaxStateBytes)
            return false;

        std::istringstream stream(text);
        stream.imbue(std::locale::classic());
        State parsed;
        uint32 version = 0;
        if (!ReadUnsigned(stream, version) || version != 1 || !ReadMask(stream, parsed.active) ||
            !ReadUnsigned(stream, parsed.revision) || !parsed.revision || !ReadUnsigned(stream, parsed.reserve) ||
            !ReadUnsigned(stream, parsed.moneyRemainder, 3) ||
            !ReadUnsigned(stream, parsed.campaign, CampaignCount) || !ReadMask(stream, parsed.mastery) ||
            !ReadUnsigned(stream, parsed.fullStackTier, 4) || !ReadBoolean(stream, parsed.transitionPending))
            return false;

        for (Campaign& campaign : parsed.campaigns)
            if (!ReadMask(stream, campaign.selected) || !ReadMask(stream, campaign.eligible) ||
                !ReadMask(stream, campaign.failed) || !ReadMask(stream, campaign.forfeited) ||
                !ReadMask(stream, campaign.completed) || !ReadUnsigned(stream, campaign.hunterDefeats) ||
                !ReadUnsigned(stream, campaign.stackTier, 4) || !ReadBoolean(stream, campaign.started) ||
                !ReadBoolean(stream, campaign.closed))
                return false;

        uint32 entries = 0;
        if (!ReadUnsigned(stream, entries, MaxExtensionEntries))
            return false;
        for (uint32 i = 0; i < entries; ++i)
        {
            std::string key;
            uint64 value = 0;
            stream >> std::ws;
            if (stream.peek() != '"' || !(stream >> std::quoted(key)) || !ValidExtensionKey(key) ||
                !ReadUnsigned(stream, value) || !parsed.progress.emplace(std::move(key), value).second)
                return false;
        }

        if (!ReadUnsigned(stream, entries, MaxExtensionEntries))
            return false;
        for (uint32 i = 0; i < entries; ++i)
        {
            uint32 id = 0;
            uint32 campaign = 0;
            if (!ReadUnsigned(stream, id) || !id || !ReadUnsigned(stream, campaign, CampaignCount) || !campaign ||
                !parsed.soloQuests.emplace(id, campaign).second)
                return false;
        }

        stream >> std::ws;
        if (!stream.eof() || !ValidState(parsed))
            return false;

        parsed.loaded = true;
        state = std::move(parsed);
        return true;
    }
}
