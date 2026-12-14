#include "LevelingChallengeRules.h"
#include "gtest/gtest.h"
#include <limits>
#include <sstream>

using namespace LevelingChallenges;

namespace
{
    std::string ReplaceToken(std::string const& text, std::size_t index, std::string const& replacement)
    {
        std::istringstream source(text);
        std::ostringstream result;
        std::string token;
        std::size_t current = 0;
        while (source >> token)
        {
            if (current)
                result << ' ';
            result << (current == index ? replacement : token);
            ++current;
        }
        return result.str();
    }

    void CompleteIndividuals(State& state, uint32 mask)
    {
        for (Campaign& campaign : state.campaigns)
            campaign.completed = mask;
        state.mastery = mask;
    }
}

TEST(LevelingChallengeCampaigns, BracketBoundaries)
{
    EXPECT_EQ(CampaignForLevel(1), 0u);
    EXPECT_EQ(CampaignForLevel(59), 0u);
    EXPECT_EQ(CampaignForLevel(60), 1u);
    EXPECT_EQ(CampaignForLevel(69), 1u);
    EXPECT_EQ(CampaignForLevel(70), 2u);
    EXPECT_EQ(CampaignForLevel(79), 2u);
    EXPECT_EQ(CampaignForLevel(80), 3u);
    EXPECT_EQ(CampaignForLevel(255), 3u);
    EXPECT_EQ(Count(AllMask), 9u);
    EXPECT_EQ(Count(Bit(Id::Adversity) | Bit(Id::Hunted)), 2u);
}

TEST(LevelingChallengeAccountRewards, SeparateCharactersCannotCreateStackRewards)
{
    Rewards account;
    for (uint8 id = 0; id < uint8(Id::Count); ++id)
    {
        State character;
        for (Campaign& campaign : character.campaigns)
            campaign.completed = uint32(1) << id;
        character.mastery = uint32(1) << id;
        EXPECT_TRUE(MergeRewards(account, EarnedRewards(character)));
    }
    for (uint8 index = 0; index < CampaignCount; ++index)
    {
        EXPECT_EQ(account.completed[index], AllMask);
        EXPECT_EQ(account.stackTiers[index], 0u);
    }
    EXPECT_EQ(account.mastery, AllMask);
    EXPECT_EQ(account.fullStackTier, 0u);
    EXPECT_EQ(CalculateBonuses(account).reputation, 0u);
    EXPECT_EQ(CalculateBonuses(account).attributes, 4u);
    EXPECT_EQ(CalculateBonuses(account).health, 4u);
}

TEST(LevelingChallengeAccountRewards, SeparateBracketsCannotCreateMastery)
{
    Rewards account;
    for (uint8 index = 0; index < CampaignCount; ++index)
    {
        Rewards earned;
        earned.completed[index] = AllMask;
        earned.stackTiers[index] = 4;
        EXPECT_TRUE(MergeRewards(account, earned));
    }
    EXPECT_EQ(account.mastery, 0u);
    EXPECT_EQ(account.fullStackTier, 0u);
    EXPECT_EQ(CalculateBonuses(account).controlDuration, 0u);
    EXPECT_TRUE(ValidRewards(account));
}

TEST(LevelingChallengeAccountRewards, OnlyHighestActuallyEarnedStackIsShared)
{
    Rewards account;
    Rewards first;
    first.completed[0] = 15;
    first.stackTiers[0] = 2;
    Rewards second;
    second.completed[0] = 240;
    second.stackTiers[0] = 2;
    ASSERT_TRUE(MergeRewards(account, first));
    ASSERT_TRUE(MergeRewards(account, second));
    EXPECT_EQ(Count(account.completed[0]), 8u);
    EXPECT_EQ(account.stackTiers[0], 2u);
    EXPECT_EQ(CalculateBonuses(account).reputation, 0u);
    EXPECT_EQ(CalculateBonuses(account).speed, 3u);
    second.completed[0] = 255;
    second.stackTiers[0] = 4;
    ASSERT_TRUE(MergeRewards(account, second));
    EXPECT_EQ(account.stackTiers[0], 4u);
    EXPECT_EQ(CalculateBonuses(account).speed, 2u);
    EXPECT_EQ(CalculateBonuses(account).health, 2u);
}

