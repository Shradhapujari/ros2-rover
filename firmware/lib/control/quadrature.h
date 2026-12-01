// Quadrature decoding, called from the encoder interrupt on every A or B edge.
//
// state = (A << 1) | B. A forward turn walks 00 -> 01 -> 11 -> 10 -> 00, so each
// edge counts +1 (4 counts per encoder cycle). A jump of both bits at once means
// an edge was missed; it counts 0 rather than guessing the direction.
#pragma once

#include <cstdint>

namespace control {

inline int8_t quadrature_step(uint8_t prev_state, uint8_t state) {
  static constexpr int8_t kTable[16] = {0, +1, -1, 0, -1, 0, 0, +1, +1, 0, 0, -1, 0, -1, +1, 0};
  return kTable[((prev_state & 3u) << 2) | (state & 3u)];
}

}  // namespace control
