"""Fail-closed admission of planned simulator inputs; never grants physical authority."""
import json
import math
from pathlib import Path

POLICY = Path(__file__).resolve().parents[1]/'config/release_envelope.json'


def numeric(value):
    return type(value) in (int, float) and math.isfinite(value)


def same_numbers(actual, expected):
    if isinstance(expected, list):
        return (isinstance(actual, list) and len(actual) == len(expected)
                and all(same_numbers(a,b) for a,b in zip(actual,expected)))
    # Numerical representation tolerance only, not a new flight threshold.
    return numeric(actual) and abs(actual-expected) <= 1e-9


def assess_plan(case):
    policy = json.loads(POLICY.read_text())
    reasons = []
    if not isinstance(case, dict):
        return dict(supported=False, reasons=['missing planned inputs'], scope=policy['scope'])
    if 'release' in case and type(case['release']) is not bool:
        reasons.append('release decision must be explicit boolean')
    if case.get('manual_wing_state') != policy['manual_wing_state']:
        reasons.append('manual deployed-and-latched wing attestation missing or negative')
    if not same_numbers(case.get('height_m'), policy['height_m']):
        reasons.append('release height outside measured nominal plan')
    if not same_numbers(case.get('angular_velocity_rad_s'), policy['angular_velocity_rad_s']):
        reasons.append('angular input unknown or outside zero-impulse baseline')
    if case.get('orientation_mode') != policy['orientation_mode']:
        reasons.append('unqualified orientation fixture')
    if case.get('release', True) is not False:
        for key in ('velocity_enu_m_s', 'rpy_rad'):
            if not same_numbers(case.get(key),policy[key]):
                reasons.append(key+' outside measured nominal plan')
    else:
        if not same_numbers(case.get('rpy_rad'),[0.,0.,0.]):
            reasons.append('no-release hold orientation must remain upright')
    return dict(supported=not reasons, reasons=reasons, scope=policy['scope'],
                manual_wing_attestation=case.get('manual_wing_state','unknown'))


def matrix_cases():
    """One-factor changes, including the exact proposed threshold/direction sweep."""
    policy = json.loads(POLICY.read_text())
    keys = ('height_m','velocity_enu_m_s','rpy_rad','angular_velocity_rad_s',
            'orientation_mode','manual_wing_state')
    baseline = {k:policy[k] for k in keys}
    yield 'nominal', dict(baseline)
    for height in (.6,1.2,2.):
        for speed in (4.9,5.,5.1,6.5):
            yield f'up_h{height}_v{speed}', dict(baseline,height_m=height,velocity_enu_m_s=[0.,0.,speed])
        for direction,velocity in [('side_x',[6.5,0.,0.]),('side_y',[0.,6.5,0.]),('down',[0.,0.,-6.5])]:
            yield f'{direction}_h{height}', dict(baseline,height_m=height,velocity_enu_m_s=velocity)
    for axis in (0,1):
        for angle in (0.,.3,1.2,2.8):
            rpy=[0.,0.,0.]; rpy[axis]=angle
            yield f'held_axis{axis}_angle{angle}', dict(baseline,rpy_rad=rpy,orientation_mode='held_before_alignment')
    for rate in (.5,2.,5.):
        yield f'angular_x_{rate}', dict(baseline,angular_velocity_rad_s=[rate,0.,0.])
    for state in ('unknown','unlatched'):
        yield 'wings_'+state, dict(baseline,manual_wing_state=state)