TEST(LevelingChallengeAccountRewards, FullStackNeedsOneCharactersSuccessfulFullRun)
{
    Rewards account;
    for (uint32 mask : {15u, 240u})
    {
        State character;
        for (Campaign& campaign : character.campaigns)
        {
            campaign.completed = mask;
            campaign.stackTier = 2;
        }
        character.mastery = mask;
        character.fullStackTier = 2;
        ASSERT_TRUE(MergeRewards(account, EarnedRewards(character)));
    }
    EXPECT_EQ(Count(account.mastery), 8u);
    EXPECT_EQ(account.fullStackTier, 2u);
    EXPECT_EQ(CalculateBonuses(account).npcReduction, 4u);
    State complete;
    for (Campaign& campaign : complete.campaigns)
    {
        campaign.completed = 255;
        campaign.stackTier = 4;
    }
    complete.mastery = 255;
    complete.fullStackTier = 4;
    ASSERT_TRUE(MergeRewards(account, EarnedRewards(complete)));
    EXPECT_EQ(account.fullStackTier, 4u);
    EXPECT_EQ(CalculateBonuses(account).npcReduction, 5u);
}

TEST(LevelingChallengeAccountRewards, RepeatedClearsAreIdempotentAndOrderIndependent)
{
    Rewards first;
    first.completed[0] = Bit(Id::Privation);
    Rewards second;
    second.completed[1] = Bit(Id::Unfallen);
    Rewards forward;
    Rewards reverse;
    EXPECT_TRUE(MergeRewards(forward, first));
    EXPECT_TRUE(MergeRewards(forward, second));
    EXPECT_FALSE(MergeRewards(forward, first));
    EXPECT_TRUE(MergeRewards(reverse, second));
    EXPECT_TRUE(MergeRewards(reverse, first));
    EXPECT_EQ(forward, reverse);
    EXPECT_EQ(CalculateBonuses(forward).gold, 2u);
}

TEST(LevelingChallengeAccountRewards, SharingDoesNotChangeRunOrEscrow)
{
    State personal;
    ASSERT_TRUE(EnrollChallenge(personal, 1, Id::Privation));
    personal.reserve = 12345;
    personal.moneyRemainder = 2;
    personal.progress["pendingXp"] = 700;
    personal.campaigns[0].failed = Bit(Id::Hunted);
    personal.campaigns[0].selected |= Bit(Id::Hunted);
    std::string const before = SerializeState(personal);
    ASSERT_FALSE(before.empty());
    Rewards earned = EarnedRewards(personal);
    Rewards account;
    account.completed[0] = Bit(Id::Privation) | Bit(Id::Hunted);
    account.stackTiers[0] = 1;
    ASSERT_TRUE(MergeRewards(earned, account));
    EXPECT_EQ(SerializeState(personal), before);
    EXPECT_EQ(CalculateBonuses(personal).gold, 0u);
    EXPECT_EQ(CalculateBonuses(earned).gold, 2u);
    MoneyAward const award = PlanMoney(personal, 100, true, CalculateBonuses(earned).gold);
    EXPECT_EQ(award.gross, 102u);
    EXPECT_EQ(award.liquid, 26u);
    EXPECT_EQ(award.withheld, 76u);
    EXPECT_EQ(PlanMoney(personal, 100, false, CalculateBonuses(earned).gold).gross, 100u);
    EXPECT_EQ(SerializeState(personal), before);
}

TEST(LevelingChallengeAccountRewards, InvalidAndCorruptRewardsCannotSpread)
{
    Rewards account;
    Rewards invalid;
    invalid.completed[0] = AllMask + 1;
    EXPECT_FALSE(MergeRewards(account, invalid));
    invalid = {};
    invalid.stackTiers[0] = 1;
    EXPECT_FALSE(MergeRewards(account, invalid));
    invalid = {};
    invalid.mastery = Bit(Id::Unfallen);
    EXPECT_FALSE(MergeRewards(account, invalid));
    invalid = {};
    invalid.fullStackTier = 1;
    EXPECT_FALSE(MergeRewards(account, invalid));
    State corrupt;
    corrupt.corrupt = true;
    corrupt.campaigns[0].completed = AllMask;
    EXPECT_EQ(EarnedRewards(corrupt), Rewards{});
    EXPECT_EQ(account, Rewards{});
}

