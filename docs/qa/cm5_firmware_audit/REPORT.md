# CM5 firmware compatibility audit

**Decision.** Retain the verified `legacy_1_14_passive` deployment on Raspberry Pi CM5, ARM64 Ubuntu 22.04 LXD and ROS 2 Humble. Phase 7B activation, isolated typed transport and a controlled restart passed in the previous operator session. The later audit snapshot found inactive units. Cold boot, physical UART reconnect, power-cut recovery, sustained monitoring and full hardware freshness remain open. [Acceptance](PHASE7B_ACCEPTANCE.md) · [Test results](TEST_RESULTS.md)

The identified MicoAir NxtPX4v2 and the console's `HKUST_NXT_DUAL` identity
are consistent. The reported vendor hash adds H743-AIO. Its immediate child
adds the matching Nxt-Dual definition on the same PX4 1.14.3 branch. The AIO
GPS UART and output ordering differences describe a different target. The
exact installed build inputs remain open. No evidence shows a wrong image
or incompatibility with the verified passive workload.
[Build verification and source comparison](NXTPX4V2_BUILD_VERIFICATION.md)

The historical GPS snapshot showed zero native data. A dedicated GPS module
awaits physical wiring. DShot300 selection is configuration evidence. For
the MicoAir Bluejay-4IN1-33A, input voltage, wiring, physical channel order
and actuation remain unverified.
[Source and hardware gaps](COMPATIBILITY_GAPS.md) · [ESC checklist](ESC_BENCH_CHECKLIST.md)

Native waypoint missions, RTL and precision landing exist in the reference
source. Installed module membership and physical prerequisites remain open.
Native Throw Launch is absent in the public 1.14.3 source. The verified
passive DDS profile lacks battery, landed-state and command-ACK outputs and
excludes ROS command authority.
[Capability matrix](FIRMWARE_CAPABILITY_MATRIX.md) · [Roadmap](NEXT_STEPS.md)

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
