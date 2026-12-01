// Native unit tests for lib/control: pio test -e native
//
// Gains, plant constants and tick counts below are test fixtures, not rover values.
#include <unity.h>

#include "command_watchdog.h"
#include "encoder.h"
#include "pid.h"
#include "quadrature.h"
#include "ramp.h"
#include "wheel_controller.h"

using control::CommandWatchdog;
using control::PidGains;
using control::quadrature_step;
using control::Ramp;
using control::WheelController;
using control::WheelEncoder;
using control::WheelOutput;
using control::WheelPid;

void setUp() {}
void tearDown() {}

// First-order motor model: speed moves toward gain * duty with time constant tau.
struct Motor {
  float speed = 0.0f;
  float gain_rad_s = 20.0f;  // speed at full duty
  float tau_s = 0.1f;
  void step(float duty, float dt) { speed += (gain_rad_s * duty - speed) * dt / tau_s; }
};

// --- PID ---

void test_pid_converges_on_motor_model() {
  WheelPid pid({0.05f, 0.5f, 0.0f, 0.05f});
  Motor motor;
  const float dt = 0.02f, target = 10.0f;
  for (int i = 0; i < 250; ++i) motor.step(pid.update(target, motor.speed, dt), dt);  // 5 s
  TEST_ASSERT_FLOAT_WITHIN(0.05f, target, motor.speed);
}

void test_pid_tracks_negative_target() {
  WheelPid pid({0.05f, 0.5f, 0.0f, 0.05f});
  Motor motor;
  const float dt = 0.02f, target = -8.0f;
  for (int i = 0; i < 250; ++i) motor.step(pid.update(target, motor.speed, dt), dt);
  TEST_ASSERT_FLOAT_WITHIN(0.05f, target, motor.speed);
}

void test_pid_output_is_clamped() {
  WheelPid pid({100.0f, 0.0f, 0.0f, 0.0f});
  TEST_ASSERT_EQUAL_FLOAT(1.0f, pid.update(10.0f, 0.0f, 0.02f));
  TEST_ASSERT_EQUAL_FLOAT(-1.0f, pid.update(-10.0f, 0.0f, 0.02f));
}

void test_pid_feed_forward_only() {
  WheelPid pid({0.0f, 0.0f, 0.0f, 0.05f});
  TEST_ASSERT_EQUAL_FLOAT(0.5f, pid.update(10.0f, 3.0f, 0.02f));
}

void test_pid_integrator_does_not_wind_up_when_saturated() {
  // Target beyond what full duty reaches: output saturates, integral must stop growing.
  WheelPid pid({0.05f, 0.5f, 0.0f, 0.0f});
  Motor motor;
  const float dt = 0.02f;
  for (int i = 0; i < 500; ++i) motor.step(pid.update(100.0f, motor.speed, dt), dt);
  const float integral_saturated = pid.integral();
  for (int i = 0; i < 500; ++i) motor.step(pid.update(100.0f, motor.speed, dt), dt);
  TEST_ASSERT_EQUAL_FLOAT(integral_saturated, pid.integral());

  // Back to a reachable target: duty must drop below full within 0.2 s, not stay stuck.
  float duty = 1.0f;
  for (int i = 0; i < 10; ++i) {
    duty = pid.update(5.0f, motor.speed, dt);
    motor.step(duty, dt);
  }
  TEST_ASSERT_TRUE(duty < 1.0f);
}

void test_pid_derivative_has_no_kick_on_target_step() {
  WheelPid pid({0.0f, 0.0f, 1.0f, 0.0f});
  pid.update(0.0f, 2.0f, 0.02f);
  // Target jumps, measurement stays: derivative on measurement gives zero output.
  TEST_ASSERT_EQUAL_FLOAT(0.0f, pid.update(10.0f, 2.0f, 0.02f));
}

void test_pid_set_gains_resets_integral() {
  WheelPid pid({0.0f, 1.0f, 0.0f, 0.0f});
  pid.update(1.0f, 0.0f, 0.1f);
  TEST_ASSERT_TRUE(pid.integral() > 0.0f);
  pid.set_gains({0.0f, 2.0f, 0.0f, 0.0f});
  TEST_ASSERT_EQUAL_FLOAT(0.0f, pid.integral());
}

