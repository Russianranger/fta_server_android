"""Native DK checks for cleave shares, presence gating, duration and recharge rate."""
import struct

from native_validation import query, unpacked


def duration(aura):
    raw = bytes.fromhex(aura["packet"])
    _, at = unpacked(raw)
    at += 5
    flags = raw[at]
    at += 3
    if not flags & 8:
        _, at = unpacked(raw, at)
    assert flags & 0x20, aura
    return struct.unpack_from("<II", raw, at)


def test(fixture, check):
    with fixture(1, 6, "Dkclasstest") as (client, guid, spawn):
        primary = spawn(31146, -9513)
        secondary = spawn(31146, -9512, -244)
        far = spawn(31146, -9501)
        client.select(guid)
        for spell in (201, 55090, 43265, 55078, 48265, 47541, 49143):
            client.command(f".learn {spell}")
        client.command(".additem 25")
        client.command(".save")
        inventory = query("SELECT c.slot FROM acore_characters.character_inventory c "
            "JOIN acore_characters.item_instance i ON i.guid=c.item "
            f"WHERE c.guid={guid} AND c.bag=0 AND i.itemEntry=25;")
        assert len(inventory) == 1
        if int(inventory[0]["slot"]) != 15:
            client.send(0x10A, bytes([255, int(inventory[0]["slot"])]))
            client.poll(.4)
        for command in (".setskill 43 400 400", ".cheat power on", ".cheat cooldown on"):
            client.command(command)

        def strike():
            for _ in range(10):
                start = len(client.damage)
                client.cast_unit(55090, primary)
                client.poll(.4)
                hits = client.damage[start:]
                if any(hit["spell"] == 55090 and hit["damage"] > 0 for hit in hits):
                    return hits
            raise AssertionError("No landed Scourge Strike")

        outside = strike()
        assert not any(hit["spell"] in (979618, 979619) for hit in outside), outside
        check("Scourge Strike does not cleave outside Death and Decay", outside)
        client.cast_unit(55078, primary)
        start = len(client.cast_results)
        client.cast(43265, destination=(-9515, -246, 60))
        assert any(result["spell"] == 43265 for result in client.cast_results[start:]), "Death and Decay failed"
        hits = strike()
        source = {hit["spell"]: hit for hit in hits if hit["target"] == primary and hit["spell"] in (55090, 70890)}
        assert set(source) == {55090, 70890}, hits
        for original, share in ((55090, 979618), (70890, 979619)):
            copies = [hit for hit in hits if hit["spell"] == share]
            assert len(copies) == 1 and copies[0]["target"] == secondary, copies
            assert sum(copies[0][key] for key in ("damage", "absorb", "resist")) == source[original]["damage"] // 2, \
                   (source[original], copies)
        assert not any(hit["target"] == far and hit["spell"] in (979618, 979619) for hit in hits)
        check("Own Death and Decay cleaves 50 percent of both damage portions, excluding the primary and distant target",
              hits)

        client.select(guid)
        client.command(".cheat power off")
        client.command(".modify runicpower 100")
        for spell in (50392, 50391, 48265, 979616, 979617):
            client.command(f".unaura {spell}")
        start = len(client.auras)
        client.cast_unit(47541, primary)
        assert not any(a["spell"] == 979616 for a in client.auras[start:])
        check("Runic Surge requires Unholy Presence", True)
        for rank, seconds, trigger in ((0, 3, 47541), (50391, 4, 47541), (50392, 5, 49143)):
            client.select(guid)
            for spell in (50392, 50391):
                client.command(f".unlearn {spell}")
            if rank:
                client.command(f".learn {rank}")
            client.command(".unaura 979617")
            client.command(".unaura 979616")
            client.command(".modify runicpower 100")
            outside_presence = client.float_field(guid, 1305)
            client.cast_unit(48265, guid)
            client.poll(1)
            baseline = client.float_field(guid, 1305)
            start = len(client.auras)
            client.cast_unit(trigger, primary)
            effects = [a for a in client.auras[start:] if a["spell"] == 979616 and a["target"] == guid]
            assert len(effects) == 1 and duration(effects[0])[0] == seconds * 1000, effects
            accelerated = client.float_field(guid, 1305)
            assert abs(accelerated / baseline - 1.35) < .001, (baseline, accelerated)
            client.command(".modify runicpower 100")
            start = len(client.auras)
            client.cast_unit(47541, primary)
            assert not any(a["spell"] == 979616 for a in client.auras[start:]), "Surge stacked or refreshed inside ICD"
            client.select(guid)
            client.command(".unaura 48265")
            removed = client.float_field(guid, 1305)
            assert abs(removed - outside_presence) < .0001, (removed, outside_presence, rank)
            check("Runic Surge duration and 35 percent recharge rate with talent " + str(rank),
                  dict(seconds=seconds, trigger=trigger, baseline=baseline, accelerated=accelerated,
                       repeat_inside_icd_blocked=True, presence_removal_restores_rate=True,
                       outside_presence_rate=outside_presence, removed_rate=removed))
