"""Production-function fixtures for NPCBot melee resources, openers and hunter pet integration."""


def build_cases(definition):
    rogue = "src/server/game/AI/NpcBots/bot_rogue_ai.cpp"
    dk = "src/server/game/AI/NpcBots/bot_death_knight_ai.cpp"
    hunter = "src/server/game/AI/NpcBots/bot_hunter_ai.cpp"
    pet = "src/server/game/AI/NpcBots/bpet_hunter.cpp"
    scripts = "src/server/scripts/Spells/spell_hunter.cpp"

    def method(path, signature):
        return definition(path, signature).replace(" override", "")

    def inner(source, signature):
        start = source.index(signature)
        opening = source.index("{", start)
        depth = 1
        end = opening + 1
        while depth:
            depth += (source[end] == "{") - (source[end] == "}")
            end += 1
        return source[start:end]

    support = r'''
namespace MeleeRotationCases
{
using ObjectGuid = uint64;
using DiminishingLevels = uint32;
using WeaponAttackType = uint32;
struct SpellNonMeleeDamage {};
constexpr uint32 AMBUSH_1=8676, BACKSTAB_1=53, GARROTE_1=703, CHEAP_SHOT_1=1833;
constexpr uint32 BOT_SPEC_ROGUE_SUBTLETY=1, BOT_SPEC_ROGUE_ASSASINATION=2, BOT_ROLE_DPS=1;
constexpr uint32 DIMINISHING_LEVEL_3=2, EFFECT_0=0, SPELL_AURA_MOD_STUN=12;
constexpr uint32 SPELL_AURA_MOD_STEALTH=16, SPELL_AURA_PERIODIC_DUMMY=226, SPELLFAMILY_HUNTER=9;
constexpr uint32 HOWLING_BLAST_1=49184, RIME_BUFF=59052, POWER_RUNE=5, POWER_RUNIC_POWER=6;
constexpr uint8 RUNE_BLOOD=0, RUNE_UNHOLY=1, RUNE_FROST=2, RUNE_DEATH=3, MAX_RUNES=6;
constexpr uint32 BLADE_BARRIER_BUFF=55226, ITEM_DEATH_KNIGHT_T10_MELEE_4P_BUFF=70657;
constexpr uint32 MARK_OF_BLOOD_1=49005, DANCING_RUNE_DEAPON_1=49028, DEATH_STRIKE_1=49998;
constexpr uint32 HEART_STRIKE_1=55050, BLOOD_STRIKE_1=45902, DEATH_COIL_1=47541;
constexpr uint32 SPELLFAMILY_DEATHKNIGHT=15, KILL_COMMAND_HUNTER=34027, KILL_COMMAND_PET=58914;
constexpr uint32 SPELL_HUNTER_KILL_COMMAND_HUNTER=34027, SPELL_HUNTER_KILL_COMMAND_PET=58914;
constexpr uint32 READINESS_1=23989, BESTIAL_WRATH_1=19574, GIFT_OF_NAARU_HUNTER=59543;
constexpr uint32 BOT_CLASS_HUNTER=3;
enum SpellCastResult { SPELL_CAST_OK, SPELL_FAILED_NO_VALID_TARGETS, SPELL_FAILED_NO_PET };
struct Unit;
struct SpellInfo
{
    uint32 Id=0, PowerType=0, RuneCostID=0;
    uint8 StackAmount=3;
    SpellInfo const* first=nullptr;
    bool control=false, petBasic=false;
    uint32 SpellFamilyName=SPELLFAMILY_HUNTER;
    uint32 GetRecoveryTime() const { return 10000; }
    SpellInfo const* GetFirstRankSpell() const { return first ? first : this; }
    SpellInfo const* TryGetSpellInfoOverride(Unit const*) const { return this; }
};
struct SpellMgr
{
    std::map<uint32, SpellInfo> spells;
    SpellInfo const* GetSpellInfo(uint32 id) const
    {
        auto found=spells.find(id);
        return found==spells.end() ? nullptr : &found->second;
    }
} spellMgr;
SpellMgr* sSpellMgr=&spellMgr;
struct Aura
{
    SpellInfo info;
    int32 duration=2000;
    uint8 stacks=1, charges=1;
    ObjectGuid caster=1;
    int32 GetDuration() const { return duration; }
    SpellInfo const* GetSpellInfo() const { return &info; }
    void SetCharges(uint8 value) { charges=value; }
    void SetStackAmount(uint8 value) { stacks=value; }
};
struct AuraEffect
{
    Aura* aura=nullptr;
    int32 baseAmount=20;
    Aura const* GetBase() const { return aura; }
    bool IsAffectedOnSpell(SpellInfo const* spell) const { return spell && spell->petBasic; }
    int32 GetAmount() const { return baseAmount * aura->stacks; }
};
using Player=Unit;
using Pet=Unit;
using Creature=Unit;
struct Unit
{
    bool player=false, bot=false, alive=true, inWorld=true, controlImmune=false, stealth=true, rime=false;
    uint32 map=1, health=100, level=80, botClass=BOT_CLASS_HUNTER;
    ObjectGuid guid=1;
    Unit* pet=nullptr;
    Unit* guardian=nullptr;
    Unit* owner=nullptr;
    std::map<uint32, Aura> auras;
    AuraEffect periodic, modifier;
    std::set<uint32> immune;
    int32 power=0;
    uint32 casts=0;
    bool IsPlayer() const { return player; }
    bool IsNPCBot() const { return bot; }
    bool IsAlive() const { return alive; }
    bool IsInWorld() const { return inWorld; }
    uint32 GetMap() const { return map; }
    ObjectGuid GetGUID() const { return guid; }
    uint32 GetLevel() const { return level; }
    uint32 GetNpcBotsCount() const { return 2; }
    uint32 GetBotClass() const { return botClass; }
    Unit* ToCreature() { return this; }
    Unit* ToPlayer() { return player ? this : nullptr; }
    Unit* GetBotsPet() const { return pet; }
    Unit* GetPet() const { return pet; }
    Unit* GetGuardianPet() const { return guardian; }
    Unit* GetOwner() const { return owner; }
    Unit* GetVictim() const { return nullptr; }
    float GetDistance(Unit const*) const { return 3.f; }
    bool HasAuraType(uint32) const { return false; }
    bool HasAura(uint32 id, ObjectGuid caster=0) const
    {
        if (id==RIME_BUFF) return rime;
        auto found=auras.find(id);
        return found!=auras.end() && found->second.stacks && (!caster || caster==found->second.caster);
    }
    Aura* GetAura(uint32 id, ObjectGuid caster)
    {
        return HasAura(id,caster) ? &auras.at(id) : nullptr;
    }
    AuraEffect const* GetAuraEffect(uint32 id, uint32) const
    {
        return HasAura(id) ? &modifier : nullptr;
    }
    AuraEffect const* GetAuraEffect(uint32 type, uint32 family, uint32, uint32 flags, uint32, ObjectGuid caster) const
    {
        return type==SPELL_AURA_PERIODIC_DUMMY && family==SPELLFAMILY_HUNTER && flags==0x80000000 &&
            periodic.aura && periodic.aura->caster==caster ? &periodic : nullptr;
    }
    AuraEffect const* GetDummyAuraEffect(uint32,uint32,uint32) const { return nullptr; }
    bool IsImmunedToSpell(SpellInfo const* info, Unit const*) const { return immune.count(info->Id)!=0; }
    void RemoveAurasByType(uint32) { stealth=false; }
    void RemoveAurasDueToSpell(uint32 id) { if (id==RIME_BUFF) rime=false; }
    void RemoveAuraFromStack(uint32 id) { if (auras.count(id) && auras[id].stacks) --auras[id].stacks; }
    void ModifyPower(uint32, int32 value) { power+=value; }
    void CastSpell(Unit*, uint32 id, bool)
    {
        ++casts;
        if (id==KILL_COMMAND_HUNTER)
        {
            auras[id].info.Id=id;
            auras[id].caster=guid;
            modifier.aura=&auras[id];
            if (pet)
            {
                pet->auras[KILL_COMMAND_PET].info.Id=KILL_COMMAND_PET;
                pet->auras[KILL_COMMAND_PET].caster=guid;
            }
        }
    }
};
template<class T> void AddPct(T& value, int32 pct) { value=T(value*(100+pct)/100); }
struct RogueFixture
{
    Unit* me;
    Unit* master;
    int32 energy=100;
    uint8 comboPoints=0, comboPointsAfterFinisher=0;
    bool combopointsSpent=false, isdaggerMH=false, behind=true, durable=true;
    uint32 spec=0, selected=0;
    std::set<uint32> enabled;
    uint32 GetSpell(uint32 id) const { return enabled.count(id) ? id : 0; }
    uint32 GetSpec() const { return spec; }
    bool HasRole(uint32) const { return true; }
    bool IAmFree() const { return false; }
    bool IsDurableRogueTarget(Unit const*) const { return durable; }
    bool HasMyGarrote(Unit const*) const { return false; }
    bool HasAnyUsefulBleed(Unit const*) const { return false; }
    bool IsImmunedToMySpellEffect(Unit const*, SpellInfo const*, uint32) const { return false; }
    bool IsBehindTarget(Unit const*) const { return behind; }
    int32 ecost(uint32) const { return 50; }
    bool doCast(Unit*, uint32 id) { selected=id; return true; }
    bool CanApplyControlSpell(Unit const* target, SpellInfo const* info) const
    { return !info->control || !target->controlImmune; }
    ROGUE_METHODS
    void NextUpdate() { ROGUE_RESET }
};
namespace NPCBots
{
template<class T, size_t N> constexpr std::array<T,N> index_array=[]
{ std::array<T,N> values{}; for (size_t i=0;i<N;++i) values[i]=T(i); return values; }();
}
struct SpellRuneCostEntry
{
    std::array<int32,3> RuneCost{0,1,1};
    uint32 runePowerGain=150;
    bool NoRuneCost() const { return RuneCost[0]+RuneCost[1]+RuneCost[2]==0; }
    bool NoRunicPowerGain() const { return !runePowerGain; }
};
struct RuneStore
{
    SpellRuneCostEntry value;
    SpellRuneCostEntry const* LookupEntry(uint32 id) const { return id ? &value : nullptr; }
} sSpellRuneCostStore;
struct DKFixture
{
    Unit* me;
    struct Rune { uint8 CurrentRune=0; int32 Cooldown=0; };
    std::array<Rune,6> _runes{{{0,0},{0,0},{1,0},{1,0},{2,0},{2,0}}};
    std::array<int32,4> runeCost{};
    float runicpowerIncomeMult=1;
    uint32 runicpower=0, selected=0;
    bool tank=false, canUseRunes=true, heartReady=false;
    uint32 readySpell=DEATH_STRIKE_1;
    bool IsTank() const { return tank; }
    bool IsTank(Unit const*) const { return false; }
    bool IAmFree() const { return false; }
    bool IsDurableDKTarget(Unit const*) const { return true; }
    bool IsInBotParty(Unit const*) const { return true; }
    uint32 GetHealthPCT(Unit const* target) const { return target->health; }
    bool IsSpellReady(uint32 id,uint32,bool=true) const
    { return readySpell==id || (id==HEART_STRIKE_1 && heartReady); }
    uint32 GetSpell(uint32 id) const { return id; }
    bool HaveRunes(uint32) const { return canUseRunes; }
    Unit* FindSplashTarget() const { return nullptr; }
    int32 rcost(uint32) const { return 400; }
    bool doCast(Unit*,uint32 id) { selected=id; return true; }
    bool SpendRune(uint8 type, bool)
    {
        for (auto& rune:_runes) if (rune.CurrentRune==type && rune.Cooldown<=0)
        { rune.Cooldown=10000; return true; }
        return false;
    }
    uint32 GetCooledRunesCount(uint8 type) const
    { uint32 count=0; for (auto const& rune:_runes) count+=rune.CurrentRune==type && rune.Cooldown>0; return count; }
    uint32 GetCooledRunesCount() const
    { uint32 count=0; for (auto const& rune:_runes) count+=rune.Cooldown>0; return count; }
    DK_METHODS
};
struct HunterFixture { Unit* me; HUNTER_METHOD };
struct ReadinessFixture
{
    struct SpellState { uint32 spellId=0, cooldown=0, spentCharges=0; };
    std::map<uint32,SpellState> spells;
    auto& GetSpellMap() { return spells; }
    void ResetSpellCooldown(uint32 id) { spells.at(id).cooldown=0; spells.at(id).spentCharges=0; }
    void OnSpellGo(SpellInfo const* spellInfo)
    {
        uint32 baseId=spellInfo->Id;
        READINESS_BODY
    }
};
struct PetFixture { Unit* me; Unit* petOwner; PET_METHOD };
struct ForwardBotAI
{
    void ApplyBotDamageMultiplierMelee(int32& damage,SpellNonMeleeDamage&,SpellInfo const*,uint32,bool) const
    { damage+=20; }
};
struct ForwardPetAI
{
    Unit* owner;
    Unit* GetPetsOwner() const { return owner; }
    void ApplyBotDamageMultiplierSpell(int32& damage,SpellNonMeleeDamage&,SpellInfo const*,uint32,bool) const
    { damage+=30; }
};
struct CreatureForwardFixture
{
    ForwardBotAI* bot_AI=nullptr;
    ForwardPetAI* bot_pet_AI=nullptr;
    PET_FORWARD_METHOD
};
struct KillCommandFixture
{
    Unit* caster;
    Unit* hit;
    Unit* GetCaster() const { return caster; }
    Unit* GetHitUnit() const { return hit; }
    KILL_COMMAND_METHODS
};
struct ProcEventInfo { Unit* actor; Unit* GetActor() const { return actor; } };
struct KillCommandPetFixture
{
    Aura* aura;
    bool prevented=false;
    void PreventDefaultAction() { prevented=true; }
    void ModStackAmount(int32 amount) { aura->stacks=uint8(aura->stacks+amount); }
    KILL_COMMAND_PET_METHOD
};
void Run()
{
    Unit caster, target, master;
    for (uint32 id:{AMBUSH_1,BACKSTAB_1,GARROTE_1,CHEAP_SHOT_1})
        spellMgr.spells[id].Id=id;
    spellMgr.spells[CHEAP_SHOT_1].control=true;
    RogueFixture rogue{&caster,&master};
    rogue.enabled={CHEAP_SHOT_1,GARROTE_1};
    target.controlImmune=true;
    expect(rogue.TryRogueOpener(&target,1,true,false,0) && rogue.selected==GARROTE_1,
        "immune Cheap Shot did not fall back to usable Garrote");
    rogue.selected=0; rogue.energy=10;
    expect(!rogue.TryRogueOpener(&target,1,true,false,0) && caster.stealth && !rogue.selected,
        "temporary energy shortage incorrectly removed stealth");
    rogue.energy=100; rogue.behind=false;
    expect(!rogue.TryRogueOpener(&target,1,true,false,0) && caster.stealth,
        "temporary positioning wait incorrectly removed stealth");
    rogue.enabled={CHEAP_SHOT_1};
    expect(!rogue.TryRogueOpener(&target,1,true,false,0) && !caster.stealth,
        "rogue remained stealthed with no usable opener");
    target.controlImmune=false; rogue.behind=true;
    expect(rogue.TryRogueOpener(&target,1,false,true,0) && rogue.selected==CHEAP_SHOT_1,
        "usable control opener was lost");
    rogue.comboPoints=5; rogue.combopointsSpent=true;
    rogue.AddComboPoints(1);
    expect(rogue.comboPoints==5 && rogue.comboPointsAfterFinisher==1,
        "Ruthlessness changed spent finisher strength or lost its next-cycle point");
    rogue.NextUpdate();
    expect(rogue.comboPoints==1 && !rogue.combopointsSpent && !rogue.comboPointsAfterFinisher,
        "deferred finisher reset erased Ruthlessness");
    rogue.AddComboPoints(2);
    expect(rogue.comboPoints==3,"next builder did not add to Ruthlessness point");
    rogue.combopointsSpent=true; rogue.AddComboPoints(10); rogue.NextUpdate();
    expect(rogue.comboPoints==5,"post-finisher generated points exceeded cap");

    SpellInfo first{HOWLING_BLAST_1,POWER_RUNE,1};
    SpellInfo ranked{51411,POWER_RUNE,1}; ranked.first=&first;
    SpellInfo unrelated{DEATH_STRIKE_1,POWER_RUNE,1};
    DKFixture dk{&caster};
    for (auto& rune:dk._runes) rune.Cooldown=10000;
    caster.rime=true;
    expect(dk.HaveRunes(&ranked),"rank-four Rime cast still required available runes");
    expect(!dk.HaveRunes(&unrelated),"Rime made unrelated rune ability free");
    for (auto& rune:dk._runes) rune.Cooldown=0;
    dk.SpendRunes(&ranked,true);
    expect(dk.GetCooledRunesCount()==0 && caster.power==150,"Rime spent actual runes or lost RP");
    dk.ConsumeRimeProc(&ranked);
    expect(!caster.rime,"higher-rank Howling Blast left its proc active");
    dk.SpendRunes(&ranked,true);
    expect(dk.GetCooledRunesCount()==2,"consumed Rime continued granting free Howling Blast");
    caster.rime=true; dk.ConsumeRimeProc(&unrelated);
    expect(caster.rime,"unrelated spell consumed Rime");
    dk.tank=false; caster.health=100;
    expect(dk.DoBloodActions(&target,1,3,true,nullptr,nullptr,true,true) && dk.selected==DEATH_STRIKE_1,
        "healthy Blood damage bot left Frost/Unholy runes idle");
    dk.heartReady=true;
    expect(dk.DoBloodActions(&target,1,3,true,nullptr,nullptr,true,true) && dk.selected==HEART_STRIKE_1,
        "healthy Blood Death Strike took converted runes from Heart Strike");
    caster.health=65;
    expect(dk.DoBloodActions(&target,1,3,true,nullptr,nullptr,true,true) && dk.selected==DEATH_STRIKE_1,
        "injured Blood damage bot lost healing priority");
    dk.heartReady=false; caster.health=100;
    dk.selected=0; dk.tank=true;
    expect(!dk.DoBloodActions(&target,1,3,true,nullptr,nullptr,true,true),"healthy tank lost reserved heal");
    caster.health=91;
    expect(dk.DoBloodActions(&target,1,3,true,nullptr,nullptr,true,true),"injured Blood tank lost Death Strike");
    dk.tank=false; dk.canUseRunes=false;
    expect(!dk.DoBloodActions(&target,1,3,true,nullptr,nullptr,true,true),"Blood bot ignored rune availability");

    HunterFixture hunter{&caster};
    Aura explosive; explosive.info.Id=60053; explosive.caster=caster.guid;
    target.periodic.aura=&explosive;
    expect(hunter.HasExplosiveShotTicking(&target),"actual rank-four Explosive Shot aura was not detected");
    explosive.caster=999;
    expect(!hunter.HasExplosiveShotTicking(&target),"another hunter's aura blocked Explosive Shot");
    explosive.caster=caster.guid; explosive.duration=500;
    expect(!hunter.HasExplosiveShotTicking(&target),"expired Explosive Shot tail blocked recast");

    ReadinessFixture readiness;
    readiness.spells[19434]={19434,0,1};
    readiness.spells[2643]={2643,0,2};
    readiness.spells[BESTIAL_WRATH_1]={BESTIAL_WRATH_1,10000,0};
    for (uint32 id:{uint32(19434),uint32(2643),BESTIAL_WRATH_1}) spellMgr.spells[id].Id=id;
    SpellInfo readinessSpell{READINESS_1};
    readiness.OnSpellGo(&readinessSpell);
    expect(!readiness.spells[19434].spentCharges,"Readiness did not replenish partially spent charge pool");
    expect(!readiness.spells[2643].spentCharges,"Readiness did not replenish exhausted charge pool");
    expect(readiness.spells[BESTIAL_WRATH_1].cooldown==10000,"Readiness reset excluded Bestial Wrath");

    Unit pet;
    caster.bot=true; caster.pet=&pet; pet.owner=&caster;
    KillCommandFixture command{&caster,&caster};
    expect(command.CheckCast()==SPELL_CAST_OK,"valid NPCBot pet rejected Kill Command");
    pet.alive=false;
    expect(command.CheckCast()==SPELL_FAILED_NO_PET,"dead NPCBot pet accepted Kill Command");
    pet.alive=true; pet.map=2;
    expect(command.CheckCast()==SPELL_FAILED_NO_PET,"off-map NPCBot pet accepted Kill Command");
    pet.map=1;
    command.HandleBotHit();
    expect(caster.auras[KILL_COMMAND_HUNTER].stacks==3 && pet.auras[KILL_COMMAND_PET].stacks==3 &&
        !caster.auras[KILL_COMMAND_HUNTER].charges && !pet.auras[KILL_COMMAND_PET].charges,
        "Kill Command did not initialize synchronized owner/pet stacks");
    PetFixture petAI{&pet,&caster};
    SpellInfo bite{17253}; bite.petBasic=true;
    SpellNonMeleeDamage damageInfo;
    ProcEventInfo proc{&pet};
    KillCommandPetFixture procAura{&pet.auras[KILL_COMMAND_PET]};
    for (int32 expected:{160,140,120})
    {
        int32 damage=100;
        petAI.ApplyClassDamageMultiplierSpell(damage,damageInfo,&bite,0,false);
        expect(damage==expected,"Kill Command damage did not use current stack once");
        procAura.HandleProc(nullptr,proc);
    }
    expect(procAura.prevented && !caster.auras[KILL_COMMAND_HUNTER].stacks && !pet.auras[KILL_COMMAND_PET].stacks,
        "pet attacks failed to consume synchronized Kill Command stacks");
    int32 damage=100;
    petAI.ApplyClassDamageMultiplierSpell(damage,damageInfo,&bite,0,false);
    expect(damage==100,"spent Kill Command still increased damage");
    command.HandleBotHit();
    damage=100; bite.petBasic=false;
    petAI.ApplyClassDamageMultiplierSpell(damage,damageInfo,&bite,0,false);
    expect(damage==100,"Kill Command boosted a spell outside its actual family mask");
    ForwardPetAI petForward{&caster};
    CreatureForwardFixture forward{nullptr,&petForward};
    damage=100;
    forward.ApplyBotDamageMultiplierMelee(damage,damageInfo,&bite,0,false);
    expect(damage==130,"hunter pet melee spells did not reach their damage hook");
    caster.botClass=9; damage=100;
    forward.ApplyBotDamageMultiplierMelee(damage,damageInfo,&bite,0,false);
    expect(damage==100,"hunter-only bridge modified another pet class");
    petForward.owner=nullptr; damage=100;
    forward.ApplyBotDamageMultiplierMelee(damage,damageInfo,&bite,0,false);
    expect(damage==100,"ownerless pet reached the hunter damage hook");
    caster.bot=false; caster.player=true;
    expect(command.CheckCast()==SPELL_CAST_OK,"player Kill Command validation regressed");
    uint32 casts=caster.casts; command.HandleBotHit();
    expect(caster.casts==casts,"NPCBot handler duplicated player's normal aura route");
}
}
'''
    rogue_methods = "\n".join(method(rogue, signature) for signature in (
        "void AddComboPoints(", "bool CanUseRogueOpener(", "bool TryRogueOpener("))
    dk_methods = "\n".join(method(dk, signature) for signature in (
        "bool HasRimeProc(", "void ConsumeRimeProc(", "bool HaveRunes(SpellInfo const*",
        "void SpendRunes(", "bool DoBloodActions("))
    command_source = definition(scripts, "class spell_hun_kill_command :")
    pet_command_source = definition(scripts, "class spell_hun_kill_command_pet :")
    replacements = {
        "ROGUE_METHODS": rogue_methods,
        "ROGUE_RESET": definition(rogue, "if (combopointsSpent)"),
        "DK_METHODS": dk_methods,
        "HUNTER_METHOD": method(hunter, "bool HasExplosiveShotTicking("),
        "READINESS_BODY": definition(hunter, "if (baseId == READINESS_1)"),
        "PET_METHOD": method(pet, "void ApplyClassDamageMultiplierSpell("),
        "PET_FORWARD_METHOD": definition("src/server/game/Entities/Creature/Creature.cpp",
            "void Creature::ApplyBotDamageMultiplierMelee(int32&").replace("Creature::", "", 1),
        "KILL_COMMAND_METHODS": inner(command_source, "SpellCastResult CheckCast(") + "\n" +
                                inner(command_source, "void HandleBotHit("),
        "KILL_COMMAND_PET_METHOD": inner(pet_command_source, "void HandleProc("),
    }
    for key in sorted(replacements, key=len, reverse=True):
        support = support.replace(key, replacements[key])
    return support, "", "MeleeRotationCases::Run();"
