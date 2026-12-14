"""Verify and index an existing cave experiment without deriving or rendering it again."""

from copy import deepcopy
import hashlib
import json
from pathlib import Path

from .cave_gallery import build_gallery
from .cave_store import CaveStore
from .library import atomic_json, local_root


def _read(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def _inside(root, path):
    path = Path(path).resolve()
    if root != path and root not in path.parents:
        raise ValueError('artifact escaped the isolated cave lab')
    return path


def _digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _records(value):
    """Index identifiers, keeping repeated instances together for explicit drill-down."""
    found = {}

    def visit(item, location):
        if isinstance(item, dict):
            identifiers = [item.get('id'), item.get('evidence_id')]
            if all(key in item for key in ('name', 'path', 'sha256', 'camera')):
                identifiers.append('capture:' + item['sha256'])
            for identifier in set(value for value in identifiers if isinstance(value, str) and value):
                record = {'id': identifier, 'location': location, 'value': item}
                found.setdefault(identifier, []).append(record)
            for key, child in item.items():
                visit(child, location + '/' + key)
        elif isinstance(item, list):
            for index, child in enumerate(item):
                visit(child, location + '/' + str(index))

    visit(value, '')
    return [{'id': identifier, 'instances': instances} for identifier, instances in sorted(found.items())]


def _recipe_textures(recipe):
    """Add explicit image aliases without mutating previously indexed recipe evidence."""
    textures = ([recipe['texture']] if isinstance(recipe.get('texture'), dict) else [])
    textures += recipe.get('textures', [])
    return [{**texture, 'id': 'texture:' + texture['sha256'].lower(), 'recipe_id': recipe['id'],
             'local_path': texture.get('local_path') or texture.get('path')}
            for texture in textures]


def _geometry_records(report, interpretation, cameras):
    records = [{
        'id': report['id'], 'summary': report['summary'], 'source': report['source'],
        'bounds_server': report['bounds_server'], 'coordinate_system': report.get('coordinate_system'),
        'limits': report['limits'], 'unknowns': report['unknowns'],
    }]
    records.extend(_records(report['source']))
    for group in report['groups']:
        records.extend(_records(group['source']))
        records.append({key: value for key, value in group.items()
                        if key not in ('vertices_local', 'vertices_server', 'shading_normals_local', 'triangles')})
        for triangle in group['triangles']:
            records.append({**triangle, 'group_id': group['id'],
                            'vertices_server': [group['vertices_server'][index] for index in triangle['indices']],
                            'vertices_model': [group['vertices_local'][index] for index in triangle['indices']]})
    for key in ('floor_islands', 'floor_samples', 'portals', 'entrance_candidates'):
        records.extend(report.get(key, []))
    records.extend(_records({'interpretation': interpretation, 'cameras': cameras}))
    unique = {}
    for record in records:
        unique.setdefault(record['id'], []).append(record)
    return [instances[0] if len(instances) == 1 else {'id': identifier, 'instances': instances}
            for identifier, instances in unique.items()]


def _verified_render(root, path):
    path = _inside(root, path)
    result = _read(path)
    if result.get('status') != 'rendered':
        raise ValueError('render did not complete: ' + str(path))
    names = [capture['name'] for capture in result['captures']]
    if not names or len(names) != len(set(names)):
        raise ValueError('render cameras must be nonempty and unique')
    for capture in result['captures']:
        image = _inside(root, capture['path'])
        if _digest(image) != capture['sha256']:
            raise ValueError('capture checksum changed: ' + capture['name'])
    for source in result.get('verified_derived_sources', []):
        if _digest(_inside(root, source['local_path'])) != source['readback_sha256']:
            raise ValueError('derived render input checksum changed')
    for asset in result.get('asset_results', []):
        applied = asset.get('authoring_overrides') or {}
        for material in applied.get('material_overrides', []):
            record = material.get('uv_readback')
            if record and _digest(_inside(root, record['path'])) != record['sha256']:
                raise ValueError('applied WMO UV readback checksum changed')
    if result.get('missing') or result.get('warnings'):
        raise ValueError('render has unresolved missing assets or warnings: ' + str(path))
    return result


def _same_cameras(result, baseline, *, complete=False):
    expected = {capture['name']: capture['camera'] for capture in baseline['captures']}
    actual = {capture['name']: capture['camera'] for capture in result['captures']}
    if complete and set(actual) != set(expected):
        raise ValueError('final treatment lacks the complete fixed comparison cameras')
    for name, camera in actual.items():
        if name not in expected:
            raise ValueError('treatment introduced an unmeasured comparison camera')
        reference = expected[name]
        for key in ('position_server', 'target_server'):
            if any(abs(a - b) > 0.0001 for a, b in zip(camera[key], reference[key], strict=True)):
                raise ValueError('fixed comparison camera moved: ' + name)
        if abs(camera['lens_mm'] - reference['lens_mm']) > 0.0001:
            raise ValueError('fixed comparison lens changed: ' + name)


def _unchanged_cave(root, scene, geometry):
    assets = [asset for asset in scene['assets'] if asset['kind'] == 'WMO']
    if len(assets) != 1:
        raise ValueError('treatment must contain the same single original cave WMO')
    asset = assets[0]
    if _digest(_inside(root, asset['local_path'])) != geometry['source']['member_sha256']:
        raise ValueError('treatment cave root bytes differ from measured original')
    matrix = geometry['model_local_to_server']
    if any(abs(asset['matrix_server'][row][column] - matrix[row][column]) > 0.000001
           for row in range(4) for column in range(4)):
        raise ValueError('original cave transform changed')
    sources = {row['source']['member_path'].replace('\\', '/').casefold(): row
               for row in scene['asset_sources']}
    for group in geometry['groups']:
        source = group['source']
        record = sources[source['member_path'].replace('\\', '/').casefold()]
        if _digest(_inside(root, record['local_path'])) != source['member_sha256']:
            raise ValueError('treatment cave group bytes differ from measured original')


def _bound_measurements(geometry, interpretation, cameras, baseline):
    if cameras['geometry_report_id'] != geometry['id']:
        raise ValueError('camera measurements refer to a different geometry report')
    if any(not feature['id'].startswith(geometry['id'] + ':') for feature in interpretation['features']):
        raise ValueError('interpretations refer to a different geometry report')
    measured = {'captures': [{'name': camera['name'], 'camera': camera} for camera in cameras['cameras']]}
    _same_cameras(measured, baseline, complete=True)


def _comparison(manifest, destination):
    from PIL import Image, ImageDraw, ImageFont

    font_path = Path('C:/Windows/Fonts/segoeui.ttf')
    title_font = ImageFont.truetype(str(font_path), 24) if font_path.exists() else ImageFont.load_default()
    small_font = ImageFont.truetype(str(font_path), 14) if font_path.exists() else ImageFont.load_default()
    captures = []
    for treatment in manifest['treatments']:
        revision = treatment['revisions'][-1]
        result = _read(revision['render_result'])
        capture = next(row for row in result['captures'] if row['name'] == 'focal_detail')
        captures.append((treatment, revision, capture))
    with Image.open(captures[0][2]['path']) as first:
        width, height = first.size
    canvas = Image.new('RGB', (width * len(captures), height + 92), '#111a20')
    draw = ImageDraw.Draw(canvas)
    for index, (treatment, revision, capture) in enumerate(captures):
        x = index * width
        with Image.open(capture['path']) as frame:
            if frame.size != (width, height):
                raise ValueError('comparison image dimensions differ')
            canvas.paste(frame.convert('RGB'), (x, 48))
        draw.text((x + 16, 10), treatment['name'], font=title_font, fill='#ebe7dc')
        text = f"Revision {revision['revision']} | capture {capture['sha256'][:16]}"
        draw.text((x + 16, height + 56), text, font=small_font, fill='#bdc3bc')
    draw.text((16, height + 76), 'Same cave geometry and camera | synthetic lighting | native movement unverified',
              font=small_font, fill='#929e9d')
    canvas.save(destination)
    return {'path': str(destination), 'sha256': _digest(destination),
            'source_captures': [{'treatment': treatment['id'], 'revision': revision['revision'],
                                 'sha256': capture['sha256'], 'path': capture['path']}
                                for treatment, revision, capture in captures]}


def _reference_studies(root, manifest, store):
    normalize = lambda name: name.replace('\\', '/').casefold()
    geometry_index = _read(root / 'geometry' / 'reference-cave-geometry-manifest.json')
    reports = {normalize(row['source_member']): row for row in geometry_index}
    source_index = _read(root / 'reference-caves.json')['references']
    sources = {normalize(row['asset_path']): row for row in source_index}
    summaries, links = [], {}
    for reference in manifest['references']:
        name = reference['asset_path']
        receipt = reports[normalize(name)]
        geometry = _read(_inside(root, receipt['geometry_path']))
        cameras = _read(_inside(root, receipt['camera_path']))
        measured = store.save('cave-reference-analysis', {'geometry': geometry, 'cameras': cameras}, {
            'cave': name, 'geometry_id': geometry['id'], 'measurements': geometry['summary'],
            'native_navigation': 'unmeasured'}, _geometry_records(geometry, {'features': []}, cameras))
        result = _verified_render(root, reference['render_result'])
        folder = _inside(root, reference['render_result']).parent
        while folder.parent != root / 'reference-renders':
            if folder == root:
                raise ValueError('reference render lacks an isolated reference folder')
            folder = folder.parent
        retained_cameras = [{'path': str(path), 'sha256': _digest(path), 'value': _read(path)}
                            for path in sorted(folder.rglob('camera-source-receipt*.json'))]
        retained_renders = [{'path': str(path), 'sha256': _digest(path), 'render': _verified_render(root, path)}
                            for path in sorted(folder.rglob('render-result.json'))]
        value = {'source_inventory': sources[normalize(name)], 'render': result, 'analysis_store_id': measured['id'],
                 'retained_camera_receipts': retained_cameras, 'retained_render_versions': retained_renders,
                 'historical_basis': 'Original capture evidence is retained beside corrected camera measurements.'}
        rendered = store.save('cave-reference-render', value, {'cave': name, 'captures': len(result['captures']),
            'analysis_store_id': measured['id'], 'render_result': reference['render_result']}, _records(value))
        summaries.extend((measured, rendered))
        reference['analysis_store_id'], reference['render_store_id'] = measured['id'], rendered['id']
        links[name] = {'analysis_store_id': measured['id'], 'render_store_id': rendered['id']}
    return summaries, links


def _navigation_samples(design, geometry, cache_dir=None):
    from .cave_geometry import CaveGeometry

    navigation = design['protected_spaces']['navigation']
    wanted = {identifier for identifier in navigation['evidence_ids'] if identifier.startswith('floor-sample:')}
    encode = lambda value: json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode('utf-8')
    implementation = Path(__file__).with_name('cave_geometry.py')
    inputs = {'geometry_sha256': hashlib.sha256(encode(geometry)).hexdigest(), 'queries': navigation,
              'implementation_sha256': _digest(implementation)}
    key = hashlib.sha256(encode(inputs)).hexdigest()
    cache = Path(cache_dir) / (key + '.json') if cache_dir else None
    if cache and cache.is_file():
        try:
            saved = _read(cache)
            if (saved['key'] == key and hashlib.sha256(encode(saved['samples'])).hexdigest() == saved['sha256']
                    and {sample['id'] for sample in saved['samples']} == wanted):
                return saved['samples']
        except (OSError, KeyError, ValueError, json.JSONDecodeError):
            pass
    measured = CaveGeometry(geometry)
    samples = {}
    for point in navigation['points_server']:
        for x, y in [(point[0], point[1]), (float(point[0]), float(point[1]))]:
            for sample in measured.floor_samples(x, y):
                if sample['id'] in wanted:
                    samples[sample['id']] = sample
    missing = wanted - samples.keys()
    if missing:
        raise ValueError('retained navigation measurements could not reproduce their exact IDs')
    samples = list(samples.values())
    if cache:
        atomic_json(cache, {'key': key, 'samples': samples, 'sha256': hashlib.sha256(encode(samples)).hexdigest()})
    return samples


def package_lab(lab, geometry_path, *, manifest_path=None):
    """Persist concise summaries, indexed measurements and a local comparison gallery."""
    root = local_root(lab)
    manifest_path = _inside(root, manifest_path or root / 'run-manifest.json')
    manifest = deepcopy(_read(manifest_path))
    if len(manifest.get('references', [])) < 3:
        raise ValueError('completed cave laboratory needs several captured Blizzard references')
    geometry_path = _inside(root, geometry_path)
    geometry = _read(geometry_path)
    baseline_scene = root / 'base-neutral' / 'scene.json'
    baseline_path = root / 'base-neutral' / 'renders' / 'render-result.json'
    baseline = _verified_render(root, baseline_path)
    if _digest(baseline_scene) != baseline['scene_sha256']:
        raise ValueError('baseline render does not match the recorded scene')
    _unchanged_cave(root, _read(baseline_scene), geometry)
    interpretation_path = root / 'geometry' / 'Goldmine-1Room-geographic-interpretation.json'
    camera_path = root / 'geometry' / 'Goldmine-1Room-camera-measurements.json'
    interpretation, cameras = _read(interpretation_path), _read(camera_path)
    _bound_measurements(geometry, interpretation, cameras, baseline)
    if _digest(_inside(root, cameras['capture_pose_source_path'])) != cameras['capture_pose_source_sha256']:
        raise ValueError('measured camera source changed')
    store = CaveStore(root / 'store')
    summaries = []
    analysis = store.save('cave-analysis', {
        'geometry': geometry, 'interpretation': interpretation, 'cameras': cameras,
    }, {'geometry_id': geometry['id'], 'cave': geometry['source']['member_path'],
        'dimensions_yards': geometry['bounds_server']['dimensions_yards'], 'measurements': geometry['summary'],
        'labels': [{'id': row['id'], 'label': row['label'], 'confidence': row['confidence']}
                   for row in interpretation['features']], 'native_navigation': 'unmeasured'},
        _geometry_records(geometry, interpretation, cameras))
    summaries.append(analysis)
    palette_id = None
    for name, kind, field in [('curated-palette.json', 'cave-palette', 'assets'),
                              ('reference-caves.json', 'cave-references', 'references')]:
        value = _read(root / name)
        summary = store.save(kind, value, {'count': len(value[field]), 'source_path': str(root / name)},
                             _records(value))
        summaries.append(summary)
        if kind == 'cave-palette':
            palette_id = summary['id']
    for name in ('dark-iron-native-palette.json',):
        path = root / name
        if path.exists():
            value = _read(path)
            summaries.append(store.save('cave-palette', value, {'count': len(value['assets']),
                                        'source_path': str(path), 'theme': 'Dark Iron'}, _records(value)))
    reference_summaries, reference_links = _reference_studies(root, manifest, store)
    summaries.extend(reference_summaries)
    pattern_path = root / 'cave-reference-patterns.json'
    if pattern_path.exists():
        patterns = _read(pattern_path)
        value = {'patterns': patterns, 'reference_store_links': reference_links}
        summaries.append(store.save('cave-patterns', value, {'source_path': str(pattern_path),
                                    'references': len(reference_links)}, _records(value)))
    for recipe_path in sorted((root / 'derived-assets').glob('*recipe*.json')):
        recipe = _read(recipe_path)
        summaries.append(store.save('cave-derived-asset', recipe, {'asset_id': recipe['id'], 'intent': recipe['intent'],
            'recipe_path': str(recipe_path), 'basis': 'authored surface and UV recipe on an unchanged donor mesh'},
            _records(recipe)))
        for texture in _recipe_textures(recipe):
            path = _inside(root, texture['local_path'])
            if _digest(path) != texture['sha256']:
                raise ValueError('authored recipe texture checksum changed')
            summaries.append(store.save('cave-texture', texture, {
                'texture_id': texture['id'], 'recipe_id': recipe['id'], 'source_path': str(path),
                'basis': 'authored image from a frozen recipe; application is a separate captured measurement'},
                [texture]))
    for review_path in sorted((root / 'derived-assets').glob('*application-review*.json')):
        review = _read(review_path)
        for name, path_key in [('recipe', 'path'), ('texture', 'local_path'), ('scene', 'path'),
                               ('render_result', 'path'), ('revision_receipt', 'path'), ('focal_capture', 'path')]:
            record = review.get(name)
            if record and _digest(_inside(root, record[path_key])) != record['sha256']:
                raise ValueError('derived application review input checksum changed: ' + name)
        summaries.append(store.save('cave-derived-application', review, {
            'application_id': review['id'], 'status': review['status'], 'source_path': str(review_path),
            'basis': 'saved direct render inspection and Blender material/UV readback'}, _records(review)))
    names = {'cave-abandoned-mine': 'Abandoned mine', 'cave-dark-iron-hideout': 'Dark Iron hideout',
             'cave-cult-ritual': 'Cult ritual cave'}
    analysis_by_geometry = {geometry['id']: analysis['id']}
    geometry_by_id = {geometry['id']: geometry}
    navigation_by_geometry = {}
    known_critique_ids, critique_references = set(), {}
    for treatment in manifest['treatments']:
        treatment['name'] = names.get(treatment['id'], treatment.get('name', treatment['id']))
        treatment['description'] = ''
        for revision in treatment['revisions']:
            design_path = _inside(root, revision['design_path'])
            if _digest(design_path) != revision['design_sha256']:
                raise ValueError('editable design checksum changed')
            scene_path = _inside(root, revision['render_scene_path'])
            if _digest(scene_path) != revision['render_scene_sha256']:
                raise ValueError('render scene checksum changed')
            design = _read(design_path)
            source_geometry = design['cave_source']['id']
            if source_geometry not in analysis_by_geometry:
                historical = _read(_inside(root, design['cave_source']['geometry_evidence_path']))
                if historical['id'] != source_geometry:
                    raise ValueError('historical design geometry identity changed')
                if historical['source']['member_sha256'] != geometry['source']['member_sha256']:
                    raise ValueError('historical design references different original cave bytes')
                ambiguous = len({group['id'] for group in historical['groups']}) != len(historical['groups'])
                history = store.save('cave-history', historical, {'geometry_id': historical['id'],
                    'historical': True, 'measurements': historical['summary'],
                    'duplicate_group_identifiers': ambiguous, 'native_navigation': 'unmeasured'},
                    _geometry_records(historical, {'features': []}, {'cameras': []}))
                analysis_by_geometry[source_geometry] = history['id']
                geometry_by_id[source_geometry] = historical
                summaries.append(history)
            nav_key = (source_geometry, json.dumps(design['protected_spaces']['navigation'], sort_keys=True))
            if nav_key not in navigation_by_geometry:
                samples = _navigation_samples(design, geometry_by_id[source_geometry],
                                              root / 'store' / 'navigation-cache')
                supplemental = store.save('cave-navigation', {'geometry_id': source_geometry, 'samples': samples}, {
                    'geometry_id': source_geometry, 'sample_count': len(samples),
                    'basis': 'exact retained waypoint queries from the saved measured mesh; native path unverified'},
                    samples)
                navigation_by_geometry[nav_key] = supplemental['id']
                summaries.append(supplemental)
            result = _verified_render(root, revision['render_result'])
            for asset in result.get('asset_results', []):
                applied = asset.get('authoring_overrides') or {}
                for material in applied.get('material_overrides', []):
                    readback = material.get('uv_readback')
                    if readback:
                        uv = _read(_inside(root, readback['path']))
                        summaries.append(store.save('cave-uv-readback', uv, {
                            'material_id': material['material_id'], 'source_path': readback['path'],
                            'source_sha256': readback['sha256'], 'loop_count': readback['loop_count'],
                            'basis': 'actual derived Blender UV loops; native geometry retained'}, _records(uv)))
            _unchanged_cave(root, _read(scene_path), geometry)
            _same_cameras(result, baseline, complete=revision is treatment['revisions'][-1])
            if result['scene_sha256'] != revision['render_scene_sha256']:
                raise ValueError('render did not execute the recorded scene')
            critique_path = _inside(root, revision['critique_path'])
            critique = _read(critique_path)
            known_critique_ids.add(critique['id'])
            review_reference = revision.get('visual_review', {})
            if isinstance(review_reference, str) and Path(review_reference).is_file():
                review = _read(_inside(root, review_reference))
            else:
                review = review_reference if isinstance(review_reference, dict) else {'status': review_reference}
            if revision is treatment['revisions'][-1] and review.get('basis') != 'direct_render_inspection':
                raise ValueError('latest treatment requires a saved direct capture review')
            capture_ids = {'capture:' + capture['sha256'] for capture in result['captures']}
            if any(identifier not in capture_ids for identifier in review.get('capture_evidence_ids', [])):
                raise ValueError('visual review references a different captured revision')
            if (revision is treatment['revisions'][-1]
                    and set(review.get('capture_evidence_ids', [])) != capture_ids):
                raise ValueError('latest visual review must cover every fixed capture')
            value = {'design': design, 'critique': critique, 'render': result, 'capture_review': review}
            summary = store.save('cave-treatment', value, {
                'treatment': treatment['name'], 'revision': revision['revision'],
                'placements': len(design['placements']), 'captures': len(result['captures']),
                'design_path': str(design_path), 'render_result': revision['render_result'],
                'native_navigation': 'unmeasured', 'analysis_store_id': analysis_by_geometry[source_geometry],
                'current_analysis_store_id': analysis['id'], 'palette_store_id': palette_id,
                'navigation_store_id': navigation_by_geometry[nav_key],
            }, _records(value))
            revision['store_id'] = summary['id']
            summaries.append(summary)
    for path in sorted((root / 'treatments').glob('*/*-revision-*.json')):
        proposal = _read(path)
        if proposal.get('kind') in ('cave-treatment', 'isolated-cave-treatment'):
            records = _records(proposal)
            known_critique_ids.update(record['id'] for record in records if record['id'].startswith('cave-critique-'))
            for revision in proposal.get('revision_history', []):
                identifier = revision.get('critique_id') or revision.get('source_critique_id')
                if identifier:
                    critique_references.setdefault(identifier, []).append(str(path))
            summaries.append(store.save('cave-plan', proposal, {'scene_id': proposal['id'],
                'revision': proposal['revision_number'], 'source_path': str(path),
                'basis': 'retained proposal; may be superseded or never rendered'}, records))
    unavailable = [{'id': identifier, 'status': 'historical_record_not_retained', 'confidence': 'unknown',
                    'reason': 'An intermediate critique ID was emitted before its full result was archived.',
                    'referenced_from': paths, 'interpretation': 'Do not infer historical clearance from this ID.'}
                   for identifier, paths in sorted(critique_references.items()) if identifier not in known_critique_ids]
    if unavailable:
        summaries.append(store.save('cave-history-note', {'unavailable_records': unavailable}, {
            'unavailable_historical_critique_count': len(unavailable),
            'current_measured_clearance_affected': False}, unavailable))
    manifest['geometry_id'] = geometry['id']
    manifest['base_render_result'] = str(baseline_path)
    manifest['title'] = 'Goldmine cave: three authored treatments'
    manifest['description'] = ('One unchanged Blizzard cave, three limited palettes, purposeful clusters, '
                               'protected movement space, and two inspected revision cycles.')
    manifest['analysis_description'] = (
        'The cave spans about 106 × 65 × 28 yards. Five WMO visibility groups contain a winding entrance approach '
        'and a terminal chamber candidate. Floor surfaces, portals, ledges and sightlines are measured; '
        'native traversal and prop collision remain unverified in this isolated scene.')
    manifest['geometry_summary'] = geometry['summary']
    manifest['coordinate_contract'] = geometry['coordinate_system']
    manifest['limits'] = geometry['limits'] + geometry['unknowns']
    manifest['analysis_evidence'] = {'store_id': analysis['id'], 'geometry_path': str(geometry_path),
                                     'camera_path': str(camera_path), 'interpretation_path': str(interpretation_path)}
    for reference in manifest.get('references', []):
        if reference.get('render_result'):
            _verified_render(root, reference['render_result'])
    final_manifest = root / 'final-manifest.json'
    atomic_json(final_manifest, manifest)
    gallery = build_gallery(manifest, root / 'Cave-Lab.html')
    comparison = _comparison(manifest, root / 'Final-Comparison.png')
    store.export_index()
    receipt = {'geometry_id': geometry['id'], 'analysis_store_id': analysis['id'],
               'gallery': gallery['path'], 'manifest': str(final_manifest),
               'store_artifacts': [{'id': row['id'], 'kind': row['kind']} for row in summaries],
               'comparison': comparison,
               'publication_allowed': False, 'terrain_generated': False}
    overview = {'geometry_id': geometry['id'], 'analysis_store_id': analysis['id'],
                'cave': geometry['source']['member_path'],
                'dimensions_yards': geometry['bounds_server']['dimensions_yards'],
                'gallery': gallery['path'], 'comparison': comparison['path'], 'reference_caves': len(reference_links),
                'treatments': [{'name': treatment['name'], 'revision': treatment['revisions'][-1]['revision'],
                    'store_id': treatment['revisions'][-1]['store_id']}
                    for treatment in manifest['treatments']],
                'native_navigation': 'unverified', 'original_cave_unchanged': True,
                'publication_allowed': False, 'terrain_generated': False,
                'unavailable_historical_critique_count': len(unavailable)}
    atomic_json(root / 'overview.json', overview)
    receipt['overview_path'] = str(root / 'overview.json')
    receipt['overview_sha256'] = _digest(root / 'overview.json')
    atomic_json(root / 'package-receipt.json', receipt)
    return receipt
