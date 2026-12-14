"""Remove the five artifact-cat glow emitters, retaining every other model/skin byte."""

from pathlib import Path
import struct
from woe_loot import common, ROOT


def prepare():
    audited = common.load(ROOT / "Audit/Druid.json")["forms"]
    affected = [r for r in audited if r["particles"][0]]
    assert len(affected) == 7 and {r["particles"][0] for r in affected} == {5}
    plan = []
    protected = []
    for label, client in common.CLIENTS.items():
        with common.Effective(client) as effective:
            for form in audited:
                raw, archive = effective.read(form["member"])
                assert raw and raw[:8] == b"MD20\x08\x01\0\0"
                for skin in form["skins"]:
                    data, _ = effective.read(skin["member"])
                    protected.append(dict(label=label, member=skin["member"], sha256=common.sha(data)))
                if form not in affected:
                    protected.append(dict(label=label, member=form["member"], sha256=common.sha(raw)))
                    continue
                count, offset = struct.unpack_from("<II", raw, 296)
                assert count == 5 and offset + count * 476 <= len(raw)
                output = bytearray(raw)
                struct.pack_into("<II", output, 296, 0, 0)
                assert output[:296] == raw[:296] and output[304:] == raw[304:]
                member = form["member"]
                path = ROOT / "Druid/Payload" / label / member.replace("\\", "/")
                before = ROOT / "Druid/Before" / label / member.replace("\\", "/")
                common.publisher.install_bytes(path, bytes(output))
                common.publisher.install_bytes(before, raw)
                plan.append(
                    dict(
                        label=label,
                        member=member,
                        path=str(path),
                        before_path=str(before),
                        before_sha256=common.sha(raw),
                        sha256=common.sha(output),
                        before_archive=archive,
                        display=form["id"],
                        races=form["races"],
                        removed_emitters=count,
                        original_particle_array=[count, offset],
                        all_other_bytes_exact=True,
                    )
                )
    common.save(ROOT / "Druid/Plan.json", dict(assets=plan, protected=protected))
    print(f"Prepared {len(affected)} race-specific cats across {len(common.CLIENTS)} clients; skins exact")


if __name__ == "__main__":
    prepare()
