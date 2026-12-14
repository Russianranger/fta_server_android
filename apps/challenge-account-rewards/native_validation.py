"""Verify real reward delivery with disposable build-12340 accounts and character sessions."""
from contextlib import contextmanager
import importlib.util
import json
import os
from pathlib import Path
import re
import struct
import sys
import time
from maintenance import REPO, ROOT, SERVER, bank_snapshot, query, save

sys.path.insert(0, str(REPO / "apps/world-discoveries"))
spec = importlib.util.spec_from_file_location("challenge_vehicle_protocol",
    REPO / "apps/lightforged-warframe/native_validation.py")
vehicle = importlib.util.module_from_spec(spec)
spec.loader.exec_module(vehicle)
native = vehicle.native
REPORT = dict(passed=False, checks=[], accounts=[], characters=[], cleanup_complete=False,
              mode="Real build-12340 server sessions; no rendered client")
CONFIG = SERVER / "configs/worldserver.conf"
KEY = b"LevelingChallenges.AccountWideRewards"


def record():
    save("Verification/native-session-progress.json", REPORT)


def check(name, evidence):
    REPORT["checks"].append(dict(name=name, evidence=evidence))
    record()
    print("PASS:", name, flush=True)


class Client(vehicle.Client):
    sessions = []

    def __init__(self, key):
        super().__init__(key)
        self.logged = None
        self.account = native.ACCOUNT
        self.disconnected = False
        self.last_ping = time.monotonic()
        self.ping_counter = 0
        self.sessions.append(self)

    def send(self, opcode, data=b""):
        now = time.monotonic()
        for session in self.sessions:
            if not session.disconnected and session.sock.fileno() >= 0 and now - session.last_ping >= 25:
                session.ping_counter += 1
                native.Client.send(session, 0x1DC, struct.pack("<II", session.ping_counter, 10))
                session.last_ping = now
        return super().send(opcode, data)

    def reconnect(self):
        account = self.account
        self.sock.close()
        super().__init__(self.key)
        self.last_ping = time.monotonic()
        native.ACCOUNT = account
        self.auth()
        self.disconnected = False

    def login(self, guid):
        # Use a fresh authenticated socket after logout, and normal keepalives while in the world.
        if self.disconnected:
            self.reconnect()
        super().login(guid)
        self.logged = guid

    def logout(self):
        super().logout()
        self.logged = None
        self.sock.close()
        self.disconnected = True

    def wait(self, opcode, timeout=15):
        return super().wait(opcode, 60 if opcode == 0x1EE else timeout)


@contextmanager
def account(username, names, admin=False):
    assert re.fullmatch(r"CHREWARD_[A-Z0-9]+", username)
    assert not query(f"SELECT id FROM acore_auth.account WHERE username='{username}'")
    key = os.urandom(40)
    aid = int(query("INSERT INTO acore_auth.account (username,salt,verifier,session_key,os,expansion) VALUES "
        f"('{username}',UNHEX('{os.urandom(32).hex()}'),UNHEX('{os.urandom(32).hex()}'),"
        f"UNHEX('{key.hex()}'),'Win',2);SELECT LAST_INSERT_ID();")[0][0])
    REPORT["accounts"].append(aid)
    record()
    client, guids, errors = None, {}, []
    try:
        if admin:
            query(f"INSERT INTO acore_auth.account_access (id,gmlevel,RealmID) VALUES ({aid},4,-1)")
        native.ACCOUNT = username
        client = Client(key)
        client.auth()
        for name in names:
            assert re.fullmatch(r"[A-Z][a-z]{3,11}", name)
            assert not query(f"SELECT guid FROM characters WHERE name='{name}'")
            client.send(0x36, name.encode() + b"\0" + bytes([1, 1, 0, 0, 0, 0, 0, 0, 0]))
            response = client.wait(0x3A)
            found = query(f"SELECT guid FROM characters WHERE account={aid} AND name='{name}'")
            assert len(found) == 1, (name, response.hex())
            guids[name] = int(found[0][0])
            REPORT["characters"].append(guids[name])
            record()
        yield client, aid, guids
    finally:
        if client and client.logged:
            try:
                client.logout()
            except Exception as error:
                errors.append(repr(error))
        if client and not client.logged:
            client.reconnect()
            for guid in guids.values():
                try:
                    client.send(0x38, struct.pack("<Q", guid))
                    response = client.wait(0x3C)
                    client.poll(.2)
                    assert not query(f"SELECT guid FROM characters WHERE guid={guid}"), response.hex()
                except Exception as error:
                    errors.append(repr(error))
        if client:
            client.sock.close()
        if not query(f"SELECT guid FROM characters WHERE account={aid}"):
            for guid in guids.values():
                for table, column in (("individualxp", "CharacterGUID"),
                                      ("character_world_discovery", "guid"),
                                      ("character_leveling_challenges", "guid")):
                    query(f"DELETE FROM `{table}` WHERE `{column}`={guid}")
            for table, column in (("custom_unlocked_appearances", "account_id"),
                                  ("account_leveling_challenge_rewards", "account"),
                                  ("account_data", "accountId"), ("account_tutorial", "accountId")):
                query(f"DELETE FROM `{table}` WHERE `{column}`={aid}")
            for table, column in (("account_access", "id"), ("realmcharacters", "acctid"), ("account", "id")):
                query(f"DELETE FROM acore_auth.`{table}` WHERE `{column}`={aid}")
        else:
            errors.append("Fixture characters remain; keep account for safe native cleanup")
        REPORT.setdefault("cleanup", []).append(dict(account=aid, errors=errors))
        record()
        assert not errors, errors


