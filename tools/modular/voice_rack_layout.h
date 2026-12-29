// VitaMod contributors. GPL-3.0-or-later.
#pragma once
#include "rack_drag_order.h"
#include <limits>
#include "voice_capacity.h"

namespace vita_mod {
constexpr int kVoiceRowBreak=-1;
// IDs 0..generators-1 are full-width (including the sampler), the rest
// are half-width processors. Neither display order nor packing changes DSP IDs.
// Persist typed host bindings instead of capacity-dependent runtime indices.
// Older racks used 1..8 for oscillators, 9 for the sampler and A..D for filters.
inline std::string encodeVoiceRack(const std::vector<int>& order,int generators) {
  std::string result="v2:";
  for(int id:order) {
    if(id==kVoiceRowBreak) result+="|";
    else if(generators==kOscillatorCapacity+2 && id==kOscillatorCapacity) result+="s";
    else if(id==generators-1) result+=(generators==kOscillatorCapacity+2?"s2":"s");
    else if(id<generators) result+="o"+std::to_string(id+1);
    else result+="f"+std::to_string(id-generators+1);
    result+=",";
  }
  return result;
}
inline std::vector<int> decodeVoiceRack(const std::string& text,const std::string& gen,
                                       const std::string& fil,int generators,int filters) {
  std::vector<int> order;
  const bool dual=generators==kOscillatorCapacity+2;
  const int sampler=generators-(dual?2:1);
  if(text.compare(0,3,"v2:")==0) {
    size_t pos=3;
    while(pos<text.size()) {
      auto end=text.find(',',pos);
      if(end==std::string::npos) end=text.size();
      char type=text[pos++];
      if(type=='|' && pos==end) order.push_back(kVoiceRowBreak);
      else if(dual && type=='s' && end==pos+1 && text[pos]=='2') order.push_back(sampler+1);
      else if(type=='s' && pos==end) order.push_back(sampler);
      else if((type=='o'||type=='f') && end>pos && end-pos<=3) {
        int slot=0;
        for(;pos<end;++pos) {
          if(text[pos]<'0'||text[pos]>'9') {slot=0;break;}
          slot=slot*10+text[pos]-'0';
        }
        if(slot>0 && slot<=(type=='o'?sampler:filters))
          order.push_back((type=='o'?0:generators)+slot-1);
      }
      pos=end+1;
    }
  } else {
    for(char c:text) {
      if(c=='|') order.push_back(kVoiceRowBreak);
      else if(c=='9') order.push_back(sampler);
      else if(c>='1' && c<='8') order.push_back(c-'1');
      else if(c>='A' && c<='D') order.push_back(generators+c-'A');
    }
  }
  // Legacy split order is a fallback for missing cards. Slot 9 was sampler.
  for(int i:decodeRackSlots(gen,9)) order.push_back(i==8?sampler:i);
  for(int i=8;i<sampler;++i) order.push_back(i);
  if(dual) order.push_back(sampler+1);
  for(int i:decodeRackSlots(fil,filters)) order.push_back(generators+i);
  std::vector<int> result;
  for(int id:order) {
    if(id==kVoiceRowBreak) {
      if(!result.empty() && result.back()!=kVoiceRowBreak) result.push_back(id);
    } else if(id>=0 && id<generators+filters && std::find(result.begin(),result.end(),id)==result.end()) result.push_back(id);
  }
  return result;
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
    if(id==kVoiceRowBreak) { flush(); continue; }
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
// When lifting a full-width card, capture the existing filter rows as units.
// Flattening uses an explicit break only when a singleton would otherwise join
// the next filter row, so even adjacent half rows retain their identities.
inline std::vector<std::vector<int>> voiceRackRows(const std::vector<int>& order,const std::vector<int>& heights,
                                                  int generators,int width,int gap) {
  auto layout=layoutVoiceRack(order,heights,generators,width,gap);
  std::vector<std::vector<int>> rows;
  int y=-1;
  for(int id:order) {
    if(id<0 || id>=int(heights.size()) || heights[id]<=0) continue;
    auto r=layout.cards[id];
    if(r.y!=y) { rows.push_back({}); y=r.y; }
    rows.back().push_back(id);
  }
  return rows;
}
inline std::vector<int> flattenVoiceRows(const std::vector<std::vector<int>>& rows,int generators) {
  std::vector<int> result;
  for(size_t i=0;i<rows.size();++i) {
    const auto& row=rows[i];
    result.insert(result.end(),row.begin(),row.end());
    if(row.size()==1 && row.front()>=generators && i+1<rows.size() && rows[i+1].front()>=generators)
      result.push_back(kVoiceRowBreak);
  }
  return result;
}
inline bool moveFullVoiceRowAt(std::vector<int>& order,const std::vector<int>& heights,int generators,
                               int width,int gap,int id,int y) {
  auto rows=voiceRackRows(order,heights,generators,width,gap);
  auto found=std::find_if(rows.begin(),rows.end(),[id](const std::vector<int>& r){return r.size()==1&&r.front()==id;});
  if(found==rows.end()) return false;
  int old=int(found-rows.begin()); rows.erase(found);
  auto score=[&](const std::vector<int>& trial) {
    double d=double(y-layoutVoiceRack(trial,heights,generators,width,gap).cards[id].y); return d*d;
  };
  double best=score(order); int best_index=old;
  std::vector<int> chosen=order;
  for(int i=0;i<=int(rows.size());++i) {
    auto trial=rows; trial.insert(trial.begin()+i,std::vector<int>{id});
    auto flattened=flattenVoiceRows(trial,generators);
    double distance=score(flattened);
    if(distance+16<best) {best=distance;best_index=i;chosen=std::move(flattened);}
  }
  if(best_index==old) return false;
  order=std::move(chosen); return true;
}
inline bool moveVoiceRackAt(std::vector<int>& order,const std::vector<int>& heights,int generators,
                           int width,int gap,int id,int x,int y) {
  if(id<generators) return moveFullVoiceRowAt(order,heights,generators,width,gap,id,y);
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
// Scroll by precisely the movement of the picker header, allowing spare
// trailing space when necessary so repeated clicks remain under the pointer.
inline int voicePickerScrollOffset(int old_header,int old_scroll,int new_header) {
  return std::max(0,old_scroll+new_header-old_header);
}
inline int voicePickerContentHeight(int natural,int viewport,int target_scroll) {
  return std::max(natural,viewport+std::max(0,target_scroll));
}
inline void insertVoiceRackAfter(std::vector<int>& order,int id,int after) {
  order.erase(std::remove(order.begin(),order.end(),id),order.end());
  auto it=std::find(order.begin(),order.end(),after);
  order.insert(it==order.end()?order.end():it+1,id);
}
inline std::vector<int> mergeVoiceRackOrder(const std::vector<int>& complete,const std::vector<int>& visible) {
  std::vector<int> result; size_t n=0;
  for(int id:complete) {
    if(id==kVoiceRowBreak) continue;
    if(std::find(visible.begin(),visible.end(),id)!=visible.end()) {
      while(n<visible.size() && visible[n]==kVoiceRowBreak) {result.push_back(visible[n++]);}
      if(n<visible.size()) result.push_back(visible[n++]);
    } else result.push_back(id);
  }
  return result;
}
}
