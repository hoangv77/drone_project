# ACK diagnostics

The adapter can reject ACKs for publisher count, an already accepted pending
command, command or target mismatch, external origin, a source stamp at or
before either watermark, or a source stamp after adapter receipt. The logged
`accepted` flag describes the **pending command's earlier acceptance**.
The adapter separately expires the transaction on steady time, detects large
wall/steady clock disagreement and unavailable status, and confirms a successful
ACK only with newer telemetry for the requested state. An ACK that arrives
after the transaction ends may have no ignored-ACK record. [Adapter source](../../../drone_project/px4_interface_node/src/px4_interface_node.cpp)

The extended analyzer preserves the raw trace fields and reports each predicate
supported by a complete ignored-ACK row. Multiple predicates can apply.
Incomplete or malformed rows report `null`. An empty predicate list on an
ignored row signals inconsistent trace evidence. Every adapter log is hashed,
and trace rows include line numbers. The analyzer refuses an existing output
path. Nearby wire ACKs remain proximity observations with no transaction ID.
[Analyzer](../phase2c/analyze_ack_timing.py) · [Regression tests](test_ack_diagnostics.py)

| Evidence | Conclusion |
|---|---|
| Qualified adapter regression, ignored request 80 | Source stamp was 80,000 μs before the logged adapter fence. The analyzer identifies the fence predicate. |
| Historical later nominal preflight, command 401 | ACCEPTED source stamp was +7.314 ms against the coordinator log. The log precedes actual dispatch and cannot establish the adapter fence, receipt time or whether the pending window was still open. Exact cause remains unknown. |
| Qualified final nominal with adapter traces | Three dispatches and three confirmed command results, with zero ignored ACK rows. It supplies a successful comparator and no rejection evidence. |

The next useful live artifact is a qualified timeline that includes first
readiness-loss cause, continuous-dwell reset and absence of observations,
actual adapter dispatch and termination, ignored/late ACKs, and the first
source-newer confirming status. Keep transient native calibration, distinct
publisher counts, RTPS observation, and simulator clock qualification
visible. Capture whether a late sample arrived after the transaction
closed before attributing a failure to transport. Review a bounded mapping
or a native correlation mechanism independently before any control change.

## Reproduce the offline review

From the repository root, extract only the named recorded adapter log to a
new work directory. Verify its digest against the retained archive manifest
before analysis. Treat output as analysis of the historical test.

```bash
scratch=$(mktemp -d)
tar -xOf docs/qa/phase2c/evidence/RAW_EVIDENCE.tar.gz \
  adapter-trace-contract/test_flight_mode.log > "$scratch/adapter.log"
shasum -a 256 "$scratch/adapter.log"
python3 docs/qa/phase2c/analyze_ack_timing.py --adapter-log "$scratch/adapter.log" \
  --output "$scratch/ack-review.json"
python3 docs/qa/phase2c/clock_replay.py --output "$scratch/clock-replay.json"
```

Expected extracted log SHA-256 is
`1de966d2d129b783a7aa8956d88bb1c96b490b28aeb96263ac1e40e917f56eb9`.
The campaign form takes a directory tree of recorded `metrics.json` files
and colocated `*ros.log` files. [Archive manifest](../phase2c/evidence/RAW_EVIDENCE_MANIFEST.json)
