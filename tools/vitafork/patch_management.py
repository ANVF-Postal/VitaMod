# VitaMod contributors. GPL-3.0-or-later.
def apply(read,write,replace):
    base='src/common/synth_base.'
    replace(base+'h','    void loadInitPreset();','''    enum class InitMode { Classic, Patch, Empty };
    void loadInitPreset(InitMode mode=InitMode::Classic);
    bool installPatchInit(bool empty);''')
    p=base+'cpp'
    replace(p,'#include "modular_audio_plan.h"','#include "modular_audio_plan.h"\n#include "modular_audio_editor.h"')
    replace(p,'  Startup::doStartupChecks(midi_manager_.get());','''  Startup::doStartupChecks(midi_manager_.get());
  // The engine owns the default, even when a host never opens the editor.
  installPatchInit(false);''')
    replace(p,'void SynthBase::loadInitPreset() {','''bool SynthBase::installPatchInit(bool empty) {
  using namespace vita_mod;
  PatchGraph graph;
  auto fx=graph.add(audioModule(Kind::FxLane));
  auto master=graph.add(audioModule(Kind::Master));
  if(!audioConnect(graph,fx,master)) return false;
  if(!empty) {
    auto osc=graph.add(audioModule(Kind::Oscillator,0));
    if(!audioConnect(graph,osc,fx)) return false;
  }
  if(!setModularAudioGraph(graph.state(),true)) return false;
  // Keep the rack and graph consistent when the editor reconciles them.
  for(int i=0;i<vital::kNumOscillators;++i)
    controls_.at("osc_"+std::to_string(i+1)+"_rack_present")->set(!empty && i==0?1.f:0.f);
  for(int i=0;i<vital::kNumFilters;++i)
    controls_.at("filter_"+std::to_string(i+1)+"_rack_present")->set(0.f);
  controls_.at("smp1_present")->set(0.f);
  setPresetName(empty?"Init Empty Preset":"Init Preset");
  return true;
}

void SynthBase::loadInitPreset(InitMode mode) {''')
    replace(p,'''  initEngine();
  LoadSave::initSaveInfo(save_info_);''','''  initEngine();
  LoadSave::initSaveInfo(save_info_);
  if(mode==InitMode::Classic || !installPatchInit(mode==InitMode::Empty))
    setPresetName("Init Classic Preset");''')
    ui='src/interface/editor_sections/'
    p=ui+'filter_section.cpp'
    # Retain the expanded legacy grid for older projects with OSC 4+.
    replace(ui+'filter_section.h','    void setCableRoutingMode(bool enabled);','''    void setCableRoutingMode(bool enabled);
    void setExtendedInputs(bool extended) {
      if(extended_inputs_==extended) return;
      extended_inputs_=extended;
      if(getWidth()>0 && getHeight()>0) resized();
    }''')
    replace(ui+'filter_section.h','    bool cable_routing_mode_ = false;','''    bool extended_inputs_=false;
    bool cable_routing_mode_ = false;''')
    s=read(p)
    a=s.index('  constexpr int rows=(vita_mod::kHostOscillators')
    b=s.index('  int knobs_x',a)
    s=s[:a]+'''  auto showExtra=[&](OpenGlToggleButton* button,bool visible) {
    if(!button) return;
    button->setVisible(visible);
    button->getGlComponent()->setVisible(visible);
  };
  showExtra(osc4_input_.get(),extended_inputs_);
  for(int i=4;i<vital::kNumOscillators;++i)
    showExtra(extra_osc_inputs_[i-4].get(),extended_inputs_ && i<vita_mod::kHostOscillators);
  if(!extended_inputs_) {
    // Vital's original two columns and centered serial filter input.
    float input_height=(knob_section_height-2*(widget_margin+internal_margin))/3.0f;
    int right=inputs_width-widget_margin-input_width;
    int osc_y=knob_y+widget_margin;
    int other_y=knob_y+(knob_section_height-input_height)/2.0f;
    osc1_input_->setBounds(widget_margin,osc_y,input_width,input_height);
    osc2_input_->setBounds(right,osc_y,input_width,input_height);
    osc3_input_->setBounds(widget_margin,other_y,input_width,input_height);
    sample_input_->setBounds(right,other_y,input_width,input_height);
    int filter_y=getHeight()-input_height-widget_margin;
    filter_input_->setBounds((inputs_width-input_width)/2,filter_y,input_width,input_height);
  } else {
'''+s[a:b]+'''  }
'''+s[b:]
    write(p,s)
    p=ui+'synthesis_interface.cpp'
    replace(p,'  if(rackChanged && !loadingRack) rackChanged();','''  if(!patch_mode_) {
    bool extended=false;
    for(int i=3;i<vital::kNumOscillators;++i) extended|=voicePresent(i);
    for(int i=0;i<2;++i) if(filterAt(i)) filterAt(i)->setExtendedInputs(extended);
  }
  if(rackChanged && !loadingRack) rackChanged();''')
    replace(p,'  if(!patch_mode_) end=filter?kGenerators+vita_mod::kHostFilters:vita_mod::kHostOscillators;',
            '  if(!patch_mode_) end=filter?kGenerators+2:3;')
    selector='src/interface/editor_components/synth_preset_selector.'
    replace(selector+'h','    void initPreset();','''    void initPreset();
    void chooseInit(int choice);''')
    p=selector+'cpp'
    replace(p,'  options.addItem(kInitPreset, "Initialize Preset");','''  options.addItem(kInitPreset, "Init Preset");
  options.addItem(20101, "Init Empty Preset");
  options.addItem(20102, "Init Classic Preset");''')
    replace(p,'    if(selection==20001 && rack) rack->enablePatchMode();','''    if(selection==20101 || selection==20102) chooseInit(selection);
    else if(selection==20001 && rack) rack->enablePatchMode();''')
    replace(p,'void SynthPresetSelector::initPreset() {','''void SynthPresetSelector::initPreset() { chooseInit(kInitPreset); }

void SynthPresetSelector::chooseInit(int choice) {''')
    replace(p,'  parent->getSynth()->loadInitPreset();','''  if(!parent) return;
  using Mode=SynthBase::InitMode;
  parent->getSynth()->loadInitPreset(choice==20102?Mode::Classic:
                                     choice==20101?Mode::Empty:Mode::Patch);''')
    from pathlib import Path
    history='patch_cable_history.h'
    write("src/synthesis/modules/"+history,(Path(__file__).resolve().parents[1]/'modular'/history).read_text())
    p=ui+'synthesis_interface.h'
    replace(p,'#pragma once','#pragma once\n#include "patch_cable_history.h"')
    replace(p,'    bool patchModeActive() const', '''    bool canStepCable(bool redo) const;
    void stepCable(bool redo);
    bool patchModeActive() const''')
    replace(p,'    vita_mod::GraphState visible_patch_;','''    vita_mod::GraphState visible_patch_;
    vita_mod::PatchCableHistory cable_history_;''')
    replace(p,'bool notify=true);','bool notify=true,bool remember=true);')
    p=ui+'synthesis_interface.cpp'
    replace(p,'    dial->onDragStart=[this,i] { depth_editing_=i;', '    dial->onDragStart=[this,i] { cable_history_.beginDrag(); depth_editing_=i;')
    replace(p,'    dial->onDragEnd=[this] { depth_editing_=-1;', '    dial->onDragEnd=[this] { cable_history_.endDrag(); depth_editing_=-1;')
    replace(p,'  depth_target_={}; depth_editing_=-1;', '  cable_history_.endDrag();\n  depth_target_={}; depth_editing_=-1;')
    replace(p,'bool SynthesisInterface::publishPatch(const vita_mod::GraphState& state, bool notify) {','''bool SynthesisInterface::canStepCable(bool redo) const {
  return patch_mode_ && rack_synth_ && observed_graph_revision_==rack_synth_->modularGraphRevision() &&
         cable_history_.available(redo);
}
void SynthesisInterface::stepCable(bool redo) {
  if(!canStepCable(redo)) return;
  hidePatchDepth();
  patch_overlay_->cancelDrag();
  cable_history_.step(redo,visible_patch_,[this](const vita_mod::GraphState& target) {
    return publishPatch(target,true,false);
  });
}
bool SynthesisInterface::publishPatch(const vita_mod::GraphState& state, bool notify,bool remember) {''')
    replace(p,'  visible_patch_=state; ++patch_revision_;','''  if(remember) {
    if(notify && patch_mode_) cable_history_.record(visible_patch_,state);
    else cable_history_.clear();
  }
  visible_patch_=state; ++patch_revision_;''')
    replace(p,'  observed_graph_revision_=gui->getSynth()->modularGraphRevision();\n  vita_mod::GraphState state;', '''  if(observed_graph_revision_!=gui->getSynth()->modularGraphRevision()) cable_history_.clear();
  observed_graph_revision_=gui->getSynth()->modularGraphRevision();
  vita_mod::GraphState state;''')
    p=selector+'cpp'
    replace(p,'    options.addItem(20002,"Cable settings...");','''    if(rack->canStepCable(false)) options.addItem(20103,"Undo Cable Edit");
    if(rack->canStepCable(true)) options.addItem(20104,"Redo Cable Edit");
    options.addItem(20002,"Cable settings...");''')
    replace(p,'    else if(selection==20002 && rack)', '''    else if((selection==20103 || selection==20104) && rack) rack->stepCable(selection==20104);
    else if(selection==20002 && rack)''')
    p="src/standalone/main.cpp"
    replace(p,'#include "modular_audio_editor_test.h"', '#include "modular_audio_editor_test.h"\n#include "patch_cable_history.h"')
    replace(p,'        RackTestSynth synth;', '''        RackTestSynth synth;
        vita_mod::GraphState startupGraph;
        if(!synth.getModularAudioGraph(startupGraph) || startupGraph.modules.size()!=3 ||
           startupGraph.cables.size()!=2 || synth.getControls().at("osc_2_rack_present")->value()!=0.f) {
          std::cout<<"Unexpected startup graph"<<newLine;
          setApplicationReturnValue(1);
          quit();
          return;
        }''')
