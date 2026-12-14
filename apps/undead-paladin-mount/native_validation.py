"""Check mount displays through real server sessions with disposable, private-phase characters."""
import argparse
import os
from pathlib import Path
import re
import struct
import sys
import time
import traceback

APP = Path(__file__).resolve().parent
sys.path.insert(0, str(APP.parents[1] / "apps/world-discoveries"))
from common import query, save
import protocol as native
from native_smoke import Client as BaseClient, unpacked

ROOT = Path(r"G:\Codex_Workspace\DeploymentArtifacts\Undead_Paladin_Mount_20261011")
native.ACCOUNT = "UPMOUNT20261012"


class Client(BaseClient):
    def receive(self):
        opcode, body = super().receive()
        # Player::SendTeleportAckPacket uses MSG_MOVE_TELEPORT_ACK for the server request too.
        if opcode == 0xC7:
            guid, at = unpacked(body)
            sequence = struct.unpack_from("<I", body, at)[0]
            self.send(0xC7, native.packed(guid) + struct.pack("<II", sequence,
                int(time.monotonic() * 1000) & 0xffffffff))
        return opcode, body


def main(action):
    assert not query(f"SELECT id FROM acore_auth.account WHERE username='{native.ACCOUNT}';")
    if action == "shutdown":
        assert not query("SELECT guid FROM acore_characters.characters WHERE online<>0;")
    key = os.urandom(40)
    aid = int(query("INSERT INTO acore_auth.account (username,salt,verifier,session_key,os,expansion) VALUES "
        f"('{native.ACCOUNT}',UNHEX('{os.urandom(32).hex()}'),UNHEX('{os.urandom(32).hex()}'),"
        f"UNHEX('{key.hex()}'),'Win',2);SELECT LAST_INSERT_ID() AS id;")[0]["id"])
    query(f"INSERT INTO acore_auth.account_access (id,gmlevel,RealmID) VALUES ({aid},4,-1);", xml=False)
    report = dict(account=aid, cases=[], mode="Real game packets; rendered model and sound listening unverified",
                  passed=False, cleanup_complete=False)
    client, guid, logged, failure, guids = None, None, False, None, []
    try:
        client = Client(key)
        client.auth()
        cases = [("Upmshutdown", 1, 2, 0)] if action == "shutdown" else [
            ("Upmmale", 5, 2, 0), ("Upmfemale", 5, 2, 1),
            ("Upmblood", 10, 2, 0), ("Upmhuman", 1, 2, 0), ("Upmwarrior", 5, 1, 0)]
        for name, race, role, sex in cases:
            client.send(0x36, name.encode() + b"\0" + bytes([race, role, sex, 0, 0, 0, 0, 0, 0]))
            created = client.wait(0x3A)
            rows = query(f"SELECT guid FROM acore_characters.characters WHERE account={aid} AND name='{name}';")
            assert len(rows) == 1, (name, created.hex())
            guid = int(rows[0]["guid"])
            guids.append(guid)
            client.login(guid)
            logged = True
            client.send(0x13D, struct.pack("<Q", guid))
            for command in (".gm off", ".xp disable", ".modify phase 32768",
                            ".go xyz -9515 -246 60 0", f".character level {name} 80"):
                client.command(command)

            if action == "shutdown":
                client.command(".server shutdown 30")
                report["shutdown_scheduled"] = True

            def field(index):
                start = len(client.packets)
                client.command(f".debug getvalue {index} 1")
                messages = [body.decode("utf-8", errors="replace") for op, body in client.packets[start:]
                            if op == 0x96]
                matches = [re.findall(r"\d+", text) for text in messages if "value" in text.lower()]
                assert matches, ("Field query failed", index, messages)
                return int(matches[-1][-1])

            if action != "shutdown":
                client.command(".gps")
                case = dict(name=name, race=race, role=role, sex=sex, mounts=[])
                forsaken = race == 5 and role == 2
                for spell in (13819, 34769, 23214, 34767):
                    client.command(f".cast {spell}")
                    client.poll(3.5)
                    display = field(69)
                    expected = 999120 if spell in (13819, 34769) else 999121
                    assert display == expected if forsaken else display and display not in (999120, 999121), \
                        (name, spell, display)
                    assert field(59) & 0x08000000, ("Native mounted flag missing", name, spell)
                    client.command(f".unaura {spell}")
                    assert field(69) == 0, ("Dismount left a mount display", name, spell)
                    case["mounts"].append(dict(spell=spell, display=display, native_mount_flag=True, dismount=True))
                if role == 2:
                    client.command(".cast 940304")
                    display = field(69)
                    assert display == (999121 if forsaken else 19085 if race == 10 else 14584)
                    assert not field(59) & 0x08000000
                    client.poll(4)
                    assert field(69) == 0
                    case["divine_steed"] = dict(display=display, combat_mount_flag_absent=True, expired=True)
                report["cases"].append(case)
                save(ROOT / "Reports/Native_Progress.json", report)
                print("PASS:", name, "mount and dismount displays", flush=True)
            client.logout()
            logged = False
            client.send(0x38, struct.pack("<Q", guid))
            client.wait(0x3C)
            guid = None
    except Exception as error:
        failure = repr(error)
        report.update(failure=failure, traceback=traceback.format_exc())
        if client:
            report["diagnostic_casts"] = client.cast_results
            report["diagnostic_chat"] = [body.decode("utf-8", errors="replace")
                for opcode, body in client.packets if opcode == 0x96][-40:]
            report["diagnostic_spell_packets"] = [dict(opcode=opcode, body=body.hex())
                for opcode, body in client.packets if opcode in (0x130, 0x131, 0x132, 0x133, 0x2A4)][-40:]
        print(report["traceback"], flush=True)
    finally:
        errors = []
        if client and logged:
            try:
                client.logout()
                logged = False
            except Exception as error:
                errors.append(repr(error))
        if client and guid and not logged:
            try:
                client.send(0x38, struct.pack("<Q", guid))
                client.wait(0x3C)
            except Exception as error:
                errors.append(repr(error))
        if client:
            client.sock.close()
        for owned in guids:
            for table, column in (("individualxp", "CharacterGUID"), ("character_world_discovery", "guid")):
                query(f"DELETE FROM acore_characters.{table} WHERE {column}={owned};", xml=False)
        for table in ("account_data", "account_tutorial"):
            query(f"DELETE FROM acore_characters.{table} WHERE accountId={aid};", xml=False)
        for table, column in (("account_access", "id"), ("realmcharacters", "acctid"), ("account", "id")):
            query(f"DELETE FROM acore_auth.{table} WHERE {column}={aid};", xml=False)
        report["cleanup_complete"] = not errors and not query(
            f"SELECT guid FROM acore_characters.characters WHERE account={aid};")
        report.update(cleanup_errors=errors, passed=not failure and report["cleanup_complete"])
        save(ROOT / ("Reports/Shutdown.json" if action == "shutdown" else "Reports/Native_Validation.json"), report)
    assert report["passed"], report


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("shutdown", "test"))
    main(parser.parse_args().action)
