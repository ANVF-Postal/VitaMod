// VitaMod contributors. GPL-3.0-or-later.
#pragma once
#include "modular_audio_plan.h"
#include "processor.h"
namespace vital {
struct PatchFilterSignal { const poly_float* buffer=nullptr; float depth=0.f; };
using PatchFilterSignals=std::array<PatchFilterSignal,vita_mod::kFilterParams>;
class PatchFilterParameter : public Processor {
 public:
  PatchFilterParameter(bool audio,float min,float max,float scale)
    : Processor(1,1,!audio),min_(min),max_(max),scale_(scale) {}
  Processor* clone() const override { return new PatchFilterParameter(*this); }
  void setSignal(PatchFilterSignal signal) { signal_=signal; }
  void process(int samples) override {
    const auto* base=input()->source->buffer;
    auto* dest=output()->buffer;
    int count=isControlRate()?1:samples;
    if(!signal_.buffer || signal_.depth==0.f) { utils::copyBuffer(dest,base,count); return; }
    for(int n=0;n<count;++n)
      dest[n]=utils::clamp(base[n]+utils::clamp(signal_.buffer[n],-1.f,1.f)*signal_.depth*scale_,min_,max_);
  }
 private:
  PatchFilterSignal signal_;
  float min_,max_,scale_;
};
}
