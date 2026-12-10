import contextlib
import importlib.util
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

TOOLS = Path(__file__).resolve().parents[1] / 'tools'
sys.path.insert(0, str(TOOLS))
spec = importlib.util.spec_from_file_location('run_suite', TOOLS / 'run_suite.py')
suite = importlib.util.module_from_spec(spec); spec.loader.exec_module(suite)
spec = importlib.util.spec_from_file_location('run_stack', TOOLS / 'run_stack.py')
stack = importlib.util.module_from_spec(spec); spec.loader.exec_module(stack)


class SuiteTests(unittest.TestCase):
    def run_trial(self, metrics, code):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / 'suite.json'
            def stack(argv, **kwargs):
                if metrics is not None:
                    Path(argv[argv.index('--metrics') + 1]).write_text(json.dumps(metrics))
                return subprocess.CompletedProcess(argv, code, 'retained stdout', 'retained stderr')
            with patch.object(sys, 'argv', ['run_suite', '--cases', 'unfavorable_orientation',
                                           '--output', str(output)]), \
                 patch.object(suite.subprocess, 'run', stack), contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(suite.main(), 1)
            report = json.loads(output.read_text())
            trial = report['trials'][0]
            self.assertFalse(trial['passed'])
            evidence = Path(trial['evidence_directory'])
            self.assertTrue(evidence.is_dir())
            self.assertEqual((evidence / 'stack.stdout.log').read_text(), 'retained stdout')
            self.assertEqual((evidence / 'stack.stderr.log').read_text(), 'retained stderr')
            self.assertEqual((evidence / 'metrics.json').exists(), metrics is not None)

    def test_exit_zero_armed_fault_preserves_evidence_and_fails(self):
        self.run_trial(dict(scenario='unfavorable_orientation', execution_ok=True,
                            outcome='fault', final_armed=True, prohibited_impact=True), 0)

    def test_missing_metrics_and_dependency_failure_preserve_evidence(self):
        self.run_trial(None, 1)
        self.run_trial(None, 0)

    def test_wrong_scenario_metrics_cannot_pass(self):
        self.run_trial(dict(scenario='valid', outcome='stabilized'), 0)

    def test_process_exit_distinguishes_refusal_abort_and_forced_shutdown(self):
        def status(code, signals=(), before=None):
            return dict(returncode=code, signals=list(signals), returncode_before_shutdown=before)
        self.assertTrue(stack.clean_exit('scenario', status(1, before=1)))
        self.assertFalse(stack.clean_exit('scenario', status(-stack.signal.SIGABRT, before=-6)))
        self.assertFalse(stack.clean_exit('ros', status(0, before=0)))
        self.assertTrue(stack.clean_exit('ros', status(0, ['SIGINT'])))
        self.assertFalse(stack.clean_exit('ros', status(0, ['SIGINT', 'SIGTERM'])))
        self.assertFalse(stack.clean_exit('agent', status(-stack.signal.SIGABRT, ['SIGINT'])))

    def test_scenario_sigabrt_is_retained_and_not_signaled_again(self):
        processes = {}

        def popen(argv, **kwargs):
            is_scenario = any(Path(part).name == 'run_scenario.py' for part in argv)
            child = SimpleNamespace(pid=100+len(processes), returncode=None)
            if is_scenario:
                self.assertEqual(kwargs['env']['PYTHONFAULTHANDLER'], '1')
                child.returncode = -stack.signal.SIGABRT
            child.poll = lambda: child.returncode
            child.wait = lambda **kw: child.returncode
            child.send_signal = lambda sig: setattr(child, 'returncode', 0)
            processes[child.pid] = child
            return child

        with tempfile.TemporaryDirectory() as tmp, \
             patch.object(sys, 'argv', ['run_stack', '--test', '--evidence-dir', tmp]), \
             patch.dict(stack.os.environ, {'ROS_DOMAIN_ID': '61'}), \
             patch.object(stack.subprocess, 'run', return_value=subprocess.CompletedProcess([], 1)), \
             patch.object(stack.subprocess, 'Popen', popen), \
             patch.object(stack.os, 'killpg', lambda pid, sig: processes[pid].send_signal(sig), create=True):
            self.assertEqual(stack.main(), -stack.signal.SIGABRT)
            process = json.loads((Path(tmp)/'process-exits.json').read_text())
            self.assertFalse(process['clean'])
            self.assertEqual(process['processes']['scenario']['signals'], [])
            self.assertEqual(process['processes']['scenario']['returncode'], -stack.signal.SIGABRT)

    def test_hung_scenario_deadline_terminates_owned_groups_before_waiting(self):
        processes = []
        def popen(*args, **kwargs):
            process = SimpleNamespace(pid=100+len(processes), returncode=None)
            process.poll = lambda: process.returncode
            process.send_signal = lambda sig: setattr(process, 'returncode', -sig)
            def wait(**kwargs):
                self.assertIsNotNone(process.returncode, 'Waiting for a hung child before signaling it')
                return process.returncode
            process.wait = wait
            processes.append(process)
            return process
        def killpg(pid, sig):
            next(p for p in processes if p.pid == pid).send_signal(sig)
        with tempfile.TemporaryDirectory() as tmp, \
             patch.object(sys, 'argv', ['run_stack', '--test', '--evidence-dir', tmp]), \
             patch.dict(stack.os.environ, {'ROS_DOMAIN_ID': '61'}), \
             patch.object(stack.subprocess, 'run', return_value=subprocess.CompletedProcess([], 1)), \
             patch.object(stack.subprocess, 'Popen', popen), \
             patch.object(stack.os, 'killpg', killpg, create=True), \
             patch.object(stack.time, 'monotonic', side_effect=[0, 211]):
            with self.assertRaisesRegex(RuntimeError, '210-second'):
                stack.main()
        self.assertEqual(len(processes), 5)
        self.assertTrue(all(p.returncode is not None for p in processes))
        self.assertEqual(processes[-1].returncode, -stack.signal.SIGINT)


if __name__ == '__main__': unittest.main()
