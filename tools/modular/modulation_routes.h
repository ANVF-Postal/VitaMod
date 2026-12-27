// VitaMod contributors. GPL-3.0-or-later.
#pragma once
#include "modular_audio_editor.h"

namespace vita_mod {
// A snapshot for inspection and editing only. The native bank and the graph
// remain the sole owners of their respective render paths.
struct RouteView {
  enum class Signal { Audio, Control };
  enum class Rate { Block, Sample };
  int native_slot=-1;
  Cable cable;
  std::string source, target;
  Signal signal=Signal::Control;
  Rate rate=Rate::Sample;
  Scope scope=Scope::Voice;
  std::string label() const {
    std::string owner=native_slot<0?"Patch ":"#"+std::to_string(native_slot+1)+" ";
    return owner+source+" > "+target;
  }
  std::string details() const {
    return std::string(signal==Signal::Audio?"Audio":"Control")+
      (scope==Scope::Voice?" / voice":" / global")+(rate==Rate::Block?" / block":" / sample");
  }
};

inline std::vector<RouteView> graphRoutes(const GraphState& graph) {
  std::vector<RouteView> routes;
  for(const auto& c:graph.cables) {
    if(!parameterEndpoint(graph,c.to.module,c.to.port).module) continue;
    RouteView r;
    r.cable=c;
    for(const auto& m:graph.modules) {
      if(m.id==c.from.module) {
        r.source=m.name;
        r.scope=m.scope;
        if(!isControlSourceModule(m)) r.signal=RouteView::Signal::Audio;
      }
      if(m.id==c.to.module) r.target=m.name+" "+c.to.port;
    }
    const auto& key=c.to.port;
    if(key=="spectral_warp" || (filterParamIndex(key)>=0 && key!="mix" &&
       key!="formant_x" && key!="formant_y" && key!="formant_transpose"))
      r.rate=RouteView::Rate::Block;
    routes.push_back(r);
  }
  return routes;
}

// Reading the native bank must never create a second render path.
template<class Bank>
inline std::vector<RouteView> allRoutes(const GraphState& state,Bank& bank,int slots) {
    auto routes=graphRoutes(state);
    for(int i=0;i<slots;++i) {
      auto* c=bank.atIndex(i);
      if(c->source_name.empty() || c->destination_name.empty()) continue;
      RouteView r;
      r.native_slot=i;
      r.source=c->source_name;
      r.target=c->destination_name;
      r.scope=c->modulation_processor->isPolyphonicModulation()?vita_mod::Scope::Voice:vita_mod::Scope::Global;
      if(c->modulation_processor->isControlRate()) r.rate=RouteView::Rate::Block;
      routes.push_back(r);
    }
    return routes;
}

// Actions 1..9 select constant or macro scaling. Keep endpoint identity,
// cable order and sibling depths unchanged across edits.
inline bool editRoute(GraphState& graph,const Cable& match,int action) {
  for(auto it=graph.cables.begin();it!=graph.cables.end();++it) {
    if(!(*it==match) || !parameterEndpoint(graph,it->to.module,it->to.port).module) continue;
    if(action>=29 && action<=20+kControlSources && it->from.module!=it->to.module)
      it->depth_source=action-20;
    else if(action>=1 && action<=9) it->depth_source=action-1;
    else if(action==10) it->amount=std::max(-1.f,it->amount-.05f);
    else if(action==11) it->amount=std::min(1.f,it->amount+.05f);
    else if(action==12) it->amount=-it->amount;
    else if(action==13) graph.cables.erase(it);
    else return false;
    return true;
  }
  return false;
}
}
