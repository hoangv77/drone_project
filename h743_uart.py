"""Supervised CM5 bench only. Verify isolation, wiring, power and ownership first."""
import argparse
import array
import collections
import fcntl
import os
import select
import termios as t
import time
import tty

from pymavlink.dialects.v20 import common as mav


def counters(fd):
    values = array.array('i', [0] * 20)
    try:
        fcntl.ioctl(fd, 0x545D, values, True)  # Linux TIOCGICOUNT
    except OSError as exc:
        print('counters unavailable', exc)
        return {}
    return dict(zip(('frame', 'overrun', 'parity', 'break', 'buf_overrun'), values[6:11]))


def run(fd, mode):
    parser = mav.MAVLink(None, srcSystem=245, srcComponent=191)
    parser.robust_parsing = True
    peers = set()
    counts = collections.Counter()
    before = counters(fd)
    start = time.monotonic()

    def receive(seconds, request=None):
        deadline = time.monotonic() + seconds
        while (left := deadline - time.monotonic()) > 0:
            if not select.select([fd], [], [], left)[0]:
                break
            buf = os.read(fd, 4096)
            if not buf:
                raise OSError('hangup')
            counts['bytes'] += len(buf)
            if mode == 'raw':
                continue
            for msg in parser.parse_buffer(buf) or []:
                kind = msg.get_type()
                counts[kind] += 1
                src = (msg.get_srcSystem(), msg.get_srcComponent())
                if kind == 'HEARTBEAT' and msg.autopilot == mav.MAV_AUTOPILOT_PX4 and src[1] == 1:
                    peers.add(src)
                if request and kind == 'PING' and (
                    src, msg.seq, msg.time_usec, msg.target_system, msg.target_component
                ) == request:
                    return True
        return False

    try:
        receive(10)
        print('passive', dict(counts), 'PX4', peers)
        if mode != 'ping':
            return
        if len(peers) != 1 or next(iter(peers))[0] in (0, 245):
            raise RuntimeError('need one distinct PX4 autopilot heartbeat')
        peer = next(iter(peers))
        for seq in range(5):
            stamp = time.time_ns() // 1000
            frame = parser.ping_encode(stamp, seq, 0, 0).pack(parser)
            parser.seq += 1
            sent = time.monotonic()
            if os.write(fd, frame) != len(frame):
                raise OSError('short write')
            ok = receive(1, (peer, seq, stamp, 245, 191))
            print(seq, f'{1000*(time.monotonic()-sent):.2f} ms' if ok else 'timeout')
    finally:
        after = counters(fd)
        print('elapsed', time.monotonic()-start, 'bytes', counts['bytes'],
              'error deltas', {k: after[k]-before[k] for k in before if k in after})


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('device', choices=['/dev/ttyAMA0', '/dev/ttyAMA2', '/dev/ttyAMA4'])
    p.add_argument('baud', type=int)
    p.add_argument('mode', choices=['raw', 'listen', 'ping'])
    p.add_argument('--bench-verified', action='store_true', required=True)
    a = p.parse_args()
    if a.mode != 'raw' and a.device != '/dev/ttyAMA4':
        p.error('MAVLink only on confirmed UART4')
    speed = getattr(t, 'B'+str(a.baud))
    if a.baud <= 0:
        p.error('invalid baud')
    print(a.device, a.baud, a.mode, 'ownership requires external check')
    flags = os.O_RDWR if a.mode == 'ping' else os.O_RDONLY
    fd = os.open(a.device, flags | os.O_NOCTTY | os.O_NONBLOCK)
    try:
        fcntl.ioctl(fd, t.TIOCEXCL)
        old = t.tcgetattr(fd)
        cfg = t.tcgetattr(fd)
        tty.cfmakeraw(cfg)
        cfg[2] = t.CLOCAL | t.CREAD | t.CS8
        cfg[4:6] = [speed, speed]
        try:
            t.tcsetattr(fd, t.TCSANOW, cfg)
            run(fd, a.mode)
        finally:
            t.tcsetattr(fd, t.TCSANOW, old)
    finally:
        os.close(fd)


if __name__ == '__main__':
    main()
