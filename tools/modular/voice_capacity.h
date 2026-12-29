// VitaMod contributors. GPL-3.0-or-later.
#pragma once
#include <string>
namespace vita_mod {
// The public automation layout shipped in 1.20.1 stays frozen.
constexpr int kHostOscillators=12;
constexpr int kHostFilters=6;
constexpr int kHostEnvelopes=6,kHostLfos=8,kHostRandoms=4;
// Editor and engine budget. Additional controls are private preset data.
constexpr int kVoiceBudget=24;
constexpr int kOscillatorCapacity=kVoiceBudget;
constexpr int kFilterCapacity=kVoiceBudget;
static_assert(kVoiceBudget>=kHostOscillators+kHostFilters,"Legacy rack must fit");
static_assert(kOscillatorCapacity>=kHostOscillators && kFilterCapacity>=kHostFilters,"Cannot drop host bindings");
inline bool patchOnlyParameter(const std::string& name) {
  if(name=="smp1_present") return true;
  if(name.compare(0,5,"smp2_")==0) return true;
  size_t pos=4;
  int limit=0;
  if(name.compare(0,4,"osc_")==0) limit=kHostOscillators;
  else if(name.compare(0,4,"env_")==0) limit=kHostEnvelopes;
  else if(name.compare(0,4,"lfo_")==0) limit=kHostLfos;
  else if(name.compare(0,7,"filter_")==0) { pos=7; limit=kHostFilters; }
  else if(name.compare(0,7,"random_")==0) { pos=7; limit=kHostRandoms; }
  else return false;
  int index=0;
  while(pos<name.size() && name[pos]>='0' && name[pos]<='9') {
    index=index*10+name[pos++]-'0';
    if(index>999) return false;
  }
  return pos<name.size() && name[pos]=='_' && index>limit;
}
}
