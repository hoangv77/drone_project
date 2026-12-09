# CM5 TELEM2 UART inspection

The candidate for a separate MAVLink link is CM5 RP1 UART4 on GPIO12
(TX) and GPIO13 (RX), physical Raspberry Pi header positions **32** and
**33** on the Waveshare CM5-NANO-B. RP1 UART4 is disabled in the live device
tree. No enabled RP1 pinctrl state inspected claimed either pin. Hardware mux
state and continuity on the installed Rev1.2 carrier remain **unconfirmed**.

## Wiring

| MicoAir NxtPX4v2 TELEM2 contact | CM5-NANO-B signal | Physical header pin |
| --- | --- | --- |
| RX (PB8, flight-controller UART4 RX) | GPIO12 / P26, CM5 UART4 TX | 32 |
| TX (PB9, flight-controller UART4 TX) | GPIO13 / P23, CM5 UART4 RX | 33 |
| GND | GND | 34 |
| 5V | Leave disconnected | |

The MicoAir underside diagram labels the connector contacts GND, 5V, TX and RX
in the pictured orientation. The Waveshare schematic shows the signal names and
physical header positions. Use a common ground and compatible 3.3 V UART
signalling. [Waveshare schematic](https://files.waveshare.com/wiki/CM5-NANO-B/CM5-NANO-B-Sch.pdf) ·
[MicoAir underside connector diagram](https://micoair.com/api/media/file/docs/2026/10/nxtpx4v2-ports-bottom-1-7313aed7f9.webp) ·
[MicoAir manual](https://micoair.com/en/docs/flight-controller/nxtpx4/nxtpx4v2-flight-controller-manual)

## Live CM5 UART inventory

| Peripheral | Device-tree alias and status | TX / RX |
| --- | --- | --- |
| RP1 UART0 | `serial0` at `serial@30000`, enabled, kernel `ttyAMA0` | GPIO14 / GPIO15, header 8 / 10, live DT assignment |
| RP1 UART1 | `serial1` at `serial@34000`, disabled | GPIO0 / GPIO1, header 27 / 28 with overlay |
| RP1 UART2 | `serial2` at `serial@38000`, disabled | GPIO4 / GPIO5, header 7 / 29 with overlay |
| RP1 UART3 | `serial3` at `serial@3c000`, disabled | GPIO8 / GPIO9, header 24 / 21 with overlay |
| RP1 UART4 | `serial4` at `serial@40000`, disabled | GPIO12 / GPIO13, header 32 / 33, defined DT group |
| BCM2712 debug UART10 | `serial10` at `serial@7d001000`, enabled, kernel `ttyAMA10` | Dedicated debug UART, electrical pin assignment unconfirmed |
| BCM2712 Bluetooth UART | `serial@7d50c000`, enabled, `bcm7271-uart` driver with Bluetooth child | SoC GPIO26 / GPIO27, CTS GPIO25 and RTS GPIO24 on the SoC pin controller |

RP1 `serial@44000` and SoC `serial@7d001a00`, `serial@7d001400` and
`serial@7d50d000` are disabled. The live tree specifies
`stdout-path=serial10:115200n8` and the active Linux console reports `tty1`.
Host `/dev/serial*` symlinks were unavailable from the inspection shell.

## Existing XRCE-DDS link and required configuration

The deployment selects `/dev/px4` at 921600 baud for the existing TELEM1
link. Previous local diagnostics recorded the XRCE Agent using `/dev/px4`
with device number `204:64`. Live sysfs maps that number to `ttyAMA0`.
The current open-file owner is **unconfirmed**. The visible LXD service
reported inactive during this inspection and host processes were outside the
container's view.

To enable the second UART at a planned reboot, add the following to the CM5
host's active boot configuration, normally `/boot/firmware/config.txt`.

```ini
dtoverlay=uart4-pi5
```

Leave hardware flow control off. The overlay's optional `ctsrts` setting
would claim GPIO14 and GPIO15, already assigned to UART0 for TELEM1. Expect
host **`/dev/ttyAMA4`** from the live `serial4` alias. The actual device
name remains **unconfirmed** until enabled and enumerated. If the MAVLink
process runs inside LXD, expose that UART separately to the container.
[Raspberry Pi overlay reference](https://github.com/raspberrypi/firmware/blob/master/boot/overlays/README) ·
[UART4 overlay source](https://github.com/raspberrypi/linux/blob/rpi-6.8.y/arch/arm/boot/dts/overlays/uart4-pi5-overlay.dts)

The read-only inspection covered the live device tree, pinctrl definitions,
aliases, tty sysfs entries, kernel console settings, and container service
visibility. Host boot files, hardware mux readback, host serial ownership,
and installed carrier pad continuity remain **unconfirmed**. No live
configuration, services, or PX4 serial endpoints were changed or opened.