def seed_run(guid, selected, eligible, failed=0):
    # Test fixtures start one normal XP point short of completing the Azeroth campaign.
    # No completion, achievement, title or bonus is pre-granted.
    state = [1, eligible, 1, 0, 0, 0, 0, 0, 0,
             selected, eligible, failed, 0, 0, 0, 0, 1, 0] + [0] * 18 + [0, 0]
    data = " ".join(map(str, state))
    query(f"UPDATE characters SET level=59,xp=209799,at_login=0 WHERE guid={guid};"
          f"INSERT INTO character_leveling_challenges (guid,data) VALUES ({guid},'{data}');")


def live_auras(admin, guid):
    admin.select(guid)
    start = len(admin.packets)
    admin.command(".list auras")
    messages = [body.decode("utf-8", errors="replace") for opcode, body in admin.packets[start:] if opcode == 0x96]
    assert any("Target unit has" in message for message in messages), messages
    values = {}
    for message in messages:
        for spell, effect, amount in re.findall(r"id: (94305[0-4]) eff: ([012]) amount: (-?\d+)", message):
            values.setdefault(spell, ["0", "0", "0"])[int(effect)] = amount
    return [[spell, *amounts] for spell, amounts in sorted(values.items())]


def snapshot(guid, auras=None):
    return dict(
        character=query(f"SELECT level,money,knownTitles FROM characters WHERE guid={guid}"),
        achievements=query(f"SELECT achievement FROM character_achievement WHERE guid={guid} "
                           "AND achievement BETWEEN 60010 AND 60061 ORDER BY achievement"),
        auras=auras,
        ledger=query(f"SELECT data FROM character_leveling_challenges WHERE guid={guid}"))


def change_scope(admin, enabled, original):
    online = query("SELECT DISTINCT account FROM characters WHERE online<>0")
    assert {int(row[0]) for row in online} <= set(REPORT["accounts"]), "Other players logged in; do not toggle scope"
    current = CONFIG.read_bytes()
    pattern = rb"(?m)^(LevelingChallenges\.AccountWideRewards\s*=\s*)[01]([ \t]*\r?$)"
    desired, count = re.subn(pattern, lambda m: m[1] + str(int(enabled)).encode() + m[2], original)
    assert count == 1
    assert re.sub(pattern, b"<scope>", current) == re.sub(pattern, b"<scope>", original), "Unrelated config changed"
    CONFIG.write_bytes(desired)
    admin.command(".reload config")
    admin.poll(1.5)
    text = (SERVER / "Logs/Server.log").read_text(errors="replace")
    marker = "Leveling Challenges: account-wide rewards " + ("enabled" if enabled else "disabled")
    scope_lines = [line for line in text.splitlines() if "Leveling Challenges: account-wide rewards " in line]
    assert scope_lines and marker in scope_lines[-1]


