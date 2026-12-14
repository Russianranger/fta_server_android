"""Repair Questie's missing map-info scaling; apply only to installed matching copies."""
from datetime import datetime, timezone
from pathlib import Path
import argparse
import hashlib
import json
import os

ROOTS = (
    Path(r'G:\WoW Stuff\ChromieCraft_3.3.5a\Interface\AddOns\Questie-335'),
    Path(r'G:\From_The_Ashes_Client\Interface\AddOns\Questie-335'),
    Path(r'G:\From_The_Ashes_Client_Updates\Interface\AddOns\Questie-335'),
)
RELATIVE = Path('Modules/Map/QuestieMap.lua')
EVIDENCE = Path(r'G:\Codex_Workspace\DeploymentArtifacts\Questie_Map_Scale_20261007')
ATOMIC = Path(r'G:\Codex_AtomicDeployment\Questie_Map_Scale_20261007')
OLD = '''function QuestieMap.GetScaleValue()
    local mapId = HBDPins.worldmapProvider:GetMap():GetMapID();
    local scaling = 1;
    if C_Map and C_Map.GetMapInfo then
        local mapInfo = C_Map.GetMapInfo(mapId)
        if (mapInfo.mapType == 0) then     --? Cosmic, This is probably not needed but for the sake of completion...
            scaling = 0.85
        elseif (mapInfo.mapType == 1) then -- World
            scaling = 0.85
        elseif (mapInfo.mapType == 2) then -- Continent
            scaling = 0.9
        end
    end
    return scaling
end'''
NEW = '''function QuestieMap.GetScaleValue()
    local provider = HBDPins and HBDPins.worldmapProvider
    local map = provider and provider.GetMap and provider:GetMap()
    local mapId = map and map.GetMapID and map:GetMapID()
    local scaling = 1;
    if mapId and C_Map and C_Map.GetMapInfo then
        local mapInfo = C_Map.GetMapInfo(mapId)
        -- Custom maps and loading transitions may not have map information yet.
        if not mapInfo then
            return scaling
        end
        if (mapInfo.mapType == 0) then     --? Cosmic, This is probably not needed but for the sake of completion...
            scaling = 0.85
        elseif (mapInfo.mapType == 1) then -- World
            scaling = 0.85
        elseif (mapInfo.mapType == 2) then -- Continent
            scaling = 0.9
        end
    end
    return scaling
end'''


def sha(data):
    return hashlib.sha256(data).hexdigest()


def patch(data):
    newline = '\r\n' if b'\r\n' in data else '\n'
    old = OLD.replace('\n', newline).encode('utf-8')
    new = NEW.replace('\n', newline).encode('utf-8')
    if new in data:
        assert data.count(new) == 1 and old not in data
        return data
    assert data.count(old) == 1, 'Unexpected GetScaleValue implementation: refusing a broad overwrite.'
    result = data.replace(old, new)
    assert result.replace(new, old) == data, 'Unrelated source bytes changed.'
    return result


def save(path, value):
    tmp = path.with_name(path.name + '.writing')
    with tmp.open('xb') as stream:
        stream.write((json.dumps(value, indent=2) + '\n').encode('utf-8'))
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(tmp, path)


def prepare():
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    plan = []
    for index, root in enumerate(ROOTS):
        target = root / RELATIVE
        assert target.resolve().is_relative_to(root.resolve())
        before = target.read_bytes()
        after = patch(before)
        folder = EVIDENCE / str(index)
        folder.mkdir(exist_ok=True)
        for name, data in (('Before.lua', before), ('Candidate.lua', after)):
            path = folder / name
            if path.exists():
                assert path.read_bytes() == data
            else:
                path.write_bytes(data)
        plan.append({'target': str(target), 'before': str(folder / 'Before.lua'),
                     'candidate': str(folder / 'Candidate.lua'),
                     'preimage_sha256': sha(before), 'sha256': sha(after)})
    save(EVIDENCE / 'Plan.json', {'files': plan})
    print('Prepared three bounded Questie candidates; no deployed files changed.')


def apply():
    plan = json.loads((EVIDENCE / 'Plan.json').read_text(encoding='utf-8'))
    tests = json.loads((EVIDENCE / 'Tests.json').read_text(encoding='utf-8'))
    assert tests['passed'] is True and tests['lua_version'] == 'Lua 5.1'
    assert tests['candidate_hashes'] == [row['sha256'] for row in plan['files']]
    done = []
    try:
        for index, row in enumerate(plan['files']):
            target = Path(row['target'])
            assert target == ROOTS[index] / RELATIVE
            before = Path(row['before']).read_bytes()
            after = Path(row['candidate']).read_bytes()
            assert sha(before) == row['preimage_sha256'] and sha(after) == row['sha256']
            assert patch(before) == after
            assert target.read_bytes() == before
            staged = ATOMIC / f'{index}.lua'
            staged.parent.mkdir(parents=True, exist_ok=True)
            with staged.open('xb') as stream:
                stream.write(after)
                stream.flush()
                os.fsync(stream.fileno())
            assert staged.read_bytes() == after
            done.append(row)
            save(EVIDENCE / 'Journal.json', {'files': done, 'complete': False})
            assert target.read_bytes() == before
            os.replace(staged, target)
            assert target.read_bytes() == after
        save(EVIDENCE / 'Installed.json', {
            'passed': True, 'timestamp_utc': datetime.now(timezone.utc).isoformat(),
            'files': done, 'gameplay_verified': False, 'reloadui_required': True})
        save(EVIDENCE / 'Journal.json', {'files': done, 'complete': True})
    except BaseException:
        for index, row in reversed(list(enumerate(done))):
            target = Path(row['target'])
            assert target == ROOTS[index] / RELATIVE
            current = target.read_bytes()
            assert sha(current) in (row['preimage_sha256'], row['sha256'])
            if sha(current) == row['sha256']:
                restored = ATOMIC / f'{index}.restore'
                with restored.open('xb') as stream:
                    stream.write(Path(row['before']).read_bytes())
                    stream.flush()
                    os.fsync(stream.fileno())
                os.replace(restored, target)
                assert sha(target.read_bytes()) == row['preimage_sha256']
        raise


def verify():
    receipt = json.loads((EVIDENCE / 'Installed.json').read_text(encoding='utf-8'))
    for row in receipt['files']:
        assert sha(Path(row['target']).read_bytes()) == row['sha256']
    print('Verified all three installed QuestieMap.lua copies.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=('prepare', 'apply', 'verify'))
    args = parser.parse_args()
    {'prepare': prepare, 'apply': apply, 'verify': verify}[args.mode]()
