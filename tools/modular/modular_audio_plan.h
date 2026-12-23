// VitaMod contributors. GPL-3.0-or-later.
#pragma once
#include "modular_patch_graph.h"
#include <array>

namespace vita_mod {
// Initial DSP bridge: eight oscillator slots, one sampler, two voice filters,
// one existing global FX lane and a permanent master. Authoring graph can grow
// independently; unsupported layouts are rejected, never silently truncated.
struct AudioPlan {
  static constexpr int kOscillators=8, kGenerators=9, kFilters=2;
  static constexpr uint8_t kFilter1=1, kFilter2=2, kEffects=4, kMaster=8;
  static constexpr uint64_t kExplicit=uint64_t(1)<<63;
  uint64_t word=0; // zero = preserve legacy control-based routing
  bool explicitRouting() const { return (word & kExplicit)!=0; }
  uint8_t generator(int slot) const { return uint8_t((word>>(slot*4))&15); }
  uint8_t filter(int slot) const { return uint8_t((word>>((kGenerators+slot)*4))&15); }
  bool reverseFilters() const { return (filter(1)&kFilter1)!=0; }
};

// Compile outside audio thread. The fixed word is a complete, atomic plan
// snapshot; render never reads authoring containers or acquires a graph lock.
inline bool compileAudioPlan(const GraphState& state, AudioPlan& result) {
  PatchGraph validated;
  if (!validated.load(state)) return false;
  struct Binding { int source=-1; uint8_t destination=0; std::string input,output; };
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
      }
    }
    if((b.source>=0 || m.id==fx)!=!b.output.empty() ||
       (b.destination!=0)!=!b.input.empty()) return false;
    if(b.source>=0 && !used_sources.insert(b.source).second) return false;
    if(b.destination && !used_destinations.insert(b.destination).second) return false;
    bindings.emplace(m.id,b);
  }
  if(!master) return false;
  uint64_t packed=AudioPlan::kExplicit;
  bool fx_to_master=false;
  for(const auto& cable:state.cables) {
    const auto& a=bindings.at(cable.from.module);
    const auto& b=bindings.at(cable.to.module);
    if(cable.from.port!=a.output || cable.to.port!=b.input ||
       a.output.empty() || b.input.empty() || cable.amount!=1.f) return false;
    if(cable.from.module==fx) {
      if(cable.to.module!=master) return false;
      fx_to_master=true; continue;
    }
    if(a.source<0 || !b.destination) return false;
    packed |= uint64_t(b.destination)<<(a.source*4);
  }
  // Existing global FX bus always feeds master. Require that explicit cable
  // whenever the lane exists rather than play an unconnected lane.
  if(fx && !fx_to_master) return false;
  AudioPlan next; next.word=packed; result=next; return true;
}
} // namespace vita_mod
