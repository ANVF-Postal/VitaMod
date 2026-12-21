// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (c) 2026 VitaMod contributors
#include <juce_audio_utils/juce_audio_utils.h>
#include "engine/GraphSynth.h"
#include <mutex>
#include <functional>
#include <vector>

class GraphEditor;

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
    juce::AudioProcessorEditor* createEditor() override;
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
        vitamod::Compiled incoming;
        if (mailbox.consume(incoming)) synth.apply(incoming);
        if (panic.exchange(false)) synth.allNotesOff(0, true);
        keyboard.processNextMidiBuffer(midi, 0, buffer.getNumSamples(), true);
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
        if (auto xml = state.copyState().createXml()) {
            xml->setAttribute("modularPatch", juce::String(vitamod::encode(snapshot())));
            copyXmlToBinary(*xml, destination);
        }
    }
    void setStateInformation(const void* data, int size) override {
        if (auto xml = getXmlFromBinary(data, size))
            if (xml->hasTagName(state.state.getType().toString())) {
                auto patch = vitamod::Patch::initial();
                std::string error;
                if (xml->hasAttribute("modularPatch") &&
                    !vitamod::decode(xml->getStringAttribute("modularPatch").toStdString(), patch, error)) return;
                if (submit(patch).isNotEmpty()) return;
                xml->removeAttribute("modularPatch");
                state.replaceState(juce::ValueTree::fromXml(*xml));
            }
    }

    vitamod::Patch snapshot() const {
        const std::lock_guard<std::mutex> lock(patchMutex);
        return current;
    }
    juce::String submit(const vitamod::Patch& patch) {
        vitamod::Compiled compiled;
        auto result = vitamod::compile(patch, compiled);
        if (result != vitamod::Error::none) return vitamod::message(result);
        const std::lock_guard<std::mutex> lock(patchMutex);
        if (!mailbox.publish(compiled)) return "Graph update busy; retry";
        current = patch;
        ++revision;
        return {};
    }
    juce::AudioProcessorValueTreeState& parameters() { return state; }
    juce::MidiKeyboardState keyboard;
    std::atomic<unsigned> revision{0};
    std::atomic<bool> panic{false};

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
    vitamod::GraphSynth synth;
    mutable std::mutex patchMutex;
    vitamod::Patch current = vitamod::Patch::initial();
    vitamod::Mailbox mailbox;
    juce::AudioProcessorValueTreeState state;
    std::atomic<float>* gain = nullptr;
    std::atomic<float>* attack = nullptr;
    std::atomic<float>* release = nullptr;
};

namespace {
using namespace vitamod;
class Rows final : public juce::ListBoxModel {
public:
    std::vector<juce::String> text;
    std::function<void(int)> selection;
    int getNumRows() override { return int(text.size()); }
    void paintListBoxItem(int row, juce::Graphics& g, int w, int h, bool selected) override {
        if (row < 0 || row >= int(text.size())) return;
        if (selected) g.fillAll(juce::Colour(0xff285d65));
        else if (row % 2) g.fillAll(juce::Colour(0xff222b34));
        g.setColour(juce::Colour(0xffe6edf3));
        g.setFont(14.f);
        g.drawFittedText(text[size_t(row)], 8, 0, w-16, h, juce::Justification::centredLeft, 1);
    }
    void selectedRowsChanged(int row) override { if(selection) selection(row); }
};
juce::String nodeName(const Node& n) {
    return juce::String(name(n.kind)) + " #" + juce::String(int(n.id)) + (n.scope==Scope::global?" [G]":"");
}
Patch demoPatch() {
    auto p=Patch::initial();
    auto osc=p.nodes[0].id, vca=p.nodes[2].id, out=p.nodes[3].id;
    auto mod=p.add(Kind::oscillator), filter=p.add(Kind::filter), lfo=p.add(Kind::lfo,Scope::global);
    p.nodes[p.find(mod)].p[0]=12;
    p.nodes[p.find(osc)].p[1]=.3f;
    p.nodes[p.find(filter)].p[0]=2400;
    p.nodes[p.find(lfo)].p[0]=.6f;
    p.disconnect(2);
    p.connect({mod,osc,Port::phase,.25f,false});
    p.connect({vca,filter,Port::audio,1,false});
    p.connect({lfo,filter,Port::cutoff,.45f,false});
    p.connect({filter,out,Port::audio,1,false});
    return p;
}
}

