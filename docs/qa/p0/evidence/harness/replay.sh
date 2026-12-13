#!/bin/bash
set -eo pipefail
cd /mnt/c/dev/drone_project
mkdir -p .phase6/p0/canonical-replay
# Export committed bytes into a new scratch tree; preserve the Windows checkout
# and all original historical evidence byte-for-byte.
git archive HEAD docs/qa/phase2d docs/qa/phase2c/analyze_ack_timing.py docs/qa/phase2c/clock_replay.py docs/qa/phase2c/evidence/adapter-trace-contract/test_flight_mode.log docs/qa/phase2c/evidence/final-qualified/sitl.json docs/qa/phase2b/evidence/campaign2-review.json docs/qa/DEVELOPMENT_PREFLIGHT_RESULTS.json drone_project/simulation/tools/verdict.py | tar -x -C .phase6/p0/canonical-replay
cd .phase6/p0/canonical-replay
python3 -m unittest discover -s docs/qa/phase2d -v > /mnt/c/dev/drone_project/docs/qa/p0/evidence/retained-evidence-canonical.txt 2>&1
