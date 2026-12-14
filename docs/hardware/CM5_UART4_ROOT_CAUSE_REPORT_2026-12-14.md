# CM5 UART4 receive failure — 2026-12-14

**FAIL — zero raw bytes in two operator-reported passive rounds, including after rewiring. Root cause unresolved.** First establish whether the existing TELEM2 waveform reaches physical position 33. A heartbeat parser alone cannot explain an empty raw capture.

## Evidence and scope

| Result | Finding |
|---|---|
| PASS · live | CM5 kernel registration, serial4 alias, pinctrl selection and driver agree. No competing enabled DT pin group found in the scan below. |
| PASS · operator | Native Ubuntu host had /dev/ttyAMA4 (204:68), no competing opener, GPIO12/13 assigned to UART4. PX4 TELEM2 MAVLink at 921600, flow control off, about 13,200 B/s TX and zero reported TX errors. These are software counters. |
| FAIL · operator | Both captures produced zero bytes and zero heartbeats. No repeat performed. |
| UNVERIFIED | Host access for the capture identity, effective receive settings during capture, independent mux and ownership readback, error counts, installed routing, continuity and waveform. |

This session shares CM5 kernel information but sees PID 1 as codex and an overmounted /dev. Its missing device nodes do not contradict native enumeration. No serial device opened, no transmission, service start, configuration change or UART0 intervention.

## Read-only command record

Commands grouped by purpose. Outputs condensed.

```sh
uname -r
cat /proc/device-tree/model /proc/1/comm
findmnt -no FSTYPE /dev
id
# 6.8.0-1068-raspi, Compute Module 5 Rev 1.0, codex
# devtmpfs then tmpfs, uid 1000 groups drone and nogroup

grep -En '^[^#[:space:]]' /boot/firmware/config.txt
cat /proc/cmdline
cat /proc/device-tree/aliases/serial4
# [all] line 61 dtoverlay=uart4-pi5, no ctsrts
# enable_uart=1, SPI/I2C/audio, KMS and dwc2 settings, console=tty1
# /axi/pcie@120000/rp1/serial@40000

realpath /sys/class/tty/ttyAMA4/device
cat /sys/class/tty/ttyAMA4/{dev,console,irq,uartclk,flags,custom_divisor}
journalctl -k -b --grep='ttyAMA4|40000.serial' --no-pager
# 1f00040000.serial, 204:68, N, 150, 0, 0x10000000, 0
# PL011 AXI MMIO 0x1f00040000, irq 150, base_baud 0
cat /sys/class/tty/ttyAMA4/device/power/runtime_status
# suspended at inspection. Both AMA0 and AMA4 report uartclk 0.
# Static readings do not establish the active baud or a clock failure.

ls -l /dev/ttyAMA* /dev/gpio*
fuser -v /dev/ttyAMA4
systemctl is-active serial-getty@ttyAMA4.service
# Nodes hidden, fuser failed, bus denied. Host mode/ACL and getty unknown.
ls /proc/tty/driver /sys/kernel/debug/pinctrl
ls -l /proc/tty/driver/{AMBA,serial}
ls /sys/class/tty/ttyAMA4/
grep -Ei '150:|uart|pl011' /proc/interrupts
# proc driver and debugfs denied, AMBA existence unknown.
# No tty RX/error attributes or matching IRQ output visible.
```

Python pathlib resolved the platform driver to pl011-axi and of_node to the serial4 target (okay, arm,pl011-axi). Under /sys/firmware/devicetree/base the scan indexed phandles, followed pinctrl-[0-9]* cells and checked descendant pins properties for gpio12/13. Default 0xd1 selected rp1_uart4_12_13, pin_txd gpio12 and pin_rxd gpio13, both uart4. Only other match was disabled SPI5 at spi@64000 on GPIO13–15. This scan cannot exclude runtime GPIO consumers. No pinctrl executable found. Boot journal search showed registration without a matching UART error. Missing counters are **unknown**, never zero. TIOCGICOUNT was skipped because it requires an open descriptor.

## Documentation reconciliation

Reviewed [wiring](../DRONE_WIRING_REFERENCE.md), [QA](../qa/cm5-telem2-uart.md) and [earlier diagnostic](CM5_ESC_GPS_UART_DIAGNOSTIC_2026-12-14.md). GitHub code searches for ttyAMA4, UART4 and TELEM2 yielded no indexed hits despite known references. Commit search for diagnostic identified the earlier report (ab99c448). Search coverage is incomplete.

Earlier disabled UART4, guest invisibility, prospective enumeration and proposed 115200 describe a previous state. Current host evidence supersedes them. Existing TELEM1 XRCE baud was never evidence for TELEM2. Operator now reports GPS data via PX4 without a satellite fix, independent of this link.

[MicoAir manual](https://micoair.com/en/docs/flight-controller/nxtpx4/nxtpx4v2-flight-controller-manual) confirms TELEM2 UART4 TX PB9 and RX PB8. The linked underside image could not be independently retrieved. [Waveshare schematic](https://files.waveshare.com/wiki/CM5-NANO-B/CM5-NANO-B-Sch.pdf) identifies GPIO12/13. Module connector numbers, P labels and physical header numbers are distinct. No confirmed vendor signal contradiction found. Retain the QA header map as a candidate pending Rev1.2 inspection. Module model revision does not identify carrier revision.

Operator confirms separate wires at 32/33/34. Intended paths are PB9 TX → 33 GPIO13 RX, 32 GPIO12 TX → PB8 RX, and common ground at 34. Keep 5 V disconnected. The reverse signal wire alone cannot explain lost inbound data with flow control off.

## Ranked hypotheses and approval gates

1. **Open or misidentified TX-to-RX path or ground.** Persistent silence fits a shared orientation, crimp, pad or reference problem across both attempts. Rewiring reduces the likelihood of one loose connection.
2. **No usable signal at the FC contact.** Wrong physical port, output routing or electrical fault remains possible despite PX4 accounting.
3. **Host capture or receive failure.** Wrong descriptor or namespace, ignored read errors, disabled receiver, canonical buffering, competing reader or runtime mux change remain possible. Baud mismatch usually yields corrupt data but framing errors and input filtering can suppress delivery. Driver or input damage remains possible if a valid waveform arrives.

Obtain operator approval before further bench work. Leave TELEM1 untouched.

1. With power removed, inspect connector viewing side, pin 1, carrier markings and crimps. With a multimeter verify each isolated path above and check for shorts to adjacent contacts, supply and ground.
2. With approved safe bench power and suitable high-impedance probing, observe existing traffic relative to verified ground at FC TX then 33. Check idle high, compatible 3.3 V levels, edges and roughly 1.085 µs bit time. Decode passively at 921600 8N1. Silence at source directs investigation to FC output. Loss between points implicates routing or harness. Valid frames at 33 prioritize host RX.
3. If frames reach 33, verify native node permissions, reader identity, descriptor, read results, mux and consumers during an approved capture. Inspect existing descriptor settings for CREAD, raw mode, baud, filtering and flow control. Compare supported RX, framing, parity and overrun counters before and during traffic via available driver files or TIOCGICOUNT on the existing descriptor. Rising RX with empty reads favors userspace handling. Flat RX with a verified waveform warrants receiver, clock and driver investigation.

No flight-readiness conclusion.
