#!/usr/bin/env bash
# Set up a Raspberry Pi 5 running Ubuntu Server 24.04 as the rover's computer.
# Run it as root from a clone of this repo; it is safe to run again.
#
#   sudo scripts/pi/setup.sh             everything
#   sudo scripts/pi/setup.sh --no-build  skip building the robot image
#
# Settings come from .env in the repo root (see .env.example); only ROVER_*
# names are read, and variables already set in the environment win.
#   ROVER_HOSTNAME       hostname, e.g. rover (reachable as rover.local)
#   ROVER_NTP_SERVER     time server, e.g. the laptop; default: Ubuntu's pool
#   ROVER_ESP32_USB_ID   vendor:product[:serial] of the ESP32's USB port
#   ROVER_LIDAR_USB_ID   vendor:product[:serial] of the lidar's USB adapter
#   ROVER_AGENT          micro-ROS agent service: serial, udp or off; default
#                        serial if ROVER_ESP32_USB_ID is set, otherwise off
#   ROVER_AGENT_BAUD     serial baud rate; default: the agent's, 115200
#   ROVER_AGENT_PORT     UDP port; default 8888
# Unset settings are skipped. scripts/pi/usb_ids.sh prints the USB IDs.
set -euo pipefail

repo="$(cd "$(dirname "$0")/../.." && pwd)"
build_image=1
for arg in "$@"; do
  case "${arg}" in
    --no-build) build_image=0 ;;
    *)
      echo "usage: sudo $0 [--no-build]" >&2
      exit 2
      ;;
  esac
done

step() { printf '\n== %s\n' "$*"; }
die() {
  echo "setup.sh: $*" >&2
  exit 1
}

# Read ROVER_* settings from .env without running it as a script.
load_env() {
  local file="$1" line key value
  [ -f "${file}" ] || return 0
  while IFS= read -r line || [ -n "${line}" ]; do
    [[ "${line}" =~ ^[[:space:]]*(ROVER_[A-Z0-9_]*)=(.*)$ ]] || continue
    key="${BASH_REMATCH[1]}"
    value="${BASH_REMATCH[2]}"
    value="${value%\"}"
    value="${value#\"}"
    value="${value%\'}"
    value="${value#\'}"
    if [ -z "${!key+x}" ]; then
      export "${key}=${value}"
    fi
  done <"${file}"
}

[ "$(id -u)" -eq 0 ] || die "run it as root: sudo $0"
# shellcheck disable=SC1091
. /etc/os-release
if [ "${ID:-}" != ubuntu ] || [ "${VERSION_ID:-}" != 24.04 ]; then
  die "needs Ubuntu 24.04 (found ${PRETTY_NAME:-unknown})"
fi
user="${SUDO_USER:-}"
load_env "${repo}/.env"

# Check every setting before changing anything.
name="${ROVER_HOSTNAME:-}"
if [ -n "${name}" ] && ! [[ "${name}" =~ ^[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?$ ]]; then
  die "ROVER_HOSTNAME '${name}' is not a valid hostname"
fi
for var in ROVER_ESP32_USB_ID ROVER_LIDAR_USB_ID; do
  value="${!var:-}"
  if [ -n "${value}" ] && ! [[ "${value}" =~ ^[0-9a-f]{4}:[0-9a-f]{4}(:[A-Za-z0-9._-]+)?$ ]]; then
    die "${var} '${value}' must look like 10c4:ea60 or 10c4:ea60:SERIAL (scripts/pi/usb_ids.sh)"
  fi
done
agent="${ROVER_AGENT:-}"
if [ -z "${agent}" ]; then
  agent=off
  [ -z "${ROVER_ESP32_USB_ID:-}" ] || agent=serial
fi
case "${agent}" in
  serial)
    [ -n "${ROVER_ESP32_USB_ID:-}" ] ||
      die 'ROVER_AGENT=serial needs ROVER_ESP32_USB_ID, which names /dev/esp32'
    ;;
  udp | off) ;;
  *) die "ROVER_AGENT must be serial, udp or off, not '${agent}'" ;;