void test_pid_ignores_non_positive_dt() {
  WheelPid pid({1.0f, 1.0f, 1.0f, 0.05f});
  TEST_ASSERT_EQUAL_FLOAT(0.5f, pid.update(10.0f, 0.0f, 0.0f));
  TEST_ASSERT_EQUAL_FLOAT(0.0f, pid.integral());
}

// --- Encoder ---

void test_encoder_one_revolution_is_two_pi() {
  WheelEncoder enc(1000.0f, 1);
  TEST_ASSERT_FLOAT_WITHIN(1e-5f, 6.2831853f, enc.position_rad(1000));
}

void test_encoder_velocity() {
  WheelEncoder enc(1000.0f, 1);
  // 10 ticks in 20 ms = 500 ticks/s = 0.5 rev/s = pi rad/s.
  TEST_ASSERT_FLOAT_WITHIN(1e-4f, 3.1415927f, enc.velocity_rad_s(10, 0.02f));
}

void test_encoder_sign_flips_mirrored_wheel() {
  WheelEncoder left(1000.0f, 1), right(1000.0f, -1);
  TEST_ASSERT_TRUE(left.velocity_rad_s(10, 0.02f) > 0.0f);
  TEST_ASSERT_TRUE(right.velocity_rad_s(-10, 0.02f) > 0.0f);
  TEST_ASSERT_FLOAT_WITHIN(1e-5f, left.position_rad(500), right.position_rad(-500));
}

void test_encoder_zero_dt_gives_zero_speed() {
  WheelEncoder enc(1000.0f, 1);
  TEST_ASSERT_EQUAL_FLOAT(0.0f, enc.velocity_rad_s(10, 0.0f));
}

// --- Watchdog ---

void test_watchdog_expired_before_first_command() {
  CommandWatchdog wd(500);
  TEST_ASSERT_TRUE(wd.expired(0));
  TEST_ASSERT_TRUE(wd.expired(10000));
}

void test_watchdog_trips_after_timeout_not_before() {
  CommandWatchdog wd(500);
  wd.feed(1000);
  TEST_ASSERT_FALSE(wd.expired(1000));
  TEST_ASSERT_FALSE(wd.expired(1500));
  TEST_ASSERT_TRUE(wd.expired(1501));
  wd.feed(1600);
  TEST_ASSERT_FALSE(wd.expired(1700));
}

void test_watchdog_survives_millis_wrap() {
  CommandWatchdog wd(500);
  wd.feed(0xFFFFFF00u);                        // 256 ms before the wrap
  TEST_ASSERT_FALSE(wd.expired(0x00000064u));  // 356 ms later, after the wrap
  TEST_ASSERT_TRUE(wd.expired(0x00000200u));   // 768 ms later
}

// --- Ramp ---

void test_ramp_limits_rate() {
  Ramp ramp(10.0f);  // 10 rad/s^2
  TEST_ASSERT_FLOAT_WITHIN(1e-6f, 0.2f, ramp.step(5.0f, 0.02f));
  for (int i = 0; i < 100; ++i) ramp.step(5.0f, 0.02f);
  TEST_ASSERT_EQUAL_FLOAT(5.0f, ramp.value());  // reaches target, no overshoot
  TEST_ASSERT_FLOAT_WITHIN(1e-6f, 4.8f, ramp.step(-5.0f, 0.02f));
}

void test_ramp_zero_means_no_limit() {
  Ramp ramp(0.0f);
  TEST_ASSERT_EQUAL_FLOAT(5.0f, ramp.step(5.0f, 0.02f));
}

// --- Quadrature ---

void test_quadrature_forward_cycle_counts_four() {
  const uint8_t seq[] = {0b00, 0b01, 0b11, 0b10, 0b00};
  int count = 0;
  for (int i = 1; i < 5; ++i) count += quadrature_step(seq[i - 1], seq[i]);
  TEST_ASSERT_EQUAL_INT(4, count);
}

void test_quadrature_backward_cycle_counts_minus_four() {
  const uint8_t seq[] = {0b00, 0b10, 0b11, 0b01, 0b00};
  int count = 0;
  for (int i = 1; i < 5; ++i) count += quadrature_step(seq[i - 1], seq[i]);
  TEST_ASSERT_EQUAL_INT(-4, count);
}

