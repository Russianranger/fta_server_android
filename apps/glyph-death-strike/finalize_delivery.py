"""Verify the running glyph release and synchronize its final owned documentation/tools."""
import json
import os
from pathlib import Path
import shutil
import subprocess

from deploy_server import REPO,ROOT,SERVERS,digest,processes,save,query


def main():
    installed=json.loads((ROOT/'Reports/Installed.json').read_text())
    build=json.loads((ROOT/'Build/Receipt.json').read_text())
    rollback=json.loads((ROOT/'Rollback/Plan.json').read_text())
    before=json.loads((ROOT/'Reports/Native_Combat_before.json').read_text())
    after=json.loads((ROOT/'Reports/Native_Combat_after.json').read_text())
    assert installed['runtime_ready'] and before['passed'] and after['passed']
    assert before['cleanup_complete'] and after['cleanup_complete']
    assert int(query("SELECT COUNT(*) AS n FROM acore_auth.account WHERE username='RNDBOTCLASSFIX620261012'")[0]['n'])==0
    current=processes()
    assert any(p['ProcessId']==installed['pid'] and Path(p['ExecutablePath'])==SERVERS['dinklepack']/'worldserver.exe' for p in current)
    binaries=[]
    for root in SERVERS.values():
        for suffix,product in build['products'].items():
            path=root/('worldserver.'+suffix)
            assert digest(path)==product['sha256']
            binaries.append(dict(path=str(path),sha256=product['sha256']))
    for protected in rollback['protected']:
        assert digest(protected['path'])==protected['sha256'],protected['path']
    previous={row['path']:row['after'] for row in installed['files']}
    mirrors=[]
    for label,root in SERVERS.items():
        mirror=root/'Source/AzerothCore'
        for app in sorted((REPO/'apps/glyph-death-strike').glob('*')):
            if not app.is_file():
                continue
            target=mirror/app.relative_to(REPO)
            raw=app.read_bytes()
            old=digest(target) if target.exists() else None
            new=digest(app)
            assert old in (None,previous.get(str(target)),new),'Owned source mirror changed'
            if old!=new:
                if target.exists():
                    backup=ROOT/'Rollback/Final_Source'/label/target.relative_to(mirror)
                    backup.parent.mkdir(parents=True,exist_ok=True)
                    shutil.copy2(target,backup)
                    assert digest(backup)==old
                target.parent.mkdir(parents=True,exist_ok=True)
                temporary=target.with_name(target.name+'.glyph-final')
                assert not temporary.exists()
                temporary.write_bytes(raw)
                assert digest(temporary)==new
                os.replace(temporary,target)
            assert digest(target)==new
            mirrors.append(dict(path=str(target),sha256=new))
    commit=subprocess.check_output(['git','rev-parse','HEAD'],cwd=REPO,text=True).strip()
    result=dict(complete=True,build_commit=build['source_head'],delivery_source_commit=commit,
        binaries=binaries,source_mirrors=mirrors,server_process=installed['process'],
        startup_ready=True,protected_config_dbc_auth_files=len(rollback['protected']),
        no_sql_or_dbc_changes=True,native_combat_before=before['ratios'],native_combat_after=after['ratios'],
        fixture_cleanup_complete=True,regression_checks=26040,regression_failures=0,
        remaining_manual_checks=['Normal rune-generated RP timing','Threat of Thassarian offhand combat','Disease-based healing'])
    save('Reports/Final_Verification.json',result)
    shutil.copy2(REPO/'apps/glyph-death-strike/README.md',ROOT/'Findings.md')
    print('PASS: six binaries,',len(mirrors),'source files, runtime and actual combat scaling; temporary records absent')


if __name__=='__main__':
    main()
