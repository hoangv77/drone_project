# CM5 UART4 live signal investigation · 14 December 2026

**BLOCKED** · 19:53 CST on the native CM5. No operator safety confirmation or receive approval arrived before reporting. This account cannot read the tty or inspect all owners. Current physical PX4 transmission is unverified. No hardware capture began. No flight clearance.

## Evidence and decision

| Observation | Raw bytes | Valid v1 / v2 | Heartbeats, senders, rejected frames | RX and error deltas |
|---|---:|---|---|---|
| Two earlier operator rounds including rewiring | 0 each | None possible | 0 heartbeats, no IDs, rejects unreported | Unknown |
| Operator's latest 15 s after connector replacement | 0 | None possible | No data to parse | Unknown |
| This session, 0 of 3 windows started | Unmeasured | Unmeasured | Unmeasured | RX, frame, parity, overrun, buffer overrun and break unmeasured |

The supplied manual result was `Total bytes received: 0`. No fresh receive timestamps exist. Historical silence ends at the userspace raw read. The path from current PX4 output through the connector, CM5 RX and Linux delivery remains unresolved. No valid MAVLink established. Enumeration alone cannot establish reception. A FAIL requires verified powered transmission and completed observations.

**QGroundControl is not ready.** The loaded service requires /dev/ttyACM0 at 2000000. Intended /dev/ttyAMA4 at 921600 is absent from that invocation. TCP 5760 is the reported router port. Even an open listener would prove nothing about the source. Require repeated CRC-valid traffic with expected IDs and heartbeat correlated to the physical PX4 before a separate integration test. No service started, UART opened, vehicle command sent or deployment changed.

## Prior evidence reviewed

- diagnostics/cm5-uart4-20261214 (50c6713) and docs/cm5-uart4-investigation-20261214 (55f7cff) record two silent rounds, earlier mux and ownership checks and roughly 13,200 B/s reported TX. The operator separately cites about 12,800 B/s with zero TX errors. Neither software report proves present electrical output. Historical /dev/ttyS3 Onboard v1, 921600 without flow control remains unverified today.
- diagnostics/cm5-new-connector-retest-20261214 (85d89d9) and diagnostics/cm5-new-connections-live-retest-20261214 (3806614) lacked post-change native captures. This session resolves host visibility only.
- [Wiring reference](../DRONE_WIRING_REFERENCE.md) and [TELEM2 inspection](../qa/cm5-telem2-uart.md) describe candidate header positions. Their earlier disabled state predates today's registration. Installed pad routing remains unverified.

## Native checks performed

```bash
date -u; uname -m; hostname; ls -ld /proc/device-tree/model /dev/ttyAMA4 /run/systemd/system ~/mavlink-test
tr -d "\0" </proc/device-tree/model; echo; ps -p 1 -o comm=; id
cat /etc/systemd/system/drone-mavlink-router.service
ls /etc/mavlink-router; cat /etc/mavlink-router/main.conf
ls -l /proc/1/fd | head
fuser -v /dev/ttyAMA4 2>&1 |head
~/mavlink-test/bin/python -c 'from pymavlink.dialects.v20 import common;print(common.__file__)'
date -u
readlink -f /sys/class/tty/ttyAMA4/device
readlink -f /sys/class/tty/ttyAMA4/device/../../driver
systemctl is-active drone-mavlink-router.service mavlink-router.service
systemctl show drone-mavlink-router.service -p ExecStart
ls -l /dev/ttyAMA4
test -r /dev/ttyAMA4 && echo readable || echo denied
sudo -n -l
ls /proc/tty/driver
command -v pinctrl
ls -d /sys/kernel/debug/pinctrl
journalctl -k -b --no-pager | grep -Ei 'ttyAMA4|1f00040000' | tail -10
```

Initial 2026-12-15 01:51:28 UTC inventory showed aarch64, drone, Raspberry Pi Compute Module 5 Rev 1.0, systemd PID 1, uid 1000 without dialout. ExecStartPre checks USB. No /etc/mavlink-router/main.conf. Python 3.12 common dialect available. No fuser output, but /proc/1/fd denied, so exclusive availability unknown. Elevated execution permission check still denied read access. No pinctrl executable found. Current mux, effective termios and guest agent state unverified. Filtered boot log shows registration without matching errors.

```text
Tue Dec 15 01:53:07 UTC 2026
/sys/devices/platform/axi/1000120000.pcie/1f00040000.serial/1f00040000.serial:0/1f00040000.serial:0.0
/sys/bus/platform/drivers/pl011-axi
inactive
inactive
ExecStart={ path=/usr/bin/mavlink-routerd ; argv[]=/usr/bin/mavlink-routerd /dev/ttyACM0:2000000 ; ignore_errors=no ; start_time=[n/a] ; stop_time=[n/a] ; pid=0 ; code=(null) ; status=0/0 }
crw-rw---- 1 root dialout 204, 68 Dec 14 14:43 /dev/ttyAMA4
denied
sudo: a password is required
ls: cannot open directory '/proc/tty/driver': Permission denied
ls: cannot access '/sys/kernel/debug/pinctrl': Permission denied
Dec 14 14:43:13 drone kernel: pl011-axi 1f00040000.serial: cts_event_workaround enabled
Dec 14 14:43:13 drone kernel: 1f00040000.serial: ttyAMA4 at MMIO 0x1f00040000 (irq = 149, base_baud = 0) is a PL011 AXI
```

## Ranked checks

Order reflects diagnostic priority. Evidence does not distinguish the first five causes.

