# VitaMod contributors. GPL-3.0-or-later.
"""Keep Vital ports and controls stable while graph IDs own the render state."""


def apply(write, replace, modular):
    modules = 'src/synthesis/modules/'
    framework = 'src/synthesis/framework/'
    engine = 'src/synthesis/synth_engine/sound_engine.'
    for name in ('instance_exchange.h','voice_instances.h'):
        write(modules+name, (modular/name).read_text(encoding='utf-8'))

    # Voice iteration order changes on steals. Use the permanent batch index.
    p=framework+'voice_handler.h'
    replace(p,'struct AggregateVoice {','struct AggregateVoice {\n    int batch_index=0;')
    replace(p,'virtual bool shouldAccumulate(Output* output);',
            'int render_batch_=0;\n      virtual bool shouldAccumulate(Output* output);')
    p=framework+'voice_handler.cpp'
    replace(p,'aggregate_voice->processor = std::unique_ptr<Processor>(voice_router_.clone());',
            'aggregate_voice->batch_index=int(all_aggregate_voices_.size());\n    aggregate_voice->processor = std::unique_ptr<Processor>(voice_router_.clone());')
    replace(p,'    voice->processor->process(num_samples);',
            '    render_batch_=voice->batch_index;\n    voice->processor->process(num_samples);')

    # Execute the replacement at the same point in Vital's dependency order.
    p=framework+'processor_router.h'
    replace(p,'virtual void process(int num_samples) override;',
            '''virtual void process(int num_samples) override;
      void processReplacing(int num_samples,Processor* target,Processor* replacement);''')
    p=framework+'processor_router.cpp'
    replace(p,'void ProcessorRouter::process(int num_samples) {','''void ProcessorRouter::process(int num_samples) {
    processReplacing(num_samples,nullptr,nullptr);
  }

  void ProcessorRouter::processReplacing(int num_samples,Processor* target,Processor* replacement) {''')
    replace(p, 'for (Processor* processor : local_order_) {\n      if (processor->enabled()) {',
            '''for (Processor* processor : local_order_) {
      if (processor==target && replacement) processor=replacement;
      if (processor->enabled()) {''')

    p=modules+'oscillator_module.h'
    replace(p,'      void silence();','''      void silence();
      void renderInstance(DynamicOscillatorProcessor* dsp,int samples) {
        processReplacing(samples,getLocalProcessor(oscillator_),dsp);
      }''')
    p=modules+'producers_module.h'
    replace(p,'      void preparePatch(int num_samples);','''      void preparePatch(int num_samples);
      Processor* clonePatchCore(int slot) { return oscillators_[slot]->oscillator()->clone(); }''')
    for ext in ('h','cpp'):
        p=modules+'producers_module.'+ext
        replace(p,'processPatchOscillator(int slot,int samples','processPatchOscillator(DynamicOscillatorProcessor* dsp,int slot,int samples')
        replace(p,'silencePatchOscillator(int slot)','silencePatchOscillator(DynamicOscillatorProcessor* dsp,int slot)')
    replace(p,'    static_cast<OscillatorModule*>(getLocalProcessor(oscillators_[slot]))->silence();',
            '''    if(dsp) dsp->clearSelfFeedback();
    oscillators_[slot]->output(OscillatorModule::kRaw)->clearBuffer();
    oscillators_[slot]->output(OscillatorModule::kLevelled)->clearBuffer();''')
    replace(p,'module->setPatchModulation(pitch,','dsp->setPatchModulation(pitch,')
    replace(p,'    module->process(samples);','    module->renderInstance(dsp,samples);')

    p=modules+'filter_module.h'
    replace(p,'#include "patch_filter_parameter.h"','#include "patch_filter_parameter.h"\n#include "voice_instances.h"')
    replace(p,'      void process(int num_samples) override;', '''      void process(int num_samples) override;
      Processor* modelProcessor(int model);
      void renderInstance(int samples,PatchBatch* batch);''')
    replace(p,'void setModel(int new_model);','void setModel(int new_model,PatchBatch* batch);')
    p=modules+'filter_module.cpp'
    replace(p,'FilterModule::setModel(int new_model) {','''FilterModule::setModel(int new_model,PatchBatch* batch) {
    int& previous=batch?batch->last_model:last_model_;''')
    replace(p,'    if (new_model == last_model_)\n      return;','''    if (new_model == previous)
      return;
    auto* target=modelProcessor(new_model);
    if(target) (batch?batch->dsp[new_model].get():getLocalProcessor(target))->hardReset();
    previous=new_model;
  }

  Processor* FilterModule::modelProcessor(int new_model) {''')
    replace(p,'''    if (to_reset)
      getLocalProcessor(to_reset)->hardReset();

    last_model_ = new_model;''','''    return to_reset;''')
    replace(p,'''    bool on = isOn();
    setModel(static_cast<int>(roundf(filter_model_->value())));

    if (on) {
      SynthModule::process(num_samples);''','''    renderInstance(num_samples,nullptr);
  }

  void FilterModule::renderInstance(int num_samples,PatchBatch* batch) {
    int model=static_cast<int>(roundf(filter_model_->value()));
    if(model<0 || model>=constants::kNumFilterModels) model=constants::kDigital;
    poly_float& mix_state=batch?batch->mix:mix_;
    setModel(model,batch);
    if (isOn()) {
      if(batch) processReplacing(num_samples,getLocalProcessor(modelProcessor(model)),batch->dsp[model].get());
      else SynthModule::process(num_samples);''')
    replace(p,'current_mix = mix_;','current_mix = mix_state;')
    replace(p,'mix_ = utils::clamp(filter_mix_', 'mix_state = utils::clamp(filter_mix_')
    replace(p,'current_mix, mix_, getResetMask','current_mix, mix_state, getResetMask')
    replace(p,'(mix_ - current_mix)','(mix_state - current_mix)')
    for ext in ('h','cpp'):
        p=modules+'filters_module.'+ext
        replace(p,'processPatchFilter(int slot,int samples','processPatchFilter(PatchBatch* batch,int slot,int samples')
    replace(p,'    module->process(samples);','    module->renderInstance(samples,batch);')
    replace(modules+'filters_module.h','      void preparePatch(int samples);','''      void preparePatch(int samples);
      Processor* clonePatchModel(int slot,int model) { return patchModule(slot)->modelProcessor(model)->clone(); }''')

    p=modules+'synth_voice_handler.h'
    replace(p,'      unsigned oscillatorAttachCount(int index)', '''      VoiceInstances instances;
      bool prepareInstances(const vita_mod::AudioPlan& plan) {
        constexpr int width=poly_float::kSize/2;
        constexpr int batches=(kMaxPolyphony+width-1)/width;
        return instances.publish(plan,batches,[this](int slot,PatchBatch& voice) {
          if(slot<kNumOscillators) {
            voice.dsp[0].reset(producers_->clonePatchCore(slot));
            return bool(voice.dsp[0]);
          }
          for(int i=0;i<constants::kNumFilterModels;++i) {
            voice.dsp[i].reset(filters_module_->clonePatchModel(slot-kNumOscillators-1,i));
            if(!voice.dsp[i]) return false;
          }
          return true;
        });
      }
      unsigned oscillatorAttachCount(int index)''')
    replace(modules+'synth_voice_handler.cpp','new VoicePatchRouter(audio_routing_)',
            'new VoicePatchRouter(audio_routing_,&instances,&render_batch_)')
    replace(engine+'h','''      void setModularAudioRouting(const vita_mod::AudioPlan& plan) {
        pending_audio_routing_.publish(plan);
      }''','''      bool setModularAudioRouting(const vita_mod::AudioPlan& plan);
      void collectInstances();
      unsigned instanceBuilds() const;''')
    replace(engine+'h','      vita_mod::AudioPlanExchange pending_audio_routing_;','')
    replace(engine+'cpp','    pending_audio_routing_.tryRead(active_audio_routing_);',
            '    voice_handler_->instances.consume(active_audio_routing_);')
    replace(engine+'cpp','  void SoundEngine::process(int num_samples) {','''  bool SoundEngine::setModularAudioRouting(const vita_mod::AudioPlan& plan) {
    try { return voice_handler_->prepareInstances(plan); }
    catch(const std::bad_alloc&) { return false; }
  }
  void SoundEngine::collectInstances() { voice_handler_->instances.collect(); }
  unsigned SoundEngine::instanceBuilds() const { return voice_handler_->instances.builds(); }

  void SoundEngine::process(int num_samples) {''')
    replace('src/common/synth_base.h','    bool setModularAudioGraph(','''    void collectPatchInstances();
    bool setModularAudioGraph(''')
    replace('src/common/synth_base.cpp','''  modular_audio_graph_ = graph;
  modular_audio_enabled_ = true;
  engine_->setModularAudioRouting(compiled);''','''  auto saved=graph;
  if(!engine_->setModularAudioRouting(compiled)) return false;
  modular_audio_graph_=std::move(saved);
  modular_audio_enabled_ = true;''')
    replace('src/common/synth_base.cpp','void SynthBase::clearModularAudioGraph() {','''void SynthBase::collectPatchInstances() {
  const ScopedLock lock(modular_graph_lock_);
  engine_->collectInstances();
}

void SynthBase::clearModularAudioGraph() {''')
    replace('src/interface/editor_sections/synthesis_interface.cpp','void SynthesisInterface::timerCallback() {',
            '''void SynthesisInterface::timerCallback() {
  if(rack_synth_) rack_synth_->collectPatchInstances();''')
