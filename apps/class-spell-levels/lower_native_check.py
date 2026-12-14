"""Buy every corrected ordinary class ability through the native multitrainer route."""
import traceback

import native_check as native
from lower_release import PLAN, ROOT, initial

REPORT = dict(passed=False, mode_name='lower_alignment', tests=[], cleanup=[],
              mode='Native build-12340 trainer packets; GM mode off; disposable characters')
native.base.ROOT = ROOT
native.base.REPORT = REPORT
CLASSES = {1: (1, 'Warrior'), 2: (1, 'Paladin'), 3: (3, 'Hunter'), 4: (1, 'Rogue'),
           5: (1, 'Priest'), 7: (2, 'Shaman'), 8: (1, 'Mage'), 9: (1, 'Warlock'), 11: (4, 'Druid')}


def check(label, evidence):
    REPORT['tests'].append(dict(test=label, evidence=evidence))
    initial.save(ROOT / 'Reports/Native_Progress.json', REPORT)
    print('PASS:', label, flush=True)


def main():
    rows = initial.query('SELECT * FROM trainer_spell ORDER BY TrainerId,SpellId')
    trainers = {(int(r['TrainerId']), int(r['SpellId'])): r for r in rows}
    ranks = initial.query('SELECT * FROM spell_ranks ORDER BY first_spell_id,`rank`')
    previous = {}
    groups = {}
    for row in ranks:
        root = int(row['first_spell_id'])
        spell = int(row['spell_id'])
        if root in groups:
            previous[spell] = groups[root]
        groups[root] = spell
    required = {}
    for row in initial.query('SELECT * FROM spell_required ORDER BY spell_id,req_spell'):
        required.setdefault(int(row['spell_id']), []).append(int(row['req_spell']))
    targets = {(r['class_id'], r['spell']): r for r in PLAN['targets']}
    initial.save(ROOT / 'Reports/Native_Inputs.json', dict(targets=list(targets.values()),
        prerequisites=required, previous_rank=previous))
    for cls, (race, label) in CLASSES.items():
        name = 'Lower' + label.lower()
        with native.base.fixture(race, cls, name) as (client, guid, spawn):
            trainer = spawn(601061)
            command = lambda text: native.command(client, guid, text)
            command('.modify money 100000000')
            tbc = False
            for target in sorted((r for (c, _), r in targets.items() if c == cls),
                                 key=lambda r: (r['after'], r['spell'])):
                spell, level = target['spell'], target['after']
                if level > 60 and not tbc:
                    # Reward only this disposable character's existing TBC progression marker.
                    for text in ('.quest add 66008', '.quest complete 66008', '.quest reward 66008'):
                        command(text)
                    client.command('.save')
                    assert initial.query('SELECT quest FROM acore_characters.character_queststatus_rewarded '
                        f'WHERE guid={guid} AND quest=66008'), 'Fixture TBC progression marker was not rewarded'
                    tbc = True
                command('.unlearn ' + str(spell))
                client.learned.discard(spell)
                row = trainers[target['trainer'], spell]
                prerequisites = {int(row['ReqAbility' + str(i)]) for i in (1, 2, 3)}
                prerequisites.update(required.get(spell, []))
                prerequisites.add(previous.get(spell, 0))
                for prerequisite in sorted(prerequisites - {0}):
                    command('.learn ' + str(prerequisite))
                if int(row['ReqSkillLine']):
                    command('.setskill ' + str(row['ReqSkillLine']) + ' ' + str(row['ReqSkillRank']) + ' 450')
                if level > 1:
                    command('.character level ' + name + ' ' + str(level - 1))
                    listed = native.catalog(client, trainer, label)
                    assert listed.get(spell) == dict(state=1, level=level), (spell, listed.get(spell))
                    client.buy(trainer, spell, success=False)
                command('.character level ' + name + ' ' + str(level))
                listed = native.catalog(client, trainer, label)
                assert listed.get(spell) == dict(state=0, level=level), (spell, listed.get(spell))
                client.buy(trainer, spell)
                assert spell in client.learned, spell
                check(label + ': ' + target['name'] + ' ' + target['rank'] + ' at ' + str(level),
                      dict(spell=spell, level=level, below_level_rejected=level > 1,
                           learned=True, prerequisites=sorted(prerequisites - {0}),
                           expansion='TBC' if tbc else 'Vanilla', gm_mode=False))
    assert len(REPORT['tests']) == 51
    REPORT['passed'] = True


if __name__ == '__main__':
    try:
        main()
    except Exception:
        REPORT['failure'] = traceback.format_exc()
        raise
    finally:
        initial.save(ROOT / 'Reports/Native.json', REPORT)
