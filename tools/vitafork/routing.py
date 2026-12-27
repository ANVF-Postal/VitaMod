# VitaMod contributors. GPL-3.0-or-later.

def apply(read, write, replace, modular):
    # Expanded, mixed generator/filter voice scheduler and four-way audio-rate fan-in.
    for filename in ("voice_patch_router.h","expanded_audio_test.h"):
        write("src/synthesis/modules/"+filename,
              (modular/filename).read_text(encoding="utf-8"))
    p="src/synthesis/modules/producers_module.h"
    replace(p,"      void process(int num_samples) override;",'''      void process(int num_samples) override;
      void preparePatch(int num_samples);
      bool patchOscillatorActive(int slot) const;
      uint32_t patchLegacyDependencies(int slot) const;
      void silencePatchOscillator(int slot);
      const poly_float* patchSignal(int slot) const;
      void processPatchOscillator(int slot,int samples,const poly_float* pitch,float semitones,
                                  const poly_float* phase,float cycles,const poly_float* level,float depth);''')
    p="src/synthesis/modules/producers_module.cpp"
    # Existing legacy ordering, FM/RM, summation and automation path are retained.
    # Explicit graphs are now rendered by VoicePatchRouter, never this old split router.
    s=read(p)
    a=s.index("    vita_mod::AudioPlan routing;",s.index("void ProducersModule::process("))
    b=s.index("      auto distortion",a)
    s=s[:a]+'''    using Plan = OscillatorExecutionPlan<kNumOscillators>;
    std::array<Plan::Node, kNumOscillators> nodes{};
    for (int i = 0; i < kNumOscillators; ++i) {
      auto* module = oscillators_[i];
      nodes[i].active = module->isProcessingEnabled();
      if (!nodes[i].active) continue;
'''+s[b:]
    a=s.index("      auto signal=[&]",s.index("void ProducersModule::process("))
    b=s.index("\n    }\n\n    poly_float* filter1_output",a)
    s=s[:a]+'''      auto* oscillator=static_cast<OscillatorModule*>(getLocalProcessor(oscillators_[dest]));
      oscillator->setPatchModulation(nullptr,0.f,nullptr,0.f);
      oscillator->process(num_samples);'''+s[b:]
    a=s.index("    if (routing.explicitRouting()) {",s.index("void ProducersModule::process("))
    b=s.index("    // Legacy presets",a)
    s=s[:a]+s[b:]
    idx=s.rindex("} // namespace vital")
    s=s[:idx]+'''
  void ProducersModule::preparePatch(int num_samples) {
    SynthModule::process(num_samples);
    getLocalProcessor(sampler_)->process(num_samples);
    // Explicit routes sum into FiltersModule's own inputs. Only the
    // legacy raw/direct summands are still read by the output stage.
    utils::zeroBuffer(output(kRawOut)->buffer,num_samples);
    utils::zeroBuffer(output(kDirectOut)->buffer,num_samples);
  }
  bool ProducersModule::patchOscillatorActive(int slot) const { return oscillators_[slot]->isProcessingEnabled(); }
  uint32_t ProducersModule::patchLegacyDependencies(int slot) const {
    uint32_t mask=0;
    auto distortion=oscillators_[slot]->getDistortionType();
    if(SynthOscillator::isFirstModulation(distortion)) mask|=uint32_t(1u<<getFirstModulationIndex(slot));
    if(SynthOscillator::isSecondModulation(distortion)) mask|=uint32_t(1u<<getSecondModulationIndex(slot));
    return mask;
  }
  void ProducersModule::silencePatchOscillator(int slot) {
    static_cast<OscillatorModule*>(getLocalProcessor(oscillators_[slot]))->silence();
  }
  const poly_float* ProducersModule::patchSignal(int slot) const {
    return slot==kNumOscillators ? sampler_->output(SampleModule::kLevelled)->buffer
                               : oscillators_[slot]->output(OscillatorModule::kLevelled)->buffer;
  }
  void ProducersModule::processPatchOscillator(int slot,int samples,const poly_float* pitch,float semitones,
                                               const poly_float* phase,float cycles,const poly_float* level,float depth) {
    auto* module=static_cast<OscillatorModule*>(getLocalProcessor(oscillators_[slot]));
    module->setPatchModulation(pitch,semitones,phase,cycles);
    module->process(samples);
    if(level) {
      auto* signal=oscillators_[slot]->output(OscillatorModule::kLevelled)->buffer;
      for(int n=0;n<samples;++n) signal[n]*=poly_float(1.f)+utils::clamp(level[n],-1.f,1.f)*depth;
    }
  }
'''+s[idx:]
    write(p,s)
    p="src/synthesis/modules/filters_module.h"
    replace(p,"      void processExplicit(int num_samples, const vita_mod::AudioPlan& routing);",'''      void preparePatch(int samples);
      void processPatchFilter(int slot,int samples,const poly_float* cutoff,float semitones);
      void routePatchSignal(uint32_t destinations,const poly_float* buffer,int samples);
      const poly_float* patchSignal(int slot) const;''')
    replace(p,"    protected:\n      const vita_mod::AudioPlan*",'''    protected:
      FilterModule* patchModule(int slot) const { return slot==0?filter_1_:slot==1?filter_2_:extra_filters_[slot-2]; }
      Output* patchInput(int slot) const { return slot==0?filter_1_input_.get():slot==1?filter_2_input_.get():extra_inputs_[slot-2].get(); }
      const vita_mod::AudioPlan*''')
    p="src/synthesis/modules/filters_module.cpp"
    s=read(p)
    a=s.index("  void FiltersModule::processExplicit(")
    b=s.index("  void FiltersModule::process(int num_samples)",a)
    s=s[:a]+'''  void FiltersModule::preparePatch(int samples) {
    for(int i=0;i<kNumFilters;++i) {
      if(!audio_routing_->instances[vita_mod::AudioPlan::kGenerators+i]) continue;
      auto* in=patchInput(i);
      in->buffer=in->owned_buffer.get();
      utils::zeroBuffer(in->buffer,samples);
    }
    utils::zeroBuffer(output(kEffectsOut)->buffer,samples);
    utils::zeroBuffer(output(kDirectOut)->buffer,samples);
  }
  void FiltersModule::processPatchFilter(int slot,int samples,const poly_float* cutoff,float semitones) {
    auto* module=static_cast<FilterModule*>(getLocalProcessor(patchModule(slot)));
    module->setPatchCutoff(cutoff,semitones);
    module->process(samples);
  }
  const poly_float* FiltersModule::patchSignal(int slot) const {
    auto* module=patchModule(slot);
    return module->isOn()?module->output()->buffer:patchInput(slot)->buffer;
  }
  void FiltersModule::routePatchSignal(uint32_t destinations,const poly_float* buffer,int samples) {
    using R=vita_mod::AudioPlan;
    if(!buffer) return;
    for(int i=0;i<kNumFilters;++i) if(destinations&R::filterBit(i)) {
      auto* dest=patchInput(i)->buffer;
      utils::addBuffers(dest,dest,buffer,samples);
    }
    if(destinations&R::kEffects) utils::addBuffers(output(kEffectsOut)->buffer,output(kEffectsOut)->buffer,buffer,samples);
    if(destinations&R::kMaster) utils::addBuffers(output(kDirectOut)->buffer,output(kDirectOut)->buffer,buffer,samples);
  }

'''+s[b:]
    write(p,s)
    replace(p,'''    if (audio_routing_ && audio_routing_->explicitRouting()) {
      processExplicit(num_samples, *audio_routing_);
      return;
    }''','''    for(int i=0;i<kNumFilters;++i)
      static_cast<FilterModule*>(getLocalProcessor(patchModule(i)))->setPatchCutoff(nullptr,0.f);''')
    p="src/synthesis/modules/filter_module.h"
    replace(p,"  class CombModule;","  class CombModule;\n  class PatchCutoffProcessor;")
    replace(p,"      void hardReset() override;","      void hardReset() override;\n      void setPatchCutoff(const poly_float* buffer,float semitones);")
    replace(p,"      Output* filter_mix_;","      Output* filter_mix_;\n      PatchCutoffProcessor* patch_cutoff_=nullptr;")
    p="src/synthesis/modules/filter_module.cpp"
    replace(p,"namespace vital {",'''namespace vital {
  // Inserted after Vital's native base + keytrack + modulation sum, before
  // each supported model's existing sample-resolution MIDI cutoff input.
  class PatchCutoffProcessor : public Processor {
   public:
    PatchCutoffProcessor() : Processor(1,1) {}
    Processor* clone() const override { return new PatchCutoffProcessor(*this); }
    void setSignal(const poly_float* buffer,float semitones) { signal_=buffer; depth_=semitones; }
    void process(int samples) override {
      auto* dest=output()->buffer;
      const auto* base=input()->source->buffer;
      if(!signal_ || depth_==0.f) { utils::copyBuffer(dest,base,samples); return; }
      for(int n=0;n<samples;++n)
        dest[n]=utils::clamp(base[n]+utils::clamp(signal_[n],-1.f,1.f)*depth_,8.f,136.f);
    }
   private:
    const poly_float* signal_=nullptr;
    float depth_=0.f;
  };

  void FilterModule::setPatchCutoff(const poly_float* buffer,float semitones) {
    if(patch_cutoff_) static_cast<PatchCutoffProcessor*>(getLocalProcessor(patch_cutoff_))->setSignal(buffer,semitones);
  }''')
    replace(p,'    Output* midi_cutoff = createModControl(prefix_ + "_cutoff", true, true, current_keytrack->output());','''    Output* midi_cutoff = createModControl(prefix_ + "_cutoff", true, true, current_keytrack->output());
    for(int i=1;i<=kNumFilters;++i) if(prefix_=="filter_"+std::to_string(i)) {
      patch_cutoff_=new PatchCutoffProcessor();
      patch_cutoff_->plug(midi_cutoff);
      addProcessor(patch_cutoff_);
      midi_cutoff=patch_cutoff_->output();
      break;
    }''')
    # Wrap existing sibling modules in a single voice-local scheduling context.
    p="src/synthesis/modules/synth_voice_handler.h"
    replace(p,'#include "producers_module.h"','#include "producers_module.h"\n#include "voice_patch_router.h"')
    replace(p,"      ProducersModule* producers_;","      ProducersModule* producers_;\n      VoicePatchRouter* voice_patch_router_=nullptr;")
    p="src/synthesis/modules/synth_voice_handler.cpp"
    replace(p,"    createNoteArticulation();\n    createProducers();","""    createNoteArticulation();
    voice_patch_router_=new VoicePatchRouter(audio_routing_);
    addSubmodule(voice_patch_router_);
    addProcessor(voice_patch_router_);
    createProducers();""")
    replace(p,"    createFilters(note_from_reference_->output());","    createFilters(note_from_reference_->output());\n    voice_patch_router_->setModules(producers_,filters_module_);")
    replace(p,"    addSubmodule(producers_);\n    addProcessor(producers_);","    voice_patch_router_->addSubmodule(producers_);\n    voice_patch_router_->addProcessor(producers_);")
    replace(p,"    addSubmodule(filters_module_);\n    addProcessor(filters_module_);","    voice_patch_router_->addSubmodule(filters_module_);\n    voice_patch_router_->addProcessor(filters_module_);")
    # UI: cutoff slider is rectangular, same interaction as pitch/phase text targets.
    p="src/interface/editor_sections/filter_section.h"
    replace(p,"    RackGrabHandle* grabHandle() { return title_drag_.get(); }","""    RackGrabHandle* grabHandle() { return title_drag_.get(); }
    Rectangle<int> audioCutoffBounds() const;""")
    p="src/interface/editor_sections/filter_section.cpp"
    replace(p,"void FilterSection::resized() {","""Rectangle<int> FilterSection::audioCutoffBounds() const {
  return cutoff_ && cutoff_->isVisible()?cutoff_->getBounds():Rectangle<int>();
}
void FilterSection::resized() {""")
    p="src/interface/editor_sections/synthesis_interface.cpp"
    replace(p,"  vita_mod::PatchGraph graph;\n  if(!graph.load(state)) return;\n  auto& controls=",'''  for(auto& m:state.modules) if(m.kind==vita_mod::Kind::Filter) {
    bool present=false;
    for(const auto& p:m.ports) if(p.key=="cutoff") present=true;
    if(!present) { m.ports.push_back({"cutoff",vita_mod::PortKind::Parameter,true}); upgraded=true; }
  }
  vita_mod::PatchGraph graph;
  if(!graph.load(state)) return;
  auto& controls=''')
    replace(p,'''    for(bool input:{true,false})
      add(id,input,getLocalPoint(editor,editor->audioJackPoint(input)),filter_viewport_.getBounds(),gold,String(),0.f,"",{},owner,input?1:2);''','''    for(bool input:{true,false})
      add(id,input,getLocalPoint(editor,editor->audioJackPoint(input)),filter_viewport_.getBounds(),gold,String(),0.f,"",{},owner,input?1:2);
    auto cutoff=editor->audioCutoffBounds();
    if(!cutoff.isEmpty()) {
      auto bounds=getLocalArea(editor,cutoff).reduced(2);
      float radius=0.5f*std::min(bounds.getWidth(),bounds.getHeight());
      if(radius>0.f) add(id,true,bounds.getCentre(),filter_viewport_.getBounds(),gold,String(),radius,"cutoff",bounds);
    }''')
    replace(p,'matches[i].to.port=="phase")','matches[i].to.port=="phase" || matches[i].to.port=="cutoff")')
    # Add a source choice to the cable/parameter right-click menu.
    replace(p,'''    options.addItem(int(i+1),"Disconnect "+label);''','''    if(matches[i].to.port=="level" || matches[i].to.port=="pitch" ||
       matches[i].to.port=="phase" || matches[i].to.port=="cutoff")
      options.addItem(int(20000+i),"Adjust depth: "+label);
    options.addItem(int(i+1),"Disconnect "+label);''')
    replace(p,'''    if(revision!=patch_revision_ || selection<=0) return;
    if(selection!=10000''','''    if(revision!=patch_revision_ || selection<=0) return;
    if(selection>=20000 && size_t(selection-20000)<matches.size()) {
      preferred_depth_=matches[size_t(selection-20000)];
      hidePatchDepth();
      return;
    }
    if(selection!=10000''')
    replace(p,'''patch_overlay_->depthTargetFor(depth_cable_.to,target)''','''patch_overlay_->depthTargetFor(depth_cable_.to,target,depth_cable_.from)''')
    replace(p,'''patch_overlay_->depthTargetAt(mouse.toFloat(),hovered)''','''patch_overlay_->depthTargetAt(mouse.toFloat(),hovered,preferred_depth_)''')
    replace(p,'''  showPatchContext(patch_depth_dial_->getBounds().getCentre(),{depth_cable_});''','''  std::vector<vita_mod::Cable> matches;
  for(const auto& c:visible_patch_.cables) if(c.to==depth_cable_.to) matches.push_back(c);
  showPatchContext(patch_depth_dial_->getBounds().getCentre(),std::move(matches));''')
    p="src/interface/editor_sections/synthesis_interface.h"
    replace(p,"    vita_mod::Cable depth_cable_;","    vita_mod::Cable depth_cable_,preferred_depth_;")
    # Native end-to-end tests added below.
    p="src/standalone/main.cpp"
    replace(p,'#include "pitch_phase_test.h"','#include "pitch_phase_test.h"\n#include "expanded_audio_test.h"')
    replace(p,"        bool pitch_phase_ok = vita_mod::pitchPhaseSelfTest();","""        bool pitch_phase_ok = vita_mod::pitchPhaseSelfTest();
        bool expansion_ok = vita_mod::expandedAudioSelfTest();
        std::cout << "Expanded audio graph and fan-in: " << (expansion_ok?"passed":"failed") << newLine;""")
    replace(p,"&& am_plan_ok && pitch_phase_ok;","&& am_plan_ok && pitch_phase_ok && expansion_ok;")
    replace(p,'''          ok=ok && pm_ok;''','''          ok=ok && pm_ok;
          // Exercise cutoff at audio frequency, a filter as a silent
          // modulation-only source, and two simultaneous routes.
          synth.loadInitPreset();
          controls["sample_on"]->set(0.f);
          for(int i=1;i<=vital::kNumOscillators;++i) {
            auto prefix="osc_"+std::to_string(i);
            controls[prefix+"_on"]->set(i==1||i==8?1.f:0.f);
            controls[prefix+"_rack_present"]->set(i==1||i==8?1.f:0.f);
            controls[prefix+"_level"]->set(i==8?1.f:.7f);
            controls[prefix+"_random_phase"]->set(0.f);
          }
          controls["osc_8_transpose"]->set(24.f);
          controls["filter_4_rack_present"]->set(1.f);
          controls["filter_4_on"]->set(1.f);
          controls["filter_4_model"]->set(vital::constants::kDigital);
          controls["filter_4_cutoff"]->set(65.f);
          controls["filter_4_mix"]->set(1.f);
          controls["filter_4_resonance"]->set(.2f);
          PatchGraph expanded;
          auto ca=expanded.add(audioModule(Kind::Oscillator,0));
          auto mo=expanded.add(audioModule(Kind::Oscillator,7));
          auto fi=expanded.add(audioModule(Kind::Filter,3));
          auto eo=expanded.add(audioModule(Kind::Master));
          Cable cutoff{{mo,"out"},{fi,"cutoff"},0.f};
          bool dsp_ok=audioConnect(expanded,ca,fi)&&audioConnect(expanded,fi,eo)&&
                      expanded.connect(cutoff)&&synth.setModularAudioGraph(expanded.state());
          double cutoff_zero=motion();
          dsp_ok=dsp_ok&&expanded.setDepth(cutoff.from,cutoff.to,1.f)&&synth.setModularAudioGraph(expanded.state());
          double cutoff_active=motion();
          controls["osc_8_on"]->set(0.f);
          double cutoff_off=motion();
          dsp_ok=dsp_ok&&cutoff_zero>0&&cutoff_active>0&&cutoff_off>0&&
                 std::abs(cutoff_active-cutoff_zero)>cutoff_zero*.01&&
                 std::abs(cutoff_off-cutoff_zero)<cutoff_zero*.20;
          std::cout<<"Cutoff test: "<<(dsp_ok?"passed":"failed")<<newLine;
          std::cout<<"Audio-rate cutoff normalized motion zero/active/source off: "<<cutoff_zero<<", "<<cutoff_active<<", "<<cutoff_off<<newLine;
          // Rewire so the filter output is not audible directly. It drives
          // oscillator phase before the carrier is evaluated in the same block.
          controls["osc_8_on"]->set(1.f);
          controls["filter_4_cutoff"]->set(110.f);
          Cable returned{{fi,"out"},{ca,"phase"},0.f};
          Cable second{{mo,"out"},{ca,"phase"},0.f};
          cutoff.amount=1.f; // Disconnect the current cable, not its initial zero-depth snapshot.
          dsp_ok=dsp_ok&&expanded.disconnect(cutoff)&&expanded.disconnect(edge(ca,fi))&&
                 expanded.disconnect(edge(fi,eo))&&audioConnect(expanded,mo,fi)&&audioConnect(expanded,ca,eo)&&
                 expanded.connect(returned)&&expanded.connect(second)&&synth.setModularAudioGraph(expanded.state());
          std::cout<<"Filter-return patch rewired: "<<(dsp_ok?"yes":"no")<<newLine;
          double filter_zero=motion();
          dsp_ok=dsp_ok&&expanded.setDepth(returned.from,returned.to,1.f)&&synth.setModularAudioGraph(expanded.state());
          double filter_active=motion();
          dsp_ok=dsp_ok&&expanded.setDepth(second.from,second.to,-1.f)&&synth.setModularAudioGraph(expanded.state());
          double filter_fan_in=motion();
          auto expanded_state=synth.saveToJson();
          dsp_ok=dsp_ok&&synth.loadFromJson(expanded_state)&&synth.getModularAudioGraph(saved_graph)&&
              encodePatchGraph<json>(saved_graph)==expanded_state["vitamod_audio_graph"];
          controls["osc_8_on"]->set(0.f);
          double filter_off=motion();
          dsp_ok=dsp_ok&&filter_zero>0&&filter_active>0&&filter_fan_in>0&&filter_off>0&&
              std::abs(filter_active-filter_zero)>filter_zero*.01&&
              std::abs(filter_fan_in-filter_active)>filter_active*.01&&
              std::abs(filter_off-filter_zero)<filter_zero*.20;
          std::cout<<"Filter return normalized motion zero/active/fan-in/source off: "<<filter_zero<<", "<<filter_active<<", "<<filter_fan_in<<", "<<filter_off<<newLine;
          // Test inter-filter modulation and live polyphonic graph edits.
          controls["osc_8_on"]->set(1.f);
          controls["filter_1_rack_present"]->set(1.f);
          controls["filter_1_on"]->set(1.f);
          controls["filter_1_model"]->set(vital::constants::kDigital);
          controls["filter_1_cutoff"]->set(65.f);
          controls["filter_1_mix"]->set(1.f);
          controls["filter_1_resonance"]->set(.2f);
          PatchGraph cross;
          auto a2=cross.add(audioModule(Kind::Oscillator,0));
          auto m2=cross.add(audioModule(Kind::Oscillator,7));
          auto src_filter=cross.add(audioModule(Kind::Filter,3));
          auto dst_filter=cross.add(audioModule(Kind::Filter,0));
          auto master2=cross.add(audioModule(Kind::Master));
          Cable cross_mod{{src_filter,"out"},{dst_filter,"cutoff"},0.f};
          bool cross_ok=audioConnect(cross,m2,src_filter)&&audioConnect(cross,a2,dst_filter)&&
              audioConnect(cross,dst_filter,master2)&&cross.connect(cross_mod)&&synth.setModularAudioGraph(cross.state());
          double cross_zero=motion();
          cross_ok=cross_ok&&cross.setDepth(cross_mod.from,cross_mod.to,1.f)&&synth.setModularAudioGraph(cross.state());
          double cross_active=motion();
          cross_ok=cross_ok&&cross_zero>0&&cross_active>0&&std::abs(cross_active-cross_zero)>cross_zero*.01;
          engine->allSoundsOff();
          engine->noteOn(60,.7f,0,0); engine->noteOn(67,.7f,0,0); engine->noteOn(72,.5f,0,0);
          float poly_before=livePeak();
          cross_ok=cross_ok&&cross.disconnect(edge(dst_filter,master2))&&synth.setModularAudioGraph(cross.state());
          float poly_muted=livePeak();
          cross_ok=cross_ok&&audioConnect(cross,dst_filter,master2)&&synth.setModularAudioGraph(cross.state());
          float poly_after=livePeak();
          engine->allSoundsOff();
          cross_ok=cross_ok&&poly_before>0.0001f&&poly_muted>=0&&poly_muted<.001f&&poly_after>0.0001f;
          std::cout<<"Filter-to-filter cutoff zero/active: "<<cross_zero<<", "<<cross_active<<newLine;
          std::cout<<"Expanded graph held polyphonic notes before/mute/after: "<<poly_before<<", "<<poly_muted<<", "<<poly_after<<newLine;
          dsp_ok=dsp_ok&&cross_ok;
          std::cout<<"Expanded audio-rate DSP and state: "<<(dsp_ok?"passed":"failed")<<newLine;
          ok=ok&&dsp_ok;''')

    # Comb reset history must include the whole sample-rate cutoff buffer, not
    # only its first/last values (audio-rate modulation can peak inside the block).
    p="src/synthesis/filters/comb_filter.cpp"
    replace(p, """    poly_float min_midi_cutoff = utils::min(filter_state_.midi_cutoff_buffer[0],
                                            filter_state_.midi_cutoff_buffer[num_samples - 1]);""",
    """    poly_float min_midi_cutoff=filter_state_.midi_cutoff_buffer[0];
    for(int n=1;n<num_samples;++n)
      min_midi_cutoff=utils::min(min_midi_cutoff,filter_state_.midi_cutoff_buffer[n]);""")
