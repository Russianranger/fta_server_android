"""Carry an unchanged donor's authored PHYS data into a renamed model's payload."""
import hashlib
import re
import struct


def copy_companion(source, member, target, read):
    source = source.replace('/', '\\').lower()
    source = re.sub(r'\.mdx$', '.m2', source)
    stem = source.rsplit('.', 1)[0]
    candidates = [stem + '.phys']
    retail = re.sub(r'_([a-z]{2})([fm])$', r'_\1_\2', stem)
    if retail != stem:
        candidates.append(retail + '.phys')
    for companion in candidates:
        raw, archive = read(companion)
        if raw is None:
            continue
        if len(raw) < 10 or raw[:4] != b'SYHP':
            raise ValueError('Invalid donor PHYS header: ' + companion)
        size = struct.unpack_from('<I', raw, 4)[0]
        if size < 2 or size > len(raw) - 8 or struct.unpack_from('<H', raw, 8)[0] > 6:
            raise ValueError('Invalid donor PHYS version/length: ' + companion)
        destination = member.rsplit('.', 1)[0] + '.phys'
        path = target(destination)
        if path.exists() and path.read_bytes() != raw:
            raise ValueError('Conflicting staged PHYS: ' + destination)
        path.write_bytes(raw)
        if path.read_bytes() != raw:
            raise OSError('PHYS readback failed: ' + destination)
        return dict(member=destination, source=companion, archive=archive,
                    sha256=hashlib.sha256(raw).hexdigest(), bytes=len(raw))
    # A model without authored physics remains static. Never synthesize motion from its name.
    return None


def companion_asset(model, root):
    physics = model.get('physics')
    if not physics:
        return None
    expected = model['member'].rsplit('.', 1)[0] + '.phys'
    if physics['member'] != expected:
        raise ValueError('PHYS companion names a different model')
    path = root / expected.replace('\\', '/')
    if hashlib.sha256(path.read_bytes()).hexdigest() != physics['sha256']:
        raise ValueError('PHYS payload differs from its authoring proof: ' + expected)
    return dict(member=expected, path=str(path), sha256=physics['sha256'])
