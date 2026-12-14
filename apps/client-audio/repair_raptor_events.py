"""Remove only the audited raptor mount attack calls from Stand and Run loops."""
import argparse
import hashlib
import json
from pathlib import Path
import struct


MANIFEST = Path(__file__).with_name("2026-10-11-raptor-events.json")


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def array(raw, offset, count, stride):
    if offset < 0 or count < 0 or offset + count * stride > len(raw):
        raise ValueError("M2 array exceeds the file")
    return range(offset, offset + count * stride, stride)


def events(raw):
    if len(raw) < 264 or raw[:4] != b"MD20" or struct.unpack_from("<I", raw, 4)[0] != 264:
        raise ValueError("Expected a complete MD20 version 264 model")
    count, offset = struct.unpack_from("<II", raw, 28)
    sequences = [struct.unpack_from("<HHI", raw, at) for at in array(raw, offset, count, 64)]
    count, offset = struct.unpack_from("<II", raw, 256)
    result = []
    for at in array(raw, offset, count, 36):
        token, _, _, _, _, _, _, global_sequence, tracks, track_at = struct.unpack_from(
            "<4sII3fHhII", raw, at)
        if tracks > len(sequences):
            raise ValueError("Event has more tracks than animation sequences")
        for index, descriptor in enumerate(array(raw, track_at, tracks, 8)):
            length, time_at = struct.unpack_from("<II", raw, descriptor)
            times = [struct.unpack_from("<I", raw, t)[0] for t in array(raw, time_at, length, 4)]
            animation, variation, duration = sequences[index]
            result.append(dict(token=token.decode("ascii"), global_sequence=global_sequence,
                               sequence=index, animation=animation, variation=variation, duration=duration,
                               descriptor=descriptor, count=length, timestamps=times))
    return result


def call_tracks(raw):
    return [row for row in events(raw) if row["token"] == "$CAH" and row["animation"] in (0, 5)]


def repair(raw, record):
    current = sha(raw)
    if current not in (record["before_sha256"], record["after_sha256"]):
        raise ValueError("Unexpected model baseline: " + record["member"])
    all_tracks = call_tracks(raw)
    tracks = [row for row in all_tracks if row["descriptor"] in record["call_count_offsets"]]
    if sorted(row["descriptor"] for row in tracks) != sorted(record["call_count_offsets"]):
        raise ValueError("Audited call descriptors do not match the model")
    if any(row["count"] for row in all_tracks if row["descriptor"] not in record["call_count_offsets"]):
        raise ValueError("An unaudited standing or running call is active")
    expected = 0 if current == record["after_sha256"] else 1
    if any(row["global_sequence"] != -1 or row["count"] != expected for row in tracks):
        raise ValueError("Unexpected call timing track")
    changed = bytearray(raw)
    for row in tracks:
        struct.pack_into("<I", changed, row["descriptor"], 0)
    output = bytes(changed)
    # Audited counts are one, so only the first byte of each count may differ.
    differences = [i for i, (a, b) in enumerate(zip(raw, output)) if a != b]
    allowed = [] if expected == 0 else sorted(record["call_count_offsets"])
    if len(output) != len(raw) or differences != allowed or sha(output) != record["after_sha256"]:
        raise ValueError("Repair changed bytes outside the audited counts")
    if any(row["count"] for row in call_tracks(output)):
        raise ValueError("Standing or running call is still enabled")
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="Extracted directory containing Creature/")
    parser.add_argument("output", type=Path, help="New output directory")
    args = parser.parse_args()
    if args.output.exists() or args.source.resolve() == args.output.resolve():
        parser.error("Output directory must be new and separate from the source")
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    outputs = [(row, repair((args.source / row["member"]).read_bytes(), row)) for row in manifest["models"]]
    for row, output in outputs:
        destination = args.output / row["member"]
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(output)
        if destination.read_bytes() != output:
            raise OSError("Output readback mismatch")
        print(row["member"] + " " + sha(output))


if __name__ == "__main__":
    main()
