// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (c) 2026 VitaMod contributors
#pragma once
#include <array>
#include <cstddef>

namespace vitamod {
class Synth {
public:
    static constexpr std::size_t maxVoices = 16;
    void prepare(double sampleRate) noexcept;
    void reset() noexcept;
    void setParameters(float gain, float attackSeconds, float releaseSeconds) noexcept;
    void noteOn(int channel, int note, float velocity) noexcept;
    void noteOff(int channel, int note) noexcept;
    void allNotesOff(int channel, bool immediate) noexcept;
    float nextSample() noexcept;

private:
    struct Voice {
        int channel = 0, note = -1;
        double phase = 0.0, increment = 0.0;
        float velocity = 0.0f, level = 0.0f, releaseStep = 0.0f;
        bool releasing = false;
        unsigned long long age = 0;
    };
    void release(Voice& voice) noexcept;
    std::array<Voice, maxVoices> voices{};
    double rate = 48000.0;
    float gain = 0.65f, attack = 0.01f, releaseTime = 0.2f;
    unsigned long long clock = 0;
};
}
