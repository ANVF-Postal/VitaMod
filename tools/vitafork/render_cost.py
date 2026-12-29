# VitaMod contributors. GPL-3.0-or-later.
def apply(read,write,replace):
    d='src/synthesis/modules/'
    replace(d+"envelope_module.h",'#include "synth_module.h"','#include "synth_module.h"\n#include "value.h"')
    replace(d+'filters_module.cpp','    for(int i=0;i<kNumFilters;++i) if(destinations&R::filterBit(i)) {',
            '    if(destinations&(R::kEffects-1u)) for(int i=0;i<kNumFilters;++i) if(destinations&R::filterBit(i)) {')
    replace(d+'envelope_module.h','      void init() override;', '''      bool rackPresent() const { return rack_present_ && rack_present_->value()>.5f; }
      void init() override;''')
    replace(d+'envelope_module.h','      Envelope* envelope_;','''      Value* rack_present_=nullptr;
      Envelope* envelope_;''')
    replace(d+'envelope_module.cpp','    createBaseControl(prefix_ + "_rack_present");','    rack_present_=createBaseControl(prefix_ + "_rack_present");')
    replace(d+'synth_voice_handler.h','      EnvelopeModule* envelopes_[kNumEnvelopes];','''      EnvelopeModule* envelopes_[kNumEnvelopes];
      Value* terminal_choices_[2]{};
      uint64_t envelope_control_bits_[kNumEnvelopes]{};''')
    p=d+'synth_voice_handler.cpp'
    replace(p,'''    selector->plug(createBaseControl("fx_envelope"),0);
    selector->plug(createBaseControl("out_envelope"),1);''','''    terminal_choices_[0]=createBaseControl("fx_envelope");
    terminal_choices_[1]=createBaseControl("out_envelope");
    for(int bus=0;bus<2;++bus) selector->plug(terminal_choices_[bus],bus);
    for(int i=vita_mod::kHostEnvelopes;i<kNumEnvelopes;++i) {
      int index=vita_mod::controlSourceIndex("env_"+std::to_string(i+1));
      if(index>=0) envelope_control_bits_[i]=1ull<<index;
    }''')
    replace(p,'''    uint64_t mask=audio_routing_?audio_routing_->control_mask:0;''','''    uint64_t mask=audio_routing_?audio_routing_->control_mask:0;
    // The host can switch among the first six envelopes mid-note. Keep
    // those and every visible player tracking triggers, including releases.
    const int fx=int(std::round(terminal_choices_[0]->value()));
    const int direct=int(std::round(terminal_choices_[1]->value()));
    for(int i=vita_mod::kHostEnvelopes;i<kNumEnvelopes;++i) {
      auto* env=envelopes_[i];
      bool needed=env->rackPresent() || i==fx || i==direct || (mask&envelope_control_bits_[i]);
      if(!needed) for(auto* connection:enabled_modulation_processors_) {
        if(connection->input(ModulationConnectionProcessor::kModulationInput)->source==env->output()) {
          needed=true;
          break;
        }
      }
      // Gate only voice execution. Keep the parameter controls current.
      if(env->enabled()!=needed) env->Processor::enable(needed);
    }
    if(!(mask|previous_patch_control_mask_)) return;''')
    replace(p,'      // Envelopes already run continuously for the terminal selectors.',
            '      // Envelopes are handled separately above.')
    # Keep every player tracking notes and automation. Only skip redundant
    # curve evaluations when every SIMD lane stays flat for this section.
    replace('src/synthesis/modulators/envelope.cpp','''    poly_float power_change = delta_power * num_samples;
    poly_float position_change = delta_position * num_samples;''','''    // A held voice may share a SIMD vector with a moving voice. Only reuse
    // equal endpoints. Re-evaluating the curve at position one can round
    // differently under fast math. Keep sustain automation sample accurate.
    if (num_samples >= 4) {
      if (!(poly_float::notEqual(start, end) | poly_float::notEqual(delta_end, 0.0f)).anyMask()) {
        poly_float value = start;
        for (int i = from; i < to; ++i)
          audio_out[i] = value;
        return utils::clamp(position + delta_position * num_samples, 0.0f, 1.0f);
      }
    }''')

    # Cache only the two non-cloned control routers. Changes to shared
    # processor state must invalidate the list even through a voice clone.
    d='src/synthesis/framework/'
    p=d+'processor.h'
    replace(p,'#include <cstring>','#include <cstring>\n#include <atomic>')
    replace(p,'    bool enabled;', '''    bool enabled;
    std::shared_ptr<std::atomic<unsigned>> enable_revision;''')
    replace(p,'        state_->enabled = enable;', '''        if (state_->enabled == enable) return;
        state_->enabled = enable;
        if (state_->enable_revision)
          state_->enable_revision->fetch_add(1, std::memory_order_relaxed);''')
    replace(p,'      force_inline bool enabled() const {','''      void watchEnabled(const std::shared_ptr<std::atomic<unsigned>>& revision) {
        state_->enable_revision = revision;
      }
      force_inline bool enabled() const {''')
    p=d+'processor_router.h'
    replace(p,'      virtual void resetFeedbacks(poly_mask reset_mask);','''      virtual void resetFeedbacks(poly_mask reset_mask);
      void prepareActiveOrder();
      void useActiveOrder(bool use) { use_active_order_ = use; }''')
    replace(p,'      int local_changes_;','''      int local_changes_;
      std::shared_ptr<std::atomic<unsigned>> enable_revision_;
      std::vector<int> active_order_;
      int cached_changes_ = -1;
      unsigned cached_revision_ = 0;
      bool use_active_order_ = true;''')
    p=d+'processor_router.cpp'
    replace(p,'    global_order_->push_back(processor);','''    if (enable_revision_) processor->watchEnabled(enable_revision_);
    global_order_->push_back(processor);''')
    replace(p,'    global_order_->remove(processor);','''    if (enable_revision_) processor->watchEnabled(nullptr);
    global_order_->remove(processor);''')
    replace(p,'  void ProcessorRouter::process(int num_samples) {','''  void ProcessorRouter::prepareActiveOrder() {
    enable_revision_ = std::make_shared<std::atomic<unsigned>>(1u);
    active_order_.reserve(local_order_.size() + kMaxModulationConnections);
    for (auto* processor : local_order_) processor->watchEnabled(enable_revision_);
    cached_changes_ = -1;
  }

  void ProcessorRouter::process(int num_samples) {''')
    s=read(p)
    a=s.index('    for (Processor* processor : local_order_) {',s.index('void ProcessorRouter::processReplacing'))
    b=s.index('    // Store the outputs',a)
    body=s[a:b].split('      if (processor->enabled()) {',1)[1].split('\n      }',1)[0]
    write(p,s[:a]+'''    auto run = [&](Processor* processor) {'''+body+'''
    };
    int first = 0;
    const int count = static_cast<int>(local_order_.size());
    if (enable_revision_ && use_active_order_ && !target && local_order_.size() <= active_order_.capacity()) {
      auto revision = enable_revision_->load(std::memory_order_relaxed);
      if (cached_changes_ != local_changes_ || cached_revision_ != revision) {
        active_order_.clear();
        for (int i = 0; i < count; ++i)
          if (local_order_[i]->enabled()) active_order_.push_back(i);
        cached_changes_ = local_changes_;
        cached_revision_ = revision;
      }
      first = count;
      for (int index : active_order_) {
        run(local_order_[index]);
        // Smoothers may switch themselves off, or a processor may wake a
        // successor. Finish this block in original order without replaying.
        if (enable_revision_->load(std::memory_order_relaxed) != revision) {
          first = index + 1;
          break;
        }
      }
    }
    for (int i = first; i < count; ++i) {
      Processor* processor = local_order_[i];
      if (processor == target) {
        if (!replacement) continue;
        processor = replacement;
      }
      if (processor->enabled()) run(processor);
    }

'''+s[b:])
    e='src/synthesis/synth_engine/sound_engine.'
    replace(e+'h','      int getNumActiveVoices();','''      int getNumActiveVoices();
      void useControlCache(bool use);''')
    replace(e+'cpp','    disableUnnecessaryModSources();','''    disableUnnecessaryModSources();
    prepareActiveOrder();
    voice_handler_->getMonoRouter()->prepareActiveOrder();''')
    replace(e+'cpp','  void SoundEngine::checkOversampling() {','''  void SoundEngine::useControlCache(bool use) {
    useActiveOrder(use);
    voice_handler_->getMonoRouter()->useActiveOrder(use);
  }

  void SoundEngine::checkOversampling() {''')
