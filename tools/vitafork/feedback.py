# VitaMod contributors. GPL-3.0-or-later.

def phase(replace):
    # First explicit feedback edge: OSC out -> its own PHASE. Core state is local
    # to each cloned oscillator and history advances once per internal sample.
    p="src/synthesis/producers/synth_oscillator.h"
    replace(p,'''      void setPatchModulation(const poly_float* pitch,float semitones,const poly_float* phase,float cycles) {
        patch_pitch_=pitch; patch_pitch_amount_=semitones;
        patch_phase_=phase; patch_phase_amount_=cycles;
      }''','''      void setPatchModulation(const poly_float* pitch,float semitones,const poly_float* phase,float cycles,
                              float self_cycles=0.f,const poly_float* feedback_level=nullptr,float feedback_level_depth=0.f) {
        patch_pitch_=pitch; patch_pitch_amount_=semitones;
        patch_phase_=phase; patch_phase_amount_=cycles;
        if(self_phase_cycles_==0.f || self_cycles==0.f) clearSelfFeedback();
        self_phase_cycles_=self_cycles;
        feedback_level_=feedback_level; feedback_level_depth_=feedback_level_depth;
      }
      void clearSelfFeedback() { self_phase_history_=0.f; }''')
    replace(p,'        phase_inc_buffer_->ensureBufferSize(oversample * kMaxBufferSize);','        phase_inc_buffer_->ensureBufferSize(oversample * kMaxBufferSize);\n        clearSelfFeedback();')
    replace(p,'      float patch_pitch_amount_=0.f, patch_phase_amount_=0.f;','''      float patch_pitch_amount_=0.f, patch_phase_amount_=0.f;
      float self_phase_cycles_=0.f,feedback_level_depth_=0.f;
      const poly_float* feedback_level_=nullptr;
      poly_float self_phase_history_=0.f; // physical stereo voice lanes, never shared scratch''')
    p="src/synthesis/producers/synth_oscillator.cpp"
    replace(p,'#include <climits>','#include <climits>\n#include <cmath>')
    replace(p,'  void SynthOscillator::reset(poly_mask reset_mask) {','''  void SynthOscillator::reset(poly_mask reset_mask) {
    self_phase_history_=self_phase_history_ & ~reset_mask;''')
    replace(p,'      if(patch_phase_ && patch_phase_amount_!=0.f) {','      if(self_phase_cycles_==0.f && patch_phase_ && patch_phase_amount_!=0.f) {')
    replace(p,'''    voice_block_.current_buffer_sample &= active_voice_mask;
    while (voice_block_.start_sample < num_samples) {''','''    voice_block_.current_buffer_sample &= active_voice_mask;
    const bool feedback=self_phase_cycles_!=0.f;
    // Retain the original block-rate smoothing targets and exact post-level
    // signal, but advance their ramps in sample order for the feedback path.
    poly_float stereo_current=0.f,center_current=0.f,pan_current=0.f;
    poly_float stereo_delta=0.f,center_delta=0.f,pan_delta=0.f;
    bool blend_needed=false;
    if(feedback) {
      self_phase_history_=self_phase_history_ & active_voice_mask;
      poly_float spread=utils::clamp(input(kStereoSpread)->at(0),0.f,1.f);
      stereo_current=blend_stereo_multiply_;
      center_current=blend_center_multiply_;
      blend_stereo_multiply_=futils::equalPowerFade(spread*.5f+.5f);
      blend_center_multiply_=futils::equalPowerFadeInverse(spread*.5f+.5f);
      stereo_current=utils::maskLoad(stereo_current,blend_stereo_multiply_,reset_mask);
      center_current=utils::maskLoad(center_current,blend_center_multiply_,reset_mask);
      stereo_delta=(blend_stereo_multiply_-stereo_current)*(1.f/num_samples);
      center_delta=(blend_center_multiply_-center_current)*(1.f/num_samples);
      blend_needed=!(stereo_delta.sum()+center_delta.sum()==0.f && utils::equal(spread,1.f));
      pan_current=pan_amplitude_;
      pan_amplitude_=futils::panAmplitude(utils::clamp(input(kPan)->at(0),-1.f,1.f));
      pan_current=utils::maskLoad(pan_current,pan_amplitude_,reset_mask);
      pan_delta=(pan_amplitude_-pan_current)*(1.f/num_samples);
    }
    while (voice_block_.start_sample < num_samples) {''')
    replace(p,'''      voice_block_.end_sample = voice_block_.start_sample + samples;
      processChunk<phaseDistort, window>(current_center_amplitude, current_detuned_amplitude);

      voice_block_.current_buffer_sample += samples;''','''      if(feedback) samples=1;
      voice_block_.end_sample = voice_block_.start_sample + samples;
      if(feedback) {
        int n=voice_block_.start_sample;
        // Combine delayed, bounded jack output with the normal signed phase
        // bank, then clamp the total phase deviation to half a cycle.
        poly_float external=patch_phase_?patch_phase_[n]*patch_phase_amount_:poly_float(0.f);
        poly_float deviation=utils::clamp(external+self_phase_history_*self_phase_cycles_,-.5f,.5f);
        poly_float phase_control=input(kPhase)->source->buffer[n]+deviation;
        phase_control=utils::maskLoad(phase_control,phase_control+1.f,poly_float::lessThan(phase_control,0.f));
        poly_int phase=utils::toInt((utils::mod(phase_control)-.5f)*kPhaseMult);
        phase_buffer_->buffer[n]=utils::maskLoad(utils::swapVoices(phase),phase,active_voice_mask);
        // processChunk compacts its temporary distortion and fade fields in
        // single-voice batches. Restore physical-lane values before advancing
        // the next sample, while keeping the updated per-unison phases.
        auto physical_fade=voice_block_.current_buffer_sample;
        auto physical_dist=voice_block_.distortion_phase;
        auto physical_last_dist=voice_block_.last_distortion_phase;
        output(kRaw)->buffer[n]=0.f;
        processChunk<phaseDistort,window>(current_center_amplitude,current_detuned_amplitude);
        voice_block_.current_buffer_sample=physical_fade;
        voice_block_.distortion_phase=physical_dist;
        voice_block_.last_distortion_phase=physical_last_dist;
        auto before_trigger=poly_int::lessThan(n,trigger_offset)&reset_mask;
        poly_float raw=output(kRaw)->buffer[n]&~before_trigger;
        if(blend_needed) {
          stereo_current+=stereo_delta; center_current+=center_delta;
          raw=raw*stereo_current+utils::swapStereo(raw)*center_current;
        }
        pan_current+=pan_delta;
        poly_float amp=utils::max(input(kAmplitude)->source->buffer[n],poly_float(0.f));
        poly_float levelled=pan_current*raw*amp*amp;
        output(kRaw)->buffer[n]=raw;
        output(kLevelled)->buffer[n]=levelled;
        // The router applies the same ordinary level cable after this call.
        // Include it in the jack history, not in the output twice.
        if(feedback_level_)
          levelled*=poly_float(1.f)+utils::clamp(feedback_level_[n],-1.f,1.f)*feedback_level_depth_;
        if(!utils::isFinite(levelled))
          for(int lane=0;lane<poly_float::kSize;++lane) if(!std::isfinite(levelled[lane])) levelled.set(lane,0.f);
        self_phase_history_=utils::clamp(levelled,-1.f,1.f)&active_voice_mask&~before_trigger;
      } else processChunk<phaseDistort, window>(current_center_amplitude, current_detuned_amplitude);

      voice_block_.current_buffer_sample += samples;''')
    replace(p,'''    if (reset_mask.anyMask())
      clearOutputBufferForReset(reset_mask, kReset, kRaw);

    processBlend(num_samples, reset_mask);''','''    if(!feedback) {
      if (reset_mask.anyMask())
        clearOutputBufferForReset(reset_mask, kReset, kRaw);
      processBlend(num_samples, reset_mask);
    }''')
    p="src/synthesis/modules/dynamic_oscillator_processor.h"
    replace(p,'''      void setPatchModulation(const poly_float* pitch,float semitones,const poly_float* phase,float cycles) {
        core()->setPatchModulation(pitch,semitones,phase,cycles);
      }''','''      void setPatchModulation(const poly_float* pitch,float semitones,const poly_float* phase,float cycles,
                              float self_cycles=0.f,const poly_float* feedback_level=nullptr,float feedback_level_depth=0.f) {
        core()->setPatchModulation(pitch,semitones,phase,cycles,self_cycles,feedback_level,feedback_level_depth);
      }
      void clearSelfFeedback() { core()->clearSelfFeedback(); }''')
    p="src/synthesis/modules/oscillator_module.h"
    replace(p,'''      void setPatchModulation(const poly_float* pitch,float semitones,const poly_float* phase,float cycles) {
        static_cast<DynamicOscillatorProcessor*>(getLocalProcessor(oscillator_))->setPatchModulation(pitch,semitones,phase,cycles);
      }''','''      void setPatchModulation(const poly_float* pitch,float semitones,const poly_float* phase,float cycles,
                             float self_cycles=0.f,const poly_float* feedback_level=nullptr,float feedback_level_depth=0.f) {
        static_cast<DynamicOscillatorProcessor*>(getLocalProcessor(oscillator_))->setPatchModulation(
          pitch,semitones,phase,cycles,self_cycles,feedback_level,feedback_level_depth);
      }''')
    p="src/synthesis/modules/oscillator_module.cpp"
    replace(p,'  void OscillatorModule::silence() {','''  void OscillatorModule::silence() {
    static_cast<DynamicOscillatorProcessor*>(getLocalProcessor(oscillator_))->clearSelfFeedback();''')
    p="src/synthesis/modules/producers_module.h"
    replace(p,'const poly_float* phase,float cycles,const poly_float* level,float depth);',
              'const poly_float* phase,float cycles,const poly_float* level,float depth,float self_cycles=0.f);')
    p="src/synthesis/modules/producers_module.cpp"
    replace(p,'const poly_float* phase,float cycles,const poly_float* level,float depth) {',
              'const poly_float* phase,float cycles,const poly_float* level,float depth,float self_cycles) {')
    replace(p,'    module->setPatchModulation(pitch,semitones,phase,cycles);',
              '    module->setPatchModulation(pitch,semitones,phase,cycles,self_cycles,level,depth);')


