#!/usr/bin/env bash
# Print the USB IDs of the serial devices plugged into this machine, in the
# vendor:product:serial form that ROVER_ESP32_USB_ID and ROVER_LIDAR_USB_ID in
# .env take (see scripts/pi/setup.sh). Plug in one device at a time if two
# show the same vendor and product.
set -euo pipefail
shopt -s nullglob

found=0
for dev in /dev/ttyUSB* /dev/ttyACM*; do
  found=1
  props="$(udevadm info --query=property --name="${dev}")"
  vendor="$(sed -n 's/^ID_VENDOR_ID=//p' <<<"${props}")"
  product="$(sed -n 's/^ID_MODEL_ID=//p' <<<"${props}")"
  serial="$(sed -n 's/^ID_SERIAL_SHORT=//p' <<<"${props}")"
  model="$(sed -n 's/^ID_MODEL=//p' <<<"${props}")"
  echo "${dev}  ${vendor}:${product}${serial:+:${serial}}  (${model:-unknown model})"
done
if [ "${found}" -eq 0 ]; then
  echo 'No /dev/ttyUSB* or /dev/ttyACM* devices. Plug one in and run this again.'
fi
