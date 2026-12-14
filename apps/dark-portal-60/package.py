"""Stage isolated data/terrain/art changes against each maintained deployment's own baseline."""
from difflib import SequenceMatcher
from pathlib import Path
import subprocess
from raid60 import common, ROOT, REPO, SQL

BASE='26b768fdc88b1015ce7d3302a41ae9e02f4ec4c0'
KEYS={'creature_template':'entry','creature_template_model':'CreatureID','creature_equip_template':'CreatureID',
      'creature_template_addon':'entry','mod_dress_npc_outfit':'entry','creature':'guid','creature_addon':'guid',
      'gameobject':'guid','instance_template':'map','dungeon_access_template':'id','achievement_reward':'ID',
      'achievement_criteria_data':'criteria_id',
      'item_template':'entry','creature_loot_template':'Entry','areatrigger_teleport':'ID','areatrigger':'entry'}


def predicate(table,rows):
    if table=='graveyard_zone':return '`ID`=1041 AND `GhostZone`=51900'
    key=KEYS[table]
    return '`'+key+'` IN ('+','.join(map(str,sorted({r[key] for r in rows})))+')'


def literal(value):
    if value is None:return 'NULL'
    if isinstance(value,str):return "'"+value.replace('\\','\\\\').replace("'","''").replace('\n','\\n')+"'"
    return str(value)


def wrap(tokens,indent='    '):
    lines=[];line=indent
    for i,value in enumerate(tokens):
        token=value+(',' if i<len(tokens)-1 else '')
        if len(line)+len(token)>118 and line.strip():lines.append(line.rstrip());line=indent
        line+=token+' '
    if line.strip():lines.append(line.rstrip())
    return '\n'.join(lines)


def sql():
    rows=common.load(ROOT/'Owned_SQL_Rows.json')
    text='-- Independent level 60, ten-player Dark Portal raid and raid achievements.\n'
    text+='-- New spell definitions live only in client/server Spell.dbc. Existing raids and loot are retained.\n'
    text+='START TRANSACTION;\n'
    for table,values in rows.items():
        if not values:continue
        columns=list(values[0]);assert all(set(r)==set(columns) for r in values)
        text+=f'DELETE FROM `{table}` WHERE {predicate(table,values)};\n'
        text+=f'INSERT INTO `{table}` (\n'+wrap(['`'+c+'`' for c in columns])+'\n) VALUES\n'
        text+=',\n'.join('(\n'+wrap([literal(row[c]) for c in columns])+'\n)' for row in values)+';\n'
    text+='COMMIT;\n';SQL.write_text(text,encoding='utf-8',newline='\n')
    print('Wrote',SQL.name,'with',sum(map(len,rows.values())),'owned rows')


def owned_sources():
    changed=subprocess.check_output(['git','diff','--name-only',BASE],cwd=REPO,text=True).splitlines()
    sources=[Path(p) for p in changed if p.startswith('src/')]
    sources += [p.relative_to(REPO) for p in (REPO/'apps/dark-portal-60').glob('*') if p.is_file()]
    sources.append(SQL.relative_to(REPO))
    return sorted(set(sources))


def add_file(files,path,target):
    target=Path(target)
    files.append(dict(path=str(path),target=str(target),sha256=common.digest(path),
        before_sha256=common.digest(target) if target.exists() else None))


def sources():
    files=[]
    for label,root in common.SERVERS.items():
        for relative in owned_sources():
            target=root/'Source/AzerothCore'/relative;source=(REPO/relative).read_bytes()
            current=target.read_bytes() if target.exists() else None
            old=subprocess.run(['git','show',BASE+':'+relative.as_posix()],cwd=REPO,capture_output=True)
            if old.returncode==0 and current is not None:
                a=old.stdout.decode('utf-8-sig').replace('\r\n','\n').splitlines(True)
                b=source.decode().replace('\r\n','\n').splitlines(True)
                text=current.decode('utf-8-sig').replace('\r\n','\n')
                for group in SequenceMatcher(a=a,b=b,autojunk=False).get_grouped_opcodes(3):
                    before=''.join(a[group[0][1]:group[-1][2]]);after=''.join(b[group[0][3]:group[-1][4]])
                    if text.count(before)==1:text=text.replace(before,after,1)
                    else:assert text.count(after)==1,(target,'Source mirror drift')
                source=text.replace('\n','\r\n' if b'\r\n' in current else '\n').encode()
            staged=ROOT/'Staged'/label/'Source'/relative
            common.publisher.install_bytes(staged,source);add_file(files,staged,target)
        add_file(files,SQL,root/'Data/data/sql/updates/pending_db_world'/SQL.name)
        target=root/'configs/modules/mod_easy_respawn.conf'
        raw=target.read_bytes();text=raw.decode('utf-8-sig')
        key='EasyRespawn.OverrideRespawnLocation.902'
        value=key+' = 902,-249.0,1021.0,54.32,1.57'
        if key not in text:text=text.rstrip()+'\n\n# Level 60 Dark Portal expedition.\n'+value+'\n'
        else:assert value in text,(target,'Conflicting respawn config')
        staged=ROOT/'Staged'/label/'mod_easy_respawn.conf'
        common.publisher.install_bytes(staged,text.encode());add_file(files,staged,target)
    for p in common.load(ROOT/'Terrain_Manifest.json'):
        if p['kind']=='server':
            for root in common.SERVERS.values():add_file(files,p['path'],root/p['relative'])
    common.save(ROOT/'Source_Plan.json',files)
    print('Staged',len(files),'source/config/SQL/terrain destinations')


