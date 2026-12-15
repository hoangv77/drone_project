# CM5 UART4 MAVLink diagnosis — 2026-12-14

**FAIL — no received bytes. Root cause UNVERIFIED.** The leading suspect is the path from TELEM2 TX to GPIO13, including the ground reference. The missing observation is whether a valid waveform reaches pin 33. No UART was opened, no tests repeated, no commands sent to PX4 and no runtime changes made. UART0/TELEM1 left untouched.

## Evidence reused

- **PASS** (operator, native host) — /dev/ttyAMA4 existed at 204:68 with no competitor. RP1 GPIO12/13 assigned to UART4. PX4 reported TELEM2 MAVLink at 921600, flow control off, about 13,200 B/s TX and zero TX errors. This measures software activity only.
- **FAIL** (operator) — two passive rounds including after rewiring delivered 0 bytes and 0 heartbeats. Pins 32/33/34 and dedicated wires reported. **UNVERIFIED** continuity, signal levels and actual routing.
- GPS communication now **PASS**, satellite fix **UNVERIFIED** (none acquired). Independent of TELEM2. No flight assessment.

## Read-only command record

Selected commands and abbreviated outputs from this session. Host kernel and DT visible, device and process visibility restricted.

| Check | Commands or inspection | Result |
|---|---|---|
| Platform | `uname -a`, `cat /proc/device-tree/model`, `systemd-detect-virt` | **PASS** 6.8.0-1068-raspi aarch64, Compute Module 5 Rev 1.0, none. Module revision does not identify carrier revision. |
| Boot | `grep -Ev '^#\|^$' /boot/firmware/config.txt` (alternation), `cat /proc/cmdline` | **PASS** final [all] uart4-pi5, enable_uart=1, SPI, I²C, audio, KMS and dwc2 present. Console tty1. No explicit competing UART4 overlay. |
| DT | Read aliases/serial4, status, compatible, pinctrl-names and `od -tx1` on pinctrl-0 under /proc/device-tree | **PASS** /axi/pcie@120000/rp1/serial@40000, okay, arm,pl011-axi, default, 00 00 00 d1. |
| Pin claims | Python pathlib scan of RP1 pins containing gpio12/13, matching group or parent phandle to pinctrl-N cells | **PASS** d1 uart4 pin_txd gpio12, pin_rxd gpio13. SPI5 at 64000 disabled. No other enabled match. uart-has-rtscts present but no CTS/RTS group selected. Runtime flow control unknown. |
| Binding | In /sys/class/tty/ttyAMA4, `cat uevent iomem_base irq uartclk flags console`, `realpath device`, inspect platform driver and of_node links | **PASS** ttyAMA4 204:68, 0x1F00040000, IRQ 149, pl011-axi, matching DT node, console N. |
| Kernel | `journalctl -k -b -g 'ttyAMA4\|1f00040000\|pin (12\|13) '`, pin conflict log search, `cat device/power/runtime_status` in tty directory | Registered PL011 AXI, cts_event_workaround enabled, no matching claim failure. **UNVERIFIED** active clock. base_baud=0, uartclk=0 and suspended while unused cannot establish baud or power state during sampling. |
| Access | `id`, `ls -l /dev/ttyAMA4 /dev/gpiochip*`, `find /proc/[0-9]*/fd -lname '*ttyAMA4*'`, `cat /run/udev/data/c204:68` | **UNVERIFIED** here. UID 1000, groups drone/nogroup, nodes absent, no visible matching descriptor. ID_MM_CANDIDATE=1 indicates probe eligibility only. Native ACLs and transient owners unknown. |
| Counters | `ls -l /proc/tty/driver/ /proc/tty/driver/AMBA /sys/kernel/debug/pinctrl`, `grep AMA /proc/tty/drivers`, inspect ttyAMA4 sysfs and /proc/interrupts | **UNVERIFIED** permission denied for driver directory, AMBA path and pinctrl. AMBA existence unknown. ttyAMA registered 204 minors 64–77. No exposed tty statistics or matching active IRQ row. No RX, framing, parity or overrun counts available. |

## Documentation reconciliation

Read [wiring reference](../DRONE_WIRING_REFERENCE.md), [QA inspection](../qa/cm5-telem2-uart.md) and [earlier diagnostic](CM5_ESC_GPS_UART_DIAGNOSTIC_2026-12-14.md). GitHub default-branch searches for UART4, ttyAMA4 and TELEM2 returned no indexed hits even for known files, so coverage is incomplete. Disabled UART4, missing LXD endpoint, deferred setup and earlier GPS silence describe older observations. The current host DT supersedes the disabled state. Guest exposure is a separate question.

[MicoAir manual](https://micoair.com/en/docs/flight-controller/nxtpx4/nxtpx4v2-flight-controller-manual) and upstream hkust_nxt-dual [board header](https://github.com/PX4/PX4-Autopilot/blob/main/boards/hkust/nxt-dual/nuttx-config/include/board.h) agree on UART4 TX PB9 and RX PB8. [PX4 target](https://github.com/PX4/PX4-Autopilot/blob/main/boards/hkust/nxt-dual/default.px4board) assigns TEL2 to /dev/ttyS3. Installed build unverified. FC numbering is independent of Linux.

[Waveshare schematic](https://files.waveshare.com/wiki/CM5-NANO-B/CM5-NANO-B-Sch.pdf) includes PI1, GPIO12/13 and P26/P23 labels. No clear contradiction found. Extracted text alone cannot verify diagram alignment or installed Rev1.2 traces. Treat the repository mapping as **candidate** pending inspection. PB9 TX → 33 GPIO13 RX (P23), PB8 RX ← 32 GPIO12 TX (P26), GND ↔ 34. P labels are not header positions. Leave 5V disconnected. Verify connector viewing direction on the unit.

## Ranked explanations

1. Open, mirrored or misidentified contact, missing common reference or carrier routing mismatch. Rewiring can preserve the same orientation error or defective crimp. A fault confined to CM5 TX would not explain absent unsolicited telemetry.
2. No usable TX at the selected FC contact. Wrong physical port, deployed target/instance mismatch or failed output remain possible despite TX accounting.
3. Electrical degradation, incompatible levels or damaged input. No waveform or error counters to distinguish them.
4. Software remains possible. Verify the reader actually opened the native node, counted raw bytes before parsing and used 921600 8N1, CREAD, raw mode and no flow control. Canonical buffering, discarded errors, competing reads or driver resume failure can hide traffic. Baud mismatch usually corrupts bytes. MAVLink parsing alone cannot explain a genuine raw zero.

## Next checks — operator approval required

1. With power removed, inspect connector orientation, header pin 1, seating and crimps. Meter the isolated harness end to end including ground and check for shorts to adjacent contacts or supply.
2. Under approved bench power, use a suitably referenced high-impedance scope at FC TX and then pin 33. Check idle level, amplitude and edges against 3.3 V logic. Decode existing traffic at 921600 8N1 (~1.085 µs per bit). Silence at source directs attention to FC routing/build. Loss between points isolates the interconnect.
3. If clean frames reach 33, inspect native ACLs, owners and live mux. During an approved receive-only capture compare reader settings, active clock, IRQ activity and TIOCGICOUNT deltas on the reader's existing descriptor if supported. Rising RX with no delivery implicates the reader or line discipline. Flat RX with valid input prioritizes mux, input hardware or driver investigation.
