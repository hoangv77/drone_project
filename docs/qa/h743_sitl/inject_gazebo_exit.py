#!/usr/bin/env python3
"""Deliberately stop only a Gazebo group owned by the exact named smoke run."""
import argparse
import json
import os
from pathlib import Path
import signal
import shlex
import time

p = argparse.ArgumentParser(description=__doc__)
p.add_argument('--smoke-output', type=Path, required=True)
a = p.parse_args()
deadline = time.monotonic()+30
while time.monotonic() < deadline:
    processes = []
    for entry in Path('/proc').glob('[0-9]*/cmdline'):
        try:
            argv = [v.decode() for v in entry.read_bytes().split(b'\0') if v]
            # Gazebo's Ruby launcher rewrites its process title into one field.
            if len(argv) == 1 and argv[0].startswith('gz sim '):
                argv = shlex.split(argv[0])
            processes.append((int(entry.parent.name), argv))
        except (OSError, UnicodeError):
            continue
    parents = [pid for pid, argv in processes if any(Path(v).name == 'baseline_smoke.py' for v in argv)
               and '--output' in argv and argv[argv.index('--output')+1] == str(a.smoke_output)]
    if len(parents) == 1:
        for pid, argv in processes:
            if not argv or Path(argv[0]).name != 'gz' or argv[1:4] != ['sim', '-r', '-s']:
                continue
            status = (Path('/proc')/str(pid)/'status').read_text()
            if f'PPid:\t{parents[0]}\n' not in status or os.getpgid(pid) != pid:
                continue
            record = dict(parent_pid=parents[0], pid=pid, argv=argv, signal='SIGTERM',
                          monotonic_ns=time.monotonic_ns(), wall_ns=time.time_ns())
            (a.smoke_output/'injected-exit.json').write_text(json.dumps(record, indent=2)+'\n')
            os.killpg(pid, signal.SIGTERM)
            print(json.dumps(record))
            raise SystemExit(0)
    time.sleep(.1)
raise SystemExit('Owned Gazebo child not found; no signal sent')
