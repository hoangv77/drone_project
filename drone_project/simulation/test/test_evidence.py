from pathlib import Path
import sys
import unittest
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from readiness import ground_checks
from evidence import ReadinessDwell, StartupReadiness, SourceProgress, command_log_evidence, final_outcome, ground_evidence


class EvidenceTests(unittest.TestCase):
    def test_native_calibration_transient_restarts_startup_dwell(self):
        dwell = ReadinessDwell()
        # Early readiness (8 s), calibration failure (11–16 s), convergence.
        for tick in range(80, 260):
            t = tick / 10
            self.assertFalse(dwell.observe(not 11 <= t < 16, t))
        self.assertTrue(dwell.observe(True, 26.0))

    def test_missing_observation_and_false_readiness_restart_dwell(self):
        for discontinuity in ('gap', 'failure', 'clock_regression'):
            dwell = ReadinessDwell(1)
            for t in (0, .2, .4, .6, .8):
                self.assertFalse(dwell.observe(True, t))
            if discontinuity == 'gap':
                self.assertFalse(dwell.observe(True, 1.4))
            elif discontinuity == 'failure':
                self.assertFalse(dwell.observe(False, .9))
                self.assertFalse(dwell.observe(True, 1.0))
            else:
                self.assertFalse(dwell.observe(True, .7))

    def test_readiness_reports_first_prerequisite_and_resets_after_success(self):
        readiness = StartupReadiness(seconds=0.5)
        self.assertFalse(readiness.observe(0, [('pose', False), ('status', False)]))
        self.assertFalse(readiness.observe(.1, [('pose', True), ('status', False)]))
        self.assertFalse(readiness.observe(.2, [('pose', True), ('status', True)]))
        self.assertFalse(readiness.observe(.5, [('pose', True), ('status', True)]))
        self.assertTrue(readiness.observe(.8, [('pose', True), ('status', True)]))
        self.assertFalse(readiness.observe(.9, [('pose', True), ('status', False)]))
        self.assertFalse(readiness.observe(1.0, [('pose', True), ('status', True)]))
        self.assertFalse(readiness.observe(1.6, [('pose', True), ('status', True)]))
        self.assertEqual([(e['reason'], e['dwell_reset']) for e in readiness.events],
                         [('pose', False), ('status', False), ('ready', False),
                          ('status', True), ('ready', False), ('ready', True)])

    def test_readiness_records_secondary_prerequisite_and_native_query_expiry(self):
        freshness = SourceProgress(limit=1.2)
        self.assertTrue(freshness.observe(1_000_000_000, 1_100_000_000, 2.0))
        self.assertFalse(freshness.observe(1_000_000_000, 1_200_000_000, 2.1))
        readiness = StartupReadiness()
        readiness.observe(3.0, [('pose', False), ('native', freshness.fresh(3.0))],
                          sources={'query_ns': freshness.watermark})
        readiness.observe(3.2, [('pose', False), ('native', freshness.fresh(3.2))],
                          sources={'query_ns': freshness.watermark})
        self.assertEqual([event['reason'] for event in readiness.events], ['pose', 'pose'])
        self.assertTrue(readiness.events[0]['checks']['native'])
        self.assertFalse(readiness.events[1]['checks']['native'])
        self.assertEqual(readiness.events[1]['sources']['query_ns'], 1_000_000_000)

    def test_qualified_dwell_is_invalid_after_writer_replacement_or_loss(self):
        readiness = StartupReadiness(seconds=.25)
        for now in (0, .1, .2, .3):
            qualified = readiness.observe(now, [('source_fresh', True)], writers={'safety': 'first'})
        self.assertTrue(qualified)
        self.assertFalse(readiness.observe(.31, [('source_fresh', True)], writers={'safety': 'second'}))
        self.assertTrue(readiness.events[-1]['dwell_reset'])
        self.assertEqual(readiness.events[-1]['dwell_elapsed_s'], 0)
        self.assertFalse(readiness.observe(.32, [('source_fresh', False)], writers={'safety': None}))

    def test_ground_checks_require_coherent_native_estimator_and_safety_signals(self):
        drone = SimpleNamespace(pre_flight_checks_pass=True, land_detected_fresh=True, landed=True,
            armed=False, local_position_fresh=True, position_valid=True, local_position_invalid=False,
            local_velocity_invalid=False, command_pending=False)
        safety = SimpleNamespace(telemetry_healthy=True, position_healthy=True, gnss_healthy=True,
                                 battery_healthy=True, landed=True, px4_failsafe_active=False)
        self.assertTrue(all(passed for _, passed in ground_checks(drone, safety)))
        for source, field, value, reason in (
                (drone, 'armed', True, 'ground_state_unconfirmed'),
                (drone, 'pre_flight_checks_pass', False, 'native_preflight_checks_failed'),
                (drone, 'local_velocity_invalid', True, 'estimator_invalid'),
                (safety, 'landed', False, 'safety_ground_unconfirmed'),
                (safety, 'gnss_healthy', False, 'sensors_unhealthy')):
            before = getattr(source, field)
            setattr(source, field, value)
            self.assertFalse(dict(ground_checks(drone, safety))[reason])
            setattr(source, field, before)

    def test_latched_stabilization_cannot_hide_later_failure(self):
        self.assertEqual(final_outcome('FAULT', False, 'stabilized'), 'fault')
        self.assertEqual(final_outcome('ABORTED', False, 'stabilized'), 'aborted')
        self.assertEqual(final_outcome('RECOVERY', False, 'stabilized'), 'recovery')
        self.assertEqual(final_outcome('STANDBY', True, 'stabilized'), 'stabilized')
        self.assertEqual(final_outcome('STANDBY', False, 'error'), 'error')

    def setUp(self):
        self.request = '[throw_launch_manager]: Command requested kind=0 mode=LAND recovery=true\n'
        self.response = ('[throw_launch_manager]: Command result request=4 kind=0 result=0 '
                         'success=true accepted=true ack=0 fresh=true armed=true mode=LAND\n')

    def test_land_ack_and_later_land_status_required(self):
        self.assertTrue(command_log_evidence(self.request + self.response)['complete'])
        for old, new in [('ack=0', 'ack=255'), ('ack=0', 'ack=5'),
                         ('accepted=true', 'accepted=false'), ('success=true', 'success=false'),
                         ('fresh=true', 'fresh=false'), ('mode=LAND', 'mode=LOITER'),
                         ('result=0', 'result=4'), ('result=0', 'result=5'),
                         ('result=0', 'result=6')]:
            with self.subTest(change=new):
                self.assertFalse(command_log_evidence(self.request + self.response.replace(old,new))['complete'])
        self.assertFalse(command_log_evidence('')['complete'])
        self.assertFalse(command_log_evidence(self.request)['complete'])
        self.assertFalse(command_log_evidence(self.response)['complete'])

    def test_progress_and_retry_do_not_reuse_evidence(self):
        result = command_log_evidence(self.request + self.response + self.request)
        self.assertTrue(result['commands'][0]['confirmed'])
        self.assertFalse(result['commands'][1]['confirmed'])
        self.assertFalse(result['complete'])
        for log in [self.request + self.response + self.request + self.response,
                    self.request + self.request + self.response,
                    self.request + self.response + self.response]:
            self.assertFalse(command_log_evidence(log)['complete'])

    def test_arm_disarm_and_preflight_status(self):
        for kind, armed in [(1, True), (2, False), (3, False)]:
            request = f'Command requested kind={kind} mode= recovery=false\n'
            response = (f'Command result request=1 kind={kind} result=0 success=true accepted=true '
                        f'ack=0 fresh=true armed={str(armed).lower()} mode=LOITER\n')
            self.assertTrue(command_log_evidence(request + response)['complete'])
            if kind != 3:
                response = response.replace(f'armed={str(armed).lower()}', f'armed={str(not armed).lower()}')
                self.assertFalse(command_log_evidence(request + response)['complete'])

    def test_malformed_or_contradictory_command_observation_invalidates_window(self):
        for log in (self.request + self.response.replace('mode=LAND', 'mode=LAND mode=LOITER'),
                    self.request + self.response + 'Command result request=4 kind=0 result=4 success=false\n',
                    self.request + self.response + 'Command requested kind=0 mode=LAND\n',
                    self.request + self.response + self.response.replace('fresh=true', 'fresh=false'),
                    self.request + self.response.replace('armed=true', 'armed=false armed=true'),
                    self.request + self.response + 'Command result\n',
                    self.request.rstrip() + ' ' + self.request + self.response):
            with self.subTest(log=log):
                result = command_log_evidence(log)
                self.assertFalse(result['complete'])
                self.assertFalse(result['log_integrity'])

    def test_impact_is_latched_after_pose_loss(self):
        samples = [dict(t=t, sim_t=t, z=z) for t,z in [(0.,1.), (.2,.5), (.4,.01)]]
        result = ground_evidence(samples, .1, 10.)
        self.assertTrue(result['prohibited_impact'])
        self.assertFalse(result['ground_truth_coverage'])
        self.assertAlmostEqual(result['release_to_ground_contact_sim_s'], .3)

    def test_contact_free_requires_complete_advancing_truth(self):
        samples = [dict(t=t, sim_t=t, z=1.) for t in (0., .2, .4)]
        self.assertIs(ground_evidence(samples, .1, .5)['prohibited_impact'], False)
        for series, release, now in [([], .1, .5), (samples, .1, 10.),
                                     (samples[1:], .1, .5),
                                     (samples, -.1, .5),
                                     ([samples[0], samples[-1] | {'sim_t': 1.}], .1, .5),
                                     ([samples[0], samples[0]], .0, .1),
                                     (samples + [dict(t=.45, sim_t=.45, z=float('nan'))], .1, .5)]:
            self.assertIsNone(ground_evidence(series, release, now)['prohibited_impact'])

    def test_stamp_progress_and_source_age(self):
        lease = SourceProgress()
        self.assertFalse(lease.fresh(0))
        self.assertTrue(lease.observe(1000000000, 1100000000, 10.))
        self.assertTrue(lease.fresh(10.))
        for stamp in (1000000000, 900000000, 1200000000, 0):
            self.assertFalse(lease.observe(stamp, 1100000000, 10.3))
        self.assertFalse(lease.fresh(10.5))
        self.assertFalse(lease.observe(1100000000, 2000000000, 10.6))
        self.assertFalse(lease.fresh(9.))


if __name__ == '__main__': unittest.main()
