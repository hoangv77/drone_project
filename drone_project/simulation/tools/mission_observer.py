#!/usr/bin/env python3
"""Replay a trusted, receive-only MAVLink capture as mission observations."""
import argparse
import json
import math
from pathlib import Path

# The pinned PX4 uses custom AUTO mode with these submode values.
AUTO = 4
AUTO_MODES = {3: 'HOLD', 4: 'MISSION', 5: 'RTL', 6: 'LAND'}
MISSION_STATES = {2: 'not_started', 3: 'active', 4: 'paused', 5: 'complete'}


def seconds(value):
    return type(value) in (int, float) and math.isfinite(value) and value >= 0


class MissionObserver:
    """One approved capture session and one vehicle/component pair."""

    def __init__(self, session, system, component, *, max_age, mission_timeout):
        if (not session or any(type(v) is not int or not 1 <= v <= 255 for v in (system, component))
                or any(not seconds(v) or v == 0 for v in (max_age, mission_timeout))):
            raise ValueError('Expected a session, nonzero MAVLink IDs and positive finite time budgets')
        self.session = session
        self.source = (system, component)
        self.max_age = max_age
        self.mission_timeout = mission_timeout
        self._last_index = self._last_packet = self._last_rx = self._now = None
        self._plan = self._total = self._started = self._completed = None
        self._clear_observations()

    def _clear_observations(self):
        self._current = self._reached = self._heartbeat = self._land = self._handoff = None

    def _advance(self, now):
        if not seconds(now) or (self._now is not None and now < self._now):
            raise ValueError('Observation time must be finite and monotonic')
        self._now = now

    def _fresh(self, sample):
        return sample is not None and 0 <= self._now - sample[0] < self.max_age

    def observe(self, frame, *, session, index, received_s, now):
        """Return an ingestion status. Only the capture owner supplies session and receipt time."""
        self._advance(now)
        if session != self.session or (frame.get_srcSystem(), frame.get_srcComponent()) != self.source:
            return 'source_mismatch'
        if (type(index) is not int or index < 0 or (self._last_index is not None and index <= self._last_index)
                or not seconds(received_s) or not 0 <= now - received_s < self.max_age
                or (self._last_rx is not None and received_s < self._last_rx)):
            return 'stale_or_reordered'
        packet = frame.get_seq()
        delta = 1 if self._last_packet is None else (packet - self._last_packet) % 256
        if delta == 0 or delta > 127:
            return 'duplicate_or_reordered_packet'
        if (delta != 1 or (self._last_rx is not None and received_s - self._last_rx >= self.max_age)
                or (self._last_index is not None and index != self._last_index + 1)):
            self._clear_observations()
        self._last_index, self._last_packet, self._last_rx = index, packet, received_s

        kind = frame.get_type()
        if kind == 'MISSION_CURRENT':
            self._observe_current(frame, received_s)
        elif kind == 'MISSION_ITEM_REACHED':
            # The wire event has neither plan ID nor source time. Keep it unbound.
            self._reached = (received_s, frame.seq)
        elif kind == 'HEARTBEAT':
            self._observe_heartbeat(frame, received_s)
        elif kind == 'EXTENDED_SYS_STATE':
            self._land = (received_s, frame.landed_state)
        return 'observed'

    def _observe_current(self, frame, received_s):
        plan = getattr(frame, 'mission_id', 0)
        total = getattr(frame, 'total', 0)
        state = getattr(frame, 'mission_state', 0)
        mission_mode = getattr(frame, 'mission_mode', 0)
        if not (plan and 0 < total < 65535 and 0 <= frame.seq <= total and state in MISSION_STATES):
            self._current = None
            self._completed = None
            return
        previous = self._current if self._fresh(self._current) else None
        if self._plan != plan:
            self._plan, self._total = plan, total
            self._started = self._completed = self._reached = self._handoff = None
            previous = None
        elif self._total != total:
            # A count change with the same opaque ID is inconsistent.
            self._current = self._completed = None
            return
        prior_seq = previous[2] if previous else frame.seq
        progression = ('repeat' if previous and frame.seq == prior_seq else
                       'advance' if frame.seq == prior_seq + 1 else
                       'jump' if frame.seq > prior_seq else
                       'backward' if frame.seq < prior_seq else 'first')
        if state in (3, 4) and self._started is None:
            self._started = received_s
        if state == 5:
            if self._completed is None:
                self._completed = received_s
        else:
            self._completed = None
        self._current = (received_s, total, frame.seq, state, progression, mission_mode)

    def _observe_heartbeat(self, frame, received_s):
        # MAV_AUTOPILOT_PX4=12, MAV_MODE_FLAG_CUSTOM_MODE_ENABLED=1, SAFETY_ARMED=128.
        mode = None
        if frame.autopilot == 12 and frame.base_mode & 1:
            mode = (AUTO_MODES.get(frame.custom_mode >> 24, 'OTHER')
                    if (frame.custom_mode >> 16) & 255 == AUTO else 'OTHER')
        if mode in ('RTL', 'LAND'):
            if not self._fresh(self._heartbeat) or self._heartbeat[1] != mode or self._handoff is None:
                self._handoff = received_s
        else:
            self._handoff = None
        armed = bool(frame.base_mode & 128) if frame.autopilot == 12 else None
        self._heartbeat = (received_s, mode, armed)

    def snapshot(self, now):
        self._advance(now)
        mode, armed = self._heartbeat[1:] if self._fresh(self._heartbeat) else (None, None)
        reached = self._reached[1] if self._fresh(self._reached) else None
        landed = self._land[1] if self._fresh(self._land) else None
        observed_ground = (self._handoff is not None and mode in ('RTL', 'LAND')
                           and armed is False and landed == 1 and self._land[0] > self._handoff)
        deadline = self._started + self.mission_timeout if self._started is not None else math.inf
        timed_out = now >= deadline and (self._completed is None or self._completed >= deadline)
        plan = total = seq = progression = None
        status = 'unknown' if self._plan is None or self._current is None else 'observation_lost'
        if self._fresh(self._current):
            _, total, seq, state, progression, mission_mode = self._current
            plan = self._plan
            status = MISSION_STATES[state]
            if ((status == 'active' and (mode != 'MISSION' or mission_mode != 1))
                    or (status == 'paused' and (mode not in ('HOLD', 'RTL', 'OTHER') or mission_mode != 2))):
                status = 'mode_unconfirmed'
        if timed_out:
            status = 'timed_out'
        return dict(session=self.session, source=self.source, plan_id=plan, total=total, seq=seq,
                    progression=progression, mission_status=status, unbound_reached_seq=reached,
                    px4_mode=mode, return_cause='unknown' if mode == 'RTL' else None,
                    landing_mode_observed=mode == 'LAND', landed_disarmed_observed=observed_ground)


