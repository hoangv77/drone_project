"""Summarize native flight evidence without treating ACKs as flight success."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import numpy as np
from pyulog import ULog

p = argparse.ArgumentParser()
p.add_argument('evidence', type=Path)
p.add_argument('--output', type=Path, required=True)
a = p.parse_args()
trials = []
for metrics in sorted(a.evidence.rglob('metrics.json')):
    m = json.loads(metrics.read_text())
    row = {'directory': str(metrics.parent), 'scenario': m['scenario'],
           'metrics': {k:v for k,v in m.items() if k not in (
               'records', 'ground_truth_records', 'wire_statuses', 'mission_records',
               'drone_records', 'safety_records', 'native_records')},
           'mission_transitions': []}
    last = None
    for s in m.get('mission_records', []):
        key = (s['state'], s['sequence'])
        if key != last:
            row['mission_transitions'].append(s); last = key
    row['models_sha256'] = {str(f.relative_to(metrics.parent)):hashlib.sha256(f.read_bytes()).hexdigest()
                            for f in metrics.parent.rglob('*') if f.is_file() and
                            (f.suffix == '.sdf' or f.name in ('px4.env', 'model_report.json'))}
    native = []
    for filename in metrics.parent.rglob('*.ulg'):
        u = ULog(str(filename))
        ds = {d.name:d.data for d in u.data_list if d.multi_id == 0}
        n = {'file': str(filename), 'sha256': hashlib.sha256(filename.read_bytes()).hexdigest(),
             'firmware': u.msg_info_dict.get('ver_sw'), 'transitions': {}, 'samples': [],
             'logs': [{'native_t': x.timestamp/1e6, 'message': x.message} for x in u.logged_messages]}
        # Record the DDS source-clock mapping independently of host clock steps.
        # Multiple timesync sources may use different uORB instances.
        n['dds_timesync'] = []
        for dataset in u.data_list:
            if dataset.name != 'timesync_status': continue
            d = dataset.data; last_second = None
            for i, stamp in enumerate(d['timestamp']):
                second = int(stamp/1e6)
                if d['source_protocol'][i] != 2 or second == last_second: continue
                last_second = second
                n['dds_timesync'].append({'native_t':float(stamp)/1e6,
                    **{key:int(d[key][i]) for key in ('remote_timestamp','observed_offset',
                                                     'estimated_offset','round_trip_time')},
                    'mapping_error_ms':int(d['estimated_offset'][i]-d['observed_offset'][i])/1000})
        for topic, fields in {
            'vehicle_status': ['nav_state', 'arming_state', 'pre_flight_checks_pass', 'failsafe'],
            'actuator_armed': ['armed', 'lockdown', 'force_failsafe', 'manual_lockdown'],
            'vehicle_land_detected': ['landed', 'ground_contact', 'maybe_landed'],
            'vehicle_command_ack': ['command', 'result'],
        }.items():
            d = ds.get(topic)
            if d is None: continue
            last = None; changes = []
            for i, ts in enumerate(d['timestamp']):
                current = {k:float(d[k][i]) for k in fields if k in d}
                if current != last or topic == 'vehicle_command_ack':
                    changes.append({'native_t': float(ts)/1e6, **current}); last = current
            n['transitions'][topic] = changes
        armed = ds.get('actuator_armed')
        start = (float(armed['timestamp'][np.where(armed['armed'])[0][0]])/1e6
                 if armed is not None and np.any(armed['armed']) else 0.)
        stop = max(float(d['timestamp'][-1])/1e6 for d in ds.values() if 'timestamp' in d and len(d['timestamp']))
        for t in np.arange(start, stop, .2):
            sample = {'native_t': float(t)}
            for topic, fields in {
                'vehicle_local_position':['z', 'vz', 'vx', 'vy', 'xy_valid', 'z_valid', 'v_z_valid'],
                'vehicle_attitude':['q[0]', 'q[1]', 'q[2]', 'q[3]'],
                'actuator_motors':[f'control[{i}]' for i in range(4)],
                'actuator_outputs':[f'output[{i}]' for i in range(4)],
                'estimator_status':['hgt_test_ratio', 'pre_flt_fail_innov_height', 'filter_fault_flags'],
            }.items():
                d = ds.get(topic)
                if d is None: continue
                i = int(np.abs(d['timestamp']/1e6-t).argmin())
                sample[topic] = {'sample_native_t':float(d['timestamp'][i])/1e6,
                                **{k:(float(d[k][i]) if math.isfinite(float(d[k][i])) else None)
                                   for k in fields if k in d}}
            n['samples'].append(sample)
        native.append(n)
    row['native'] = native
    trials.append(row)
a.output.write_text(json.dumps({'trials':trials,
    'clock_domains':'native_t is PX4 timestamp; mission t is ROS receipt elapsed; truth sim_t is Gazebo. Do not subtract domains without alignment.'}, indent=2)+'\n')
