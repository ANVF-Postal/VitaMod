// VitaMod contributors. GPL-3.0-or-later.
// g++ -std=c++17 -pthread -Itools/modular tools/tests/instance_stress.cpp -o instance_stress
#ifdef NDEBUG
#undef NDEBUG
#endif
#include "instance_exchange.h"
#include <cassert>
#include <thread>
#include <iostream>
using namespace vita_mod;
static const auto editor=std::this_thread::get_id();
static int live=0,peak=0;
struct Batch {
  ModuleId id=0;
  unsigned history=0;
  Batch(){assert(std::this_thread::get_id()==editor);peak=std::max(peak,++live);}
  ~Batch(){assert(std::this_thread::get_id()==editor);--live;}
};
int main(){
  InstanceExchange<Batch> e;
  AudioPlan p,q;
  p.explicit_graph=true;
  auto make=[&](int i,Batch& b){b.id=p.instances[i];return true;};
  p.instances[8]=1;
  assert(e.publish(p,4,make)&&e.consume(q));
  e.get(8,1)->history=77;
  assert(e.publish(p,4,make)&&e.consume(q)&&e.get(8,1)->history==77&&e.get(8,0)->history==0);
  assert(e.publish(p,4,make,true)&&e.consume(q)&&e.get(8,1)->history==0);
  e.get(8,1)->history=77;
  p.instances[8]=2;
  assert(!e.publish(p,4,[](int,Batch&){return false;}));
  assert(!e.consume(q)&&e.get(8,1)->history==77);
  assert(e.publish(AudioPlan{},4,make)&&e.publish(p,4,make));
  assert(e.consume(q)&&e.get(8,1)->history==0);
  e.collect();assert(live==4);
  unsigned reads=0;
  std::thread audio([&]{
    while(q.instances[8]<100000) {
      if(e.consume(q)) ++reads;
      for(int v=0;v<4;++v){
        auto a=e.get(8,v),b=e.get(AudioPlan::kGenerators+4,v);
        assert(a->id==q.instances[8]);a->history++;
        assert((b?b->id:0)==q.instances[AudioPlan::kGenerators+4]);
      }
    }
  });
  for(int i=3;i<=100000;++i) {
    p.instances[8]=i;
    p.instances[AudioPlan::kGenerators+4]=(i%2)?i+100000:0;
    assert(e.publish(p,4,make));e.collect();
  }
  audio.join();
  assert(e.publish(AudioPlan{},4,make)&&e.consume(q));
  e.collect();assert(!live&&peak<=24);
  std::cout<<reads<<" snapshots, peak batches "<<peak<<", live after removal "<<live<<std::endl;
}
