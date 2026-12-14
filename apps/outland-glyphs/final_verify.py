"""Read back owned live records and sources while preserving concurrent releases."""
from contextlib import ExitStack
from pathlib import Path
import json
import subprocess

from author import MIGRATION, NAMES
from catalog import GLYPHS, REPO, ROOT
from delivery import SOURCES
from glyph_common import Archive, CLIENTS, SERVERS, digest, load, module, query, save
from native_io import DBC


def owned(name, identity):
    return ((985000 <= identity < 986000 or identity in (979610, 979634)) if name == 'Spell' else
            1500 <= identity <= 1527 if name == 'GlyphProperties' else
            985000 <= identity <= 985027 if name == 'SkillLineAbility' else
            985000 <= identity <= 985027 or 985400 <= identity <= 985427)


def verify_dbc(name, actual, expected, before):
    live = DBC(name, actual)
    wanted = DBC(name, Path(expected).read_bytes())
    original = DBC(name, Path(before).read_bytes())
    ids = {identity for identity in wanted.rows if owned(name, identity)}
    assert ids and all(live.rows.get(identity) == wanted.rows[identity] for identity in ids), name
    assert all(live.records.get(identity) == row for identity, row in original.records.items()
               if not owned(name, identity)), ('Unrelated prior DBC record changed', name)
    return dict(owned_rows=len(ids), original_unowned_rows_preserved=True,
                additional_concurrent_rows=len(set(live.rows) - set(wanted.rows)))


