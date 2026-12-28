// VitaMod contributors. GPL-3.0-or-later.
#pragma once
#include "modular_audio_editor.h"
namespace vita_mod {
inline bool modularAudioEditorSelfTest() {
  using D=LegacyDestination;
  // A cable at zero depth stays editable but consumes no signal. OSC 1
  // switching to FM from OSC 2 must not form a runtime cycle in that case.
  {
    PatchGraph g;
    auto a=g.add(audioModule(Kind::Oscillator,0));
    auto b=g.add(audioModule(Kind::Oscillator,1));
    auto out=g.add(audioModule(Kind::Master));
    Cable wave{{a,"out"},{b,"wave_warp"},.25f};
    if(!audioConnect(g,b,out) || !g.connect(wave)) return false;
    for(float depth:{0.f,.75f,-.5f,0.f}) {
      AudioPlan plan;
      if(!g.setDepth(wave.from,wave.to,depth)) return false;
      if(!compileAudioPlan(g.state(),plan) || AudioPlan::modSource(plan.wave_warp,1)!=0) return false;
      auto deps=plan.dependencies();
      if(VoiceSchedule::build(deps,7).runs!=7) return false;
      deps[0]|=1u<<1;
      auto dormant=plan.dependencies(0,0xffu);
      dormant[0]|=1u<<1;
      if(VoiceSchedule::build(dormant,7).runs!=7) return false;
      auto fm=VoiceSchedule::build(deps,7);
      if(depth==0.f) {
        if(fm.runs!=7 || fm.order[0]!=1) return false;
      } else if(fm.runs!=4) return false; // real loop silenced, independent OSC 3 runs
    }
  }
  // Exercise precisely the destination list used by the on-screen overlay.
  // Independent oscillators accept all three parameters; a downstream filter
  // cannot modulate its upstream oscillator without an explicit delay.
  {
    PatchGraph g;
    auto a=g.add(audioModule(Kind::Oscillator,0));
    auto b=g.add(audioModule(Kind::Oscillator,1));
    auto f=g.add(audioModule(Kind::Filter,0));
    auto out=g.add(audioModule(Kind::Master));
    if(!a || !b || !f || !out || !audioConnect(g,a,f) || !audioConnect(g,f,out)) return false;
    auto targets=compiledPatchDestinations(g.state(),{a,"out"});
    auto has=[](const std::vector<Endpoint>& list,ModuleId id,const char* key) {
      return std::find(list.begin(),list.end(),Endpoint{id,key})!=list.end();
    };
    for(auto key:{"level","pitch","phase"}) {
      if(!has(targets,b,key) || !has(targets,a,key)) return false;
      auto filter_targets=compiledPatchDestinations(g.state(),{f,"out"});
      if(!has(filter_targets,b,key) || !has(filter_targets,a,key)) return false;
    }
    if(!has(targets,f,"cutoff")) return false;
    for(auto key:{"wave_warp","spectral_warp"}) {
      if(!has(targets,b,key) || !has(targets,a,key) ||
          !has(compiledPatchDestinations(g.state(),{f,"out"}),a,key)) return false;
    }
    for(auto key:{"distortion_type","spectral_morph_type"})
      if(has(targets,b,key) || g.connect({{a,"out"},{b,key},.5f})) return false;
    Cable wave{{a,"out"},{b,"wave_warp"},.75f},spectral{{a,"out"},{b,"spectral_warp"},-.5f};
    AudioPlan warp_plan;
    if(!g.connect(wave)||!g.connect(spectral)||!compileAudioPlan(g.state(),warp_plan)||
       AudioPlan::modSource(warp_plan.wave_warp,1)!=0||AudioPlan::modSource(warp_plan.spectral_warp,1)!=0||
       std::abs(AudioPlan::modDepth(warp_plan.wave_warp,1)-.75f)>.001f||
       std::abs(AudioPlan::modDepth(warp_plan.spectral_warp,1)+.5f)>.001f||
       !(warp_plan.dependencies()[1]&1u)||g.connect({{b,"out"},{a,"wave_warp"},1.f})||
       !g.disconnect(wave)||!g.disconnect(spectral)) return false;
    for(auto key:{"wave_warp","spectral_warp"}) {
      Cable feedback{{a,"out"},{a,key},-.65f};
      Cable external{{b,"out"},{a,key},.4f};
      AudioPlan tested;
      if(!g.connect(feedback)||g.connect(feedback)||!g.connect(external)||
         !compileAudioPlan(g.state(),tested)||tested.dependencies()[0]!=2||
         tested.dependencies(0,0)[0]!=0||g.connect({{a,"out"},{b,"pitch"},.5f})) return false;
      AudioPlanExchange exchange;
      exchange.publish(tested);
      AudioPlan published;
      if(!exchange.tryRead(published)||!(published==tested)) return false;
      const auto& bank=feedback.to.port=="wave_warp"?published.wave_warp:published.spectral_warp;
      if(std::abs(AudioPlan::selfDepth(bank,0)+.65f)>.001f||
         !g.disconnect(feedback)||!g.disconnect(external)) return false;
    }
    Cable self{{a,"out"},{a,"phase"},.75f};
    Cable self_pitch{{a,"out"},{a,"pitch"},-.5f},self_level{{a,"out"},{a,"level"},.25f};
    if(!g.connect(self) || g.connect(self) || !g.connect(self_pitch) || !g.connect(self_level) ||
       g.connect({{f,"out"},{f,"in"},1.f})) return false;
    AudioPlan feedback;
    if(!compileAudioPlan(g.state(),feedback) || std::abs(feedback.selfPhaseDepth(0)-.75f)>.001f ||
       std::abs(feedback.selfPitchDepth(0)+.5f)>.001f || std::abs(feedback.selfLevelDepth(0)-.25f)>.001f ||
       feedback.dependencies()[0]!=0 || !g.disconnect(self) || !g.disconnect(self_pitch) || !g.disconnect(self_level)) return false;
    auto warp_control=g.add(controlSourceModule(0));
    Cable wave_control{{warp_control,"out"},{b,"wave_warp"},-.25f};
    Cable spectral_control{{warp_control,"out"},{b,"spectral_warp"},.4f};
    AudioPlanExchange warp_exchange;
    AudioPlan warp_read;
    if(!warp_control||!g.connect(wave)||!g.connect(spectral)||!g.connect(wave_control)||!g.connect(spectral_control)||
       !compileAudioPlan(g.state(),warp_plan)||AudioPlan::modSource(warp_plan.wave_warp,1,1)!=AudioPlan::kSources||
       AudioPlan::modSource(warp_plan.spectral_warp,1,1)!=AudioPlan::kSources) return false;
    warp_exchange.publish(warp_plan);
    if(!warp_exchange.tryRead(warp_read)||!(warp_read==warp_plan)||!g.disconnect(wave)||!g.disconnect(spectral)||
       !g.disconnect(wave_control)||!g.disconnect(spectral_control)) return false;
    if(!g.connect({{a,"out"},{b,"phase"},.5f})) return false;
    if(has(compiledPatchDestinations(g.state(),{a,"out"}),b,"phase")) return false;
    auto control=warp_control;
    if(!control) return false;
    auto control_targets=compiledPatchDestinations(g.state(),{control,"out"});
    for(auto key:{"level","pitch","phase","wave_warp","spectral_warp"}) if(!has(control_targets,b,key)) return false;
    if(has(control_targets,f,"in")) return false;
  }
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
      uint32_t expected=(f1?AudioPlan::kFilter1:0)|(f2?AudioPlan::kFilter2:0);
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