def dbcs():
    owned=common.load(ROOT/'Owned_DBC_Rows.json')
    overrides=common.load(ROOT/'Art/Display_Overrides.json')
    for row in owned['ItemDisplayInfo']:row.update(overrides.get(str(row['ID']),{}))
    common.save(ROOT/'Final_DBC_Rows.json',owned)
    order=common.module('vanguard_map_order',REPO/'apps/legacy-raid-login/mapdifficulty_order.py')
    plan=[];protected=[];minimaps=[]
    def patch(label,kind,name,raw,target,source):
        table=common.DBC(name,raw)
        for row in owned[name]:
            assert row['ID'] not in table.rows or table.rows[row['ID']]==row,(label,name,row['ID'],'Collision')
            if row['ID'] not in table.rows:table.put(row)
        table.verify_preserved();output=table.encode()
        if name=='MapDifficulty':output=order.repair(output)
        after=common.DBC(name,output)
        assert all(after.rows[r['ID']]==r for r in owned[name])
        path=ROOT/'DBCs'/(name+'_'+common.sha(output)+'.dbc')
        common.publisher.install_bytes(path,output)
        plan.append(dict(label=label,kind=kind,member='DBFilesClient\\'+name+'.dbc',table=name,path=str(path),
            target=str(target),source=str(source),
            before_sha256=None if kind=='server' and not target.exists() else common.sha(raw),
            sha256=common.sha(output)))
    with common.lease('server-dbc-write'),common.lease('client-archive-write'):
        for label,root in common.SERVERS.items():
            for name in owned:
                target=root/'Data/dbc'/(name+'.dbc')
                source=target if target.exists() else common.SERVERS['dinklepack']/'Data/dbc'/(name+'.dbc')
                patch(label,'server',name,source.read_bytes(),target,source)
        for label,root in common.CLIENTS.items():
            with common.Effective(root) as reader:
                for name in owned:
                    raw,source=reader.read('DBFilesClient\\'+name+'.dbc')
                    assert raw is not None,(label,name)
                    patch(label,'client',name,raw,root/'Data/Patch-I.mpq',source)
                member=r'DBFilesClient\CreatureDisplayInfo.dbc';raw,source=reader.read(member)
                protected.append(dict(label=label,member=member,sha256=common.sha(raw),source=str(source)))
                member=r'Textures\Minimap\md5translate.trs';raw,source=reader.read(member)
                text=raw.decode('utf-8-sig');addition='\n'.join(common.load(ROOT/'Audit/Minimap_Source.json')['lines'])
                addition=addition.replace('FtaDarkPortalSiege','FtaDarkPortalVanguard')+'\n'
                assert 'FtaDarkPortalVanguard' not in text,'Unexpected minimap allocation'
                output=(text.rstrip()+'\n'+addition).encode()
                path=ROOT/'Staged'/label/'md5translate.trs';common.publisher.install_bytes(path,output)
                minimaps.append(dict(label=label,member=member,path=str(path),source=str(source),
                    sha256=common.sha(output),before_sha256=common.sha(raw)))
    common.save(ROOT/'DBC_Plan.json',plan);common.save(ROOT/'Protected.json',protected)
    common.save(ROOT/'Minimap_Plan.json',minimaps)
    print('Staged',len(plan),'DBC destinations; existing records preserved')


if __name__=='__main__':
    import sys
    {'sql':sql,'sources':sources,'dbcs':dbcs}[sys.argv[1]]()
