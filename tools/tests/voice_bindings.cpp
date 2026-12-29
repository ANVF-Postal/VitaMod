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
{
 AudioPlan p{};
 constexpr int f=AudioPlan::kGenerators;
 constexpr uint64_t filter=1ull<<f;
 std::array<uint64_t,AudioPlan::kSources> deps{};
 deps[f]=1;
 deps[0]=2;
 deps[1]=4;
 deps[3]=16;
 p.routes[0]=AudioPlan::filterBit(0);
 assert(!p.audibleSources(deps,~0ull));
 p.routes[f]=AudioPlan::kEffects;
 assert(p.audibleSources(deps,~0ull)==(filter|7));
 assert(p.audibleSources(deps,~2ull)==(filter|1));
 p.routes[f]=0;
 p.routes[0]=AudioPlan::kMaster;
 p.return_filter[0]=1;
 assert(p.audibleSources(deps,~0ull)==(filter|7));
 deps[2]=1;
 assert(p.audibleSources(deps,~0ull)==(filter|7));
}
for(auto kind:{Kind::Oscillator,Kind::Filter}){
 int max=kVoiceBudget;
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
assert(plan.filter(7)==(AudioPlan::kEffects|AudioPlan::kMaster) && plan.dependencies()[AudioPlan::kGenerators+7]==65535);
std::cout<<"All 16 OSCs into F8, then OUT and FX. Plan bytes "<<sizeof(plan)<<std::endl;
for(int count=0;count<=kVoiceBudget;count++) {
  PatchGraph rack;
  auto sink=rack.add(audioModule(Kind::Master));
  for(int i=0;i<kVoiceBudget;i++) {
    auto kind=i<count?Kind::Oscillator:Kind::Filter;
    auto id=rack.add(audioModule(kind,i));
    assert(id && audioConnect(rack,id,sink));
  }
  assert(compileAudioPlan(rack.state(),plan));
  assert(plan.renderDependencies(~0ull,~0ull)==plan.dependencies());
  assert(plan.oscillator_count==count && plan.direct_only==(count==kVoiceBudget));
  for(int slot=0;slot<count;++slot) assert(plan.oscillator_slots[slot]==slot);
  auto original=plan;
  assert(rack.add(audioModule(count?Kind::Filter:Kind::Oscillator,0)));
  assert(!compileAudioPlan(rack.state(),plan) && original==plan);
}
{
  PatchGraph sparse;
  auto high=sparse.add(audioModule(Kind::Oscillator,23));
  auto low=sparse.add(audioModule(Kind::Oscillator,1));
  auto master=sparse.add(audioModule(Kind::Master));
  assert(audioConnect(sparse,high,master) && compileAudioPlan(sparse.state(),plan));
  assert(plan.direct_only && plan.oscillator_count==2 && plan.oscillator_slots[0]==1 && plan.oscillator_slots[1]==23);
  assert(sparse.connect({{low,"out"},{high,"wave_warp"},.5f}) && compileAudioPlan(sparse.state(),plan));
  assert(!plan.direct_only && plan.modulated_oscillators==(1u<<23));
  assert(sparse.erase(low)==EditResult::Changed && compileAudioPlan(sparse.state(),plan));
  assert(plan.direct_only && !plan.modulated_oscillators && plan.oscillator_count==1);
}
std::cout<<"All 25 rack splits and transactional overflow rejection passed\n";
}
