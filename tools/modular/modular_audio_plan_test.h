// VitaMod contributors. GPL-3.0-or-later.
#pragma once
#include "modular_audio_plan.h"
#include "modular_patch_graph_test.h"

namespace vita_mod {
inline bool modularAudioPlanSelfTest() {
  using K=Kind; using S=Scope; using P=PortKind;
  PatchGraph g;
  auto o=g.add(testModule(K::Oscillator,S::Voice,"OSC 8","generators","osc_8",{{"out",P::AudioOut},{"warp",P::Parameter,true}}));
  auto smp=g.add(testModule(K::Sampler,S::Voice,"Sampler","generators","sample",{{"out",P::AudioOut}}));
  auto f1=g.add(testModule(K::Filter,S::Voice,"F1","filters","filter_1",{{"in",P::AudioIn},{"out",P::AudioOut}}));
  auto f2=g.add(testModule(K::Filter,S::Voice,"F2","filters","filter_2",{{"in",P::AudioIn},{"out",P::AudioOut}}));
  auto master=g.add(testModule(K::Master,S::Global,"OUT","destinations","",{{"in",P::AudioIn}}));
  auto fx=g.add(testModule(K::FxLane,S::Global,"FX 1","destinations","",{{"in",P::AudioIn},{"out",P::AudioOut}}));
  auto link=[&](ModuleId a,ModuleId b){return g.connect({{a,"out"},{b,"in"},1.f});};
  AudioPlan plan;
  if(compileAudioPlan(g.state(),plan) || !link(fx,master) || !link(o,f2) ||
      !link(o,master) || !link(smp,f1) || !link(f2,f1) || !link(f1,fx)) return false;
  if(!compileAudioPlan(g.state(),plan) || !plan.explicitRouting() || plan.order(0)!=1 || plan.order(1)!=0 ||
      plan.generator(7)!=(AudioPlan::kFilter2|AudioPlan::kMaster) ||
      plan.generator(AudioPlan::kOscillators)!=AudioPlan::kFilter1 || plan.filter(0)!=AudioPlan::kEffects ||
      plan.filter(1)!=AudioPlan::kFilter1 || plan.generator(0)) return false;
  AudioPlan saved=plan;
  // Reject unsupported module and modulation without altering the old compiled plan.
  auto bad=g.add(testModule(K::Oscillator,S::Voice,"Out of pool","generators",("osc_"+std::to_string(AudioPlan::kOscillators+1)).c_str(),{{"out",P::AudioOut}}));
  if(!bad || compileAudioPlan(g.state(),plan) || !(plan==saved) || !g.undo()) return false;
  if(!g.connect({{smp,"out"},{o,"warp"},.5f}) || compileAudioPlan(g.state(),plan) ||
      !(plan==saved) || !g.undo()) return false;
  // Empty graph explicitly mutes all generator routes, but still has master.
  PatchGraph empty;
  if(!empty.add(testModule(K::Master,S::Global,"OUT","destinations","",{{"in",P::AudioIn}})) ||
      !compileAudioPlan(empty.state(),plan) || !plan.explicitRouting()) return false;
  AudioPlanExchange exchange;
  AudioPlan read;
  exchange.publish(saved);
  if(!exchange.tryRead(read) || !(read==saved)) return false;
  exchange.publish(plan);
  if(!exchange.tryRead(read) || !(read==plan)) return false;
  // Four-slot graph, with nontrivial execution order and parallel fanout.
  PatchGraph chain;
  auto gen=chain.add(testModule(K::Oscillator,S::Voice,"OSC","generators","osc_1",{{"out",P::AudioOut}}));
  std::array<ModuleId,4> fs{};
  for(int i=0;i<4;++i) {
    Module m=testModule(K::Filter,S::Voice,"F","filters","",{{"in",P::AudioIn},{"out",P::AudioOut}});
    m.host_binding="filter_"+std::to_string(i+1);
    fs[i]=chain.add(m);
  }
  auto out=chain.add(testModule(K::Master,S::Global,"OUT","destinations","",{{"in",P::AudioIn}}));
  auto connect=[&](ModuleId a,ModuleId b){return chain.connect({{a,"out"},{b,"in"},1.f});};
  if(!connect(gen,fs[3]) || !connect(fs[3],fs[1]) || !connect(fs[3],fs[2]) ||
      !connect(fs[1],fs[0]) || !connect(fs[2],fs[0]) || !connect(fs[0],out) ||
      !compileAudioPlan(chain.state(),plan) || plan.order(0)!=3 || plan.order(1)!=1 ||
      plan.order(2)!=2 || plan.order(3)!=0 || plan.filter(3)!=(AudioPlan::filterBit(1)|AudioPlan::filterBit(2)) ||
      plan.filter(0)!=AudioPlan::kMaster) return false;
  return true;
}
} // namespace vita_mod
