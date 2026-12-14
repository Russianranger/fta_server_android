/*
 * This file is part of the AzerothCore Project. See AUTHORS file for Copyright information
 *
 * This program is free software; you can redistribute it and/or modify it under
 * the terms of the GNU General Public License as published by the Free Software
 * Foundation; either version 2 of the License, or (at your option) any later version.
 *
 * This program is distributed in the hope that it will be useful, but WITHOUT
 * ANY WARRANTY; without even the implied warranty of MERCHANTABILITY or FITNESS
 * FOR A PARTICULAR PURPOSE. See the GNU General Public License for more details.
 *
 * You should have received a copy of the GNU General Public License along with
 * this program. If not, see <http://www.gnu.org/licenses/>.
 */

#include "CreatureAI.h"
#include "TargetedMovementGenerator.h"
#include "TestCreature.h"
#include "TestMap.h"
#include "World.h"
#include "WorldMock.h"
#include "gmock/gmock.h"
#include "gtest/gtest.h"

using namespace testing;

namespace
{
class ChaseTestCreature : public TestCreature
{
public:
    // Isolate movement recovery from combat entry and threat selection.
    void SetTestVictim(Unit* target) { m_attacking = target; }
};

class ChaseReachabilityTest : public ::testing::Test
{
protected:
    void SetUp() override
    {
        _previousWorld = std::move(sWorld);
        _world = new NiceMock<WorldMock>();
        ON_CALL(*_world, getIntConfig(_)).WillByDefault(Return(0));
        ON_CALL(*_world, getFloatConfig(_)).WillByDefault(Return(1.0f));
        ON_CALL(*_world, getBoolConfig(_)).WillByDefault(Return(false));
        static std::string emptyString;
        ON_CALL(*_world, GetDataPath()).WillByDefault(ReturnRef(emptyString));
        sWorld.reset(_world);

        TestMap::EnsureDBC();
        _map = std::make_unique<TestMap>();
        _owner = std::make_unique<ChaseTestCreature>();
        _target = std::make_unique<TestCreature>();
        _owner->SetupForCombatTest(_map.get(), 1, 50001);
        _target->SetupForCombatTest(_map.get(), 2, 50002);
        _owner->SetFloatValue(UNIT_FIELD_COMBATREACH, 1.5f);
        _target->SetFloatValue(UNIT_FIELD_COMBATREACH, 1.5f);
        _owner->Relocate(0.0f, 0.0f, 0.0f);
        _target->Relocate(2.0f, 0.0f, 0.0f);
        _owner->SetAI(new CreatureAI(_owner.get()));
        _owner->SetTestVictim(_target.get());
    }

    void TearDown() override
    {
        _chase.reset();
        _owner->SetTestVictim(nullptr);
        _owner.reset();
        _target.reset();
        _map.reset();
        sWorld = std::move(_previousWorld);
    }

    void StartChase(Optional<ChaseRange> range = {})
    {
        _chase = std::make_unique<ChaseMovementGenerator<Creature>>(_target.get(), range);
        _chase->DoInitialize(_owner.get());
        ASSERT_TRUE(_chase->DoUpdate(_owner.get(), 400));
    }

    void MarkUnreachable()
    {
        _owner->SetCannotReachTarget(_target->GetGUID());
        _owner->GetCombatManager().Update(6000);
        ASSERT_TRUE(_owner->IsEvadingAttacks());
        ASSERT_TRUE(_owner->IsNotReachableAndNeedRegen());
    }

    void ExpectRecovered()
    {
        EXPECT_FALSE(_owner->CanNotReachTarget());
        EXPECT_FALSE(_owner->IsEvadingAttacks());
        EXPECT_FALSE(_owner->IsNotReachableAndNeedRegen());
        EXPECT_FALSE(_owner->GetCombatManager().IsInEvadeMode());
        EXPECT_EQ(_owner->GetVictim(), _target.get());
    }

