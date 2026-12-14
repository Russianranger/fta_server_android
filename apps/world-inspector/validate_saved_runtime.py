"""Refresh native measurements of a verified saved survey without deriving its terrain again."""

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path

from world_inspector.evidence_store import EvidenceStore
from world_inspector.region import describe_region
from world_inspector.region_semantics import interpret_region
from world_inspector.region_visual import render_region, render_static_preview
from world_inspector.runtime import RuntimeClient, validate_region_runtime


def refresh_runtime_analysis(report, evidence, client, actor=None):
    """Replace runtime conclusions while retaining historical static measurements."""
    previous_unknowns = set((report.get('runtime_validation') or {}).get('unknowns') or [])
    static_unknowns = {unknown for domain in ('terrain', 'occupancy', 'footprints')
                       for unknown in (report.get(domain) or {}).get('unknowns') or []}
    retained_unknowns = [unknown for unknown in report.get('unknowns') or []
                        if unknown not in previous_unknowns or unknown in static_unknowns]
    runtime = validate_region_runtime(report, evidence, client, actor=actor)
    report['runtime_validation'] = runtime
    report['runtime_verification'] = {
        'in_game_compared': False, 'full_zone_exploration_enabled': False,
        'native_paths_verified': any(row.get('native_detour_reachable') is True
                                     and row.get('validation_usable') is not False
                                     for row in runtime.get('paths') or []),
    }
    report['semantic_interpretations'] = interpret_region(report)
    report['unknowns'] = list(dict.fromkeys(retained_unknowns + runtime['unknowns']))
    report['description'] = describe_region(report)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report', required=True, help='Saved report.json containing persistence.snapshot_path')
    parser.add_argument('--runtime-dir', required=True)
    parser.add_argument('--output', required=True)
    parser.add_argument('--actor-kind', choices=('player', 'creature'))
    parser.add_argument('--actor-guid', type=int)
    args = parser.parse_args()
    header = json.loads(Path(args.report).read_text(encoding='utf-8'))
    snapshot_path = Path(header['persistence']['snapshot_path'])
    encoded = snapshot_path.read_bytes()
    if 'report-' + hashlib.sha256(encoded).hexdigest() != header['persistence']['report_id']:
        raise ValueError('saved snapshot checksum differs from its report ID')
    snapshot = json.loads(encoded)
    report, evidence = snapshot['report'], snapshot['evidence']
    changed = [row['id'] for row in report['source_manifest']
               if hashlib.sha256(Path(row['path']).read_bytes()).hexdigest() != row['sha256']]
    if changed:
        raise ValueError('measured source files changed; rerun the full region survey')
    output = Path(args.output).resolve()
    data_dir = Path(snapshot['data_dir']).resolve()
    if output == data_dir or data_dir in output.parents:
        raise ValueError('output must remain outside DataDir')
    output.mkdir(parents=True, exist_ok=True)
    actor = {'kind': args.actor_kind, 'guid': args.actor_guid} if args.actor_kind else None
    client = RuntimeClient(args.runtime_dir, data_dir, timeout=30)
    refresh_runtime_analysis(report, evidence, client, actor)
    report['generated_at'] = datetime.now(timezone.utc).isoformat()
    report['refresh_provenance'] = {
        'parent_report_id': header['persistence']['report_id'], 'static_evidence_rederived': False,
        'known_source_files_hash_verified': len(report['source_manifest']),
        'static_evidence': 'historical measured snapshot; matching known source hashes',
        'gameplay_evidence': 'historical; not a fresh database survey',
        'source_inventory_additions': 'not reindexed by this bounded runtime-only operation',
        'actor_phase': 'must match the saved query phase; mismatch remains unknown',
    }
    report['visual_diagnostics'] = render_region(report, evidence, output / 'diagnostic.html')
    store = EvidenceStore(data_dir, snapshot_path.parents[2])
    report['persistence'] = store.save(report, evidence)
    render_static_preview(report, evidence, output / 'diagnostic.png')
    # A separate report retains fresh results and the immutable parent survey identity.
    (output / 'report.json').write_text(json.dumps(report, indent=2, allow_nan=False) + '\n', encoding='utf-8')
    runtime = report['runtime_validation']
    counts = {key: {str(value): sum(row.get(key) is value for row in runtime['points'])
                   for value in (True, False, None)}
              for key in ('grid_loaded', 'geometry_confirmed', 'dynamic_blocked')}
    print(json.dumps({'report_id': report['persistence']['report_id'], 'runtime_status': runtime['status'],
                      'point_counts': counts, 'paths': [{key: row.get(key) for key in
                          ('id', 'runtime_reachable', 'actor_reachable', 'dynamic_blocked', 'evidence_id')}
                          for row in runtime['paths']],
                      'native_reason_counts': [{key: row[key] for key in ('id', 'reason', 'record_count')}
                                               for row in runtime['unknown_reason_counts']], 'output': str(output)}))


if __name__ == '__main__':
    main()
