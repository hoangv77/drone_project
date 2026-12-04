"""Read-only Gazebo diagnostics and coverage; no aircraft command authority."""
import math

FIELDS=('sim_t','z','tilt_rad','vx','vy','vz','wx','wy','wz',
        'rotor_0_joint_rad_s','rotor_1_joint_rad_s','rotor_2_joint_rad_s','rotor_3_joint_rad_s',
        'qw','qx','qy','qz')


def motion_record(values, receipt):
    if len(values)!=len(FIELDS) or not all(math.isfinite(v) for v in values):
        return None
    return dict(zip(FIELDS,values),t=receipt)


def motion_coverage(records, release_sim_t, now):
    selected=records
    if release_sim_t is not None:
        before=[i for i,r in enumerate(records) if r['sim_t']<=release_sim_t]
        selected=records[before[-1]:] if before else []
    return bool(len(selected)>=2 and 0<=now-selected[-1]['t']<.5
        and all(0<b['sim_t']-a['sim_t']<=.1 and 0<=b['t']-a['t']<=.5
                for a,b in zip(selected,selected[1:])))


def contact_record(message, receipt):
    stamp=message.header.stamp
    forces=[]; pairs=[]; positions=[]
    for contact in message.contact:
        pairs.append([dict(name=contact.collision1.name,id=contact.collision1.id),
                      dict(name=contact.collision2.name,id=contact.collision2.id)])
        positions.extend([[p.x,p.y,p.z] for p in contact.position])
        for wrench in contact.wrench:
            f=wrench.body_1_wrench.force
            forces.append([f.x,f.y,f.z])
    return dict(t=receipt,sim_t=stamp.sec+stamp.nsec*1e-9,
                contacts=len(message.contact),pairs=pairs,positions=positions,
                force_vector_N=[sum(f[i] for f in forces) for i in range(3)] if forces else None,
                impulse_N_s=None,
                impulse_limit='Backend contact forces recorded where present; no solver impulse interface verified')
