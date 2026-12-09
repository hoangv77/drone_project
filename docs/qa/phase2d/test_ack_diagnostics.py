"""Deterministic tests of offline log interpretation."""
import hashlib
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'phase2c'))
from analyze_ack_timing import adapter_trace, ignored_ack_predicates


class AckDiagnosticsTest(unittest.TestCase):
    fields = dict(request='1', publishers='1', command='176', expected='176',
                  target='42/190', expected_target='42/190', external='0', accepted='0',
                  stamp='110', fence='100', last_ack='90', receipt='120')

    def test_reports_all_evidenced_predicates(self):
        cases = [
            ({'stamp': '90'}, ['at_or_before_request_fence', 'at_or_before_last_ack']),
            ({'stamp': '100'}, ['at_or_before_request_fence']),
            ({'stamp': '121', 'target': '43/190'}, ['target_mismatch', 'future_at_adapter_receipt']),
            ({'publishers': '2', 'accepted': '1', 'external': '1', 'command': '400'},
             ['publisher_count', 'already_accepted', 'command_mismatch', 'external_ack']),
            ({'stamp': '120'}, []),
        ]
        for changes, expected in cases:
            with self.subTest(changes=changes):
                self.assertEqual(ignored_ack_predicates(self.fields | changes), expected)

    def test_missing_and_malformed_receipts_are_unknown(self):
        no_receipt = {key: value for key, value in self.fields.items() if key != 'receipt'}
        for fields in (no_receipt, self.fields | {'stamp': 'invalid'}, self.fields | {'target': '42'}):
            self.assertIsNone(ignored_ack_predicates(fields))

    def test_trace_attributes_predicates_to_adapter_line_and_digest(self):
        fields = ' '.join(f'{key}={value}' for key, value in (self.fields | {'stamp': '100'}).items())
        content = (f'Unrelated observer log\n[adapter] Command dispatch request=1\n'
                   f'[adapter] ACK ignored {fields}\n[adapter] ACK ignored {fields} stamp=110\n')
        with tempfile.TemporaryDirectory() as work:
            path = Path(work) / 'adapter.log'
            path.write_text(content)
            log, _, dispatches, ignored = adapter_trace(path)
        self.assertEqual(log['sha256'], hashlib.sha256(content.encode()).hexdigest())
        self.assertEqual(dispatches[0]['line'], 2)
        self.assertEqual(ignored[0]['line'], 3)
        self.assertEqual(ignored[0]['matched_predicates'], ['at_or_before_request_fence'])
        self.assertIsNone(ignored[1]['matched_predicates'])
