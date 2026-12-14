"""Build the current authorized glyph changes with a frozen complete source manifest."""
from datetime import datetime, timezone
import shutil
import subprocess
import sys

from catalog import REPO, ROOT

sys.path.insert(0, str(REPO / 'apps/glyph-mage-repairs'))
from glyph_common import digest, module, save


def main():
    recipe = module('outland_build_recipe', 'apps/glyph-death-strike/build_server.py').recipe
    output = ROOT / 'Build'
    output.mkdir(exist_ok=True)
    with recipe.lease('Burning_Legacy_Bins-build'):
        inputs = recipe.inputs()
        save(output / 'Inputs.json', dict(files=inputs, utc=datetime.now(timezone.utc).isoformat(),
             source_head=subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=REPO, text=True).strip()))
        print('Frozen', len(inputs), 'complete inputs, including ignored Custom sources', flush=True)
        commands = {
            'Configure': [str(recipe.CMAKE), '-S', str(REPO), '-B', str(recipe.BUILD)],
            'Compile': [str(recipe.CMAKE), '--build', str(recipe.BUILD), '--config', 'Release',
                        '--target', 'worldserver', '--parallel', '2', '--', '/p:BuildInParallel=false',
                        '/p:CL_MPCount=2', '/nr:false'],
        }
        for name, command in commands.items():
            with (output / (name + '.log')).open('w', encoding='utf-8') as log:
                result = subprocess.run(command, cwd=REPO, stdout=log, stderr=subprocess.STDOUT)
            assert result.returncode == 0, name + ' failed; inspect the saved log'
            if name == 'Configure':
                project = recipe.BUILD / 'src/server/scripts/scripts.vcxproj'
                assert 'outland_glyphs.cpp' in project.read_text(encoding='utf-8-sig')
            print(name, 'passed', flush=True)
        assert recipe.inputs() == inputs, 'Source changed during compilation; rebuild before publishing'
        products = {}
        for suffix in ('exe', 'pdb'):
            source = recipe.BUILD / 'bin/Release' / ('worldserver.' + suffix)
            target = output / source.name
            shutil.copy2(source, target)
            assert digest(source) == digest(target)
            products[suffix] = dict(path=str(target), sha256=digest(target))
        save(output / 'Receipt.json', dict(passed=True, source_unchanged=True, inputs=str(output / 'Inputs.json'),
             products=products, commands=commands, utc=datetime.now(timezone.utc).isoformat()))
        print('Build and product readback passed', flush=True)


if __name__ == '__main__':
    main()
