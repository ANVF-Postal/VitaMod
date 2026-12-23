// VitaMod contributors. GPL-3.0-or-later.
#pragma once
#include "modular_audio_editor.h"
namespace vita_mod {
inline bool modularAudioEditorSelfTest() {
  using D=LegacyDestination;
  // All legacy destination/power/serial states, matched against the original
  // producers and two-filter router behavior (including disabled dual fallback).
  for(int dest=0;dest<5;++dest) for(int a=0;a<2;++a) for(int b=0;b<2;++b)
    for(int serial=0;serial<4;++serial) {
      LegacyAudioRouting legacy;
      legacy.generator_present[0]=true; legacy.destinations[0]=static_cast<D>(dest);
      legacy.filter_present[0]=legacy.filter_present[1]=true;
      legacy.filter_on[0]=a; legacy.filter_on[1]=b;
      legacy.serial_into_first=(serial&1)!=0; legacy.serial_into_second=(serial&2)!=0;
      GraphState state; AudioPlan plan;
      if(!convertLegacyAudio(legacy,state)||!compileAudioPlan(state,plan)) return false;
      bool f1=(dest==0||dest==2)&&a, f2=(dest==1||dest==2)&&b;
      uint8_t expected=(f1?AudioPlan::kFilter1:0)|(f2?AudioPlan::kFilter2:0);
      if(!expected) expected=dest==4?AudioPlan::kMaster:AudioPlan::kEffects;
      bool reverse=legacy.serial_into_first&&a, forward=!reverse&&legacy.serial_into_second&&b;
      if(plan.generator(0)!=expected || plan.filter(0)!=(a?(forward?AudioPlan::kFilter2:AudioPlan::kEffects):0) ||
          plan.filter(1)!=(b?(reverse?AudioPlan::kFilter1:AudioPlan::kEffects):0)) return false;
    }
  LegacyAudioRouting legacy;
  legacy.generator_present[0]=true; legacy.destinations[0]=D::Effects;
  GraphState state;
  if(!convertLegacyAudio(legacy,state)) return false;
  PatchGraph graph;
  if(!graph.load(state)) return false;
  bool changed=false;
  if(!editAudioSlot(graph,audioModule(Kind::Filter,3),true,changed)||!changed) return false;
  auto id=boundModule(graph.state(),audioModule(Kind::Filter,3));
  auto osc=boundModule(graph.state(),audioModule(Kind::Oscillator));
  auto master=boundModule(graph.state(),audioModule(Kind::Master));
  if(!audioConnect(graph,osc,id)||!audioConnect(graph,id,master)) return false;
  if(!editAudioSlot(graph,audioModule(Kind::Filter,3),false,changed)||!changed) return false;
  for(auto& c: graph.state().cables) if(c.from.module==id||c.to.module==id) return false;
  if(!editAudioSlot(graph,audioModule(Kind::Filter,3),true,changed)||!changed ||
      boundModule(graph.state(),audioModule(Kind::Filter,3))<=id) return false;
  AudioPlan plan;
  return compileAudioPlan(graph.state(),plan) && plan.filter(3)==0;
}
} // namespace vita_mod
