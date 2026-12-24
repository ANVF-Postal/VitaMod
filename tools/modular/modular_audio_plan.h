// VitaMod contributors. GPL-3.0-or-later.
#pragma once
#include "control_source_catalog.h"
#include <array>
#include <atomic>
#include <cmath>

namespace vita_mod {
enum class FilterParam { Resonance, Drive, Blend, BlendTranspose, Keytrack, Mix, FormantX,
                         FormantY, FormantTranspose, FormantResonance, FormantSpread, Count };
constexpr int kFilterParams=int(FilterParam::Count);
inline const char* filterParamKey(int n) {
  static const char* keys[]={"resonance","drive","blend","blend_transpose","keytrack","mix",
    "formant_x","formant_y","formant_transpose","formant_resonance","formant_spread"};
  return keys[n];
}
inline int filterParamIndex(const std::string& key) {
  for(int i=0;i<kFilterParams;++i) if(key==filterParamKey(i)) return i;
  return -1;
}

// Bounded voice graph. Stable source IDs: 0..7 oscillators, 8 sampler,
// 9..12 filters. All routes and modulation banks are published coherently.
struct AudioPlan {
  static constexpr int kOscillators=8, kGenerators=9, kFilters=4, kSources=kGenerators+kFilters;
  static constexpr int kMaskBits=kFilters+2, kModInputs=4, kAllSources=kSources+kControlSources;
  static constexpr uint8_t filterBit(int slot) { return uint8_t(1u<<slot); }
  static constexpr uint8_t kFilter1=1, kFilter2=2, kEffects=1u<<kFilters, kMaster=1u<<(kFilters+1);
  static constexpr uint64_t kExplicit=uint64_t(1)<<63;
  static constexpr uint64_t kMask=(uint64_t(1)<<kMaskBits)-1;
  static constexpr float kPitchDepthSemitones=12.f, kPhaseDepthCycles=0.5f, kCutoffDepthSemitones=48.f;
  using ModBank=std::array<uint64_t,4*kModInputs>;
  uint64_t generators=0,filters=0,control_mask=0;
  ModBank amplitude{},pitch{},phase{},cutoff{},wave_warp{},spectral_warp{};
  std::array<ModBank,kFilterParams> filter_params{};
  static int modSource(const ModBank& words,int dest,int lane=0) {
    return int((words[lane*4+dest/2]>>((dest%2)*32))&63u)-1;
  }
  static float modDepth(const ModBank& words,int dest,int lane=0) {
    if(modSource(words,dest,lane)<0) return 0.f;
    return (float((words[lane*4+dest/2]>>((dest%2)*32+6))&4095u)-2047.f)/2047.f;
  }
  static void setMod(ModBank& words,int dest,int source,float depth,int lane=0) {
    uint64_t slot=uint64_t(source+1)|(uint64_t(std::lround(depth*2047.f)+2047)<<6);
    int shift=(dest%2)*32,word=lane*4+dest/2;
    words[word]=(words[word]&~(uint64_t(0xffffffffu)<<shift))|(slot<<shift);
  }
  static bool addMod(ModBank& words,int dest,int source,float depth) {
    for(int lane=0;lane<kModInputs;++lane) if(modSource(words,dest,lane)<0) {
      setMod(words,dest,source,depth,lane); return true;
    }
    return false;
  }
  static float selfDepth(const ModBank& bank,int dest) {
    for(int i=0;i<kModInputs;++i) if(modSource(bank,dest,i)==dest) return modDepth(bank,dest,i);
    return 0.f;
  }
  float selfPhaseDepth(int dest) const { return selfDepth(phase,dest); }
  float selfPitchDepth(int dest) const { return selfDepth(pitch,dest); }
  float selfLevelDepth(int dest) const { return selfDepth(amplitude,dest); }
  int pitchSource(int dest) const { return modSource(pitch,dest); }
  int phaseSource(int dest) const { return modSource(phase,dest); }
  float pitchDepth(int dest) const { return modDepth(pitch,dest); }
  float phaseDepth(int dest) const { return modDepth(phase,dest); }
  int amplitudeSource(int dest) const { return modSource(amplitude,dest); }
  float amplitudeDepth(int dest) const { return modDepth(amplitude,dest); }
  void setAmplitude(int dest,int source,float depth) { setMod(amplitude,dest,source,depth); }
  bool explicitRouting() const { return (generators & kExplicit)!=0; }
  uint8_t generator(int slot) const { return uint8_t((generators>>(slot*kMaskBits))&kMask); }
  uint8_t filter(int slot) const { return uint8_t((filters>>(slot*kMaskBits))&kMask); }
  uint8_t destinations(int slot) const { return slot<kGenerators ? generator(slot):filter(slot-kGenerators); }
  int order(int step) const { return int((filters>>(kFilters*kMaskBits+step*2))&3); }
  bool operator==(const AudioPlan& b) const { return generators==b.generators && filters==b.filters && control_mask==b.control_mask &&
    amplitude==b.amplitude && pitch==b.pitch && phase==b.phase && cutoff==b.cutoff && wave_warp==b.wave_warp && spectral_warp==b.spectral_warp && filter_params==b.filter_params; }

