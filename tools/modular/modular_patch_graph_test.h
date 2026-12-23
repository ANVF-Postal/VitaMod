// VitaMod contributors. GPL-3.0-or-later.
#pragma once
#include "modular_patch_graph.h"
#include <limits>

namespace vita_mod {
inline Module testModule(Kind kind, Scope scope, const char* name, const char* rack,
                         const char* binding, std::vector<Port> ports) {
  Module m;
  m.kind=kind; m.scope=scope; m.name=name; m.rack=rack; m.host_binding=binding; m.ports=std::move(ports);
  return m;
}
inline bool modularPatchGraphSelfTest() {
  using K=Kind; using S=Scope; using P=PortKind; using R=ReorderPolicy; using D=DeletePolicy;
  PatchGraph graph;
  auto osc=graph.add(testModule(K::Oscillator,S::Voice,"OSC 1","generators","osc_1",{{"out",P::AudioOut},{"pitch",P::Parameter,true},{"level",P::Parameter}}));
  auto osc2=graph.add(testModule(K::Oscillator,S::Voice,"OSC 2","generators","osc_2",{{"out",P::AudioOut},{"pitch",P::Parameter,true}}));
  auto f1=graph.add(testModule(K::Filter,S::Voice,"Filter 1","filters","filter_1",{{"in",P::AudioIn},{"out",P::AudioOut},{"cut",P::Parameter,true}}));
  auto f2=graph.add(testModule(K::Filter,S::Voice,"Filter 2","filters","filter_2",{{"in",P::AudioIn},{"out",P::AudioOut}}));
  auto f3=graph.add(testModule(K::Filter,S::Voice,"Filter 3","filters","filter_3",{{"in",P::AudioIn},{"out",P::AudioOut}}));
  auto master=graph.add(testModule(K::Master,S::Global,"OUT","destinations","",{{"in",P::AudioIn}}));
  auto fx=graph.add(testModule(K::FxLane,S::Global,"FX 1","destinations","",{{"in",P::AudioIn},{"out",P::AudioOut}}));
  auto macro=graph.add(testModule(K::Macro,S::Global,"Macro","macros","macro_1",{{"out",P::ControlOut}}));
  if (!osc || !osc2 || !f1 || !f2 || !f3 || !master || !fx || !macro) return false;
  auto audio=[](ModuleId a,ModuleId b){return Cable{{a,"out"},{b,"in"},1.f};};
  auto has=[&](const Cable& c){const auto& cs=graph.state().cables;return std::find(cs.begin(),cs.end(),c)!=cs.end();};
  if (!graph.connect(audio(osc,f1)) || !graph.connect(audio(f1,f2)) ||
      !graph.connect(audio(f2,f3)) || !graph.connect(audio(f3,fx)) ||
      !graph.connect(audio(fx,master)) || !graph.connect(audio(osc2,master))) return false;
  auto destinations=graph.compatibleDestinations({osc2,"out"});
  if (std::find(destinations.begin(),destinations.end(),Endpoint{osc,"pitch"})==destinations.end() ||
      std::find(destinations.begin(),destinations.end(),Endpoint{osc,"level"})!=destinations.end()) return false;
  Cable control{{macro,"out"},{osc,"level"},0.5f};
  Cable fm{{osc2,"out"},{osc,"pitch"},-0.3f};
  if (!graph.connect(control) || !graph.connect(fm) ||
      graph.connect(audio(f3,f1)) || graph.connect(audio(fx,f1)) ||
      graph.connect(audio(macro,f1)) || graph.connect(audio(osc,f1)) ||
      graph.connect({{osc2,"out"},{osc,"level"},0.3f}) ||
      graph.connect({{osc,"out"},{osc2,"pitch"},0.3f}) ||
      graph.connect({{osc2,"out"},{osc,"pitch"},std::numeric_limits<float>::quiet_NaN()})) return false;
  if (!graph.setDepth(control.from,control.to,-0.25f) || graph.setDepth({osc,"out"},{f1,"in"},0.5f) ||
      !graph.rename(f1,"Resonator") || !graph.undo() || !graph.redo()) return false;
  if (graph.signalPath(osc,true).count(master)!=1 || graph.signalPath(master,false).count(macro)!=1 || graph.connectedSignalPath(f2).count(osc)!=1 || graph.connectedSignalPath(f2).count(master)!=1) return false;
  // Shift filter 3 to the front; keep boundary cables and non-audio modulation.
  if (graph.reorder(f3,0,R::FollowSerialOrder)!=EditResult::Changed ||
      !has(audio(osc,f3)) || !has(audio(f3,f1)) || !has(audio(f1,f2)) || !has(audio(f2,fx)) ||
      has(audio(osc,f1)) || !has(fm)) return false;
  if (!graph.undo() || !has(audio(osc,f1)) || !graph.redo() || !has(audio(osc,f3))) return false;
  // Presentation-only reorder preserves cable identities.
  if (graph.reorder(f2,0,R::PreserveWiring)!=EditResult::Changed || !has(audio(f2,fx)) || !graph.undo()) return false;
  // Branch from the middle of the serial rack: follow-order must decline rewiring atomically.
  if (!graph.connect(audio(f1,master)) ||
      graph.reorder(f2,0,R::FollowSerialOrder)!=EditResult::ChangedWithoutReroute ||
      !has(audio(f1,master)) || !has(audio(osc,f3)) || !has(audio(f2,fx)) ||
      !graph.undo() || !graph.disconnect(audio(f1,master))) return false;
  // Default delete destroys every incident connection, even modulation.
  if (graph.erase(f1)!=EditResult::Changed || has(audio(f3,f1)) ||
      has(audio(f1,f2)) || has(audio(f3,f2)) || !graph.undo() || !has(audio(f1,f2))) return false;
  if (graph.erase(f1,D::Reroute)!=EditResult::Changed || !has(audio(f3,f2)) ||
      has(audio(f3,f1)) || !graph.undo() || !has(audio(f1,f2)) || !graph.redo()) return false;
  // Master permanent; undoing module creation never reuses an instance ID.
  if (graph.erase(master)!=EditResult::Rejected) return false;
  auto temp=graph.add(testModule(K::Random,S::Voice,"RANDOM","modulators","",{{"out",P::ControlOut}}));
  if (!temp || !graph.undo()) return false;
  auto fresh=graph.add(testModule(K::Random,S::Voice,"RANDOM","modulators","",{{"out",P::ControlOut}}));
  if (fresh<=temp || graph.canRedo()) return false;
  // Reuse of a legacy host slot is explicitly forbidden among active instances.
  if (graph.add(testModule(K::Oscillator,S::Voice,"DUP","generators","osc_1",{{"out",P::AudioOut}}))) return false;
  // Snapshot import validates all edges and identity uniqueness, atomically.
  PatchGraph imported;
  if (!imported.load(graph.state()) || imported.state().cables!=graph.state().cables ||
      imported.canUndo() || imported.canRedo()) return false;
  auto invalid=graph.state();
  invalid.cables.push_back(audio(fx,osc)); // invalid endpoint and global to voice
  if (imported.load(invalid) || imported.state().cables!=graph.state().cables) return false;
  invalid=graph.state(); invalid.modules.push_back(invalid.modules.front());
  if (imported.load(invalid)) return false;
  // Empty snapshots are valid, and history is bounded.
  if (!imported.load(GraphState{})) return false;
  auto m=imported.add(testModule(K::Macro,S::Global,"A","macros","",{{"out",P::ControlOut}}));
  for(int i=0;i<80;++i) if (!imported.rename(m,std::to_string(i))) return false;
  int undos=0; while(imported.undo()) ++undos;
  return undos==64;
}
} // namespace vita_mod
