#include "regression_stubs.h"
#include "SharedProfessions.cpp"
#include "fixture_data.h"

#include <iostream>

namespace
{
    unsigned checks = 0;

    void Check(bool condition, char const* message)
    {
        ++checks;
        if (!condition)
            throw std::runtime_error(message);
    }

    void Reset()
    {
        CharacterDatabase.skills.clear();
        CharacterDatabase.spells.clear();
        enabled = true;
        syncSecondary = true;
        syncingPlayers.clear();
#ifndef EXPECT_OLD
        pendingSyncPlayers.clear();
#endif
    }

    uint32 RankSpell(uint32 skill, uint16 step)
    {
        for (auto const& [spell, rank] : fixtureSpellMgr.ranks)
            if (rank.skill == skill && rank.step == step)
                return spell;
        throw std::runtime_error("Fixture is missing a profession rank");
    }

    void Train(Player& player, uint32 skill, uint16 step)
    {
        player.learnSpell(RankSpell(skill, step));
        // Native trainer effect 36 teaches the spell; effect 44 then writes the trainer's tier/cap.
        player.SetSkill(static_cast<uint16>(skill), step, player.GetPureSkillValue(skill), step * 75);
    }

    void AssertSkill(Player const& player, uint32 skill, uint16 value, uint16 step)
    {
        Check(player.GetPureSkillValue(skill) == value, "Wrong base skill value");
        Check(player.GetSkillStep(skill) == step, "Wrong profession tier");
        Check(player.GetPureMaxSkillValue(skill) == step * 75, "Wrong profession cap");
        Check(player.HasActiveSpell(RankSpell(skill, step)), "Matching profession spell is not active");
    }
} // namespace

int main()
{
    try
    {
        LoadFixtureData();
        SharedProfessionsPlayerScript script;
        fixtureScript = &script;

        Reset();
        {
            Player player(1);
            CharacterDatabase.skills[{1, 393}] = {2, 146, 150};
            CharacterDatabase.spells[1] = {8613, 8617};
            Train(player, 393, 1);
#ifdef EXPECT_OLD
            Check(player.GetPureSkillValue(393) == 146 && player.GetPureMaxSkillValue(393) == 75,
                  "Original module did not reproduce the reported 146/75 trainer overwrite");
            std::cout << "PASS: original production module reproduces 146 / 75 after trainer effects\n";
            return 0;
#else
            Check(player.m_Events.callbacks.size() == 1, "Training hooks must coalesce into one deferred sync");
            Check(player.GetPureMaxSkillValue(393) == 75, "Sync ran before the trainer finished");
            player.m_Events.Run();
            AssertSkill(player, 393, 146, 2);
            Check(player.m_Events.callbacks.empty(), "Sync recursively scheduled itself");
#endif
        }

#ifndef EXPECT_OLD
        // Every installed profession and all six tiers, including missing account rank-spell rows.
        for (auto const& [skill, entry] : sSkillLineStore.rows)
        {
            (void)entry;
            for (uint16 step = 1; step <= 6; ++step)
            {
                Reset();
                Player player(1);
                uint16 value = step * 75 - 4;
                CharacterDatabase.skills[{1, skill}] = {step, value, static_cast<uint16>(step * 75)};
                Train(player, skill, 1);
                player.m_Events.Run();
                AssertSkill(player, skill, value, step);
                Check(player.m_Events.callbacks.empty(), "Repeated deferred sync");
            }
        }

        Reset();
        {
            Player player(1);
            player.skills[393] = {1, 146, 75};
            player.spells[8613] = true;
            CharacterDatabase.skills[{1, 393}] = {2, 146, 150};
            script.OnPlayerLogin(&player);
            AssertSkill(player, 393, 146, 2);
        }

        Reset();
        {
            Player player(1);
            player.skills[393] = {1, 20, 75};
            player.spells[8613] = true;
            CharacterDatabase.skills[{1, 393}] = {1, 20, 75};
            CharacterDatabase.spells[1] = {8618};
            script.OnPlayerLogin(&player);
            AssertSkill(player, 393, 20, 3);
        }

        Reset();
        {
            Player player(1);
            player.skills[393] = {1, 146, 75};
            player.spells[8613] = true;
            player.spells[8618] = false;
            script.OnPlayerLogin(&player);
            AssertSkill(player, 393, 146, 3);
        }

        Reset();
        {
            Player player(1);
            player.skills[393] = {1, 146, 75};
            player.spells[8613] = true;
            script.OnPlayerLogin(&player);
            AssertSkill(player, 393, 75, 1);
        }

        Reset();
        {
            Player player(1);
            player.skills[333] = {2, 100, 150, 10};
            player.spells[RankSpell(333, 2)] = true;
            script.OnPlayerLogin(&player);
            Check(CharacterDatabase.skills.at({1, 333}).value == 100,
                  "Racial/equipment bonus entered account progress");
            Check(player.GetSkillValue(333) == 110, "Character-specific bonus was changed");
        }

        Reset();
        {
            Player player(1);
            CharacterDatabase.skills[{1, 333}] = {5, 385, 375};
            Train(player, 333, 1);
            player.m_Events.Run();
            AssertSkill(player, 333, 375, 5);
        }

        Reset();
        {
            Player player(1);
            CharacterDatabase.skills[{1, 393}] = {6, 450, 450};
            CharacterDatabase.spells[1] = {50305};
            script.OnPlayerLogin(&player);
            Check(!player.HasSkill(393) && !player.HasSpell(50305), "An unlearned profession was granted");
        }

        Reset();
        {
            Player player(1);
            syncSecondary = false;
            player.skills[185] = {1, 1, 75};
            player.spells[2550] = true;
            CharacterDatabase.skills[{1, 185}] = {6, 450, 450};
            CharacterDatabase.spells[1] = {51296};
            script.OnPlayerLogin(&player);
            AssertSkill(player, 185, 1, 1);
            Check(!player.HasSpell(51296), "Disabled secondary profession was synced");
        }

        Reset();
        {
            Player player(1);
            CharacterDatabase.skills[{1, 393}] = {2, 146, 150};
            Train(player, 393, 1);
            script.OnPlayerLogout(&player);
            player.m_Events.callbacks.clear();
            Check(pendingSyncPlayers.empty(), "Logout retained a stale pending GUID");
            Train(player, 393, 2);
            player.m_Events.Run();
            AssertSkill(player, 393, 146, 2);
        }

        Reset();
        {
            Player player(1);
            CharacterDatabase.skills[{1, 393}] = {2, 146, 150};
            Train(player, 393, 1);
            player.SetSkill(393, 0, 0, 0);
            player.spells.clear();
            player.m_Events.Run();
            Check(!player.HasSkill(393), "Pending sync restored an abandoned profession");
        }

        Reset();
        {
            Player player(1, 2);
            CharacterDatabase.skills[{1, 393}] = {6, 450, 450};
            Train(player, 393, 1);
            player.m_Events.Run();
            AssertSkill(player, 393, 1, 1);
        }

        Reset();
        {
            Player player(1);
            enabled = false;
            CharacterDatabase.skills[{1, 393}] = {6, 450, 450};
            Train(player, 393, 1);
            Check(player.m_Events.callbacks.empty(), "Disabled module queued synchronization");
            AssertSkill(player, 393, 1, 1);
        }

        std::cout << "PASS: " << checks << " production-module regression checks\n";
#endif
        return 0;
    }
    catch (std::exception const& error)
    {
        std::cerr << "FAIL after " << checks << " checks: " << error.what() << '\n';
        return 1;
    }
}
