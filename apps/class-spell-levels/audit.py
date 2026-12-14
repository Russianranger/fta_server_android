"""Audit live class trainer gates against effective spell/rank data and stock data."""
from collections import defaultdict
from pathlib import Path
import hashlib
import json
import struct
import sys

REPO = Path(__file__).resolve().parents[2]
OUT = Path(r'G:\Codex_Workspace\DeploymentArtifacts\Class_Spell_Levels_20261016')
SERVER = Path(r'F:\Desktop\Dinklepack')
CLIENT = Path(r'G:\WoW Stuff\ChromieCraft_3.3.5a')
sys.path.insert(0, r'G:\WoW Stuff\Tools-master\SpellVisualAuthoring')
from native_io import Archive, DBC, query


def save(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False)+'\n', encoding='utf-8', newline='\n')


def sha(data):
    return hashlib.sha256(data).hexdigest()


def spells(raw):
    magic,n,fields,size,strings=struct.unpack_from('<4s4I',raw)
    assert magic==b'WDBC' and fields==234 and size==936
    pool=raw[20+n*size:]
    def text(o):return pool[o:pool.index(0,o)].decode('utf-8') if o else ''
    result={}
    for r in struct.iter_unpack('<234I',raw[20:20+n*size]):
        result[r[0]]=dict(id=r[0],name=text(r[136]),rank=text(r[153]),base=r[38],level=r[39],
                         family=r[208],effects=list(r[71:74]),triggers=list(r[116:119]))
    return result


def priority(path):
    stem=path.stem.lower()
    return (2,stem[6:]) if stem.startswith('patch-') else (1,'') if stem=='patch' else (0,stem)


def main():
    before=OUT/'Before'
    assert not (before/'TrainerSpell.json').exists(), 'Use the frozen audit or a fresh output root'
    before.mkdir(parents=True,exist_ok=True)
    tables={
        'TrainerSpell':'SELECT * FROM trainer_spell ORDER BY TrainerId,SpellId',
        'Trainer':'SELECT * FROM trainer ORDER BY Id',
        'Ranks':'SELECT * FROM spell_ranks ORDER BY first_spell_id,`rank`',
        'Overrides':'SELECT Id,BaseLevel,SpellLevel FROM spell_dbc ORDER BY Id',
        'TrainerMappings':'SELECT * FROM creature_default_trainer ORDER BY CreatureId',
    }
    snapshots={}
    for name,sql in tables.items():
        rows=query(sql);save(before/(name+'.json'),rows);snapshots[name]=rows
    raw=(SERVER/'Data/dbc/Spell.dbc').read_bytes()
    (before/'Server_Spell.dbc').write_bytes(raw); current=spells(raw)
    (before/'Server_SkillLineAbility.dbc').write_bytes((SERVER/'Data/dbc/SkillLineAbility.dbc').read_bytes())
    providers=[]
    for path in sorted((CLIENT/'Data').glob('*.mpq'),key=priority,reverse=True):
        with Archive(path) as archive:
            member=r'DBFilesClient\Spell.dbc'
            if not archive.has(member):continue
            data=archive.read(member); parsed=spells(data)
            file=before/'ClientProviders'/(path.name+'.Spell.dbc')
            file.parent.mkdir(parents=True,exist_ok=True);file.write_bytes(data)
            providers.append(dict(archive=str(path),file=str(file),sha256=sha(data),count=len(parsed),
                                  swipes=[parsed[i] for i in (779,780,769)]))
    assert providers
    # The last stock client patch is the unmodified client baseline, before custom patches.
    stock=next((p for p in providers if Path(p['archive']).stem.lower()=='patch-3'),None)
    if stock is None:
        for path in sorted((CLIENT/'Data/enUS').glob('*.mpq'),key=priority,reverse=True):
            with Archive(path) as archive:
                if not archive.has(r'DBFilesClient\Spell.dbc'):continue
                data=archive.read(r'DBFilesClient\Spell.dbc')
                file=before/'Stock_Spell.dbc';file.write_bytes(data)
                stock=dict(archive=str(path),file=str(file),sha256=sha(data))
                break
    assert stock, 'A stock DBC baseline is required'
    standard=spells(Path(stock['file']).read_bytes())
    effective=spells(Path(providers[0]['file']).read_bytes())
    trainers={int(r['Id']):r for r in snapshots['Trainer'] if int(r['Type'])==0}
    training=[r for r in snapshots['TrainerSpell'] if int(r['TrainerId']) in trainers]
    trained={int(r['SpellId']) for r in training}
    ranks=defaultdict(list)
    for r in snapshots['Ranks']:ranks[int(r['first_spell_id'])].append(int(r['spell_id']))
    chains=[]
    for root,ids in ranks.items():
        if not trained.intersection(ids):continue
        entries=[current[i] for i in ids if i in current]
        bad=[(a['id'],b['id']) for a,b in zip(entries,entries[1:]) if a['level']>=b['level'] and a['level']>1]
        if bad:chains.append(dict(root=root,name=entries[0]['name'],entries=entries,bad=bad))
    mismatch=[]
    for row in training:
        i=int(row['SpellId']);s=current.get(i);base=standard.get(i)
        if not s:continue
        level=int(row['ReqLevel'])
        if level!=s['level']:
            mismatch.append(dict(trainer=int(row['TrainerId']),spell=i,name=s['name'],rank=s['rank'],
                                 trainer_level=level,spell_level=s['level'],stock_level=base['level'] if base else None,
                                 row=row))
    common_ids = sorted(trained & standard.keys() & current.keys())
    elevated=[dict(current=current[i],stock=standard[i]) for i in common_ids
              if current[i]['level']>standard[i]['level']]
    paired_ids = sorted(trained & current.keys() & effective.keys())
    divergences=[dict(server=current[i],client=effective[i]) for i in paired_ids
                 if (current[i]['base'],current[i]['level'])!=(effective[i]['base'],effective[i]['level'])]
    save(OUT/'Reports/Audit.json',dict(providers=providers,stock=stock,class_trainers=len(trainers),
        trainer_rows=len(training),unique_trained_spells=len(trained),
        ranked_chains=sum(bool(trained.intersection(v))for v in ranks.values()),
        nonincreasing_chains=chains,trainer_spell_level_mismatches=mismatch,elevated_vs_stock=elevated,
        client_server_divergences=divergences,swipes=[current[i] for i in (779,780,769)]))
    print(json.dumps(dict(class_trainers=len(trainers),trainer_rows=len(training),unique_spells=len(trained),
                         providers=[Path(p['archive']).name for p in providers],stock=stock['archive'],
                         nonincreasing_chains=len(chains),mismatches=len(mismatch),elevated=len(elevated),
                         client_server_divergences=len(divergences),
                         swipes=[current[i]for i in (779,780,769)]),indent=2))


if __name__=='__main__':main()
