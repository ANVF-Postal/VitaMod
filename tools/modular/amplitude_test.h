// VitaMod contributors. GPL-3.0-or-later.
#pragma once
#include "modular_audio_editor.h"
namespace vita_mod {
inline bool amplitudeSelfTest() {
  PatchGraph g;
  auto a=g.add(audioModule(Kind::Oscillator,7));
  auto b=g.add(audioModule(Kind::Oscillator,0));
  auto smp=g.add(audioModule(Kind::Sampler));
  auto master=g.add(audioModule(Kind::Master));
  auto filter=g.add(audioModule(Kind::Filter,0));
  if(!audioConnect(g,b,master) || !g.connect({{a,"out"},{b,"level"},0.5f})) return false;
  AudioPlan plan;
  if(!compileAudioPlan(g.state(),plan) || plan.amplitudeSource(0)!=7 ||
     std::abs(plan.amplitudeDepth(0)-.5f)>0.001f || plan.generator(7)!=0 ||
     plan.amplitudeSource(7)!=-1) return false;
  if(g.connect({{b,"out"},{a,"level"},1.f})) return false;
  if(!g.connect({{smp,"out"},{b,"level"},1.f}) || !compileAudioPlan(g.state(),plan) || !g.undo()) return false;
  if(!g.connect({{filter,"out"},{a,"level"},1.f}) || !compileAudioPlan(g.state(),plan) || !g.undo()) return false;
  if(!g.connect({{smp,"out"},{a,"level"},-0.75f}) || !compileAudioPlan(g.state(),plan) ||
     plan.amplitudeSource(7)!=AudioPlan::kOscillators || std::abs(plan.amplitudeDepth(7)+.75f)>0.001f) return false;
  AudioPlanExchange exchange; AudioPlan read;
  exchange.publish(plan);
  if(!exchange.tryRead(read) || !(read==plan)) return false;
  if(!g.setDepth({a,"out"},{b,"level"},0.f) || !compileAudioPlan(g.state(),plan) ||
     plan.amplitudeDepth(0)!=0.f) return false;
  return true;
}
}
