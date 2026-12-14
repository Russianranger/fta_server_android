"""Read back the complete release after any concurrent additive deployments."""
from datetime import datetime, timezone
from pathlib import Path
import json

from prepare_delivery import CLIENTS, SERVERS, REPO, ROOT, Effective, lease, save
from native_io import DBC, sha
from deploy_clients import digest
from deploy_server import owned_sources
from verify_database import connect, snapshot, SELECTORS


def main():
    rows = json.loads((ROOT/"DBCs/Owned_Rows.json").read_text())
    assets = json.loads((ROOT/"Delivery/Asset_Manifest.json").read_text())
    clients = json.loads((ROOT/"Delivery/Client_Deployment.json").read_text())
    servers = json.loads((ROOT/"Delivery/Server_Data.json").read_text())
    build = json.loads((ROOT/"Delivery/Build/Receipt.json").read_text())
    startup = json.loads((ROOT/"Delivery/Startup.json").read_text())
    assert build["passed"] and startup["ready"] and startup["port_listening"]
    report = dict(clients={}, servers={}, row_counts={name:len(values) for name,values in rows.items()})
    with lease("client-archive-write"), lease("server-dbc-write"):
        for label, client in CLIENTS.items():
            with Effective(client) as effective:
                for name, values in rows.items():
                    raw, source = effective.read("DBFilesClient\\"+name+".dbc")
                    table = DBC(name, raw)
                    assert Path(source).name.lower() == "patch-i.mpq"
                    assert all(table.rows[row["ID"]] == row for row in values), (label, name)
                for row in assets:
                    raw, source = effective.read(row["member"])
                    assert sha(raw) == row["sha256"], (label, row["member"])
                    assert Path(source).name.lower() == "patch-zb.mpq"
                raw, source = effective.read(r"DBFilesClient\CreatureDisplayInfo.dbc")
                protected = next(r for r in clients["protected_creature_display_info"] if r["label"] == label)
                assert sha(raw) == protected["sha256"] and source == protected["source"]
            for row in [r for r in clients["addons"] if r["label"] == label]:
                assert digest(row["target"]) == row["sha256"]
                assert Path(row["toc_target"]).read_text(encoding="utf-8-sig").splitlines().count(
                    "custom_dk_tier6.lua") == 1
            report["clients"][label] = dict(path=str(client), owned_dbc_rows_exact=True,
                private_assets_exact=len(assets), addon_registration_exact=True, creature_display_info_preserved=True)
            print("Verified final client "+label, flush=True)
        for label, server in SERVERS.items():
            for name, values in rows.items():
                table = DBC(name, (server/"Data/dbc"/(name+".dbc")).read_bytes())
                assert all(table.rows[row["ID"]] == row for row in values), (label, name)
            for suffix, product in build["products"].items():
                assert digest(server/("worldserver."+suffix)) == product["sha256"]
            for relative in owned_sources():
                assert digest(server/"Source/AzerothCore"/relative) == digest(REPO/relative), (label, relative)
            loader = server/"Source/AzerothCore/src/server/scripts/Custom/custom_script_loader.cpp"
            code = loader.read_text(encoding="utf-8-sig")
            assert code.count("void AddSC_dk_tier6_sets();") == 1
            assert code.count("    AddSC_dk_tier6_sets();") == 1
            report["servers"][label] = dict(path=str(server), owned_dbc_rows_exact=True,
                binary_sha256=build["products"]["exe"]["sha256"], owned_source_mirror_exact=True)
        for path, expected in servers["protected_creature_display_info"].items():
            assert digest(path) == expected
    SELECTORS["npc_vendor"] = "item BETWEEN 931400 AND 931423 OR entry IN (23381,25976,37527,931490)"
    with connect() as connection, connection.cursor() as cursor:
        current = snapshot(cursor, True)
    assert current == json.loads((ROOT/"Delivery/Database_After.json").read_text())
    from start_server import process, listening
    running = process(startup["pid"])
    assert running and Path(running["ExecutablePath"]) == SERVERS["dinklepack"]/"worldserver.exe"
    assert listening(startup["world_port"])
    report.update(passed=True, database_exact=True, startup_verified=True, running_process=running,
        client_visual_tested=False, player_npcbot_combat_tested=False, utc=datetime.now(timezone.utc).isoformat())
    save("Delivery/Final_Readback.json", report)
    print(json.dumps(report), flush=True)


if __name__ == "__main__":
    main()