TEST(LevelingChallengeNPCBots, SelectedChallengesRestrictAtEveryLevel)
{
    for (Id id : {Id::Unfallen, Id::Adversity, Id::Underdog})
        for (uint16 level = 1; level <= 255; ++level)
            EXPECT_TRUE(BlocksNPCBots(Bit(id), uint8(level)));
}

TEST(LevelingChallengeNPCBots, DungeoneerStartsAtSeventeen)
{
    EXPECT_FALSE(BlocksNPCBots(Bit(Id::Dungeoneer), 1));
    EXPECT_FALSE(BlocksNPCBots(Bit(Id::Dungeoneer), 16));
    EXPECT_TRUE(BlocksNPCBots(Bit(Id::Dungeoneer), 17));
    EXPECT_TRUE(BlocksNPCBots(Bit(Id::Dungeoneer), 60));
    EXPECT_TRUE(BlocksNPCBots(Bit(Id::Dungeoneer), 70));
    EXPECT_TRUE(BlocksNPCBots(Bit(Id::Dungeoneer), 79));
}

TEST(LevelingChallengeNPCBots, OtherChallengesDoNotPreventOwningBots)
{
    uint32 mask = 0;
    for (Id id : {Id::SelfMade, Id::Wanderer, Id::Privation, Id::Hunted, Id::SlowSteady})
    {
        mask |= Bit(id);
        for (uint16 level = 1; level <= 255; ++level)
        {
            EXPECT_FALSE(BlocksNPCBots(Bit(id), uint8(level)));
            EXPECT_FALSE(BlocksNPCBots(mask, uint8(level)));
        }
    }
}

TEST(LevelingChallengeNPCBots, ActiveMaskSurvivesReloadAndControlsRelease)
{
    State state;
    ASSERT_TRUE(EnrollChallenge(state, 1, Id::Unfallen));
    ASSERT_TRUE(EnrollChallenge(state, 1, Id::Adversity));
    State restored;
    ASSERT_TRUE(DeserializeState(SerializeState(state), restored));
    EXPECT_TRUE(BlocksNPCBots(restored.active, 1));
    restored.active &= ~Bit(Id::Unfallen);
    EXPECT_TRUE(BlocksNPCBots(restored.active, 1));
    restored.active &= ~Bit(Id::Adversity);
    EXPECT_FALSE(BlocksNPCBots(restored.active, 1));
    EXPECT_FALSE(BlocksNPCBots(0, 80));
}

TEST(LevelingChallengeEnrollment, ForfeitsCanBeRetriedAtEachStartingLevelAfterGameplay)
{
    for (uint8 index = 0; index < CampaignCount; ++index)
    {
        State state;
        state.campaign = index;
        for (uint8 past = 0; past < index; ++past)
            state.campaigns[past].closed = true;
        Campaign& campaign = state.campaigns[index];
        campaign.started = true;
        campaign.selected = campaign.forfeited = Bit(Id::Privation) | Bit(Id::Wanderer);
        state.reserve = 12345;
        state.moneyRemainder = 3;
        state.progress["pendingXp"] = 789;

        ASSERT_TRUE(EnrollChallenge(state, CampaignStarts[index], Id::Privation));
        EXPECT_EQ(state.active, Bit(Id::Privation));
        EXPECT_EQ(campaign.eligible, Bit(Id::Privation));
        EXPECT_EQ(campaign.forfeited, Bit(Id::Wanderer));
        EXPECT_TRUE(campaign.started);
        EXPECT_EQ(state.reserve, 12345u);
        EXPECT_EQ(state.moneyRemainder, 3u);
        EXPECT_EQ(state.progress.at("pendingXp"), 789u);

        State restored;
        ASSERT_TRUE(DeserializeState(SerializeState(state), restored));
        EXPECT_EQ(restored.campaigns[index].eligible, Bit(Id::Privation));
        EXPECT_EQ(restored.campaigns[index].forfeited, Bit(Id::Wanderer));
    }
}

TEST(LevelingChallengeEnrollment, ForfeitsRemainLockedBeforeOrAfterTheirStartingLevel)
{
    for (uint8 index = 0; index < CampaignCount; ++index)
    {
        State state;
        state.campaign = index;
        for (uint8 past = 0; past < index; ++past)
            state.campaigns[past].closed = true;
        state.campaigns[index].selected = state.campaigns[index].forfeited = Bit(Id::SelfMade);
        std::string const before = SerializeState(state);
        ASSERT_FALSE(before.empty());
        for (uint8 level : {uint8(CampaignStarts[index] - 1), uint8(CampaignStarts[index] + 1), uint8(80)})
        {
            EXPECT_FALSE(EnrollChallenge(state, level, Id::SelfMade));
            EXPECT_EQ(SerializeState(state), before);
        }
    }
}

