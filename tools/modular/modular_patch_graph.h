// VitaMod contributors. GPL-3.0-or-later.
#pragma once

#include <algorithm>
#include <cstdint>
#include <deque>
#include <map>
#include <set>
#include <string>
#include <vector>
#include <utility>
#include <limits>

namespace vita_mod {
using ModuleId = uint64_t;
constexpr int kControlSources=54;
enum class Kind { Oscillator, Sampler, Filter, Effect, FxLane, Master, Macro, Envelope, Lfo, Random, Control };
enum class Scope { Voice, Global };
enum class PortKind { AudioIn, AudioOut, ControlOut, Parameter };
enum class ReorderPolicy { PreserveWiring, FollowSerialOrder };
enum class DeletePolicy { Disconnect, Reroute };
enum class EditResult { Rejected, Unchanged, Changed, ChangedWithoutReroute };

struct Port {
  std::string key;
  PortKind kind;
  bool audio_rate = false; // Only applies to a parameter.
};
struct Module {
  ModuleId id = 0;
  Kind kind = Kind::Oscillator;
  Scope scope = Scope::Voice;
  std::string name;
  std::string rack; // visual rack or effect-lane identity, never an array index
  std::string host_binding; // optional immutable legacy parameter group, e.g. osc_1
  std::vector<Port> ports;
  ModuleId sample_source=0; // Explicit FM/RM player. Zero retains the legacy input.
};
struct Endpoint {
  ModuleId module = 0;
  std::string port;
  bool operator==(const Endpoint& b) const { return module == b.module && port == b.port; }
};
struct Cable {
  Endpoint from, to;
  float amount = 1.0f; // signed depth for modulation; unity for audio connections
  int depth_source = 0; // 0 = constant, otherwise one-based control catalog index
  bool operator==(const Cable& b) const { return from == b.from && to == b.to && amount == b.amount && depth_source == b.depth_source; }
};
struct GraphState {
  std::vector<Module> modules; // order is presentation only
  std::vector<Cable> cables;
  ModuleId next_id = 1;
};

// A return is a parameter cable from a downstream filter to its carrier.
// Derive this from audio edges only, independently of cable insertion order.
inline bool filterReturn(const GraphState& graph,const Cable& cable) {
  if(cable.to.port=="in" || cable.from.module==cable.to.module) return false;
  bool osc=false, filter=false;
  for(const auto& m:graph.modules) {
    if(m.id==cable.to.module) osc=m.kind==Kind::Oscillator;
    if(m.id==cable.from.module) filter=m.kind==Kind::Filter;
  }
  if(!osc || !filter) return false;
  std::set<ModuleId> seen;
  std::vector<ModuleId> todo{cable.to.module};
  while(!todo.empty()) {
    auto id=todo.back(); todo.pop_back();
    if(id==cable.from.module) return true;
    if(!seen.insert(id).second) continue;
    for(const auto& edge:graph.cables)
      if(edge.from.module==id && edge.to.port=="in") todo.push_back(edge.to.module);
  }
  return false;
}

// Authoring-thread model. No allocations or graph mutation from the audio callback.
// A future compiler publishes immutable, bounded DSP schedules to the audio thread.
class PatchGraph {
  GraphState state_;
  std::deque<GraphState> undo_, redo_;
  static constexpr size_t kHistoryLimit = 64;

