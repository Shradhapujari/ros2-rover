// Acceleration limit on the wheel-speed target (`max_accel` in /motor_config).
//
// Moves the current target toward the commanded one by at most
// max_accel_rad_s2 * dt per step, so a step command reaches the PID as a ramp.
// max_accel <= 0 means no limit.
#pragma once

namespace control {

class Ramp {
 public:
  explicit Ramp(float max_accel_rad_s2 = 0.0f) : max_accel_(max_accel_rad_s2) {}

  void set_max_accel(float max_accel_rad_s2) { max_accel_ = max_accel_rad_s2; }
  void reset(float value = 0.0f) { value_ = value; }

  float step(float commanded, float dt_s) {
    if (max_accel_ <= 0.0f || dt_s <= 0.0f) {
      if (max_accel_ <= 0.0f) value_ = commanded;
      return value_;
    }
    const float max_step = max_accel_ * dt_s;
    const float diff = commanded - value_;
    value_ += diff > max_step ? max_step : (diff < -max_step ? -max_step : diff);
    return value_;
  }

  float value() const { return value_; }

 private:
  float max_accel_;
  float value_ = 0.0f;
};

}  // namespace control
