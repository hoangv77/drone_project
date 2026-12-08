# CM5 firmware compatibility audit

**Decision.** Retain the verified `legacy_1_14_passive` deployment on Raspberry Pi CM5, ARM64 Ubuntu 22.04 LXD and ROS 2 Humble. Phase 7B activation, isolated typed transport and a controlled restart passed in the previous operator session. The later audit snapshot found inactive units. Cold boot, physical UART reconnect, power-cut recovery, sustained monitoring and full hardware freshness remain open. [Acceptance](PHASE7B_ACCEPTANCE.md) · [Test results](TEST_RESULTS.md)

| Identity layer | Finding |
| --- | --- |
| Controller console | `HKUST_NXT_DUAL`, PX4 1.14.3 at `4a0e65f2331b23b9c8352656e9ccb6edeaea5d6c`, branch `micoair743-v1.14.3`, NuttX 11.0.0, STM32H7[4\|5]xxx rev. V, build Nov 19 2024 11:10:49. MCU revision describes silicon. |
| Hardware lineage | HKUST Nxt-Dual / MicoAir NxtPX4 family is strongly supported. Exact product revision and installed connector orientation remain unconfirmed. |
| Pinned source | The tracked vendor tree adds `boards/micoair/h743-aio` and contains no HKUST/Nxt-Dual board definition. In that tree, `src/systemcmds/ver/ver.cpp` prints `px4_board_name()` from `src/lib/version/version.h`. `cmake/px4_config.cmake` normalizes the selected vendor/model into `PX4_BOARD_NAME`. The standard H743-AIO build therefore reports `MICOAIR_H743_AIO`, and maps GPS1 to `/dev/ttyS2`. Both differ from the console evidence. |
| Known HKUST source target | Upstream PX4 v1.16.1 and the modern SITL source pin contain `boards/hkust/nxt-dual`. That definition explains the architecture string and GPS1 on `/dev/ttyS0`. It supports the lineage inference but does not identify the exact 1.14.3 build target, variant, or source overlay. |
| Binary provenance | The console hash ties the firmware to a reported revision. The 184 verified schemas establish the companion overlay's input provenance. Obtain the vendor build manifest, target and label, board package metadata, source overlays and submodule revisions to explain the mismatch and establish the actual binary configuration. No stock target or alternate flash image is qualified by this audit. |

[Vendor revision](https://github.com/Minderring/PX4-Autopilot/commit/4a0e65f2331b23b9c8352656e9ccb6edeaea5d6c) · [HKUST hardware project](https://github.com/HKUST-Aerial-Robotics/Nxt-FC) · [MicoAir NxtPX4v2 manual](https://micoair.com/en/docs/flight-controller/nxtpx4/nxtpx4v2-flight-controller-manual) · [Upstream board config](https://github.com/PX4/PX4-Autopilot/blob/v1.16.1/boards/hkust/nxt-dual/default.px4board)

The GPS failure is upstream of DDS in the captured session. PX4 received no GPS data and the suspected receiver was ELRS. Dedicated GNSS hardware and estimator readiness remain unconfirmed. DShot300 has source and vendor product support, but the observed assignments establish no output, ESC supply voltage, wiring, motor order or direction. [Source and hardware gaps](COMPATIBILITY_GAPS.md) · [ESC bench checklist](ESC_BENCH_CHECKLIST.md)

Native waypoint missions, RTL and precision-landing code are present in the audited source. Physical prerequisites and execution remain unverified. Native Throw Launch is absent from the pin, and the passive profile provides no ROS command authority or battery, landed-state and command-ACK DDS interfaces. The safest path keeps physical ROS passive while establishing hardware and recovery evidence, validating contracts in isolated simulation, and independently qualifying a board-supported firmware candidate if command-capable integration is needed. [Capability matrix](FIRMWARE_CAPABILITY_MATRIX.md) · [Roadmap](NEXT_STEPS.md) · [Safety constraints](../../agent/SAFETY_CONSTRAINTS.md)

## Public package cross-check

The HKUST project publishes three default `.px4` files under `firmware/` at
`153b7d13609e870a8abc6ff909461a13ea2d69f8`. Metadata inspected as JSON shows
the newer `hkust_nxt-v1_default.px4` identifies itself as MatekH743-mini
(board ID 1013, Git identity `v1.14.0-beta1-1676-g4dbcf92a7d`). The SHA-256
of that package is
`242a0c8bd3356c5834277779a63b6a4c88581198e7095994596dccb6504d2eb9`.
The other two default packages identify `hkust-nxt` (board ID 54, Git
identities `v1.13.2-31-g89f863d259` and `v1.13.2-34-g59a22c1904`).
None identifies the reported 1.14.3 HKUST Nxt-Dual build. The MicoAir
NxtPX4v2 manual documents the board family and target but supplies no
manifest for this reported build. Compare a vendor-supplied image digest
and build record before attributing its configuration to the installed
controller. [Pinned public packages](https://github.com/HKUST-Aerial-Robotics/Nxt-FC/tree/153b7d13609e870a8abc6ff909461a13ea2d69f8/firmware) · [Vendor manual](https://micoair.com/en/docs/flight-controller/nxtpx4/nxtpx4v2-flight-controller-manual)