  static const Module* find(const GraphState& s, ModuleId id) {
    for (const auto& m : s.modules) if (m.id == id) return &m;
    return nullptr;
  }
  static const Port* port(const GraphState& s, const Endpoint& e) {
    const auto* m = find(s, e.module);
    if (m) for (const auto& p : m->ports) if (p.key == e.port) return &p;
    return nullptr;
  }
  static bool audio(const GraphState& s, const Cable& c) {
    const auto* p = port(s, c.to);
    return p && p->kind == PortKind::AudioIn;
  }
  static bool reachable(const GraphState& s, ModuleId start, ModuleId target) {
    std::vector<ModuleId> todo{start};
    std::set<ModuleId> seen;
    while (!todo.empty()) {
      ModuleId id = todo.back(); todo.pop_back();
      if (id == target) return true;
      if (!seen.insert(id).second) continue;
      for (const auto& c : s.cables) if (c.from.module == id) todo.push_back(c.to.module);
    }
    return false;
  }
  static bool append(GraphState& s, const Cable& c) {
    const auto* a = port(s, c.from);
    const auto* b = port(s, c.to);
    if (!a || !b) return false;
    const Module* source = find(s, c.from.module);
    const Module* dest = find(s, c.to.module);
    // Only explicitly implemented delayed oscillator feedback parameters
    // may reference themselves. All other same-node and multi-node cycles fail.
    bool self=c.from.module==c.to.module;
    bool delayed_feedback=self && source->kind==Kind::Oscillator && source->scope==Scope::Voice &&
        c.from.port=="out" && (c.to.port=="phase" || c.to.port=="pitch" || c.to.port=="level" ||
                              c.to.port=="wave_warp" || c.to.port=="spectral_warp") &&
        a->kind==PortKind::AudioOut &&
        b->kind==PortKind::Parameter && b->audio_rate;
    if(self && !delayed_feedback) return false;
    // A global audio source cannot be routed back into voice DSP.
    if (a->kind == PortKind::AudioOut && source->scope == Scope::Global && dest->scope == Scope::Voice)
      return false;
    bool audio_route = a->kind == PortKind::AudioOut && b->kind == PortKind::AudioIn;
    bool modulation = b->kind == PortKind::Parameter &&
        (a->kind == PortKind::ControlOut || (a->kind == PortKind::AudioOut && b->audio_rate));
    if (!audio_route && !modulation) return false;
    // Voice-to-global modulation needs an explicit voice-reduction rule.
    if (modulation && source->scope == Scope::Voice && dest->scope == Scope::Global)
      return false;
    if (c.depth_source < 0 || c.depth_source > kControlSources || (audio_route && c.depth_source)) return false;
    if (audio_route ? c.amount != 1.0f : !(c.amount >= -1.0f && c.amount <= 1.0f)) return false;
    for (const auto& edge : s.cables)
      if (edge.from == c.from && edge.to == c.to) return false;
    if (!delayed_feedback && reachable(s, c.to.module, c.from.module)) {
      GraphState immediate=s;
      immediate.cables.push_back(c);
      const auto all=immediate;
      auto& edges=immediate.cables;
      edges.erase(std::remove_if(edges.begin(),edges.end(),[&](const Cable& e) {
        return filterReturn(all,e);
      }),edges.end());
      if(!filterReturn(all,c) && reachable(immediate,c.to.module,c.from.module)) return false;
    }
    s.cables.push_back(c);
    return true;
  }
  static bool validModule(const Module& m) {
    if (!m.id || m.name.empty() || m.rack.empty()) return false;
    if (m.kind < Kind::Oscillator || m.kind > Kind::Control ||
        m.scope < Scope::Voice || m.scope > Scope::Global) return false;
    std::set<std::string> keys;
    for (auto& p : m.ports) {
      if (p.key.empty() || !keys.insert(p.key).second ||
          p.kind < PortKind::AudioIn || p.kind > PortKind::Parameter ||
          (p.audio_rate && p.kind != PortKind::Parameter)) return false;
    }
    return true;
  }
  static bool validState(const GraphState& s) {
    GraphState scratch;
    std::set<ModuleId> ids;
    std::set<std::string> bindings;
    for (const auto& m : s.modules) {
      if (!validModule(m) || m.id >= s.next_id || !ids.insert(m.id).second ||
          (!m.host_binding.empty() && !bindings.insert(m.host_binding).second)) return false;
      scratch.modules.push_back(m);
    }
    for(const auto& m:s.modules) if(m.sample_source) {
      auto* source=find(s,m.sample_source);
      if(m.kind!=Kind::Oscillator || !source || source->kind!=Kind::Sampler) return false;
    }
    if (!s.next_id) return false;
    for (const auto& c : s.cables) if (!append(scratch, c)) return false;
    return true;
  }
  void commit(GraphState next) {
    undo_.push_back(state_);
    if (undo_.size() > kHistoryLimit) undo_.pop_front();
    redo_.clear();
    state_ = std::move(next);
  }
  static bool removeCable(GraphState& s, const Cable& c) {
    auto it = std::find(s.cables.begin(), s.cables.end(), c);
    if (it == s.cables.end()) return false;
    s.cables.erase(it); return true;
  }

