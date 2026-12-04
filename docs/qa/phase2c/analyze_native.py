"""Bounded native ULog evidence summary for Phase 2C; timestamps stay native."""
import argparse
import hashlib
import json
import math
from pathlib import Path
from pyulog import ULog

PIN='97a3c7f01793e2b0b9e5a30425b8e88e69741f27'


def transitions(dataset,fields):
    if dataset is None:return []
    result=[];previous=None
    for i,timestamp in enumerate(dataset['timestamp']):
        current={key:float(dataset[key][i]) for key in fields if key in dataset}
        if current!=previous or 'command' in fields:
            result.append(dict(native_s=float(timestamp)/1e6,**current));previous=current
    return result


def peak(dataset,prefix):
    values=[]
    if dataset is not None:
        for i in range(4):
            values.extend(float(v) for v in dataset.get(f'{prefix}[{i}]',[]) if math.isfinite(float(v)))
    return max(values,default=None)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('campaign',type=Path)
    p.add_argument('--output',type=Path,required=True);args=p.parse_args();rows=[]
    for metrics in sorted(args.campaign.rglob('metrics.json')):
        data=json.loads(metrics.read_text());native=[]
        for path in metrics.parent.rglob('*.ulg'):
            log=ULog(str(path));assert log.msg_info_dict.get('ver_sw')==PIN,str(path)
            topics={d.name:d.data for d in log.data_list if d.multi_id==0}
            attitude=topics.get('vehicle_attitude');tilts=[]
            if attitude is not None:
                tilts=[math.acos(max(-1.,min(1.,1.-2.*(float(x)**2+float(y)**2))))
                       for x,y in zip(attitude['q[1]'],attitude['q[2]'])]
            sync=[]
            for d in log.data_list:
                if d.name=='timesync_status':
                    sync.extend(abs(int(a)-int(b))/1000 for a,b,protocol in zip(
                        d.data['estimated_offset'],d.data['observed_offset'],d.data['source_protocol']) if protocol==2)
            native.append(dict(file=str(path),sha256=hashlib.sha256(path.read_bytes()).hexdigest(),firmware=PIN,
                vehicle_status=transitions(topics.get('vehicle_status'),['nav_state','arming_state','pre_flight_checks_pass','failsafe']),
                actuator_armed=transitions(topics.get('actuator_armed'),['armed','lockdown','force_failsafe']),
                land_detected=transitions(topics.get('vehicle_land_detected'),['landed','ground_contact']),
                ACKs=transitions(topics.get('vehicle_command_ack'),['command','result','target_system','target_component','from_external']),
                maximum_estimator_tilt_rad=max(tilts,default=None),peak_motor_demand=peak(topics.get('actuator_motors'),'control'),
                peak_actuator_output=peak(topics.get('actuator_outputs'),'output'),maximum_DDS_mapping_error_ms=max(sync,default=None),
                events=[dict(native_s=item.timestamp/1e6,message=item.message) for item in log.logged_messages
                        if any(key in item.message.lower() for key in ('throw','armed by','disarmed by','landing detected','height estimate'))]))
        rows.append(dict(scenario=data['scenario'],diagnostic_drop=data.get('diagnostic_drop',False),native=native,
            model_hashes={f.relative_to(metrics.parent).as_posix():hashlib.sha256(f.read_bytes()).hexdigest()
                          for f in metrics.parent.rglob('*') if f.is_file() and (f.suffix=='.sdf' or f.name in ('px4.env','model_report.json'))}))
    args.output.write_text(json.dumps(dict(trials=rows,clock_domain='Native seconds; no unaligned subtraction with ROS receipt or Gazebo event times'),indent=2)+'\n')
    print('Decoded',sum(len(r['native']) for r in rows),'pinned ULogs with model hashes.')


if __name__=='__main__':main()
