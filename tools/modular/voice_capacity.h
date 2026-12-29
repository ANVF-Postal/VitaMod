// VitaMod contributors. GPL-3.0-or-later.
#pragma once
#include <string>
namespace vita_mod {
// The public automation layout shipped in 1.20.1 stays frozen.
constexpr int kHostOscillators=12;
constexpr int kHostFilters=6;
// Editor and engine budget. Additional controls are private preset data.
constexpr int kVoiceBudget=24;
constexpr int kOscillatorCapacity=kVoiceBudget;
constexpr int kFilterCapacity=kVoiceBudget;
static_assert(kVoiceBudget>=kHostOscillators+kHostFilters,"Legacy rack must fit");
static_assert(kOscillatorCapacity>=kHostOscillators && kFilterCapacity>=kHostFilters,"Cannot drop host bindings");
inline bool patchOnlyParameter(const std::string& name) {
  if(name=="smp1_present") return true;
  if(name.compare(0,5,"smp2_")==0) return true;
  bool osc=name.compare(0,4,"osc_")==0;
  if(!osc && name.compare(0,7,"filter_")!=0) return false;
  size_t pos=osc?4:7;
  int index=0;
  while(pos<name.size() && name[pos]>='0' && name[pos]<='9') {
    index=index*10+name[pos++]-'0';
    if(index>999) return false;
  }
  return pos<name.size() && name[pos]=='_' && index>(osc?kHostOscillators:kHostFilters);
}
}
