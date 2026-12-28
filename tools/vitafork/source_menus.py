# VitaMod contributors. GPL-3.0-or-later.
def apply(write,replace,modular):
    write("src/synthesis/modules/rack_sources.h",(modular/"rack_sources.h").read_text())
    p="src/common/synth_base.h"
    replace(p,'    String getMacroRackOrder() const {','''    String getModulatorOrder() const {
      auto it=save_info_.find("vitamod_modulator_order");
      return it==save_info_.end()?String():it->second;
    }
    void setModulatorOrder(const String& value) { save_info_["vitamod_modulator_order"]=value; }
    String getMacroRackOrder() const {''')
    p="src/common/load_save.cpp"
    replace(p,'#include "load_save.h"','#include "load_save.h"\n#include "rack_sources.h"')
    replace(p,'  data["vitamod_macro_order"] =','''  data["vitamod_modulator_order"]=synth->getModulatorOrder().toStdString();
  data["vitamod_macro_order"] =''')
    replace(p,'  state["vitamod_macro_order"] =','''  state["vitamod_modulator_order"]=data.count("vitamod_modulator_order") && data["vitamod_modulator_order"].is_string()
      ? String(vita_mod::normalizeModulators(data["vitamod_modulator_order"].get<std::string>())) : String();
  state["vitamod_macro_order"] =''')
    replace(p,'  save_info["vitamod_macro_order"] =','  save_info["vitamod_modulator_order"]="";\n  save_info["vitamod_macro_order"] =')
    folder="src/interface/editor_sections/"
    replace(folder+'modulation_interface.h','    void addModulator(int group);','    void saveModulatorOrder();\n    void addModulator(int group);')
    p=folder+'modulation_interface.cpp'
    replace(p,'void ModulationInterface::addModulator(int group) {','''void ModulationInterface::saveModulatorOrder() {
  if(!synth_) return;
  String order;
  for(auto* button:source_order_) order+=button->getName()+",";
  synth_->setModulatorOrder(order);
}
void ModulationInterface::addModulator(int group) {''')
    replace(p,'''    if(group==0 && synth_) {
      synth_->valueChangedInternal(button->getName().toStdString()+"_rack_present",1.f);''','''    saveModulatorOrder();
    if(synth_) {
      if(group==0) synth_->valueChangedInternal(button->getName().toStdString()+"_rack_present",1.f);''')
    replace(p,'  std::swap(source_order_[index], source_order_[target]);','''  std::swap(source_order_[index], source_order_[target]);
  saveModulatorOrder();
  if(auto* gui=findParentComponentOfClass<SynthGuiInterface>()) gui->notifyChange();''')
    replace(p,'  removing_=false;\n  resized();','  saveModulatorOrder();\n  removing_=false;\n  resized();')
    replace(p,'  bool used = synth_->hasModularControlSource(name);','''  bool used = synth_->hasModularControlSource(name) ||
        (restore_controls && (","+synth_->getModulatorOrder().toStdString()).find(","+name+",")!=std::string::npos);''')
    replace(p,'  return changed;\n}\n\nvoid ModulationInterface::layoutSourceTabs()', '''  if(restore_controls) {
    auto order=","+synth_->getModulatorOrder().toStdString();
    std::stable_sort(source_order_.begin(),source_order_.end(),[&](ModulationButton* a,ModulationButton* b) {
      return order.find(","+a->getName().toStdString()+",")<order.find(","+b->getName().toStdString()+",");
    });
  }
  if(changed || restore_controls) saveModulatorOrder();
  return changed;
}

void ModulationInterface::layoutSourceTabs()''')
    p=folder+'synthesis_interface.cpp'
    replace(p,'#include "modulation_routes.h"','#include "modulation_routes.h"\n#include "rack_sources.h"')
    replace(p,'  const char* groups[]={"Macros",','  RackSources present(rack_synth_);\n  const char* groups[]={"Macros",')
    replace(p,'      if(candidate.load(visible_patch_) && attempt(i,candidate))','      if(present.has(i) && candidate.load(visible_patch_) && attempt(i,candidate))')
    replace(p,'      for(int i=1;i<=8;++i) options.addItem(1+i,','      vita_mod::RackSources present(rack_synth_);\n      for(int i=1;i<=8;++i) if(present.has(i-1)) options.addItem(1+i,')
    replace(p,'for(int i=9;i<=vita_mod::kControlSources;++i)','for(int i=9;i<=vita_mod::kControlSources;++i) if(present.has(i-1))')
    p=folder+'modulation_matrix.cpp'
    replace(p,'#include "modulation_routes.h"','#include "modulation_routes.h"\n#include "rack_sources.h"')
    replace(p,'  auto routes=allRoutes(state,','  RackSources present(synth);\n    auto routes=allRoutes(state,')
    replace(p,'for(int j=1;j<=8;++j)\n          actions','for(int j=1;j<=8;++j) if(present.has(j-1))\n          actions')
    replace(p,'for(int j=9;j<=kControlSources;++j)','for(int j=9;j<=kControlSources;++j) if(present.has(j-1))')
    replace(p,'        PopupItems options;\n        for(int i=0;i<int(choices.size());++i)', '''        RackSources available(owner);
        choices.erase(std::remove_if(choices.begin(),choices.end(),[&](const RouteChoice& choice) {
          return choice.control>=0 && !available.has(choice.control);
        }),choices.end());
        PopupItems options;
        for(int i=0;i<int(choices.size());++i)''')
    replace(p,'  static constexpr int kWideWidth = 420;', '''  static constexpr int kWideWidth = 420;
  auto* gui=findParentComponentOfClass<SynthGuiInterface>();
  if(!gui) return;
  vita_mod::RackSources present(gui->getSynth());
  auto menu=*popup_items_;
  auto hidden=[&](const PopupItems& item) {
    return item.id>0 && item.id<int(selections_->size()) &&
        !present.allows(selections_->at(item.id).toStdString());
  };
  for(auto& group:menu.items) {
    if(group.items.empty()) continue;
    auto& items=group.items;
    items.erase(std::remove_if(items.begin(),items.end(),hidden),items.end());
    if(items.empty()) group.id=-2;
  }
  menu.items.erase(std::remove_if(menu.items.begin(),menu.items.end(),[&](const PopupItems& item) {
    return item.id==-2 || (item.items.empty() && hidden(item));
  }),menu.items.end());''')
    replace(p,'*popup_items_,','menu,',2)
    p='src/standalone/main.cpp'
    replace(p,'#include "modulation_routes.h"','#include "modulation_routes.h"\n#include "rack_sources.h"')
    replace(p,'          ok=ok&&more_feedback;', '''          ok=ok&&more_feedback;
          {
            synth.loadInitPreset();
            synth.setModulatorOrder("random_2,env_1,lfo_3,env_4,");
            auto saved=synth.saveToJson();
            synth.loadInitPreset();
            bool restored=synth.getModulatorOrder().isEmpty() && synth.loadFromJson(saved) &&
                synth.getModulatorOrder()=="random_2,env_1,lfo_3,env_4,";
            vita_mod::RackSources sources(&synth);
            restored=restored && sources.has(23) && sources.has(16) && !sources.has(14) &&
                sources.allows("env_4_attack") && !sources.allows("random_1_frequency") &&
                sources.allows("velocity");
            std::cout<<"Modulator menu presence and order "<<restored<<newLine;
            ok=ok&&restored;
          }''')
    # Do not leave items from a previous menu in the right pane after removal.
    replace(folder+'popup_browser.h','      explicit_actions_=selections.explicit_actions;', '''      right_list_->setSelections(PopupItems());
      right_list_->resetScrollPosition();
      explicit_actions_=selections.explicit_actions;''')
