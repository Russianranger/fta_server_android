"""Merge the glyph records into the maintained loose Patch_Races authoring DBCs."""
from contextlib import ExitStack
from pathlib import Path
import os
import shutil

from author import NAMES
from catalog import GLYPHS, HELPERS, ROOT
from glyph_common import digest, module, save, load
from native_io import DBC


def identities(name):
    if name == 'Spell':
        return {g[key] for g in GLYPHS for key in ('aura', 'application', 'craft')} | set(HELPERS.values())
    if name == 'GlyphProperties':
        return {g['property'] for g in GLYPHS}
    if name == 'SkillLineAbility':
        return {g['skill_ability'] for g in GLYPHS}
    return {g[key] for g in GLYPHS for key in ('item', 'recipe')}


def main():
    output = ROOT / 'Authoring'
    receipt = output / 'Installed.json'
    if receipt.exists():
        assert all(digest(row['target']) == row['after'] for row in load(receipt)['files'])
        return
    publisher = module('outland_authoring_leases', 'apps/world-discoveries/deploy.py')
    files = []
    with ExitStack() as stack:
        for name in ('server-dbc-write', 'server-dbc-write.lock', 'client-archive-write', 'client-archive-write.lock'):
            stack.enter_context(publisher.lease(name))
        for name in NAMES:
            target = Path(r'G:\WoW Stuff\Patch_Races\DBFilesClient') / (name + '.dbc')
            original = target.read_bytes()
            before = output / 'Before' / target.name
            staged = output / 'After' / target.name
            before.parent.mkdir(parents=True, exist_ok=True)
            staged.parent.mkdir(parents=True, exist_ok=True)
            before.write_bytes(original)
            actual = DBC(name, original)
            canonical = DBC(name, (ROOT / 'Payload/dbc' / target.name).read_bytes())
            added = identities(name)
            assert not added & set(actual.rows), ('Authoring namespace collision', name)
            for identity in sorted(added):
                actual.put(canonical.rows[identity])
            changed = set()
            if name == 'Spell':
                for identity in (979610, 979634):
                    reference = canonical.rows[identity]
                    row = dict(actual.rows.get(identity, reference))
                    assert row['SpellClassSet'] == reference['SpellClassSet']
                    assert not any(r['SpellClassSet'] == row['SpellClassSet'] and
                                   r['SpellClassMask[2]'] & 0x40000000 for sid, r in actual.rows.items()
                                   if sid != identity), ('Authoring family bit collision', identity)
                    row['SpellClassMask[2]'] = reference['SpellClassMask[2]']
                    if identity == 979610:
                        row['EffectRadiusIndex[0]'] = reference['EffectRadiusIndex[0]']
                    for locale in range(16):
                        row[f'Description_Lang[{locale}]'] = reference[f'Description_Lang[{locale}]']
                    actual.put(row)
                    changed.add(identity)
            staged.write_bytes(actual.encode())
            check = DBC(name, staged.read_bytes())
            assert all(check.rows[i] == canonical.rows[i] for i in added)
            assert all(check.records[i] == data for i, data in actual.original_records.items() if i not in changed)
            files.append(dict(target=str(target), staged=str(staged), backup=str(before),
                              before=digest(before), after=digest(staged), added=len(added),
                              prior_unowned_records_preserved=True))
            print('Prepared loose authoring DBC:', name, flush=True)
        save(output / 'Plan.json', dict(files=files))
        for row in files:
            target = Path(row['target'])
            assert digest(target) == row['before'], ('Concurrent authoring write', target)
            temporary = target.with_name(target.name + '.outland-authoring')
            assert not temporary.exists()
            shutil.copy2(row['staged'], temporary)
            os.replace(temporary, target)
            assert digest(target) == row['after']
        save(receipt, dict(passed=True, files=files, running_server_and_client_archives_untouched=True))
    print('PASS: all four loose authoring DBCs merged and read back')


if __name__ == '__main__':
    main()
