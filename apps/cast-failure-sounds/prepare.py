"""Prepare source diffs and a fixture of the actual sound detour; never build or deploy."""
from difflib import unified_diff
import hashlib
import json
from pathlib import Path
import sys

REPO = Path(__file__).resolve().parents[2]
ROOT = Path(r"G:\Codex_Workspace\DeploymentArtifacts\Cast_Failure_Sounds_20261013")
LAUNCHER = Path(r"F:\Desktop\Dinklepack\Source\DinkleLauncher")
WXL = Path(r"F:\Desktop\Dinklepack\Source\WarcraftXL")


def main():
    sys.path.insert(0, str(REPO / "apps/hunter-cobra-range"))
    import cobra

    observations = []
    expected = {1424: "Fire", 1425: "Frost", 1426: "Nature", 1427: "Shadow", 1428: "Holy"}
    for label, client in cobra.CLIENTS.items():
        with cobra.Effective(client) as effective:
            raw, source = effective.read(r"DBFilesClient\SoundEntries.dbc")
        table = cobra.DBC("SoundEntries", raw)
        rows = []
        for identity, school in expected.items():
            row = table.rows[identity]
            assert row["Name"] == "SpellFizzle" + school, (label, identity)
            assert row["SoundType"] == 26, (label, identity)
            assert row["DirectoryBase"].lower() == r"sound\spells\fizzle"
            assert row["File[0]"] == "Fizzle" + school + "A.wav"
            rows.append({"id": identity, "name": row["Name"], "file": row["File[0]"]})
        observations.append({"client": label, "source": str(source), "kits": rows})

    manifest = json.loads((ROOT / "before.json").read_text())
    after = {}
    for name, value in manifest.items():
        old = (ROOT / "Before" / name).read_text(encoding="utf-8")
        new_path = Path(value["source"])
        new = new_path.read_text(encoding="utf-8")
        assert hashlib.sha256((ROOT / "Before" / name).read_bytes()).hexdigest() == value["sha256"]
        after[name] = hashlib.sha256(new_path.read_bytes()).hexdigest()
        if name.startswith("Launcher/"):
            patch = "".join(unified_diff(old.splitlines(True), new.splitlines(True),
                                         fromfile="a/" + name, tofile="b/" + name))
            with (Path(__file__).parent / "launcher.patch").open("a", encoding="utf-8", newline="\n") as out:
                out.write(patch)

    text = (WXL / "src/runtime/GameHooks.cpp").read_text(encoding="utf-8")
    start = text.index("    int __cdecl hkPlaySoundKit(")
    brace = text.index("{", start)
    depth, end = 1, brace + 1
    while depth:
        depth += (text[end] == "{") - (text[end] == "}")
        end += 1
    hook = text[start:end]
    template = Path(__file__).with_name("hook_test.cpp.in").read_text(encoding="utf-8")
    (ROOT / "hook_test.cpp").write_text(template.replace("@HOOK@", hook), encoding="utf-8", newline="\n")
    report = {"status": "source prepared; no compilation or deployment", "source_hashes": after,
              "client_data_checks": observations, "build_and_gameplay_verified": False}
    (ROOT / "source-review.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print("Prepared source diffs, production-hook fixture, and fizzle identities for all three clients.")


if __name__ == "__main__":
    # Replace this task-owned output so rerunning preparation is idempotent.
    Path(__file__).with_name("launcher.patch").write_text("", encoding="utf-8")
    main()
