"""One disconnected passive launch with GDB on the safety child; no acceptance rerun."""
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

repo = Path('/mnt/c/dev/drone_project')
sys.path.insert(0, str(repo/'deployment/cm5/tests'))
import test_passive_ros as fixture

original = fixture.subprocess.Popen
def observed_launch(argv, *args, **kwargs):
    if argv[:2] == ['ros2', 'launch']:
        argv = argv[:2] + ['--launch-prefix',
            "gdb --batch --return-child-result -ex 'handle SIGINT nostop noprint pass' -ex run -ex 'thread apply all bt full' --args",
            '--launch-prefix-filter', '^safety_monitor$'] + argv[2:]
    return original(argv, *args, **kwargs)

with patch.object(fixture.subprocess, 'Popen', observed_launch):
    result = unittest.TextTestRunner(verbosity=2).run(
        unittest.defaultTestLoader.loadTestsFromTestCase(fixture.PassiveLaunchTests))
sys.exit(not result.wasSuccessful())
