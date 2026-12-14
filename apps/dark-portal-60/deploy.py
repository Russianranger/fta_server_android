"""Publish the reviewed private raid records without replacing unrelated archives or source changes."""
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
import argparse
import ast
import hashlib
import json
import socket
import subprocess
from raid60 import common, ROOT, REPO, SQL
package=common.module('vanguard_deploy_package',Path(__file__).with_name('package.py'))
verify=common.module('vanguard_deploy_verify',Path(__file__).with_name('verify.py'))
assert verify.SQL==SQL and Path(verify.__file__).resolve()==Path(__file__).with_name('verify.py').resolve()


def head():
    return subprocess.check_output(['git','rev-parse','HEAD'],cwd=REPO,text=True).strip()


def builder():
    # Reuse the audited build/provenance routines without importing that task's package globals.
    path=REPO/'apps/questie-server-bridge/deploy.py';tree=ast.parse(path.read_text())
    tree.body=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in
               ('head','native_inputs','build','ready')]
    scope=dict(Path=Path,subprocess=subprocess,common=common,datetime=datetime,timezone=timezone,
               REPO=REPO,ROOT=ROOT,BUILD=Path(r'C:\AzerothCore\Burning_Legacy_Bins'))
    exec(compile(tree,str(path),'exec'),scope)
    return SimpleNamespace(**scope)


def reviewed():
    result=common.load(ROOT/'Verification.json');assert result['passed']
    for path,digest in result['source_hashes'].items():assert common.digest(REPO/path)==digest,path
    return builder().ready()


def protected():
    for row in common.load(ROOT/'Protected.json'):
        with common.Effective(common.CLIENTS[row['label']]) as reader:
            assert common.sha(reader.read(row['member'])[0])==row['sha256'],row


def clients():
    reviewed();archives=[]
    publisher=common.publisher;publisher.ROOT=ROOT;publisher.save=lambda name,obj:common.save(ROOT/name,obj)
    tables=common.load(ROOT/'DBC_Plan.json');minimaps=common.load(ROOT/'Minimap_Plan.json')
    assets=[dict(member=str(p.relative_to(ROOT/'Payload/assets')).replace('/','\\'),path=str(p),
                 sha256=common.digest(p)) for p in (ROOT/'Payload/assets').rglob('*') if p.is_file()]
    with common.lease('client-archive-write'):
        common.publisher.closed(('Wow','WarcraftXLHost'))
        protected()
        for label,root in common.CLIENTS.items():
            dbcs=[r for r in tables if r['kind']=='client' and r['label']==label]
            maps=[r for r in minimaps if r['label']==label]
            with common.Effective(root) as reader:
                for row in dbcs+maps:
                    actual=common.sha(reader.read(row['member'])[0])
                    assert actual in (row['before_sha256'],row['sha256']),(label,row['member'],'Effective data drift')
                for row in assets:
                    raw,_=reader.read(row['member'])
                    assert raw is None or common.sha(raw)==row['sha256'],(label,row['member'],'Private asset collision')
            archives.append(publisher.publish_archive(label+'_dbc',root/'Data/Patch-I.mpq',dbcs))
            archives.append(publisher.publish_archive(label+'_art_map',root/'Data/patch-ZB.mpq',assets+maps))
            with common.Effective(root) as reader:
                for row in dbcs+assets+maps:assert common.sha(reader.read(row['member'])[0])==row['sha256']
        protected()
    common.save(ROOT/'Published_Clients.json',dict(archives=archives,source_head=head(),gameplay_verified=False))
    print('All three clients published; unrelated archive blocks and CreatureDisplayInfo preserved',flush=True)


def snapshot(cursor):
    result={}
    for name,rows in common.load(ROOT/'Owned_SQL_Rows.json').items():
        cursor.execute(f'SELECT * FROM `{name}` WHERE '+package.predicate(name,rows))
        result[name]=sorted(cursor.fetchall(),key=repr)
    cursor.execute('SELECT * FROM spell_dbc WHERE ID BETWEEN 902300 AND 902314 OR ID=902401')
    result['spell_dbc']=list(cursor.fetchall())
    return result


