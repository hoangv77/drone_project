"""Read-only providers, pure diagnostic interpretation and durable evidence.

No ROS imports here. None of these providers opens a serial port or sends a
flight command. Missing host interfaces in LXD remain unknown.
"""
from dataclasses import dataclass
from datetime import datetime, timezone
import json
import math
import os
from pathlib import Path
import re
import stat
import subprocess
import tempfile
import time

OK, WARN, ERROR, UNKNOWN = range(4)  # diagnostic_msgs DiagnosticStatus levels


@dataclass(frozen=True)
class Sample:
    value: object
    monotonic: float
    wall: float
    source: str
    error: str = ''


@dataclass(frozen=True)
class Thresholds:
    temperature_warn_c: float = 75.0
    temperature_error_c: float = 85.0
    battery_warn_fraction: float = 0.30
    battery_error_fraction: float = 0.10
    os_max_age_s: float = 3.0
    telemetry_timeout_s: float = 0.5

    def __post_init__(self):
        values = vars(self)
        if not all(isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) for v in values.values()):
            raise ValueError('Diagnostic thresholds must be finite numbers')
        if not 0 < self.temperature_warn_c < self.temperature_error_c <= 110:
            raise ValueError('Require 0 < temperature_warn_c < temperature_error_c <= 110')
        if not 0 < self.battery_error_fraction < self.battery_warn_fraction <= 1:
            raise ValueError('Require 0 < battery_error_fraction < battery_warn_fraction <= 1')
        if not 0.1 <= self.os_max_age_s <= 60 or not 0.1 <= self.telemetry_timeout_s <= 2:
            raise ValueError('Invalid freshness thresholds')


class OSProvider:
    def __init__(self, temperature_path='/sys/class/thermal/thermal_zone0/temp',
                 boot_path='/proc/sys/kernel/random/boot_id', vcgencmd='/usr/bin/vcgencmd',
                 read=None, run=None, clock=time.monotonic, wall=time.time,
                 device_stat=os.stat, access=os.access):
        self.temperature_path, self.boot_path, self.vcgencmd = temperature_path, boot_path, vcgencmd
        self.read = read or (lambda path: Path(path).read_text())
        self.run = run or subprocess.run
        self.clock, self.wall, self.device_stat, self.access = clock, wall, device_stat, access

    def measure(self, source, collect):
        try:
            value = collect()
            return Sample(value, self.clock(), self.wall(), source)
        except (OSError, ValueError, subprocess.SubprocessError) as error:
            return Sample(None, self.clock(), self.wall(), source, str(error))

    def temperature(self):
        value = float(self.read(self.temperature_path)) / 1000
        if not math.isfinite(value) or not -40 <= value <= 150:
            raise ValueError('Invalid temperature reading')
        return value

    def throttled(self):
        output = self.run([self.vcgencmd, 'get_throttled'], capture_output=True,
                          text=True, timeout=0.5, check=True).stdout.strip()
        if not re.fullmatch(r'throttled=0x[0-9a-fA-F]{1,8}', output):
            raise ValueError('Malformed get_throttled output')
        return int(output.split('=')[1], 16)

    def boot_id(self):
        value = self.read(self.boot_path).strip()
        if not re.fullmatch(r'[0-9a-fA-F]{8}(-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}', value):
            raise ValueError('Invalid boot ID')
        return value.lower()

    def serial(self, device):
        if not device:
            raise ValueError('No serial device configured (or transport is not serial)')
        try:
            mode = self.device_stat(device).st_mode
        except FileNotFoundError:
            return 'missing'
        if not stat.S_ISCHR(mode):
            return 'not a character device'
        if not self.access(device, os.R_OK | os.W_OK):
            return 'permission denied'
        return 'present and accessible; link not verified'

    def collect(self, device=''):
        return {
            'temperature': self.measure(self.temperature_path, self.temperature),
            'throttled': self.measure(self.vcgencmd + ' get_throttled', self.throttled),
            'boot_id': self.measure(self.boot_path, self.boot_id),
            'serial': self.measure(device or 'unconfigured', lambda: self.serial(device)),
        }


