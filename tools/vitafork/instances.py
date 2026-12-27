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
        replace(p,'silencePatchOscillator(int slot)','silencePatchOscillator(DynamicOscillatorProcessor* dsp,int slot,int samples)')
    replace(p,'    static_cast<OscillatorModule*>(getLocalProcessor(oscillators_[slot]))->silence();',
            '''    if(dsp) dsp->clearSelfFeedback();
    // Graph reads of inactive signals return nullptr. Native FM/RM
    // reads raw outputs directly, including when its source is absent.
    if(slot<3) utils::zeroBuffer(oscillators_[slot]->output(OscillatorModule::kRaw)->buffer,samples);
    if(dsp) utils::zeroBuffer(oscillators_[slot]->output(OscillatorModule::kLevelled)->buffer,samples);''')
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
      bool prepareInstances(const vita_mod::AudioPlan& plan,bool fresh) {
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
        },fresh);
      }
      unsigned oscillatorAttachCount(int index)''')
    replace(modules+'synth_voice_handler.cpp','new VoicePatchRouter(audio_routing_)',
            'new VoicePatchRouter(audio_routing_,&instances,&render_batch_)')
    replace(engine+'h','''      void setModularAudioRouting(const vita_mod::AudioPlan& plan) {
        pending_audio_routing_.publish(plan);
      }''','''      bool setModularAudioRouting(const vita_mod::AudioPlan& plan,bool fresh=false);
      void collectInstances();
      unsigned instanceBuilds() const;''')
    replace(engine+'h','      vita_mod::AudioPlanExchange pending_audio_routing_;','')
    replace(engine+'cpp','    pending_audio_routing_.tryRead(active_audio_routing_);',
            '    voice_handler_->instances.consume(active_audio_routing_);')
    replace(engine+'cpp','  void SoundEngine::process(int num_samples) {','''  bool SoundEngine::setModularAudioRouting(const vita_mod::AudioPlan& plan,bool fresh) {
    try { return voice_handler_->prepareInstances(plan,fresh); }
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
  if(!engine_->setModularAudioRouting(compiled,fresh)) return false;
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
    # IDs are local to a preset. Identical bindings in a newly loaded preset
    # must never inherit live oscillator feedback or comb delay state.
    sig='setModularAudioGraph(const vita_mod::GraphState& graph)'
    replace('src/common/synth_base.h',sig,sig[:-1]+', bool fresh=false)')
    replace('src/common/synth_base.cpp',sig,sig[:-1]+', bool fresh)')
    replace('src/common/load_save.cpp','synth->setModularAudioGraph(patch.state())',
            'synth->setModularAudioGraph(patch.state(),true)')

    # Formant owns a nested modulation router, unlike the other models.
    sig='setPatchParameters(const PatchFilterSignals& signals)'
    replace(modules+'filter_module.h',sig,sig[:-1]+',PatchBatch* batch=nullptr)')
    replace(modules+'filter_module.cpp',sig,sig[:-1]+',PatchBatch* batch)')
    replace(modules+'filter_module.cpp','static_cast<FormantModule*>(getLocalProcessor(formant_filter_))->setPatchParameters(signals);',
            '''auto* formant=batch?batch->dsp[constants::kFormant].get():getLocalProcessor(formant_filter_);
    static_cast<FormantModule*>(formant)->setPatchParameters(signals);''')
    replace(modules+'filters_module.cpp','module->setPatchParameters(signals);','module->setPatchParameters(signals,batch);')

    # Preserve public automation while keeping private controls in load/save
    # and in Vital's native modulation matrix.
    p='src/plugin/synth_plugin.cpp'
    replace(p,'SynthPlugin::SynthPlugin() {','#include "voice_capacity.h"\n\nSynthPlugin::SynthPlugin() {')
    replace(p,'if (controls_.count(details->name) == 0)',
            'if (vita_mod::patchOnlyParameter(details->name) || controls_.count(details->name) == 0)')
    p='src/interface/editor_sections/synthesis_interface.cpp'
    replace(p,'  for(int i=begin;i<end;++i) if(!voicePresent(i)) return i;',
            '''  if(!patch_mode_) end=filter?kGenerators+vita_mod::kHostFilters:vita_mod::kHostOscillators;
  for(int i=begin;i<end;++i) if(!voicePresent(i)) return i;''')
    replace(p,'    if(!available) label+=" (FULL)";','''    if(!available) label+=patch_mode_?" (FULL)":" (ENABLE PATCHING)";
    else if(freeVoiceSlot(i==1)>=(i==1?kGenerators+vita_mod::kHostFilters:vita_mod::kHostOscillators))
      label+=" (PATCH ONLY)";''')
    p='src/interface/editor_sections/filter_section.cpp'
    replace(p,'constexpr int rows=(vital::kNumOscillators+3)/4+1;',
            'constexpr int rows=(vita_mod::kHostOscillators+3)/4+1;')
    replace(p,'    button->setBounds(widget_margin + (i % 4) * grid_width,',
            '''    if(i>=vita_mod::kHostOscillators) { button->setBounds(0,0,0,0); continue; }
    button->setBounds(widget_margin + (i % 4) * grid_width,''')

    # Leave the registered port in the voice router but skip cloning the
    # large spectral frame arrays for bindings with no legacy audio path.
    p=modules+'dynamic_oscillator_processor.h'
    replace(p,'    bool recycled_ = false;','    bool recycled_ = false;\n    bool port_only_=false;')
    replace(p,'''      Processor* clone() const override { return new DynamicOscillatorProcessor(*this); }''',
            '''      void patchOnly() { port_only_=true; }
      DynamicOscillatorProcessor(const DynamicOscillatorProcessor& other,std::nullptr_t) :
          Processor(other), lifetime_(other.lifetime_), port_only_(true) {}
      Processor* clone() const override {
        if(port_only_) return new DynamicOscillatorProcessor(*this,nullptr);
        return new DynamicOscillatorProcessor(*this);
      }''')
    for call in ('init()', 'setSampleRate(rate)', 'setOversampleAmount(amount)', 'reset(mask)', 'clearSelfFeedback()'):
        replace(p,'core()->'+call+';', 'if(core()) core()->'+call+';')
    replace(p,'        core()->setPatchModulation(', '        if(core()) core()->setPatchModulation(')
    replace(p,'        if (!active_) {','''        if (!core()) {
          for(int i=0;i<numOutputs();++i) output(i)->clearBuffer();
          return;
        }
        if (!active_) {''')
    replace(modules+'producers_module.h','return oscillators_[slot]->oscillator()->clone();',
            'return new DynamicOscillatorProcessor(*oscillators_[slot]->oscillator());')
    p=modules+'producers_module.cpp'
    replace(p,'      oscillators_[i]->oscillator()->setSampleOutput(',
            '''      if(i>=vita_mod::kHostOscillators) oscillators_[i]->oscillator()->patchOnly();
      oscillators_[i]->oscillator()->setSampleOutput(''')
    replace(p,'nodes[i].active = module->isProcessingEnabled();',
            'nodes[i].active = i<vita_mod::kHostOscillators && module->isProcessingEnabled();')

    p='src/standalone/main.cpp'
    replace(p,'''// Test every newly available physical slot independently.
          for (int i = 5; i <= vital::kNumOscillators; ++i)''',
            '''// Test every legacy binding. Private voices are tested via the graph below.
          for (int i = 5; i <= vita_mod::kHostOscillators; ++i)''')
    replace(p,'          float eight_peak = renderPeak();','''          for(int i=vita_mod::kHostOscillators+1;i<=vital::kNumOscillators;++i)
            controls["osc_"+std::to_string(i)+"_rack_present"]->set(0.f);
          float eight_peak = renderPeak();''')

    # Legacy serial and parallel paths render only filters 1 and 2. For
    # every other voice filter, keep the scheduler position and shared I/O
    # without cloning a delay line into every dormant voice group.
    p=modules+'filter_module.cpp'
    replace(p,'  FilterModule::FilterModule(std::string prefix) :','''  class PatchCombPort final : public Processor {
   public:
    explicit PatchCombPort(const Processor& prototype) : Processor(prototype) {}
    Processor* clone() const override { return new PatchCombPort(*this); }
    void process(int samples) override { utils::zeroBuffer(output()->buffer,samples); }
  };

  class PatchCombPrototype final : public CombModule {
   public:
    Processor* clone() const override { return new PatchCombPort(*this); }
  };

  Processor* FilterModule::clonePatchModel(int model) {
    if(model==constants::kComb) return new CombModule(*comb_filter_);
    return modelProcessor(model)->clone();
  }

  FilterModule::FilterModule(std::string prefix) :''')
    replace(p,'    comb_filter_ = new CombModule();','''    bool graph_only=false;
    for(int i=3;i<=kNumFilters;++i)
      if(prefix_=="filter_"+std::to_string(i)) graph_only=true;
    comb_filter_ = graph_only ? new PatchCombPrototype() : new CombModule();''')
    replace(modules+'filter_module.h','      Processor* modelProcessor(int model);',
            '      Processor* modelProcessor(int model);\n      Processor* clonePatchModel(int model);')
    replace(modules+'filters_module.h','return patchModule(slot)->modelProcessor(model)->clone();',
            'return patchModule(slot)->clonePatchModel(model);')
