/* Copyright 2013-2019 Matt Tytel
 *
 * vital is free software: you can redistribute it and/or modify
 * it under the terms of the GNU General Public License as published by
 * the Free Software Foundation, either version 3 of the License, or
 * (at your option) any later version.
 *
 * vital is distributed in the hope that it will be useful,
 * but WITHOUT ANY WARRANTY; without even the implied warranty of
 * MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
 * GNU General Public License for more details.
 *
 * You should have received a copy of the GNU General Public License
 * along with vital.  If not, see <http://www.gnu.org/licenses/>.
 */
// SPDX-License-Identifier: GPL-3.0-or-later
// Modified 2026 by VitaMod contributors: scalar, standalone adapters from
// Vital 636ca0ef517a4db087a6a08a6a8a5e704e21f836.
// futils.h (quickSin/sin), poly_utils.h (getCatmullInterpolationMatrix),
// filters/one_pole_filter.h (tickBasic and computeCoefficient).
#pragma once
#include <cmath>

namespace vitamod::vital_dsp {
inline float quickSin(float phase) noexcept {
    return phase * (8.0f - 16.0f * std::fabs(phase));
}
// phase in [-0.5, 0.5]
inline float sin(float phase) noexcept {
    float approx = quickSin(phase);
    return approx * (0.776f + 0.224f * std::fabs(approx));
}
inline float catmull(float prev, float from, float to, float next, float t) noexcept {
    float half_t = t * 0.5f;
    float half_t2 = t * half_t;
    float half_t3 = half_t2 * t;
    float half_three_t3 = half_t3 * 3.0f;
    return prev * (half_t2 * 2.0f - half_t3 - half_t)
         + from * (half_three_t3 - half_t2 * 5.0f + 1.0f)
         + to * (half_t + half_t2 * 4.0f - half_three_t3)
         + next * (half_t3 - half_t2);
}
inline float onePole(float audio_in, float coefficient, float& filter_state) noexcept {
    float delta = coefficient * (audio_in - filter_state);
    filter_state += delta;
    float current_state = filter_state;
    filter_state += delta;
    return current_state;
}
inline float coefficient(float cutoff, float sample_rate) noexcept {
    float delta_phase = cutoff * (3.14159265358979323846f / sample_rate);
    return std::tan(delta_phase / (delta_phase + 1.0f));
}
}
