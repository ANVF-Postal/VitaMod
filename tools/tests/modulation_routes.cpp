// VitaMod contributors. GPL-3.0-or-later.
// g++ -std=c++17 -Itools/modular tools/tests/modulation_routes.cpp -o routes
#include "modulation_routes.h"
#include <cassert>
#include <iostream>
using namespace vita_mod;
int main() {
  {
    PatchGraph graph;
    auto osc=graph.add(audioModule(Kind::Oscillator));
    auto ext=graph.add(audioModule(Kind::Oscillator,1));
    auto a=graph.add(audioModule(Kind::Filter,3));
    auto b=graph.add(audioModule(Kind::Filter,1));
    auto c=graph.add(audioModule(Kind::Filter,0));
    auto out=graph.add(audioModule(Kind::Master));
    Cable ret{{c,"out"},{osc,"phase"},-.25f};
    assert(graph.connect(ret) && audioConnect(graph,osc,a) && audioConnect(graph,a,c));
    assert(audioConnect(graph,osc,b) && audioConnect(graph,b,c) && audioConnect(graph,ext,b));
    assert(audioConnect(graph,c,out) && audioConnect(graph,a,out));
    AudioPlan plan;
    auto state=graph.state();
    for(size_t n=0;n<state.cables.size();++n) {
      std::rotate(state.cables.begin(),state.cables.begin()+1,state.cables.end());
      assert(compileAudioPlan(state,plan) && plan.return_paths[0]==11 && plan.return_filter[0]==1);
      auto deps=plan.renderDependencies(~0ull,~0ull);
      assert(deps[0]==2 && filterReturn(state,ret));
      auto live=plan.audibleSources(deps,~0ull);
      assert(live==(3ull|(11ull<<AudioPlan::kGenerators)));
      assert(VoiceSchedule::build(deps,live).count==5);
    }
    assert(!audioConnect(graph,c,a));
    auto invalid=state;
    invalid.cables.push_back({{a,"out"},{b,"drive"},.1f});
    assert(!compileAudioPlan(invalid,plan));
    assert(graph.disconnect(ret) && compileAudioPlan(graph.state(),plan) && !plan.return_paths[0]);
  }
  for(const char* key:{"pitch","phase","level","wave_warp","spectral_warp"}) {
    PatchGraph pair;
    auto osc=pair.add(audioModule(Kind::Oscillator));
    auto filter=pair.add(audioModule(Kind::Filter));
    auto external=pair.add(audioModule(Kind::Oscillator,1));
    auto sink=pair.add(audioModule(Kind::Master));
    Cable back{{filter,"out"},{osc,key},-.3f,28};
    assert(pair.connect(back) && audioConnect(pair,osc,filter));
    assert(audioConnect(pair,external,filter) && audioConnect(pair,filter,sink));
    AudioPlan plan;
    assert(compileAudioPlan(pair.state(),plan) && plan.return_filter[0]==1);
    assert(graphRoutes(pair.state())[0].delayed);
    auto deps=plan.renderDependencies(~0ull,~0ull);
    assert(deps[0]==2 && deps[AudioPlan::kGenerators]==3);
    auto schedule=VoiceSchedule::build(deps,3ull|(1ull<<AudioPlan::kGenerators));
    assert(schedule.count==3 && schedule.order[0]==1 && schedule.order[1]==0);
    auto conflict=pair.state();
    conflict.cables.push_back({{filter,"out"},{external,key},1.f});
    AudioPlan previous=plan;
    assert(!compileAudioPlan(conflict,plan) && previous==plan);
    assert(pair.disconnect(back) && compileAudioPlan(pair.state(),plan) && !plan.return_filter[0]);
  }
  PatchGraph patch;
  auto osc=patch.add(audioModule(Kind::Oscillator));
  auto filter=patch.add(audioModule(Kind::Filter));
  auto output=patch.add(audioModule(Kind::Master));
  auto env=patch.add(controlSourceModule(8));
  Cable self{{osc,"out"},{osc,"wave_warp"},-.5f};
  Cable other{{env,"out"},{osc,"wave_warp"},.25f};
  Cable drive{{osc,"out"},{filter,"drive"},.5f};
  assert(audioConnect(patch,osc,filter) && audioConnect(patch,filter,output));
  assert(patch.connect(self) && patch.connect(other) && patch.connect(drive));
  auto state=patch.state();
  {
    auto matrix=state;
    Endpoint pitch{osc,"pitch"};
    auto sources=routeChoices(matrix,{},pitch,false);
    assert(sources.size()==1+kControlSources); // the existing drive path prevents a paired return
    AudioPlan delayed;
    auto cycle=matrix;
    assert(applyRouteChoice(cycle,{},{"Filter",{filter,"out"},pitch})==false); // drive also uses OSC
    assert(editRoute(cycle,drive,13));
    assert(applyRouteChoice(cycle,{},{"Filter",{filter,"out"},pitch}));
    assert(compileAudioPlan(cycle,delayed) && delayed.return_filter[0]==1);
    assert(!(delayed.dependencies()[0] & (1ull<<AudioPlan::kGenerators)));
    assert(applyRouteChoice(matrix,{},{"LFO",{},pitch,14}));
    auto added=matrix.cables.back();
    assert(added.amount==.5f && graphHasControlSource(matrix,"lfo_1"));
    assert(editRoute(matrix,added,48));
    assert(editRoute(matrix,matrix.cables.back(),12));
    added=matrix.cables.back();
    assert(applyRouteChoice(matrix,added,{"OSC",{osc,"out"},pitch}));
    assert(!applyRouteChoice(matrix,added,{"stale",{},pitch,4}));
    auto moved=matrix.cables.back();
    assert(moved.depth_source==28 && moved.amount==-.5f);
    auto targets=routeChoices(matrix,moved,{},true);
    for(auto& choice:targets) assert(!(choice.target==self.to) && !(choice.target==pitch));
    assert(applyRouteChoice(matrix,moved,{"Cutoff",moved.from,{filter,"cutoff"}}));
    auto before=matrix.cables;
    assert(!applyRouteChoice(matrix,matrix.cables.back(),{"Return",{filter,"out"},pitch}));
    assert(!applyRouteChoice(matrix,{},{"Selector",{osc,"out"},{osc,"distortion_type"}}));
    assert(before==matrix.cables);
    for(int i=0;i<4;++i) assert(applyRouteChoice(matrix,{},{"macro",{},pitch,i}));
    assert(routeChoices(matrix,{},pitch,false).empty());
    assert(!applyRouteChoice(matrix,{},{"overflow",{},pitch,4}));
  }
  AudioPlan initial,scaled;
  assert(compileAudioPlan(state,initial));
  assert(editRoute(state,self,9) && editRoute(state,other,2));
  assert(!editRoute(state,self,13)); // stale selection
  assert(!editRoute(state,state.cables[0],9)); // audio wire
  auto routes=graphRoutes(state);
  assert(routes.size()==3 && routes[0].signal==RouteView::Signal::Audio);
  assert(routes[1].signal==RouteView::Signal::Control && routes[1].scope==Scope::Voice);
  assert(routes[2].rate==RouteView::Rate::Block);
  assert(compileAudioPlan(state,scaled) && !(initial==scaled));
  assert(scaled.wave_warp[0][0].depth_source==8 && scaled.wave_warp[0][1].depth_source==1);
  assert(scaled.control_mask==((1ull<<8)|(1ull<<7)|1ull));
  assert(graphHasControlSource(state,"macro_control_8"));
  assert(patch.load(state) && patch.setDepth(self.from,self.to,.75f));
  assert(graphRoutes(patch.state())[0].cable.depth_source==8);
  assert(!editRoute(state,routes[0].cable,21+kControlSources));
  for(const char* key:{"pitch","phase","level","wave_warp","spectral_warp"}) {
    PatchGraph test;
    auto id=test.add(audioModule(Kind::Oscillator));
    auto out=test.add(audioModule(Kind::Master));
    assert(audioConnect(test,id,out) && test.connect({{id,"out"},{id,key},-.75f}));
    auto copy=test.state();
    for(int slot=9;slot<=kControlSources;++slot) {
      assert(editRoute(copy,graphRoutes(copy)[0].cable,20+slot));
      AudioPlan plan;
      assert(compileAudioPlan(copy,plan) && plan.control_mask==(1ull<<(slot-1)));
      assert(graphHasControlSource(copy,controlSourceSpec(slot-1).binding));
    }
    copy.cables.back().depth_source=kControlSources+1;
    assert(!test.load(copy));
  }
  for(int slot=9;slot<=kControlSources;++slot) {
    assert(editRoute(state,graphRoutes(state)[1].cable,20+slot));
    assert(compileAudioPlan(state,scaled) && scaled.wave_warp[0][1].depth_source==slot);
    assert(graphHasControlSource(state,controlSourceSpec(slot-1).binding));
    assert(scaled.control_mask & (1ull<<(slot-1)));
  }
  assert(editRoute(state,graphRoutes(state)[1].cable,13) && graphRoutes(state).size()==2);
  assert(!graphHasControlSource(state,"macro_control_1"));
  state.cables[0].depth_source=1;
  auto last=scaled;
  assert(!patch.load(state) && !compileAudioPlan(state,scaled) && last==scaled);
  std::cout<<"Route ownership, independent depths, stale edits and audio rejection passed\n";
}
