import ast
import json
import math
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
from types import SimpleNamespace as NS
import unittest

CM5 = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(CM5))
from hardware_health import (OSProvider, Sample, Thresholds, Telemetry, Evidence,
                             interpret, OK, WARN, ERROR, UNKNOWN)

BOOT1 = '11111111-1111-1111-1111-111111111111'
BOOT2 = '22222222-2222-2222-2222-222222222222'


def state(wall=1000, **overrides):
    values = dict(last_update_time=NS(sec=int(wall), nanosec=int((wall % 1) * 1e9)),
                  status_fresh=True, failsafe_flags_fresh=True, battery_fresh=True,
                  battery_remaining=0.8, battery_warning=0, battery_unhealthy=False,
                  battery_low_remaining_time=False, failsafe_battery_warning=0,
                  local_position_invalid=False, local_velocity_invalid=False,
                  global_position_invalid=False, home_position_invalid=False,
                  critical_failure=False, pre_flight_checks_pass=True, failsafe=False)
    values.update(overrides)
    return NS(**values)


def levels(statuses):
    return {s['name'].removeprefix('hardware/'): s['level'] for s in statuses}


class ProviderTests(unittest.TestCase):
    def provider(self, **kwargs):
        defaults = dict(read=lambda path: BOOT1 if 'boot' in path else '55000',
                        run=lambda *args, **opts: NS(stdout='throttled=0x0'), clock=lambda: 10, wall=lambda: 1000,
                        device_stat=lambda path: NS(st_mode=stat.S_IFCHR), access=lambda *args: True)
        return OSProvider(**dict(defaults, **kwargs))

    def test_normal_and_explicit_unsupported(self):
        samples = self.provider().collect('/dev/selected')
        result = levels(interpret(samples, 10))
        self.assertEqual(samples['temperature'].value, 55)
        self.assertEqual(samples['boot_id'].value, BOOT1)
        for key in ['cpu_temperature', 'serial', 'undervoltage', 'throttled']:
            self.assertEqual(result[key], OK)
        for key in ['fc_5v_rail', 'imu_disagreement', 'esc_current', 'esc_rpm', 'esc_temperature']:
            self.assertEqual(result[key], UNKNOWN)

    def test_bitmask_current_and_historical(self):
        for bits, key, expected in [(1, 'undervoltage', ERROR), (4, 'throttled', ERROR),
                                    (8, 'soft_temperature_limit', ERROR), (2, 'frequency_capped', ERROR),
                                    (1<<16, 'undervoltage', WARN), (1<<18, 'throttled', WARN)]:
            with self.subTest(bits=bits):
                samples = self.provider(run=lambda *a, **kw: NS(stdout=f'throttled={hex(bits)}')).collect()
                self.assertEqual(levels(interpret(samples, 10))[key], expected)

    def test_missing_malformed_timeout_and_nonfinite_unknown(self):
        def fail(*args, **kwargs):
            raise PermissionError('container interface unavailable')
        for provider in [self.provider(read=fail, run=fail),
                         self.provider(read=lambda _: 'nan', run=lambda *a, **kw: NS(stdout='broken')),
                         self.provider(run=lambda *a, **kw: (_ for _ in ()).throw(subprocess.TimeoutExpired('query', .5)))]:
            result = levels(interpret(provider.collect(), 10))
            self.assertEqual(result['undervoltage'], UNKNOWN)
        result = self.provider(read=lambda _: 'nan').collect()
        self.assertEqual(levels(interpret(result, 10))['cpu_temperature'], UNKNOWN)

    def test_no_shell_and_bounded_query(self):
        calls = []
        def run(args, **kwargs):
            calls.append((args, kwargs))
            return NS(stdout='throttled=0x0')
        self.provider(run=run).collect()
        args, kwargs = calls[0]
        self.assertEqual(args, ['/usr/bin/vcgencmd', 'get_throttled'])
        self.assertNotIn('shell', kwargs)
        self.assertLessEqual(kwargs['timeout'], 0.5)

    def test_serial_missing_permissions_and_unconfigured(self):
        def missing(_):
            raise FileNotFoundError()
        result = levels(interpret(self.provider(device_stat=missing).collect('/dev/selected'), 10))
        self.assertEqual(result['serial'], ERROR)
        result = levels(interpret(self.provider(access=lambda *a: False).collect('/dev/selected'), 10))
        self.assertEqual(result['serial'], ERROR)
        self.assertEqual(levels(interpret(self.provider().collect(), 10))['serial'], UNKNOWN)

    def test_temperature_thresholds_and_stale_future_samples(self):
        for value, expected in [(74.9, OK), (75, WARN), (85, ERROR)]:
            samples = {'temperature': Sample(value, 10, 1000, 'mock')}
            self.assertEqual(levels(interpret(samples, 10))['cpu_temperature'], expected)
            for now in [9, 14]:
                self.assertEqual(levels(interpret(samples, now))['cpu_temperature'], UNKNOWN)

    def test_invalid_thresholds_rejected(self):
        for kwargs in [dict(temperature_warn_c=90), dict(temperature_error_c=float('nan')),
                       dict(telemetry_timeout_s=10), dict(os_max_age_s=0), dict(temperature_warn_c=True), dict(battery_warn_fraction=.05)]:
            with self.assertRaises(ValueError):
                Thresholds(**kwargs)


