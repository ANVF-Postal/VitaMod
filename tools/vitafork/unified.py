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
    auto routes=graphRoutes(state);
    auto& bank=synth->getModulationBank();
    for(int i=0;i<vital::kMaxModulationConnections;++i) {
      auto* c=bank.atIndex(i);
      if(c->source_name.empty() || c->destination_name.empty()) continue;
      RouteView r;
      r.native_slot=i;
      r.source=c->source_name;
      r.target=c->destination_name;
      r.scope=c->modulation_processor->isPolyphonicModulation()?vita_mod::Scope::Voice:vita_mod::Scope::Global;
      if(c->modulation_processor->isControlRate()) r.rate=RouteView::Rate::Block;
      routes.push_back(r);
    }
    PopupItems menu;
    for(int i=0;i<int(routes.size());++i) {
      const auto& r=routes[i];
      PopupItems actions(r.label());
      int base=64*(i+1);
      actions.addItem(base+16,r.details());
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
