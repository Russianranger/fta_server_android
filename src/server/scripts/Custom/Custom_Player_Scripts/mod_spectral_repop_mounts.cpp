/*
 * This file is part of a custom AzerothCore module.
 *
 * Feature:
 *  - When a player repops at a graveyard (after releasing spirit), automatically apply:
 *      * Spectral Gryphon (spell 300354) if on Outland (530) or Northrend (571)
 *      * Spectral Tiger  (spell 300355) if on Eastern Kingdoms (0) or Kalimdor (1)
 *  - Excluded zones (no mount): 3487, 3430, 4080, 3524, 3557, 3525
 *  - Remove the mount aura as soon as the player is alive again (resurrection/login).
 *
 * Config:
 *  - SpectralRepop.Gryphon.Enable (bool, default: 1)  // Outland/Northrend
 *  - SpectralRepop.Tiger.Enable   (bool, default: 1)  // Eastern Kingdoms/Kalimdor
 */

#include "ScriptMgr.h"
#include "Player.h"
#include "Log.h"
#include "Config.h"
#include "Map.h"

namespace
{
    // Spells
    static constexpr uint32 SPELL_SPECTRAL_GRYPHON = 300354;
    static constexpr uint32 SPELL_SPECTRAL_TIGER = 300355;

    // Maps
    static constexpr uint32 MAP_ID_EASTERN_KINGDOMS = 0;
    static constexpr uint32 MAP_ID_KALIMDOR = 1;
    static constexpr uint32 MAP_ID_OUTLAND = 530;
    static constexpr uint32 MAP_ID_NORTHREND = 571;

    // Zone exclusions (no mount in these zones)
    // 3487 (Silvermoon), 3430 (Eversong), 4080 (Isle of Quel'Danas),
    // 3524 (Azuremyst), 3557 (The Exodar), 3525 (Bloodmyst)
    static constexpr uint32 EXCLUDED_ZONES[] = { 3487, 3430, 4080, 3524, 3557, 3525 };

    struct RepopConfig
    {
        bool gryphonEnabled = true; // Outland/Northrend
        bool tigerEnabled = true; // EK/Kalimdor
    };

    inline RepopConfig ReadConfig()
    {
        RepopConfig cfg;
        cfg.gryphonEnabled = sConfigMgr->GetOption<bool>("SpectralRepop.Gryphon.Enable", true);
        cfg.tigerEnabled = sConfigMgr->GetOption<bool>("SpectralRepop.Tiger.Enable", true);
        return cfg;
    }

    inline bool IsExcludedZone(uint32 zoneId)
    {
        for (uint32 z : EXCLUDED_ZONES)
            if (z == zoneId)
                return true;
        return false;
    }

    inline bool GryphonAllowedHere(Player* player, bool enabled)
    {
        if (!enabled) return false;
        uint32 mapId = player->GetMapId();
        return mapId == MAP_ID_OUTLAND || mapId == MAP_ID_NORTHREND;
    }

    inline bool TigerAllowedHere(Player* player, bool enabled)
    {
        if (!enabled) return false;
        uint32 mapId = player->GetMapId();
        return mapId == MAP_ID_EASTERN_KINGDOMS || mapId == MAP_ID_KALIMDOR;
    }

    inline uint32 SelectRepopMountSpell(uint32 mapId, RepopConfig const& cfg)
    {
        if ((mapId == MAP_ID_EASTERN_KINGDOMS || mapId == MAP_ID_KALIMDOR) && cfg.tigerEnabled)
            return SPELL_SPECTRAL_TIGER;

        if ((mapId == MAP_ID_OUTLAND || mapId == MAP_ID_NORTHREND) && cfg.gryphonEnabled)
            return SPELL_SPECTRAL_GRYPHON;

        return 0; // Disabled or not a handled map
    }

    inline void RemoveRepopMountAuras(Player* p)
    {
        if (!p)
            return;
        p->RemoveAurasDueToSpell(SPELL_SPECTRAL_GRYPHON);
        p->RemoveAurasDueToSpell(SPELL_SPECTRAL_TIGER);
    }