def row(name, level, message, **values):
    return dict(name='hardware/' + name, level=level, message=message, values=values)


def interpret(samples, now, thresholds=Thresholds()):
    result = []
    def sample(name):
        item = samples.get(name)
        if item is None:
            return None, dict(source='unavailable', age_s=None, observed_wall=None)
        age = now - item.monotonic
        details = dict(source=item.source, age_s=age, observed_wall=item.wall, error=item.error)
        if item.value is None or not math.isfinite(age) or not 0 <= age <= thresholds.os_max_age_s:
            return None, details
        return item.value, details
    value, details = sample('temperature')
    level = UNKNOWN if value is None else (ERROR if value >= thresholds.temperature_error_c else
                                            WARN if value >= thresholds.temperature_warn_c else OK)
    result.append(row('cpu_temperature', level, 'Temperature unknown/stale' if value is None else 'CPU temperature', celsius=value, **details))
    value, details = sample('throttled')
    for name, current, history in [('undervoltage', 1, 1 << 16), ('frequency_capped', 2, 1 << 17),
                                   ('throttled', 4, 1 << 18), ('soft_temperature_limit', 8, 1 << 19)]:
        level = UNKNOWN if value is None else ERROR if value & current else WARN if value & history else OK
        message = 'Unknown/stale' if value is None else 'Active' if value & current else 'Occurred since boot' if value & history else 'Not reported by firmware'
        result.append(row(name, level, message, raw_bits=value, **details))
    value, details = sample('serial')
    result.append(row('serial', UNKNOWN if value is None else OK if value.startswith('present') else ERROR,
                      value or 'Serial availability unknown', **details))
    # No supported normalized fields or validated rail sensor are present.
    for name in ('fc_5v_rail', 'esc_temperature', 'esc_rpm', 'esc_current', 'imu_disagreement'):
        result.append(row(name, UNKNOWN, 'Unavailable: no validated telemetry contract', source='unsupported'))
    return result


class Telemetry:
    def __init__(self, thresholds=Thresholds()):
        self.thresholds = thresholds
        self.state = None
        self.received = self.advanced = None
        self.source_ns = None

    def receive(self, state, now, wall):
        stamp = state.last_update_time
        source = stamp.sec * 1000000000 + stamp.nanosec
        # Require a plausible system-time source and monotonic source progress.
        valid = (stamp.sec > 0 and 0 <= stamp.nanosec < 1000000000 and
                 0 <= wall - source / 1e9 <= self.thresholds.telemetry_timeout_s)
        self.received = now
        if valid and (self.source_ns is None or source > self.source_ns):
            self.state, self.advanced, self.source_ns = state, now, source
        else:
            self.state = None

    def diagnostics(self, now, wall, publishers):
        timeout = self.thresholds.telemetry_timeout_s
        fresh = (self.state is not None and self.advanced is not None and self.source_ns is not None and
                 0 <= now - self.advanced <= timeout and 0 <= wall - self.source_ns / 1e9 <= timeout and publishers == 1)
        details = dict(source='/drone/state', receive_age_s=None if self.received is None else now-self.received,
                       source_wall=None if self.source_ns is None else self.source_ns / 1e9, publishers=publishers)
        result = [row('dds', OK if fresh else ERROR if self.received is not None else UNKNOWN,
                      'Fresh unique normalized state' if fresh else 'Missing/stale/ambiguous state communication', **details)]
        state = self.state
        result.append(row('px4_link', UNKNOWN if not fresh else OK if state.status_fresh and state.failsafe_flags_fresh else ERROR,
                          'PX4 status/flags fresh' if fresh and state.status_fresh and state.failsafe_flags_fresh else 'PX4 telemetry unavailable/stale', **details))
        def group(name, available, failed, message, warned=False, **measurements):
            result.append(row(name, UNKNOWN if not fresh or not available else ERROR if failed else WARN if warned else OK,
                              message if fresh and available else 'Unavailable/stale', **details, **measurements))
        battery_known = bool(state and state.battery_fresh and math.isfinite(state.battery_remaining) and 0 <= state.battery_remaining <= 1)
        group('battery', battery_known, bool(state and (state.battery_warning != 0 or
              (state.failsafe_flags_fresh and (state.battery_unhealthy or state.battery_low_remaining_time or state.failsafe_battery_warning != 0)) or
              (battery_known and state.battery_remaining <= self.thresholds.battery_error_fraction))), 'PX4 reported battery status',
              warned=battery_known and state.battery_remaining <= self.thresholds.battery_warn_fraction,
              remaining_fraction=state.battery_remaining if battery_known else None,
              reported_warning=state.battery_warning if state and state.battery_fresh else None)
        group('estimator', bool(state and state.failsafe_flags_fresh), bool(state and
              (state.local_position_invalid or state.local_velocity_invalid or state.global_position_invalid or state.home_position_invalid)), 'PX4 reported estimate validity',
              flags={name: getattr(state, name) for name in ('local_position_invalid', 'local_velocity_invalid',
                     'global_position_invalid', 'home_position_invalid')} if fresh and state.failsafe_flags_fresh else None)
        group('sensor_fault', bool(state and state.failsafe_flags_fresh), bool(state and state.critical_failure), 'PX4 aggregate critical failure (sensor attribution unavailable)',
              critical_failure=state.critical_failure if fresh and state.failsafe_flags_fresh else None)
        group('preflight', bool(state and state.status_fresh), bool(state and
              (not state.pre_flight_checks_pass or state.failsafe)), 'PX4 reported preflight/failsafe state')
        return result


