// VitaMod contributors. GPL-3.0-or-later.
#pragma once
#include "JuceHeader.h"
#include <algorithm>
#include <cmath>

inline void scrollVitaRack(Viewport& viewport,const MouseWheelDetails& wheel) {
  auto* content=viewport.getViewedComponent();
  if(!content) return;
  bool horizontal=content->getWidth()>viewport.getWidth() && content->getHeight()<=viewport.getHeight();
  float delta=horizontal && wheel.deltaX!=0.f ? wheel.deltaX : wheel.deltaY;
  if(delta==0.f) return;
  int extent=horizontal?viewport.getWidth():viewport.getHeight();
  int amount=int(std::round(delta*std::max(120,extent)));
  if(!amount) amount=delta>0?1:-1;
  if(horizontal) viewport.setViewPosition(viewport.getViewPositionX()-amount,0);
  else viewport.setViewPosition(0,viewport.getViewPositionY()-amount);
}