    inline void MaybeCastRepopMount(Player* p)
    {
        if (!p)
            return;

        if (p->IsAlive())
            return;

        const uint32 zoneId = p->GetZoneId();
        if (IsExcludedZone(zoneId))
            return;

        const RepopConfig cfg = ReadConfig();
        if (!cfg.gryphonEnabled && !cfg.tigerEnabled)
            return;

        const uint32 mapId = p->GetMapId();
        const uint32 spellId = SelectRepopMountSpell(mapId, cfg);
        if (!spellId)
            return;

        if (p->HasMountedAura())
            return;

        p->CastSpell(p, spellId, /*triggered=*/true);
        LOG_DEBUG("scripts", "SpectralRepopMounts: cast {} (zone {}, map {})", spellId, zoneId, mapId);
    }

    class SpectralRepopMounts_PlayerScript : public PlayerScript
    {
    public:
        SpectralRepopMounts_PlayerScript() : PlayerScript("SpectralRepopMounts_PlayerScript") {}

        void OnPlayerReleasedGhost(Player* player) override
        {
            MaybeCastRepopMount(player);
        }

        void OnPlayerResurrect(Player* player, float /*restorePercent*/, bool& /*applySickness*/) override
        {
            RemoveRepopMountAuras(player);
        }
    };
}

class spell_spectral_repop_mount_defense : public SpellScriptLoader
{
public:
    spell_spectral_repop_mount_defense() : SpellScriptLoader("spell_spectral_repop_mount_defense") {}

    class spell_spectral_repop_mount_defense_AuraScript : public AuraScript
    {
        PrepareAuraScript(spell_spectral_repop_mount_defense_AuraScript);

        bool Validate(SpellInfo const* /*spellInfo*/) override
        {
            return sSpellMgr->GetSpellInfo(SPELL_SPECTRAL_GRYPHON) &&
                sSpellMgr->GetSpellInfo(SPELL_SPECTRAL_TIGER);
        }

        void OnApply(AuraEffect const* /*aurEff*/, AuraEffectHandleModes /*mode*/)
        {
            Unit* target = GetTarget();
            if (!target)
                return;

            Player* player = target->ToPlayer();
            if (!player)
                return;

            const bool gryphonEnabled = sConfigMgr->GetOption<bool>("SpectralRepop.Gryphon.Enable", true);
            const bool tigerEnabled = sConfigMgr->GetOption<bool>("SpectralRepop.Tiger.Enable", true);

            const uint32 spellId = GetSpellInfo()->Id;
            const uint32 zoneId = player->GetZoneId();

            if (player->IsAlive() || IsExcludedZone(zoneId))
            {
                RemoveSelf(spellId, player);
                return;
            }

            if (spellId == SPELL_SPECTRAL_GRYPHON)
            {
                if (!GryphonAllowedHere(player, gryphonEnabled))
                    RemoveSelf(spellId, player);
            }
            else if (spellId == SPELL_SPECTRAL_TIGER)
            {
                if (!TigerAllowedHere(player, tigerEnabled))
                    RemoveSelf(spellId, player);
            }
        }

        void RemoveSelf(uint32 spellId, Player* player)
        {
            player->RemoveAurasDueToSpell(spellId);
            LOG_DEBUG("scripts",
                "spell_spectral_repop_mount_defense: removed aura {} from player {} (zone {}, map {}, alive={})",
                spellId, player->GetGUID().ToString(), player->GetZoneId(), player->GetMapId(), player->IsAlive());
        }

        void Register() override
        {
            OnEffectApply += AuraEffectApplyFn(
                spell_spectral_repop_mount_defense_AuraScript::OnApply,
                EFFECT_0, SPELL_AURA_MOUNTED, AURA_EFFECT_HANDLE_REAL_OR_REAPPLY_MASK);
        }
    };

    AuraScript* GetAuraScript() const override
    {
        return new spell_spectral_repop_mount_defense_AuraScript();
    }
};

void AddSC_mod_spectral_repop_mounts()
{
    new SpectralRepopMounts_PlayerScript();
    new spell_spectral_repop_mount_defense();
}
