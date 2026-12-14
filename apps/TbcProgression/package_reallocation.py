#!/usr/bin/env python3
"""Package and test the replacement migration, including disjoint manual chunks."""

import argparse
import importlib.util
import json
import pathlib
import time

import mysql_validate
import reallocate as model
import sql_package


def render(rows, hashes, columns, reverse=False, label="all chunks"):
    if not rows:
        return (f"-- TBC reallocation: {label}. Reviewed; no additional changes required.\n"
                "-- This reviewed chunk contains no UPDATE statements.\n")
    sql = sql_package.render(rows, hashes, columns, reverse)
    sql = sql[sql.index("DROP TEMPORARY TABLE"):]
    action = "ROLLBACK" if reverse else "APPLY"
    header = [f"-- TBC reallocation v3: {action}, {label}; {len(rows)} explicit item IDs.",
              "-- Replacement allocation against the already-installed previous TBC package.",
              "-- Only existing raw stat slots change. Full-row before/after hashes guard every item.",
              "-- Damage, item effects, sockets, armor, quality, item level and Stamina are preserved.",
              "-- Fixed socket allowances at every TBC stage; no gem-grade or meta-effect scaling.",
              "-- Any changed/missing baseline aborts this batch, even with continue-on-error clients.",
              "-- Execute the whole file in one connection against the world database.",
              "-- Idempotent; back up item_template first. Restart worldserver after import.",
              "-- Supersedes rev_1789938000_tbc_equipment_progression_zz_custom.sql; do not rerun it."]
    return "\n".join(header) + "\n" + sql


def generate(root, destination, revision):
    read = lambda name: model.read(root, name)
    before, after = read("before_items.json"), read("after_items.json")
    hashes, columns = read("mysql_fingerprints.json"), read("mysql_columns.json")
    manifest = read("reallocation_manifest.json")
    destination.mkdir(parents=True, exist_ok=True)
    manual = destination / "manual_rollback"
    manual.mkdir(exist_ok=True)
    stem = f"{revision}_tbc_all_chunks_reallocation_zz_custom"
    apply = destination / f"rev_{stem}.sql"
    rollback = manual / f"rollback_{stem}.sql.disabled"
    verify = manual / f"verify_{stem}.sql.disabled"
    apply.write_text(render(after, hashes, columns), encoding="utf-8", newline="\n")
    rollback.write_text(render(before, hashes, columns, True), encoding="utf-8", newline="\n")
    verify.write_text(sql_package.verification(hashes, columns), encoding="utf-8", newline="\n")
    chunk_root = manual / f"chunks_{revision}"
    chunk_root.mkdir(exist_ok=True)
    chunk_paths = []
    for key in model.CHUNKS:
        ids = {r["entry"] for r in manifest if r["chunk"] == key and r["changes"]}
        subset = [r for r in after if r["entry"] in ids]
        subset_before = [r for r in before if r["entry"] in ids]
        selected_hashes = {k: v for k, v in hashes.items() if int(k) in ids}
        path = chunk_root / f"apply_{key}_zz_custom.sql.disabled"
        path.write_text(render(subset, selected_hashes, columns, label=key), encoding="utf-8", newline="\n")
        reverse_path = chunk_root / f"rollback_{key}_zz_custom.sql.disabled"
        reverse_path.write_text(render(subset_before, selected_hashes, columns, True, key),
                                encoding="utf-8", newline="\n")
        chunk_paths.append({"chunk": key, "count": len(ids), "apply": str(path.resolve()),
                            "rollback": str(reverse_path.resolve())})
    paths = (apply, rollback, verify)
    model.save(root, "package_paths.json", [str(p.resolve()) for p in paths])
    model.save(root, "chunk_paths.json", chunk_paths)
    return paths, chunk_paths, columns


def test_chunks(root, query, paths, chunks):
    fixture = """
CREATE TEMPORARY TABLE `_tbc_chunks_before` LIKE `item_template`;
INSERT INTO `_tbc_chunks_before` SELECT * FROM `item_template`;
CREATE TEMPORARY TABLE `item_template` LIKE `_tbc_chunks_before`;
INSERT INTO `item_template` SELECT * FROM `_tbc_chunks_before`;
"""
    forward = "\n".join(pathlib.Path(r["apply"]).read_text(encoding="utf-8") for r in chunks)
    backward = "\n".join(pathlib.Path(r["rollback"]).read_text(encoding="utf-8") for r in reversed(chunks))
    combined = paths[0].read_text(encoding="utf-8")
    verification = paths[2].read_text(encoding="utf-8")
    columns = model.read(root, "mysql_columns.json")
    difference = ("SELECT COUNT(*) FROM `item_template` AS `i` JOIN `_tbc_chunks_before` AS `b` "
                  "ON `i`.`entry`=`b`.`entry` WHERE " + sql_package.fingerprint(columns)
                  + " <> " + sql_package.fingerprint(columns, alias="b") + ";")
    output = query(fixture + forward + verification + combined + backward + difference)
    lines = output.splitlines()
    active = [r for r in chunks if r["count"]]
    statuses = [line.split("\t") for line in lines if line.startswith(("APPLY\t", "ROLLBACK\t"))]
    expected = ([("APPLY", r["count"]) for r in active] + [("APPLY", 0)]
                + [("ROLLBACK", r["count"]) for r in reversed(active)])
    assert [(s[0], int(s[3])) for s in statuses] == expected
    assert all(s[4] == "OK" for s in statuses)
    assert lines[-1] == "0" and "NOT_APPLIED_OR_CHANGED" not in output
    model.save(root, "chunk_validation.json", {"disjoint_chunks": True, "same_as_combined": True,
         "combined_after_chunks_is_noop": True, "all_chunks_rollback_exact": True,
         "active_chunks": len(active), "empty_reviewed_chunks": len(chunks) - len(active)})
    print("Disjoint chunks match the combined migration; combined rerun and chunk rollback passed")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("snapshot", type=pathlib.Path)
    cli.add_argument("helper", type=pathlib.Path)
    cli.add_argument("destination", type=pathlib.Path)
    cli.add_argument("--revision", type=int, default=int(time.time()))
    args = cli.parse_args()
    spec = importlib.util.spec_from_file_location("capture_helper", args.helper)
    helper = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(helper)
    query = helper.connect()
    mysql_validate.prepare(args.snapshot, query)
    paths, chunks, columns = generate(args.snapshot, args.destination, args.revision)
    mysql_validate.test(args.snapshot, query, paths, columns)
    test_chunks(args.snapshot, query, paths, chunks)
    print(json.dumps([str(p) for p in paths], indent=2))
