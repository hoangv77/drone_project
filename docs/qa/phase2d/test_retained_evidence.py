"""Replay retained failures without starting SITL or changing its verdict."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[3]
QA = ROOT / 'docs/qa'
sys.path.insert(0, str(QA / 'phase2c'))
sys.path.insert(0, str(ROOT / 'drone_project/simulation/tools'))
from analyze_ack_timing import adapter_trace
from verdict import evaluate


class RetainedEvidenceTest(unittest.TestCase):
    def test_bound_adapter_log_reproduces_the_signed_fence_delta(self):
        log = QA / 'phase2c/evidence/adapter-trace-contract/test_flight_mode.log'
        meta, _, dispatches, ignored = adapter_trace(log)
        self.assertEqual(meta['sha256'], '1de966d2d129b783a7aa8956d88bb1c96b490b28aeb96263ac1e40e917f56eb9')
        self.assertEqual((len(dispatches), len(ignored)), (44, 11))
        row = next(row for row in ignored if row['request'] == '80')
        self.assertEqual(int(row['stamp']) - int(row['fence']), -80_000)
        self.assertEqual(row['matched_predicates'], ['at_or_before_request_fence'])

    def test_clock_replay_preserves_existing_output(self):
        with tempfile.TemporaryDirectory() as work:
            output = Path(work) / 'clock.json'
            command = [sys.executable, str(QA / 'phase2c/clock_replay.py'), '--output', str(output)]
            subprocess.run(command, cwd=ROOT, capture_output=True, check=True)
            before = output.read_bytes()
            self.assertEqual(json.loads(before)['recovery_ACK_source_minus_request_ms'],
                             [-80.662, -79.948, -79.348])
            repeat = subprocess.run(command, cwd=ROOT, capture_output=True)
            self.assertNotEqual(repeat.returncode, 0)
            self.assertIn(b'FileExistsError', repeat.stderr)
            self.assertEqual(output.read_bytes(), before)

    def test_incomplete_readiness_and_adverse_recovery_still_fail(self):
        phase2c = json.loads((QA / 'phase2c/evidence/final-qualified/sitl.json').read_bytes())
        nominal = next(trial for trial in phase2c['trials'] if trial['scenario'] == 'valid')
        self.assertIsNone(nominal['startup_qualified_at_s'])
        self.assertIn('Execution incomplete', evaluate(nominal)['failures'])
        self.assertFalse(evaluate(nominal)['passed'])

        source = (QA / 'phase2b/evidence/campaign2-review.json').read_bytes()
        self.assertEqual(hashlib.sha256(source).hexdigest(),
                         'a4d57b3fceea6996697d93bf97137046110be23e4ccc935d3cbe32863624c478')
        trials = {trial['metrics']['scenario']: trial['metrics'] for trial in json.loads(source)['trials']}
        adverse = evaluate(trials['unfavorable_orientation'])
        self.assertFalse(adverse['passed'])
        self.assertIn('Armed terminal FAULT', adverse['failures'])
        self.assertTrue(trials['unfavorable_orientation']['prohibited_impact'])
        below = evaluate(trials['below_threshold'])
        self.assertFalse(below['passed'])
        self.assertIn('Command acknowledgments/state transitions not verified', below['failures'])
