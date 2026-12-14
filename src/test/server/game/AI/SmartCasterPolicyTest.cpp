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

#include "GameTime.h"
#include "SmartAI.h"
#include "SpellInfoTestHelper.h"
#include "TestCreature.h"
#include "TestMap.h"
#include "World.h"
#include "WorldMock.h"
#include "gmock/gmock.h"
#include "gtest/gtest.h"
#include <tuple>

using namespace testing;

namespace
{
class SmartCasterPolicyTest : public ::testing::Test
{
protected:
    void SetUp() override
    {
        _previousWorld = std::move(sWorld);
        auto* world = new NiceMock<WorldMock>();
        ON_CALL(*world, getIntConfig(_)).WillByDefault(Return(0));
        ON_CALL(*world, getFloatConfig(_)).WillByDefault(Return(1.0f));
        ON_CALL(*world, getBoolConfig(_)).WillByDefault(Return(false));
        static std::string emptyString;
        ON_CALL(*world, GetDataPath()).WillByDefault(ReturnRef(emptyString));
        sWorld.reset(world);

        GameTime::UpdateGameTimers();
        TestMap::EnsureDBC();
        _map = std::make_unique<TestMap>();
        _creature = std::make_unique<TestCreature>();
        _creature->SetupForCombatTest(_map.get(), 1, 50001);
        _creature->SetMaxHealth(100);
        _creature->SetHealth(100);
        _creature->SetMaxPower(POWER_MANA, 100);
        _creature->SetPower(POWER_MANA, 100, false);
        _creature->SetMaxPower(POWER_ENERGY, 100);
        _creature->SetPower(POWER_ENERGY, 100, false);
        _ai = std::make_unique<SmartAI>(_creature.get());
        _ai->GetScript()->OnInitialize(_creature.get());
        _spell = SpellInfoBuilder().WithId(50002).WithSchoolMask(SPELL_SCHOOL_MASK_FROST).BuildUnique();
        _spell->PowerType = POWER_MANA;
        _spell->ManaCost = 50;
    }

    void TearDown() override
    {
        _spell.reset();
        _ai.reset();
        _creature.reset();
        _map.reset();
        sWorld = std::move(_previousWorld);
    }

    static SmartScriptHolder MakeCastEvent(SMART_ACTION action, uint32 flags)
    {
        SmartScriptHolder event;
        // A non-timed event isolates timer activation from spell targeting and execution.
        event.event.type = SMART_EVENT_AGGRO;
        event.action.type = action;
        if (action == SMART_ACTION_CUSTOM_CAST)
            event.action.castCustom.flags = flags;
        else
            event.action.cast.castFlags = flags;
        return event;
    }

