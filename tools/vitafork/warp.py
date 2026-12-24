# VitaMod contributors. GPL-3.0-or-later.

def apply(replace, modular):
    # New destinations are rotary rings, not their full labels/hit rectangles.
    p="src/interface/editor_sections/oscillator_section.h"
    replace(p,'    Rectangle<int> audioPhaseBounds() const;','''    Rectangle<int> audioPhaseBounds() const;
    Rectangle<int> audioWarpBounds(bool spectral) const;''')
    p="src/interface/editor_sections/oscillator_section.cpp"
    replace(p,'Rectangle<int> OscillatorSection::audioPhaseBounds() const { return phase_->getBounds(); }','''Rectangle<int> OscillatorSection::audioPhaseBounds() const { return phase_->getBounds(); }
Rectangle<int> OscillatorSection::audioWarpBounds(bool spectral) const {
  auto* slider=spectral?spectral_morph_amount_.get():distortion_amount_.get();
  auto ring=vita_mod::knobRing(float(slider->getX()),float(slider->getY()),float(slider->getWidth()),float(slider->getHeight()),
      slider->findValue(Skin::kKnobOffset),slider->findValue(Skin::kKnobArcSize),
      slider->getKnobSizeScale(),slider->findValue(Skin::kKnobArcThickness));
  return Rectangle<float>(ring.center.x-ring.radius,ring.center.y-ring.radius,ring.radius*2.f,ring.radius*2.f).getSmallestIntegerContainer();
}''')
    p="src/interface/editor_sections/synthesis_interface.cpp"
    replace(p,'for(const auto* key:{"level","pitch","phase"})','for(const auto* key:{"level","pitch","phase","wave_warp","spectral_warp"})')
    replace(p,'''    if(radius>0.f) add(id,true,getLocalPoint(editor,level.getCentre()),clip,purple,String(),radius,"level");''','''    if(radius>0.f) add(id,true,getLocalPoint(editor,level.getCentre()),clip,purple,String(),radius,"level");
    for(bool spectral:{true,false}) {
      auto warp=editor->audioWarpBounds(spectral);
      float r=.5f*std::min(warp.getWidth(),warp.getHeight());
      if(r>0.f) add(id,true,getLocalPoint(editor,warp.getCentre()),clip,purple,String(),r,
                   spectral?"spectral_warp":"wave_warp");
    }''')

    # Read the same native mode controls as the oscillator. Dormant warp
    # cables must neither schedule a source nor read its stale scratch buffer.
    p="src/synthesis/modules/oscillator_module.h"
    replace(p,'      SynthOscillator::DistortionType getDistortionType() {','''      bool spectralWarpEnabled() const {
        return spectral_mode_ && int(spectral_mode_->value())!=SynthOscillator::kNoSpectralMorph;
      }
      SynthOscillator::DistortionType getDistortionType() {''')
    replace(p,'      Value* distortion_type_;','      Value* distortion_type_;\n      Value* spectral_mode_=nullptr;')
    p="src/synthesis/modules/oscillator_module.cpp"
    replace(p,'Value* spectral_morph_type = createBaseControl','Value* spectral_morph_type = spectral_mode_ = createBaseControl')
    p="src/synthesis/modules/producers_module.h"
    replace(p,'bool patchOscillatorActive(int slot) const;', '''bool patchOscillatorActive(int slot) const;
      bool patchWarpEnabled(int slot,bool spectral) const;''')
    p="src/synthesis/modules/producers_module.cpp"
    replace(p,'  bool ProducersModule::patchOscillatorActive(int slot) const {','''  bool ProducersModule::patchWarpEnabled(int slot,bool spectral) const {
    auto* osc=oscillators_[slot];
    return spectral?osc->spectralWarpEnabled():osc->getDistortionType()!=SynthOscillator::kNone;
  }
  bool ProducersModule::patchOscillatorActive(int slot) const {''')

    # Thread the two independently summed oscillator warp banks down to the core.
    for p in ["src/synthesis/producers/synth_oscillator.h","src/synthesis/modules/dynamic_oscillator_processor.h","src/synthesis/modules/oscillator_module.h"]:
        replace(p,'float self_pitch=0.f,float self_level=0.f) {','''float self_pitch=0.f,float self_level=0.f,
                              const poly_float* wave=nullptr,float wave_depth=0.f,
                              const poly_float* spectral=nullptr,float spectral_depth=0.f,
                              float self_wave=0.f,float self_spectral=0.f) {''')
        if p.endswith("synth_oscillator.h"):
            replace(p,'bool was_active=selfFeedbackActive();','bool was_active=selfFeedbackActive() || self_spectral_depth_!=0.f;')
            replace(p,'if(!was_active || !selfFeedbackActive()) clearSelfFeedback();','''self_wave_depth_=self_wave;
        self_spectral_depth_=self_spectral;
        if(!was_active || (!selfFeedbackActive() && self_spectral==0.f)) clearSelfFeedback();''')
            replace(p,'return self_phase_cycles_!=0.f ||','return self_wave_depth_!=0.f || self_phase_cycles_!=0.f ||')
            replace(p,'        feedback_level_=feedback_level; feedback_level_depth_=feedback_level_depth;','''        feedback_level_=feedback_level; feedback_level_depth_=feedback_level_depth;
        patch_wave_=wave; patch_wave_depth_=wave_depth;
        patch_spectral_=spectral; patch_spectral_depth_=spectral_depth;''')
            replace(p,'      const poly_float* feedback_level_=nullptr;','''      const poly_float* feedback_level_=nullptr;
      const poly_float* patch_wave_=nullptr;
      const poly_float* patch_spectral_=nullptr;
      float patch_wave_depth_=0.f,patch_spectral_depth_=0.f;
      float self_wave_depth_=0.f,self_spectral_depth_=0.f;''')
            replace(p,'      void setDistortionValues(DistortionType distortion_type);','      void setDistortionValues(DistortionType distortion_type,int patch_sample=-1);')
        else:
            replace(p,'feedback_level_depth,self_pitch,self_level);','feedback_level_depth,self_pitch,self_level,wave,wave_depth,spectral,spectral_depth,self_wave,self_spectral);')
    p="src/synthesis/modules/producers_module.h"
    replace(p,'float self_pitch=0.f,float self_level=0.f);','''float self_pitch=0.f,float self_level=0.f,
                                  const poly_float* wave=nullptr,float wave_depth=0.f,
                                  const poly_float* spectral=nullptr,float spectral_depth=0.f,
                              float self_wave=0.f,float self_spectral=0.f);''')
    p="src/synthesis/modules/producers_module.cpp"
    replace(p,'float self_pitch,float self_level) {','''float self_pitch,float self_level,
                                               const poly_float* wave,float wave_depth,
                                               const poly_float* spectral,float spectral_depth,float self_wave,float self_spectral) {''')
    replace(p,'self_cycles,level,depth,self_pitch,self_level);','self_cycles,level,depth,self_pitch,self_level,wave,wave_depth,spectral,spectral_depth,self_wave,self_spectral);')
    p="src/synthesis/producers/synth_oscillator.cpp"
    # Spectral-only feedback retains the normal block renderer. Capture the
    # last post-level sample, including the producer's external gain. In the
    # sample renderer this same physical-lane history is already up to date.
    replace(p,'      processBlend(num_samples, reset_mask);','''      processBlend(num_samples, reset_mask);
      if(self_spectral_depth_!=0.f && num_samples>0) {
        int last=num_samples-1;
        poly_float jack=output(kLevelled)->buffer[last];
        if(feedback_level_)
          jack*=poly_float(1.f)+utils::clamp(feedback_level_[last],-1.f,1.f)*feedback_level_depth_;
        if(!utils::isFinite(jack))
          for(int lane=0;lane<poly_float::kSize;++lane) if(!std::isfinite(jack[lane])) jack.set(lane,0.f);
        self_phase_history_=utils::clamp(jack,-1.f,1.f)&active_voice_mask;
      }''')
    # Spectral warp requires FFT/table updates, not per-sample FFTs. Sample the
    # patch source at the same existing block-rate control update and preserve fade.
    replace(p,'    poly_float spectral_morph_amount = input(kSpectralMorphAmount)->at(0);','''    poly_float spectral_morph_amount = input(kSpectralMorphAmount)->at(0);
    if(self_spectral_depth_!=0.f) {
      // This runs before processOscillators handles note resets.
      poly_float previous=self_phase_history_ & ~getResetMask(kReset) &
          poly_float::equal(input(kActiveVoices)->at(0),1.f);
      poly_float external=patch_spectral_?patch_spectral_[0]*patch_spectral_depth_:poly_float(0.f);
      spectral_morph_amount=utils::clamp(spectral_morph_amount+
          utils::clamp(external+previous*self_spectral_depth_,-1.f,1.f),0.f,1.f);
    } else if(patch_spectral_ && patch_spectral_depth_!=0.f)
      spectral_morph_amount=utils::clamp(spectral_morph_amount+
        utils::clamp(patch_spectral_[0],-1.f,1.f)*patch_spectral_depth_,0.f,1.f);''')
    replace(p,'void SynthOscillator::setDistortionValues(DistortionType distortion_type) {','void SynthOscillator::setDistortionValues(DistortionType distortion_type,int patch_sample) {')
    replace(p,'    poly_float distortion_amount = input(kDistortionAmount)->at(0);','''    poly_float distortion_amount = input(kDistortionAmount)->at(0);
    if(patch_sample>=0 && self_wave_depth_!=0.f) {
      poly_float external=patch_wave_?patch_wave_[patch_sample]*patch_wave_depth_:poly_float(0.f);
      distortion_amount=utils::clamp(distortion_amount+
          utils::clamp(external+self_phase_history_*self_wave_depth_,-1.f,1.f),0.f,1.f);
    } else if(patch_sample>=0 && patch_wave_ && patch_wave_depth_!=0.f)
      distortion_amount=utils::clamp(distortion_amount+
        utils::clamp(patch_wave_[patch_sample],-1.f,1.f)*patch_wave_depth_,0.f,1.f);''')
    replace(p,'    setDistortionValues(distortion_type, distortion_values_, kNumPolyPhase, is_spread);','''    setDistortionValues(distortion_type, distortion_values_, kNumPolyPhase, is_spread);
    // The native chunk interpolates between block endpoints. A patched
    // per-sample value is already the target at this exact sample.
    if(patch_sample>=0)
      for(int v=0;v<kNumPolyPhase;++v) last_distortion_values_[v]=distortion_values_[v];''')
    replace(p,'    const bool feedback=selfFeedbackActive();','''    const bool wave_modulated=(self_wave_depth_!=0.f || (patch_wave_ && patch_wave_depth_!=0.f)) && distortion_type!=kNone;
    const bool feedback=selfFeedbackActive() || wave_modulated;''')
    replace(p,'        int n=voice_block_.start_sample;\n        // Combine delayed','''        int n=voice_block_.start_sample;
        if(wave_modulated) setDistortionValues(distortion_type,n);
        // Combine delayed''')
    # Conservative wavetable selection in sync/formant when warp modulation is
    # active; retain the original frequency compensation for other modes.
    for idx in ['v','0']:
        replace(p,f'poly_float frequency_mult = distortion_values_[{idx}] * distortion_mult;',f'''poly_float frequency_mult = distortion_values_[{idx}] * distortion_mult;
      if((self_wave_depth_!=0.f || (patch_wave_ && patch_wave_depth_!=0.f)) && (distortion_type==kSync || distortion_type==kFormant)) {{
        poly_float spread=input(kUnisonDistortionSpread)->at(0);
        poly_float upper=utils::clamp(input(kDistortionAmount)->at(0)+std::abs(patch_wave_depth_)+std::abs(self_wave_depth_)+
            spread*({idx}*2.f/(utils::imax(2,num_phase_updates)-1.f)),0.f,1.f);
        setDistortionValues(distortion_type,&upper,1,true);
        frequency_mult=upper*distortion_mult;
      }}''')
    # DSP regression: external audio-rate wave amount, control spectral amount,
    # no-warp behaviour at zero depth, graph persistence and combined self phase.
    p="src/standalone/main.cpp"
    replace(p,'          ok=ok&&more_feedback;','''
          ok=ok&&more_feedback;
          synth.loadInitPreset();
          controls["sample_on"]->set(0.f);
          for(int i=1;i<=vital::kNumOscillators;++i) {
            std::string prefix="osc_"+std::to_string(i);
            controls[prefix+"_on"]->set(i<=2?1.f:0.f);
            controls[prefix+"_rack_present"]->set(i<=2?1.f:0.f);
            controls[prefix+"_random_phase"]->set(0.f);
          }
          controls["osc_1_level"]->set(1.f); controls["osc_2_level"]->set(1.f);
          controls["osc_2_transpose"]->set(24.f);
          controls["osc_1_distortion_type"]->set((float)vital::SynthOscillator::kBend);
          controls["osc_1_distortion_amount"]->set(.5f);
          controls["osc_1_spectral_morph_type"]->set((float)vital::SynthOscillator::kLowPass);
          controls["osc_1_spectral_morph_amount"]->set(.2f);
          controls["oversampling"]->set(0.f);
          PatchGraph warp_graph;
          auto warp_carrier=warp_graph.add(audioModule(Kind::Oscillator,0));
          auto warp_modulator=warp_graph.add(audioModule(Kind::Oscillator,1));
          auto warp_macro=warp_graph.add(controlSourceModule(0));
          auto warp_master=warp_graph.add(audioModule(Kind::Master));
          Cable wave_patch{{warp_modulator,"out"},{warp_carrier,"wave_warp"},0.f};
          Cable spectral_patch{{warp_macro,"out"},{warp_carrier,"spectral_warp"},0.f};
          bool warp_ok=audioConnect(warp_graph,warp_carrier,warp_master)&&synth.setModularAudioGraph(warp_graph.state());
          double warp_dry=motion();
          warp_ok=warp_ok&&warp_graph.connect(wave_patch)&&warp_graph.connect(spectral_patch)&&
              synth.setModularAudioGraph(warp_graph.state());
          double warp_zero=motion();
          warp_ok=warp_ok&&warp_graph.setDepth(wave_patch.from,wave_patch.to,.85f)&&synth.setModularAudioGraph(warp_graph.state());
          double wave_motion=motion();
          warp_ok=warp_ok&&warp_graph.setDepth(wave_patch.from,wave_patch.to,0.f)&&
              warp_graph.setDepth(spectral_patch.from,spectral_patch.to,.8f)&&synth.setModularAudioGraph(warp_graph.state());
          controls["macro_control_1"]->set(.8f);
          double spectral_motion=motion();
          warp_ok=warp_ok&&warp_dry>0&&warp_zero>0&&wave_motion>0&&spectral_motion>0&&
              std::abs(warp_zero-warp_dry)<warp_dry*.05&&std::abs(wave_motion-warp_dry)>warp_dry*.03&&
              std::abs(spectral_motion-warp_dry)>warp_dry*.03;
          warp_ok=warp_ok&&warp_graph.setDepth(wave_patch.from,wave_patch.to,-.8f)&&
              warp_graph.connect({{warp_carrier,"out"},{warp_carrier,"phase"},.4f})&&synth.setModularAudioGraph(warp_graph.state());
          auto warp_state=synth.saveToJson();
          warp_ok=warp_ok&&synth.loadFromJson(warp_state)&&synth.getModularAudioGraph(saved_graph)&&
              encodePatchGraph<json>(saved_graph)==warp_state["vitamod_audio_graph"];
          controls["osc_1_unison_voices"]->set(3.f);
          controls["oversampling"]->set(1.f);
          engine->allSoundsOff(); engine->noteOn(60,.7f,0,0); engine->noteOn(67,.6f,0,0);
          float warped_peak=livePeak();
          bool warped_finite=true;
          // Change algorithms on sustained voices without resubmitting the graph.
          // Both amounts stay normalized, even when their neutral points change.
          const float wave_base=controls["osc_1_distortion_amount"]->value();
          const float spectral_base=controls["osc_1_spectral_morph_amount"]->value();
          for(int block=0;block<24;++block) {
            if(block==6 || block==16) {
              bool alternate=block==6;
              controls["osc_1_distortion_type"]->set(float(alternate?vital::SynthOscillator::kQuantize:vital::SynthOscillator::kBend));
              controls["osc_1_spectral_morph_type"]->set(float(alternate?vital::SynthOscillator::kVocode:vital::SynthOscillator::kLowPass));
            }
            engine->process(64);
            if(block==12 || block==23)
              warp_ok=warp_ok && controls["osc_1_distortion_amount"]->value()==wave_base &&
                  controls["osc_1_spectral_morph_amount"]->value()==spectral_base &&
                  synth.getModularAudioGraph(saved_graph) &&
                  encodePatchGraph<json>(saved_graph)==warp_state["vitamod_audio_graph"];
            for(int n=0;n<64;++n) for(int lane=0;lane<2;++lane)
              warped_finite=warped_finite&&std::isfinite(engine->output(0)->buffer[n][lane]);
          }
          warp_ok=warp_ok&&warped_peak>.001f&&warped_finite;
          engine->allSoundsOff();
          std::cout<<"Warp modulation dry/zero/wave/spectral: "<<warp_dry<<", "<<warp_zero<<", "<<wave_motion<<", "<<spectral_motion<<newLine;
          std::cout<<"Modulatable oscillator warp amounts and persistence: "<<(warp_ok?"passed":"failed")<<newLine;
          ok=ok&&warp_ok;''')

    test = (modular / "self_warp_test.inc").read_text(encoding="utf-8")
    anchor = "          double warp_dry=motion();"
    replace(p, anchor, '''          auto warp_start=juce::Time::getMillisecondCounterHiRes();
          double warp_dry=motion();
          std::cout<<"Warp reference elapsed ms "<<(juce::Time::getMillisecondCounterHiRes()-warp_start)<<newLine;
''' + test)

    # Keep the feedback timing visible both on hover and while dragging.
    p="src/interface/editor_sections/synthesis_interface.cpp"
    anchor="void SynthesisInterface::hidePatchDepth() {"
    replace(p,anchor,'''static String patchFeedbackLabel(const vita_mod::Cable& cable) {
  if(cable.from.module!=cable.to.module) return {};
  return cable.to.port=="spectral_warp"?" (previous block)":" (1-sample feedback)";
}

''' + anchor)
    replace(p,'String feedback_label=target.cable.from.module==target.cable.to.module?" (1-sample feedback)":"";',
            'String feedback_label=patchFeedbackLabel(target.cable);')
    replace(p,'setTooltip(String(depth_cable_.to.port)+": "',
            'setTooltip(String(depth_cable_.to.port)+patchFeedbackLabel(depth_cable_)+": "')
