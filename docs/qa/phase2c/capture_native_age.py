"""Passive native-status sample: records two clock domains without translating them."""
import argparse
import json
from pathlib import Path
import time
import rclpy
from state_machine_manager.msg import NativeLaunchStatus


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True)
    p.add_argument('--seconds',type=float,default=10);a=p.parse_args()
    if a.output.exists():p.error('Use new output')
    rclpy.init();node=rclpy.create_node('phase2c_passive_age_capture');rows=[];end=None
    def record(message):
        nonlocal end
        now=time.monotonic()
        if end is None:end=now+a.seconds
        stamp=message.source_stamp.sec*1000000000+message.source_stamp.nanosec
        rows.append(dict(received_wall_ns=time.time_ns(),query_started_wall_ns=stamp,
                         native_timestamp_us=message.px4_timestamp,native_sample_age_us=message.sample_age_us,
                         native_age_valid=message.sample_age_valid,armed=message.armed,lockdown=message.lockdown))
    subscription=node.create_subscription(NativeLaunchStatus,'/simulation/native_launch_status',record,10)
    deadline=time.monotonic()+90
    try:
        while time.monotonic()<(end if end is not None else deadline):rclpy.spin_once(node,timeout_sec=.05)
    finally:
        a.output.write_text(json.dumps(dict(samples=rows,
            clock_contract='query wall time and native-clock age are separate observations; no subtraction/translation between them'),indent=2)+'\n')
        node.destroy_node();rclpy.shutdown()
    print('Passively captured',len(rows),'native-age observations; no publishers or commands created.')
    return int(not rows)


if __name__=='__main__':raise SystemExit(main())
