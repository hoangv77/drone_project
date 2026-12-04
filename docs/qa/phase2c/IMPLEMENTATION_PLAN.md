# Phase 2C implementation plan

Baseline `c622991`; isolated branch `codex/phase2c-throw-recovery`.

1. Reproduce accepted ACK with an 80 ms translated-source lag against the actual
   adapter. Trace retained DDS timesync and pinned native filter/serialization.
   Preserve dispatch watermark, identity and source-newer state requirements;
   leave timestamp mapping a documented blocker if no safe correction is proven.
2. Specify a narrow, simulator-only supported plan around the actually measured
   nominal case, with explicit manual wing/latch attestation. Reject detectable
   unsupported plans before mission start. Matrix refusal assertions are separate
   from flight acceptance; historical unsafe inputs must not become flight passes.
3. Add source-age/identity validation to native and attitude observations, refuse
   unknown/unlatched wing readiness and enter bounded recovery on lost attitude
   after unlock. Preserve uncertain ARM latching and demonstrate permanent reply
   loss cannot retry/reset/disarm through uncertainty.
4. Add read-only Gazebo contact and joint/body-velocity diagnostics without
   changing mass, inertia, thrust or collisions. Audit the existing pose step.
   Unsupported disarmed drop diagnostics, if needed, are explicitly distinct
   from armed recovery and cannot authorize launch or count as safe flight.
5. Start with focused pure and ROS regressions, record before-fix failures where
   applicable, then run qualified live nominal/no-release/refusal regression for
   changed behavior. Preserve all raw evidence and source/model/schema hashes.
6. Produce the requested six reports and update agent status only for verified
   findings. State unmet acceptance criteria explicitly; no push or merge.

No physical firmware, command authority, permissive ACK workaround, forced
airborne disarm or physics tuning is authorized. The release envelope remains
provisional until measured aircraft properties and a physical safety case exist.