class GraphEditor final : public juce::AudioProcessorEditor, private juce::Timer {
public:
    explicit GraphEditor(VitaModProcessor& processor)
        : juce::AudioProcessorEditor(processor), proc(processor),
          keyboard(proc.keyboard,juce::MidiKeyboardComponent::horizontalKeyboard),
          modules("Modules",&nodeRows), cables("Cables",&edgeRows) {
        setResizable(true,true);setResizeLimits(940,620,1600,1100);
        setSize(1020,690);
        for(auto* c:{static_cast<juce::Component*>(&modules),static_cast<juce::Component*>(&cables),
                    static_cast<juce::Component*>(&keyboard),static_cast<juce::Component*>(&kind),
                    static_cast<juce::Component*>(&global),static_cast<juce::Component*>(&source),
                    static_cast<juce::Component*>(&dest),static_cast<juce::Component*>(&port),
                    static_cast<juce::Component*>(&delay),static_cast<juce::Component*>(&depth)})
            addAndMakeVisible(c);
        for(auto* button:{&addNode,&deleteNode,&addEdge,&updateEdge,&deleteEdge,&init,&demo,&copy,&paste,&panicButton})
            addAndMakeVisible(button);
        for(auto* label:{&moduleTitle,&editTitle,&routeTitle,&selectedTitle,&sourceLabel,&destLabel,&portLabel,&depthLabel,&status,&masterLabel})
            addAndMakeVisible(label);
        for(int i=0;i<4;++i){addAndMakeVisible(paramLabels[i]);addAndMakeVisible(params[i]);configureSlider(params[i]);}
        for(int i=0;i<3;++i){addAndMakeVisible(masterLabels[i]);addAndMakeVisible(master[i]);configureSlider(master[i]);}
        masterLabels[0].setText("Output",juce::dontSendNotification);masterLabels[1].setText("Master attack",juce::dontSendNotification);masterLabels[2].setText("Master release",juce::dontSendNotification);
        const char* ids[]={"gain","attack","release"};
        for(int i=0;i<3;++i) attachments[i]=std::make_unique<juce::AudioProcessorValueTreeState::SliderAttachment>(proc.parameters(),ids[i],master[i]);
        configureSlider(depth);depth.setRange(-4,4,.001);depth.setValue(1);
        moduleTitle.setText("MODULES",juce::dontSendNotification);
        editTitle.setText("MODULE CONTROLS",juce::dontSendNotification);
        routeTitle.setText("PATCH ROUTING",juce::dontSendNotification);
        sourceLabel.setText("Source",juce::dontSendNotification);
        destLabel.setText("Destination",juce::dontSendNotification);
        portLabel.setText("Input port",juce::dontSendNotification);
        depthLabel.setText("Depth",juce::dontSendNotification);
        masterLabel.setText("MASTER / VOICE SAFETY",juce::dontSendNotification);
        for(auto* title:{&moduleTitle,&editTitle,&routeTitle,&masterLabel}) title->setColour(juce::Label::textColourId,juce::Colour(0xff60d6c6));
        for(int i=0;i<int(Kind::count);++i) if(Kind(i)!=Kind::output)kind.addItem(name(Kind(i)),i+1);
        kind.setSelectedId(1,juce::dontSendNotification);
        modules.setRowHeight(29);cables.setRowHeight(35);
        modules.setColour(juce::ListBox::backgroundColourId,juce::Colour(0xff192129));
        cables.setColour(juce::ListBox::backgroundColourId,juce::Colour(0xff192129));
        nodeRows.selection=[this](int row){if(!refreshing && row>=0 && row<patch.nodeCount){selected=patch.nodes[row].id;showNode();}};
        edgeRows.selection=[this](int row){if(!refreshing && row>=0 && row<patch.edgeCount){selectedEdge=row;showEdge();}};
        kind.onChange=[this]{global.setEnabled(allowsGlobal(Kind(kind.getSelectedId()-1)));if(!global.isEnabled())global.setToggleState(false,juce::dontSendNotification);};
        kind.onChange();
        dest.onChange=[this]{populatePorts(0);};
        addNode.onClick=[this]{auto p=patch;auto id=p.add(Kind(kind.getSelectedId()-1),global.getToggleState()?Scope::global:Scope::voice);if(!id){report("Cannot add module");return;}if(commit(p)){selected=id;refresh();}};
        deleteNode.onClick=[this]{auto p=patch;if(!p.remove(selected)){report("Output cannot be deleted");return;}if(commit(p)){selected=0;selectedEdge=-1;refresh();}};
        addEdge.onClick=[this]{auto p=patch;if(!p.connect(edgeFromControls())){report("Cable limit reached");return;}if(commit(p)){selectedEdge=p.edgeCount-1;refresh();}};
        updateEdge.onClick=[this]{if(selectedEdge<0||selectedEdge>=patch.edgeCount){report("Select a cable first");return;}auto p=patch;p.edges[selectedEdge]=edgeFromControls();if(commit(p))refresh();};
        deleteEdge.onClick=[this]{auto p=patch;if(!p.disconnect(selectedEdge)){report("Select a cable first");return;}if(commit(p)){selectedEdge=-1;refresh();}};
        init.onClick=[this]{replace(Patch::initial());};
        demo.onClick=[this]{replace(demoPatch());};
        copy.onClick=[this]{juce::SystemClipboard::copyTextToClipboard(juce::String(encode(patch)));report("Patch copied as VitaMod v1 text");};
        paste.onClick=[this]{Patch p;std::string error;if(decode(juce::SystemClipboard::getTextFromClipboard().toStdString(),p,error))replace(p);else report(juce::String(error));};
        panicButton.onClick=[this]{proc.panic=true;report("All voices stopped");};
        for(int i=0;i<4;++i) params[i].onValueChange=[this,i]{
            if(refreshing)return;
            auto p=patch;int index=p.find(selected);if(index<0)return;
            p.nodes[index].p[i]=float(params[i].getValue());commit(p);
        };
        patch=proc.snapshot();seen=proc.revision.load();refresh();report("Ready - select a module, then connect its signal");
        startTimerHz(10);
    }
    ~GraphEditor() override {stopTimer();modules.setModel(nullptr);cables.setModel(nullptr);}
    void paint(juce::Graphics& g) override {
        g.fillAll(juce::Colour(0xff111920));
        g.setColour(juce::Colour(0xffd9e7e9));g.setFont(25.f);
        g.drawText("VitaMod",18,6,150,38,juce::Justification::centredLeft);
        g.setColour(juce::Colour(0xff8199a3));g.setFont(13.f);
        g.drawText("GRAPH LAB / 0.2",170,10,135,32,juce::Justification::centredLeft);
    }
    void resized() override {
        auto area=getLocalBounds().reduced(12);
        auto header=area.removeFromTop(40);header.removeFromLeft(300);
        for(auto* b:{&init,&demo,&copy,&paste,&panicButton})b->setBounds(header.removeFromLeft(110).reduced(3,4));
        area.removeFromTop(8);
        keyboard.setBounds(area.removeFromBottom(70).reduced(1,3));
        status.setBounds(area.removeFromBottom(24));
        auto masters=area.removeFromBottom(59);masterLabel.setBounds(masters.removeFromTop(19));
        for(int i=0;i<3;++i){auto col=masters.removeFromLeft(masters.getWidth()/(3-i));masterLabels[i].setBounds(col.removeFromLeft(99));master[i].setBounds(col.reduced(4,1));}
        area.removeFromBottom(6);
        auto left=area.removeFromLeft(area.getWidth()*28/100);area.removeFromLeft(8);
        auto middle=area.removeFromLeft(area.getWidth()*40/100);area.removeFromLeft(8);
        auto right=area;
        moduleTitle.setBounds(left.removeFromTop(24));
        auto newRow=left.removeFromTop(30);kind.setBounds(newRow.removeFromLeft(newRow.getWidth()-76).reduced(1,2));global.setBounds(newRow);
        auto nodeButtons=left.removeFromTop(32);addNode.setBounds(nodeButtons.removeFromLeft(nodeButtons.getWidth()/2).reduced(1,2));deleteNode.setBounds(nodeButtons.reduced(1,2));
        modules.setBounds(left.reduced(1));
        editTitle.setBounds(middle.removeFromTop(24));selectedTitle.setBounds(middle.removeFromTop(30));
        for(int i=0;i<4;++i){paramLabels[i].setBounds(middle.removeFromTop(22));params[i].setBounds(middle.removeFromTop(36).reduced(2,2));}
        routeTitle.setBounds(right.removeFromTop(24));
        auto routes=right.removeFromTop(4*29+30);
        auto row=[&](juce::Label& label,juce::Component& field){auto line=routes.removeFromTop(29);label.setBounds(line.removeFromLeft(85));field.setBounds(line.reduced(1,2));};
        row(sourceLabel,source);row(destLabel,dest);row(portLabel,port);row(depthLabel,depth);
        delay.setBounds(routes.removeFromTop(30));
        auto buttonRow=right.removeFromTop(31);addEdge.setBounds(buttonRow.removeFromLeft(buttonRow.getWidth()/3).reduced(1,2));
        updateEdge.setBounds(buttonRow.removeFromLeft(buttonRow.getWidth()/2).reduced(1,2));deleteEdge.setBounds(buttonRow.reduced(1,2));
        cables.setBounds(right.reduced(1));
    }
private:
    void configureSlider(juce::Slider& s) {
        s.setSliderStyle(juce::Slider::LinearHorizontal);s.setTextBoxStyle(juce::Slider::TextBoxRight,false,76,23);
        s.setColour(juce::Slider::trackColourId,juce::Colour(0xff60d6c6));
    }
    void report(juce::String s){status.setText(s,juce::dontSendNotification);}
    bool commit(const Patch& p) {
        auto error=proc.submit(p);if(error.isNotEmpty()){report(error);return false;}
        patch=p;seen=proc.revision.load();report("Patch updated");return true;
    }
    void replace(const Patch& p){if(commit(p)){proc.panic=true;selected=0;selectedEdge=-1;refresh();}}
    void timerCallback() override {const auto version=proc.revision.load();if(seen!=version){patch=proc.snapshot();seen=version;selectedEdge=-1;refresh();}}
    void refresh() {
        refreshing=true;
        if(patch.find(selected)<0)selected=patch.nodes[0].id;
        auto oldSource=source.getSelectedId(),oldDest=dest.getSelectedId(),oldPort=port.getSelectedId();
        nodeRows.text.clear();source.clear(juce::dontSendNotification);dest.clear(juce::dontSendNotification);
        for(int i=0;i<patch.nodeCount;++i){
            auto& n=patch.nodes[i];auto label=nodeName(n);nodeRows.text.push_back(label);
            if(n.kind!=Kind::output)source.addItem(label,int(n.id));
            bool has=false;for(int k=0;k<int(Port::count);++k)has|=accepts(n.kind,Port(k));
            if(has)dest.addItem(label,int(n.id));
        }
        source.setSelectedId(oldSource,juce::dontSendNotification);if(!source.getSelectedId())source.setSelectedItemIndex(0,juce::dontSendNotification);
        dest.setSelectedId(oldDest,juce::dontSendNotification);if(!dest.getSelectedId())dest.setSelectedItemIndex(dest.getNumItems()-1,juce::dontSendNotification);
        populatePorts(oldPort);
        edgeRows.text.clear();
        for(int i=0;i<patch.edgeCount;++i){auto& e=patch.edges[i];edgeRows.text.push_back(juce::String(int(e.source))+" > "+juce::String(int(e.dest))+" "+name(e.port)+" "+juce::String(e.depth,2)+(e.delayed?" [1smp]":""));}
        modules.updateContent();cables.updateContent();modules.selectRow(patch.find(selected));
        if(selectedEdge>=0&&selectedEdge<patch.edgeCount){cables.selectRow(selectedEdge);showEdge();}else cables.deselectAllRows();
        showNode();refreshing=false;repaint();
    }
    void showNode(){
        int index=patch.find(selected);if(index<0)return;auto& n=patch.nodes[index];
        selectedTitle.setText(nodeName(n),juce::dontSendNotification);
        bool old=refreshing;refreshing=true;
        for(int i=0;i<4;++i){auto d=parameter(n.kind,i);bool active=d.max>d.min;paramLabels[i].setVisible(active);params[i].setVisible(active);
            if(active){paramLabels[i].setText(d.name,juce::dontSendNotification);params[i].setRange(d.min,d.max,0);params[i].setValue(n.p[i],juce::dontSendNotification);}}
        refreshing=old;
    }
    void populatePorts(int preferred){
        port.clear(juce::dontSendNotification);int n=patch.find(Id(dest.getSelectedId()));if(n<0)return;
        for(int k=0;k<int(Port::count);++k)if(accepts(patch.nodes[n].kind,Port(k)))port.addItem(name(Port(k)),k+1);
        port.setSelectedId(preferred,juce::dontSendNotification);if(!port.getSelectedId())port.setSelectedItemIndex(0,juce::dontSendNotification);
    }
    void showEdge(){
        if(selectedEdge<0||selectedEdge>=patch.edgeCount)return;auto& e=patch.edges[selectedEdge];
        source.setSelectedId(int(e.source),juce::dontSendNotification);dest.setSelectedId(int(e.dest),juce::dontSendNotification);
        populatePorts(int(e.port)+1);depth.setValue(e.depth,juce::dontSendNotification);delay.setToggleState(e.delayed,juce::dontSendNotification);
    }
    Edge edgeFromControls() const {return {Id(source.getSelectedId()),Id(dest.getSelectedId()),Port(port.getSelectedId()-1),float(depth.getValue()),delay.getToggleState()};}
    VitaModProcessor& proc;
    Patch patch{};Id selected=0;int selectedEdge=-1;unsigned seen=0;bool refreshing=false;
    juce::MidiKeyboardComponent keyboard;
    Rows nodeRows,edgeRows;
    juce::ListBox modules,cables;
    juce::ComboBox kind,source,dest,port;
    juce::ToggleButton global{"Global"},delay{"1-sample delay (feedback)"};
    juce::TextButton addNode{"Add"},deleteNode{"Remove"},addEdge{"Connect"},updateEdge{"Update"},deleteEdge{"Remove"};
    juce::TextButton init{"Init"},demo{"PM demo"},copy{"Copy patch"},paste{"Paste patch"},panicButton{"Panic"};
    juce::Label moduleTitle,editTitle,routeTitle,selectedTitle,sourceLabel,destLabel,portLabel,depthLabel,status,masterLabel;
    std::array<juce::Label,4> paramLabels;
    std::array<juce::Slider,4> params;
    juce::Slider depth;
    std::array<juce::Label,3> masterLabels;
    std::array<juce::Slider,3> master;
    std::array<std::unique_ptr<juce::AudioProcessorValueTreeState::SliderAttachment>,3> attachments;
};
juce::AudioProcessorEditor* VitaModProcessor::createEditor() {return new GraphEditor(*this);}
juce::AudioProcessor* JUCE_CALLTYPE createPluginFilter() { return new VitaModProcessor(); }
