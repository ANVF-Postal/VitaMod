// VitaMod contributors. GPL-3.0-or-later.
#pragma once
#include "modular_audio_editor.h"

namespace vita_mod {
// A snapshot for inspection and editing only. The native bank and the graph
// remain the sole owners of their respective render paths.
inline bool isDirectReturn(const GraphState& state,const Cable& cable) {
  if(cable.to.port=="in" || cable.from.module==cable.to.module) return false;
  for(const auto& c:state.cables)
    if(c.from.module==cable.to.module && c.to.module==cable.from.module && c.to.port=="in") return true;
  return false;
}
struct RouteView {
  enum class Signal { Audio, Control };
  enum class Rate { Block, Sample };
  bool delayed=false;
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
    if(delayed) return rate==Rate::Block?"Feedback / previous block":"Feedback / one sample";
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
    r.delayed=c.from.module==c.to.module || isDirectReturn(graph,c);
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

// Matrix changes are made on a candidate graph. A failed replacement
// leaves the original cable, its summing order and its scale intact.
struct RouteChoice {
  std::string label;
  Endpoint source,target;
  int control=-1;
};
inline bool applyRouteChoice(GraphState& state,const Cable& original,const RouteChoice& choice) {
  if(!parameterEndpoint(state,choice.target.module,choice.target.port).module) return false;
  GraphState next=state;
  Endpoint from=choice.source;
  if(choice.control>=0) {
    if(choice.control>=kControlSources) return false;
    auto spec=controlSourceModule(choice.control);
    auto id=boundModule(next,spec);
    if(!id) {
      PatchGraph graph;
      if(!graph.load(next) || !(id=graph.add(spec))) return false;
      next=graph.state();
    }
    from={id,"out"};
  }
  if(!from.module) return false;
  if(original.from.module) {
    if(!parameterEndpoint(state,original.to.module,original.to.port).module ||
       (original.from==from && original.to==choice.target)) return false;
    auto found=std::find(next.cables.begin(),next.cables.end(),original);
    if(found==next.cables.end()) return false;
    found->from=from;
    found->to=choice.target;
  } else next.cables.push_back({from,choice.target,.5f});
  AudioPlan plan;
  if(!compileAudioPlan(next,plan)) return false;
  state=std::move(next);
  return true;
}

inline std::vector<RouteChoice> routeChoices(const GraphState& state,const Cable& original,
                                              Endpoint target,bool changeTarget) {
  std::vector<RouteChoice> result;
  // Validate once per menu, then check reachability and capacity per choice.
  // The accepted edit still goes through the complete plan compiler.
  PatchGraph base;
  if(!base.load(state) || (original.from.module && !base.disconnect(original))) return result;
  auto consider=[&](RouteChoice choice) {
    auto from=choice.source;
    if(choice.control>=0)
      from={boundModule(state,controlSourceModule(choice.control)),"out"};
    if(original.from.module && original.from==from && original.to==choice.target) return;
    int used=0;
    for(const auto& c:base.state().cables) if(c.to==choice.target) ++used;
    if(used>=AudioPlan::kModInputs) return;
    if(from.module && !base.canConnect({from,choice.target,.5f})) return;
    if(from.module && (changeTarget || choice.control<0)) {
      auto check=state;
      if(!applyRouteChoice(check,original,choice)) return;
    }
    if(from.module && from.module!=choice.target.module && isDirectReturn(state,{from,choice.target}))
      choice.label+=" (feedback)";
    result.push_back(std::move(choice));
  };
  for(const auto& m:state.modules) {
    for(const auto& port:m.ports) {
      if(changeTarget && port.kind==PortKind::Parameter && port.audio_rate)
        consider({m.name+" "+port.key,original.from,{m.id,port.key}});
      else if(!changeTarget && port.kind==PortKind::AudioOut && m.scope==Scope::Voice)
        consider({m.name+(m.id==target.module?" (feedback)":""),{m.id,port.key},target});
    }
  }
  if(!changeTarget) for(int i=0;i<kControlSources;++i)
    consider({controlSourceSpec(i).name,{},target,i});
  return result;
}

// Actions 1..9 select constant or macro scaling. Keep endpoint identity,
// cable order and sibling depths unchanged across edits.
inline bool editRoute(GraphState& graph,const Cable& match,int action) {
  for(auto it=graph.cables.begin();it!=graph.cables.end();++it) {
    if(!(*it==match) || !parameterEndpoint(graph,it->to.module,it->to.port).module) continue;
    if(action>=29 && action<=20+kControlSources)
      it->depth_source=action-20;
    else if(action>=1 && action<=9) it->depth_source=action-1;
    else if(action==10) it->amount=std::max(-1.f,it->amount-.05f);
    else if(action==11) it->amount=std::min(1.f,it->amount+.05f);
    else if(action==12) it->amount=-it->amount;
    else if(action==14 || action==15)
      it->amount=std::max(-1.f,std::min(1.f,it->amount+(action==14?-.01f:.01f)));
    else if(action==17) it->amount=0.f;
    else if(action==13) graph.cables.erase(it);
    else return false;
    return true;
  }
  return false;
}
}