esac
for var in ROVER_AGENT_BAUD ROVER_AGENT_PORT; do
  value="${!var:-}"
  if [ -n "${value}" ] && ! [[ "${value}" =~ ^[0-9]+$ ]]; then
    die "${var} must be a number, not '${value}'"
  fi
done

step 'Hostname'
if [ -z "${name}" ]; then
  echo "ROVER_HOSTNAME not set; keeping $(hostname)"
else
  hostnamectl set-hostname "${name}"
  if grep -q '^127\.0\.1\.1[[:space:]]' /etc/hosts; then
    sed -i "s/^127\.0\.1\.1[[:space:]].*/127.0.1.1 ${name}/" /etc/hosts
  else
    echo "127.0.1.1 ${name}" >>/etc/hosts
  fi
  # Ubuntu's Pi images run cloud-init, which would put the old name back on
  # the next boot.
  if [ -d /etc/cloud/cloud.cfg.d ]; then
    printf '%s\n' '# Written by scripts/pi/setup.sh: keep the rover hostname.' \
      'preserve_hostname: true' 'manage_etc_hosts: false' \
      >/etc/cloud/cloud.cfg.d/99-rover-hostname.cfg
  fi
  echo "hostname: ${name}"
fi

step 'Packages'
apt-get update
DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
  openssh-server avahi-daemon docker.io docker-buildx git usbutils

step 'SSH'
# Ubuntu 24.04 starts sshd through ssh.socket; leave whichever is enabled.
if systemctl is-enabled --quiet ssh.socket || systemctl is-enabled --quiet ssh.service; then
  echo 'SSH already enabled'
else
  systemctl enable --now ssh.socket
fi

step 'Time sync'
# ROS 2 nodes on the Pi and the laptop compare timestamps, so both clocks must
# follow NTP. The Pi 5 has no RTC battery by default.
if systemctl list-unit-files systemd-timesyncd.service >/dev/null 2>&1; then
  conf=/etc/systemd/timesyncd.conf.d/rover.conf
  if [ -n "${ROVER_NTP_SERVER:-}" ]; then
    mkdir -p "$(dirname "${conf}")"
    printf '[Time]\nNTP=%s\n' "${ROVER_NTP_SERVER}" >"${conf}"
  else
    rm -f "${conf}"
  fi
  systemctl restart systemd-timesyncd
fi
timedatectl set-ntp true
echo "NTP server: ${ROVER_NTP_SERVER:-distribution default}"

step 'Docker'
systemctl enable --now docker
if [ -n "${user}" ]; then
  # docker: run containers without sudo; dialout: open serial ports.
  usermod -aG docker,dialout "${user}"
  echo "added ${user} to the docker and dialout groups"
fi

step 'Serial device names'
rules=/etc/udev/rules.d/99-rover-serial.rules
rule_for() {
  local id="$1" link="$2" vendor product serial match
  IFS=: read -r vendor product serial <<<"${id}"
  match="ATTRS{idVendor}==\"${vendor}\", ATTRS{idProduct}==\"${product}\""
  if [ -n "${serial}" ]; then
    match+=", ATTRS{serial}==\"${serial}\""
  fi
  # TAG+="systemd" gives the link a device unit, which the agent service
  # follows (started on plug-in, stopped on unplug).
  echo "SUBSYSTEM==\"tty\", ${match}, SYMLINK+=\"${link}\", GROUP=\"dialout\", MODE=\"0660\", TAG+=\"systemd\""
}
rule_lines=()
[ -z "${ROVER_ESP32_USB_ID:-}" ] || rule_lines+=("$(rule_for "${ROVER_ESP32_USB_ID}" esp32)")
[ -z "${ROVER_LIDAR_USB_ID:-}" ] || rule_lines+=("$(rule_for "${ROVER_LIDAR_USB_ID}" rplidar)")
if [ "${#rule_lines[@]}" -eq 0 ]; then
  rm -f "${rules}"
  echo 'ROVER_ESP32_USB_ID and ROVER_LIDAR_USB_ID not set; no /dev/esp32 or /dev/rplidar.'
  echo 'Plug the devices in, run scripts/pi/usb_ids.sh, set the IDs in .env and run this again.'
