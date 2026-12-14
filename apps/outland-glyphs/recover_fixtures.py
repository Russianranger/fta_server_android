"""Remove only the two identified disposable characters interrupted by the initial native-test crash."""
import struct

from catalog import ROOT
from native_check import base
from glyph_common import query, save


def main():
    cleaned = []
    for aid, guid, username, name in ((336, 51, 'CLASSFIX820261012', 'Outlandfrost'),
                                      (337, 52, 'CLASSFIX120261012', 'Outlandshop')):
        rows = query(f"SELECT username,HEX(session_key) AS material FROM acore_auth.account WHERE id={aid}")
        assert len(rows) == 1 and rows[0]['username'] == username
        chars = query(f'SELECT guid,name,online FROM acore_characters.characters WHERE account={aid}')
        assert chars == [dict(guid=str(guid), name=name, online='0')], chars
        base.native.ACCOUNT = username
        client = base.ClassClient(bytes.fromhex(rows[0]['material']))
        try:
            client.auth()
            client.send(0x37)
            client.wait(0x3B)
            client.send(0x38, struct.pack('<Q', guid))
            client.wait(0x3C)
            client.poll(.8)
        finally:
            client.sock.close()
        assert not query(f'SELECT guid FROM acore_characters.characters WHERE account={aid}')
        for table, column in (('individualxp', 'CharacterGUID'), ('character_world_discovery', 'guid')):
            query(f'DELETE FROM acore_characters.{table} WHERE {column}={guid}', xml=False)
        for table in ('account_data', 'account_tutorial'):
            query(f'DELETE FROM acore_characters.{table} WHERE accountId={aid}', xml=False)
        for table, column in (('rbac_account_permissions', 'accountId'), ('account_access', 'id'),
                              ('realmcharacters', 'acctid'), ('account', 'id')):
            query(f'DELETE FROM acore_auth.{table} WHERE {column}={aid}', xml=False)
        cleaned.append(dict(account=aid, character=guid, native_character_deleted=True, account_removed=True))
    save(ROOT / 'Reports/Recovered_Fixtures.json', dict(passed=True, cleaned=cleaned))
    print('PASS: both interrupted disposable fixtures removed through native character deletion', flush=True)


if __name__ == '__main__':
    main()