def main():
    plan = load(ROOT / 'Plan.json')
    receipt = load(ROOT / 'Build/Receipt.json')
    for source in load(receipt['inputs'])['files']:
        assert digest(source['path']) == source['sha256'], ('Frozen build input changed', source['path'])
    report = dict(passed=False, server_files=[], client_members=[], editor_files=[], native={})
    publisher = module('outland_final_leases', 'apps/world-discoveries/deploy.py')
    with ExitStack() as stack:
        for name in ('server-publish', 'server-publish.lock', 'server-dbc-write', 'server-dbc-write.lock',
                     'client-archive-write', 'client-archive-write.lock'):
            stack.enter_context(publisher.lease(name))
        for bundle in plan['archives']:
            with Archive(Path(bundle['target'])) as archive:
                for row in bundle['entries']:
                    name = Path(row['path']).stem
                    result = verify_dbc(name, archive.read(row['member']), row['path'], row['backup'])
                    report['client_members'].append(dict(archive=bundle['target'], member=row['member'], **result))
        for row in plan['files']:
            target = Path(row['target'])
            result = verify_dbc(target.stem, target.read_bytes(), row['staged'], row['backup'])
            report['editor_files' if 'WoW Spell Editor' in str(target) else 'server_files'].append(
                dict(path=str(target), **result))
        for row in load(ROOT / 'Authoring/Installed.json')['files']:
            target = Path(row['target'])
            result = verify_dbc(target.stem, target.read_bytes(), row['staged'], row['backup'])
            report['editor_files'].append(dict(path=str(target), **result))
        for root in SERVERS.values():
            for suffix, product in receipt['products'].items():
                target = root / ('worldserver.' + suffix)
                assert digest(target) == product['sha256'], target
            for relative in SOURCES:
                target = root / 'Source/AzerothCore' / relative
                assert target.read_bytes() == (REPO / relative).read_bytes(), target
            for source in (REPO / 'apps/outland-glyphs').rglob('*'):
                if source.is_file() and '__pycache__' not in source.parts:
                    target = root / 'Source/AzerothCore' / source.relative_to(REPO)
                    assert target.read_bytes() == source.read_bytes(), target
            for target in (root / 'Source/AzerothCore' / MIGRATION.relative_to(REPO),
                           root / 'Data/data/sql/updates/db_world' / MIGRATION.name):
                assert target.read_bytes() == MIGRATION.read_bytes(), target
        for root in CLIENTS.values():
            for addon in ('AtlasLoot', 'AtlasLoot_BurningCrusade'):
                target = root / 'Interface/AddOns' / addon
                source = REPO / 'apps/outland-glyphs/addon' / addon / 'custom_outland_glyphs.lua'
                assert (target / source.name).read_bytes() == source.read_bytes(), target
                assert (target / (addon + '.toc')).read_text(encoding='utf-8-sig').count(source.name) == 1
    assert len(query('SELECT entry FROM item_template WHERE entry BETWEEN 985000 AND 985027 '
                     'OR entry BETWEEN 985400 AND 985427')) == 56
    assert len(query('SELECT * FROM npc_vendor WHERE item BETWEEN 985400 AND 985427')) == 35
    assert len(query('SELECT * FROM conditions WHERE SourceTypeOrReferenceId=23 '
                     'AND SourceEntry BETWEEN 985400 AND 985427')) == 35
    bindings = load(ROOT / 'Manifest.json')['bindings']
    actual = query("SELECT spell_id,ScriptName FROM spell_script_names WHERE ScriptName LIKE 'spell_outland_%'")
    assert {(int(r['spell_id']), r['ScriptName']) for r in actual} == {
        (r['spell_id'], r['ScriptName']) for r in bindings}
    assert query("SELECT name FROM updates WHERE name='" + MIGRATION.name + "'")
    assert not query("SELECT id FROM acore_auth.account WHERE username LIKE '%CLASSFIX%20261012'")
    required = [*('Native_' + mode for mode in (
        'vendors', 'crafting', 'sockets', 'mage', 'rogue', 'rogue_attacks', 'paladin', 'druid',
        'priest', 'death_knight', 'grasp_controls', 'hunter', 'warrior', 'warlock')),
        *('Native_Extra_' + mode for mode in ('shaman', 'warlock', 'patient', 'intervene')),
        *('Native_Bot_' + mode for mode in ('priest', 'druid', 'warrior', 'death_knight'))]
    for name in required:
        data = load(ROOT / ('Reports/' + name + '.json'))
        assert data['passed'] and data.get('cleanup_complete'), (name, data.get('error'))
        report['native'][name] = dict(passed=True, checks=len(data['tests']), cleanup_complete=True)
        if name.startswith('Native_Bot_'):
            assert data.get('bot_cleanup') and all(row['complete'] for row in data['bot_cleanup']), name
    for cls in (1, 5, 6, 11):
        assert digest(SERVERS['dinklepack'] / 'configs/worldserver.conf') == digest(
            ROOT / ('Before/Bot_' + str(cls) + '_worldserver.conf'))
    for name in ('Staged_Verification', 'AtlasLoot_Verification'):
        assert load(ROOT / ('Reports/' + name + '.json'))['passed'], name
    processes = json.loads(subprocess.check_output(['powershell.exe', '-NoProfile', '-Command',
        "@(Get-CimInstance Win32_Process -Filter \"Name='worldserver.exe'\" | "
        'Select-Object ProcessId,ExecutablePath,CommandLine) | ConvertTo-Json -Compress'], text=True))
    if isinstance(processes, dict):
        processes = [processes]
    assert len(processes) == 1 and Path(processes[0]['ExecutablePath']) == SERVERS['dinklepack'] / 'worldserver.exe'
    errors = (SERVERS['dinklepack'] / 'Logs/Errors.log').read_text(encoding='utf-8', errors='replace')
    assert 'spell_outland_' not in errors
    report.update(passed=True, running=processes[0], products=receipt['products'], glyphs=len(GLYPHS),
                  items=56, recipes=28, vendor_rows=35, conditions=35, bindings=len(bindings),
                  bot_roles_and_configuration_restored=True, rendered_client_checked=False)
    save(ROOT / 'Reports/Final_Verification.json', report)
    print('PASS: all owned deployment records, binaries, portable sources, addon copies and native checks')


if __name__ == '__main__':
    main()
