#!/usr/bin/env bash
set -euo pipefail
# One clock authority for an isolated WSL lab session. Never change flight gates.
if [[ $(id -u) != 0 ]] || ! grep -qi microsoft /proc/sys/kernel/osrelease; then
  echo 'Requires root inside WSL; do not use on a physical flight computer.' >&2
  exit 2
fi
if [[ $# -lt 4 || $1 != --user || $3 != -- ]]; then
  echo 'Usage: wsl_clock_session.sh --user USER -- COMMAND [ARG...]' >&2
  exit 2
fi
target=$2; shift 3
if ! id "$target" >/dev/null 2>&1 || [[ $(id -u "$target") == 0 ]]; then
  echo 'The test command must run as an existing unprivileged user.' >&2
  exit 2
fi
if pgrep -x px4 >/dev/null; then
  echo 'Stop the existing SITL process before changing the lab clock authority.' >&2
  exit 2
fi
exec 9>/run/drone-wsl-clock-session.lock
flock -n 9 || { echo 'Another lab clock session is active.' >&2; exit 2; }
parameter=/sys/module/hv_utils/parameters/timesync_implicit
previous=$(cat "$parameter")
ntp_was_active=false
if systemctl is-active --quiet systemd-timesyncd; then ntp_was_active=true; fi
if systemctl is-active --quiet chrony; then
  echo 'Another guest clock authority (chrony) is active; refuse to change it implicitly.' >&2
  exit 2
fi
restore() {
  printf '%s\n' "$previous" > "$parameter"
  if [[ $ntp_was_active == true ]]; then systemctl start systemd-timesyncd; fi
  echo "clock_session: restored timesync_implicit=$previous"
}
trap restore EXIT
# The host can still send forceful synchronization even with implicit=N.
# Use host authority instead; do not change Windows time or its NTP settings.
systemctl stop systemd-timesyncd
printf 'Y\n' > "$parameter"
[[ $(cat "$parameter") == Y ]] || exit 2
echo "clock_session: timesync_implicit=$previous -> Y; stopped guest NTP for this lab session"
# Allow the next host sample to settle before creating application watermarks.
sleep 6
echo "clock_session: clocksource=$(cat /sys/devices/system/clocksource/clocksource0/current_clocksource)"
echo "clock_session: running tests as $target; suspend/resume is outside this session's validation"
runuser -u "$target" -- "$@"
