"""Apply the reviewed seam artwork only to the two private Riftbinder robe panels."""
from pathlib import Path
import struct
import sys
import numpy as np
from PIL import Image
from raid60 import common, ROOT

pack = common.module('vanguard_repair_pack', Path(__file__).with_name('pack_art.py'))
FOLDER = ROOT / 'Art/Seam_Repair'
MEMBERS = (r'item\texturecomponents\leguppertexture\DPV_0_12_u.blp',
           r'item\texturecomponents\leglowertexture\DPV_0_13_u.blp')


def prepare(generated):
    before = FOLDER / 'Before'
    for member in MEMBERS:
        source = ROOT / 'Payload/assets' / member.replace('\\', '/')
        destination = before / Path(member).name
        if not destination.exists():
            common.copy(source, destination)
    old = [pack.levels((before / Path(m).name).read_bytes()) for m in MEMBERS]
    assert old[0][0].size == old[1][0].size == (512, 256)
    joined = Image.new('RGBA', (512, 512))
    for i in range(2):
        joined.paste(old[i][0], (0, 256 * i))
    joined.save(FOLDER / 'Riftbinder_Joined_Before.png')
    generated = Path(generated)
    saved = FOLDER / 'Riftbinder_Joined_Generated.png'
    if generated.resolve() != saved.resolve():
        common.copy(generated, saved)
    paint = Image.open(saved).convert('RGB').resize((512, 512), Image.Resampling.LANCZOS)
    mask = np.zeros((512, 512), dtype=np.uint8)
    # Only a narrow band of the generated edit is admitted to the native UV layout.
    mask[228:284] = 255
    for i in range(8):
        mask[220+i] = round(255*(i+1)/9)
        mask[284+i] = round(255*(8-i)/9)
    mask = Image.fromarray(mask, 'L')
    merged = Image.composite(paint, joined.convert('RGB'), mask).convert('RGBA')
    merged.putalpha(joined.getchannel('A'))
    merged.save(FOLDER / 'Riftbinder_Joined_Review.png')
    proof = common.load(ROOT / 'Art/Proof.json')
    repairs = []
    for part, member in enumerate(MEMBERS):
        raw = (before / Path(member).name).read_bytes()
        assert raw[:4] == b'BLP2' and raw[8:10] == bytes((1, 8))
        offsets = struct.unpack_from('<16I', raw, 20)
        palette = Image.new('P', (1, 1))
        palette.putpalette([v for i in range(256) for v in raw[148+i*4:151+i*4][::-1]])
        output = bytearray(raw)
        panel = merged.crop((0, part*256, 512, (part+1)*256)).convert('RGB')
        affected = mask.crop((0, part*256, 512, (part+1)*256))
        changed_indices = 0
        for mip, original in enumerate(old[part]):
            w, h = original.size
            rgb = panel.resize((w, h), Image.Resampling.LANCZOS)
            indexes = np.array(rgb.quantize(palette=palette, dither=Image.Dither.NONE)).ravel()
            allowed = np.array(affected.resize((w, h), Image.Resampling.BOX)).ravel() > 0
            previous = np.frombuffer(raw, np.uint8, count=w*h, offset=offsets[mip])
            updated = previous.copy()
            updated[allowed] = indexes[allowed]
            output[offsets[mip]:offsets[mip]+w*h] = updated.tobytes()
            changed_indices += int(np.count_nonzero(updated != previous))
            assert np.array_equal(updated[~allowed], previous[~allowed])
        result = bytes(output)
        decoded = pack.levels(result)
        assert result[:1172] == raw[:1172], 'Header and palette must remain byte-exact'
        assert all(a.getchannel('A').tobytes() == b.getchannel('A').tobytes()
                   for a, b in zip(old[part], decoded)), 'All native mip alpha must be exact'
        asset = FOLDER / 'Components' / member.replace('\\', '/')
        asset.parent.mkdir(parents=True, exist_ok=True)
        asset.write_bytes(result)
        previous_proof = next(t for t in proof['textures'] if t['member'].lower() == member.lower())
        # Immutable baseline proof makes a rerun independent of the currently installed repair.
        record = dict(previous_proof, sha256=common.sha(result), repair_source=str(saved),
                      repair_pixel_indices=changed_indices, palette_unchanged=True)
        repairs.append(dict(member=member, path=str(asset), before_sha256=common.sha(raw),
                            sha256=common.sha(result), record=record))
    common.save(ROOT / 'Art/Component_Repairs.json', repairs)
    apply()
    print('Prepared two palette-preserving robe components; all mip alpha exact')


def apply():
    proof = common.load(ROOT / 'Art/Proof.json')
    components = common.load(ROOT / 'Art/Components.json')
    pack.apply_component_repairs(proof['textures'], components)
    common.save(ROOT / 'Art/Proof.json', proof)
    common.save(ROOT / 'Art/Components.json', components)


if __name__ == '__main__':
    prepare(sys.argv[1])
