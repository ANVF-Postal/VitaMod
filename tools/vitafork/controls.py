# VitaMod contributors. GPL-3.0-or-later.

def apply(write, replace, modular):
    # Unified control source bridge: typed sources share the same fixed compiled
    # banks and signed depths as audio sources. Their native DSP remains upstream.
    write("src/synthesis/modules/control_source_catalog.h",
          (modular/"control_source_catalog.h").read_text())
    p="src/interface/editor_sections/filter_section.cpp"
    # Match the actual OpenGL slider geometry: not the generous hit rectangles.
    replace(p,'#include "filter_section.h"','#include "filter_section.h"\n#include "cable_geometry.h"')
    replace(p,'    if(slider && slider->isVisible()) result.emplace_back(key,slider->getBounds());','''    if(!slider || !slider->isVisible()) return;
    auto bounds=slider->getBounds();
    if(slider->isRotaryQuad()) {
      auto ring=vita_mod::knobRing(float(bounds.getX()),float(bounds.getY()),float(bounds.getWidth()),float(bounds.getHeight()),
        slider->findValue(Skin::kKnobOffset),slider->findValue(Skin::kKnobArcSize),
        slider->getKnobSizeScale(),slider->findValue(Skin::kKnobArcThickness));
      bounds=Rectangle<float>(ring.center.x-ring.radius,ring.center.y-ring.radius,2*ring.radius,2*ring.radius).getSmallestIntegerContainer();
    } else {
      int margin=std::max(0,int(slider->findValue(Skin::kWidgetMargin)-.5f));
      int width=std::max(3,slider->getLinearSliderWidth()+2);
      if(slider->isHorizontalQuad())
        bounds=Rectangle<int>(bounds.getX()+margin,bounds.getCentreY()-width/2,
          std::max(1,bounds.getWidth()-2*margin),width);
      else if(slider->isVerticalQuad())
        bounds=Rectangle<int>(bounds.getCentreX()-width/2,bounds.getY()+margin,
          width,std::max(1,bounds.getHeight()-2*margin));
    }
    result.emplace_back(key,bounds);''')
    p="src/common/synth_base.h"
    replace(p,'return it == save_info_.end() ? String() : it->second;',
              'return it == save_info_.end() ? String("1") : it->second;')
    replace(p,"    bool getModularAudioGraph(vita_mod::GraphState& graph) const;","""    bool getModularAudioGraph(vita_mod::GraphState& graph) const;
    bool hasModularControlSource(const std::string& binding) const;
    bool removeModularControlSource(const std::string& binding);
    uint64_t modularGraphRevision() const { return modular_graph_revision_.load(); }""")
    replace(p,"    bool modular_audio_enabled_ = false;","    bool modular_audio_enabled_ = false;\n    std::atomic<uint64_t> modular_graph_revision_{0};")
    p="src/common/synth_base.cpp"
    replace(p,"  engine_->setModularAudioRouting(compiled);","  engine_->setModularAudioRouting(compiled);\n  modular_graph_revision_.fetch_add(1);")
    replace(p,"  engine_->setModularAudioRouting(vita_mod::AudioPlan{});","  engine_->setModularAudioRouting(vita_mod::AudioPlan{});\n  modular_graph_revision_.fetch_add(1);")
    replace(p,"void SynthBase::clearModularAudioGraph() {","""bool SynthBase::hasModularControlSource(const std::string& binding) const {
  const ScopedLock lock(modular_graph_lock_);
  return modular_audio_enabled_ && vita_mod::graphHasControlSource(modular_audio_graph_,binding);
}
bool SynthBase::removeModularControlSource(const std::string& binding) {
  vita_mod::GraphState state;
  if(!getModularAudioGraph(state)) return false;
  int slot=vita_mod::controlSourceIndex(binding);
  bool changed=false;
  if(slot>=0) for(auto& c:state.cables) if(c.depth_source==slot+1) {
    c.depth_source=0; changed=true;
  }
  vita_mod::PatchGraph graph;
  if(!graph.load(state)) return false;
  for(const auto& m:state.modules) if(m.host_binding==binding && vita_mod::isControlSourceModule(m))
    return graph.erase(m.id)==vita_mod::EditResult::Changed && setModularAudioGraph(graph.state());
  return changed && setModularAudioGraph(state);
}
void SynthBase::clearModularAudioGraph() {""")
    p="src/synthesis/modules/synth_voice_handler.h"
    replace(p,"      const vita_mod::AudioPlan* audio_routing_;","""      const vita_mod::AudioPlan* audio_routing_;
      std::array<Output*,vita_mod::kControlSources> patch_control_sources_{};
      uint64_t previous_patch_control_mask_=0;
      void updatePatchControlSources();""")
    p="src/synthesis/modules/synth_voice_handler.cpp"
    replace(p,"    VoiceHandler::init();","""    // Bind native source outputs as real processor inputs so dependency
    // ordering places them upstream of the graph router in every voice batch.
    static_assert(kNumMacros==8 && kNumEnvelopes==6 && kNumLfos==8 && kNumRandomLfos==4,
                  "Control source catalog must match native slots");
    for(int i=0;i<kNumMacros;++i)
      data_->mod_sources["macro_control_"+std::to_string(i+1)]=macros[i];
    for(int i=0;i<kNumRandomLfos;++i)
      data_->mod_sources["random_"+std::to_string(i+1)]=random_lfos_[i]->output();
    data_->mod_sources["random"]=random_->output();
    data_->mod_sources["stereo"]=stereo_->output();
    for(int i=0;i<vita_mod::kControlSources;++i) {
      auto* source=data_->mod_sources.at(vita_mod::controlSourceSpec(i).binding);
      patch_control_sources_[i]=source;
      voice_patch_router_->plug(source,i);
    }
    VoiceHandler::init();""")
    replace(p,"  void SynthVoiceHandler::process(int num_samples) {","""  void SynthVoiceHandler::updatePatchControlSources() {
    uint64_t mask=audio_routing_?audio_routing_->control_mask:0;
    for(int i=0;i<vita_mod::kControlSources;++i) {
      auto kind=vita_mod::controlSourceSpec(i).kind;
      // Envelopes already run continuously for the terminal selectors.
      // Only the normally dormant LFO/random processors need activation.
      if(kind!=vita_mod::Kind::Lfo && kind!=vita_mod::Kind::Random &&
         std::string(vita_mod::controlSourceSpec(i).binding)!="random") continue;
      auto* source=patch_control_sources_[i];
      if(!source || !source->owner) continue;
      auto bit=uint64_t(1)<<i;
      if(mask&bit) source->owner->enable(true);
      else if(previous_patch_control_mask_&bit) {
        bool native=false;
        for(auto* processor:enabled_modulation_processors_)
          if(processor->input(ModulationConnectionProcessor::kModulationInput)->source==source) { native=true; break; }
        if(!native) source->owner->enable(false);
      }
    }
    previous_patch_control_mask_=mask;
  }
  void SynthVoiceHandler::process(int num_samples) {
    updatePatchControlSources();""")
    # Avoid allocating std::string on the callback for source kind dispatch.
    replace(p,'std::string(vita_mod::controlSourceSpec(i).binding)!="random"','i!=33')
    p="src/interface/editor_sections/synthesis_interface.h"
    replace(p,"    SynthBase* rack_synth_;","""    SynthBase* rack_synth_;
    uint64_t observed_graph_revision_=0;
    void showControlSourceMenu(Point<int> position,const vita_mod::Endpoint& target);""")
    p="src/interface/editor_sections/synthesis_interface.cpp"
    replace(p,"  patch_overlay_->onConnect = [this](const vita_mod::Cable& c) { connectPatch(c); };","""  patch_overlay_->onConnect = [this](const vita_mod::Cable& c) { connectPatch(c); };
  patch_overlay_->onControlContext=[this](Point<int> point,const vita_mod::Endpoint& target) {
    showControlSourceMenu(point,target);
  };""")
    replace(p,"  visible_patch_=state; ++patch_revision_;","  visible_patch_=state; ++patch_revision_;\n  observed_graph_revision_=gui->getSynth()->modularGraphRevision();")
    replace(p,"  if(!gui) return;\n  vita_mod::GraphState state;\n  if(!gui->getSynth()->getModularAudioGraph(state)) {","""  if(!gui) return;
  observed_graph_revision_=gui->getSynth()->modularGraphRevision();
  vita_mod::GraphState state;
  if(!gui->getSynth()->getModularAudioGraph(state)) {""")
    replace(p,"void SynthesisInterface::timerCallback() {\n  updateTerminalEnvelopes();","""void SynthesisInterface::timerCallback() {
  updateTerminalEnvelopes();
  if(rack_synth_ && observed_graph_revision_!=rack_synth_->modularGraphRevision())
    refreshPatchMode();""")
    replace(p,"void SynthesisInterface::showPatchContext(Point<int> point, std::vector<vita_mod::Cable> matches) {","""void SynthesisInterface::showControlSourceMenu(Point<int> point,const vita_mod::Endpoint& target) {
  using namespace vita_mod;
  if(!rack_synth_ || !patch_mode_ || !parameterEndpoint(visible_patch_,target.module,target.port).module) return;
  auto attempt=[&](int i,PatchGraph& graph) {
    auto spec=controlSourceModule(i);
    auto id=boundModule(graph.state(),spec);
    if(!id) id=graph.add(spec);
    AudioPlan plan;
    return id && graph.connect({{id,"out"},target,.5f}) && compileAudioPlan(graph.state(),plan);
  };
  PopupItems menu;
  menu.explicit_actions=true;
  const char* groups[]={"Macros","Envelopes","LFOs","Random generators","Performance sources"};
  const int starts[]={0,8,14,22,26,36};
  for(int group=0;group<5;++group) {
    PopupItems submenu(groups[group]);
    for(int i=starts[group];i<starts[group+1];++i) {
      PatchGraph candidate;
      if(candidate.load(visible_patch_) && attempt(i,candidate)) submenu.addItem(i+1,controlSourceSpec(i).name);
    }
    if(submenu.size()) menu.addItem(submenu);
  }
  if(!menu.size()) return;
  unsigned revision=patch_revision_;
  showDualPopupSelector(this,point,getDualPopupWidth(),menu,[this,target,revision](int selection) {
    using namespace vita_mod;
    if(revision!=patch_revision_ || selection<1 || selection>kControlSources) return;
    PatchGraph graph;
    if(!graph.load(visible_patch_)) return;
    auto spec=controlSourceModule(selection-1);
    auto id=boundModule(graph.state(),spec);
    if(!id) id=graph.add(spec);
    if(id && graph.connect({{id,"out"},target,.5f})) publishPatch(graph.state());
  });
}
void SynthesisInterface::showPatchContext(Point<int> point, std::vector<vita_mod::Cable> matches) {""")
    # Existing connected right-click menus expose the addition workflow too.
    replace(p,'  options.addItem(10000,"Disconnect all");','''  options.addItem(10000,"Disconnect all");
  vita_mod::Endpoint add_target;
  for(const auto& c:matches) if(vita_mod::parameterEndpoint(visible_patch_,c.to.module,c.to.port).module) {
    add_target=c.to; break;
  }
  if(add_target.module) options.addItem(30000,"Add graph modulation");''')
    replace(p,'showPopupSelector(this,point,options,[this,matches,revision](int selection) {','showPopupSelector(this,point,options,[this,matches,revision,add_target,point](int selection) {')
    replace(p,'    if(revision!=patch_revision_ || selection<=0) return;','''    if(revision!=patch_revision_ || selection<=0) return;
    if(selection==30000 && add_target.module) { showControlSourceMenu(point,add_target); return; }''')
    # Add graph source names to hover depth dial tooltips (control sources don't
    # yet have cross-rack drawn cables).
    replace(p,'  patch_depth_dial_->setTooltip(String(target.cable.to.port)+": "+String(int(std::round(target.cable.amount*100.f)))+"%");','''  String source_name;
  for(const auto& m:visible_patch_.modules) if(m.id==target.cable.from.module) { source_name=String(m.name)+" > "; break; }
  patch_depth_dial_->setTooltip(source_name+String(target.cable.to.port)+": "+String(int(std::round(target.cable.amount*100.f)))+"%");''')
    # Reveal graph-connected sources in the existing rack, remove graph routes
    # alongside legacy connections when a module is deleted.
    p="src/interface/editor_sections/modulation_interface.cpp"
    replace(p,"      bool used = false;\n      if(g==0) {","      bool used = synth_->hasModularControlSource(name);\n      if(g==0) {")
    replace(p,"        used=i==0 || controls.at(name+\"_rack_present\")->value()>.5f ||","        used=used || i==0 || controls.at(name+\"_rack_present\")->value()>.5f ||")
    replace(p,"  const std::string name=button->getName().toStdString(),prefix=name+\"_\";","  const std::string name=button->getName().toStdString(),prefix=name+\"_\";\n  synth_->removeModularControlSource(name);")
    p="src/interface/editor_sections/macro_knob_section.cpp"
    replace(p,"    if ((connections || synth_->getNumModulations(name) || synth_->getControls().at(name)->value() != 0.0f) &&",
              "    if ((connections || synth_->hasModularControlSource(name) || synth_->getNumModulations(name) || synth_->getControls().at(name)->value() != 0.0f) &&")
    replace(p,'  std::string name = "macro_control_" + std::to_string(slot+1);\n  while (true) {',
              '  std::string name = "macro_control_" + std::to_string(slot+1);\n  synth_->removeModularControlSource(name);\n  while (true) {')


    p="src/standalone/main.cpp"
    replace(p,"        synth.loadInitPreset();","        bool cold_macro_ok=synth.getMacroRackOrder()==\"1\";\n        synth.loadInitPreset();")
    replace(p,"        bool macro_ok = vita_mod::macroRackTest();","        bool macro_ok = vita_mod::macroRackTest() && cold_macro_ok;")
    replace(p,"          ok=ok&&model_ok;","""          ok=ok&&model_ok;
          // Native control outputs share the same patch banks as audio sources.
          synth.loadInitPreset();
          controls["sample_on"]->set(0.f);
          for(int i=1;i<=vital::kNumOscillators;++i) {
            auto prefix="osc_"+std::to_string(i);
            controls[prefix+"_on"]->set(i==1?1.f:0.f);
            controls[prefix+"_rack_present"]->set(i==1?1.f:0.f);
            controls[prefix+"_random_phase"]->set(0.f);
            controls[prefix+"_level"]->set(.7f);
          }
          PatchGraph unified;
          auto uc=unified.add(audioModule(Kind::Oscillator,0));
          auto uo=unified.add(audioModule(Kind::Master));
          auto um=unified.add(controlSourceModule(7));
          auto ul=unified.add(controlSourceModule(14));
          auto ur=unified.add(controlSourceModule(22));
          Cable macro_cable{{um,"out"},{uc,"level"},-1.f};
          Cable lfo_cable{{ul,"out"},{uc,"pitch"},0.f};
          Cable random_cable{{ur,"out"},{uc,"phase"},0.f};
          bool unified_ok=audioConnect(unified,uc,uo)&&unified.connect(macro_cable)&&unified.connect(lfo_cable)&&
              unified.connect(random_cable)&&synth.setModularAudioGraph(unified.state());
          controls["macro_control_8"]->set(0.f);
          engine->allSoundsOff(); engine->noteOn(60,.7f,0,0);
          float macro_open=livePeak();
          controls["macro_control_8"]->set(1.f);
          float macro_closed=livePeak();
          controls["macro_control_8"]->set(0.f);
          float macro_reopen=livePeak();
          controls["lfo_1_sync"]->set(0.f);
          controls["lfo_1_frequency"]->set(4.f);
          double lfo_zero=motion();
          unified_ok=unified_ok&&unified.setDepth(lfo_cable.from,lfo_cable.to,1.f)&&synth.setModularAudioGraph(unified.state());
          double lfo_active=motion();
          unified_ok=unified_ok&&synth.isModSourceEnabled("lfo_1")&&synth.isModSourceEnabled("random_1")&&
              macro_open>.01f&&macro_closed>=0.f&&macro_closed<.001f&&macro_reopen>.01f&&
              lfo_zero>0&&lfo_active>0&&std::abs(lfo_active-lfo_zero)>lfo_zero*.01;
          unified_ok=unified_ok&&unified.setDepth(random_cable.from,random_cable.to,.5f)&&synth.setModularAudioGraph(unified.state());
          double random_active=motion();
          auto unified_state=synth.saveToJson();
          unified_ok=unified_ok&&random_active>0&&synth.loadFromJson(unified_state)&&synth.getModularAudioGraph(saved_graph)&&
              encodePatchGraph<json>(saved_graph)==unified_state["vitamod_audio_graph"]&&
              synth.hasModularControlSource("macro_control_8")&&synth.removeModularControlSource("lfo_1")&&
              !synth.hasModularControlSource("lfo_1")&&synth.hasModularControlSource("random_1");
          std::cout<<"Unified macro open/closed/reopened: "<<macro_open<<", "<<macro_closed<<", "<<macro_reopen<<newLine;
          std::cout<<"Unified LFO pitch and random phase: "<<lfo_zero<<", "<<lfo_active<<", "<<random_active<<newLine;
          std::cout<<"Unified native control source graph: "<<(unified_ok?"passed":"failed")<<newLine;
          ok=ok&&unified_ok;""")

    # Measure several settled cycles instead of a single phase-dependent block.
    p="src/standalone/main.cpp"
    replace(p,"if (block == 63) peak = std::max(peak, std::abs(sample));",
              "if (block >= 56) peak = std::max(peak, std::abs(sample));")
    replace(p,'              synth.hasModularControlSource("macro_control_8")&&synth.removeModularControlSource("lfo_1")&&',
    """              synth.hasModularControlSource("macro_control_8")&&synth.connectModulation("lfo_1","osc_1_pan")&&
              synth.removeModularControlSource("lfo_1")&&""")
    replace(p,'          std::cout<<"Unified macro open/closed/reopened: "',"""          engine->allSoundsOff(); engine->noteOn(60,.7f,0,0);
          unified_ok=unified_ok&&livePeak()>=0.f&&synth.isSourceConnected("lfo_1")&&synth.isModSourceEnabled("lfo_1");
          engine->allSoundsOff();
          std::cout<<"Unified macro open/closed/reopened: " """.rstrip())
    # Avoid redundant enable writes and do not let the GUI preview stop a live graph source.
    p="src/common/synth_base.cpp"
    replace(p,'  else if (!isSourceConnected(source))','  else if (!isSourceConnected(source) && !hasModularControlSource(source))')
    p="src/synthesis/modules/synth_voice_handler.cpp"
    replace(p,"      if(mask&bit) source->owner->enable(true);","      if(mask&bit) { if(!source->owner->enabled()) source->owner->enable(true); }")

    p="src/standalone/main.cpp"
    replace(p,"          using SynthBase::loadFromJson;","          using SynthBase::loadFromJson;\n          using SynthBase::processModulationChanges;")
    replace(p,"          engine->allSoundsOff(); engine->noteOn(60,.7f,0,0);\n          unified_ok=unified_ok&&livePeak()>=0.f",
              "          synth.processModulationChanges();\n          engine->allSoundsOff(); engine->noteOn(60,.7f,0,0);\n          unified_ok=unified_ok&&livePeak()>=0.f")