void test_quadrature_no_change_or_skipped_edge_counts_zero() {
  for (uint8_t s = 0; s < 4; ++s) TEST_ASSERT_EQUAL_INT(0, quadrature_step(s, s));
  TEST_ASSERT_EQUAL_INT(0, quadrature_step(0b00, 0b11));
  TEST_ASSERT_EQUAL_INT(0, quadrature_step(0b01, 0b10));
}

// --- Wheel controller ---

// Runs the controller against the motor model, turning wheel angle into whole encoder ticks.
struct WheelSim {
  WheelController ctrl{WheelEncoder(1000.0f, 1), {0.05f, 0.5f, 0.0f, 0.05f}, 50.0f};
  Motor motor;
  float angle_rad = 0.0f;
  int32_t ticks = 0;
  WheelOutput step(float cmd, bool stopped, float dt) {
    const int32_t now_ticks = static_cast<int32_t>(angle_rad / (6.28318530718f / 1000.0f));
    const WheelOutput out = ctrl.step(cmd, stopped, now_ticks - ticks, dt);
    ticks = now_ticks;
    motor.step(out.duty, dt);
    angle_rad += motor.speed * dt;
    return out;
  }
};

void test_wheel_controller_reaches_command_through_encoder() {
  WheelSim sim;
  for (int i = 0; i < 250; ++i) sim.step(10.0f, false, 0.02f);  // 5 s
  TEST_ASSERT_FLOAT_WITHIN(0.3f, 10.0f, sim.motor.speed);
}

void test_wheel_controller_ramps_target() {
  WheelSim sim;
  // 50 rad/s^2 * 0.02 s = 1 rad/s per step.
  TEST_ASSERT_FLOAT_WITHIN(1e-5f, 1.0f, sim.step(10.0f, false, 0.02f).target_rad_s);
  TEST_ASSERT_FLOAT_WITHIN(1e-5f, 2.0f, sim.step(10.0f, false, 0.02f).target_rad_s);
}

void test_wheel_controller_stopped_gives_zero_duty_and_restarts_clean() {
  WheelSim sim;
  for (int i = 0; i < 100; ++i) sim.step(10.0f, false, 0.02f);
  const WheelOutput out = sim.step(10.0f, true, 0.02f);
  TEST_ASSERT_EQUAL_FLOAT(0.0f, out.duty);
  TEST_ASSERT_EQUAL_FLOAT(0.0f, out.target_rad_s);
  TEST_ASSERT_TRUE(out.measured_rad_s > 0.0f);  // still reports the coasting wheel
  // Resumes from a zero target, not from where it was.
  TEST_ASSERT_FLOAT_WITHIN(1e-5f, 1.0f, sim.step(10.0f, false, 0.02f).target_rad_s);
}

int main() {
  UNITY_BEGIN();
  RUN_TEST(test_quadrature_forward_cycle_counts_four);
  RUN_TEST(test_quadrature_backward_cycle_counts_minus_four);
  RUN_TEST(test_quadrature_no_change_or_skipped_edge_counts_zero);
  RUN_TEST(test_wheel_controller_reaches_command_through_encoder);
  RUN_TEST(test_wheel_controller_ramps_target);
  RUN_TEST(test_wheel_controller_stopped_gives_zero_duty_and_restarts_clean);
  RUN_TEST(test_pid_converges_on_motor_model);
  RUN_TEST(test_pid_tracks_negative_target);
  RUN_TEST(test_pid_output_is_clamped);
  RUN_TEST(test_pid_feed_forward_only);
  RUN_TEST(test_pid_integrator_does_not_wind_up_when_saturated);
  RUN_TEST(test_pid_derivative_has_no_kick_on_target_step);
  RUN_TEST(test_pid_set_gains_resets_integral);
  RUN_TEST(test_pid_ignores_non_positive_dt);
  RUN_TEST(test_encoder_one_revolution_is_two_pi);
  RUN_TEST(test_encoder_velocity);
  RUN_TEST(test_encoder_sign_flips_mirrored_wheel);
  RUN_TEST(test_encoder_zero_dt_gives_zero_speed);
  RUN_TEST(test_watchdog_expired_before_first_command);
  RUN_TEST(test_watchdog_trips_after_timeout_not_before);
  RUN_TEST(test_watchdog_survives_millis_wrap);
  RUN_TEST(test_ramp_limits_rate);
  RUN_TEST(test_ramp_zero_means_no_limit);
  return UNITY_END();
}
