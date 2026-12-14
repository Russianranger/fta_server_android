"""Build from current server sources and a complete frozen WarcraftXL source snapshot."""
import importlib.util
import sys
from pathlib import Path
import control_data as task

CLIENT_SOURCE = Path(r"F:\Desktop\Dinklepack\Source\WarcraftXL")
CLIENT_OUT = task.DELIVERY / "WarcraftXL"
SERVER_OUT = task.DELIVERY / "Server"
SERVER_BUILD = SERVER_OUT / "Delivery/Build"
RECIPE = Path(r"G:\WoW Stuff\Tools-master\HallowEndCostumeAuthoring\20261006_Review1\Research\Revision18_Ingame_Hat_Fits_and_Crash\Audit\build_preview_guard.py")


def module(name,path):
    spec = importlib.util.spec_from_file_location(name,path)
    value = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(value)
    return value


def main():
    mode = sys.argv[1]
    if mode == "server":
        recipe = module("control_server_recipe",task.REPO/"apps/dk-tier6/build_server.py")
        recipe.ROOT = SERVER_OUT
        recipe.save = lambda name,value: task.save(SERVER_OUT/name,value)
        recipe.main()
        assert "dk_control.cpp" in (recipe.BUILD/"src/server/scripts/scripts.vcxproj").read_text()
    else:
        assert task.sha(RECIPE.read_bytes()) == "48a9629f5bd746bef6df44ae919240779e9e35eac3067cce6b35f64e33dc06a6"
        recipe = module("control_client_recipe",RECIPE)
        recipe.OUT, recipe.FROZEN, recipe.BUILD = CLIENT_OUT, CLIENT_OUT/"Source/WarcraftXL", CLIENT_OUT/"Build/core-win32"
        recipe.OWNED_COMPILED = {"scripts/wxl-character-animation-lab/src/CharacterAnimationLab.cpp"}
        with task.lease("WarcraftXL-build"):
            recipe.freeze() if mode == "client-freeze" else recipe.build()
        if mode != "client-freeze":
            receipt = task.load(CLIENT_OUT / "build-receipt.json")
            receipt["scope"] = "Wraith Walk: hover only, cancel the local channel before committed melee attack checks"
            task.save(CLIENT_OUT / "build-receipt.json", receipt)


if __name__ == "__main__":
    main()
