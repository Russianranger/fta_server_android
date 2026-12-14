"""Create, log in and delete five disposable druids through native build-12340 packets."""
import importlib.util
import json
from pathlib import Path
import sys

APP = Path(__file__).resolve().parent
REPO = APP.parents[1]
EVIDENCE = Path(r"G:\Codex_Workspace\DeploymentArtifacts\Starter_Outfit_Repair_20261014")
ROOT = Path(r"G:\WoW Stuff\Tools-master\Starter_Outfit_Repair_20261014")
sys.path.insert(0, str(REPO / "apps/challenge-account-rewards"))
import maintenance
maintenance.ROOT = EVIDENCE
spec = importlib.util.spec_from_file_location("starter_native_fixtures",
    REPO / "apps/challenge-account-rewards/native_validation.py")
fixture = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fixture)


def main():
    targets = json.loads((ROOT / "Research/Druid_Outfits.json").read_text())
    names = {(6, 0): "Sttaurenm", (6, 1): "Sttaurenf", (10, 0): "Stbloodm",
             (10, 1): "Stbloodf", (17, 0): "Sttuskarr"}
    report = dict(passed=False, rendered_client=False, characters=[], cleanup=False)
    assert maintenance.query("SELECT COUNT(*) FROM characters WHERE online<>0") == [["0"]]
    with fixture.account("CHREWARD_OUTFITS20261014", []) as (client, aid, guids):
        for target in targets:
            race, sex = target["outfit"]["RaceID"], target["outfit"]["SexID"]
            name = names[race, sex]
            assert not maintenance.query(f"SELECT guid FROM characters WHERE name='{name}'")
            if client.disconnected:
                client.reconnect()
            client.send(0x36, name.encode() + b"\0" + bytes((race, 11, sex, 0, 0, 0, 0, 0, 0)))
            response = client.wait(0x3A)
            rows = maintenance.query(f"SELECT guid FROM characters WHERE account={aid} AND name='{name}'")
            assert len(rows) == 1, (name, response.hex())
            guid = int(rows[0][0])
            guids[name] = guid
            fixture.REPORT["characters"].append(guid)
            fixture.record()
            client.login(guid)
            client.poll(.5)
            live = maintenance.query(f"SELECT race,class,gender,level,online FROM characters WHERE guid={guid}")
            assert live[0][:4] == list(map(str, (race, 11, sex, 1))), live
            client.logout()
            inventory = maintenance.query("SELECT ci.slot,ii.itemEntry,it.displayid FROM character_inventory ci "
                "JOIN item_instance ii ON ii.guid=ci.item "
                "JOIN acore_world.item_template it ON it.entry=ii.itemEntry "
                f"WHERE ci.guid={guid} AND ci.bag=0 AND ci.slot<19 ORDER BY ci.slot")
            expected = {p["item"]["ID"]: p["display"]["ID"] for p in target["pieces"]
                        if p["item"]["ID"] >= 384000 and p["item"]["ID"] <= 384445}
            actual = {int(r[1]): int(r[2]) for r in inventory}
            assert len(expected) == 6 and all(actual.get(k) == v for k, v in expected.items()), inventory
            report["characters"].append(dict(race=race, sex=sex, creation_response=response.hex(),
                login=True, equipped=inventory, expected_custom_items=expected))
            maintenance.save("Reports/Native_Progress.json", report)
            print(f"PASS: race {race}, sex {sex}, druid created and logged in with six correct pieces.", flush=True)
    assert not maintenance.query("SELECT id FROM acore_auth.account WHERE username='CHREWARD_OUTFITS20261014'")
    assert not maintenance.query("SELECT guid FROM characters WHERE name IN ('" + "','".join(names.values()) + "')")
    report.update(passed=True, cleanup=True)
    maintenance.save("Reports/Native_Validation.json", report)
    print("PASS: native creation/login/equipment checks; all disposable characters and account removed.", flush=True)


if __name__ == "__main__":
    main()
