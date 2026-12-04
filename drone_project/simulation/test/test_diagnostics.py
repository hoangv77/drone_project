import math
from pathlib import Path
import sys
import unittest
from types import SimpleNamespace as NS
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from diagnostics import FIELDS, motion_record, motion_coverage, contact_record


class DiagnosticsTests(unittest.TestCase):
    def test_incomplete_and_nonfinite_velocity_cannot_qualify(self):
        self.assertIsNone(motion_record([0.]*16,0.))
        self.assertIsNone(motion_record([float('nan')]+[0.]*16,0.))
        row=motion_record([0.]*len(FIELDS),0.)
        self.assertEqual(row['rotor_0_joint_rad_s'],0.)

    def test_coverage_needs_continuous_fresh_simulator_observations(self):
        rows=[dict(sim_t=t,t=t) for t in (0.,.02,.04)]
        self.assertTrue(motion_coverage(rows,.01,.05))
        self.assertFalse(motion_coverage(rows,.01,1.))
        self.assertFalse(motion_coverage(rows[1:],.01,.05))
        self.assertFalse(motion_coverage([rows[0],dict(sim_t=.5,t=.5)],.01,.51))

    def test_contact_force_is_not_claimed_as_solver_impulse(self):
        force=NS(x=1.,y=2.,z=3.)
        message=NS(header=NS(stamp=NS(sec=1,nsec=0)),contact=[NS(collision1=NS(name='body',id=1),collision2=NS(name='ground',id=2),
            position=[NS(x=0.,y=0.,z=0.)],wrench=[NS(body_1_wrench=NS(force=force))])])
        row=contact_record(message,.1)
        self.assertEqual(row['force_vector_N'],[1.,2.,3.])
        self.assertIsNone(row['impulse_N_s'])
