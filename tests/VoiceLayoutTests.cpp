// SPDX-License-Identifier: GPL-3.0-or-later
#include "VoiceLayout.h"
#include <cstdlib>
#include <iostream>
using namespace vitamod::ui;
void check(bool ok){if(!ok){std::cerr<<"Voice layout invariant failed\n";std::exit(1);}}
int main(){
 for(auto bounds:{Rect{12,68,1096,627},Rect{12,68,1512,797},Rect{12,68,1876,1097}}){
  const auto l=voiceLayout(bounds);
  auto inside=[&](Rect r){return r.w>0&&r.h>0&&r.x>=bounds.x&&r.y>=bounds.y&&r.right()<=bounds.right()&&r.bottom()<=bounds.bottom();};
  for(auto r:{l.macros,l.generators,l.filters,l.navigator,l.modulators,l.performance,l.keyboard})check(inside(r));
  check(l.macros.right()<l.generators.x&&l.generators.right()<l.navigator.x);
  check(l.generators.bottom()<l.filters.y&&l.filters.bottom()<l.keyboard.y);
  check(l.navigator.right()<l.modulators.x&&l.navigator.y==l.modulators.y&&l.navigator.bottom()==l.modulators.bottom());
  check(l.noteSources[0].x==l.navigator.x&&l.noteSources[7].right()+2==l.modulators.right());
  for(int i=0;i<8;++i){auto r=l.noteSources[i];check(inside(r)&&r.y>l.modulators.bottom()&&r.bottom()<l.performance.y&&r.y==l.noteSources[0].y);if(i)check(l.noteSources[i-1].right()<r.x);}
  check(l.performance.x==l.navigator.x&&l.performance.right()==l.modulators.right());
  check(l.performance.bottom()<l.keyboard.y&&l.keyboard.right()==bounds.right()&&l.keyboard.bottom()==bounds.bottom());
 }
 std::cout<<"Voice geometry passed at minimum, default and maximum sizes\n";
}
