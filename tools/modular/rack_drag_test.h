// VitaMod contributors. GPL-3.0-or-later.
#pragma once
#include "rack_drag_order.h"
namespace vita_mod {
inline bool rackDragTest() {
  std::vector<int> order{0,1,2};
  std::vector<int> heights{80,140,100};
  if(!reorderRackAt(order,heights,4,0,130) || order!=std::vector<int>({1,0,2})) return false;
  if(reorderRackAt(order,heights,4,0,130)) return false;
  if(!reorderRackAt(order,heights,4,0,240) || order!=std::vector<int>({1,2,0})) return false;
  if(!reorderRackAt(order,heights,4,0,0) || order!=std::vector<int>({0,1,2})) return false;
  if(rackTargets(order,heights,4)!=std::vector<int>({0,84,228})) return false;
  if(completeRackOrder({7,0,7,3,99},8)!=std::vector<int>({7,0,3,1,2,4,5,6})) return false;
  std::vector<int> equal{0,1,2};
  if(!reorderRackAt(equal,{100,100,100},4,0,208) || equal!=std::vector<int>({1,2,0})) return false;
  if(!reorderRackAt(equal,{100,100,100},4,0,0) || equal!=std::vector<int>({0,1,2})) return false;
  std::vector<int> unequal{0,1};
  if(!reorderRackAt(unequal,{250,60},4,0,64) || unequal!=std::vector<int>({1,0})) return false;
  if(decodeRackSlots("38124567",9)!=std::vector<int>({2,7,0,1,3,4,5,6,8})) return false;
  if(encodeRackSlots(decodeRackSlots("938124567",9))!="938124567") return false;
  if(decodeRackSlots("3142",4)!=std::vector<int>({2,0,3,1})) return false;
  int y=0;
  for(int i=0;i<50;++i) y=slideRackY(y,500);
  if(y!=500) return false;
  for(int i=0;i<50;++i) y=slideRackY(y,0);
  return y==0;
}
}