    std::unique_ptr<IWorld> _previousWorld;
    NiceMock<WorldMock>* _world = nullptr;
    std::unique_ptr<TestMap> _map;
    std::unique_ptr<ChaseTestCreature> _owner;
    std::unique_ptr<TestCreature> _target;
    std::unique_ptr<ChaseMovementGenerator<Creature>> _chase;
};

TEST_F(ChaseReachabilityTest, StationaryMeleeTargetClearsStaleEvadeAndRegen)
{
    StartChase();
    MarkUnreachable();

    // No new spline or target movement is needed to recover.
    ASSERT_TRUE(_chase->DoUpdate(_owner.get(), 400));
    ExpectRecovered();
}

TEST_F(ChaseReachabilityTest, StationaryRangedTargetClearsStaleEvadeAndRegen)
{
    _target->Relocate(18.0f, 0.0f, 0.0f);
    StartChase(ChaseRange(20.0f));
    MarkUnreachable();

    ASSERT_TRUE(_chase->DoUpdate(_owner.get(), 400));
    ExpectRecovered();
}

TEST_F(ChaseReachabilityTest, ReachableTargetRecoversWhileCombatMovementIsPaused)
{
    StartChase();
    _owner->AddUnitState(UNIT_STATE_NO_COMBAT_MOVEMENT);
    MarkUnreachable();

    ASSERT_TRUE(_chase->DoUpdate(_owner.get(), 400));
    ExpectRecovered();
    EXPECT_TRUE(_owner->HasUnitState(UNIT_STATE_NO_COMBAT_MOVEMENT));
}

TEST_F(ChaseReachabilityTest, DistantTargetRemainsUnreachable)
{
    StartChase();
    _owner->AddUnitState(UNIT_STATE_NO_COMBAT_MOVEMENT);
    _target->Relocate(30.0f, 0.0f, 0.0f);
    MarkUnreachable();

    ASSERT_TRUE(_chase->DoUpdate(_owner.get(), 400));
    EXPECT_TRUE(_owner->CanNotReachTarget());
}

TEST_F(ChaseReachabilityTest, VerticalSeparationRemainsUnreachable)
{
    StartChase();
    _owner->AddUnitState(UNIT_STATE_NO_COMBAT_MOVEMENT);
    _target->Relocate(2.0f, 0.0f, 30.0f);
    MarkUnreachable();

    ASSERT_TRUE(_chase->DoUpdate(_owner.get(), 400));
    EXPECT_TRUE(_owner->CanNotReachTarget());
}

TEST_F(ChaseReachabilityTest, DifferentPhaseRemainsUnreachable)
{
    StartChase();
    _owner->AddUnitState(UNIT_STATE_NO_COMBAT_MOVEMENT);
    _target->SetPhase(2);
    MarkUnreachable();

    ASSERT_TRUE(_chase->DoUpdate(_owner.get(), 400));
    EXPECT_TRUE(_owner->CanNotReachTarget());
}

TEST_F(ChaseReachabilityTest, HomeEvadeIsNotCancelled)
{
    StartChase();
    _owner->AddUnitState(UNIT_STATE_NO_COMBAT_MOVEMENT | UNIT_STATE_EVADE);
    MarkUnreachable();

    ASSERT_TRUE(_chase->DoUpdate(_owner.get(), 400));
    EXPECT_TRUE(_owner->CanNotReachTarget());
    EXPECT_TRUE(_owner->IsInEvadeMode());
}

TEST_F(ChaseReachabilityTest, FailedRepositionWithinMeleeRangeDoesNotStartEvade)
{
    StartChase();
    // TestMap has no navmesh. Strict pathing rejects the generated shortcut,
    // giving us a deterministic failed movement request without map data.
    ON_CALL(*_world, getBoolConfig(CONFIG_CREATURE_CHASE_STRICT_PATHING)).WillByDefault(Return(true));

    _chase->DistanceYourself(_owner.get(), 10.0f);
    ExpectRecovered();
}

TEST_F(ChaseReachabilityTest, FailedPathOutsideCombatRangeStillStartsEvade)
{
    StartChase();
    ON_CALL(*_world, getBoolConfig(CONFIG_CREATURE_CHASE_STRICT_PATHING)).WillByDefault(Return(true));
    _target->Relocate(30.0f, 0.0f, 0.0f);

    _chase->DistanceYourself(_owner.get(), 10.0f);
    EXPECT_EQ(_owner->GetCannotReachTarget(), _target->GetGUID());
    EXPECT_TRUE(_owner->GetCombatManager().IsInEvadeMode());
}

TEST_F(ChaseReachabilityTest, FailedRepositionWithinRangedCombatRangeDoesNotStartEvade)
{
    _target->Relocate(18.0f, 0.0f, 0.0f);
    StartChase(ChaseRange(20.0f));
    ON_CALL(*_world, getBoolConfig(CONFIG_CREATURE_CHASE_STRICT_PATHING)).WillByDefault(Return(true));

    _chase->DistanceYourself(_owner.get(), 30.0f);
    ExpectRecovered();
}
}
