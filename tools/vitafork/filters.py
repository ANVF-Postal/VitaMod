# VitaMod contributors. GPL-3.0-or-later.

def apply(write, replace, modular):
    # Expanded model-specific filter inputs and independent voice terminal envelopes.
    write("src/synthesis/modules/patch_filter_parameter.h",
          (modular/"patch_filter_parameter.h").read_text())
    p="src/synthesis/modules/filter_module.h"
    replace(p,'#include "formant_module.h"','#include "formant_module.h"\n#include "patch_filter_parameter.h"')
    replace(p,"      void setPatchCutoff(const poly_float* buffer,float semitones);","""      void setPatchCutoff(const poly_float* buffer,float semitones);
      void setPatchParameters(const PatchFilterSignals& signals);""")
    replace(p,"      PatchCutoffProcessor* patch_cutoff_=nullptr;","""      PatchCutoffProcessor* patch_cutoff_=nullptr;
      std::array<PatchFilterParameter*,vita_mod::kFilterParams> patch_params_{};
      PatchFilterSignal patch_mix_;
      Output* patchParameter(Output* base,vita_mod::FilterParam param,bool audio,float min,float max,float scale);""")
    p="src/synthesis/modules/filter_module.cpp"
    replace(p,"  FilterModule::FilterModule(std::string prefix) :","""  Output* FilterModule::patchParameter(Output* base,vita_mod::FilterParam param,bool audio,float min,float max,float scale) {
    if(mono_) return base;
    auto* patch=new PatchFilterParameter(audio,min,max,scale);
    patch->plug(base); addProcessor(patch); patch_params_[int(param)]=patch;
    return patch->output();
  }
  void FilterModule::setPatchParameters(const PatchFilterSignals& signals) {
    for(int i=0;i<vita_mod::kFilterParams;++i) if(patch_params_[i])
      static_cast<PatchFilterParameter*>(getLocalProcessor(patch_params_[i]))->setSignal(signals[i]);
    patch_mix_=signals[int(vita_mod::FilterParam::Mix)];
    static_cast<FormantModule*>(getLocalProcessor(formant_filter_))->setPatchParameters(signals);
  }
  FilterModule::FilterModule(std::string prefix) :""")
    for key,enum,minv,maxv,scale in [
        ("keytrack","Keytrack",-1,1,1),("resonance","Resonance",0,1,1),
        ("drive","Drive",0,20,20),("blend","Blend",0,2,1),("blend_transpose","BlendTranspose",0,84,48)]:
        var="keytrack_amount" if key=="keytrack" else key
        replace(p,f'    Output* {var} = createModControl(prefix_ + "_{key}");',
          f'    Output* {var} = patchParameter(createModControl(prefix_ + "_{key}"),vita_mod::FilterParam::{enum},false,{minv}.f,{maxv}.f,{scale}.f);')
    replace(p,"        audio_out[i] = utils::interpolate(audio_in[i], audio_out[i], current_mix);","""        poly_float patched_mix=current_mix;
        if(patch_mix_.buffer && patch_mix_.depth!=0.f)
          patched_mix=utils::clamp(current_mix+utils::clamp(patch_mix_.buffer[i],-1.f,1.f)*patch_mix_.depth,0.f,1.f);
        audio_out[i] = utils::interpolate(audio_in[i], audio_out[i], patched_mix);""")
    p="src/synthesis/modules/formant_module.h"
    replace(p,'#include "formant_filter.h"','#include "formant_filter.h"\n#include "patch_filter_parameter.h"')
    replace(p,"      void init() override;","""      void init() override;
      void setPatchParameters(const PatchFilterSignals& signals);""")
    replace(p,"      bool mono_;","""      bool mono_;
      std::array<PatchFilterParameter*,vita_mod::kFilterParams> patch_params_{};
      Output* patchParameter(Output* base,vita_mod::FilterParam param,bool audio,float min,float max,float scale);""")
    p="src/synthesis/modules/formant_module.cpp"
    replace(p,"  void FormantModule::init() {","""  Output* FormantModule::patchParameter(Output* base,vita_mod::FilterParam param,bool audio,float min,float max,float scale) {
    if(mono_) return base;
    auto* patch=new PatchFilterParameter(audio,min,max,scale);
    patch->plug(base); addProcessor(patch); patch_params_[int(param)]=patch;
    return patch->output();
  }
  void FormantModule::setPatchParameters(const PatchFilterSignals& signals) {
    for(int i=0;i<vita_mod::kFilterParams;++i) if(patch_params_[i])
      static_cast<PatchFilterParameter*>(getLocalProcessor(patch_params_[i]))->setSignal(signals[i]);
  }
  void FormantModule::init() {""")
    for key,enum,audio,minv,maxv,scale in [
        ("formant_x","FormantX",True,"0.f","1.f","1.f"),("formant_y","FormantY",True,"0.f","1.f","1.f"),
        ("formant_transpose","FormantTranspose",True,"-12.f","12.f","12.f"),
        ("formant_resonance","FormantResonance",False,"0.3f","1.f","0.7f"),
        ("formant_spread","FormantSpread",False,"-1.f","1.f","1.f")]:
        args=", true, true" if audio else ""
        replace(p,f'    Output* {key} = createModControl(prefix_ + "_{key}"{args});',
          f'    Output* {key} = patchParameter(createModControl(prefix_ + "_{key}"{args}),vita_mod::FilterParam::{enum},{str(audio).lower()},{minv},{maxv},{scale});')
    p="src/synthesis/modules/filters_module.h"
    replace(p,"void processPatchFilter(int slot,int samples,const poly_float* cutoff,float semitones);",
              "void processPatchFilter(int slot,int samples,const poly_float* cutoff,float semitones,const PatchFilterSignals& signals);")
    p="src/synthesis/modules/filters_module.cpp"
    replace(p,"void FiltersModule::processPatchFilter(int slot,int samples,const poly_float* cutoff,float semitones) {",
              "void FiltersModule::processPatchFilter(int slot,int samples,const poly_float* cutoff,float semitones,const PatchFilterSignals& signals) {")
    replace(p,"    module->setPatchCutoff(cutoff,semitones);","    module->setPatchCutoff(cutoff,semitones);\n    module->setPatchParameters(signals);")
    replace(p,"    for(int i=0;i<kNumFilters;++i)\n      static_cast<FilterModule*>(getLocalProcessor(patchModule(i)))->setPatchCutoff(nullptr,0.f);",
    """    for(int i=0;i<kNumFilters;++i) {
      auto* module=static_cast<FilterModule*>(getLocalProcessor(patchModule(i)));
      module->setPatchCutoff(nullptr,0.f); module->setPatchParameters({});
    }""")
    # Filter model changes must invalidate targets immediately, not only on scroll.
    p="src/interface/editor_sections/filter_section.h"
    replace(p,"    Rectangle<int> audioCutoffBounds() const;","""    std::function<void()> onPatchTargetsChanged;
    std::vector<std::pair<std::string,Rectangle<int>>> audioParameterBounds() const;""")
    p="src/interface/editor_sections/filter_section.cpp"
    replace(p,"""Rectangle<int> FilterSection::audioCutoffBounds() const {
  return cutoff_ && cutoff_->isVisible()?cutoff_->getBounds():Rectangle<int>();
}""","""std::vector<std::pair<std::string,Rectangle<int>>> FilterSection::audioParameterBounds() const {
  std::vector<std::pair<std::string,Rectangle<int>>> result;
  auto add=[&](const char* key,const std::unique_ptr<SynthSlider>& slider) {
    if(slider && slider->isVisible()) result.emplace_back(key,slider->getBounds());
  };
  add("cutoff",cutoff_); add("resonance",resonance_); add("blend",blend_);
  add("drive",drive_); add("mix",mix_); add("keytrack",keytrack_); add("blend_transpose",blend_transpose_);
  add("formant_x",formant_x_); add("formant_y",formant_y_); add("formant_transpose",formant_transpose_);
  add("formant_resonance",formant_resonance_); add("formant_spread",formant_spread_);
  return result;
}""")
    replace(p,"  drive_->setVisible(!formant && !comb);","  drive_->setVisible(!formant && !comb);\n  if(onPatchTargetsChanged) onPatchTargetsChanged();")
    p="src/interface/editor_sections/synthesis_interface.cpp"
    replace(p,"    auto* grip=filterAt(i)->grabHandle();","    filterAt(i)->onPatchTargetsChanged=[this]{ if(!setting_patch_values_) refreshPatchOverlay(); };\n    auto* grip=filterAt(i)->grabHandle();")
    replace(p,"""    bool present=false;
    for(const auto& p:m.ports) if(p.key=="cutoff") present=true;
    if(!present) { m.ports.push_back({"cutoff",vita_mod::PortKind::Parameter,true}); upgraded=true; }""",
    """    for(const auto& port:vita_mod::audioModule(vita_mod::Kind::Filter).ports) if(port.kind==vita_mod::PortKind::Parameter) {
      bool present=false;
      for(const auto& p:m.ports) if(p.key==port.key) present=true;
      if(!present) { m.ports.push_back(port); upgraded=true; }
    }""")
    replace(p,"""    auto cutoff=editor->audioCutoffBounds();
    if(!cutoff.isEmpty()) {
      auto bounds=getLocalArea(editor,cutoff).reduced(2);
      float radius=0.5f*std::min(bounds.getWidth(),bounds.getHeight());
      if(radius>0.f) add(id,true,bounds.getCentre(),filter_viewport_.getBounds(),gold,String(),radius,"cutoff",bounds);
    }""","""    for(const auto& param:editor->audioParameterBounds()) {
      auto bounds=getLocalArea(editor,param.second);
      float radius=0.5f*std::min(bounds.getWidth(),bounds.getHeight());
      bool linear=param.first=="cutoff" || param.first=="resonance" || param.first=="blend" ||
        param.first=="formant_x" || param.first=="formant_y" || param.first=="formant_transpose";
      if(radius>0.f) add(id,true,bounds.getCentre(),filter_viewport_.getBounds(),gold,String(),radius,param.first,
                        linear?bounds:Rectangle<int>());
    }""")
    replace(p,'if(matches[i].to.port=="level" || matches[i].to.port=="pitch" || matches[i].to.port=="phase" || matches[i].to.port=="cutoff")',
              'if(vita_mod::parameterEndpoint(visible_patch_,matches[i].to.module,matches[i].to.port).module)')
    replace(p,'if(matches[i].to.port=="level" || matches[i].to.port=="pitch" ||\n       matches[i].to.port=="phase" || matches[i].to.port=="cutoff")',
              'if(vita_mod::parameterEndpoint(visible_patch_,matches[i].to.module,matches[i].to.port).module)')
    # Envelope selection retains original velocity/voice-amplitude and square law.
    # All bounded envelopes keep running so switching to an envelope on a held note
    # is deterministic; voice lifetime follows the greater of both terminal gains.
    p="src/common/synth_parameters.cpp"
    replace(p,"    int num_env_parameters = sizeof(env_parameter_list) / sizeof(ValueDetails);","""    static const ValueDetails terminal_envelopes[] = {
      { "out_envelope", 0x010d00, 0.0, kNumEnvelopes-1.0, 0.0, 0.0, 1.0,
        ValueDetails::kIndexed, false, "", "OUT Envelope", nullptr },
      { "fx_envelope", 0x010d00, 0.0, kNumEnvelopes-1.0, 0.0, 0.0, 1.0,
        ValueDetails::kIndexed, false, "", "FX Envelope", nullptr }
    };
    for(const auto& detail:terminal_envelopes) {
      details_lookup_[detail.name]=detail; details_list_.push_back(&details_lookup_[detail.name]);
    }
    static const ValueDetails envelope_presence[] = {
      { "rack_present", 0x010d00, 0.0, 1.0, 0.0, 0.0, 1.0,
        ValueDetails::kIndexed, false, "", "In Rack", strings::kOffOnNames }
    };
    for(int env=0;env<kNumEnvelopes;++env)
      addParameterGroup(envelope_presence,1,env,kEnvIdPrefix,kEnvNamePrefix);
    details_lookup_["env_1_rack_present"].default_value=1.f;
    int num_env_parameters = sizeof(env_parameter_list) / sizeof(ValueDetails);""")
    p="src/synthesis/modules/envelope_module.cpp"
    replace(p,"  void EnvelopeModule::init() {","  void EnvelopeModule::init() {\n    createBaseControl(prefix_ + \"_rack_present\");")
    p="src/synthesis/modules/synth_voice_handler.h"
    replace(p,"      Processor* amplitude_;","      Processor* amplitude_;\n      Processor* direct_amplitude_=nullptr;\n      Processor* terminal_voice_killer_=nullptr;")
    p="src/synthesis/modules/synth_voice_handler.cpp"
    replace(p,"namespace vital {","""namespace vital {
  class TerminalEnvelopeSelect : public Processor {
   public:
    TerminalEnvelopeSelect():Processor(2+kNumEnvelopes,2) {}
    Processor* clone() const override { return new TerminalEnvelopeSelect(*this); }
    void process(int samples) override {
      for(int bus=0;bus<2;++bus) {
        int slot=std::max(0,std::min(kNumEnvelopes-1,int(std::round(input(bus)->at(0)[0]))));
        utils::copyBuffer(output(bus)->buffer,input(2+slot)->source->buffer,samples);
      }
    }
  };
  class TerminalVoiceKiller : public Processor {
   public:
    TerminalVoiceKiller():Processor(2,1) {}
    Processor* clone() const override { return new TerminalVoiceKiller(*this); }
    void process(int samples) override {
      for(int n=0;n<samples;++n) output()->buffer[n]=utils::max(input(0)->at(n),input(1)->at(n));
    }
  };
""")
    replace(p,"    direct_output_->plug(amplitude_, 1);","    direct_output_->plug(direct_amplitude_, 1);")
    replace(p,"    setVoiceKiller(amplitude_->output());","    setVoiceKiller(terminal_voice_killer_->output());")
    replace(p,"new EnvelopeModule(prefix, i == 0)","new EnvelopeModule(prefix, true)")
    replace(p,"""    Processor* control_amplitude = new SmoothMultiply();
    control_amplitude->plug(amplitude_envelope_->output(Envelope::kValue), SmoothMultiply::kAudioRate);
    control_amplitude->plug(amplitude, SmoothMultiply::kControlRate);
    control_amplitude->plug(reset(), SmoothMultiply::kReset);

    amplitude_ = new Square();
    amplitude_->plug(control_amplitude);

    addProcessor(control_amplitude);
    addProcessor(amplitude_);""",
    """    auto* selector=new TerminalEnvelopeSelect();
    selector->plug(createBaseControl("fx_envelope"),0);
    selector->plug(createBaseControl("out_envelope"),1);
    for(int i=0;i<kNumEnvelopes;++i) selector->plug(envelopes_[i]->output(EnvelopeModule::kValue),2+i);
    addProcessor(selector);
    auto gain=[&](int bus)->Processor* {
      auto* control_amplitude=new SmoothMultiply();
      control_amplitude->plug(selector->output(bus),SmoothMultiply::kAudioRate);
      control_amplitude->plug(amplitude,SmoothMultiply::kControlRate);
      control_amplitude->plug(reset(),SmoothMultiply::kReset);
      auto* square=new Square(); square->plug(control_amplitude);
      addProcessor(control_amplitude); addProcessor(square);
      return square;
    };
    amplitude_=gain(0); direct_amplitude_=gain(1);
    terminal_voice_killer_=new TerminalVoiceKiller();
    terminal_voice_killer_->plug(amplitude_,0); terminal_voice_killer_->plug(direct_amplitude_,1);
    addProcessor(terminal_voice_killer_);""")
    replace(p,"    for (int i = 1; i < kNumEnvelopes; ++i)\n      envelopes_[i]->enable(false);","    // Envelopes are terminal-selectable and must track every note event.")
    replace(p,'    if (source != "env_1")','    if (source.compare(0,4,"env_")!=0)')
    # INIT and envelope presence persistence.
    p="src/common/load_save.cpp"
    replace(p,'  save_info["vitamod_macro_order"] = "";','  save_info["vitamod_macro_order"] = "1";')
    p="src/interface/editor_sections/modulation_interface.cpp"
    replace(p,"    source_order_.push_back(button);\n    resized();","""    source_order_.push_back(button);
    if(group==0 && synth_) {
      synth_->valueChangedInternal(button->getName().toStdString()+"_rack_present",1.f);
      if(auto* gui=findParentComponentOfClass<SynthGuiInterface>()) gui->notifyChange();
    }
    resized();""")
    replace(p,"      bool used = false;\n      for (auto* connection : connections) {","""      bool used = false;
      if(g==0) {
        used=i==0 || controls.at(name+"_rack_present")->value()>.5f ||
          int(controls.at("out_envelope")->value())==i || int(controls.at("fx_envelope")->value())==i;
      }
      for (auto* connection : connections) {""")
    replace(p,"          if (control.first.compare(0, prefix.size(), prefix) != 0) continue;","          if (control.first.compare(0, prefix.size(), prefix) != 0 || control.first==name+\"_rack_present\") continue;")
    replace(p,'    PopupItems options; options.addItem(1,"Remove modulator");','    PopupItems options; options.addItem(1,button->getName()=="env_1"?"Reset ENV 1":"Remove modulator");')
    replace(p,"  button->setActiveModulation(false);","""  if(name.compare(0,4,"env_")==0) {
    int slot=std::stoi(name.substr(4))-1;
    for(const char* bus:{"out_envelope","fx_envelope"}) if(int(synth_->getControls().at(bus)->value())==slot)
      synth_->valueChangedInternal(bus,0.f);
  }
  button->setActiveModulation(false);""")
    replace(p,"  source_order_.erase(std::remove(source_order_.begin(),source_order_.end(),button),source_order_.end());","  if(name!=\"env_1\") source_order_.erase(std::remove(source_order_.begin(),source_order_.end(),button),source_order_.end());")
    replace(p,"      if (used) {\n        source_order_.push_back(button);",
    """      if (used) {
        if(g==0) controls.at(name+"_rack_present")->set(1.f);
        source_order_.push_back(button);""")
    # Selectors within the scrolling filter terminal cards.
    p="src/interface/editor_sections/synthesis_interface.h"
    replace(p,"    SynthBase* rack_synth_;","""    SynthBase* rack_synth_;
    std::unique_ptr<OpenGlToggleButton> terminal_env_[2];
    void showTerminalEnvelope(int bus);
    void updateTerminalEnvelopes();""")
    p="src/interface/editor_sections/synthesis_interface.cpp"
    replace(p,"  patch_overlay_ = std::make_unique<AudioPatchOverlay>();","""  for(int i=0;i<2;++i) {
    terminal_env_[i]=std::make_unique<OpenGlToggleButton>(i==0?"OUT Envelope":"FX Envelope");
    auto* b=terminal_env_[i].get(); b->setLookAndFeel(TextLookAndFeel::instance());
    b->setClickingTogglesState(false); b->setText("ENV 1");
    b->setTooltip("Select the voice envelope for this output");
    filter_content_.addAndMakeVisible(b); addOpenGlComponent(b->getGlComponent());
    b->onClick=[this,i]{showTerminalEnvelope(i);};
  }
  patch_overlay_ = std::make_unique<AudioPatchOverlay>();""")
    replace(p,'      g.drawText(i==0?"OUT":"FX 1",card.withTrimmedLeft(23),Justification::centred,false);',
              '      g.drawText(i==0?"OUT":"FX 1",card.withTrimmedLeft(23).withTrimmedBottom(card.getHeight()/3),Justification::centred,false);')
    replace(p,"  int total_filter=std::max(filter_rack_width,x-padding);","""  for(int i=0;i<2;++i) {
    auto* b=terminal_env_[i].get();
    b->setVisible(patch_mode_); b->getGlComponent()->setVisible(patch_mode_);
    if(patch_mode_) {
      int h=std::max(1,(patch_panel_.getHeight()-padding)/2);
      Rectangle<int> card(patch_panel_.getX(),i*(h+padding),patch_panel_.getWidth(),h);
      b->setBounds(card.removeFromBottom(std::max(heading,h/3)).reduced(6,3));
    }
  }
  updateTerminalEnvelopes();
  int total_filter=std::max(filter_rack_width,x-padding);""")
    replace(p,"void SynthesisInterface::timerCallback() {","""void SynthesisInterface::updateTerminalEnvelopes() {
  if(!rack_synth_) return;
  auto& controls=rack_synth_->getControls();
  for(int i=0;i<2;++i) {
    auto* b=terminal_env_[i].get(); if(!b) continue;
    String name="ENV "+String(1+int(controls.at(i==0?"out_envelope":"fx_envelope")->value()));
    if(b->getButtonText()!=name) b->setText(name);
  }
}
void SynthesisInterface::showTerminalEnvelope(int bus) {
  if(!rack_synth_) return;
  auto& controls=rack_synth_->getControls();
  const std::string key=bus==0?"out_envelope":"fx_envelope";
  int selected=int(controls.at(key)->value());
  PopupItems options;
  for(int i=0;i<vital::kNumEnvelopes;++i) {
    if(i==0 || i==selected || controls.at("env_"+std::to_string(i+1)+"_rack_present")->value()>.5f)
      options.addItem(i+1,"ENV "+std::to_string(i+1),i==selected);
  }
  auto* anchor=terminal_env_[bus].get();
  showPopupSelector(anchor,{0,anchor->getHeight()},options,[this,key](int choice) {
    if(choice<1 || choice>vital::kNumEnvelopes) return;
    rack_synth_->valueChangedInternal(key,float(choice-1));
    updateTerminalEnvelopes();
    if(auto* gui=findParentComponentOfClass<SynthGuiInterface>()) gui->notifyChange();
  });
}
void SynthesisInterface::timerCallback() {
  updateTerminalEnvelopes();""")
    p="src/standalone/main.cpp"
    replace(p,'synth.getMacroRackOrder().isEmpty()', 'synth.getMacroRackOrder()=="1"',count=2)


    p="src/standalone/main.cpp"
    replace(p,'          ok=ok&&dsp_ok;','''          ok=ok&&dsp_ok;
          // Formant controls must address their real DSP inputs, not cutoff.
          synth.loadInitPreset();
          controls["sample_on"]->set(0.f);
          for(int i=1;i<=vital::kNumOscillators;++i) {
            std::string prefix="osc_"+std::to_string(i);
            controls[prefix+"_on"]->set(i==1||i==8?1.f:0.f);
            controls[prefix+"_rack_present"]->set(i==1||i==8?1.f:0.f);
            controls[prefix+"_level"]->set(i==8?1.f:.7f);
            controls[prefix+"_random_phase"]->set(0.f);
          }
          controls["osc_8_transpose"]->set(12.f);
          controls["filter_4_rack_present"]->set(1.f);
          controls["filter_4_on"]->set(1.f);
          controls["filter_4_model"]->set(vital::constants::kFormant);
          controls["filter_4_style"]->set(0.f);
          controls["filter_4_formant_x"]->set(.5f);
          controls["filter_4_mix"]->set(1.f);
          PatchGraph model_patch;
          auto mc=model_patch.add(audioModule(Kind::Oscillator,0));
          auto ms=model_patch.add(audioModule(Kind::Oscillator,7));
          auto mf=model_patch.add(audioModule(Kind::Filter,3));
          auto mout=model_patch.add(audioModule(Kind::Master));
          auto fxc=model_patch.add(audioModule(Kind::FxLane));
          Cable formant{{ms,"out"},{mf,"formant_x"},0.f};
          bool model_ok=audioConnect(model_patch,mc,mf)&&audioConnect(model_patch,mf,mout)&&
              audioConnect(model_patch,fxc,mout)&&model_patch.connect(formant)&&synth.setModularAudioGraph(model_patch.state());
          double formant_zero=motion();
          model_ok=model_ok&&model_patch.setDepth(formant.from,formant.to,1.f)&&synth.setModularAudioGraph(model_patch.state());
          double formant_active=motion();
          model_ok=model_ok&&model_patch.setDepth(formant.from,formant.to,0.f)&&synth.setModularAudioGraph(model_patch.state());
          Cable mixmod{{ms,"out"},{mf,"mix"},1.f};
          model_ok=model_ok&&model_patch.connect(mixmod)&&synth.setModularAudioGraph(model_patch.state());
          double mix_active=motion();
          model_ok=model_ok&&formant_zero>0&&formant_active>0&&mix_active>0&&
              std::abs(formant_active-formant_zero)>formant_zero*.001&&std::abs(mix_active-formant_zero)>formant_zero*.001;
          std::cout<<"Formant X and wet/dry modulation: "<<formant_zero<<", "<<formant_active<<", "<<mix_active<<newLine;
          // Independent per-voice amplitude selection on the direct and FX inputs.
          controls["env_2_rack_present"]->set(1.f);
          controls["env_2_attack"]->set(0.f);
          controls["env_2_decay"]->set(0.f);
          controls["env_2_sustain"]->set(0.f);
          controls["env_2_release"]->set(0.f);
          controls["out_envelope"]->set(1.f);
          controls["fx_envelope"]->set(0.f);
          controls["filter_4_on"]->set(0.f);
          engine->allSoundsOff(); engine->noteOn(60,.7f,0,0);
          float direct_silent=livePeak();
          controls["out_envelope"]->set(0.f); float direct_live=livePeak();
          controls["out_envelope"]->set(1.f);
          model_ok=model_ok&&model_patch.disconnect(edge(mf,mout))&&audioConnect(model_patch,mf,fxc)&&synth.setModularAudioGraph(model_patch.state());
          float fx_live=livePeak();
          controls["fx_envelope"]->set(1.f); float fx_silent=livePeak();
          auto envelope_state=synth.saveToJson();
          model_ok=model_ok&&synth.loadFromJson(envelope_state)&&controls["out_envelope"]->value()==1.f&&
              controls["fx_envelope"]->value()==1.f&&controls["env_2_rack_present"]->value()==1.f&&
              direct_silent>=0.f&&direct_silent<.001f&&direct_live>.01f&&fx_live>.01f&&fx_silent>=0.f&&fx_silent<.001f;
          synth.loadInitPreset();
          model_ok=model_ok&&controls["out_envelope"]->value()==0.f&&controls["fx_envelope"]->value()==0.f&&
              controls["env_1_rack_present"]->value()==1.f&&controls["env_2_rack_present"]->value()==0.f;
          std::cout<<"Terminal envelopes OUT silent/live, FX live/silent: "<<direct_silent<<", "<<direct_live<<", "<<fx_live<<", "<<fx_silent<<newLine;
          std::cout<<"Model inputs and terminal envelope state: "<<(model_ok?"passed":"failed")<<newLine;
          ok=ok&&model_ok;''')
