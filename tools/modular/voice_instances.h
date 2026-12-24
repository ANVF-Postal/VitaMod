// VitaMod contributors. GPL-3.0-or-later.
#pragma once
#include "instance_exchange.h"
#include "processor.h"
#include "synth_constants.h"
namespace vital {
struct PatchBatch {
  std::array<std::unique_ptr<Processor>,constants::kNumFilterModels> dsp{};
  int last_model=-1;
  poly_float mix=0.f;
};
using VoiceInstances=vita_mod::InstanceExchange<PatchBatch>;
}
