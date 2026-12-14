"""Focused fixtures using the production caster decision functions and mocked engine state."""
import re


def build_cases(definition):
    folder = "src/server/game/AI/NpcBots/"
    warlock = folder + "bot_warlock_ai.cpp"
    shaman = folder + "bot_shaman_ai.cpp"
    mage = folder + "bot_mage_ai.cpp"
    warlock_passives = definition(warlock, "void ApplyClassPassives() const override").replace(" override", "")
    mage_passives = definition(mage, "void ApplyClassPassives() const override").replace(" override", "")
    # Only the engine's aura storage is mocked; the spec/level decisions remain production code.
    passive_names = sorted(set(re.findall(r"RefreshAura\((\w+)", warlock_passives + mage_passives)))
    passive_constants = "enum PassiveIds { " + ", ".join(passive_names) + " };"
    support = r'''
#include <algorithm>
#include <map>
#include <set>
#include <vector>
namespace CasterRotationCases
{
enum Specs
{
    BOT_SPEC_SHAMAN_RESTORATION, BOT_SPEC_SHAMAN_ELEMENTAL, BOT_SPEC_SHAMAN_ENHANCEMENT,
    BOT_SPEC_WARLOCK_DEMONOLOGY, BOT_SPEC_WARLOCK_DESTRUCTION, BOT_SPEC_WARLOCK_AFFLICTION,
    BOT_SPEC_MAGE_FROST, BOT_SPEC_MAGE_FIRE, BOT_SPEC_MAGE_ARCANE
};
constexpr uint32 BOT_ROLE_HEAL = 1, BOT_ROLE_DPS = 2, BOT_CLASS_WARLOCK = 9, BOT_CLASS_HUNTER = 3;
constexpr uint32 FLAME_SHOCK_1 = 8050, EARTH_SHOCK_1 = 8042, FROST_SHOCK_1 = 8056;
constexpr uint32 LIGHTNING_BOLT_1 = 403, CHAIN_LIGHTNING_1 = 421, LAVA_BURST_1 = 601326;
constexpr uint32 ELEMENTAL_BLAST_1 = 89088, ELEMENTAL_MASTERY_1 = 16166, ELEMENTAL_MASTERY_HASTE = 64701;
constexpr uint32 NATURES_SWIFTNESS_1 = 16188, MAELSTROM_WEAPON_BUFF = 53817, TIDAL_WAVES_BUFF = 53390;
constexpr uint32 HEALING_WAVE_1 = 331, LESSER_HEALING_WAVE_1 = 8004, CHAIN_HEAL_1 = 1064;
constexpr uint32 HEX_1 = 51514, GHOST_WOLF_1 = 2645, IMPROVED_LAVA_BURST_AND_ELEMENTAL_BLAST = 838437;
constexpr uint32 AURA_STATE_HEALTHLESS_20_PERCENT = 1;
constexpr uint32 CURSE_OF_AGONY_1 = 980, CURSE_OF_WEAKNESS_1 = 702, CURSE_OF_THE_ELEMENTS_1 = 1490;
constexpr uint32 CURSE_OF_TONGUES_1 = 1714, CURSE_OF_EXHAUSTION_1 = 18223, MECHANIC_SNARE = 11;
constexpr uint32 CURSE_MASK_MY_AGONY = 1, CURSE_MASK_MY_CURSE_ANY = 3, CURSE_MASK_ELEMENTS = 4;
constexpr uint32 CURSE_MASK_TONGUES = 8, CURSE_MASK_EXHAUSTION = 16, CURSE_MASK_WEAKNESS = 32;
struct Group { uint32 GetMembersCount() const { return 1; } };
struct Map { bool IsDungeon() const { return false; } };
struct SpellInfo
{
    uint32 Id = ELEMENTAL_BLAST_1;
    std::array<uint32, 3> SpellFamilyFlags{};
};
struct AuraEffect
{
    int32 amount = 0;
    bool affects = true;
    bool IsAffectedOnSpell(SpellInfo const*) const { return affects; }
    int32 GetAmount() const { return amount; }
};
struct MaelstromAura
{
    uint8 stacks = 0;
    uint8 GetStackAmount() const { return stacks; }
};
struct Unit
{
    Unit* victim = nullptr;
    uint32 health = 100, maximum = 100, level = 80, botClass = BOT_CLASS_WARLOCK;
    bool tank = false, marked = false, moving = false, execute = false;
    std::set<uint32> auras;
    std::map<uint32, AuraEffect> effects;
    mutable MaelstromAura maelstrom;
    std::vector<Unit*> attackers;
    Unit const* ToCreature() const { return this; }
    uint32 GetBotClass() const { return botClass; }
    Unit* GetVictim() const { return victim; }
    bool HealthBelowPct(uint32 percent) const { return health * 100 < maximum * percent; }
    uint32 GetHealth() const { return health; }
    uint32 GetMaxHealth() const { return maximum; }
    uint8 GetLevel() const { return uint8(level); }
    uint32 GetGUID() const { return 0; }
    AuraEffect const* GetAuraEffect(uint32 id, uint32, uint32 = 0) const
    { auto found = effects.find(id); return found == effects.end() ? nullptr : &found->second; }
    MaelstromAura* GetAura(uint32) const { return maelstrom.stacks ? &maelstrom : nullptr; }
    auto const& getAttackers() const { return attackers; }
    Group* GetGroup() const { return nullptr; }
    bool IsNonMeleeSpellCast(bool, bool, bool) const { return false; }
    bool IsControlledByPlayer() const { return false; }
    bool HasAuraWithMechanic(uint32) const { return false; }
    bool HasAura(uint32 id) const { return auras.contains(id); }
    bool HasAuraState(uint32) const { return execute; }
    bool isMoving() const { return moving; }
    Map* GetMap() const { static Map map; return &map; }
};
struct FearAI
{
    bool IsPointedNoDPSTarget(Unit const* target) const { return target->marked; }
    bool IsTank(Unit const* target) const { return target->tank; }
};
struct FearFixture
{
    Unit const* me;
    FearAI const* m_ai;
    FEAR_POLICY
};
struct ShamanFixture
{
    Unit* me;
    uint32 spec = BOT_SPEC_SHAMAN_RESTORATION, roles = BOT_ROLE_HEAL | BOT_ROLE_DPS;
    uint32 mana = 34, selected = 0;
    bool existingFlameShock = false;
    bool casting = false, durable = true, melee = false;
    mutable bool maelUseUp = false;
    std::set<uint32> ready, disabled;
    uint32 GetSpec() const { return spec; }
    bool HasRole(uint32 role) const { return (roles & role) != 0; }
    uint32 GetManaPCT(Unit const*) const { return mana; }
    bool IsSpellReady(uint32 id, uint32, bool = true) const
    { return ready.contains(id) && !disabled.contains(id); }
    uint32 GetSpell(uint32 id) const { return disabled.contains(id) ? 0 : id; }
    uint32 GetSpellCooldown(uint32) const { return 2000; }
    float CalcSpellMaxRange(uint32) const { return 36; }
    bool IsDurableShamanTarget(Unit const*) const { return durable; }
    bool IsCasting() const { return casting; }
    bool IsMelee() const { return melee; }
    bool ShouldUseChainLightning(Unit const*, float dist, bool canNature, bool) const
    { return canNature && dist < 36; }
    bool TargetHasMyFlameShock(Unit const*, uint32 = 0) const { return existingFlameShock; }
    bool doCast(Unit*, uint32 id) { selected = id; return true; }
    SHAMAN_RESERVE
    SHAMAN_FLAME
    SHAMAN_SHOCK
    SHAMAN_MASTERY
    SHAMAN_ELEMENTAL_ACTIONS_BODY
    SHAMAN_CAST_TIME_BODY
};
struct Aura
{
    int32 duration = 0;
    int32 GetDuration() const { return duration; }
};
struct WarlockFixture
{
    Unit* me;
    Unit* master;
    uint32 curseCheckTimer = 0, curses = 0, selected = 0;
    Aura const* agony = nullptr;
    uint32 Rand() const { return 0; }
    uint32 GetSpellCooldown(uint32) const { return 0; }
    float CalcSpellMaxRange(uint32) const { return 30; }
    uint32 _getCursesMask(Unit const*) const { return curses; }
    Aura const* GetOwnedAuraByBaseSpell(Unit const*, uint32) const { return agony; }
    uint32 GetSpell(uint32 id) const { return id; }
    bool HasRole(uint32) const { return true; }
    bool IAmFree() const { return false; }
    uint32 GetSpec() const { return BOT_SPEC_WARLOCK_AFFLICTION; }
    bool CCed(Unit const*, bool) const { return false; }
    bool doCast(Unit*, uint32 id) { selected = id; return true; }
    WARLOCK_CURSE
};
PASSIVE_CONSTANTS
struct PassiveFixture
{
    Unit* master;
    uint32 spec = BOT_SPEC_WARLOCK_DEMONOLOGY;
    mutable std::map<uint32, uint8> auras;
    uint32 GetSpec() const { return spec; }
    void RefreshAura(uint32 id, uint8 count = 1) const { auras[id] = count; }
};
struct WarlockPassivesFixture : PassiveFixture { WARLOCK_PASSIVES };
struct MagePassivesFixture : PassiveFixture { MAGE_PASSIVES };
}
'''
    replacements = {
        "FEAR_POLICY": definition(folder + "bot_GridNotifiers.h", "bool IsRoutineFearTarget("),
        "SHAMAN_RESERVE": definition(shaman, "bool ShouldReserveManaForHealing("),
        "SHAMAN_FLAME": definition(shaman, "bool TryCastFlameShock("),
        "SHAMAN_SHOCK": definition(shaman, "bool TryCastEarthOrFrostShock("),
        "SHAMAN_MASTERY": definition(shaman, "bool TryUseElementalMastery("),
        "SHAMAN_ELEMENTAL_ACTIONS_BODY": definition(shaman, "bool DoElementalActions("),
        "SHAMAN_CAST_TIME_BODY": definition(shaman, "void ApplyClassSpellCastTimeMods(")
            .replace(" override", "").replace("Aura* maelstrom", "MaelstromAura* maelstrom"),
        "WARLOCK_CURSE": definition(warlock, "bool TryApplyCurse("),
        "PASSIVE_CONSTANTS": passive_constants,
        "WARLOCK_PASSIVES": warlock_passives,
        "MAGE_PASSIVES": mage_passives,
    }
    for marker, body in replacements.items():
        support = support.replace(marker, body)
    tests = r'''
    {
        using namespace CasterRotationCases;
        Unit caster, focus, secondary, ally;
        FearAI fearAI;
        FearFixture fear{&caster, &fearAI};
        caster.victim = &focus;
        focus.victim = &ally;
        secondary.victim = &ally;
        expect(!fear.IsRoutineFearTarget(&focus), "routine Fear interrupted the damage focus");
        expect(fear.IsRoutineFearTarget(&secondary), "unattacked secondary Fear target was lost");
        secondary.attackers.push_back(&caster);
        expect(!fear.IsRoutineFearTarget(&secondary), "routine Fear selected another active damage target");
        secondary.marked = true;
        expect(fear.IsRoutineFearTarget(&secondary), "explicit crowd-control mark was ignored");
        secondary.marked = false;
        ally.health = 20;
        expect(fear.IsRoutineFearTarget(&focus), "emergency Fear for an injured ally was lost");
        ally.tank = true;
        expect(!fear.IsRoutineFearTarget(&focus), "routine Fear pulled an enemy from the tank");
        focus.victim = &caster;
        caster.health = 20;
        expect(fear.IsRoutineFearTarget(&focus), "self-defense Fear was lost");
        caster.health = 100;
        caster.botClass = BOT_CLASS_HUNTER;
        expect(fear.IsRoutineFearTarget(&focus), "Warlock policy changed Hunter fear selection");

        ShamanFixture shaman{&caster};
        expect(shaman.ShouldReserveManaForHealing(), "Restoration healer spent the mana reserve");
        shaman.mana = 35;
        expect(!shaman.ShouldReserveManaForHealing(), "Restoration damage remained blocked at the threshold");
        shaman.mana = 10;
        shaman.roles = BOT_ROLE_DPS;
        expect(!shaman.ShouldReserveManaForHealing(), "DPS-only Restoration incorrectly reserved healer mana");
        shaman.roles |= BOT_ROLE_HEAL;
        shaman.spec = BOT_SPEC_SHAMAN_ELEMENTAL;
        expect(!shaman.ShouldReserveManaForHealing(), "Restoration reserve changed Elemental policy");
        shaman.ready = {FLAME_SHOCK_1};
        expect(shaman.TryCastFlameShock(&focus, 1, 10, true) && shaman.selected == FLAME_SHOCK_1,
            "available Flame Shock charge was blocked by Earth Shock readiness");
        shaman.ready = {EARTH_SHOCK_1};
        shaman.selected = 0;
        expect(!shaman.TryCastFlameShock(&focus, 1, 10, true) && !shaman.selected,
            "exhausted Flame Shock used Earth Shock readiness");
        shaman.ready = {FROST_SHOCK_1};
        expect(shaman.TryCastEarthOrFrostShock(&focus, 1, 10, true, true) &&
            shaman.selected == FROST_SHOCK_1, "ready Frost Shock was blocked by Earth Shock cooldown");
        shaman.ready.clear();
        expect(!shaman.TryCastEarthOrFrostShock(&focus, 1, 10, true, true), "unready shock was selected");

        shaman.mana = 80;
        shaman.ready = {FLAME_SHOCK_1, LAVA_BURST_1, ELEMENTAL_BLAST_1, CHAIN_LIGHTNING_1, LIGHTNING_BOLT_1};
        expect(shaman.DoElementalActions(&focus, 1, true, true, true, 20) && shaman.selected == FLAME_SHOCK_1,
            "Elemental Blast displaced Flame Shock setup");
        shaman.existingFlameShock = true;
        expect(shaman.DoElementalActions(&focus, 1, true, true, true, 20) && shaman.selected == LAVA_BURST_1,
            "Elemental Blast displaced guaranteed-crit Lava Burst");
        shaman.ready.erase(LAVA_BURST_1);
        expect(shaman.DoElementalActions(&focus, 1, true, true, true, 20) && shaman.selected == ELEMENTAL_BLAST_1,
            "Elemental Blast lost priority to filler");
        shaman.disabled.insert(ELEMENTAL_BLAST_1);
        expect(shaman.DoElementalActions(&focus, 1, true, true, true, 20) && shaman.selected == CHAIN_LIGHTNING_1,
            "disabled Elemental Blast blocked filler");
        shaman.disabled.clear();
        expect(shaman.DoElementalActions(&focus, 1, true, false, false, 20) &&
            shaman.selected == ELEMENTAL_BLAST_1, "one school immunity blocked the combined-school nuke");
        shaman.selected = 0;
        expect(!shaman.DoElementalActions(&focus, 1, false, false, false, 20) && !shaman.selected,
            "Elemental Blast targeted an enemy immune to all its schools");
        shaman.spec = BOT_SPEC_SHAMAN_ENHANCEMENT;
        expect(shaman.DoElementalActions(&focus, 1, true, true, true, 20) && shaman.selected == CHAIN_LIGHTNING_1,
            "non-Elemental spec gained Elemental Blast");
        shaman.spec = BOT_SPEC_SHAMAN_ELEMENTAL;
        shaman.ready = {ELEMENTAL_MASTERY_1, ELEMENTAL_BLAST_1};
        caster.auras = {ELEMENTAL_MASTERY_HASTE};
        shaman.selected = 0;
        expect(!shaman.TryUseElementalMastery(&focus, 1, true, true, true, 20) && !shaman.selected,
            "active haste wasted an Elemental Mastery charge");
        caster.auras = {ELEMENTAL_MASTERY_1};
        expect(!shaman.TryUseElementalMastery(&focus, 1, true, true, true, 20),
            "active instant-cast aura wasted an Elemental Mastery charge");
        caster.auras.clear();
        expect(shaman.TryUseElementalMastery(&focus, 1, true, false, false, 20) &&
            shaman.selected == ELEMENTAL_MASTERY_1, "Elemental Blast could not use Mastery on a frost-only target");
        shaman.durable = false;
        expect(!shaman.TryUseElementalMastery(&focus, 1, true, true, true, 20),
            "Elemental Mastery charges were wasted on short-lived enemies");

        SpellInfo blast;
        int32 castTime = 2500;
        shaman.ApplyClassSpellCastTimeMods(&blast, castTime);
        expect(castTime == 2000, "Lightning Mastery did not reduce Elemental Blast cast time");
        caster.level = 34;
        castTime = 2500;
        shaman.ApplyClassSpellCastTimeMods(&blast, castTime);
        expect(castTime == 2500, "Lightning Mastery ignored its talent level gate");
        caster.level = 80;
        caster.effects[ELEMENTAL_MASTERY_1] = {0, true};
        castTime = 2500;
        shaman.ApplyClassSpellCastTimeMods(&blast, castTime);
        expect(castTime == 0, "Elemental Mastery did not make the bot's Elemental Blast instant");
        caster.effects[ELEMENTAL_MASTERY_1].affects = false;
        castTime = 2500;
        shaman.ApplyClassSpellCastTimeMods(&blast, castTime);
        expect(castTime == 2000, "Elemental Mastery affected a spell outside its family mask");
        caster.effects.clear();
        caster.effects[NATURES_SWIFTNESS_1] = {0, true};
        castTime = 2500;
        shaman.ApplyClassSpellCastTimeMods(&blast, castTime);
        expect(castTime == 0, "Nature's Swiftness did not make Elemental Blast instant");
        caster.effects.clear();
        caster.effects[IMPROVED_LAVA_BURST_AND_ELEMENTAL_BLAST] = {-15, true};
        castTime = 2500;
        shaman.ApplyClassSpellCastTimeMods(&blast, castTime);
        expect(castTime == 1625, "custom cast-time set bonus did not affect Elemental Blast");
        caster.effects.clear();
        caster.maelstrom.stacks = 5;
        castTime = 2500;
        shaman.ApplyClassSpellCastTimeMods(&blast, castTime);
        expect(castTime == 0 && shaman.maelUseUp, "Maelstrom failed to make and consume an instant Elemental Blast");
        caster.maelstrom.stacks = 0;

        WarlockFixture warlock{&caster, &caster};
        Aura agony{3500};
        warlock.agony = &agony;
        warlock.curses = CURSE_MASK_MY_AGONY;
        expect(!warlock.TryApplyCurse(&focus, 1, true, 10) && !warlock.selected,
            "Agony's strongest final ticks were clipped");
        warlock.curseCheckTimer = 0;
        agony.duration = 500;
        expect(!warlock.TryApplyCurse(&focus, 1, true, 10) && warlock.curseCheckTimer == 500,
            "Agony did not schedule an expiry check");
        warlock.curseCheckTimer = 0;
        agony.duration = 0;
        expect(!warlock.TryApplyCurse(&focus, 1, true, 10) && warlock.curseCheckTimer == 1,
            "expiring Agony was reapplied before the aura finished");
        warlock.curseCheckTimer = 0;
        warlock.agony = nullptr;
        warlock.curses = 0;
        expect(warlock.TryApplyCurse(&focus, 1, true, 10) && warlock.selected == CURSE_OF_AGONY_1,
            "expired Agony was never reapplied");

        WarlockPassivesFixture warlockPassives;
        warlockPassives.master = &caster;
        warlockPassives.ApplyClassPassives();
        expect(warlockPassives.auras[MOLTEN_CORE] == 1, "Demonology lacks its Molten Core generator");
        warlockPassives.spec = BOT_SPEC_WARLOCK_DESTRUCTION;
        warlockPassives.ApplyClassPassives();
        expect(warlockPassives.auras[MOLTEN_CORE] == 0, "respec retained Demonology Molten Core");
        warlockPassives.spec = BOT_SPEC_WARLOCK_DEMONOLOGY;
        caster.level = 34;
        warlockPassives.ApplyClassPassives();
        expect(warlockPassives.auras[MOLTEN_CORE] == 0, "Molten Core ignored the custom level gate");
        MagePassivesFixture magePassives;
        magePassives.master = &caster;
        magePassives.spec = BOT_SPEC_MAGE_FROST;
        caster.level = 60;
        magePassives.ApplyClassPassives();
        expect(magePassives.auras[DEEP_FREEZE_IMMUNITY_STATE] == 1, "Frost lacks Deep Freeze's damage proc");
        caster.level = 59;
        magePassives.ApplyClassPassives();
        expect(magePassives.auras[DEEP_FREEZE_IMMUNITY_STATE] == 0, "Deep Freeze proc ignored its talent level");
        caster.level = 80;
        magePassives.spec = BOT_SPEC_MAGE_FIRE;
        magePassives.ApplyClassPassives();
        expect(magePassives.auras[DEEP_FREEZE_IMMUNITY_STATE] == 0, "Deep Freeze proc survived a non-Frost respec");
    }
'''
    return support, "", tests