class Evidence:
    """Atomic latest snapshot plus bounded rotating JSONL history, fsynced.

    A nonblocking lock enforces one writer per configured directory. Boot changes are evidence
    of a new kernel epoch, never proof that power loss caused the reboot.
    """
    def __init__(self, directory, boot_id, max_bytes=2 * 1024 * 1024):
        self.directory = Path(directory)
        self.directory.mkdir(parents=True, exist_ok=True)
        import fcntl
        self.lock = (self.directory / 'writer.lock').open('a')
        try:
            fcntl.flock(self.lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            self.lock.close()
            raise
        self.latest = self.directory / 'latest.json'
        self.history = self.directory / 'events.jsonl'
        self.max_bytes = max_bytes
        self.boot_id = boot_id
        self.startup = True
        self.signature = None
        self.last_write = None
        self.start_event = 'first observation; previous boot unknown'
        try:
            previous = json.loads(self.latest.read_text())
            old = previous['boot_id']
            self.start_event = ('boot changed; cause unknown' if old and boot_id and old != boot_id else
                                'service restarted in same boot' if old and old == boot_id else 'boot identity unavailable')
        except FileNotFoundError:
            pass
        except (ValueError, KeyError, TypeError):
            self.start_event = 'previous evidence invalid; boot continuity unknown'

    def close(self):
        self.lock.close()

    def sync_dir(self):
        fd = os.open(self.directory, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)

    def record(self, statuses, wall, monotonic):
        signature = [(s['name'], s['level'], s['message']) for s in statuses]
        if not self.startup and signature == self.signature and self.last_write is not None and 0 <= monotonic-self.last_write < 60:
            return
        record = dict(version=1, boot_id=self.boot_id, wall_utc=datetime.fromtimestamp(wall, timezone.utc).isoformat(),
                      monotonic=monotonic, event=self.start_event if self.startup else 'change/heartbeat', statuses=statuses)
        text = json.dumps(record, allow_nan=False, sort_keys=True) + '\n'
        if self.history.exists() and self.history.stat().st_size + len(text.encode()) > self.max_bytes:
            os.replace(self.history, self.directory / 'events.previous.jsonl')
        with self.history.open('a') as file:
            file.write(text)
            file.flush()
            os.fsync(file.fileno())
        temporary = None
        try:
            with tempfile.NamedTemporaryFile(mode='w', dir=self.directory, delete=False) as file:
                temporary = Path(file.name)
                file.write(text)
                file.flush()
                os.fsync(file.fileno())
            os.replace(temporary, self.latest)
            self.sync_dir()
        finally:
            if temporary is not None:
                temporary.unlink(missing_ok=True)
        self.startup, self.signature, self.last_write = False, signature, monotonic


class HealthObserver:
    """Attach diagnostics to the existing onboard graph-guard ROS node."""
    def __init__(self, node, config):
        from diagnostic_msgs.msg import DiagnosticArray
        from px4_interface_node.msg import DroneState
        from rclpy.qos import QoSProfile, ReliabilityPolicy
        allowed = {'thresholds', 'temperature_path', 'evidence_directory', 'vcgencmd', 'boot_id_path'}
        if set(config) - allowed:
            raise ValueError('Unknown hardware health configuration key')
        self.node = node
        self.thresholds = Thresholds(**config.get('thresholds', {}))
        self.provider = OSProvider(temperature_path=config.get('temperature_path', '/sys/class/thermal/thermal_zone0/temp'),
                                   vcgencmd=config.get('vcgencmd', '/usr/bin/vcgencmd'),
                                   boot_path=config.get('boot_id_path', '/proc/sys/kernel/random/boot_id'))
        self.telemetry = Telemetry(self.thresholds)
        self.publisher = node.create_publisher(DiagnosticArray, '/diagnostics', 10)
        self.subscription = node.create_subscription(DroneState, '/drone/state',
            lambda message: self.telemetry.receive(message, time.monotonic(), time.time()),
            QoSProfile(depth=1, reliability=ReliabilityPolicy.BEST_EFFORT))
        self.evidence = None
        self.evidence_error = ''
        boot = self.provider.measure(self.provider.boot_path, self.provider.boot_id)
        try:
            self.evidence = Evidence(config.get('evidence_directory', '/var/lib/drone-runtime/health'), boot.value)
        except OSError as error:
            self.evidence_error = str(error)
        self.boot_status = row('boot_continuity', WARN if self.evidence else UNKNOWN,
                               self.evidence.start_event if self.evidence else 'Evidence unavailable; reboot detection unknown',
                               boot_id=boot.value, source=boot.source, observed_wall=boot.wall)

    def close(self):
        if self.evidence is not None:
            self.evidence.close()

    def tick(self):
        from diagnostic_msgs.msg import DiagnosticArray, DiagnosticStatus, KeyValue
        device = os.environ.get('PX4_SERIAL_DEVICE', '') if os.environ.get('PX4_TRANSPORT') in ('serial', 'usb') else ''
        samples = self.provider.collect(device)
        now, wall = time.monotonic(), time.time()
        statuses = interpret(samples, now, self.thresholds)
        statuses.extend(self.telemetry.diagnostics(now, wall, self.node.count_publishers('/drone/state')))
        statuses.append(self.boot_status)
        try:
            if self.evidence is not None:
                self.evidence.record(statuses, wall, now)
                self.evidence_error = ''
        except (OSError, ValueError) as error:
            self.evidence_error = str(error)
        statuses.append(row('evidence', ERROR if self.evidence_error else OK,
                            self.evidence_error or 'Persistent evidence available'))
        output = DiagnosticArray()
        output.header.stamp = self.node.get_clock().now().to_msg()
        for entry in statuses:
            item = DiagnosticStatus(name=entry['name'], level=bytes([entry['level']]), message=entry['message'], hardware_id='cm5/px4-unconfirmed')
            item.values = [KeyValue(key=key, value=json.dumps(value, allow_nan=False)) for key, value in entry['values'].items()]
            output.status.append(item)
        self.publisher.publish(output)
