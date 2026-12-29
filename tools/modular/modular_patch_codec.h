// VitaMod contributors. GPL-3.0-or-later.
#pragma once
#include "control_source_catalog.h"

namespace vita_mod {
// Versioned preset-ready codec, templated on the application's existing JSON type.
// Parse into a temporary graph and publish only if structural + routing validation pass.
template<class Json>
Json encodePatchGraph(const GraphState& graph) {
  Json modules=Json::array(), cables=Json::array();
  bool explicit_sampler=false;
  for (const auto& m : graph.modules) {
    Json ports=Json::array();
    for (const auto& p : m.ports)
      ports.push_back({{"key",p.key},{"kind",static_cast<int>(p.kind)},{"audio_rate",p.audio_rate}});
    modules.push_back({{"id",m.id},{"kind",static_cast<int>(m.kind)},{"scope",static_cast<int>(m.scope)},
        {"name",m.name},{"rack",m.rack},{"host_binding",m.host_binding},{"ports",ports}});
    if(m.sample_source) {
      modules.back()["sample_source"]=m.sample_source;
      explicit_sampler=true;
    }
  }
  int schema=1;
  for (const auto& c : graph.cables) {
    cables.push_back({{"source",c.from.module},{"source_port",c.from.port},
                      {"destination",c.to.module},{"destination_port",c.to.port},{"amount",c.amount}});
    if(c.depth_source>8 && c.depth_source<=kControlSources) {
      schema=3;
      cables.back()["depth_source"]=controlSourceSpec(c.depth_source-1).binding;
    } else if(c.depth_source) {
      if(schema==1) schema=2;
      cables.back()["depth_macro"]=c.depth_source;
    }
  }
  if(explicit_sampler) schema=4;
  return Json{{"schema",schema},{"next_id",graph.next_id},{"modules",modules},{"cables",cables}};
}
template<class Json>
bool decodePatchGraph(const Json& j, PatchGraph& target) {
  try {
    if (!j.is_object() || (j.at("schema") != 1 && j.at("schema") != 2 && j.at("schema") != 3 && j.at("schema") != 4) || !j.at("next_id").is_number_unsigned()) return false;
    const auto& modules=j.at("modules"); const auto& cables=j.at("cables");
    if (!modules.is_array() || !cables.is_array() || modules.size()>4096 || cables.size()>32768) return false;
    GraphState s;
    s.next_id=j.at("next_id").template get<ModuleId>();
    for (const auto& item : modules) {
      Module m;
      if (!item.at("id").is_number_unsigned() || !item.at("kind").is_number_integer() ||
          !item.at("scope").is_number_integer()) return false;
      m.id=item.at("id").template get<ModuleId>();
      auto kind=item.at("kind").template get<int64_t>();
      auto scope=item.at("scope").template get<int64_t>();
      if (kind<0 || kind>static_cast<int>(Kind::Control) || scope<0 || scope>static_cast<int>(Scope::Global)) return false;
      m.kind=static_cast<Kind>(kind); m.scope=static_cast<Scope>(scope);
      m.name=item.at("name").template get<std::string>();
      m.rack=item.at("rack").template get<std::string>();
      m.host_binding=item.at("host_binding").template get<std::string>();
      if(item.count("sample_source")) {
        if(j.at("schema")!=4 || !item.at("sample_source").is_number_unsigned()) return false;
        m.sample_source=item.at("sample_source").template get<ModuleId>();
        if(!m.sample_source) return false;
      }
      const auto& ports=item.at("ports");
      if (!ports.is_array() || ports.size()>1024) return false;
      for (const auto& p : ports) {
        if (!p.at("kind").is_number_integer() || !p.at("audio_rate").is_boolean()) return false;
        auto port_kind=p.at("kind").template get<int64_t>();
        if (port_kind<0 || port_kind>static_cast<int>(PortKind::Parameter)) return false;
        m.ports.push_back({p.at("key").template get<std::string>(),static_cast<PortKind>(port_kind),
                          p.at("audio_rate").template get<bool>()});
      }
      s.modules.push_back(std::move(m));
    }
    for (const auto& item : cables) {
      if (!item.at("source").is_number_unsigned() || !item.at("destination").is_number_unsigned() ||
          !item.at("amount").is_number()) return false;
      s.cables.push_back({{item.at("source").template get<ModuleId>(),item.at("source_port").template get<std::string>()},
        {item.at("destination").template get<ModuleId>(),item.at("destination_port").template get<std::string>()},
        item.at("amount").template get<float>()});
      if(item.find("depth_source")!=item.end()) {
        if((j.at("schema")!=3 && j.at("schema")!=4) || item.find("depth_macro")!=item.end()) return false;
        int slot=controlSourceIndex(item.at("depth_source").template get<std::string>());
        if(slot<8) return false;
        s.cables.back().depth_source=slot+1;
      } else if(item.find("depth_macro")!=item.end()) {
        const auto& slot=item.at("depth_macro");
        if(j.at("schema")==1 || !slot.is_number_integer() || slot<1 || slot>8) return false;
        s.cables.back().depth_source=slot.template get<int>();
      }
    }
    return target.load(std::move(s));
  } catch (const typename Json::exception&) {
    return false;
  }
}
template<class Json>
bool modularPatchCodecSelfTest() {
  PatchGraph original, restored;
  Module osc; osc.kind=Kind::Oscillator; osc.scope=Scope::Voice;
  osc.rack="generators"; osc.name="Named oscillator"; osc.host_binding="osc_1";
  osc.ports={{"out",PortKind::AudioOut}};
  Module out; out.kind=Kind::Master; out.scope=Scope::Global; out.rack="destinations"; out.name="OUT";
  out.ports={{"in",PortKind::AudioIn}};
  auto a=original.add(osc), b=original.add(out);
  if (!original.connect({{a,"out"},{b,"in"},1.f})) return false;
  Json encoded=encodePatchGraph<Json>(original.state());
  if (!decodePatchGraph(Json::parse(encoded.dump()),restored)) return false;
  if (encodePatchGraph<Json>(restored.state())!=encoded || restored.canUndo()) return false;
  auto invalid=encoded; invalid["schema"]=999;
  if (decodePatchGraph(invalid,restored)) return false;
  invalid=encoded; invalid["cables"][0]["destination"]=a;
  if (decodePatchGraph(invalid,restored)) return false;
  invalid=encoded; invalid["modules"][0]["id"]=-1;
  return !decodePatchGraph(invalid,restored) && encodePatchGraph<Json>(restored.state())==encoded;
}
} // namespace vita_mod
