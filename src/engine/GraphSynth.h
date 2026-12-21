// SPDX-License-Identifier: GPL-3.0-or-later
#pragma once
#include "Graph.h"
namespace vitamod {
class GraphSynth {
public:
    GraphSynth();
    void prepare(double sampleRate) noexcept;
    void reset() noexcept;
    void apply(const Compiled& graph) noexcept;
    void setParameters(float gain, float attack, float release) noexcept;
    void noteOn(int channel, int note, float velocity) noexcept;
    void noteOff(int channel, int note) noexcept;
    void allNotesOff(int channel, bool immediate) noexcept;
    float nextSample() noexcept;
    // Diagnostics for deterministic portable tests.
    float voiceSignal(int voice, Id id) const noexcept;
private:
    struct NodeState {
        double phase=0;
        float value=0, previous=0, memory=0, envelope=0, releaseStep=0, held=0;
        uint32_t rng=1;
        int stage=0;
    };
    using State = std::array<NodeState,maxNodes>;
    struct Voice {
        State state{};
        int channel=0,note=-1;
        bool gate=false;
        float velocity=0,life=0,releaseStep=0;
        uint64_t age=0;
    };
    void startState(NodeState& state,const Node& n,uint32_t seed) noexcept;
    void release(Voice& v) noexcept;
    float tickNode(int index, State& state, const Voice* voice) noexcept;
    Compiled graph{};
    State globals{};
    std::array<Voice,maxVoices> voices{};
    double rate=48000;
    float gain=.65f, attack=.01f, releaseTime=.2f;
    uint64_t clock=0;
    int outputIndex=0;
};
}
