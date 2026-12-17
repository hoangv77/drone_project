#!/usr/bin/env python3
"""Pinned, separate SITL provisioning and read-only dependency inspection."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import subprocess
import shlex

from prepare_px4_msgs import stage

MANIFEST = Path(__file__).resolve().parents[1] / 'config/sitl_baselines.json'


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def command(argv, cwd=None):
    result = subprocess.run([str(a) for a in argv], cwd=cwd, text=True,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=60)
    if result.returncode:
        raise RuntimeError(f'{argv}: exit {result.returncode}: {result.stdout[-4000:]}')
    return result.stdout.strip()


def selected(name):
    baseline = json.loads(MANIFEST.read_text())['baselines'][name]
    for component in ('px4', 'agent', 'px4_msgs'):
        revision = baseline[component]['commit']
        if len(revision) != 40 or any(c not in '0123456789abcdef' for c in revision):
            raise ValueError(f'{component}: full verified commit required')
    return baseline


def source_identity(path, expected):
    actual = command(['git', '-C', path, 'rev-parse', 'HEAD'])
    if actual != expected:
        raise RuntimeError(f'{path}: expected {expected}, got {actual}')
    dirty = command(['git', '-C', path, 'status', '--porcelain', '--untracked-files=no'])
    if dirty:
        raise RuntimeError(f'{path}: tracked source changes: {dirty}')
    submodules = command(['git', '-C', path, 'submodule', 'status', '--recursive'])
    if any(row[:1] in ('-', '+', 'U') for row in submodules.splitlines()):
        raise RuntimeError(f'{path}: missing or mismatched submodule')
    return dict(commit=actual, submodules=submodules)


def verify_messages(px4, messages):
    expected = {}
    for directory in (px4/'msg', px4/'msg/versioned'):
        expected.update({'msg/'+path.name: digest(path) for path in directory.glob('*.msg')})
    expected.update({'srv/'+path.name: digest(path) for path in (px4/'srv').glob('*.srv')})
    actual = {folder+'/'+path.name: digest(path) for folder, suffix in (('msg', '*.msg'), ('srv', '*.srv'))
              for path in (messages/folder).glob(suffix)}
    if not expected or actual != expected:
        raise RuntimeError('Pinned px4_msgs definitions do not exactly match selected firmware')
    return expected


def inspect(baseline, px4, agent_source, agent_binary):
    report = dict(baseline=baseline, system=platform.platform(), machine=platform.machine(),
                  checks={}, passed=False, flight_qualified=False)
    def check(label, action):
        try:
            report['checks'][label] = dict(passed=True, value=action())
        except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
            report['checks'][label] = dict(passed=False, error=str(error))
    pins = selected(baseline)
    def host():
        release = platform.freedesktop_os_release()
        if release.get('ID') != 'ubuntu' or release.get('VERSION_ID') != '22.04':
            raise RuntimeError('This ROS Humble recipe requires Ubuntu 22.04')
        return release
    check('os', host)
    check('px4_source', lambda: source_identity(px4, pins['px4']['commit']))
    check('agent_source', lambda: source_identity(agent_source, pins['agent']['commit']))
    check('px4_binary', lambda: digest(px4/'build/px4_sitl_default/bin/px4'))
    check('agent_binary', lambda: digest(agent_binary))
    def agent_build():
        cache = (agent_binary.parent/'CMakeCache.txt').read_text()
        for expected in (f"CMAKE_PROJECT_VERSION:STATIC={pins['agent']['version']}\n",
                         f'CMAKE_HOME_DIRECTORY:INTERNAL={agent_source.resolve()}\n'):
            if expected not in cache:
                raise RuntimeError('Agent build cache does not match selected source/version')
        return dict(cache_sha256=digest(agent_binary.parent/'CMakeCache.txt'),
                    limitation='Cache and source identity alone do not attest binary provenance')
    check('agent_build', agent_build)
    if baseline == 'h743':
        def transport():
            for package, expression in (('ros-humble-fastrtps', r'2\.6\.\d+(?:[-+].*)?'),
                                        ('ros-humble-fastcdr', r'1\.\d+\.\d+(?:[-+].*)?')):
                version = command(['dpkg-query', '-W', '-f=${Version}', package])
                if not re.fullmatch(expression, version):
                    raise RuntimeError(f'Incompatible Humble DDS package: {package}={version}')
            linked = command(['ldd', agent_binary])
            for library in ('libfastrtps.so', 'libfastcdr.so'):
                line = next((row for row in linked.splitlines() if library in row), '')
                if not re.search(r'=> /opt/ros/humble/lib/'+re.escape(library)+r'[.\d]*\s', line):
                    raise RuntimeError('Agent must link Humble system '+library)
            cache = (agent_binary.parent/'CMakeCache.txt').read_text()
            for flag in ('UAGENT_USE_SYSTEM_FASTDDS:BOOL=ON', 'UAGENT_USE_SYSTEM_FASTCDR:BOOL=ON'):
                if flag not in cache:
                    raise RuntimeError('Agent must build against system Humble DDS: '+flag)
            config = (px4/'build/px4_sitl_default/boardconfig').read_text()
            if 'CONFIG_MODULES_UXRCE_DDS_CLIENT=y' not in config:
                raise RuntimeError('Firmware build must include the DDS client')
            if 'CONFIG_UXRCE_DDS_CLIENT_USE_DDS_V3=y' in config:
                raise RuntimeError('DDS client v3 is incompatible with pinned Agent v2')
            return linked
        check('h743_transport', transport)
    def gazebo():
        versions = command(['gz', 'sim', '--versions']).splitlines()
        expected = json.loads(MANIFEST.read_text())['gazebo_sim_version']
        if versions != [expected]:
            raise RuntimeError(f'Pinned Gazebo Harmonic {expected} required, got {versions}')
        return versions
    check('gazebo', gazebo)
    check('shared_libraries', lambda: command(['ldd', agent_binary]))
    if report['checks'].get('shared_libraries', {}).get('passed'):
        if 'not found' in report['checks']['shared_libraries']['value']:
            report['checks']['shared_libraries']['passed'] = False
    check('ros_dds_init', lambda: command(['python3', '-c',
          'import os,rclpy; from rclpy.utilities import get_rmw_implementation_identifier; '
          'assert os.environ.get("ROS_DISTRO")=="humble"; '
          'assert os.environ.get("ROS_LOCALHOST_ONLY")=="1"; '
          'assert 1<=int(os.environ["ROS_DOMAIN_ID"])<=99; '
          'assert get_rmw_implementation_identifier()=="rmw_fastrtps_cpp"; '
          'rclpy.init(); n=rclpy.create_node("sitl_dependency_probe"); '
          'print(get_rmw_implementation_identifier()); n.destroy_node(); rclpy.shutdown()']))
    check('packages', lambda: command(['dpkg-query', '-W', '-f=${Package}\t${Version}\n',
          'gz-sim8-cli', 'libgz-sim8-dev', 'ros-humble-rclpy', 'ros-humble-rmw-fastrtps-cpp']))
    check('python_packages', lambda: command(['python3', '-m', 'pip', 'freeze', '--all']))
    report['passed'] = all(c['passed'] for c in report['checks'].values())
    return report


def provision(name, directory, build=False, build_only=False):
    """Create only new local sources. Never install globally or change rollback trees."""
    pins = selected(name)
    if build_only:
        original = json.loads((directory/'setup.json').read_text())
        if original.get('baseline') != name or original.get('passed') is not True:
            raise RuntimeError('Successful matching source setup required before build')
        if (directory/'build.json').exists():
            raise FileExistsError('Preserve previous build evidence; provision a new directory')
    else:
        directory.mkdir(parents=True, exist_ok=False)
    receipt = dict(baseline=name, manifest_sha256=digest(MANIFEST), passed=False, commands=[], sources={})
    def run(argv, cwd=None):
        receipt['commands'].append([str(a) for a in argv])
        with (directory/('build.log' if build_only else 'setup.log')).open('a') as log:
            subprocess.run([str(a) for a in argv], cwd=cwd, stdout=log,
                           stderr=subprocess.STDOUT, check=True)
    try:
        for name in ('px4', 'agent', 'px4_msgs'):
            target = directory/name
            if not build_only:
                run(['git', 'clone', '--filter=blob:none', '--no-checkout', pins[name]['url'], target])
                run(['git', '-C', target, 'checkout', '--detach', pins[name]['commit']])
                run(['git', '-C', target, 'submodule', 'update', '--init', '--recursive'])
            receipt['sources'][name] = source_identity(target, pins[name]['commit'])
        if receipt['baseline'] == 'h743':
            receipt['verified_messages'] = verify_messages(directory/'px4', directory/'px4_msgs')
        if build or build_only:
            run(['make', '-j2', 'px4_sitl_default'], directory/'px4')
            run(['cmake', '-S', directory/'agent', '-B', directory/'agent/build',
                 '-DCMAKE_BUILD_TYPE=Release', '-DCMAKE_PREFIX_PATH=/opt/ros/humble',
                 '-DUAGENT_SUPERBUILD=OFF', '-DUAGENT_USE_SYSTEM_FASTDDS=ON',
                 '-DUAGENT_USE_SYSTEM_FASTCDR=ON', '-DUAGENT_USE_SYSTEM_LOGGER=ON',
                 '-DUAGENT_P2P_PROFILE=OFF', '-DBUILD_SHARED_LIBS=OFF'])
            run(['cmake', '--build', directory/'agent/build', '-j2'])
            workspace = directory/'workspace'; workspace.mkdir()
            stage(directory/'px4', directory/'px4_msgs', workspace/'px4_msgs')
            run(['bash', '-ec', 'source /opt/ros/humble/setup.bash; exec '+shlex.join([
                'colcon', 'build', '--merge-install', '--base-paths', str(workspace/'px4_msgs')])], workspace)
            receipt['binary_hashes'] = {
                'px4': digest(directory/'px4/build/px4_sitl_default/bin/px4'),
                'agent': digest(directory/'agent/build/MicroXRCEAgent')}
            receipt['packages'] = command(['dpkg-query', '-W'])
            receipt['python_packages'] = command(['python3', '-m', 'pip', 'freeze', '--all'])
        receipt['passed'] = True
    finally:
        (directory/('build.json' if build_only else 'setup.json')).write_text(json.dumps(receipt, indent=2)+'\n')
    return receipt


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--baseline', choices=json.loads(MANIFEST.read_text())['baselines'], required=True)
    sub = p.add_subparsers(dest='action', required=True)
    setup = sub.add_parser('setup')
    setup.add_argument('--directory', type=Path, required=True)
    setup.add_argument('--build', action='store_true', help='Dependencies must already be provisioned')
    setup.add_argument('--build-only', action='store_true', help='Build an existing verified source setup; save build.json')
    preflight = sub.add_parser('preflight')
    preflight.add_argument('--px4', type=Path, required=True)
    preflight.add_argument('--agent-source', type=Path, required=True)
    preflight.add_argument('--agent', type=Path, required=True)
    preflight.add_argument('--output', type=Path, required=True)
    a = p.parse_args()
    if a.action == 'setup':
        if a.build and a.build_only:
            p.error('--build and --build-only are mutually exclusive')
        provision(a.baseline, a.directory.resolve(), a.build, a.build_only)
        return 0
    if a.output.exists():
        p.error('Output already exists; preserve previous evidence')
    report = inspect(a.baseline, a.px4.resolve(), a.agent_source.resolve(), a.agent.resolve())
    a.output.parent.mkdir(parents=True, exist_ok=True)
    a.output.write_text(json.dumps(report, indent=2)+'\n')
    print(json.dumps(report, indent=2))
    return int(not report['passed'])


if __name__ == '__main__':
    raise SystemExit(main())
