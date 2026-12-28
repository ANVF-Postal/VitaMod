// VitaMod contributors. GPL-3.0-or-later.
#pragma once
#include <cmath>
#include <vector>
namespace vita_mod {
// The callers supply their own coordinate system and clipping rectangle.
// Try equal spacing on each ring before filling any surviving edge arcs.
inline std::vector<Rectangle<int>> depthLayout(Point<float> centre,float radius,
    Rectangle<int> clip,int count,int size,const std::vector<Rectangle<int>>& reserved) {
  std::vector<Rectangle<int>> result;
  if(count<=0 || clip.isEmpty()) return result;
  result.reserve(count);
  const int minSize=std::min(16,size);
  for(;size>=minSize && size>0;size-=2) {
    result.clear();
    for(int layer=0;layer<10 && int(result.size())<count;++layer) {
      float r=radius+size*.63f+layer*(size+4.f);
      auto attempt=[&](float angle) {
        Rectangle<int> bounds(int(std::round(centre.x+std::cos(angle)*r))-size/2,
                              int(std::round(centre.y+std::sin(angle)*r))-size/2,size,size);
        if(!clip.contains(bounds)) return;
        for(auto& rect:reserved) if(rect.expanded(2).intersects(bounds)) return;
        for(auto& rect:result) if(rect.expanded(2).intersects(bounds)) return;
        result.push_back(bounds);
      };
      int remaining=count-int(result.size());
      int capacity=std::max(1,int(6.283185f*r/(1.42f*size+3.f)));
      int slots=std::min(remaining,capacity);
      for(int j=0;j<slots;++j) attempt(-.785398f+6.283185f*j/slots);
      for(int j=0;j<48 && int(result.size())<count;++j) attempt(-.785398f+6.283185f*j/48);
    }
    if(int(result.size())==count) return result;
  }
  return {};
}
}
