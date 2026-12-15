# CM5 new connections live retest · 14 December 2026

**Resolution unknown. All three live observations are BLOCKED.** No powered test was performed. Safety confirmation, UART4 approval and native samples were unavailable at publication. No flight clearance. No service, firmware, boot or parameter changes.

The connector hypothesis requires repeated valid traffic from the physical PX4 on each affected link. GPS reception, navigation fix and estimator use require separate evidence.

| Link | Previous evidence | Current evidence | Status | Blocker and next supervised action |
|---|---|---|---|---|
| TELEM2 UART4 MAVLink | Two zero-byte rounds, zero heartbeats despite reported PX4 TX | No tty visible or capture interval. Bytes, frames, heartbeat count, IDs, reception times, arm state and error deltas unmeasured | BLOCKED | Verify native ownership and collect the approved 15 s sample below |
| TELEM1 UART2 ROS 2 | CM5 UART0 passthrough verified previously, Agent last inactive | Host node absent here, LXD client failed before guest inspection | BLOCKED | Confirm mapping and runtime access, then identify service state and physical client before subscribing |
| GPS1 UART1 | Operator reported UBX 115200, driver OK, 1237 B/s, 8 Hz, fix 0, zero satellites used | No authorized telemetry or USB console sample | BLOCKED | Collect driver and uORB output below, then check fix and fusion independently |

## Fresh access checks

```text
cat /proc/1/comm
codex
ls -l /dev/ttyAMA{4,0}
Both paths returned No such file or directory
timeout 3 fuser -v /dev/ttyAMA4 /dev/ttyAMA0
Cannot open a network socket. Both filenames absent.
grep -iE 'UART4|UART0' /proc/tty/driver/ttyAMA
Permission denied
timeout 4 lxc info drone-ros2
cannot create XDG_RUNTIME_DIR folder "/run/user/1000/snap.lxd" ... read-only file system
timeout 3 systemctl is-active drone-agent drone-stack
Failed to connect to bus: Operation not permitted
timeout 4 getent hosts github.com
exit 2
timeout 4 git ls-remote https://github.com/hoangv77/drone_project.git HEAD
Could not resolve host: github.com
```

Native escalation unavailable in this session. GitHub connector reads succeeded. No inference about native device absence, service failure or electrical continuity follows from these errors.

## Roadmap and decision criteria

1. **UART4 pending.** PASS requires repeated valid physical PX4 frames with consistent sender and source attribution. Bytes without valid frames are PARTIAL. Zero bytes are FAIL only with a verified free receiver, effective configuration, powered transmitting source and completed window. If silent, power down and verify connector orientation, crimps, common ground, TX to GPIO13/header 33 and RX to GPIO12/header 32, shorts and continuity. Leave 5 V disconnected. Have a qualified operator compare TELEM2 TX and receiver waveforms if needed.
2. **ROS pending.** Current passthrough, runtime permissions, Agent dependencies and session, ROS discovery and fresh samples are each unverified. The prior inactive state does not establish a current cause. Keep PX4 1.14.3 telemetry only. No activation authorized here.
3. **GPS pending.** Driver, input B/s, publication Hz, sample age, satellites, fix, eph/epv, active estimator GNSS fusion, local and global position validity and magnetometer ID are all unknown. Check the external compass identity separately. An internal magnetometer alone cannot verify the module.

Reviewed main ab99c44 including wiring, UART QA, ESC/GPS/UART diagnostic, safety and CM5 compatibility, diagnostics/cm5-uart4-20261214 50c6713 (root cause report), docs/cm5-uart4-investigation-20261214 55f7cff and diagnostics/cm5-new-connector-retest-20261214 85d89d9 (post-connector report). Later UART observations supersede early overlay notes. GPS numbers above use the supplied later baseline.

The following commands are for operator handoff only. The capture passed Python syntax and common dialect import checks. Hardware behavior remains untested.

## Native evidence collection

Only after operator verification of safe wiring and power, propellers removed, aircraft secured, autonomy inactive and PX4 disarmed. Stop on any change or uncertainty. Run on the native CM5. Return timestamped text without coordinates or credentials.

### 1. UART4

```bash
date -u
id
ls -l /dev/ttyAMA4 /dev/ttyAMA0
timeout 4 sudo -n fuser -v /dev/ttyAMA4 /dev/ttyAMA0
```

Require complete owner visibility and an idle UART4. Stop if ownership is uncertain. With explicit receive approval only, confirm physical TELEM2 transmission using QGC console `mavlink status` and exclude replay. This temporarily applies raw 8N1 settings to the free port and restores them on normal exit. No router or serial writes.

