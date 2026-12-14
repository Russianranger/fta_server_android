"""Use the established server and frozen native WarcraftXL release recipes."""
from pathlib import Path
import argparse
import importlib.util
import prepare as task

CLIENT_SOURCE = Path(r"F:\Desktop\Dinklepack\Source\WarcraftXL")
CLIENT_OUT = task.DELIVERY / "WarcraftXL"
SERVER_OUT = task.DELIVERY / "Server"
SERVER_BUILD = SERVER_OUT / "Delivery/Build"
RECIPE = Path(r"G:\WoW Stuff\Tools-master\HallowEndCostumeAuthoring\20261006_Review1\Research") / (
    "Revision18_Ingame_Hat_Fits_and_Crash/Audit/build_preview_guard.py")


def module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    value = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(value)
    return value


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("server", "client-freeze", "client-build"))
    mode = parser.parse_args().mode
    if mode == "server":
        recipe = module("wraith_server_build", task.REPO / "apps/dk-tier6/build_server.py")
        recipe.ROOT = SERVER_OUT
        recipe.save = lambda name, value: task.save(SERVER_OUT / name, value)
        recipe.main()
        assert "dk_wraith_walk.cpp" in (recipe.BUILD / "src/server/scripts/scripts.vcxproj").read_text()
    else:
        assert task.sha(RECIPE.read_bytes()) == "48a9629f5bd746bef6df44ae919240779e9e35eac3067cce6b35f64e33dc06a6"
        recipe = module("wraith_client_build", RECIPE)
        recipe.OUT = CLIENT_OUT
        recipe.FROZEN = CLIENT_OUT / "Source/WarcraftXL"
        recipe.BUILD = CLIENT_OUT / "Build/core-win32"
        recipe.OWNED_COMPILED = {"scripts/wxl-character-animation-lab/src/CharacterAnimationLab.cpp"}
        original_save = recipe.save

        def save(name, value):
            value["build_recipe"] = dict(path=str(RECIPE), sha256=task.sha(RECIPE.read_bytes()))
            value["scope"] = ("Wraith Walk shoulder-arm overlay and Hover; explicit Broken/Tuskarr "
                              "Wraith Walk/Levitate fallbacks; prior runtime retained")
            original_save(name, value)

        recipe.save = save
        with task.lease("WarcraftXL-build"):
            recipe.freeze() if mode == "client-freeze" else recipe.build()


if __name__ == "__main__":
    assert __debug__
    main()
