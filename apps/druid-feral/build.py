"""Build the already configured server and reject source drift before publishing."""
from datetime import datetime, timezone
import shutil
import subprocess

from feral_common import BIN, ROOT, REPO, delivery, digest, module, save

existing = module("feral_build_inputs", "apps/dk-tier6/build_server.py")


def main():
    with delivery.lease("Burning_Legacy_Bins-build"):
        before = existing.inputs()
        save(ROOT / "Build/Inputs.json", dict(files=before, utc=datetime.now(timezone.utc).isoformat()))
        command = [str(existing.CMAKE), "--build", str(existing.BUILD), "--config", "Release",
                   "--target", "worldserver", "--parallel", "2", "--", "/p:BuildInParallel=false",
                   "/p:CL_MPCount=2", "/nr:false"]
        with (ROOT / "Build/Compile.log").open("w", encoding="utf-8") as log:
            result = subprocess.run(command, stdout=log, stderr=subprocess.STDOUT)
        assert result.returncode == 0, "Build failed; inspect Build/Compile.log"
        after = existing.inputs()
        assert before == after, "Shared C++ sources changed during the build"
        products = []
        for suffix in ("exe", "pdb"):
            source = BIN / ("worldserver." + suffix)
            target = ROOT / "Build" / source.name
            shutil.copy2(source, target)
            assert digest(target) == digest(source)
            products.append(dict(path=str(target), sha256=digest(target)))
        save(ROOT / "Build/Receipt.json", dict(passed=True, source_unchanged=True, products=products))
        print("Worldserver build passed; source hashes stayed unchanged.", flush=True)


if __name__ == "__main__":
    main()