TEST(LevelingChallengeEnrollment, FailedChallengeStaysLockedWhileAnotherForfeitCanRetry)
{
    State state;
    Campaign& campaign = state.campaigns[0];
    campaign.selected = campaign.forfeited = Bit(Id::Unfallen) | Bit(Id::SelfMade);
    campaign.failed = Bit(Id::Unfallen);
    std::string const before = SerializeState(state);
    EXPECT_FALSE(EnrollChallenge(state, 1, Id::Unfallen));
    EXPECT_EQ(SerializeState(state), before);
    EXPECT_TRUE(EnrollChallenge(state, 1, Id::SelfMade));
    EXPECT_EQ(campaign.failed, Bit(Id::Unfallen));
    EXPECT_EQ(campaign.forfeited, Bit(Id::Unfallen));
    EXPECT_EQ(campaign.eligible, Bit(Id::SelfMade));
}

TEST(LevelingChallengeEnrollment, InvalidOrCompletedCampaignCannotBeReopened)
{
    State state;
    state.corrupt = true;
    EXPECT_FALSE(EnrollChallenge(state, 1, Id::Wanderer));
    EXPECT_EQ(state.active, 0u);
    state.corrupt = false;
    EXPECT_FALSE(EnrollChallenge(state, 1, Id::Count));
    state.campaigns[0].closed = true;
    EXPECT_FALSE(EnrollChallenge(state, 1, Id::Wanderer));
    state.campaign = CampaignCount;
    EXPECT_FALSE(EnrollChallenge(state, 80, Id::Wanderer));
    EXPECT_EQ(state.active, 0u);
}

TEST(LevelingChallengeRewards, ExactIndividualMasteryBonuses)
{
    State state;
    CompleteIndividuals(state, AllMask);
    Bonuses const bonuses = CalculateBonuses(state);
    EXPECT_EQ(bonuses.health, 4u);
    EXPECT_EQ(bonuses.attributes, 4u);
    EXPECT_EQ(bonuses.damageHealing, 4u);
    EXPECT_EQ(bonuses.speed, 8u);
    EXPECT_EQ(bonuses.critical, 4u);
    EXPECT_EQ(bonuses.eliteDamage, 4u);
    EXPECT_EQ(bonuses.gold, 10u);
    EXPECT_EQ(bonuses.npcReduction, 4u);
    EXPECT_EQ(bonuses.reputation, 0u);
}

TEST(LevelingChallengeRewards, HighestBracketTierDoesNotGrantLowerTierBuffs)
{
    State state;
    state.campaigns[0].stackTier = 4;
    state.campaigns[1].stackTier = 3;
    state.campaigns[2].stackTier = 2;
    Bonuses const bonuses = CalculateBonuses(state);
    EXPECT_EQ(bonuses.health, 1u);
    EXPECT_EQ(bonuses.damageHealing, 1u);
    EXPECT_EQ(bonuses.attributes, 1u);
    EXPECT_EQ(bonuses.speed, 1u);
    EXPECT_EQ(bonuses.reputation, 0u);
}

TEST(LevelingChallengeRewards, TwoChallengeBracketGrantsReputationOnly)
{
    State state;
    for (Campaign& campaign : state.campaigns)
        campaign.stackTier = 1;
    Bonuses const bonuses = CalculateBonuses(state);
    EXPECT_EQ(bonuses.reputation, 3u);
    EXPECT_EQ(bonuses.speed, 0u);
    EXPECT_EQ(bonuses.attributes, 0u);
}

TEST(LevelingChallengeRewards, FullJourneyMilestonesAreCumulative)
{
    State state;
    state.fullStackTier = 4;
    Bonuses const bonuses = CalculateBonuses(state);
    EXPECT_EQ(bonuses.attributes, 2u);
    EXPECT_EQ(bonuses.health, 1u);
    EXPECT_EQ(bonuses.damageHealing, 2u);
    EXPECT_EQ(bonuses.npcReduction, 1u);
    EXPECT_EQ(bonuses.speed, 0u);
    EXPECT_EQ(bonuses.reputation, 0u);
}

