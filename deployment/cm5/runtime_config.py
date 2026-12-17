"""Strict literal environment contract; never execute operator configuration."""
import argparse
import json
import os
import stat
from pathlib import Path
import re
import shlex
import sys

H743_COMMIT = '935addf1d6bec6e955b155494a52e7eb4b750eb3'
KEYS = {'PX4_COMPATIBILITY_PROFILE', 'DRONE_HARDWARE_PROFILE', 'PX4_TRANSPORT',
        'PX4_SERIAL_DEVICE', 'PX4_BAUD_RATE', 'PX4_AGENT_UDP_PORT', 'ROS_DOMAIN_ID'}


def parse(text):
    values = {}
    for number, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith('#'):
            continue
        match = re.fullmatch(r'([A-Z][A-Z0-9_]*)=([A-Za-z0-9_./:@+-]*)', line)
        if not match or match[1] not in KEYS or match[1] in values:
            raise ValueError(f'Invalid, duplicate or unknown assignment on line {number}')
        values[match[1]] = match[2]
    if values.get('PX4_COMPATIBILITY_PROFILE') not in ('modern_px4', 'legacy_1_14_passive'):
        raise ValueError('Set explicit PX4_COMPATIBILITY_PROFILE=modern_px4 or legacy_1_14_passive')
    values.setdefault('DRONE_HARDWARE_PROFILE', 'generic')
    if values['DRONE_HARDWARE_PROFILE'] not in ('generic', 'h743_v2'):
        raise ValueError('DRONE_HARDWARE_PROFILE must be generic or h743_v2')
    if values['DRONE_HARDWARE_PROFILE'] == 'h743_v2' and values['PX4_COMPATIBILITY_PROFILE'] != 'modern_px4':
        raise ValueError('h743_v2 requires the modern schema contract; never relabel legacy schemas')
    if not re.fullmatch(r'(0|[1-9][0-9]?)', values.get('ROS_DOMAIN_ID', '')):
        raise ValueError('ROS_DOMAIN_ID must be 0–99')
    transport = values.get('PX4_TRANSPORT')
    if transport not in ('serial', 'usb', 'udp'):
        raise ValueError('PX4_TRANSPORT must be serial, usb or udp')
    if transport in ('serial', 'usb'):
        device = values.get('PX4_SERIAL_DEVICE', '')
        if not device.startswith('/dev/') or '..' in device.split('/') or device.endswith('/'):
            raise ValueError('PX4_SERIAL_DEVICE must be an explicit /dev path')
        if not re.fullmatch(r'[1-9][0-9]{2,6}', values.get('PX4_BAUD_RATE', '')):
            raise ValueError('Invalid PX4_BAUD_RATE')
    else:
        port = values.get('PX4_AGENT_UDP_PORT', '')
        if not re.fullmatch(r'[1-9][0-9]{0,4}', port) or not 1024 <= int(port) <= 65535:
            raise ValueError('PX4_AGENT_UDP_PORT must be 1024–65535')
    return values


def check_release(release, hardware, profile, revision=None):
    if hardware not in ('generic', 'h743_v2'):
        raise ValueError('Unknown deployment hardware profile')
    manifest = json.loads((Path(release) / 'schema.json').read_text())
    if manifest.get('compatibility_profile') != profile:
        raise ValueError('Runtime schema profile differs from release')
    if revision is not None and manifest.get('firmware_commit') != revision:
        raise ValueError('Requested firmware pin differs from release')
    if hardware == 'h743_v2' and (profile != 'modern_px4' or manifest.get('firmware_commit') != H743_COMMIT):
        raise ValueError('h743_v2 requires pinned PX4 v1.18.0 and matching modern schemas')


def check_device(device):
    try:
        mode = os.stat(device).st_mode
    except FileNotFoundError as error:
        raise ValueError(f'Serial device missing: {device}') from error
    if not stat.S_ISCHR(mode):
        raise ValueError(f'Serial path is not a character device: {device}')
    if not os.access(device, os.R_OK | os.W_OK):
        raise ValueError(f'Serial access denied: {device}; check dialout and LXD device GID mapping')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('file', type=Path)
    parser.add_argument('--release', type=Path)
    parser.add_argument('--device', action='store_true')
    args = parser.parse_args()
    try:
        values = parse(args.file.read_text())
        if args.device:
            check_device(values.get('PX4_SERIAL_DEVICE', ''))
        if args.release:
            check_release(args.release, values['DRONE_HARDWARE_PROFILE'], values['PX4_COMPATIBILITY_PROFILE'])
        for key, value in values.items():
            print(f'export {key}={shlex.quote(value)}')
    except (OSError, ValueError) as error:
        sys.exit(f'Configuration refused: {error}')


if __name__ == '__main__':
    main()
