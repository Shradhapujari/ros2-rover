// ESP32 entry point. The hardware layer (motor driver PWM, encoder interrupts and
// the 50 Hz control loop) comes in the second SP-2 session; micro-ROS comes in SP-4.
// Until then this only proves the board builds with the control library linked in.
#include <Arduino.h>

#include "command_watchdog.h"
#include "config.h"
#include "pid.h"

namespace {
control::CommandWatchdog watchdog(config::kCommandTimeoutMs);
control::WheelPid left_pid({config::kKp, config::kKi, config::kKd, config::kKff});
control::WheelPid right_pid({config::kKp, config::kKi, config::kKd, config::kKff});
}  // namespace

void setup() { Serial.begin(115200); }

void loop() {
  // No motor output yet: the watchdog has never been fed, so it reads expired.
  delay(config::kControlPeriodMs);
}
