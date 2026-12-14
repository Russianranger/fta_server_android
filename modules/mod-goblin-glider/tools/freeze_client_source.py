"""Freeze all current, non-build WarcraftXL source inputs and write a hash receipt."""

import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--snapshot", type=Path, required=True)
    parser.add_argument("--receipt", type=Path, required=True)
    args = parser.parse_args()
    source, snapshot = args.source.resolve(), args.snapshot.resolve()
    if source == snapshot or source in snapshot.parents or snapshot.exists():
        raise SystemExit("Snapshot must be a new directory outside the editable source tree")
    paths = subprocess.check_output(["git", "-C", str(source), "ls-files", "--cached",
                                     "--others", "--exclude-standard", "-z"]).split(b"\0")
    records = []
    for raw in sorted(set(paths)):
        if not raw:
            continue
        relative = Path(raw.decode("utf-8"))
        if "__pycache__" in relative.parts or relative.suffix in (".pyc", ".obj", ".pdb"):
            continue
        original = source / relative
        if not original.is_file():
            continue  # Preserve a current deletion; never resurrect its Git baseline.
        if source not in original.resolve().parents:
            raise ValueError(f"Source escape: {relative}")
        target = snapshot / relative
        before = digest(original)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(original, target)
        if before != digest(original) or before != digest(target):
            raise RuntimeError(f"Source changed while freezing: {relative}")
        records.append({"path": relative.as_posix(), "sha256": before, "bytes": target.stat().st_size})
    # Detect edits made to an earlier file while later files were being copied.
    for record in records:
        if digest(source / record["path"]) != record["sha256"]:
            raise RuntimeError(f"Source changed before freeze completed: {record['path']}")
    report = {"source": str(source), "snapshot": str(snapshot),
              "commit": subprocess.check_output(["git", "-C", str(source), "rev-parse", "HEAD"],
                                                 text=True).strip(),
              "status": subprocess.check_output(["git", "-C", str(source), "status", "--short"],
                                                 text=True).splitlines(),
              "files": records, "all_files_readback_verified": True,
              "selection": "all tracked and non-ignored untracked files; excludes generated Python/object files"}
    args.receipt.parent.mkdir(parents=True, exist_ok=True)
    args.receipt.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"files": len(records), "bytes": sum(row["bytes"] for row in records),
                      "snapshot": str(snapshot), "receipt_sha256": digest(args.receipt)}))


if __name__ == "__main__":
    main()
