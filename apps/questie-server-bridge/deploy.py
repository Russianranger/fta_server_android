"""Build, publish and verify this bridge without replacing unrelated client/server data."""
from datetime import datetime, timezone
from difflib import SequenceMatcher
from pathlib import Path
import argparse
import json
import subprocess
import sys
import package

REPO, ROOT, DELIVERY = package.REPO, package.ROOT, package.DELIVERY
BASE = "0a1acbd5e3f5"
BUILD = Path(r"C:\AzerothCore\Burning_Legacy_Bins")
sys.path.insert(0, str(REPO / "apps/hunter-cobra-range"))
import cobra as common

CORE = [Path(p) for p in (
    "src/server/game/DataStores/DBCStores.cpp", "src/server/game/DataStores/DBCStores.h",
    "src/server/game/Loot/LootMgr.cpp", "src/server/game/Loot/LootMgr.h",
    "src/server/shared/DataStores/DBCStructure.h", "src/server/shared/DataStores/DBCfmt.h",
)]


def head():
    return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=REPO, text=True).strip()


def owned():
    paths = list(CORE)
    for folder in (REPO / "apps/questie-server-bridge", REPO / "modules/mod-questie-bridge"):
        paths.extend(p.relative_to(REPO) for p in folder.rglob("*")
                     if p.is_file() and "__pycache__" not in p.parts)
    return sorted(set(paths))


def native_inputs():
    paths = set()
    for name in ("src", "deps", "conf", "modules"):
        paths.update(p for p in (REPO / name).rglob("*") if p.is_file()
                     and (p.suffix in {".c", ".cpp", ".h", ".hpp", ".inl", ".inc", ".in", ".cmake"}
                          or p.name == "CMakeLists.txt"))
    paths.update(REPO.glob("*.cmake"))
    paths.add(REPO / "CMakeLists.txt")
    return {str(p): common.digest(p) for p in sorted(paths)}


def build():
    with common.lease("Burning_Legacy_Bins-build"):
        before = native_inputs()
        source_head = head()
        common.save(ROOT / "Build_Inputs.json", before)
        for name, args in (
            ("Release_Configure", ["cmake", "-S", str(REPO), "-B", str(BUILD)]),
            ("Release_Build", ["cmake", "--build", str(BUILD), "--config", "Release", "--target",
                               "worldserver", "--parallel", "2", "--", "/p:BuildInParallel=false",
                               "/p:CL_MPCount=2", "/nr:false"]),
        ):
            with (ROOT / f"{name}.log").open("w", encoding="utf-8") as log:
                result = subprocess.run(args, stdout=log, stderr=subprocess.STDOUT)
            assert result.returncode == 0, f"{name}: inspect the saved log"
        assert before == native_inputs(), "Source drift during shared build; rebuild before deployment"
        assert source_head == head(), "Source HEAD changed during build"
        products = {}
        for suffix in ("exe", "pdb"):
            source = BUILD / "bin/Release" / f"worldserver.{suffix}"
            products[suffix] = {"path": str(source), "sha256": common.digest(source)}
        common.save(ROOT / "Build_Receipt.json", dict(passed=True, source_unchanged=True,
            source_head=source_head, products=products, utc=datetime.now(timezone.utc).isoformat()))
    print("Worldserver built; full native input hashes unchanged during build", flush=True)


