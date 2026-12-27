// VitaMod contributors. GPL-3.0-or-later.
#pragma once
#include "modular_audio_editor.h"
namespace vita_mod {
inline bool expandedAudioSelfTest() {
  using R=AudioPlan;
  PatchGraph g;
  auto a=g.add(audioModule(Kind::Oscillator,7));
  auto b=g.add(audioModule(Kind::Oscillator,0));
  auto f=g.add(audioModule(Kind::Filter,3));
  auto f2=g.add(audioModule(Kind::Filter,0));
  auto c=g.add(audioModule(Kind::Oscillator,2));
  auto d=g.add(audioModule(Kind::Oscillator,3));
  auto e=g.add(audioModule(Kind::Oscillator,4));
  auto out=g.add(audioModule(Kind::Master));
  if(!audioConnect(g,a,f)||!audioConnect(g,b,f2)||!audioConnect(g,f2,out)) return false;
  if(!g.connect({{c,"out"},{f,"cutoff"},.5f})||
     !g.connect({{f,"out"},{b,"phase"},.8f})||
     !g.connect({{a,"out"},{b,"phase"},-.25f})||
     !g.connect({{d,"out"},{b,"phase"},.25f})||
     !g.connect({{e,"out"},{b,"phase"},.6f})) return false;
  AudioPlan plan;
  if(!compileAudioPlan(g.state(),plan)||R::modSource(plan.cutoff,3)!=2||
     R::modSource(plan.phase,0,0)!=R::kGenerators+3 ||R::modSource(plan.phase,0,3)!=4||
     std::abs(R::modDepth(plan.phase,0,1)+.25f)>.001f) return false;
  auto deps=plan.dependencies();
  auto sched=VoiceSchedule::build(deps,uint64_t((1ull<<R::kSources)-1));
  std::array<int,R::kSources> position{};
  for(int i=0;i<sched.count;++i) position[sched.order[i]]=i;
  if(sched.count!=R::kSources || !(position[7]<position[R::kGenerators+3] && position[2]<position[R::kGenerators+3] &&
      position[R::kGenerators+3]<position[0] && position[0]<position[R::kGenerators])) return false;
  // Fifth input rejected at compile time. Mixed audio/parameter cycles
  // rejected at graph time; runtime legacy dependency cycles are silent.
  if(!g.connect({{c,"out"},{b,"phase"},1.f})||compileAudioPlan(g.state(),plan)||!g.undo()) return false;
  if(g.connect({{f2,"out"},{a,"pitch"},1.f})) return false;
  deps[7]|=1ull<<0;
  sched=VoiceSchedule::build(deps,uint64_t((1ull<<R::kSources)-1));
  if(sched.runs&((1ull<<7)|(1ull<<(R::kGenerators+3))|1u|(1ull<<R::kGenerators))) return false;
  sched=VoiceSchedule::build(deps,uint64_t(((1ull<<R::kSources)-1)&~(1ull<<7)));
  if(!(sched.runs&1u) || !(sched.runs&(1ull<<R::kGenerators))) return false;
  // All model-specific ports have independent banks and source dependencies.
  for(int i=0;i<kFilterParams;++i)
    if(!g.connect({{c,"out"},{f2,filterParamKey(i)},-.75f})) return false;
  if(!compileAudioPlan(g.state(),plan)) return false;
  for(int i=0;i<kFilterParams;++i)
    if(R::modSource(plan.filter_params[i],0)!=2 ||
       std::abs(R::modDepth(plan.filter_params[i],0)+.75f)>.001f) return false;
  if(!(plan.dependencies()[R::kGenerators]&(1ull<<2))) return false;
  // Typed control sources can feed the same signed banks but never an
  // audio input. Large source IDs must survive packing without aliasing.
  auto macro=g.add(controlSourceModule(7));
  auto lfo=g.add(controlSourceModule(21));
  auto wheel=g.add(controlSourceModule(35));
  if(!macro || !lfo || !wheel || g.connect({{macro,"out"},{f,"in"},1.f}) ||
      !g.connect({{macro,"out"},{b,"level"},-.75f}) ||
      !g.connect({{lfo,"out"},{b,"level"},.25f}) ||
      !g.connect({{wheel,"out"},{f,"cutoff"},.6f})) return false;
  if(!compileAudioPlan(g.state(),plan) || R::modSource(plan.amplitude,0,0)!=R::kSources+7 ||
      R::modSource(plan.amplitude,0,1)!=R::kSources+21 ||
      R::modSource(plan.cutoff,3,1)!=R::kSources+35 ||
      plan.control_mask!=((uint64_t(1)<<7)|(uint64_t(1)<<21)|(uint64_t(1)<<35))) return false;
  if(plan.dependencies()[0]&(1ull<<7)) {
    // Oscillator 8 really is an existing phase source; control source 7
    // must not contribute a distinct DSP dependency. Compare with phase bank.
    if(plan.dependencies()[0]!=R::modDependencies(plan.phase,0)) return false;
  }
  AudioPlanExchange exchange;AudioPlan read;
  exchange.publish(plan);if(!exchange.tryRead(read)||!(plan==read)) return false;
  return true;
}
}
