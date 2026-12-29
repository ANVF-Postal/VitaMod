// VitaMod contributors. GPL-3.0-or-later.
#pragma once
#include "control_source_catalog.h"
#include "voice_capacity.h"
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

// Stable module IDs and parameter names are resolved on the authoring
// thread. Only indices into the prepared voice pool reach the callback.
struct AudioPlan {
  static constexpr int kOscillators=kOscillatorCapacity,kGenerators=kOscillators+2,
                       kFilters=kFilterCapacity,kSources=kGenerators+kFilters;
  static constexpr int kModInputs=4,kAllSources=kSources+kControlSources;
  static_assert(kSources<64 && kFilters<=30 && kAllSources<255 && kControlSources<=64,"Voice pool exceeds resource budget");
  static constexpr uint32_t filterBit(int slot) { return uint32_t(1ull<<slot); }
  static constexpr uint32_t kFilter1=1,kFilter2=2,kEffects=1ull<<kFilters,kMaster=1ull<<(kFilters+1);
  static constexpr float kPitchDepthSemitones=12.f,kPhaseDepthCycles=0.5f,kCutoffDepthSemitones=48.f;
  struct Input {
    int16_t depth=0;
    uint8_t source=0; // one based, zero is unconnected
    uint8_t depth_source=0;
    bool operator==(const Input& b) const { return depth==b.depth && source==b.source && depth_source==b.depth_source; }
  };
  using ModBank=std::array<std::array<Input,kModInputs>,(kOscillators>kFilters?kOscillators:kFilters)>;
  // One-based direct return pairing, independent of authoring order.
  std::array<uint8_t,kOscillators> return_filter{};
  std::array<uint32_t,kOscillators> return_paths{};
  uint64_t second_sampler_mask=0;
  bool explicit_graph=false;
  // Derived on publication. Keep the ordinary slot order for identical sums.
  bool direct_only=false;
  uint8_t oscillator_count=0;
  std::array<uint8_t,kOscillators> oscillator_slots{};
  uint32_t modulated_oscillators=0;
  std::array<uint32_t,kSources> routes{};
  std::array<uint8_t,kFilters> filter_order{};
  std::array<ModuleId,kAllSources> instances{};
  uint64_t control_mask=0;
  ModBank amplitude{},pitch{},phase{},cutoff{},wave_warp{},spectral_warp{};
  std::array<ModBank,kFilterParams> filter_params{};
  static int modSource(const ModBank& bank,int dest,int lane=0) {
    return int(bank[dest][lane].source)-1;
  }
  static float modDepth(const ModBank& bank,int dest,int lane=0) {
    return bank[dest][lane].depth/2047.f;
  }
  static void setMod(ModBank& bank,int dest,int source,float depth,int lane=0) {
    auto& input=bank[dest][lane];
    input.depth_source=0;
    input.depth=int16_t(std::lround(depth*2047.f));
    input.source=uint8_t(source+1);
  }
  static bool addMod(ModBank& words,int dest,int source,float depth,int scale=0) {
    for(int lane=0;lane<kModInputs;++lane) if(modSource(words,dest,lane)<0) {
      setMod(words,dest,source,depth,lane); words[dest][lane].depth_source=uint8_t(scale); return true;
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
  bool explicitRouting() const { return explicit_graph; }
  uint32_t generator(int slot) const { return routes[slot]; }
  uint32_t filter(int slot) const { return routes[kGenerators+slot]; }
  uint32_t destinations(int slot) const { return routes[slot]; }
  int order(int step) const { return filter_order[step]; }
  bool operator==(const AudioPlan& b) const {
    return second_sampler_mask==b.second_sampler_mask && return_paths==b.return_paths && return_filter==b.return_filter && explicit_graph==b.explicit_graph && routes==b.routes && instances==b.instances &&
      filter_order==b.filter_order && control_mask==b.control_mask &&
    amplitude==b.amplitude && pitch==b.pitch && phase==b.phase && cutoff==b.cutoff && wave_warp==b.wave_warp && spectral_warp==b.spectral_warp && filter_params==b.filter_params; }

  static uint64_t modDependencies(const ModBank& bank,int dest) {
    uint64_t result=0;
    for(int lane=0;lane<kModInputs;++lane) {
      int source=modSource(bank,dest,lane);
      // Match the router's zero-depth bypass, including quantized zero.
      // Keep the cable in the bank and in authoring-time cycle checks.
      if(source>=0 && source<kSources && modDepth(bank,dest,lane)!=0.f) result|=uint64_t(1ull<<source);
    }
    return result;
  }
  // Precompute the fixed part once per edit. Native warp mode switches
  // still take effect in the current block without rebuilding the graph.
  std::array<uint64_t,kSources> fixed_dependencies{};
  std::array<uint64_t,kSources> renderDependencies(uint64_t wave,uint64_t spectral) const {
    auto deps=fixed_dependencies;
    for(int i=0;i<kOscillators;++i) {
      if(!instances[i]) continue;
      auto bit=1ull<<i;
      if(wave&bit) deps[i]|=modDependencies(wave_warp,i)&~bit;
      if(spectral&bit) deps[i]|=modDependencies(spectral_warp,i)&~bit;
    }
    for(int i=0;i<kOscillators;++i) if(return_filter[i])
      deps[i]&=~(1ull<<(kGenerators+return_filter[i]-1));
    return deps;
  }
  // Follow live consumers backwards. A paired filter runs inside the
  // oscillator, so its edge exists here but not in the topological sort.
  uint64_t audibleSources(const std::array<uint64_t,kSources>& deps,uint64_t active) const {
    uint64_t needed=0;
    for(int i=0;i<kSources;++i)
      if(routes[i]&(kEffects|kMaster)) needed|=1ull<<i;
    needed&=active;
    uint64_t pending=needed;
    while(pending) {
      for(int i=0;i<kSources && pending;++i) {
        const auto bit=1ull<<i;
        if(!(pending&bit)) continue;
        pending&=~bit;
        uint64_t inputs=deps[i];
        if(i<kOscillators && return_filter[i])
          inputs|=1ull<<(kGenerators+return_filter[i]-1);
        pending|=inputs&active&~needed;
        needed|=inputs&active;
      }
    }
    return needed;
  }
  // Both signal routes and parameter modulation are dependencies.
  std::array<uint64_t,kSources> dependencies(uint64_t wave_enabled=~0ull,
                                             uint64_t spectral_enabled=~0ull) const {
    std::array<uint64_t,kSources> deps{};
    for(int i=0;i<kOscillators;++i)
    {
      // The authoring graph validates every cable. At render time a disabled
      // warp consumes no signal and cannot close a loop with native FM/RM.
      const uint64_t bit=uint64_t(1ull<<i);
      uint64_t inputs=modDependencies(amplitude,i)|modDependencies(pitch,i)|modDependencies(phase,i);
      if(wave_enabled&bit) inputs|=modDependencies(wave_warp,i);
      if(spectral_enabled&bit) inputs|=modDependencies(spectral_warp,i);
      deps[i]=inputs&~bit; // all five self inputs use local history
    }
    for(int i=0;i<kFilters;++i) {
      auto& d=deps[kGenerators+i];
      d=modDependencies(cutoff,i);
      for(const auto& bank:filter_params) d|=modDependencies(bank,i);
      for(int s=0;s<kSources;++s)
        if(destinations(s)&filterBit(i)) d|=uint64_t(1ull<<s);
    }
    // The oscillator renders the paired filter in its inner loop. All other
    // inputs to that filter must therefore be available before the oscillator.
    for(int i=0;i<kOscillators;++i) if(return_filter[i]) {
      deps[i]&=~(1ull<<(kGenerators+return_filter[i]-1));
      const uint64_t internal=(uint64_t(return_paths[i])<<kGenerators)|(1ull<<i);
      for(int f=0;f<kFilters;++f) if(return_paths[i]&filterBit(f))
        deps[i]|=deps[kGenerators+f]&~internal;
    }
    return deps;
  }
};

struct VoiceSchedule {
  std::array<int,AudioPlan::kSources> order{};
  uint64_t runs=0;
  int count=0;
  // Inactive sources are known zero. Any cycle (including old FM/RM
  // dependencies) and downstream dependent nodes remain silent, never stale.
  static VoiceSchedule build(const std::array<uint64_t,AudioPlan::kSources>& deps,uint64_t active) {
    VoiceSchedule plan;
    uint64_t resolved=uint64_t(~active);
    for(int pass=0;pass<AudioPlan::kSources;++pass) {
      bool progress=false;
      for(int i=0;i<AudioPlan::kSources;++i) {
        auto bit=uint64_t(1ull<<i);
        if((resolved&bit) || (deps[i]&~resolved)) continue;
        plan.order[plan.count++]=i; plan.runs|=bit; resolved|=bit; progress=true;
      }
      if(!progress) break;
    }
    return plan;
  }
};

// Three preallocated snapshots. SynthBase serializes all publishers under
// modular_graph_lock_. One render thread consumes the latest complete edit.
// Only the middle slot is exchanged. Skipped edits are safe to reuse, and
// an unchanged block costs one atomic load with no plan copy.
class AudioPlanExchange {
  enum : unsigned { kDirty=4, kIndex=3 };
  std::array<AudioPlan,3> buffers_{};
  unsigned writer_=0,reader_=1;
  std::atomic<unsigned> middle_{2};
 public:
  void publish(const AudioPlan& plan) {
    buffers_[writer_]=plan;
    writer_=middle_.exchange(writer_|kDirty,std::memory_order_acq_rel)&kIndex;
  }
  bool tryRead(AudioPlan& plan) {
    if(!(middle_.load(std::memory_order_acquire)&kDirty)) return false;
    reader_=middle_.exchange(reader_,std::memory_order_acq_rel)&kIndex;
    plan=buffers_[reader_];
    return true;
  }
};
static_assert(ATOMIC_INT_LOCK_FREE==2,"Plan publication requires lock-free indices");
static_assert(sizeof(AudioPlan)<=8192,"Review the real-time plan memory budget");

inline bool compileAudioPlan(const GraphState& state, AudioPlan& result) {
  PatchGraph validated;
  if (!validated.load(state)) return false;
  struct Binding { int source=-1; uint32_t destination=0; std::string input,output,amplitude,pitch,phase,cutoff,wave_warp,spectral_warp; std::set<std::string> filter_params; bool control=false; };
  std::map<ModuleId,Binding> bindings;
  std::set<int> used_sources;
  std::set<uint32_t> used_destinations;
  ModuleId master=0,fx=0;
  int voice_count=0;
  for(const auto& m:state.modules) {
    if((m.kind==Kind::Oscillator || m.kind==Kind::Filter) && ++voice_count>kVoiceBudget) return false;
    Binding b;
    if(m.kind==Kind::Oscillator && m.scope==Scope::Voice) {
      for(int i=0;i<AudioPlan::kOscillators;++i) if(m.host_binding=="osc_"+std::to_string(i+1)) b.source=i;
      if(b.source<0) return false;
    } else if(m.kind==Kind::Sampler && m.scope==Scope::Voice && m.host_binding=="sample")
      b.source=AudioPlan::kOscillators;
    else if(m.kind==Kind::Sampler && m.scope==Scope::Voice && m.host_binding=="smp2")
      b.source=AudioPlan::kOscillators+1;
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
  AudioPlan next; next.explicit_graph=true;
  for(const auto& binding:bindings)
    if(binding.second.source>=0) next.instances[binding.second.source]=binding.first;
  for(const auto& m:state.modules) if(m.sample_source &&
      m.sample_source==next.instances[AudioPlan::kOscillators+1])
    next.second_sampler_mask|=1ull<<bindings.at(m.id).source;
  next.direct_only=true;
  for(int slot=0;slot<AudioPlan::kOscillators;++slot)
    if(next.instances[slot]) next.oscillator_slots[next.oscillator_count++]=uint8_t(slot);
  bool fx_to_master=false;
  for(const auto& cable:state.cables) {
    if(cable.depth_source<0 || cable.depth_source>kControlSources) return false;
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
      next.direct_only=false;
      if(dest>=0 && dest<AudioPlan::kOscillators && b.source<AudioPlan::kOscillators)
        next.modulated_oscillators|=1u<<dest;
      if(a.source<0 || a.source>=AudioPlan::kAllSources || dest<0 || dest>=int(modulation->size()) ||
         cable.from.port!=a.output || a.output.empty() ||
         !AudioPlan::addMod(*modulation,dest,a.source,cable.amount,cable.depth_source)) return false;
      if(cable.depth_source) next.control_mask|=uint64_t(1)<<(cable.depth_source-1);
      if(a.control) next.control_mask|=uint64_t(1)<<(a.source-AudioPlan::kSources);
      continue;
    }
    if(a.control || cable.depth_source) return false;
    if(cable.from.port!=a.output || cable.to.port!=b.input || a.output.empty() || b.input.empty() || cable.amount!=1.f) return false;
    if(cable.from.module==fx) {
      if(cable.to.module!=master) return false;
      fx_to_master=true; continue;
    }
    if(a.source<0 || !b.destination) return false;
    if(a.source>=AudioPlan::kGenerators || (b.destination&(AudioPlan::kEffects-1u)))
      next.direct_only=false;
    next.routes[a.source]|=b.destination;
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
    next.filter_order[step]=uint8_t(i);
    for(int j=0;j<AudioPlan::kFilters;++j) if(next.filter(i)&AudioPlan::filterBit(j)) --indegree[j];
  }
  // Collapse each carrier and the audio DAG leading to its return into
  // a sample loop. Keep external audio and parameter inputs block scheduled.
  using R=AudioPlan;
  uint32_t owned=0;
  for(const auto& c:state.cables) {
    int source=bindings.at(c.from.module).source;
    int dest=bindings.at(c.to.module).source;
    if(source<R::kGenerators || source>=R::kSources || dest<0 || dest>=R::kOscillators) continue;
    int last=source-R::kGenerators;
    if(next.return_filter[dest]==last+1) continue;
    uint32_t forward=next.routes[dest]&(R::kEffects-1u);
    for(auto f:next.filter_order) if(forward&R::filterBit(f)) forward|=next.filter(f);
    if(!(forward&R::filterBit(last))) continue;
    uint32_t path=R::filterBit(last);
    for(int j=R::kFilters-1;j>=0;--j) {
      int f=next.order(j);
      if(next.filter(f)&path) path|=R::filterBit(f);
    }
    path&=forward;
    if((owned&path) || next.return_filter[dest]) return false;
    // Internal parameter dependencies would be instantaneous. Only the
    // terminal filter may drive a delayed oscillator input.
    for(const auto& edge:state.cables) {
      if(edge.to.port=="in") continue;
      int a=bindings.at(edge.from.module).source,b=bindings.at(edge.to.module).source;
      auto inside=[&](int i){return i>=R::kGenerators && i<R::kSources && (path&R::filterBit(i-R::kGenerators));};
      if((a==dest || inside(a)) && inside(b)) return false;
    }
    owned|=path;
    next.return_paths[dest]=path;
    next.return_filter[dest]=uint8_t(last+1);
  }
  if(VoiceSchedule::build(next.dependencies(),uint64_t((1ull<<AudioPlan::kSources)-1)).count!=AudioPlan::kSources) return false;
  next.fixed_dependencies=next.dependencies(0,0);
  result=next; return true;
}
} // namespace vita_mod