def phase_test(replace):
    # Native DSP regression: self phase at both signed depths, silent/zero and
    # disconnected equivalence, persisted edge, mixed external source, held notes,
    # stereo, unison and oversampling.
    p="src/standalone/main.cpp"
    replace(p,'          ok=ok&&unified_ok;','''
          ok=ok&&unified_ok;
          synth.loadInitPreset();
          controls["sample_on"]->set(0.f);
          for(int i=1;i<=vital::kNumOscillators;++i) {
            std::string prefix="osc_"+std::to_string(i);
            controls[prefix+"_on"]->set(i==1?1.f:0.f);
            controls[prefix+"_rack_present"]->set(i==1?1.f:0.f);
            controls[prefix+"_random_phase"]->set(0.f);
          }
          controls["osc_1_level"]->set(1.f);
          controls["osc_1_unison_voices"]->set(1.f);
          controls["oversampling"]->set(0.f);
          PatchGraph self_graph;
          auto self_osc=self_graph.add(audioModule(Kind::Oscillator,0));
          auto self_out=self_graph.add(audioModule(Kind::Master));
          Cable self_cable{{self_osc,"out"},{self_osc,"phase"},0.f};
          bool self_ok=audioConnect(self_graph,self_osc,self_out)&&synth.setModularAudioGraph(self_graph.state());
          double self_baseline=motion();
          self_ok=self_ok&&self_graph.connect(self_cable)&&synth.setModularAudioGraph(self_graph.state());
          double self_zero=motion();
          self_ok=self_ok&&self_graph.setDepth(self_cable.from,self_cable.to,.8f)&&synth.setModularAudioGraph(self_graph.state());
          double self_positive=motion();
          self_ok=self_ok&&self_graph.setDepth(self_cable.from,self_cable.to,-.8f)&&synth.setModularAudioGraph(self_graph.state());
          double self_negative=motion();
          self_ok=self_ok&&self_baseline>0&&self_zero>0&&self_positive>0&&self_negative>0&&
              std::abs(self_zero-self_baseline)<self_baseline*.05&&
              std::max(std::abs(self_positive-self_baseline),std::abs(self_negative-self_baseline))>self_baseline*.05;
          auto feedback_state=synth.saveToJson();
          self_ok=self_ok&&synth.loadFromJson(feedback_state)&&synth.getModularAudioGraph(saved_graph)&&
              encodePatchGraph<json>(saved_graph)==feedback_state["vitamod_audio_graph"];
          auto self_macro=self_graph.add(controlSourceModule(0));
          self_ok=self_ok&&self_graph.connect({{self_macro,"out"},{self_osc,"phase"},.3f})&&
              synth.setModularAudioGraph(self_graph.state());
          controls["macro_control_1"]->set(.7f);
          controls["osc_1_unison_voices"]->set(3.f);
          controls["oversampling"]->set(1.f);
          engine->allSoundsOff(); engine->noteOn(60,.7f,0,0);
          float feedback_mono=livePeak();
          engine->noteOn(67,.6f,0,0);
          float feedback_poly=livePeak();
          // Change depth while both notes are held and test both output channels.
          self_ok=self_ok&&self_graph.setDepth(self_cable.from,self_cable.to,1.f)&&synth.setModularAudioGraph(self_graph.state());
          bool stereo_finite=true;
          for(int block=0;block<24;++block) {
            engine->process(64);
            const auto* audio=engine->output(0)->buffer;
            for(int n=0;n<64;++n) for(int lane=0;lane<2;++lane)
              stereo_finite=stereo_finite&&std::isfinite(audio[n][lane]);
          }
          self_ok=self_ok&&stereo_finite&&feedback_mono>.001f&&feedback_poly>.001f&&
              self_graph.disconnect({{self_osc,"out"},{self_osc,"phase"},1.f})&&synth.setModularAudioGraph(self_graph.state())&&livePeak()>.001f;
          engine->allSoundsOff();
          std::cout<<"Self phase baseline/zero/positive/negative: "<<self_baseline<<", "<<self_zero<<", "<<self_positive<<", "<<self_negative<<newLine;
          std::cout<<"Self phase unison mono/poly: "<<feedback_mono<<", "<<feedback_poly<<newLine;
          std::cout<<"One-sample self phase feedback and state: "<<(self_ok?"passed":"failed")<<newLine;
          ok=ok&&self_ok;''')