TEST(LevelingChallengeRewards, EightfoldFullJourneyTotals)
{
    State state;
    CompleteIndividuals(state, AllMask);
    for (Campaign& campaign : state.campaigns)
        campaign.stackTier = 4;
    state.fullStackTier = 4;
    Bonuses const bonuses = CalculateBonuses(state);
    EXPECT_EQ(bonuses.health, 8u);
    EXPECT_EQ(bonuses.attributes, 6u);
    EXPECT_EQ(bonuses.damageHealing, 9u);
    EXPECT_EQ(bonuses.speed, 8u);
    EXPECT_EQ(bonuses.npcReduction, 5u);
    EXPECT_EQ(bonuses.gold, 10u);
}

TEST(LevelingChallengeRewards, DisablingOathsPreservesEarnedBonuses)
{
    State state;
    CompleteIndividuals(state, AllMask);
    state.active = AllMask;
    Bonuses const enabled = CalculateBonuses(state);
    state.active = 0;
    EXPECT_EQ(CalculateBonuses(state).health, enabled.health);
    EXPECT_EQ(CalculateBonuses(state).gold, enabled.gold);
    EXPECT_EQ(CalculateBonuses(state).damageHealing, enabled.damageHealing);
}

TEST(LevelingChallengeMoney, QuarterPayoutIncludesOrdinaryVendorIncome)
{
    State state;
    state.active = Bit(Id::Privation);
    MoneyAward const award = PlanMoney(state, 10000, true);
    ASSERT_TRUE(award.valid);
    EXPECT_EQ(award.gross, 10000u);
    EXPECT_EQ(award.liquid, 2500u);
    EXPECT_EQ(award.withheld, 7500u);
    EXPECT_EQ(award.remainder, 0u);
}

TEST(LevelingChallengeMoney, FourCopperAwardsPreserveQuarterRounding)
{
    State state;
    state.active = Bit(Id::Privation);
    uint32 cash = 0;
    for (uint32 i = 0; i < 4; ++i)
    {
        MoneyAward const award = PlanMoney(state, 1, true);
        ASSERT_TRUE(award.valid);
        cash += award.liquid;
        state.reserve += award.withheld;
        state.moneyRemainder = award.remainder;
    }
    EXPECT_EQ(cash, 1u);
    EXPECT_EQ(state.reserve, 3u);
    EXPECT_EQ(state.moneyRemainder, 0u);
}

TEST(LevelingChallengeMoney, EarnedBonusesPrecedeWithholding)
{
    State state;
    CompleteIndividuals(state, Bit(Id::Privation));
    state.active = Bit(Id::Privation);
    MoneyAward const award = PlanMoney(state, 10000, true);
    ASSERT_TRUE(award.valid);
    EXPECT_EQ(award.gross, 11000u);
    EXPECT_EQ(award.liquid, 2750u);
    EXPECT_EQ(award.withheld, 8250u);
}

TEST(LevelingChallengeMoney, TransferredMoneyNeverEarnsBonus)
{
    State state;
    CompleteIndividuals(state, Bit(Id::Privation));
    state.active = Bit(Id::Privation);
    MoneyAward const award = PlanMoney(state, 10000, false);
    ASSERT_TRUE(award.valid);
    EXPECT_EQ(award.gross, 10000u);
    EXPECT_EQ(award.liquid, 2500u);
    EXPECT_EQ(award.withheld, 7500u);
    state.active = 0;
    EXPECT_EQ(PlanMoney(state, 10000, false).liquid, 10000u);
}

TEST(LevelingChallengeMoney, PreviewNeverMutatesReserveOrCarry)
{
    State state;
    state.active = Bit(Id::Privation);
    state.campaigns[0].selected = state.active;
    state.reserve = 54321;
    state.moneyRemainder = 3;
    std::string const before = SerializeState(state);
    for (uint32 i = 0; i < 1000; ++i)
        EXPECT_TRUE(PlanMoney(state, 1, true).valid);
    EXPECT_EQ(SerializeState(state), before);
}

TEST(LevelingChallengeMoney, ConservationAcrossMixedSmallAndLargeAwards)
{
    State state;
    state.active = Bit(Id::Privation);
    uint64 gross = 0;
    uint64 cash = 0;
    for (uint32 i = 1; i <= 10000; ++i)
    {
        uint32 const amount = (i * 7919) % 100001;
        MoneyAward const award = PlanMoney(state, amount, true);
        ASSERT_TRUE(award.valid);
        gross += amount;
        cash += award.liquid;
        state.reserve += award.withheld;
        state.moneyRemainder = award.remainder;
        EXPECT_EQ(cash + state.reserve, gross);
    }
    EXPECT_EQ(cash, gross / 4);
    EXPECT_EQ(state.moneyRemainder, gross % 4);
}

