// VitaMod contributors. GPL-3.0-or-later.
#pragma once
#include "modular_audio_plan.h"
#include "modular_patch_graph_test.h"

namespace vita_mod {
inline bool modularAudioPlanSelfTest() {
  using K=Kind; using S=Scope; using P=PortKind;
  PatchGraph g;
  auto o=g.add(testModule(K::Oscillator,S::Voice,"OSC 8","generators","osc_8",{{"out",P::AudioOut},{"pitch",P::Parameter,true}}));
  auto smp=g.add(testModule(K::Sampler,S::Voice,"Sampler","generators","sample",{{"out",P::AudioOut}}));
  auto f1=g.add(testModule(K::Filter,S::Voice,"F1","filters","filter_1",{{"in",P::AudioIn},{"out",P::AudioOut}}));
  auto f2=g.add(testModule(K::Filter,S::Voice,"F2","filters","filter_2",{{"in",P::AudioIn},{"out",P::AudioOut}}));
  auto master=g.add(testModule(K::Master,S::Global,"OUT","destinations","",{{"in",P::AudioIn}}));
  auto fx=g.add(testModule(K::FxLane,S::Global,"FX 1","destinations","",{{"in",P::AudioIn},{"out",P::AudioOut}}));
  auto link=[&](ModuleId a,ModuleId b){return g.connect({{a,"out"},{b,"in"},1.f});};
  AudioPlan plan;
  if(compileAudioPlan(g.state(),plan) || !link(fx,master) || !link(o,f2) ||
      !link(o,master) || !link(smp,f1) || !link(f2,f1) || !link(f1,fx)) return false;
  if(!compileAudioPlan(g.state(),plan) || !plan.explicitRouting() || !plan.reverseFilters() ||
      plan.generator(7)!=(AudioPlan::kFilter2|AudioPlan::kMaster) ||
      plan.generator(8)!=AudioPlan::kFilter1 || plan.filter(0)!=AudioPlan::kEffects ||
      plan.filter(1)!=AudioPlan::kFilter1 || plan.generator(0)) return false;
  uint64_t saved=plan.word;
  // Reject unsupported module and modulation without altering the old compiled plan.
  auto bad=g.add(testModule(K::Oscillator,S::Voice,"OSC 9","generators","osc_9",{{"out",P::AudioOut}}));
  if(!bad || compileAudioPlan(g.state(),plan) || plan.word!=saved || !g.undo()) return false;
  if(!g.connect({{smp,"out"},{o,"pitch"},.5f}) || compileAudioPlan(g.state(),plan) ||
      plan.word!=saved || !g.undo()) return false;
  // Empty graph explicitly mutes all generator routes, but still has master.
  PatchGraph empty;
  if(!empty.add(testModule(K::Master,S::Global,"OUT","destinations","",{{"in",P::AudioIn}})) ||
      !compileAudioPlan(empty.state(),plan) || plan.word!=AudioPlan::kExplicit) return false;
  return true;
}
} // namespace vita_mod
