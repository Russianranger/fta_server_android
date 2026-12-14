"""Stage only new Spell rows in each recipient's current DBC/archive; never install live files."""
import ctypes as c
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import sys
from data import append_spells, DBC, REPO, ROOT, SPELL_IDS

from native_io import Archive, LIB
from mpq_blocks import block_state, member_index

spec = importlib.util.spec_from_file_location('artifact_mpq_proof',REPO/'apps/dragonslayers-edge/stage.py')
sys.path.insert(0,str(REPO/'apps/dragonslayers-edge'))
proof = importlib.util.module_from_spec(spec)
spec.loader.exec_module(proof)
CLIENTS = (Path(r'G:\WoW Stuff\ChromieCraft_3.3.5a'),Path(r'G:\From_The_Ashes_Client'),
    Path(r'G:\From_The_Ashes_Client_Updates'))
SERVERS = (Path(r'F:\Desktop\Dinklepack'),Path(r'G:\From_The_Ashes_Repack'),
    Path(r'G:\From_The_Ashes_Repack_Updates'))
MEMBER = r'DBFilesClient\Spell.dbc'


def digest(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream,'sha256').hexdigest()


def save(name,value):
    path = ROOT/name
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(value,indent=2)+'\n')


def dbc(raw,output):
    result = append_spells(raw)
    assert append_spells(result) == result
    before,after = DBC('Spell',raw),DBC('Spell',result)
    assert set(after.rows)-set(before.rows) == set(SPELL_IDS)
    assert all(after.records[i] == record for i,record in before.records.items())
    assert after.strings[:len(before.strings)] == before.strings
    output.parent.mkdir(parents=True,exist_ok=True)
    output.write_bytes(result)
    return dict(new_spells=len(SPELL_IDS),existing_records_preserved=len(before.records),
        existing_string_bytes_preserved=len(before.strings),sha256=digest(output))


def main():
    assert not (ROOT/'Staged_Data.json').exists(), 'Retain the existing frozen package'
    entries,seen = [],{}
    for index,client in enumerate(CLIENTS):
        owners = []
        for path in sorted((client/'Data').glob('*.mpq'),key=lambda p:p.name.casefold()):
            if not path.name.casefold().startswith('patch'):
                continue
            with Archive(path) as archive:
                if archive.has(MEMBER):
                    owners.append(path)
        assert owners, ('No custom Spell.dbc owner',str(client))
        baseline = owners[-1]
        before_sha = digest(baseline)
        if before_sha in seen:
            row = dict(seen[before_sha],target=str(baseline),shared_byte_identical_baseline=True)
            entries.append(row)
            print('Shared proven archive for',client.name,flush=True)
            continue
        work = ROOT/f'Data/Clients/{index}'
        candidate = work/baseline.name
        assert not candidate.exists()
        with Archive(baseline) as archive:
            original = archive.read(MEMBER)
        loose = work/'DBFilesClient/Spell.dbc'
        details = dbc(original,loose)
        before = block_state(baseline)
        shutil.copy2(baseline,candidate)
        assert digest(candidate) == before_sha
        handle = c.c_void_p()
        assert LIB.SFileOpenArchive(str(candidate),0,0,c.byref(handle))
        try:
            assert LIB.SFileAddFileEx(handle,str(loose),MEMBER.encode(),0x80000200,2,2)
        finally:
            assert LIB.SFileCloseArchive(handle)
        after = block_state(candidate)
        with Archive(baseline) as archive:
            mutable = {member_index(archive,n)['index'] for n in (MEMBER,'(listfile)','(attributes)')
                if archive.has(n)}
        indices = set()
        for block in before['blocks']:
            if block['index'] in mutable or not block['flags'] & 0x80000000:
                continue
            updated = after['blocks'][block['index']]
            assert all(block[k] == updated[k] for k in ('compressed','bytes','flags'))
            indices.add(block['index'])
        assert proof.block_digests(baseline,before['blocks'],indices) == proof.block_digests(
            candidate,after['blocks'],indices)
        old = {tuple(row[:4]):row[4] for row in before['hashes'] if row[4] < 0xFFFFFFFE}
        new = {tuple(row[:4]):row[4] for row in after['hashes'] if row[4] < 0xFFFFFFFE}
        assert all(new.get(key) == value for key,value in old.items() if value not in mutable)
        with Archive(candidate) as archive:
            assert archive.read(MEMBER) == loose.read_bytes()
        row = dict(kind='client-archive',target=str(baseline),before_sha256=before_sha,
            candidate=str(candidate),sha256=digest(candidate),member=MEMBER,dbc=details,
            protected_compressed_blocks=len(indices),spell_owners=[str(p) for p in owners])
        entries.append(row)
        seen[before_sha] = row
        save('Staging_Progress.json',entries)
        print('Staged',client.name,';',len(indices),'unrelated compressed blocks retained',flush=True)
    for index,server in enumerate(SERVERS):
        target = server/'Data/dbc/Spell.dbc'
        candidate = ROOT/f'Data/Servers/{index}/Spell.dbc'
        details = dbc(target.read_bytes(),candidate)
        entries.append(dict(kind='server-dbc',target=str(target),before_sha256=digest(target),
            candidate=str(candidate),sha256=digest(candidate),dbc=details))
        print('Staged',server.name,'Spell.dbc',flush=True)
    save('Staged_Data.json',dict(passed=True,installed=False,entries=entries,spell_dbc_overrides_added=False))
    print('PASS all six recipient-specific Spell DBC packages',flush=True)


if __name__ == '__main__':
    main()
