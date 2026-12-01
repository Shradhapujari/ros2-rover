// The ESP32's own stop: no wheel command for `timeout_ms` means motors off.
//
// This is the second, independent stop behind the base controller's (plan
// section 7.2). It starts expired, so the motors stay off until the first
// command arrives. Times are millis()-style uint32 and the unsigned subtraction
// stays correct across the 49-day wrap.
#pragma once

#include <cstdint>

namespace control {

class CommandWatchdog {
 public:
  explicit CommandWatchdog(uint32_t timeout_ms) : timeout_ms_(timeout_ms) {}

  void feed(uint32_t now_ms) {
    last_ms_ = now_ms;
    fed_ = true;
  }

  bool expired(uint32_t now_ms) const { return !fed_ || now_ms - last_ms_ > timeout_ms_; }

 private:
  uint32_t timeout_ms_;
  uint32_t last_ms_ = 0;
  bool fed_ = false;
};

}  // namespace control
