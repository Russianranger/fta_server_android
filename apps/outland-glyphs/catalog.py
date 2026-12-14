"""The requested glyphs, their native identities, and Outland recipe distribution."""
from pathlib import Path

ROOT = Path(r'G:\Codex_Workspace\DeploymentArtifacts\Outland_Glyphs_20261017')
REPO = Path(__file__).resolve().parents[2]

# A recipe can be bought from either member of a faction pair; vendor conditions gate each seller separately.
VENDORS = {
    'hellfire': ((17657, 946), (17585, 947)),
    'cenarion': ((17904, 942),),
    'shatar': ((21432, 935),),
    'lower_city': ((21655, 1011),),
    'keepers': ((21643, 989),),
    'consortium': ((20242, 933), (23007, 933)),
    'aldor': ((19321, 932),),
    'scryers': ((19331, 934),),
    'shattered_sun': ((25032, 1077),),
}

DEFINITIONS = [
    ('PATIENT_CLAWS', 'Patient Claws', 11, 'cenarion',
     "Tooth and Claw reduces the damage of the enemy's next two melee attacks against you by 15% each, "
     'replacing its single 25% reduction.'),
    ('ROLLING_THUNDER', 'Rolling Thunder', 1, 'hellfire',
     'Thunder Clap spreads your Rend to all enemies it hits at 50% strength and costs 5 less Rage.'),
    ('INTERVENING_GUARD', 'Intervening Guard', 1, 'hellfire',
     'After Intervene intercepts an attack, the protected ally gains an absorb shield for 6 sec. '
     'The shield absorbs damage equal to 5% of your maximum health.'),
    ('OVERFLOWING_STORM', 'Overflowing Storm', 2, 'shatar',
     'Divine Storm converts 20% of its overhealing into an absorb shield on you for 15 sec, '
     'up to 5% of your maximum health.'),
    ('GUIDING_JUDGEMENT', 'Guiding Judgement', 2, 'aldor',
     'Judging an enemy increases the healing of your next Holy Shock within 6 sec by 15%.'),
    ('SPLIT_FANGS', 'Split Fangs', 3, 'consortium',
     'Cobra Shot and Chimera Shot strike one additional nearby enemy for 30% damage. '
     'The additional hit grants no resources and has no sting effects.'),
    ('SHARED_QUIVER', 'the Shared Quiver', 3, 'cenarion',
     'Alternating Aimed Shot and Multi-Shot within 6 sec increases the damage of the second shot by 15%. '
     'This does not grant additional charges.'),
    ('CONTROLLED_RUSH', 'Controlled Rush', 4, 'lower_city',
     "When Adrenaline Rush ends, you retain 25 of its bonus maximum Energy for 5 sec. "
     'This does not restore Energy.'),
    ('VENOMOUS_SHIV', 'Venomous Shiv', 4, 'lower_city',
     'Shiv empowers your next Envenom within 6 sec, extending its increased poison-application chance by 2 sec.'),
    ('SHADOW_REHEARSAL', 'Shadow Rehearsal', 4, 'consortium',
     'Your first successful Ambush during each Shadow Dance refunds 10 Energy.'),
    ('EARTHEN_SHELTER', 'Earthen Shelter', 7, 'keepers',
     "Earth Shield's final charge also grants its target an absorb shield for 5 sec, "
     "absorbing damage equal to 15% of the target's maximum health."),
    ('TEMPERED_COMBUSTION', 'Tempered Combustion', 8, 'keepers',
     'Combustion lasts 5 sec longer, but its critical strike chance and critical strike damage bonuses '
     'are reduced by 20%.'),
    ('GLACIAL_SPLITTING', 'Glacial Splitting', 8, 'scryers',
     'Ice Lance strikes one additional nearby enemy for 70% damage.'),
    ('CONCENTRATED_SEED', 'the Concentrated Seed', 9, 'scryers',
     "Seed of Corruption's explosion deals 15% more damage, but its radius is reduced by 3 yards."),
    ('LEGIONS_ADVANCE', "the Legion's Advance", 9, 'shattered_sun',
     "After your Felguard's Intercept hits an enemy, its next Cleave within 5 sec deals 25% more damage. "
     'This effect cannot occur more than once every 15 sec.'),
    ('SEARING_FOCUS', 'Searing Focus', 9, 'scryers',
     'Searing Pain critical strikes reduce the cast time of your next Soul Fire by 0.2 sec, stacking up to 3 times.'),
    ('LUNAR_CLAWS', 'Lunar Claws', 11, 'cenarion',
     'Mangle (Cat) and Shred extend your Moonfire on the target by 2 sec, '
     'up to 6 additional seconds per application.'),
    ('GROVES_EXCHANGE', "the Grove's Exchange", 11, 'cenarion',
     "Lifebloom's final bloom redirects 25% of its overhealing to one nearby injured ally. "
     'This does not apply Lifebloom.'),
    ('TURNING_MOON', 'the Turning Moon', 11, 'shatar',
     'When Solar Eclipse expires, the cast time of your next Starfire is reduced by 20%. '
     'When Lunar Eclipse expires, the cast time of your next Wrath is reduced by 20%.'),
    ('SOLITARY_PURSUIT', 'Solitary Pursuit', 3, 'hellfire',
     'While Lone Wolf is active, Aimed Shot and Multi-Shot increase your movement speed by 20% for 3 sec. '
     'This effect cannot occur more than once every 6 sec.'),
    ('HUNTERS_REFUGE', "the Hunter's Refuge", 3, 'consortium',
     'Deterrence heals you for 3% of your maximum health each second, but its cooldown is increased by 30 sec.'),
    ('STILL_MIND', 'the Still Mind', 5, 'shatar',
     'While your primary Mind Sear target is afflicted by your Shadow Word: Pain, Mind Sear applies '
     'Shadow Word: Pain to other enemies it hits at 50% of its normal duration. '
     'Does not refresh your existing Shadow Word: Pain.'),
    ('WRAITHWARD', 'Wraithward', 6, 'shattered_sun',
     'Leaving Wraith Walk grants an absorb shield for 4 sec, absorbing damage equal to 10% of your maximum health.'),
    ('GOREBOUND_CIRCLE', 'the Gorebound Circle', 6, 'shattered_sun',
     "Increases Gorefiend's Grasp's collection radius by 5 yards, but increases its cooldown by 15 sec."),
    ('CONTROLLED_FAULTS', 'Controlled Faults', 7, 'keepers',
     'Earthquake slows enemies inside its area by 30% instead of randomly knocking them down.'),
    ('RETURNING_HAUNT', 'Returning Haunt', 9, 'lower_city',
     "Haunt's returning heal redirects 25% of its overhealing to one nearby injured party or raid member."),
    ('EMPOWERED_BOND', 'the Empowered Bond', 9, 'consortium',
     'Demonic Empowerment also reduces the damage you take by 10% for 6 sec.'),
    ('FAR_ROAR', 'the Far Roar', 11, 'cenarion',
     "Increases Stampeding Roar's radius to 20 yards."),
]

