#!/usr/bin/env python3
"""Run the scenario observer's Gazebo subscription lifecycle in separate processes."""
import argparse
import json
from pathlib import Path
import signal
import subprocess
import sys
import time


def child():
    from gz.transport13 import Node
    from gz.msgs10.pose_v_pb2 import Pose_V
    from gz.msgs10.double_pb2 import Double
    from gz.msgs10.double_v_pb2 import Double_V
    from gz.msgs10.contacts_pb2 import Contacts

    node = Node()
    observed = set()
    subscriptions = [
        (Pose_V, '/world/throw_world/pose/info'),
        (Double, '/phase6/released'),
        (Double_V, '/phase2c/diagnostics'),
        (Contacts, '/phase2c/contacts'),
    ]
    for kind, topic in subscriptions:
        if not node.subscribe(kind, topic, lambda _, t=topic: observed.add(t)):
            raise RuntimeError('Subscribe failed for '+topic)
    deadline = time.monotonic() + 2
    while subscriptions[0][1] not in observed and time.monotonic() < deadline:
        time.sleep(.01)
    print(json.dumps(dict(received=sorted(observed))), flush=True)
    for _, topic in subscriptions:
        node.unsubscribe(topic)
    return int(subscriptions[0][1] not in observed)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--repetitions', type=int, default=20)
    args = parser.parse_args()
    if args.repetitions < 1:
        parser.error('Expected at least one repetition')
    failed = False
    with args.output.open('x') as output:
        for index in range(args.repetitions):
            try:
                result = subprocess.run([sys.executable, '-X', 'faulthandler', __file__, '--child'],
                                        capture_output=True, text=True, timeout=5)
                row = dict(index=index, returncode=result.returncode, timeout=False,
                           signal=signal.Signals(-result.returncode).name if result.returncode < 0 else None,
                           stdout=result.stdout, stderr=result.stderr)
                failed |= result.returncode != 0
            except subprocess.TimeoutExpired:
                failed = True
                row = dict(index=index, returncode=None, timeout=True)
            output.write(json.dumps(row)+'\n')
    return int(failed)


if __name__ == '__main__':
    raise SystemExit(child() if sys.argv[1:] == ['--child'] else main())
