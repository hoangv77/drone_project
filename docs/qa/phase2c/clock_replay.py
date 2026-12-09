"""Small deterministic replay of retained Phase 2B clock evidence, not a new flight."""
import argparse
import hashlib
import json
from pathlib import Path


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input',type=Path,default=Path('docs/qa/phase2b/evidence/campaign2-review.json'))
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    content = args.input.read_bytes()
    data = json.loads(content)
    trial=next(row for row in data['trials'] if row['metrics']['scenario']=='unfavorable_orientation')
    mapping=[row for row in trial['native'][0]['dds_timesync'] if 28<=row['native_t']<=46]
    offsets=[ack['source_minus_logged_request_ms'] for request in trial['ack_correlation']
             if request['recovery'] for ack in request['nearby_wire_acks']]
    if len(offsets) != 3 or not all(-100 < offset < -70 for offset in offsets):
        parser.error('retained recovery ACK offsets did not reproduce')
    if not any(row['mapping_error_ms'] > 90 for row in mapping):
        parser.error('retained clock mapping lag did not reproduce')
    result=dict(source=str(args.input),source_sha256=hashlib.sha256(content).hexdigest(),
        source_kind='historical measured Phase 2B evidence',mapping=mapping,
        recovery_ACK_source_minus_request_ms=offsets,
        confirmed='Three nearby wire ACK source stamps predate their coordinator request logs; mapping lag is visible in this window',
        correction='No dispatch watermark/freshness/replay relaxation justified; clock mapping remains a blocker')
    with args.output.open('x') as output:
        json.dump(result, output, indent=2)
        output.write('\n')
    print('Retained clock evidence replayed; three source-old ACKs and mapping lag confirmed.')


if __name__=='__main__':main()
