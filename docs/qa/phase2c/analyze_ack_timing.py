"""Compare logged requests with nearby wire ACK source stamps; never accepts an ACK."""
import argparse
import hashlib
import json
from pathlib import Path
import re


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('campaign',type=Path)
    p.add_argument('--output',type=Path,required=True);a=p.parse_args();rows=[]
    pattern=re.compile(r'\[(\d+)\.(\d+)\] \[throw_launch_manager\]: Command requested kind=(\d+) mode=(\S*)')
    for path in a.campaign.rglob('metrics.json'):
        data=json.loads(path.read_text());requests=[];dispatches=[];ignored=[]
        for log in path.parent.glob('*ros.log'):
            for line in log.read_text(errors='replace').splitlines():
                for label,target in (('Command dispatch ',dispatches),('ACK ignored ',ignored)):
                    if label in line:
                        fields=dict(part.split('=',1) for part in line.split(label,1)[1].split() if '=' in part)
                        target.append(fields)
                m=pattern.search(line)
                if not m:continue
                wall=int(m[1])*1000000+int(m[2].ljust(9,'0')[:9])//1000
                command={0:176,1:400,2:400,3:401}[int(m[3])]
                nearby=[dict(ack,source_minus_logged_request_ms=(ack['timestamp']-wall)/1000)
                    for ack in data['wire_acknowledgments'] if ack['command']==command
                    and ack['target_system']==1 and ack['target_component']==191
                    and abs(ack['timestamp']-wall)<500000]
                requests.append(dict(kind=int(m[3]),mode=m[4],logged_wall_us=wall,nearby_ACKs=nearby))
        rows.append(dict(scenario=data['scenario'],metrics=str(path),sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                         command_results=data['command_evidence'],requests=requests,
                         adapter_dispatches=dispatches,adapter_ignored_ACKs=ignored))
    a.output.write_text(json.dumps(dict(trials=rows,
        limit='Source-clock comparison is diagnostic; nearby ACKs have no wire transaction ID and cannot authorize commands'),indent=2)+'\n')


if __name__=='__main__':main()
