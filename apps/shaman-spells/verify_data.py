"""Validate staged or installed shaman DBCs against their actual spell/visual graph."""
from pathlib import Path
import argparse
import importlib
import math
import sys

from build_data import TALENT_EFFECTS, BLAST_MASK


def verify(directory, library):
    sys.path.insert(0, str(library))
    DBC = importlib.import_module('portlib').DBC
    spell = DBC('Spell', (directory / 'Spell.dbc').read_bytes())
    for entry, effect in TALENT_EFFECTS.items():
        assert spell.rows[entry][f'EffectSpellClassMaskC[{effect}]'] & BLAST_MASK, entry
    for entry in (16246, 53817):
        assert spell.rows[entry]['EffectSpellClassMaskC[1]'] & BLAST_MASK, entry
    assert [spell.rows[16166][f'EffectSpellClassMask{word}[0]'] for word in 'ABC'] == [3, 4096, 65536]
    for entry, duration in ((16166, 180000), (16188, 120000)):
        row = spell.rows[entry]
        assert row['Attributes'] & 0x02000000 == 0
        assert row['Category'] == 1202 and row['CategoryRecoveryTime'] == duration
        assert '3 shared charges.' in row['Description_Lang[0]']
    assert math.isclose(spell.rows[89088]['Field227'], 0.94215, rel_tol=1e-6)

    original, variant = spell.rows[883256], spell.rows[883257]
    allowed = {'ID', 'Name_Lang[0]', 'SpellVisualID[0]'}
    assert all(variant[key] == value for key, value in original.items() if key not in allowed)
    assert variant['SpellVisualID[0]'] == 983257 and variant['Name_Lang[0]'] == 'Earthquake (Legion)'
    visual = DBC('SpellVisual', (directory / 'SpellVisual.dbc').read_bytes()).rows[983257]
    kits = DBC('SpellVisualKit', (directory / 'SpellVisualKit.dbc').read_bytes()).rows
    effects = DBC('SpellVisualEffectName', (directory / 'SpellVisualEffectName.dbc').read_bytes()).rows
    sounds = DBC('SoundEntries', (directory / 'SoundEntries.dbc').read_bytes()).rows
    assert visual['PersistentAreaKit'] == 983257
    assert kits[visual['PrecastKit']]['AnimID'] == 51 and kits[visual['CastKit']]['AnimID'] == 53
    assert kits[visual['PrecastKit']]['SoundID'] in sounds and kits[visual['CastKit']]['SoundID'] in sounds
    persistent = kits[983257]
    assert persistent['WorldEffect'] == 983257 and persistent['BaseEffect'] == 0
    assert persistent['SoundID'] == 983257
    assert effects[983257]['FileName'] == 'Spells\\FTA_Earthquake_Legion\\shaman_earthquake_v3.m2'
    sound = sounds[983257]
    assert sound['Flags'] & 512 and sound['DirectoryBase'] == 'Sound\\Spells\\FTA_Earthquake_Legion'
    assert all(sound[f'File[{i}]'].endswith('.ogg') for i in range(3))
    print('PASS:', directory, 'talents, coefficient, charge prerequisites, cloned mechanics, visual and sound graph')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directories', type=Path, nargs='+')
    parser.add_argument('--portlib', type=Path, required=True)
    args = parser.parse_args()
    for directory in args.directories:
        verify(directory, args.portlib)


if __name__ == '__main__':
    main()
