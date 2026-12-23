#include "modular_audio_plan.h"
#include <thread>
#include <atomic>
#include <iostream>
int main() {
  vita_mod::AudioPlanExchange exchange;
  vita_mod::AudioPlan a,b;
  a.generators=0x8000000000000011ULL; a.filters=0x12345678;
  b.generators=0x8000000000000022ULL; b.filters=0x87654321;
  a.setAmplitude(0,7,0.75f); b.setAmplitude(7,1,-0.5f); vita_mod::AudioPlan::setMod(a.pitch,0,7,.4f); vita_mod::AudioPlan::setMod(b.phase,7,1,-.9f); vita_mod::AudioPlan::addMod(a.cutoff,3,12,.75f); vita_mod::AudioPlan::addMod(a.cutoff,3,8,-.2f); vita_mod::AudioPlan::addMod(b.pitch,7,10,.5f); exchange.publish(a);
  std::atomic<bool> done{false}; std::atomic<bool> ok{true};
  std::thread writer([&]{for(int i=0;i<250000;++i)exchange.publish(i%2?a:b); done.store(true);});
  unsigned long reads=0, retries=0;
  do {
    vita_mod::AudioPlan p;
    if(exchange.tryRead(p)){++reads;if(!(p==a)&&!(p==b))ok.store(false);}
    else ++retries;
  } while(!done.load());
  writer.join();
  std::cout<<"Concurrent plan publication: "<<(ok.load()?"passed":"failed")<<"; coherent reads "<<reads<<", deferred "<<retries<<"\n";
  return ok.load()?0:1;
}
