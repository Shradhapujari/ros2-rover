// One wheel's 50 Hz control step: ticks -> measured speed, ramp the command, run the PID.
//
// `stopped` comes from the command watchdog. While stopped the duty is 0 and the
// PID and ramp restart from zero, so a late command never resumes with a stale
// integral or a jump. The output carries the /wheel_debug fields for this wheel.
#pragma once

#include <cstdint>

#include "encoder.h"
#include "pid.h"
#include "ramp.h"

namespace control {

struct WheelOutput {
  float target_rad_s;
  float measured_rad_s;
  float duty;
};

class WheelController {
 public:
  WheelController(WheelEncoder encoder, PidGains gains, float max_accel_rad_s2)
      : encoder_(encoder), pid_(gains), ramp_(max_accel_rad_s2) {}

  // From /motor_config [kp, ki, kd, kff, max_accel].
  void configure(const PidGains& gains, float max_accel_rad_s2) {
    pid_.set_gains(gains);
    ramp_.set_max_accel(max_accel_rad_s2);
  }

  WheelOutput step(float commanded_rad_s, bool stopped, int32_t delta_ticks, float dt_s) {
    const float measured = encoder_.velocity_rad_s(delta_ticks, dt_s);
    if (stopped) {
      pid_.reset();
      ramp_.reset(0.0f);
      return {0.0f, measured, 0.0f};
    }
    const float target = ramp_.step(commanded_rad_s, dt_s);
    return {target, measured, pid_.update(target, measured, dt_s)};
  }

  const WheelEncoder& encoder() const { return encoder_; }

 private:
  WheelEncoder encoder_;
  WheelPid pid_;
  Ramp ramp_;
};

}  // namespace control
