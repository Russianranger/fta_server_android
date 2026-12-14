"""Check Druid purchases through the multi-trainer's actual gossip route."""
import argparse
import struct
import traceback

from feral_common import ROAR, ROOT, delivery, save
import native_check as player

REPORT = player.REPORT
REPORT["mode_name"] = "Druid_multitrainer"


def catalog(body):
    count = struct.unpack_from("<I", body, 12)[0]
    return {struct.unpack_from("<I", body, 16 + i * 38)[0]:
            dict(state=body[20 + i * 38], level=body[33 + i * 38]) for i in range(count)}


def open_class(client, trainer):
    client.send(0x17B, struct.pack("<Q", trainer))
    body = client.wait(0x17D)
    guid, menu, _, count = struct.unpack_from("<QIII", body)
    assert guid == trainer and count > 0
    at, chosen = 20, None
    for _ in range(count):
        option, _, _, _ = struct.unpack_from("<IBBI", body, at)
        at += 10
        end = body.index(0, at)
        label = body[at:end].decode()
        at = body.index(0, end + 1) + 1
        if "Train my Druid abilities" in label:
            chosen = option
    assert chosen is not None, body.hex()
    client.send(0x17C, struct.pack("<QII", trainer, menu, chosen))
    return catalog(client.wait(0x1B1))


def main(mode):
    with delivery.lease("server-publish"), delivery.lease("server-publish.lock"):
        with player.base.fixture(4, 11, "Druidtrainer") as (client, guid, spawn):
            trainer = spawn(601061)
            client.self_command(guid, ".modify money 10000000")
            if mode.startswith("bear"):
                client.self_command(guid, ".character level Druidtrainer 40")
                listed = open_class(client, trainer)
                for spell in (99, 5229, 5211, 5209):
                    assert listed[spell]["state"] == 1, (spell, listed[spell])
                client.buy(trainer, 99, success=False)
                player.check("Bear abilities remain unavailable without either Bear Form")
                form = 5487 if mode == "bear-base" else 9634
                form_name = "Bear Form" if form == 5487 else "Dire Bear Form"
                client.self_command(guid, f".learn {form}")
                assert form in client.learned and (9634 if form == 5487 else 5487) not in client.learned
                client.self_command(guid, ".character level Druidtrainer 9")
                listed = open_class(client, trainer)
                assert listed[99]["state"] == 1
                client.buy(trainer, 99, success=False)
                player.check(form_name + " does not bypass trainer level requirements")
                client.self_command(guid, ".character level Druidtrainer 40")
                listed = open_class(client, trainer)
                assert listed[6808]["state"] == 1
                client.buy(trainer, 6808, success=False)
                player.check(form_name + " does not bypass Maul's previous-rank requirement")
                for spell in (99, 5229, 5211, 5209):
                    available = mode != "bear-before"
                    assert listed[spell]["state"] == (0 if available else 1), (spell, listed[spell])
                    client.buy(trainer, spell, success=available)
                    assert (spell in client.learned) == available
                    player.check((form_name + " unlocks spell " if available else
                                  "Reproduced missing Bear Form prerequisite for spell ") + str(spell),
                                 listed[spell])
                return
            listed = open_class(client, trainer)
            for spell in (8921, 774, ROAR):
                assert listed.get(spell, {}).get("state") == 0, (spell, listed.get(spell))
                client.buy(trainer, spell)
                assert spell in client.learned, (spell, client.learned)
                player.check("Druid multi-trainer purchase learns spell " + str(spell), listed[spell])
            listed = open_class(client, trainer)
            assert all(listed[spell]["state"] == 2 for spell in (8921, 774, ROAR))
            player.check("Reopening the Druid catalog shows all three purchases as known")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("standard", "bear-before", "bear", "bear-base"),
                        nargs="?", default="standard")
    mode = parser.parse_args().mode
    try:
        main(mode)
        REPORT["passed"] = True
    except Exception:
        REPORT["failure"] = traceback.format_exc()
        raise
    finally:
        name = "Native_Druid_Multitrainer.json" if mode == "standard" else "Native_Druid_Training_" + mode + ".json"
        save(ROOT / "Reports" / name, REPORT)