    std::unique_ptr<IWorld> _previousWorld;
    std::unique_ptr<TestMap> _map;
    std::unique_ptr<TestCreature> _creature;
    std::unique_ptr<SmartAI> _ai;
    std::unique_ptr<SpellInfo> _spell;
};

using CastTimerCase = std::tuple<SMART_ACTION, uint32, bool>;

class SmartCasterTimerTest : public SmartCasterPolicyTest, public WithParamInterface<CastTimerCase>
{
};

TEST_P(SmartCasterTimerTest, DueEventHonorsConcurrentCastPolicy)
{
    auto const [action, flags, deferred] = GetParam();
    SmartScriptHolder event = MakeCastEvent(action, flags);
    _creature->AddUnitState(UNIT_STATE_CASTING);
    ASSERT_TRUE(_creature->IsActionPreventedByCasting());

    _ai->GetScript()->UpdateTimer(event, 1);

    EXPECT_FALSE(event.runOnce);
    if (deferred)
    {
        EXPECT_FALSE(event.active);
        EXPECT_EQ(event.timer, 1200u);
        EXPECT_LT(event.priority, SmartScriptHolder::DEFAULT_PRIORITY);
        uint32 priority = event.priority;

        // Waiting again must preserve ordering and leave the occurrence unconsumed.
        _ai->GetScript()->UpdateTimer(event, 1201);
        EXPECT_EQ(event.timer, 1200u);
        EXPECT_EQ(event.priority, priority);
        EXPECT_FALSE(event.active);
        EXPECT_FALSE(event.runOnce);

        _creature->ClearUnitState(UNIT_STATE_CASTING);
        _ai->GetScript()->UpdateTimer(event, 1201);
        EXPECT_TRUE(event.active);
        EXPECT_FALSE(event.runOnce);
        EXPECT_EQ(event.priority, SmartScriptHolder::DEFAULT_PRIORITY);
    }
    else
    {
        EXPECT_TRUE(event.active);
        EXPECT_EQ(event.timer, 0u);
        EXPECT_EQ(event.priority, SmartScriptHolder::DEFAULT_PRIORITY);
    }
}

INSTANTIATE_TEST_SUITE_P(CastFlags, SmartCasterTimerTest, Values(
    CastTimerCase{SMART_ACTION_CAST, 0, true},
    CastTimerCase{SMART_ACTION_CAST, SMARTCAST_TRIGGERED, true},
    CastTimerCase{SMART_ACTION_CAST, SMARTCAST_INTERRUPT_PREVIOUS, false},
    CastTimerCase{SMART_ACTION_CAST, SMARTCAST_TRIGGERED | SMARTCAST_INTERRUPT_PREVIOUS, false},
    CastTimerCase{SMART_ACTION_CUSTOM_CAST, 0, true},
    CastTimerCase{SMART_ACTION_CUSTOM_CAST, SMARTCAST_TRIGGERED, false},
    CastTimerCase{SMART_ACTION_CUSTOM_CAST, SMARTCAST_INTERRUPT_PREVIOUS, false},
    CastTimerCase{SMART_ACTION_CUSTOM_CAST, SMARTCAST_TRIGGERED | SMARTCAST_INTERRUPT_PREVIOUS, false}));

TEST_F(SmartCasterPolicyTest, CustomCastTimerCountsDownBeforeDeferral)
{
    SmartScriptHolder event = MakeCastEvent(SMART_ACTION_CUSTOM_CAST, 0);
    event.timer = 500;
    _creature->AddUnitState(UNIT_STATE_CASTING);

    _ai->GetScript()->UpdateTimer(event, 100);

    EXPECT_EQ(event.timer, 400u);
    EXPECT_FALSE(event.active);
    EXPECT_EQ(event.priority, SmartScriptHolder::DEFAULT_PRIORITY);
}

TEST_F(SmartCasterPolicyTest, OrdinaryCooldownDoesNotPreventMainSpell)
{
    _creature->_AddCreatureSpellCooldown(_spell->Id, 0, 10000);
    ASSERT_TRUE(_creature->HasSpellCooldown(_spell->Id));

    EXPECT_FALSE(_ai->IsMainSpellPrevented(_spell.get()));
}

TEST_F(SmartCasterPolicyTest, OnlyMatchingSchoolLockPreventsMainSpell)
{
    _creature->ProhibitSpellSchool(SPELL_SCHOOL_MASK_FIRE, 10000);
    EXPECT_FALSE(_ai->IsMainSpellPrevented(_spell.get()));

    _creature->ProhibitSpellSchool(SPELL_SCHOOL_MASK_FROST, 10000);
    EXPECT_TRUE(_ai->IsMainSpellPrevented(_spell.get()));
}

TEST_F(SmartCasterPolicyTest, SilenceOnlyPreventsSpellsWithSilencePrevention)
{
    _creature->SetUnitFlag(UNIT_FLAG_SILENCED);
    _spell->PreventionType = SPELL_PREVENTION_TYPE_PACIFY;
    EXPECT_FALSE(_ai->IsMainSpellPrevented(_spell.get()));

    _spell->PreventionType = SPELL_PREVENTION_TYPE_SILENCE;
    EXPECT_TRUE(_ai->IsMainSpellPrevented(_spell.get()));
}

TEST_F(SmartCasterPolicyTest, PacifyOnlyPreventsSpellsWithPacifyPrevention)
{
    _creature->SetUnitFlag(UNIT_FLAG_PACIFIED);
    _spell->PreventionType = SPELL_PREVENTION_TYPE_SILENCE;
    EXPECT_FALSE(_ai->IsMainSpellPrevented(_spell.get()));

    _spell->PreventionType = SPELL_PREVENTION_TYPE_PACIFY;
    EXPECT_TRUE(_ai->IsMainSpellPrevented(_spell.get()));
}

TEST_F(SmartCasterPolicyTest, ExactManaCostIsEnough)
{
    _creature->SetPower(POWER_MANA, 50, false);
    EXPECT_FALSE(_ai->IsMainSpellPrevented(_spell.get()));

    _creature->SetPower(POWER_MANA, 49, false);
    EXPECT_TRUE(_ai->IsMainSpellPrevented(_spell.get()));
}

TEST_F(SmartCasterPolicyTest, EnergySpellUsesEnergyInsteadOfMana)
{
    _spell->PowerType = POWER_ENERGY;
    _creature->SetPower(POWER_MANA, 0, false);
    _creature->SetPower(POWER_ENERGY, 50, false);
    EXPECT_FALSE(_ai->IsMainSpellPrevented(_spell.get()));

    _creature->SetPower(POWER_MANA, 100, false);
    _creature->SetPower(POWER_ENERGY, 49, false);
    EXPECT_TRUE(_ai->IsMainSpellPrevented(_spell.get()));
}

TEST_F(SmartCasterPolicyTest, HealthCostMustLeaveCasterAlive)
{
    _spell->PowerType = POWER_HEALTH;
    _creature->SetHealth(50);
    EXPECT_TRUE(_ai->IsMainSpellPrevented(_spell.get()));

    _creature->SetHealth(51);
    EXPECT_FALSE(_ai->IsMainSpellPrevented(_spell.get()));
}

TEST_F(SmartCasterPolicyTest, FreeSpellNeedsNoResource)
{
    _spell->ManaCost = 0;
    _creature->SetPower(POWER_MANA, 0, false);

    EXPECT_FALSE(_ai->IsMainSpellPrevented(_spell.get()));
}

TEST_F(SmartCasterPolicyTest, CostReductionUsesCalculatedCost)
{
    _creature->SetInt32Value(UNIT_FIELD_POWER_COST_MODIFIER + SPELL_SCHOOL_FROST, -100);
    _creature->SetPower(POWER_MANA, 0, false);
    ASSERT_EQ(_spell->CalcPowerCost(_creature.get(), _spell->GetSchoolMask()), 0);

    EXPECT_FALSE(_ai->IsMainSpellPrevented(_spell.get()));
}
}