def pitch_and_level(replace):
    # Expand the existing feedback core to the other two oscillator parameters.
    p="src/synthesis/producers/synth_oscillator.h"
    replace(p,'float self_cycles=0.f,const poly_float* feedback_level=nullptr,float feedback_level_depth=0.f) {',
              'float self_cycles=0.f,const poly_float* feedback_level=nullptr,float feedback_level_depth=0.f,\n                              float self_pitch=0.f,float self_level=0.f) {')
    replace(p,'''        if(self_phase_cycles_==0.f || self_cycles==0.f) clearSelfFeedback();
        self_phase_cycles_=self_cycles;''','''        bool was_active=selfFeedbackActive();
        self_phase_cycles_=self_cycles; self_pitch_semitones_=self_pitch; self_level_depth_=self_level;
        if(!was_active || !selfFeedbackActive()) clearSelfFeedback();''')
    replace(p,'      void clearSelfFeedback() { self_phase_history_=0.f; }','''      bool selfFeedbackActive() const {
        return self_phase_cycles_!=0.f || self_pitch_semitones_!=0.f || self_level_depth_!=0.f;
      }
      void clearSelfFeedback() { self_phase_history_=0.f; }''')
    replace(p,'      float self_phase_cycles_=0.f,feedback_level_depth_=0.f;',
              '      float self_phase_cycles_=0.f,self_pitch_semitones_=0.f,self_level_depth_=0.f,feedback_level_depth_=0.f;')
    p="src/synthesis/producers/synth_oscillator.cpp"
    replace(p,'if(self_phase_cycles_==0.f && patch_phase_ && patch_phase_amount_!=0.f)', 'if(!selfFeedbackActive() && patch_phase_ && patch_phase_amount_!=0.f)')
    replace(p,'if(patch_pitch_ && patch_pitch_amount_!=0.f)\n        midi', 'if(self_pitch_semitones_==0.f && patch_pitch_ && patch_pitch_amount_!=0.f)\n        midi')
    replace(p,'''    if(patch_pitch_ && patch_pitch_amount_!=0.f)
      for(int i=0;i<num_samples-1;++i) buffer_phase_inc=utils::max(buffer_phase_inc,phase_inc_buffer_->buffer[i]);
    buffer_phase_inc *= (1.0f / kPhaseMult);''','''    if((patch_pitch_ && patch_pitch_amount_!=0.f) || self_pitch_semitones_!=0.f)
      for(int i=0;i<num_samples-1;++i) buffer_phase_inc=utils::max(buffer_phase_inc,phase_inc_buffer_->buffer[i]);
    // With pitch feedback the summed modulation can reach +12 semitones.
    // Choose a conservative wavetable band for that maximum, never a stale pitch.
    if(self_pitch_semitones_!=0.f) buffer_phase_inc*=2.f;
    buffer_phase_inc *= (1.0f / kPhaseMult);''')
    replace(p,'const bool feedback=self_phase_cycles_!=0.f;', 'const bool feedback=selfFeedbackActive();')
    replace(p,'''        poly_float external=patch_phase_?patch_phase_[n]*patch_phase_amount_:poly_float(0.f);
        poly_float deviation=utils::clamp(external+self_phase_history_*self_phase_cycles_,-.5f,.5f);''','''        poly_float external=patch_phase_?(self_phase_cycles_!=0.f?patch_phase_[n]:
            utils::clamp(patch_phase_[n],-1.f,1.f))*patch_phase_amount_:poly_float(0.f);
        poly_float deviation=utils::clamp(external+self_phase_history_*self_phase_cycles_,-.5f,.5f);
        if(self_pitch_semitones_!=0.f) {
          poly_float pitch_external=patch_pitch_?patch_pitch_[n]*patch_pitch_amount_:poly_float(0.f);
          poly_float semitones=utils::clamp(pitch_external+self_phase_history_*self_pitch_semitones_,-12.f,12.f);
          poly_float inc=phase_inc_buffer_->buffer[n]*futils::midiOffsetToRatio(semitones);
          phase_inc_buffer_->buffer[n]=utils::maskLoad(utils::swapVoices(inc),inc,active_voice_mask);
        }''')
    replace(p,'''        output(kLevelled)->buffer[n]=levelled;
        // The router applies the same ordinary level cable after this call.
        // Include it in the jack history, not in the output twice.
        if(feedback_level_)
          levelled*=poly_float(1.f)+utils::clamp(feedback_level_[n],-1.f,1.f)*feedback_level_depth_;''','''        // All level inputs are summed before the bounded 0..2 gain. If
        // self-level is active we own the final gain; otherwise the producer
        // applies ordinary level after rendering, and history mirrors it.
        if(self_level_depth_!=0.f) {
          poly_float ext=feedback_level_?feedback_level_[n]*feedback_level_depth_:poly_float(0.f);
          poly_float gain=poly_float(1.f)+utils::clamp(ext+self_phase_history_*self_level_depth_,-1.f,1.f);
          levelled*=gain;
          output(kLevelled)->buffer[n]=levelled;
        } else {
          output(kLevelled)->buffer[n]=levelled;
          if(feedback_level_)
            levelled*=poly_float(1.f)+utils::clamp(feedback_level_[n],-1.f,1.f)*feedback_level_depth_;
        }''')
    p="src/synthesis/modules/dynamic_oscillator_processor.h"
    replace(p,'float self_cycles=0.f,const poly_float* feedback_level=nullptr,float feedback_level_depth=0.f) {',
              'float self_cycles=0.f,const poly_float* feedback_level=nullptr,float feedback_level_depth=0.f,\n                              float self_pitch=0.f,float self_level=0.f) {')
    replace(p,'self_cycles,feedback_level,feedback_level_depth);','self_cycles,feedback_level,feedback_level_depth,self_pitch,self_level);')
    p="src/synthesis/modules/oscillator_module.h"
    replace(p,'float self_cycles=0.f,const poly_float* feedback_level=nullptr,float feedback_level_depth=0.f) {',
              'float self_cycles=0.f,const poly_float* feedback_level=nullptr,float feedback_level_depth=0.f,\n                             float self_pitch=0.f,float self_level=0.f) {')
    replace(p,'self_cycles,feedback_level,feedback_level_depth);','self_cycles,feedback_level,feedback_level_depth,self_pitch,self_level);')
    p="src/synthesis/modules/producers_module.h"
    replace(p,'float depth,float self_cycles=0.f);','float depth,float self_cycles=0.f,float self_pitch=0.f,float self_level=0.f);')
    p="src/synthesis/modules/producers_module.cpp"
    replace(p,'float depth,float self_cycles) {','float depth,float self_cycles,float self_pitch,float self_level) {')
    replace(p,'module->setPatchModulation(pitch,semitones,phase,cycles,self_cycles,level,depth);','module->setPatchModulation(pitch,semitones,phase,cycles,self_cycles,level,depth,self_pitch,self_level);')
    replace(p,'    if(level) {\n      auto* signal=oscillators_[slot]', '    if(level && self_level==0.f) {\n      auto* signal=oscillators_[slot]')
    # Add new independent/combined native checks to the established feedback test.
    p="src/standalone/main.cpp"
    replace(p,'          ok=ok&&self_ok;','''
          ok=ok&&self_ok;
          synth.loadInitPreset();
          controls["sample_on"]->set(0.f);
          for(int i=1;i<=vital::kNumOscillators;++i) {
            std::string prefix="osc_"+std::to_string(i);
            controls[prefix+"_on"]->set(i==1?1.f:0.f);
            controls[prefix+"_rack_present"]->set(i==1?1.f:0.f);
            controls[prefix+"_random_phase"]->set(0.f);
          }
          controls["osc_1_level"]->set(1.f);
          controls["osc_1_unison_voices"]->set(1.f);
          controls["oversampling"]->set(0.f);
          PatchGraph feedback_graph;
          auto feedback_osc=feedback_graph.add(audioModule(Kind::Oscillator,0));
          auto feedback_out=feedback_graph.add(audioModule(Kind::Master));
          Cable fp{{feedback_osc,"out"},{feedback_osc,"pitch"},0.f};
          Cable fl{{feedback_osc,"out"},{feedback_osc,"level"},0.f};
          bool more_feedback=audioConnect(feedback_graph,feedback_osc,feedback_out)&&synth.setModularAudioGraph(feedback_graph.state());
          double dry_motion=motion();
          more_feedback=more_feedback&&feedback_graph.connect(fp)&&feedback_graph.connect(fl)&&synth.setModularAudioGraph(feedback_graph.state());
          double zero_motion=motion();
          more_feedback=more_feedback&&feedback_graph.setDepth(fp.from,fp.to,.85f)&&synth.setModularAudioGraph(feedback_graph.state());
          double pitch_positive=motion();
          more_feedback=more_feedback&&feedback_graph.setDepth(fp.from,fp.to,-.85f)&&synth.setModularAudioGraph(feedback_graph.state());
          double pitch_negative=motion();
          more_feedback=more_feedback&&feedback_graph.setDepth(fp.from,fp.to,0.f)&&feedback_graph.setDepth(fl.from,fl.to,.85f)&&synth.setModularAudioGraph(feedback_graph.state());
          double level_positive=motion();
          more_feedback=more_feedback&&feedback_graph.setDepth(fl.from,fl.to,-.85f)&&synth.setModularAudioGraph(feedback_graph.state());
          double level_negative=motion();
          more_feedback=more_feedback&&dry_motion>0&&zero_motion>0&&pitch_positive>0&&pitch_negative>0&&level_positive>0&&level_negative>0&&
              std::abs(dry_motion-zero_motion)<dry_motion*.05&&
              std::max(std::abs(pitch_positive-dry_motion),std::abs(pitch_negative-dry_motion))>dry_motion*.03&&
              std::max(std::abs(level_positive-dry_motion),std::abs(level_negative-dry_motion))>dry_motion*.03;
          more_feedback=more_feedback&&feedback_graph.setDepth(fp.from,fp.to,.8f)&&feedback_graph.connect({{feedback_osc,"out"},{feedback_osc,"phase"},.7f})&&
              synth.setModularAudioGraph(feedback_graph.state());
          auto expanded_macro=feedback_graph.add(controlSourceModule(0));
          more_feedback=more_feedback&&feedback_graph.connect({{expanded_macro,"out"},{feedback_osc,"pitch"},.2f})&&
              feedback_graph.connect({{expanded_macro,"out"},{feedback_osc,"level"},-.2f})&&synth.setModularAudioGraph(feedback_graph.state());
          controls["macro_control_1"]->set(.4f);
          auto more_state=synth.saveToJson();
          more_feedback=more_feedback&&synth.loadFromJson(more_state)&&synth.getModularAudioGraph(saved_graph)&&
              encodePatchGraph<json>(saved_graph)==more_state["vitamod_audio_graph"];
          controls["osc_1_unison_voices"]->set(3.f);
          controls["oversampling"]->set(1.f);
          engine->allSoundsOff(); engine->noteOn(60,.7f,0,0); engine->noteOn(67,.6f,0,0);
          float combined_peak=livePeak();
          bool combined_finite=true;
          for(int block=0;block<24;++block) {
            engine->process(64);
            for(int n=0;n<64;++n) for(int lane=0;lane<2;++lane)
              combined_finite=combined_finite&&std::isfinite(engine->output(0)->buffer[n][lane]);
          }
          more_feedback=more_feedback&&combined_peak>.001f&&combined_finite&&feedback_graph.disconnect({fp.from,fp.to,.8f})&&feedback_graph.disconnect({fl.from,fl.to,-.85f})&&
              feedback_graph.disconnect({{feedback_osc,"out"},{feedback_osc,"phase"},.7f})&&
              synth.setModularAudioGraph(feedback_graph.state());
          engine->allSoundsOff();
          std::cout<<"Expanded self feedback dry/zero/pitch +/-/level +/-: "<<dry_motion<<", "<<zero_motion<<", "<<pitch_positive<<", "<<pitch_negative<<", "<<level_positive<<", "<<level_negative<<newLine;
          std::cout<<"Combined self feedback peak: "<<combined_peak<<newLine;
          std::cout<<"Expanded one-sample oscillator feedback: "<<(more_feedback?"passed":"failed")<<newLine;
          ok=ok&&more_feedback;''')
