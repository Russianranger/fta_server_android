"""Publish only the two robe components and the project-local preview correction."""
from pathlib import Path
import argparse
import re
import subprocess
from raid60 import common, ROOT, REPO

FOLDER = ROOT / 'Art/Seam_Repair'
BASE = '1b0d7ba388453888bf1c18fab7a1ba600c598c4a'
SOURCES = [Path('apps/dark-portal-60') / f for f in
           ('pack_art.py', 'preview.py', 'repair_art.py', 'viewer_fix.py', 'publish_repairs.py', 'Art_Repairs.md')]


def verify():
    repairs = common.load(ROOT / 'Art/Component_Repairs.json')
    names = {r['member'].lower() for r in repairs}
    assert len(names) == 2
    # Every previously shipped private asset except these two must still match its original receipt.
    prior = common.load(ROOT / 'Published_Clients.json')['archives']
    seen = set()
    for archive in prior:
        for r in archive['assets']:
            path = Path(r['path'])
            if not path.is_relative_to(ROOT / 'Payload/assets') or r['member'].lower() in seen:
                continue
            seen.add(r['member'].lower())
            if r['member'].lower() not in names:
                assert common.digest(path) == r['sha256'], ('Unrelated private asset drift', path)
    assert names <= seen
    pack = common.module('vanguard_check_repair_pack', Path(__file__).with_name('pack_art.py'))
    for r in repairs:
        original = (FOLDER / 'Before' / Path(r['member']).name).read_bytes()
        final = (ROOT / 'Payload/assets' / r['member'].replace('\\', '/')).read_bytes()
        assert common.sha(original) == r['before_sha256'] and common.sha(final) == r['sha256']
        assert original[:1172] == final[:1172]
        old, new = pack.levels(original), pack.levels(final)
        assert len(old) == len(new) and max(new[0].size) <= 512
        assert all(a.getchannel('A').tobytes() == b.getchannel('A').tobytes() for a, b in zip(old, new))
    page = (ROOT / 'Native_3D_Review/Race_3D_Preview_Standalone.html').read_text(encoding='utf-8')
    assert 'Death Knight Dreadplate' not in page and 'dark-portal-viewer-v2' in page
    assert 'highlight=second.rgb*second.a;' in page and 'nativeShader==32770.0' in page
    script = re.findall(r'<script>(.*?)</script>', page, re.S)
    assert len(script) == 1
    check = FOLDER / 'Preview_Syntax_Check.js'
    check.write_text(script[0], encoding='utf-8')
    subprocess.run(['node', '--check', str(check)], check=True)
    provenance = common.load(ROOT / 'Native_3D_Review/Native_Preview_Provenance.json')
    shiv = next(r for r in provenance if r['name'] == 'weapon_902141')
    assert shiv['variant'] == 'weapons'
    assert any(m['shader'] == 32770 and m['texture_count'] == 2 for m in shiv['meshes'])
    common.save(FOLDER / 'Verification.json', dict(passed=True, changed_assets=2,
                unrelated_private_assets_exact=len(seen)-2, palette_and_all_mip_alpha_exact=True,
                javascript_syntax_passed=True, browser_render_verified=False, gameplay_verified=False))
    print('Verified two repaired BLPs, all other private assets, native alpha and viewer syntax')


def deploy():
    verify()
    assets = common.load(ROOT / 'Art/Component_Repairs.json')
    publisher = common.publisher
    publisher.ROOT = FOLDER
    publisher.save = lambda name, obj: common.save(FOLDER / name, obj)
    archives = []
    with common.lease('client-archive-write'):
        publisher.closed(('Wow', 'WarcraftXLHost'))
        for label, root in common.CLIENTS.items():
            with common.Effective(root) as reader:
                protected = {member: common.sha(reader.read(member)[0]) for member in
                             (r'DBFilesClient\CreatureDisplayInfo.dbc', r'DBFilesClient\ItemDisplayInfo.dbc')}
                for row in assets:
                    assert common.sha(reader.read(row['member'])[0]) in (row['before_sha256'], row['sha256'])
            archives.append(publisher.publish_archive(label, root / 'Data/patch-ZB.mpq', assets))
            with common.Effective(root) as reader:
                for row in assets:
                    assert common.sha(reader.read(row['member'])[0]) == row['sha256']
                for member, digest in protected.items():
                    assert common.sha(reader.read(member)[0]) == digest
    copies = []
    for relative in SOURCES:
        src = REPO / relative
        baseline = subprocess.run(['git', 'show', BASE + ':' + relative.as_posix()], cwd=REPO,
                                  capture_output=True).stdout
        for root in common.SERVERS.values():
            dest = root / 'Source/AzerothCore' / relative
            if dest.exists():
                assert dest.read_bytes().replace(b'\r\n', b'\n') in (
                    baseline.replace(b'\r\n', b'\n'), src.read_bytes().replace(b'\r\n', b'\n')), dest
            copies.append(common.copy(src, dest))
        copies.append(common.copy(src, ROOT / 'Share/Source/AzerothCore' / relative))
    for r in assets:
        copies.append(common.copy(r['path'], ROOT / 'Share/Client/MPQ_Source/patch-ZB' /
                                  r['member'].replace('\\', '/')))
    copies.append(common.copy(ROOT / 'Native_3D_Review/Race_3D_Preview_Standalone.html',
                              ROOT / 'Share/Armor_Weapon_Review.html'))
    common.copy(REPO / 'apps/dark-portal-60/Art_Repairs.md', ROOT / 'Share/Art_Repairs.md')
    # Include the small authored repair manifest/artwork so repackaging retains the seam correction.
    for src in [ROOT / 'Art/Component_Repairs.json', FOLDER / 'Riftbinder_Joined_Generated.png'] + \
               [Path(r['path']) for r in assets]:
        common.copy(src, ROOT / 'Share/Authoring' / src.relative_to(ROOT))
    common.save(ROOT / 'Share_Manifest.json', [dict(path=str(p.relative_to(ROOT / 'Share')),
                sha256=common.digest(p), size=p.stat().st_size) for p in (ROOT / 'Share').rglob('*') if p.is_file()])
    common.save(FOLDER / 'Published.json', dict(archives=archives, copies=copies,
                source_head=subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=REPO, text=True).strip(),
                browser_render_verified=False, gameplay_verified=False))
    print('Deployed two BLPs to all three ZB archives; source mirrors and loose share refreshed')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('command', choices=('verify', 'deploy'))
    globals()[parser.parse_args().command]()
