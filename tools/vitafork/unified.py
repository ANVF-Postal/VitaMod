# VitaMod contributors. GPL-3.0-or-later.
def apply(write, replace, modular):
    write("src/synthesis/modules/modulation_routes.h", (modular/"modulation_routes.h").read_text())
    p="src/interface/editor_sections/modulation_matrix.cpp"
    replace(p,'#include "modulation_matrix.h"', '''#include "modulation_matrix.h"
#include "modulation_routes.h"''')
    replace(p,'g.drawText("SOURCE", row_height, 0, bipolar_x - row_height, title_width, Justification::centred);',
            '''int split=(bipolar_x+row_height)/2;
  g.drawText("SOURCE", row_height, 0, split-row_height, title_width, Justification::centred);
  g.drawText("ROUTES +", split, 0, bipolar_x-split, title_width, Justification::centred);''')
    replace(p,'void ModulationMatrix::mouseDown(const MouseEvent& e) {','''void ModulationMatrix::mouseDown(const MouseEvent& e) {
  const int end=getWidth()*kSourceWidthPercent+getRowHeight();
  if(e.position.y<=getTitleWidth() && (e.mods.isPopupMenu() ||
     (e.position.x>=(end+getRowHeight())/2 && e.position.x<end))) {
    using namespace vita_mod;
    auto* gui=findParentComponentOfClass<SynthGuiInterface>();
    if(!gui) return;
    auto* synth=gui->getSynth();
    auto revision=synth->modularGraphRevision();
    GraphState state;
    synth->getModularAudioGraph(state);
    auto routes=allRoutes(state,synth->getModulationBank(),vital::kMaxModulationConnections);
    PopupItems menu;
    menu.explicit_actions=true;
    for(int i=0;i<int(routes.size());++i) {
      const auto& r=routes[i];
      PopupItems actions(r.label());
      int base=64*(i+1);
      actions.addItem(-1,r.details());
      if(r.native_slot>=0) actions.addItem(base+16,"Edit native row");
      else {
        actions.addItem(base+10,"Depth -5%");
        actions.addItem(base+11,"Depth +5%");
        actions.addItem(base+12,"Invert "+std::to_string(int(std::round(r.cable.amount*100)))+"%");
        actions.addItem(base+1,"Constant depth",!r.cable.depth_source);
        for(int j=1;j<=8;++j)
          actions.addItem(base+1+j,"Depth x Macro "+std::to_string(j),j==r.cable.depth_source);
        actions.addItem(base+13,"Disconnect");
        if(r.cable.from.module!=r.cable.to.module)
          for(int j=9;j<=kControlSources;++j)
            actions.addItem(base+20+j,std::string("Depth x ")+controlSourceSpec(j-1).name,j==r.cable.depth_source);
      }
      menu.addItem(actions);
    }
    if(routes.empty()) { PopupItems empty("No routes"); empty.addItem(1,"Add a cable or matrix row"); menu.addItem(empty); }
    showDualPopupSelector(this,e.getPosition(),getDualPopupWidth(),menu,[this,routes,revision](int id) {
      int index=id/64-1;
      if(index<0 || index>=int(routes.size())) return;
      auto* parent=findParentComponentOfClass<SynthGuiInterface>();
      if(!parent) return;
      auto* owner=parent->getSynth();
      const auto& route=routes[index];
      if(route.native_slot>=0) {
        auto* row=rows_[route.native_slot].get();
        if(!row->matchesSourceAndDestination(route.source,route.target)) return;
        viewport_.setViewPosition(Point<int>(0,row->getY()));
        rowSelected(row);
        return;
      }
      vita_mod::GraphState next;
      if(owner->modularGraphRevision()==revision && owner->getModularAudioGraph(next) &&
         vita_mod::editRoute(next,route.cable,id%64) && owner->setModularAudioGraph(next)) parent->notifyChange();
    });
    return;
  }''')
    p="src/interface/editor_sections/synthesis_interface.cpp"
    replace(p,'#include "synthesis_interface.h"','#include "synthesis_interface.h"\n#include "modulation_routes.h"')
    replace(p,'      options.addItem(int(20000+i),"Adjust depth: "+label);','''    {
      options.addItem(int(20000+i),"Adjust depth: "+label);
      options.addItem(int(40000+i),"Scale depth: "+label);
    }''')
    replace(p,'    if(selection>=20000 && size_t(selection-20000)<matches.size()) {','''    if(selection>=40000 && size_t(selection-40000)<matches.size()) {
      auto cable=matches[selection-40000];
      PopupItems options;
      options.addItem(1,"Constant depth",!cable.depth_source);
      for(int i=1;i<=8;++i) options.addItem(1+i,"Depth x Macro "+std::to_string(i),i==cable.depth_source);
      if(cable.from.module!=cable.to.module)
        for(int i=9;i<=vita_mod::kControlSources;++i)
          options.addItem(20+i,std::string("Depth x ")+vita_mod::controlSourceSpec(i-1).name,i==cable.depth_source);
      showPopupSelector(this,point,options,[this,revision,cable](int action) {
        if(revision!=patch_revision_ || action<1 || (action>9 && action<29) || !rack_synth_ ||
           rack_synth_->modularGraphRevision()!=observed_graph_revision_) return;
        auto next=visible_patch_;
        if(vita_mod::editRoute(next,cable,action)) publishPatch(next);
      });
      return;
    }
    if(selection>=20000 && size_t(selection-20000)<matches.size()) {''')
    p="src/standalone/main.cpp"
    replace(p,'#include "modular_audio_plan_test.h"','#include "modular_audio_plan_test.h"\n#include "modulation_routes.h"')
    replace(p,'          float macro_closed=livePeak();','''          float macro_closed=livePeak();
          {
            auto scaled=unified.state();
            bool valid=editRoute(scaled,macro_cable,2) && graphRoutes(scaled).size()==3 &&
                synth.setModularAudioGraph(scaled) && synth.hasModularControlSource("macro_control_1");
            controls["macro_control_1"]->set(0.f);
            auto opened=livePeak();
            controls["macro_control_1"]->set(1.f);
            auto closed=livePeak();
            auto preset=synth.saveToJson();
            GraphState recalled;
            auto invalid=encodePatchGraph<json>(scaled);
            invalid["cables"][1]["depth_macro"]=9;
            PatchGraph reject;
            valid=valid && !decodePatchGraph(invalid,reject) && opened>.01f && closed>=0.f && closed<.001f &&
              synth.loadFromJson(preset) && synth.getModularAudioGraph(recalled) &&
              recalled.cables==scaled.cables && synth.removeModularControlSource("macro_control_1") &&
              synth.getModularAudioGraph(recalled) && recalled.cables==unified.state().cables;
            std::cout<<"Cable depth scaling and recall "<<opened<<", "<<closed<<", "<<valid<<newLine;
            auto voiced=unified.state();
            valid=valid && editRoute(voiced,macro_cable,48) && synth.setModularAudioGraph(voiced);
            controls["macro_control_8"]->set(1.f);
            controls["velocity_track"]->set(0.f);
            engine->allSoundsOff(); engine->noteOn(60,.25f,0,0);
            float quietKey=livePeak();
            engine->allSoundsOff(); engine->noteOn(60,1.f,0,0);
            float loudKey=livePeak();
            auto voicePreset=synth.saveToJson();
            auto bad=encodePatchGraph<json>(voiced);
            bad["cables"][1]["depth_source"]="missing";
            valid=valid && quietKey>.01f && loudKey>=0.f && loudKey<.001f &&
                !decodePatchGraph(bad,reject) && synth.loadFromJson(voicePreset) &&
                synth.getModularAudioGraph(recalled) && recalled.cables==voiced.cables &&
                synth.setModularAudioGraph(unified.state());
            std::cout<<"Velocity depth and recall "<<quietKey<<", "<<loudKey<<", "<<valid<<newLine;
            unified_ok=unified_ok && valid;
            engine->allSoundsOff(); engine->noteOn(60,.7f,0,0);
          }''')
    # Selecting a group must never execute its previously highlighted command.
    # The native parameter picker still uses its existing preview behavior.
    p="src/interface/editor_sections/synth_section.h"
    replace(p,'struct PopupItems {','struct PopupItems {\n  bool explicit_actions=false;')
    p="src/interface/editor_sections/popup_browser.h"
    replace(p,'    std::unique_ptr<PopupList> left_list_;','    bool explicit_actions_=false;\n    std::unique_ptr<PopupList> left_list_;')
    replace(p,'      left_list_->setSelections(selections);','''      explicit_actions_=selections.explicit_actions;
      left_list_->setSelections(selections);
      if(explicit_actions_) {
        left_list_->resetScrollPosition();
        if(selections.size()) left_list_->select(0);
        return;
      }''')
    # A callback can open another menu on this same component.
    replace(p,'        callback_(id);\n        setVisible(false);','''        auto action=callback_;
        setVisible(false);
        action(id);''')
    replace(p,'      popup_list_->setSelections(selections);','      popup_list_->setSelections(selections);\n      popup_list_->resetScrollPosition();')
    p="src/interface/editor_sections/popup_browser.cpp"
    replace(p,'  int height = popup_list_->getBrowseHeight() + 2 * rounding;', '''  int height = std::min(bounds.getHeight(),std::min(popup_list_->getBrowseHeight(),
                        16*popup_list_->getRowHeight()) + 2 * rounding);''')
    replace(p,'  int height = left_list_->getBrowseHeight() + 2 * rounding;', '''  int rows=left_list_->getBrowseHeight();
  if(explicit_actions_) rows=std::max(rows,12*left_list_->getRowHeight());
  int height=std::min(bounds.getHeight(),std::min(rows,16*left_list_->getRowHeight())+2*rounding);''')
    replace(p,'    int right_selection = right_list_->getSelected();','''    if(explicit_actions_) {
      right_list_->setSelections(right_items);
      right_list_->resetScrollPosition();
      return;
    }
    int right_selection = right_list_->getSelected();''')
    replace(p,'  else\n    callback_(id);','''  else if(explicit_actions_) {
    auto action=callback_;
    setVisible(false);
    if(id>0) action(id);
  }
  else
    callback_(id);''')
    p="src/standalone/main.cpp"
    replace(p,'#include "modulation_routes.h"','#include "modulation_routes.h"\n#include "modulation_connection_processor.h"')
    replace(p,'          ok=ok&&unified_ok;', '''          ok=ok&&unified_ok;
          {
            // A synthetic graph-free native preset, independent of user assets.
            synth.loadInitPreset();
            controls["osc_1_random_phase"]->set(0.f);
            controls["osc_1_level"]->set(.7f);
            controls["macro_control_1"]->set(1.f);
            auto fixture=synth.saveToJson();
            auto& native=fixture["settings"];
            fixture["synth_version"]="1.0.6";
            while(native["wavetables"].size()>3) native["wavetables"].erase(native["wavetables"].size()-1);
            native["modulations"][0]["source"]="macro_control_1";
            native["modulations"][0]["destination"]="osc_1_level";
            native["modulation_1_amount"]=-.25f;
            auto renderNative=[&]() {
              synth.processModulationChanges();
              engine->allSoundsOff();
              engine->noteOn(60,.7f,0,0);
              float peak=livePeak();
              engine->allSoundsOff();
              return peak;
            };
            auto singleRoute=[&]() {
              GraphState graph;
              synth.getModularAudioGraph(graph);
              auto list=allRoutes(graph,synth.getModulationBank(),vital::kMaxModulationConnections);
              return list.size()==1 && list[0].native_slot==0 && list[0].source=="macro_control_1" &&
                     list[0].target=="osc_1_level" && synth.getNumModulations("osc_1_level")==1;
            };
            float dry=renderNative();
            bool once=synth.loadFromJson(fixture);
            float before=renderNative();
            once=once && singleRoute() && singleRoute();
            float viewed=renderNative();
            auto recalled=synth.saveToJson();
            once=once && synth.loadFromJson(recalled);
            float after=renderNative();
            once=once && singleRoute() && before>.001f && dry>before*1.05f &&
                 std::abs(before-viewed)<before*.02f && std::abs(before-after)<before*.02f;
            std::cout<<"Native row dry, loaded, viewed, recalled "<<dry<<", "<<before<<", "<<viewed<<", "<<after<<", "<<once<<newLine;
            ok=ok&&once;
          }''')
