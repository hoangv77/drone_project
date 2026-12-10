# DRONE WIRING REFERENCE — current, proposed and unverified connections

**Project:** `hoangv77/drone_project`  
**Last reviewed:** 2026-12-09  
**Status:** Planning and evidence reference, **NOT** a verified build schematic, as-built pin map or authorization to solder/power/fly.

> **For ChatGPT, Codex and future collaborators:** Read this document **and the linked device manuals** before advising on wiring. Maintain the distinctions **OBSERVED/REPORTED**, **DOCUMENTED CANDIDATE**, **NOT VERIFIED**, and **BLOCKED**. **Never assume a documented candidate has actually been soldered or tested.** A user's physical confirmation supersedes any plan only after it is recorded. Use the exact board revision and connector viewing orientation; do not infer pin position from wire colors or a generated illustration.

## 1. Hardware identity and known architecture

| Device | Identity / evidence | State |
| --- | --- | --- |
| Companion computer | Raspberry Pi Compute Module 5 on **Waveshare CM5-NANO-B Rev1.2** carrier, identified from user photo; Ubuntu host and ROS 2 Humble inside `drone-ros2` LXD | OBSERVED/REPORTED |
| Flight controller | **MicoAir NxtPX4v2**, firmware console `HKUST_NXT_DUAL`, PX4 **1.14.3**, reported Git hash `4a0e65f2331b23b9c8352656e9ccb6edeaea5d6c` | OBSERVED/REPORTED |
| ESC | **MicoAir Bluejay-4IN1-33A**, four brushless motors wired, propellers removed during bench work | OBSERVED/REPORTED; outputs unverified |
| Position receiver | M10 Ultra GNSS with QMC5883L magnetometer, reported connected by one cable to FC GPS1/UART1 | PHYSICALLY REPORTED; operation unverified |
| RC receiver | Dedicated radio-control board observed, model, interface wiring and protocol not yet positively identified | NOT VERIFIED |
| Ground station | QGroundControl tablet on Wi-Fi, connected to CM5 `drone.local` and host `drone-mavlink-router.service` | Previously working |
| Optional vision | Camera + AprilTag/ROS 2 software planned; exact camera cable/power/interface not documented as installed | PROPOSED |

