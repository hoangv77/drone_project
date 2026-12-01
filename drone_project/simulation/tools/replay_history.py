#!/usr/bin/env python3
"""Replay historical metrics without inventing missing safety evidence."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import tarfile

from verdict import suite_record


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--source', type=Path, required=True, help='Preserved .phase6/sim directory')
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    trials = []
    with tarfile.open(args.output / 'historical_raw.tar.gz', 'w:gz') as archive:
        for path in sorted(args.source.glob('*-metrics.json')):
            raw = json.loads(path.read_text())
            if raw.get('outcome') != 'fault' or raw.get('final_armed') is not True:
                continue
            stem = path.name.removesuffix('-metrics.json')
            files = [path, args.source / (stem+'-ros.log'), args.source / (stem+'-sitl.log')]
            hashes = {}
            for source in files:
                if source.is_file():
                    hashes[source.name] = hashlib.sha256(source.read_bytes()).hexdigest()
                    archive.add(source, arcname=source.name)
            log = files[1].read_text() if files[1].exists() else ''
            lines = [s for s in log.splitlines() if re.search(r'Mission |Recovery command|Request .*command', s)]
            release = raw.get('release_sim_time_s')
            after = [s for s in raw.get('ground_truth_records', [])
                     if release is not None and s['sim_t'] >= release]
            hit = next((s for s in after if s['z'] < .05), None)
            # Original compact suites record zero exits for these trials. Keep
            # that provenance separate from fields absent in the raw metrics.
            record = suite_record(raw['scenario'], 0, raw)
            for field in ('records', 'ground_truth_records'):
                record.pop(field, None)
            record.update(source_file=path.name, source_sha256=hashes,
                          historical_exit_provenance='suite.json and orientation-repeat.json in source audit',
                          release_to_ground_contact_sim_s=None if hit is None else hit['sim_t']-release,
                          minimum_pose_z_m=min((s['z'] for s in after), default=None),
                          transition_and_command_log=lines)
            trials.append(record)
    (args.output / 'historical_replay.json').write_text(json.dumps(dict(
        source_directory=str(args.source), note='Historical replay; missing fields remain unknown. '
        'Ground contact uses z < 0.05 m, not a calibrated collision measurement.',
        trials=trials), indent=2)+'\n')
    print(f'Replayed {len(trials)} armed FAULTs: {sum(r["passed"] for r in trials)} passed')


if __name__ == '__main__': main()
