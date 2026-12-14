#!/usr/bin/env python3
"""Observe the pinned POSIX SITL clock through the read-only uORB listener."""
import argparse
import json
from pathlib import Path
import re
import subprocess
import time

STAMP = re.compile(r'^\s*timestamp:\s*(\d+)\s+\((\d+)\.(\d{6}) seconds ago\)', re.M)
FIELDS = ('source_protocol', 'remote_timestamp', 'observed_offset', 'estimated_offset', 'round_trip_time')


def clock_interval(output, wall_before_ns, wall_after_ns, steady_before_ns, steady_after_ns):
    """Bound Agent-minus-native at the listener's HRT read, with a shared guest realtime clock."""
    clocks = (wall_before_ns, wall_after_ns, steady_before_ns, steady_after_ns)
    if any(type(t) is not int or t < 0 for t in clocks):
        raise ValueError('Expected nonnegative integer clock brackets')
    elapsed = steady_after_ns - steady_before_ns
    if elapsed <= 0 or wall_after_ns < wall_before_ns or abs((wall_after_ns - wall_before_ns) - elapsed) > 50_000_000:
        raise ValueError('Clock discontinuity during query')
    matches = list(STAMP.finditer(output))
    if len(matches) != 1 or len(re.findall(r'^\s*timestamp:', output, re.M)) != 1:
        raise ValueError('No native timestamp and six-digit age')
    stamp, seconds, fraction = map(int, matches[0].groups())
    age_us = seconds * 1_000_000 + fraction
    if stamp == 0 or age_us >= 2_000_000:
        raise ValueError('No recent native timesync sample')
    values = {}
    for name in FIELDS:
        fields = re.findall(r'^\s*' + name + r':[ \t]*(-?\d+)[ \t]*$', output, re.M)
        if len(fields) != 1 or len(re.findall(r'^\s*' + name + ':', output, re.M)) != 1:
            raise ValueError('Missing, malformed or duplicate ' + name)
        values[name] = int(fields[0])
    if values['source_protocol'] != 2 or values['remote_timestamp'] <= 0:
        raise ValueError('Expected a DDS timesync observation')
    if values['round_trip_time'] < 0:
        raise ValueError('Negative round trip time')
    # The pinned printer converts the integer age to float seconds, then
    # prints six decimals. Below 2 seconds the total rounding is under 2 us.
    native_us = stamp + age_us
    low_us = wall_before_ns // 1000 - native_us - 2
    high_us = (wall_after_ns + 999) // 1000 - native_us + 2
    estimate_us = -values['estimated_offset']
    return dict(values, mapping_scope='pointwise_listener_read_only',
                query_elapsed_ns=elapsed, sample_native_us=stamp, sample_age_us=age_us, native_read_us=native_us,
                offset_interval_us=[low_us, high_us],
                estimate_error_interval_us=[estimate_us - high_us, estimate_us - low_us])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--px4-bin', required=True, type=Path)
    parser.add_argument('--instance', default=0, type=int)
    parser.add_argument('--samples', default=60, type=int)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    binary = args.px4_bin.resolve()
    if binary.parent.name != 'px4_sitl_default' or not (binary/'px4-listener').is_file():
        parser.error('Expected the pinned SITL build bin directory')
    if args.samples < 1 or args.instance < 0:
        parser.error('Expected a positive sample count and nonnegative instance')
    observed = 0
    with args.output.open('x') as handle:
        for _ in range(args.samples):
            before_steady, before_wall = time.monotonic_ns(), time.time_ns()
            try:
                query = subprocess.run([str(binary/'px4-listener'), 'timesync_status', '-i',
                                        str(args.instance), '-n', '1'],
                                       capture_output=True, text=True, timeout=2)
            except subprocess.TimeoutExpired:
                handle.write(json.dumps(dict(wall_before_ns=before_wall, steady_before_ns=before_steady,
                                             error='Native listener timed out'))+'\n')
                continue
            after_wall, after_steady = time.time_ns(), time.monotonic_ns()
            row = dict(wall_before_ns=before_wall, wall_after_ns=after_wall,
                       steady_before_ns=before_steady, steady_after_ns=after_steady,
                       listener_returncode=query.returncode, native=query.stdout, stderr=query.stderr)
            try:
                if query.returncode:
                    raise ValueError('Native listener failed')
                row['measurement'] = clock_interval(query.stdout, before_wall, after_wall,
                                                   before_steady, after_steady)
                observed += 1
            except ValueError as error:
                row['error'] = str(error)
            handle.write(json.dumps(row)+'\n')
            time.sleep(.2)
    return int(observed == 0)


if __name__ == '__main__':
    raise SystemExit(main())
