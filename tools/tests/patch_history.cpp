// VitaMod contributors. GPL-3.0-or-later.
// g++ -std=c++17 -Itools/modular tools/tests/patch_history.cpp -o patch_history
#ifdef NDEBUG
#undef NDEBUG
#endif
#include "patch_cable_history.h"
#include <cassert>
#include <iostream>
using namespace vita_mod;
int main() {
  PatchGraph g;
  auto a=g.add(audioModule(Kind::Oscillator));
  auto b=g.add(audioModule(Kind::Master));
  assert(audioConnect(g,a,b));
  Cable feedback{{a,"out"},{a,"phase"},.25f};
  PatchCableHistory h;
  auto current=g.state();
  auto publish=[&](const GraphState& s) {
    AudioPlan plan;
    if(!compileAudioPlan(s,plan)) return false;
    current=s;
    return true;
  };
  auto commit=[&] { h.record(current,g.state()); assert(publish(g.state())); };
  assert(g.connect(feedback));
  commit();
  h.beginDrag();
  for(int i=1;i<=120;++i) {
    assert(g.setDepth(feedback.from,feedback.to,-i/120.f));
    commit();
  }
  assert(!h.available(false));
  h.endDrag();
  assert(!h.step(false,current,[](const GraphState&){return false;}));
  assert(h.step(false,current,publish) && current.cables.back().amount==.25f);
  assert(h.step(false,current,publish) && current.cables.size()==1);
  assert(h.step(true,current,publish) && current.cables.back()==feedback);
  assert(g.load(current) && g.setDepth(feedback.from,feedback.to,.5f));
  commit();
  assert(!h.available(true));
  for(int i=0;i<80;++i) {
    assert(g.setDepth(feedback.from,feedback.to,i/100.f));
    commit();
  }
  int count=0;
  while(h.step(false,current,publish)) ++count;
  assert(count==64);
  assert(g.load(current) && g.add(audioModule(Kind::Filter)));
  commit();
  assert(!h.available(false) && !h.available(true));
  std::cout<<"Depth drag grouping, rejection, redo invalidation, 64 edits and rack boundaries passed\n";
}
