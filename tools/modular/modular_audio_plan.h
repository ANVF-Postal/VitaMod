// VitaMod contributors. GPL-3.0-or-later.
#pragma once
#include "modular_patch_graph.h"
#include <array>
#include <atomic>
#include <cmath>

namespace vita_mod {
// Bounded DSP bridge: eight oscillator slots, one sampler, four voice
// filters, one global FX lane and master. Topological order is compiled
// alongside the destination masks. Routing and three modulation destinations use eight coherent words.
struct AudioPlan {
  static constexpr int kOscillators=8, kGenerators=9, kFilters=4;
  static constexpr int kMaskBits=kFilters+2;
  static constexpr uint8_t filterBit(int slot) { return uint8_t(1u<<slot); }
  static constexpr uint8_t kFilter1=1, kFilter2=2, kEffects=1u<<kFilters, kMaster=1u<<(kFilters+1);
  static constexpr uint64_t kExplicit=uint64_t(1)<<63;
  static constexpr uint64_t kMask=(uint64_t(1)<<kMaskBits)-1;
  uint64_t generators=0; // zero flag = preserve legacy routing
  uint64_t filters=0;
  // 16 bits per oscillator: 4-bit source+1 (0=none), signed depth encoded
  // as biased 12-bit integer. Separate words are published with routing.
  std::array<uint64_t,2> amplitude{}, pitch{}, phase{};
  static constexpr float kPitchDepthSemitones=12.f, kPhaseDepthCycles=0.5f;
  static int modSource(const std::array<uint64_t,2>& words,int dest) {
    return int((words[dest/4]>>((dest%4)*16))&15u)-1;
  }
  static float modDepth(const std::array<uint64_t,2>& words,int dest) {
    if(modSource(words,dest)<0) return 0.f;
    return (float((words[dest/4]>>((dest%4)*16+4))&4095u)-2047.f)/2047.f;
  }
  static void setMod(std::array<uint64_t,2>& words,int dest,int source,float depth) {
    uint64_t slot=uint64_t(source+1)|(uint64_t(std::lround(depth*2047.f)+2047)<<4);
    int shift=(dest%4)*16;
    words[dest/4]=(words[dest/4]&~(uint64_t(65535)<<shift))|(slot<<shift);
  }
  int pitchSource(int dest) const { return modSource(pitch,dest); }
  int phaseSource(int dest) const { return modSource(phase,dest); }
  float pitchDepth(int dest) const { return modDepth(pitch,dest); }
  float phaseDepth(int dest) const { return modDepth(phase,dest); }
  int amplitudeSource(int dest) const {
    return int((amplitude[dest/4]>>((dest%4)*16))&15u)-1;
  }
  float amplitudeDepth(int dest) const {
    if(amplitudeSource(dest)<0) return 0.f;
    return (float((amplitude[dest/4]>>((dest%4)*16+4))&4095u)-2047.f)/2047.f;
  }
  void setAmplitude(int dest,int source,float depth) {
    uint64_t slot=uint64_t(source+1)|(uint64_t(std::lround(depth*2047.f)+2047)<<4);
    int shift=(dest%4)*16;
    amplitude[dest/4]=(amplitude[dest/4]&~(uint64_t(65535)<<shift))|(slot<<shift);
  }
  bool explicitRouting() const { return (generators & kExplicit)!=0; }
  uint8_t generator(int slot) const { return uint8_t((generators>>(slot*kMaskBits))&kMask); }
  uint8_t filter(int slot) const { return uint8_t((filters>>(slot*kMaskBits))&kMask); }
  int order(int step) const { return int((filters>>(kFilters*kMaskBits+step*2))&3); }
  bool operator==(const AudioPlan& b) const { return generators==b.generators && filters==b.filters && amplitude==b.amplitude && pitch==b.pitch && phase==b.phase; }
};

// Single serialized authoring writer, one audio reader. All fields are atomic
// and sequentially consistent, so observing the same even sequence around
// all words guarantees one publication. In-flight edit => keep prior plan;
// no locks, waits, allocation, or unbounded retry on the audio thread.
class AudioPlanExchange {
  std::atomic<uint64_t> sequence_{0}, generators_{0}, filters_{0}, amplitude0_{0}, amplitude1_{0}, pitch0_{0},pitch1_{0},phase0_{0},phase1_{0};
 public:
  void publish(const AudioPlan& plan) {
    sequence_.fetch_add(1);
    generators_.store(plan.generators);
    filters_.store(plan.filters);
    amplitude0_.store(plan.amplitude[0]); amplitude1_.store(plan.amplitude[1]);
    pitch0_.store(plan.pitch[0]); pitch1_.store(plan.pitch[1]);
    phase0_.store(plan.phase[0]); phase1_.store(plan.phase[1]);
    sequence_.fetch_add(1);
  }
  bool tryRead(AudioPlan& plan) const {
    auto before=sequence_.load();
    if(before&1u) return false;
    AudioPlan next; next.generators=generators_.load(); next.filters=filters_.load();
    next.amplitude[0]=amplitude0_.load(); next.amplitude[1]=amplitude1_.load();
    next.pitch[0]=pitch0_.load(); next.pitch[1]=pitch1_.load();
    next.phase[0]=phase0_.load(); next.phase[1]=phase1_.load();
    if(before!=sequence_.load()) return false;
    plan=next; return true;
  }
};
static_assert(ATOMIC_LLONG_LOCK_FREE == 2, "The audio plan requires lock-free 64-bit atomics");
static_assert(AudioPlan::kGenerators*AudioPlan::kMaskBits<63, "Generator plan exceeds word");
static_assert(AudioPlan::kFilters*AudioPlan::kMaskBits+AudioPlan::kFilters*2<=64, "Filter plan exceeds word");

// Compile outside audio thread. No authoring containers are read by render.
inline bool compileAudioPlan(const GraphState& state, AudioPlan& result) {
  PatchGraph validated;
  if (!validated.load(state)) return false;
  struct Binding { int source=-1; uint8_t destination=0; std::string input,output,amplitude,pitch,phase; };
  std::map<ModuleId,Binding> bindings;
  std::set<int> used_sources;
  std::set<uint8_t> used_destinations;
  ModuleId master=0, fx=0;
  for(const auto& m: state.modules) {
    Binding b;
    if(m.kind==Kind::Oscillator && m.scope==Scope::Voice) {
      for(int i=0;i<AudioPlan::kOscillators;++i)
        if(m.host_binding=="osc_"+std::to_string(i+1)) b.source=i;
      if(b.source<0) return false;
    } else if(m.kind==Kind::Sampler && m.scope==Scope::Voice && m.host_binding=="sample") {
      b.source=AudioPlan::kOscillators;
    } else if(m.kind==Kind::Filter && m.scope==Scope::Voice) {
      for(int i=0;i<AudioPlan::kFilters;++i)
        if(m.host_binding=="filter_"+std::to_string(i+1)) {
          b.source=AudioPlan::kGenerators+i; b.destination=uint8_t(1<<i);
        }
      if(b.source<0) return false;
    } else if(m.kind==Kind::Master && m.scope==Scope::Global && !master) {
      master=m.id; b.destination=AudioPlan::kMaster;
    } else if(m.kind==Kind::FxLane && m.scope==Scope::Global && !fx) {
      fx=m.id; b.destination=AudioPlan::kEffects;
    } else return false;
    // A DSP slot currently has one audio input and/or output. Explicit ports
    // must not be silently collapsed or mapped onto a different physical slot.
    for(const auto& p:m.ports) {
      if(p.kind==PortKind::AudioIn) {
        if(!b.input.empty()) return false;
        b.input=p.key;
      } else if(p.kind==PortKind::AudioOut) {
        if(!b.output.empty()) return false;
        b.output=p.key;
      } else if(m.kind==Kind::Oscillator && p.kind==PortKind::Parameter &&
                p.audio_rate) {
        if(p.key=="level") b.amplitude=p.key;
        if(p.key=="pitch") b.pitch=p.key;
        if(p.key=="phase") b.phase=p.key;
      }
    }
    if((b.source>=0 || m.id==fx)!=!b.output.empty() ||
       (b.destination!=0)!=!b.input.empty()) return false;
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
    std::array<uint64_t,2>* modulation=nullptr;
    if(!b.amplitude.empty() && cable.to.port==b.amplitude) modulation=&next.amplitude;
    else if(!b.pitch.empty() && cable.to.port==b.pitch) modulation=&next.pitch;
    else if(!b.phase.empty() && cable.to.port==b.phase) modulation=&next.phase;
    if(modulation) {
      if(a.source<0 || a.source>=AudioPlan::kGenerators || b.source<0 ||
         b.source>=AudioPlan::kOscillators || cable.from.port!=a.output ||
         a.output.empty() || AudioPlan::modSource(*modulation,b.source)>=0) return false;
      AudioPlan::setMod(*modulation,b.source,a.source,cable.amount);
      continue;
    }
    if(cable.from.port!=a.output || cable.to.port!=b.input ||
       a.output.empty() || b.input.empty() || cable.amount!=1.f) return false;
    if(cable.from.module==fx) {
      if(cable.to.module!=master) return false;
      fx_to_master=true; continue;
    }
    if(a.source<0 || !b.destination) return false;
    if(a.source<AudioPlan::kGenerators)
      next.generators |= uint64_t(b.destination)<<(a.source*AudioPlan::kMaskBits);
    else
      next.filters |= uint64_t(b.destination)<<((a.source-AudioPlan::kGenerators)*AudioPlan::kMaskBits);
  }
  // Existing global FX bus always feeds master. Require that explicit cable
  // whenever the lane exists rather than play an unconnected lane.
  if(fx && !fx_to_master) return false;
  // Deterministic Kahn topological sort. Include every physical slot in the
  // fixed schedule; unused slots have zero outgoing mask and are skipped.
  std::array<int,AudioPlan::kFilters> indegree{};
  std::array<bool,AudioPlan::kFilters> done{};
  for(int i=0;i<AudioPlan::kFilters;++i)
    for(int j=0;j<AudioPlan::kFilters;++j)
      if(next.filter(i)&AudioPlan::filterBit(j)) ++indegree[j];
  for(int step=0;step<AudioPlan::kFilters;++step) {
    int i=0;
    for(;i<AudioPlan::kFilters;++i) if(!done[i] && !indegree[i]) break;
    if(i==AudioPlan::kFilters) return false;
    done[i]=true;
    next.filters |= uint64_t(i)<<(AudioPlan::kFilters*AudioPlan::kMaskBits+step*2);
    for(int j=0;j<AudioPlan::kFilters;++j)
      if(next.filter(i)&AudioPlan::filterBit(j)) --indegree[j];
  }
  result=next; return true;
}
} // namespace vita_mod
