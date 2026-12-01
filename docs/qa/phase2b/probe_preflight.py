"""Read native health after the ordinary coordinator preflight; never release."""
import argparse
import json
from pathlib import Path
import signal
import subprocess
import time
import rclpy
from px4_interface_node.msg import DroneState
from safety_monitor.msg import SafetyStatus
from state_machine_manager.msg import MissionState as M
from std_srvs.srv import Trigger

p = argparse.ArgumentParser()
p.add_argument('--stack', type=Path, required=True)
p.add_argument('--output', type=Path, required=True)
a = p.parse_args(); a.output.mkdir(parents=True, exist_ok=True)
log = (a.output/'stack.log').open('w')
stack = subprocess.Popen(['python3', str(a.stack), '--scenario', 'valid', '--evidence-dir', str(a.output)],
                         stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
rclpy.init(); node = rclpy.create_node('preflight_native_probe'); data = {}; timeline = []
subs = [node.create_subscription(kind, topic, lambda m,k=key:data.update({k:m}),10)
        for key,kind,topic in [('d',DroneState,'/drone/state'),('s',SafetyStatus,'/drone/safety_status'),
                               ('m',M,'/drone/mission_state')]]
def until(condition, seconds):
    end = time.monotonic()+seconds
    while not condition():
        if stack.poll() is not None: raise RuntimeError('Stack exited')
        if time.monotonic()>end: raise TimeoutError(str(data))
        rclpy.spin_once(node, timeout_sec=.02)
def call(name):
    client=node.create_client(Trigger,'/drone/mission/'+name)
    if not client.wait_for_service(timeout_sec=5):raise RuntimeError('Service missing')
    f=client.call_async(Trigger.Request());until(f.done,5)
    return dict(success=f.result().success,message=f.result().message)
try:
    until(lambda: 's' in data and 'd' in data and data['s'].launch_permitted
          and data['d'].ready_to_arm,90)
    # Observe before and after the existing guarded coordinator request.
    for iteration in range(16):
        snapshots={}
        for topic in ('health_report','vehicle_status','failsafe_flags','estimator_status'):
            cmd=['/home/hoang/PX4-Autopilot/build/px4_sitl_default/bin/px4-listener',topic,'-n','1']
            result=subprocess.run(cmd,capture_output=True,text=True,timeout=2)
            snapshots[topic]=result.stdout+result.stderr
        entry=dict(iteration=iteration,wall_ns=time.time_ns(),snapshots=snapshots)
        if iteration==1:entry['start']=call('start')
        if 'm' in data:
            entry['mission']=dict(state=data['m'].state_name,reason=data['m'].transition_reason)
            if data['m'].current_state==M.ARMED_WAITING:entry['abort']=call('abort')
        timeline.append(entry)
        end=time.monotonic()+.4
        while time.monotonic()<end:rclpy.spin_once(node,timeout_sec=.02)
finally:
    (a.output/'native-timeline.json').write_text(json.dumps(timeline,indent=2)+'\n')
    node.destroy_node();rclpy.shutdown()
    if stack.poll() is None:stack.send_signal(signal.SIGINT)
    stack.wait(timeout=30);log.close()
