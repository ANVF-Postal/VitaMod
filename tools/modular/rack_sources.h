// VitaMod contributors. GPL-3.0-or-later.
#pragma once
#include "control_source_catalog.h"
namespace vita_mod {
// Persist stable names, independent of display text and transient button IDs.
inline std::string normalizeModulators(const std::string& order) {
  std::string result;
  if(order.size()>512) return result;
  for(size_t start=0;start<order.size();) {
    auto end=order.find(',',start);
    auto name=order.substr(start,end-start);
    int i=controlSourceIndex(name);
    if(i>=8 && i<26 && (","+result).find(","+name+",")==std::string::npos)
      result+=name+",";
    if(end==std::string::npos) break;
    start=end+1;
  }
  return result;
}
struct RackSources {
  std::string order,macros;
  RackSources(const std::string& names,const std::string& macroOrder)
    : order(","+normalizeModulators(names)),macros(macroOrder) {}
  template<class Synth> explicit RackSources(Synth* synth)
    : RackSources(synth->getModulatorOrder().toStdString(),synth->getMacroRackOrder().toStdString()) {}
  bool has(int index) const {
    if(index<0 || index>=kControlSources) return false;
    if(index<8) return macros.find(char('1'+index))!=std::string::npos;
    if(index==8 || index>=26) return true;
    return order.find(","+std::string(controlSourceSpec(index).binding)+",")!=std::string::npos;
  }
  bool allows(const std::string& key) const {
    for(int i=0;i<26;++i) {
      std::string name=controlSourceSpec(i).binding;
      if(key==name || key.compare(0,name.size()+1,name+"_")==0) return has(i);
    }
    return true;
  }
};
}