| Rank and hypothesis | Support | Counterevidence or limit | Status and decisive check |
|---|---|---|---|
| 1. PX4 silent now | No current status, prior silence | Earlier TX rate only | Unresolved. Correlate live TELEM2 status with TX waveform |
| 2. Software TX without electrical output | Earlier TX despite empty reads | No simultaneous measurement | Unresolved. Compare status and TX at source |
| 3. Connector or conductor open | No delivery after wiring changes | Replacement weakens single defective plug theory | Unresolved. Unpowered end-to-end continuity |
| 4. Mirrored orientation | Same mapping could persist across replacements | Reported pin numbers match plan | Unresolved. Verify contact face and actual pad |
| 5. Ground or power | Either can prevent reception | Ground previously reported, CM5 running | Unresolved. Verify ground continuity and stable supplies |
| 6. CM5 receiver or driver | Empty reads and missing counters | Driver bound, previously correct mux | Unresolved. Compare RX waveform, mux, owners and RX deltas |
| 7. Framing or runtime configuration | Effective settings unknown | Historical baud matched, mismatch often yields corrupt bytes | Unresolved. Decode timing and compare termios and error deltas |
| 8. Parser | No valid frames reported | Zero raw bytes precede parsing | Ruled out as cause of raw silence. Test both versions once bytes exist |

## Supervised next measurement

1. Qualified operator to verify power disconnected before continuity checks. Confirm connector orientation against board markings on NxtPX4v2 and Waveshare CM5-NANO-B Rev1.2. Check TELEM2 TX (PB9) to GPIO13 RX (header 33), common ground and isolation from adjacent contacts. Verify GPIO12 TX (32) goes to FC RX independently.
2. Before power require removed propellers, secured aircraft, safe wiring, stable supply and disarmed PX4 confirmed by operator. Keep router, ROS agent and autonomy inactive. Stop if any condition changes.
3. With compatible high-impedance instrumentation and verified safe ground reference compare existing traffic at TX and GPIO13 during the same interval. Record levels, timestamps and 921600 8N1 decode. Silent TX directs investigation upstream. TX only points to interconnect. Clean RX with no driver increments directs attention to mux or receiver. Increasing RX without reads warrants ownership and line discipline checks. Software cannot establish continuity.

## Operator commands pending approval

```bash
date -u
sudo fuser -v /dev/ttyAMA4
sudo grep -HE '^4:' /proc/tty/driver/*
sudo grep -HE 'pin (12|13) ' /sys/kernel/debug/pinctrl/*/pinmux-pins
```

Stop if ownership uncertain. Only after explicit approval and safety checks run the following existing local helper. It uses read-only access with temporary raw settings and restores termios on normal exit. No input flush. First and last times are UTC userspace reads. Rejected counts parser errors starting with a frame marker, an estimate of invalid candidates. Unknown dialect IDs are separate. The parser spans windows. Missing counters remain unknown. Only a shortened pseudoterminal smoke test ran, excluded from results.

```bash
sudo -u drone -g dialout /home/drone/mavlink-test/bin/python /home/drone/retest-1214/observe.py
```

```python
import os, termios as t, time, datetime, select, array, fcntl, collections, tty
from pymavlink.dialects.v20 import common
def stamp():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()
def counters():
    v=array.array('i',[0]*20)
    try:
        fcntl.ioctl(fd,0x545D,v,True)
        return dict(zip(('rx','frame','overrun','parity','break','buf_overrun'),[v[i] for i in (4,6,7,8,9,10)]))
    except OSError as e:
        print('TIOCGICOUNT unavailable',e)
fd=os.open('/dev/ttyAMA4',os.O_RDONLY|os.O_NONBLOCK|os.O_NOCTTY)
try:
    fcntl.ioctl(fd,t.TIOCEXCL)
    old=t.tcgetattr(fd)
    print('original',old)
    cfg=t.tcgetattr(fd)
    tty.cfmakeraw(cfg)
    cfg[0]=0
    cfg[2]=t.CLOCAL|t.CREAD|t.CS8
    cfg[4]=cfg[5]=t.B921600
    try:
        t.tcsetattr(fd,t.TCSANOW,cfg)
        a=t.tcgetattr(fd)
        print('effective',a)
        mask=t.CSIZE|t.CREAD|t.PARENB|t.CSTOPB|t.CRTSCTS
        if a[4:6]!=cfg[4:6] or a[2]&mask!=t.CS8|t.CREAD or a[0] or a[3]&(t.ICANON|t.ECHO):
            raise RuntimeError('settings mismatch')
        parser=common.MAVLink(None)
        parser.robust_parsing=True
        for run in range(1,4):
            counts=collections.Counter(raw=0,v1=0,v2=0,heartbeat=0,rejected=0,bad_bytes=0,unknown=0)
            ids=collections.Counter()
            first=last=None
            before=counters()
            print(run,stamp(),before,flush=True)
            end=time.monotonic()+15
            while (left:=end-time.monotonic())>0:
                if not select.select([fd],[],[],left)[0]: break
                data=os.read(fd,8192)
                if not data: raise RuntimeError('hangup')
                last=stamp()
                first=first or last
                counts['raw']+=len(data)
                for m in parser.parse_buffer(data) or []:
                    typ=m.get_type()
                    if typ=='BAD_DATA':
                        counts['bad_bytes']+=len(m.data)
                        counts['rejected']+=int(m.data[0] in (253,254))
                    elif typ.startswith('UNKNOWN'):
                        counts['unknown']+=1
                    else:
                        counts['v1' if m.get_msgbuf()[0]==254 else 'v2']+=1
                        counts['heartbeat']+=int(typ=='HEARTBEAT')
                        ids[m.get_srcSystem(),m.get_srcComponent()]+=1
            after=counters()
            print(stamp(),first,last,counts,ids,after,'delta',
                  {k:after[k]-before[k] for k in before} if before and after else None,flush=True)
    finally:
        t.tcsetattr(fd,t.TCSANOW,old)
finally:
    os.close(fd)
```
