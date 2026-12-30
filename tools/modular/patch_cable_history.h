// VitaMod contributors. GPL-3.0-or-later.
#pragma once
#include "modular_audio_editor.h"

namespace vita_mod {
// Editor-only transactions. A control node may be created with a cable,
// but restoring a voice module also needs its assets and parameter values.
class PatchCableHistory {
  std::deque<GraphState> past_,future_;
  bool dragging_=false,recorded_=false;
  static bool sameRack(const GraphState& a,const GraphState& b) {
    auto changed=[](const GraphState& x,const GraphState& y) {
      for(const auto& m:x.modules) {
        if(isControlSourceModule(m)) continue;
        auto it=std::find_if(y.modules.begin(),y.modules.end(),[&](const Module& n){return n.id==m.id;});
        if(it==y.modules.end() || it->kind!=m.kind || it->host_binding!=m.host_binding ||
           it->sample_source!=m.sample_source) return true;
      }
      return false;
    };
    return !changed(a,b) && !changed(b,a);
  }
 public:
  void clear() { past_.clear(); future_.clear(); dragging_=recorded_=false; }
  void beginDrag() { dragging_=true; recorded_=false; }
  void endDrag() { dragging_=recorded_=false; }
  bool available(bool redo) const { return !dragging_ && !(redo?future_:past_).empty(); }
  void record(const GraphState& before,const GraphState& after) {
    if(!sameRack(before,after)) { clear(); return; }
    if(before.cables==after.cables) return;
    future_.clear();
    if(dragging_ && recorded_) return;
    past_.push_back(before);
    if(past_.size()>64) past_.pop_front();
    recorded_=dragging_;
  }
  template<class Publish>
  bool step(bool redo,const GraphState& current,Publish publish) {
    if(!available(redo)) return false;
    auto& from=redo?future_:past_;
    auto& to=redo?past_:future_;
    GraphState target=from.back();
    target.next_id=std::max(target.next_id,current.next_id);
    GraphState previous=current;
    if(!publish(target)) return false;
    to.push_back(std::move(previous));
    from.pop_back();
    return true;
  }
};
}
