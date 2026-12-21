// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (c) 2026 VitaMod contributors
#include <juce_audio_utils/juce_audio_utils.h>
#include "engine/Synth.h"

class VitaModProcessor final : public juce::AudioProcessor {
public:
    VitaModProcessor()
        : AudioProcessor(BusesProperties().withOutput("Output", juce::AudioChannelSet::stereo(), true)),
          state(*this, nullptr, "VitaModState", makeLayout()) {
        gain = state.getRawParameterValue("gain");
        attack = state.getRawParameterValue("attack");
        release = state.getRawParameterValue("release");
    }
    const juce::String getName() const override { return "VitaMod"; }
    bool acceptsMidi() const override { return true; }
    bool producesMidi() const override { return false; }
    bool isMidiEffect() const override { return false; }
    double getTailLengthSeconds() const override { return 5.0; }
    int getNumPrograms() override { return 1; }
    int getCurrentProgram() override { return 0; }
    void setCurrentProgram(int) override {}
    const juce::String getProgramName(int) override { return "Init"; }
    void changeProgramName(int, const juce::String&) override {}
    bool hasEditor() const override { return true; }
    juce::AudioProcessorEditor* createEditor() override {
        return new juce::GenericAudioProcessorEditor(*this);
    }
    bool isBusesLayoutSupported(const BusesLayout& layout) const override {
        return layout.getMainInputChannelSet().isDisabled()
            && (layout.getMainOutputChannelSet() == juce::AudioChannelSet::mono()
                || layout.getMainOutputChannelSet() == juce::AudioChannelSet::stereo());
    }
    void prepareToPlay(double sampleRate, int) override { synth.prepare(sampleRate); }
    void releaseResources() override { synth.reset(); }
    void reset() override { synth.reset(); }
    void processBlock(juce::AudioBuffer<float>& buffer, juce::MidiBuffer& midi) override {
        juce::ScopedNoDenormals noDenormals;
        buffer.clear();
        synth.setParameters(gain->load(), attack->load(), release->load());
        int cursor = 0;
        const auto renderUntil = [&](int end) {
            for (; cursor < end; ++cursor) {
                const auto sample = synth.nextSample();
                for (int channel = 0; channel < buffer.getNumChannels(); ++channel)
                    buffer.setSample(channel, cursor, sample);
            }
        };
        for (const auto metadata : midi) {
            const int position = juce::jlimit(cursor, buffer.getNumSamples(), metadata.samplePosition);
            renderUntil(position);
            // Avoid constructing MidiMessage for arbitrary-length SysEx on the audio thread.
            if (metadata.numBytes < 1 || metadata.numBytes > 3) continue;
            const auto* data = metadata.data;
            const int type = data[0] & 0xf0;
            const int channel = (data[0] & 0x0f) + 1;
            if (metadata.numBytes != 3) continue;
            if (type == 0x90 && data[2] != 0) synth.noteOn(channel, data[1], data[2] / 127.0f);
            else if (type == 0x80 || type == 0x90) synth.noteOff(channel, data[1]);
            else if (type == 0xb0 && (data[1] == 120 || data[1] == 123))
                synth.allNotesOff(channel, data[1] == 120);
        }
        renderUntil(buffer.getNumSamples());
        midi.clear();
    }
    void getStateInformation(juce::MemoryBlock& destination) override {
        if (auto xml = state.copyState().createXml()) copyXmlToBinary(*xml, destination);
    }
    void setStateInformation(const void* data, int size) override {
        if (auto xml = getXmlFromBinary(data, size))
            if (xml->hasTagName(state.state.getType().toString()))
                state.replaceState(juce::ValueTree::fromXml(*xml));
    }

private:
    static juce::AudioProcessorValueTreeState::ParameterLayout makeLayout() {
        juce::AudioProcessorValueTreeState::ParameterLayout layout;
        layout.add(std::make_unique<juce::AudioParameterFloat>(
            juce::ParameterID{"gain", 1}, "Output", juce::NormalisableRange<float>(0.f, 1.f), 0.65f));
        layout.add(std::make_unique<juce::AudioParameterFloat>(
            juce::ParameterID{"attack", 1}, "Attack (s)", juce::NormalisableRange<float>(0.001f, 2.f, 0.f, 0.3f), 0.01f));
        layout.add(std::make_unique<juce::AudioParameterFloat>(
            juce::ParameterID{"release", 1}, "Release (s)", juce::NormalisableRange<float>(0.005f, 5.f, 0.f, 0.3f), 0.2f));
        return layout;
    }
    vitamod::Synth synth;
    juce::AudioProcessorValueTreeState state;
    std::atomic<float>* gain = nullptr;
    std::atomic<float>* attack = nullptr;
    std::atomic<float>* release = nullptr;
};
juce::AudioProcessor* JUCE_CALLTYPE createPluginFilter() { return new VitaModProcessor(); }
