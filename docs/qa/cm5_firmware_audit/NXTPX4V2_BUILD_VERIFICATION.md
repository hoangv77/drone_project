# NxtPX4v2 firmware build verification

The identified MicoAir NxtPX4v2 matches the running `HKUST_NXT_DUAL`
architecture and the historically observed GPS1 device. The observed passive
CM5 workload gives no evidence of a wrong board image or a compatibility
problem. Retain PX4 1.14.3 and the verified CM5 release
`bacee141c4859fc510e360e357de509b64a833cf` on ROS 2 Humble in Ubuntu 22.04 LXD.
That release demonstrated TELEM1 XRCE-DDS via `/dev/px4` at 921600 baud, 184
matched schema definitions, four advancing typed PX4 streams, application
topics, a controlled restart and network namespace isolation. Keep
`legacy_1_14_passive`, `px4_interface_node.read_only=true`,
`state_machine_manager.monitor_only=true` and zero `/fmu/in/` publishers.
[Phase 7B evidence](PHASE7B_ACCEPTANCE.md) · [Deployment revision](https://github.com/hoangv77/drone_project/tree/bacee141c4859fc510e360e357de509b64a833cf)

## Build provenance

- **Confirmed.** The NxtPX4v2 manual specifies `hkust_nxt-dual` and
  `hkust_nxt-dual_bootloader`. PX4's CMake configuration derives
  `PX4_BOARD_NAME` from vendor and model, uppercases it and replaces hyphens
  with underscores. The version command prints that compiled name. The target
  also independently matches the documented UART roles, eight outputs and
  dual BMI088 plus SPL06 sensor inventory.
  [Manual](https://micoair.com/en/docs/flight-controller/nxtpx4/nxtpx4v2-flight-controller-manual) · [Board-name generation](https://github.com/Minderring/PX4-Autopilot/blob/4a0e65f2331b23b9c8352656e9ccb6edeaea5d6c/cmake/px4_config.cmake) · [Version command](https://github.com/Minderring/PX4-Autopilot/blob/4a0e65f2331b23b9c8352656e9ccb6edeaea5d6c/src/systemcmds/ver/ver.cpp)
- **Confirmed.** The console reports PX4 1.14.3, NuttX 11.0.0,
  STM32H7[4|5]xxx, branch `micoair743-v1.14.3`, hash
  `4a0e65f2331b23b9c8352656e9ccb6edeaea5d6c` and build time November 19,
  2024 11:10:49 without a time zone. That exact commit adds H743-AIO and has
  no tracked HKUST directory. Its immediate child
  `33bdd21f40d044e2524ea4c522fbf3c2418ea64a`, authored November 19, 2024
  09:53:47 UTC, adds both `nxt-dual` and `nxt-v1` on the vendor 1.14.3
  branch. The inspected tip `08310a5e8ac64d02edb41523460e7dc267298deb`
  updates H743v2 and retains both Nxt targets. Both descendants change only
  board files. The legacy message and DDS map files also match upstream
  v1.14.3. The build and commit clocks cannot establish build order.
  [Reported commit](https://github.com/Minderring/PX4-Autopilot/commit/4a0e65f2331b23b9c8352656e9ccb6edeaea5d6c) · [Immediate child](https://github.com/Minderring/PX4-Autopilot/commit/33bdd21f40d044e2524ea4c522fbf3c2418ea64a) · [Vendor history](https://github.com/Minderring/PX4-Autopilot/compare/4a0e65f2331b23b9c8352656e9ccb6edeaea5d6c...08310a5e8ac64d02edb41523460e7dc267298deb)
- **Strong inference.** The build used Nxt-Dual board inputs beyond the
  reported tracked tree. A local or untracked board overlay on the parent fits
  the evidence. Another tree or stale or overridden version metadata remains
  possible. The version generator reads Git HEAD separately from its
  descriptive tag. An ordinary clean child build would report the child's
  hash. The clean parent lacks the Nxt target altogether.
  [Version generation](https://github.com/Minderring/PX4-Autopilot/blob/4a0e65f2331b23b9c8352656e9ccb6edeaea5d6c/src/lib/version/px_update_git_header.py)
- **Unresolved.** The reported hash identifies a public source revision. Exact
  reproduction also needs the original image and SHA-256, target and label,
  full source with patches or overlays, submodule revisions, generated
  Kconfig and NuttX settings, toolchain and build settings. Request the
  original vendor package and manifest. Request a PCB marking photo only
  if needed to distinguish subrevisions. The MCU stepping and the application
  board name do not identify the actual installed bootloader or PCB revision.

## Board comparison

The installed column records observed evidence. The source columns describe
reference targets. Port names in the table refer to the PX4 NuttX side.

| Area | H743-AIO at `4a0e65f` | Vendor Nxt-Dual at `33bdd21` | Upstream Nxt-Dual | Installed |
| --- | --- | --- | --- | --- |
| Build identity | `micoair_h743-aio_default`, `MICOAIR_H743_AIO` | `hkust_nxt-dual_default`, `HKUST_NXT_DUAL` | Introduced by PX4 PR #22961; present in v1.15.0, v1.16.2, v1.17.0 and stable v1.18.0 | `HKUST_NXT_DUAL`; build label unknown |
| UART | GPS1 USART3 / ttyS2. TELEM1/2/3 USART1/USART2/UART4 (ttyS0/1/3). RC USART6 (ttyS4). URT6 UART7 (ttyS5), TELEM4 UART8 (ttyS6) | GPS1/2 USART1/3 (ttyS0/2). TELEM1/2/3/4 USART2/UART4/UART7/UART8 (ttyS1/3/6/7). RC UART5 (ttyS4). USART6 console | Same Nxt selections in v1.16.2, v1.17.0 and v1.18.0. Product lists UART7 for ESC telemetry and UART8 as SERIAL4 | TELEM1 transport verified. GPS historically probed ttyS0 |
| DShot/PWM | Both drivers enabled. Nine outputs. TIM1 CH4/3/2/1 on PE14/13/11/9, TIM3 CH4/3 on PB1/0, TIM4 CH1/2/3 on PD12/13/14 | Both drivers enabled. Eight outputs. TIM1 CH1/2/3/4 on PE9/11/13/14, TIM2 CH3/4 on PB10/11 and TIM3 CH3/4 on PB0/1 | v1.16.2 and v1.17.0 match the vendor order. v1.18.0 keeps 1–4 and changes 5–8 to PB1, PB0, PB10, PB11 to match the documented silkscreen | Earlier configuration selected DShot300. Installed channel order and actuation unverified |
| GPIO and DMA | LED red/green/blue PE5/PE6/PE4, ADC PC0/PC1, SPI2 DMA, timers 1/3/4 use DMA Index1 | LEDs PD15/PD11/PB15, ADC PC4/PC5, SPI2 and UART4 RX/TX DMA, timers 1/2/3 use DMA Index1 | Same cited Nxt GPIO pins and timer groups in v1.18.0. NuttX enables DMA1/2, SPI2 DMA and UART4 RX/TX DMA | Unknown |
| IMU and barometer | BMI088 and BMI270 on SPI2. DPS310 at 0x76 on internal I²C | Dual BMI088 on SPI1/SPI4. SPL06 at 0x77 via external-classified I²C scan | Same Nxt sensor startup in checked releases | Typed sensor stream observed. Per-device identity, rotation and redundancy unverified |
| GPS and compass | GPS and common magnetometer drivers. External I²C1 and internal I²C2 | GPS and common magnetometer drivers. External-classified I²C1/I²C4. Product documents external compass on I²C4 and lacks a built-in compass | Same Nxt GPS and external-compass topology in checked releases | Historical GPS produced no native samples. Dedicated GPS module awaits wiring |
| MAVLink and XRCE-DDS | Both enabled with shared legacy DDS map | Both enabled with same map | Both enabled. Checked releases export battery, landed state and ACK with release-specific wire contracts | Existing MAVLink connectivity and XRCE-DDS confirmed. Exact build manifest and extra endpoints unverified |
| Bootloader and PCB | Firmware prototype and bootloader ID 1176 | Prototype and bootloader ID 1013. Prototype describes MatekH743-mini and lists package revision 0 | Same ID in checked releases. Shared or generic package metadata is insufficient to identify the PCB | Bootloader ID and PCB subrevision unknown |

The table uses `default.px4board`, `bootloader.px4board`,
`firmware.prototype`, `src/board_config.h`, `src/hw_config.h`,
`src/timer_config.cpp`, `src/i2c.cpp`, `src/spi.cpp`,
`init/rc.board_sensors` and NuttX `board.h`, DMA maps and defconfigs.
[Vendor AIO](https://github.com/Minderring/PX4-Autopilot/tree/4a0e65f2331b23b9c8352656e9ccb6edeaea5d6c/boards/micoair/h743-aio) · [Vendor Nxt](https://github.com/Minderring/PX4-Autopilot/tree/33bdd21f40d044e2524ea4c522fbf3c2418ea64a/boards/hkust/nxt-dual) · [Upstream introduction](https://github.com/PX4/PX4-Autopilot/pull/22961) · [v1.16.2](https://github.com/PX4/PX4-Autopilot/tree/v1.16.2/boards/hkust/nxt-dual) · [v1.17.0](https://github.com/PX4/PX4-Autopilot/tree/v1.17.0/boards/hkust/nxt-dual) · [v1.18.0](https://github.com/PX4/PX4-Autopilot/tree/935addf1d6bec6e955b155494a52e7eb4b750eb3/boards/hkust/nxt-dual) · [Vendor silkscreen erratum](https://micoair.com/zh/docs/flight-controller/nxtpx4/nxtpx4v2-flight-controller-manual)

## v1.18.0 release and interface evidence

The upstream release publishes `hkust_nxt-dual_default.px4`, a bootloader
asset and a board SBOM. Offline package inspection verified board ID 1013,
package revision 0, Git identity `v1.18.0` and Git hash
`935addf1d6bec6e955b155494a52e7eb4b750eb3`. The inspected package's SHA-256 is
`b7a834878b467a36051222517ef166ff884f6e34960c44de74c01540f4cb4423`.
The package still carries the generic MatekH743-mini summary. The asset name,
compiled target sources, digest and revision together give a traceable
candidate. [Release assets](https://github.com/PX4/PX4-Autopilot/releases/tag/v1.18.0)

The candidate exports `vehicle_gps_position` as `SensorGps` with floating-point
coordinates in degrees. The legacy profile uses integer-scaled `SensorGps`.
The existing modern SITL pin exports `vehicle_gnss` as `VehicleGnss`.
Across six inspected candidate schemas, all six differ from the legacy
schemas. Compared with the modern SITL pin, normalized declarations match for
local position, landed state and ACK. BatteryStatus v1 and VehicleStatus v4
retain their version constants but change named enums, and the GPS type and
topic differ. Generate and verify an exact candidate overlay and update GPS
type, units and enum normalization. The candidate contains a separate XRCE
client v3 build option whose default is off. Confirm the selected client and
Agent combination during candidate qualification.
[v1.18.0 DDS map](https://github.com/PX4/PX4-Autopilot/blob/v1.18.0/src/modules/uxrce_dds_client/dds_topics.yaml) · [v1.18.0 client Kconfig](https://github.com/PX4/PX4-Autopilot/blob/v1.18.0/src/modules/uxrce_dds_client/Kconfig) · [Modern SITL DDS map](https://github.com/PX4/PX4-Autopilot/blob/97a3c7f01793e2b0b9e5a30425b8e88e69741f27/src/modules/uxrce_dds_client/dds_topics.yaml)

## Options and roadmap

| Option | Hardware and mission | ROS and effort | Provenance and qualification |
| --- | --- | --- | --- |
| **A. Preserve the installation** | Observed hardware and transport fit. Navigation features exist in the reference build. Physical mission prerequisites and acceptance remain open | Lowest effort. Keep the legacy overlay and develop a passive MAVLink observer against existing recordings | Exact image provenance remains open. Earlier passive startup and controlled restart passed. Cold boot, reconnect, power-cut recovery and soak remain open |
| **B. Extend vendor 1.14.3** | A public Nxt build reference exists. A telemetry-only DDS backport could expose existing native messages | Medium to high effort. Measure serial load and validate client/Agent behavior, schema and topic changes using a separate passive overlay | Requires reproducible vendor inputs, resource and timing validation, independent bench qualification and an image/parameter rollback plan. Ongoing patch ownership remains |
| **C. Qualify maintained upstream** | v1.18.0 includes the documented Nxt-Dual target and output-order correction. Verify exact PCB, bootloader, sensor behavior and configuration migration | Highest initial effort. Pin generated schemas, services, wire names, QoS, XRCE client and Agent. The existing modern SITL pin is separate. Adapt normalized telemetry in a candidate passive profile | Pin toolchain, submodules, artifact and parameter baseline. Stage host contracts, qualified SITL and independent bench testing. Preserve original firmware, parameters and matching CM5 release. Verify recovery and rollback on matching spare hardware before proposing production migration |

Use A now and qualify C offline. Consider B when a defined telemetry gap
justifies backport ownership and the vendor can supply reproducible inputs.
Keep PX4 responsible for native navigation and failsafes, with ROS consuming
version-matched observations. Separate physical mission acceptance from any
future decision about companion command authority. [Stable release](https://github.com/PX4/PX4-Autopilot/releases/tag/v1.18.0) · [Capabilities](FIRMWARE_CAPABILITY_MATRIX.md) · [Roadmap](NEXT_STEPS.md) · [Release gates](../phase8_5/RELEASE_GATES.md)
