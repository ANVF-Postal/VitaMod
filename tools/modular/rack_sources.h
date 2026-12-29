// VitaMod contributors. GPL-3.0-or-later.
#pragma once
#include "control_source_catalog.h"
#include <sstream>
namespace vita_mod {
// Persist stable names, independent of display text and transient button IDs.
inline std::string normalizeModulators(const std::string& order) {
  std::string result;
  if(order.size()>512) return result;
  for(size_t start=0;start<order.size();) {
    auto end=order.find(',',start);
    auto name=order.substr(start,end-start);
    int i=controlSourceIndex(name);
    if(sourceGroup(i)>=1 && sourceGroup(i)<=3 && (","+result).find(","+name+",")==std::string::npos)
      result+=name+",";
    if(end==std::string::npos) break;
    start=end+1;
  }
  return result;
}
// Patch-local identities survive reordering. A newly occupied native binding
// receives a fresh ID, even when the old occupant was the last one removed.
struct ModulatorInstances {
  uint64_t next=1;
  std::map<std::string,uint64_t> ids;
  static int group(const std::string& key) {
    int i=controlSourceIndex(key);
    int g=sourceGroup(i);
    return g>=1 && g<=3 ? g-1 : -1;
  }
  uint64_t id(const std::string& key) const {
    auto it=ids.find(key);
    return it==ids.end()?0:it->second;
  }
  ModulatorInstances(const std::string& order,const std::string& saved) {
    std::istringstream input(saved.size()<=1024?saved:std::string());
    std::set<uint64_t> seen;
    uint64_t n=0,value=0;
    std::string key;
    if(input>>n && n>0 && n<(1ull<<62)) {
      next=n;
      while(input>>key>>value)
        if(group(key)>=0 && value>0 && value<next && !id(key) && seen.insert(value).second)
          ids[key]=value;
    }
    std::map<std::string,uint64_t> active;
    std::istringstream names(normalizeModulators(order));
    while(std::getline(names,key,',')) active[key]=id(key)?id(key):next++;
    ids.swap(active);
  }
  std::string encode() const {
    std::string result=std::to_string(next);
    for(const auto& item:ids) result+=" "+item.first+" "+std::to_string(item.second);
    return result;
  }
};
struct RackSources {
  std::string order,macros;
  RackSources(const std::string& names,const std::string& macroOrder)
    : order(","+normalizeModulators(names)),macros(macroOrder) {}
  template<class Synth> explicit RackSources(Synth* synth)
    : RackSources(synth->getModulatorOrder().toStdString(),synth->getMacroRackOrder().toStdString()) {}
  bool has(int index) const {
    if(index<0 || index>=kControlSources) return false;
    if(index<8) return macros.find(char('1'+index))!=std::string::npos;
    if(index==8 || sourceGroup(index)==4) return true;
    return order.find(","+std::string(controlSourceSpec(index).binding)+",")!=std::string::npos;
  }
  bool allows(const std::string& key) const {
    for(int i=0;i<kControlSources;++i) {
      if(sourceGroup(i)==4) continue;
      std::string name=controlSourceSpec(i).binding;
      if(key==name || key.compare(0,name.size()+1,name+"_")==0) return has(i);
    }
    return true;
  }
};
}
