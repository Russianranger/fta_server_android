#include "SpellChargeState.h"
#include "gtest/gtest.h"

TEST(SpellChargeState, SecondCastDoesNotRestartFirstRecovery)
{
    SpellChargeState charges;
    EXPECT_EQ(charges.Available(0), 2);
    ASSERT_TRUE(charges.Consume(0, 4000));
    EXPECT_EQ(charges.Available(1500), 1);
    ASSERT_TRUE(charges.Consume(1500, 4000));
    EXPECT_EQ(charges.Cooldown(1500), 2500);
    EXPECT_FALSE(charges.Consume(3000, 4000));
    EXPECT_EQ(charges.Available(3999), 0);
    EXPECT_EQ(charges.Available(4000), 1);
    EXPECT_EQ(charges.Available(5499), 1);
    EXPECT_EQ(charges.Available(5500), 2);
}

TEST(SpellChargeState, SpendingRecoveredChargePreservesOtherRecovery)
{
    SpellChargeState charges;
    charges.Consume(0, 4000);
    charges.Consume(1500, 4000);
    ASSERT_TRUE(charges.Consume(4500, 4000));
    EXPECT_EQ(charges.Cooldown(4500), 1000);
    EXPECT_EQ(charges.Available(5500), 1);
    EXPECT_EQ(charges.Available(8499), 1);
    EXPECT_EQ(charges.Available(8500), 2);
}

TEST(SpellChargeState, EachChargeKeepsItsModifiedDuration)
{
    SpellChargeState charges;
    charges.Consume(0, 4000);
    charges.Consume(1500, 3000);
    EXPECT_EQ(charges.Available(4000), 1);
    EXPECT_EQ(charges.Available(4499), 1);
    EXPECT_EQ(charges.Available(4500), 2);
}

TEST(SpellChargeState, OfflineRecoveryAndReset)
{
    SpellChargeState charges;
    ASSERT_TRUE(charges.Restore(4000, 4000));
    ASSERT_TRUE(charges.Restore(8000, 4000));
    EXPECT_FALSE(charges.Restore(12000, 4000));
    EXPECT_TRUE(charges.Update(5000));
    EXPECT_EQ(charges.Available(5000), 1);
    EXPECT_EQ(charges.Recoveries().front().End, 8000);
    charges.Reset();
    EXPECT_EQ(charges.Available(5000), 2);
}

TEST(SpellChargeState, ReductionAdvancesEachTimerAndLongUptimeDoesNotWrap)
{
    int64_t now = 5000000000;
    SpellChargeState charges;
    charges.Consume(now, 4000);
    charges.Consume(now + 1500, 4000);
    charges.Modify(now + 1500, -1000);
    EXPECT_EQ(charges.Cooldown(now + 1500), 1500);
    EXPECT_EQ(charges.Available(now + 3000), 1);
    EXPECT_EQ(charges.Available(now + 4499), 1);
    EXPECT_EQ(charges.Available(now + 4500), 2);
}

TEST(SpellChargeState, ConfigurableThreeChargesKeepEachDurationAndSortDeadlines)
{
    SpellChargeState charges(3);
    EXPECT_EQ(charges.MaxCharges(), 3);
    EXPECT_EQ(charges.Available(0), 3);
    ASSERT_TRUE(charges.Consume(0, 6000));
    ASSERT_TRUE(charges.Consume(1500, 4000));
    ASSERT_TRUE(charges.Consume(3000, 8000));
    EXPECT_FALSE(charges.Consume(4500, 6000));
    EXPECT_EQ(charges.Cooldown(4500), 1000);
    EXPECT_EQ(charges.Recoveries().front().Duration, 4000);
    EXPECT_EQ(charges.Available(5500), 1);
    EXPECT_EQ(charges.Available(6000), 2);
    EXPECT_EQ(charges.Available(11000), 3);
}

