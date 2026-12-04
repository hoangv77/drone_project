"""Read retained native estimator evidence; no simulator or command writes."""
import glob
import json
from pathlib import Path
import sys
import numpy as np
from pyulog import ULog

results = []
for pattern in sys.argv[1:]:
    for filename in sorted(glob.glob(pattern, recursive=True)):
        u = ULog(filename)
        datasets = {d.name: d.data for d in u.data_list if d.multi_id == 0}
        status = datasets['estimator_status']
        fail = status['pre_flt_fail_innov_height'].astype(bool)
        transitions = np.where(np.diff(fail.astype(int)) != 0)[0] + 1
        times = sorted(set([8., 10., 11., 11.5, 12., 14., 16., 18.] +
                           [float(status['timestamp'][i])/1e6 for i in transitions]))
        rows = []
        for t in times:
            row = {'t': t}
            for topic, fields in {
                'estimator_status': ['hgt_test_ratio', 'pre_flt_fail_innov_height', 'control_mode_flags'],
                'vehicle_status': ['pre_flight_checks_pass', 'nav_state', 'arming_state'],
                'vehicle_local_position': ['z', 'vz'],
                'vehicle_air_data': ['baro_alt_meter', 'calibration_count', 'baro_pressure_pa'],
                'sensor_baro': ['pressure', 'temperature'],
                'vehicle_gps_position': ['altitude_msl_m'],
                'estimator_aid_src_baro_hgt': ['observation', 'innovation', 'test_ratio', 'test_ratio_filtered', 'fusion_enabled', 'innovation_rejected'],
                'estimator_aid_src_gnss_hgt': ['observation', 'innovation', 'test_ratio', 'test_ratio_filtered', 'fusion_enabled', 'innovation_rejected'],
                'estimator_baro_bias': ['bias', 'bias_var'],
            }.items():
                d = datasets.get(topic)
                if d is None: continue
                i = int(np.abs(d['timestamp']/1e6-t).argmin())
                row[topic] = {k: float(d[k][i]) for k in fields if k in d}
            rows.append(row)
        results.append({'file': filename, 'samples': rows,
                        'logs': [{'t': float(m.timestamp)/1e6, 'text': m.message} for m in u.logged_messages]})
print(json.dumps(results, indent=2))
