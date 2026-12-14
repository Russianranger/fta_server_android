"""Item 296 budgets and new native spell definitions for the three artifact entries."""
from pathlib import Path
import sys

REPO = Path(__file__).resolve().parents[2]
ROOT = Path(r'G:\Codex_Workspace\DeploymentArtifacts\Artifact_Arsenal_296_20261019').resolve()
SQL = REPO/'data/sql/updates/pending_db_world/rev_20261019230000_artifact_arsenal_296_zz_custom.sql'
sys.path.insert(0,r'G:\WoW Stuff\Tools-master\SpellVisualAuthoring')
from native_io import DBC

ITEMS = {
    900960: dict(name="Dragonslayer's Edge",damage=(1160,1740),delay=3600,
        stats=((4,270),(7,255),(32,145),(44,145),(36,100)),sockets=(2,2,2),spell=901600,
        description='A dragon does not fear the first cut. It fears the last.'),
    900961: dict(name='Legionbreaker - Scaleshard',damage=(624,936),delay=2400,
        stats=((4,120),(7,175),(12,70),(14,60),(37,60),(31,55)),sockets=(2,8,0),spell=901606,
        description='The mountain remembers every blow.'),
    900962: dict(name='Legionbreaker - Scale of the Earth-Warder',damage=(0,0),delay=0,
        stats=((4,145),(7,230),(12,80),(15,75),(48,220),(14,65)),sockets=(8,4,0),spell=901612,
        armor=10450,block=340,description='Let them break themselves upon the world.')
}

BINDINGS = {
    901600:'spell_artifact_dragonslayers_heart',901606:'spell_artifact_heart_of_deep_earth',
    901607:'spell_artifact_faultline',901612:'spell_artifact_earthwarders_covenant',
    901610:'spell_artifact_arsenal_absorb',901613:'spell_artifact_arsenal_absorb',
    901602:'spell_artifact_arsenal_burst',901608:'spell_artifact_arsenal_burst',
    901609:'spell_artifact_arsenal_burst',901615:'spell_artifact_arsenal_burst'
}
BURSTS = (901602,901608,901609,901615)
PROCS = ((901600,20,3,750,0),(901606,20,2,10000,0),(901612,1048576,3,0,2))
SPELL_IDS = (901600,901601,901602,901603,901606,901607,901608,901609,901610,901611,
    901612,901613,901614,901615)


