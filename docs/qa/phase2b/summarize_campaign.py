"""Read-only review summary; retain raw traces as the authoritative evidence."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import re


def changes(records, fields):
    result = []
    previous = None
    for row in records:
        values = {key: row.get(key) for key in fields}
        if values != previous:
            result.append({'t': row['t'], **values})
            previous = values
    return result


def ack_correlation(directory, acknowledgments):
    """Expose source timestamps relative to logged requests without accepting them."""
    requests = []
    pattern = re.compile(r'\[(\d+\.\d+)\] \[throw_launch_manager\]: Command requested kind=(\d+) mode=(\S*) recovery=(true|false)')
    for path in directory.glob('*-ros.log'):
        for line in path.read_text(errors='replace').splitlines():
            match = pattern.search(line)
            if match:
                seconds, fraction = match[1].split('.')
                wall_us = int(seconds)*1000000+int(fraction.ljust(9, '0')[:9])//1000
                requests.append({'request_wall_us': wall_us, 'kind': int(match[2]),
                                 'mode': match[3], 'recovery': match[4] == 'true'})
    for i, request in enumerate(requests):
        stop = requests[i+1]['request_wall_us'] if i+1 < len(requests) else request['request_wall_us']+9000000
        command = {0: 176, 1: 400, 2: 400, 3: 401}[request['kind']]
        request['nearby_wire_acks'] = [dict(ack, source_minus_logged_request_ms=(ack['timestamp']-request['request_wall_us'])/1000)
            for ack in acknowledgments if ack['command'] == command
            and request['request_wall_us']-500000 < ack['timestamp'] < min(stop, request['request_wall_us']+500000)]
    return requests


def summarize(campaign, analysis):
    decoded = json.loads(analysis.read_text())
    native_by_directory = {Path(row['directory']).name: row for row in decoded['trials']}
    trials = []
    omitted = {'records', 'ground_truth_records', 'wire_statuses', 'mission_records',
               'drone_records', 'safety_records', 'native_records'}
    for path in sorted(campaign.rglob('metrics.json')):
        data = json.loads(path.read_text())
        row = {'directory': path.parent.relative_to(campaign).as_posix(),
               'metrics_sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
               'metrics': {k: v for k, v in data.items() if k not in omitted},
               'mission_transitions': changes(data.get('mission_records', []), ['state', 'sequence', 'reason']),
               'mode_transitions': changes(data.get('drone_records', []), ['flight_mode', 'armed', 'landed']),
               'native_transitions': changes(data.get('native_records', []), ['armed', 'lockdown', 'kill', 'termination'])}
        row['ack_correlation'] = ack_correlation(path.parent, data.get('wire_acknowledgments', []))
        truth = data.get('ground_truth_records', [])
        row['truth_max_receipt_gap_s'] = max((b['t']-a['t'] for a, b in zip(truth, truth[1:])), default=None)
        row['native'] = []
        for native in native_by_directory[path.parent.name]['native']:
            n = {k: v for k, v in native.items() if k != 'samples'}
            tilts = []
            demands = []
            outputs = []
            for sample in native['samples']:
                attitude = sample.get('vehicle_attitude', {})
                if all(attitude.get(k) is not None for k in ('q[1]', 'q[2]')):
                    tilts.append(math.acos(max(-1, min(1, 1-2*(attitude['q[1]']**2+attitude['q[2]']**2)))))
                for topic, field, target in [('actuator_motors', 'control', demands),
                                              ('actuator_outputs', 'output', outputs)]:
                    values = sample.get(topic, {})
                    target.extend(values[f'{field}[{i}]'] for i in range(4)
                                  if values.get(f'{field}[{i}]') is not None)
            n['sampled_attitude_max_tilt_rad'] = max(tilts, default=None)
            n['sampled_motor_demand_range'] = [min(demands), max(demands)] if demands else None
            n['sampled_actuator_output_range'] = [min(outputs), max(outputs)] if outputs else None
            row['native'].append(n)
        trials.append(row)
    validation = json.loads((campaign/'validation.json').read_text())
    clocks = {p.stem: {k: v for k, v in json.loads(p.read_text()).items() if k != 'samples'}
              for p in campaign.glob('clock-*.json')}
    return {'campaign': str(campaign), 'validation': validation, 'clocks': clocks, 'trials': trials,
            'limits': 'Native timestamps, ROS receipt elapsed time and Gazebo simulated time remain separate. '
                      'Motor demand/output ranges are 0.2-second samples, not measured rotor thrust. '
                      'Pose-height contact is a proxy. Raw logs and ULogs are authoritative.'}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('campaign', type=Path)
    parser.add_argument('--analysis', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    args.output.write_text(json.dumps(summarize(args.campaign, args.analysis), indent=2)+'\n')
