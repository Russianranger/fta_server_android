"""Read back the complete scoped release and require cleaned live native fixtures."""
import hashlib

from scale_common import MIGRATION, REPO, ROOT, digest, load, query, save
from deploy import validate_build
import fixtures


def main():
    installed = load("Installed.json")
    runtime = load("Reports/Runtime.json")
    assert installed["installed"] and installed["runtime_ready"]
    assert runtime["passed"] and runtime["cleanup_complete"]
    build = validate_build()
    for row in installed["files"]:
        assert digest(row["target"]) == row["after"], row["target"]
        assert not row["backup"] or digest(row["backup"]) == row["before"]
    for row in installed["protected"]:
        assert digest(row["path"]) == row["sha256"], row["path"]
    assert load("Fixture.json")["cleaned"]
    assert not query(f"SELECT guid FROM gameobject WHERE id={fixtures.ENTRY};")
    assert not query(f"SELECT entry FROM gameobject_template WHERE entry={fixtures.ENTRY};")
    migration = REPO / "data/sql/updates/pending_db_world" / MIGRATION
    applied = query("SELECT name,hash,state FROM updates WHERE name='" + MIGRATION + "';")
    assert len(applied) == 1 and applied[0]["hash"].lower() == hashlib.sha1(migration.read_bytes()).hexdigest()
    report = dict(passed=True, target_count=len(installed["files"]), protected_count=len(installed["protected"]),
                  runtime_tests=len(runtime["tests"]), fixtures_clean=True, build=build,
                  installed_report=str(ROOT / "Installed.json"), applied_migration=applied[0],
                  rendered_mouse_interaction_verified=False)
    save("Reports/Final_Receipt.json", report)
    print("Verified all installed files, preserved configs/DBCs/authserver and clean native fixtures", flush=True)


if __name__ == "__main__":
    main()
