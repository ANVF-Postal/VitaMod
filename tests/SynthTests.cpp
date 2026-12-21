// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (c) 2026 VitaMod contributors
#include "Synth.h"
#include <cmath>
#include <cstdlib>
#include <iostream>

void require(bool condition, const char* message) {
    if (!condition) { std::cerr << "FAIL: " << message << '\n'; std::exit(1); }
}
int main() {
    vitamod::Synth synth;
    for (double rate : {44100.0, 48000.0, 96000.0}) {
        synth.prepare(rate);
        synth.setParameters(1, .001f, .05f);
        require(synth.nextSample() == 0, "initial silence");
        synth.noteOn(1, 69, 1);
        int crossings = 0;
        float previous = 0;
        double energy = 0;
        for (int i = 0; i < static_cast<int>(rate); ++i) {
            float s = synth.nextSample();
            require(std::isfinite(s), "finite oscillator");
            energy += s * s;
            if (previous <= 0 && s > 0) ++crossings;
            previous = s;
        }
        require(crossings >= 439 && crossings <= 441, "A4 pitch");
        require(energy > 1, "audible output");
        synth.noteOff(2, 69);
        energy = 0;
        for (int i = 0; i < 1000; ++i) { const auto s = synth.nextSample(); energy += s*s; }
        require(energy > .1, "channel-specific note off");
        synth.noteOff(1, 69);
        for (int i = 0; i < static_cast<int>(rate * .1); ++i) synth.nextSample();
        require(synth.nextSample() == 0, "release terminates");
        for (int i = 0; i < 40; ++i) synth.noteOn(1, 40 + i, 1);
        for (int i = 0; i < 5000; ++i) {
            const float s = synth.nextSample();
            require(std::isfinite(s) && std::abs(s) <= 1, "polyphony/stealing bounded");
        }
        synth.allNotesOff(1, true);
        require(synth.nextSample() == 0, "all sound off");
        synth.noteOn(1, 60, 1); synth.noteOn(2, 60, 1);
        synth.allNotesOff(1, true);
        energy = 0;
        for (int i = 0; i < 1000; ++i) { const auto s = synth.nextSample(); energy += s*s; }
        require(energy > .1, "channel-specific all sound off");
        synth.noteOn(2, 60, 0);
        for (int i = 0; i < static_cast<int>(rate * .1); ++i) synth.nextSample();
        require(synth.nextSample() == 0, "zero velocity note off");
    }
    std::cout << "All synth core checks passed (44.1/48/96 kHz).\n";
}