TEST(LevelingChallengeMoney, GrossBuybackPriceCannotFarmGoldBonuses)
{
    State state;
    CompleteIndividuals(state, Bit(Id::Privation));
    state.active = Bit(Id::Privation);
    uint64 wallet = 1000000;
    for (uint32 i = 0; i < 1000; ++i)
    {
        MoneyAward const award = PlanMoney(state, 100, true);
        ASSERT_TRUE(award.valid);
        wallet += award.liquid;
        state.reserve += award.withheld;
        state.moneyRemainder = award.remainder;
        ASSERT_GE(wallet, award.gross);
        wallet -= award.gross;
        EXPECT_EQ(wallet + state.reserve, 1000000u);
    }
}

TEST(LevelingChallengeMoney, OverflowAndCorruptionFailWithoutStateMutation)
{
    State state;
    state.active = Bit(Id::Privation);
    state.campaigns[0].selected = state.active;
    state.reserve = std::numeric_limits<uint64>::max() - 2;
    std::string const before = SerializeState(state);
    EXPECT_FALSE(PlanMoney(state, 100, true).valid);
    EXPECT_EQ(SerializeState(state), before);
    EXPECT_FALSE(PlanMoney(state, uint32(std::numeric_limits<int32>::max()) + 1, false).valid);
    state.moneyRemainder = 4;
    EXPECT_FALSE(PlanMoney(state, 10, true).valid);
    state.moneyRemainder = 0;
    state.corrupt = true;
    EXPECT_FALSE(PlanMoney(state, 10, true).valid);
}

TEST(LevelingChallengeMoney, SignedNativeMaximumIsHandledWithoutWrapping)
{
    State state;
    state.active = Bit(Id::Privation);
    MoneyAward const award = PlanMoney(state, std::numeric_limits<int32>::max(), false);
    ASSERT_TRUE(award.valid);
    EXPECT_EQ(award.gross, 2147483647u);
    EXPECT_EQ(award.liquid, 536870911u);
    EXPECT_EQ(award.withheld, 1610612736u);
    CompleteIndividuals(state, Bit(Id::Privation));
    EXPECT_FALSE(PlanMoney(state, std::numeric_limits<int32>::max(), true).valid);
}

TEST(LevelingChallengePersistence, CompleteRoundTripPreservesFutureExtensionsAndReserve)
{
    State before;
    before.active = Bit(Id::SelfMade) | Bit(Id::Privation);
    before.revision = 900;
    before.reserve = std::numeric_limits<uint64>::max() - 9;
    before.moneyRemainder = 3;
    before.campaign = 2;
    before.transitionPending = true;
    before.campaigns[0] = {AllMask, 0, 0, 0, AllMask, 1, 4, true, true};
    uint32 const secondCompleted = AllMask & ~(Bit(Id::Hunted) | Bit(Id::Adversity));
    before.campaigns[1] = {AllMask, 0, Bit(Id::Hunted), Bit(Id::Adversity), secondCompleted, 2, 3, true, true};
    before.campaigns[2] = {before.active, before.active, 0, 0, 0, 0, 0, false, false};
    before.progress["future.quoted \"counter\"\\path"] = std::numeric_limits<uint64>::max();
    before.progress["pendingXP"] = 456789;
    before.soloQuests[12345] = 1;
    before.soloQuests[67890] = 3;
    before.naturalLevel = true;
    before.replayingPending = true;
    before.hunterGuid = 1234567;
    std::string const payload = SerializeState(before);
    State after;
    ASSERT_TRUE(DeserializeState(payload, after));
    EXPECT_EQ(SerializeState(after), payload);
    EXPECT_EQ(after.reserve, before.reserve);
    EXPECT_EQ(after.progress, before.progress);
    EXPECT_EQ(after.soloQuests, before.soloQuests);
    EXPECT_TRUE(after.loaded);
    EXPECT_FALSE(after.naturalLevel);
    EXPECT_FALSE(after.replayingPending);
    EXPECT_EQ(after.hunterGuid, 0u);
    before.campaign = CampaignCount;
    before.active = 0;
    before.transitionPending = false;
    before.campaigns[2].completed = before.campaigns[2].eligible;
    before.campaigns[2].eligible = 0;
    before.campaigns[2].started = true;
    before.campaigns[2].closed = true;
    before.campaigns[2].stackTier = 1;
    before.mastery = before.campaigns[2].completed & secondCompleted;
    before.fullStackTier = 1;
    ASSERT_TRUE(DeserializeState(SerializeState(before), after));
    EXPECT_EQ(after.campaign, CampaignCount);
    EXPECT_EQ(after.reserve, before.reserve);
}

