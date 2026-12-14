"""Check shared Feral spells on a disposable NPCBot, restoring config and spawn data."""
import re
import time
import traceback

from feral_common import (PRIMAL, ROAR, ROOT, SERVERS, THRASH, delivery, digest, query, save)
import native_check as player

REPORT = player.REPORT
REPORT["mode_name"] = "Feral_bot"


def main():
    assert not query("SELECT guid FROM acore_characters.characters WHERE online<>0;")
    candidates = query("SELECT c.entry,c.name FROM acore_world.creature_template c "
        "JOIN acore_world.creature_template_npcbot_extras e USING(entry) WHERE e.class=11 "
        "AND c.entry NOT IN (SELECT entry FROM acore_characters.characters_npcbot) "
        "AND c.entry NOT IN (SELECT id FROM acore_world.creature) "
        "AND c.entry NOT IN (SELECT entry FROM acore_world.creature_multispawn) ORDER BY c.entry LIMIT 1;")
    assert candidates
    entry, name = int(candidates[0]["entry"]), candidates[0]["name"]
    assert re.fullmatch(r"[A-Za-z]+", name), name
    config = SERVERS["dinklepack"] / "configs/worldserver.conf"
    with delivery.lease("server-publish"), delivery.lease("server-publish.lock"):
        before = config.read_bytes()
        assert before.count(b"NpcBot.SpawnCommand.Enable = 0") == 1
        temporary = before.replace(b"NpcBot.SpawnCommand.Enable = 0", b"NpcBot.SpawnCommand.Enable = 1")
        backup = ROOT / "Before/Bot_Test_worldserver.conf"
        if not backup.exists():
            backup.write_bytes(before)
        assert backup.read_bytes() == before, "Existing test rollback has a different config preimage"
        with player.base.fixture(4, 11, "Feralbot") as (client, guid, spawn):
            bot = None
            try:
                config.write_bytes(temporary)
                client.self_command(guid, ".reload config")
                assert client.field(guid, 54, 45) == 80  # Wait for the full config reload, not just socket output.
                client.self_command(guid, ".gm on")
                # Unowned NPCBots initialize in phase 1; isolate the bot after hiring it.
                client.self_command(guid, ".modify phase 1")
                client.command(f".npcbot spawn {entry}")
                deadline = time.monotonic() + 10
                while entry not in client.units and time.monotonic() < deadline:
                    client.poll(.2)
                assert entry in client.units, entry
                bot = client.units[entry]
                client.select(bot)
                client.command(".npcbot add")
                assert query(f"SELECT entry FROM acore_characters.characters_npcbot "
                    f"WHERE entry={entry} AND owner={guid};")
                client.self_command(guid, ".gm off")
                client.self_command(guid, ".modify phase 16384")
                client.select(bot)
                client.command(".npcbot set spec 29")
                client.poll(2)
                client.command(".npcbot command standstill")
                client.command(f".npcbot order cast {name} Bear_Form self")
                client.poll(2)
                assert client.field(bot, 122) >> 24 in (5, 8)
                start = len(client.cast_results)
                client.command(f".npcbot order cast {name} Stampeding_Roar self")
                client.poll(1)
                casts = [r for r in client.cast_results[start:] if r["spell"] == ROAR]
                assert casts and bot in casts[-1]["hits"] and guid in casts[-1]["hits"], casts
                player.check("A Feral NPCBot casts Stampeding Roar through its learned spell map and buffs its owner", casts)
                client.select(bot)
                client.command(".npcbot command stopfully")
                client.command(".unaura 9634")
                client.command(".cast self 9634 triggered")
                client.poll(.8)
                assert client.field(bot, 122) >> 24 == 8
                client.command(".aura 62627")
                start = len(client.packets)
                client.command(".list auras")
                assert any(op == 0x96 and str(PRIMAL[-1]).encode() in body
                    for op, body in client.packets[start:])  # Passive talents are absent from visible aura packets.
                dummy = spawn(31146, -9513, -246)
                client.select(bot)
                start = len(client.damage)
                client.command(".cast self 48562 triggered")
                client.poll(1)
                hits = [r for r in client.damage[start:] if r["spell"] == 48562 and r["target"] == dummy]
                assert hits and hits[-1]["damage"] > 0, hits
                expected = max(1, int(hits[-1]["damage"] * .35) // 4)
                client.poll(3.2)
                ticks = [r for r in client.ticks if r["spell"] == THRASH and r["target"] == dummy]
                assert ticks and ticks[-1]["caster"] == bot and ticks[-1]["damage"] == expected, (hits, ticks)
                player.check("NPCBot Swipe triggers the hidden bleed without applying outgoing bot damage modifiers twice",
                    dict(hit=hits[-1], tick=ticks[-1], expected_tick=expected))
            finally:
                try:
                    if bot:
                        client.select(bot)
                        client.command(".npcbot delete")
                        client.poll(.8)
                    elif query(f"SELECT entry FROM acore_characters.characters_npcbot WHERE entry={entry};"):
                        client.command(f".npcbot delete id {entry}")
                finally:
                    current = config.read_bytes()
                    if current == temporary:
                        config.write_bytes(before)
                    elif current != before:
                        assert current.count(b"NpcBot.SpawnCommand.Enable = 1") == 1
                        config.write_bytes(current.replace(b"NpcBot.SpawnCommand.Enable = 1",
                            b"NpcBot.SpawnCommand.Enable = 0"))
                    client.self_command(guid, ".reload config")
                    client.field(guid, 54, 45)
                assert digest(config) == digest(backup)
                assert not query(f"SELECT entry FROM acore_characters.characters_npcbot WHERE entry={entry};")
                assert not query(f"SELECT guid FROM acore_world.creature WHERE id={entry};")
                REPORT["bot_cleanup"] = dict(entry=entry, spawn_removed=True, owner_removed=True,
                    config_restored=True)


if __name__ == "__main__":
    try:
        main()
        REPORT["passed"] = True
    except Exception:
        REPORT["failure"] = traceback.format_exc()
        raise
    finally:
        save(ROOT / "Reports/Native_Feral_bot.json", REPORT)
