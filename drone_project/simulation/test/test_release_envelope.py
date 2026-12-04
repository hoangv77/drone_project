import copy
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from release_envelope import assess_plan, matrix_cases, POLICY


class ReleaseEnvelopeTests(unittest.TestCase):
    def setUp(self):
        self.nominal = dict(next(matrix_cases())[1])

    def test_exact_nominal_and_no_release_controls(self):
        self.assertTrue(assess_plan(self.nominal)['supported'])
        control=dict(self.nominal,release=False,rpy_rad=[0.,0.,0.],velocity_enu_m_s=[0.,0.,0.])
        self.assertTrue(assess_plan(control)['supported'])

    def test_proposed_sweep_refuses_unqualified_conditions(self):
        cases=list(matrix_cases())
        self.assertEqual(len(cases),35)
        self.assertEqual([name for name,case in cases if assess_plan(case)['supported']],['nominal'])

    def test_missing_invalid_and_nonfinite_inputs_fail_closed(self):
        self.assertFalse(assess_plan(None)['supported'])
        for key in ('height_m','velocity_enu_m_s','rpy_rad','angular_velocity_rad_s',
                    'orientation_mode','manual_wing_state'):
            case=copy.deepcopy(self.nominal); case.pop(key)
            self.assertFalse(assess_plan(case)['supported'],key)
        for bad in (True,None,float('nan'),float('inf'),-1.):
            self.assertFalse(assess_plan(dict(self.nominal,height_m=bad))['supported'])

    def test_yaw_and_wing_assertion_are_not_implicit(self):
        self.assertFalse(assess_plan(dict(self.nominal,rpy_rad=[.08,-.05,1.]))['supported'])
        for value in ('unknown','unlatched',True,'DEPLOYED_LATCHED'):
            self.assertFalse(assess_plan(dict(self.nominal,manual_wing_state=value))['supported'])
