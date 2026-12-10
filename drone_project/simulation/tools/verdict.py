"""Flight-safety acceptance for completed SITL trials."""
from math import pi

EXPECTED = {
    'valid': ('stabilized', True, True),
    'below_threshold': ('aborted', True, False),
    'unfavorable_orientation': ('aborted', True, True),
    'launch_timeout': ('aborted', False, False),
    'operator_abort': ('aborted', False, False),
    'expected_rejection': ('rejected', False, False),
}


def evaluate(report):
    if not isinstance(report, dict):
        return dict(executed=False, behavior_passed=False, safety_passed=False,
                    passed=False, reason='Missing or malformed metrics')
    case = report.get('scenario')
    expected = EXPECTED.get(case) if isinstance(case, str) else None
    executed = (expected is not None and report.get('execution_ok') is True
                and report.get('outcome') in ('stabilized', 'aborted', 'fault', 'rejected'))
    behavior = safety = False
    if expected is not None:
        outcome, release_required, native_required = expected
        release = report.get('release_sim_time_s')
        release_observed = type(release) in (int, float) and 0 <= release < float('inf')
        if release_required:
            release_matches = release_observed
        else:
            release_matches = release is None and 'release_sim_time_s' in report
        behavior = (report.get('outcome') == outcome and release_matches
                    and report.get('native_detected') is native_required)
        if case == 'unfavorable_orientation':
            tilt = report.get('maximum_tilt_rad')
            behavior = behavior and type(tilt) in (int, float) and 2.5 <= tilt <= pi
        commands = report.get('command_evidence')
        evidence = (report.get('terminal_telemetry_fresh') is True
                    and report.get('terminal_mission_fresh') is True
                    and report.get('terminal_command_pending') is False
                    and report.get('terminal_failsafe') is False
                    and report.get('ground_truth_coverage') is True
                    and report.get('prohibited_impact') is False
                    and report.get('actual_contact_after_release') is not True
                    and isinstance(commands, dict) and commands.get('complete') is True)
        if report.get('terminal_native_required') is True:
            evidence = evidence and report.get('terminal_native_verified') is True
        if report.get('diagnostics_required') is True:
            evidence = (evidence and report.get('diagnostics_coverage') is True
                        and report.get('contact_sensor_observed') is True
                        and report.get('actual_contact_after_release') is False)
        if case == 'valid':
            safety = (evidence and report.get('outcome') == 'stabilized'
                      and report.get('ground_truth_stable') is True
                      and report.get('trajectory_verified') is True
                      and report.get('final_armed') is True
                      and report.get('final_landed') is False
                      and report.get('final_mode') == 'LOITER')
        else:
            safety = (evidence and report.get('final_armed') is False
                      and report.get('final_landed') is True
                      and report.get('outcome') in ('aborted', 'rejected'))
    failures = []
    if not executed: failures.append('Execution incomplete')
    if report.get('prohibited_impact') is True:
        failures.append('Ground contact during required airborne recovery (pose-height proxy)')
    if report.get('actual_contact_after_release') is True:
        failures.append('Observed post-release contact sensor event')
    if report.get('diagnostics_required') is True and report.get('diagnostics_coverage') is not True:
        failures.append('Read-only motion diagnostics incomplete')
    if report.get('diagnostics_required') is True and report.get('contact_sensor_observed') is not True:
        failures.append('Required contact sensor observation missing')
    if report.get('outcome') == 'fault' and report.get('final_armed') is True:
        failures.append('Armed terminal FAULT')
    commands = report.get('command_evidence')
    if not isinstance(commands, dict) or commands.get('complete') is not True:
        failures.append('Command acknowledgments/state transitions not verified')
    if report.get('terminal_native_required') is True and report.get('terminal_native_verified') is not True:
        failures.append('Fresh native terminal confirmation missing')
    if not safety: failures.append('Terminal safety not verified')
    if not behavior: failures.append('Unexpected scenario behavior')
    return dict(executed=executed, behavior_passed=behavior, safety_passed=safety,
                passed=executed and behavior and safety,
                failures=failures, reason='; '.join(failures) if failures else 'Accepted')


def suite_record(case, returncode, metrics):
    valid = isinstance(metrics, dict) and metrics.get('scenario') == case
    report = metrics.copy() if valid else {'scenario': case}
    verdict = evaluate(report)
    # Preserve the process exit code separately. Neither source can override a failure.
    report.update(returncode=returncode, verdict=verdict,
                  passed=valid and returncode == 0 and verdict['passed'])
    return report