def main():
    assert query("SELECT COUNT(*) FROM characters WHERE online<>0") == [["0"]]
    before_bank = bank_snapshot()
    original = CONFIG.read_bytes()
    assert re.search(rb"(?m)^LevelingChallenges\.AccountWideRewards\s*=\s*0\s*$", original)
    admin = None
    try:
        with account("CHREWARD_ADMIN20261014", ["Chradmintest"], True) as (admin, _, admins):
            admin.login(admins["Chradmintest"])
            try:
                with account("CHREWARD_MAIN20261014", ["Chrfirst", "Chrsecond", "Chralt"]) as (player, aid, chars), \
                     account("CHREWARD_OTHER20261014", ["Chrother"]) as (other, _, others):
                    # Two eligible challenges and one failed challenge: the failure must not grant rewards.
                    seed_run(chars["Chrfirst"], 67, 65, 2)
                    seed_run(chars["Chrsecond"], 6, 6)
                    query(f"UPDATE characters SET level=40,at_login=0 WHERE guid IN "
                          f"({chars['Chralt']},{others['Chrother']})")

                    def complete(name, expected):
                        guid = chars[name]
                        player.login(guid)
                        for command in (f".quest add 7 {name}", f".quest complete 7 {name}", f".quest reward 7 {name}"):
                            admin.command(command)
                            player.poll(.2)
                        player.poll(1.5)
                        auras = live_auras(admin, guid)
                        player.logout()
                        result = snapshot(guid, auras)
                        assert int(result["character"][0][0]) == 60, result
                        assert {int(r[0]) for r in result["achievements"]} == expected, result
                        assert any(int(n) for n in result["character"][0][2].split()), result
                        assert result["auras"], result
                        check(name + " normal XP completion grants achievements, titles and auras", result)

                    complete("Chrfirst", {60010, 60034, 60042})
                    row = query(f"SELECT completed_azeroth,stack_azeroth,mastery,full_stack "
                                f"FROM account_leveling_challenge_rewards WHERE account={aid}")
                    assert row == [["65", "1", "0", "0"]], row
                    check("Failed challenge excluded from saved account earnings", row)

                    player.login(chars["Chralt"])
                    auras = live_auras(admin, chars["Chralt"])
                    player.logout()
                    off = snapshot(chars["Chralt"], auras)
                    assert not off["achievements"] and not off["auras"], off
                    check("Sharing disabled: alt receives no source rewards", off)

                    change_scope(admin, True, original)
                    complete("Chrsecond", {60010, 60014, 60018, 60034, 60042})
                    row = query(f"SELECT completed_azeroth,stack_azeroth,mastery,full_stack "
                                f"FROM account_leveling_challenge_rewards WHERE account={aid}")
                    assert row == [["71", "1", "0", "0"]], row
                    check("Two separate two-challenge clears cannot create fourfold or mastery rewards", row)

                    player.login(chars["Chralt"])
                    auras = live_auras(admin, chars["Chralt"])
                    player.logout()
                    on = snapshot(chars["Chralt"], auras)
                    assert {int(r[0]) for r in on["achievements"]} == {60010, 60014, 60018, 60034, 60042}, on
                    assert on["ledger"][0][0] == off["ledger"][0][0], (off, on)
                    assert ["943053", "0", "2", "0"] in on["auras"], on
                    assert any(int(n) for n in on["character"][0][2].split()), on
                    check("Sharing enabled: real alt receives titles, achievements and the 2% gold aura", on)

                    other.login(others["Chrother"])
                    auras = live_auras(admin, others["Chrother"])
                    other.logout()
                    unrelated = snapshot(others["Chrother"], auras)
                    assert not unrelated["achievements"] and not unrelated["auras"], unrelated
                    check("Another account receives no rewards", unrelated)

                    payouts = []
                    for session, name, guid in ((other, "Chrother", others["Chrother"]),
                                                (player, "Chralt", chars["Chralt"])):
                        balance = int(query(f"SELECT money FROM characters WHERE guid={guid}")[0][0])
                        session.login(guid)
                        for command in (f".quest add 523 {name}", f".quest complete 523 {name}",
                                        f".quest reward 523 {name}"):
                            admin.command(command)
                            session.poll(.2)
                        session.logout()
                        assert query(f"SELECT quest FROM character_queststatus_rewarded WHERE guid={guid} "
                                     "AND quest=523") == [["523"]]
                        payouts.append(int(query(f"SELECT money FROM characters WHERE guid={guid}")[0][0]) - balance)
                    assert payouts[0] > 0 and payouts[1] == payouts[0] * 102 // 100, payouts
                    check("Real quest payment includes exactly the shared 2% gold bonus", payouts)
                    on = snapshot(chars["Chralt"], on["auras"])

                    change_scope(admin, False, original)
                    player.login(chars["Chralt"])
                    auras = live_auras(admin, chars["Chralt"])
                    player.logout()
                    off_again = snapshot(chars["Chralt"], auras)
                    assert not off_again["auras"], off_again
                    assert off_again["ledger"] == on["ledger"]
                    assert off_again["achievements"] == on["achievements"]
                    check("Disabling sharing removes alt bonuses and preserves the personal run and learned titles", off_again)
                    player.login(chars["Chrfirst"])
                    auras = live_auras(admin, chars["Chrfirst"])
                    player.logout()
                    personal = snapshot(chars["Chrfirst"], auras)
                    assert personal["auras"], personal
                    check("Personal rewards remain active when account sharing is disabled", personal)
                    REPORT["passed"] = True
            finally:
                if CONFIG.read_bytes() != original:
                    change_scope(admin, False, original)
                assert CONFIG.read_bytes() == original
    finally:
        # Do not mask any unrelated concurrent config change during recovery.
        REPORT["config_restored"] = CONFIG.read_bytes() == original
        REPORT["bank_unchanged"] = bank_snapshot() == before_bank
        REPORT["cleanup_complete"] = all(not row["errors"] for row in REPORT.get("cleanup", []))
        REPORT["passed"] &= REPORT["config_restored"] and REPORT["bank_unchanged"] and REPORT["cleanup_complete"]
        save("Verification/native-sessions.json", REPORT)
    assert REPORT["passed"]
    print("Real reward sessions passed; temporary accounts removed, config restored and bank unchanged.", flush=True)


