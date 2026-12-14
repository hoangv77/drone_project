#!/usr/bin/env python3
"""Read-only prerequisites for P0E diagnostics; never launch firmware or qualify flight."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import socket
import subprocess

PIN = '97a3c7f01793e2b0b9e5a30425b8e88e69741f27'
PACKAGES = {'pymavlink': '2.4.50', 'fastcrc': '0.5.0', 'lxml': '4.8.0'}


def command(argv):
    try:
        result = subprocess.run(argv, capture_output=True, text=True, timeout=15)
        return dict(returncode=result.returncode, stdout=result.stdout.strip(), stderr=result.stderr.strip())
    except (OSError, subprocess.TimeoutExpired) as error:
        return dict(returncode=None, stdout='', stderr=str(error))


def sha256(path):
    try:
        with Path(path).open('rb') as source:
            return hashlib.file_digest(source, 'sha256').hexdigest() if hasattr(hashlib, 'file_digest') else hashlib.sha256(source.read()).hexdigest()
    except OSError:
        return None


def assess(facts):
    """Explicit fail-closed checks. A pass is eligibility for diagnostics only."""
    checks = {
        'native_ubuntu_22_04': facts['system'] == 'Linux' and facts['ubuntu'] == '22.04'
            and 'microsoft' not in facts['kernel'].lower()
            and facts['virtualization'] == dict(returncode=1, stdout='none', stderr=''),
        'loopback_only': facts['interfaces'] == ['lo'],
        'isolated_ros_domain': facts['environment'] == {
            'ROS_LOCALHOST_ONLY': '1', 'ROS_DOMAIN_ID': '76', 'GZ_IP': '127.0.0.1',
            'PYTHONNOUSERSITE': '1'},
        'no_exposed_serial_or_docker': not facts['exposed_endpoints'],
        'separate_probe_cpu_available': len(facts['affinity']) >= 2,
        'pinned_px4_source': facts['px4_revision']['returncode'] == 0
            and facts['px4_revision']['stdout'] == PIN and facts['px4_clean']['returncode'] == 0,
        'reviewed_binary_hashes': all(
            isinstance(expected, str) and len(expected) == 64
            and all(c in '0123456789abcdef' for c in expected)
            and actual == expected
            for actual, expected in facts['binary_hashes'].values()),
        'agent_2_4_2_provenance': 'CMAKE_PROJECT_VERSION:STATIC=2.4.2' in facts['agent_cmake'].splitlines(),
        'humble_and_gazebo_cached': facts['humble_cached'] and facts['gazebo_cached'],
        'pinned_replay_dependencies': facts['replay_packages']['returncode'] == 0
            and facts['replay_packages']['stdout'] == json.dumps(PACKAGES, sort_keys=True),
    }
    return dict(checks=checks, prerequisite_checks_passed=all(checks.values()),
                runtime_clock_mapping_qualified=False, operational_ack_qualified=False,
                scope='Prerequisites only. Requires independent hardware-free host/isolation review and idle/workload clock measurements.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--px4-root', required=True, type=Path)
    parser.add_argument('--agent', required=True, type=Path)
    parser.add_argument('--agent-cmake-cache', required=True, type=Path)
    parser.add_argument('--expected-agent-sha256', required=True)
    parser.add_argument('--expected-px4-sha256', required=True)
    parser.add_argument('--replay-python', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    try:
        release = dict(line.split('=', 1) for line in Path('/etc/os-release').read_text().splitlines() if '=' in line)
        ubuntu = release.get('VERSION_ID', '').strip(chr(34)) if release.get('ID') == 'ubuntu' else ''
    except OSError:
        ubuntu = ''
    try:
        cmake = args.agent_cmake_cache.read_text()
    except OSError:
        cmake = ''
    endpoints = [str(p) for pattern in ('ttyACM*', 'ttyUSB*', 'serial/by-id/*', 'serial0')
                 for p in Path('/dev').glob(pattern)]
    endpoints += [str(p) for p in (Path('/var/run/docker.sock'), Path('/run/docker.sock')) if p.exists()]
    package_code = "import importlib.metadata as m,json; print(json.dumps({name:m.version(name) for name in " + repr(PACKAGES) + "},sort_keys=True))"
    facts = dict(system=platform.system(), kernel=platform.release(), ubuntu=ubuntu,
        virtualization=command(['systemd-detect-virt']),
        interfaces=sorted(name for _, name in socket.if_nameindex()),
        environment={k: os.environ.get(k) for k in ('ROS_LOCALHOST_ONLY', 'ROS_DOMAIN_ID', 'GZ_IP', 'PYTHONNOUSERSITE')},
        exposed_endpoints=endpoints, affinity=sorted(os.sched_getaffinity(0)) if hasattr(os, 'sched_getaffinity') else [],
        px4_revision=command(['git', '-C', str(args.px4_root), 'rev-parse', 'HEAD']),
        px4_clean=command(['git', '-C', str(args.px4_root), 'diff', '--quiet', 'HEAD']),
        binary_hashes={'px4': [sha256(args.px4_root/'build/px4_sitl_default/bin/px4'), args.expected_px4_sha256],
                       'agent': [sha256(args.agent), args.expected_agent_sha256]}, agent_cmake=cmake,
        humble_cached=Path('/opt/ros/humble/setup.bash').is_file(), gazebo_cached=shutil.which('gz') is not None,
        replay_packages=command([str(args.replay_python), '-I', '-c', package_code]))
    report = dict(facts=facts, **assess(facts))
    with args.output.open('x') as output:
        json.dump(report, output, indent=2)
        output.write('\n')
    print(json.dumps({k: v for k, v in report.items() if k != 'facts'}))
    return 0 if report['prerequisite_checks_passed'] else 2


if __name__ == '__main__':
    raise SystemExit(main())
