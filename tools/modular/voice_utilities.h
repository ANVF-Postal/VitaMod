// VitaMod contributors. GPL-3.0-or-later.
#pragma once
#include <cmath>

namespace vita_mod {
// Reference operations for normalized control and feedback signals.
// Each lane owns a separate delay. Read every tap before committing any
// writes for this internal sample, including across host buffer boundaries.
inline float boundedSignal(float x) noexcept {
  if(!std::isfinite(x)) return 0.f;
  return x < -1.f ? -1.f : x > 1.f ? 1.f : x;
}

class SampleDelay {
 public:
  float read() const noexcept { return previous_; }
  void write(float input) noexcept { previous_=boundedSignal(input); }
  void reset() noexcept { previous_=0.f; }
 private:
  float previous_=0.f;
};

inline float mixNormalized(float a,float gain_a,float b,float gain_b) noexcept {
  return boundedSignal(boundedSignal(a)*boundedSignal(gain_a) +
                       boundedSignal(b)*boundedSignal(gain_b));
}
} // namespace vita_mod