else
  {
    echo '# Written by scripts/pi/setup.sh from .env; changes here are overwritten.'
    printf '%s\n' "${rule_lines[@]}"
  } >"${rules}"
  cat "${rules}"
  udevadm control --reload
  udevadm trigger --subsystem-match=tty --action=add
fi

step 'micro-ROS agent service'
unit=/etc/systemd/system/rover-microros-agent.service
docker_bin="$(command -v docker)"
# The unit runs docker/agent.sh from this clone. serial: systemd starts it
# when /dev/esp32 appears and stops it when the ESP32 is unplugged; udp: it
# starts at boot. Restart=always restarts the agent if it exits.
agent_unit() {
  local transport="$1" start wanted binds=''
  if [ "${transport}" = serial ]; then
    start="\"${repo}/docker/agent.sh\" serial /dev/esp32${ROVER_AGENT_BAUD:+ ${ROVER_AGENT_BAUD}}"
    binds=$'BindsTo=dev-esp32.device\nAfter=dev-esp32.device'
    wanted=dev-esp32.device
  else
    start="\"${repo}/docker/agent.sh\" udp ${ROVER_AGENT_PORT:-8888}"
    wanted=multi-user.target
  fi
  cat <<EOF
# Written by scripts/pi/setup.sh; changes here are overwritten.
[Unit]
Description=micro-ROS agent for the rover's ESP32 (${transport})
Requires=docker.service
After=docker.service network-online.target
Wants=network-online.target
${binds}

[Service]
Environment=ROVER_AGENT_NAME=rover-microros-agent
ExecStartPre=-${docker_bin} rm -f rover-microros-agent
ExecStart=${start}
ExecStopPost=-${docker_bin} rm -f rover-microros-agent
# docker run passes on the agent's exit code; 143 is SIGTERM from a stop.
SuccessExitStatus=143
Restart=always
RestartSec=2

[Install]
WantedBy=${wanted}
EOF
}
case "${agent}" in
  serial | udp)
    docker pull "$("${repo}/docker/agent.sh" image)"
    # Disable first, so a changed [Install] section (serial vs udp) applies.
    systemctl disable --now rover-microros-agent.service 2>/dev/null || true
    agent_unit "${agent}" | cat -s >"${unit}"
    systemd-analyze verify "${unit}"
    systemctl daemon-reload
    systemctl enable rover-microros-agent.service
    if [ "${agent}" = udp ] || [ -e /dev/esp32 ]; then
      systemctl start rover-microros-agent.service
      echo "agent service started (${agent})"
    else
      echo 'agent service enabled; it starts when the ESP32 is plugged in'
    fi
    ;;
  off)
    if [ -f "${unit}" ]; then
      systemctl disable --now rover-microros-agent.service || true
      rm -f "${unit}"
      systemctl daemon-reload
    fi
    echo 'agent service off (set ROVER_AGENT, or ROVER_ESP32_USB_ID for serial)'
    ;;
esac

if [ "${build_image}" -eq 1 ]; then
  step 'Robot image'
  docker build --target robot -t ros2-rover:robot "${repo}"
  step 'ros2 doctor'
  doctor="$(docker run --rm ros2-rover:robot ros2 doctor 2>/dev/null)"
  echo "${doctor}" | tail -n 3
  grep -qE 'All [0-9]+ checks passed' <<<"${doctor}" || die 'ros2 doctor reported a failed check'
fi

step 'Done'
echo "hostname:  $(hostname) (also $(hostname).local)"
echo "addresses: $(hostname -I)"
for link in esp32 rplidar; do
  if [ -e "/dev/${link}" ]; then
    echo "/dev/${link}: $(readlink -f "/dev/${link}")"
  else
    echo "/dev/${link}: not present"
  fi
done
echo "agent service: ${agent} ($(systemctl is-active rover-microros-agent.service 2>/dev/null || true))"
if [ -n "${user}" ]; then
  echo "Log out and back in so ${user}'s new groups apply."
fi
