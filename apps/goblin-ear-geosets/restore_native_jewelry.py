"""Undo only the withdrawn Goblin U-scaling repair using its verified byte manifest."""

import hashlib


def digest(data):
    return hashlib.sha256(data).hexdigest()


def restore_native_jewelry(current, baseline, entry):
    if digest(baseline) != entry["before_sha256"]:
        raise ValueError("Baseline model does not match the recorded pre-scaling model")
    if digest(current) == entry["before_sha256"]:
        return current
    if digest(current) != entry["after_sha256"]:
        raise ValueError("Current model changed since the U-scaling repair; re-audit before restoring")
    restored = bytearray(current)
    for offset in entry["changed_u_offsets"]:
        if offset < 0 or offset + 4 > len(current):
            raise ValueError("Invalid recorded U coordinate offset")
        restored[offset:offset + 4] = baseline[offset:offset + 4]
    if bytes(restored) != baseline:
        raise ValueError("Recorded offsets do not account for every model difference")
    return bytes(restored)
