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
    poly_float position_change = delta_position * num_samples;''','''    // A held voice may share a SIMD vector with a moving voice. A lane
    // is constant at equal endpoints or at a fixed curve position and
    // power. Sustain automation must still interpolate sample by sample.
    if (num_samples >= 4) {
      poly_mask moving = poly_float::notEqual(start, end) &
                         (poly_float::notEqual(position, 1.0f) |
                          poly_float::notEqual(delta_power, 0.0f) |
                          poly_float::lessThan(delta_position, 0.0f));
      if (!(moving | poly_float::notEqual(delta_end, 0.0f)).anyMask()) {
        poly_float value = utils::interpolate(start, end, futils::powerScale(position, power));
        for (int i = from; i < to; ++i)
          audio_out[i] = value;
        return utils::clamp(position + delta_position * num_samples, 0.0f, 1.0f);
      }
    }''')
