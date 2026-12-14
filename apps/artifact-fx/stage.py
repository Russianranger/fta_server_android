"""Build private artifact FX and lossless recipient archive candidates, outside live clients."""
import argparse
import csv
import ctypes as c
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import sys
from artifact_fx import append_palettes, patch_displays, reduce_emitters, tune_axe


def digest(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def save(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


def report(path, value):
    save(path, (json.dumps(value, indent=2) + '\n').encode())


def assets(args):
    outputs, proof = {}, {}
    for folder, source, alias in (
        ('Shield', 'shield_1h_artifactmagnar_d_06', 'shield_wxl_legionbreaker_fx'),
        ('Weapon', 'axe_1h_artifactvigfus_d_06', 'axe_wxl_dragonslayer_fx'),
    ):
        base = args.originals / 'Item/ObjectComponents' / folder
        for suffix in ('.m2', '00.skin', '.phys'):
            original = base / (source + suffix)
            if not original.exists():
                assert folder == 'Shield' and suffix == '.phys'
                continue
            raw = original.read_bytes()
            if suffix == '.m2':
                output, details = reduce_emitters(raw)
            elif suffix == '.phys':
                output, details = tune_axe(raw)
            else:
                output, details = raw, dict(byte_exact_native_skin=True)
            member = f'Item\\ObjectComponents\\{folder}\\{alias}{suffix}'
            destination = args.work / 'Payload/ZA' / Path(member.replace('\\', '/'))
            save(destination, output)
            outputs[member] = str(destination)
            proof[member] = dict(source=str(original), source_sha256=digest(original),
                                 output=str(destination), output_sha256=digest(destination), details=details)
    report(args.work / 'Reports/Private_Assets.json', dict(passed=True, deployed=False, members=proof))
    return outputs


def table(name, raw, retail, DBC):
    native = DBC(name, raw)
    old_strings = bytes(native.strings)
    if name == 'ParticleColor':
        changes = append_palettes(native, retail)
    else:
        changes = patch_displays(native)
    result = bytes(native.encode())
    assert bytes(native.strings).startswith(old_strings)
    again = DBC(name, result)
    if name == 'ParticleColor':
        assert append_palettes(again, retail) == []
    else:
        assert patch_displays(again) == []
    assert bytes(again.encode()) == result
    return result, changes


def stage_archive(baseline, candidate, members, Archive, LIB, block_state, member_index, block_digests):
    assert not candidate.exists(), 'Candidate already exists: ' + str(candidate)
    before = block_state(baseline)
    with Archive(baseline) as archive:
        mutable = {member_index(archive, name)['index'] for name in (*members, '(listfile)', '(attributes)')
                   if archive.has(name)}
        for name, loose in members.items():
            if archive.has(name) and name.lower().endswith(('.m2', '.skin', '.phys')):
                assert archive.read(name) == Path(loose).read_bytes(), 'Private model name already owned: ' + name
    candidate.parent.mkdir(parents=True, exist_ok=True)
    original_hash = digest(baseline)
    shutil.copy2(baseline, candidate)
    assert digest(candidate) == original_hash
    handle = c.c_void_p()
    assert LIB.SFileOpenArchive(str(candidate), 0, 0, c.byref(handle))
    try:
        for name, loose in members.items():
            assert LIB.SFileAddFileEx(handle, str(loose), name.encode(), 0x80000200, 2, 2)
    finally:
        assert LIB.SFileCloseArchive(handle)
    after = block_state(candidate)
    protected = set()
    for block in before['blocks']:
        if block['index'] in mutable or not block['flags'] & 0x80000000:
            continue
        updated = after['blocks'][block['index']]
        assert all(block[key] == updated[key] for key in ('compressed', 'bytes', 'flags'))
        protected.add(block['index'])
    assert block_digests(baseline, before['blocks'], protected) == block_digests(
        candidate, after['blocks'], protected)
    old = {tuple(row[:4]): row[4] for row in before['hashes'] if row[4] < 0xFFFFFFFE}
    new = {tuple(row[:4]): row[4] for row in after['hashes'] if row[4] < 0xFFFFFFFE}
    assert all(new.get(key) == value for key, value in old.items() if value not in mutable)
    with Archive(candidate) as archive:
        for name, loose in members.items():
            assert archive.read(name) == Path(loose).read_bytes()
    assert digest(baseline) == original_hash, 'Recipient archive changed during staging'
    return dict(passed=True, target=str(baseline), baseline_sha256=original_hash,
                candidate=str(candidate), candidate_sha256=digest(candidate),
                protected_compressed_blocks=len(protected), original_hash_mappings_preserved=True,
                members={name: digest(loose) for name, loose in members.items()})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--originals', type=Path, required=True)
    parser.add_argument('--tools', type=Path, required=True)
    parser.add_argument('--csv', type=Path, required=True)
    parser.add_argument('--client', type=Path, action='append', default=[])
    parser.add_argument('--server', type=Path, action='append', default=[])
    args = parser.parse_args()
    for destination in (*args.client, *args.server):
        assert destination.resolve() not in (args.work.resolve(), *args.work.resolve().parents)
    sys.path.insert(0, str(args.tools / 'SpellVisualAuthoring'))
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'dragonslayers-edge'))
    from native_io import Archive, DBC, LIB
    from mpq_blocks import block_state, member_index
    # Reuse the repository's compressed-block proof without importing this script as "stage".
    helper = Path(__file__).resolve().parents[1] / 'dragonslayers-edge/stage.py'
    spec = importlib.util.spec_from_file_location('dragonslayer_archive_stage', helper)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    block_digests = module.block_digests
    retail = {int(row['ID']): row for row in csv.DictReader(args.csv.open(encoding='utf-8-sig', newline=''))}
    private = assets(args)
    results, tables = [], []
    for index, client in enumerate(args.client):
        outputs = {}
        with Archive(client / 'Data/Patch-I.mpq') as archive:
            for name in ('ItemDisplayInfo', 'ParticleColor'):
                member = 'DBFilesClient\\' + name + '.dbc'
                raw = archive.read(member)
                save(args.work / f'Inputs/Client{index}' / (name + '.dbc'), raw)
                data, changed = table(name, raw, retail, DBC)
                loose = args.work / f'Payload/Tables/Client{index}' / (name + '.dbc')
                save(loose, data)
                outputs[member] = str(loose)
                tables.append(dict(target=str(client), name=name, changed=changed,
                                   rows_before=len(DBC(name, raw).rows), rows_after=len(DBC(name, data).rows),
                                   before_sha256=hashlib.sha256(raw).hexdigest(), after_sha256=digest(loose),
                                   unrelated_records_preserved=True, idempotent=True))
        for archive_name, members in (('Patch-I.mpq', outputs), ('Patch-ZA.mpq', private)):
            print('Staging', client.name, archive_name, flush=True)
            result = stage_archive(client / 'Data' / archive_name,
                                   args.work / f'Payload/Clients/{index}/Data' / archive_name,
                                   members, Archive, LIB, block_state, member_index, block_digests)
            results.append(result)
            report(args.work / 'Reports/Archive_Staging_Progress.json', results)
            print('Verified', result['protected_compressed_blocks'], 'untouched blocks', flush=True)
    servers = []
    for index, server in enumerate(args.server):
        for name in ('ItemDisplayInfo', 'ParticleColor'):
            target = server / 'Data/dbc' / (name + '.dbc')
            assert target.exists(), 'Do not introduce an unrequested server DBC'
            raw = target.read_bytes()
            save(args.work / f'Inputs/Server{index}' / (name + '.dbc'), raw)
            data, changed = table(name, raw, retail, DBC)
            output = args.work / f'Payload/Servers/{index}' / (name + '.dbc')
            save(output, data)
            servers.append(dict(target=str(target), baseline_sha256=hashlib.sha256(raw).hexdigest(),
                                candidate=str(output), candidate_sha256=digest(output), changed=changed))
    report(args.work / 'Reports/Artifact_Staging.json', dict(
        passed=True, deployed=False, clients=results, tables=tables, servers=servers,
        original_models_untouched=True, no_sql_or_server_restart_required=True))
    print('All recipient artifact candidates staged and verified', flush=True)


if __name__ == '__main__':
    main()