def servers():
    build=reviewed()
    # Packaging-only corrections need not rewrite identical client members. Verify their actual payloads.
    client_receipt=common.load(ROOT/'Published_Clients.json')
    for label,root in common.CLIENTS.items():
        with common.Effective(root) as reader:
            for archive in client_receipt['archives']:
                if Path(archive['archive']).parent.parent==root:
                    for row in archive['assets']:
                        assert common.digest(row['path'])==row['sha256']
                        assert common.sha(reader.read(row['member'])[0])==row['sha256']
    files=common.load(ROOT/'Source_Plan.json')+[r for r in common.load(ROOT/'DBC_Plan.json') if r['kind']=='server']
    with common.lease('server-publish'),common.lease('server-dbc-write'):
        common.publisher.closed(('worldserver',))
        for row in files:
            path=Path(row['target']);current=common.digest(path) if path.exists() else None
            assert current in (row['before_sha256'],row['sha256']),(path,'Deployment drift')
            assert common.digest(row['path'])==row['sha256']
        with common.connect() as conn,conn.cursor() as cur:
            cur.execute('SELECT COUNT(*) AS n FROM acore_characters.characters WHERE online<>0')
            assert cur.fetchone()['n']==0
            before=snapshot(cur)
            receipt=ROOT/'Database_After.json'
            assert before==common.load(receipt) if receipt.exists() else not any(before.values()),'Private SQL collision'
            expected=common.load(ROOT/'Owned_SQL_Rows.json')
            for command in verify.statements():
                assert command.split('`')[1] in expected,'Migration targets an unrelated table'
                cur.execute(command)
            after=snapshot(cur)
            assert all(len(after[name])==len(rows) for name,rows in expected.items()),'Migration row count mismatch'
            conn.commit();common.save(receipt,after)
        installed=[common.copy(r['path'],r['target']) for r in files]
        for root in common.SERVERS.values():
            for extension,row in build['products'].items():
                installed.append(common.copy(row['path'],root/f'worldserver.{extension}'))
        common.save(ROOT/'Published_Servers.json',dict(files=installed,source_head=head(),
            worldserver_sha256=build['products']['exe']['sha256'],utc=datetime.now(timezone.utc).isoformat()))
    print('Published live database and all three server/source/data folders',flush=True)


def share():
    receipt=builder().ready();target=ROOT/'Share'
    for relative in package.owned_sources():common.copy(REPO/relative,target/'Source/AzerothCore'/relative)
    common.copy(SQL,target/'Server/Data/data/sql/updates/pending_db_world'/SQL.name)
    common.copy(REPO/'apps/dark-portal-60/README.md',target/'README.md')
    common.copy(receipt['products']['exe']['path'],target/'Server/worldserver.exe')
    for row in common.load(ROOT/'DBC_Plan.json'):
        if row['kind']=='server' and row['label']=='dinklepack':
            common.copy(row['path'],target/'Server/Data/dbc'/(row['table']+'.dbc'))
        elif row['kind']=='client' and row['label']=='chromiecraft':
            common.copy(row['path'],target/'Client/MPQ_Source/Patch-I'/row['member'].replace('\\','/'))
    for row in common.load(ROOT/'Minimap_Plan.json'):
        if row['label']=='chromiecraft':
            common.copy(row['path'],target/'Client/MPQ_Source/patch-ZB'/row['member'].replace('\\','/'))
    for root,destination in [(ROOT/'Payload/assets',target/'Client/MPQ_Source/patch-ZB'),
                             (ROOT/'Payload/server',target/'Server')]:
        for path in root.rglob('*'):
            if path.is_file():common.copy(path,destination/path.relative_to(root))
    (target/'Server/Configuration.txt').write_text(
        'Append to configs/modules/mod_easy_respawn.conf:\n'
        'EasyRespawn.OverrideRespawnLocation.902 = 902,-249.0,1021.0,54.32,1.57\n')
    common.copy(ROOT/'Loot_Design.json',target/'Loot_Design.json')
    common.copy(ROOT/'Final_DBC_Rows.json',target/'Final_DBC_Rows.json')
    common.copy(ROOT/'Native_3D_Review/Race_3D_Preview_Standalone.html',target/'Armor_Weapon_Review.html')
    common.save(ROOT/'Share_Manifest.json',[dict(path=str(p.relative_to(target)),sha256=common.digest(p),size=p.stat().st_size)
                                          for p in target.rglob('*') if p.is_file()])
    print('Loose share contains server files, exact SQL, source and both MPQ member trees',flush=True)


