// VitaMod contributors. GPL-3.0-or-later.
#pragma once
#include <algorithm>
#include <cmath>
#include <vector>
#include <string>

namespace vita_mod {
inline std::vector<int> completeRackOrder(std::vector<int> order, int capacity) {
  std::vector<int> result;
  for (int slot : order)
    if (slot >= 0 && slot < capacity && std::find(result.begin(),result.end(),slot)==result.end())
      result.push_back(slot);
  for (int i=0;i<capacity;++i)
    if (std::find(result.begin(),result.end(),i)==result.end()) result.push_back(i);
  return result;
}
inline std::vector<int> decodeRackSlots(const std::string& text,int capacity) {
  std::vector<int> order;
  for(char c:text) if(c>='1' && c<='9') order.push_back(c-'1');
  return completeRackOrder(order,capacity);
}
inline std::string encodeRackSlots(const std::vector<int>& order) {
  std::string result;
  for(int slot:order) if(slot>=0 && slot<9) result+=char('1'+slot);
  return result;
}
inline std::vector<int> rackTargets(const std::vector<int>& order, const std::vector<int>& heights, int gap) {
  std::vector<int> targets(heights.size(),0);
  int y=0;
  for (int slot:order) { targets[slot]=y; y+=heights[slot]+gap; }
  return targets;
}
// The held card follows the cursor. Compare its top with the midpoint
// between its current and adjacent possible slot positions. This still
// permits dropping at either endpoint when the visual card is clamped,
// even when neighboring cards are a different height. A tiny deadband
// avoids oscillation around the midpoint.
inline bool reorderRackAt(std::vector<int>& order, const std::vector<int>& heights,
                          int gap, int slot, int top) {
  auto it=std::find(order.begin(),order.end(),slot);
  if(it==order.end()) return false;
  int index=int(it-order.begin()), next=index;
  auto targets=rackTargets(order,heights,gap);
  int moving_top=targets[slot];
  while(next+1<int(order.size())) {
    int distance=heights[order[next+1]]+gap;
    if(top<=moving_top+distance/2+1) break;
    moving_top+=distance; ++next;
  }
  while(next>0) {
    int distance=heights[order[next-1]]+gap;
    if(top>=moving_top-distance/2-1) break;
    moving_top-=distance; --next;
  }
  if(next==index) return false;
  order.erase(order.begin()+index);
  order.insert(order.begin()+next,slot);
  return true;
}
inline int slideRackY(int current,int target) {
  int delta=target-current;
  if(std::abs(delta)<=2) return target;
  int step=std::max(1,int(std::ceil(std::abs(delta)*.32)));
  return current+(delta>0?step:-step);
}
}
