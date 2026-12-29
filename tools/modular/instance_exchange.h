// VitaMod contributors. GPL-3.0-or-later.
#pragma once
#include "modular_audio_plan.h"
#include <memory>
#include <vector>

namespace vita_mod {
// Serialized editor side builds immutable tables. Only the audio reader
// mutates the processors inside them. Never copy ownership in the reader.
template<class Batch>
class InstanceExchange {
  struct Instance {
    ModuleId id;
    std::vector<Batch> voices;
    explicit Instance(ModuleId key):id(key) {}
  };
  struct Table {
    AudioPlan plan;
    std::array<std::shared_ptr<Instance>,AudioPlan::kSources> entries{};
  };
  enum : unsigned { dirty=4, index=3 };
  Table tables_[3];
  unsigned writer_=0,reader_=1;
  std::atomic<unsigned> middle_{2};
  Table latest_;
  unsigned builds_=0;
 public:
  template<class Make>
  bool publish(const AudioPlan& plan,int batches,Make make,bool fresh=false) {
    if(batches<1) return false;
    Table next;
    next.plan=plan;
    unsigned added=0;
    for(int i=0;i<AudioPlan::kSources;++i) {
      auto id=plan.instances[i];
      if(!id || (i>=AudioPlan::kOscillators && i<AudioPlan::kGenerators)) continue;
      auto& item=next.entries[i];
      if(!fresh) item=latest_.entries[i];
      if(item && item->id==id && int(item->voices.size())==batches) continue;
      item=std::make_shared<Instance>(id);
      item->voices.reserve(batches);
      for(int v=0;v<batches;++v) {
        item->voices.emplace_back();
        if(!make(i,item->voices.back())) return false;
      }
      ++added;
    }
    builds_+=added;
    latest_=next;
    tables_[writer_]=std::move(next);
    writer_=middle_.exchange(writer_|dirty,std::memory_order_acq_rel)&index;
    tables_[writer_]=Table{};
    return true;
  }
  // Only a clean middle slot can be retired. A dirty one is pending audio.
  void collect() {
    unsigned retired=middle_.load(std::memory_order_acquire);
    if(!(retired&dirty) && middle_.compare_exchange_strong(retired,writer_,std::memory_order_acq_rel)) {
      writer_=retired;
      tables_[writer_]=Table{};
    }
  }
  bool consume(AudioPlan& plan) {
    if(!(middle_.load(std::memory_order_acquire)&dirty)) return false;
    reader_=middle_.exchange(reader_,std::memory_order_acq_rel)&index;
    plan=tables_[reader_].plan;
    return true;
  }
  Batch* get(int slot,int batch) const {
    auto* instance=tables_[reader_].entries[slot].get();
    return instance ? &instance->voices[batch] : nullptr;
  }
  unsigned builds() const { return builds_; }
};
}
