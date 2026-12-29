// VitaMod contributors. GPL-3.0-or-later.
#pragma once
#include "producers_module.h"
#include "filters_module.h"

namespace vital {
// The legacy modules remain separate, with their original inputs and control
// ownership. This parent schedules their voice-local DSP in patch mode only.
class VoicePatchRouter : public SynthModule {
 public:
  explicit VoicePatchRouter(const vita_mod::AudioPlan* plan,VoiceInstances* instances,const int* batch) : SynthModule(vita_mod::kControlSources,1),routing_(plan),instances_(instances),batch_(batch) {
    for(auto& buffer:scratch_) buffer=std::make_shared<Output>();
  }
  Processor* clone() const override { return new VoicePatchRouter(*this); }
  void setModules(ProducersModule* producers,FiltersModule* filters) { producers_=producers; filters_=filters; }
  void setOversampleAmount(int oversample) override {
    SynthModule::setOversampleAmount(oversample);
    for(auto& b:scratch_) b->ensureBufferSize(oversample*kMaxBufferSize);
  }
  void process(int num_samples) override {
    // All existing non-modular presets use Vital's original router and mix.
    if(!routing_ || !routing_->explicitRouting()) { SynthModule::process(num_samples); return; }
    if(shouldUpdate()) updateAllProcessors();
    using R=vita_mod::AudioPlan;
    const auto& plan=*routing_;
    auto* p=static_cast<ProducersModule*>(getLocalProcessor(producers_));
    auto* f=static_cast<FiltersModule*>(getLocalProcessor(filters_));
    auto core=[&](int slot) {
      auto* state=instances_->get(slot,*batch_);
      return state?static_cast<DynamicOscillatorProcessor*>(state->dsp[0].get()):nullptr;
    };
    const bool has_sampler=plan.instances[R::kOscillators]!=0;
    const bool second=plan.instances[R::kOscillators+1]!=0;
    p->preparePatch(num_samples,has_sampler,second);
    f->preparePatch(num_samples);
    auto renderPlain=[&](int slot) {
      auto* dsp=core(slot);
      dsp->setSampleOutput(p->sampleModulationOutput((plan.second_sampler_mask&(1ull<<slot))!=0));
      // Pass empty modulation through the normal renderer to retire old feedback.
      p->processPatchOscillator(dsp,slot,num_samples,nullptr,0.f,nullptr,0.f,nullptr,0.f);
    };
    // Native FM/RM can change without publishing a plan. Check it before
    // rendering anything, so a live edit can fall back in the same batch.
    bool direct=plan.direct_only;
    for(int j=0;direct && j<plan.oscillator_count;++j)
      if(p->patchLegacyDependencies(plan.oscillator_slots[j])) direct=false;
    if(direct) {
      for(int j=0;j<plan.oscillator_count;++j) {
        int slot=plan.oscillator_slots[j];
        if(!plan.destinations(slot) || !core(slot) || !p->patchOscillatorActive(slot)) {
          p->silencePatchOscillator(core(slot),slot,num_samples);
          continue;
        }
        renderPlain(slot);
        f->routePatchSignal(plan.destinations(slot),p->patchSignal(slot),num_samples);
      }
      for(int slot=R::kOscillators;slot<R::kGenerators;++slot)
        if(plan.destinations(slot)) f->routePatchSignal(plan.destinations(slot),p->patchSignal(slot),num_samples);
      // Unrouted filters may have been in a return pair in the last patch.
      for(int slot=R::kGenerators;slot<R::kSources;++slot) if(plan.instances[slot])
        if(auto* state=instances_->get(slot,*batch_)) state->return_owner=0;
      return;
    }
    uint64_t wave_enabled=0,spectral_enabled=0;
    for(int j=0;j<plan.oscillator_count;++j) {
      int i=plan.oscillator_slots[j];
      if(!(plan.modulated_oscillators&(1u<<i))) continue;
      if(p->patchWarpEnabled(i,false)) wave_enabled|=uint64_t(1ull<<i);
      if(p->patchWarpEnabled(i,true)) spectral_enabled|=uint64_t(1ull<<i);
    }
    auto deps=plan.renderDependencies(wave_enabled,spectral_enabled);
    uint64_t active=has_sampler?(1ull<<R::kOscillators):0;
    if(second) active|=1ull<<(R::kOscillators+1);
    for(int i=R::kGenerators;i<R::kSources;++i)
      if(plan.instances[i]) active|=1ull<<i;
    for(int j=0;j<plan.oscillator_count;++j) {
      int i=plan.oscillator_slots[j];
      if(!core(i) || !p->patchOscillatorActive(i)) continue;
      active|=uint64_t(1ull<<i);
      deps[i]|=p->patchLegacyDependencies(i);
    }
    auto schedule=vita_mod::VoiceSchedule::build(deps,plan.audibleSources(deps,active));
    for(int i=0;i<R::kOscillators;++i)
      if((i<3 || plan.instances[i]) && !(schedule.runs&(1ull<<i)))
        p->silencePatchOscillator(core(i),i,num_samples);
    // A disconnected or unscheduled pair must never revive old history.
    for(int i=R::kGenerators;i<R::kSources;++i)
      if(plan.instances[i] && !(schedule.runs&(1ull<<i))) {
        auto* state=instances_->get(i,*batch_);
        if(state) state->return_owner=0;
      }
    auto signal=[&](int slot)->const poly_float* {
      if(slot<0 || !(schedule.runs&(1ull<<slot))) return nullptr;
      return slot<R::kGenerators?p->patchSignal(slot):f->patchSignal(slot-R::kGenerators);
    };
    // Macros are global. Sample once per block even for delayed self paths.
    float gains[9]={1.f};
    for(int i=0;i<8;++i) if(plan.control_mask & (uint64_t(1)<<i)) {
      const Output* macro=input(i)->source;
      if(macro) gains[i+1]=std::max(0.f,std::min(1.f,macro->buffer[0][0]));
    }
    auto depthAt=[&](const R::ModBank& bank,int dest,int lane) {
      int scale=bank[dest][lane].depth_source;
      return R::modDepth(bank,dest,lane)*(scale<=8 ? gains[scale] : 1.f);
    };
    auto heldControl=[](const Output* out) {
      return out->isControlRate() || (out->owner && out->owner->isControlRate());
    };
    auto selfDepth=[&](const R::ModBank& bank,int dest,SynthOscillator::FeedbackGain* gain=nullptr) {
      for(int i=0;i<R::kModInputs;++i) if(R::modSource(bank,dest,i)==dest) {
        int scale=bank[dest][i].depth_source;
        if(gain && scale>8) {
          const Output* out=input(scale-1)->source;
          if(!out) return 0.f;
          gain->buffer=out->buffer;
          gain->held=heldControl(out);
        }
        return depthAt(bank,dest,i);
      }
      return 0.f;
    };
    struct ModSignal { const poly_float* buffer; float depth; };
    // Single-cable paths preserve their exact previous math (including the
    // oscillator's conservative wavetable-bin choice); fan-in sums individual
    // signed, bounded contributions and clamps the normalized result.
    int delayed=-1;
    auto modulation=[&](const R::ModBank& bank,int dest,int scratch,bool oscillator_bank=false)->ModSignal {
      const poly_float* samples[R::kModInputs]{};
      float depths[R::kModInputs]{};
      bool control_rate[R::kModInputs]{};
      const poly_float* scales[R::kModInputs]{};
      bool held[R::kModInputs]{};
      bool dynamic=false,feedback=false;
      int count=0;
      for(int i=0;i<R::kModInputs;++i) {
        int source_id=R::modSource(bank,dest,i);
        // The oscillator self source is delayed history within the oscillator,
        // never the current/previous block buffer managed by this router.
        if(oscillator_bank && (source_id==dest || source_id==delayed)) {
          // Match connect() below. A macro at zero must preserve the ordinary
          // external cable path, including oscillator band selection.
          if(source_id>=0 && depthAt(bank,dest,i)!=0.f) feedback=true;
          continue;
        }
        const Output* control=source_id>=R::kSources?input(source_id-R::kSources)->source:nullptr;
        const poly_float* source=control?control->buffer:signal(source_id);
        float depth=depthAt(bank,dest,i);
        if(source && depth!=0.f) {
          int scale=bank[dest][i].depth_source;
          if(scale>8) {
            const Output* gain=input(scale-1)->source;
            if(!gain) continue;
            scales[count]=gain->buffer;
            held[count]=heldControl(gain);
            dynamic=true;
          }
          samples[count]=source; depths[count]=depth;
          control_rate[count]=control && heldControl(control); ++count;
        }
      }
      if(!count) return {nullptr,0.f};
      if(dynamic) {
        // Keep stereo and voice lanes independent. Read held controls only at zero.
        auto* result=scratch_[scratch]->buffer;
        for(int n=0;n<num_samples;++n) {
          poly_float sum=0.f;
          for(int i=0;i<count;++i) {
            poly_float term=utils::clamp(samples[i][control_rate[i]?0:n],-1.f,1.f)*depths[i];
            if(scales[i]) term=term*utils::clamp(scales[i][held[i]?0:n],-1.f,1.f);
            sum+=term;
          }
          result[n]=feedback?sum:utils::clamp(sum,-1.f,1.f);
        }
        return {result,1.f};
      }
      if(feedback) {
        auto* result=scratch_[scratch]->buffer;
        for(int n=0;n<num_samples;++n) {
          poly_float sum=0.f;
          for(int i=0;i<count;++i) sum+=utils::clamp(samples[i][control_rate[i]?0:n],-1.f,1.f)*depths[i];
          result[n]=sum; // clamp once, after delayed feedback is added
        }
        return {result,1.f};
      }
      if(count==1 && !control_rate[0]) return {samples[0],depths[0]};
      if(count==1) {
        auto* result=scratch_[scratch]->buffer;
        for(int n=0;n<num_samples;++n) result[n]=samples[0][0];
        return {result,depths[0]};
      }
      auto* result=scratch_[scratch]->buffer;
      for(int n=0;n<num_samples;++n) {
        poly_float sum=0.f;
        for(int i=0;i<count;++i) sum+=utils::clamp(samples[i][control_rate[i]?0:n],-1.f,1.f)*depths[i];
        result[n]=utils::clamp(sum,-1.f,1.f);
      }
      return {result,1.f};
    };
    uint32_t rendered=0;
    uint32_t consumed[R::kFilters]{};
    auto prepareFilter=[&](int filter,FilterModule::ReturnPass* pass,int stage=0) {
      int offset=pass?5+stage*(1+vita_mod::kFilterParams):0;
      auto cutoff=modulation(plan.cutoff,filter,offset);
      PatchFilterSignals signals{};
      for(int i=0;i<vita_mod::kFilterParams;++i) {
        auto mod=modulation(plan.filter_params[i],filter,offset+i+1);
        signals[i]={mod.buffer,mod.depth};
      }
      auto* batch=instances_->get(R::kGenerators+filter,*batch_);
      if(pass) {
        auto* module=f->returnModule(filter);
        pass->signals=signals;
        module->setPatchCutoff(cutoff.buffer,cutoff.depth*R::kCutoffDepthSemitones);
        module->setPatchParameters(signals,batch);
        module->beginReturn(*pass,batch,num_samples);
      } else {
        batch->return_owner=0;
        f->processPatchFilter(batch,filter,num_samples,cutoff.buffer,cutoff.depth*R::kCutoffDepthSemitones,signals);
      }
    };
    for(int step=0;step<schedule.count;++step) {
      int slot=schedule.order[step];
      auto destinations=plan.destinations(slot);
      if(slot<R::kOscillators && !(plan.modulated_oscillators&(1u<<slot)) && !plan.return_filter[slot]) {
        renderPlain(slot);
      } else if(slot<R::kOscillators) {
        delayed=plan.return_filter[slot]?R::kGenerators+plan.return_filter[slot]-1:-1;
        auto pitch=modulation(plan.pitch,slot,0,true),phase=modulation(plan.phase,slot,1,true);
        auto level=modulation(plan.amplitude,slot,2,true);
        // Skip inactive inputs here too. A skipped dependency may not have rendered yet.
        const bool wave_on=(wave_enabled&(1ull<<slot))!=0;
        const bool spectral_on=(spectral_enabled&(1ull<<slot))!=0;
        auto wave=wave_on?modulation(plan.wave_warp,slot,3,true):ModSignal{};
        auto spectral=spectral_on?modulation(plan.spectral_warp,slot,4,true):ModSignal{};
        // Resolve only the current voice batch. No control buffers survive this render.
        SynthOscillator::FeedbackGains feedback;
        float phaseSelf=selfDepth(plan.phase,slot,&feedback.phase)*R::kPhaseDepthCycles;
        float pitchSelf=selfDepth(plan.pitch,slot,&feedback.pitch)*R::kPitchDepthSemitones;
        float levelSelf=selfDepth(plan.amplitude,slot,&feedback.level);
        float waveSelf=wave_on?selfDepth(plan.wave_warp,slot,&feedback.wave):0.f;
        float spectralSelf=spectral_on?selfDepth(plan.spectral_warp,slot,&feedback.spectral):0.f;

        if(delayed>=0 && (schedule.runs&(1ull<<delayed))) {
          auto* batch=instances_->get(delayed,*batch_);
          auto connect=[&](const R::ModBank& bank,SynthOscillator::FeedbackGain& gain,float amount) {
            for(int i=0;i<R::kModInputs;++i) if(R::modSource(bank,slot,i)==delayed) {
              float depth=depthAt(bank,slot,i)*amount;
              if(depth==0.f) return;
              int scale=bank[slot][i].depth_source;
              if(scale>8) {
                const Output* control=input(scale-1)->source;
                if(!control) return;
                gain.scale=control->buffer;
                gain.fixed=heldControl(control);
              }
              gain.delayed=&batch->delayed_output;
              gain.depth=depth;
              feedback.history=&batch->delayed_output;
            }
          };
          connect(plan.phase,feedback.phase,R::kPhaseDepthCycles);
          connect(plan.pitch,feedback.pitch,R::kPitchDepthSemitones);
          connect(plan.amplitude,feedback.level,1.f);
          if(wave_on) connect(plan.wave_warp,feedback.wave,1.f);
          if(spectral_on) connect(plan.spectral_warp,feedback.spectral,1.f);
          if(feedback.history) {
            const auto path=plan.return_paths[slot];
            auto& loop=*loop_;
            loop.count=0;
            bool reset=false;
            for(int filter:plan.filter_order) {
              const auto bit=R::filterBit(filter);
              if(!(path&bit)) continue;
              int j=loop.count++;
              auto& stage=loop.stages[j];
              stage=FilterModule::ReturnPass{};
              loop.input[j]=(destinations&bit)!=0;
              loop.outputs[j]=consumed[filter]=plan.filter(filter)&path;
              loop.bits[j]=bit;
              auto* state=instances_->get(R::kGenerators+filter,*batch_);
              auto previous=state->last_model;
              prepareFilter(filter,&stage,j);
              bool on=stage.model!=nullptr;
              reset|=state->return_owner!=plan.instances[slot] || previous!=state->last_model ||
                     state->return_path!=path || state->return_edges!=consumed[filter] ||
                     state->return_entry!=(destinations&path) || state->return_on!=on;
              state->return_owner=plan.instances[slot];
              state->return_path=path;
              state->return_edges=consumed[filter];
              state->return_entry=destinations&path;
              state->return_on=on;
            }
            if(reset) batch->delayed_output=0.f;
            batch->delayed_output=batch->delayed_output & ~p->getResetMask(ProducersModule::kReset);
            feedback.context=&loop;
            feedback.tick=&ReturnLoop::tick;
            rendered|=path;
            destinations&=~path;
          }
        }
        auto* dsp=core(slot);
        const bool scaled=feedback.tick || feedback.phase.buffer || feedback.pitch.buffer || feedback.level.buffer || feedback.wave.buffer || feedback.spectral.buffer;
        if(scaled) dsp->setFeedbackGains(feedback);
        dsp->setSampleOutput(p->sampleModulationOutput((plan.second_sampler_mask&(1ull<<slot))!=0));
        p->processPatchOscillator(dsp,slot,num_samples,pitch.buffer,pitch.depth*R::kPitchDepthSemitones,
          phase.buffer,phase.depth*R::kPhaseDepthCycles,level.buffer,level.depth,phaseSelf,
          pitchSelf,levelSelf,wave.buffer,wave.depth,spectral.buffer,spectral.depth,waveSelf,spectralSelf);
        if(scaled) dsp->setFeedbackGains({});
      } else if(slot>=R::kGenerators) {
        int filter=slot-R::kGenerators;
        destinations&=~consumed[filter];
        if(!(rendered&R::filterBit(filter))) prepareFilter(filter,nullptr);
      }
      if(destinations) f->routePatchSignal(destinations,signal(slot),num_samples);
    }
  }
 private:
  const vita_mod::AudioPlan* routing_;
  VoiceInstances* instances_;
  const int* batch_;
  ProducersModule* producers_=nullptr;
  FiltersModule* filters_=nullptr;
  // Like Vital's existing output buffers, these are overwritten for each SIMD
  // voice batch, before use. No voice history is stored in scratch.
  struct ReturnLoop {
    static constexpr int capacity=vita_mod::AudioPlan::kFilters;
    FilterModule::ReturnPass stages[capacity];
    int count=0;
    bool input[capacity]{};
    uint32_t outputs[capacity]{},bits[capacity]{};
    static poly_float tick(void* ctx,int n,poly_float audio) {
      auto& loop=*static_cast<ReturnLoop*>(ctx);
      poly_float sums[capacity];
      for(int i=0;i<loop.count;++i) sums[i]=loop.input[i]?audio:poly_float(0.f);
      poly_float value=0.f;
      for(int i=0;i<loop.count;++i) {
        value=FilterModule::ReturnPass::tick(&loop.stages[i],n,sums[i]);
        for(int j=i+1;j<loop.count;++j)
          if(loop.outputs[i]&loop.bits[j]) sums[j]+=value;
      }
      return value; // the terminal filter is last in topological order
    }
  };
  std::shared_ptr<ReturnLoop> loop_=std::make_shared<ReturnLoop>();
  std::array<std::shared_ptr<Output>,5+vita_mod::AudioPlan::kFilters*(1+vita_mod::kFilterParams)> scratch_;
};
}