  // Follow serial order only if the *entire* same-rack chain is unambiguous.
  // Any parallel branch, multi-port ambiguity, or missing link preserves wiring.
  static bool reorderChain(GraphState& s, const std::vector<ModuleId>& old_order,
                           const std::vector<ModuleId>& new_order) {
    if (old_order.size() < 2) return true;
    std::set<ModuleId> members(old_order.begin(), old_order.end());
    std::map<ModuleId, Endpoint> ins, outs;
    for (auto id : old_order) {
      const auto* m = find(s, id);
      if (m->kind != Kind::Filter && m->kind != Kind::Effect) return false;
      for (const auto& p : m->ports) {
        if (p.kind == PortKind::AudioIn) {
          if (ins.count(id)) return false;
          ins[id] = {id,p.key};
        } else if (p.kind == PortKind::AudioOut) {
          if (outs.count(id)) return false;
          outs[id] = {id,p.key};
        }
      }
      if (!ins.count(id) || !outs.count(id)) return false;
    }
    for (size_t i = 1; i < old_order.size(); ++i) {
      Cable link{outs[old_order[i-1]], ins[old_order[i]],1.f};
      if (!removeCable(s, link)) return false;
    }
    std::vector<Cable> boundary;
    for (auto it = s.cables.begin(); it != s.cables.end();) {
      bool from = members.count(it->from.module) != 0;
      bool to = members.count(it->to.module) != 0;
      if (!audio(s,*it) || (!from && !to)) { ++it; continue; }
      if (from && to) return false;
      Cable moved = *it;
      if (to) {
        if (it->to.module != old_order.front()) return false;
        moved.to = ins[new_order.front()];
      } else {
        if (it->from.module != old_order.back()) return false;
        moved.from = outs[new_order.back()];
      }
      boundary.push_back(moved);
      it = s.cables.erase(it);
    }
    for (size_t i = 1; i < new_order.size(); ++i)
      if (!append(s,{outs[new_order[i-1]],ins[new_order[i]],1.f})) return false;
    for (const auto& c : boundary) if (!append(s,c)) return false;
    return true;
  }