def decode_frame(decoder, raw):
    frame = decoder.decode(raw)
    # The pinned pymavlink wheel's common dialect stops at mission_mode.
    # The pinned PX4 MAVLink 2 dialect appends the little-endian mission ID
    # at offset 6. Extension fields share the message CRC and may omit trailing zeros.
    if raw[0] == 0xFD and frame.get_type() == 'MISSION_CURRENT':
        frame.mission_id = int.from_bytes(raw[16:10 + min(raw[1], 10)], 'little')
    return frame


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('capture', type=Path)
    parser.add_argument('--session', required=True)
    parser.add_argument('--system', type=int, required=True)
    parser.add_argument('--component', type=int, required=True)
    parser.add_argument('--max-age', type=float, required=True)
    parser.add_argument('--mission-timeout', type=float, required=True)
    parser.add_argument('--end-at', type=float)
    args = parser.parse_args()

    if not args.capture.is_file():
        parser.error('capture must be a regular file')

    from pymavlink.dialects.v20 import common
    from pymavlink.dialects.v20.common import MAVError

    observer = MissionObserver(args.session, args.system, args.component, max_age=args.max_age,
                               mission_timeout=args.mission_timeout)
    decoder = common.MAVLink(None)
    with args.capture.open() as capture:
        for line_number, line in enumerate(capture, 1):
            try:
                row = json.loads(line)
                frame = decode_frame(decoder, bytearray.fromhex(row['frame_hex']))
                now = row.get('observed_s', row['received_s'])
                ingestion = observer.observe(frame, session=row['session'], index=row['index'],
                                             received_s=row['received_s'], now=now)
                print(json.dumps(dict(line=line_number, ingestion=ingestion, **observer.snapshot(now))))
            except (ValueError, TypeError, KeyError, IndexError, MAVError) as error:
                parser.error(f'capture line {line_number}: {error}')
    if args.end_at is not None:
        print(json.dumps(observer.snapshot(args.end_at)))


if __name__ == '__main__':
    main()