  static uint16_t modDependencies(const ModBank& bank,int dest) {
    uint16_t result=0;
    for(int lane=0;lane<kModInputs;++lane) {
      int source=modSource(bank,dest,lane);
      // Match the router's zero-depth bypass, including quantized zero.
      // Keep the cable in the bank and in authoring-time cycle checks.
      if(source>=0 && source<kSources && modDepth(bank,dest,lane)!=0.f) result|=uint16_t(1u<<source);
    }
    return result;
  }
  // Both signal routes and parameter modulation are dependencies.
  std::array<uint16_t,kSources> dependencies(uint16_t wave_enabled=0xffu,
                                             uint16_t spectral_enabled=0xffu) const {
    std::array<uint16_t,kSources> deps{};
    for(int i=0;i<kOscillators;++i)
    {
      // The authoring graph validates every cable. At render time a disabled
      // warp consumes no signal and cannot close a loop with native FM/RM.
      const uint16_t bit=uint16_t(1u<<i);
      uint16_t inputs=modDependencies(amplitude,i)|modDependencies(pitch,i)|modDependencies(phase,i);
      if(wave_enabled&bit) inputs|=modDependencies(wave_warp,i);
      if(spectral_enabled&bit) inputs|=modDependencies(spectral_warp,i);
      deps[i]=inputs&~bit; // all five self inputs use local history
    }
    for(int i=0;i<kFilters;++i) {
      auto& d=deps[kGenerators+i];
      d=modDependencies(cutoff,i);
      for(const auto& bank:filter_params) d|=modDependencies(bank,i);
      for(int s=0;s<kSources;++s)
        if(destinations(s)&filterBit(i)) d|=uint16_t(1u<<s);
    }
    return deps;
  }
};

struct VoiceSchedule {
  std::array<int,AudioPlan::kSources> order{};
  uint16_t runs=0;
  int count=0;
  // Inactive sources are known zero. Any cycle (including old FM/RM
  // dependencies) and downstream dependent nodes remain silent, never stale.
  static VoiceSchedule build(const std::array<uint16_t,AudioPlan::kSources>& deps,uint16_t active) {
    VoiceSchedule plan;
    uint16_t resolved=uint16_t(~active);
    for(int pass=0;pass<AudioPlan::kSources;++pass) {
      bool progress=false;
      for(int i=0;i<AudioPlan::kSources;++i) {
        auto bit=uint16_t(1u<<i);
        if((resolved&bit) || (deps[i]&~resolved)) continue;
        plan.order[plan.count++]=i; plan.runs|=bit; resolved|=bit; progress=true;
      }
      if(!progress) break;
    }
    return plan;
  }
};

// Seqlock on fixed atomic words, no waits or allocations on the audio thread.
class AudioPlanExchange {
  std::atomic<uint64_t> sequence_{0},generators_{0},filters_{0},control_mask_{0};
  using AtomicBank=std::array<std::atomic<uint64_t>,4*AudioPlan::kModInputs>;
  AtomicBank amplitude_{},pitch_{},phase_{},cutoff_{},wave_warp_{},spectral_warp_{};
  std::array<AtomicBank,kFilterParams> filter_params_{};
  static void write(AtomicBank& to,const AudioPlan::ModBank& from) {
    for(size_t i=0;i<from.size();++i) to[i].store(from[i]);
  }
  static void read(const AtomicBank& from,AudioPlan::ModBank& to) {
    for(size_t i=0;i<to.size();++i) to[i]=from[i].load();
  }
 public:
  AudioPlanExchange() {
    AudioPlan empty; write(amplitude_,empty.amplitude); write(pitch_,empty.pitch);
    write(phase_,empty.phase); write(cutoff_,empty.cutoff); write(wave_warp_,empty.wave_warp); write(spectral_warp_,empty.spectral_warp);
    for(int i=0;i<kFilterParams;++i) write(filter_params_[i],empty.filter_params[i]);
  }
  void publish(const AudioPlan& plan) {
    sequence_.fetch_add(1); generators_.store(plan.generators); filters_.store(plan.filters); control_mask_.store(plan.control_mask);
    write(amplitude_,plan.amplitude); write(pitch_,plan.pitch); write(phase_,plan.phase); write(cutoff_,plan.cutoff); write(wave_warp_,plan.wave_warp); write(spectral_warp_,plan.spectral_warp);
    for(int i=0;i<kFilterParams;++i) write(filter_params_[i],plan.filter_params[i]);
    sequence_.fetch_add(1);
  }
  bool tryRead(AudioPlan& plan) const {
    auto before=sequence_.load(); if(before&1u) return false;
    AudioPlan next; next.generators=generators_.load(); next.filters=filters_.load(); next.control_mask=control_mask_.load();
    read(amplitude_,next.amplitude); read(pitch_,next.pitch); read(phase_,next.phase); read(cutoff_,next.cutoff); read(wave_warp_,next.wave_warp); read(spectral_warp_,next.spectral_warp);
    for(int i=0;i<kFilterParams;++i) read(filter_params_[i],next.filter_params[i]);
    if(before!=sequence_.load()) return false;
    plan=next; return true;
  }
};
static_assert(ATOMIC_LLONG_LOCK_FREE==2,"Audio plan requires lock-free 64-bit atomics");
static_assert(AudioPlan::kGenerators*AudioPlan::kMaskBits<63,"Generator plan exceeds word");
static_assert(AudioPlan::kAllSources<63,"Source ID exceeds packed modulation slot");

inline bool compileAudioPlan(const GraphState& state, AudioPlan& result) {
  PatchGraph validated;
  if (!validated.load(state)) return false;
  struct Binding { int source=-1; uint8_t destination=0; std::string input,output,amplitude,pitch,phase,cutoff,wave_warp,spectral_warp; std::set<std::string> filter_params; bool control=false; };
  std::map<ModuleId,Binding> bindings;
  std::set<int> used_sources;
  std::set<uint8_t> used_destinations;
  ModuleId master=0,fx=0;
  for(const auto& m:state.modules) {
    Binding b;
    if(m.kind==Kind::Oscillator && m.scope==Scope::Voice) {
      for(int i=0;i<AudioPlan::kOscillators;++i) if(m.host_binding=="osc_"+std::to_string(i+1)) b.source=i;
      if(b.source<0) return false;
    } else if(m.kind==Kind::Sampler && m.scope==Scope::Voice && m.host_binding=="sample")
      b.source=AudioPlan::kOscillators;
    else if(m.kind==Kind::Filter && m.scope==Scope::Voice) {
      for(int i=0;i<AudioPlan::kFilters;++i) if(m.host_binding=="filter_"+std::to_string(i+1)) {
        b.source=AudioPlan::kGenerators+i; b.destination=AudioPlan::filterBit(i);
      }
      if(b.source<0) return false;
    } else if(isControlSourceModule(m)) {
      b.source=AudioPlan::kSources+controlSourceIndex(m.host_binding); b.control=true;
    } else if(m.kind==Kind::Master && m.scope==Scope::Global && !master) {
      master=m.id; b.destination=AudioPlan::kMaster;
    } else if(m.kind==Kind::FxLane && m.scope==Scope::Global && !fx) {
      fx=m.id; b.destination=AudioPlan::kEffects;
    } else return false;
    for(const auto& p:m.ports) {
      if(p.kind==PortKind::AudioIn) {
        if(!b.input.empty()) return false;
        b.input=p.key;
      } else if(p.kind==PortKind::AudioOut || (b.control && p.kind==PortKind::ControlOut)) {
        if(!b.output.empty()) return false;
        b.output=p.key;
      } else if(p.kind==PortKind::Parameter && p.audio_rate) {
        if(m.kind==Kind::Oscillator) {
          if(p.key=="level") b.amplitude=p.key;
          if(p.key=="pitch") b.pitch=p.key;
          if(p.key=="phase") b.phase=p.key;
          if(p.key=="wave_warp") b.wave_warp=p.key;
          if(p.key=="spectral_warp") b.spectral_warp=p.key;
        }
        if(m.kind==Kind::Filter) {
          if(p.key=="cutoff") b.cutoff=p.key;
          if(filterParamIndex(p.key)>=0) b.filter_params.insert(p.key);
        }
      }
    }
    if((b.source>=0 || m.id==fx)!=!b.output.empty() || (b.destination!=0)!=!b.input.empty()) return false;
    if(b.source>=0 && !used_sources.insert(b.source).second) return false;
    if(b.destination && !used_destinations.insert(b.destination).second) return false;
    bindings.emplace(m.id,b);
  }
  if(!master) return false;
  AudioPlan next; next.generators=AudioPlan::kExplicit;
  bool fx_to_master=false;
  for(const auto& cable:state.cables) {
    const auto& a=bindings.at(cable.from.module);
    const auto& b=bindings.at(cable.to.module);
    AudioPlan::ModBank* modulation=nullptr;
    int dest=b.source;
    if(!b.amplitude.empty() && cable.to.port==b.amplitude) modulation=&next.amplitude;
    else if(!b.pitch.empty() && cable.to.port==b.pitch) modulation=&next.pitch;
    else if(!b.phase.empty() && cable.to.port==b.phase) modulation=&next.phase;
    else if(!b.wave_warp.empty() && cable.to.port==b.wave_warp) modulation=&next.wave_warp;
    else if(!b.spectral_warp.empty() && cable.to.port==b.spectral_warp) modulation=&next.spectral_warp;
    else if(!b.cutoff.empty() && cable.to.port==b.cutoff) {modulation=&next.cutoff;dest-=AudioPlan::kGenerators;}
    else if(b.filter_params.count(cable.to.port)) { modulation=&next.filter_params[filterParamIndex(cable.to.port)]; dest-=AudioPlan::kGenerators; }
    if(modulation) {
      if(a.source<0 || a.source>=AudioPlan::kAllSources || dest<0 || dest>=AudioPlan::kOscillators ||
         cable.from.port!=a.output || a.output.empty() ||
         !AudioPlan::addMod(*modulation,dest,a.source,cable.amount)) return false;
      if(a.control) next.control_mask|=uint64_t(1)<<(a.source-AudioPlan::kSources);
      continue;
    }
    if(a.control) return false;
    if(cable.from.port!=a.output || cable.to.port!=b.input || a.output.empty() || b.input.empty() || cable.amount!=1.f) return false;
    if(cable.from.module==fx) {
      if(cable.to.module!=master) return false;
      fx_to_master=true; continue;
    }
    if(a.source<0 || !b.destination) return false;
    if(a.source<AudioPlan::kGenerators) next.generators|=uint64_t(b.destination)<<(a.source*AudioPlan::kMaskBits);
    else next.filters|=uint64_t(b.destination)<<((a.source-AudioPlan::kGenerators)*AudioPlan::kMaskBits);
  }
  if(fx && !fx_to_master) return false;
  // Retain old filter-only order accessor for the graph regression tests.
  std::array<int,AudioPlan::kFilters> indegree{};
  std::array<bool,AudioPlan::kFilters> done{};
  for(int i=0;i<AudioPlan::kFilters;++i)
    for(int j=0;j<AudioPlan::kFilters;++j) if(next.filter(i)&AudioPlan::filterBit(j)) ++indegree[j];
  for(int step=0;step<AudioPlan::kFilters;++step) {
    int i=0;
    for(;i<AudioPlan::kFilters;++i) if(!done[i] && !indegree[i]) break;
    if(i==AudioPlan::kFilters) return false;
    done[i]=true;
    next.filters|=uint64_t(i)<<(AudioPlan::kFilters*AudioPlan::kMaskBits+step*2);
    for(int j=0;j<AudioPlan::kFilters;++j) if(next.filter(i)&AudioPlan::filterBit(j)) --indegree[j];
  }
  if(VoiceSchedule::build(next.dependencies(),uint16_t((1u<<AudioPlan::kSources)-1)).count!=AudioPlan::kSources) return false;
  result=next; return true;
}
} // namespace vita_mod
