#include "ObjectMgr.h"
#include "PetScript.h"
#include "TemporarySummon.h"

namespace
{
    enum HolidayRewardCreatures : uint32
    {
        NPC_BREWMAIDEN = 27166,
        NPC_BLACK_BREWMAIDEN = 27169,
        NPC_PUMPKIN_SOLDIER = 27936
    };

    class HolidayRewardPets : public PetScript
    {
    public:
        HolidayRewardPets() : PetScript("HolidayRewardPets", { PETHOOK_ON_INIT_STATS_FOR_LEVEL }) { }

        void OnInitStatsForLevel(Guardian* guardian, uint8 petlevel) override
        {
            if (!guardian || petlevel >= 70)
                return;

            switch (guardian->GetEntry())
            {
                case NPC_BREWMAIDEN:
                case NPC_BLACK_BREWMAIDEN:
                case NPC_PUMPKIN_SOLDIER:
                    break;
                default:
                    return;
            }

            // Guardian initialization already scales health, armor and attack power to the owner.
            // These generic guardians otherwise retain their level 70 template's weapon damage.
            CreatureBaseStats const* stats = sObjectMgr->GetCreatureBaseStats(petlevel,
                guardian->GetCreatureTemplate()->unit_class);
            float const damage = stats->BaseDamage[0];
            for (WeaponAttackType attack : { BASE_ATTACK, OFF_ATTACK, RANGED_ATTACK })
            {
                guardian->SetBaseWeaponDamage(attack, MINDAMAGE, damage);
                guardian->SetBaseWeaponDamage(attack, MAXDAMAGE, damage * 1.5f);
            }
        }
    };
}

void AddSC_holiday_reward_pets()
{
    new HolidayRewardPets();
}