def stage_sources():
    plan = []
    for label, root in common.SERVERS.items():
        for relative in owned():
            destination = root / "Source/AzerothCore" / relative
            current = destination.read_bytes() if destination.exists() else None
            source = REPO / relative
            result = source.read_bytes()
            if relative in CORE and current is not None:
                base = subprocess.check_output(["git", "show", BASE + ":" + relative.as_posix()], cwd=REPO)
                old = base.decode("utf-8-sig").replace("\r\n", "\n").splitlines(True)
                final = source.read_text(encoding="utf-8-sig").splitlines(True)
                text = current.decode("utf-8-sig").replace("\r\n", "\n")
                for group in SequenceMatcher(a=old, b=final, autojunk=False).get_grouped_opcodes(3):
                    before = "".join(old[group[0][1]:group[-1][2]])
                    after = "".join(final[group[0][3]:group[-1][4]])
                    if text.count(before) == 1:
                        text = text.replace(before, after, 1)
                    else:
                        assert text.count(after) == 1, (label, str(relative), "Unreviewed source drift")
                result = text.replace("\n", "\r\n" if b"\r\n" in current else "\n").encode("utf-8")
                if current.startswith(b"\xef\xbb\xbf"):
                    result = b"\xef\xbb\xbf" + result
            candidate = DELIVERY / "Source_Candidates" / label / relative
            candidate.parent.mkdir(parents=True, exist_ok=True)
            candidate.write_bytes(result)
            plan.append(dict(source=str(candidate), destination=str(destination),
                before=package.sha(current) if current is not None else None, sha256=package.sha(result)))
    common.save(ROOT / "Source_Plan.json", plan)
    print(f"Staged {len(plan)} source mirror updates", flush=True)


def install_plan(plan):
    files = []
    for row in plan:
        source, destination = Path(row["source"]), Path(row["destination"])
        assert common.digest(source) == row["sha256"], source
        current = common.digest(destination) if destination.exists() else None
        assert current in (row["before"], row["sha256"]), (str(destination), "Changed since review")
    for row in plan:
        files.append(common.copy(row["source"], row["destination"]))
    return files


def clients_sources():
    checks = common.load(ROOT / "Verification/Results.json")
    assert all(checks.get(key) for key in ("native", "client", "maps", "adapter"))
    with common.lease("client-addon-write"), common.lease("server-publish"):
        clients = install_plan(common.load(ROOT / "Client_Plan.json"))
        sources = install_plan(common.load(ROOT / "Source_Plan.json"))
        share = ROOT / "Share"
        for row in common.load(ROOT / "Client_Plan.json"):
            if row["label"] == "chromie":
                relative = Path(row["destination"]).relative_to(package.CLIENTS["chromie"])
                common.copy(row["source"], share / "Client" / relative)
        for relative in owned():
            common.copy(REPO / relative, share / "Source/AzerothCore" / relative)
        common.copy(REPO / "modules/mod-questie-bridge/README.md", share / "README.md")
        common.save(ROOT / "Published_Clients_Sources.json", dict(files=clients + sources, source_head=head()))
    print("Client changes and source mirrors published to all three G: clients and F:/G: servers", flush=True)


def ready():
    receipt = common.load(ROOT / "Build_Receipt.json")
    assert receipt["passed"] and receipt["source_unchanged"] and receipt["source_head"] == head()
    assert common.load(ROOT / "Build_Inputs.json") == native_inputs()
    for product in receipt["products"].values():
        assert common.digest(product["path"]) == product["sha256"]
    return receipt


def servers():
    receipt = ready()
    with common.lease("server-publish"):
        common.publisher.closed(("worldserver",))
        with common.connect() as conn, conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) AS n FROM acore_characters.characters WHERE online<>0")
            assert cur.fetchone()["n"] == 0, "Players must log out before replacing the running server"
        files = []
        for root in common.SERVERS.values():
            for suffix, product in receipt["products"].items():
                files.append(common.copy(product["path"], root / f"worldserver.{suffix}"))
        common.copy(receipt["products"]["exe"]["path"], ROOT / "Share/Server/worldserver.exe")
        common.save(ROOT / "Published_Servers.json", dict(files=files, source_head=head(), gameplay_verified=False))
    print("Matching worldserver binaries/symbols published to all F:/G: server folders", flush=True)


def verify():
    rows = common.load(ROOT / "Published_Clients_Sources.json")["files"]
    server = ROOT / "Published_Servers.json"
    if server.exists():
        rows += common.load(server)["files"]
    assert all(common.digest(row["path"]) == row["sha256"] for row in rows)
    print(f"Verified {len(rows)} published hashes", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("build", "stage-sources", "clients-sources", "servers", "verify"))
    mode = parser.parse_args().mode
    {"build": build, "stage-sources": stage_sources, "clients-sources": clients_sources,
     "servers": servers, "verify": verify}[mode]()
