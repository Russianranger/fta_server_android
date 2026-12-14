#ifndef FTA_WELL_OF_ETERNITY_RAID_H
#define FTA_WELL_OF_ETERNITY_RAID_H

#include "Define.h"
#include "ObjectGuid.h"
#include "Position.h"
#include "../EncounterTelegraph.h"
#include "../PowerUps.h"

#include <vector>

class Creature;
class Unit;
class InstanceScript;

namespace FTAWell
{
    constexpr uint32 MAP_ID = 939;
    constexpr char INSTANCE_SCRIPT[] = "instance_fta_well_of_eternity";

    enum BossIds : uint32
    {
        BOSS_PEROTHARN,
        BOSS_AZSHARA,
        BOSS_MANNOROTH,
        BOSS_COUNT
    };

    enum CreatureIds : uint32
    {
        NPC_NOZDORMU = 939000,
        NPC_PEROTHARN = 939001,
        NPC_AZSHARA = 939002,
        NPC_MANNOROTH = 939003,
        NPC_VAROTHEN = 939004,
        NPC_ILLIDAN = 939005,
        NPC_ILLIDAN_FINALE = 939006,
        NPC_TYRANDE = 939007,
        NPC_MALFURION = 939008,
        NPC_CHROMIE = 939009,
        NPC_PORTAL_CORE = 939010,
        NPC_LEGION_GUARD = 939011,
        NPC_LEGION_ARCANIST = 939012,
        NPC_DREADLORD = 939013,
        NPC_DOOMGUARD = 939014,
        NPC_FELHOUND = 939015,
        NPC_ABYSSAL = 939016,
        NPC_HUNTING_EYE = 939020,
        NPC_MAGUS_FIRE = 939021,
        NPC_MAGUS_FROST = 939022,
        NPC_MAGUS_ARCANE = 939023,
        NPC_ROYAL_FOCUS = 939024,
        NPC_MAGICAL_BLADE = 939025,
        NPC_FINALE_DEMON = 939026,
        NPC_DRAGON_SOUL = 939027,
        NPC_NELTHARION = 939028,
        NPC_ALEXSTRASZA = 939029,
        NPC_YSERA = 939030,
        NPC_SORIDORMI = 939031,
        NPC_OLD_GOD_VOICE = 939032,
        NPC_SERVANT_HAND = 939035,
        NPC_ETERNAL_CHAMPION = 939037,
        NPC_ENCHANTED_HIGHMISTRESS = 939038,
        NPC_ROYAL_HANDMAIDEN = 939039,
        NPC_ENCHANTED_REFLECTION = 939040,
        NPC_ARCANE_BOMB = 939041,
        NPC_FINALE_BAT_RIDER = 939042,
        NPC_AZSHARA_IMAGE = 939043
    };

    enum GameObjectIds : uint32
    {
        GO_TRANSIT_DEVICE = 939000,
        GO_ROYAL_CACHE = 939001,
        GO_ASPECT_CACHE = 939002,
        GO_FINALE_FEL_PORTAL = 939003,
        GO_MALFURION_FEL_PORTAL = 939004
    };

    enum DataIds : uint32
    {
        DATA_PORTALS_CLOSED = 20,
        DATA_RAID_INTRO,
        DATA_SHORE_DEFENSE,
        DATA_OUTRO,
        DATA_PORTAL_CLOSED,
        DATA_START_SHORE,
        DATA_SHORE_READY,
        DATA_PORTAL_ACTIVE,
        DATA_ASPECTS_DONE,
        DATA_INTRO_READY,
        DATA_COURTYARD_ESCORT,
        DATA_COURTYARD_RESTART_REQUIRED,
        DATA_COURTYARD_RESTART,
        DATA_COURTYARD_RESET,
        DATA_COURTYARD_LEADER,
        DATA_FINALE_READY,
        DATA_FINALE_RESET,
        DATA_FINALE_WIPE,
        DATA_BOSS_ATTACKABLE = 1000,
        DATA_PEROTHARN_CLEAVE_WARNING = 1100,
        DATA_PEROTHARN_HIDING = 1101,
        DATA_PEROTHARN_DISCOVERED = 1102,
        DATA_AZSHARA_RAY = 1102
    };

    enum CourtyardActions : int32
    {
        ACTION_HOLD_COURTYARD_TRAFFIC = 3001,
        ACTION_RESET_COURTYARD_ESCORT
    };

