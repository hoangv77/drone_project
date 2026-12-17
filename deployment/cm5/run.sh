#!/usr/bin/env bash
set -eo pipefail
set -u
here=$(cd "$(dirname "$0")" && pwd)
. "$here/lib.sh"
load_runtime_config
source_ros

case ${1:-} in
    agent)
        agent=/opt/drone/agent-v2.4.2/bin/MicroXRCEAgent
        require_agent
        case ${PX4_TRANSPORT:-} in
            serial|usb)
                device=${PX4_SERIAL_DEVICE:-}
                python3 "$here/runtime_config.py" /etc/drone/drone.env --device >/dev/null
                [[ ${PX4_BAUD_RATE:-} =~ ^[1-9][0-9]{2,6}$ ]] || die "Invalid PX4_BAUD_RATE."
                exec "$agent" serial -D "$device" -b "$PX4_BAUD_RATE"
                ;;
            udp)
                port=${PX4_AGENT_UDP_PORT:-}
                [[ $port =~ ^[1-9][0-9]{0,4}$ ]] && (( port >= 1024 && port <= 65535 )) ||
                    die "PX4_AGENT_UDP_PORT must be 1024–65535."
                exec "$agent" udp4 -p "$port"
                ;;
            *) die "PX4_TRANSPORT must be serial, usb or udp." ;;
        esac
        ;;
    stack)
        python3 "$here/runtime_config.py" /etc/drone/drone.env --release "$here/../../.." >/dev/null
        source_overlay "$here/../../.."
        for executable in px4_interface_node/px4_interface_node safety_monitor/safety_monitor state_machine_manager/state_machine_manager; do
            require_libraries "$here/../../../install/lib/$executable"
        done
        python3 "$here/schema.py" verify "$here/../../.." "$(ros2 pkg prefix px4_msgs)" \
            --profile "$PX4_COMPATIBILITY_PROFILE"
        exec ros2 launch "$here/launch/onboard.launch.py" \
            "compatibility_profile:=$PX4_COMPATIBILITY_PROFILE" "${@:2}"
        ;;
    vision)
        export PYTHONNOUSERSITE=1
        source_overlay "$here/../../.."
        exec ros2 launch drone_vision vision.launch.py "${@:2}"
        ;;
    recorder)
        export PYTHONNOUSERSITE=1
        source_overlay "$here/../../.."
        exec ros2 run drone_vision recorder "${@:2}"
        ;;
    *) die "Usage: bash run.sh agent|stack|vision|recorder [arguments]" ;;
esac
