"""Compile the frozen current server sources under the shared build lease."""
from pathlib import Path
import json
import os
import subprocess
import corrections as task

BUILD = Path(r'C:\AzerothCore\Burning_Legacy_Bins')
CMAKE = r'C:\Program Files\Microsoft Visual Studio\18\Insiders\Common7\IDE\CommonExtensions\Microsoft\CMake\CMake\bin\cmake.exe'


def inputs():
    paths = set()
    for name in ('src', 'deps', 'conf', 'modules'):
        paths.update(p for p in (task.data.REPO / name).rglob('*') if p.is_file() and
            (p.suffix.lower() in {'.cpp', '.c', '.h', '.hpp', '.inl', '.inc', '.in', '.cmake'} or p.name == 'CMakeLists.txt'))
    paths.add(task.data.REPO / 'CMakeLists.txt')
    return {str(p): task.data.sha(p.read_bytes()) for p in sorted(paths)}


def main():
    out = task.ROOT / 'Build'
    out.mkdir(parents=True, exist_ok=True)
    with task.data.lease('Burning_Legacy_Bins-build.lock'):
        before = inputs()
        task.data.save(out / 'Inputs.json', before)
        environment = os.environ.copy()
        environment['_CL_'] = environment.get('_CL_', '') + ' /MP2'
        print('Building current server sources', flush=True)
        with (out / 'Compile.log').open('w', encoding='utf-8') as log:
            result = subprocess.run([CMAKE, '--build', str(BUILD), '--config', 'Release',
                '--target', 'worldserver', '--parallel', '1', '--', '/p:BuildInParallel=false', '/nr:false'],
                env=environment, stdout=log, stderr=subprocess.STDOUT)
        assert result.returncode == 0, 'Build failed; inspect Compile.log'
        assert before == inputs(), 'Source changed during build'
        products = {suffix: dict(path=str(BUILD / 'bin/Release' / ('worldserver.' + suffix)),
            sha256=task.data.sha((BUILD / 'bin/Release' / ('worldserver.' + suffix)).read_bytes()))
            for suffix in ('exe', 'pdb')}
        task.data.save(out / 'Receipt.json', dict(passed=True, source_unchanged=True, products=products))
        print(json.dumps(products), flush=True)


if __name__ == '__main__':
    main()