    enum SpellIds : uint32
    {
        SPELL_FEL_IMPACT = 939100,
        SPELL_FIRE_IMPACT = 939101,
        SPELL_FROST_IMPACT = 939102,
        SPELL_ARCANE_IMPACT = 939103,
        SPELL_SHADOW_IMPACT = 939104,
        SPELL_LUNAR_HEAL = 939105,
        SPELL_NATURE_IMPACT = 939106,
        SPELL_FTA_FEL_TRASH_EXPLOSION = 976030,
        SPELL_VISUAL_KIT_FTA_FEL_TRASH_SHOCKWAVE = 976131,
        SPELL_VISUAL_KIT_FTA_FEL_BOSS_SHOCKWAVE = 12785,
        SPELL_ILLIDAN_SHADOWCLOAK = 939107,
        SPELL_PEROTHARN_CORRUPTING_TOUCH = 939108,
        SPELL_PEROTHARN_DRAIN_ESSENCE = 939109,
        SPELL_PEROTHARN_SHADOWCLOAK = 939110,
        SPELL_PEROTHARN_ENFEEBLED = 939111,
        SPELL_PEROTHARN_EASY_PREY = 939112,
        SPELL_PEROTHARN_FEL_QUICKENING = 939113,
        SPELL_PEROTHARN_ENDLESS_FRENZY = 939114,
        SPELL_PEROTHARN_DRAIN_CHANNEL = 939115,
        SPELL_PEROTHARN_VOID_ERUPTION = 939116,
        SPELL_MAGUS_FIREBALL = 939117,
        SPELL_MAGUS_ICE_FLING = 939118,
        SPELL_MAGUS_FIREBOMB = 939119,
        SPELL_MAGUS_BLADES_ICE = 939120,
        SPELL_MAGUS_BLAST_WAVE = 939121,
        SPELL_MAGUS_ARCANE_SHOCK = 939122,
        SPELL_MAGUS_ARCANE_BOMB_IMPACT = 939123,
        SPELL_MAGUS_ARCANE_BOMB_SLOW = 939124,
        SPELL_AZSHARA_GLACIAL_RAY = 920089,
        SPELL_AZSHARA_GLACIAL_RAY_MARK = 939126,
        SPELL_AZSHARA_GLACIAL_RAY_IMPACT = 920090,
        SPELL_AZSHARA_SERVANT_FEAR = 939130,
        SPELL_ILLIDAN_ESSENCE_INTERRUPT = 939131,
        SPELL_MAGUS_ICE_LANCE = 939132,
        SPELL_MAGUS_FIRE_SPLASH = 939144,
        SPELL_MAGUS_FROST_SPLASH = 939145,
        SPELL_MANNOROTH_WITHERING_FLAMES = 939147,
        SPELL_MANNOROTH_FIRE_NOVA = 939148,
        SPELL_MANNOROTH_FIRE_NOVA_VISUAL = 977016,
        SPELL_MANNOROTH_PIERCED_ARMOR = 939149,
        SPELL_MANNOROTH_FIRESTORM = 939150,
        SPELL_MANNOROTH_PORTAL_FIRESTORM = 939151,
        SPELL_TYRANDE_LUNAR_SHOT = 939152,
        SPELL_MALFURION_SEAL_PORTAL = 939153,
        SPELL_BAT_RIDER_FLAME = 939154,
        SPELL_BLADE_SPARKLES = 57718,
        SPELL_BERSERK = 26662
    };

    // Returned pointers are for immediate use within the current map update only.
    std::vector<Unit*> GetRaidTargets(Creature* source, float range = 150.0f);
    Creature* GetActor(Creature const& source, uint32 entry);
    bool HasLivingPlayer(Creature const& source, float range = 150.0f);
    void WarnHazard(Creature& source, EncounterTelegraph::Collection& warnings, Position const& position,
        EncounterTelegraph::Geometry geometry, EncounterTelegraph::Theme theme, float extent, uint32 durationMs);
    void HitHazard(Creature& source, Position const& position, EncounterTelegraph::Geometry geometry,
        EncounterTelegraph::Theme theme, float extent, uint32 spellId, int32 damage);
    void HitFrontal(Creature& source, float extent, uint32 spellId, int32 damage);
    void CastRaidDamage(Creature& source, uint32 spellId, int32 damage, float range = 150.0f);
    void HealRaid(Creature& source, Position const& position, float radius, int32 amount);
    ObjectGuid SpawnRaidPowerUp(Creature& source, PowerUps::Type type, Position const& position);
}

#endif
