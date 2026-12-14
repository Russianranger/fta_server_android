"""Build the authorized current server; never deploy compiler output automatically."""
from datetime import datetime, timezone
from pathlib import Path
import importlib.util
import json
import shutil
import subprocess
import sys

REPO = Path(__file__).resolve().parents[2]
ROOT = Path(r'G:\Codex_Workspace\DeploymentArtifacts\Glyph_Death_Strike_20261017')
sys.path.insert(0, str(REPO / 'apps/dk-tier6'))
spec = importlib.util.spec_from_file_location('glyph_server_build_recipe', REPO / 'apps/dk-tier6/build_server.py')
recipe = importlib.util.module_from_spec(spec)
spec.loader.exec_module(recipe)


def save(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2)+'\n', encoding='utf-8', newline='\n')


def main():
    output = ROOT / 'Build'
    output.mkdir(exist_ok=True)
    cache = (recipe.BUILD / 'CMakeCache.txt').read_text()
    assert 'CMAKE_HOME_DIRECTORY:INTERNAL=' + REPO.as_posix() in cache
    with recipe.lease('Burning_Legacy_Bins-build'):
        inputs = recipe.inputs()
        manifest = dict(source_head=subprocess.check_output(['git','rev-parse','HEAD'],cwd=REPO,text=True).strip(),
            utc=datetime.now(timezone.utc).isoformat(),files=inputs)
        save(output/'Inputs.json',manifest)
        print('Frozen',len(inputs),'complete source/build inputs',flush=True)
        command = [str(recipe.CMAKE),'--build',str(recipe.BUILD),'--config','Release',
            '--target','worldserver','--parallel','2','--','/p:BuildInParallel=false','/p:CL_MPCount=2','/nr:false']
        with (output/'Compile.log').open('w',encoding='utf-8') as log:
            result = subprocess.run(command,cwd=REPO,stdout=log,stderr=subprocess.STDOUT)
        assert result.returncode == 0,'Build failed; see Compile.log'
        assert recipe.inputs() == inputs,'Source/build inputs changed during compilation'
        products = {}
        for suffix in ('exe','pdb'):
            source = recipe.BUILD/'bin/Release'/('worldserver.'+suffix)
            target = output/source.name
            shutil.copy2(source,target)
            expected = recipe.digest(source)
            assert recipe.digest(target) == expected
            products[suffix] = dict(path=str(target),sha256=expected,bytes=target.stat().st_size)
        save(output/'Receipt.json',dict(passed=True,source_unchanged=True,source_head=manifest['source_head'],
            inputs=str(output/'Inputs.json'),command=command,products=products,
            utc=datetime.now(timezone.utc).isoformat()))
        print('Build and product readback passed',json.dumps(products),flush=True)


if __name__ == '__main__':
    main()
