"""Run the new collection through the existing disposable build-12340 loot/equipment fixture."""
import argparse

import batch as b


def main(action, resume=False):
    validation = b.s.module("weapon_discovery_protocol", b.APP.parent / "expansion_20261013/native_validation.py")
    validation.FIRST, validation.LAST, validation.ROOT = b.FIRST, b.LAST, b.ROOT
    validation.ACCOUNT, validation.NAME = "WD25W20261014", "Wpwcheck"
    validation.native.ACCOUNT = validation.ACCOUNT
    original = validation.discoveries
    original_client = validation.Client
    current = dict(class_id=1)

    class WeaponClient(original_client):
        def send(self, opcode, body=b""):
            if opcode == 0x36:
                # Preserve the fixture packet and choose a class that normally supports the weapon.
                at = body.index(0) + 2
                body = body[:at] + bytes([current["class_id"]]) + body[at + 1:]
            return super().send(opcode, body)

    validation.Client = WeaponClient

    def discoveries(client, guid, data):
        # Fixture-only training; production classes retain their normal trainers and restrictions.
        for spell in (196, 197, 198, 199, 200, 201, 202, 227, 264, 266, 1180, 5009):
            client.command(f".learn {spell}")
        filtered = dict(data, objects=[obj for obj in data["objects"]
                        if (obj["subclass"] == 19) == (current["class_id"] == 5)])
        original(client, guid, filtered)

    validation.discoveries = discoveries
    validation.trinkets = lambda client, guid, data: None
    if action != "test":
        validation.main(action)
        return
    fixtures = []
    try:
        for index, class_id in enumerate((1, 5)):
            current["class_id"] = class_id
            validation.REPORT.update(passed=False, cleanup_complete=False, spawns=[])
            validation.main(action, resume=resume if index == 0 else False)
            fixtures.append(dict(class_id=class_id, account=validation.REPORT["account"],
                character=validation.REPORT["character"], cleanup_complete=validation.REPORT["cleanup_complete"],
                spawns=validation.REPORT["spawns"]))
        assert len(validation.REPORT["discoveries"]) == len(validation.REPORT["equipment"]) == 25
    finally:
        validation.REPORT["fixtures"] = fixtures
        validation.REPORT["passed"] = (len(validation.REPORT["discoveries"]) == 25 and
            len(validation.REPORT["equipment"]) == 25 and validation.REPORT["cleanup_complete"])
        b.s.save(b.ROOT / "Reports/Native_Validation.json", validation.REPORT)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("test", "cleanup", "shutdown"))
    parser.add_argument("--resume", action="store_true")
    args = parser.parse_args()
    main(args.action, args.resume)