TEST(LevelingChallengePersistence, RelogRetainsFractionalPayoutAndNoDuplicateRewards)
{
    State state;
    state.campaign = 2;
    state.active = Bit(Id::Privation);
    state.campaigns[0] = {Bit(Id::Unfallen), 0, 0, 0, Bit(Id::Unfallen), 0, 0, true, true};
    state.campaigns[1] = state.campaigns[0];
    state.campaigns[2].selected = state.active;
    for (uint32 i = 0; i < 3; ++i)
    {
        MoneyAward const award = PlanMoney(state, 1, true);
        state.reserve += award.withheld;
        state.moneyRemainder = award.remainder;
    }
    State after;
    ASSERT_TRUE(DeserializeState(SerializeState(state), after));
    MoneyAward const last = PlanMoney(after, 1, true);
    EXPECT_EQ(last.liquid, 1u);
    EXPECT_EQ(after.reserve + last.withheld, 3u);
    EXPECT_EQ(CalculateBonuses(after).health, 2u);
    EXPECT_EQ(CalculateBonuses(after).health, 2u);
}

TEST(LevelingChallengePersistence, InvalidScalarFieldsDoNotOverwriteExistingState)
{
    State destination;
    destination.reserve = 987654321;
    destination.progress["preserved"] = 55;
    std::string const original = SerializeState(destination);
    std::string const blank = SerializeState(State{});
    for (auto const& [index, token] : std::vector<std::pair<std::size_t, std::string>>{
        {0, "2"}, {0, "-1"}, {1, "512"}, {2, "0"}, {2, "4294967296"}, {3, "-1"},
        {3, "18446744073709551616"}, {4, "4"}, {5, "4"}, {6, "512"}, {7, "5"}, {8, "2"},
        {9, "512"}, {15, "5"}, {16, "2"}, {17, "2"}, {36, "4097"}, {37, "4097"},
        {2, "+1"}, {2, "1.0"}, {2, "1junk"}})
    {
        EXPECT_FALSE(DeserializeState(ReplaceToken(blank, index, token), destination)) << index << ' ' << token;
        EXPECT_EQ(SerializeState(destination), original);
    }
}

TEST(LevelingChallengePersistence, TruncationTrailingDataAndOversizedPayloadsAreRejected)
{
    State state;
    std::string const payload = SerializeState(state);
    EXPECT_FALSE(DeserializeState("", state));
    EXPECT_FALSE(DeserializeState(payload.substr(0, payload.size() - 2), state));
    EXPECT_FALSE(DeserializeState(payload + " trailing", state));
    EXPECT_FALSE(DeserializeState(std::string(1024 * 1024 + 1, '0'), state));
    EXPECT_TRUE(DeserializeState(payload + " \n\t", state));
}

TEST(LevelingChallengePersistence, DuplicateOrUnquotedExtensionKeysAreRejected)
{
    std::string const payload = SerializeState(State{});
    std::string const prefix = payload.substr(0, payload.size() - 3);
    State state;
    EXPECT_FALSE(DeserializeState(prefix + "2 \"same\" 1 \"same\" 2 0", state));
    EXPECT_FALSE(DeserializeState(prefix + "1 unquoted 1 0", state));
    EXPECT_FALSE(DeserializeState(prefix + "1 \"\" 1 0", state));
    EXPECT_FALSE(DeserializeState(prefix + "1 \"" + std::string(129, 'x') + "\" 1 0", state));
    EXPECT_FALSE(DeserializeState(prefix + "1 \"line\nbreak\" 1 0", state));
}