def cleanup_existing():
    previous = json.loads((ROOT / "Verification/native-sessions.json").read_text())
    accounts = set(previous["accounts"])
    characters = set(previous["characters"])
    for aid in accounts:
        rows = query(f"SELECT username,HEX(session_key) FROM acore_auth.account WHERE id={aid}")
        if not rows:
            continue
        username, key = rows[0]
        assert username in {"CHREWARD_ADMIN20261014", "CHREWARD_MAIN20261014", "CHREWARD_OTHER20261014"}
        guids = query(f"SELECT guid,online FROM characters WHERE account={aid}")
        assert {int(row[0]) for row in guids} <= characters and all(row[1] == "0" for row in guids)
        native.ACCOUNT = username
        client = Client(bytes.fromhex(key))
        try:
            client.auth()
            for raw, _ in guids:
                client.send(0x38, struct.pack("<Q", int(raw)))
                client.wait(0x3C)
                client.poll(.3)
            assert not query(f"SELECT guid FROM characters WHERE account={aid}")
        finally:
            client.sock.close()
        for raw, _ in guids:
            for table, column in (("individualxp", "CharacterGUID"), ("character_world_discovery", "guid"),
                                  ("character_leveling_challenges", "guid")):
                query(f"DELETE FROM `{table}` WHERE `{column}`={int(raw)}")
        for table, column in (("custom_unlocked_appearances", "account_id"),
                              ("account_leveling_challenge_rewards", "account"),
                              ("account_data", "accountId"), ("account_tutorial", "accountId")):
            query(f"DELETE FROM `{table}` WHERE `{column}`={aid}")
        for table, column in (("account_access", "id"), ("realmcharacters", "acctid"), ("account", "id")):
            query(f"DELETE FROM acore_auth.`{table}` WHERE `{column}`={aid}")
    save("Verification/fixture-recovery.json", dict(passed=True, accounts=sorted(accounts),
         characters=sorted(characters), method="fresh native sessions; exact recorded fixture IDs only"))
    print("Recovered timed-out fixture sessions and removed their exact recorded temporary data.", flush=True)


if __name__ == "__main__":
    cleanup_existing() if "--cleanup" in sys.argv else main()