**Reference links:** [MicoAir NxtPX4v2 manual](https://micoair.com/en/docs/flight-controller/nxtpx4/nxtpx4v2-flight-controller-manual), [MicoAir Bluejay ESC manual](https://micoair.com/en/docs/esc/esc), [Waveshare CM5-NANO-B schematic](https://files.waveshare.com/wiki/CM5-NANO-B/CM5-NANO-B-Sch.pdf).

## 2. Current and proposed connection matrix

| From | To | Data/power path | Status and important caveats |
| --- | --- | --- | --- |
| PX4 **TELEM1 / UART2** | CM5 carrier UART0, Linux `ttyAMA0`; LXD `/dev/px4` | **Micro XRCE-DDS**, 921600 baud | **PREVIOUSLY VERIFIED** passive PX4→ROS telemetry; current process ownership and service enablement require recheck. Existing CM5 pins correspond to GPIO14 TX/header 8, GPIO15 RX/header 10, common GND; verify the installed wires before assuming they match. |
| PX4 **USB-C** | CM5 USB-A | USB CDC serial `/dev/ttyACM0` → host MAVLink router | **PREVIOUSLY WORKING** QGroundControl transport. Preserve as fallback. USB powering the FC does **not** establish correct aircraft battery power. |
| CM5 Wi-Fi / router | QGroundControl tablet | Wi-Fi + TCP through `drone.local` | **PREVIOUSLY WORKING**. Do not assume the router TCP port or active process without inspection. |
| PX4 **TELEM2 / UART4** | CM5 GPIO12/13 | Future **MAVLink UART** | **PROPOSED ONLY**, **NOT CURRENTLY ENABLED**, hardware pad continuity and soldering unconfirmed. Detailed candidate below. User subsequently **deferred** UART4 work. |
| PX4 **GPS1 / UART1** | M10 Ultra GPS (and potentially compass wiring) | GNSS UART; compass must have compatible external I²C if used | **REPORTED PLUGGED IN**, **NOT WORKING/NOT VALIDATED**. PX4 diagnostics showed 0 bytes/s, baud 0, no fresh `sensor_gps`. USB-only FC power may not enable peripheral rails. |
| PX4 **RC / UART5** | RC receiver | SBUS one-wire or CRSF/ELRS bidirectional UART, depending on identified receiver | **PROPOSED/UNVERIFIED**. Model/protocol/pinout must be confirmed. Do not assume SBUS from a generic drawing. |
| Flight battery | Bluejay 4-in-1 ESC battery leads | Raw battery VBAT/GND | **REPORTED CONNECTED**; exact pack voltage, polarity, solder integrity, powered acceptance not verified. |
| ESC 8-pin harness | FC 8-pin ESC connector | **VBAT, GND**, motor-control lines M1–M4/PWM1–4, current sense, and nonmatching optional telemetry/NC contacts | **REPORTED PLUGGED IN; POWER FAULT BLOCKED**. FC **does not boot from battery/ESC harness** in user's latest checks but boots from USB. Do not assume pins or harness orientation correct; resolve off-power continuity and safe power measurements with hardware student. See detail below. |
| ESC motor pads | Four brushless motors | Three phase leads per motor | **REPORTED CONNECTED**; physical motor order, spinning direction and channel assignments unverified. |
| Flight battery / rated power distribution | Separate DC-DC regulator | Battery voltage in → regulated DC out | **REGULATOR PRESENT/REPORTED**; exact model, input, output, connector, rating and distribution are **NOT VERIFIED**. |
| Regulator output (candidate **5V**) | Waveshare CM5-NANO-B power input | Regulated 5V and common GND | **PROPOSED POWER METHOD ONLY**. Validate at connector, voltage, current capability, power-return path and possible USB/backfeed interaction before energizing. No validated as-built regulator-to-Pi pin mapping. |
| Camera | CM5 | USB or camera/MIPI according to actual module | **PROPOSED ONLY**, not a confirmed installed cable. |

## 3. Proposed PX4 TELEM2 / UART4 → CM5 header map (DEFERRED)

This map is taken from the [December 9 CM5 TELEM2 UART inspection](qa/cm5-telem2-uart.md) and official schematics. **Header numbers are standard physical 40-pin positions, not verified physical solder-pad locations on this installed unit.**

| NxtPX4v2 TELEM2 function | CM5-NANO-B | 40-pin header position | Type |
| --- | --- | --- | --- |
| FC **RX** (MCU PB8 / UART4_RX) | **GPIO12**, CM5 UART4 **TX** | **32** | signal |
| FC **TX** (MCU PB9 / UART4_TX) | **GPIO13**, CM5 UART4 **RX** | **33** | signal |
| FC GND | CM5 GND | **34** | ground |
| FC connector 5V | **DO NOT CONNECT** for this UART-only link | — | not used |

Signal rule: **TX→RX, RX→TX, GND→GND**, compatible 3.3V logic, no power wire; do not attach raw battery voltage or GPIO 5V to serial signals. Check the MicoAir underside connector drawing and Waveshare physical header orientation before any soldering.

The inspection identified RP1 UART4 as **disabled**. Candidate CM5 **host** `/boot/firmware/config.txt` setting after an approved change:

```ini
dtoverlay=uart4-pi5
```

Do **not** enable `ctsrts` because GPIO14/15 are already assigned to the existing UART0. Linux **`/dev/ttyAMA4` is an expectation, not verified enumeration**; inspect after a permitted reboot. An unused PX4 MAVLink instance would also have to be configured for TELEM2, matched baud rate (115200 was only an initial candidate), and the existing host router migrated and tested with USB fallback. **No such configuration change is confirmed completed.** User requested to forego UART4 for now.

## 4. Proposed 5V regulator → CM5 power pins (NOT VERIFIED AS BUILT)

Prior conversation proposed using **physical header pin 4 = 5V** and **pin 6 = GND** on the Waveshare 40-pin-equivalent connector. The Waveshare schematic also identifies the normal 5V header positions **2 and 4**, and GND on **6**. These are **standard header-position numbers, NOT evidence of which exposed solder pads in the user photo correspond to them**.

| Regulator wire (only after electrical verification) | Candidate carrier 40-pin header position | Function |
| --- | --- | --- |
| Regulated positive 5V | **4** (alternative **2**) | 5V rail |
| Ground return | **6** | Ground |

**Safety/verification gate:** The actual regulator's make/model, voltage under load, output polarity, load current capability, fuse/protection, board revision mapping, physical pad continuity and whether direct 5V injection bypasses power protection or risks back-feeding USB have **not** been established. **Do not solder or power merely from the above table.** Prefer the board's specified, documented power input if possible. Do not connect unregulated LiPo voltage to the CM5; do not combine USB-C and GPIO 5V sources without verifying the carrier's power topology.

**PX4 power is a separate circuit:** The MicoAir manual specifies the **flight controller power input supports 3–6S battery voltage and includes regulated peripheral outputs**. Its ESC harness has **VBAT and GND** contacts as well as signals. Thus a prior generated infographic saying “ESC harness does NOT power PX4 by itself” or suggesting an external 5V regulator should be wired into a supposed PX4 5V input is **not verified and potentially misleading**. Do not inject 5V into an arbitrary PX4 connector. The real observed fault is that FC fails to boot on the present battery/harness arrangement. Hardware personnel must verify the **exact intended FC power input and harness mapping** before any modification.

## 5. ESC / motor harness candidate functions (NOT A VERIFIED PIN-BY-PIN CONNECTION)

The NxtPX4v2 vendor underside diagram lists the FC's 8-pin ESC connector functions as **GND, VBAT, PWM4, PWM3, PWM2, PWM1, RX7, Curr** in its documented viewing order. The Bluejay documentation uses **GND, VBAT, M1–M4, NC, current sense**, and some diagrams show the reversed physical viewing order. The FC **RX7** position and ESC **NC** position **are not automatically interchangeable functions**. **Never mate or remake a harness using left-to-right order without verifying both connector viewing directions and net continuity with power removed.**

- Battery power goes to appropriate ESC VBAT/GND and intended FC VBAT/GND power path. No claim that currently installed harness correctly supplies power.
- ESC signal channels M1–M4 correspond *logically* to FC outputs 1–4, but the installed firmware pin assignment, physical motor placement and rotation have not been measured. Do not infer physical front-left/right labeling from an infographic.
- Motor three-phase wires go from ESC motor pads to each brushless motor. **Props off** for any separately authorized bench testing.
- Flight-controller output timer source for Nxt-Dual names outputs M1=PE9, M2=PE11, M3=PE13, M4=PE14; a different MicoAir H743-AIO target is not a safe substitute. The installed firmware binary provenance is still unresolved.
- No motor/ESC testing or power-path modification is authorized by this document.

See [ESC bench checklist on audit branch](https://github.com/hoangv77/drone_project/blob/audit/nxtpx4v2-build-verification/docs/qa/cm5_firmware_audit/ESC_BENCH_CHECKLIST.md) and [MicoAir ESC user manual](https://micoair.com/en/docs/esc/esc).

## 6. GPS and receiver (connected does not mean functioning)

- **GPS:** NxtPX4v2 **GPS1/UART1**, MCU TX PA9 and RX PA10. Match GPS TX→FC RX and GPS RX→FC TX, plus designated power/GND and external I²C SCL/SDA for a magnetometer where the actual module harness and FC connector support them. **Do not assume GPS connector provides all I²C lines** without checking its pinout. MicoAir warns peripheral power can be absent under USB-only FC operation. Prior observations: `GPS_1_CONFIG=201`, `GPS_1_PROTOCOL=1`, `SER_GPS1_BAUD=0`; `gps status` reported `/dev/ttyS0`, baud 0 and 0 bytes/s; `sensor_gps` never published. Exact cause unproven.
- **Radio receiver:** MicoAir specifies **RC/UART5** as receiver interface; use SBUS signal or paired CRSF RX/TX as actually supported by the verified receiver model. Power and GND pins must be checked against both manuals. Do not assert that the installed radio module is SBUS without evidence.

## 7. Current communications versus possible future

```text
QGroundControl tablet
     | Wi-Fi / TCP (drone.local)
     v
CM5 host: drone-mavlink-router.service
     | PX4 USB CDC, previously /dev/ttyACM0
     v
NxtPX4v2 USB-C

CM5/LXD: Micro XRCE-DDS Agent
     | CM5 UART0 / TELEM1, 921600 baud
     v
NxtPX4v2 TELEM1/UART2

FUTURE ONLY: CM5 UART4 GPIO12/13 <--> NxtPX4v2 TELEM2/UART4
             (Not wired/validated, migration deferred)
```

Keep **ROS physical deployment passive**: `legacy_1_14_passive`, adapter `read_only=true`, mission `monitor_only=true`; no physical ROS flight command authorization. The USB MAVLink path is distinct from the XRCE-DDS serial path.

## 8. Open verification checklist and ownership

**Hardware student / bench operator:**
1. Photograph and positively identify each PCB revision, connector index/pin-1, side/view orientation, wire colors, regulator label, and installed harness routing.
2. With all supplies unplugged, verify intended connector pin continuity, GND paths, signal direction, no shorts, and isolation from wrong voltage rails.
3. Resolve **FC not powering through battery/ESC VBAT harness** before further powered peripheral tests.
4. Identify regulator output, permitted CM5 power entry and any USB/GPIO source conflicts; record measured voltage/current under an approved bench procedure.
5. Separately qualify GPS supply/signals and RC wiring, then ESC/motors, only under their own approved safety procedures.

**CM5 software owner / Codex:** read-only inventory or isolated tests may investigate existing UART ownership, configs and deployment; **do not autonomously modify** live services, boot settings, GPIO mux, firmware, PX4 parameters, or powered outputs. UART4 migration is currently deferred.

**No one should infer**: a passed ROS simulation means the physical wiring is correct; a USB-powered FC proves the VBAT input is functional; a connected GPS is publishing; a model diagram establishes motor position/order; a candidate GPIO header pin proves a specific exposed solder pad on Rev1.2.

## 9. Discrepancy warning: generated wiring infographic

A previously generated conceptual image showed a battery/BEC path to FC and Pi, an optional UART connection, GPS and radio, USB and motors. **That image is not a verified schematic**. In particular, its claim that the ESC harness cannot supply PX4 power, its external 5V-to-PX4 suggestion, its guessed motor placement, and its specific connector geometry **must not be used for fabrication or energizing**. This written document and official revision-matched electrical diagrams take precedence over that conceptual illustration.

## 10. Source of truth / context for future ChatGPT sessions

1. Start here: `docs/DRONE_WIRING_REFERENCE.md` on the repository default branch.
2. For UART4 candidate physical positions, read [`docs/qa/cm5-telem2-uart.md`](qa/cm5-telem2-uart.md).
3. Confirm flight-controller assignments against [official NxtPX4v2 manual](https://micoair.com/en/docs/flight-controller/nxtpx4/nxtpx4v2-flight-controller-manual).
4. Confirm carrier GPIO/power circuitry against [Waveshare CM5-NANO-B schematic](https://files.waveshare.com/wiki/CM5-NANO-B/CM5-NANO-B-Sch.pdf).
5. Confirm ESC connector functions against [MicoAir Bluejay ESC manual](https://micoair.com/en/docs/esc/esc) and the applicable 33A supplement.
6. Ask operator for **new measured/as-built evidence** before changing a status from NOT VERIFIED or PROPOSED to VERIFIED. Document date, photos, specific board revision, test method and result. Never silently overwrite historical failure evidence.

**Scope:** This is a handoff and documentation artifact. No physical wiring changes, power tests, service changes, firmware changes, or flight approvals were performed in producing it.
