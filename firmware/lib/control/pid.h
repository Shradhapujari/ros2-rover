// Wheel-speed PID with feed-forward, for one wheel.
//
// Input: target and measured wheel speed in rad/s. Output: motor duty in [-1, 1].
//   duty = kff * target + kp * e + ki * integral(e) + kd * d(measured)/dt
// The derivative acts on the measurement, not the error, so a step in the target
// does not kick the output. The integrator only grows while the output is not
// saturated in the same direction (conditional integration), so it cannot wind up.
// Gains match the /motor_config layout [kp, ki, kd, kff, max_accel].
#pragma once

namespace control {

struct PidGains {
  float kp = 0.0f;
  float ki = 0.0f;
  float kd = 0.0f;
  float kff = 0.0f;
};

class WheelPid {
 public:
  explicit WheelPid(PidGains gains = {}) : gains_(gains) {}

  void set_gains(const PidGains& gains) {
    gains_ = gains;
    reset();
  }
  const PidGains& gains() const { return gains_; }

  void reset() {
    integral_ = 0.0f;
    has_last_ = false;
  }

  // dt_s must be > 0; a non-positive dt returns the feed-forward term only.
  float update(float target_rad_s, float measured_rad_s, float dt_s) {
    const float error = target_rad_s - measured_rad_s;
    const float ff = gains_.kff * target_rad_s;
    if (dt_s <= 0.0f) return clamp(ff);

    float derivative = 0.0f;
    if (has_last_) derivative = -(measured_rad_s - last_measured_) / dt_s;
    last_measured_ = measured_rad_s;
    has_last_ = true;

    const float without_i = ff + gains_.kp * error + gains_.kd * derivative;
    const float unclamped = without_i + gains_.ki * integral_;
    const bool pushing_further =
        (unclamped >= 1.0f && error > 0.0f) || (unclamped <= -1.0f && error < 0.0f);
    if (!pushing_further) integral_ += error * dt_s;

    return clamp(without_i + gains_.ki * integral_);
  }

  float integral() const { return integral_; }

 private:
  static float clamp(float duty) { return duty > 1.0f ? 1.0f : (duty < -1.0f ? -1.0f : duty); }

  PidGains gains_;
  float integral_ = 0.0f;
  float last_measured_ = 0.0f;
  bool has_last_ = false;
};

}  // namespace control
