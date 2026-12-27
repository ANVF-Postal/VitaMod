// VitaMod contributors. GPL-3.0-or-later.
// g++ -std=c++17 -Itools/modular tools/tests/modulation_routes.cpp -o routes
#include "modulation_routes.h"
#include <cassert>
#include <iostream>
using namespace vita_mod;
int main() {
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
  assert(!editRoute(state,routes[0].cable,57));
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
