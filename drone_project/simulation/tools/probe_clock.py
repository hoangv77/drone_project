#!/usr/bin/env python3
"""Record wall/steady clock discontinuities without changing clock settings."""
import argparse
import json
from pathlib import Path
import time


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seconds', type=float, default=60)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if not 0 < args.seconds <= 300:
        parser.error('--seconds must be in (0, 300]')
    start = previous_mono = time.monotonic_ns()
    previous_wall = time.time_ns()
    samples = []
    while (time.monotonic_ns() - start) / 1e9 < args.seconds:
        time.sleep(.05)
        wall = time.time_ns(); mono = time.monotonic_ns()
        difference = ((wall - previous_wall) - (mono - previous_mono)) / 1e9
        samples.append(dict(elapsed_s=(mono-start)/1e9, wall_ns=wall, monotonic_ns=mono,
                            wall_minus_steady_step_s=difference))
        previous_wall = wall; previous_mono = mono
    report = dict(duration_s=args.seconds, samples=samples,
                  maximum_absolute_step_s=max(abs(s['wall_minus_steady_step_s']) for s in samples),
                  steps_above_adapter_50ms_limit=sum(abs(s['wall_minus_steady_step_s']) > .05 for s in samples))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2)+'\n')
    print(json.dumps({k:v for k,v in report.items() if k != 'samples'}))
    return int(report['steps_above_adapter_50ms_limit'] > 0)


if __name__ == '__main__': raise SystemExit(main())
