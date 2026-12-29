// VitaMod contributors. GPL-3.0-or-later.
#pragma once
#include "modular_audio_plan.h"

namespace vita_mod {
// Stable physical binding names are separate from instance IDs and display names.
inline Module audioModule(Kind kind, int index=0) {
  Module m; m.kind=kind; m.scope=Scope::Voice;
  switch(kind) {
    case Kind::Oscillator:
      m.host_binding="osc_"+std::to_string(index+1); m.name="OSC "+std::to_string(index+1);
      m.rack="generators"; m.ports={{"out",PortKind::AudioOut},{"level",PortKind::Parameter,true},{"pitch",PortKind::Parameter,true},{"phase",PortKind::Parameter,true},{"wave_warp",PortKind::Parameter,true},{"spectral_warp",PortKind::Parameter,true}}; break;
    case Kind::Sampler:
      m.host_binding=index==1?"smp2":"sample"; m.name=index==1?"SAMPLER 2":"SAMPLER"; m.rack="generators"; m.ports={{"out",PortKind::AudioOut}}; break;
    case Kind::Filter:
      m.host_binding="filter_"+std::to_string(index+1); m.name="FILTER "+std::to_string(index+1);
      m.rack="filters"; m.ports={{"in",PortKind::AudioIn},{"out",PortKind::AudioOut},{"cutoff",PortKind::Parameter,true}};
      for(int i=0;i<kFilterParams;++i) m.ports.push_back({filterParamKey(i),PortKind::Parameter,true});
      break;
    case Kind::FxLane:
      m.name="FX 1"; m.rack="destinations"; m.scope=Scope::Global;
      m.ports={{"in",PortKind::AudioIn},{"out",PortKind::AudioOut}}; break;
    case Kind::Master:
      m.name="OUT"; m.rack="destinations"; m.scope=Scope::Global;
      m.ports={{"in",PortKind::AudioIn}}; break;
    default: break;
  }
  return m;
}
inline ModuleId boundModule(const GraphState& s, const Module& spec) {
  for(const auto& m:s.modules) if(m.kind==spec.kind && m.host_binding==spec.host_binding) return m.id;
  // Existing 1.3 / 1.4 destination IDs may have arbitrary bindings.
  if(spec.kind==Kind::FxLane || spec.kind==Kind::Master)
    for(const auto& m:s.modules) if(m.kind==spec.kind) return m.id;
  return 0;
}
inline Endpoint audioEndpoint(const GraphState& s, ModuleId id, PortKind kind) {
  for(const auto& m:s.modules) if(m.id==id)
    for(const auto& p:m.ports) if(p.kind==kind) return {id,p.key};
  return {};
}
inline Endpoint parameterEndpoint(const GraphState& s,ModuleId id,const std::string& key) {
  for(const auto& m:s.modules) if(m.id==id)
    for(const auto& p:m.ports) if(p.kind==PortKind::Parameter && p.key==key && p.audio_rate) return {id,key};
  return {};
}
// The visible drag targets must match the actual executable patch graph.
inline std::vector<Endpoint> compiledPatchDestinations(const GraphState& state,const Endpoint& source) {
  PatchGraph graph;
  std::vector<Endpoint> targets;
  if(!graph.load(state)) return targets;
  for(const auto& dest:graph.compatibleDestinations(source)) {
    auto candidate=state;
    candidate.cables.push_back({source,dest,1.f});
    AudioPlan compiled;
    if(compileAudioPlan(candidate,compiled)) targets.push_back(dest);
  }
  return targets;
}
inline bool fixedAudioCable(const GraphState& s,const Cable& cable) {
  for(const auto& m:s.modules) if(m.id==cable.from.module && m.kind==Kind::FxLane)
    for(const auto& dest:s.modules) if(dest.id==cable.to.module && dest.kind==Kind::Master) return true;
  return false;
}
// Transactional bulk removal. The hidden FX -> master bus is not editable.
inline bool disconnectAudioCables(PatchGraph& graph,const std::vector<Cable>& cables) {
  PatchGraph next;
  if(!next.load(graph.state())) return false;
  bool changed=false;
  for(const auto& c:cables) {
    if(fixedAudioCable(graph.state(),c)) continue;
    if(!next.disconnect(c)) return false;
    changed=true;
  }
  AudioPlan compiled;
  return changed && compileAudioPlan(next.state(),compiled) && graph.load(next.state());
}
inline bool audioConnect(PatchGraph& graph, ModuleId a, ModuleId b) {
  auto from=audioEndpoint(graph.state(),a,PortKind::AudioOut);
  auto to=audioEndpoint(graph.state(),b,PortKind::AudioIn);
  return from.module && to.module && graph.connect({from,to,1.f});
}
// Numeric values match the legacy SourceDestination enum.
enum class LegacyDestination { Filter1, Filter2, Dual, Effects, Direct };
struct LegacyAudioRouting {
  std::array<bool,AudioPlan::kGenerators> generator_present{};
  std::array<LegacyDestination,AudioPlan::kGenerators> destinations{};
  std::array<bool,AudioPlan::kFilters> filter_present{};
  std::array<bool,2> filter_on{};
  bool serial_into_first=false, serial_into_second=false;
};
// Convert the live signal path, including the legacy disabled-filter fallback
// and serial priority. New explicit graph semantics take over after conversion;
// dormant legacy destination automation is not silently translated.
inline bool convertLegacyAudio(const LegacyAudioRouting& legacy, GraphState& result) {
  PatchGraph g;
  std::array<ModuleId,AudioPlan::kGenerators> sources{};
  std::array<ModuleId,AudioPlan::kFilters> filters{};
  for(int i=0;i<AudioPlan::kGenerators;++i)
    if(legacy.generator_present[i]) sources[i]=g.add(i>=AudioPlan::kOscillators?audioModule(Kind::Sampler,i-AudioPlan::kOscillators):audioModule(Kind::Oscillator,i));
  for(int i=0;i<AudioPlan::kFilters;++i)
    if(legacy.filter_present[i]) filters[i]=g.add(audioModule(Kind::Filter,i));
  auto fx=g.add(audioModule(Kind::FxLane));
  auto master=g.add(audioModule(Kind::Master));
  if(!fx || !master || !audioConnect(g,fx,master)) return false;
  bool on1=filters[0] && legacy.filter_on[0], on2=filters[1] && legacy.filter_on[1];
  bool reverse=legacy.serial_into_first && on1;
  bool forward=!reverse && legacy.serial_into_second && on2;
  if(on1 && !audioConnect(g,filters[0],forward?filters[1]:fx)) return false;
  if(on2 && !audioConnect(g,filters[1],reverse?filters[0]:fx)) return false;
  for(int i=0;i<AudioPlan::kGenerators;++i) if(sources[i]) {
    auto d=legacy.destinations[i];
    bool to1=(d==LegacyDestination::Filter1||d==LegacyDestination::Dual)&&on1;
    bool to2=(d==LegacyDestination::Filter2||d==LegacyDestination::Dual)&&on2;
    if(to1 && !audioConnect(g,sources[i],filters[0])) return false;
    if(to2 && !audioConnect(g,sources[i],filters[1])) return false;
    if(!to1 && !to2 && !audioConnect(g,sources[i],d==LegacyDestination::Direct?master:fx)) return false;
  }
  AudioPlan plan;
  if(!compileAudioPlan(g.state(),plan)) return false;
  result=g.state(); return true;
}
inline bool editAudioSlot(PatchGraph& graph, const Module& spec, bool present, bool& changed) {
  changed=false;
  auto id=boundModule(graph.state(),spec);
  if(present && !id) { changed=graph.add(spec)!=0; return changed; }
  if(!present && id) { changed=graph.erase(id)==EditResult::Changed; return changed; }
  return true;
}
} // namespace vita_mod