def start():
    receipt=common.load(ROOT/'Published_Servers.json')
    with common.lease('server-publish'):
        common.publisher.closed(('worldserver',))
        assert common.digest(common.SERVERS['dinklepack']/'worldserver.exe')==receipt['worldserver_sha256']
        command="$raidProcess=Start-Process -FilePath 'F:\\Desktop\\Dinklepack\\worldserver.exe' "
        command+="-ArgumentList @('-c','configs/worldserver.conf') -WorkingDirectory 'F:\\Desktop\\Dinklepack' "
        command+='-WindowStyle Hidden -PassThru; $raidProcess.Id'
        pid=int(subprocess.check_output(['powershell.exe','-NoProfile','-NonInteractive','-Command',command],
                                       text=True,stdin=subprocess.DEVNULL).strip())
        common.save(ROOT/'Started.json',dict(pid=pid,utc=datetime.now(timezone.utc).isoformat()))
    print('Updated worldserver started',flush=True)


def installed():
    receipt=common.load(ROOT/'Published_Servers.json');protected()
    assert all(common.digest(r['path'])==r['sha256'] for r in receipt['files'])
    for root in common.SERVERS.values():assert common.digest(root/'worldserver.exe')==receipt['worldserver_sha256']
    for label,root in common.CLIENTS.items():
        with common.Effective(root) as reader:
            for archive in common.load(ROOT/'Published_Clients.json')['archives']:
                if Path(archive['archive']).parent.parent==root:
                    for r in archive['assets']:assert common.sha(reader.read(r['member'])[0])==r['sha256']
    with common.connect() as conn,conn.cursor() as cur:
        assert snapshot(cur)==common.load(ROOT/'Database_After.json')
        cur.execute('SELECT name,hash,state FROM updates WHERE name=%s',(SQL.name,));update=cur.fetchone()
        assert update and update['hash'].lower()==hashlib.sha1(SQL.read_bytes()).hexdigest()
    started=common.load(ROOT/'Started.json');root=common.SERVERS['dinklepack']
    command="Get-CimInstance Win32_Process -Filter \"Name='worldserver.exe'\" | "
    command+='Select-Object ProcessId,ExecutablePath | ConvertTo-Json -Compress'
    process=json.loads(subprocess.check_output(['powershell.exe','-NoProfile','-Command',command],text=True))
    assert process['ProcessId']==started['pid'] and process['ExecutablePath']==str(root/'worldserver.exe')
    log=root/'Logs/Server.log'
    assert log.stat().st_mtime>=datetime.fromisoformat(started['utc']).timestamp()
    assert '(worldserver-daemon) ready...' in log.read_text(errors='replace')
    errors=(root/'Logs/Errors.log').read_text(errors='replace');assert not errors.strip(),errors[-5000:]
    with socket.create_connection(('127.0.0.1',8085),timeout=5) as stream:
        header=b''
        while len(header)<4:
            part=stream.recv(4-len(header));assert part;header+=part
        assert int.from_bytes(header[2:4],'little')==0x01EC
    common.save(ROOT/'Final_Verification.json',dict(passed=True,process=process,updater=update,
        source_head=head(),client_roots=3,server_roots=3,live_sql=True,startup_ready=True,gameplay_verified=False))
    print('Installed hashes, SQL, database updater, clean startup and world socket verified',flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('mode',choices=('build','clients','servers','share','start','verify'))
    {'build':lambda:builder().build(),'clients':clients,'servers':servers,'share':share,
     'start':start,'verify':installed}[parser.parse_args().mode]()
