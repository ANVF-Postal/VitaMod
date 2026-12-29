# VitaMod contributors. GPL-3.0-or-later.
def apply(read,write,replace):
    p='src/common/synth_base.h'
    replace(p,'    void setModulatorOrder(const String& value) { save_info_["vitamod_modulator_order"]=value; }','''    void setModulatorOrder(const String& value);
    String modulatorInstances() const;
    uint64_t modulatorId(const std::string& binding) const;
    bool copyModulatorSettings(const std::string& source,const std::string& target);
    void resetLfoShape(const std::string& binding);''')
    p='src/common/synth_base.cpp'
    replace(p,'#include "synth_base.h"','#include "synth_base.h"\n#include "rack_sources.h"\n#include "line_generator.h"')
    replace(p,'void SynthBase::resetRemovedSampler(','''String SynthBase::modulatorInstances() const {
  auto it=save_info_.find("vitamod_modulator_ids");
  return it==save_info_.end()?String():it->second;
}
uint64_t SynthBase::modulatorId(const std::string& binding) const {
  return vita_mod::ModulatorInstances(getModulatorOrder().toStdString(),modulatorInstances().toStdString()).id(binding);
}
void SynthBase::setModulatorOrder(const String& value) {
  auto order=vita_mod::normalizeModulators(value.toStdString());
  vita_mod::ModulatorInstances instances(order,modulatorInstances().toStdString());
  save_info_["vitamod_modulator_ids"]=String(instances.encode());
  save_info_["vitamod_modulator_order"]=String(order);
}
bool SynthBase::copyModulatorSettings(const std::string& source,const std::string& target) {
  using Registry=vita_mod::ModulatorInstances;
  int group=Registry::group(source);
  if(group<0 || group!=Registry::group(target) || !modulatorId(source) || modulatorId(target) ||
     target=="env_1" || hasModularControlSource(target)) return false;
  const auto prefix=source+"_";
  std::vector<std::pair<std::string,float>> settings;
  for(const auto& item:controls_) {
    if(item.first.compare(0,prefix.size(),prefix)!=0 || item.first==prefix+"rack_present") continue;
    auto key=target+item.first.substr(source.size());
    if(!controls_.count(key)) return false;
    settings.emplace_back(key,item.second->value());
  }
  if(settings.empty()) return false;
  if(group==1) {
    auto* from=getLfoSource(vita_mod::controlSourceIndex(source)-14);
    auto* to=getLfoSource(vita_mod::controlSourceIndex(target)-14);
    if(!from || !to) return false;
    const ScopedLock lock(getCriticalSection());
    to->jsonToState(from->stateToJson());
  }
  for(const auto& item:settings) valueChangedInternal(item.first,item.second);
  return true;
}
void SynthBase::resetLfoShape(const std::string& binding) {
  if(vita_mod::ModulatorInstances::group(binding)!=1) return;
  const ScopedLock lock(getCriticalSection());
  if(auto* lfo=getLfoSource(vita_mod::controlSourceIndex(binding)-14)) lfo->initTriangle();
}

void SynthBase::resetRemovedSampler(''')
    p='src/common/load_save.cpp'
    replace(p,'  data["vitamod_modulator_order"]=', '''  data["vitamod_modulator_ids"]=synth->modulatorInstances().toStdString();
  data["vitamod_modulator_order"]=''')
    replace(p,'  state["vitamod_macro_order"] =','''  std::string ids=data.count("vitamod_modulator_ids") && data["vitamod_modulator_ids"].is_string()
      ?data["vitamod_modulator_ids"].get<std::string>():std::string();
  state["vitamod_modulator_ids"]=String(vita_mod::ModulatorInstances(
      state["vitamod_modulator_order"].toStdString(),ids).encode());
  state["vitamod_macro_order"] =''')
    replace(p,'  save_info["vitamod_modulator_order"]="";','''  save_info["vitamod_modulator_ids"]="";
  save_info["vitamod_modulator_order"]="";''')
    d='src/interface/editor_sections/modulation_interface.'
    replace(d+'h','    void addModulator(int group);','    void addModulator(int group,ModulationButton* copy=nullptr);')
    p=d+'cpp'
    replace(p,'#include "lfo_section.h"','#include "lfo_section.h"\n#include "rack_sources.h"')
    replace(p,'void ModulationInterface::addModulator(int group) {','''void ModulationInterface::addModulator(int group,ModulationButton* copy) {
  if(group<0 || group>=3 || !synth_) return;''')
    replace(p,'''    source_order_.push_back(button);
    saveModulatorOrder();''','''    if(copy) {
      auto at=std::find(source_order_.begin(),source_order_.end(),copy);
      if(at==source_order_.end() || !synth_->copyModulatorSettings(copy->getName().toStdString(),button->getName().toStdString())) return;
      source_order_.insert(at+1,button);
      if(auto* editor=editorForSource(button)) {
        editor->setAllValues(synth_->getControls());
        editor->reset();
      }
    } else source_order_.push_back(button);
    saveModulatorOrder();''')
    replace(p,'''    showPopupSelector(anchor,e.getPosition(),options,[this,button](int id){if(id==1) removeModulator(button);});''','''    if(!synth_) return;
    auto name=button->getName().toStdString();
    int group=vita_mod::ModulatorInstances::group(name);
    int used=0;
    for(auto* source:source_order_)
      if(vita_mod::ModulatorInstances::group(source->getName().toStdString())==group) ++used;
    const int capacities[]={vital::kNumEnvelopes,vital::kNumLfos,vital::kNumRandomLfos};
    if(group>=0 && used<capacities[group]) options.addItem(2,"Duplicate");
    auto instance=synth_->modulatorId(name);
    showPopupSelector(anchor,e.getPosition(),options,[this,button,group,name,instance](int id){
      if(!synth_ || !instance || synth_->modulatorId(name)!=instance) return;
      if(id==1) removeModulator(button);
      if(id==2) addModulator(group,button);
    });''')
    replace(p,'  button->setActiveModulation(false);\n  button->select(false);','''  if(name.compare(0,4,"lfo_")==0) {
    synth_->resetLfoShape(name);
    if(editor) { editor->setAllValues(synth_->getControls()); editor->reset(); }
  }
  button->setActiveModulation(false);
  button->select(false);''')
    replace('src/standalone/main.cpp','#include "rack_sources.h"','#include "rack_sources.h"\n#include "line_generator.h"')
