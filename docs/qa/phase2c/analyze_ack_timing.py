"""Analyze retained ACK traces without accepting or correlating wire messages."""
import argparse
import hashlib
import json
from pathlib import Path
import re


REQUEST = re.compile(r'\[(\d+)\.(\d+)\] \[throw_launch_manager\]: Command requested kind=(\d+) mode=(\S*)')
ACK_NUMERIC_FIELDS = ('request', 'publishers', 'command', 'expected', 'external', 'accepted',
                      'stamp', 'fence', 'last_ack', 'receipt')


def ignored_ack_predicates(fields):
    """List every evidenced rejection predicate, or None for incomplete records."""
    try:
        values = {key: int(fields[key]) for key in ACK_NUMERIC_FIELDS}
        targets = [tuple(int(part) for part in fields[key].split('/'))
                   for key in ('target', 'expected_target')]
    except (KeyError, ValueError):
        return None
    if (any(value < 0 for value in values.values())
            or any(len(target) != 2 or not 0 <= target[0] <= 255 or not 0 <= target[1] <= component_max
                   for target, component_max in zip(targets, (65535, 255)))
            or any(values[key] not in (0, 1) for key in ('external', 'accepted'))):
        return None
    checks = (
        ('publisher_count', values['publishers'] != 1),
        ('already_accepted', bool(values['accepted'])),
        ('command_mismatch', values['command'] != values['expected']),
        ('target_mismatch', targets[0] != targets[1]),
        ('external_ack', bool(values['external'])),
        ('at_or_before_request_fence', values['stamp'] <= values['fence']),
        ('at_or_before_last_ack', values['stamp'] <= values['last_ack']),
        ('future_at_adapter_receipt', values['stamp'] > values['receipt']),
    )
    return [name for name, failed in checks if failed]


def trace_fields(line, label):
    pairs = [part.split('=', 1) for part in line.split(label, 1)[1].split() if '=' in part]
    fields = dict(pairs)
    return fields, len(fields) == len(pairs)


def adapter_lifecycle(lines):
    observations, terminals = [], []
    for number, line in enumerate(lines, 1):
        for label, records in (('ACK observed ', observations), ('Command terminal ', terminals)):
            if label in line:
                fields, unique = trace_fields(line, label)
                records.append(dict(fields, line=number, field_names_unique=unique))
    return dict(adapter_ack_observations=observations, adapter_terminals=terminals)


def adapter_trace(path):
    content = path.read_bytes()
    log = {'path': str(path), 'sha256': hashlib.sha256(content).hexdigest()}
    dispatches, ignored = [], []
    lines = content.decode(errors='replace').splitlines()
    for number, line in enumerate(lines, 1):
        for label, records in (('Command dispatch ', dispatches), ('ACK ignored ', ignored)):
            if label not in line:
                continue
            fields, unique = trace_fields(line, label)
            record = dict(fields, line=number)
            if label == 'ACK ignored ':
                record['matched_predicates'] = ignored_ack_predicates(fields) if unique else None
            records.append(record)
    return log, lines, dispatches, ignored


def campaign_rows(campaign):
    for path in sorted(campaign.rglob('metrics.json')):
        content = path.read_bytes()
        data = json.loads(content)
        requests, dispatches, ignored, logs = [], [], [], []
        lifecycle = dict(adapter_ack_observations=[], adapter_terminals=[])
        for path_log in sorted(path.parent.glob('*ros.log')):
            log, lines, dispatch, ignored_ack = adapter_trace(path_log)
            logs.append(log)
            for key, records in adapter_lifecycle(lines).items():
                lifecycle[key].extend(dict(record, log=log['path']) for record in records)
            dispatches.extend(dict(row, log=log['path']) for row in dispatch)
            ignored.extend(dict(row, log=log['path']) for row in ignored_ack)
            for line in lines:
                match = REQUEST.search(line)
                if not match:
                    continue
                wall = int(match[1]) * 1_000_000 + int(match[2].ljust(9, '0')[:9]) // 1000
                command = {0: 176, 1: 400, 2: 400, 3: 401}[int(match[3])]
                nearby = [dict(ack, source_minus_logged_request_ms=(ack['timestamp'] - wall) / 1000)
                          for ack in data['wire_acknowledgments'] if ack['command'] == command
                          and ack['target_system'] == 1 and ack['target_component'] == 191
                          and abs(ack['timestamp'] - wall) < 500_000]
                requests.append(dict(kind=int(match[3]), mode=match[4],
                                     logged_wall_us=wall, nearby_ACKs=nearby))
        yield dict(scenario=data['scenario'], metrics=str(path),
                   sha256=hashlib.sha256(content).hexdigest(),
                   command_results=data['command_evidence'], requests=requests, adapter_logs=logs,
                   adapter_dispatches=dispatches, adapter_ignored_ACKs=ignored, **lifecycle)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('campaign', type=Path, nargs='?')
    parser.add_argument('--adapter-log', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if (args.campaign is None) == (args.adapter_log is None):
        parser.error('choose either a campaign directory or --adapter-log')
    result = dict(limit='Diagnostic only. Nearby wire ACKs have no transaction ID. '
                        'Missing adapter trace fields leave predicates unknown.')
    if args.adapter_log:
        log, lines, dispatches, ignored = adapter_trace(args.adapter_log)
        result.update(adapter_log=log, adapter_dispatches=dispatches, adapter_ignored_ACKs=ignored,
                      **adapter_lifecycle(lines))
    else:
        result['trials'] = list(campaign_rows(args.campaign))
    with args.output.open('x') as output:
        json.dump(result, output, indent=2)
        output.write('\n')


if __name__ == '__main__':
    main()
