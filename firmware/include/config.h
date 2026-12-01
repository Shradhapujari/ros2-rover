// Firmware configuration: pins, encoder resolution, PID defaults, timing.
//
// Values marked TODO are not known yet. Never fill them with guesses:
//   pins and board        -> SP-1 (parts) and SP-3 (wiring)
//   ticks per wheel rev   -> SP-5 (measured)
//   PID gains, max accel  -> SP-6 (tuned)
// Until then they are 0 or -1, and main.cpp keeps the motors off.
#pragma once

#include <cstdint>

namespace config {

// Pin map for a TB6612FNG driver (the pre-kickoff draft's assumption; SP-1 confirms
// the driver). -1 = not assigned yet. TODO(SP-3): fill from docs/wiring.md.
constexpr int kLeftIn1Pin = -1;
constexpr int kLeftIn2Pin = -1;
constexpr int kLeftPwmPin = -1;
constexpr int kRightIn1Pin = -1;
constexpr int kRightIn2Pin = -1;
constexpr int kRightPwmPin = -1;
constexpr int kDriverStandbyPin = -1;
constexpr int kLeftEncAPin = -1;
constexpr int kLeftEncBPin = -1;
constexpr int kRightEncAPin = -1;
constexpr int kRightEncBPin = -1;

// Motor PWM. 20 kHz is above hearing; at 80 MHz LEDC clock that allows up to 11 bits.
constexpr uint32_t kPwmFrequencyHz = 20000;
constexpr uint8_t kPwmResolutionBits = 10;

// Encoder ticks per wheel revolution (quadrature, after the gearbox). TODO(measure) in SP-5.
constexpr float kTicksPerWheelRev = 0.0f;
// +1 or -1 so that a positive command drives the wheel forward and forward reads positive.
// The motors face opposite ways, so one side is usually -1. TODO(SP-3): check on the bench.
constexpr int kLeftEncoderSign = 1;
constexpr int kRightEncoderSign = -1;
constexpr int kLeftMotorSign = 1;
constexpr int kRightMotorSign = -1;

// PID defaults, the same layout as /motor_config. TODO(measure) in SP-6.
constexpr float kKp = 0.0f;
constexpr float kKi = 0.0f;
constexpr float kKd = 0.0f;
constexpr float kKff = 0.0f;
constexpr float kMaxAccelRadS2 = 0.0f;  // 0 = no limit

// Timing (plan decision 1 and section 7.2).
constexpr uint32_t kControlPeriodMs = 20;    // 50 Hz control loop and /wheel_states
constexpr uint32_t kCommandTimeoutMs = 500;  // no /wheel_cmd for 0.5 s -> motors off

}  // namespace config
