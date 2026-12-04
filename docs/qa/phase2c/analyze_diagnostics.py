"""Offline motion/contact review. Diagnostic integrals never authorize flight."""
import argparse
import hashlib
import json
import math
from pathlib import Path


def impulse_exposure(records, release):
    rows=[r for r in records if release is None or r['sim_t']>=release]
    total=0.; intervals=0; gaps=0
    def magnitude(row):
        force=row.get('force_vector_N')
        if force is None: return 0. if row['contacts']==0 else None
        return math.sqrt(sum(v*v for v in force)) if all(math.isfinite(v) for v in force) else None
    for a,b in zip(rows,rows[1:]):
        dt=b['sim_t']-a['sim_t']; fa=magnitude(a); fb=magnitude(b)
        if not 0<dt<=.1 or fa is None or fb is None:
            gaps+=1;continue
        total+=(fa+fb)*.5*dt;intervals+=1
    return dict(partial_scalar_force_time_integral_N_s=total if intervals else None,
                integrated_intervals=intervals,uncovered_intervals=gaps,
                complete=False,
                limitation='Scalar norm-force trapezoids over observed intervals only; not solver impulse, net vector impulse or complete contact history')


def motion_summary(rows):
    if not rows:return {'available':False}
    changes=[]
    for a,b in zip(rows,rows[1:]):
        dot=abs(sum(a[k]*b[k] for k in ('qw','qx','qy','qz')))
        angle=2*math.acos(max(-1.,min(1.,dot)))
        speed=max(math.sqrt(sum(row[k]**2 for k in ('wx','wy','wz'))) for row in (a,b))
        changes.append(dict(sim_start=a['sim_t'],sim_end=b['sim_t'],pose_delta_rad=angle,
                            endpoint_rate_times_dt_rad=speed*(b['sim_t']-a['sim_t'])))
    return dict(available=True,samples=len(rows),maximum_world_tilt_rad=max(r['tilt_rad'] for r in rows),
                z_range_m=[min(r['z'] for r in rows),max(r['z'] for r in rows)],
                maximum_observed_body_rate_rad_s=max(math.sqrt(sum(r[k]**2 for k in ('wx','wy','wz'))) for r in rows),
                maximum_joint_speed_rad_s=max(abs(r[f'rotor_{i}_joint_rad_s']) for r in rows for i in range(4)),
                largest_sampled_pose_change=max(changes,key=lambda c:c['pose_delta_rad'],default=None),
                limit='Endpoint angular rates do not reconstruct an unobserved interval; declared fixture pose step is separately confirmed in source')


def analyze(root):
    result=[]
    for path in sorted(root.rglob('metrics.json')):
        data=json.loads(path.read_text());release=data.get('release_sim_time_s')
        contacts=data.get('contact_records',[])
        after=[r for r in contacts if release is not None and r['sim_t']>=release and r['contacts']]
        result.append(dict(file=str(path),sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
            scenario=data['scenario'],diagnostic_drop=data.get('diagnostic_drop',False),
            launch_refused=data.get('launch_refused',False),policy_refusal_verified=data.get('policy_refusal_verified',False),
            flight_verdict=data['verdict'],motion=motion_summary(data.get('diagnostic_records',[])),
            contact_messages=len(contacts),first_contact_after_release_sim_s=(after[0]['sim_t']-release if after else None),
            impulse=impulse_exposure(contacts,release),
            estimator_max_receipt_tilt_rad=max((r['tilt_rad'] for r in data.get('records',[]) if 'tilt_rad' in r),default=None)))
    return {'trials':result,'clock_limit':'Native/ROS/Gazebo domains remain separate; same-Gazebo release/contact intervals only.'}


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('campaign',type=Path);parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();args.output.write_text(json.dumps(analyze(args.campaign),indent=2)+'\n')
