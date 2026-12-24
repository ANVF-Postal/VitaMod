// VitaMod contributors. GPL-3.0-or-later.
#pragma once
#include "voice_rack_layout.h"
namespace vita_mod {
inline bool voiceRackTest() {
  const int g=9,f=4,w=800,gap=8;
  auto order=decodeVoiceRack("","938124567","3142",g,f);
  if(order!=std::vector<int>({8,2,7,0,1,3,4,5,6,11,9,12,10})) return false;
  if(decodeVoiceRack("A19B2C3D45678","","",g,f)!=std::vector<int>({9,0,8,10,1,11,2,12,3,4,5,6,7})) return false;
  auto bad=decodeVoiceRack("ZZ11AB?","938124567","3142",g,f);
  if(bad.size()!=13 || bad[0]!=0 || bad[1]!=9 || bad[2]!=10) return false;
  std::vector<int> heights(13,0); heights[0]=180; heights[1]=180; heights[8]=85;
  for(int i=9;i<13;++i) heights[i]=250;
  std::vector<int> visible={0,9,1,10,11,8};
  auto layout=layoutVoiceRack(visible,heights,g,w,gap);
  if(layout.cards[0].w!=800 || layout.cards[9].w!=396 || layout.cards[10].x!=0 ||
     layout.cards[11].x!=404 || layout.cards[1].y!=446 || layout.vacancies.size()!=1 ||
     layout.vacancies[0].after!=9 || layout.vacancies[0].rect.x!=404) return false;
  insertVoiceRackAfter(visible,12,9);
  layout=layoutVoiceRack(visible,heights,g,w,gap);
  if(layout.cards[12].x!=404 || layout.cards[12].y!=layout.cards[9].y || !layout.vacancies.empty()) return false;
  if(!moveVoiceRackAt(visible,heights,g,w,gap,12,0,layout.cards[9].y) || visible[1]!=12) return false;
  if(!moveVoiceRackAt(visible,heights,g,w,gap,1,0,0) || visible.front()!=1) return false;
  // Moving a full card through four filters may only target row boundaries.
  std::vector<int> pairs={0,9,10,11,12,8};
  for(int y=0;y<1000;y+=7) {
    moveVoiceRackAt(pairs,heights,g,w,gap,0,0,y);
    auto r=layoutVoiceRack(pairs,heights,g,w,gap);
    if(r.cards[9].y!=r.cards[10].y || r.cards[11].y!=r.cards[12].y) return false;
  }
  pairs={9,10,11,12,0,8};
  if(!moveVoiceRackAt(pairs,heights,g,w,gap,0,0,258) ||
     pairs!=std::vector<int>({9,10,0,11,12,8})) return false;
  // A singleton preceding a full card must not steal a filter from a pair
  // when the full card moves away; the explicit break survives save/reload.
  std::vector<int> mixed={9,0,10,11,8};
  if(!moveVoiceRackAt(mixed,heights,g,w,gap,0,0,700)) return false;
  auto r=layoutVoiceRack(mixed,heights,g,w,gap);
  if(r.cards[10].y!=r.cards[11].y || r.cards[9].y==r.cards[10].y ||
     std::find(mixed.begin(),mixed.end(),kVoiceRowBreak)==mixed.end()) return false;
  auto saved=mergeVoiceRackOrder(order,mixed);
  auto restored=decodeVoiceRack(encodeVoiceRack(saved,g),"","",g,f);
  if(restored!=saved) return false;
  if(voicePickerScrollOffset(300,80,480)!=260 || voicePickerContentHeight(550,400,260)!=660 ||
     voicePickerScrollOffset(300,0,100)!=0) return false;
  auto merged=mergeVoiceRackOrder(order,visible);
  if(merged.size()!=order.size()) return false;
  std::vector<int> projected; for(int id:merged) if(std::find(visible.begin(),visible.end(),id)!=visible.end()) projected.push_back(id);
  return projected==visible && decodeVoiceRack(encodeVoiceRack(merged,g),"","",g,f)==merged;
}
}
