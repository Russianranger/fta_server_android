"""Compile the production module with bounded player/database fixtures and installed DBC rank data."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import struct
import subprocess


TESTS = Path(__file__).resolve().parent
SKILLS = {129, 164, 165, 171, 182, 185, 186, 197, 202, 333, 356, 393, 755, 773}
HEADERS = ('Config.h', 'DatabaseEnv.h', 'DBCStores.h', 'Log.h', 'ObjectAccessor.h',
           'Player.h', 'ScriptMgr.h', 'SpellMgr.h')


def rows(path):
    data = path.read_bytes()
    magic, count, fields, size, _ = struct.unpack_from('<4s4I', data)
    assert magic == b'WDBC' and size == fields * 4, path
    return [struct.unpack_from(f'<{fields}I', data, 20 + index * size) for index in range(count)]


def fixture(dbc, destination):
    spells = {row[0]: row for row in rows(dbc / 'Spell.dbc')}
    abilities = [row for row in rows(dbc / 'SkillLineAbility.dbc') if row[1] in SKILLS]
    ranks = {}
    lines = ['inline void LoadFixtureData()', '{']
    for skill in sorted(SKILLS):
        lines.append(f'    sSkillLineStore.rows[{skill}] = {{{skill}}};')
    for ability in abilities:
        identity, skill, spell = ability[:3]
        lines.append(f'    sSkillLineAbilityStore.rows[{identity}] = {{{identity}, {skill}, {spell}}};')
        row = spells.get(spell)
        if not row:
            continue
        for index, effect in enumerate(row[71:74]):
            if effect == 118 and row[110 + index] == skill:
                assert row[74 + index] == 1, (spell, 'unexpected skill rank die sides')
                step = struct.unpack('<i', struct.pack('<I', row[80 + index]))[0] + 1
                ranks[spell] = (skill, step, step * 75)
    for spell, (skill, step, cap) in sorted(ranks.items()):
        lines.append(f'    fixtureSpellMgr.ranks[{spell}] = {{{skill}, {step}, 1, {cap}}};')
    lines += ['    for (auto const& [id, ability] : sSkillLineAbilityStore.rows)',
              '    {', '        (void)id;',
              '        fixtureSpellMgr.abilities.emplace(ability.Spell, &ability);', '    }', '}']
    for skill in SKILLS:
        assert {step for other, step, _ in ranks.values() if other == skill} == set(range(1, 7)), skill
    (destination / 'fixture_data.h').write_text('\n'.join(lines) + '\n', encoding='utf-8', newline='\n')
    return {'profession_count': len(SKILLS), 'rank_spell_count': len(ranks),
            'ability_count': len(abilities), 'dbc_sha256': {
                name: hashlib.sha256((dbc / name).read_bytes()).hexdigest()
                for name in ('Spell.dbc', 'SkillLineAbility.dbc')}}


def run(source, output, old, vsdevcmd):
    name = 'original' if old else 'repaired'
    source_dir = output / name
    source_dir.mkdir(exist_ok=True)
    shutil.copyfile(source, source_dir / 'SharedProfessions.cpp')
    executable = output / (name + '.exe')
    command = ['cl', '/nologo', '/std:c++20', '/EHsc', '/W4', '/D_CRT_SECURE_NO_WARNINGS',
               '/I' + str(output), '/I' + str(source_dir), str(TESTS / 'regressions.cpp'),
               '/Fe:' + str(executable), '/Fo:' + str(output / (name + '.obj'))]
    if old:
        command.append('/DEXPECT_OLD')
    script = output / (name + '_build.cmd')
    script.write_text('@echo off\ncall "' + str(vsdevcmd) + '" -arch=x64 -host_arch=x64 >nul\n' +
                      subprocess.list2cmdline(command) + '\nexit /b %errorlevel%\n', encoding='utf-8')
    with (output / (name + '_build.log')).open('w', encoding='utf-8') as log:
        subprocess.run(['cmd.exe', '/d', '/c', str(script)], cwd=output, stdout=log,
                       stderr=subprocess.STDOUT, check=True)
    result = subprocess.run([str(executable)], text=True, capture_output=True, check=True)
    (output / (name + '_test.log')).write_text(result.stdout + result.stderr, encoding='utf-8')
    print(result.stdout.strip(), flush=True)
    return {'passed': True, 'source_sha256': hashlib.sha256(source.read_bytes()).hexdigest(),
            'output': result.stdout.strip()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dbc', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--baseline', type=Path)
    parser.add_argument('--vsdevcmd', type=Path, default=Path(
        r'C:\Program Files\Microsoft Visual Studio\18\Insiders\Common7\Tools\VsDevCmd.bat'))
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    for name in HEADERS:
        (output / name).write_text('#include "regression_stubs.h"\n', encoding='utf-8')
    shutil.copyfile(TESTS / 'regression_stubs.h', output / 'regression_stubs.h')
    receipt = {'fixtures': fixture(args.dbc, output), 'gameplay_verified': False}
    if args.baseline:
        receipt['original'] = run(args.baseline, output, True, args.vsdevcmd)
    receipt['repaired'] = run(TESTS.parent / 'src/SharedProfessions.cpp', output, False, args.vsdevcmd)
    (output / 'Receipt.json').write_text(json.dumps(receipt, indent=2) + '\n', encoding='utf-8')


if __name__ == '__main__':
    main()