class TelemetryTests(unittest.TestCase):
    def test_normal_loss_and_publisher_ambiguity(self):
        t = Telemetry()
        self.assertEqual(levels(t.diagnostics(10, 1000, 0))['dds'], UNKNOWN)
        t.receive(state(), 10, 1000)
        current = levels(t.diagnostics(10, 1000, 1))
        for key in ['dds', 'px4_link', 'battery', 'estimator', 'sensor_fault']:
            self.assertEqual(current[key], OK)
        self.assertEqual(levels(t.diagnostics(11, 1001, 1))['dds'], ERROR)
        self.assertEqual(levels(t.diagnostics(10, 1000, 2))['battery'], UNKNOWN)

    def test_source_replay_future_backward_clock_and_missing_flags(self):
        for message in [state(999), state(1001), state(0)]:
            t = Telemetry()
            t.receive(message, 10, 1000)
            self.assertEqual(levels(t.diagnostics(10, 1000, 1))['battery'], UNKNOWN)
        t = Telemetry()
        t.receive(state(), 10, 1000)
        t.receive(state(), 10.1, 1000.1)
        self.assertEqual(levels(t.diagnostics(10.1, 1000.1, 1))['dds'], ERROR)
        t.receive(state(1001, failsafe_flags_fresh=False), 11, 1001)
        result = levels(t.diagnostics(11, 1001, 1))
        self.assertEqual(result['estimator'], UNKNOWN)
        self.assertEqual(result['px4_link'], ERROR)
        self.assertEqual(levels(t.diagnostics(11, 999, 1))['dds'], ERROR)

    def test_battery_unavailable_nan_and_reported_faults(self):
        for overrides, key, expected in [({'battery_fresh': False}, 'battery', UNKNOWN),
                                         ({'battery_remaining': math.nan}, 'battery', UNKNOWN),
                                         ({'battery_warning': 4}, 'battery', ERROR),
                                         ({'battery_remaining': 0.1}, 'battery', ERROR),
                                         ({'battery_remaining': 0.25}, 'battery', WARN),
                                         ({'local_position_invalid': True}, 'estimator', ERROR),
                                         ({'critical_failure': True}, 'sensor_fault', ERROR),
                                         ({'pre_flight_checks_pass': False}, 'preflight', ERROR)]:
            t = Telemetry()
            t.receive(state(**overrides), 10, 1000)
            self.assertEqual(levels(t.diagnostics(10, 1000, 1))[key], expected)


@unittest.skipUnless(sys.platform.startswith('linux'), 'durable Linux filesystem evidence')
class EvidenceTests(unittest.TestCase):
    def test_restart_and_boot_change_are_distinct_cause_unknown(self):
        with tempfile.TemporaryDirectory() as directory:
            first = Evidence(directory, BOOT1)
            self.assertIn('previous boot unknown', first.start_event)
            first.record([], 1000, 10)
            first.close()
            second = Evidence(directory, BOOT1)
            self.assertIn('same boot', second.start_event)
            second.record([], 1001, 11)
            second.close()
            third = Evidence(directory, BOOT2)
            self.assertEqual(third.start_event, 'boot changed; cause unknown')
            third.record([], 1002, 1)
            data = json.loads((Path(directory) / 'latest.json').read_text())
            self.assertEqual(data['boot_id'], BOOT2)
            self.assertEqual(len((Path(directory) / 'events.jsonl').read_text().splitlines()), 3)
            third.close()

    def test_changes_heartbeat_rotation_and_corrupt_evidence(self):
        with tempfile.TemporaryDirectory() as directory:
            e = Evidence(directory, BOOT1, max_bytes=256)
            e.record([], 1000, 10)
            e.record([], 1001, 11)
            self.assertEqual(len(e.history.read_text().splitlines()), 1)
            e.record([], 1061, 71)
            self.assertTrue((Path(directory) / 'events.previous.jsonl').exists())
            e.latest.write_text('invalid')
            e.close()
            invalid = Evidence(directory, BOOT1)
            self.assertIn('invalid', invalid.start_event)
            invalid.close()

    def test_concurrent_evidence_writer_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            e = Evidence(directory, BOOT1)
            try:
                with self.assertRaises(BlockingIOError):
                    Evidence(directory, BOOT1)
            finally:
                e.close()

    def test_storage_failure_not_silently_healthy(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as directory:
            e = Evidence(directory, BOOT1)
            e.record([], 1000, 10)
            before = e.latest.read_text()
            with patch('hardware_health.os.fsync', side_effect=OSError('disk full')):
                with self.assertRaises(OSError):
                    e.record([], 1061, 71)
            self.assertEqual(e.latest.read_text(), before)
            e.close()


class NonActuationTests(unittest.TestCase):
    def test_observer_has_only_diagnostic_publisher_no_clients(self):
        tree = ast.parse((CM5 / 'hardware_health.py').read_text())
        attributes = [n.func.attr for n in ast.walk(tree) if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)]
        self.assertNotIn('create_client', attributes)
        self.assertNotIn('create_service', attributes)
        self.assertEqual(attributes.count('create_publisher'), 1)
        self.assertNotIn('/fmu/in/', (CM5 / 'hardware_health.py').read_text())
