// VitaMod contributors. GPL-3.0-or-later.
// g++ -std=c++17 -Itools/modular tools/tests/voice_bindings.cpp -o voice_bindings
#ifdef NDEBUG
#undef NDEBUG
#endif
#include "voice_capacity.h"
#include "modular_audio_editor.h"
#include <iostream>
#include <cassert>
using namespace vita_mod;
int main(){
for(auto kind:{Kind::Oscillator,Kind::Filter}){
 int max=kind==Kind::Oscillator?16:8;
 for(int i=0;i<max;i++) {
  auto m=audioModule(kind,i);
  for(auto field:{"_level","_rack_present","_on","_transpose","_cutoff"})
   assert(patchOnlyParameter(m.host_binding+field)==(i>=(kind==Kind::Oscillator?12:6)));
 }
}
PatchGraph graph;
auto out=graph.add(audioModule(Kind::Master));
auto fx=graph.add(audioModule(Kind::FxLane));
auto last=graph.add(audioModule(Kind::Filter,7));
assert(audioConnect(graph,last,out)&&audioConnect(graph,last,fx)&&audioConnect(graph,fx,out));
for(int i=0;i<16;i++) assert(audioConnect(graph,graph.add(audioModule(Kind::Oscillator,i)),last));
AudioPlan plan;assert(compileAudioPlan(graph.state(),plan));
assert(plan.filter(7)==768 && plan.dependencies()[24]==65535);
std::cout<<"All 16 OSCs into F8, then OUT and FX. Plan bytes "<<sizeof(plan)<<std::endl;
}
