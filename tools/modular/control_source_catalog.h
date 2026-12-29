// VitaMod contributors. GPL-3.0-or-later.
#pragma once
#include "modular_patch_graph.h"
namespace vita_mod {
struct ControlSourceSpec { const char* binding; const char* name; Kind kind; Scope scope; };

inline const ControlSourceSpec& controlSourceSpec(int index) {
  static const ControlSourceSpec specs[]={
    {"macro_control_1","MACRO 1",Kind::Macro,Scope::Global},{"macro_control_2","MACRO 2",Kind::Macro,Scope::Global},
    {"macro_control_3","MACRO 3",Kind::Macro,Scope::Global},{"macro_control_4","MACRO 4",Kind::Macro,Scope::Global},
    {"macro_control_5","MACRO 5",Kind::Macro,Scope::Global},{"macro_control_6","MACRO 6",Kind::Macro,Scope::Global},
    {"macro_control_7","MACRO 7",Kind::Macro,Scope::Global},{"macro_control_8","MACRO 8",Kind::Macro,Scope::Global},
    {"env_1","ENV 1",Kind::Envelope,Scope::Voice},{"env_2","ENV 2",Kind::Envelope,Scope::Voice},
    {"env_3","ENV 3",Kind::Envelope,Scope::Voice},{"env_4","ENV 4",Kind::Envelope,Scope::Voice},
    {"env_5","ENV 5",Kind::Envelope,Scope::Voice},{"env_6","ENV 6",Kind::Envelope,Scope::Voice},
    {"lfo_1","LFO 1",Kind::Lfo,Scope::Voice},{"lfo_2","LFO 2",Kind::Lfo,Scope::Voice},
    {"lfo_3","LFO 3",Kind::Lfo,Scope::Voice},{"lfo_4","LFO 4",Kind::Lfo,Scope::Voice},
    {"lfo_5","LFO 5",Kind::Lfo,Scope::Voice},{"lfo_6","LFO 6",Kind::Lfo,Scope::Voice},
    {"lfo_7","LFO 7",Kind::Lfo,Scope::Voice},{"lfo_8","LFO 8",Kind::Lfo,Scope::Voice},
    {"random_1","RAND 1",Kind::Random,Scope::Voice},{"random_2","RAND 2",Kind::Random,Scope::Voice},
    {"random_3","RAND 3",Kind::Random,Scope::Voice},{"random_4","RAND 4",Kind::Random,Scope::Voice},
    {"note","NOTE",Kind::Control,Scope::Voice},{"velocity","VELOCITY",Kind::Control,Scope::Voice},
    {"lift","LIFT",Kind::Control,Scope::Voice},{"note_in_octave","OCT NOTE",Kind::Control,Scope::Voice},
    {"aftertouch","PRESSURE",Kind::Control,Scope::Voice},{"slide","SLIDE",Kind::Control,Scope::Voice},
    {"stereo","STEREO",Kind::Control,Scope::Global},{"random","RAND",Kind::Control,Scope::Voice},
    {"pitch_wheel","PITCH WHL",Kind::Control,Scope::Voice},{"mod_wheel","MOD WHL",Kind::Control,Scope::Voice},
    // Append private slots so existing source and depth indices never move.
    {"env_7","ENV 7",Kind::Envelope,Scope::Voice},
    {"env_8","ENV 8",Kind::Envelope,Scope::Voice},
    {"env_9","ENV 9",Kind::Envelope,Scope::Voice},
    {"env_10","ENV 10",Kind::Envelope,Scope::Voice},
    {"env_11","ENV 11",Kind::Envelope,Scope::Voice},
    {"env_12","ENV 12",Kind::Envelope,Scope::Voice},
    {"lfo_9","LFO 9",Kind::Lfo,Scope::Voice},
    {"lfo_10","LFO 10",Kind::Lfo,Scope::Voice},
    {"lfo_11","LFO 11",Kind::Lfo,Scope::Voice},
    {"lfo_12","LFO 12",Kind::Lfo,Scope::Voice},
    {"lfo_13","LFO 13",Kind::Lfo,Scope::Voice},
    {"lfo_14","LFO 14",Kind::Lfo,Scope::Voice},
    {"lfo_15","LFO 15",Kind::Lfo,Scope::Voice},
    {"lfo_16","LFO 16",Kind::Lfo,Scope::Voice},
    {"random_5","RAND 5",Kind::Random,Scope::Voice},
    {"random_6","RAND 6",Kind::Random,Scope::Voice},
    {"random_7","RAND 7",Kind::Random,Scope::Voice},
    {"random_8","RAND 8",Kind::Random,Scope::Voice}
  };
  static_assert(sizeof(specs)/sizeof(specs[0])==kControlSources,"Catalog length mismatch");
  return specs[index];
}
inline int controlSourceIndex(const std::string& binding) {
  for(int i=0;i<kControlSources;++i) if(binding==controlSourceSpec(i).binding) return i;
  return -1;
}
inline int sourceGroup(int index) {
  if(index<0 || index>=kControlSources) return -1;
  switch(controlSourceSpec(index).kind) {
    case Kind::Macro: return 0;
    case Kind::Envelope: return 1;
    case Kind::Lfo: return 2;
    case Kind::Random: return 3;
    default: return 4;
  }
}
inline int lfoSlot(const std::string& name) {
  if(sourceGroup(controlSourceIndex(name))!=2) return -1;
  return std::stoi(name.substr(4))-1;
}
inline Module controlSourceModule(int index) {
  const auto& spec=controlSourceSpec(index);
  Module m; m.kind=spec.kind; m.scope=spec.scope; m.name=spec.name;
  m.host_binding=spec.binding; m.rack="control_sources"; m.ports={{"out",PortKind::ControlOut}};
  return m;
}
inline bool isControlSourceModule(const Module& m) {
  int slot=controlSourceIndex(m.host_binding);
  return slot>=0 && m.kind==controlSourceSpec(slot).kind && m.scope==controlSourceSpec(slot).scope &&
    m.ports.size()==1 && m.ports[0].key=="out" && m.ports[0].kind==PortKind::ControlOut;
}
inline bool graphHasControlSource(const GraphState& s,const std::string& binding) {
  int slot=controlSourceIndex(binding);
  if(slot>=0) for(const auto& c:s.cables) if(c.depth_source==slot+1) return true;
  for(const auto& m:s.modules) if(m.host_binding==binding && isControlSourceModule(m))
    for(const auto& c:s.cables) if(c.from.module==m.id) return true;
  return false;
}
}
