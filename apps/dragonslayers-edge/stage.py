"""Stage one native Item.dbc addition in a recipient's own Patch-I; never write live archives."""
import argparse
import ctypes as c
import hashlib
import json
from pathlib import Path
import shutil
import sys
from item_dbc import append_item


def digest(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def block_digests(path, blocks, indices):
    result = {}
    with path.open('rb') as stream:
        for block in sorted((b for b in blocks if b['index'] in indices), key=lambda b: b['offset']):
            stream.seek(block['offset'])
            left = block['compressed']
            checksum = hashlib.sha256()
            while left:
                chunk = stream.read(min(left, 4 * 1024 * 1024))
                assert chunk, 'Truncated compressed archive block'
                checksum.update(chunk)
                left -= len(chunk)
            result[block['index']] = checksum.hexdigest()
    return result


def main(append=append_item, report_name='Dragonslayers_Edge_Item.json'):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--client', type=Path, required=True)
    parser.add_argument('--tools', type=Path, required=True)
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--server-dbc', type=Path, action='append', default=[])
    args = parser.parse_args()
    if args.work.resolve() == args.client.resolve() or args.client.resolve() in args.work.resolve().parents:
        parser.error('Work directory must be outside the client')
    sys.path.insert(0, str(args.tools / 'SpellVisualAuthoring'))
    from native_io import Archive, LIB
    from mpq_blocks import block_state, member_index
    member = r'DBFilesClient\Item.dbc'
    baseline = args.client / 'Data/Patch-I.mpq'
    candidate = args.work / 'Payload/Client/Data/Patch-I.mpq'
    assert not candidate.exists(), 'Do not overwrite an existing candidate'
    args.work.mkdir(parents=True, exist_ok=True)
    (args.work / 'Inputs').mkdir(exist_ok=True)
    with Archive(baseline) as archive:
        original = archive.read(member)
    result = append(original)
    assert append(result) == result
    (args.work / 'Inputs/Item.dbc').write_bytes(original)
    loose = args.work / 'Payload/MPQ_Source/Patch-I/DBFilesClient/Item.dbc'
    loose.parent.mkdir(parents=True, exist_ok=True)
    loose.write_bytes(result)
    before = block_state(baseline)
    candidate.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(baseline, candidate)
    assert digest(candidate) == digest(baseline)
    handle = c.c_void_p()
    assert LIB.SFileOpenArchive(str(candidate), 0, 0, c.byref(handle))
    try:
        assert LIB.SFileAddFileEx(handle, str(loose), member.encode(), 0x80000200, 2, 2)
    finally:
        assert LIB.SFileCloseArchive(handle)
    after = block_state(candidate)
    with Archive(baseline) as archive:
        mutable = {member_index(archive, n)['index'] for n in (member, '(listfile)', '(attributes)')
                   if archive.has(n)}
    protected_indices = set()
    for block in before['blocks']:
        if block['index'] in mutable or not block['flags'] & 0x80000000:
            continue
        updated = after['blocks'][block['index']]
        assert all(block[k] == updated[k] for k in ('compressed', 'bytes', 'flags'))
        protected_indices.add(block['index'])
    # Read each file in physical order. Alternating seeks between two multi-GB files makes
    # the same exact per-block proof unnecessarily slow on archive disks.
    assert block_digests(baseline, before['blocks'], protected_indices) == block_digests(
        candidate, after['blocks'], protected_indices)
    protected = len(protected_indices)
    old = {tuple(row[:4]): row[4] for row in before['hashes'] if row[4] < 0xFFFFFFFE}
    new = {tuple(row[:4]): row[4] for row in after['hashes'] if row[4] < 0xFFFFFFFE}
    assert all(new.get(k) == v for k, v in old.items() if v not in mutable)
    with Archive(candidate) as archive:
        assert archive.read(member) == result
    servers = []
    for i, path in enumerate(args.server_dbc):
        raw = path.read_bytes()
        output = args.work / f'Payload/Servers/{i}/Item.dbc'
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_bytes(append(raw))
        servers.append(dict(target=str(path), baseline_sha256=digest(path), candidate=str(output),
                            candidate_sha256=digest(output)))
    report = dict(passed=True, deployed=False, member=member, baseline=str(baseline),
        baseline_sha256=digest(baseline), candidate=str(candidate), candidate_sha256=digest(candidate),
        dbc_sha256=hashlib.sha256(result).hexdigest(), existing_dbc_rows_and_strings_preserved=True,
        protected_compressed_blocks=protected, servers=servers)
    (args.work / 'Reports').mkdir(exist_ok=True)
    (args.work / 'Reports' / report_name).write_text(json.dumps(report, indent=2) + '\n')
    print('PASS: native item identities staged;', protected, 'unrelated compressed blocks preserved', flush=True)


if __name__ == '__main__':
    main()
