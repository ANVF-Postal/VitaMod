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
    p->preparePatch(num_samples);
    f->preparePatch(num_samples);
    uint64_t wave_enabled=0,spectral_enabled=0;
    for(int i=0;i<R::kOscillators;++i) {
      if(!plan.instances[i]) continue;
      if(p->patchWarpEnabled(i,false)) wave_enabled|=uint64_t(1ull<<i);
      if(p->patchWarpEnabled(i,true)) spectral_enabled|=uint64_t(1ull<<i);
    }
    auto deps=plan.renderDependencies(wave_enabled,spectral_enabled);
    uint64_t active=uint64_t(1ull<<R::kOscillators);
    // Do not render a filter with no consumer. A filter used solely as a
    // modulation source still runs, even if it has no ordinary audio route.
    uint64_t referenced=0;
    for(auto d:deps) referenced|=d;
    for(int i=R::kGenerators;i<R::kSources;++i)
      if(plan.destinations(i) || (referenced&(1ull<<i))) active|=uint64_t(1ull<<i);
    for(int i=0;i<R::kOscillators;++i) if(core(i) && p->patchOscillatorActive(i)) {
      active|=uint64_t(1ull<<i);
      deps[i]|=p->patchLegacyDependencies(i);
    }
    auto schedule=vita_mod::VoiceSchedule::build(deps,active);
    for(int i=0;i<R::kOscillators;++i)
      if((i<3 || plan.instances[i]) && !(schedule.runs&(1ull<<i)))
        p->silencePatchOscillator(core(i),i,num_samples);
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
    auto modulation=[&](const R::ModBank& bank,int dest,int scratch,bool oscillator_bank=false)->ModSignal {
      const poly_float* samples[R::kModInputs]{};
      float depths[R::kModInputs]{};
      bool control_rate[R::kModInputs]{};
      const poly_float* scales[R::kModInputs]{};
      bool held[R::kModInputs]{};
      bool dynamic=false;
      int count=0;
      for(int i=0;i<R::kModInputs;++i) {
        int source_id=R::modSource(bank,dest,i);
        // The oscillator self source is delayed history within the oscillator,
        // never the current/previous block buffer managed by this router.
        if(oscillator_bank && source_id==dest) continue;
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
      const bool feedback=oscillator_bank && selfDepth(bank,dest)!=0.f;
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
    for(int step=0;step<schedule.count;++step) {
      int slot=schedule.order[step];
      if(slot<R::kOscillators) {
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
        auto* dsp=core(slot);
        const bool scaled=feedback.phase.buffer || feedback.pitch.buffer || feedback.level.buffer || feedback.wave.buffer || feedback.spectral.buffer;
        if(scaled) dsp->setFeedbackGains(feedback);
        p->processPatchOscillator(dsp,slot,num_samples,pitch.buffer,pitch.depth*R::kPitchDepthSemitones,
          phase.buffer,phase.depth*R::kPhaseDepthCycles,level.buffer,level.depth,phaseSelf,
          pitchSelf,levelSelf,wave.buffer,wave.depth,spectral.buffer,spectral.depth,waveSelf,spectralSelf);
        if(scaled) dsp->setFeedbackGains({});
      } else if(slot>=R::kGenerators) {
        int filter=slot-R::kGenerators;
        auto cutoff=modulation(plan.cutoff,filter,0);
        PatchFilterSignals signals{};
        for(int i=0;i<vita_mod::kFilterParams;++i) {
          auto mod=modulation(plan.filter_params[i],filter,i+1);
          signals[i]={mod.buffer,mod.depth};
        }
        f->processPatchFilter(instances_->get(slot,*batch_),filter,num_samples,cutoff.buffer,cutoff.depth*R::kCutoffDepthSemitones,signals);
      }
      f->routePatchSignal(plan.destinations(slot),signal(slot),num_samples);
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
  std::array<std::shared_ptr<Output>,1+vita_mod::kFilterParams> scratch_;
};
}
