# VitaMod contributors. GPL-3.0-or-later.
def apply(replace):
    p='src/synthesis/framework/processor_router.cpp'
    replace(p,'      if (processor==target && replacement) processor=replacement;', '''      if (processor==target) {
        if (!replacement) continue; // prepare controls, defer the selected model
        processor=replacement;
      }''')
    # Nested filter processors can be invoked on exactly one internal sample.
    replace(p,'int processor_samples = normal_samples * processor->getOversampleAmount();',
              'int processor_samples = num_samples==1 && getOversampleAmount()>1 ? 1 : normal_samples * processor->getOversampleAmount();')
    p='src/synthesis/modules/filters_module.h'
    replace(p,'      void preparePatch(int samples);','''      FilterModule* returnModule(int slot) {
        return static_cast<FilterModule*>(getLocalProcessor(patchModule(slot)));
      }
      void preparePatch(int samples);''')
    p='src/synthesis/modules/filter_module.h'
    replace(p,'      Processor* modelProcessor(int model);','''      Processor* modelProcessor(int model);
      struct ReturnPass {
        FilterModule* module=nullptr;
        Processor* model=nullptr; bool formant=false;
        poly_float mix=0.f,delta=0.f;
        PatchFilterSignals signals{};
        Output* shifted[32];
        int count=0;
        static poly_float tick(void* context,int n,poly_float audio);
      };
      void beginReturn(ReturnPass& pass,PatchBatch* batch,int samples);''')
    p='src/synthesis/modules/filter_module.cpp'
    anchor='  void FilterModule::renderInstance(int num_samples,PatchBatch* batch) {'
    replace(p,anchor,'''  void FilterModule::beginReturn(ReturnPass& pass,PatchBatch* batch,int samples) {
    pass.module=this;
    int model=static_cast<int>(roundf(filter_model_->value()));
    if(model<0 || model>=constants::kNumFilterModels) model=constants::kDigital;
    setModel(model,batch);
    if(!isOn()) return;
    pass.formant=model==constants::kFormant;
    pass.model=batch->dsp[model].get();
    processReplacing(samples,getLocalProcessor(modelProcessor(model)),nullptr);
    // Resolve the sample-rate inputs once per block. The model shares
    // ports with the ordinary block path, so restore all cursors each tick.
    auto* reset=input(kReset)->source;
    VITAL_ASSERT(pass.model->numInputs()<=32);
    for(int j=0;j<pass.model->numInputs() && pass.count<32;++j) {
      auto* src=const_cast<Output*>(pass.model->input(j)->source);
      if(!src || src==reset || src==output() || src->buffer_size<samples ||
         src->isControlRate() || (src->owner && src->owner->isControlRate())) continue;
      bool seen=false;
      for(int k=0;k<pass.count;++k) if(pass.shifted[k]==src) seen=true;
      if(!seen) pass.shifted[pass.count++]=src;
    }
    pass.mix=batch->mix;
    batch->mix=utils::clamp(filter_mix_->buffer[0],0.f,1.f);
    pass.mix=utils::maskLoad(pass.mix,batch->mix,getResetMask(kReset));
    pass.delta=(batch->mix-pass.mix)*(1.f/samples);
  }

  // The model owns its usual voice state. Present a one-sample window on
  // its prepared inputs and restore shared ports before leaving the callback.
  poly_float FilterModule::ReturnPass::tick(void* context,int n,poly_float audio) {
    auto& pass=*static_cast<ReturnPass*>(context);
    auto* module=pass.module;
    auto* in=module->input(FilterModule::kAudio)->source;
    in->buffer[n]+=audio;
    if(!utils::isFinite(in->buffer[n]))
      for(int j=0;j<poly_float::kSize;++j)
        if(!std::isfinite(in->buffer[n][j])) in->buffer[n].set(j,0.f);
    auto dry=in->buffer[n];
    auto* dsp=pass.model;
    if(!dsp) return dry;
    auto* reset=const_cast<Output*>(module->input(FilterModule::kReset)->source);
    auto value=reset->trigger_value;
    auto mask=reset->trigger_mask;
    auto offset=reset->trigger_offset;
    auto now=poly_int::equal(offset,poly_int(n));
    reset->trigger_value=value & now;
    reset->trigger_mask=mask & now;
    reset->trigger_offset=0;
    auto* out=module->output();
    auto first=out->buffer[0];
    for(int j=0;j<pass.count;++j) pass.shifted[j]->buffer+=n;
    if(pass.formant) {
      auto signals=pass.signals;
      for(auto& s:signals) if(s.buffer) s.buffer+=n;
      static_cast<FormantModule*>(dsp)->setPatchParameters(signals);
    }
    dsp->process(1);
    auto wet=out->buffer[0];
    for(int j=0;j<pass.count;++j) pass.shifted[j]->buffer-=n;
    reset->trigger_value=value;
    reset->trigger_mask=mask;
    reset->trigger_offset=offset;
    out->buffer[0]=first;
    pass.mix+=pass.delta;
    auto mix=pass.mix;
    auto mod=module->patch_mix_;
    if(mod.buffer) mix=utils::clamp(mix+utils::clamp(mod.buffer[n],-1.f,1.f)*mod.depth,0.f,1.f);
    auto result=utils::interpolate(dry,wet,mix);
    if(!utils::isFinite(result))
      for(int j=0;j<poly_float::kSize;++j) if(!std::isfinite(result[j])) result.set(j,0.f);
    out->buffer[n]=result;
    return result;
  }

'''+anchor)
    p='src/synthesis/producers/synth_oscillator.h'
    replace(p,'        poly_float apply(poly_float value,int sample) const;', '''        const poly_float* delayed=nullptr;
        const poly_float* scale=nullptr;
        bool fixed=false;
        float depth=0.f;
        poly_float apply(poly_float value,int sample) const;''')
    replace(p,'      struct FeedbackGains { FeedbackGain phase,pitch,level,wave,spectral; };','''      struct FeedbackGains {
        FeedbackGain phase,pitch,level,wave,spectral;
        void* context=nullptr;
        poly_float (*tick)(void*,int,poly_float)=nullptr;
        poly_float* history=nullptr;
        void commit(int sample,poly_float audio,poly_mask active) const;
      };''')
    replace(p,'return self_wave_depth_!=0.f ||','return feedback_gains_.tick || self_wave_depth_!=0.f ||')
    p='src/synthesis/producers/synth_oscillator.cpp'
    anchor='  poly_float SynthOscillator::FeedbackGain::apply(poly_float value,int sample) const {'
    replace(p,anchor,'''  // All modulation reads happen before this sample is committed.
  void SynthOscillator::FeedbackGains::commit(int sample,poly_float audio,poly_mask active) const {
    auto value=tick(context,sample,audio);
    if(!utils::isFinite(value))
      for(int lane=0;lane<poly_float::kSize;++lane)
        if(!std::isfinite(value[lane])) value.set(lane,0.f);
    *history=utils::clamp(value,-1.f,1.f)&active;
  }

'''+anchor)
    replace(p,'''    if(!buffer) return value;
    return value*utils::clamp(buffer[held?0:sample],-1.f,1.f);''','''    if(buffer) value=value*utils::clamp(buffer[held?0:sample],-1.f,1.f);
    if(delayed) {
      auto term=*delayed*depth;
      if(scale) term=term*utils::clamp(scale[fixed?0:sample],-1.f,1.f);
      value+=term;
    }
    return value;''')
    replace(p,'self_wave_depth_!=0.f || (patch_wave_', 'self_wave_depth_!=0.f || feedback_gains_.wave.delayed || (patch_wave_',3)
    replace(p,'std::abs(self_wave_depth_)+','std::abs(self_wave_depth_)+std::abs(feedback_gains_.wave.depth)+',2)
    replace(p,'if(self_spectral_depth_!=0.f) {','if(self_spectral_depth_!=0.f || feedback_gains_.spectral.delayed) {')
    replace(p,'if(patch_sample>=0 && self_wave_depth_!=0.f)', 'if(patch_sample>=0 && (self_wave_depth_!=0.f || feedback_gains_.wave.delayed))')
    replace(p,'if(self_pitch_semitones_==0.f && patch_pitch_', 'if(!feedback_gains_.pitch.delayed && self_pitch_semitones_==0.f && patch_pitch_')
    replace(p,'self_pitch_semitones_!=0.f)', 'self_pitch_semitones_!=0.f || feedback_gains_.pitch.delayed)',3)
    replace(p,'if(self_level_depth_!=0.f) {','if(self_level_depth_!=0.f || feedback_gains_.level.delayed) {')
    replace(p,'        self_phase_history_=utils::clamp(levelled,-1.f,1.f)&active_voice_mask&~before_trigger;', '''        self_phase_history_=utils::clamp(levelled,-1.f,1.f)&active_voice_mask&~before_trigger;
        if(feedback_gains_.tick)
          feedback_gains_.commit(n,levelled,active_voice_mask&~before_trigger);''')
    replace(p,'patch_phase_?(self_phase_cycles_!=0.f?', 'patch_phase_?((self_phase_cycles_!=0.f || feedback_gains_.phase.delayed)?')
    p='src/synthesis/producers/synth_oscillator.h'
    replace(p,'      void setFeedbackGains(', '      bool ownsReturnLevel() const { return feedback_gains_.level.delayed!=nullptr; }\n      void setFeedbackGains(')
    p='src/synthesis/modules/dynamic_oscillator_processor.h'
    replace(p,'      void setFeedbackGains(', '      bool ownsReturnLevel() const { return core() && core()->ownsReturnLevel(); }\n      void setFeedbackGains(')
    p='src/synthesis/modules/producers_module.cpp'
    replace(p,'if(level && self_level==0.f)', 'if(level && self_level==0.f && !dsp->ownsReturnLevel())')
    p='src/standalone/main.cpp'
    replace(p,'          ok=ok&&more_feedback;', '''          ok=ok&&more_feedback;
          {
            synth.loadInitPreset();
            controls["osc_1_random_phase"]->set(0.f);
            controls["osc_1_level"]->set(.85f);
            controls["osc_1_unison_voices"]->set(1.f);
            controls["filter_1_rack_present"]->set(1.f);
            controls["filter_1_on"]->set(1.f);
            controls["filter_1_cutoff"]->set(93.f);
            controls["filter_1_mix"]->set(1.f);
            controls["oversampling"]->set(0.f);
            synth.checkOversampling();
            PatchGraph loop;
            auto a=loop.add(audioModule(Kind::Oscillator,0));
            auto f=loop.add(audioModule(Kind::Filter,0));
            auto out=loop.add(audioModule(Kind::Master));
            Cable ret{{f,"out"},{a,"phase"},.35f};
            bool valid=audioConnect(loop,a,f)&&audioConnect(loop,f,out)&&synth.setModularAudioGraph(loop.state());
            double dry=motion();
            valid=valid&&loop.connect(ret)&&synth.setModularAudioGraph(loop.state());
            double wet=motion();
            auto saved=synth.saveToJson();
            GraphState recalled;
            valid=valid&&synth.loadFromJson(saved)&&synth.getModularAudioGraph(recalled)&&recalled.cables==loop.state().cables;
            double again=motion();
            controls["filter_1_on"]->set(0.f);
            double bypass=motion();
            controls["filter_1_on"]->set(1.f);
            auto bypassGraph=loop.state();
            for(auto& c:bypassGraph.cables) if(c==ret) c.from.module=a;
            bool same=synth.setModularAudioGraph(bypassGraph);
            controls["filter_1_on"]->set(0.f);
            double own=motion();
            same=same && own>0 && std::abs(own-bypass)<own*.02;
            std::cout<<"Filter bypass vs self phase "<<bypass<<", "<<own<<", "<<same<<newLine;
            controls["filter_1_on"]->set(1.f);
            valid=valid && same && synth.setModularAudioGraph(loop.state());
            {
              PatchGraph mixed;
              bool pass=mixed.load(loop.state());
              auto ext=mixed.add(audioModule(Kind::Oscillator,1));
              controls["osc_2_rack_present"]->set(1.f);
              controls["osc_2_on"]->set(1.f);
              controls["osc_2_level"]->set(.5f);
              controls["osc_2_transpose"]->set(7.f);
              controls["osc_2_random_phase"]->set(0.f);
              controls["osc_2_unison_voices"]->set(1.f);
              Cable external{{ext,"out"},{a,"phase"},.18f};
              pass=pass && mixed.disconnect(ret) && mixed.connect(external) &&
                   synth.setModularAudioGraph(mixed.state());
              double externalOnly=motion();
              Cable scaled=ret;
              scaled.depth_source=1;
              controls["macro_control_1"]->set(0.f);
              pass=pass && mixed.connect(scaled) && synth.setModularAudioGraph(mixed.state());
              double muted=motion();
              controls["macro_control_1"]->set(1.f);
              double positive=motion();
              pass=pass && mixed.setDepth(ret.from,ret.to,-.35f) &&
                   synth.setModularAudioGraph(mixed.state());
              double negative=motion();
              pass=pass && mixed.setDepth(ret.from,ret.to,0.f) &&
                   synth.setModularAudioGraph(mixed.state());
              double zero=motion();
              Cable self{{a,"out"},{a,"phase"},.08f};
              pass=pass && mixed.connect(self) && synth.setModularAudioGraph(mixed.state());
              engine->noteOn(64,.6f,0,0);
              for(float amount:{.2f,0.f,-.2f,0.f,.2f}) {
                bool edited=mixed.setDepth(ret.from,ret.to,amount) &&
                            synth.setModularAudioGraph(mixed.state());
                float peak=livePeak();
                pass=pass && edited && peak>.00001f;
              }
              engine->allSoundsOff();
              pass=pass && externalOnly>0 && positive>0 && negative>0 &&
                   std::abs(muted-externalOnly)<externalOnly*.015 &&
                   std::abs(zero-externalOnly)<externalOnly*.015 &&
                   std::abs(positive-negative)>externalOnly*.001;
              std::cout<<"Mixed phase return external/muted/positive/negative/zero "
                       <<externalOnly<<" "<<muted<<" "<<positive<<" "<<negative<<" "<<zero<<" "<<pass<<newLine;
              controls["macro_control_1"]->set(0.f);
              controls["osc_2_on"]->set(0.f);
              controls["osc_2_rack_present"]->set(0.f);
              valid=pass && synth.loadFromJson(saved) && valid;
            }
            controls["oversampling"]->set(1.f);
            synth.checkOversampling();
            bool models=true;
            for(int model=0;model<vital::constants::kNumFilterModels;++model) {
              controls["filter_1_model"]->set(float(model));
              engine->allSoundsOff(); engine->noteOn(60,.6f,0,0); engine->noteOn(67,.7f,0,0);
              float peak=livePeak();
              models=models && peak>=0.f;
            }
            engine->allSoundsOff();
            bool ports=true;
            for(const char* key:{"level","pitch","wave_warp","spectral_warp"}) {
              auto mixed=loop.state();
              for(auto& c:mixed.cables) if(c==ret) {
                c.to.port=key; c.depth_source=28; c.amount=-.25f;
              }
              controls["filter_1_model"]->set(0.f);
              controls["osc_1_distortion_type"]->set(float(vital::SynthOscillator::kBend));
              controls["osc_1_spectral_morph_type"]->set(float(vital::SynthOscillator::kLowPass));
              bool applied=synth.setModularAudioGraph(mixed);
              engine->allSoundsOff(); engine->noteOn(62,.75f,0,0);
              float peak=livePeak();
              ports=ports && applied && peak>0.f;
              std::cout<<"Filter return "<<key<<" peak "<<peak<<newLine;
            }
            engine->allSoundsOff();
            valid=valid && ports;
            bool removed=synth.loadFromJson(saved)&&loop.disconnect(ret)&&synth.setModularAudioGraph(loop.state());
            double restored=motion();
            std::cout<<"Direct filter loop dry/wet/recall/bypass/removed/models "<<dry<<", "<<wet<<", "<<again<<", "<<bypass<<", "<<restored<<", "<<models<<newLine;
            ok=ok&&valid&&removed&&models&&dry>0&&wet>0&&again>0&&bypass>0&&
                std::abs(wet-dry)>dry*.01&&std::abs(restored-dry)<dry*.05;
          }''')

    p='src/interface/editor_sections/synthesis_interface.cpp'
    replace(p,'static String patchFeedbackLabel(const vita_mod::Cable& cable) {\n  if(cable.from.module!=cable.to.module) return {};','''static String patchFeedbackLabel(const vita_mod::GraphState& graph,const vita_mod::Cable& cable) {
  if(cable.from.module!=cable.to.module && !vita_mod::isDirectReturn(graph,cable)) return {};''')
    replace(p,'patchFeedbackLabel(target.cable)','patchFeedbackLabel(visible_patch_,target.cable)')
    replace(p,'patchFeedbackLabel(depth_cable_)','patchFeedbackLabel(visible_patch_,depth_cable_)')