 public:
  const GraphState& state() const { return state_; }
  // Validated snapshot import. History is not part of presets.
  bool load(GraphState s) {
    if (!validState(s)) return false;
    s.next_id = std::max(s.next_id,state_.next_id);
    state_ = std::move(s); undo_.clear(); redo_.clear(); return true;
  }
  ModuleId add(Module m) {
    if (state_.next_id == std::numeric_limits<ModuleId>::max()) return 0;
    GraphState next = state_;
    m.id = next.next_id++;
    next.modules.push_back(std::move(m));
    if (!validState(next)) return 0;
    ModuleId id = next.modules.back().id;
    commit(std::move(next)); return id;
  }
  bool rename(ModuleId id, const std::string& name) {
    if (name.empty()) return false;
    GraphState next = state_;
    for (auto& m : next.modules) if (m.id == id && m.name != name) {
      m.name = name; commit(std::move(next)); return true;
    }
    return false;
  }
  bool canConnect(const Cable& c) const { GraphState next = state_; return append(next,c); }
  // UI drag feedback and the actual connect operation share the same validator.
  std::vector<Endpoint> compatibleDestinations(const Endpoint& source) const {
    std::vector<Endpoint> result;
    for (const auto& m : state_.modules) for (const auto& p : m.ports) {
      Endpoint dest{m.id,p.key};
      if (canConnect({source,dest,1.f})) result.push_back(std::move(dest));
    }
    return result;
  }
  bool connect(const Cable& c) {
    GraphState next = state_;
    if (!append(next,c)) return false;
    commit(std::move(next)); return true;
  }
  bool disconnect(const Cable& c) {
    GraphState next = state_;
    if (!removeCable(next,c)) return false;
    commit(std::move(next)); return true;
  }
  bool setDepth(const Endpoint& from, const Endpoint& to, float depth) {
    GraphState next = state_;
    for (auto& c : next.cables) if (c.from == from && c.to == to) {
      if (audio(next,c) || !(depth >= -1.f && depth <= 1.f) || c.amount == depth) return false;
      c.amount = depth; commit(std::move(next)); return true;
    }
    return false;
  }
  EditResult erase(ModuleId id, DeletePolicy policy = DeletePolicy::Disconnect) {
    const auto* m = find(state_,id);
    if (!m || m->kind == Kind::Master) return EditResult::Rejected;
    GraphState next = state_;
    std::vector<Cable> incoming, outgoing;
    for (const auto& c : state_.cables) if (audio(state_,c)) {
      if (c.to.module == id) incoming.push_back(c);
      if (c.from.module == id) outgoing.push_back(c);
    }
    next.cables.erase(std::remove_if(next.cables.begin(),next.cables.end(),
      [id](const Cable& c){ return c.from.module == id || c.to.module == id; }),next.cables.end());
    next.modules.erase(std::remove_if(next.modules.begin(),next.modules.end(),
      [id](const Module& candidate){return candidate.id == id;}),next.modules.end());
    for(auto& node:next.modules) if(node.sample_source==id) node.sample_source=0;
    bool rerouted = false;
    if (policy == DeletePolicy::Reroute && !incoming.empty() && !outgoing.empty()) {
      GraphState trial = next;
      // Only a single-input/single-output processor can be safely bypassed.
      size_t inputs=0, outputs=0;
      for (const auto& p : m->ports) {
        inputs += p.kind == PortKind::AudioIn; outputs += p.kind == PortKind::AudioOut;
      }
      rerouted = inputs == 1 && outputs == 1 && (incoming.size()==1 || outgoing.size()==1);
      for (const auto& a : incoming) for (const auto& b : outgoing) if (rerouted) {
        Cable bridge{a.from,b.to,1.f};
        rerouted = append(trial,bridge);
      }
      if (rerouted) next = std::move(trial);
    }
    commit(std::move(next));
    return policy == DeletePolicy::Reroute && !rerouted ? EditResult::ChangedWithoutReroute : EditResult::Changed;
  }
  EditResult reorder(ModuleId id, size_t rack_index, ReorderPolicy policy) {
    const Module* selected = find(state_,id);
    if (!selected || selected->kind == Kind::Master) return EditResult::Rejected;
    std::vector<size_t> indices;
    std::vector<ModuleId> old_order;
    for (size_t i=0;i<state_.modules.size();++i) {
      const auto& m = state_.modules[i];
      if (m.rack == selected->rack && m.kind != Kind::Master) {
        indices.push_back(i); old_order.push_back(m.id);
      }
    }
    if (rack_index >= indices.size()) return EditResult::Rejected;
    auto new_order = old_order;
    new_order.erase(std::find(new_order.begin(),new_order.end(),id));
    new_order.insert(new_order.begin()+rack_index,id);
    if (old_order == new_order) return EditResult::Unchanged;
    GraphState next = state_;
    for (size_t i=0;i<indices.size();++i) next.modules[indices[i]] = *find(state_,new_order[i]);
    bool rewired = false;
    if (policy == ReorderPolicy::FollowSerialOrder) {
      GraphState trial = next;
      rewired = reorderChain(trial,old_order,new_order);
      if (rewired) next = std::move(trial);
    }
    commit(std::move(next));
    return policy == ReorderPolicy::FollowSerialOrder && !rewired ?
        EditResult::ChangedWithoutReroute : EditResult::Changed;
  }
  // Return the downstream path for a source, or upstream path for a destination.
  std::set<ModuleId> signalPath(ModuleId root, bool downstream) const {
    std::set<ModuleId> result;
    if (!find(state_,root)) return result;
    std::vector<ModuleId> todo{root};
    while (!todo.empty()) {
      auto id=todo.back(); todo.pop_back();
      if (!result.insert(id).second) continue;
      for (auto& c : state_.cables) {
        auto start=downstream?c.from.module:c.to.module;
        auto end=downstream?c.to.module:c.from.module;
        if (start==id) todo.push_back(end);
      }
    }
    return result;
  }
  std::set<ModuleId> connectedSignalPath(ModuleId root) const {
    auto result=signalPath(root,true);
    auto upstream=signalPath(root,false);
    result.insert(upstream.begin(),upstream.end());
    return result;
  }
  bool canUndo() const { return !undo_.empty(); }
  bool canRedo() const { return !redo_.empty(); }
  bool undo() {
    if (!canUndo()) return false;
    redo_.push_back(state_);
    auto high=state_.next_id;
    state_=std::move(undo_.back()); undo_.pop_back();
    state_.next_id=std::max(high,state_.next_id); return true;
  }
  bool redo() {
    if (!canRedo()) return false;
    undo_.push_back(state_);
    auto high=state_.next_id;
    state_=std::move(redo_.back()); redo_.pop_back();
    state_.next_id=std::max(high,state_.next_id); return true;
  }
};
} // namespace vita_mod
