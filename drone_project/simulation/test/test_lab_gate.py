import json
from pathlib import Path
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from run_lab_validation import current_target_coverage, qualified_workload_clock, record_trial_qualification, workload_cpus


class LabGateTests(unittest.TestCase):
    def test_clock_probe_cpu_is_excluded_from_workload(self):
        self.assertEqual(workload_cpus({2, 3, 8}, 8), [2, 3])
        for allowed, monitor in (({2}, 2), ({2, 3}, 1)):
            with self.assertRaises(ValueError):
                workload_cpus(allowed, monitor)

    def test_monitor_must_cover_workload_end(self):
        clock = dict(passed=True, observed_duration_s=90,
                     samples=[dict(monotonic_ns=100000000000)])
        self.assertTrue(qualified_workload_clock(clock, True, 100050000000))
        self.assertFalse(qualified_workload_clock(clock, False, 100050000000))
        self.assertFalse(qualified_workload_clock(clock, True, 101000000000))

    def test_short_failed_or_missing_clock_cannot_qualify(self):
        base = dict(passed=True, observed_duration_s=90,
                    samples=[dict(monotonic_ns=100000000000)])
        for change in ({'passed': False}, {'observed_duration_s': 59}, {'samples': []}):
            self.assertFalse(qualified_workload_clock(dict(base, **change), True, 100000000000))

    def test_individual_pass_requires_qualified_clock_and_partial_file_is_retained(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'sitl.json'
            report = dict(workload_clock_passed=False, environment_validated=False,
                          phases={'simulation-unit': 0})
            path.write_text('{"trials":[{"passed":true}]}')
            record_trial_qualification(path, report)
            trial, = json.loads(path.read_text())['trials']
            self.assertTrue(trial['passed'])
            self.assertFalse(trial['qualified_passed'])
            self.assertFalse(trial['workload_clock_qualified'])
            path.write_text('{"trials":')
            record_trial_qualification(path, report)
            self.assertEqual(path.read_text(), '{"trials":')

    def test_only_current_passed_ctest_markers_count(self):
        with tempfile.TemporaryDirectory() as tmp:
            build = Path(tmp); testing = build/'package'/'Testing'
            testing.mkdir(parents=True); (testing/'TAG').write_text('current\nExperimental\n')
            for tag, name, status in [('old', 'old_target', 'passed'),
                                       ('current', 'current_target', 'passed')]:
                directory = testing/tag; directory.mkdir()
                root = ET.Element('Site'); group = ET.SubElement(root, 'Testing')
                test = ET.SubElement(group, 'Test', Status=status)
                ET.SubElement(test, 'Value').text = 'QA_TARGET '+json.dumps({'test':name})
                ET.ElementTree(root).write(directory/'Test.xml')
            self.assertEqual(set(current_target_coverage(build)), {'current_target'})
            path = testing/'current'/'Test.xml'; root = ET.parse(path)
            next(root.getroot().iter('Test')).set('Status', 'failed'); root.write(path)
            self.assertEqual(current_target_coverage(build), {})
