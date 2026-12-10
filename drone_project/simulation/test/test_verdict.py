from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from verdict import evaluate, suite_record


def evidence():
    return dict(terminal_mission_fresh=True, terminal_command_pending=False,
                terminal_failsafe=False, ground_truth_coverage=True,
                command_evidence={'complete': True})


class VerdictTests(unittest.TestCase):
    def test_nominal(self):
        self.assertTrue(evaluate(dict(scenario='valid', execution_ok=True, outcome='stabilized',
                                     release_sim_time_s=2.0, native_detected=True, final_armed=True,
                                     final_landed=False, final_mode='LOITER', ground_truth_stable=True,
                                     trajectory_verified=True, prohibited_impact=False,
                                     terminal_telemetry_fresh=True, **evidence()))['passed'])

    def test_ground_recovery_cannot_pass_when_native_terminal_evidence_times_out(self):
        report = dict(scenario='launch_timeout', execution_ok=True, outcome='aborted',
                      release_sim_time_s=None, native_detected=False, final_armed=False,
                      final_landed=True, prohibited_impact=False, terminal_telemetry_fresh=True,
                      terminal_native_required=True, **evidence())
        for state in (False, None):
            self.assertFalse(evaluate(dict(report, terminal_native_verified=state))['passed'])
        self.assertTrue(evaluate(dict(report, terminal_native_verified=True))['passed'])

    def test_read_only_diagnostics_cannot_hide_contact_or_missing_coverage(self):
        report=dict(scenario='valid',execution_ok=True,outcome='stabilized',
                    release_sim_time_s=2.,native_detected=True,final_armed=True,
                    final_landed=False,final_mode='LOITER',ground_truth_stable=True,
                    trajectory_verified=True,prohibited_impact=False,
                    terminal_telemetry_fresh=True,diagnostics_required=True,
                    contact_sensor_observed=True,
                    diagnostics_coverage=True,actual_contact_after_release=False,**evidence())
        self.assertTrue(evaluate(report)['passed'])
        for change in ({'diagnostics_coverage':False},{'actual_contact_after_release':True},
                       {'contact_sensor_observed':False},
                       {'diagnostics_required':False,'actual_contact_after_release':True}):
            self.assertFalse(evaluate(dict(report,**change))['passed'])
        unsupported=dict(report,outcome='unsupported',launch_refused=True,policy_refusal_verified=True)
        self.assertFalse(evaluate(unsupported)['passed'],'A policy refusal is not a successful flight')

    def test_recovery_and_rejection(self):
        for case, outcome, release in [('expected_rejection', 'rejected', None),
                                       ('below_threshold', 'aborted', 2.0),
                                       ('operator_abort', 'aborted', None)]:
            report = dict(scenario=case, execution_ok=True, outcome=outcome, native_detected=False,
                          release_sim_time_s=release, final_armed=False, final_landed=True,
                          prohibited_impact=False, terminal_telemetry_fresh=True, **evidence())
            self.assertTrue(evaluate(report)['passed'])
            for fault in ({'outcome': 'fault', 'final_armed': True}, {'prohibited_impact': True},
                          {'terminal_telemetry_fresh': None}, {'final_landed': False},
                          {'execution_ok': False}, {'release_sim_time_s': 'invalid'},
                          {'terminal_mission_fresh': False}, {'terminal_command_pending': True},
                          {'terminal_failsafe': True}, {'ground_truth_coverage': False},
                          {'command_evidence': None}, {'command_evidence': {'complete': False}}):
                with self.subTest(case=case, fault=fault):
                    self.assertFalse(evaluate(dict(report, **fault))['passed'])
            self.assertFalse(suite_record(case, 1, report)['passed'])

    def test_malformed_and_audited_outcomes_fail(self):
        for value in (None, [], {}, {'scenario': []}, {'scenario': 'valid', 'outcome': 'stabilized'}):
            self.assertFalse(evaluate(value)['passed'])
        for case in ('below_threshold', 'unfavorable_orientation', 'unfavorable_orientation'):
            report = dict(scenario=case, execution_ok=True, outcome='fault', final_armed=True,
                          final_landed=case == 'below_threshold', release_sim_time_s=2.0,
                          native_detected=case != 'below_threshold', terminal_telemetry_fresh=True,
                          prohibited_impact=case != 'below_threshold')
            self.assertFalse(suite_record(case, 0, report)['passed'])

    def test_unsafe_reasons_survive_execution_failure(self):
        verdict = evaluate(dict(scenario='unfavorable_orientation', execution_ok=False,
                                outcome='fault', final_armed=True, prohibited_impact=True))
        self.assertIn('Armed terminal FAULT', verdict['failures'])
        self.assertTrue(any('Ground contact' in reason for reason in verdict['failures']))
        self.assertTrue(any('acknowledgments' in reason for reason in verdict['failures']))

    def test_nominal_missing_evidence_and_suite_identity(self):
        report = dict(scenario='valid', execution_ok=True, outcome='stabilized',
                      release_sim_time_s=2.0, native_detected=True, final_armed=True,
                      final_landed=False, final_mode='LOITER', ground_truth_stable=True,
                      trajectory_verified=True, prohibited_impact=False,
                      terminal_telemetry_fresh=True, **evidence())
        for key in evidence():
            missing = report.copy(); del missing[key]
            self.assertFalse(evaluate(missing)['passed'], key)
        self.assertFalse(suite_record('operator_abort', 0, report)['passed'])
        self.assertFalse(suite_record('valid', 1, report)['passed'])
        self.assertTrue(suite_record('valid', 0, report)['passed'])