```bash
timeout 22 ~/mavlink-test/bin/python - <<'PY'
import os, time, select, termios as t, tty, array, fcntl, collections
from datetime import datetime, timezone
from pymavlink.dialects.v20 import common as m
def utc(): return datetime.now(timezone.utc).isoformat()
def errors():
    a=array.array('i',[0]*20)
    try: fcntl.ioctl(fd,0x545D,a,True)
    except OSError as e: return str(e)
    return dict(zip('rx tx frame overrun parity break buffer_overrun'.split(),a[4:11]))
p=m.MAVLink(None)
p.robust_parsing=True
fd=os.open('/dev/ttyAMA4',os.O_RDONLY|os.O_NOCTTY|os.O_NONBLOCK)
old=t.tcgetattr(fd)
try:
    fcntl.ioctl(fd,t.TIOCEXCL)
    tty.setraw(fd,t.TCSANOW)
    a=t.tcgetattr(fd)
    a[2]=(a[2]|t.CLOCAL|t.CREAD)&~(t.CRTSCTS|t.CSTOPB)
    a[4]=a[5]=t.B921600
    t.tcsetattr(fd,t.TCSANOW,a)
    b=t.tcgetattr(fd)
    assert b[4:6]==a[4:6] and not b[2]&t.CRTSCTS
    print(utc(),'921600 raw',b[:6],errors(),flush=True)
    n=h=0
    counts=collections.Counter()
    first=last=None
    end=time.monotonic()+15
    while time.monotonic()<end:
        if not select.select([fd],[],[],0.1)[0]: continue
        data=os.read(fd,4096)
        if not data: raise IOError('hangup')
        n+=len(data)
        stamp=utc()
        first=first or stamp
        last=stamp
        for msg in p.parse_buffer(data) or []:
            if msg.get_type().startswith(('BAD_DATA','UNKNOWN')): continue
            src=(msg.get_srcSystem(),msg.get_srcComponent())
            counts[src]+=1
            if msg.get_type()=='HEARTBEAT':
                h+=1
                print(stamp,src,'autopilot',msg.autopilot,'armed',bool(msg.base_mode&128))
                if msg.base_mode&128: raise SystemExit('STOP armed indication')
    print(utc(),'bytes',n,'first/last',first,last,'valid common frames',sum(counts.values()),counts,'heartbeats',h,errors())
finally:
    try: t.tcsetattr(fd,t.TCSANOW,old)
    finally: os.close(fd)
PY
```

### 2. UART0 and guest

```bash
timeout 5 lxc config show drone-ros2 --expanded | grep -C5 -E 'ttyAMA0|/dev/px4'
timeout 12 lxc exec drone-ros2 -- bash -c '
date -u
ls -l /dev/px4
id drone-runtime
runuser -u drone-runtime -- sh -c "test -r /dev/px4 && test -w /dev/px4 && echo access-ok || echo access-denied"
fuser -v /dev/px4
systemctl show drone-agent drone-stack -p ActiveState -p SubState -p Result -p MainPID -p ExecStart -p EnvironmentFiles
systemctl cat drone-agent drone-stack | grep -E "ROS_DOMAIN_ID|PROFILE|921600|/dev/px4|EnvironmentFile"
journalctl -u drone-agent -n 15 --no-pager
command -v MicroXRCEAgent && ldd "$(command -v MicroXRCEAgent)"
'
```

Check the actual service executable and deployment environment if PATH differs. Verify 921600, domain 0, matching legacy_1_14_passive build and runtime, inactive stack, active authorized Agent owning the mapped port and physical PX4 session (`uxrce_dds_client status` in QGC). If inactive, return service evidence and obtain separate approval before activation. Only in the verified session with no simulator or replay, run in the sourced guest ROS shell as drone-runtime.

```bash
date -u
printenv ROS_DOMAIN_ID
timeout 6 ros2 topic info -v /fmu/out/vehicle_status
timeout 10 ros2 topic echo /fmu/out/vehicle_status --qos-reliability best_effort --field timestamp | head -n 10
date -u
```

Compare advancing timestamps against synchronized time and source identity. Discovery alone cannot establish freshness.

### 3. USB QGroundControl MAVLink Console

Run one line at a time on the physical controller. Stop each after five seconds with Ctrl+C. Repeat sensor_gps after two seconds. Remove all geographic coordinates including references and home before returning output.

```text
gps status
uorb top
listener sensor_gps
ekf2 status
listener estimator_status_flags
listener vehicle_local_position
listener vehicle_global_position
listener sensor_mag
```
