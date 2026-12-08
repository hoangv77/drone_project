# Recovery evidence review

| Retained result | Interpretation |
|---|---|
| Phase 2B unfavorable orientation | Powered adverse trial impacted at +0.696 simulated seconds and ended armed in FAULT. Native LAND entered later and delivered acknowledgments failed correlation. This remains a failed trial. |
| Phase 2B below-threshold release | Ended disarmed/landed, but command confirmation failed. Terminal posture alone cannot establish the requested recovery path. |
| Phase 2C unsupported-plan checks | 35 admission inputs exercise software refusal. They provide no physical recovery envelope. |
| Phase 2C disarmed diagnostic drops | Below-threshold contact occurred around +0.488 simulated seconds at body height ~0.599 m, above the earlier simple height threshold. The adverse drop shows a near-instant pose change and estimator/world disagreement around inversion. These are disarmed diagnostic observations. |
| Phase 2C final powered nominal | Fresh airborne LOITER, independent motion coverage and prelaunch contact coverage. No post-release contact was observed. This is one verified nominal outcome. |

The old fixture sets pose almost instantaneously. Rate measurements across
that discontinuity cannot represent a physically applied release. Native
estimated attitude, world attitude and contact may also lack independently
aligned acquisition times. The first contact-wiring run recorded zero
contacts and was retained. The corrected event-only sensor provides positive
contact evidence and prelaunch activity, while silent periods have no
zero-contact heartbeat. Integrated scalar force over available samples is
partial force-time exposure. Solver impulse, net vector impulse, contact
frame calibration and independent coverage remain separate questions.
[Phase 2C recovery analysis](../phase2c/RECOVERY_ANALYSIS.md)

The CAD model is provisional. Assumed mass/inertia, wing configuration,
mounting and propulsion have no measured recovery envelope. Gazebo's
joint velocities use the simulation motor slowdown and do not establish
physical thrust. An independently reviewed and measured fixture should
establish observable attitudes and event timing before any powered
experiment extends the existing admission boundary. Keep every adverse
verdict, calibration limit and unanswered timing question in the record.
[Release envelope](../phase2c/RELEASE_ENVELOPE.md)

The audit changes no model, thresholds, admission plans, or recovery policy.
