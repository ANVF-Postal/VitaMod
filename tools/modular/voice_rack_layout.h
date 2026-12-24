// VitaMod contributors. GPL-3.0-or-later.
#pragma once
#include "rack_drag_order.h"
#include <limits>

namespace vita_mod {
// IDs 0..generators-1 are full-width (including the sampler), the rest
// are half-width processors. Neither display order nor packing changes DSP IDs.
inline std::string encodeVoiceRack(const std::vector<int>& order) {
  std::string result;
  for(int id:order) if(id>=0 && id<35) result+=id<9?char('1'+id):char('A'+id-9);
  return result;
}
inline std::vector<int> decodeVoiceRack(const std::string& text,const std::string& gen,
                                       const std::string& fil,int generators,int filters) {
  std::vector<int> order;
  if(!text.empty()) {
    for(char c:text) {
      if(c>='1' && c<='9') order.push_back(c-'1');
      else if(c>='A' && c<='Z') order.push_back(9+c-'A');
    }
  }
  // Legacy order is also the fallback for missing/invalid entries.
  for(int i:decodeRackSlots(gen,generators)) order.push_back(i);
  for(int i:decodeRackSlots(fil,filters)) order.push_back(generators+i);
  return completeRackOrder(order,generators+filters);
}
struct VoiceRackRect { int x=0,y=0,w=0,h=0; };
struct VoiceRackVacancy { int after=-1; VoiceRackRect rect; };
struct VoiceRackLayout {
  std::vector<VoiceRackRect> cards;
  std::vector<VoiceRackVacancy> vacancies;
  int end=0;
};
inline VoiceRackLayout layoutVoiceRack(const std::vector<int>& order,const std::vector<int>& heights,
                                      int generators,int width,int gap) {
  VoiceRackLayout layout;
  layout.cards.resize(heights.size());
  int y=0,left=-1,half=std::max(1,(width-gap)/2),right=half+gap;
  auto flush=[&] {
    if(left<0) return;
    int h=heights[left];
    layout.vacancies.push_back({left,{right,y,std::max(1,width-right),h}});
    y+=h+gap; left=-1;
  };
  for(int id:order) {
    if(id<0 || id>=int(heights.size()) || heights[id]<=0) continue;
    int h=heights[id];
    if(id<generators) {
      flush(); layout.cards[id]={0,y,width,h}; y+=h+gap;
    } else if(left<0) {
      left=id; layout.cards[id]={0,y,half,h};
    } else {
      layout.cards[id]={right,y,std::max(1,width-right),h};
      y+=std::max(h,heights[left])+gap; left=-1;
    }
  }
  flush(); layout.end=y;
  return layout;
}
inline bool moveVoiceRackAt(std::vector<int>& order,const std::vector<int>& heights,int generators,
                           int width,int gap,int id,int x,int y) {
  auto it=std::find(order.begin(),order.end(),id);
  if(it==order.end()) return false;
  int old=int(it-order.begin());
  auto without=order; without.erase(without.begin()+old);
  auto score=[&](const std::vector<int>& trial) {
    auto r=layoutVoiceRack(trial,heights,generators,width,gap).cards[id];
    double dx=id<generators?0.0:double(x-r.x),dy=double(y-r.y);
    return dx*dx+dy*dy;
  };
  double best=score(order); int best_index=old;
  for(int i=0;i<=int(without.size());++i) {
    auto trial=without; trial.insert(trial.begin()+i,id);
    double distance=score(trial);
    if(distance+16<best) { best=distance; best_index=i; }
  }
  if(best_index==old) return false;
  without.insert(without.begin()+best_index,id); order=std::move(without); return true;
}
inline void insertVoiceRackAfter(std::vector<int>& order,int id,int after) {
  order.erase(std::remove(order.begin(),order.end(),id),order.end());
  auto it=std::find(order.begin(),order.end(),after);
  order.insert(it==order.end()?order.end():it+1,id);
}
inline std::vector<int> mergeVoiceRackOrder(const std::vector<int>& complete,const std::vector<int>& visible) {
  auto result=complete; size_t n=0;
  for(auto& id:result) if(std::find(visible.begin(),visible.end(),id)!=visible.end()) id=visible[n++];
  return result;
}
}