TEST(SpellChargeState, SeparateSpellsDoNotShareRecovery)
{
    SpellChargeState first(3);
    SpellChargeState second(2);
    first.Consume(0, 6000);
    second.Consume(1000, 15000);
    second.Consume(2500, 15000);
    EXPECT_EQ(first.Available(3000), 2);
    EXPECT_EQ(second.Cooldown(3000), 13000);
    first.Reset();
    EXPECT_EQ(first.Available(3000), 3);
    EXPECT_EQ(second.Available(3000), 0);
}

TEST(SpellChargeState, CapacityChangeLimitsRestoredTimers)
{
    SpellChargeState charges(1);
    ASSERT_TRUE(charges.Restore(6000, 6000));
    EXPECT_FALSE(charges.Restore(12000, 6000));
    EXPECT_EQ(charges.Available(0), 0);
    EXPECT_TRUE(charges.Update(6000));
    EXPECT_EQ(charges.Available(6000), 1);
}

TEST(SpellChargeState, GrapplingHookReturnsAtThirtyThirtyThreeAndThirtySixSeconds)
{
    SpellChargeState charges(3);
    ASSERT_TRUE(charges.Consume(0, 30000));
    ASSERT_TRUE(charges.Consume(3000, 30000));
    ASSERT_TRUE(charges.Consume(6000, 30000));
    EXPECT_FALSE(charges.Consume(6001, 30000));
    EXPECT_EQ(charges.Cooldown(6000), 24000);
    EXPECT_EQ(charges.Available(29999), 0);
    EXPECT_EQ(charges.Available(30000), 1);
    EXPECT_EQ(charges.Cooldown(30000), 0);
    EXPECT_EQ(charges.Available(32999), 1);
    EXPECT_EQ(charges.Available(33000), 2);
    EXPECT_EQ(charges.Available(35999), 2);
    EXPECT_EQ(charges.Available(36000), 3);
}

TEST(SpellChargeState, SimultaneousDeadlinesSurviveRestoreAndReturnTogether)
{
    SpellChargeState charges(3);
    ASSERT_TRUE(charges.Restore(36000, 30000));
    ASSERT_TRUE(charges.Restore(30000, 30000));
    ASSERT_TRUE(charges.Restore(30000, 27000));
    EXPECT_EQ(charges.Cooldown(6000), 24000);
    EXPECT_TRUE(charges.Update(30000));
    EXPECT_EQ(charges.Available(30000), 2);
    ASSERT_EQ(charges.Recoveries().size(), 1);
    EXPECT_EQ(charges.Recoveries().front().End, 36000);
}

TEST(SpellChargeState, SavedIndependentDeadlinesPreserveOfflineProgress)
{
    SpellChargeState beforeLogout(3);
    beforeLogout.Consume(0, 30000);
    beforeLogout.Consume(3000, 30000);
    beforeLogout.Consume(6000, 30000);
    SpellChargeState afterLogin(3);
    // Login at t=31s with a new monotonic-clock origin. The save stores wall-clock deadlines.
    for (auto const& recovery : beforeLogout.Recoveries())
        if (recovery.End > 31000)
            ASSERT_TRUE(afterLogin.Restore(recovery.End - 31000, recovery.Duration));
    EXPECT_EQ(afterLogin.Available(0), 1);
    EXPECT_EQ(afterLogin.Available(2000), 2);
    EXPECT_EQ(afterLogin.Available(5000), 3);
}

TEST(SpellChargeState, ZeroRecoveryDoesNotSpendChargeAndResetClearsAllTimers)
{
    SpellChargeState charges(3);
    EXPECT_TRUE(charges.Consume(0, 0));
    EXPECT_EQ(charges.Available(0), 3);
    charges.Consume(0, 30000);
    charges.Consume(3000, 30000);
    charges.Reset();
    EXPECT_EQ(charges.Available(3000), 3);
    EXPECT_TRUE(charges.Recoveries().empty());
}