def spell_rows(table):
    rows = []

    def spell(identifier,name,description='',duration=0,school=1,icon=1,visual=0,**values):
        row = {key:'' if kind == 'string' else 0 for key,kind,code in table.fields}
        row.update(ID=identifier,CastingTimeIndex=1,RangeIndex=13,EquippedItemClass=-1,
            ProcChance=100,BaseLevel=1,SpellLevel=1,SchoolMask=school,DurationIndex=duration,
            SpellIconID=icon,SpellPriority=50,**values)
        row.update({'Name_Lang[0]':name,'Description_Lang[0]':description,
            'Name_Lang_Mask':0xFF01,'Description_Lang_Mask':0xFF01,'SpellVisualID[0]':visual,
            'EffectChainAmplitude[0]':1.,'EffectChainAmplitude[1]':1.,'EffectChainAmplitude[2]':1.})
        rows.append(row)
        return row

    def effect(row,kind,target=1,aura=0,amount=0,index=0,**values):
        row.update({f'Effect[{index}]':kind,f'ImplicitTargetA[{index}]':target,
            f'EffectAura[{index}]':aura,f'EffectDieSides[{index}]':1,
            f'EffectBasePoints[{index}]':amount-1})
        for name,value in values.items():
            row[f'{name}[{index}]'] = value

    def burst(identifier,name,base,school,radius,visual,icon,description):
        # Suppress caster/weapon proc recursion while keeping normal threat and target reactions.
        row = spell(identifier,name,description,school=school,visual=visual,icon=icon,
            AttributesExC=0x10000,AttributesExD=0x800000)
        effect(row,2,target=16,amount=base,EffectRadiusIndex=radius)
        return row

    row = spell(901600,"Heart of the Dragonslayer",
        'Your direct melee hits brand the enemy for 12 sec. At 5 brands, or 3 below 20% health, '
        'Wyrmfall deals 2,400 plus 60% of your attack power as Fire damage to up to 5 engaged enemies '
        'within 8 yards. Dragonkin take 25% more damage. Detonation grants 12% melee haste for 6 sec. '
        'Brands can be gained once every 0.75 sec.',Attributes=0xC0,ProcTypeMask=20,icon=1548)
    effect(row,6,aura=4)
    row = spell(901601,'Cinderbrand','The next detonation draws nearer.',duration=29,school=4,
        CumulativeAura=5,icon=1548)
    effect(row,6,target=6,aura=4)
    row['AuraDescription_Lang[0]'] = ('Marked by the Dragonslayer. At 5 brands, or 3 below 20% health, '
        'erupts in dragonfire.')
    row['AuraDescription_Lang_Mask'] = 0xFF01
    burst(901602,'Wyrmfall',2400,4,14,963,1548,'Dragonfire erupts from a shattered Cinderbrand.')
    row = spell(901603,"Slayer's Momentum",'Melee attack speed increased by 12%.',duration=32,icon=1548)
    effect(row,6,aura=138,amount=12)
    row = spell(901606,'Heart of Deep Earth',
        'Your direct melee critical strikes fracture the ground beneath the enemy, dealing 1,500 plus '
        '40% of your attack power as Physical damage. Two aftershocks follow, each dealing 900 plus 20% '
        'of your attack power as Fire damage. Each wave strikes up to 5 engaged enemies within 6 yards. '
        'Obsidian Scales absorbs 6% of your maximum health plus 25% of your attack power for 6 sec. '
        'Occurs once every 10 sec. With the matching shield, each rupture shortens Stoneheart\'s Repose by 3 sec.',
        Attributes=0xC0,ProcTypeMask=20,icon=2777)
    effect(row,6,aura=4)
    row = spell(901607,'Worldbreaker Faultline','Two aftershocks follow the first impact.',duration=27,icon=2777)
    effect(row,6,target=6,aura=226,amount=900,EffectAuraPeriod=1000)
    burst(901608,'Sundering Impact',1500,1,29,10703,2777,'The earth buckles beneath the blow.')
    burst(901609,'Worldbreaker Aftershock',900,4,29,145,2777,'A molten fault reverberates beneath your enemies.')
    row = spell(901610,'Obsidian Scales',
        'Absorbs damage equal to 6% of your maximum health plus 25% of your attack power.',duration=32,
        school=8,icon=3131,visual=13677)
    effect(row,6,aura=69,amount=1,EffectMiscValue=127)
    row = spell(901611,'Deep Earth Repose','The mountain is gathering its strength.',duration=1,
        Attributes=0x80000000,icon=2777)
    effect(row,6,aura=4)
    row = spell(901612,"Earth-Warder's Covenant",
        'After you suffer damage equal to 20% of your maximum health in combat, or are struck below '
        '35% health, Last Bastion absorbs damage equal to 20% of your maximum health plus 50% of '
        'your attack power for 8 sec. When it breaks or expires, Earthwarder\'s Reprisal deals 1,000 plus '
        '150% of the damage actually absorbed as Fire damage to up to 5 engaged enemies within 7 yards, '
        'capped at 30% of your maximum health plus 50% of your attack power. 30 sec recharge. '
        'Scaleshard\'s ruptures shorten the recharge by 3 sec.',Attributes=0xC0,ProcTypeMask=1048576,icon=3131)
    effect(row,6,aura=4)
    effect(row,6,aura=226,index=1,EffectAuraPeriod=1000)
    row = spell(901613,'Last Bastion',
        'Absorbs damage, storing the force of each blow for Earthwarder\'s Reprisal.',duration=31,
        school=8,icon=3131,visual=13677)
    effect(row,6,aura=69,amount=1,EffectMiscValue=127)
    row = spell(901614,"Stoneheart's Repose",'The Earth-Warder is gathering its strength.',duration=9,
        Attributes=0x80000000,icon=3131)
    effect(row,6,aura=4)
    burst(901615,"Earthwarder's Reprisal",1000,4,37,963,3131,
        'The force absorbed by Last Bastion erupts from the shield.')
    assert tuple(row['ID'] for row in rows) == SPELL_IDS
    return rows


def append_spells(raw):
    table = DBC('Spell',raw)
    rows = spell_rows(table)
    for row in rows:
        if row['ID'] in table.rows:
            assert table.rows[row['ID']] == row, ('Conflicting spell',row['ID'])
        else:
            table.put(row)
    table.verify_preserved()
    return table.encode()
