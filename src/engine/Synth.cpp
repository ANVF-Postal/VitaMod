// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (c) 2026 VitaMod contributors
#include "Synth.h"
#include <algorithm>
#include <cmath>

namespace vitamod {
namespace { constexpr double tau = 6.2831853071795864769; }
void Synth::prepare(double sampleRate) noexcept {
    rate = std::isfinite(sampleRate) && sampleRate >= 8000.0 ? sampleRate : 48000.0;
    reset();
}
void Synth::reset() noexcept { voices = {}; clock = 0; }
void Synth::setParameters(float g, float a, float r) noexcept {
    gain = std::isfinite(g) ? std::clamp(g, 0.0f, 1.0f) : 0.0f;
    attack = std::isfinite(a) ? std::clamp(a, 0.001f, 2.0f) : 0.01f;
    releaseTime = std::isfinite(r) ? std::clamp(r, 0.005f, 5.0f) : 0.2f;
}
void Synth::noteOn(int channel, int note, float velocity) noexcept {
    if (channel < 1 || channel > 16 || note < 0 || note > 127 || !std::isfinite(velocity)) return;
    if (velocity <= 0.0f) { noteOff(channel, note); return; }
    Voice* target = nullptr;
    for (auto& v : voices)
        if (v.note == note && v.channel == channel && !v.releasing) { target = &v; break; }
    if (!target)
        for (auto& v : voices)
            if (v.note < 0) { target = &v; break; }
    if (!target) {
        target = &voices.front();
        for (auto& v : voices)
            if ((v.releasing && !target->releasing)
                || (v.releasing == target->releasing && v.age < target->age))
                target = &v;
    }
    const auto hz = 440.0 * std::exp2((note - 69) / 12.0);
    *target = {};
    target->channel = channel; target->note = note;
    target->velocity = std::clamp(velocity, 0.0f, 1.0f);
    target->increment = std::min(hz / rate, 0.49);
    target->age = ++clock;
}
void Synth::release(Voice& v) noexcept {
    if (!v.releasing) {
        v.releasing = true;
        v.releaseStep = v.level / static_cast<float>(rate * releaseTime);
    }
}
void Synth::noteOff(int channel, int note) noexcept {
    for (auto& v : voices)
        if (v.note == note && v.channel == channel) release(v);
}
void Synth::allNotesOff(int channel, bool immediate) noexcept {
    for (auto& v : voices)
        if (v.note >= 0 && (channel == 0 || channel == v.channel)) {
            if (immediate) v = {}; else release(v);
        }
}
float Synth::nextSample() noexcept {
    float sum = 0.0f;
    const auto attackStep = 1.0f / static_cast<float>(rate * attack);
    for (auto& v : voices) {
        if (v.note < 0) continue;
        if (v.releasing) {
            v.level -= v.releaseStep;
            if (v.level <= 0.000001f) { v = {}; continue; }
        } else {
            v.level = std::min(1.0f, v.level + attackStep);
        }
        sum += static_cast<float>(std::sin(tau * v.phase)) * v.level * v.velocity;
        v.phase += v.increment;
        if (v.phase >= 1.0) v.phase -= 1.0;
    }
    // Fixed headroom means even 16 phase-aligned voices remain bounded.
    return sum * gain / static_cast<float>(maxVoices);
}
}
