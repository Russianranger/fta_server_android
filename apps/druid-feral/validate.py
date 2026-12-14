"""Validate targeting, duration, snapshot contracts, native geometry and the exact wing scope."""
from pathlib import Path
import struct
import sys

import numpy as np
from PIL import Image

from feral_common import (ASSETS, CLIENTS, DBC, PRIMAL, REPO, ROAR, ROOT, SERVERS, SWIPES, THRASH,
                          effective, load, save, sha)
from native_model import geometry, skinned_positions


def main():
    reference = ROOT / "Prepared/Reference"
    spell = DBC("Spell", (reference / "Spell.dbc").read_bytes())
    old = DBC("Spell", (SERVERS["dinklepack"] / "Data/dbc/Spell.dbc").read_bytes())
    for identity, rank in zip(PRIMAL, (1, 2, 3)):
        row = spell.rows[identity]
        assert row["EffectBasePoints[0]"] + 1 == -10 * rank
        assert row["EffectBasePoints[1]"] + 1 == 10 * rank
        for effect in (0, 1):
            assert all(row[k] == v for k, v in old.rows[identity].items()
                       if k.startswith("Effect") and k.endswith(f"[{effect}]"))
    for identity in SWIPES:
        row = spell.rows[identity]
        for key in ("ManaCost", "PowerType", "RecoveryTime", "CategoryRecoveryTime", "EffectBasePoints[0]",
                    "EffectDieSides[0]", "EffectRealPointsPerLevel[0]", "Effect[0]", "SpellClassMask[0]"):
            assert row[key] == old.rows[identity][key]
    bleed, roar = spell.rows[THRASH], spell.rows[ROAR]
    assert bleed["EffectAura[0]"] == 3 and bleed["EffectAuraPeriod[0]"] == 3000
    assert bleed["EffectMechanic[0]"] == 15 and bleed["AttributesExC"] & 0x20000000
    assert bleed["AttributesExB"] & 0x20000000 and bleed["CumulativeAura"] == 0
    assert all(bleed[f"SpellClassMask[{i}]"] == 0 for i in range(3))
    duration = DBC("SpellDuration", (SERVERS["dinklepack"] / "Data/dbc/SpellDuration.dbc").read_bytes())
    radius = DBC("SpellRadius", (SERVERS["dinklepack"] / "Data/dbc/SpellRadius.dbc").read_bytes())
    assert duration.rows[bleed["DurationIndex"]]["Duration"] == 12000
    assert duration.rows[roar["DurationIndex"]]["Duration"] == 6000
    assert radius.rows[roar["EffectRadiusIndex[0]"]]["Radius"] == 10
    assert roar["ImplicitTargetA[0]"] == 56 and roar["ShapeshiftMask_Low"] == 145
    assert roar["RecoveryTime"] == 60000 and roar["EffectBasePoints[0]"] + 1 == 60
    assert roar["ManaCost"] == roar["ManaCostPct"] == 0 and roar["BaseLevel"] == roar["SpellLevel"] == 10
    kit = DBC("SpellVisualKit", (reference / "SpellVisualKit.dbc").read_bytes()).rows[ROAR]
    assert kit["HeadEffect"] == ROAR and kit["BaseEffect"] == 0
    icon = DBC("SpellIcon", (SERVERS["dinklepack"] / "Data/dbc/SpellIcon.dbc").read_bytes()).rows[24671]
    icon_name = icon["TextureFilename"] + ".blp"
    for label, client in CLIENTS.items():
        with effective.Effective(client) as current:
            raw, _ = current.read(icon_name)
            assert raw[:4] == b"BLP2", (label, icon_name)
    asset_proof = []
    for path in sorted(ASSETS.rglob("*.m2")):
        raw = path.read_bytes()
        n, start = struct.unpack_from("<II", raw, 80)
        for index in range(n):
            kind, _, length, offset = struct.unpack_from("<4I", raw, start + index * 16)
            assert kind == 0
            member = raw[offset:offset + length].split(b"\0")[0].decode().replace("\\", "/")
            assert member.startswith("Spells/Custom/DruidFeral/") and (ASSETS / member).exists()
        for profile in range(struct.unpack_from("<I", raw, 68)[0]):
            skin = path.with_name(path.stem + f"{profile:02d}.skin").read_bytes()
            vertices, indices, triangles, _, _ = geometry(raw, skin)
            assert max(indices) < len(vertices) and max(triangles) < len(indices)
            assert np.isfinite(vertices).all()
            for t in (0, 100, 500, 1000):
                assert np.isfinite(skinned_positions(raw, skin, t, 0, t)).all()
        asset_proof.append(dict(path=str(path.relative_to(ASSETS)), sha256=sha(raw)))
    for path in ASSETS.rglob("*.blp"):
        with Image.open(path) as image:
            image.load()
            assert max(image.size) <= 2048
    member = Path("Creature/Custom/LightforgedWarframe/LightforgedWarframe.m2")
    before = (ROOT / "Before/Warframe_Assets" / member).read_bytes()
    after = (REPO / "apps/lightforged-warframe/assets" / member).read_bytes()
    count, first = struct.unpack_from("<II", before, 60)
    _, second = struct.unpack_from("<II", after, 60)
    _, bones = struct.unpack_from("<II", after, 44)
    changed = []
    for index in range(count):
        a, b = before[first + index * 48:first + (index + 1) * 48], after[second + index * 48:second + (index + 1) * 48]
        if a == b:
            continue
        v = struct.unpack("<3f8B3f4f", a)
        active = [bone for weight, bone in zip(v[3:7], v[7:11]) if weight]
        assert len(active) == 1 and active[0] in (78, 79)
        parent = struct.unpack_from("<h", after, bones + active[0] * 88 + 8)[0]
        root_y = struct.unpack_from("<f", after, bones + parent * 88 + 80)[0]
        y = struct.unpack_from("<f", b, 4)[0]
        assert abs(y - (root_y + .8 * (v[1] - root_y))) < .000001
        assert a[:4] == b[:4] and a[8:20] == b[8:20] and a[32:] == b[32:]
        changed.append(index)
    assert len(changed) == 42
    # Geometry is the only change within the main model; animation tracks/materials/textures stay exact.
    assert len(before) == len(after)
    a, b = bytearray(before), bytearray(after)
    a[first:first + count * 48] = b[second:second + count * 48]
    assert a == b
    report = dict(passed=True, original_swipe_cost_damage_and_cooldown_preserved=True,
        original_fear_and_cat_stun_effects_preserved=True, noncritical_nonstacking_bleed=True,
        roar=dict(level=10, radius=10, duration=6, speed_percent=60, cooldown=60, icon=icon_name,
                  visual_attachment="HeadEffect"),
        exported_roar_assets=asset_proof, wings=dict(changed_vertices=changed, span_scale=.8,
            height_weights_uvs_animations_opacity_materials_preserved=True), rendered=False)
    save(ROOT / "Reports/Validation.json", report)
    print("Spell contracts, exported visual and 42 shortened wing vertices passed validation.", flush=True)


if __name__ == "__main__":
    main()
