// Encoder ticks to wheel angle and speed, for one wheel.
//
// Only the firmware converts ticks to radians (plan section 7.3), so ticks per
// wheel revolution live here and nowhere in the ROS side. `sign` is +1 or -1:
// the two motors face opposite ways, so one wheel's ticks count backwards when
// the rover drives forward.
#pragma once

#include <cstdint>

namespace control {

class WheelEncoder {
 public:
  WheelEncoder(float ticks_per_rev, int sign) : rad_per_tick_(kTwoPi / ticks_per_rev * sign) {}

  // Wheel angle in rad from the total tick count since boot.
  float position_rad(int32_t total_ticks) const { return total_ticks * rad_per_tick_; }

  // Wheel speed in rad/s from the ticks counted over dt_s. Returns 0 for dt_s <= 0.
  float velocity_rad_s(int32_t delta_ticks, float dt_s) const {
    return dt_s > 0.0f ? delta_ticks * rad_per_tick_ / dt_s : 0.0f;
  }

 private:
  static constexpr float kTwoPi = 6.28318530718f;
  float rad_per_tick_;
};

}  // namespace control
