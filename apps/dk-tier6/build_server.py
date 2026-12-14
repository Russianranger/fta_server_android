"""User-authorized shared worldserver build with exact source and product receipts."""
from datetime import datetime, timezone
from pathlib import Path
import json
import shutil
import subprocess

from prepare_delivery import REPO, ROOT, lease, save
from deploy_clients import digest

BUILD = Path(r"C:\AzerothCore\Burning_Legacy_Bins")
CMAKE = (Path(r"C:\Program Files\Microsoft Visual Studio\18\Insiders\Common7\IDE") /
         "CommonExtensions/Microsoft/CMake/CMake/bin/cmake.exe")


def inputs():
    paths = set()
    roots = [REPO/name for name in ("src", "deps", "conf", "modules")]
    for root in roots:
        if root.exists():
            paths.update(path for path in root.rglob("*") if path.is_file()
                and path.suffix.lower() in {".cpp", ".c", ".h", ".hpp", ".inl", ".inc", ".in", ".cmake"})
    paths.update(REPO.rglob("CMakeLists.txt"))
    paths.update(REPO.glob("*.cmake"))
    return [dict(path=str(path), sha256=digest(path)) for path in sorted(paths)]


def main():
    assert __debug__
    with lease("Burning_Legacy_Bins-build"):
        before = inputs()
        manifest = dict(utc=datetime.now(timezone.utc).isoformat(), files=before,
            source_head=subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=REPO, text=True).strip())
        save("Delivery/Build/Inputs.json", manifest)
        print("Recorded "+str(len(before))+" build inputs, including ignored custom scripts", flush=True)
        for name, args in (
            ("Configure", [str(CMAKE), "-S", str(REPO), "-B", str(BUILD)]),
            ("Compile", [str(CMAKE), "--build", str(BUILD), "--config", "Release", "--target",
                         "worldserver", "--parallel", "2", "--", "/p:BuildInParallel=false",
                         "/p:CL_MPCount=2", "/nr:false"])):
            with (ROOT/"Delivery/Build"/(name+".log")).open("w", encoding="utf-8") as log:
                result = subprocess.run(args, stdout=log, stderr=subprocess.STDOUT)
            assert result.returncode == 0, name+" failed; inspect the saved log"
            if name == "Configure":
                project = BUILD/"src/server/scripts/scripts.vcxproj"
                assert "dk_tier6_sets.cpp" in project.read_text(encoding="utf-8-sig")
            print(name+" passed", flush=True)
        after = inputs()
        if before != after:
            old = {r["path"]:r["sha256"] for r in before}
            changed = [r["path"] for r in after if old.get(r["path"]) != r["sha256"]]
            save("Delivery/Build/Source_Drift.json", dict(changed=changed))
            raise RuntimeError("Shared sources changed during the build; rebuild before publishing")
        products = {}
        for suffix in ("exe", "pdb"):
            source = BUILD/"bin/Release"/("worldserver."+suffix)
            target = ROOT/"Delivery/Build"/source.name
            shutil.copy2(source, target)
            assert digest(source) == digest(target)
            products[suffix] = dict(path=str(target), sha256=digest(target))
        receipt = dict(passed=True, source_unchanged=True, source_head=manifest["source_head"],
            inputs=str(ROOT/"Delivery/Build/Inputs.json"), products=products, dk_tier6_compiled=True,
            utc=datetime.now(timezone.utc).isoformat())
        save("Delivery/Build/Receipt.json", receipt)
        print(json.dumps(receipt), flush=True)


if __name__ == "__main__":
    main()
