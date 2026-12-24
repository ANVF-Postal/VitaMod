// VitaMod contributors. GPL-3.0-or-later.
#pragma once
#include "modular_audio_editor.h"
namespace vita_mod {
inline bool pitchPhaseSelfTest() {
  PatchGraph g;
  auto a=g.add(audioModule(Kind::Oscillator,7));
  auto b=g.add(audioModule(Kind::Oscillator,0));
  auto smp=g.add(audioModule(Kind::Sampler));
  auto master=g.add(audioModule(Kind::Master));
  auto fx=g.add(audioModule(Kind::FxLane));
  Cable pitch{{a,"out"},{b,"pitch"},.5f}, phase{{smp,"out"},{b,"phase"},-.75f};
  Cable level{{a,"out"},{b,"level"},.25f};
  if(!audioConnect(g,fx,master)||!audioConnect(g,b,master)||!g.connect(pitch)||!g.connect(phase)||!g.connect(level)) return false;
  AudioPlan plan;
  if(!compileAudioPlan(g.state(),plan)||plan.pitchSource(0)!=7||plan.phaseSource(0)!=AudioPlan::kOscillators||plan.amplitudeSource(0)!=7||
     std::abs(plan.pitchDepth(0)-.5f)>.001f||std::abs(plan.phaseDepth(0)+.75f)>.001f) return false;
  if(g.connect({{b,"out"},{a,"phase"},1.f})) return false;
  AudioPlanExchange exchange; AudioPlan read;
  exchange.publish(plan); if(!exchange.tryRead(read)||!(plan==read)) return false;
  Cable fixed{{fx,"out"},{master,"in"},1.f};
  if(!disconnectAudioCables(g,{pitch,level,fixed})||!compileAudioPlan(g.state(),plan)||
     plan.pitchSource(0)!=-1||plan.amplitudeSource(0)!=-1||plan.phaseSource(0)!=AudioPlan::kOscillators) return false;
  auto saved=g.state();
  if(disconnectAudioCables(g,{phase,pitch})||g.state().cables!=saved.cables) return false;
  return disconnectAudioCables(g,{phase}) && compileAudioPlan(g.state(),plan) && plan.phaseSource(0)==-1;
}
}