GLYPHS = [dict(key=key, name='Glyph of ' + name, character_class=cls, vendors=VENDORS[rep],
               major=i < 19, skill=325 if i < 19 else 300, description=text,
               item=985000 + i, aura=985100 + i, application=985200 + i,
               craft=985300 + i, recipe=985400 + i, property=1500 + i, skill_ability=985000 + i)
          for i, (key, name, cls, rep, text) in enumerate(DEFINITIONS)]

HELPERS = {
    'INTERVENING_ABSORB': 985500, 'OVERFLOWING_ABSORB': 985501, 'EARTHEN_ABSORB': 985502,
    'WRAITHWARD_ABSORB': 985503, 'FANGS_NATURE': 985510, 'FANGS_CHIMERA': 985511,
    'SPLITTING_FROST': 985512, 'GUIDING_HEAL': 985520,
    'QUIVER_AIMED': 985521, 'QUIVER_MULTI': 985522, 'RUSH_TAIL': 985523, 'VENOMOUS_READY': 985524,
    'LEGION_READY': 985525, 'LEGION_COOLDOWN': 985526, 'SEARING_STACK': 985527,
    'TURNING_STARFIRE': 985528, 'TURNING_WRATH': 985529, 'PURSUIT_SPEED': 985530,
    'PURSUIT_COOLDOWN': 985531, 'REFUGE_HEAL': 985532, 'FAULTS_SLOW': 985533,
    'RETURNED_HEAL': 985534, 'BOND_DEFENSE': 985535,
}
