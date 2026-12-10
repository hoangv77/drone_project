#!/usr/bin/env python3
"""Record wall/steady clock discontinuities without changing clock settings."""
import argparse
import json
from pathlib import Path
import time


def summarize(samples, start_mono, start_wall, requested):
    steps = [abs(s['wall_minus_steady_step_s']) for s in samples]
    changes = [abs(((s['wall_ns']-start_wall)-(s['monotonic_ns']-start_mono))/1e9)
               for s in samples]
    gaps = [(b['monotonic_ns']-a['monotonic_ns'])/1e9
            for a,b in zip([dict(monotonic_ns=start_mono)]+samples, samples)]
    return dict(duration_s=requested,
                observed_duration_s=(samples[-1]['monotonic_ns']-start_mono)/1e9 if samples else 0,
                samples=samples, maximum_absolute_step_s=max(steps, default=0),
                maximum_absolute_offset_change_s=max(changes, default=0),
                maximum_sampling_gap_s=max(gaps, default=0),
                monotonic_regressions=sum(g <= 0 for g in gaps),
                steps_above_adapter_50ms_limit=sum(s > .05 for s in steps),
                passed=bool(samples) and max(steps) <= .05 and max(changes) <= .05
                       and min(gaps) > 0 and max(gaps) <= .2)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seconds', type=float, default=60)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if not 0 < args.seconds <= 3600:
        parser.error('--seconds must be in (0, 3600]')
    start = previous_mono = time.monotonic_ns()
    start_wall = previous_wall = time.time_ns()
    samples = []
    diagnostic_clocks = {name: getattr(time, constant) for name, constant in (
        ('boottime_ns', 'CLOCK_BOOTTIME'), ('monotonic_raw_ns', 'CLOCK_MONOTONIC_RAW'),
        ('uptime_raw_ns', 'CLOCK_UPTIME_RAW')) if hasattr(time, constant)}
    try:
        while (time.monotonic_ns() - start) / 1e9 < args.seconds:
            time.sleep(.05)
            wall = time.time_ns(); mono = time.monotonic_ns()
            difference = ((wall - previous_wall) - (mono - previous_mono)) / 1e9
            samples.append(dict(elapsed_s=(mono-start)/1e9, wall_ns=wall, monotonic_ns=mono,
                                wall_minus_steady_step_s=difference,
                                **{name: time.clock_gettime_ns(clock)
                                   for name, clock in diagnostic_clocks.items()}))
            previous_wall = wall; previous_mono = mono
    except KeyboardInterrupt:
        pass  # The lab runner ends the continuous probe after the workload exits.
    report = summarize(samples, start, start_wall, args.seconds)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2)+'\n')
    print(json.dumps({k:v for k,v in report.items() if k != 'samples'}))
    return int(not report['passed'])


if __name__ == '__main__': raise SystemExit(main())
