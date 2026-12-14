"""Read-only SITL evidence checks. These never authorize aircraft commands."""
import math
import re


def finite(value):
    return type(value) in (int, float) and math.isfinite(value)


def final_outcome(state_name, succeeded, fallback):
    """A later terminal failure overrides an earlier stabilization observation."""
    if state_name in ('FAULT', 'ABORTED'):
        return state_name.lower()
    if state_name == 'STANDBY' and succeeded:
        return 'stabilized'
    return state_name.lower() if fallback == 'stabilized' else fallback


def ground_evidence(samples, release_sim_time, now):
    """Conservative pose-height contact proxy, not a calibrated impact sensor.

    Retain an observed contact even if the stream subsequently disappears.
    An absence of contact needs continuous, advancing, recent observations.
    """
    # Startup gaps before release do not invalidate later airborne coverage.
    if release_sim_time is not None:
        before = [i for i,s in enumerate(samples) if isinstance(s, dict)
                  and finite(s.get('sim_t')) and s['sim_t'] <= release_sim_time]
        samples = samples[before[-1]:] if before else samples
    valid = all(isinstance(s, dict) and all(finite(s.get(k)) for k in ('t', 'sim_t', 'z'))
                for s in samples)
    ordered = valid and len(samples) >= 2 and all(
        0 < b['sim_t'] - a['sim_t'] <= 0.5 and 0 <= b['t'] - a['t'] <= 0.5
        for a, b in zip(samples, samples[1:]))
    after = [s for s in samples if isinstance(s, dict) and finite(s.get('sim_t'))
             and (release_sim_time is None or s['sim_t'] >= release_sim_time)]
    contacts = [s for s in after if finite(s.get('z')) and s['z'] < 0.05]
    covered = bool(ordered and 0 <= now - samples[-1]['t'] < 0.5 and after)
    if release_sim_time is not None:
        covered = bool(covered and samples[0]['sim_t'] <= release_sim_time
                       and after[0]['sim_t'] - release_sim_time <= 0.5)
    return dict(ground_truth_coverage=covered,
                prohibited_impact=True if contacts else False if covered else None,
                first_ground_contact_sim_time_s=contacts[0]['sim_t'] if contacts else None,
                release_to_ground_contact_sim_s=(contacts[0]['sim_t'] - release_sim_time
                    if contacts and release_sim_time is not None else None))


def command_log_evidence(log):
    """Require every coordinator request to have a guarded adapter completion.

    The adapter verifies ACK and source-newer state; an unobserved result cannot
    pass. Reading logs avoids adding a second command consumer to the DDS graph.
    PX4's lack of a wire transaction ID remains an adapter limitation.
    """
    results = []
    pending = None; integrity = True; last_id = 0
    request = re.compile(r'Command requested kind=(\d+) mode=(\S*) recovery=(true|false)[ \t]*$')
    response = re.compile(r'Command result request=(\d+) kind=(\d+) result=(\d+) '
                          r'success=(true|false) accepted=(true|false) ack=(\d+) '
                          r'fresh=(true|false) armed=(true|false) mode=(\S*)[ \t]*$')
    for line in log.splitlines():
        begin = request.search(line); end = response.search(line)
        requests, responses = line.count('Command requested'), line.count('Command result')
        if requests + responses > 1 or (requests and begin is None) or (responses and end is None):
            integrity = False
        if begin:
            if pending is not None: integrity = False
            pending = dict(kind=int(begin[1]), mode=begin[2], recovery=begin[3] == 'true',
                           confirmed=False, reason='service_response_missing')
            results.append(pending)
        elif end:
            if pending is None or int(end[2]) != pending['kind'] or int(end[1]) <= last_id:
                integrity = False; continue
            last_id = int(end[1])
            result = int(end[3]); ack = int(end[6]); armed = end[8] == 'true'
            matches = (end[9] == pending['mode'] if pending['kind'] == 0 else
                       armed if pending['kind'] == 1 else
                       not armed if pending['kind'] == 2 else pending['kind'] == 3)
            confirmed = result == 0 and end[4] == end[5] == end[7] == 'true' and ack == 0 and matches
            reason = ('confirmed' if confirmed else 'ack_timeout' if result == 5 else
                      'state_transition_timeout' if result == 6 else
                      'rejected_before_dispatch' if result == 4 and ack == 255 else
                      'px4_rejected' if result == 4 else
                      'missing_terminal_ack' if ack == 255 else
                      'command_unverified')
            pending.update(request_id=last_id, result=result, ack_result=ack,
                           confirmed=confirmed, reason=reason)
            pending = None
    return dict(complete=integrity and bool(results) and all(r['confirmed'] for r in results),
                log_integrity=integrity, commands=results)


class SourceProgress:
    """Repeated, regressing, future, and old aggregate stamps cannot renew a lease."""
    def __init__(self, limit=0.5):
        self.limit = limit
        self.watermark = 0
        self.received = None
        self.writer = None

    def observe(self, stamp_ns, wall_ns, monotonic, writer=None):
        age = (wall_ns - stamp_ns) / 1e9
        if stamp_ns <= self.watermark or not 0 <= age < self.limit:
            return False
        self.watermark = stamp_ns
        self.received = monotonic - age
        self.writer = writer
        return True

    def fresh(self, now):
        return self.received is not None and 0 <= now - self.received < self.limit


class ReadinessDwell:
    """SITL startup qualification; never substitutes for command-time checks."""
    def __init__(self, seconds=10.0):
        self.seconds = seconds
        self.since = None
        self.last = None

    def observe(self, ready, now):
        if (self.last is not None and not 0 <= now - self.last < 0.5) or not ready:
            self.since = None
        self.last = now
        if not ready:
            return False
        if self.since is None:
            self.since = now
        return now - self.since >= self.seconds


class StartupReadiness:
    """Record the first blocked prerequisite and gaps in the readiness dwell."""
    def __init__(self, seconds=10.0):
        self.dwell = ReadinessDwell(seconds)
        self.events = []
        self.checks = None
        self.writers = None

    def observe(self, now, checks, sources=None, writers=None):
        state = {name: bool(passed) for name, passed in checks}
        reason = next((name for name, passed in state.items() if not passed), 'ready')
        previous_start = self.dwell.since
        writer_changed = self.writers is not None and self.writers != writers
        if writer_changed:
            self.dwell.since = None
        qualified = self.dwell.observe(reason == 'ready', now)
        reset = previous_start is not None and previous_start != self.dwell.since
        if state != self.checks or reset:
            self.events.append(dict(monotonic_s=now, reason=reason, dwell_reset=reset,
                                    checks=state, sources=sources, writers=writers,
                                    dwell_elapsed_s=0 if self.dwell.since is None else now-self.dwell.since))
            self.checks = state
        self.writers = writers
        return qualified
