// ESP32 entry point: TB6612FNG motor driver, quadrature encoders and the 50 Hz
// wheel-speed loop. micro-ROS (SP-4) will set the wheel commands from /wheel_cmd,
// feed the watchdog and publish /wheel_states and /wheel_debug.
//
// Safety: until every pin and the encoder resolution are set in config.h the
// hardware is never touched. Once configured, the motors stay braked until a
// wheel command arrives, and brake again 0.5 s after the last one.
#include <Arduino.h>

#include "command_watchdog.h"
#include "config.h"
#include "quadrature.h"
#include "wheel_controller.h"

namespace {

constexpr int kPins[] = {config::kLeftIn1Pin,       config::kLeftIn2Pin,  config::kLeftPwmPin,
                         config::kRightIn1Pin,      config::kRightIn2Pin, config::kRightPwmPin,
                         config::kDriverStandbyPin, config::kLeftEncAPin, config::kLeftEncBPin,
                         config::kRightEncAPin,     config::kRightEncBPin};

constexpr bool all_pins_set() {
  for (int pin : kPins) {
    if (pin < 0) return false;
  }
  return true;
}
constexpr bool kConfigured = all_pins_set() && config::kTicksPerWheelRev > 0.0f;

// One TB6612FNG channel. duty in [-1, 1]; exactly 0 short-brakes (IN1 = IN2 = high),
// which stops the wheel faster than letting it coast.
struct Motor {
  int in1, in2, pwm, sign;

  void begin() const {
    pinMode(in1, OUTPUT);
    pinMode(in2, OUTPUT);
    ledcAttach(pwm, config::kPwmFrequencyHz, config::kPwmResolutionBits);
    set(0.0f);
  }

  void set(float duty) const {
    duty *= sign;
    const bool brake = duty == 0.0f;
    digitalWrite(in1, brake || duty > 0.0f ? HIGH : LOW);
    digitalWrite(in2, brake || duty < 0.0f ? HIGH : LOW);
    const uint32_t max_duty = (1u << config::kPwmResolutionBits) - 1u;
    ledcWrite(pwm, brake ? 0u : static_cast<uint32_t>(fabsf(duty) * max_duty + 0.5f));
  }
};

// Encoder tick counters, written only by the interrupts. 32-bit loads are atomic on
// the ESP32, so the loop can read them without a lock.
// ponytail: one interrupt per edge; switch to the PCNT peripheral if the measured
// tick rate (SP-5) loads the CPU.
struct Encoder {
  int pin_a, pin_b;
  volatile int32_t ticks = 0;
  volatile uint8_t state = 0;

  uint8_t read() const {
    return static_cast<uint8_t>((digitalRead(pin_a) << 1) | digitalRead(pin_b));
  }
  void IRAM_ATTR on_edge() {
    const uint8_t now = read();
    ticks += control::quadrature_step(state, now);
    state = now;
  }
};

const Motor left_motor{config::kLeftIn1Pin, config::kLeftIn2Pin, config::kLeftPwmPin,
                       config::kLeftMotorSign};
const Motor right_motor{config::kRightIn1Pin, config::kRightIn2Pin, config::kRightPwmPin,
                        config::kRightMotorSign};
Encoder left_encoder{config::kLeftEncAPin, config::kLeftEncBPin};
Encoder right_encoder{config::kRightEncAPin, config::kRightEncBPin};

void IRAM_ATTR on_left_edge() { left_encoder.on_edge(); }
void IRAM_ATTR on_right_edge() { right_encoder.on_edge(); }

const control::PidGains kGains{config::kKp, config::kKi, config::kKd, config::kKff};
control::WheelController left_wheel(control::WheelEncoder(config::kTicksPerWheelRev,
                                                          config::kLeftEncoderSign),
                                    kGains, config::kMaxAccelRadS2);
control::WheelController right_wheel(control::WheelEncoder(config::kTicksPerWheelRev,
                                                           config::kRightEncoderSign),
                                     kGains, config::kMaxAccelRadS2);
control::CommandWatchdog watchdog(config::kCommandTimeoutMs);

// Wheel commands in rad/s. SP-4 sets these from /wheel_cmd and calls watchdog.feed().
float left_cmd_rad_s = 0.0f;
float right_cmd_rad_s = 0.0f;

uint32_t last_loop_us = 0;
int32_t last_left_ticks = 0;
int32_t last_right_ticks = 0;

void attach_encoder(Encoder& encoder, void (*isr)()) {
  pinMode(encoder.pin_a, INPUT);
  pinMode(encoder.pin_b, INPUT);
  encoder.state = encoder.read();
  attachInterrupt(digitalPinToInterrupt(encoder.pin_a), isr, CHANGE);
  attachInterrupt(digitalPinToInterrupt(encoder.pin_b), isr, CHANGE);
}

}  // namespace

void setup() {
  Serial.begin(115200);
  if (!kConfigured) {
    Serial.println("config.h incomplete (pins or ticks per rev): motors disabled");
    return;
  }
  left_motor.begin();
  right_motor.begin();
  pinMode(config::kDriverStandbyPin, OUTPUT);
  digitalWrite(config::kDriverStandbyPin, HIGH);  // driver on; both channels braked
  attach_encoder(left_encoder, on_left_edge);
  attach_encoder(right_encoder, on_right_edge);
  last_loop_us = micros();
}

void loop() {
  if (!kConfigured) {
    delay(1000);
    return;
  }
  const uint32_t now_us = micros();
  if (now_us - last_loop_us < config::kControlPeriodMs * 1000u) return;
  const float dt_s = (now_us - last_loop_us) * 1e-6f;
  last_loop_us = now_us;

  const int32_t left_ticks = left_encoder.ticks;
  const int32_t right_ticks = right_encoder.ticks;
  const bool stopped = watchdog.expired(millis());

  const control::WheelOutput left =
      left_wheel.step(left_cmd_rad_s, stopped, left_ticks - last_left_ticks, dt_s);
  const control::WheelOutput right =
      right_wheel.step(right_cmd_rad_s, stopped, right_ticks - last_right_ticks, dt_s);
  last_left_ticks = left_ticks;
  last_right_ticks = right_ticks;

  left_motor.set(left.duty);
  right_motor.set(right.duty);
}
