// VitaMod contributors. GPL-3.0-or-later.
#pragma once
#include "voice_utilities.h"
#include <limits>
#include <initializer_list>

namespace vita_mod {
inline bool voiceUtilitiesSelfTest() {
  SampleDelay left,right;
  int n=0;
  for(int block:{3,1,7,64}) {
    for(int i=0;i<block;++i,++n) {
      // Impulse on the final sample of block one, then negative feedback.
      float tap=left.read();
      if(n<3 && tap!=0.f) return false;
      if(n==3 && tap!=1.f) return false;
      if(n==4 && tap!=-.5f) return false;
      if(n==5 && tap!=.25f) return false;
      if(right.read()!=0.f || left.read()!=tap) return false;
      left.write(mixNormalized(n==2?1.f:0.f,1.f,tap,-.5f));
    }
  }
  left.write(2.f);
  right.write(-2.f);
  left.reset();
  if(left.read()!=0.f || right.read()!=-1.f) return false;
  right.write(std::numeric_limits<float>::infinity());
  return right.read()==0.f && mixNormalized(1.f,1.f,1.f,1.f)==1.f &&
         mixNormalized(1.f,1.f,1.f,-1.f)==0.f &&
         mixNormalized(std::numeric_limits<float>::quiet_NaN(),1.f,1.f,.25f)==.25f;
}
} // namespace vita_mod