TEST(LevelingChallengePersistence, InvalidSoloQuestEntriesAreRejected)
{
    std::string const payload = SerializeState(State{});
    std::string const prefix = payload.substr(0, payload.size() - 1);
    State state;
    EXPECT_FALSE(DeserializeState(prefix + "2 123 1 123 1", state));
    EXPECT_FALSE(DeserializeState(prefix + "1 0 0", state));
    EXPECT_FALSE(DeserializeState(prefix + "1 123 0", state));
    EXPECT_FALSE(DeserializeState(prefix + "1 123 4", state));
    ASSERT_TRUE(DeserializeState(prefix + "1 123 3", state));
    EXPECT_EQ(state.soloQuests.at(123), 3u);
}

TEST(LevelingChallengePersistence, InconsistentRewardsAndCampaignHistoryAreRejected)
{
    State destination;
    destination.reserve = 54321;
    std::string const preserved = SerializeState(destination);
    std::string const blank = SerializeState(State{});
    for (auto const& [index, token] : std::vector<std::pair<std::size_t, std::string>>{
        {6, "1"}, {7, "1"}, {10, "1"}, {13, "1"}, {15, "1"}, {17, "1"}, {5, "1"}, {1, "1"}})
    {
        EXPECT_FALSE(DeserializeState(ReplaceToken(blank, index, token), destination)) << index;
        EXPECT_EQ(SerializeState(destination), preserved);
    }
    State completed;
    completed.campaign = CampaignCount;
    for (Campaign& campaign : completed.campaigns)
        campaign = {AllMask, 0, 0, 0, AllMask, 0, 4, true, true};
    completed.mastery = AllMask;
    completed.fullStackTier = 4;
    std::string const valid = SerializeState(completed);
    ASSERT_FALSE(valid.empty());
    ASSERT_TRUE(DeserializeState(valid, destination));
    for (auto const& [index, token] : std::vector<std::pair<std::size_t, std::string>>{
        {6, "0"}, {7, "3"}, {10, "1"}, {11, "1"}, {12, "1"}, {15, "3"}, {17, "0"}})
        EXPECT_FALSE(DeserializeState(ReplaceToken(valid, index, token), destination)) << index;
    completed.campaigns[0].stackTier = 3;
    EXPECT_TRUE(SerializeState(completed).empty());
}

TEST(LevelingChallengePersistence, SerializerRefusesUnboundedExtensions)
{
    State state;
    state.progress[std::string(129, 'x')] = 1;
    EXPECT_TRUE(SerializeState(state).empty());
    state.progress.clear();
    for (uint32 i = 0; i < 4097; ++i)
        state.progress[std::to_string(i)] = i;
    EXPECT_TRUE(SerializeState(state).empty());
}

TEST(LevelingChallengeExperience, FinalReductionIncludesRestedAndFractionalCarry)
{
    auto const rested = PlanExperience(300, 300, 0);
    EXPECT_EQ(rested.base + rested.bonus, 198u);
    EXPECT_EQ(PlanExperience(900, 0, 0).base, 297u);
    uint8 carry = 0;
    uint32 sum = 0;
    for (uint32 i = 0; i < 100; ++i)
    {
        auto const award = PlanExperience(1, 0, carry);
        sum += award.base + award.bonus;
        carry = award.remainder;
    }
    EXPECT_EQ(sum, 33u);
    EXPECT_EQ(carry, 0u);
}

TEST(LevelingChallengeExperience, LargeAwardsDoNotOverflowAndCarryPersists)
{
    auto const award = PlanExperience(std::numeric_limits<uint32>::max(), std::numeric_limits<uint32>::max(), 99);
    EXPECT_EQ(uint64(award.base) + award.bonus, (uint64(std::numeric_limits<uint32>::max()) * 2 * 33 + 99) / 100);
    State state;
    state.progress["slowXpRemainder"] = 99;
    State restored;
    ASSERT_TRUE(DeserializeState(SerializeState(state), restored));
    EXPECT_EQ(restored.progress["slowXpRemainder"], 99u);
}

TEST(LevelingChallengeRewards, SlowSteadyEnduranceIsSeparateFromMastery)
{
    State state;
    CompleteIndividuals(state, Bit(Id::SlowSteady));
    auto const bonuses = CalculateBonuses(state);
    EXPECT_EQ(bonuses.armorResistance, 3u);
    EXPECT_EQ(bonuses.controlDuration, 1u);
    EXPECT_EQ(bonuses.health, 0u);
    EXPECT_EQ(bonuses.gold, 0u);
}
