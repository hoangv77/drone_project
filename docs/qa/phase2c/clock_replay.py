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
    data=json.loads(args.input.read_text())
    trial=next(row for row in data['trials'] if row['metrics']['scenario']=='unfavorable_orientation')
    mapping=[row for row in trial['native'][0]['dds_timesync'] if 28<=row['native_t']<=46]
    offsets=[ack['source_minus_logged_request_ms'] for request in trial['ack_correlation']
             if request['recovery'] for ack in request['nearby_wire_acks']]
    assert len(offsets)==3 and all(-100<offset<-70 for offset in offsets)
    assert any(row['mapping_error_ms']>90 for row in mapping)
    result=dict(source=str(args.input),source_sha256=hashlib.sha256(args.input.read_bytes()).hexdigest(),
        source_kind='historical measured Phase 2B evidence',mapping=mapping,
        recovery_ACK_source_minus_request_ms=offsets,
        confirmed='Delivered ACKs predate dispatch under smoothed virtual/native-to-Agent mapping; strict adapter must refuse',
        correction='No dispatch watermark/freshness/replay relaxation justified; clock mapping remains a blocker')
    args.output.write_text(json.dumps(result,indent=2)+'\n')
    print('Retained clock evidence replayed; three source-old ACKs and mapping lag confirmed.')


if __name__=='__main__':main()
