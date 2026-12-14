"""Deterministic rejection tests for non-actuating native prerequisites."""
from copy import deepcopy
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from check_native_prerequisites import PACKAGES, PIN, assess


class NativePrerequisitesTests(unittest.TestCase):
    def setUp(self):
        self.facts = dict(system='Linux', ubuntu='22.04', kernel='6.8.0-generic',
            virtualization=dict(returncode=1, stdout='none', stderr=''), interfaces=['lo'],
            environment=dict(ROS_LOCALHOST_ONLY='1', ROS_DOMAIN_ID='76', GZ_IP='127.0.0.1', PYTHONNOUSERSITE='1'),
            exposed_endpoints=[], affinity=[0, 1], px4_revision=dict(returncode=0, stdout=PIN),
            px4_clean=dict(returncode=0), binary_hashes={'px4': ['a'*64, 'a'*64], 'agent': ['b'*64, 'b'*64]},
            agent_cmake='CMAKE_PROJECT_VERSION:STATIC=2.4.2', humble_cached=True, gazebo_cached=True,
            replay_packages=dict(returncode=0, stdout=json.dumps(PACKAGES, sort_keys=True)))

    def test_prerequisites_never_qualify_runtime_clock_or_ack(self):
        result = assess(self.facts)
        self.assertTrue(result['prerequisite_checks_passed'])
        self.assertFalse(result['runtime_clock_mapping_qualified'])
        self.assertFalse(result['operational_ack_qualified'])

    def test_missing_native_isolation_or_provenance_fails_closed(self):
        for changes in ({'kernel': 'microsoft-standard-WSL2'}, {'system': 'Windows'},
                        {'ubuntu': '24.04'}, {'virtualization': dict(returncode=0, stdout='docker', stderr='')},
                        {'virtualization': dict(returncode=None, stdout='', stderr='missing')},
                        {'interfaces': ['lo', 'eth0']}, {'exposed_endpoints': ['/dev/ttyACM0']},
                        {'affinity': [0]}, {'environment': {}}, {'px4_clean': dict(returncode=1)},
                        {'px4_revision': dict(returncode=0, stdout='wrong')},
                        {'agent_cmake': 'CMAKE_PROJECT_VERSION:STATIC=2.4.3'},
                        {'replay_packages': dict(returncode=1, stdout='')}, {'humble_cached': False},
                        {'gazebo_cached': False}):
            with self.subTest(changes=changes):
                self.assertFalse(assess(self.facts | changes)['prerequisite_checks_passed'])
        for pair in ([None, None], ['a'*64, 'c'*64], ['a', 'a']):
            changed = deepcopy(self.facts); changed['binary_hashes']['px4'] = pair
            self.assertFalse(assess(changed)['prerequisite_checks_passed'])
